"""Command line entry.

    python -m public_services fdk --out data/derived/services
    python -m public_services ptv --limit 500 --out /tmp/ptv
    python -m public_services rdf FILE.ttl --key demo --jurisdiction NO --out /tmp/demo
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import model
from .sources import fdk, ptv, rdf_file


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_fdk(out: Path, retrieved_at: str | None = None, fetch: fdk.Fetcher | None = None) -> dict:
    fetch = fetch or fdk.http_fetcher()
    before = fdk.fetch_count(fetch)
    rows = fdk.fetch_rows(fetch)
    after = fdk.fetch_count(fetch)
    return model.run(
        rows,
        fdk.PROFILE,
        out,
        "fdk",
        retrieved_at or _now(),
        fdk.QUERY_SHA256,
        expected_count=after,
        extra={"endpoint_count_before_fetch": before, "source_changed_during_fetch": before != after},
    )


def run_ptv(
    out: Path, limit: int | None, retrieved_at: str | None = None, fetch: ptv.JsonFetcher | None = None
) -> dict:
    fetch = fetch or ptv.http_json()
    ids, page_count = ptv.list_ids(fetch, limit)
    services, unavailable = ptv.fetch_services(fetch, ids)
    return model.run(
        ptv.rows_for(services),
        ptv.PROFILE,
        out,
        "ptv",
        retrieved_at or _now(),
        ptv.QUERY_SHA256,
        expected_count=len(ids) - len(unavailable),
        extra={
            "listed_ids": len(ids),
            "listed_but_not_served": unavailable,
            "api_page_count": page_count,
            "sample_limit": limit,
            "mapping_version": ptv.MAPPING_VERSION,
        },
    )


def run_rdf(path: Path, key: str, jurisdiction: str, out: Path, retrieved_at: str | None = None) -> dict:
    started = time.perf_counter()
    rows = rdf_file.load_rows(path)
    parsed = time.perf_counter()
    report = model.run(
        rows,
        rdf_file.profile_for(path, key, jurisdiction),
        out,
        key,
        retrieved_at or _now(),
        model.sha256_of(path.name),
    )
    report["seconds_parse"] = round(parsed - started, 3)
    report["seconds_pipeline"] = round(time.perf_counter() - parsed, 3)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest a public service catalogue into OGL records.")
    sub = parser.add_subparsers(dest="source", required=True)
    for name in ("fdk", "ptv", "rdf"):
        p = sub.add_parser(name)
        p.add_argument("--out", type=Path, required=name != "fdk", default=Path("data/derived/services"))
        p.add_argument("--retrieved-at", default=None, help="Override the timestamp (UTC, ISO 8601).")
        if name == "ptv":
            p.add_argument("--limit", type=int, default=None, help="Read only the first N services.")
        if name == "rdf":
            p.add_argument("file", type=Path)
            p.add_argument("--key", required=True)
            p.add_argument("--jurisdiction", required=True)
    args = parser.parse_args(argv)
    if args.source == "fdk":
        report = run_fdk(args.out, args.retrieved_at)
    elif args.source == "ptv":
        report = run_ptv(args.out, args.limit, args.retrieved_at)
    else:
        report = run_rdf(args.file, args.key, args.jurisdiction, args.out, args.retrieved_at)
    summary = {k: val for k, val in report.items() if not isinstance(val, list) or len(val) <= 10}
    json.dump(summary, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
