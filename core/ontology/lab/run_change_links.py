"""Links from amending acts to the sections they change, from Lovdata's markings in the acts.

    python core/ontology/lab/run_change_links.py --lovtidend DIR --graph corpus_graph.json --out DIR

``--lovtidend`` is the folder ``python -m lovtidend changes`` wrote to. Writes ``law_change_links.jsonl`` and
``law_change_links.summary.json``. A manifest that says ``ok: false`` stops the run.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ogl_ontology.lawchain import change_links
from ogl_ontology.lawgraph import LawGraph


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--lovtidend", type=Path, required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    manifest = args.lovtidend / "law_changes.manifest.json"
    if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8")).get("ok") is False:
        print(f"error: {manifest} says the run failed its checks (ok: false). Its records are not used.", file=sys.stderr)
        return 1
    if not manifest.exists():
        print(f"warning: no manifest at {manifest}; cannot tell whether that run passed its checks.", file=sys.stderr)
    with (args.lovtidend / "law_changes.jsonl").open(encoding="utf-8") as handle:
        changes = [json.loads(line) for line in handle if line.strip()]
    graph = LawGraph.load(args.graph)
    links, summary = change_links(changes, graph.documents, graph.find_sections)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "law_change_links.jsonl").write_text("".join(json.dumps(l, ensure_ascii=False, sort_keys=True) + "\n" for l in links))
    (args.out / "law_change_links.summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
