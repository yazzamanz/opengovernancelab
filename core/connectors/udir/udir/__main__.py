"""Command line entry.

    python -m udir guidance --out data/derived/udir --cache CACHE_DIR

Reads Udir's two lists of rundskriv and veiledere, then each document and its chapter pages, one page at a time with a
pause of three seconds, and writes ``udir_guidance.jsonl`` (one record per page) and ``udir_guidance.manifest.json``.
Pages are kept in ``CACHE_DIR``, so a rerun asks only for the lists again.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``); 2 the
source could not be read, or a page has a form the reader does not know (nothing is written).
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
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from . import __version__, guidance

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "udir_guidance.jsonl"
MANIFEST_FILE = "udir_guidance.manifest.json"
PAUSE_SECONDS = 3.0
RETRY_AFTER = (15.0, 60.0)  # seconds before a page is asked for again when Udir did not answer, or answered 5xx
LARGEST_PAGE = 10_000_000  # bytes; the largest page of 22 Dec 2026 is under half a million
# The two lists held 31 documents on udir.no on 22 Dec 2026; far fewer means that a list was not read whole.
FEWEST_DOCUMENTS = 20


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not the page."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer to read, never an address to ask for: it could lead to any site."""

    def redirect_request(self, *args, **kwargs):  # type: ignore[override]
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def http_page(address: str, timeout: float = 60.0) -> tuple[int, str, str]:
    """Status, the address the page is at (for a redirect, the one it names, which is not asked for) and the markup."""
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-udir/{__version__}"})
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            body = response.read(LARGEST_PAGE + 1)
    except urllib.error.HTTPError as error:
        return error.code, urljoin(address, error.headers.get("Location") or address), ""
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise SourceError(f"{address} could not be fetched: {type(error).__name__}: {error}") from error
    if len(body) > LARGEST_PAGE:
        raise SourceError(f"{address} is larger than {LARGEST_PAGE} bytes")
    return 200, address, body.decode("utf-8", "replace")


class Fetcher:
    """One request at a time, with a pause and a cache; only the addresses ``guidance.allowed`` lets through."""

    def __init__(self, cache: Path, pause: float = PAUSE_SECONDS, http: Callable[[str], tuple[int, str, str]] = http_page, sleep=time.sleep):
        self.cache, self.pause, self.http, self.sleep = cache, pause, http, sleep
        self.requested: list[str] = []
        self.moved: dict[str, str] = {}
        self.from_cache = 0
        cache.mkdir(parents=True, exist_ok=True)

    def _ask(self, address: str) -> tuple[int, str, str]:
        """Ask, and ask again when the site did not answer or answered 5xx. A refusal (403) is never asked again."""
        for wait in (*RETRY_AFTER, None):
            self.requested.append(address)
            try:
                answer = self.http(address)
            except SourceError:
                if wait is None:
                    raise
            else:
                if answer[0] < 500 or wait is None:
                    return answer
            self.sleep(wait)
        raise AssertionError("the last round answers or raises")

    def get(self, address: str, keep: bool = True) -> str | None:
        """The page, or None when it is gone (404, 410) or has moved. A redirect is written down and not followed."""
        guidance.allowed(address)
        stored = self.cache / (hashlib.sha256(address.encode()).hexdigest() + ".html")
        if keep and stored.exists():
            self.from_cache += 1
            return stored.read_text("utf-8")
        if self.requested:
            self.sleep(self.pause)
        status, answered, markup = self._ask(address)
        if status in (404, 410):
            return None
        if status in (301, 302, 303, 307, 308):
            self.moved[address] = answered
            return None
        if status != 200:
            raise SourceError(f"{address} answered {status}")
        if keep:
            stored.write_text(markup, "utf-8")
        return markup


def run_guidance(out: Path, cache: Path, fetcher: Fetcher | None = None, retrieved_at: str | None = None,
                 known: Mapping[str, Mapping[str, Any]] | None = None) -> dict:
    """``known`` is what an earlier run read, page by page: ``record``, ``chapters`` and ``listed_change``, the time of the
    last change Udir's sitemap gave when the page was read. A page with the same time in the sitemap now is not asked for,
    and its record is given back as it is. When the sitemap has other pages under a document than it had (``listed_under``), every
    page of the document is asked for: a new chapter shows on the page above it, and that page's own time need not change. Without ``known`` every page is asked for, and the sitemap is not."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    documents: dict[str, str] = {}
    elsewhere: dict[str, str] = {}
    for address in guidance.LISTS:  # the lists are asked for anew each run
        markup = fetcher.get(address, keep=False)
        if not markup:
            raise SourceError(f"the list {address} could not be read")
        here, other = guidance.documents_in_list(markup, address)
        documents = {**here, **documents}
        elsewhere |= other
    records, gone, unchanged = [], [], []
    listed_change: dict[str, str] = {}
    if known is not None:  # read before the pages: a page changed after this has another time in the next run, and is read then
        listed_change = guidance.changes_in_sitemap(fetcher.get(guidance.SITEMAP, keep=False) or "")
    known = {address: page for address, page in (known or {}).items() if page["listed_change"] and page["listed_change"] == listed_change.get(address)}
    pages: dict[str, dict[str, Any]] = {}
    for document, listed_as in documents.items():
        listed_under = hashlib.sha256("\n".join(sorted(a for a in listed_change if a.startswith(document))).encode()).hexdigest()
        if any(page.get("listed_under") != listed_under for address, page in known.items() if address.startswith(document)):
            known = {address: page for address, page in known.items() if not address.startswith(document)}
        front = None if document in known else fetcher.get(document)
        if front is None and document not in known:
            gone += [document] if document not in fetcher.moved else []
            continue
        title = known[document]["record"]["page_title"] if front is None else guidance.read_page(front, document)["page_title"]
        addresses = [document]
        for address in addresses:  # grows while it is read: some chapters are linked only from the chapter above them
            if address in known:
                chapters = known[address]["chapters"]
                addresses += [a for a in chapters if a.lower() not in {b.lower() for b in addresses}]
                records.append({**known[address]["record"], "document_url": document, "document_title": title, "listed_as": listed_as})
                pages[address] = {"listed_change": listed_change[address], "listed_under": listed_under, "chapters": chapters}
                unchanged.append(address)
                continue
            markup = front if address == document else fetcher.get(address)
            if markup is None:
                gone += [address] if address not in fetcher.moved else []
                continue
            chapters = guidance.chapters_of(markup, document)
            addresses += [a for a in chapters if a.lower() not in {b.lower() for b in addresses}]
            pages[address] = {"listed_change": listed_change.get(address), "listed_under": listed_under, "chapters": chapters}
            page = guidance.read_page(markup, address)
            records.append({
                "id": "udir:" + address.removeprefix(guidance.SITE).strip("/"), "document_url": document, "document_title": title, "listed_as": listed_as,
                "page_url": address, **page,
                "provenance": {"page_url": address, "retrieved_at": retrieved_at, "page_sha256": hashlib.sha256(markup.encode()).hexdigest()},
            })
    failures = []
    if len(documents) < FEWEST_DOCUMENTS:
        failures.append("too_few_documents_in_the_lists")
    if [k for k, n in Counter(r["id"] for r in records).items() if n > 1]:
        failures.append("duplicate_ids")
    if len({r["document_url"] for r in records}) * 2 < len(documents):
        failures.append("more_than_half_of_the_documents_are_gone")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    fronts = [r for r in records if r["page_url"] == r["document_url"]]
    manifest = {
        "connector": "udir", "connector_version": __version__, "retrieved_at": retrieved_at, "licence": guidance.LICENCE, "attribution": guidance.ATTRIBUTION,
        "documents_listed": len(documents), "listed_on_other_sites": elsewhere, "documents_read": len(fronts), "pages": len(records), "pages_gone": gone,
        "pages_moved": fetcher.moved, "pages_unchanged": unchanged, "page_facts": pages, "requests": len(fetcher.requested), "from_cache": fetcher.from_cache,
        "documents_by_kind": dict(sorted(Counter(r["kind"] for r in fronts).items())),
        "pages_without_text": sorted(r["page_url"] for r in records if not any(p["text"] != p["heading"] for p in r["passages"])),
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="udir", description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    com = commands.add_parser("guidance", help="Udir's rundskriv and veiledere, from Udir's own two lists")
    com.add_argument("--out", type=Path, required=True)
    com.add_argument("--cache", type=Path, required=True)
    com.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run_guidance(args.out, args.cache, retrieved_at=args.retrieved_at)
    except (SourceError, guidance.NotAllowed, guidance.NotRead) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
