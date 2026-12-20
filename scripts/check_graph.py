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

- ten named laws are there, each with at least half the sections it had when the list was written, and
  forvaltningsloven has a § 28 with text (named by QA; a law that is repealed must be taken off the list by hand,
  and until then the build stops, which is the point: someone should look);
- at least nine in ten sections have text, and at least six in ten references land on a node.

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
# Laws that must be there, with half the number of sections each had in the packs of 16 December 2026.
NAMED_LAWS = {
    "law:1814-05-17-0": ("Grunnloven", 61), "law:1967-02-10-0": ("forvaltningsloven", 35), "law:2018-06-22-83": ("kommuneloven", 94),
    "law:2011-06-24-30": ("helse- og omsorgstjenesteloven", 45), "law:2005-06-17-64": ("barnehageloven", 38),
    "law:2023-06-09-30": ("opplæringslova", 101), "law:2008-06-27-71": ("plan- og bygningsloven", 131),
    "law:2016-05-27-14": ("skatteforvaltningsloven", 75), "law:2005-05-20-28": ("straffeloven", 200), "law:2005-06-17-62": ("arbeidsmiljøloven", 98),
}
# A law that may stand in the packs under another id: a new act that takes the place of the named one. The check holds
# for whichever of them is there. The new forvaltningslov (20 June 2025 no. 81) is not in the packs of December 2026,
# so the fewest sections asked of it is the old law's figure, a floor and not a measure of the new law.
ALSO_KNOWN_AS = {"law:1967-02-10-0": ("law:2025-06-20-81",)}
MUST_HAVE_TEXT = ("law:1967-02-10-0", "28", "forvaltningsloven § 28")
LEAST_SHARE_WITH_TEXT = 0.90   # 0.96 on the packs of 16 and 18 December 2026
LEAST_SHARE_LANDING = 0.60     # 0.74 on the same packs


def check(graph: dict) -> tuple[list[str], dict]:
    failed: list[str] = []
    nodes, edges, meta = graph["nodes"], graph["edges"], graph.get("meta", {})
    by_type = Counter(n["type"] for n in nodes)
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
    documents = by_type["law"] + by_type["forskrift"]
    if documents < FEWEST_DOCUMENTS or by_type["section"] < FEWEST_SECTIONS:
        failed.append(f"the graph has {documents} documents and {by_type['section']} sections; fewer than {FEWEST_DOCUMENTS} and {FEWEST_SECTIONS} is not Lovdata's two packs whole")
    in_law = Counter(str(n.get("law_id")) for n in nodes if n["type"] == "section")
    def ids_of(law: str) -> tuple[str, ...]:
        return (law, *ALSO_KNOWN_AS.get(law, ()))

    for law, (name, fewest) in NAMED_LAWS.items():
        there = [i for i in ids_of(law) if kinds.get(i) == "law"]
        if not there:
            failed.append(f"{name} ({' or '.join(ids_of(law))}) is not in the graph")
        elif max(in_law[i] for i in there) < fewest:
            failed.append(f"{name} has {max(in_law[i] for i in there)} sections; fewer than {fewest} is less than half of what it had")
    with_text = {str(n["section_id"]) for n in nodes if n["type"] == "paragraph" and n.get("text")}
    law, wanted, name = MUST_HAVE_TEXT
    if not any(n["type"] == "section" and str(n.get("law_id")) in ids_of(law) and str(n.get("number")) == wanted and str(n["id"]) in with_text for n in nodes):
        failed.append(f"{name} is not there with text")
    share_text = (sum(1 for n in nodes if n["type"] == "section" and str(n["id"]) in with_text) / by_type["section"]) if by_type["section"] else 0.0
    if share_text < LEAST_SHARE_WITH_TEXT:
        failed.append(f"{share_text:.1%} of sections have text; fewer than {LEAST_SHARE_WITH_TEXT:.0%}")
    references = [e for e in edges if e["type"] != "CONTAINS"]
    share_landing = (sum(1 for e in references if kinds.get(str(e["to"])) not in (None, "reference")) / len(references)) if references else 0.0
    if share_landing < LEAST_SHARE_LANDING:
        failed.append(f"{share_landing:.1%} of references land on a node; fewer than {LEAST_SHARE_LANDING:.0%}")
    seen = {"share_of_sections_with_text": round(share_text, 4), "share_of_references_landing": round(share_landing, 4),
            "nodes": len(nodes), "edges": len(edges), "documents": documents, "laws": by_type["law"], "sections": by_type["section"],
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
