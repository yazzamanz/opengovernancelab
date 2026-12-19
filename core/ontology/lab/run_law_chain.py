"""From each law to its Stortinget case, for the sessions read from Stortinget.

    python core/ontology/lab/run_law_chain.py --lovtidend DIR --stortinget DIR --session 2025-2026 [--session …] \\
        --out DIR [--show N]

``--lovtidend`` is the folder ``python -m lovtidend origin`` wrote to, ``--stortinget`` the folder
``python -m stortinget law-cases`` wrote to. A manifest that says ``ok: false`` stops the run. Writes ``law_chain.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ogl_ontology.lawchain import law_chain


def _jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _passed(manifest: Path) -> bool:
    if not manifest.exists():
        print(f"warning: no manifest at {manifest}; cannot tell whether that run passed its checks.", file=sys.stderr)
        return True
    if json.loads(manifest.read_text(encoding="utf-8")).get("ok") is False:
        print(f"error: {manifest} says the run failed its checks (ok: false). Its records are not joined.", file=sys.stderr)
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--lovtidend", type=Path, required=True)
    parser.add_argument("--stortinget", type=Path, required=True)
    parser.add_argument("--session", action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--show", type=int, default=5)
    args = parser.parse_args(argv)
    manifests = [args.lovtidend / "law_origin.manifest.json",
                 *(args.stortinget / f"stortinget_law_cases_{s}.manifest.json" for s in args.session)]
    if not all([_passed(m) for m in manifests]):
        return 1
    cases, publications = [], []
    for session in args.session:
        cases += _jsonl(args.stortinget / f"stortinget_law_cases_{session}.jsonl")
        publications += _jsonl(args.stortinget / f"stortinget_publications_{session}.jsonl")
    view = law_chain(_jsonl(args.lovtidend / "law_decision_links.jsonl"), cases, publications,
                     _jsonl(args.lovtidend / "law_origin.jsonl"))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "law_chain.json").write_text(json.dumps(view, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(json.dumps(view["summary"], ensure_ascii=False, indent=2))
    for row in [r for r in view["rows"] if r["status"] != "one_case"][: args.show]:
        print(f"{row['status']}: {row['law']} {row['law_decision']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
