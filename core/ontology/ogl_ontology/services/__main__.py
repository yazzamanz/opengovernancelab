"""Check the proposed service types against a law graph and write them out.

    python -m ogl_ontology.services GRAPH.json --model-drafts DRAFTS.jsonl --out DIR

Writes ``service_types.jsonl``, ``service_types_report.json`` and ``service_types_review.md`` into ``DIR``.
The entries are the lines of kind ``service_type`` in the file of drafts (issue #495); no other file is read for them. The lines beside them, with what
each service is and what registered services belong to it (issue #527), are checked too, and the build reads them itself.
Exit 1 when a cited section is not found in force in the graph.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import check_catalogue_links, check_descriptions, read_drafts, review_sheet, service_types


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ogl_ontology.services", description=__doc__.split("\n\n")[0])
    parser.add_argument("graph", type=Path)
    parser.add_argument("--model-drafts", type=Path, required=True, help="the file of drafts models wrote that holds the service types")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    draft = read_drafts(args.model_drafts)
    if not draft["service_types"]:
        parser.error(f"{args.model_drafts} has no line of kind service_type")
    check_catalogue_links(draft)   # a broken line stops the run here, before anything is written
    check_descriptions(draft)
    found = service_types(json.loads(args.graph.read_text("utf-8"))["nodes"], draft)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "service_types.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in found["records"]), "utf-8")
    (args.out / "service_types_report.json").write_text(json.dumps(found["report"], ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    (args.out / "service_types_review.md").write_text(review_sheet(found["records"], found["report"], draft["reasoning"]), "utf-8")
    print(json.dumps(found["report"], ensure_ascii=False, indent=2))
    return 1 if found["report"]["sections_not_found"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
