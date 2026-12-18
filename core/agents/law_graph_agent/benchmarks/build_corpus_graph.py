#!/usr/bin/env python3
"""Build a combined structure-only graph from the pinned laws + forskrifter packs.

Each Lovdata document is parsed independently, then merged. Reference node ids
are namespaced per document so identical citation slugs do not collide. The two
date-nr collisions between a gjeldende lov and a sentral forskrift are remapped
on the forskrift subgraph (``law:{id}`` → ``forskrift:{id}`` and matching child
ids). basedOn / citation references whose ``target_law`` + ``target_section``
match an existing document or section node are rewritten onto that node.

The combined JSON is a benchmark input, not a committed artifact.
"""

from __future__ import annotations

import argparse
import json
import sys
import tarfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from law_graph_agent.parser import parse_law_html  # noqa: E402

DEFAULT_LAWS = Path("/tmp/nlod/gjeldende-lover.tar.bz2")
DEFAULT_FORSKRIFT = Path("/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")
DEFAULT_OUT = Path("/tmp/nlod/corpus_graph.json")


def _iter_xml(pack: Path):
    with tarfile.open(pack, "r:bz2") as archive:
        for member in archive.getmembers():
            if member.isfile() and member.name.lower().endswith(".xml"):
                extracted = archive.extractfile(member)
                if extracted is None:
                    continue
                yield member.name, extracted.read().decode("utf-8", errors="replace")


def _remap_id(node_id: str, lov_id: str) -> str:
    """Namespace a colliding forskrift subgraph away from the statute ids."""
    token = f":{lov_id}"
    if node_id == f"law:{lov_id}":
        return f"forskrift:{lov_id}"
    if token in node_id:
        return node_id.replace(token, f":forskrift-{lov_id}", 1)
    return node_id


def _namespace_graph(graph: dict[str, Any], *, collide: bool) -> dict[str, Any]:
    doc = next(n for n in graph["nodes"] if n["type"] in {"law", "forskrift"})
    lov_id = str(doc.get("lov_id") or "")
    doc_key = doc["id"]
    id_map: dict[str, str] = {}
    for node in graph["nodes"]:
        old = str(node["id"])
        new = _remap_id(old, lov_id) if collide and lov_id else old
        if node["type"] == "reference":
            new = f"{doc_key}|{new}"
        id_map[old] = new

    nodes = []
    for node in graph["nodes"]:
        item = dict(node)
        item["id"] = id_map[str(node["id"])]
        for field in ("law_id", "chapter_id", "section_id", "parent_id"):
            value = item.get(field)
            if isinstance(value, str) and value in id_map:
                item[field] = id_map[value]
            elif collide and isinstance(value, str) and lov_id:
                item[field] = _remap_id(value, lov_id)
        nodes.append(item)

    edges = []
    for index, edge in enumerate(graph["edges"], start=1):
        item = dict(edge)
        item["from"] = id_map.get(str(edge["from"]), edge["from"])
        item["to"] = id_map.get(str(edge["to"]), edge["to"])
        item["id"] = f"edge:{item['type']}:{item['from']}:{item['to']}:{index}"
        edges.append(item)
    return {"nodes": nodes, "edges": edges, "doc": doc, "lov_id": lov_id}


def build_corpus_graph(laws_pack: Path, forskrift_pack: Path) -> dict[str, Any]:
    parsed: list[tuple[str, dict[str, Any]]] = []
    law_ids: set[str] = set()
    for name, html in _iter_xml(laws_pack):
        try:
            graph = parse_law_html(html, source=name, validate=False)
        except Exception:
            continue
        doc = next(n for n in graph["nodes"] if n["type"] == "law")
        if doc.get("lov_id"):
            law_ids.add(str(doc["lov_id"]))
        parsed.append((name, graph))

    for name, html in _iter_xml(forskrift_pack):
        graph = parse_law_html(html, source=name, validate=False)
        parsed.append((name, graph))

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen_nodes: set[str] = set()
    seen_edges: set[tuple[str, str, str]] = set()

    for _name, graph in parsed:
        doc = next(n for n in graph["nodes"] if n["type"] in {"law", "forskrift"})
        collide = doc["type"] == "forskrift" and str(doc.get("lov_id") or "") in law_ids
        merged = _namespace_graph(graph, collide=collide)
        for node in merged["nodes"]:
            node_id = str(node["id"])
            if node_id in seen_nodes:
                continue
            seen_nodes.add(node_id)
            nodes.append(node)
        for edge in merged["edges"]:
            key = (str(edge["type"]), str(edge["from"]), str(edge["to"]))
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edges.append(edge)

    nodes_by_id = {str(n["id"]): n for n in nodes}
    section_index: dict[tuple[str, str], str] = {}
    doc_index: dict[str, str] = {}
    for node in nodes:
        if node["type"] in {"law", "forskrift"} and node.get("lov_id"):
            # Prefer the statute when both exist; collisions were remapped so
            # forskrift lov_id still points at the forskrift node via type walk.
            key = str(node["lov_id"])
            if key not in doc_index or node["type"] == "law":
                doc_index[key] = str(node["id"])
            if node["type"] == "forskrift":
                doc_index[f"forskrift:{key}"] = str(node["id"])
        if node["type"] == "section" and node.get("law_id") and node.get("number"):
            parent = nodes_by_id.get(str(node["law_id"]))
            parent_lov = str(parent.get("lov_id")) if parent else ""
            if parent_lov:
                section_index[(parent_lov, str(node["number"]).lower())] = str(node["id"])
                if parent and parent.get("type") == "forskrift":
                    section_index[
                        (f"forskrift:{parent_lov}", str(node["number"]).lower())
                    ] = str(node["id"])

    resolved_edges = 0
    rewritten: list[dict[str, Any]] = []
    seen_rewritten: set[tuple[str, str, str]] = set()
    for edge in edges:
        item = dict(edge)
        target = nodes_by_id.get(str(item["to"]))
        if target and target.get("type") == "reference":
            target_law = target.get("target_law")
            target_section = target.get("target_section")
            href = str(target.get("href") or "")
            resolved_id = None
            if target_law and not str(target_law).startswith("other:"):
                lookup_law = str(target_law)
                if href.startswith("forskrift/"):
                    lookup_law = f"forskrift:{target_law}"
                if target_section:
                    resolved_id = section_index.get(
                        (lookup_law, str(target_section).lower())
                    ) or section_index.get((str(target_law), str(target_section).lower()))
                else:
                    resolved_id = doc_index.get(lookup_law) or doc_index.get(str(target_law))
            if resolved_id:
                item["to"] = resolved_id
                resolved_edges += 1
        key = (str(item["type"]), str(item["from"]), str(item["to"]))
        if key in seen_rewritten:
            continue
        seen_rewritten.add(key)
        item["id"] = f"edge:{item['type']}:{item['from']}:{item['to']}:{len(rewritten) + 1}"
        rewritten.append(item)

    return {
        "meta": {
            "schema_version": "1.3.0",
            "source": "gjeldende-lover+gjeldende-sentrale-forskrifter",
            "agent": "law_graph_agent",
            "resolved_reference_edges": resolved_edges,
        },
        "nodes": nodes,
        "edges": rewritten,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--laws", type=Path, default=DEFAULT_LAWS)
    parser.add_argument("--forskrifter", type=Path, default=DEFAULT_FORSKRIFT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    graph = build_corpus_graph(args.laws, args.forskrifter)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(graph, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "out": str(args.out),
                "nodes": len(graph["nodes"]),
                "edges": len(graph["edges"]),
                "resolved_reference_edges": graph["meta"]["resolved_reference_edges"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
