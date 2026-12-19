"""The acts named in the note under one section, and where each came from.

    python core/ontology/lab/run_section_history.py --notes DIR --lovtidend DIR [--part section:2003-07-04-84:kapittel-2-paragraf-1]

``--notes`` is the folder ``python -m law_graph_agent.section_notes`` wrote to, ``--lovtidend`` the folder
``python -m lovtidend origin`` wrote to. Without ``--part`` it prints the coverage only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ogl_ontology.lawchain import amendment_coverage, section_history


def _jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--notes", type=Path, required=True)
    parser.add_argument("--lovtidend", type=Path, required=True)
    parser.add_argument("--part", help="a node id from the law graph, such as section:2003-07-04-84:kapittel-2-paragraf-1")
    args = parser.parse_args(argv)
    for manifest in (args.notes / "section_notes.manifest.json", args.lovtidend / "law_origin.manifest.json"):
        if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8")).get("ok") is False:
            print(f"error: {manifest} says the run failed its checks (ok: false).", file=sys.stderr)
            return 1
    links = _jsonl(args.notes / "section_amendment_links.jsonl")
    origins = {record["law"]: record for record in _jsonl(args.lovtidend / "law_origin.jsonl")}
    record = section_history(args.part, links, origins) if args.part else amendment_coverage(links, origins)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
