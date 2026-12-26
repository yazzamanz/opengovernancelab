"""A scenario in Lovlab: the code in the address, which sections a choice brings, the ties an AI made, and what the page says of them."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import modeltext, scenariolaws
from ogl_publish.store import load

from test_publish import S1, get, make_build

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site" / "portal" / "src" / "lab_scenario.js").read_text("utf-8")
CHOICES = json.loads(scenariolaws.FILE.read_text("utf-8"))["choices"]
TIES = [d for d in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if d["kind"] == scenariolaws.KIND]
CHOICE = {"world": "n", "choice": "x", "title": "Noe", "unit": "%", "goal": "needs", "today": 1, "least": 0, "most": 2, "shown": None, "course": None}
TIE = {"id": "scenario-law-t", "kind": scenariolaws.KIND, "written_on": "2026-12-26", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed", "world": "n", "choice": "x", "direction": "up", "law_group": "change", "section_id": S1, "why": "Grensen står her."}


@pytest.fixture(scope="module")
def told() -> dict:
    if shutil.which("node") is None:
        pytest.skip("node is needed to run the page's own code")
    return json.loads(subprocess.run(["node", str(ROOT / "tests" / "portal_lab_scenario_run.js")], capture_output=True, text=True, check=True).stdout)


def test_the_code_is_read_and_anything_else_is_no_code(told):
    assert told["none"] == [None] * 4
    assert told["read"] == {"world": "k", "kommune": "0301", "asked": [{"choice": "sfo4", "values": [1]}], "unread": []}


def test_the_value_furthest_from_today_counts_and_a_plan_that_goes_both_ways_brings_both(told):
    assert told["terms"]["known"] == [["pension", 1.5, ["s1", "s2"]]] and told["both"]["known"] == [["oil", 2, ["s3", "s4"]]]
    assert told["today"]["known"] == [] and told["kommune"]["known"] == [["sfo4", 1, ["s1"]]]


def test_a_choice_that_falls_by_itself_is_held_against_its_course(told):
    assert told["held"]["known"] == [["power", 2.4, ["s5"]]] and told["course"]["known"] == []


def test_what_the_page_does_not_know_is_named_and_not_dropped_in_silence(told):
    assert told["bad"]["known"] == [["oil", 0, ["s4"]]] and set(told["bad"]["unknown"]) == {"pension", "oil=x", "sfo4", "oil=2"}


def test_the_summary_says_that_it_is_the_models_view(told):
    assert told["terms"]["summary"] == "KI mener at 1 paragraf må endres. Av de andre paragrafene KI fant: 1 åpner for det i dag."


def test_the_simulators_own_numbers_are_never_said_to_be_measured(told):
    plain, share, difference, on = told["words"]
    assert plain == "Simulatoren starter på 2 % i året. Det er ikke et målt tall. I scenarioet: 4 % i året." and share == "Simulatoren starter på 105 % av rådet. Det er ikke et målt tall. I scenarioet: 150 % av rådet."
    assert difference == "I scenarioet skifter det fra periode til periode, og går lengst til +2 år sammenlignet med i dag." and on == ""
    assert "I dag: " not in JS and all(c["today"] == 0 for c in CHOICES if c["shown"] == "from_today")


def test_every_heading_says_whose_reading_it_is(told):
    headings = re.findall(r'\["(\w+)", "([^"]+)", "[^"]+"\]', JS.split("const GROUPS")[1].split("\n")[0])
    assert [g for g, _ in headings] == ["change", "may_change", "treaty", "yearly", "today"] and set(scenariolaws.GROUPS) == {g for g, _ in headings} and all("slik KI leser" in words for _, words in headings)
    assert told["may"] == "KI fant ingen paragraf som må endres. Av de andre paragrafene KI fant: 1 må kanskje endres."
    home = (ROOT / "site/portal/src/lab.js").read_text("utf-8")
    assert "som må endres" not in home and "KI mener berøres" in home and "KI mener berøres" in JS


def test_every_tie_in_the_drafts_is_well_made_and_for_one_of_the_choices():
    known = {(c["world"], c["choice"]) for c in CHOICES}
    assert len(TIES) >= 30 and [t["id"] for t in TIES if scenariolaws.made_wrong(t, known)] == [] and all(t["why"].endswith(".") for t in TIES)


def built(folder: Path, *ties: dict, choice: dict = CHOICE):
    build = make_build(folder)
    words = next(s for s in build.rows("section") if s["id"] == S1)["text"].split("\n")[0][:40]
    for name, text in ((modeltext.INPUT, "\n".join(json.dumps({"quote": words, **t}) for t in ties)), (scenariolaws.CHOICES, json.dumps({"choices": [choice]}))):
        path = folder / name
        path.write_text(text, "utf-8")
        build.inputs.append(Input(name=name, path=str(path), source=scenariolaws.SOURCE, licence="Apache-2.0", licence_verified=False, attribution=scenariolaws.ATTRIBUTION))
        build.input_sha256[name] = sha256_of(path)
    scenariolaws.run(build, {})
    modeltext.guard(build, {})
    return build


def test_a_tie_whose_section_or_words_are_gone_is_left_out_and_the_answers_are_the_same_from_both(tmp_path: Path):
    build = built(tmp_path, TIE, {**TIE, "id": "gone", "section_id": "section:1900-01-01-1:paragraf-1"}, {**TIE, "id": "reworded", "quote": "Dette står ikke i paragrafen."})
    assert build.notes["scenario_laws"] == {"choices": 1, "ties": 1, "left_out": [{"id": "gone", "reason": "section_not_in_force"}, {"id": "reworded", "reason": "words_not_there"}], "reviewed": 0}
    served = load(build.write(tmp_path / "builds"), tmp_path / "served")
    body = get(Api(served), "/v1/scenario-laws")
    export(served, tmp_path / "dist", ROOT / "site" / "portal")
    assert body["data"] == json.loads((tmp_path / "dist" / "data" / "scenario_laws.json").read_text("utf-8")) and body["caveats_nb"]
    (law,) = body["data"][0]["laws"]
    assert law["section_id"] == S1 and law["section_number"] and law["mark"] == "Lest av KI (Prøvemodell 1, 2026-12-26). Ikke validert." and law["generated_by"]["model"] == "Prøvemodell"


@pytest.mark.parametrize("tie, choice", [({"review_status": "reviewed"}, {}), ({"generated_by": None}, {}), ({"choice": "y"}, {}), ({"law_group": "z"}, {}), ({}, {"today": 3}), ({}, {"shown": "z"})])
def test_a_missing_mark_an_unknown_choice_and_a_wrong_range_stop_the_build(tmp_path: Path, tie: dict, choice: dict):
    assert any(c["check"].startswith("scenario laws") and not c["passed"] for c in built(tmp_path, {**TIE, **tie}, choice={**CHOICE, **choice}).checks)


def test_the_page_marks_the_ties_and_does_not_promise_more_than_it_has():
    assert "notReviewed()" in JS and " sier: «" in JS and "Vedtatt, men gjelder ikke ennå" in JS and '"KI: "' in JS and "Listen er ikke komplett" in JS and "Det betyr ikke at reglene åpner for det." in JS and "fetch(" not in JS
