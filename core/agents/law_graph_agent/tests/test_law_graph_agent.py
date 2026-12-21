"""Tests for law_graph_agent — offline, deterministic, schema-validated."""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

import pytest

from law_graph_agent.errors import InputError, ValidationError
from law_graph_agent.parser import parse_law_html, parse_path
from law_graph_agent.validate import assert_valid, load_schema, validate_graph

AGENT_DIR = Path(__file__).resolve().parents[1]
SYNTHETIC = AGENT_DIR / "fixtures" / "hol_excerpt.html"
NLOD_EXCERPT = AGENT_DIR / "fixtures" / "nlod_hol_excerpt.xml"

# Real NLOD HOL excerpt (kap 1–3) expected structural counts
NLOD_EXPECTED_SECTIONS = {
    "1-1",
    "1-2",
    "1-3",
    "2-1",
    "2-2",
    "3-1",
    "3-2",
    "3-2a",
    "3-3",
    "3-3a",
    "3-4",
    "3-5",
    "3-6",
    "3-7",
    "3-8",
    "3-9",
    "3-9a",
    "3-9b",
    "3-9c",
    "3-10",
    "3-11",
}


@pytest.fixture(scope="module")
def synthetic_html() -> str:
    return SYNTHETIC.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def nlod_html() -> str:
    return NLOD_EXCERPT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def synthetic_graph(synthetic_html: str) -> dict:
    return parse_law_html(synthetic_html, source=str(SYNTHETIC), validate=True)


@pytest.fixture(scope="module")
def nlod_graph(nlod_html: str) -> dict:
    return parse_law_html(nlod_html, source=str(NLOD_EXCERPT), validate=True)


def _nodes_by_type(graph: dict, node_type: str) -> list[dict]:
    return [node for node in graph["nodes"] if node["type"] == node_type]


def test_schema_loads_and_lists_vedlegg_a_edges():
    schema = load_schema()
    assert schema["version"] == "1.3.0"
    assert "eli" in schema["node_types"]["law"]["required"]
    assert "forskrift" in schema["node_types"]
    assert schema["id_conventions"]["forskrift"] == "forskrift:{lov_id}"
    assert "forskrift" in schema["edge_types"]["HJEMLER"]["from"]
    assert "date_in_force_raw" in schema["node_types"]["law"]["optional"]
    for edge in (
        "HJEMLER",
        "HJEMMEL_IN_TEXT",
        "HENVISER_TIL",
        "TOLKER",
        "FORARBEIDER_TIL",
        "IMPLEMENTERER",
        "ENDRER",
        "OPPHEVER",
    ):
        assert edge in schema["edge_types"]


def test_synthetic_structure_extraction(synthetic_graph: dict):
    laws = _nodes_by_type(synthetic_graph, "law")
    chapters = _nodes_by_type(synthetic_graph, "chapter")
    sections = _nodes_by_type(synthetic_graph, "section")
    paragraphs = _nodes_by_type(synthetic_graph, "paragraph")

    assert len(laws) == 1
    assert laws[0]["lov_id"] == "2011-06-24-30"
    assert laws[0]["eli"] == "https://lovdata.no/eli/lov/2011/06/24/30"
    assert {c["number"] for c in chapters} >= {"1", "2", "3"}
    assert {"1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "3-7"} <= {s["number"] for s in sections}
    assert len(paragraphs) >= 8


def test_nlod_eli_and_validity_from_header(nlod_graph: dict):
    """Canonical ELI; multi-date header keeps raw and leaves valid_from null."""
    law = _nodes_by_type(nlod_graph, "law")[0]
    assert law["eli"] == "https://lovdata.no/eli/lov/2011/06/24/30"
    # Fixture: 2012-01-01, 2012-07-01, 2014-04-01, 2016-01-01 → not a single ISO
    assert law["valid_from"] is None
    assert law["valid_to"] is None
    assert "2012-01-01" in law["date_in_force_raw"]
    # Law-level date must not be stamped onto sections/edges
    for node in nlod_graph["nodes"]:
        if node["type"] == "law":
            continue
        assert node.get("valid_from") in (None, ) or "valid_from" not in node
    for edge in nlod_graph["edges"]:
        assert edge.get("valid_from") in (None, ) or "valid_from" not in edge


def test_law_missing_eli_rejected():
    schema = load_schema()
    graph = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [{"id": "law:1", "type": "law", "title": "Lov"}],
        "edges": [],
    }
    errors = validate_graph(graph, schema)
    assert any("missing required field: eli" in e for e in errors)


def test_relative_eli_rejected_by_validator():
    schema = load_schema()
    graph = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [
            {
                "id": "law:1",
                "type": "law",
                "title": "Lov",
                "eli": "/eli/lov/2011/06/24/30",
            }
        ],
        "edges": [],
    }
    errors = validate_graph(graph, schema)
    assert any("eli must be an ELI path/URL" in e or "eli must be" in e for e in errors)


def test_nlod_real_excerpt_counts(nlod_graph: dict):
    sections = _nodes_by_type(nlod_graph, "section")
    chapters = _nodes_by_type(nlod_graph, "chapter")
    paragraphs = _nodes_by_type(nlod_graph, "paragraph")
    assert {s["number"] for s in sections} == NLOD_EXPECTED_SECTIONS
    assert len(sections) == 21
    assert {c["number"] for c in chapters} >= {"1", "2", "3"}
    # Direct ledd + list punkter from real NLOD markup
    assert len(paragraphs) >= 40
    # Titles must not start with leftover ". "
    assert all(not s["title"].startswith(". ") for s in sections)
    # Letter suffix preserved without swallowing following words
    assert any(s["number"] == "3-2a" for s in sections)
    assert any(s["number"] == "3-9a" for s in sections)


def test_nlod_excludes_changes_to_parent_as_ledd(nlod_graph: dict):
    paragraphs = _nodes_by_type(nlod_graph, "paragraph")
    assert not any("Endret ved lov" in p["text"] for p in paragraphs)
    assert not any(p["text"].startswith("Tilføyd ved lov") for p in paragraphs)


def test_reference_ids_globally_unique(nlod_graph: dict):
    ids = [n["id"] for n in nlod_graph["nodes"]]
    assert len(ids) == len(set(ids))
    edge_ids = [e["id"] for e in nlod_graph["edges"]]
    assert len(edge_ids) == len(set(edge_ids))


def test_section_number_regex_does_not_swallow_words():
    from law_graph_agent.parser import _parse_section_number

    assert _parse_section_number("§ 19 og") == "19"
    assert _parse_section_number("§ 33 første") == "33"
    assert _parse_section_number("§ 3-2a") == "3-2a"
    assert _parse_section_number("§ 3-2 a.") == "3-2a"
    assert _parse_section_number("§ 4A-2") == "4A-2"
    assert _parse_section_number("§ 5-6lov") == "5-6"
    assert _parse_section_number("§§ 3 og 4") == "3"


def test_condition_and_reference_extraction(nlod_graph: dict):
    conditions = _nodes_by_type(nlod_graph, "condition")
    references = _nodes_by_type(nlod_graph, "reference")
    henviser = [e for e in nlod_graph["edges"] if e["type"] == "HENVISER_TIL"]
    endrer = [e for e in nlod_graph["edges"] if e["type"] == "ENDRER"]
    opphever = [e for e in nlod_graph["edges"] if e["type"] == "OPPHEVER"]

    assert henviser
    assert any("helsepersonelloven" in r["citation"].lower() for r in references)
    # Metadata ENDRER / OPPHEVER against earlier laws
    assert endrer or opphever
    # No self OPPHEVER law → own repealed section
    section_ids = {n["id"] for n in _nodes_by_type(nlod_graph, "section")}
    law_id = _nodes_by_type(nlod_graph, "law")[0]["id"]
    for edge in opphever:
        assert not (edge["from"] == law_id and edge["to"] in section_ids)
    # Conditions should not fire on every "når"/"vilkår" alone in long sentences without triggers
    for condition in conditions:
        assert condition.get("trigger") in {
            "dersom",
            "hvis",
            "med mindre",
            "forutsatt at",
            "i den utstrekning",
            "vilkår for",
            None,
        }


def test_schema_validation_passes(nlod_graph: dict, synthetic_graph: dict):
    assert validate_graph(nlod_graph, load_schema()) == []
    assert validate_graph(synthetic_graph, load_schema()) == []


def test_deterministic_output(nlod_html: str):
    first = parse_law_html(nlod_html, source="fixture", validate=True)
    second = parse_law_html(nlod_html, source="fixture", validate=True)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_parse_path_files():
    assert parse_path(NLOD_EXCERPT)["meta"]["law_id"] == "2011-06-24-30"
    assert parse_path(SYNTHETIC)["meta"]["law_id"] == "2011-06-24-30"


def test_tar_requires_member(tmp_path: Path, nlod_html: str):
    archive = tmp_path / "gjeldende-lover.tar.bz2"
    member_name = "nl/nl-20110624-030.xml"
    member_path = tmp_path / "nl-20110624-030.xml"
    member_path.write_text(nlod_html, encoding="utf-8")
    with tarfile.open(archive, "w:bz2") as tar:
        tar.add(member_path, arcname=member_name)

    with pytest.raises(InputError, match="--member"):
        parse_path(archive)

    graph = parse_path(archive, member=member_name)
    assert graph["meta"]["law_id"] == "2011-06-24-30"
    assert len(_nodes_by_type(graph, "section")) == 21


def test_empty_input_fails():
    with pytest.raises(InputError, match="empty"):
        parse_law_html("   ")


def test_truncated_document_fails_instead_of_yielding_a_partial_graph(nlod_html: str):
    cut = nlod_html[: len(nlod_html) * 6 // 10]
    with pytest.raises(InputError, match="truncated"):
        parse_law_html(cut, source="cut.xml")


def test_truncated_file_fails_on_the_command_line(tmp_path: Path, nlod_html: str, capsys):
    from law_graph_agent.cli import main

    cut = tmp_path / "cut.xml"
    cut.write_text(nlod_html[: len(nlod_html) * 6 // 10], encoding="utf-8")
    assert main([str(cut), "--validate-only"]) == 1
    assert "truncated" in capsys.readouterr().err


def test_negative_schema_reversed_contains():
    schema = load_schema()
    graph = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [
            {
                "id": "law:1",
                "type": "law",
                "title": "Lov",
                "eli": "https://lovdata.no/eli/lov/2000/01/01/1",
            },
            {
                "id": "chapter:1:1",
                "type": "chapter",
                "law_id": "law:1",
                "number": "1",
                "title": "Kap",
            },
        ],
        "edges": [
            {
                "id": "edge:bad",
                "type": "CONTAINS",
                "from": "chapter:1:1",
                "to": "law:1",
            }
        ],
    }
    errors = validate_graph(graph, schema)
    assert any("forbids from type" in e or "forbids to type" in e for e in errors)


def test_negative_schema_duplicate_ids_and_dangling_parent():
    schema = load_schema()
    graph = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [
            {
                "id": "law:1",
                "type": "law",
                "title": "Lov",
                "eli": "https://lovdata.no/eli/lov/2000/01/01/1",
            },
            {
                "id": "law:1",
                "type": "law",
                "title": "Dup",
                "eli": "https://lovdata.no/eli/lov/2000/01/01/1",
            },
            {
                "id": "section:1:1",
                "type": "section",
                "law_id": "law:missing",
                "chapter_id": "chapter:missing",
                "number": "1",
                "title": "X",
            },
        ],
        "edges": [
            {"id": "e1", "type": "HENVISER_TIL", "from": "law:1", "to": "section:1:1"},
            {"id": "e1", "type": "HENVISER_TIL", "from": "law:1", "to": "section:1:1"},
        ],
    }
    errors = validate_graph(graph, schema)
    assert any("duplicate node id" in e for e in errors)
    assert any("duplicate edge id" in e for e in errors)
    assert any("dangling parent" in e for e in errors)


def test_negative_unknown_edge_type_no_hardcoded_fallback():
    schema = load_schema()
    graph = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [
            {
                "id": "law:1",
                "type": "law",
                "title": "Lov",
                "eli": "https://lovdata.no/eli/lov/2000/01/01/1",
            }
        ],
        "edges": [{"id": "e1", "type": "NOT_A_REAL_EDGE", "from": "law:1", "to": "law:1"}],
    }
    errors = validate_graph(graph, schema)
    assert any("unknown type" in e for e in errors)


def test_negative_invented_validity_date_rejected():
    schema = load_schema()
    graph = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [
            {
                "id": "law:1",
                "type": "law",
                "title": "Lov",
                "eli": "https://lovdata.no/eli/lov/2000/01/01/1",
                "valid_from": "not-a-date",
            }
        ],
        "edges": [],
    }
    errors = validate_graph(graph, schema)
    assert any("valid_from must be null or YYYY-MM-DD" in e for e in errors)


def test_assert_valid_raises():
    with pytest.raises(ValidationError):
        assert_valid({"meta": {}, "nodes": [], "edges": []})


# ---------------------------------------------------------------- document kind


def _document(graph: dict) -> dict:
    return next(n for n in graph["nodes"] if n["type"] in {"law", "forskrift"})


@pytest.mark.parametrize(
    "source",
    ["hol.xml", "forskrift/hol.xml", "for-review-hol.xml", "FOR-2011-06-24-30.xml", "pack/forskrift/nl-20110624-030.xml"],
)
def test_statute_stays_a_law_whatever_the_file_is_called(nlod_html: str, source: str):
    """The header says LOV / NL/lov; a directory or filename must not override it."""
    doc = _document(parse_law_html(nlod_html, source=source))
    assert doc["type"] == "law"
    assert doc["id"] == "law:2011-06-24-30"
    assert doc["eli"] == "https://lovdata.no/eli/lov/2011/06/24/30"


def test_header_metadata_marks_a_regulation_under_any_path(nlod_html: str):
    as_regulation = (
        nlod_html.replace("LOV-2011-06-24-30", "FOR-2011-06-24-30")
        .replace("NL/lov/2011-06-24-30", "SF/forskrift/2011-06-24-30")
        .replace("/eli/lov/2011/06/24/30", "/eli/forskrift/2011/06/24/30")
    )
    for source in ("hol.xml", "nl/nl-20110624-030.xml"):
        doc = _document(parse_law_html(as_regulation, source=source))
        assert (doc["type"], doc["id"]) == ("forskrift", "forskrift:2011-06-24-30")
        assert "/eli/forskrift/" in doc["eli"]


def test_filename_pattern_is_the_only_path_fallback():
    from bs4 import BeautifulSoup

    from law_graph_agent.parser import _detect_document_kind

    bare = BeautifulSoup("<html><body><p>no header</p></body></html>", "lxml")
    assert _detect_document_kind(bare, "sf/sf-20111216-1256.xml") == "forskrift"
    assert _detect_document_kind(bare, "forskrift/anything.xml") == "law"
    assert _detect_document_kind(bare, "for-review.xml") == "law"
    assert _detect_document_kind(bare, None) == "law"


@pytest.mark.parametrize(
    "node_type, node_id, eli, expected",
    [
        ("forskrift", "forskrift:2011-06-24-30", "https://lovdata.no/eli/lov/2011/06/24/30", "is a forskrift but its eli is a law ELI"),
        ("law", "law:2011-12-16-1256", "https://lovdata.no/eli/forskrift/2011/12/16/1256", "is a law but its eli is a forskrift ELI"),
    ],
)
def test_validator_rejects_eli_of_the_other_kind(node_type: str, node_id: str, eli: str, expected: str):
    schema = load_schema()
    graph = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [{"id": node_id, "type": node_type, "title": "T", "eli": eli, "lov_id": node_id.split(":", 1)[1]}],
        "edges": [],
    }
    assert any(expected in error for error in validate_graph(graph, schema))
