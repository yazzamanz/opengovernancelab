"""Command line entry.

    python -m stortinget session 2026-2027 --out data/derived/stortinget

Writes ``stortinget_cases_{session}.jsonl``, ``stortinget_decisions_{session}.jsonl``
and ``stortinget_{session}.manifest.json``.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 the source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, api, records

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
LICENCE = {
    "claimed": "NLOD",
    "evidence": f"{api.TERMS_URL} says use follows the Norwegian Licence for Open Government Data (NLOD) "
                "in force at any time. Read on 2026-12-19. The page does not give a version number.",
    "attribution": "Kilde: Stortinget, data.stortinget.no",
    "verified": True,
}


def run(out: Path, session: str, get: api.Get = api.http_get, retrieved_at: str | None = None) -> dict:
    api.check_session(session)
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    sources, built = {}, {}
    for name, list_key, build in (("saker", "saker_liste", records.build_cases),
                                  ("stortingsvedtak", "stortingsvedtak_liste", records.build_decisions)):
        address = api.url(name, sesjonid=session)
        body = get(address)
        provenance = {"source": "stortinget", "source_url": address, "source_sha256": hashlib.sha256(body).hexdigest(),
                      "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
        try:
            built[name] = build(api.read(body, list_key), session, provenance)
        except (KeyError, ValueError, TypeError) as error:
            raise api.SourceError(f"{name} could not be read: {type(error).__name__}: {error}") from error
        sources[name] = {"url": address, "sha256": provenance["source_sha256"], "bytes": len(body)}
    cases, decisions = built["saker"], built["stortingsvedtak"]
    case_ids = {c["id"] for c in cases}
    failures = []
    if not cases:
        failures.append("no_cases")
    if len(case_ids) != len(cases) or len({d["id"] for d in decisions}) != len(decisions):
        failures.append("duplicate_ids")
    if any(c["case_type"] is None or c["status"] is None or c["document_group"] is None for c in cases):
        failures.append("unknown_case_code")
    if any(d["kind"] == "other" for d in decisions):
        failures.append("unknown_decision_kind")
    without_case = sum(d["case_id"] not in case_ids for d in decisions)
    budget = [d for d in decisions if d["kind"] == "budget"]
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for label, rows in (("cases", cases), ("decisions", decisions)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / f"stortinget_{label}_{session}.jsonl").write_bytes(body)
        outputs[f"stortinget_{label}_{session}.jsonl"] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    manifest = {
        "connector": "stortinget", "connector_version": __version__, "retrieved_at": retrieved_at, "session": session,
        "sources": sources, "cases": len(cases), "decisions": len(decisions),
        "cases_by_type": dict(sorted(Counter(str(c["case_type"]) for c in cases).items())),
        "cases_by_status": dict(sorted(Counter(str(c["status"]) for c in cases).items())),
        "decisions_by_kind": dict(sorted(Counter(d["kind"] for d in decisions).items())),
        "decisions_without_case_in_session": without_case,
        "budget_decisions_with_appropriations": sum(bool(d["appropriations"]) for d in budget),
        "appropriation_rows": sum(len(d["appropriations"]) for d in budget),
        "tables_not_read": sum(d["tables_not_read"] for d in budget),
        "post_rows_without_amount": sum(d["post_rows_without_amount"] for d in budget),
        "source_sha256_note": "The answers carry the time they were made, so the checksums differ on every fetch.",
        "follow_up_of_requests": "not in the source",
        "licence": LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / f"stortinget_{session}.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stortinget", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("session", help="cases and decisions of one session")
    one.add_argument("session", help="for example 2026-2027")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run(args.out, args.session, retrieved_at=args.retrieved_at)
    except ValueError as error:
        parser.error(str(error))
    except (api.SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "licence"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
