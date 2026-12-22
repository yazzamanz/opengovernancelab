"""Command line entry.

    python -m bufdir documents --out data/derived/bufdir --cache CACHE_DIR [--only NAME]

Reads Bufdir's sitemap, then each document it lists among the veiledere and retningslinjer and the tolkningsuttalelser,
one page at a time with a pause of three seconds, and writes ``bufdir_documents.jsonl`` (one record per document: its
title, kind, date and address, and the paragraphs with a "§") and ``bufdir_documents.manifest.json``. Pages are kept in
``CACHE_DIR``, so a rerun asks for nothing twice.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``); 2 the
source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, documents

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "bufdir_documents.jsonl"
MANIFEST_FILE = "bufdir_documents.manifest.json"
PAUSE_SECONDS = 3.0
# On 22 Dec 2026 the sitemap listed 69 veiledere and retningslinjer, 161 tolkningsuttalelser and 3 from the ministry; far
# fewer means that the sitemap was not read whole or that the addresses have a new shape.
FEWEST_PAGES = 150


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not the page."""


def http_page(address: str, timeout: float = 90.0) -> tuple[int, str]:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-bufdir/{__version__}"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, ""
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise SourceError(f"{address} could not be fetched: {type(error).__name__}: {error}") from error


class Fetcher:
    """One request at a time, with a pause and a cache; only the addresses ``documents.allowed`` lets through."""

    def __init__(self, cache: Path, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, str]] = http_page, sleep=time.sleep):
        self.cache, self.pause, self.http, self.sleep = cache, pause, http, sleep
        self.requested: list[str] = []
        self.from_cache = 0
        cache.mkdir(parents=True, exist_ok=True)

    def get(self, address: str, keep: bool = True) -> str | None:
        documents.allowed(address)
        stored = self.cache / (hashlib.sha256(address.encode()).hexdigest() + ".html")
        if keep and stored.exists():
            self.from_cache += 1
            return stored.read_text("utf-8")
        if self.requested:
            self.sleep(self.pause)
        self.requested.append(address)
        status, markup = self.http(address)
        if status == 404:
            return None
        if status != 200:
            raise SourceError(f"{address} answered {status}")
        if keep:
            stored.write_text(markup, "utf-8")
        return markup


def run_documents(out: Path, cache: Path, only: list[str] | None = None, fetcher: Fetcher | None = None, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    sitemap = fetcher.get(documents.SITEMAP, keep=False)  # the list is asked for anew each run
    if not sitemap:
        raise SourceError("the sitemap could not be read")
    listed = documents.pages_in_sitemap(sitemap)
    chosen = [p for p in listed if not only or documents.place(p)[1] in only]
    records, gone, unknown = [], [], []
    for address in chosen:
        markup = fetcher.get(address)
        if markup is None:
            gone.append(address)
            continue
        try:
            record = documents.read_page(markup, address)
        except documents.UnknownLayout:
            unknown.append(address)
            continue
        record["provenance"] = {"page_url": address, "retrieved_at": retrieved_at, "page_sha256": hashlib.sha256(markup.encode()).hexdigest()}
        records.append(record)
    failures = []
    if not only and len(listed) < FEWEST_PAGES:
        failures.append("too_few_pages_in_the_sitemap")
    if [k for k, n in Counter(r["id"] for r in records).items() if n > 1]:
        failures.append("duplicate_ids")
    if unknown:
        failures.append("pages_in_a_layout_not_known")
    if records and not any(r["passages"] for r in records):
        failures.append("no_paragraph_with_a_section_sign")
    if not records:
        failures.append("no_records")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "bufdir", "connector_version": __version__, "retrieved_at": retrieved_at,
        "licence": documents.LICENCE, "attribution": documents.ATTRIBUTION,
        "pages_listed": len(listed), "pages_read": len(chosen) - len(gone), "pages_gone": gone, "pages_in_a_layout_not_known": unknown,
        "requests": len(fetcher.requested), "from_cache": fetcher.from_cache, "records": len(records),
        "by_list": dict(Counter(r["list"] for r in records)), "by_kind": dict(Counter(r["kind"] or "not said in the title" for r in records)),
        "without_a_date": [r["id"] for r in records if not r["published"]], "with_a_notice": [r["id"] for r in records if r["publisher_notice"]],
        "with_a_section_sign": sum(1 for r in records if r["passages"]), "passages": sum(len(r["passages"]) for r in records),
        "signs_outside_passages": {r["id"]: r["signs_outside_passages"] for r in records if r["signs_outside_passages"]},
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bufdir", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    docs = commands.add_parser("documents", help="Bufdir's rundskriv, veiledere, retningslinjer and tolkningsuttalelser")
    docs.add_argument("--out", type=Path, required=True)
    docs.add_argument("--cache", type=Path, required=True)
    docs.add_argument("--only", default="", help="names of documents in the address, comma separated (default: every one the sitemap lists)")
    docs.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run_documents(args.out, args.cache, [n for n in args.only.split(",") if n] or None, retrieved_at=args.retrieved_at)
    except (SourceError, documents.NotAllowed) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
