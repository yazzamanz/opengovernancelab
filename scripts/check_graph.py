#!/usr/bin/env python3
"""Before a build is made from a law graph: is the graph sound, whatever packs it was built from?

    python scripts/check_graph.py CORPUS_GRAPH.json

The test suites run on two pinned packs and check counts that hold for those packs alone. A nightly build reads
the packs of that night, which no suite has run on. This runs the checks that must hold for any packs:

- the schema check of the law graph agent gives no error;
- no node id and no edge id stands twice, and every edge goes between nodes that are there;
- every section stands in a document and under a heading that are there;
- no file of the packs was left out because the parser could not read it;
- the graph is not much smaller than one would expect of Lovdata's two packs.

Exits 1 with what failed. It prints, and does not judge, what may change from night to night (how many documents,
how many sections share a number).
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core" / "agents" / "law_graph_agent"))

from law_graph_agent.validate import validate_graph  # noqa: E402

# Lovdata's two packs have held about 750 laws and 5,300 other documents. Far fewer means a pack was cut short or
# was not the pack; the bound is wide on purpose and is not a count anyone must keep up to date.
FEWEST_DOCUMENTS = 4000
FEWEST_SECTIONS = 60000


def check(graph: dict) -> tuple[list[str], dict]:
    failed: list[str] = []
    nodes, edges, meta = graph["nodes"], graph["edges"], graph.get("meta", {})
    errors = validate_graph(graph)
    if errors:
        failed.append(f"the schema check gives {len(errors)} errors; first: {errors[:3]}")
    ids = Counter(str(n["id"]) for n in nodes)
    twice = [i for i, n in ids.items() if n > 1]
    if twice:
        failed.append(f"{len(twice)} node ids stand twice; first: {twice[:3]}")
    edge_twice = [i for i, n in Counter(str(e["id"]) for e in edges).items() if n > 1]
    if edge_twice:
        failed.append(f"{len(edge_twice)} edge ids stand twice; first: {edge_twice[:3]}")
    loose = [e["id"] for e in edges if str(e["from"]) not in ids or str(e["to"]) not in ids]
    if loose:
        failed.append(f"{len(loose)} edges go to or from a node that is not there; first: {loose[:3]}")
    kinds = {str(n["id"]): n["type"] for n in nodes}
    homeless = [n["id"] for n in nodes if n["type"] == "section"
                and (kinds.get(str(n.get("law_id"))) not in ("law", "forskrift") or kinds.get(str(n.get("chapter_id"))) != "chapter")]
    if homeless:
        failed.append(f"{len(homeless)} sections stand in no document or under no heading; first: {homeless[:3]}")
    left_out = meta.get("files_left_out") or []
    if left_out:
        failed.append(f"{len(left_out)} files were left out because the parser could not read them; first: {left_out[:3]}")
    by_type = Counter(n["type"] for n in nodes)
    documents = by_type["law"] + by_type["forskrift"]
    if documents < FEWEST_DOCUMENTS or by_type["section"] < FEWEST_SECTIONS:
        failed.append(f"the graph has {documents} documents and {by_type['section']} sections; fewer than {FEWEST_DOCUMENTS} and {FEWEST_SECTIONS} is not Lovdata's two packs whole")
    seen = {"nodes": len(nodes), "edges": len(edges), "documents": documents, "laws": by_type["law"], "sections": by_type["section"],
            "pack_dates": meta.get("pack_dates"), "files": meta.get("files"), "same_document_id": len(meta.get("same_document_id") or []),
            "sections_sharing_a_number_within_a_document": meta.get("sections_sharing_a_number_within_a_document"),
            "reference_edges_to_a_shared_section_number": meta.get("reference_edges_to_a_shared_section_number")}
    return failed, seen


def main(argv: list[str]) -> int:
    graph = json.loads(Path(argv[0]).read_text("utf-8"))
    failed, seen = check(graph)
    print(json.dumps({"seen": seen, "failed": failed}, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
