"""Command line entry.

    python -m lovtidend origin --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 \\
        --out data/derived/lovtidend

The packs are Lovdata's open ones, fetched beforehand from
``https://api.lovdata.no/v1/publicData/get/{file name}``. Writes ``law_origin.jsonl``,
``law_decision_links.jsonl`` and ``law_origin.manifest.json``.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 a pack could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, records

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
LICENCE = {
    "claimed": "NLOD 2.0",
    "evidence": "This project's contract records NLOD 2.0 for Lovdata's open packs. The page that describes the "
                "Lovtidend series, https://api.lovdata.no/publicData, was read on 2026-12-19 and its text names no "
                "licence. The laws themselves are documents from a public authority (åndsverkloven § 14).",
    "attribution": "Kilde: Lovdata, Norsk Lovtidend",
    "verified": False,
}
NOT_COVERED = ("Laws announced before 2001 are not in the packs. The connector does not ask Stortinget whether a "
               "law decision exists; stortinget_publication_id is built the way Stortinget numbers them.")


def run(out: Path, packs: list[Path], retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    laws, pack_facts = [], []
    for pack in packs:
        try:
            built, facts = records.build(pack, retrieved_at)
        except (tarfile.TarError, EOFError) as error:
            raise records.PackError(f"{pack} is not a readable pack: {type(error).__name__}: {error}") from error
        laws += built
        pack_facts.append(facts)
    laws.sort(key=lambda r: r["id"])
    links = records.links(laws)
    ids = Counter(r["id"] for r in laws)
    without_line = [r["id"] for r in laws if not r["origin_text"]]
    without_decision = [r["id"] for r in laws if r["origin_text"] and not r["law_decisions"]]
    without_session = [r["id"] for r in laws if any(d["stortinget_publication_id"] is None for d in r["law_decisions"])]
    failures = []
    if not laws:
        failures.append("no_laws")
    if any(count > 1 for count in ids.values()):
        failures.append("duplicate_ids")
    if without_line:
        failures.append("law_without_origin_line")
    if without_decision:
        failures.append("law_without_law_decision")
    if without_session:
        failures.append("law_decision_without_session")
    by_year: dict[str, Counter] = {}
    for record in laws:
        slot = by_year.setdefault(record["law"][4:8], Counter())
        slot["laws"] += 1
        for kind in {c["kind"] for c in record["citations"]}:
            slot[f"with_{kind}"] += 1
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("law_origin.jsonl", laws), ("law_decision_links.jsonl", links)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / name).write_bytes(body)
        outputs[name] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    manifest = {
        "connector": "lovtidend", "connector_version": __version__, "retrieved_at": retrieved_at, "packs": pack_facts,
        "laws": len(laws), "law_decision_links": len(links),
        "citations_by_kind": dict(sorted(Counter(c["kind"] for r in laws for c in r["citations"]).items())),
        "laws_by_year": {year: dict(sorted(counts.items())) for year, counts in sorted(by_year.items())},
        "laws_with_more_than_one_law_decision": [r["id"] for r in laws if len(r["law_decisions"]) > 1],
        "law_decisions_with_an_inherited_session": [r["id"] for r in laws if any(d["session_inherited"] for d in r["law_decisions"])],
        "laws_without_origin_line": without_line, "laws_without_law_decision": without_decision,
        "law_decisions_without_session": without_session,
        "law_files_whose_header_id_says_regulation": [r["id"] for r in laws if r["header_says_regulation"]],
        "not_read": [{"law": r["id"], "text": text} for r in laws for text in r["not_read"]],
        "laws_without_a_named_proposer": sum(r["proposed_by"] is None for r in laws),
        "the_link_is": "asserted by Lovdata in the law's header (miscInformation)",
        "not_covered": NOT_COVERED, "licence": LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / "law_origin.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lovtidend", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("origin", help="the origin line of every law in the packs")
    one.add_argument("--pack", type=Path, action="append", required=True, help="a Lovtidend avd. I pack; give it once per pack")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run(args.out, args.pack, args.retrieved_at)
    except (records.PackError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("licence", "laws_by_year")}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
