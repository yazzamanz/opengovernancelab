"""Command line entry.

    python -m helsedirektoratet commentaries --out data/derived/helsedirektoratet --cache CACHE_DIR [--only NAME]
    python -m helsedirektoratet guides --out data/derived/helsedirektoratet --cache CACHE_DIR

Reads Helsedirektoratet's sitemap, then each chapter page of every rundskriv "…-med-kommentarer" it lists, one page
at a time with a pause of three seconds, and writes ``helsedirektoratet_commentaries.jsonl`` (one record per section
block: the section it is about and the directorate's comment) and ``helsedirektoratet_commentaries.manifest.json``.
Pages are kept in ``CACHE_DIR`` with the time each was read, so a rerun asks for nothing twice. A page from there keeps that time in
its records, and is asked for again when it is a week old.

``guides`` reads the few pages of the directorate's guides that say what a service is (``guides.PAGES``, issue #454) at the same
pace, and writes ``helsedirektoratet_guides.jsonl`` (one record per page) and its manifest. A page that is gone, cannot be read or
has another shape is named in the manifest, and the others are still written.

A page that does not answer, or answers 429 or 5xx, is asked for at most two more times, with longer waits. A refusal is not asked
for again, and a redirect is followed only within helsedirektoratet.no (issue #519).

With ``--last-good DIR`` the comments of each good run are kept in DIR. When the source then cannot be read, the comments kept
there are used, if they are at most ``OLDEST_DAYS`` days old, and the run says so. They keep the time they were read, and the
portal shows that day.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``); 2 the
source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from public_services import http

from . import __version__, commentaries, guides

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "helsedirektoratet_commentaries.jsonl"
MANIFEST_FILE = "helsedirektoratet_commentaries.manifest.json"
GUIDES_FILE = "helsedirektoratet_guides.jsonl"
GUIDES_MANIFEST_FILE = "helsedirektoratet_guides.manifest.json"
PAUSE_SECONDS = 3.0
# Six lovkommentarer over about 48 pages were listed on 21 Dec 2026; far fewer means the sitemap was not read whole.
FEWEST_PAGES = 20
CACHE_DAYS = 7  # a page in the cache is asked for again when it is this old
OLDEST_DAYS = 14  # comments read longer ago than this do not stand in for a source that cannot be read


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not the page."""


def http_page(address: str, timeout: float = 60.0) -> tuple[int, str]:
    try:
        status, body = http.read(address, f"opengovernancelab-helsedirektoratet/{__version__}", timeout=timeout, site="helsedirektoratet.no")
    except http.SourceError as error:
        raise SourceError(str(error)) from error
    return status, body.decode("utf-8", "replace")


class Fetcher:
    """One request at a time, with a pause and a cache; only the addresses ``allow`` lets through."""

    def __init__(self, cache: Path, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, str]] = http_page, sleep=time.sleep,
                 allow: Callable[[str], str] = commentaries.allowed, clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self.cache, self.pause, self.http, self.sleep, self.allow, self.clock = cache, pause, http, sleep, allow, clock
        self.requested: list[str] = []
        self.read_before: dict[str, str] = {}  # when each page that now comes from the cache was read
        self.from_cache = 0
        cache.mkdir(parents=True, exist_ok=True)

    def _kept(self, stored: Path, stamp: Path) -> str | None:
        """When the page in the cache was read, or None when there is none, or it is a week old, or nothing says when."""
        try:
            read = stamp.read_text("utf-8").strip()
            age = self.clock() - datetime.strptime(read, STAMP_FORMAT).replace(tzinfo=timezone.utc)
        except (OSError, ValueError):
            return None
        return read if stored.exists() and timedelta(0) <= age < timedelta(days=CACHE_DAYS) else None

    def get(self, address: str, keep: bool = True) -> str | None:
        self.allow(address)
        stored = self.cache / (hashlib.sha256(address.encode()).hexdigest() + ".html")
        stamp = stored.with_suffix(".read")
        if keep and (read := self._kept(stored, stamp)):
            self.from_cache += 1
            self.read_before[address] = read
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
            stamp.write_text(self.clock().strftime(STAMP_FORMAT) + "\n", "utf-8")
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
            record["provenance"] = {"page_url": address, "retrieved_at": fetcher.read_before.get(address, retrieved_at), "page_sha256": hashlib.sha256(markup.encode()).hexdigest()}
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
        "connector": "helsedirektoratet", "connector_version": __version__, "retrieved_at": min([retrieved_at, *fetcher.read_before.values()]),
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


def _good(folder: Path) -> tuple[bytes, bytes, str]:
    """The comments in a folder, their manifest and the day they were read. Raises ValueError when they are not whole or not good."""
    body, manifest = (folder / RECORDS_FILE).read_bytes(), (folder / MANIFEST_FILE).read_bytes()
    said = json.loads(manifest)
    if said["ok"] is not True or said["outputs"][RECORDS_FILE]["sha256"] != hashlib.sha256(body).hexdigest():
        raise ValueError("they are not the whole result of a good run")
    return body, manifest, said["retrieved_at"][:10]


def _put(folder: Path, body: bytes, manifest: bytes) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / RECORDS_FILE).write_bytes(body)
    (folder / MANIFEST_FILE).write_bytes(manifest)


def keep_last_good(out: Path, kept: Path) -> None:
    """Keep the comments of this run for a later one. It never stops a run."""
    try:
        body, manifest, _ = _good(out)
        _put(kept, body, manifest)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"[comments] Helsedirektoratet's comments were not kept for a later build: {error}")


def use_last_good(kept: Path, out: Path, why: str, today: date) -> dict:
    """The comments of the last good run, when the source cannot be read. Raises SourceError when there are none that can be used."""
    try:
        body, manifest, day = _good(kept)
        age = (today - date.fromisoformat(day)).days
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SourceError(f"{why}; and no earlier comments can be used: {type(error).__name__}: {error}") from error
    if not 0 <= age <= OLDEST_DAYS:
        raise SourceError(f"{why}; and the earlier comments were read on {day}, more than {OLDEST_DAYS} days ago")
    _put(out, body, manifest)
    print(f"[comments] Helsedirektoratet could not be read, so its comments as they were read on {day} are used: {why}")
    return json.loads(manifest)


def run_guides(out: Path, cache: Path, fetcher: Fetcher | None = None, retrieved_at: str | None = None) -> dict:
    """The guide pages, each one on its own: a page that cannot be read takes no other page with it."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache, allow=guides.allowed)
    records, not_read = [], {}
    for address in guides.PAGES:
        try:
            markup = fetcher.get(address)
        except SourceError as error:
            not_read[address] = str(error)
            continue
        record = guides.read_page(markup, address) if markup else None
        if record is None:
            not_read[address] = "the page is gone" if markup is None else "the page has no running text, heading or guide where they were"
            continue
        records.append({**record, "provenance": {"page_url": address, "retrieved_at": fetcher.read_before.get(address, retrieved_at), "page_sha256": hashlib.sha256(markup.encode()).hexdigest()}})
    if not records:
        raise SourceError("no guide page could be read: " + "; ".join(not_read.values()))
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "helsedirektoratet", "connector_version": __version__, "retrieved_at": min([retrieved_at, *fetcher.read_before.values()]),
        "licence": commentaries.LICENCE, "attribution": commentaries.ATTRIBUTION, "pages_listed": len(guides.PAGES), "records": len(records), "not_read": not_read,
        "requests": len(fetcher.requested), "from_cache": fetcher.from_cache, "without_a_date": [r["page_url"] for r in records if not r["last_changed"]],
        "outputs": {GUIDES_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": ["a_page_was_not_read"] if not_read else [], "ok": not not_read,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / GUIDES_FILE).write_bytes(body)
    (out / GUIDES_MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="helsedirektoratet", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    com = commands.add_parser("commentaries", help="Helsedirektoratet's comments to each section, from its lovkommentarer")
    com.add_argument("--out", type=Path, required=True)
    com.add_argument("--cache", type=Path, required=True)
    com.add_argument("--only", default="", help="names of rundskriv to read, comma separated (default: every one the sitemap lists)")
    com.add_argument("--retrieved-at")
    com.add_argument("--last-good", type=Path, help="a folder that keeps the comments of the last good run, for a run in which the source cannot be read")
    gui = commands.add_parser("guides", help="the pages of Helsedirektoratet's guides that say what a service is")
    gui.add_argument("--out", type=Path, required=True)
    gui.add_argument("--cache", type=Path, required=True)
    gui.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        if args.command == "guides":
            manifest = run_guides(args.out, args.cache, retrieved_at=args.retrieved_at)
        elif args.last_good and args.only:
            parser.error("--last-good holds every rundskriv, so it does not go with --only")
        else:
            try:
                manifest = run_commentaries(args.out, args.cache, [n for n in args.only.split(",") if n] or None, retrieved_at=args.retrieved_at)
            except SourceError as error:
                if not args.last_good:
                    raise
                manifest = use_last_good(args.last_good, args.out, str(error), datetime.now(timezone.utc).date())
            else:
                if args.last_good and manifest["ok"]:
                    keep_last_good(args.out, args.last_good)
    except (SourceError, commentaries.NotAllowed) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("blocks_not_read", "titles")}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
