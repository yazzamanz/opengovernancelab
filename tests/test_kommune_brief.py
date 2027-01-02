"""The gate in front of a kommune's brief (issue #160), the step that lets it in, and the briefs in the repository's file of drafts.

Every rule is tried on one small brief changed a thing at a time. No network and no model.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path

import pytest

from ogl_publish import plainpages
from ogl_publish.api import Api
from ogl_publish.build import Build, Input, sha256_of
from ogl_publish.kommunebrief import names_council_decision, NBSP, Figure, Figures, amount, check, fact_ids, fingerprint, loose_digits, marking_faults
from ogl_publish.steps import kommunebrief as step
from ogl_publish.steps import modeltext, serviceideas
from ogl_publish.store import load

from test_publish import AI_DRAFT, REASONS, get, make_build
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl"
READ = {"pop:80+:2026": 90, "pop:80+:2040": 92, "diff:80+:2026:2040": 2, "key:free_reserve:2025": 6.1}   # what the small build says


def a(text: str, *facts: str, kind: str = "analyse") -> dict:
    return {"kind": kind, "text": text, "facts": list(facts)}


def held() -> dict:
    """One brief for Oslo, whose figures are those of the small build: 90 residents of 80 years or more today, 92 in 2040."""
    source = {"publisher": "Prøve kommune", "title": "Budsjett 2027, kommunestyrets vedtak", "url": "https://example.no/budsjett", "read_on": "2026-12-22"}
    return {
        "id": "kommune_brief-0301", "kind": "kommune_brief", "region_code": "0301", "written_on": "2026-12-22",
        "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
        "headline": a("Litt flere eldre, og et bygg som koster mye", "pop:80+:2040", "bygg"),
        "summary": [a("Det er {pop:80+:2026} innbyggere over 80 år i dag og {pop:80+:2040} i 2040.", "pop:80+:2026", "pop:80+:2040", kind="fakta"),
                    a("Reserven på {key:free_reserve:2025} prosent rekker ikke til bygget.", "key:free_reserve:2025", "bygg")],
        "changes": [{"title": "Nytt kommunestyre", "when": "13. september 2027", "status": "vedtatt", "until": "2027-09-13",
                     "fact": a("Valgdagen er 13. september 2027.", "valg", kind="fakta"), "here": a("Det nye kommunestyret arver bygget.", "valg", "bygg")}],
        "patterns": [{"title": "Bygget kommer før de eldre", **a("Bygget er dyrt, og veksten er på {diff:80+:2026:2040}.", "bygg", "diff:80+:2026:2040")}],
        "decisions": [{"title": "Skal bygget bygges nå?", "when": "2027", "why": a("Det binder penger.", "bygg", "valg"),
                       "options": [{"field": "Økonomi", "title": "Vent", "gives": "Mer på konto.", "costs": "Dyrere siden.", "facts": ["bygg"]},
                                   {"field": "Omsorg", "title": "Bygg", "gives": "Plass til flere.", "costs": "Mindre på konto.", "facts": ["pop:80+:2040"]}]}],
        "unsure": ["Budsjettet for 2027 er ikke lest."],
        "facts": {"bygg": {"source": "plan", "statement": "Kommunen har vedtatt et nytt bygg.", "passages": ["Kommunestyret vedtar et nytt bygg."]},
                  "valg": {"source": "lov", "statement": "Valgdagen er 13. september 2027.", "passages": ["Valgdagen er mandag 13. september 2027."]}},
        "sources": {"plan": source, "lov": {**source, "title": "Valgdag"}},
        "figures_sha256": fingerprint(READ),
    }


def with_briefs(folder: Path, *briefs: dict, graph: dict | None = None) -> Build:
    """The small build with the briefs let in the way the command does it: as lines of the file of drafts."""
    build = make_build(folder, graph)
    path = folder / "drafts.jsonl"
    path.write_text("".join(json.dumps(b) + "\n" for b in (AI_DRAFT, *REASONS, *briefs)), "utf-8")   # the drafts the service types of the small build name
    build.inputs.append(Input(name=modeltext.INPUT, path=str(path), source="prøve", licence="Apache-2.0", licence_verified=False, attribution="Prøve"))
    build.input_sha256[modeltext.INPUT] = sha256_of(path)
    modeltext.run(build, {})
    step.run(build, {})
    serviceideas.run(build, {})
    modeltext.guard(build, {})
    return build


@pytest.fixture(scope="module")
def figures(tmp_path_factory) -> Figures:
    build = make_build(tmp_path_factory.mktemp("figures"))
    return Figures(*(build.rows(t) for t in step.FIGURES), build.rows("service_area_cost"))


def judged(figures: Figures, change: Callable[[dict], None]) -> list[str]:
    brief = held()
    change(brief)
    return check(brief, figures)[1]


def test_the_build_writes_the_figures_and_gives_the_facts_in_the_order_they_are_met(figures: Figures):
    row, reasons = check(held(), figures)
    assert reasons == [] and row["mark"] == "Oppsummert av KI (Prøvemodell 1, 22.12.2026). Ikke validert."
    assert [s["text"] for s in row["summary"]] == ["Det er 90 innbyggere over 80 år i dag og 92 i 2040.", "Reserven på 6,1 prosent rekker ikke til bygget."]
    assert row["patterns"][0]["text"] == "Bygget er dyrt, og veksten er på 2."
    assert [f["id"] for f in row["facts"]] == ["pop:80+:2040", "bygg", "pop:80+:2026", "key:free_reserve:2025", "valg", "diff:80+:2026:2040"]
    exact = {f["id"]: [(p["label"], p["value"]) for p in f["exact"]] for f in row["facts"]}
    assert exact["pop:80+:2040"] == [("Innbyggere 80 år og eldre, 2040, hovedalternativet", 92)] and exact["bygg"] == exact["valg"] == []
    assert [v for _, v in exact["diff:80+:2026:2040"]] == [90, 92], "a difference of ours names both its parts"
    assert {f["id"]: f["worked_out"] for f in row["facts"]} == {"pop:80+:2040": False, "bygg": False, "pop:80+:2026": False, "key:free_reserve:2025": False, "valg": False, "diff:80+:2026:2040": True}
    assert {k: v for k, v in row["facts"][0].items() if k not in ("exact", "passages", "worked_out", "no_proof", "also", "places")} == {"id": "pop:80+:2040", "statement": "Innbyggere 80 år og eldre i 2040, etter SSBs framskriving: 92.", "from": "build", "publisher": "SSB",
                               "title": "Tabell 14746: SSBs framskriving, hovedalternativet, og registrerte innbyggere", "url": "https://www.ssb.no/statbank/table/14746", "read_on": None, "proof": "ssb"}
    assert row["changes"][0]["title"] == "Nytt kommunestyre" and row["changes"][0]["fact"]["kind"] == "fakta"


def test_the_sources_own_words_go_through_and_a_shortened_quote_does_not(figures: Figures):   # issue #583
    brief = held()
    brief["facts"]["bygg"]["passages"] = ["Bygget er berekna å koste 12,5 millionar kroner."]   # the source's figure, in its own words
    row, reasons = check(brief, figures)
    assert reasons == [] and {f["id"]: f["passages"] for f in row["facts"] if f["passages"]} == {n: brief["facts"][n]["passages"] for n in ("bygg", "valg")}
    assert judged(figures, lambda b: b["facts"]["bygg"].update(passages=["Bygget er berekna å koste … kroner."])) == ["passage_not_whole: bygg"]


def test_a_chapter_is_a_better_address_and_not_another_source(figures: Figures):
    chapter = "https://example.no/budsjett#/kapittel-3"
    row, reasons = check((lambda b: b["facts"]["bygg"].update(url=chapter, read_on="2026-12-24") or b)(held()), figures)
    (fact,) = [f for f in row["facts"] if f["id"] == "bygg"]
    assert reasons == [] and (fact["url"], fact["read_on"]) == (chapter, "2026-12-24")
    # a pattern that rests on two chapters of one document still rests on one source
    def two_chapters(b):
        b["facts"]["bygg2"] = {**b["facts"]["bygg"], "url": chapter}
        b["patterns"][0].update(facts=["bygg", "bygg2"], text="Bygget er dyrt.")
    assert "pattern_from_one_source" in judged(figures, two_chapters)
    assert "source_not_named: bygg" in judged(figures, lambda b: b["facts"]["bygg"].update(url="http://example.no/x"))
    # QA on #622: nor do two names for one document, or a chapter that leads to another site or has no day
    def two_names(b):
        plan = next(k for k, v in b["sources"].items() if v["url"] == b["sources"][b["facts"]["bygg"]["source"]]["url"])
        b["sources"]["plan2"] = {**b["sources"][plan], "url": b["sources"][plan]["url"] + "#/kapittel-7"}
        b["facts"]["bygg2"] = {"statement": "Bygget er dyrt.", "source": "plan2"}
        b["patterns"][0].update(facts=["bygg", "bygg2"], text="Bygget er dyrt.")
    assert "pattern_from_one_source" in judged(figures, two_names)
    for wrong in ({"url": "https://annet.example/side"}, {"read_on": "ikke en dag"}):
        assert "source_not_named: bygg" in judged(figures, lambda b, w=wrong: b["facts"]["bygg"].update(w))


@pytest.mark.parametrize("change, reason", [
    (lambda b: b["summary"].append(a("Alt går bra.")), "rests_on_nothing: summary"),
    (lambda b: b["summary"].append(a("Alt går bra.", "finnes-ikke")), "fact_not_held: finnes-ikke"),
    (lambda b: b["summary"].append(a("Bygget koster 14 millioner.", "bygg")), "figure_typed_in: 14: Bygget koster 14 millioner."),
    (lambda b: b["summary"].append(a("Det er 90 eldre.", "pop:80+:2026")), "figure_typed_in: 90: Det er 90 eldre."),   # right today, but typed by hand
    (lambda b: b["facts"]["bygg"].update(statement="Bygget koster 12,5 millioner kroner."), "figure_typed_in: bygg: 12,5"),
    (lambda b: b["summary"].append(a("Det er {pop:80+:2026} eldre.", "bygg")), "figure_not_among_its_facts: summary: pop:80+:2026"),
    (lambda b: b["summary"].append(a("Det er {bygg} eldre.", "bygg")), "figure_not_among_its_facts: summary: bygg"),
    (lambda b: b["facts"]["bygg"].update(statement="Det er {pop:80+:2026}."), "figure_not_among_its_facts: bygg"),
    (lambda b: b["unsure"].append("Er {pop:80+:2026} riktig?"), "figure_not_among_its_facts: unsure: pop:80+:2026"),
    (lambda b: b["decisions"][0]["options"][0].update(gives="Sparer 40 prosent."), "figure_typed_in: 40: Sparer 40 prosent."),
    (lambda b: b["decisions"][0].update(when="Om 3 måneder"), "figure_typed_in: 3: Om 3 måneder"),
    (lambda b: b["decisions"][0]["options"][0].update(note="Sparer 40 prosent."), "figure_typed_in: 40: Sparer 40 prosent."),   # a field no rule names
    (lambda b: b["unsure"].append("Det mangler 400 millioner."), "figure_typed_in: 400: Det mangler 400 millioner."),
    (lambda b: b.update(figures_sha256=fingerprint({**READ, "pop:80+:2040": 91})), f"figures_changed: {fingerprint(READ)}"),
    (lambda b: b["summary"][0].update(kind="sant"), "kind_not_known: summary"),
    (lambda b: b["patterns"][0].update(facts=["bygg"], text="Bygget er dyrt."), "pattern_from_one_source"),
    (lambda b: b["decisions"][0]["options"].pop(), "decision_without_alternatives"),
    (lambda b: b["decisions"][0]["options"][1].update(field="Økonomi"), "decision_without_alternatives"),
    (lambda b: b["sources"]["plan"].update(url=""), "source_not_named: bygg"),
    (lambda b: b["changes"][0].update(status="sikkert"), "status_not_known"),
    (lambda b: b.update(note="En tekst ingen sjekker."), "brief_not_read"),
    (lambda b: b.update(facts=[]), "brief_not_read"),
])
def test_one_fault_keeps_the_whole_brief_out_and_says_why(figures: Figures, change, reason: str):
    assert reason in judged(figures, change)


def test_a_brief_may_propose_to_move_money_between_budgets(figures: Figures):
    """The owner on 25 Dec 2026 took back the "no" to such proposals."""
    assert judged(figures, lambda b: b["decisions"][0]["options"][0].update(title="Flytt penger fra skolen til omsorgen")) == []


@pytest.mark.parametrize("text, loose", [
    ("Fristen er 2. februar 2027, etter NOU 2026: 12.", []), ("Barn fra 6 til 15 år og folk over 80 år.", []), ("Planen for 2027–2030.", []),
    ("Det koster 2000 millioner.", ["2000"]), ("Det er 2026 innbyggere.", ["2026"]), ("Gjelden er 2030,5.", ["2030,5."]), ("Om 15 år.", ["15"]), ("Gebyret er 18 prosent høyere.", ["18"]),
    (f"Det er 1{NBSP}999 eldre.", ["1", "999"]), ("Det er {pop:80+:2040} eldre.", []),
])
def test_only_a_year_a_date_an_age_and_an_nou_may_be_typed(text: str, loose: list[str]):
    assert loose_digits(text) == loose


def test_an_amount_is_a_size_in_words_the_text_can_use():
    assert amount(-34_600) == f"35{NBSP}millioner kroner" and amount(11_312_000) == f"11,3{NBSP}milliarder kroner"


def test_the_brief_is_on_the_kommunes_own_answer_and_the_others_have_none(tmp_path: Path):
    build = with_briefs(tmp_path, held())
    assert [c["check"] for c in build.checks if not c["passed"]] == [] and build.notes["kommune_brief"]["shown"] == 1
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    body = get(api, "/v1/kommuner/0301")
    brief = body["data"]["brief"]
    assert brief["review_status"] == "unreviewed" and brief["generated_by"] == {"model": "Prøvemodell", "version": "1"} and brief["decisions"][0]["options"][1]["field"] == "Omsorg"
    assert modeltext.INPUT in [p["input"] for p in body["provenance"]]
    assert get(api, "/v1/kommuner/1820")["data"]["brief"] is None


def test_a_brief_changed_after_it_was_written_says_both_days(tmp_path: Path):
    """Issue #841: the same words for a kommune, the country, a role and a ministry."""
    build = with_briefs(tmp_path, {**held(), "edited_on": "2026-12-26"})
    assert [c["check"] for c in build.checks if not c["passed"]] == []
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    shown = get(api, "/v1/kommuner/0301")["data"]["brief"]
    assert (shown["written_on"], shown["edited_on"]) == ("2026-12-22", "2026-12-26") and shown["mark"] == "Oppsummert av KI (Prøvemodell 1, 22.12.2026), endret av KI 26.12.2026. Ikke validert."
    assert [marking_faults({**held(), "edited_on": day}) for day in ("2026-12-22", "2026-12-21", None, "2026-12-23")] == [["edited_on"]] * 3 + [[]]   # a change comes after the text


def test_a_brief_whose_figures_changed_goes_out_and_the_build_is_still_published(tmp_path: Path):
    build = with_briefs(tmp_path, {**held(), "figures_sha256": "0" * 64})
    assert [c["check"] for c in build.checks if not c["passed"]] == [] and build.rows("kommune_brief") == []
    assert build.notes["kommune_brief"]["refused"] == [{"region_code": "0301", "reasons": [f"figures_changed: {fingerprint(READ)}"]}]


def test_a_whole_float_is_the_same_figure_and_a_changed_figure_is_not():
    """Issue #1039: figures read back from the database are floats, and the build's are integers."""
    ints = {"key:net_interest:2025": 7, "key:free_reserve:2025": 0, "key:net_loan_debt:2025": 97, "pop:80+:2040": 90}
    assert fingerprint({name: float(value) for name, value in ints.items()}) == fingerprint(ints)
    for other in (8, 8.0, 7.1):
        assert fingerprint({**ints, "key:net_interest:2025": other}) != fingerprint(ints)
    # The build holds a quotient to one decimal as 12.0, and the checksums in the drafts were made of that.
    assert fingerprint({"per80:2026": 12}) == fingerprint({"per80:2026": 12.0}) == hashlib.sha256(b"per80:2026=12.0").hexdigest()
    assert fingerprint({"per80:2026": 12.0}) != fingerprint({"per80:2026": 12.1})
    assert fingerprint({"key:net_interest:2025": 7.0}) == hashlib.sha256(b"key:net_interest:2025=7").hexdigest()


def test_a_per80_without_a_value_is_named_in_the_error():
    with pytest.raises(ValueError, match="no value for per80:2026"):
        fingerprint({"per80:2026": None, "pop:80+:2040": 90})


def test_a_brief_is_not_judged_as_a_text_on_law_and_the_other_way_round(tmp_path: Path):
    build = with_briefs(tmp_path, held())
    assert build.notes["model_text"]["drafts"] == 1 + len(REASONS) and build.notes["kommune_brief"]["briefs"] == 1


def test_a_build_without_the_kommunes_figures_shows_no_brief_and_says_so(tmp_path: Path):
    path = tmp_path / "drafts.jsonl"
    path.write_text(json.dumps(held()) + "\n", "utf-8")
    build = Build([Input(name=modeltext.INPUT, path=str(path), source="prøve", licence="Apache-2.0", licence_verified=False, attribution="Prøve")])
    step.run(build, {})
    assert "kommune_brief" not in build.tables and build.notes["kommune_brief"]["refused"] == [{"region_code": "0301", "reasons": ["kommune_figures_not_in_build"]}]
    assert [c for c in build.checks if not c["passed"]] == []


@pytest.mark.parametrize("field, value", [("review_status", "reviewed"), ("generated_by", {"model": "Prøvemodell"}), ("written_on", "i går")])
def test_a_brief_that_is_not_marked_as_ai_stops_the_build(tmp_path: Path, field: str, value):
    build = with_briefs(tmp_path, {**held(), field: value})
    said, *guard = [c["check"] for c in build.checks if not c["passed"]]
    assert said == "kommune brief: every brief names its model and version, its day and review_status unreviewed"
    assert guard == ([] if field == "review_status" else ["model text: every line and every row made by a model has the model's version, and the day in a field of its own"])


def test_the_briefs_in_the_repository_keep_to_the_rules_that_need_no_figures():
    """Whether their figures are still SSB's is known only in a build with SSB's data; everything else is known here."""
    class Any:
        def of(self, name: str, code: str) -> Figure:
            return Figure(0, "0", "", "14746", "")

    briefs = [d for d in map(json.loads, DRAFTS.read_text("utf-8").splitlines()) if d["kind"] == "kommune_brief"]
    assert len({b["region_code"] for b in briefs}) == len({b["id"] for b in briefs}) == len(briefs) > 0
    for brief in briefs:
        assert brief["kind"] == "kommune_brief" and marking_faults(brief) == []
        assert [r for r in check(brief, Any())[1] if not r.startswith("figures_changed")] == [], brief["region_code"]
        assert all(name in brief["facts"] or ":" in name for name in fact_ids(brief))   # an outside fact that is missing would pass as a figure above
        assert all(s["url"].startswith("https://") and "lovdata.no" not in s["url"] for s in brief["sources"].values())


def test_a_sheet_that_stands_for_a_decision_names_one_the_summary_has():
    """The page leaves the summary's decision out when a sheet is about the same (`instead_of`); a title written anew would show both (issue #779)."""
    drafts = [json.loads(line) for line in DRAFTS.read_text("utf-8").splitlines()]
    titles = {b["region_code"]: [d["title"] for d in b["decisions"]] for b in drafts if b["kind"] == "kommune_brief"}
    named = [(s["region_code"], s["instead_of"]) for s in drafts if s["kind"] == "decision_sheet" and s["instead_of"]]
    assert named and [n for n in named if n[1] not in titles.get(n[0], [])] == []


def test_the_drafts_reach_a_build_only_through_the_option():
    """No code names the file: a build that is not given --model-drafts has no text of a model's (decided on PR #427)."""
    for path in (ROOT / "core" / "publish").rglob("*.py"):
        assert DRAFTS.name not in path.read_text("utf-8"), path


def test_a_sum_names_the_kommuner_it_adds_together_so_that_a_reader_can_do_it_again(figures: Figures):
    """QA's review of PR #475: "6 kommuner lagt sammen" did not say which six, and a proposal called them something they are not."""
    both = figures.of("sum:80+:2040:0301,1820", "0301")
    assert both.value == figures.of("pop:80+:2040", "0301").value + figures.of("pop:80+:2040", "1820").value
    assert both.statement.startswith("Innbyggere 80 år og eldre i 2040, Oslo og Alstahaug lagt sammen, etter SSBs framskriving: ")


def test_figures_told_in_words_are_of_the_briefs_own_kommune_and_the_table_the_fact_leads_to(figures: Figures):   # issue #668
    def told(region: str):
        def change(brief: dict) -> None:
            brief["sources"][brief["facts"]["bygg"]["source"]]["url"] = "https://www.ssb.no/statbank/table/11789"
            brief["facts"]["bygg"]["ssb"] = {"contents": ["KOSaarsgebyravlo0000"], "regions": [region, "EAK"], "years": ["2025"]}
        return change
    assert "figures_not_named: bygg" in judged(figures, told("9999"))
    assert "figures_not_named: bygg" not in judged(figures, told(held()["region_code"]))


def test_no_kommunes_summary_tells_a_projection_as_what_will_happen():
    """A figure of the years ahead is what SSB expects, and the sentence that holds it says so (issue #635)."""
    drafts = Path(__file__).resolve().parents[1] / "core/publish/drafts/model_drafts.jsonl"
    briefs = [d for d in map(json.loads, drafts.read_text("utf-8").splitlines()) if d["kind"] == "kommune_brief"]
    assert len(briefs) >= 9

    def sentences(part):
        if isinstance(part, str):
            yield from re.split(r"(?<=[.?!])\s+(?=[A-ZÆØÅ])", part)
        elif isinstance(part, dict):
            for key, value in part.items():
                if key not in ("facts", "sources"):
                    yield from sentences(value)
        elif isinstance(part, list):
            for value in part:
                yield from sentences(value)

    ahead = [(b["region_code"], s) for b in briefs for s in sentences(b) if re.search(r"\{(pop|per80|diff|sum|omsorg|skole):[^}]*20[345]0", s)]
    expected = re.compile("SSB|vente|framskriv")   # also a sum of money: how many it is for is a projection
    told = [row for row in ahead if not expected.search(row[1])]
    # A claim about the years ahead without a figure in braces. The words are few, so a person still has to read the titles.
    unsaid = [(b["region_code"], s) for b in briefs for s in sentences(b)
              if re.search(r"\b(blir|vil|kommer til å|dobles|faller|vokser)\b", s) and re.search(r"\b20[3-9]\d\b", re.sub(r"\{[^}]*\}", "", s)) and not expected.search(s)]
    assert ahead and not told and not unsaid


PROPOSAL = {"read": "formannskapets forslag til budsjett", "dated": "2026-12-03"}


def test_a_brief_can_say_that_the_councils_own_decision_could_not_be_read(figures: Figures):   # issue #635
    assert check(held(), figures)[0]["council_unread"] is None
    for told in (PROPOSAL, {**PROPOSAL, "dated": None}, {"read": None, "dated": None}):
        row, reasons = check({**held(), "council_unread": told}, figures)
        assert reasons == [] and row["council_unread"] == told


@pytest.mark.parametrize("told", [True, {}, {"read": "et forslag til budsjett"}, {"read": "", "dated": None}, {**PROPOSAL, "dated": "3. desember"}, {"read": None, "dated": "2026-12-03"},
                                  {**PROPOSAL, "read": "et forslag med et kutt på 12 millioner"}, {**PROPOSAL, "more": 1}])
def test_a_brief_that_tells_it_in_another_form_is_refused(figures: Figures, told):
    assert check({**held(), "council_unread": told}, figures) == (None, ["council_unread_not_told"])


@pytest.mark.parametrize("title, written_on, named", [
    ("Budsjett 2027 og økonomiplan 2027–2030, vedtatt utgave", "2026-12-25", True), ("Økonomiplan 2027–2030, kommunestyrets vedtak", "2026-12-25", True),
    ("Kommunestyret har vedteke budsjett og økonomiplan for 2027–2030", "2026-12-25", True), ("Møteprotokoll, kommunestyret 8. desember 2026", "2026-12-25", True),
    ("Vedtatt budsjett 2027", "2027-06-01", True), ("Vedtatt budsjett 2027", "2027-11-20", False),
    ("Økonomiplan 2027–2029 og årsbudsjett 2026, vedtatt 11. desember 2025", "2026-12-25", False),   # issue #779: a year old, and it names 2027
    ("Kommunedirektørens forslag til budsjett 2027 og økonomiplan 2027–2030", "2026-12-25", False), ("Budsjett 2027, formannskapets vedtak", "2026-12-25", False),
    ("Budsjett 2027: Hovedtallene i budsjettet", "2026-12-25", False), ("Møteprotokoll, kommunestyret 11. desember 2025", "2026-12-25", False),
    ("Budsjett 2027 – til vedtak i kommunestyret", "2026-12-26", False), ("Budsjett 2027, kommunedirektørens budsjett, til vedtak", "2026-12-26", False),   # QA on #789: a proposal that speaks of the decision to come
    ("Kommunedirektørens budsjett 2027 – vedtak skjer 10. desember", "2026-12-26", False), ("Rådmannens budsjett 2027 og plan for vedtak", "2026-12-26", False),
    ("Budsjett 2027 vedtakes 10. desember", "2026-12-26", False), ("Budsjett 2027 – vedtakast i desember", "2026-12-26", False),
    ("Budsjett 2027 vert vedteke 10. desember", "2026-12-26", False), ("Budsjett 2027 – forventet vedtak 12. desember", "2026-12-26", False),
    ("Vedtatt kommuneplan 2027–2039", "2026-12-26", False), ("Vedtatt boligsosial handlingsplan 2027–2030", "2026-12-26", False),   # a plan, and not the budget
    ("Budsjettvedtak 2027", "2026-12-26", True), ("Vedtatt økonomi- og handlingsplan 2027–2030", "2026-12-26", True), ("Møtebok kommunestyret 10. desember 2026", "2026-12-26", True),
    ("Protokoll Kommunestyre 10.12.2026", "2026-12-26", True), ("Protokoll Kommunestyre 10.09.2026", "2026-12-26", False)])
def test_what_title_names_the_councils_decision(title, written_on, named):
    assert names_council_decision(title, written_on) is named


def test_a_brief_on_an_older_budget_or_a_proposal_is_refused_unless_it_says_so(figures: Figures):   # issue #779
    brief = held()
    brief["sources"]["plan"]["title"] = "Økonomiplan 2027–2029 og årsbudsjett 2026, vedtatt 11. desember 2025"
    assert check(brief, figures) == (None, ["council_decision_not_named"])
    assert check({**brief, "council_unread": PROPOSAL}, figures)[1] == []


@needs_node
@pytest.mark.parametrize("told, words", [
    (PROPOSAL, "Vi fikk ikke lest kommunestyrets eget vedtak om budsjettet for 2027. KI har i stedet lest formannskapets forslag til budsjett, datert 3.12.2026. Det som står om budsjettet her, er forslag, og kan være endret."),
    ({"read": None, "dated": None}, "Vi fikk ikke lest kommunestyrets eget vedtak om budsjettet for 2027. KI har heller ikke lest noe forslag til budsjett for 2027.")])
def test_the_page_says_it_beside_the_text_and_the_plain_page_says_the_same(figures: Figures, told, words):
    row = check({**held(), "council_unread": told}, figures)[0]
    drawn = render('(b => brief.draw(b, "Prøvestad", "2026-12-26"))', {"__args": [row]})
    assert [" ".join(text(p).split()) for p in find(drawn, "p") if p["attrs"].get("id") == "k-ki-vedtak"] == [words] and words in drawn["attrs"]["data-short"]
    assert plainpages._council_unread(told) == words
    class Pages:
        def web(self, address: str, words: str) -> str:
            return words
    body = " ".join(plainpages._brief(Pages(), row, "Prøvestad"))
    assert body.index("Litt flere eldre, og et bygg som koster mye") < body.index("Vi fikk ikke lest") < body.index("innbyggere over 80 år i dag")   # under the headline, as in the app
    assert "kommunestyrets eget vedtak" not in text(render('(b => brief.draw(b, "Prøvestad", "2026-12-26"))', {"__args": [{**row, "council_unread": None}]}))


def test_a_text_with_ssbs_figure_for_the_oldest_says_80_years_and_older():
    """Issue #1099: SSB's group is «80 år og eldre», so a text that the build fills with its figure does not say «over 80 år»."""
    def texts(part):
        if isinstance(part, str):
            yield part
        else:
            for v in part.values() if isinstance(part, dict) else part if isinstance(part, list) else ():
                yield from texts(v)

    wrong = [t for line in DRAFTS.read_text("utf-8").splitlines() if line for t in texts(json.loads(line))
             if re.search(r"\{(pop:80\+|per80|sum:80\+|diff:80\+|omsorg:)", t) and re.search(r"\bover 80\b", t)]
    assert wrong == []


def _texts(part):
    if isinstance(part, str):
        yield part
    else:
        for v in part.values() if isinstance(part, dict) else part if isinstance(part, list) else ():
            yield from _texts(v)


# «over 80 prosent», «over 80 millioner» and the like are about amounts, not ages
_OVER_80 = re.compile(r"\bover 80\b(?! ?(?:%|prosent|millioner|milliarder|kroner|km))")


def test_a_sheet_not_yet_added_says_80_years_and_older():
    """Issue #1099: the sheets become summaries. ``own_facts`` are left out: they give the kommune's own words, which may be «over 80»."""
    wrong = [(path.name, t) for path in sorted((Path(__file__).resolve().parents[1] / "scripts" / "kommune_briefs" / "drafts").glob("*.json"))
             for key, part in json.loads(path.read_text("utf-8")).items() if key != "own_facts" for t in _texts(part) if _OVER_80.search(t)]
    assert wrong == []


def test_the_page_text_says_80_years_and_older():
    """Issue #1099: the pages show SSB's group, «80 år og eldre». The English words are found by the Norwegian ones, so they are read too."""
    site = Path(__file__).resolve().parents[1] / "site"
    files = [*(site / "portal" / "src").glob("*.js"), *(site / "tvilling" / "src").glob("*.js"), site / "tvilling" / "en" / "words.json"]
    wrong = [(path.name, line.strip()[:120]) for path in sorted(files) for line in path.read_text("utf-8").splitlines() if _OVER_80.search(line)]
    assert wrong == []


def test_no_brief_in_the_repository_holds_an_e_mail_address():
    """The privacy check stops the whole data build for one. A quote is cut before the address."""
    from ogl_publish.privacy import _EMAIL
    rows = [json.loads(line) for line in DRAFTS.read_text("utf-8").splitlines() if '"kommune_brief"' in line]
    assert rows and [r["id"] for r in rows if _EMAIL.search(json.dumps(r, ensure_ascii=False))] == []
