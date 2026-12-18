"""Join services, laws and regulations on real data and print metrics (issue #23).

    python -m law_graph_agent.export_regulations --laws gjeldende-lover.tar.bz2 \
      --forskrifter gjeldende-sentrale-forskrifter.tar.bz2 --out-dir REG
    ogl-public-services fdk --out OUT
    python core/ontology/lab/run_asserted.py OUT/fdk_legal_links.jsonl LAWS_PACK.tar.bz2 OUT
    python core/ontology/lab/run_chain.py OUT/service_law_links_asserted.jsonl REG OUT

Writes ``service_regulation_context.jsonl`` into the output folder.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from ogl_ontology.links.chain import BasedOnIndex, shared_basis, summarise


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    links_path, reg_dir, out_dir = Path(argv[0]), Path(argv[1]), Path(argv[2])
    service_links = _jsonl(links_path)
    regulations = {r["id"]: r for r in _jsonl(reg_dir / "regulations.jsonl")}
    index = BasedOnIndex(_jsonl(reg_dir / "based_on.jsonl"))
    records = shared_basis(service_links, index, regulations)
    out = out_dir / "service_regulation_context.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records), "utf-8")
    manifest = json.loads((reg_dir / "manifest.json").read_text("utf-8"))
    metrics = dict(
        summarise(service_links, records, index),
        regulations_in_export=len(regulations),
        laws_pack_sha256=manifest.get("laws_pack_sha256"),
        regulations_pack_sha256=manifest.get("regulations_pack_sha256"),
        input_sha256=hashlib.sha256(links_path.read_bytes()).hexdigest(),
        output=out.name,
        output_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
    )
    json.dump(metrics, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
