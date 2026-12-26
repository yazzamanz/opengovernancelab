"""Decision sheets a model wrote (issue #464): the format, the gate, the route and the export file. The law and the figures are hand-made."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from ogl_publish import decisionsheet
from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.build import Build, Input
from ogl_publish.decisionsheet import POINTS, fingerprint, form_faults, loose_digits, sections_fingerprint, typed_figures, written
from ogl_publish.export import export
from ogl_publish.steps import decisionsheet as step
from ogl_publish.steps import modeltext, servicecosts
from ogl_publish.store import load

import test_model_text_gate as gate
from test_model_text_gate import S1, draft, law_build
from test_portal_reader import NODE, run_reader
from test_publish import get, make_build

LINE = {"id": "cost:care", "group_id": "group:age:80+", "functions": ["253", "261"], "users_table": "11642", "users_year": "2025", "year": "2025", "residents_year": "2026"}
NET = {"table": "service_area_cost_kommune", "key": {"cost_id": "cost:care", "region_code": "4032"}, "column": "net"}


def say(text: str, *facts: str, kind: str = "analyse") -> dict:
    return {"kind": kind, "text": text, "facts": list(facts or ("duty",))}


def option(title: str, field: str | None, **more) -> dict:
    points = {p: say("Dette er vurdert.") for p in POINTS} | {"staff": None}
    return {"title": title, "field": field, "what": say("Slik blir det.", kind="forslag" if field else "analyse"), "points": points,
            "weakest_point": {"point": "staff", "why": None}, "against": say("Noen taper på det."), **more}


def sheet(**more) -> dict:
    return {
        "id": "care-4032", "kind": "decision_sheet", "region_code": "4032", "service_area_id": None, "written_on": "2026-12-22",
        "generated_by": {"model": "testmodell", "version": "1"}, "review_status": "unreviewed",
        "question": "Hvordan skal kommunen prøve leker?", "instead_of": None, "headline": say("Prøvingen koster {net} i dag.", "net"),
        "who_decides": say("Kommunen avgjør.", kind="fakta"), "decide_by": {"date": None, "statement": say("Før neste budsjett.", "plan", kind="fakta")},
        "why_now": [say("Etter prøveloven § 1 skal kommunen sikre prøving.", kind="fakta"), say("Planen sier «vi går tom for folk».", "plan", kind="fakta")],
        "as_today": option("Som i dag", None), "options": [option("Del med naboen", "Samarbeid"), option("Lær opp egne", "Arbeid")],
        "unknowns": [{"unknown": "Hvor mange leker som kommer.", "would_change": "Om det haster."}],
        "facts": {
            "duty": {"from": "section", "statement": "Kommunen skal sikre prøving.",
                     "citations": [{"citation": "prøveloven § 1", "quote": "Kommunen skal sikre prøving av leker.", "role": "must"}]},
            "net": {"from": "build", "statement": "Netto driftsutgifter: {value}.", **NET},
            "plan": {"from": "source", "statement": "Kommunen skriver at den mangler folk.", "publisher": "Testkommunen", "title": "Plan", "url": "https://example.org/plan", "read_on": "2026-12-22",
                     "passages": ["Vi går tom for folk før vi går tom for penger i 2030."]},
        },
        "sections_sha256": sections_fingerprint({S1: {"text": "Kommunen skal sikre prøving av leker. Prøving er gratis."}}), "figures_sha256": fingerprint({"net": 12345}), **more}


def build_with(tmp_path: Path, *sheets: dict, net: int = 12345) -> Build:
    build = law_build(tmp_path)
    lines = tmp_path / "drafts.jsonl"
    lines.write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sheets), "utf-8")
    build.inputs.append(Input(name=modeltext.INPUT, path=str(lines), source="drafts", licence=None, licence_verified=False, attribution=""))
    build.inputs.append(Input(name=servicecosts.COSTS, path=str(lines), source="ssb-kostra", licence=None, licence_verified=False, attribution=""))
    build.input_sha256 |= {modeltext.INPUT: "0" * 64, servicecosts.COSTS: "0" * 64}
    row = {c.name: None for c in servicecosts.SERVICE_AREA_COST_KOMMUNE.columns} | NET["key"] | {"service_area_id": "a", "region_name": "Test", "gross": 20000, "net": net}
    build.tables |= {t.name: t for t in (servicecosts.SERVICE_AREA_COST, servicecosts.SERVICE_AREA_COST_KOMMUNE)}
    build._rows |= {"service_area_cost": [LINE], "service_area_cost_kommune": [row]}
    modeltext.run(build, {})
    step.run(build, {})
    modeltext.guard(build, {})
    return build


def failed(build: Build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def changed(change) -> dict:
    made = copy.deepcopy(sheet())
    change(made)
    return made


# --- a sheet that holds -----------------------------------------------------------------------------------------------

def test_a_sheet_may_propose_to_move_money_between_budgets(tmp_path: Path):
    """The owner on 25 Dec 2026 took back the "no" to such proposals."""
    build = build_with(tmp_path, changed(lambda s: s["options"][0]["what"].update(text="Flytt pengene fra skolen til omsorgen.")))
    assert failed(build) == [] and len(build.rows("decision_sheet")) == 1


def test_a_sheet_is_a_row_with_its_figures_sections_and_mark(tmp_path: Path):
    build = build_with(tmp_path, sheet(), draft())
    assert failed(build) == []
    (row,) = build.rows("decision_sheet")
    assert len(build.rows("model_text")) == 1, "the other drafts still go to their own gate"
    assert row["headline"]["text"] == "Prøvingen koster 12,3\u00a0millioner kroner i dag."
    assert row["mark"] == "Forslag fra KI (testmodell 1, 22.12.2026). Ikke validert." and row["review_status"] == "unreviewed"
    facts = {f["id"]: f for f in row["facts"]}
    assert facts["net"]["figure"] == {**NET, "value": 12345, "unit": "1000 kr", "period": "2025"} and facts["net"]["url"].endswith("/12367")
    assert [p["value"] for p in facts["net"]["exact"]] == [12345] and facts["plan"]["exact"] == facts["duty"]["exact"] == [], "issue #582"
    assert [(s["number"], s["role"]) for s in facts["duty"]["sections"]] == [("1", "must")] and facts["duty"]["publisher"] == "Lovdata"
    assert facts["plan"]["read_on"] == "2026-12-22"
    assert [tuple(o["points"]) for o in (row["as_today"], *row["options"])] == [POINTS] * 3 and row["as_today"]["points"]["staff"] is None
    assert build.notes["decision_sheet"]["shown"] == 1


def test_the_sources_own_words_go_through_as_they_are(tmp_path: Path):   # issue #583
    (row,) = build_with(tmp_path, sheet()).rows("decision_sheet")
    assert {f["id"]: f["passages"] for f in row["facts"]} == {**{f["id"]: [] for f in row["facts"]}, "plan": ["Vi går tom for folk før vi går tom for penger i 2030."]}


@pytest.mark.parametrize("passages", [None, "Vi går tom for folk.", ["Kort."], ["x" * 701], ["Vi går tom for folk … før pengene."], ["Vi går tom  for folk i kommunen."], ["Vi går tom for folk i kommunen."] * 4, [7]])
def test_a_passage_that_is_cut_or_not_a_passage_stops_the_build(tmp_path: Path, passages):
    build = build_with(tmp_path, changed(lambda s: s["facts"]["plan"].update(passages=passages)))
    assert failed(build) and build.rows("decision_sheet") == []


def test_who_decides_and_by_when_may_be_unknown(tmp_path: Path):
    build = build_with(tmp_path, sheet(who_decides=None, decide_by=None))
    assert failed(build) == [] and build.rows("decision_sheet")[0]["who_decides"] is None


# --- a sheet that is wrong in itself stops the build --------------------------------------------------------------------

def _lacks_a_point(s):
    del s["options"][1]["points"]["risk"]


@pytest.mark.parametrize("rule, change", [
    ("points", _lacks_a_point),
    ("points", lambda s: s["as_today"]["points"].update(joy=say("Mer."))),
    ("cites_nothing", lambda s: s["options"][0]["points"]["cost"].update(facts=[])),
    ("cites_nothing", lambda s: s["options"][0]["against"].update(facts=["nobody"])),
    ("cites_nothing", lambda s: s["who_decides"].update(facts=[])),
    ("cites_nothing", lambda s: s["facts"]["plan"].update(url="")),
    ("cites_nothing", lambda s: s["facts"]["duty"].update(citations=[])),
    ("no_section", lambda s: s["options"][0]["points"]["law"].update(facts=["plan"])),
    ("weakest_point", lambda s: s["options"][0]["weakest_point"].update(point="best")),
    ("weakest_point", lambda s: s["options"][0]["weakest_point"].update(point="cost", why=say("Dyrt."))),   # staff is not assessed
    ("weakest_point", lambda s: (s["options"][0]["points"].update(staff=say("Nok folk.")), s["options"][0]["weakest_point"].update(point="cost"))),
    ("options", lambda s: s["options"].pop()),
    ("options", lambda s: s["options"][1].update(field="samarbeid")),
    ("form", lambda s: s["options"][0].update(score=7)),
    ("form", lambda s: s.update(best="Del med naboen")),
    ("form", lambda s: s.pop("as_today")),
    ("form", lambda s: s["options"][0]["what"].update(kind="fakta")),   # a course is a proposal, never a fact
    ("form", lambda s: s["headline"].update(text="x" * 201)),
    ("form", lambda s: s["facts"]["duty"]["citations"][0].pop("role")),
    ("form", lambda s: s["facts"]["net"].update(column="region_name")),
    ("form", lambda s: s["facts"]["net"].update(value=12345)),
    ("form", lambda s: s["why_now"][0].update(text="Det koster {net}.")),   # the figure is not among its facts
    ("form", lambda s: s["decide_by"].update(date="snart")),
    ("form", lambda s: s.update(figures_sha256=None)),
    ("form", lambda s: s.update(sections_sha256=None)),
    ("form", lambda s: s["options"][0]["what"].update(text="Dette er det beste valget.")),
    ("form", lambda s: s["why_now"][0].update(text="Vi anbefaler å dele med naboen.")),   # a fact that rests on a section
    ("form", lambda s: s["facts"]["duty"].update(statement="Loven gjør det best å dele.")),
    ("figure_typed_in", lambda s: s["options"][0]["against"].update(text="Førti prosent av to tusen brukere må flytte, dobbelt så mange som før.")),
    ("figure_typed_in", lambda s: s["unknowns"][0].update(unknown="Om halvparten flytter.")),
    ("figure_typed_in", lambda s: s["facts"]["plan"].update(statement="Kommunen skriver at tre av fire slutter.")),
    ("form", lambda s: s["options"][0].update(title="Anbefalt: del med naboen")),
    ("form", lambda s: (s["facts"]["net"].update(column="net_kroner_per_resident"), s["why_now"][0].update(facts=["net"]))),   # worked out, so no fact
    ("figure_typed_in", lambda s: s["why_now"][0].update(text="Det koster 12 millioner.")),
    ("figure_typed_in", lambda s: s["facts"]["plan"].update(statement="Kommunen mangler 40 prosent.")),
    ("figure_typed_in", lambda s: s.update(question="Skal vi kutte 5 prosent?")),
    ("marking", lambda s: s.pop("generated_by")),
    ("marking", lambda s: s.update(review_status="reviewed")),
])
def test_a_sheet_that_breaks_the_format_fails_a_hard_check(tmp_path: Path, rule: str, change):
    made = changed(change)
    assert rule in {r for r, _ in form_faults(made)}
    build = build_with(tmp_path, made)
    assert f"decision sheet: {step.RULES[rule]}" in failed(build) and build.rows("decision_sheet") == []


@pytest.mark.parametrize("change", [
    lambda s: s.update(facts=[]), lambda s: s.update(options="x"), lambda s: s["options"].append(None), lambda s: s["facts"].update(net=None),
    lambda s: s["facts"]["net"].update(table=["x"]), lambda s: s["facts"]["net"].update({"from": ["x"]}), lambda s: s["options"][0].update(points=[]),
    lambda s: s["options"][0]["points"].update(law="x"), lambda s: s["options"][0].update(weakest_point={"point": ["law"], "why": None}),
    lambda s: s.update(headline=None), lambda s: s.update(decide_by="snart"), lambda s: s["facts"]["duty"].update(citations=["§ 1"]), lambda s: s.update(why_now=[1, 2]),
])
def test_a_sheet_of_the_wrong_shape_is_a_fault_and_no_crash(change):
    assert form_faults(changed(change))


# --- a sheet that no longer fits tonight's data is left out, and the build goes on --------------------------------------

@pytest.mark.parametrize("reason, change", [
    ("section_not_in_build", lambda s: s["facts"]["duty"].update(citations=[{"citation": "prøveloven § 99", "role": None}])),
    ("section_repealed", lambda s: s["facts"]["duty"].update(citations=[{"citation": "prøveloven § 3", "role": None}])),
    ("quote_not_in_section", lambda s: s["facts"]["duty"]["citations"][0].update(quote="Kommunen kan prøve.")),
    ("figure_not_in_build", lambda s: s["facts"]["net"]["key"].update(region_code="9999")),
    ("not_the_key_of_the_table", lambda s: s["facts"]["net"].update(key={"region_code": "4032"})),
    ("names_a_law_it_does_not_cite", lambda s: s["options"][0]["against"].update(text="Delingsloven stopper det.")),
    ("names_a_section_it_does_not_cite", lambda s: s["options"][0].update(title="Etter prøveloven § 2")),
    ("service_area_not_in_build", lambda s: s.update(service_area_id="service-area:x")),
])
def test_a_sheet_that_no_longer_fits_is_left_out_with_the_reason(tmp_path: Path, reason: str, change):
    build = build_with(tmp_path, changed(change))
    assert failed(build) == [] and build.rows("decision_sheet") == []
    (left_out,) = build.notes["decision_sheet"]["refused"]
    assert left_out["id"] == "care-4032" and any(r.startswith(reason) for r in left_out["reasons"]), left_out


def test_a_sheet_goes_out_when_its_figure_has_changed(tmp_path: Path):
    build = build_with(tmp_path, sheet(), net=12346)
    assert failed(build) == [] and build.notes["decision_sheet"]["refused"][0]["reasons"] == [f"figures_changed: {fingerprint({'net': 12346})}"]


@pytest.mark.parametrize("quoted", [True, False])
def test_a_sheet_goes_out_when_a_cited_section_is_worded_in_another_way(tmp_path: Path, monkeypatch, quoted: bool):
    made = sheet()
    if not quoted:
        del made["facts"]["duty"]["citations"][0]["quote"]
    assert failed(build_with(tmp_path, made)) == []
    law = gate.graph()
    for node in law["nodes"]:   # a word outside the quote changes
        if node.get("text") == "Prøving er gratis.":
            node["text"] = "Prøving koster penger."
    monkeypatch.setattr(gate, "graph", lambda: law)
    build = build_with(tmp_path, made)
    assert failed(build) == [] and build.rows("decision_sheet") == []
    assert build.notes["decision_sheet"]["refused"][0]["reasons"][0].startswith("sections_changed: ")


def test_two_sheets_with_one_id_stop_the_build(tmp_path: Path):
    assert failed(build_with(tmp_path, sheet(), sheet())) == ["decision sheet: no sheet is there twice"]


@pytest.mark.parametrize("text", [
    "ti prosent", "tre av fire", "en av tretti", "halvparten", "en tredjedel", "to femdeler", "tjueto", "flere hundre", "ti brukere", "tre ganger så mye", "fordoblet", "to millioner",
    "hver tredje", "fire sykepleiere", "fire måneder",   # QA's own, from issue #506
    # and what the same rule stops, whatever is counted
    "hver tredje innbygger", "Hvert fjerde barn", "annenhver helg", "hver tjuende", "fire nye sykepleiere", "de neste fire årene", "to dyre tjenester samtidig", "sju lærere", "to av kommunene",
    "to til", "Behovet er tolv.", "en fireårig avtale", "tremånedersfrist", "én sykepleier", "ett år", "en måned", "et par stillinger", "noen titalls ansatte", "minst to", "to trefjerdedeler", "trefjerdedelen",
])
def test_a_figure_in_words_is_a_figure_whatever_it_counts(text: str):
    assert typed_figures(text) and ("figure_typed_in", "options[0].against") in form_faults(changed(lambda s: s["options"][0]["against"].update(text=f"Det gjelder {text}.")))


def test_the_courses_of_the_sheet_may_be_counted_and_an_article_is_no_figure():
    for text in ("de to valgene", "tre ulike alternativer", "en av kommunene", "én av kommunene", "en fordel for bydelen", "andelen", "en del av jobben", "sett under ett", "ett og samme sted", "ventelisten",
                 "betenkelig", "{net} mer", "hverandre", "hver eneste dag", "en tredje vei", "andre ledd", "tiltak", "fremtid", "for første gang"):
        assert not typed_figures(text), text


@pytest.mark.parametrize("text", [
    "Kommunen bør velge dette", "Det lønner seg å dele", "Det er klokest å vente", "Dette er mest gunstig for kommunen", "Å dele er overlegen de andre",   # QA's own, from issue #506
    # QA's own, from the review of #509
    "Valg B koster minst", "Valg B gir minst risiko", "Valg B er minst krevende", "Valg A har lavest kostnad", "Valg B er klart bedre", "Valg B er bedre", "Valg B er mye verre", "Valg B er langt dårligere",
    "Valg B gir mindre risiko enn A", "Valg B gir mer trygg hverdag enn A", "Valg C gir lavere kostnad enn B", "Valg B gir færre klager enn A", "Valg B gir flere plasser enn A", "Valg B gir større faglig miljø enn A", "Valg B gir bedre hjelp enn A",
    "Det foretrukne valget er å dele", "Det er fornuftig å dele", "Det er hensiktsmessig å dele", "Det er ønskelig å dele",
    # superlatives and comparisons between courses, by their form
    "Valg B har størst risiko", "Valg B er verre enn A", "Valg B har den minste risikoen", "Valg B koster mest",
    "Dette er tryggest", "Den billigste veien er å vente", "Det rimeligste er å dele", "Dette er mest effektivt", "Det mest bærekraftige er å vente", "Det er tryggere enn å dele",
    "Det er mer robust enn å dele", "Det er mindre risikabelt enn å dele", "Det er bedre enn å dele", "Dette er det verste valget", "Det gir størst nytte",
    # and the words that recommend without comparing
    "Kommunen burde dele", "Velg å dele", "Det har lønt seg", "Det lønte seg", "Det er lønnsomt", "Deling er å foretrekke", "Vi foretrekker deling", "Vi tilrår deling", "Det er fordelaktig", "Det er klokt å dele",
    "Det er lurt å dele", "Dette peker seg ut", "Det er optimalt", "Det er en god løsning", "Det er den ideelle løsningen", "Det er ideelt", "Det er riktig valg", "Dette er førstevalget",
])
def test_words_that_recommend_or_rank_stop_the_sheet_wherever_they_stand(text: str):
    fault = "sets one option above the others"
    for change in (lambda s: s["options"][0]["against"].update(text=f"{text}."), lambda s: s["options"][0].update(title=text), lambda s: s["unknowns"][0].update(unknown=f"{text}."),
                   lambda s: s["why_now"][0].update(text=f"{text}."), lambda s: s["facts"]["duty"].update(statement=f"{text}.")):
        assert any(rule == "form" and fault in where for rule, where in form_faults(changed(change))), text
    assert form_faults(changed(lambda s: s["why_now"][1].update(text=f"Planen sier dette: {text}."))) == []   # told as a fact, from the source that says so


def test_words_that_only_look_like_a_ranking_may_stand():
    for text in ("Det blir flere eldre enn i dag", "Det gir lavere kostnad enn i dag", "Det kommer færre klager enn før", "Færre enn ventet trenger plass", "Det finnes andre veier enn dette", "Tjenesten koster mer enn i dag", "Det blir dyrere enn i dag", "Det blir tryggere enn før", "Andelen er høyere enn hos naboen", "De fleste bor hjemme", "Mest mulig hjelp hjemme",
                 "De nærmeste årene", "Senest 1. januar 2027", "Hjemmetjeneste og helsetjeneste", "Kommunen velger selv", "De eldste trenger mest hjelp", "En klokke i døra",
                 "Den eneste skolen i vest", "Det kan bli en løsning", "Kravet er lovfestet", "Avtaler med ideelle og private", "Neste år",
                 "Det blir bedre enn i dag", "Det blir klart bedre enn i dag", "Det gir mindre risiko enn i dag", "Det krever mer tid enn før", "Kravet er minst {net}", "Minst mulig ventetid", "De minste barna", "Huset i nordvest",
                 "Det er ett av valgene", "Etter § 3-2 i loven", "Slik var det i 2012", "Tilbudet gjelder barn 6 til 16 år", "De to valgene"):
        assert form_faults(changed(lambda s, text=text: s["options"][0]["against"].update(text=f"{text}.", facts=["duty", "net"]))) == [], text


def test_a_fact_may_tell_what_an_outside_source_recommends():
    assert form_faults(changed(lambda s: s["why_now"][1].update(text="Planen anbefaler å dele med naboen."))) == []
    assert form_faults(changed(lambda s: s["options"][0]["against"].update(text="Det blir bedre enn i dag, og tjenesten skal være best mulig."))) == []


def test_every_figure_a_sheet_may_name_is_a_column_of_its_table():
    tables = {t.name: t for t in servicecosts.TABLES}
    for name, kinds in decisionsheet.FIGURES.items():
        assert all(tables[name].column(c).type in ("integer", "real") for kind in kinds for c in kind.columns)


def test_digits_that_are_no_figure_may_stand():
    for year in ("Slik er det i 2040.", "Tallene for 2025 og 2026 er like", "Planen gjelder fra 2026–2030.", "Mer i 2040 enn i dag", "Fram til 2030 og 2040, da", "I 2030 vil flere trenge plass", "Innbyggere over 80 år", "1. januar 2027"):
        assert not loose_digits(year), year
    for count in ("2000 brukere", "I 2030 vil 2000 brukere trenge plass", "Det krever 2040 timer i uka", "2040 timer", "2010 sykehjemsplasser", "for 2000 brukere", "fra 2000 plasser", "Behovet er 2040.", "nr. 40", "§ 12345", "under 10 år", "3 til 5 år", "i 2040 prosent"):
        assert loose_digits(count), count
    assert not loose_digits("Fra 1. august 2027, etter § 3-2 a og LOV-2011-06-24-30 § 3-1, for dem over 80 år og dem på 80 år og eldre, sier NOU 2026: 12.")
    assert loose_digits("2027 innbyggere") and loose_digits("§ 3-1 gir 40 plasser") == ["40"]
    assert (written(1_234_567, "1000 kr"), written(-1500, "1000 kr"), written(1234, "kr"), written(1234, "innbyggere")) == \
        ("1,2\u00a0milliarder kroner", "−1,5\u00a0millioner kroner", "1\u00a0234\u00a0kroner", "1\u00a0234")


# --- the route, the file and the page's reader ------------------------------------------------------------------------

@pytest.fixture()
def served(tmp_path: Path) -> tuple[Path, Api]:
    """The build of test_publish, with one sheet beside its other tables."""
    row = build_with(tmp_path, sheet()).rows("decision_sheet")[0]
    (tmp_path / "whole").mkdir()
    build = make_build(tmp_path / "whole")
    build.add(step.replace(step.DECISION_SHEET, sources=("law_graph",)), [row])
    build.notes["decision_sheet"] = {"refused": [{"id": "old", "region_code": "4032", "service_area_id": None, "reasons": ["figures_changed: abc"]}]}
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    return tmp_path / "dist", Api(database)


def test_the_route_and_the_file_give_the_same_sheets(served):
    folder, api = served
    body = get(api, "/v1/decision-sheets")
    assert body["statements"]["review_status"] == "unreviewed" and all(c in NORWEGIAN for c in body["caveats"]) and body["provenance"]
    assert [s["id"] for s in body["data"]] == ["care-4032"] and body["data"][0]["facts"][0]["figure"]["value"] == 12345
    assert json.loads((folder / "data" / "decision_sheets.json").read_text("utf-8")) == {"sheets": body["data"], "left_out": body["page"]["left_out"]}
    assert body["page"]["left_out"] == [{"id": "old", "region_code": "4032", "service_area_id": None, "reasons": ["figures_changed"], "question": None, "mark": None, "now": []}]
    about = json.loads((folder / "data" / "build.json").read_text("utf-8"))
    assert about["has_decision_sheets"] is True and about["caveats_nb"]["decision_sheets"]
    if NODE is not None:
        (answer,), _ = run_reader(folder, [("/decision-sheets", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "page", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_a_build_with_no_drafts_has_no_sheets_and_says_so(tmp_path: Path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    status, body = Api(database).answer("GET", "/v1/decision-sheets", "")
    assert status == 404 and "no decision sheets" in body["error"]["message"]
    export(database, tmp_path / "dist")
    assert not (tmp_path / "dist" / "data" / "decision_sheets.json").exists()


# --- the sheets in the repository --------------------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl"


def stored() -> list[dict]:
    return [d for d in map(json.loads, DRAFTS.read_text("utf-8").splitlines()) if d["kind"] == decisionsheet.KIND]


def test_there_is_a_sheet_for_each_of_the_six_kommuner_and_none_has_a_fault_of_its_own():
    """A fault in the sheet itself would stop the night's build, so it is found here first. Whether it fits the night's data is found there."""
    sheets = stored()
    assert sorted(s["region_code"] for s in sheets) == ["0301", "1508", "3212", "3336", "4032", "5610"] and len({s["id"] for s in sheets}) == 6
    assert {s["id"]: form_faults(s) for s in sheets if form_faults(s)} == {}
    assert any(s["service_area_id"] != "service_area:omsorgstjenester" for s in sheets)


def test_every_stored_sheet_says_ai_wrote_it_and_which_points_nobody_has_assessed():
    for s in stored():
        assert s["generated_by"]["model"] and s["generated_by"]["version"] and s["review_status"] == "unreviewed"
        assert any(o["points"][p] is None for o in s["options"] for p in POINTS), s["id"]
        assert set(s["facts"]) == set(decisionsheet._used(s)), s["id"]   # no fact that no claim rests on


def test_the_stored_sheets_reach_a_build_only_through_the_option():
    """Decided on PR #427: a build that is not given --model-drafts has no text of a model's."""
    named = [p for folder in ("core", "site") for p in (ROOT / folder).rglob("*") if p.suffix in (".py", ".js", ".toml") and "drafts/model_drafts.jsonl" in p.read_text("utf-8")]
    assert named == [] and "drafts/" not in (ROOT / "pyproject.toml").read_text("utf-8")


def test_a_sheet_that_is_left_out_gives_the_figures_as_they_are_now_and_nothing_it_concluded(tmp_path: Path):
    """Issue #470: whoever kept a decision made on the sheet sees which figure has moved."""
    draft = sheet()
    [gone] = build_with(tmp_path, draft, net=12346).notes["decision_sheet"]["refused"]
    assert gone["question"] == draft["question"] and gone["mark"].endswith("Ikke validert.")
    assert [(g["id"], g["value"]) for g in gone["now"] if g["id"] == "net"] == [("net", 12346)]
    assert next((g["table"], g["column"], g["key"]) for g in gone["now"] if g["id"] == "net") == tuple(draft["facts"]["net"][k] for k in ("table", "column", "key"))
    assert all(set(g) == {"id", "statement", "value", "table", "column", "key", "period", "title", "url"} and "{value}" not in g["statement"] for g in gone["now"])
    assert not set(gone) & {"headline", "options", "as_today", "why_now"}
