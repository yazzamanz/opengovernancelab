"""A ministry's own page (issue #634): the arithmetic, the gate for the AI summary, the answer, the export, the plain page and the view. No network.

The figures here are made up and small, in the shape the connectors write, so that every sum can be done in the head.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from ogl_publish import ministry, plainpages, ssbexact
from ogl_publish.api import Api
from ogl_publish.build import Build, Input, sha256_of
from ogl_publish.export import export
from ogl_publish.kommunebrief import Figure, check, fact_ids, marking_faults
from ogl_publish.ministry import APART, LINES, MINISTRIES, budget_of, budget_rows, landing_of, line_rows, staff_rows
from ogl_publish.ministrybrief import AUDITOR, MORE, MinistryFigures, grade_faults, link_faults, rests_on
from ogl_publish.steps import ministries, ministrybrief, modeltext
from ogl_publish.store import load
from ssb_pxweb import pxweb, state_services

from test_hearings import TODAY, consultation, open_hearing, view
from test_kommune_brief import a
from test_plain_pages import ki_lines_without_a_source, ssb_tables_without_a_link
from test_portal_reader import run_reader
from test_publish import AI_DRAFT, REASONS, get, make_build, small_graph
from test_rundskriv_comments_portal import find, needs_node, render, text
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl"
AID, HOD, FIN = MINISTRIES[0], "Helse- og omsorgsdepartementet", "Finansdepartementet"
NAMES = {m: f"{n:02}10" for n, m in enumerate(MINISTRIES, 1)}   # one chapter each
SSB_FROM = {"source_url": "https://data.ssb.no/api/prove"}


def dfo(year: int, chapter: str, of: str, adopted: int, group: str = "operations", side: str = "expenditure") -> dict:
    return {"year": year, "kapittel": chapter, "kapittel_name": f"Kapittel {chapter}", "fagdepartement": {"name": of}, "post_group": group, "post": {APART: "90", "transfers_to_others": "70"}.get(group, "01"), "post_name": "Post", "adopted": adopted, "adopted_rows": 1, "side": side}


def decided(chapter: str, post: str, amount: int) -> dict:
    return {"kapittel": chapter, "kapittel_name": f"Kapittel {chapter}", "post": post, "post_name": "Post ...", "amount": amount}


DFO = [*(dfo(y, c, m, 1000) for m, c in NAMES.items() for y in (2025, 2026)), dfo(2026, "2670", AID, 9000, "transfers_to_others"), dfo(2026, "0712", HOD, 50), dfo(2026, "0714", HOD, 50),
       dfo(2026, "2800", FIN, 7000), dfo(2026, "2650", FIN, 300, APART), dfo(2026, "3010", FIN, -99, side="income")]
DECISIONS = [{"kind": "budget", "session": "2026-2027", "provenance": {"source_page": "https://www.stortinget.no/vedtak"},
              "appropriations": [*(decided(c, "01", 1100) for c in NAMES.values()), decided("2670", "70", 12000), decided("0713", "70", 40), decided("0799", "01", 5), decided("2950", "01", 5), decided("3010", "01", 99)]},
             {"kind": "request_to_government", "session": "2026-2027", "provenance": {}, "appropriations": []}]


def ages() -> list[dict]:
    """Ten people of every age today, and twenty of every age from 67 in the years ahead."""
    rows = [{"type": "national_age", "status": "registered", "alternative": None, "age": n, "years": {"2025": 10, "2026": 10}, "provenance": SSB_FROM} for n in range(106)]
    return rows + [{"type": "national_age", "status": "projected", "alternative": alt, "age": n, "years": dict.fromkeys(("2026", "2027", "2030", "2035", "2040"), 20 if n >= 67 else 10), "provenance": SSB_FROM}
                   for alt in ("MMM", "LLL", "HHH") for n in range(106)]


def ssb_rows() -> list[dict]:
    lines = {line["line"] for line in LINES if "line" in line}
    rows = []
    for name in sorted(lines - {"sykehus-liggedoegn"}):
        quarters = name == "togpassasjerer"
        rows.append({"type": "state_observation", "line": name, "table": "00001", "age_from": None, "age_to": None, "provenance": SSB_FROM,
                     "years": {**{f"2024K{q}": 5 for q in range(1, 5)}, "2025K1": 5} if quarters else {"2024": 50, "2025": 60}})
    for low, high, n in ((0, 66, 670), (67, None, 390)):
        rows.append({"type": "state_observation", "line": "sykehus-liggedoegn", "table": "14825", "age_from": low, "age_to": high, "years": {"2024": n, "2025": n}, "provenance": SSB_FROM})
    staff = [{"type": "state_staff", "unit_name": f"{m} med underliggende enheter", "table": "12623", "fte": {"2016": 0, "2024": 90, "2025": 100}, "employees": {"2025": 110}, "provenance": SSB_FROM} for m in MINISTRIES]
    return rows + ages() + staff + [{**staff[0], "unit_name": "Staten i alt"}]


def audit(number: int, *of: str, grades: tuple[str, ...] = ("kritikkverdig",), read: bool = True, yearly: bool = False, own: dict[str, list[str]] | None = None, overall: dict | None = None) -> dict:
    """``own`` gives a ministry other grades than the audit as a whole has."""
    return {"id": f"storting:audit:{number}", "number": number, "session": "2025-2026", "title": f"Prøve {number}", "yearly": yearly, "read": read, "ministries": list(of), "ministries_from": "findings" if of else None,
            "overall": overall, "grades": list(grades) if read else [], "grades_of": [{"ministry": m, "grades": (own or {}).get(m, list(grades)), "sentences": [0] if (own or {}).get(m, grades) else []} for m in of] if read else [],
            "graded_sentences": [{"text": "Det er slik det er sagt at", "items": ["køen er lang", "ingen har oversikt."]}] if read else [], "conclusions": [{"text": "Ventetiden er for lang.", "items": []}] if read else [], "advice": [{"kind": "item", "text": "følge med på ventetiden", "items": []}] if read else [],
            "document_url": f"https://www.stortinget.no/dok3-{number}.pdf", "case_url": f"https://www.stortinget.no/sak/{number}", "recommendation_url": f"https://data.stortinget.no/{number}" if read or yearly else None}


AUDITS = [audit(7, HOD), audit(8, HOD, AID, grades=("sterkt kritikkverdig",), own={AID: []}), audit(9, read=False), audit(2, read=False, yearly=True)]


# --- a finding with a list of its own (issue #707) ----------------------------------------------------------------------

# Dokument 3:14 (2023–2024): the point as the committee's recommendation has it (the same words as in test_stortinget_audits).
RAIL = {"text": "Det er kritikkverdig at", "items": ["det i fleire år har vore rapportert om dårleg måloppnåing og auka omfang av forseinkingar og innstillingar utan at Samferdselsdepartementet har gjennomført tilstrekkelege tiltak for å nå måla",
                                                    "jernbaneinfrastrukturen er dårleg halden ved like og manglar fornying", "aktørane og bruken av verkemiddel har vore for dårleg samordna",
                                                    "dei økonomiske insentiva i for liten grad har bidrege til å førebyggje driftsavvik"]}
SD = "Samferdselsdepartementet"
RAIL_AUDIT = {**audit(14, SD), "title": "Jernbanen", "overall": None, "graded_sentences": [], "other_graded_sentences": [], "conclusions": [RAIL], "advice": [{"kind": "item", **RAIL}]}


@needs_node
def test_the_portal_draws_a_point_with_its_own_list_as_a_list_in_a_list():
    box = render("((name, audits) => ministry.auditsPart(name, audits))", {"__args": [SD, [RAIL_AUDIT]]})
    inner = [[text(x) for x in find(u, "li")] for u in find(box, "ul")]
    assert inner.count(RAIL["items"]) == 2, "the finding and the advice"
    assert not any(RAIL["items"][1] + " " + RAIL["items"][2] in text(x) for x in find(box, "li") if not find(x, "ul"))


@needs_node
def test_the_quoted_finding_closes_its_marks_after_the_last_point():
    said = render("(p => el('div', {}, ministry.said(p)))", {"__args": [RAIL]})
    assert text(said).startswith("«Det er kritikkverdig at") and [text(x) for x in find(said, "li")] == [*RAIL["items"][:-1], RAIL["items"][-1] + "»"]


def test_the_plain_page_draws_a_point_with_its_own_list_as_a_list_in_a_list():
    want = "Det er kritikkverdig at<ul>" + "".join(f"<li>{x}</li>" for x in RAIL["items"]) + "</ul>"
    said = plainpages._point(RAIL)
    assert " ".join(said.split()).replace("> <", "><") == want
    assert "".join(plainpages._advice([{"kind": "item", **RAIL}])).count("<ul>") == 2
    assert plainpages._said(RAIL).startswith("«Det er kritikkverdig at") and f"{RAIL['items'][-1]}»</li>" in plainpages._said(RAIL)


# --- the arithmetic ----------------------------------------------------------------------------------------------

def test_the_new_budget_is_stortingets_and_a_new_chapter_gets_the_ministry_on_both_sides_or_none():
    rows, said = budget_rows(DFO, DECISIONS)
    assert said["years"] == [2026, 2027] and {r["year"] for r in rows} == {2026, 2027}
    new = next(r for r in rows if r["chapter"] == "0713")
    assert (new["ministry"], new["ministry_from"], new["post_group"], new["source"]) == (HOD, "neighbours", "transfers_to_others", "stortinget")
    assert said["chapters_without_a_ministry"] == ["2950"] and not any(r["chapter"] == "3010" for r in rows), "a chapter of income is not an expense"


def test_without_the_decisions_the_budget_is_dfos_two_newest():
    rows, said = budget_rows(DFO)
    assert said["years"] == [2025, 2026] and {r["source"] for r in rows} == {"dfo"}


def test_loans_and_the_oil_fund_stand_apart_from_the_total():
    budget = budget_of(r for r in budget_rows(DFO)[0] if r["ministry"] == FIN)
    assert (budget["before"], budget["now"]) == (1000, 1000) and [c["chapter"] for c in budget["chapters"]] == [NAMES[FIN]]
    assert budget["apart"] == {"loans_and_capital": {"before": 0, "now": 300}, "oil_fund": {"before": 0, "now": 7000}}


def test_what_the_ages_bring_is_the_same_share_of_each_group_times_the_projection():
    lines = {r["id"]: r for r in line_rows(ssb_rows(), budget_rows(DFO, DECISIONS)[0])}
    assert set(lines) == {line["id"] for line in LINES}
    # 670 days for 670 people under 67 and 390 for 390 over: one each. The older double, so 670 + 780.
    assert lines["liggedoegn"]["value"] == 1060 and {a["value"] for a in lines["liggedoegn"]["ahead"]} == {1450}
    pension = lines["alderspensjon"]
    assert (pension["value"], pension["kind"]) == (390, "right") and pension["cost"]["amount"] == 12000 and pension["cost"]["each"] == round(12000 / 390)
    assert next(a["change"] for a in pension["cost"]["ahead"] if (a["alternative"], a["year"]) == ("MMM", "2035")) == 12000
    assert lines["stroem"]["ahead"] is None and lines["tog"]["years"] == {"2024": 20}, "a count without ages is not carried forward, and a year without all its quarters is no year"


def test_the_staff_of_a_ministry_leaves_out_the_years_before_it_was_there():
    rows = staff_rows(ssb_rows())
    assert len(rows) == 16 and rows[0]["fte"] == {"2024": 90, "2025": 100} and rows[0]["ministry"] == AID


# --- the build, the answer, the export and the plain page ---------------------------------------------------------

def brief(ministry_figures: MinistryFigures | None = None) -> dict:
    option = {"gives": "Mer tid.", "costs": "Mer arbeid.", "facts": ["rapport"]}
    row = {"id": f"ministry_brief-{HOD}", "kind": "ministry_brief", "ministry": HOD, "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
           "headline": a("Flere eldre på sykehus", "line:liggedoegn:percent:2035"), "summary": [a("Det blir {line:liggedoegn:percent:2035} prosent flere døgn.", "line:liggedoegn:percent:2035")], "changes": [],
           "patterns": [{"title": "Alder og ventetid", **a("Flere eldre og lang ventetid.", "line:liggedoegn:percent:2035", "rapport")}],
           "decisions": [{"title": "Hva skal gjøres hjemme?", "when": "2027", "why": a("Ventetiden er lang.", "rapport"),
                          "options": [{"field": "Teknologi", "title": "Følg opp hjemme", **option}, {"field": "Regler", "title": "Enklere henvisning", **option}]}],
           "ideas": [{"title": f"Idé {n}", "what": "KI lager utkast.", "gives": "Mer tid.", "needs": "En som kontrollerer.", "facts": ["rapport"]} for n in ("en", "to")],
           "unsure": ["Tallene sier ikke noe om helse."], "facts": {"rapport": {"source": "rr", "statement": "Ventetiden er for lang.", "passages": ["Ventetida er for lang."]}},
           "sources": {"rr": {"publisher": "Riksrevisjonen", "title": "Prøve", "url": "https://example.no/rapport", "read_on": "2026-12-24"}}, "figures_sha256": "0" * 64}
    if ministry_figures:
        row["figures_sha256"] = next(r for r in check(row, ministry_figures, "ministry", MORE)[1] if r.startswith("figures_changed")).split(": ")[1]
    return row


def figures_of(build: Build) -> MinistryFigures:
    return MinistryFigures(lambda name: build.rows(name) if name in build.tables else None)


def built(folder: Path, audits: list[dict] = AUDITS, **changed) -> Build:
    build = make_build(folder, json.loads(json.dumps(small_graph()).replace('"Kunnskapsdepartementet"', f'"{HOD}", "Stortinget"')))   # a law of the ministry the summary is of

    def put(name: str, rows: list[dict]) -> None:
        path = folder / ("drafts.jsonl" if name == modeltext.INPUT else f"{name}.jsonl")   # the drafts the small build has are written over
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        if not any(i.name == name for i in build.inputs):
            build.inputs.append(Input(name=name, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve"))
        build.input_sha256[name] = sha256_of(path)
    for name, rows in ((ministries.BUDGET, DFO), (ministries.DECISIONS, DECISIONS), (ministries.SSB, ssb_rows()), (ministries.AUDITS, audits)):
        put(name, rows)
    ministries.run(build, {})
    put(modeltext.INPUT, [AI_DRAFT, *REASONS, {**brief(figures_of(build)), **changed}])
    modeltext.run(build, {})
    ministrybrief.run(build, {})
    modeltext.guard(build, {})
    return build


def failed(build: Build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


@pytest.mark.parametrize("have", [(ministries.BUDGET,), (ministries.SSB,), (ministries.AUDITS,), (ministries.BUDGET, ministries.SSB), (ministries.BUDGET, ministries.DECISIONS)])
def test_a_file_that_could_not_be_read_does_not_stop_the_build(tmp_path: Path, have: tuple[str, ...]):
    """Issue #881: with Stortinget down, DFØ's budget came without Stortinget's decisions, and the build stopped on a table that names both."""
    build = make_build(tmp_path)
    before = set(build.tables)
    for name, rows in ((ministries.BUDGET, DFO), (ministries.DECISIONS, DECISIONS), (ministries.SSB, ssb_rows()), (ministries.AUDITS, AUDITS)):
        if name in have:
            (tmp_path / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
            build.inputs.append(Input(name=name, path=str(tmp_path / f"{name}.jsonl"), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve"))
    ministries.run(build, {})
    made = set(build.tables) - before
    assert made and failed(build) == [] and all(build.tables[name].sources and set(build.tables[name].sources) <= set(have) for name in made)   # a table names only what it was made from


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Path, Api]:
    folder = tmp_path_factory.mktemp("ministries")
    build = built(folder)
    assert failed(build) == [] and build.notes["ministry_brief"]["shown"] == 1, (failed(build), build.notes["ministry_brief"])
    database = load(build.write(folder / "builds"), folder / "served")
    export(database, folder / "dist", ROOT / "site" / "portal")
    return folder / "dist", Api(database)


def test_a_ministrys_answer_has_everything_its_page_shows(served):
    body = get(served[1], "/v1/ministries/" + quote(HOD))
    data = body["data"]
    assert (data["budget"]["now"], data["staff"]["fte"]["2025"], [x["number"] for x in data["audits"]]) == (1100 + 40 + 5, 100, [8, 7])
    assert data["brief"]["review_status"] == "unreviewed" and data["brief"]["summary"][0]["text"] == "Det blir 37 prosent flere døgn." and len(data["brief"]["ideas"]) == 2
    assert len(body["caveats"]) == len(body["caveats_nb"]) == len(body["caveats_nb_short"]) and {"state_budget", "ssb_state_services", "storting_audits"} <= {p["input"] for p in body["provenance"]}


def test_the_list_has_each_in_short_and_the_audits_that_wait_without_findings(served):
    body = get(served[1], "/v1/ministries")
    assert [r["number"] for r in body["page"]["audits_waiting"]] == [9]
    assert {r["ministry"]: r["own_page"] for r in body["data"]} == {r["ministry"]: r["ministry"] != "Stortinget" for r in body["data"]} and len(body["data"]) > 1 and any("short" in r for r in body["data"])


def test_each_ministry_has_one_file_and_the_static_portal_answers_as_the_service_does(served):
    dist, api = served
    files = json.loads((dist / "data" / "ministries.json").read_text("utf-8"))["files"]
    files = {f["ministry"]: f["file"] for f in files}
    assert set(files) == set(MINISTRIES) and files["Klima- og miljødepartementet"] == "ministry/klima-og-miljodepartementet.json"
    assert all((dist / "data" / f).is_file() for f in files.values())


@needs_node
def test_the_reader_gives_the_same_answer_from_the_files(served):
    dist, api = served
    answers, outside = run_reader(dist, [("/ministries", {}), (f"/ministries/{HOD}", {}), ("/ministries/Stortinget", {})])
    assert outside == [] and [x["body"]["data"] for x in answers] == [get(api, "/v1/ministries")["data"], get(api, "/v1/ministries/" + quote(HOD))["data"], get(api, "/v1/ministries/Stortinget")["data"]]


def test_the_plain_page_has_the_figures_the_findings_and_a_mark_on_every_line_ai_wrote(served):
    page = (served[0] / "les" / plainpages.ministry_file(HOD)).read_text("utf-8")
    own = page[page.index('<h2 id="ki">'):page.index('<h2 id="riksrevisjonen">')]
    assert own.count("[Ikke validert]") == 2 and "[Forslag fra KI] Idé en. KI lager utkast. Gir: Mer tid. Krever: En som kontrollerer. (Kilde: " in own and "Dette må departementet ta stilling til" in own
    assert "Ventetiden er for lang." in page and "Kritikk: " not in page and "SSBs framskriving" in page and 'id="budsjett"' in page and 'id="ansatte"' in page
    # Issue #701: what KI is unsure of says that it has no source, every other line of KI's has one with a link, and the SSB table is a link.
    assert f"<h3>Dette er KI usikker på</h3>\n<p>{plainpages.NOT_FOUND_OUT}</p>" in own and own.count(plainpages.NO_SOURCE) >= 1
    assert ki_lines_without_a_source(own) == [] and len(ki_lines_without_a_source(own.replace(" " + plainpages.NO_SOURCE, ""))) == own.count(plainpages.NO_SOURCE)
    assert "ikke en hel nettadresse" not in own and '(Regnet ut av <a href="#brukere">Forvaltningstvilling Norge</a>)' in own   # the ministry's own sums: a link to them on this page
    assert ssb_tables_without_a_link(page) == [] and re.search(r'\(<a href="https://www\.ssb\.no/statbank/table/(\d{5})" target="_blank" rel="noopener">SSB, tabell \1</a>\)</caption>', page)
    listing = (served[0] / "les" / "departementer.html").read_text("utf-8")
    assert "[Analyse fra KI] Flere eldre på sykehus (Oppsummert av KI (Prøvemodell 1, 24.12.2026). Ikke validert.)" in listing


def test_a_summary_is_left_out_when_a_figure_has_changed_and_stops_the_build_without_its_mark(tmp_path: Path):
    build = built(tmp_path / "a", figures_sha256="1" * 64)
    assert failed(build) == [] and build.rows("ministry_brief") == [] and build.notes["ministry_brief"]["refused"][0]["reasons"][0].startswith("figures_changed")
    assert failed(built(tmp_path / "b", review_status="reviewed")) == ["ministry brief: every brief names its model and version, its day and review_status unreviewed"]
    assert "ministry brief: it is of a ministry that is there today, and has at least two ideas" in failed(built(tmp_path / "c", ideas=brief()["ideas"][:1]))


@pytest.mark.parametrize("change, reason", [
    (lambda b: b["ideas"][0].update(gives="Sparer 40 prosent."), "figure_typed_in: 40: Sparer 40 prosent."),
    (lambda b: b["ideas"][0].update(facts=["finnes-ikke"]), "fact_not_held: finnes-ikke"),
    (lambda b: b["ideas"][0].update(facts=[]), "rests_on_nothing: ideas"),
    (lambda b: b.pop("ideas"), "brief_not_read"),
    (lambda b: b["summary"][0].update(kind="fakta"), "arithmetic_called_a_fact: summary: line:liggedoegn:percent:2035"),
])
def test_an_idea_is_held_to_the_same_rules_as_the_rest(served, change, reason: str):
    figures = MinistryFigures({name: rows for name, rows in zip(ministry.TABLES, (budget_rows(DFO, DECISIONS)[0], staff_rows(ssb_rows()), line_rows(ssb_rows()), AUDITS))}.get)
    row = brief()
    change(row)
    assert reason in check(row, figures, "ministry", MORE)[1]


def test_an_idea_may_propose_to_move_money_between_budgets():
    """The owner allowed it on 25 December 2026 (pull request 672)."""
    figures = MinistryFigures({name: rows for name, rows in zip(ministry.TABLES, (budget_rows(DFO, DECISIONS)[0], staff_rows(ssb_rows()), line_rows(ssb_rows()), AUDITS))}.get)
    row = brief(figures)
    row["ideas"][0].update(what="Flytt penger fra eldreomsorg til skole.")
    shown, reasons = check(row, figures, "ministry", MORE)
    assert reasons == [] and shown["ideas"][0]["what"].startswith("Flytt penger")


def test_our_own_arithmetic_has_our_name_and_a_projection_has_the_table_it_is_from():
    figures = MinistryFigures({name: rows for name, rows in zip(ministry.TABLES, (budget_rows(DFO, DECISIONS)[0], staff_rows(ssb_rows()), line_rows(ssb_rows(), budget_rows(DFO, DECISIONS)[0]), AUDITS))}.get)
    ours = [figures.of("line:liggedoegn:ahead:2035", HOD), figures.of("cost:alderspensjon:2035", AID), figures.of("cost:alderspensjon:each", AID)]
    assert all(f.calculated and f.source["publisher"] == "Forvaltningstvilling Norge" and f.source["url"].endswith("/brukere") for f in ours)
    then, now = figures.of("line:alderspensjon:change:2035", AID), figures.of("line:alderspensjon:now", AID)
    assert not then.calculated and then.source["url"].endswith("/14740") and now.table == "07459"
    assert "50 prosent" in figures.of("line:oppklart:since:2024", "Justis- og beredskapsdepartementet").statement


def test_only_a_figure_a_source_prints_is_shown_as_its_own_and_two_parts_of_one_budget_are_one_source(served):
    budget = budget_rows(DFO, DECISIONS)[0]
    lines = line_rows(ssb_rows(), budget)
    figures = MinistryFigures({name: rows for name, rows in zip(ministry.TABLES, (budget, staff_rows(ssb_rows()), lines, AUDITS))}.get)
    held = {r["id"]: r["summed"] for r in lines}
    assert held["oppklart"] is False and held["liggedoegn"] is True and held["alderspensjon"] is True   # one figure of SSB's, a sum over ages in groups, a sum of single years
    assert figures.of("line:oppklart:now", "Justis- og beredskapsdepartementet").given and not figures.of("line:liggedoegn:now", HOD).given
    chapter = next(r["chapter"] for r in budget if r["ministry"] == HOD)
    assert figures.of("budget:now", HOD).origin == figures.of(f"chapter:{chapter}:now", HOD).origin == "statsbudsjettet"
    row = brief()
    row["patterns"][0]["facts"] = ["budget:now", f"chapter:{chapter}:now"]
    assert "pattern_from_one_source" in check(row, figures, "ministry", MORE)[1]
    facts = {f["id"]: f for f in get(served[1], "/v1/ministries/" + quote(HOD))["data"]["brief"]["facts"]}
    ahead = facts["line:liggedoegn:percent:2035"]
    assert ahead["worked_out"] and ahead["calculated"] and not facts["rapport"]["worked_out"]


def test_a_fact_without_proof_stops_the_build_and_one_that_says_why_does_not(tmp_path: Path):
    """Issue #1050: the ministries' summaries are held to the same proof as the kommuner's."""
    fact = {k: v for k, v in brief()["facts"]["rapport"].items() if k != "passages"}
    without = built(tmp_path / "a", facts={"rapport": fact})
    assert [c.partition(": ")[2] for c in failed(without)] == ["every fact in the drafts has the source's own words, an exact address at SSB or a reason why not", "every fact that is shown has its proof beside it, or says why there is none"]
    assert "fact_without_proof: rapport" in str([c for c in without.checks if not c["passed"]])
    said = built(tmp_path / "b", facts={"rapport": {**fact, "no_proof": "refused"}})
    assert failed(said) == [] and said.notes["ministry_brief"]["proof"] == {"facts": 2, "words": 0, "ssb": 0, "worked_out": 1, "without": [f"{HOD} rapport: refused"]}


def test_a_riksrevisjonen_fact_has_the_audits_words_when_stortinget_does_not_answer(tmp_path: Path):
    """Issue #1499: the build has no words from stortinget.no, and the fact finds them in Riksrevisjonen's conclusions and advice as the audit row has them."""
    whole = {"url": "https://data.stortinget.no/7?all=true", "title": "Hele innstillingen på én side"}
    build = built(tmp_path / "a", facts={"rapport": {"source": "rr", "statement": "Ventetiden er for lang.", "find": [{**whole, "words": ["Ventetiden er for lang", "følge med på ventetiden"]}]}})
    fact = next(f for f in build.rows("ministry_brief")[0]["facts"] if f["id"] == "rapport")
    assert failed(build) == [] and (fact["proof"], fact["passages"], fact["audit"]) == ("words", ["Ventetiden er for lang.", "følge med på ventetiden"], ["storting:audit:7"])
    elsewhere = built(tmp_path / "b", facts={"rapport": {"source": "rr", "statement": "Ventetiden er for lang.", "find": [{**whole, "words": ["Ventetiden er kort"]}]}})
    fact = next(f for f in elsewhere.rows("ministry_brief")[0]["facts"] if f["id"] == "rapport")
    assert (fact["proof"], fact["no_proof"], fact["audit"]) == (None, "not_read", []), "a fragment the audit does not have is never a guess"


def test_what_a_fact_is_looked_up_with_is_not_read_as_the_briefs_own_words():
    """The fragment is never shown, so a grade in it is not a grade AI has given (issue #709)."""
    row = brief()
    row["facts"]["rapport"] = {"source": "rr", "statement": "Ventetiden er for lang.", "find": [{"words": ["Det er ikke tilfredsstillende at ventetiden"]}]}
    assert grade_faults(row) == []
    row["facts"]["rapport"]["statement"] = "Det er ikke tilfredsstillende at ventetiden er lang."
    assert grade_faults(row) != []


def test_a_figure_of_ssbs_has_the_address_of_exactly_that_figure():
    """The address is the connector's own question for the years the sentence names, so that it cannot be of another figure (issue #1050)."""
    def asked(line: str) -> dict:
        return {"source_url": pxweb.data_url(state_services.SERIES[line]["table"], state_services._selection(state_services.SERIES[line]))}
    rows = [{**r, "provenance": asked(r["line"])} if r["type"] == "state_observation" else {**r, "unit_code": "05.01.00", "provenance": {"source_url": pxweb.data_url(state_services.STAFF_TABLE, state_services.STAFF_SELECT)}} if r["type"] == "state_staff" else r for r in ssb_rows()]
    budget = budget_rows(DFO, DECISIONS)[0]
    figures = MinistryFigures({name: rows for name, rows in zip(ministry.TABLES, (budget, staff_rows(rows), line_rows(rows, budget), AUDITS))}.get)
    now = figures.of("line:oppklart:now", "Justis- og beredskapsdepartementet")
    assert now.given and [(p["value"], p["rows"]) for p in now.exact] == [(60, 1)]
    assert now.exact[0]["url"] == "https://data.ssb.no/api/pxwebapi/v2/tables/09406/data?lang=no&outputFormat=html&outputFormatParams=IncludeTitle&valueCodes%5BLovbruddKrim%5D=1AAAAA-9ZZZZZ&valueCodes%5BContentsCode%5D=Oppklaringsprosent&valueCodes%5BTid%5D=2025"
    emissions = figures.of("line:klimagasser:since:2024", "Klima- og miljødepartementet")
    assert [(p["value"], p["label"]) for p in emissions.exact] == [(50, "Utslipp av klimagasser, 2024 (SSB har tallet i tusen tonn)"), (60, "Utslipp av klimagasser, 2025 (SSB har tallet i tusen tonn)")]
    assert [(p["value"], p["rows"], p["url"].endswith("Tid%5D=2024K1,2024K2,2024K3,2024K4")) for p in figures.of("line:tog:now", "Samferdselsdepartementet").exact] == [(20, 4, True)]
    beds = figures.of("line:liggedoegn:now", HOD)   # asked for by age: SSB does not print the sum, and the label says so
    assert not beds.given and beds.exact[0]["rows"] == 7 and beds.exact[0]["label"].endswith("7 rader som legges sammen")
    ahead = figures.of("line:alderspensjon:change:2035", AID).exact
    assert [(p["value"], p["rows"]) for p in ahead] == [(390, 39), (780, 39)] and "/07459/" in ahead[0]["url"] and "/14740/" in ahead[1]["url"] and "MMM" in ahead[1]["url"]
    staff = figures.of("staff:now", HOD)
    assert staff.given and [p["value"] for p in staff.exact] == [100] and "StatligEnhet%5D=05.01.00&valueCodes%5BContentsCode%5D=AvtalteArsverk&" in staff.exact[0]["url"]
    assert figures.of("line:liggedoegn:ahead:2035", HOD).exact == () and figures.of("cost:alderspensjon:2035", AID).exact == ()   # no address gives our own arithmetic


def test_a_question_that_leaves_a_choice_open_is_no_exact_address():
    assert ssbexact.as_asked(pxweb.data_url("12623", state_services.STAFF_SELECT), "Årsverk", ["2025"], 1) is None and ssbexact.as_asked("https://data.ssb.no/api/prove", "Prøve", ["2025"], 1) is None


def test_a_finding_without_the_address_it_was_read_at_stops_the_build(tmp_path: Path):
    assert any(c.startswith("ministry audits: findings only where") for c in failed(built(tmp_path, audits=[{**audit(7, HOD), "recommendation_url": None}])))


def test_a_part_the_build_lacks_is_none_and_a_part_with_nothing_is_empty():
    assert landing_of(lambda name: None, HOD) == {"budget": None, "staff": None, "lines": None, "audits": None}
    assert landing_of(lambda name: [], HOD) == {"budget": None, "staff": None, "lines": [], "audits": []}


def test_the_summaries_in_the_repository_keep_to_the_rules_that_need_no_figures():
    class Every:
        def of(self, name: str, of: str) -> Figure:
            return Figure(0, "0", "", ":".join(name.split(":")[:2]), "")

    briefs = [d for d in map(json.loads, DRAFTS.read_text("utf-8").splitlines()) if d["kind"] == "ministry_brief"]
    assert sorted(b["ministry"] for b in briefs) == sorted(MINISTRIES)
    for b in briefs:
        assert marking_faults(b) == [] and len(b["ideas"]) >= 2 and b["decisions"]
        assert [r for r in check(b, Every(), "ministry", MORE)[1] if not r.startswith("figures_changed")] == [], b["ministry"]
        assert set(b["facts"]) <= set(fact_ids(b)) and {f["source"] for f in b["facts"].values()} == set(b["sources"]), b["ministry"]



# --- what a decision links to (issue #1312) --------------------------------------------------------------------------

def shown_briefs() -> list[dict]:
    """The briefs in the repository as the build shows them, with any figure let through: only their facts and decisions are read here."""
    class Every:
        def of(self, name: str, of: str) -> Figure:
            return Figure(0, "0", "", ":".join(name.split(":")[:2]), "")

    out = []
    for b in (d for d in map(json.loads, DRAFTS.read_text("utf-8").splitlines()) if d["kind"] == "ministry_brief"):
        same = next(r for r in check(b, Every(), "ministry", MORE)[1] if r.startswith("figures_changed")).split(": ")[1]
        out.append(check({**b, "figures_sha256": same}, Every(), "ministry", MORE)[0])
    return out


def test_every_decision_in_the_repository_links_to_a_source_of_its_own_facts():
    """Issue #1312: 24 of 28 linked to the ministry's newest report from Riksrevisjonen, whatever they rested on."""
    briefs = shown_briefs()
    assert len(briefs) == len(MINISTRIES) and all(link_faults(b) == [] for b in briefs)
    for b in briefs:
        facts = {f["id"]: f for f in b["facts"]}
        for d in b["decisions"]:
            own = {facts[name]["url"] for name in d["why"]["facts"]}
            first = rests_on(d, b)[0]
            assert first[2] in own, (b["ministry"], d["title"])
            if AUDITOR in d["why"]["text"]:
                assert first[0] == AUDITOR, (b["ministry"], d["title"])
    forsvar = next(b for b in briefs if b["ministry"] == "Forsvarsdepartementet")
    assert rests_on(forsvar["decisions"][0], forsvar)[0][1] == "Dokument 3:16 (2023–2024), gjengitt i Stortingets innstilling"   # the issue's example: not Dokument 3:18 (2025–2026)


def test_a_decision_whose_why_names_riksrevisjonen_but_rests_on_a_figure_stops_the_build(tmp_path: Path):
    row = brief()
    decision = {**row["decisions"][0], "why": a("Riksrevisjonen fant at det blir {line:liggedoegn:percent:2035} prosent flere døgn.", "line:liggedoegn:percent:2035")}
    check_name = "ministry brief: every decision rests on a source with an address, and on the publisher its why names"
    assert check_name in failed(built(tmp_path / "a", decisions=[decision]))
    assert check_name not in failed(built(tmp_path / "b"))


def test_the_ministrys_row_in_the_twin_carries_the_source_of_each_decision(served):
    from ogl_publish.tvilling.common import Source
    from ogl_publish.tvilling.lists import _ministries

    row = next(m for m in _ministries(Source(served[0])) if m["n"] == HOD)
    assert [k[4] for k in row["k"]] == [[["Riksrevisjonen", "Prøve", "https://example.no/rapport"]]]


def test_the_ministrys_row_in_the_twin_carries_what_its_headline_and_each_decision_rest_on(served):
    """Issue #1367: the page shows only what the row holds, so the row is held here, word for word."""
    from ogl_publish.tvilling.common import Source
    from ogl_publish.tvilling.lists import _ministries

    row = next(m for m in _ministries(Source(served[0])) if m["n"] == HOD)
    assert row["hs"] == [["Døgn pasienter ligger på sykehus: 1 060 døgn i 2025 og 1 450 døgn i 2035, hvis like stor del av hver aldersgruppe bruker tjenesten som i dag. Regnet ut av prosjektet, ikke en prognose.",
                          "Forvaltningstvilling Norge", "Regnestykke: Døgn pasienter ligger på sykehus", f"https://forvaltningstvilling.no/#departementer/{HOD}/brukere"]]
    assert [k[5:] for k in row["k"]] == [[[["Ventetiden er for lang.", "Riksrevisjonen", "Prøve", "https://example.no/rapport"]]]]   # the decision's own reason, not the headline's


def test_every_sentence_at_the_top_of_a_ministrys_page_has_what_it_rests_on_in_words():
    """Issue #1367: «Det blir færre elever» stood without how many, and without whose count it is."""
    from ogl_publish.ministrybrief import grounds
    from ogl_publish.tvilling.lists import _grounds

    for b in shown_briefs():
        for said in (b["headline"], *(d["why"] for d in b["decisions"])):
            assert len(grounds(said, b)) == len(said["facts"]) > 0 and all(row[3] for row in grounds(said, b)), (b["ministry"], said["text"])
    said = {"facts": ["tall", "borte", "rr"]}
    held = {"facts": [{"id": "rr", "statement": "Riksrevisjonen fant det.", "publisher": "Riksrevisjonen", "title": "Dokument 3:1", "url": "https://www.stortinget.no/rr"},
                      {"id": "tall", "statement": "Elever: 621\u00a0708 i 2025.", "publisher": "Forvaltningstvilling Norge", "title": "Regnestykke", "url": f"#departementer/{HOD}/brukere"}]}
    assert _grounds(said, held) == [["Elever: 621 708 i 2025.", "Forvaltningstvilling Norge", "Regnestykke", f"https://forvaltningstvilling.no/#departementer/{HOD}/brukere"],
                                    ["Riksrevisjonen fant det.", "Riksrevisjonen", "Dokument 3:1", "https://www.stortinget.no/rr"]]
    assert _grounds(None, held) == []


def test_a_figure_of_the_build_comes_after_an_outside_source_and_its_link_is_a_whole_address():
    """Issue #1312: the order decides the link, and the portal's own «#departementer/…» must open the portal, not /tvilling/."""
    from ogl_publish.tvilling.lists import _on_the_web

    facts = [{"id": "tall", "from": "build", "publisher": "Forvaltningstvilling Norge", "title": "Regnestykke: Elever", "statement": "", "url": f"#departementer/{HOD}/brukere"},
             {"id": "rr", "from": "source", "publisher": "Riksrevisjonen", "title": "Dokument 3:1", "statement": "", "url": "https://www.stortinget.no/rr"}]
    both = {"why": a("Det blir færre elever.", "tall", "rr")}
    assert [s[0] for s in rests_on(both, {"facts": facts})] == ["Riksrevisjonen", "Forvaltningstvilling Norge"]   # neither is named: the outside source first
    assert [s[0] for s in rests_on({"why": a("Forvaltningstvilling Norge regner med færre elever.", "rr", "tall")}, {"facts": facts})][0] == "Forvaltningstvilling Norge"   # the one the why names first
    assert _on_the_web(rests_on({"why": a("Det blir færre elever.", "tall")}, {"facts": facts})) == [["Forvaltningstvilling Norge", "Regnestykke: Elever", f"https://forvaltningstvilling.no/#departementer/{HOD}/brukere"]]


def test_the_page_links_a_suggestion_to_its_own_first_source_and_not_to_the_newest_report():
    """Runs the very line of strommer.js that makes a suggestion's link, with a ministry whose newest report is another."""
    import shutil
    from node_script import run_node

    if not shutil.which("node"):
        pytest.skip("no node")
    page = (ROOT / "site" / "tvilling" / "src" / "strommer.js").read_text("utf-8")
    block = page[page.index("...m.k.map((q, k) => ({"):]
    line = next(x.strip() for x in block.splitlines() if x.strip().startswith("src:"))
    expression = line.removeprefix("src:").strip().rstrip(",")
    m = {"a": [["Den nyeste rapporten", "https://www.stortinget.no/nyeste", "Funn."]]}
    own = ["Riksrevisjonen", "Riksrevisjonen: Dokument 3:16", "https://www.stortinget.no/egen"]
    cases = [own, ["SSB", "Tabell 07459: Innbyggere", "https://www.ssb.no/statbank/table/07459"]]
    program = (f"const m = {json.dumps(m)};\nconsole.log(JSON.stringify([{json.dumps([[c] for c in cases] + [[]])}].flat().map((s) => ((q) => ({expression}))([0, 0, 0, 0, s]))"
               f".concat([((q) => ({expression}))([0, 0, 0, 0])])));")   # data from before #1348: a decision with four items
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [["Riksrevisjonen: Dokument 3:16", "https://www.stortinget.no/egen"], ["SSB: Tabell 07459: Innbyggere", "https://www.ssb.no/statbank/table/07459"], None, None]

# --- the view ----------------------------------------------------------------------------------------------------

RESPONSIBLE = f"{FIN} har et særlig ansvar for virkemidlene."
SUMMED_UP = "Samlet sett vurderer Riksrevisjonen dette som ikke tilfredsstillende."
OF_BOTH = audit(15, FIN, AID, HOD, grades=("ikke tilfredsstillende",), own={FIN: [], AID: [], HOD: []}, overall={"grade": "ikke tilfredsstillende", "sentences": [0], "responsible": [{"ministry": FIN, "sentence": RESPONSIBLE}, {"ministry": HOD, "sentence": f"{HOD} har det overordnede ansvaret."}]})
OF_BOTH["graded_sentences"] = [{"text": SUMMED_UP, "items": []}]


@needs_node
def test_a_grade_belongs_to_the_audit_and_never_to_a_ministry():
    """Issue #709, the operator's rule: the overall grade stands as Riksrevisjonens samlede vurdering av undersøkelsen, with the sentence that names the ministry responsible."""
    fin, aid = (landing_of({"ministry_audit": [OF_BOTH]}.get, m)["audits"] for m in (FIN, AID))
    page = text(render("ministry.auditsPart", {"__args": [FIN, fin]}))
    assert "Riksrevisjonens samlede vurdering av undersøkelsen: ikke tilfredsstillende" in page and SUMMED_UP in page and RESPONSIBLE in page
    assert "navngir ikke dette departementet" not in page and "strengest" not in page.lower()
    without = text(render("ministry.auditsPart", {"__args": [AID, aid]}))
    assert "tilfredsstillende" not in without and "samlede vurdering" not in without and "Prøve 15" in without
    for name, audits in ((FIN, fin), (AID, aid)):
        glance = text(render("ministry.glance", {"__args": [name, {"budget": None, "staff": None, "lines": None, "audits": audits}]}))
        assert "tilfredsstillende" not in glance and "Strengeste" not in glance and "karakter" not in glance
    assert not {"own_grades", "grades", "grades_of"} & set(fin[0])


# Dokument 3:11 (2025–2026): the heading gives an overall grade, and no sentence names Utenriksdepartementet responsible.
UD = "Utenriksdepartementet"
NANSEN = {**audit(11, UD, grades=("ikke tilfredsstillende",), overall={"grade": "ikke tilfredsstillende", "sentences": [0], "responsible": []}),
          "graded_sentences": [{"text": "Overordnet vurdering for denne undersøkelsen: Ikke tilfredsstillende", "items": []}],
          "conclusions": [{"text": "Norads oppfølging og kontroll av tilskudd i Nansen-programmet er i flere tilfeller mangelfull", "items": []}]}


@needs_node
def test_a_page_says_that_a_grade_is_held_back_and_that_conclusions_could_not_be_read():   # issue #1020
    def page(row: dict, name: str) -> str:
        return text(render("ministry.auditsPart", {"__args": [name, landing_of({"ministry_audit": [row]}.get, name)["audits"]]}))
    held, shown = page(NANSEN, UD), page(OF_BOTH, FIN)
    assert plainpages.AUDIT_WITHHELD in held and "tilfredsstillende" not in held and "er i flere tilfeller mangelfull" in held and plainpages.AUDIT_UNREAD not in held
    assert plainpages.AUDIT_WITHHELD not in shown and plainpages.AUDIT_WITHHELD not in page(audit(7, HOD), HOD), "shown, and never given"
    unread = page({**audit(7, HOD), "conclusions": []}, HOD)
    assert "Dette fant Riksrevisjonen" in unread and plainpages.AUDIT_UNREAD in unread and "Les dem i rapporten" in unread


def test_the_answer_says_whether_a_grade_was_held_back_or_never_given():
    withheld = {name: landing_of({"ministry_audit": [row]}.get, name)["audits"][0]["overall_withheld"] for name, row in ((UD, NANSEN), (FIN, OF_BOTH), (HOD, audit(7, HOD)))}
    assert withheld == {UD: True, FIN: False, HOD: False}


def test_the_plain_page_says_the_same_and_the_build_lists_what_has_no_ministry(tmp_path: Path):
    build = built(tmp_path, audits=[NANSEN, {**audit(7, HOD), "conclusions": []}, audit(13), audit(9, read=False)])
    assert build.notes["ministry_audit"] == {"findings_and_no_ministry": ["storting:audit:13"], "read_and_no_conclusions": ["storting:audit:7"]}
    export(load(build.write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", ROOT / "site" / "portal")
    ud, hod = ((tmp_path / "dist" / "les" / plainpages.ministry_file(m)).read_text("utf-8") for m in (UD, HOD))
    assert plainpages.AUDIT_WITHHELD in ud and "tilfredsstillende" not in ud and plainpages.AUDIT_UNREAD not in ud
    assert plainpages.AUDIT_UNREAD in hod and plainpages.AUDIT_WITHHELD not in hod


def test_the_plain_page_and_the_list_say_it_the_same_way(tmp_path: Path):
    build = built(tmp_path, audits=[OF_BOTH, audit(7, HOD)])
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist", ROOT / "site" / "portal")
    pages = {"".join(p.read_text("utf-8").split("<h1>")[1].split("</h1>")[0]): p.read_text("utf-8") for p in (tmp_path / "dist").rglob("*.html") if 'id="riksrevisjonen"' in p.read_text("utf-8")}
    assert "Riksrevisjonens samlede vurdering av undersøkelsen: ikke tilfredsstillende" in pages[FIN] and RESPONSIBLE in pages[FIN]
    assert "tilfredsstillende" not in pages[AID] and "Kritikk: " not in pages[FIN] + pages[AID]
    rows = get(Api(database), "/v1/ministries")["data"]
    assert next(r for r in rows if r["ministry"] == HOD)["short"]["audits"] == {"read": 2}


FROM_THE_REPORT = {"audit": OF_BOTH["id"], "ministry": AID, "sentence": f"{AID} har ansvaret for arbeidslivet.", "page": 12, "url": "https://www.stortinget.no/globalassets/pdf/dokumentserien/x.pdf", "sha256": "0" * 64, "read_on": "2026-12-26"}


def _with_report(tmp_path: Path, **change) -> Build:
    path = tmp_path / "reports.jsonl"
    path.write_text(json.dumps({**FROM_THE_REPORT, **change}) + "\n", "utf-8")
    (tmp_path / "audits.jsonl").write_text(json.dumps(OF_BOTH) + "\n", "utf-8")
    build = Build([Input(name=name, path=str(at), source="prøve", licence=None, licence_verified=False, attribution="Prøve") for name, at in ((ministries.AUDITS, tmp_path / "audits.jsonl"), (ministries.REPORTS, path))])
    ministries.run(build, {})
    return build


@needs_node
def test_a_sentence_from_the_report_gives_the_overall_grade_its_place_with_the_way_to_the_page(tmp_path: Path):   # issue #831
    row = _with_report(tmp_path).rows("ministry_audit")[0]
    assert [r["ministry"] for r in row["overall"]["responsible"]] == [FIN, AID, HOD] and row["overall"]["responsible"][0] == {"ministry": FIN, "sentence": RESPONSIBLE}
    aid, fin = (landing_of({"ministry_audit": [row]}.get, m)["audits"] for m in (AID, FIN))
    assert aid[0]["overall"]["report"] == {"page": 12, "url": FROM_THE_REPORT["url"] + "#page=12"} and fin[0]["overall"]["report"] is None
    page = render("ministry.auditsPart", {"__args": [AID, aid]})
    assert "samlede vurdering av undersøkelsen: ikke tilfredsstillende" in text(page) and FROM_THE_REPORT["sentence"] in text(page) and "Riksrevisjonens rapport, side 12 i PDF-en" in text(page)
    assert "side 12" not in text(render("ministry.auditsPart", {"__args": [FIN, fin]}))
    plain = "".join(plainpages._overall(SimpleNamespace(web=lambda href, words: f"[{words}]({href})"), aid[0]["overall"]))
    assert FROM_THE_REPORT["sentence"] in plain and "[Riksrevisjonens rapport, side 12 i PDF-en](" + FROM_THE_REPORT["url"] + "#page=12)" in plain


def test_a_pair_whose_sentence_could_not_be_read_still_has_no_grade(tmp_path: Path):
    row = _with_report(tmp_path, sentence=None, page=None).rows("ministry_audit")[0]
    assert landing_of({"ministry_audit": [row]}.get, AID)["audits"][0]["overall"] is None


@pytest.mark.parametrize("change", [{"sentence": f"{HOD} har ansvaret for arbeidslivet."}, {"sentence": f"{AID} er stort."}, {"page": None}, {"url": "https://example.org/x.pdf"}])
def test_a_sentence_from_a_report_without_its_ministry_its_page_or_its_address_stops_the_build(tmp_path: Path, change: dict):
    assert [c for c in failed(_with_report(tmp_path, **change)) if "a sentence from a report" in c]


@pytest.mark.parametrize("words", [f"{HOD} fikk sterk kritikk.", "Departementet har fått karakteren ikke tilfredsstillende.", "Samlet vurdering er at det ikke er tilfredsstillende.",
                                   "Riksrevisjonen mener samlet sett at det er kritikkverdig.", "Kritikken er den strengeste Riksrevisjonen gir.",
                                   "Riksrevisjonen mener det er kritikkverdig at sykmeldte får for lite oppfølging.", "Riksrevisjonen kaller økonomistyringen ikke tilfredsstillende."])
def test_an_ai_brief_gives_no_ministry_a_grade(words: str, tmp_path: Path):
    figures = figures_of(built(tmp_path))
    row = brief(figures)
    row["facts"]["rapport"]["statement"] = words
    assert any(r.startswith("grade_told_of_ministry") for r in check(row, figures, "ministry", MORE)[1])
    row["facts"]["rapport"]["statement"] = "Riksrevisjonen fant at departementet ikke får god nok informasjon."
    assert check(row, figures, "ministry", MORE)[1] == []


def test_no_committed_brief_gives_a_ministry_a_grade():
    briefs = [r for r in map(json.loads, (ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl").read_text("utf-8").splitlines()) if r["kind"] == "ministry_brief"]
    assert {b["ministry"]: f for b in briefs if (f := grade_faults(b))} == {}

@needs_node
def test_the_newest_audit_stands_first_and_an_audit_says_which_others_it_is_of(served):
    data = get(served[1], "/v1/ministries/" + quote(HOD))["data"]
    node = render("ministry.auditsPart", {"__args": [HOD, data["audits"]]})
    assert [text(s).split("Dokument")[0] for s in find(node, "summary")] == ["Prøve 8", "Prøve 7"] and "Rapporten gjelder også " + AID in text(node)
    assert "Slik gjengir kontrollkomiteen kritikken" in text(node) and "Slik ordlegger" not in text(node) and "«Det er slik det er sagt at" in text(node) and "ingen har oversikt.»" in text(node) and "ikke navngir dette departementet" not in text(node)
    assert "Sitatene er hentet ordrett fra innstillingene" in text(node) and "Riksrevisjonens egne" not in text(node)
    others = render("ministry.auditsPart", {"__args": [AID, landing_of({"ministry_audit": AUDITS}.get, AID)["audits"]]})
    assert "karakter" not in text(others) and "sterkt kritikkverdig" not in text(others)
    assert "Slik gjengir kontrollkomiteen kritikken" not in text(others) and "Kritikk i rapporten som ikke navngir dette departementet" in text(others) and "«Det er slik det er sagt at" in text(others)
    assert "https://data.stortinget.no/8" in [x["attrs"]["href"] for x in find(node, "a")]
    assert "ikke funnet noen rapport" in text(render("ministry.auditsPart", {"__args": [HOD, []]}))


@needs_node
@pytest.mark.parametrize("part, args, source", [("auditsPart", [HOD, None], "riksrevisjonen.no"), ("linesPart", [None], "ssb.no"), ("budgetPart", [None], "dfo.no"), ("staffPart", [None], "ssb.no")])
def test_a_part_that_was_not_fetched_is_said_in_words_with_the_way_to_the_source(part: str, args: list, source: str):
    """A night when one source does not answer (issue #634): never zero, and never "none"."""
    node = render(f"ministry.{part}", {"__args": args})
    assert "Vi fikk ikke hentet" in text(node) and "Det betyr ikke at det ikke finnes." in text(node) and source in find(node, "a")[0]["attrs"]["href"]
    glance = text(render("ministry.glance", {"__args": [HOD, {"budget": None, "staff": None, "lines": None, "audits": None}]}))
    assert glance.count("Ikke hentet denne gangen") == 4 and "0" not in glance
    row = {"ministry": HOD, "own_page": True, "short": {"budget": None, "fte": 100, "audits": None, "headline": None}}
    card = text(render("ministry.cards", {"__args": [[row]]}))
    assert "Budsjettet er ikke hentet denne gangen" in card and "rapportene fra Riksrevisjonen er ikke hentet" in card


@needs_node
def test_a_name_that_is_no_ministry_is_said_to_have_no_figures_and_not_that_they_were_not_fetched(served):
    """Lovdata names Stortinget and Statsministerens kontor in some headers. The build fetched every source, so nothing may say that it did not."""
    api = served[1]
    data = get(api, "/v1/ministries/Stortinget")["data"]
    assert data["own_page"] is False and data["documents"] and data["budget"] is data["brief"] is None
    said = text(render("ministry.absent", {"__args": ["Stortinget", data]}))
    assert "Stortinget er ikke et departement" in said and "ikke hentet" not in said and "KI-oppsummeringen" not in said
    listed = text(render("ministry.cards", {"__args": [get(api, "/v1/ministries")["data"]]}))
    assert HOD in listed and "Stortinget" not in listed and "ikke hentet" not in listed
    empty = {"own_page": True, "budget": None, "staff": None, "lines": None, "audits": None, "brief": None}
    assert "Vi fikk ikke hentet" in text(render("ministry.absent", {"__args": [HOD, empty]})) and render("ministry.absent", {"__args": [HOD, get(api, "/v1/ministries/" + quote(HOD))["data"]]}) is None


def test_the_plain_page_says_what_was_not_fetched(served):
    pages = plainpages._Pages.__new__(plainpages._Pages)
    pages.noted = {}
    words = "".join(plainpages._ministry(pages, "departement/x.html", HOD, {"budget": None, "staff": None, "lines": None, "audits": None, "brief": None}))
    assert words.count("Vi fikk ikke hentet") == 4 and "KI-oppsummeringen er ikke med denne gangen." in words


@needs_node
def test_figures_ahead_are_called_arithmetic_and_a_summary_on_the_list_carries_its_mark(served):
    api = served[1]
    said = text(render("ministry.linesPart", {"__args": [get(api, "/v1/ministries/" + quote(HOD))["data"]["lines"]]}))
    assert "Dette er et regnestykke, ikke en prognose." in said and "tabell 14825" in said
    row = {"ministry": HOD, "own_page": True, "short": {"budget": {"year_before": 2026, "year": 2027, "before": 100, "now": 140}, "fte": 100, "audits": {"read": 2},
                                      "headline": {"kind": "analyse", "text": "Flere eldre", "facts": ["x"], "mark": "Oppsummert av KI (Prøvemodell 1, 24.12.2026). Ikke validert."}}}
    card = text(render("ministry.cards", {"__args": [[row]]}))
    assert "Analyse fra KI" in card and "Ikke validert." in card and "2 rapporter fra Riksrevisjonen" in card and "strengeste" not in card


# --- the hearings a ministry's page shows ------------------------------------------------------------------------

HEARD = "(function (name, documents, body, now) { return ministry.hearingsPart(name, documents, body, now); })"
OPENING, BY_LAW = consultation(11, "Ny ordning for refusjon", "2027-01-08", ministry=HOD), {"document_id": "law:1", "as_written": "loven", "duty_sections": None}
BY_HOD = [OPENING, consultation(12, "Endret avgift", "2027-01-05", ministry=HOD), consultation(13, "Utløpt sak", "2027-01-02", ministry=HOD), consultation(14, "Skattesaken", "2027-01-06", ministry=FIN),
          consultation(15, "Fra naboen om loven", "2027-01-07", ministry=FIN, laws=[BY_LAW])]
IN_STORTINGET = [open_hearing(1, "Representantforslag om loven", "2027-01-04T23:59:00+01:00", laws=[BY_LAW]), open_hearing(2, "En annen sak", "2027-01-04T23:59:00+01:00")]


@needs_node
def test_a_ministrys_page_shows_its_own_open_hearings_and_apart_from_them_those_that_name_its_laws(tmp_path):
    def said(sent, storting=IN_STORTINGET):
        return view(tmp_path, HEARD, HOD, [{"id": "law:1"}], {"data": {"storting_hearings": storting, "ministry_consultations": sent}}, TODAY)
    words = said(BY_HOD)
    own, others = words.split("Andre høringer som nevner en lov eller forskrift under departementet")
    assert "Departementet har 2 høringer som er åpne for svar. Den første fristen er 5.1.2027 (om 2 dager)." in own and own.index("Endret avgift") < own.index("Ny ordning")
    assert "Utløpt sak" not in words and "Skattesaken" not in words and "En annen sak" not in words
    assert others.index("Representantforslag om loven") < others.index("Fra naboen om loven") and "Det kan ta feil. Ikke validert" in others and "lagret 25.12.2026" in others
    none = said([BY_HOD[3]], [])
    assert "Vi fant ingen høringer fra dette departementet med åpen frist." in none and "Vi fant ingen åpne høringer fra Stortinget eller andre departementer som nevner en lov" in none
    assert "Vi fikk ikke hentet høringene fra departementene" in said(None) and "fra dette departementet" not in said(None)
    assert "Vi fikk ikke hentet høringene da siden ble bygget" in view(tmp_path, HEARD, HOD, [], None, TODAY)


def test_the_plain_page_of_a_ministry_has_the_hearings_with_a_deadline_from_the_day_of_the_law_data_on():
    pages = plainpages._Pages.__new__(plainpages._Pages)
    pages.noted, pages.build = {}, {"build": {"law_data_as_of": {"laws": "2027-01-03T02:00:00Z"}}}
    held = {"documents.json": [["law:1", *[None] * 11, [HOD]], ["law:2", *[None] * 12]], "hearings.json": {"storting_hearings": IN_STORTINGET, "ministry_consultations": BY_HOD}}
    pages.data = lambda name, default=None: held.get(name, default)
    words = "".join(plainpages._ministry_hearings(pages, HOD))
    own, others = words.split("Høringer som nevner en lov")
    assert "med frist 3.1.2027 eller senere" in own and own.index("Endret avgift") < own.index("Ny ordning") and "Utløpt sak" not in words and "Skattesaken" not in words
    assert "Representantforslag om loven" in others and "Fra naboen om loven" in others and "En annen sak" not in words and "[Ikke validert]" in others and "lagret 25.12.2026" in others
    assert "Høringene i Stortinget er lest" not in words   # a build without the day says none
    pages.build["provenance"] = {"hearings": [{"input": "ministry_consultations", "retrieved_at": None}, {"input": "storting_hearings", "retrieved_at": "2026-12-31"}]}
    assert "Høringene i Stortinget er lest 31.12.2026. Nye høringer og endrede frister etter den dagen er ikke med." in "".join(plainpages._ministry_hearings(pages, HOD))
    held.pop("hearings.json")
    assert "Vi fikk ikke hentet høringene" in "".join(plainpages._ministry_hearings(pages, HOD))


def test_a_brief_changed_after_it_was_written_says_when_in_its_mark(tmp_path: Path):
    build = built(tmp_path, edited_on="2026-12-26")
    assert failed(build) == [] and build.notes["ministry_brief"]["shown"] == 1
    assert build.rows("ministry_brief")[0]["mark"] == "Oppsummert av KI (Prøvemodell 1, 24.12.2026), endret av KI 26.12.2026. Ikke validert."
    assert marking_faults({**brief(), "edited_on": "i går"}) == ["edited_on"]


@needs_node
def test_the_head_the_copied_text_and_the_plain_page_of_a_changed_brief_say_when_ai_changed_it(tmp_path: Path):
    """QA on issue #709: the mark stands in four places, and a printed or copied line carries the same words as the foot of the box."""
    build = built(tmp_path, edited_on="2026-12-26")
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist", ROOT / "site" / "portal")
    shown = get(Api(database), "/v1/ministries/" + quote(HOD))["data"]["brief"]
    assert shown["edited_on"] == "2026-12-26"
    box = render('(b => brief.draw(b, "Prøve", "2026-12-27", null, [], { build: "tall", figures: "" }))', {"__args": [shown]})
    head = text(next(n for n in find(box, "p") if n["attrs"].get("class") == "ki-head"))
    assert "24.12.2026, endret av KI 26.12.2026" in head
    assert box["attrs"]["data-short"].startswith("Oppsummert av KI, Prøvemodell 1, 24.12.2026, endret av KI 26.12.2026. [Ikke validert]")
    page = (tmp_path / "dist" / "les" / plainpages.ministry_file(HOD)).read_text("utf-8")
    assert "Skrevet av KI (Prøvemodell 1, 24.12.2026, endret av KI 26.12.2026)" in page
