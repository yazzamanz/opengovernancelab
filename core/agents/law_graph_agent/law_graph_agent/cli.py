"""CLI entry point for law_graph_agent."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .errors import LawGraphError
from .parser import parse_path
from .validate import load_schema, validate_graph


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="law_graph_agent",
        description=(
            "Parse Lovdata NLOD HTML/XML (or .tar.bz2 pack member) into a structural law graph. "
            "No policy interpretation; no optimization."
        ),
    )
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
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
        help="Member path inside a .tar.bz2 pack (required for archives unless --first/--pack-report)",
    )
    parser.add_argument(
        "--first",
        action="store_true",
        help="Debug helper: parse the first HTML/XML member in a .tar.bz2 pack",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Parse and validate; print a short OK summary to stderr",
    )
    parser.add_argument(
        "--pack-report",
        action="store_true",
        help="Opt-in: scan every member of a .tar.bz2 pack and print failure/zero-section stats",
    )
    return parser


def _pack_report(archive: Path) -> int:
    import tarfile

    from .parser import parse_law_html

    total = 0
    ok = 0
    validation_fail = 0
    zero_or_input_fail = 0
    other_fail = 0
    section_total = 0

    try:
        tf = tarfile.open(archive, "r:bz2")
    except tarfile.TarError as exc:
        print(f"error: invalid archive: {exc}", file=sys.stderr)
        return 1

    with tf:
        members = [
            m
            for m in tf.getmembers()
            if m.isfile() and m.name.lower().endswith((".html", ".htm", ".xhtml", ".xml"))
        ]
        for member in members:
            total += 1
            try:
                extracted = tf.extractfile(member)
                if extracted is None:
                    raise LawGraphError(f"unable to read member: {member.name}")
                html = extracted.read().decode("utf-8")
                graph = parse_law_html(html, source=f"{archive}#{member.name}", validate=True)
                ok += 1
                section_total += sum(1 for n in graph["nodes"] if n["type"] == "section")
            except LawGraphError as exc:
                message = str(exc).lower()
                first_line = str(exc).splitlines()[0]
                if "no sections" in message or "empty" in message:
                    zero_or_input_fail += 1
                elif "invalid law graph" in message:
                    validation_fail += 1
                else:
                    other_fail += 1
                print(f"FAIL\t{member.name}\t{first_line}", file=sys.stderr)
            except Exception as exc:  # unexpected
                other_fail += 1
                print(f"ERROR\t{member.name}\t{type(exc).__name__}: {exc}", file=sys.stderr)

    print(
        json.dumps(
            {
                "archive": str(archive),
                "total": total,
                "ok": ok,
                "validation_fail": validation_fail,
                "zero_or_input_fail": zero_or_input_fail,
                "other_fail": other_fail,
                "sections_extracted": section_total,
            },
            indent=2,
        )
    )
    return 0 if validation_fail == 0 and zero_or_input_fail == 0 and other_fail == 0 else 2


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.input is None:
        print("error: missing input path", file=sys.stderr)
        return 2

    try:
        if args.pack_report:
            return _pack_report(args.input)

        graph = parse_path(
            args.input,
            member=args.member,
            validate=True,
            allow_first=args.first,
        )
        schema = load_schema()
        errors = validate_graph(graph, schema)
        if errors:
            print("validation failed:", file=sys.stderr)
            for error in errors:
                print(f"- {error}", file=sys.stderr)
            return 1

        if args.validate_only and not args.output:
            sections = sum(1 for n in graph["nodes"] if n["type"] == "section")
            print(
                f"OK: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges, {sections} sections",
                file=sys.stderr,
            )
            return 0

        payload = json.dumps(graph, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if args.output:
            try:
                if args.output.parent and str(args.output.parent) not in {"", "."}:
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(payload, encoding="utf-8")
            except OSError as exc:
                print(f"error: unable to write output {args.output}: {exc}", file=sys.stderr)
                return 1
        else:
            sys.stdout.write(payload)
        return 0
    except LawGraphError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
