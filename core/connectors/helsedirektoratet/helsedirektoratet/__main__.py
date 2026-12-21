"""Command line entry.

    python -m helsedirektoratet commentaries --out data/derived/helsedirektoratet --cache CACHE_DIR [--only NAME]

Reads Helsedirektoratet's sitemap, then each chapter page of every rundskriv "…-med-kommentarer" it lists, one page
at a time with a pause of three seconds, and writes ``helsedirektoratet_commentaries.jsonl`` (one record per section
block: the section it is about and the directorate's comment) and ``helsedirektoratet_commentaries.manifest.json``.
Pages are kept in ``CACHE_DIR``, so a rerun asks for nothing twice.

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
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from . import __version__, commentaries

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "helsedirektoratet_commentaries.jsonl"
MANIFEST_FILE = "helsedirektoratet_commentaries.manifest.json"
PAUSE_SECONDS = 3.0
# Six lovkommentarer over about 48 pages were listed on 21 Dec 2026; far fewer means the sitemap was not read whole.
FEWEST_PAGES = 20


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not the page."""


def http_page(address: str, timeout: float = 60.0) -> tuple[int, str]:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-helsedirektoratet/{__version__}"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, ""
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise SourceError(f"{address} could not be fetched: {type(error).__name__}: {error}") from error


class Fetcher:
    """One request at a time, with a pause and a cache; only the addresses ``commentaries.allowed`` lets through."""

    def __init__(self, cache: Path, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, str]] = http_page, sleep=time.sleep):
        self.cache, self.pause, self.http, self.sleep = cache, pause, http, sleep
        self.requested: list[str] = []
        self.from_cache = 0
        cache.mkdir(parents=True, exist_ok=True)

    def get(self, address: str, keep: bool = True) -> str | None:
        commentaries.allowed(address)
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


def run_commentaries(out: Path, cache: Path, only: list[str] | None = None, fetcher: Fetcher | None = None, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    sitemap = fetcher.get(commentaries.SITEMAP, keep=False)  # the list is asked for anew each run
    if not sitemap:
        raise SourceError("the sitemap could not be read")
    listed = commentaries.pages_in_sitemap(sitemap)
    chosen = [p for p in listed if not only or commentaries.PAGE.match(p).group(1) in only]
    records, gone, unread, titles = [], [], {}, {}
    for address in chosen:
        markup = fetcher.get(address)
        if markup is None:
            gone.append(address)
            continue
        page = commentaries.read_page(markup, address)
        titles[commentaries.PAGE.match(address).group(1)] = titles.get(commentaries.PAGE.match(address).group(1)) or page["title"]
        if page["unread"]:
            unread[address] = page["unread"]
        for record in page["records"]:
            record["provenance"] = {"page_url": address, "retrieved_at": retrieved_at, "page_sha256": hashlib.sha256(markup.encode()).hexdigest()}
            records.append(record)
    failures = []
    if not only and len(listed) < FEWEST_PAGES:
        failures.append("too_few_pages_in_the_sitemap")
    if [k for k, n in Counter(r["id"] for r in records).items() if n > 1]:
        failures.append("duplicate_ids")
    if not records:
        failures.append("no_records")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "helsedirektoratet", "connector_version": __version__, "retrieved_at": retrieved_at,
        "licence": commentaries.LICENCE, "attribution": commentaries.ATTRIBUTION,
        "pages_listed": len(listed), "pages_read": len(chosen) - len(gone), "pages_gone": gone, "requests": len(fetcher.requested),
        "from_cache": fetcher.from_cache, "records": len(records), "with_a_comment": sum(1 for r in records if r["comment"]),
        "by_rundskriv": dict(Counter(r["rundskriv"] for r in records)), "titles": titles, "blocks_not_read": unread,
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="helsedirektoratet", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    com = commands.add_parser("commentaries", help="Helsedirektoratet's comments to each section, from its lovkommentarer")
    com.add_argument("--out", type=Path, required=True)
    com.add_argument("--cache", type=Path, required=True)
    com.add_argument("--only", default="", help="names of rundskriv to read, comma separated (default: every one the sitemap lists)")
    com.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run_commentaries(args.out, args.cache, [n for n in args.only.split(",") if n] or None, retrieved_at=args.retrieved_at)
    except (SourceError, commentaries.NotAllowed) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("blocks_not_read", "titles")}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
