"""Every committed graph fixture must pass validate_graph()."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from law_graph_agent.validate import load_schema, validate_graph

FIXTURE_FILES = [
    Path(__file__).resolve().parent / "fixtures" / "shacl_valid_graph.json",
    Path(__file__).resolve().parents[1]
    / "benchmarks"
    / "fixtures"
    / "gold_graph.json",
]


@pytest.mark.parametrize("path", FIXTURE_FILES, ids=lambda p: p.name)
def test_committed_fixture_passes_validate_graph(path: Path):
    assert path.is_file(), f"missing fixture {path}"
    graph = json.loads(path.read_text(encoding="utf-8"))
    schema = load_schema()
    errors = validate_graph(graph, schema)
    assert errors == [], f"{path.name}: {errors}"
    assert graph["meta"]["schema_version"] == schema["version"]
    forskrifter = [n for n in graph["nodes"] if n["type"] == "forskrift"]
    for node in forskrifter:
        assert node["id"].startswith("forskrift:"), node["id"]
