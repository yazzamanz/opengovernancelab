"""The gate in front of a kommune's brief (issue #160), the step that lets it in, and the briefs in the package.

Every rule is tried on one small brief changed a thing at a time. No network and no model.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from ogl_publish import kommunebrief
from ogl_publish.api import Api
from ogl_publish.build import Build, Input, sha256_of
from ogl_publish.kommunebrief import NBSP, Figures, check, unsupported
from ogl_publish.steps import kommunebrief as step
from ogl_publish.steps import modeltext
from ogl_publish.store import load

from test_publish import get, make_build


def a(text: str, *facts: str, kind: str = "analyse") -> dict:
    return {"kind": kind, "text": text, "facts": list(facts)}


def held() -> dict:
    """One brief for Oslo, whose figures are those of the small build: 90 residents of 80 years or more today, 92 in 2040."""
    brief = {
        "region_code": "0301", "written_on": "2026-12-22", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
        "headline": a("Litt flere eldre, og et bygg som koster 12,5 millioner", "pop:80+:2040", "bygg"),
        "summary": [a("Det er 90 innbyggere over 80 år i dag og 92 i 2040.", "pop:80+:2026", "pop:80+:2040", kind="fakta"), a("Reserven på 6,1 prosent rekker ikke til bygget.", "key:free_reserve:2025", "bygg")],
        "changes": [{"national": "valg", "here": a("Det nye kommunestyret arver bygget.", "valg", "bygg")}],
        "patterns": [{"title": "Bygget kommer før de eldre", **a("Bygget koster 12,5 millioner, og veksten er på 2.", "bygg", "diff:80+:2026:2040")}],
        "decisions": [{"title": "Skal bygget bygges nå?", "when": "2027", "why": a("Det binder penger.", "bygg", "valg"),
                       "options": [{"field": "Økonomi", "title": "Vent", "gives": "Mer på konto.", "costs": "Dyrere siden.", "facts": ["bygg"]},
                                   {"field": "Omsorg", "title": "Bygg", "gives": "Plass til flere.", "costs": "Mindre på konto.", "facts": ["pop:80+:2040"]}]}],
        "unsure": ["Budsjettet for 2027 er ikke lest."],
        "figures": {"pop:80+:2026": 90, "pop:80+:2040": 92, "diff:80+:2026:2040": 2, "key:free_reserve:2025": 6.1},
    }
    source = {"publisher": "Prøve kommune", "title": "Budsjett", "url": "https://example.no/budsjett", "read_on": "2026-12-22"}
    return {"sources": {"plan": source, "lov": {**source, "title": "Valgdag"}},
            "facts": {"bygg": {"source": "plan", "statement": "Bygget koster 12,5 millioner kroner."}, "valg": {"source": "lov", "statement": "Valgdagen er 13. september 2027."}},
            "national": {"valg": {"title": "Nytt kommunestyre", "when": "13. september 2027", "status": "vedtatt", "until": "2027-09-13", "fact": a("Valgdagen er 13. september 2027.", "valg", kind="fakta")}},
            "briefs": [brief]}


def with_briefs(folder: Path, data: dict) -> Build:
    """The small build with the briefs let in the way the command does it."""
    build = make_build(folder)
    path = folder / "briefs.json"
    path.write_text(json.dumps(data), "utf-8")
    build.inputs.append(Input(name=step.INPUT, path=str(path), source="prøve", licence="Apache-2.0", licence_verified=False, attribution="Prøve"))
    build.input_sha256[step.INPUT] = sha256_of(path)
    step.run(build, {})
    modeltext.guard(build, {})
    return build


@pytest.fixture(scope="module")
def figures(tmp_path_factory) -> Figures:
    build = make_build(tmp_path_factory.mktemp("figures"))
    return Figures(*(build.rows(t) for t in ("kommune_population", "kommune_key_figure", "service_area_cost_kommune", "service_area_forecast_kommune")))


def judged(figures: Figures, change: Callable[[dict, dict], None]) -> list[str]:
    data = held()
    change(data["briefs"][0], data)
    return check(data["briefs"][0], data, figures)[1]


def test_a_brief_whose_every_number_has_its_source_passes_with_its_facts_in_the_order_they_are_met(figures: Figures):
    data = held()
    row, reasons = check(data["briefs"][0], data, figures)
    assert reasons == [] and row["mark"] == "Oppsummert av KI (Prøvemodell 1, 2026-12-22). Ikke validert."
    assert [f["id"] for f in row["facts"]] == ["pop:80+:2040", "bygg", "pop:80+:2026", "key:free_reserve:2025", "valg", "diff:80+:2026:2040"]
    assert row["facts"][0] == {"id": "pop:80+:2040", "statement": "Innbyggere 80 år og eldre i 2040: 92.", "from": "build", "publisher": "SSB",
                               "title": "Tabell 14746: SSBs framskriving, hovedalternativet, og registrerte innbyggere", "url": "https://www.ssb.no/statbank/table/14746", "read_on": None}
    assert row["changes"][0]["title"] == "Nytt kommunestyre" and row["changes"][0]["fact"]["kind"] == "fakta"


@pytest.mark.parametrize("change, reason", [
    (lambda b, d: b["summary"].append(a("Alt går bra.")), "rests_on_nothing: summary"),
    (lambda b, d: b["summary"].append(a("Alt går bra.", "finnes-ikke")), "fact_not_held: finnes-ikke"),
    (lambda b, d: b["summary"].append(a("Bygget koster 14 millioner.", "bygg")), "number_not_in_its_facts: summary: 14"),
    (lambda b, d: b["summary"].append(a("Det er 90 eldre.", "bygg")), "number_not_in_its_facts: summary: 90"),   # right, but not in what it cites
    (lambda b, d: b["decisions"][0]["options"][0].update(gives="Sparer 40 prosent."), "number_not_in_its_facts: decisions: 40"),
    (lambda b, d: b["figures"].update({"pop:80+:2040": 91}), "figure_changed: pop:80+:2040"),
    (lambda b, d: b["figures"].pop("pop:80+:2040"), "figure_changed: pop:80+:2040"),
    (lambda b, d: b["summary"][0].update(kind="sant"), "kind_not_known: summary"),
    (lambda b, d: b["patterns"][0].update(facts=["bygg"], text="Bygget er dyrt."), "pattern_from_one_source"),
    (lambda b, d: b["decisions"][0]["options"].pop(), "decision_without_alternatives"),
    (lambda b, d: b["decisions"][0]["options"][1].update(field="Økonomi"), "decision_without_alternatives"),
    (lambda b, d: d["sources"]["plan"].update(url=""), "source_not_named: bygg"),
    (lambda b, d: d["national"]["valg"].update(status="sikkert"), "status_not_known"),
    (lambda b, d: b["unsure"].append("Det mangler 400 millioner."), "number_without_a_fact: unsure"),
    (lambda b, d: b.update(note="En tekst ingen sjekker."), "brief_not_read"),
])
def test_one_fault_keeps_the_whole_brief_out_and_says_why(figures: Figures, change, reason: str):
    assert reason in judged(figures, change)


def test_a_number_may_be_given_with_fewer_decimals_than_its_fact_and_not_with_another_value():
    assert unsupported(f"1{NBSP}158 millioner, eller 1,2 milliarder", [f"Endringen er 1{NBSP}158,2 millioner (1,16 milliarder)."]) == []
    assert unsupported("62 millioner", ["Endringen er −61,7 millioner."]) == [] and unsupported("16,4 prosent", ["Gjelden er 16,3 prosent."]) == ["16,4"]
    assert unsupported("91", ["Det er 90."]) == ["91"]


def test_the_brief_is_on_the_kommunes_own_answer_and_the_others_have_none(tmp_path: Path):
    build = with_briefs(tmp_path, held())
    assert [c["check"] for c in build.checks if not c["passed"]] == [] and build.notes["kommune_brief"]["shown"] == 1
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    body = get(api, "/v1/kommuner/0301")
    brief = body["data"]["brief"]
    assert brief["review_status"] == "unreviewed" and brief["generated_by"] == {"model": "Prøvemodell", "version": "1"} and brief["decisions"][0]["options"][1]["field"] == "Omsorg"
    assert step.INPUT in [p["input"] for p in body["provenance"]]
    assert get(api, "/v1/kommuner/1820")["data"]["brief"] is None


def test_a_brief_whose_figures_changed_goes_out_and_the_build_is_still_published(tmp_path: Path):
    data = held()
    data["briefs"][0]["figures"]["pop:80+:2040"] = 1
    build = with_briefs(tmp_path, data)
    assert [c["check"] for c in build.checks if not c["passed"]] == [] and build.rows("kommune_brief") == []
    assert build.notes["kommune_brief"]["refused"] == [{"region_code": "0301", "reasons": ["figure_changed: pop:80+:2040"]}]


@pytest.mark.parametrize("field, value", [("review_status", "reviewed"), ("generated_by", {"model": "Prøvemodell"}), ("written_on", "i går")])
def test_a_brief_that_is_not_marked_as_ai_stops_the_build(tmp_path: Path, field: str, value):
    data = held()
    data["briefs"][0][field] = value
    assert [c["check"] for c in with_briefs(tmp_path, data).checks if not c["passed"]] == ["kommune brief: every brief names its model and version, its day and review_status unreviewed"]


def test_the_briefs_in_the_package_keep_to_the_rules_that_need_no_figures():
    """Whether their figures are still SSB's is known only in a build with SSB's data; everything else is known here."""
    data = kommunebrief.load()

    class AsWritten:
        def of(self, name: str, code: str):
            held_then = next(b["figures"] for b in data["briefs"] if b["region_code"] == code)
            return kommunebrief.Figure(held_then[name], "", "14746", "") if name in held_then else None

    assert len({b["region_code"] for b in data["briefs"]}) == len(data["briefs"]) > 0
    for brief in data["briefs"]:
        assert kommunebrief.marking_faults(brief) == []
        _, reasons = check(brief, data, AsWritten())
        assert [r for r in reasons if not r.startswith("number_not_in_its_facts")] == [], brief["region_code"]
    assert all(s["url"].startswith("https://") and "lovdata.no" not in s["url"] for s in data["sources"].values())
