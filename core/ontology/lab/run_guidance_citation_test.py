"""Draw the sample for the test of the links from a guide's own text to a section, and count it against the labels (issue #152).

    python core/ontology/lab/run_guidance_citation_test.py draw GRAPH.json DOCUMENTS.jsonl --out DIR
    python core/ontology/lab/run_guidance_citation_test.py count GRAPH.json DOCUMENTS.jsonl [--record YYYY-MM-DD]

``DOCUMENTS.jsonl`` is ``bufdir_documents.jsonl`` from ``python -m bufdir documents``. ``draw`` writes the paragraphs the
readers judge into ``DIR``, in an order that does not show the group, and prints the ids, which are kept in
``guidance_citation_test/sample.json``. The paragraphs are Bufdir's and no licence for them is known, so they are not
committed. ``count`` checks that the draw still gives those ids, reads the labels beside them and prints the figures; with
``--record`` it writes ``counts.json``. The draw and the question are described in ``guidance_citation_test/README.md``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import READERS, files_of, record  # noqa: E402

from run_duty_pattern_test import interval  # noqa: E402

from ogl_publish import guidancecitations as guidance  # noqa: E402

HERE = Path(__file__).with_name("guidance_citation_test")
SALT = "guidance-citation-test-1|"
SIZES = {"named": 60, "carried": 50, "explained": 30, "not_linked": 60}


def order(key: str) -> str:
    return hashlib.sha256((SALT + key).encode()).hexdigest()


def sources_of(graph: Mapping[str, Any]) -> guidance.Names:
    documents = [{"id": n["id"], "kind": "law" if n["type"] == "law" else "forskrift", "lov_id": n["lov_id"], "title": n["title"],
                  "short_title": n.get("short_title"), "date_in_force_raw": n.get("date_in_force_raw")}
                 for n in graph["nodes"] if n["type"] in ("law", "forskrift") and n.get("lov_id") and n["id"] == f"{n['type']}:{n['lov_id']}"]
    known = {d["id"] for d in documents}
    sections = [{"id": n["id"], "document_id": n["law_id"], "number": n["number"], "ordinal": i, "status": n.get("status"), "title": n.get("title")}
                for i, n in enumerate(graph["nodes"]) if n["type"] == "section" and n["law_id"] in known]
    return guidance.sources_of(documents, sections)


def cases(records: Iterable[Mapping[str, Any]], sources: guidance.Names) -> dict[str, dict[str, Any]]:
    """Every link the program made from running text, and every citation it left, each under an id of its own."""
    out: dict[str, dict[str, Any]] = {}
    for r in records:
        got = guidance.read(r, sources)
        explained = set(sources.own)
        seen: Counter[str] = Counter()
        for c in [*(p for p in got.places if p["link_basis"] == "cited_in_text"), *got.left]:
            base = f"{r['id']}|{c['passage']}|{c.get('section_id') or c['reason']}"
            seen[base] += 1
            words = c["cited_as"].lower()
            group = ("not_linked" if "reason" in c else "carried" if words.startswith("§") else
                     "explained" if any(words.startswith(n) for n in explained) else "named")
            out[f"{base}|{seen[base]}"] = {"group": group, "record": r, "case": c}
    return out


def draw(found: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    pools: dict[str, list[str]] = {group: [] for group in SIZES}
    for key, entry in found.items():
        pools[entry["group"]].append(key)
    return {**{group: sorted(pool, key=order)[: SIZES[group]] for group, pool in pools.items()}, "_pool": {group: len(pool) for group, pool in pools.items()}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=("draw", "count"))
    parser.add_argument("graph", type=Path)
    parser.add_argument("documents", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--record", metavar="YYYY-MM-DD")
    args = parser.parse_args(argv)
    sources = sources_of(json.loads(args.graph.read_text("utf-8")))
    records = [json.loads(line) for line in args.documents.read_text("utf-8").splitlines() if line.strip()]
    found = cases(records, sources)
    sample = draw(found)
    drawn = [k for group in SIZES for k in sample[group]]
    if args.command == "draw":
        if not args.out:
            parser.error("draw needs --out")
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / "guidance_citation_sample.jsonl").open("w", encoding="utf-8") as out:
            for k in sorted(drawn, key=order):
                r, c = found[k]["record"], found[k]["case"]
                linked = sources.sections.get(c.get("section_id", ""))
                out.write(json.dumps({"id": k, "document": r["title"], "date": r["document_date"], "last_changed": r["last_changed"], "paragraph": r["passages"][c["passage"]]["text"],
                                      "citation": c["cited_as"], "linked_to": linked and {"act": sources.documents[linked["document_id"]]["title"], "act_id": linked["document_id"],
                                                                                          "section": linked["number"], "section_title": linked["title"]}}, ensure_ascii=False) + "\n")
        print(json.dumps(sample, ensure_ascii=False, indent=1))
        return 0
    files = files_of(guidance.METHOD_VERSION)
    if sample != json.loads((HERE / files.sample).read_text("utf-8")):
        print(f"the draw on this graph and these documents is not the one in {files.sample}", file=sys.stderr)
        return 1
    labels = {reader: json.loads((HERE / files.labels[reader]).read_text("utf-8")) for reader in READERS}
    figures = {}
    for reader in READERS:
        figures[reader] = {}
        for group in SIZES:
            yes = sum(labels[reader][k]["cites"] == "yes" for k in sample[group])
            low, high = interval(yes, len(sample[group])) if sample[group] else (0.0, 1.0)
            figures[reader][group] = {"yes": yes, "drawn": len(sample[group]), "pool": sample["_pool"][group], "interval_95": [round(low, 3), round(high, 3)]}
    print(json.dumps({"figures": figures, "readers_differ_on": [k for k in drawn if labels["builder"][k]["cites"] != labels["second_reader"][k]["cites"]]},
                     ensure_ascii=False, indent=1))
    if args.record and (wrong := record(HERE, guidance.METHOD, guidance.METHOD_VERSION, {}, args.record)):
        print("\n".join(wrong), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
