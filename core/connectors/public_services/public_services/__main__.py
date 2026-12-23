"""Command line entry.

    python -m public_services fdk --out data/derived/services
    python -m public_services ptv --limit 500 --out /tmp/ptv
    python -m public_services rdf FILE.ttl --key demo --jurisdiction NO --out /tmp/demo
    python -m public_services regelide --commit SHA --out /tmp/regelide

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 the source could not be read or is too large
(nothing is written).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import conformance, model
from .http import HttpConfig, SourceError
from .sources import fdk, ptv, rdf_file, regelide


STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
KEY_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


def _now() -> str:
    return datetime.now(timezone.utc).strftime(STAMP_FORMAT)


def _utc_stamp(text: str) -> str:
    """``--retrieved-at`` goes into every record as provenance, so it must be a real timestamp."""
    try:
        datetime.strptime(text, STAMP_FORMAT)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a UTC timestamp like 2026-12-18T12:00:00Z") from None
    return text


def _source_key(text: str) -> str:
    """``--key`` names the output files and prefixes record ids, so it must be a plain name."""
    if not KEY_RE.fullmatch(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a plain name (letters, digits, '_' and '-' only)")
    return text


def run_fdk(
    out: Path,
    retrieved_at: str | None = None,
    fetch: fdk.Fetcher | None = None,
    max_triples: int = model.DEFAULT_MAX_TRIPLES,
) -> dict:
    fetch = fetch or fdk.http_fetcher()
    before = fdk.fetch_count(fetch)
    rows = fdk.fetch_rows(fetch)
    after = fdk.fetch_count(fetch)
    changed = before != after
    linked_expected = fdk.fetch_linked_count(fetch)
    linked_got = fdk.linked_records_in(rows)
    pages = fdk.fetch_catalogue_pages(fetch)
    failures = []
    if changed:
        # A catalogue that changed while we read it gives a mix of two states.
        failures.append("source_stable_during_fetch")
    if linked_expected != linked_got:
        failures.append("linked_records_complete")
    return model.run(
        rows,
        fdk.PROFILE,
        out,
        "fdk",
        retrieved_at or _now(),
        fdk.QUERY_SHA256,
        expected_count=after,
        extra={
            "endpoint_count_before_fetch": before,
            "source_changed_during_fetch": changed,
            "linked_records_described_by_endpoint": linked_expected,
            "linked_records_downloaded": linked_got,
            "law_reference": {
                key: fdk.current_laws()[key]
                for key in ("source", "pack_sha256", "pack_last_modified", "law_count")
            },
            "shacl_shapes_sha256": conformance.NO_SHAPES_SHA256,
            "cpsv_ap_no_version": conformance.CPSV_AP_NO_VERSION,
        },
        extra_failures=failures,
        max_triples=max_triples,
        pages=pages,
    )


def run_ptv(
    out: Path,
    limit: int | None,
    retrieved_at: str | None = None,
    fetch: ptv.JsonFetcher | None = None,
    max_triples: int = model.DEFAULT_MAX_TRIPLES,
) -> dict:
    fetch = fetch or ptv.http_json()
    stamp = retrieved_at or _now()
    pin = ptv.pin_from(stamp)
    ids, page_count = ptv.list_ids(fetch, limit, pin)
    services, not_served, modified = ptv.fetch_services(fetch, ids, pin)
    return model.run(
        ptv.rows_for(services),
        ptv.PROFILE,
        out,
        "ptv",
        stamp,
        ptv.QUERY_SHA256,
        expected_count=len(ids) - len(not_served) - len(modified),
        extra={
            "listing_pinned_before": pin,
            "listed_ids": len(ids),
            "listed_but_not_served": not_served,
            "left_out_modified_after_pin": modified,
            "api_page_count": page_count,
            "sample_limit": limit,
            "mapping_version": ptv.MAPPING_VERSION,
        },
        max_triples=max_triples,
    )


def run_rdf(
    path: Path,
    key: str,
    jurisdiction: str,
    out: Path,
    retrieved_at: str | None = None,
    max_triples: int = model.DEFAULT_MAX_TRIPLES,
) -> dict:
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
        max_triples=max_triples,
    )
    report["seconds_parse"] = round(parsed - started, 3)
    report["seconds_pipeline"] = round(time.perf_counter() - parsed, 3)
    return report


def run_regelide(
    commit: str,
    out: Path,
    file: Path | None = None,
    retrieved_at: str | None = None,
    max_triples: int = model.DEFAULT_MAX_TRIPLES,
    check_shapes: bool = True,
) -> dict:
    """Regel-IDE's open service catalogue at one commit (issue #209).

    Without ``file`` the one file is fetched at the commit. With it, that copy is read; the manifest then gives the
    sha256 of the bytes read, which is what says whether the copy is the file at the commit.
    """
    path = file or regelide.fetch(commit, out / "regelide_catalog-full.jsonld")
    digest = regelide.file_sha256(path)
    terms = regelide.stated_terms(path)
    rows = rdf_file.load_rows(path, "json-ld")
    report = model.run(
        rows,
        regelide.profile_for(commit),
        out,
        "regelide",
        retrieved_at or _now(),
        digest,
        expected_count=terms["services_in_file"],
        extra={"commit": commit, "file": regelide.FILE, "file_sha256": digest, "repository": regelide.REPOSITORY, **terms},
        extra_failures=terms["failures"],
        max_triples=max_triples,
    )
    if check_shapes:
        # The file goes through unchanged, so a break of a CPSV-AP-NO rule is the source's unless the gate says it is ours.
        shapes = conformance.check_no(out / "regelide_services.ttl")
        ours = conformance.gate(shapes)
        report["shacl"] = {"results_by_cause": shapes["results_by_cause"], "connector_groups": [g["path"] for g in ours],
                           "shapes_sha256": conformance.NO_SHAPES_SHA256}
        if ours:
            report["failures"] = sorted(set(report["failures"]) | {"shacl_connector"})
            report["ok"] = False
        manifest = out / "regelide_services.manifest.json"
        manifest.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest a public service catalogue into OGL records.")
    sub = parser.add_subparsers(dest="source", required=True)
    for name in ("fdk", "ptv", "rdf", "regelide"):
        p = sub.add_parser(name)
        p.add_argument("--out", type=Path, required=name != "fdk", default=Path("data/derived/services"))
        p.add_argument(
            "--retrieved-at",
            type=_utc_stamp,
            default=None,
            help="Override the timestamp (UTC, as 2026-12-18T12:00:00Z).",
        )
        p.add_argument("--max-triples", type=int, default=model.DEFAULT_MAX_TRIPLES)
        if name in ("fdk", "ptv"):
            p.add_argument("--timeout", type=float, default=HttpConfig.timeout, help="Seconds per attempt.")
            p.add_argument("--retries", type=int, default=HttpConfig.retries, help="Extra attempts per call.")
        if name == "ptv":
            p.add_argument("--limit", type=int, default=None, help="Read only the first N services.")
        if name == "rdf":
            p.add_argument("file", type=Path)
            p.add_argument("--key", type=_source_key, required=True, help="Short name for the output files and ids.")
            p.add_argument("--jurisdiction", required=True)
        if name == "regelide":
            p.add_argument("--commit", required=True, help="The commit of the Regel-IDE repository to read, in full (40 hex digits).")
            p.add_argument("--file", type=Path, default=None, help="A copy of catalog-full.jsonld already fetched; read instead of fetching.")
    args = parser.parse_args(argv)
    try:
        if args.source == "fdk":
            config = HttpConfig(timeout=args.timeout, retries=args.retries)
            report = run_fdk(args.out, args.retrieved_at, fdk.http_fetcher(config=config), args.max_triples)
        elif args.source == "ptv":
            config = HttpConfig(timeout=args.timeout, retries=args.retries)
            report = run_ptv(args.out, args.limit, args.retrieved_at, ptv.http_json(config), args.max_triples)
        elif args.source == "regelide":
            report = run_regelide(args.commit, args.out, args.file, args.retrieved_at, args.max_triples)
        else:
            report = run_rdf(args.file, args.key, args.jurisdiction, args.out, args.retrieved_at, args.max_triples)
    except (SourceError, model.TooManyTriples) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    summary = {k: val for k, val in report.items() if not isinstance(val, list) or len(val) <= 10}
    json.dump(summary, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
