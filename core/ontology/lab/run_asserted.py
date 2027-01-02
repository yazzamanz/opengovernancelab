"""Resolve the legal links in a connector output file and print metrics (issue #23).

    ogl-public-services fdk --out OUT
    python core/ontology/lab/run_asserted.py OUT/fdk_legal_links.jsonl LAWS_PACK.tar.bz2 OUT [REGULATIONS_PACK.tar.bz2]

With the pack of central regulations as the fourth argument, stated links to regulations are looked up in it
(issue #89). Without it they are ``unverified``, as before.

Writes ``service_law_links_asserted.jsonl`` into the output folder and prints a
metrics JSON for the pull-request description.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from ogl_ontology.links.asserted import PackRegulationIndex, PackSectionIndex, resolve_asserted_links, summarise


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 4):
        print(__doc__, file=sys.stderr)
        return 2
    links_path, pack, out_dir = Path(argv[0]), Path(argv[1]), Path(argv[2])
    source_links = [json.loads(line) for line in links_path.read_text("utf-8").splitlines() if line.strip()]
    regulations_pack = Path(argv[3]) if len(argv) == 4 else None
    index = PackSectionIndex(pack)
    records = resolve_asserted_links(source_links, index, index.laws(), regulations=PackRegulationIndex(regulations_pack) if regulations_pack else None)
    out = out_dir / "service_law_links_asserted.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records), "utf-8")
    metrics = dict(
        summarise(records),
        input=links_path.name,
        input_sha256=hashlib.sha256(links_path.read_bytes()).hexdigest(),
        laws_pack_sha256=hashlib.sha256(pack.read_bytes()).hexdigest(),
        regulations_pack_sha256=hashlib.sha256(regulations_pack.read_bytes()).hexdigest() if regulations_pack else None,
        output=out.name,
        output_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
    )
    json.dump(metrics, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
