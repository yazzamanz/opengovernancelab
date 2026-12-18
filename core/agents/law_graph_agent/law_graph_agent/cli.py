"""CLI entry point for law_graph_agent."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .parser import parse_path
from .validate import assert_valid, load_schema, validate_graph


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="law_graph_agent",
        description=(
            "Parse Lovdata NLOD HTML (or .tar.bz2 pack) into a structural law graph. "
            "No policy interpretation; no optimization."
        ),
    )
    parser.add_argument(
        "input",
        type=Path,
        help="Path to Lovdata HTML/XML file or .tar.bz2 pack",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Write graph JSON to this path (default: stdout)",
    )
    parser.add_argument(
        "--member",
        help="Optional member path inside a .tar.bz2 pack",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Parse and validate without writing pretty extras",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    graph = parse_path(args.input, member=args.member, validate=True)
    schema = load_schema()
    errors = validate_graph(graph, schema)
    if errors:
        print("validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    assert_valid(graph, schema)

    if args.validate_only and not args.output:
        print(
            f"OK: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges",
            file=sys.stderr,
        )
        return 0

    payload = json.dumps(graph, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
