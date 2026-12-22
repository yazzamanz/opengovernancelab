"""Command line entry.

    python -m nav_no guides --out data/derived/nav_no --cache CACHE_DIR
    python -m nav_no statements --out data/derived/nav_no --cache CACHE_DIR

Reads Nav's list of veiledere to sosialtjenesteloven and each PDF on it, one at a time with a pause of three seconds, and
writes ``nav_guides.jsonl`` (one record per veileder: what it is, and its text page by page for reading citations) and
``nav_guides.manifest.json``. A PDF is kept in ``CACHE_DIR``: its
address holds a checksum of the file, so a revised one is fetched anew.

``statements`` reads the same page and writes ``nav_statements.jsonl`` (one record per tolkningsuttalelse: title, theme, date and the
sentences that cite a section) and ``nav_statements.manifest.json``, which counts what was dropped.

A redirect is not followed: an old address on nav.no may lead to lovdata.no, whose pages are never asked for.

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
from typing import Any

from . import __version__, guides, pdftext, statements

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "nav_guides.jsonl"
MANIFEST_FILE = "nav_guides.manifest.json"
PAUSE_SECONDS = 3.0
MOST_BYTES = 20_000_000  # of one answer; the largest on 22 Dec 2026 was the page, 1.4 MB
# Nav listed three veiledere on 22 Dec 2026; fewer means the page was not read whole, or that Nav took one down: a person looks.
FEWEST_GUIDES = 3
STATEMENTS_FILE = "nav_statements.jsonl"
STATEMENTS_MANIFEST = "nav_statements.manifest.json"
# Nav listed 134 on 22 Dec 2026, 128 of them with a text of their own.
FEWEST_STATEMENTS = 100


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not the page."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # urllib then raises the 3xx answer as an HTTPError


def http_get(address: str, timeout: float = 60.0) -> tuple[int, bytes]:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-nav/{__version__}"})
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
    """One request at a time, with a pause and a cache; only the addresses ``guides.allowed`` lets through."""

    def __init__(self, cache: Path, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, bytes]] = http_get, sleep=time.sleep):
        self.cache, self.pause, self.http, self.sleep = cache, pause, http, sleep
        self.requested: list[str] = []
        self.from_cache = 0
        cache.mkdir(parents=True, exist_ok=True)

    def get(self, address: str, keep: bool = True) -> bytes:
        guides.allowed(address)
        stored = self.cache / (hashlib.sha256(address.encode()).hexdigest() + ".pdf")
        if keep and stored.exists():
            self.from_cache += 1
            return stored.read_bytes()
        if self.requested:
            self.sleep(self.pause)
        self.requested.append(address)
        status, body = self.http(address)
        if status != 200:
            raise SourceError(f"{address} answered {status}")
        if keep:
            stored.write_bytes(body)
        return body


def run_guides(out: Path, cache: Path, fetcher: Fetcher | None = None, retrieved_at: str | None = None) -> dict[str, Any]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    listed = guides.listed_guides(fetcher.get(guides.LIST_PAGE, keep=False).decode("utf-8", "replace"))  # the list is asked for anew each run
    records = []
    for guide in listed:
        body = fetcher.get(guide["address"])
        pdf = pdftext.read_apart(body)
        records.append({
            "id": f"nav:{guides.slug(guide['title'])}", "document_url": guide["address"], "document_title": guide["title"], "page_url": guide["address"],
            "page_title": guide["title"], "kind": guides.KIND, **guides.dates(pdf["artifacts"][0]), "publisher_status": None,
            "passages": guides.passages(pdf["pages"], pdf["links"]),
            "provenance": {"page_url": guide["address"], "retrieved_at": retrieved_at, "page_sha256": hashlib.sha256(body).hexdigest()}})
    failures = []
    if len(listed) < FEWEST_GUIDES:
        failures.append("too_few_veiledere_on_the_list")
    if [k for k, n in Counter(r["id"] for r in records).items() if n > 1]:
        failures.append("duplicate_ids")
    if undated := [r["id"] for r in records if not r["last_changed"]]:
        failures.append("a_veileder_with_no_date_of_change: " + ", ".join(undated))   # the build ties no page without one
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "nav_no", "connector_version": __version__, "retrieved_at": retrieved_at, "licence": guides.LICENCE, "licence_verified": False,
        "attribution": guides.ATTRIBUTION, "list_page": guides.LIST_PAGE, "requests": len(fetcher.requested), "from_cache": fetcher.from_cache,
        "records": len(records), "documents": [{**{k: r[k] for k in ("id", "document_title", "document_url", "published", "last_changed")},
                                                "pages": len(r["passages"]), "links_to_lovdata": sum(len(p.get("links", ())) for p in r["passages"])} for r in records],
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def run_statements(out: Path, cache: Path, fetcher: Fetcher | None = None, retrieved_at: str | None = None) -> dict[str, Any]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    page = fetcher.get(guides.LIST_PAGE, keep=False)
    read = statements.read_statements(page.decode("utf-8", "replace"))
    records = read.pop("records")
    for record in records:
        record["provenance"] = {"page_url": guides.LIST_PAGE, "retrieved_at": retrieved_at, "page_sha256": hashlib.sha256(page).hexdigest()}
    failures = []
    if len(records) < FEWEST_STATEMENTS:
        failures.append("too_few_statements_on_the_page")
    if [k for k, n in Counter(r["id"] for r in records).items() if n > 1]:
        failures.append("duplicate_ids")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "nav_no", "connector_version": __version__, "retrieved_at": retrieved_at, "licence": guides.LICENCE, "licence_verified": False,
        "attribution": guides.ATTRIBUTION, "list_page": guides.LIST_PAGE, "requests": len(fetcher.requested), "records": len(records), **read,
        "that_cite_no_section": sum(not r["passages"] for r in records), "without_a_date": [r["document_title"] for r in records if not r["last_changed"]],
        "outputs": {STATEMENTS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / STATEMENTS_FILE).write_bytes(body)
    (out / STATEMENTS_MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nav_no", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, run, what in (("guides", run_guides, "Nav's veiledere to sosialtjenesteloven"), ("statements", run_statements, "Nav's tolkningsuttalelser about it")):
        com = commands.add_parser(name, help=what)
        com.add_argument("--out", type=Path, required=True)
        com.add_argument("--cache", type=Path, required=True)
        com.add_argument("--retrieved-at")
        com.set_defaults(run=run)
    args = parser.parse_args(argv)
    try:
        manifest = args.run(args.out, args.cache, retrieved_at=args.retrieved_at)
    except (SourceError, guides.NotAllowed, guides.LayoutChanged, pdftext.NotReadable) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items()}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
