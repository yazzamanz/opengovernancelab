"""Write the candidate sections of a law graph.

    python -m ogl_ontology.duties GRAPH.json --out DIR

Writes ``kommune_duty_sections.jsonl`` and ``kommune_duty_sections_report.json`` into ``DIR``, and beside them
``right_sections.jsonl`` and ``right_sections_report.json`` (issue #92).

``kommune_duty_sections.jsonl`` holds the sections of laws first and then those of central regulations (issue #122).
``method`` tells the two apart, and each has a report of its own: ``kommune_duty_regulation_sections_report.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from . import candidates
from .regulations import regulation_candidates
from .rights import rights


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ogl_ontology.duties", description=__doc__.split("\n\n")[0])
    parser.add_argument("graph", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    graph = json.loads(args.graph.read_text("utf-8"))
    found = candidates(graph["nodes"])
    args.out.mkdir(parents=True, exist_ok=True)
    in_regulations = regulation_candidates(graph["nodes"])
    out = args.out / "kommune_duty_sections.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in found["records"] + in_regulations["records"]), "utf-8")
    report = dict(found["report"], graph=args.graph.name, graph_source=graph.get("meta", {}).get("source"),
                  output=out.name, output_sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    (args.out / "kommune_duty_sections_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    report = dict(in_regulations["report"], graph=args.graph.name, graph_source=graph.get("meta", {}).get("source"),
                  output=out.name, output_sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    (args.out / "kommune_duty_regulation_sections_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    right = rights(graph["nodes"])
    out = args.out / "right_sections.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in right["records"]), "utf-8")
    report = dict(right["report"], graph=args.graph.name, graph_source=graph.get("meta", {}).get("source"),
                  output=out.name, output_sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    (args.out / "right_sections_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if found["records"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
