"""The check of the law graph that a build runs on whatever packs it read (scripts/check_graph.py)."""

from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

import pytest

from test_publish import LAW_FILE, REG_FILE, pack

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


check_graph = load("check_graph", ROOT / "scripts" / "check_graph.py")
build = load("build_corpus_graph_for_check", ROOT / "core" / "agents" / "law_graph_agent" / "benchmarks" / "build_corpus_graph.py")


@pytest.fixture
def graph(tmp_path, monkeypatch):
    monkeypatch.setattr(check_graph, "FEWEST_DOCUMENTS", 2)
    monkeypatch.setattr(check_graph, "FEWEST_SECTIONS", 3)
    return build.build_corpus_graph(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE}),
                                    pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE}))


def test_a_sound_graph_passes_and_says_what_it_saw(graph):
    failed, seen = check_graph.check(graph)
    assert failed == [] and seen["documents"] == 2 and seen["sections"] == 3 and seen["laws"] == 1


def broken(graph, how):
    bad = copy.deepcopy(graph)
    how(bad)
    return check_graph.check(bad)[0]


def test_each_fault_is_found_and_named(graph):
    section = next(n for n in graph["nodes"] if n["type"] == "section")
    assert any("stand twice" in f for f in broken(graph, lambda g: g["nodes"].append(dict(section))))
    assert any("not there" in f for f in broken(graph, lambda g: g["edges"].append({"id": "edge:HENVISER_TIL:a:b:999", "type": "HENVISER_TIL", "from": section["id"], "to": "section:gone:x"})))
    assert any("no document or under no heading" in f for f in broken(graph, lambda g: next(n for n in g["nodes"] if n["id"] == section["id"]).update(chapter_id="chapter:gone:1")))
    assert any("left out" in f for f in broken(graph, lambda g: g["meta"].update(files_left_out=[{"file": "nl/x.xml", "pack": "laws", "reason": "no sections"}])))
    assert any("schema check" in f for f in broken(graph, lambda g: next(n for n in g["nodes"] if n["type"] == "law").pop("title")))


def test_a_graph_far_too_small_is_not_the_packs_whole(graph, monkeypatch):
    monkeypatch.setattr(check_graph, "FEWEST_DOCUMENTS", 4000)
    assert any("is not Lovdata's two packs whole" in f for f in check_graph.check(graph)[0])


def test_the_build_script_runs_the_check_before_the_build():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert script.index("scripts/check_graph.py") < script.index("-m ogl_publish build")
