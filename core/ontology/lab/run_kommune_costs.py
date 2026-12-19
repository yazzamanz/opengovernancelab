"""Build kommune service costs from real data and print the metrics.

    python -m ssb_pxweb accounts --out DIR
    python core/ontology/lab/run_kommune_costs.py --accounts DIR/ssb_kommune_accounts.jsonl \
        [--profiles DIR/kommune_user_groups.jsonl] [--users DIR/ssb_service_users.jsonl] --out DIR [--show 0301]

Writes ``kommune_service_costs.jsonl`` into the output folder.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ogl_ontology.groups import costs


def _jsonl(path: Path | None) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")] if path else []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--accounts", type=Path, required=True)
    parser.add_argument("--profiles", type=Path)
    parser.add_argument("--users", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--show", help="kommune code to print the record for")
    args = parser.parse_args()
    records = costs.kommune_costs(_jsonl(args.accounts), _jsonl(args.profiles), _jsonl(args.users))
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "kommune_service_costs.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps(costs.summarise_costs(records), ensure_ascii=False, indent=2))
    if args.show:
        print(json.dumps(next(r for r in records if r["region_code"] == args.show), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
