"""Command line entry.

    python -m ssb_pxweb population --out data/derived/ssb
    python -m ssb_pxweb service-users --out data/derived/ssb
    python -m ssb_pxweb accounts --out data/derived/ssb

``population`` writes ``ssb_population_by_age.jsonl`` and ``ssb_population.manifest.json``.
``service-users`` writes ``ssb_service_users.jsonl`` and ``ssb_service_users.manifest.json``.
``accounts`` writes ``ssb_kommune_accounts.jsonl`` and ``ssb_kommune_accounts.manifest.json``.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 a source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from public_services.http import SourceError, get_json

from . import __version__, accounts, klass, population, users

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "ssb_population_by_age.jsonl"
MANIFEST_FILE = "ssb_population.manifest.json"
USERS_FILE = "ssb_service_users.jsonl"
USERS_MANIFEST = "ssb_service_users.manifest.json"
ACCOUNTS_FILE = "ssb_kommune_accounts.jsonl"
ACCOUNTS_MANIFEST = "ssb_kommune_accounts.manifest.json"


def _day(text: str) -> str:
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date like 2026-01-01") from None


def _stamp(text: str) -> str:
    try:
        datetime.strptime(text, STAMP_FORMAT)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a UTC timestamp like 2026-12-19T12:00:00Z") from None
    return text


def run_population(out: Path, on: str, alternatives: list[str], retrieved_at: str | None = None, get=get_json) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    kommuner = klass.kommuner_at(on, get)
    records, facts = population.build(kommuner, on[:4], alternatives, get, retrieved_at)

    failures = []
    if not kommuner:
        failures.append("no_kommuner")
    if facts["kommuner_not_in_registered_table"]:
        failures.append("kommune_missing_in_registered_table")
    if facts["kommuner_not_in_projected_table"]:
        failures.append("kommune_missing_in_projected_table")
    if facts["cells_without_value"]:
        failures.append("cells_without_value")
    ids = [r["id"] for r in records]
    if len(set(ids)) != len(ids):
        failures.append("duplicate_ids")

    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "ssb_pxweb",
        "connector_version": __version__,
        "klass_date": on,
        "retrieved_at": retrieved_at,
        "records": len(records),
        **facts,
        "licence": population.LICENCE,
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures,
        "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_service_users(out: Path, on: str, retrieved_at: str | None = None, get=get_json) -> dict:
    return _run_tables(out, on, users.TABLES, USERS_FILE, USERS_MANIFEST, retrieved_at, get)


def run_accounts(out: Path, on: str, retrieved_at: str | None = None, get=get_json) -> dict:
    return _run_tables(out, on, accounts.TABLES, ACCOUNTS_FILE, ACCOUNTS_MANIFEST, retrieved_at, get)


def _run_tables(out: Path, on: str, tables, records_file: str, manifest_file: str, retrieved_at, get) -> dict:
    """Fetch the cells named in ``tables`` for the kommuner valid on ``on`` and write records and manifest."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    kommuner = klass.kommuner_at(on, get)
    records, facts = users.build(kommuner, tables, get=get, retrieved_at=retrieved_at)
    failures = []
    if not kommuner:
        failures.append("no_kommuner")
    if any(t["kommuner_not_in_table"] for t in facts["tables"].values()):
        failures.append("kommune_missing_in_table")
    ids = [r["id"] for r in records]
    if len(set(ids)) != len(ids):
        failures.append("duplicate_ids")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "ssb_pxweb",
        "connector_version": __version__,
        "klass_date": on,
        "retrieved_at": retrieved_at,
        "records": len(records),
        **facts,
        "licence": population.LICENCE,
        "outputs": {records_file: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures,
        "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / records_file).write_bytes(body)
    (out / manifest_file).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ssb_pxweb", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    pop = commands.add_parser("population", help="population by kommune and age, registered and projected")
    pop.add_argument("--out", type=Path, required=True)
    pop.add_argument("--date", type=_day, default=f"{date.today().year}-01-01",
                     help="kommune set and registered year (default: 1 January this year)")
    pop.add_argument("--alternatives", default=",".join(population.DEFAULT_ALTERNATIVES),
                     help="projection alternatives, comma separated (default: %(default)s)")
    pop.add_argument("--retrieved-at", type=_stamp)
    use = commands.add_parser("service-users", help="users of municipal services from KOSTRA tables, latest year")
    use.add_argument("--out", type=Path, required=True)
    use.add_argument("--date", type=_day, default=f"{date.today().year}-01-01", help="kommune set (default: 1 January this year)")
    use.add_argument("--retrieved-at", type=_stamp)
    acc = commands.add_parser("accounts", help="kommune accounts from KOSTRA: spending per service function and financing")
    acc.add_argument("--out", type=Path, required=True)
    acc.add_argument("--date", type=_day, default=f"{date.today().year}-01-01", help="kommune set (default: 1 January this year)")
    acc.add_argument("--retrieved-at", type=_stamp)
    args = parser.parse_args(argv)
    try:
        if args.command == "service-users":
            manifest = run_service_users(args.out, args.date, args.retrieved_at)
        elif args.command == "accounts":
            manifest = run_accounts(args.out, args.date, args.retrieved_at)
        else:
            manifest = run_population(args.out, args.date, [a for a in args.alternatives.split(",") if a], args.retrieved_at)
    except SourceError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "licence"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
