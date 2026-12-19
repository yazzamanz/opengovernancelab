"""Links from a consultation to what the ministry says came of it, as stated on the consultation's page.

    python core/ontology/lab/run_consultation_links.py --pages DIR/consultation_pages.jsonl --out DIR

``--pages`` is the file ``python -m regjeringen consultation-pages`` wrote. A manifest next to it that says
``ok: false`` stops the run. Writes ``consultation_result_links.jsonl`` and ``consultation_result_links.summary.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ogl_ontology.lawchain import consultation_result_links


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--pages", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    manifest = args.pages.with_name("consultation_pages.manifest.json")
    if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8")).get("ok") is False:
        print(f"error: {manifest} says the run failed its checks (ok: false). Its records are not used.", file=sys.stderr)
        return 1
    if not manifest.exists():
        print(f"warning: no manifest at {manifest}; cannot tell whether that run passed its checks.", file=sys.stderr)
    with args.pages.open(encoding="utf-8") as handle:
        pages = [json.loads(line) for line in handle if line.strip()]
    links, summary = consultation_result_links(pages)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "consultation_result_links.jsonl").write_text("".join(json.dumps(l, ensure_ascii=False, sort_keys=True) + "\n" for l in links))
    (args.out / "consultation_result_links.summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "result_links_to_something_else"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
