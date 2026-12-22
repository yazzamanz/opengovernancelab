"""The amending acts' own markings in the build, and a section's history from them (issue #206). Made-up packs, no network."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlencode

import pytest

from lovtidend.__main__ import run_changes
from ogl_publish.__main__ import main as publish_main
from ogl_publish.api import NOTE_NOT_COMPLETE, Api
from ogl_publish.build import BuildFailed, Input
from ogl_publish.export import export
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import markings
from ogl_publish.store import load

from test_publish import LAW, LOVTIDEND, S1, S2, make_build, pack

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
THE_LAW = "lov/2001-01-01-1"
NOTED, LEFT_OUT, LATER = "law:2020-06-19-77", "law:2024-05-05-5", "law:2025-02-02-2"


def act(legacy: str, listed: list[str], marks: list[tuple[str, str]]) -> str:
    """An act's file as Lovtidend's pack has it: the header lists the laws it changes, the body marks each part it changes."""
    items = "".join(f"<li>{d}</li>" for d in listed)
    body = "".join(f'<article class="change" data-{kind}-part="{value}"><p>…</p></article>' for kind, value in marks)
    return (f'<html lang="nb"><body><header><dl><dd class="legacyID">{legacy}</dd><dd class="title">Lov om endringer i lov om prøving</dd>'
            f'<dd class="changesToDocuments"><ul>{items}</ul></dd></dl></header><main>{body}</main></body></html>')


ACTS = {
    # named in the note under § 1, and marks § 1
    "lti/2020/nl-20200619-077.xml": act("LOV-2020-06-19-77", [THE_LAW], [("change", f"{THE_LAW}/§1")]),
    # lists the law it changes and marks nothing: in 2023 not every act marks its changes
    "lti/2023/nl-20230303-003.xml": act("LOV-2023-03-03-3", [THE_LAW], []),
    # marks § 1 twice, adds § 2, and marks a chapter and a section the law does not have today; the note names it nowhere
    "lti/2024/nl-20240505-005.xml": act("LOV-2024-05-05-5", [THE_LAW], [("change", f"{THE_LAW}/§1/ledd/2 {THE_LAW}/§1"), ("add-new", f"{THE_LAW}/§2"),
                                                                       ("change", f"{THE_LAW}/kap1"), ("repeal", f"{THE_LAW}/§9")]),
    "lti/2025/nl-20250202-002.xml": act("LOV-2025-02-02-2", [THE_LAW], [("change", f"{THE_LAW}/§2/ledd/1")]),
}


def with_markings(tmp_path: Path, retrieved_at: str = "2026-12-21T00:00:00Z"):
    """The test build of test_publish, with the markings of the made-up acts above."""
    build = make_build(tmp_path)
    run_changes(tmp_path / "law-changes", [pack(tmp_path / "lovtidend-avd1-2001-2025.tar.bz2", ACTS)], retrieved_at)
    path = tmp_path / "law-changes" / "law_changes.jsonl"
    build.inputs.append(Input(name=markings.INPUT, path=str(path), **LOVTIDEND, content_sha256=markings.records_sha256(path), sha256_covers=markings.COVERS))
    build.input_sha256[markings.INPUT] = markings.records_sha256(path)
    return build


@pytest.fixture(autouse=True)
def few_rows(monkeypatch):
    monkeypatch.setattr(markings, "FEWEST_ROWS", 1)   # the bound is for Lovtidend's packs whole


@pytest.fixture
def api(tmp_path: Path) -> Api:
    build = with_markings(tmp_path)
    markings.run(build, {})
    return Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))


def get(api: Api, path: str) -> dict:
    status, body = api.answer("GET", path, "")
    assert status == 200, body
    return body


# --- the step -----------------------------------------------------------------------------------------------

def test_one_row_per_act_section_and_kind_and_each_says_whether_the_note_names_the_act(tmp_path: Path):
    build = with_markings(tmp_path)
    markings.run(build, {})
    rows = sorted((r["act_id"], r["section_id"], r["change"], r["in_note"], tuple(sorted(r["paths"]))) for r in build.rows("section_change_marking"))
    assert rows == [(NOTED, S1, "change", True, (f"{THE_LAW}/§1",)),
                    (LEFT_OUT, S1, "change", False, (f"{THE_LAW}/§1", f"{THE_LAW}/§1/ledd/2")),
                    (LEFT_OUT, S2, "add", False, (f"{THE_LAW}/§2",)),
                    (LATER, S2, "change", False, (f"{THE_LAW}/§2/ledd/1",))]
    assert all(c["passed"] for c in build.checks if c["check"].startswith("markings")), build.checks
    notes = build.notes["markings"]
    # the year is the connector's count: 2023 has an act that lists the law and marks nothing
    assert notes["every_act_marked_from"] == "2024" and notes["first_year_with_markings"] == "2020"
    # the chapter and the section the law does not have today give no row and are counted
    assert notes["marked_changes_by_status"] == {"not_a_section": 1, "section_in_graph": 5, "section_not_in_graph": 1}
    assert notes["pairs_not_named_in_the_note"] == 3 and notes["pairs_the_note_names_only_as_commencement"] == 0


def test_the_same_packs_read_at_another_time_give_the_same_build(tmp_path: Path):
    """The records say when they were read. Nothing of that goes into the build, so a night without a change publishes nothing new (#432)."""
    folders = []
    for name, at in (("a", "2026-12-21T00:00:00Z"), ("b", "2026-12-22T03:04:05Z")):
        build = with_markings(tmp_path / name, at)
        markings.run(build, {})
        folders.append(build.write(tmp_path / name / "builds"))
    first, second = folders
    assert first.name == second.name and (first / "build.json").read_bytes() == (second / "build.json").read_bytes()


def test_a_run_of_the_connector_that_failed_its_checks_or_a_manifest_of_other_records_stops_the_build(tmp_path: Path):
    build = with_markings(tmp_path)
    manifest = tmp_path / "law-changes" / markings.MANIFEST
    manifest.write_text(json.dumps(dict(json.loads(manifest.read_text("utf-8")), ok=False)), "utf-8")
    markings.run(build, {})
    with pytest.raises(BuildFailed, match="markings: the connector's run passed its own checks"):
        build.write(tmp_path / "builds")

    other = with_markings(tmp_path / "other")
    records = tmp_path / "other" / "law-changes" / "law_changes.jsonl"
    records.write_text("".join(records.read_text("utf-8").splitlines(keepends=True)[1:]), "utf-8")   # one record fewer than the manifest was written for
    markings.run(other, {})
    with pytest.raises(BuildFailed, match="markings: the manifest is the one written with the records"):
        other.write(tmp_path / "other" / "builds")


def test_an_act_the_note_names_only_as_a_commencement_is_counted_and_the_page_keeps_it(tmp_path: Path):
    build = with_markings(tmp_path)
    build._rows["section_change"] = [dict(r, role="commencement") if r["act_id"] == NOTED else r for r in build.rows("section_change")]
    markings.run(build, {})
    assert build.notes["markings"]["pairs_the_note_names_only_as_commencement"] == 1
    body = get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), f"/v1/sections/{S1}/changes")
    # one row, the note's own; that the act marks the section is what lets the page show it
    assert [(r["source"], r["role"], r["marked_by_act"]) for r in body["data"] if r["act_id"] == NOTED] == [("note", "commencement", True)]
    assert 'r.role !== "commencement" || r.marked_by_act' in portal_page(ROOT / "site" / "portal")


def test_too_few_rows_stop_the_build(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(markings, "FEWEST_ROWS", 5)
    build = with_markings(tmp_path)
    markings.run(build, {})
    with pytest.raises(BuildFailed, match="markings: the packs of Lovtidend were read whole"):
        build.write(tmp_path / "builds")


# --- the answer -----------------------------------------------------------------------------------------------

def test_the_history_adds_the_act_the_note_leaves_out_and_says_where_each_row_comes_from(api: Api):
    body = get(api, f"/v1/sections/{S1}/changes")
    rows = [(r["act_id"], r["source"], r["marked_by_act"], r["changes"], r["note"] is None) for r in body["data"]]
    # the note also names the regulation that set when the act of 2020 applies; it marks nothing
    assert rows == [(LEFT_OUT, "act_marking", True, ["change"], True),
                    ("forskrift:2020-12-11-2700", "note", False, [], False),
                    (NOTED, "note", True, ["change"], False),
                    ("law:2010-05-07-16", "note", False, [], False)]
    added = body["data"][0]
    assert sorted(added["paths"]) == [f"{THE_LAW}/§1", f"{THE_LAW}/§1/ledd/2"] and added["act_date"] == "2024-05-05" and added["act_href"] is None
    assert body["page"] == {"every_act_marked_from": "2024"}
    assert NOTE_NOT_COMPLETE not in body["caveats"]
    history = next(c for c in body["caveats"] if c.startswith("A section's history"))
    assert "from 2024 the history is checked against the acts themselves; it is not thereby complete" in history
    assert any("fra 2024 er historikken kontrollert mot lovene selv; den er ikke dermed fullstendig" in c for c in body["caveats_nb"])
    # the rows rest on Lovtidend's files, whose licence Lovdata does not state
    assert ("law_changes", False) in [(p["input"], p["licence_verified"]) for p in body["provenance"]]


def test_a_section_without_a_note_has_the_acts_that_mark_it_newest_first(api: Api):
    body = get(api, f"/v1/sections/{S2}/changes")
    assert [(r["act_id"], r["source"], r["changes"]) for r in body["data"]] == [(LATER, "act_marking", ["change"]), (LEFT_OUT, "act_marking", ["add"])]


def test_without_markings_the_history_is_the_note_and_says_so(tmp_path: Path):
    plain = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    body = get(plain, f"/v1/sections/{S1}/changes")
    assert NOTE_NOT_COMPLETE in body["caveats"] and "page" not in body and all("source" not in r for r in body["data"])


# --- the command, the folder and the page ---------------------------------------------------------------------

def test_the_build_command_takes_the_markings_and_reads_the_manifest_beside_them(tmp_path: Path, capsys):
    with_markings(tmp_path)   # writes the graph, the packs and the connector's files the command is given
    code = publish_main(["build", "--corpus-graph", str(tmp_path / "graph.json"), "--laws", str(tmp_path / "laws.tar.bz2"),
                         "--forskrifter", str(tmp_path / "regs.tar.bz2"), "--law-changes", str(tmp_path / "law-changes" / "law_changes.jsonl"),
                         "--out", str(tmp_path / "builds")])
    assert code == 0, capsys.readouterr()
    result = json.loads(capsys.readouterr().out)
    assert result["tables"]["section_change_marking"] == 4
    manifest = json.loads((Path(result["folder"]) / "build.json").read_text("utf-8"))
    assert manifest["notes"]["markings"]["every_act_marked_from"] == "2024"


def test_the_build_script_reads_the_markings_from_the_same_packs_and_gives_them_to_the_build():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    run = 'stored law-changes --out "$WORK/law-changes" -- -m lovtidend changes "${lovtidend_packs[@]}" --out "$WORK/law-changes"'
    assert run in script
    assert script.index('lovtidend_packs+=(--pack "$pack")') < script.index(run) < script.index("-m ogl_publish build")
    build = script[script.index("-m ogl_publish build"):script.index("--publish")]
    assert '--law-changes "$WORK/law-changes/law_changes.jsonl"' in build


@pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")
def test_the_page_reader_gives_the_same_history_from_the_folder(tmp_path: Path, api: Api):
    from test_portal_reader import run_reader

    export(next((tmp_path / "served").glob("*.sqlite")), tmp_path / "dist")
    wanted = [(f"/sections/{S1}/changes", {}), (f"/sections/{S2}/changes", {})]
    answers, outside = run_reader(tmp_path / "dist", wanted)
    assert outside == []
    for (route, params), answer in zip(wanted, answers):
        status, theirs = api.answer("GET", "/v1" + route, urlencode(params))
        mine = answer["body"]
        assert status == 200
        for key in ("data", "caveats", "caveats_nb", "provenance", "statements", "page"):
            assert mine.get(key) == theirs.get(key), (route, key)


def test_the_page_says_where_an_added_act_comes_from_and_reads_the_year_from_the_answer():
    page = portal_page(ROOT / "site" / "portal")
    assert "Står ikke i noten; endringsloven sier selv at den endrer paragrafen." in page
    assert "history.page.every_act_marked_from" in page and "checkedAgainstActs(markedFrom)" in page
    # the lab's count is of what the note names, so an act the note leaves out is not counted there
    assert 'r.source !== "act_marking"' in page
