"""Ask the law graph.

    python -m ogl_ontology.lawgraph GRAPH.json refs "LOV-1967-02-10 § 28" [--out FILE]
    python -m ogl_ontology.lawgraph GRAPH.json top [--level section|document] [--limit 25]
    python -m ogl_ontology.lawgraph GRAPH.json eu [--celex 32016R0679] [--limit 25] [--out FILE]
    python -m ogl_ontology.lawgraph GRAPH.json kinds

``GRAPH.json`` is a law-graph file with ``nodes`` and ``edges``, for one law or the whole corpus.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import LawGraph, document_kinds, eu_acts, most_referenced, referring_to


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ogl_ontology.lawgraph", description=__doc__.split("\n\n")[0])
    parser.add_argument("graph", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    refs = commands.add_parser("refs", help="who refers to a section or law")
    refs.add_argument("ref")
    top = commands.add_parser("top", help="most referenced sections or documents")
    top.add_argument("--level", choices=("section", "document"), default="section")
    eu = commands.add_parser("eu", help="EU acts cited, by CELEX number")
    eu.add_argument("--celex", help="show one act with every document that cites it")
    for command in (top, eu):
        command.add_argument("--limit", type=int, default=25)
    kinds = commands.add_parser("kinds", help="how many documents of each kind the graph holds")
    for command in (refs, top, eu, kinds):
        command.add_argument("--out", type=Path, help="write the full record here")
    args = parser.parse_args(argv)

    graph = LawGraph.load(args.graph)
    if args.command == "refs":
        record = referring_to(graph, args.ref)
    elif args.command == "top":
        record = most_referenced(graph, args.level, args.limit)
    elif args.command == "kinds":
        record = document_kinds(graph)
    else:
        record = eu_acts(graph)
    if args.out:
        args.out.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n", "utf-8")
    shown = dict(record)
    if args.command == "eu" and args.celex:
        shown["rows"] = [r for r in record["rows"] if r["celex"] == args.celex.upper()]
    elif args.command == "eu":
        shown["rows"] = [{**r, "cited_in": len(r["cited_in"])} for r in record["rows"][: args.limit]]
    print(json.dumps(shown, ensure_ascii=False, indent=2))
    return 0 if record.get("query", {}).get("status", "ok") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
