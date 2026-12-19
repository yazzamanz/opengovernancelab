"""Stortinget's requests and law cases against the law graph, and its budget decisions against DFØ.

    python core/ontology/lab/run_storting_tracker.py --stortinget DIR --session 2025-2026 [--session …] \\
        --graph corpus_graph.json [--budget state_budget_lines.jsonl --year 2026] \\
        [--follow-up government_follow_up_2026-2027.jsonl] --out DIR [--show N]

``--stortinget`` is the folder ``python -m stortinget session`` wrote to. ``--follow-up`` is a file
``python -m regjeringen requests`` wrote, and can be given once per report. Its manifest is looked for next to
it: a run that failed its checks is refused (exit code 1), and a missing manifest gives a warning.
Writes ``storting_tracker.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ogl_ontology.lawgraph import LawGraph
from ogl_ontology.storting import LawNames, tracker


def _jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--stortinget", type=Path, required=True)
    parser.add_argument("--session", action="append", required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--budget", type=Path)
    parser.add_argument("--year")
    parser.add_argument("--follow-up", type=Path, action="append")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--show", type=int, default=10)
    args = parser.parse_args(argv)
    if bool(args.budget) != bool(args.year):
        parser.error("--budget and --year go together")
    cases, decisions = [], []
    for session in args.session:
        cases += _jsonl(args.stortinget / f"stortinget_cases_{session}.jsonl")
        decisions += _jsonl(args.stortinget / f"stortinget_decisions_{session}.jsonl")
    with args.graph.open(encoding="utf-8") as handle:
        data = json.load(handle)
    graph = LawGraph(data["nodes"], data["edges"])
    names = LawNames(data["nodes"])
    lines = [line for line in _jsonl(args.budget) if str(line["year"]) == args.year] if args.budget else None
    reported, runs = None, []
    for path in args.follow_up or []:
        manifest = path.with_name(path.name.removesuffix(".jsonl") + ".manifest.json")
        ok = json.loads(manifest.read_text(encoding="utf-8")).get("ok") if manifest.exists() else None
        if ok is False:
            print(f"error: {manifest} says the run that wrote {path.name} failed its checks (ok: false). "
                  "Its records are not joined.", file=sys.stderr)
            return 1
        if ok is None:
            print(f"warning: no manifest next to {path}; cannot tell whether that run passed its checks.", file=sys.stderr)
        runs.append({"file": path.name, "manifest_ok": ok})
        reported = (reported or []) + _jsonl(path)
    view = tracker(cases, decisions, names, sections=graph.find_sections, budget_lines=lines, year=args.year,
                   follow_up=reported)
    if view["follow_up_report"] is not None:
        view["follow_up_report"]["files"] = runs
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "storting_tracker.json").write_text(json.dumps(view, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(view["summary"], ensure_ascii=False, indent=2))
    for slot in view["by_law"][: args.show]:
        print(f"{len(slot['requests']):3d} requests {len(slot['law_cases']):3d} law cases  {slot['law_title']}  ({slot['law']})",
              file=sys.stderr)
    for row in (view["follow_up_report"] or {}).get("by_ministry", [])[: args.show]:
        print(f"{row.get('reporting_continues', 0):3d} of {row['requests']:3d} requests still reported on  {row['ministry']}",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
