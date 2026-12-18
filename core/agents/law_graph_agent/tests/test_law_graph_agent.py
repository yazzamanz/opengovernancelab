"""Tests for law_graph_agent — offline, deterministic, schema-validated."""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

import pytest

from law_graph_agent.parser import parse_law_html, parse_path
from law_graph_agent.validate import load_schema, validate_graph

AGENT_DIR = Path(__file__).resolve().parents[1]
FIXTURE = AGENT_DIR / "fixtures" / "hol_excerpt.html"


@pytest.fixture(scope="module")
def fixture_html() -> str:
    return FIXTURE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def graph(fixture_html: str) -> dict:
    return parse_law_html(fixture_html, source=str(FIXTURE), validate=True)


def _nodes_by_type(graph: dict, node_type: str) -> list[dict]:
    return [node for node in graph["nodes"] if node["type"] == node_type]


def test_schema_loads_and_lists_vedlegg_a_edges():
    schema = load_schema()
    assert schema["version"] == "1.0.0"
    for edge in (
        "HJEMLER",
        "HENVISER_TIL",
        "TOLKER",
        "FORARBEIDER_TIL",
        "IMPLEMENTERER",
        "ENDRER",
        "OPPHEVER",
    ):
        assert edge in schema["edge_types"]


def test_structure_extraction(graph: dict):
    laws = _nodes_by_type(graph, "law")
    chapters = _nodes_by_type(graph, "chapter")
    sections = _nodes_by_type(graph, "section")
    paragraphs = _nodes_by_type(graph, "paragraph")

    assert len(laws) == 1
    assert laws[0]["lov_id"] == "2011-06-24-30"
    assert "helse- og omsorgstjenesteloven" in laws[0]["title"].lower()

    assert {c["number"] for c in chapters} >= {"1", "2", "3"}
    section_numbers = {s["number"] for s in sections}
    assert {"1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "3-7"} <= section_numbers
    assert len(paragraphs) >= 8

    contains = [e for e in graph["edges"] if e["type"] == "CONTAINS"]
    assert contains, "expected hierarchical CONTAINS edges"


def test_condition_and_reference_extraction(graph: dict):
    conditions = _nodes_by_type(graph, "condition")
    references = _nodes_by_type(graph, "reference")
    henviser = [e for e in graph["edges"] if e["type"] == "HENVISER_TIL"]
    opphever = [e for e in graph["edges"] if e["type"] == "OPPHEVER"]

    assert conditions, "expected conditional phrasing nodes (dersom/når/med mindre/...)"
    assert any("dersom" in (c.get("trigger") or "") for c in conditions)

    citations = " ".join(r["citation"].lower() for r in references)
    assert "helsepersonelloven" in citations
    assert henviser, "expected HENVISER_TIL edges"
    assert opphever, "expected OPPHEVER edge for § 3-7"


def test_schema_validation_passes(graph: dict):
    errors = validate_graph(graph, load_schema())
    assert errors == []


def test_deterministic_output(fixture_html: str):
    first = parse_law_html(fixture_html, source="fixture", validate=True)
    second = parse_law_html(fixture_html, source="fixture", validate=True)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    assert first["meta"]["input_sha256"] == second["meta"]["input_sha256"]


def test_parse_path_html():
    graph = parse_path(FIXTURE)
    assert graph["meta"]["law_id"] == "2011-06-24-30"


def test_parse_tar_bz2(tmp_path: Path, fixture_html: str):
    archive = tmp_path / "gjeldende-lover.tar.bz2"
    member_name = "lover/2011-06-24-30.html"
    with tarfile.open(archive, "w:bz2") as tar:
        member_path = tmp_path / "2011-06-24-30.html"
        member_path.write_text(fixture_html, encoding="utf-8")
        tar.add(member_path, arcname=member_name)

    graph = parse_path(archive, member=member_name)
    assert graph["meta"]["law_id"] == "2011-06-24-30"
    assert validate_graph(graph) == []
