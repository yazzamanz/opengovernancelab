"""Join the change rows of the state budget file to Stortinget's cases and print the counts (issue #11).

    python -m dfo_statsregnskap appropriations --out DFO
    python -m stortinget session 2024-2025 --out ST        (one run per session)
    python core/ontology/lab/run_budget_decisions.py --lines DFO/state_budget_lines.jsonl --cases ST --out OUT

``--cases`` is a folder with ``stortinget_cases_*.jsonl`` files. Writes ``budget_decisions_linked.jsonl`` and
``budget_decisions_linked_report.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from ogl_ontology.budget.decisions import decision_links


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--lines", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    files = sorted(args.cases.glob("stortinget_cases_*.jsonl"))
    cases = [json.loads(line) for path in files for line in path.open(encoding="utf-8")]
    lines = (json.loads(line) for line in args.lines.open(encoding="utf-8"))
    found = decision_links(lines, cases)
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out / "budget_decisions_linked.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in found["records"]), "utf-8")
    report = dict(found["report"], case_files=[p.name for p in files], cases_read=len(cases), output=out.name,
                  output_sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    (args.out / "budget_decisions_linked_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if found["records"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
