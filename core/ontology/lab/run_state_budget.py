"""Build the state budget view for one year from real data and print the metrics.

    python -m dfo_statsregnskap appropriations --out DIR
    python core/ontology/lab/run_state_budget.py --lines DIR/state_budget_lines.jsonl --year 2026 \
        [--profiles SSB/kommune_user_groups.jsonl] [--costs SSB/kommune_service_costs.jsonl] \
        [--laws-pack gjeldende-lover.tar.bz2] --out DIR

Writes ``state_budget_view_{year}.json`` into the output folder.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ogl_ontology import budget
from ogl_ontology.links import PackSectionIndex


def _jsonl(path: Path | None) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")] if path else []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--lines", type=Path, required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--profiles", type=Path)
    parser.add_argument("--costs", type=Path)
    parser.add_argument("--laws-pack", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    record = budget.view(_jsonl(args.lines), args.year, _jsonl(args.profiles), _jsonl(args.costs),
                         index=PackSectionIndex(args.laws_pack) if args.laws_pack else None)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"state_budget_view_{args.year}.json").write_text(
        json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1) + "\n", "utf-8")
    print(json.dumps(budget.summarise(record), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
