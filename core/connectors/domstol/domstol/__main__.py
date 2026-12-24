"""Command line entry.

    python -m domstol decisions --out data/derived/domstol --cache CACHE_DIR [--before court_decisions.jsonl] [--most 400]

Reads the site's own sitemap and the page of each decision of Høyesterett from 1 November 2021 on, one at a time with three
seconds between, and writes ``court_decisions.jsonl`` and ``court_decisions.manifest.json``. ``rulings`` says what is kept
and that no person is. Only those pages are asked for: never the PDF files, which robots.txt disallows, and no redirect is followed.

**A decision that was read before is not asked for again** when ``--before`` holds its record and the sitemap gives the
same day of change. ``--most`` bounds the pages asked for in one run; the rest are listed in the manifest and are read by the next.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``); 2 the source could
not be read (nothing is written).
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
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__, rulings

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "court_decisions.jsonl"
MANIFEST_FILE = "court_decisions.manifest.json"
PAUSE_SECONDS = 3.0
MOST_BYTES = 20_000_000
MOST_PAGES = 400
FEWEST_LISTED = 1000  # the sitemap had 1,378 decisions from 2021 on, 22 Dec 2026
MOST_NOT_READ = 10  # pages of one run in a layout the reader does not know; more, and the site has changed


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not the page."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # urllib then raises the 3xx answer as an HTTPError


def http_get(address: str, timeout: float = 60.0) -> tuple[int, bytes]:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-domstol/{__version__}"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
            body = response.read(MOST_BYTES + 1)
            if len(body) > MOST_BYTES:
                raise SourceError(f"{address} answered with more than {MOST_BYTES} bytes")
            return response.status, body
    except urllib.error.HTTPError as error:
        return error.code, b""
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise SourceError(f"{address} could not be fetched: {type(error).__name__}: {error}") from error


class Fetcher:
    """One request at a time, with a pause; only the sitemap and the pages of decisions."""

    def __init__(self, cache: Path, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, bytes]] = http_get, sleep: Callable[[float], None] = time.sleep):
        self.cache, self.pause, self.http, self.sleep = cache, pause, http, sleep
        self.requested: list[str] = []
        self.from_cache = 0
        cache.mkdir(parents=True, exist_ok=True)

    def get(self, address: str, keep: bool = True) -> tuple[int, bytes]:
        if address != rulings.SITEMAP and not rulings.is_page(address):
            raise SourceError(f"{address} is not a page this connector may ask for")
        stored = self.cache / (hashlib.sha256(address.encode()).hexdigest() + ".html")
        if keep and stored.exists():
            self.from_cache += 1
            return 200, stored.read_bytes()
        if self.requested:
            self.sleep(self.pause)
        self.requested.append(address)
        status, body = self.http(address)
        if status in (401, 403, 429):
            raise SourceError(f"{address} answered {status}")  # the site says no, and it is not asked again
        if keep and status == 200:
            stored.write_bytes(body)
        return status, body


def run_decisions(out: Path, cache: Path, fetcher: Fetcher | None = None, retrieved_at: str | None = None, before: Iterable[Mapping[str, Any]] = (),
                  most: int = MOST_PAGES) -> dict[str, Any]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    status, sitemap = fetcher.get(rulings.SITEMAP, keep=False)
    if status != 200:
        raise SourceError(f"{rulings.SITEMAP} answered {status}")
    listed = rulings.addresses(sitemap.decode("utf-8", "replace"))
    had = {r["page_url"]: r for r in before}
    records, not_read, left, asked, older = [], [], [], 0, 0
    for address, changed in listed:
        if (old := had.get(address)) and old["listed_change"] == changed:
            records.append(dict(old))
            continue
        if asked >= most:
            left.append(address)
            if old:
                records.append(dict(old))
            continue
        asked += 1
        status, body = fetcher.get(address)
        if status != 200:
            not_read.append({"address": address, "reason": f"answered {status}"})
            continue
        try:
            record = rulings.read_page(address, body.decode("utf-8", "replace"))
        except rulings.LayoutChanged as error:
            not_read.append({"address": address, "reason": str(error)})
            continue
        if record is None:
            older += 1
            continue
        records.append({**record, "listed_change": changed, "provenance": {"page_url": address, "retrieved_at": retrieved_at, "page_sha256": hashlib.sha256(body).hexdigest()}})
    by_number: dict[str, dict[str, Any]] = {}
    twice = []
    for record in records:  # the site has a few decisions on two pages; the one with most to say is kept
        other = by_number.get(record["id"])
        if other:
            twice.append(record["number"])
        if other is None or len(record["summary"]) > len(other["summary"]):
            by_number[record["id"]] = record
    records = sorted(by_number.values(), key=lambda r: (r["published"], r["id"]), reverse=True)
    failures = []
    if len(listed) < FEWEST_LISTED:
        failures.append(f"too_few_decisions_in_the_sitemap: {len(listed)}")
    if len(not_read) > MOST_NOT_READ:
        failures.append(f"too_many_pages_not_read: {len(not_read)}")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "domstol", "connector_version": __version__, "retrieved_at": retrieved_at, "attribution": rulings.ATTRIBUTION,
        "licence": "not stated for these pages by the publisher", "licence_verified": False, "requests": len(fetcher.requested), "from_cache": fetcher.from_cache,
        "listed": len(listed), "records": len(records), "kept_from_before": sum(r["provenance"]["retrieved_at"] != retrieved_at for r in records),
        "decided_before_the_first_day": older, "left_for_the_next_run": len(left), "pages_not_read": not_read, "on_two_pages": sorted(set(twice)),
        "with_a_section": sum(bool(r["passages"]) for r in records), "paragraphs_dropped": sum(r["paragraphs_dropped"] for r in records),
        "by_kind": dict(sorted(Counter(str(r["kind"]) for r in records).items())), "not_stored": "parties, counsel, judges, and the decision's own text",
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="domstol", description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    com = commands.add_parser("decisions", help="Høyesterett's decisions from 1 November 2021 on, as the court presents them")
    com.add_argument("--out", type=Path, required=True)
    com.add_argument("--cache", type=Path, required=True)
    com.add_argument("--before", type=Path, help="court_decisions.jsonl from an earlier run")
    com.add_argument("--most", type=int, default=MOST_PAGES)
    com.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        before = [json.loads(line) for line in args.before.read_text("utf-8").splitlines()] if args.before else []
        manifest = run_decisions(args.out, args.cache, retrieved_at=args.retrieved_at, before=before, most=args.most)
    except (SourceError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
