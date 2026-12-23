"""Validate law-graph JSON documents against schema.yaml (single source of truth)."""

from __future__ import annotations

import re
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from .errors import ValidationError

_SCHEMA_CACHE: dict[str, Any] | None = None

# Derived from schema id_conventions — require the documented segment shape, not a bare prefix.
_ID_PATTERNS: dict[str, re.Pattern[str]] = {
    "law": re.compile(r"^law:[^:]+$"),
    # Regulations use forskrift:{lov_id} (schema id_conventions).
    "forskrift": re.compile(r"^forskrift:[^:]+$"),
    "chapter": re.compile(r"^chapter:[^:]+:.+$"),
    "section": re.compile(r"^section:[^:]+:.+$"),
    "paragraph": re.compile(r"^paragraph:.+:\d+$"),
    "outside_text": re.compile(r"^outside_text:(?:law|forskrift):[^:]+:[^:]+$"),
    "condition": re.compile(r"^condition:.+:\d+$"),
    # In a graph of several documents a reference carries the document that makes it:
    # "law:2003-06-27-57|reference:lov-1812-02-25" (issue #111). The same slug in two documents is two nodes.
    "reference": re.compile(r"^(?:(?:law|forskrift):[^:|]+\|)?reference:.+$"),
}
_EDGE_ID_RE = re.compile(r"^edge:[A-ZÆØÅ_]+:.+:.+:\d+$")
# Canonical Lovdata ELI only (https://lovdata.no/eli/…).
_ELI_RE = re.compile(r"^https://lovdata\.no/eli/.+")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _schema_candidates() -> list[Path]:
    """Single source of truth: packaged law_graph_agent/schema.yaml."""
    paths: list[Path] = []
    try:
        pkg = resources.files("law_graph_agent")
        packaged = pkg.joinpath("schema.yaml")
        if packaged.is_file():
            paths.append(Path(str(packaged)))
    except (FileNotFoundError, ModuleNotFoundError, TypeError, AttributeError):
        pass
    paths.append(Path(__file__).resolve().parent / "schema.yaml")
    return paths


def load_schema(path: Path | None = None) -> dict[str, Any]:
    global _SCHEMA_CACHE
    if path is None and _SCHEMA_CACHE is not None:
        return _SCHEMA_CACHE

    if path is not None:
        schema_file = path
    else:
        schema_file = next((p for p in _schema_candidates() if p.is_file()), None)
        if schema_file is None:
            raise FileNotFoundError(
                "schema.yaml not found; expected packaged "
                "law_graph_agent/schema.yaml"
            )

    with schema_file.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError("schema.yaml must be a mapping")
    if path is None:
        _SCHEMA_CACHE = data
    return data


def validate_graph(graph: dict[str, Any], schema: dict[str, Any] | None = None) -> list[str]:
    """Return a list of validation errors (empty means valid)."""
    schema = schema or load_schema()
    errors: list[str] = []
    graph_doc = schema.get("graph_document", {})
    node_types: dict[str, Any] = schema.get("node_types", {})
    edge_types: dict[str, Any] = schema.get("edge_types", {})
    edge_required = graph_doc.get("edge", {}).get("required", ["id", "type", "from", "to"])

    for key in graph_doc.get("required", ["meta", "nodes", "edges"]):
        if key not in graph:
            errors.append(f"missing top-level key: {key}")

    meta = graph.get("meta")
    if not isinstance(meta, dict):
        errors.append("meta must be an object")
    else:
        for key in graph_doc.get("meta", {}).get("required", []):
            if key not in meta:
                errors.append(f"meta missing required field: {key}")
        if meta.get("schema_version") != schema.get("version"):
            errors.append(
                f"meta.schema_version {meta.get('schema_version')!r} "
                f"!= schema.version {schema.get('version')!r}"
            )

    nodes = graph.get("nodes")
    node_ids: set[str] = set()
    nodes_by_id: dict[str, dict[str, Any]] = {}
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
                nodes_by_id[str(node_id)] = node
            if node_type not in node_types:
                errors.append(f"nodes[{index}] unknown type: {node_type!r}")
                continue
            for field in node_types[node_type].get("required", []):
                if field not in node or node[field] in (None, ""):
                    errors.append(f"node {node_id!r} missing required field: {field}")
            # Textual payload fields must be strings when present.
            for text_field in ("text", "title", "citation", "number", "eli"):
                if text_field in node and node[text_field] is not None and not isinstance(
                    node[text_field], str
                ):
                    errors.append(
                        f"node {node_id!r} field {text_field} must be a string"
                    )
            # Law / forskrift ELI must look like an ELI path or URL (charter Lag 1).
            if node_type in {"law", "forskrift"} and node.get("eli") not in (None, ""):
                eli = node["eli"]
                if not isinstance(eli, str) or not _ELI_RE.match(eli):
                    errors.append(
                        f"node {node_id!r} eli must be an ELI path/URL, got {eli!r}"
                    )
                # The ELI names the kind of document; it must agree with the node type.
                elif node_type == "forskrift" and "/eli/lov/" in eli:
                    errors.append(
                        f"node {node_id!r} is a forskrift but its eli is a law ELI, got {eli!r}"
                    )
                elif node_type == "law" and "/eli/forskrift/" in eli:
                    errors.append(
                        f"node {node_id!r} is a law but its eli is a forskrift ELI, got {eli!r}"
                    )
            # Temporal fields (charter gyldig_fra / gyldig_til): null or ISO date.
            for date_field in ("valid_from", "valid_to"):
                if date_field not in node:
                    continue
                value = node[date_field]
                if value is None:
                    continue
                if not isinstance(value, str) or not _ISO_DATE_RE.match(value):
                    errors.append(
                        f"node {node_id!r} {date_field} must be null or YYYY-MM-DD, "
                        f"got {value!r}"
                    )
            # ordinal must be an int when present
            if "ordinal" in node and node["ordinal"] is not None:
                if not isinstance(node["ordinal"], int) or isinstance(node["ordinal"], bool):
                    errors.append(f"node {node_id!r} ordinal must be an int")
            # id_conventions: full segment shape (rejects section:WRONG)
            pattern = _ID_PATTERNS.get(str(node_type))
            if pattern and isinstance(node_id, str) and not pattern.match(node_id):
                errors.append(
                    f"node {node_id!r} id does not match id_conventions for {node_type!r}"
                )

        # Dangling parent references declared in schema + parent type sanity
        parent_expected_types = {
            "law_id": {"law", "forskrift"},
            "chapter_id": {"chapter"},
            "parent_chapter_id": {"chapter"},
            "section_id": {"section"},
            "parent_id": {"section", "paragraph", "law", "forskrift", "chapter"},
        }
        for node_id, node in nodes_by_id.items():
            spec = node_types.get(node.get("type"), {})
            for parent_field in spec.get("parent_fields", []):
                parent_val = node.get(parent_field)
                if parent_val in (None, ""):
                    continue
                if parent_val not in node_ids:
                    errors.append(
                        f"node {node_id!r} dangling parent {parent_field}={parent_val!r}"
                    )
                    continue
                expected = parent_expected_types.get(parent_field)
                parent_node = nodes_by_id.get(str(parent_val))
                if expected and parent_node and parent_node.get("type") not in expected:
                    errors.append(
                        f"node {node_id!r} parent {parent_field} has type "
                        f"{parent_node.get('type')!r}, expected one of {sorted(expected)}"
                    )

    edges = graph.get("edges")
    edge_ids: set[str] = set()
    if not isinstance(edges, list):
        errors.append("edges must be a list")
    else:
        for index, edge in enumerate(edges):
            if not isinstance(edge, dict):
                errors.append(f"edges[{index}] must be an object")
                continue
            for field in edge_required:
                if field not in edge:
                    errors.append(f"edges[{index}] missing {field}")

            edge_id = edge.get("id")
            if not edge_id:
                pass
            elif edge_id in edge_ids:
                errors.append(f"duplicate edge id: {edge_id}")
            else:
                edge_ids.add(str(edge_id))
                if isinstance(edge_id, str) and not _EDGE_ID_RE.match(edge_id):
                    errors.append(
                        f"edges[{index}] id {edge_id!r} does not match "
                        "id_conventions edge:{type}:{from}:{to}:{ordinal}"
                    )

            edge_type = edge.get("type")
            if edge_type not in edge_types:
                errors.append(f"edges[{index}] unknown type: {edge_type!r}")
            else:
                type_spec = edge_types[edge_type]
                from_id = edge.get("from")
                to_id = edge.get("to")
                from_node = nodes_by_id.get(str(from_id)) if from_id is not None else None
                to_node = nodes_by_id.get(str(to_id)) if to_id is not None else None
                allowed_from = type_spec.get("from")
                allowed_to = type_spec.get("to")
                if from_node and allowed_from and from_node.get("type") not in allowed_from:
                    errors.append(
                        f"edges[{index}] type {edge_type} forbids from type "
                        f"{from_node.get('type')!r}"
                    )
                if to_node and allowed_to and to_node.get("type") not in allowed_to:
                    errors.append(
                        f"edges[{index}] type {edge_type} forbids to type "
                        f"{to_node.get('type')!r}"
                    )

            if edge.get("from") not in node_ids:
                errors.append(f"edges[{index}] from unknown node: {edge.get('from')!r}")
            if edge.get("to") not in node_ids:
                errors.append(f"edges[{index}] to unknown node: {edge.get('to')!r}")

            for date_field in ("valid_from", "valid_to"):
                if date_field not in edge:
                    continue
                value = edge[date_field]
                if value is None:
                    continue
                if not isinstance(value, str) or not _ISO_DATE_RE.match(value):
                    errors.append(
                        f"edges[{index}] {date_field} must be null or YYYY-MM-DD, "
                        f"got {value!r}"
                    )

    return errors


def assert_valid(graph: dict[str, Any], schema: dict[str, Any] | None = None) -> None:
    errors = validate_graph(graph, schema)
    if errors:
        raise ValidationError("invalid law graph:\n- " + "\n- ".join(errors))
