"""Validate law-graph JSON documents against schema.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema.yaml"

_ALLOWED_EDGE_TYPES = {
    "CONTAINS",
    "HJEMLER",
    "HENVISER_TIL",
    "TOLKER",
    "FORARBEIDER_TIL",
    "IMPLEMENTERER",
    "ENDRER",
    "OPPHEVER",
}


def load_schema(path: Path | None = None) -> dict[str, Any]:
    schema_file = path or SCHEMA_PATH
    with schema_file.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError("schema.yaml must be a mapping")
    return data


def validate_graph(graph: dict[str, Any], schema: dict[str, Any] | None = None) -> list[str]:
    """Return a list of validation errors (empty means valid)."""
    schema = schema or load_schema()
    errors: list[str] = []

    for key in schema.get("graph_document", {}).get("required", ["meta", "nodes", "edges"]):
        if key not in graph:
            errors.append(f"missing top-level key: {key}")

    meta = graph.get("meta")
    if not isinstance(meta, dict):
        errors.append("meta must be an object")
    else:
        for key in schema.get("graph_document", {}).get("meta", {}).get("required", []):
            if key not in meta:
                errors.append(f"meta missing required field: {key}")
        if meta.get("schema_version") != schema.get("version"):
            errors.append(
                f"meta.schema_version {meta.get('schema_version')!r} "
                f"!= schema.version {schema.get('version')!r}"
            )

    node_types = schema.get("node_types", {})
    nodes = graph.get("nodes")
    node_ids: set[str] = set()
    if not isinstance(nodes, list):
        errors.append("nodes must be a list")
    else:
        for index, node in enumerate(nodes):
            if not isinstance(node, dict):
                errors.append(f"nodes[{index}] must be an object")
                continue
            node_id = node.get("id")
            node_type = node.get("type")
            if not node_id:
                errors.append(f"nodes[{index}] missing id")
            elif node_id in node_ids:
                errors.append(f"duplicate node id: {node_id}")
            else:
                node_ids.add(str(node_id))
            if node_type not in node_types:
                errors.append(f"nodes[{index}] unknown type: {node_type!r}")
                continue
            for field in node_types[node_type].get("required", []):
                if field not in node or node[field] in (None, ""):
                    errors.append(f"node {node_id!r} missing required field: {field}")

    edge_types = schema.get("edge_types", {})
    edges = graph.get("edges")
    if not isinstance(edges, list):
        errors.append("edges must be a list")
    else:
        for index, edge in enumerate(edges):
            if not isinstance(edge, dict):
                errors.append(f"edges[{index}] must be an object")
                continue
            for field in ("id", "type", "from", "to"):
                if field not in edge:
                    errors.append(f"edges[{index}] missing {field}")
            edge_type = edge.get("type")
            if edge_type not in edge_types and edge_type not in _ALLOWED_EDGE_TYPES:
                errors.append(f"edges[{index}] unknown type: {edge_type!r}")
            if edge.get("from") not in node_ids:
                errors.append(f"edges[{index}] from unknown node: {edge.get('from')!r}")
            if edge.get("to") not in node_ids:
                errors.append(f"edges[{index}] to unknown node: {edge.get('to')!r}")

    return errors


def assert_valid(graph: dict[str, Any], schema: dict[str, Any] | None = None) -> None:
    errors = validate_graph(graph, schema)
    if errors:
        raise ValueError("invalid law graph:\n- " + "\n- ".join(errors))
