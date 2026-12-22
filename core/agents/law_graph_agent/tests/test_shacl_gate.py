"""SHACL publication-gate tests: injected defects D1–D3 must all fail pyshacl."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from law_graph_agent.parser import parse_law_html
from law_graph_agent.shacl_validate import validate_graph_shacl

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "shacl_valid_graph.json"


@pytest.fixture(scope="module")
def valid_graph() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _clone(graph: dict) -> dict:
    return copy.deepcopy(graph)


def _law(graph: dict) -> dict:
    return next(node for node in graph["nodes"] if node["type"] == "law")


def _forskrift(graph: dict) -> dict:
    return next(node for node in graph["nodes"] if node["type"] == "forskrift")


def _reference_id(graph: dict) -> str:
    return next(node["id"] for node in graph["nodes"] if node["type"] == "reference")


def test_valid_fixture_conforms(valid_graph: dict):
    errors = validate_graph_shacl(valid_graph)
    assert errors == [], errors


def test_d1_law_missing_eli_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    _law(graph).pop("eli", None)
    errors = validate_graph_shacl(graph)
    assert errors, "D1: law missing eli must fail SHACL"
    blob = " ".join(errors).lower()
    assert "eli" in blob


def test_d1_forskrift_noncanonical_eli_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    _forskrift(graph)["eli"] = "https://lovdata.no/dokument/SF/forskrift/2011-12-16-1256"
    errors = validate_graph_shacl(graph)
    assert errors, "D1: non-canonical forskrift eli must fail SHACL"


def test_d1_relative_eli_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    _law(graph)["eli"] = "/eli/lov/2011/06/24/30"
    errors = validate_graph_shacl(graph)
    assert errors, "D1: relative eli must fail SHACL"


def test_d2_valid_from_prose_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    _law(graph)["valid_from"] = "Kongen bestemmer"
    errors = validate_graph_shacl(graph)
    assert errors, "D2: prose valid_from must fail SHACL"
    blob = " ".join(errors).lower()
    assert "valid_from" in blob or "iso" in blob or "date" in blob


def test_d2_valid_from_multidate_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    _law(graph)["valid_from"] = "2012-01-01, 2012-07-01"
    errors = validate_graph_shacl(graph)
    assert errors, "D2: multi-date valid_from must fail SHACL"


def test_d2_valid_to_invalid_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    _law(graph)["valid_to"] = "not-a-date"
    errors = validate_graph_shacl(graph)
    assert errors, "D2: invalid valid_to must fail SHACL"


def test_d3_hjemler_from_reference_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    ref_id = _reference_id(graph)
    graph["edges"].append(
        {
            "id": f"edge:HJEMLER:{ref_id}:law:2011-06-24-30:99",
            "type": "HJEMLER",
            "from": ref_id,
            "to": "law:2011-06-24-30",
        }
    )
    errors = validate_graph_shacl(graph)
    assert errors, "D3: HJEMLER from reference must fail SHACL"
    blob = " ".join(errors).lower()
    assert "endpoint" in blob or "illegal" in blob or "hjemler" in blob


def test_d3_contains_to_law_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    chapter_id = next(node["id"] for node in graph["nodes"] if node["type"] == "chapter")
    law_id = _law(graph)["id"]
    graph["edges"].append(
        {
            "id": f"edge:CONTAINS:{chapter_id}:{law_id}:98",
            "type": "CONTAINS",
            "from": chapter_id,
            "to": law_id,
        }
    )
    errors = validate_graph_shacl(graph)
    assert errors, "D3: CONTAINS to law must fail SHACL"


def test_section_missing_number_fails(valid_graph: dict):
    graph = _clone(valid_graph)
    section = next(node for node in graph["nodes"] if node["type"] == "section")
    section.pop("number", None)
    errors = validate_graph_shacl(graph)
    assert errors, "section without number must fail SHACL"


def test_parsed_hol_excerpt_conforms_to_shacl():
    html = (
        Path(__file__).resolve().parents[1] / "fixtures" / "nlod_hol_excerpt.xml"
    ).read_text(encoding="utf-8")
    graph = parse_law_html(html, source="nlod-hol-excerpt", validate=True)
    errors = validate_graph_shacl(graph)
    assert errors == [], errors[:10]


def test_real_parsed_regulation_conforms_to_shacl(tmp_path_factory):
    """SHACL over a real forskrift from the pinned regulations pack."""
    import os
    import tarfile

    pack = os.environ.get("NLOD_FORSKRIFT_PACK") or "/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2"
    pack_path = Path(pack)
    if not pack_path.is_file() or pack_path.stat().st_size == 0:
        pytest.skip("forskrift pack not available")
    member = "sf/sf-20111216-1256.xml"
    with tarfile.open(pack_path, "r:bz2") as tar:
        extracted = tar.extractfile(member)
        assert extracted is not None
        html = extracted.read().decode("utf-8")
    graph = parse_law_html(html, source=member, validate=True)
    doc = next(node for node in graph["nodes"] if node["type"] == "forskrift")
    assert doc["id"] == "forskrift:2011-12-16-1256"
    assert doc.get("dokid")
    errors = validate_graph_shacl(graph)
    assert errors == [], errors[:10]


def test_all_three_injected_defects_are_caught(valid_graph: dict):
    """Earlier probe caught 2/3 — this gate must catch D1, D2, and D3."""
    d1 = _clone(valid_graph)
    _law(d1).pop("eli", None)
    d2 = _clone(valid_graph)
    _law(d2)["valid_from"] = "Kongen bestemmer"
    d3 = _clone(valid_graph)
    d3["edges"].append(
        {
            "id": "edge:HJEMLER:reference:helsepersonelloven:law:2011-06-24-30:97",
            "type": "HJEMLER",
            "from": "reference:helsepersonelloven",
            "to": "law:2011-06-24-30",
        }
    )
    caught = {
        "D1": bool(validate_graph_shacl(d1)),
        "D2": bool(validate_graph_shacl(d2)),
        "D3": bool(validate_graph_shacl(d3)),
    }
    assert caught == {"D1": True, "D2": True, "D3": True}, caught


def test_hjemmel_in_text_has_the_endpoints_of_a_basis(valid_graph: dict):
    """Issue #174: "hjemmel i" in running text is a type of its own, held by the same endpoint rules as HJEMLER."""
    section = next(node["id"] for node in valid_graph["nodes"] if node["type"] == "section")
    chapter = next(node["id"] for node in valid_graph["nodes"] if node["type"] == "chapter")
    law = _law(valid_graph)["id"]
    for source, target, passes in ((section, law, True), (_reference_id(valid_graph), law, False), (section, chapter, False)):
        graph = _clone(valid_graph)
        graph["edges"].append({"id": "edge:HJEMMEL_IN_TEXT:x:y:96", "type": "HJEMMEL_IN_TEXT", "from": source, "to": target})
        errors = validate_graph_shacl(graph)
        assert (errors == []) is passes, (source, target, errors)
        assert passes or any("HJEMMEL_IN_TEXT" in e for e in errors), errors
