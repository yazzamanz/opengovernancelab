"""Which decision sheets a changed section takes with it (issue #520): the list for whoever renews them, and the check in the build script."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import decision_sheets  # noqa: E402
from ogl_publish.decisionsheet import check, cited_sections, sections_fingerprint  # noqa: E402
from ogl_publish.modeltext import Sources  # noqa: E402
from ogl_publish.store import load  # noqa: E402

import test_model_text_gate as gate  # noqa: E402
from test_decision_sheet import build_with, sheet  # noqa: E402
from test_model_text_gate import S1  # noqa: E402

SCRIPT = ROOT / "scripts" / "netlify_build.sh"
OTHER_WORDS = "Prøving koster penger."


def database(folder: Path, monkeypatch, *sheets: dict, changed: bool = False, **figures) -> Path:
    """A build with the sheets, loaded. With ``changed`` a word outside every quote of § 1 is another one."""
    folder.mkdir()
    with monkeypatch.context() as patch:
        if changed:
            law = gate.graph()
            for node in law["nodes"]:
                if node.get("text") == "Prøving er gratis.":
                    node["text"] = OTHER_WORDS
            patch.setattr(gate, "graph", lambda: law)
        build = build_with(folder, *sheets, **figures)
    for name in ("service_area_cost", "service_area_cost_kommune"):   # the stand-in rows lack columns a real build has; the gate has read them
        del build.tables[name], build._rows[name]
    build.inputs = [replace(i, licence=i.licence or "Apache-2.0") for i in build.inputs]
    return load(build.write(folder / "builds"), folder / "served")


def drafts(tmp_path: Path, *sheets: dict) -> Path:
    path = tmp_path / "drafts.jsonl"
    path.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in ({"id": "x", "kind": "description"}, *sheets)), "utf-8")
    return path


def live(tmp_path: Path, *ids: str) -> Path:
    folder = tmp_path / "live"
    folder.mkdir()
    (folder / "decision_sheets.json").write_text(json.dumps({"sheets": [{"id": i} for i in ids], "left_out": []}), "utf-8")
    return folder


def test_the_list_gives_the_checksum_the_build_accepts_and_the_section_that_changed(tmp_path, monkeypatch, capsys):
    old, new = database(tmp_path / "old", monkeypatch, sheet()), database(tmp_path / "new", monkeypatch, sheet(), changed=True)
    file = drafts(tmp_path, sheet())
    assert decision_sheets.main(["list", str(old), "--drafts", str(file)]) == 0
    assert "0 of 1 decision sheets are affected" in capsys.readouterr().out
    assert decision_sheets.main(["list", str(new), "--drafts", str(file), "--before", str(old)]) == 1
    said = capsys.readouterr().out
    assert "care-4032" in said and sheet()["sections_sha256"] in said and f"sections with another text: {S1}\n" in said
    now = re.search(r"after a reread:  ([0-9a-f]{64})", said).group(1)
    renewed = database(tmp_path / "renewed", monkeypatch, sheet(sections_sha256=now), changed=True)
    assert decision_sheets.refused_in(renewed) == [], "the build takes the sheet with the checksum the list gave"
    assert decision_sheets.main(["list", str(new), "--drafts", str(file)]) == 1 and f"read again: {S1}\n" in capsys.readouterr().out


def test_the_list_names_a_citation_that_leads_nowhere_and_gives_no_checksum(tmp_path, monkeypatch, capsys):
    made = sheet()
    made["facts"]["duty"]["citations"] = [{"citation": "prøveloven § 99", "role": None}]
    assert decision_sheets.main(["list", str(database(tmp_path / "b", monkeypatch, made)), "--drafts", str(drafts(tmp_path, made))]) == 1
    said = capsys.readouterr().out
    assert "leads nowhere: fact duty (section_not_in_build)" in said and "after a reread:  none" in said


def test_the_list_counts_the_same_sections_as_the_gate(tmp_path):
    build = build_with(tmp_path, sheet())
    sources = Sources.of(build.rows("document"), build.rows("section"))
    cited, missing = cited_sections(sheet(), sources)
    row, _ = check(sheet(), sources, {n: (t, build.rows(n)) for n, t in build.tables.items()}, set())
    assert missing == [] and sections_fingerprint(cited) == sheet()["sections_sha256"]
    assert set(cited) == {s["section_id"] for f in row["facts"] for s in f["sections"]}


@pytest.mark.parametrize("stop, code", [([], 0), (["--stop"], 1)])
def test_a_live_sheet_lost_to_a_changed_section_is_named_and_stops_a_preview(tmp_path, monkeypatch, capsys, stop, code):
    new = database(tmp_path / "new", monkeypatch, sheet(), changed=True)
    assert decision_sheets.main(["check", str(new), str(live(tmp_path, "care-4032")), *stop]) == code
    said = capsys.readouterr().err
    assert "WARNING: decision sheet care-4032 is left out (ON THE LIVE SITE NOW): sections_changed: " in said and "scripts/decision_sheets.py list" in said


def test_a_sheet_that_is_not_live_or_lost_to_a_figure_warns_and_never_stops(tmp_path, monkeypatch, capsys):
    new = database(tmp_path / "new", monkeypatch, sheet(), changed=True)
    folder = live(tmp_path, "another")
    assert decision_sheets.main(["check", str(new), str(folder), "--stop"]) == 0 and "not on the live site either" in capsys.readouterr().err
    (folder / "decision_sheets.json").unlink()
    assert decision_sheets.main(["check", str(new), str(folder), "--stop"]) == 0 and "not compared with the live site" in capsys.readouterr().err
    figure = database(tmp_path / "figure", monkeypatch, sheet(), net=12346)
    (folder / "decision_sheets.json").write_text('{"sheets": [{"id": "care-4032"}]}', "utf-8")
    assert decision_sheets.main(["check", str(figure), str(folder), "--stop"]) == 0 and "figures_changed" in capsys.readouterr().err


def test_a_build_with_every_sheet_says_so(tmp_path, monkeypatch, capsys):
    assert decision_sheets.main(["check", str(database(tmp_path / "b", monkeypatch, sheet())), str(live(tmp_path, "care-4032")), "--stop"]) == 0
    said = capsys.readouterr()
    assert said.out == "[sheets] no decision sheet is left out\n" and said.err == ""


@pytest.mark.parametrize("context, stops", [("deploy-preview", True), ("production", False), ("", False)])
def test_the_build_script_stops_only_a_deploy_preview(context, stops):
    script = SCRIPT.read_text("utf-8")
    lines = script[script.index("stop=()\n"):]
    lines = lines[:lines.index("\n", lines.index("scripts/decision_sheets.py")) + 1]
    run = subprocess.run(["bash", "-euo", "pipefail", "-c", lines], capture_output=True, text=True, check=True,
                         env={"PATH": "/usr/bin:/bin", "PYTHON": "echo", "WORK": "work", "build": "b", "CONTEXT": context})
    assert run.stdout == "scripts/decision_sheets.py check work/served/b.sqlite work/live" + (" --stop" if stops else "") + "\n"


def test_the_build_script_fetches_the_live_sheets_first_and_checks_before_it_writes_the_site():
    script = SCRIPT.read_text("utf-8")
    assert script.index('"$LIVE/data/decision_sheets.json"') < script.index("scripts/decision_sheets.py check") < script.index("-m ogl_publish export")


def summary(tmp_path: Path, monkeypatch, live_note: dict | None, new_note: dict) -> int:
    """What ``check --stop`` answers for the country's summary, with every decision sheet in place."""
    folder = live(tmp_path, "care-4032")
    if live_note is not None:
        (folder / "build.json").write_text(json.dumps({"notes": {"country_brief": live_note}}), "utf-8")
    monkeypatch.setattr(decision_sheets, "opened", lambda path: None)
    monkeypatch.setattr(decision_sheets, "manifest_of", lambda db: {"notes": {"country_brief": new_note}})
    return decision_sheets.main(["check", "new.sqlite", str(folder), "--stop"])


SHOWN = {"shown": 1, "refused": [], "figures": {"rules:circular_requirements": 1005, "pop:80+:2040": 462112}}
OUT = {"shown": 0, "refused": [{"region_code": "EAK", "reasons": ["figures_changed: abc"]}]}


def test_a_preview_stops_when_our_own_count_takes_the_countrys_summary_off_the_live_site(tmp_path, monkeypatch, capsys):
    assert summary(tmp_path, monkeypatch, SHOWN, {**OUT, "figures": {"rules:circular_requirements": 1850, "pop:80+:2040": 462112}}) == 1
    said = capsys.readouterr().err
    assert "ON THE LIVE SITE NOW" in said and "rules:circular_requirements 1005 -> 1850" in said and "figures_changed: abc" in said and "When the country's summary goes out" in said


def test_a_preview_stops_when_the_summary_is_lost_to_its_own_form(tmp_path, monkeypatch):
    assert summary(tmp_path, monkeypatch, SHOWN, {"shown": 0, "refused": [{"region_code": "EAK", "reasons": ["fact_not_held: rules:x"]}], "figures": {}}) == 1


@pytest.mark.parametrize("live_note, new_note, words", [
    (SHOWN, {**OUT, "figures": {"rules:circular_requirements": 1009, "pop:80+:2040": 470000}}, "ON THE LIVE SITE NOW"),   # only SSB's figure moved
    ({**OUT, "figures": {"rules:circular_requirements": 1005}}, {**OUT, "figures": {"rules:circular_requirements": 1850}}, "not on the live site either"),
    (None, {**OUT, "figures": {"rules:circular_requirements": 1850}}, "not compared with the live site")])
def test_a_summary_lost_to_ssb_or_not_live_warns_and_never_stops(tmp_path, monkeypatch, capsys, live_note, new_note, words):
    assert summary(tmp_path, monkeypatch, live_note, new_note) == 0 and words in capsys.readouterr().err


def test_a_summary_that_is_shown_says_nothing(tmp_path, monkeypatch, capsys):
    assert summary(tmp_path, monkeypatch, SHOWN, SHOWN) == 0 and capsys.readouterr().err == ""
