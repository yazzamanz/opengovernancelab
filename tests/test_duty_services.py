"""Which service meets a duty, and which duties no service on the list meets (issue #641): the lines, their table, routes and page. No network."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest
from test_more_duties import S3, S4, S5, failed, graph
from test_portal_reader import NODE, run_reader
from test_publish import AI_DRAFT, REASONS, S1, TYPE, make_build
from test_rundskriv_comments_portal import find, render, text

from ogl_ontology.services import read_drafts
from ogl_publish import api as api_module
from ogl_publish.api import Api
from ogl_publish.build import Build, BuildFailed, Input
from ogl_publish.export import export
from ogl_publish.steps import dutyservices, modeltext
from ogl_publish.store import load

ROOT = Path(__file__).parents[1]
COMMITTED = ROOT / "core/publish/drafts/duty_services.jsonl"
LAW = "law:2001-01-01-1"
NONE = {"id": "duty-service-1", "kind": "duty_service", "section_id": S3, "sort": "service", "service_types": [], "what": "plass i lokalet", "quote": "Kommunen tildeler plass", "agreed": True, "unsure": False,
        "written_on": "2026-12-24", "generated_by": {"model": "Claude Opus", "version": "5.6"}, "also_read_by": {"model": "Claude Fable", "version": "5.2"}, "review_status": "unreviewed"}
MET = {**NONE, "id": "duty-service-2", "section_id": S5, "service_types": [TYPE], "what": "et lokale i drift", "quote": "ansvarlig for drift av lokalet", "agreed": False, "unsure": True}
MADE = "duty services: every line is made and marked as it must be, and names services on the list"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")


def build_with(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *lines: dict) -> Build:
    """The small build with the lines in a second file of drafts, as in the live build."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    from ogl_publish.steps import screening
    real = screening.run

    def run(build: Build, options: dict) -> None:
        for name, rows in zip(modeltext.input_names(2), ([AI_DRAFT, *REASONS], lines)):
            if name in {i.name for i in build.inputs}:
                continue
            path = tmp_path / f"{name}.jsonl"
            path.write_text("".join(json.dumps(line) + "\n" for line in rows), "utf-8")
            build.inputs.append(Input(name=name, path=str(path), source="drafts", licence="Apache-2.0", licence_verified=False, attribution="drafts"))
            build.input_sha256[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        dutyservices.run(build, options)
        real(build, options)
        modeltext.guard(build, options)

    monkeypatch.setattr(screening, "run", run)
    return make_build(tmp_path, graph())


def test_a_row_says_what_the_duty_asks_for_and_which_service_meets_it_or_that_none_does(tmp_path: Path, monkeypatch):
    build = build_with(tmp_path, monkeypatch, NONE, MET)
    rows = {r["section_id"]: r for r in build.rows("duty_service")}
    assert not failed(build) and set(rows) == {S3, S5}
    assert (rows[S3]["service_types"], rows[S5]["service_types"]) == ([], [TYPE]) and all(r["review_status"] == "unreviewed" for r in rows.values())
    assert rows[S3]["mark"] == "Lest av KI: Claude Opus 5.6, 24.12.2026. Claude Fable 5.2 leste paragrafen for seg og svarte det samme. Ikke validert av et menneske."
    assert "svarte noe annet. En tredje lesning, også av KI, avgjorde." in rows[S5]["mark"]
    assert build.notes["duty_services"]["service_and_none_on_the_list"] == 1 and build.notes["duty_services"]["third_reading"] == 1


@pytest.mark.parametrize("change, why", [
    ({"quote": "Kommunen skal tildele plass"}, "the words are not in the section as it stands now"),
    ({"section_id": "section:1999-01-01-9:paragraf-1"}, "the section is not in this build, or is repealed"),
    ({"section_id": S4, "quote": "Lokale til retten"}, "the section is on neither list of duty candidates"),
])
def test_a_line_the_law_no_longer_bears_out_is_left_out_and_counted(tmp_path: Path, monkeypatch, change: dict, why: str):
    build = build_with(tmp_path, monkeypatch, {**NONE, **change})
    assert build.rows("duty_service") == [] and not failed(build) and build.notes["duty_services"]["lines_left_out"] == {why: 1}


@pytest.mark.parametrize("change", [{"review_status": "approved"}, {"generated_by": {"model": "Claude Opus"}}, {"also_read_by": None}, {"also_read_by": NONE["generated_by"]}, {"written_on": None}, {"sort": "other"},
                                    {"service_types": ["service_type:finnes-ikke"]}, {"sort": "own", "what": None, "service_types": [TYPE]}, {"what": None}, {"sort": "how"}, {"quote": " "}, {"agreed": False}, {"extra": 1}])
def test_a_line_that_is_not_made_as_it_must_be_stops_the_build(tmp_path: Path, monkeypatch, change: dict):
    build = build_with(tmp_path, monkeypatch, {**NONE, **change})
    assert MADE in failed(build)
    with pytest.raises(BuildFailed):
        build.write(tmp_path / "builds")


def test_a_section_answered_twice_stops_the_build(tmp_path: Path, monkeypatch):
    assert "duty services: no section is answered twice" in failed(build_with(tmp_path, monkeypatch, NONE, {**NONE, "id": "duty-service-3"}))


@pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")
def test_the_routes_and_the_static_reader_give_the_same(tmp_path: Path, monkeypatch):
    database = load(build_with(tmp_path, monkeypatch, NONE, MET).write(tmp_path / "builds"), tmp_path / "served")
    api = Api(database)
    export(database, tmp_path / "dist", ROOT / "site/portal")
    asked = [("/duty-services", {"limit": 200}), ("/duty-services", {"sort": "service", "found": "no"}), ("/duty-services", {"found": "yes", "document": LAW}), ("/duty-services", {"limit": 1, "after": "1"}),
             ("/duty-services", {"document": "law:none"}), (f"/sections/{S3}/duty-service", {}), (f"/sections/{S1}/duty-service", {})]
    answers, _ = run_reader(tmp_path / "dist", asked)
    bodies = []
    for (route, params), answer in zip(asked, answers):
        status, theirs = api.answer("GET", "/v1" + route, "&".join(f"{k}={v}" for k, v in params.items()))
        assert status == 200 and answer["ok"], (route, answer, theirs)
        assert all(answer["body"].get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements")), (route, params)
        assert answer["body"].get("page") == theirs.get("page") or "sections" in route, (route, params)
        bodies.append(theirs)
    assert [[r["section_id"] for r in b["data"]] for b in bodies] == [[S3, S5], [S3], [S5], [S5], [], [S3], []]
    assert {k: bodies[1]["page"][k] for k in ("duties", "laws", "service", "how", "own", "not_a_duty", "service_not_found")} == {"duties": 2, "laws": 1, "service": 2, "how": 0, "own": 0, "not_a_duty": 0, "service_not_found": 1}
    assert bodies[2]["data"][0]["services"][0]["id"] == TYPE and bodies[4]["page"]["duties"] == 0
    assert [api.answer("GET", "/v1/duty-services", q)[0] for q in ("sort=x", "found=x")] == [400, 400]


def _rows(tmp_path: Path, monkeypatch) -> list[dict]:
    api = Api(load(build_with(tmp_path, monkeypatch, NONE, MET).write(tmp_path / "builds"), tmp_path / "served"))
    return json.loads(json.dumps(api.answer("GET", "/v1/duty-services", "")[1]["data"]))


@needs_node
def test_the_page_says_that_we_found_none_and_never_that_one_is_missing(tmp_path: Path, monkeypatch):
    none, met = _rows(tmp_path, monkeypatch)
    table = render("dutyServiceTable", {"__args": [[none, met], "all"]})
    first, second = (text(r) for r in find(table, "tr")[1:])
    assert "Vi fant ingen tjeneste" in first and "Vi fant ingen tjeneste" not in second and all("Ikke validert" in r for r in (first, second)) and "to KI-lesere var uenige" in second
    only = find(render("dutyServiceTable", {"__args": [[none, met], "none"]}), "tr")[1:]
    assert len(only) == 1 and "plass i lokalet" in text(only[0])
    block = text(render("dutyServiceBlock", {"__args": [{"data": [none], "caveats": []}]}))
    assert "Lest av KI" in block and "Claude Opus 5.6, 24.12.2026" in block and "Det betyr ikke at kommunene lar være å gi den" in block and "«Kommunen tildeler plass»" in block
    # Rule 4 on the law's own page too (#762): the models and the day beside the mark, for all who read a row of that law.
    later = {**met, "written_on": "2027-01-05", "generated_by": {**met["generated_by"], "version": "9.9"}}
    line = text(render("dutyServiceLine", {"__args": [{"data": [none, later], "page": {"duties": 2, "service": 2, "service_not_found": 1}}, "law:x"]}))
    assert "Claude Opus 5.6 og Claude Fable 5.2, 24.12.2026" in line and "Claude Opus 9.9 og Claude Fable 5.2, 5.1.2027" in line and "Ikke validert" in line
    source = (ROOT / "site/portal/src/dutyservices.js").read_text("utf-8")
    said = source + "".join(api_module.NORWEGIAN[c] for c in api_module.DUTY_SERVICE_CAVEATS)
    assert "mangler" not in said


def test_the_committed_lines_are_marked_name_known_services_and_bear_out_the_counts_that_are_said():
    lines = [json.loads(line) for line in COMMITTED.read_text("utf-8").splitlines()]
    known = {t["id"] for t in read_drafts(COMMITTED.with_name("service_types.jsonl"))["service_types"]}
    assert [x["id"] for x in lines if dutyservices.line_faults(x, known)] == [] and len({x["section_id"] for x in lines}) == len({x["id"] for x in lines}) == len(lines) == 1000
    assert sum(not x["agreed"] for x in lines) == 113
    for words in (api_module.DUTY_SERVICES_READ, api_module.NORWEGIAN[api_module.DUTY_SERVICES_READ]):
        assert "113" in words and "914" in words and ("1,000" in words or "1 000" in words)
