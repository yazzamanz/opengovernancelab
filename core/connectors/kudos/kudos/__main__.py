"""Command line entry.

    python -m kudos bills --out data/derived/kudos [--before bill_remarks.jsonl] [--most 600] [--minutes 25]

Reads Kudos' own list of documents, picks the bills with law text from the session 1999-2000 on, fetches the file of each, one
at a time over one connection with a second between, and writes ``bill_remarks.jsonl`` and ``bill_remarks.manifest.json``. ``remarks`` says what is
kept. The API page (kudos.dfo.no/apne-data) allows 180 calls a minute and 5,000 an hour. Only the list and the files are asked
for, never the search page, which robots.txt closes, and no redirect is followed. No file is kept.

**A bill that was read before is not asked for again** when ``--before`` holds its record and the list gives the same file.
``--most`` and ``--minutes`` bound one run; the rest are read by the next.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``); 2 the source could
not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import json
import sys
import time
import urllib.parse
import urllib.request
import zlib
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__, bills
from .pdf import NotRead

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "bill_remarks.jsonl"
MANIFEST_FILE = "bill_remarks.manifest.json"
PAUSE_SECONDS = 1.0
LIST_TRIES, LIST_WAIT_SECONDS = 2, 60.0  # Kudos allows two calls a minute and ten an hour for the list; a run makes one, or two when the first fails
TRIES = 5  # new connections are often reset
MOST_BYTES = 100_000_000  # a file; the largest of 1,980 fetched on 24 Dec 2026 was well under this
MOST_BILLS = 600
MOST_MINUTES = 25.0
FEWEST_LISTED = 2000  # the list had 2,600 bills with law text from 1999 on, 24 Dec 2026
MOST_NOT_FETCHED = 20  # files of one run the site did not give; more, and something is wrong


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not what was asked for."""


class Site:
    """Kudos over one connection that is kept open. Half of all new connections were reset after twelve seconds (25 Dec 2026), so one for each file took a whole run for 84 files."""

    def __init__(self, timeout: float = 60.0):
        self.timeout = timeout
        self.connection: http.client.HTTPSConnection | None = None

    def _connect(self) -> http.client.HTTPSConnection:
        host = urllib.parse.urlsplit(bills.SITE).netloc
        proxy = None if urllib.request.proxy_bypass(host) else urllib.request.getproxies().get("https")
        if not proxy:
            return http.client.HTTPSConnection(host, timeout=self.timeout)
        at = urllib.parse.urlsplit(proxy if "://" in proxy else f"http://{proxy}")
        connection = http.client.HTTPSConnection(at.hostname or "", at.port, timeout=self.timeout)
        connection.set_tunnel(host, 443)
        return connection

    def _close(self) -> None:
        if self.connection:
            self.connection.close()
        self.connection = None

    def __call__(self, address: str) -> tuple[int, bytes]:
        """The status and the body. A redirect is an answer like any other, and is not followed."""
        if not address.startswith(f"{bills.SITE}/"):
            raise SourceError(f"{address} is not at {bills.SITE}")
        self.connection = self.connection or self._connect()
        try:
            self.connection.request("GET", address[len(bills.SITE):], headers={"User-Agent": f"opengovernancelab-kudos/{__version__}"})
            response = self.connection.getresponse()
            body = response.read(MOST_BYTES + 1)
        except (http.client.HTTPException, OSError) as error:
            self._close()  # the next request makes a new one
            raise SourceError(f"{address} could not be fetched: {type(error).__name__}: {error}") from error
        length = response.headers.get("Content-Length")
        if len(body) > MOST_BYTES:
            self._close()
            raise SourceError(f"{address} answered with more than {MOST_BYTES} bytes")
        if length and length.isdigit() and int(length) != len(body):
            self._close()
            raise SourceError(f"{address} was cut short: {len(body)} of {length} bytes")
        return response.status, body


http_get = Site()


class Fetcher:
    """One request at a time, with a pause; only the list and the files of documents. A reset connection is tried again, a refusal is not."""

    def __init__(self, cache: Path | None = None, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, bytes]] = http_get, sleep: Callable[[float], None] = time.sleep):
        self.pause, self.http, self.sleep = pause, http, sleep
        self.requested: list[str] = []

    def get(self, address: str) -> tuple[int, bytes]:
        if address != bills.LIST and not bills.is_file(address):
            raise SourceError(f"{address} is not an address this connector may ask for")
        tries, wait = (LIST_TRIES, LIST_WAIT_SECONDS) if address == bills.LIST else (TRIES, self.pause * 5)
        for left in range(tries - 1, -1, -1):
            if self.requested:
                self.sleep(self.pause)
            self.requested.append(address)
            try:
                status, body = self.http(address)
            except SourceError:
                if not left:
                    raise
                self.sleep(wait)
                continue
            if status in (401, 403, 429):
                raise SourceError(f"{address} answered {status}")  # the site says no, and it is not asked again
            if status < 500 or not left:
                return status, body
            self.sleep(wait)
        raise AssertionError("unreachable")


def _list(fetcher: Fetcher) -> list[dict[str, Any]]:
    status, body = fetcher.get(bills.LIST)
    if status != 200:
        raise SourceError(f"{bills.LIST} answered {status}")
    try:
        text = (gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body).decode("utf-8-sig")
        return bills.listed(text)
    except (OSError, EOFError, zlib.error, UnicodeDecodeError, KeyError) as error:
        raise SourceError(f"the list is not of the shape this connector knows: {type(error).__name__}: {error}") from error


def run_bills(out: Path, fetcher: Fetcher | None = None, retrieved_at: str | None = None, before: Iterable[Mapping[str, Any]] = (), most: int = MOST_BILLS,
              minutes: float = MOST_MINUTES, clock: Callable[[], float] = time.monotonic) -> dict[str, Any]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher, started = fetcher or Fetcher(), clock()
    listed = _list(fetcher)
    had = {r["id"]: r for r in before}
    done, waiting = {}, []
    for bill in listed:
        old = had.get(bill["id"])
        if old and bills.same(old, bill):
            done[bill["id"]] = bills.cleaned(old)
        if not old or not bills.same(old, bill) or old["read_by"] != bills.READER:
            waiting.append((bool(old), bill))
    waiting.sort(key=lambda item: item[0])  # those never read come first; the sort keeps the newest first in each half
    asked, not_fetched = 0, []
    for _, bill in waiting:
        if asked >= most or clock() - started > minutes * 60:
            break
        asked += 1
        try:
            status, body = fetcher.get(bill["document_url"])
        except SourceError as error:
            not_fetched.append({"address": bill["document_url"], "reason": str(error)})
            if len(not_fetched) > MOST_NOT_FETCHED:
                break
            continue
        if status != 200:
            not_fetched.append({"address": bill["document_url"], "reason": f"answered {status}"})
            continue
        if b"%PDF-" not in body[:1024]:  # a page that says something went wrong is no answer about the bill, so it is asked for next time
            not_fetched.append({"address": bill["document_url"], "reason": "the answer is no PDF"})
            continue
        try:
            record = bills.read(bill, body)
        except NotRead as error:  # pictures of pages, or a file that does not allow copying; the bill is listed as not read, and is not asked for again
            record = bills.marked({**bill, "read_by": bills.READER, "left_out": f"the file was not read: {error}", "passages": []})
        done[bill["id"]] = {**record, "provenance": {"page_url": bill["page_url"], "retrieved_at": retrieved_at}}
    records = [done[bill["id"]] for bill in listed if bill["id"] in done]
    failures = []
    if len(listed) < FEWEST_LISTED:
        failures.append(f"too_few_bills_in_the_list: {len(listed)}")
    if len(not_fetched) > MOST_NOT_FETCHED:
        failures.append(f"too_many_files_not_fetched: {len(not_fetched)}")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "kudos", "connector_version": __version__, "retrieved_at": retrieved_at, "attribution": bills.ATTRIBUTION,
        "licence": "not stated at kudos.dfo.no/apne-data", "licence_verified": False, "requests": len(fetcher.requested), "listed": len(listed), "records": len(records),
        "kept_from_before": sum(r["provenance"]["retrieved_at"] != retrieved_at for r in records), "left_for_the_next_run": len(waiting) - asked, "files_not_fetched": not_fetched,
        "files_not_read": sorted(r["document_title"] for r in records if r.get("left_out")), **bills.counted(records),
        "not_stored": "the file; the chapters that are not remarks to a section; Kudos' own summaries (abstract), which do not say who or what wrote them",
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kudos", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("bills", help="the ministries' remarks to each section, in the bills with law text")
    command.add_argument("--out", type=Path, required=True)
    command.add_argument("--before", type=Path, help="the records of the run before; what they hold is not asked for again")
    command.add_argument("--most", type=int, default=MOST_BILLS)
    command.add_argument("--minutes", type=float, default=MOST_MINUTES)
    args = parser.parse_args(argv)
    before = [json.loads(line) for line in args.before.read_text("utf-8").splitlines() if line] if args.before else []
    try:
        manifest = run_bills(args.out, before=before, most=args.most, minutes=args.minutes)
    except SourceError as error:
        print(f"kudos: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: manifest[k] for k in ("listed", "records", "with_remarks", "remarks", "left_for_the_next_run", "failures")}, ensure_ascii=False))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
