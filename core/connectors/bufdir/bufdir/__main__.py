"""Command line entry.

    python -m bufdir documents --out data/derived/bufdir --cache CACHE_DIR [--only NAME]

Reads Bufdir's sitemap, then each document it lists among the veiledere and retningslinjer and the tolkningsuttalelser,
one page at a time with a pause of three seconds, and writes ``bufdir_documents.jsonl`` (one record per document: its
title, kind, date and address, and the paragraphs with a "§") for the veiledere and retningslinjer, ``bufdir_statements.jsonl``
in the same form for the tolkningsuttalelser, and ``bufdir_documents.manifest.json``. Pages are kept in ``CACHE_DIR`` with the
time each was read, and are asked for again when they are a week old.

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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin

from . import __version__, documents

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "bufdir_documents.jsonl"
STATEMENTS_FILE = "bufdir_statements.jsonl"
MANIFEST_FILE = "bufdir_documents.manifest.json"
PAUSE_SECONDS = 3.0
RETRY_AFTER = (15.0, 60.0)  # seconds before a page is asked for again when Bufdir did not answer, or answered 5xx
LARGEST_PAGE = 20_000_000  # bytes; the largest page of 22 Dec 2026, Barnevernsrundskrivet, is 3.5 million
CACHE_DAYS = 7
MOST_UNREAD = 5  # pages that did not answer or have a new layout; they are listed, and with more the run fails
# On 22 Dec 2026 the sitemap listed 69 veiledere and retningslinjer, 161 tolkningsuttalelser and 3 from the ministry; far
# fewer means that the sitemap was not read whole or that the addresses have a new shape.
FEWEST_PAGES = 150


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not the page."""


class NoAnswer(SourceError):
    """One page did not answer, or answered with an error (429, 5xx), each time it was asked for."""


class TooLarge(NoAnswer):
    """One page is larger than a page of Bufdir's can be. It is not asked for again."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer to read, never an address to ask for: it could lead to any site."""

    def redirect_request(self, *args, **kwargs):  # type: ignore[override]
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def http_page(address: str, timeout: float = 90.0) -> tuple[int, str, str]:
    """Status, the address the page is at (for a redirect, the one it names, which is not asked for) and the markup."""
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-bufdir/{__version__}"})
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            body = response.read(LARGEST_PAGE + 1)
    except urllib.error.HTTPError as error:
        return error.code, urljoin(address, error.headers.get("Location") or address), ""
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise NoAnswer(f"{address} could not be fetched: {type(error).__name__}: {error}") from error
    if len(body) > LARGEST_PAGE:
        raise TooLarge(f"{address} is larger than {LARGEST_PAGE} bytes")
    return 200, address, body.decode("utf-8", "replace")


def now() -> datetime:
    return datetime.now(timezone.utc)


class Fetcher:
    """One request at a time, with a pause and a cache; only the addresses ``documents.allowed`` lets through."""

    def __init__(self, cache: Path, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, str, str]] = http_page, sleep=time.sleep,
                 clock: Callable[[], datetime] = now):
        self.cache, self.pause, self.http, self.sleep, self.clock = cache, pause, http, sleep, clock
        self.requested: list[str] = []
        self.moved: dict[str, str] = {}
        self.read_at: dict[str, str] = {}  # when each page was read from Bufdir, also when it now comes from the cache
        self.from_cache = 0
        cache.mkdir(parents=True, exist_ok=True)

    def _ask(self, address: str) -> tuple[int, str, str]:
        """Ask, and ask again when the site did not answer or answered 429 or 5xx. A refusal (401, 403) is never asked again."""
        for wait in (*RETRY_AFTER, None):
            self.requested.append(address)
            try:
                answer = self.http(address)
            except TooLarge:
                raise
            except NoAnswer:
                if wait is None:
                    raise
            else:
                if answer[0] < 500 and answer[0] != 429:
                    return answer
                if wait is None:
                    raise NoAnswer(f"{address} answered {answer[0]}")
            self.sleep(wait)
        raise AssertionError("the last round answers or raises")

    def _kept(self, stored: Path, stamp: Path) -> str | None:
        """When the page in the cache was read, or None when there is none, or it is a week old, or nothing says when."""
        if not (stored.exists() and stamp.exists()):
            return None
        read = stamp.read_text("utf-8").strip()
        return read if self.clock() - datetime.strptime(read, STAMP_FORMAT).replace(tzinfo=timezone.utc) < timedelta(days=CACHE_DAYS) else None

    def get(self, address: str, keep: bool = True) -> str | None:
        """The page, or None when it is gone (404, 410) or has moved. A redirect is written down and not followed."""
        documents.allowed(address)
        stored = self.cache / (hashlib.sha256(address.encode()).hexdigest() + ".html")
        stamp = stored.with_suffix(".read")
        if keep and (read := self._kept(stored, stamp)):
            self.from_cache += 1
            self.read_at[address] = read
            return stored.read_text("utf-8")
        if self.requested:
            self.sleep(self.pause)
        status, answered, markup = self._ask(address)
        if status in (404, 410):
            return None
        if status in (301, 302, 303, 307, 308):
            self.moved[address] = answered
            return None
        if status in (401, 403):
            raise SourceError(f"{address} answered {status}")
        if status != 200:
            raise NoAnswer(f"{address} answered {status}")
        self.read_at[address] = self.clock().strftime(STAMP_FORMAT)
        if keep:
            stored.write_text(markup, "utf-8")
            stamp.write_text(self.read_at[address] + "\n", "utf-8")
        return markup

    def older(self, address: str) -> str | None:
        """The copy of a page in the cache, however old it is. Only for its title, when the page could not be read now."""
        stored = self.cache / (hashlib.sha256(address.encode()).hexdigest() + ".html")
        return stored.read_text("utf-8") if stored.exists() else None


def left_out(address: str, reason: str, fetcher: Fetcher) -> dict[str, str | None]:
    """A record of a page that is on Bufdir's lists and was not read. It says nothing of the document but its title, when that is known."""
    listed, name, _ = documents.place(address)  # type: ignore[misc]
    try:
        title = documents.read_page(older, address)["document_title"] if (older := fetcher.older(address)) else None
    except documents.UnknownLayout:
        title = None
    return {"id": f"bufdir:{listed}:{name}", "list": listed, "document_url": address, "document_title": title, "left_out": reason}


def run_documents(out: Path, cache: Path, only: list[str] | None = None, fetcher: Fetcher | None = None, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or now().strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    sitemap = fetcher.get(documents.SITEMAP, keep=False)  # the list is asked for anew each run
    if not sitemap:
        raise SourceError("the sitemap could not be read")
    listed = documents.pages_in_sitemap(sitemap)
    chosen = [p for p in listed if not only or documents.place(p)[1] in only]
    records, gone, unknown, silent, not_read = [], [], [], [], []
    for address in chosen:
        try:
            markup = fetcher.get(address)
        except NoAnswer:
            silent.append(address)
            not_read.append(left_out(address, "no_answer", fetcher))
            if len(silent) > MOST_UNREAD:  # the site is down: do not go on asking
                raise
            continue
        if markup is None:
            if address not in fetcher.moved:
                gone.append(address)
            not_read.append(left_out(address, "moved" if address in fetcher.moved else "not_found", fetcher))
            continue
        try:
            record = documents.read_page(markup, address)
        except documents.UnknownLayout:
            unknown.append(address)
            not_read.append(left_out(address, "layout_not_known", fetcher))
            continue
        # The day is outside the provenance: the page shows it, so a new reading must give the build a new checksum.
        record["publisher_notice_read"] = fetcher.read_at[address][:10] if record["publisher_notice"] else None
        record["provenance"] = {"page_url": address, "retrieved_at": fetcher.read_at[address], "page_sha256": hashlib.sha256(markup.encode()).hexdigest()}
        records.append(record)
    failures = []
    if not only and len(listed) < FEWEST_PAGES:
        failures.append("too_few_pages_in_the_sitemap")
    if [k for k, n in Counter(r["id"] for r in records).items() if n > 1]:
        failures.append("duplicate_ids")
    if len(unknown) + len(silent) > MOST_UNREAD:
        failures.append("too_many_pages_not_read")
    if records and not any(r["passages"] for r in records):
        failures.append("no_paragraph_with_a_section_sign")
    if not records:
        failures.append("no_records")
    lines = [*records, *not_read]  # the build and the page say which pages were not read
    is_letter = {r["id"]: r["list"].startswith("tolkningsuttalelser") for r in lines}
    bodies = {name: "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in lines if is_letter[r["id"]] == letters).encode()
              for name, letters in ((RECORDS_FILE, False), (STATEMENTS_FILE, True))}
    manifest = {
        "connector": "bufdir", "connector_version": __version__, "retrieved_at": retrieved_at,
        "licence": documents.LICENCE, "attribution": documents.ATTRIBUTION,
        "pages_listed": len(listed), "pages_read": len(chosen) - len(gone) - len(silent) - len(fetcher.moved) - len(unknown), "pages_gone": gone,
        "pages_moved": fetcher.moved, "pages_with_no_answer": silent, "pages_in_a_layout_not_known": unknown,
        "requests": len(fetcher.requested), "from_cache": fetcher.from_cache, "records": len(records),
        "by_list": dict(Counter(r["list"] for r in records)), "by_kind": dict(Counter(r["kind"] or "not said in the title" for r in records)),
        "without_a_date": [r["id"] for r in records if not r["published"]], "with_a_notice": [r["id"] for r in records if r["publisher_notice"]],
        "with_a_section_sign": sum(1 for r in records if r["passages"]), "passages": sum(len(r["passages"]) for r in records),
        "signs_outside_passages": {r["id"]: r["signs_outside_passages"] for r in records if r["signs_outside_passages"]},
        "outputs": {name: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)} for name, body in bodies.items()},
        "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    for name, body in bodies.items():
        (out / name).write_bytes(body)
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
