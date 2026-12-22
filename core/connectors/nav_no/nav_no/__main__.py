"""Command line entry.

    python -m nav_no guides --out data/derived/nav_no --cache CACHE_DIR

Reads Nav's list of veiledere to sosialtjenesteloven and each PDF on it, one at a time with a pause of three seconds, and
writes ``nav_guides.jsonl`` (one record per veileder and section it cites) and ``nav_guides.manifest.json`` (each
veileder, and every citation that could not be tied to a section, with the reason). A PDF is kept in ``CACHE_DIR``: its
address holds a checksum of the file, so a revised one is fetched anew.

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

from . import __version__, guides, pdftext

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "nav_guides.jsonl"
MANIFEST_FILE = "nav_guides.manifest.json"
PAUSE_SECONDS = 3.0
# Nav listed three veiledere on 22 Dec 2026; fewer means the page was not read whole, or that Nav took one down: a person looks.
FEWEST_GUIDES = 3


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not the page."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # urllib then raises the 3xx answer as an HTTPError


def http_get(address: str, timeout: float = 60.0) -> tuple[int, bytes]:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-nav/{__version__}"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
            return response.status, response.read()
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
    records, documents = [], []
    for guide in listed:
        body = fetcher.get(guide["address"])
        pdf = pdftext.read_pdf(body)
        name, stated = guides.slug(guide["title"]), guides.dates(pdf["artifacts"][0])
        cited = guides.citations(pdf["pages"], pdf["links"])
        document = {"rundskriv": name, "rundskriv_title": guide["title"], "document_kind": "Veileder", "issuer": guides.ISSUER, **stated, "page_url": guide["address"]}
        checksum = hashlib.sha256(body).hexdigest()
        documents.append({**document, "pages": len(pdf["pages"]), "sha256": checksum, "sections": len(cited["sections"]),
                          "citations_linked": cited["citations_linked"], "citations_not_linked": cited["not_linked"]})
        for section in cited["sections"]:
            records.append({"id": f"nav:{name}:{section['document_id']}:{section['section_number']}", **document,
                            **{k: v for k, v in section.items() if k != "page"}, "section_url": f"{guide['address']}#page={section['page']}", "comment": None,
                            "provenance": {"page_url": guide["address"], "retrieved_at": retrieved_at, "page_sha256": checksum}})
    failures = []
    if len(listed) < FEWEST_GUIDES:
        failures.append("too_few_veiledere_on_the_list")
    if [k for k, n in Counter(r["id"] for r in records).items() if n > 1]:
        failures.append("duplicate_ids")
    if empty := [d["rundskriv"] for d in documents if not d["sections"]]:
        failures.append("a_veileder_with_no_section: " + ", ".join(empty))
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "nav_no", "connector_version": __version__, "retrieved_at": retrieved_at, "licence": guides.LICENCE, "licence_verified": False,
        "attribution": guides.ATTRIBUTION, "list_page": guides.LIST_PAGE, "requests": len(fetcher.requested), "from_cache": fetcher.from_cache,
        "documents": documents, "records": len(records), "by_link_basis": dict(Counter(r["link_basis"] for r in records)),
        "citations_linked": sum(d["citations_linked"] for d in documents), "citations_not_linked": sum(len(d["citations_not_linked"]) for d in documents),
        "not_linked_by_reason": dict(Counter(c["reason"] for d in documents for c in d["citations_not_linked"])),
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nav_no", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    com = commands.add_parser("guides", help="Nav's veiledere to sosialtjenesteloven and the sections they cite")
    com.add_argument("--out", type=Path, required=True)
    com.add_argument("--cache", type=Path, required=True)
    com.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run_guides(args.out, args.cache, retrieved_at=args.retrieved_at)
    except (SourceError, guides.NotAllowed, guides.LayoutChanged, pdftext.NotReadable) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "documents"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
