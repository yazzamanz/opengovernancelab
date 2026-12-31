"""A Norwegian working title for the new EU acts (issue #1366): drafts by an AI model that reach a build only through --model-drafts, each row with its marks, beside the official title."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest

from ogl_publish import api, privacy
from ogl_publish.build import Build, Input
from ogl_publish.steps import euchanges, eutitles, modeltext
from ogl_publish.tvilling import marks, rules
from ogl_publish.tvilling.common import Source

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "core/publish/drafts/model_drafts.jsonl"
SUBJECT = "on nature restoration and amending Regulation (EU) 2022/869"
LINE = {"kind": "eu_title_no", "id": "eu-title-no-32024r1991", "celex": "32024R1991", "english": SUBJECT, "norwegian": "om restaurering av natur og om endring av forordning (EU) 2022/869",
        "written_on": "2026-12-30", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed"}
ACT = {"celex": "32024R1991", "state": "no_decision", "designation": "Forordning (EU) 2024/1991", "subject": SUBJECT, "title": "Regulation (EU) 2024/1991 of the European Parliament and of the Council of 24 June 2024 " + SUBJECT,
       "kind": "regulation", "adopted": "2024-06-24", "end_of_validity": None, "by_parliament_and_council": True, "url": "https://eur-lex.europa.eu/eli/reg/2024/1991/oj", "changes": [], "documents": [],
       "decisions": [], "may_concern_kommuner": False, "review_status": "unreviewed"}


def _build(tmp_path: Path, *lines: dict, acts: tuple[dict, ...] = (ACT,)) -> Build:
    path = tmp_path / "drafts.jsonl"
    path.write_text("".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines), "utf-8")
    inputs = [Input(name=modeltext.INPUT, path=str(path), source="this project's drafts by a language model", licence=None, licence_verified=False, attribution="Utkast")]
    if acts is not None:
        inputs += [Input(name=name, path=str(path), source=name, licence=None, licence_verified=False, attribution=name) for name in ("eu_new_acts", "laws_pack", "regulations_pack")]
    build = Build(inputs)
    if acts is not None:
        build.add(euchanges.EU_CHANGE, [dict(a) for a in acts])
    eutitles.run(build, {})
    return build


def _failed(build: Build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_a_marked_line_becomes_a_row_that_says_who_translated_it(tmp_path):
    build = _build(tmp_path, LINE)
    assert _failed(build) == []
    (row,) = build.rows("eu_title_no")
    assert row["mark"] == "Norsk arbeidstittel, oversatt av KI (Prøvemodell 1, 30.12.2026) – ikke validert" and row["review_status"] == "unreviewed"
    assert row["english"] == SUBJECT and row["norwegian"] == LINE["norwegian"]
    assert build.notes["eu_title_no"] == {"lines": 1, "rows": 1, "acts": 1, "reviewed": 0, "not_used": {}}
    assert modeltext.MARKS_HELD_BY["eu_title_no"] == eutitles.MARKING and "eu_title_no" in modeltext.NOT_THROUGH_THE_GATE and modeltext.OTHER_KINDS["eu_title_no"] == eutitles.KIND


@pytest.mark.parametrize("wrong", [{"review_status": "reviewed"}, {"generated_by": {"model": "x"}}, {"generated_by": None}, {"written_on": "i går"}, {"celex": "2024/1991"},
                                   {"norwegian": ""}, {"norwegian": SUBJECT}, {"english": " "}, {"figure": 4}])
def test_one_line_without_its_marks_stops_the_build(tmp_path, wrong):
    assert "EU titles in Norwegian: every line is marked and made as it must be" in _failed(_build(tmp_path, {**LINE, **wrong}))


def test_an_act_has_one_translation(tmp_path):
    assert "EU titles in Norwegian: an act has one translation" in _failed(_build(tmp_path, LINE, {**LINE, "id": "eu-title-no-2"}))


def test_a_line_whose_act_is_gone_or_whose_english_words_have_changed_is_not_used_and_is_counted(tmp_path):
    other = {**LINE, "id": "eu-title-no-32024r0001", "celex": "32024R0001"}
    changed = {**ACT, "subject": SUBJECT + " (recast)"}
    build = _build(tmp_path, LINE, other, acts=(changed,))
    assert _failed(build) == [] and build.rows("eu_title_no") == []
    assert build.notes["eu_title_no"]["not_used"] == {"act_not_in_eu_change": 1, "english_words_have_changed": 1}


def test_a_build_without_the_eu_acts_has_no_table_of_titles(tmp_path):
    build = _build(tmp_path, LINE, acts=None)
    assert "eu_title_no" not in build.tables and _failed(build) == []


def _db(*titles: dict) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("create table document (id, title, short_title)")
    db.execute('create table eu_change (celex, state, designation, subject, title, kind, adopted, end_of_validity, url, review_status, changes, documents, decisions, by_parliament_and_council, may_concern_kommuner)')
    db.execute("insert into eu_change values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (*(ACT[k] for k in ("celex", "state", "designation", "subject", "title", "kind", "adopted", "end_of_validity", "url", "review_status")), "[]", "[]", "[]", 1, 0))
    if titles:
        db.execute("create table eu_title_no (celex, english, norwegian, written_on, generated_by, review_status, mark)")
        for t in titles:
            db.execute("insert into eu_title_no values (?, ?, ?, ?, ?, ?, ?)", (t["celex"], t["english"], t["norwegian"], t["written_on"], json.dumps(t["generated_by"]), t["review_status"], eutitles.mark(t)))
    return db


def test_the_route_gives_the_working_title_beside_the_official_one_with_its_marks():
    (act,) = api.eu_changes_of(_db())["acts"]
    assert act["norwegian_title"] is None and api.eu_changes_tables(_db()) == ("eu_change",)
    db = _db(LINE)
    (act,) = api.eu_changes_of(db)["acts"]
    assert act["title"] == ACT["title"] and act["subject"] == SUBJECT, "the official title stays"
    assert act["norwegian_title"] == {"text": LINE["norwegian"], "translates": SUBJECT, "mark": eutitles.mark(LINE), "written_on": "2026-12-30",
                                      "generated_by": LINE["generated_by"], "review_status": "unreviewed"}
    assert api.EU_TITLE_NO_IS not in api.eu_changes_caveats(_db()) and api.EU_TITLE_NO_IS in api.eu_changes_caveats(db)
    assert api.eu_changes_tables(db) == ("eu_change", "eu_title_no") and api.EU_TITLE_NO_IS in api.NORWEGIAN and api.EU_TITLE_NO_IS in api.NORWEGIAN_SHORT


def test_tvilling_puts_the_title_and_its_mark_on_the_row_and_says_where_ai_words_go(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "pyramid.json").write_text(json.dumps({"nodes": []}), "utf-8")
    act = {"designation": ACT["designation"], "subject": SUBJECT, "adopted": ACT["adopted"], "url": ACT["url"], "documents": [], "decisions": []}
    (data / "eu_changes.json").write_text(json.dumps({"acts": [{**act, "norwegian_title": api.eu_changes_of(_db(LINE))["acts"][0]["norwegian_title"]}, {**act, "norwegian_title": None}]}), "utf-8")
    first, second = rules.eu_waiting(Source(tmp_path))["eu"]
    assert first[1] == SUBJECT and first[6] == [LINE["norwegian"], eutitles.mark(LINE)] and len(second) == 6, "a row with no draft shows only the official title"
    assert marks.PLACES[("eu_changes.json", "/acts[]/norwegian_title")] == ("data.json eu",)
    assert [place for place, _ in marks.marked({"acts": [{"norwegian_title": {"generated_by": LINE["generated_by"], "review_status": "unreviewed"}}]})] == ["/acts[]/norwegian_title"]


def test_the_page_finds_an_act_by_its_norwegian_title_and_shows_the_mark_where_it_stands():
    src = ROOT / "site/tvilling/src"
    assert "r.name, r.nb," in (src / "tilstand.js").read_text("utf-8"), "search reads the Norwegian title"
    flater = (src / "flater.js").read_text("utf-8")
    assert 'name: e[0] + ": " + e[1],' in flater and "nb: e[6]?.[0]" in flater and "nbm: e[6]?.[1]" in flater and "[[r.nbm, r.nb]]" in flater
    assert 'el("small", { class: "nbt" }, kim(), r.nb, el("span", {}, r.nbm))' in (src / "tabell.js").read_text("utf-8")
    assert "Titlene er på engelsk, så søk med engelske ord" not in (src / "sporsmal.js").read_text("utf-8")


def test_every_line_in_the_repository_is_marked_translates_an_act_once_and_keeps_its_numbers():
    lines = [d for d in map(json.loads, FILE.read_text("utf-8").splitlines()) if d.get("kind") == eutitles.KIND]
    assert len(lines) >= 430 and [d["id"] for d in lines if eutitles.made_wrong(d)] == []
    assert len({d["celex"] for d in lines}) == len({d["id"] for d in lines}) == len(lines)
    number = re.compile(r"\d+/\d+")
    assert [d["celex"] for d in lines if sorted(number.findall(d["english"])) != sorted(number.findall(d["norwegian"]))] == [], "every act the title names is named in the Norwegian too"
    assert all(d["id"] == "eu-title-no-" + d["celex"].lower() for d in lines)
    rows = [{**{k: d[k] for k in ("celex", "english", "norwegian", "written_on", "generated_by", "review_status")}, "mark": eutitles.mark(d)} for d in lines]
    assert list(privacy.table_faults(eutitles.EU_TITLE_NO, rows)) == []
