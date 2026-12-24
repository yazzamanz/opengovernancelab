"""Ideas for giving a service in another way (issue #160): the gate, the route and the file, and what the gate stops."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, SERVICE_IDEAS_ARE, Api
from ogl_publish.export import export
from ogl_publish.kommunebrief import MOVES_MONEY
from ogl_publish.serviceideas import KIND, WAYS
from ogl_publish.steps.serviceideas import MARKING
from ogl_publish.store import load
from test_kommune_brief import with_briefs
from test_portal_reader import NODE, run_reader
from test_publish import get

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()]


def idea(**change) -> dict:
    return {"id": "service-idea-prove", "kind": KIND, "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
            "areas": ["all"], "way": "own_tool", "title": "Lag et lite verktøy for vaktlister", "gives": "De ansatte får mer tid.", "costs": "Må prøves først.", "needs_new_law": False,
            "law": [{"text": "Kommunen kan prøve.", "citations": [{"citation": "Prøveloven § 1"}]}],
            "examples": [{"who": "Prøve kommune", "did": "Laget et verktøy selv.", "measured": None, "source": {"publisher": "Prøve kommune", "title": "Verktøyet", "url": "https://example.no/v", "read_on": "2026-12-24"}}], **change}


def refused(tmp_path: Path, **change) -> list[str]:
    build = with_briefs(tmp_path, idea(**change))
    assert not build.rows(KIND)
    return build.notes[KIND]["refused"][0]["reasons"]


def test_the_route_and_the_file_give_the_same_with_the_law_and_the_example(tmp_path: Path):
    build = with_briefs(tmp_path, idea())
    assert {c["check"]: c["passed"] for c in build.checks}[MARKING] is True
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/service-ideas")
    (row,) = body["data"]
    assert row["mark"] == "Forslag fra KI (Prøvemodell 1, 2026-12-24). Ikke validert." and row["review_status"] == body["statements"]["review_status"] == "unreviewed"
    assert row["law"][0]["sections"][0]["url"].startswith("https://") and row["examples"][0]["measured"] is None and row["needs_new_law"] is False
    assert body["caveats"][0] == SERVICE_IDEAS_ARE and SERVICE_IDEAS_ARE in NORWEGIAN and SERVICE_IDEAS_ARE in NORWEGIAN_SHORT
    assert json.loads((tmp_path / "dist/data/service_ideas.json").read_text("utf-8")) == body["data"] and json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_service_ideas"] is True
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/service-ideas", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_a_build_without_ideas_says_so(tmp_path: Path):
    database = load(with_briefs(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    status, body = Api(database).answer("GET", "/v1/service-ideas", "")
    assert status == 404 and "no ideas for services" in body["error"]["message"]
    export(database, tmp_path / "dist")
    assert not (tmp_path / "dist/data/service_ideas.json").exists()


@pytest.mark.parametrize(("change", "reason"), [
    ({"gives": "Sparer 30 prosent av tiden."}, "figure_typed_in"),
    ({"way": "magic"}, "way_not_known"),
    ({"areas": ["service_area:finnes-ikke"]}, "area_not_in_build"),
    ({"law": [{"text": "Kommunen kan prøve.", "citations": [{"citation": "Prøveloven § 99"}]}]}, "section_not_in_build"),
    ({"law": [], "examples": []}, "rests_on_nothing"),
    ({"title": "Flytt penger fra skolen til omsorgen"}, "moves_money_between_groups"),
    ({"extra": "Et felt ingen leser."}, "idea_not_read"),
])
def test_an_idea_that_breaks_a_rule_is_left_out_with_the_reason(tmp_path: Path, change: dict, reason: str):
    assert any(r.startswith(reason) for r in refused(tmp_path, **change))


def test_an_example_without_an_address_or_a_day_is_left_out(tmp_path: Path):
    source = idea()["examples"][0]["source"]
    for n, change in enumerate(({"url": "http://example.no"}, {"read_on": "i går"}, {"publisher": " "})):
        assert "source_not_named" in refused(tmp_path / str(n), examples=[{**idea()["examples"][0], "source": {**source, **change}}])


def test_an_idea_that_is_not_marked_as_ai_stops_the_build(tmp_path: Path):
    build = with_briefs(tmp_path, idea(review_status="reviewed"))
    assert any(not c["passed"] and c["check"].startswith("service ideas: every idea names its model") for c in build.checks)


@pytest.mark.parametrize("text", ["Færre elever betaler ikke for flere eldre", "Hvor skal pengene til barna komme fra?", "Flytt midler fra skole til eldreomsorg", "Overfør ressurser til omsorgen når elevtallet faller"])
def test_the_words_the_owner_met_are_found(text: str):
    assert MOVES_MONEY.search(text)


@pytest.mark.parametrize("text", ["Bruk ledige rom i skolene til dagtilbud og møteplasser", "Dere har brukt av fondet for å dekke barnehagen.", "Ta i bruk nattilsyn og hjelp på skjerm", "De ansatte får mer tid til elever og beboere"])
def test_words_about_how_the_work_is_done_are_left_alone(text: str):
    assert not MOVES_MONEY.search(text)


def test_no_draft_of_the_repository_takes_from_one_group_to_give_to_another():
    for brief in (d for d in DRAFTS if d["kind"] == "kommune_brief"):
        said = [brief["headline"]["text"], *(t for p in brief["patterns"] for t in (p["title"], p["text"])), *(t for d in brief["decisions"] for t in (d["title"], d["why"]["text"], *(o[k] for o in d["options"] for k in ("title", "gives", "costs"))))]
        assert not [t for t in said if MOVES_MONEY.search(t)], brief["region_code"]
        assert any(o["field"] == "Teknologi" for d in brief["decisions"] for o in d["options"]), brief["region_code"]
    assert {d["way"] for d in DRAFTS if d["kind"] == KIND} <= set(WAYS)
