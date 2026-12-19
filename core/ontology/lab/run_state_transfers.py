"""List the state budget's posts 60 to 69 for one year, classified, and print the summary (issue #14, first part).

    python core/ontology/lab/run_state_transfers.py --lines DFO/state_budget_lines.jsonl --year 2026 --out OUT

Writes ``state_transfers_{year}.json``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ogl_ontology.budget.transfers import transfers


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--lines", type=Path, required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    record = transfers((json.loads(line) for line in args.lines.open(encoding="utf-8")), args.year)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"state_transfers_{args.year}.json").write_text(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1) + "\n", "utf-8")
    print(json.dumps(record["summary"], ensure_ascii=False, indent=2))
    return 0 if record["posts"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
