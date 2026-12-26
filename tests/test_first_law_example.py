"""The worked example for a new country: one foreign Act through the graph, the hard checks and the database."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "Examples" / "first-law"
ACT = HERE / "care-act-2014-excerpt.xml"


def _reader():
    spec = importlib.util.spec_from_file_location("uk_act", HERE / "uk_act.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


uk_act = _reader()


def test_the_excerpt_is_read_whole_and_meets_every_rule_that_is_not_norways_own():
    graph = uk_act.graph_of(ACT.read_bytes())
    sections = [n for n in graph["nodes"] if n["type"] == "section"]
    assert [s["number"] for s in sections] == ["1", "9", "18", "89"]
    assert sections[2]["id"] == "section:ukpga-2014-23:18"
    wrong, norway = uk_act.problems(graph)
    assert wrong == []
    assert len(norway) == 1  # when the shared schema takes other addresses than Lovdata's, this goes to 0 and the guide is to say so


def test_a_section_quoted_from_another_act_is_not_a_section_of_this_one():
    text = ACT.read_text("utf-8")
    assert "<BlockAmendment" in text  # section 89 quotes a section of another Act
    graph = uk_act.graph_of(ACT.read_bytes())
    assert sum(1 for n in graph["nodes"] if n["type"] == "section") < text.count("<P1 ") + text.count("<P1>")


def test_words_the_reader_would_drop_stop_it():
    changed = ACT.read_bytes().replace(b"<Text>The general duty of a local authority", b"<Unknown>But not on Sundays</Unknown><Text>The general duty of a local authority", 1)
    assert changed != ACT.read_bytes()
    with pytest.raises(SystemExit, match="section 1: the words"):
        uk_act.graph_of(changed)


def test_the_two_commands_in_the_guide_end_in_a_database_with_the_law_in_it(tmp_path):
    graph, builds = tmp_path / "graph.json", tmp_path / "builds"
    subprocess.run([sys.executable, str(HERE / "uk_act.py"), str(ACT), "--out", str(graph)], check=True, capture_output=True)
    done = subprocess.run([sys.executable, str(HERE / "build.py"), str(graph), "--source", "legislation.gov.uk", "--licence", "OGL-UK-3.0",
                           "--attribution", "Contains public sector information licensed under the Open Government Licence v3.0.", "--out", str(builds)],
                          check=True, capture_output=True, text=True)
    with sqlite3.connect(done.stdout.strip()) as db:
        text, = db.execute("SELECT text FROM section WHERE id = 'section:ukpga-2014-23:1'").fetchone()
    assert text.startswith("(1) The general duty of a local authority")
    assert "(a) personal dignity" in text
    assert json.loads(next(builds.glob("b*/build.json")).read_text("utf-8"))["passed"] is True
