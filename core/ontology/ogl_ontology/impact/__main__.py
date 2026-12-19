"""Ask what a law or section touches.

    python -m ogl_ontology.impact "LOV-2011-06-24-30 § 3-2" --regulations REG_DIR \
        --service-links OUT/service_law_links_asserted.jsonl --group-links SSB/group_links.jsonl \
        --profiles SSB/kommune_user_groups.jsonl [--laws-pack gjeldende-lover.tar.bz2] [--kommune 0301] [--out FILE]

Prints a summary: the full record without the kommune rows, and with only the
regulations that match what was asked (``same_law`` hits are counted in
``totals`` and left out of the list). ``--out`` writes the full record.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..links import BasedOnIndex, PackSectionIndex
from . import EXACT, impact


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ogl_ontology.impact", description=__doc__.split("\n\n")[0])
    parser.add_argument("ref", help='a law or section, e.g. "LOV-2011-06-24-30 § 3-2" or a Lovdata URL')
    parser.add_argument("--regulations", type=Path, required=True, help="folder with regulations.jsonl and based_on.jsonl")
    parser.add_argument("--service-links", type=Path, required=True)
    parser.add_argument("--group-links", type=Path, required=True)
    parser.add_argument("--profiles", type=Path, required=True)
    parser.add_argument("--laws-pack", type=Path)
    parser.add_argument("--kommune", help="kommune code to show in the summary")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    record = impact(
        args.ref,
        based_on=BasedOnIndex(_jsonl(args.regulations / "based_on.jsonl")),
        regulations={r["id"]: r for r in _jsonl(args.regulations / "regulations.jsonl")},
        service_links=_jsonl(args.service_links),
        group_links=_jsonl(args.group_links),
        profiles=_jsonl(args.profiles),
        section_index=PackSectionIndex(args.laws_pack) if args.laws_pack else None,
    )
    if args.out:
        args.out.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n", "utf-8")
    summary = {k: v for k, v in record.items() if k != "kommuner"}
    summary["regulations"] = [r for r in record["regulations"] if r["match"] in EXACT]
    if args.kommune:
        summary["kommune"] = next((k for k in record["kommuner"] if k["region_code"] == args.kommune), None)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if record["query"]["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
