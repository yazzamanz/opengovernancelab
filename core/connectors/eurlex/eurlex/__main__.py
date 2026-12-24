"""Command line entry.

    python -m eurlex acts --wanted FILE --out data/derived/eurlex --cache CACHE_DIR [--before eu_acts.jsonl] [--most 6000]
    python -m eurlex decisions --out data/derived/eurlex --cache CACHE_DIR [--before eea_decisions.jsonl] [--most 8000]

``acts`` writes ``eu_acts.jsonl`` and ``eu_acts.manifest.json``: one record for each act that Norwegian law names, with what the
Publications Office's data say of it, and for the acts whose text is wanted the recitals and articles of the English text as first
adopted. ``acts.py`` says what is kept of a page. ``decisions`` writes the decisions of the EEA Joint Committee; see ``eea.py``.

``--wanted`` is one of two things: lines with a CELEX number each, followed by the word ``text`` when the text is wanted too; or rows
of the build's table ``eu_act_mention`` (JSON, one list or one object on a line). ``wanted_from_mentions`` then says which texts are wanted.

Only two addresses are asked, both the Publications Office's: its SPARQL endpoint, and ``/resource/celex/NUMBER`` for one document's
English page. One at a time, with half a second between. **A text that was read before is not asked for again** when ``--before`` holds
its record and the reader has not changed (``parser_version``); the data on every act are asked for on every run. An act that has no
English page there (404) is kept with its data only.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``); 2 the source could
not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, NamedTuple

from . import __version__, acts, sparql

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
RECORDS_FILE = "eu_acts.jsonl"
MANIFEST_FILE = "eu_acts.manifest.json"
HOST = "publications.europa.eu"
RESOURCE = f"https://{HOST}/resource/celex/"
PAGE_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:"
ATTRIBUTION = "© European Union. Kilde: Den europeiske unions publikasjonskontor (EUR-Lex)"
LICENCE = "reuse allowed under Commission Decision 2011/833/EU, unless otherwise stated"
PAUSE_SECONDS = 0.5
WAITS = (10.0, 30.0, 90.0)  # seconds before the same address is asked again after 429, 5xx or a lost connection
MOST_BYTES = 80_000_000
MOST_PAGES = 6000
NO_PAGE = (300, 404, 406)  # no page in English, or none as HTML
MOST_WITHOUT_TEXT = 0.05  # share of the pages fetched that the reader finds no text in; more, and the layout has changed
MOST_WITHOUT_DATA = 0.05  # share of the numbers, written as an act's number is, that the source's data do not know


class SourceError(RuntimeError):
    """The source could not be read, or answered with something that is not what was asked for."""


class Page(NamedTuple):
    status: int
    body: bytes
    fetched_at: str | None  # when the page was fetched, also when it now comes from the cache


class _SameHost(urllib.request.HTTPRedirectHandler):
    """The address of a number leads to the address of a file, on the same host. Nowhere else is followed."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        if urllib.parse.urlsplit(newurl).hostname != HOST:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_send(address: str, data: bytes | None, headers: Mapping[str, str], timeout: float = 90.0) -> tuple[int, bytes]:
    request = urllib.request.Request(address, data=data, headers={"User-Agent": f"opengovernancelab-eurlex/{__version__}", **headers})
    try:
        with urllib.request.build_opener(_SameHost).open(request, timeout=timeout) as response:
            body = response.read(MOST_BYTES + 1)
            if len(body) > MOST_BYTES:
                raise SourceError(f"{address} answered with more than {MOST_BYTES} bytes")
            return response.status, body
    except urllib.error.HTTPError as error:
        return error.code, b""
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError):
        return 0, b""  # lost on the way; asked again as after a 503


class Fetcher:
    """One request at a time, with a pause; only the SPARQL endpoint and the page of one numbered document."""

    def __init__(self, cache: Path, pause: float = PAUSE_SECONDS, http: Callable[[str, bytes | None, Mapping[str, str]], tuple[int, bytes]] = http_send,
                 sleep: Callable[[float], None] = time.sleep):
        self.cache, self.pause, self.http, self.sleep = cache, pause, http, sleep
        self.requested: list[str] = []
        self.from_cache = 0
        cache.mkdir(parents=True, exist_ok=True)

    def _send(self, address: str, data: bytes | None, headers: Mapping[str, str]) -> tuple[int, bytes]:
        status = 0
        for wait in (None, *WAITS):
            if wait is not None:
                self.sleep(wait)
            elif self.requested:
                self.sleep(self.pause)
            self.requested.append(address)
            status, body = self.http(address, data, headers)
            if status and status != 429 and status < 500:
                return status, body
        raise SourceError(f"{address} gave no answer in {len(WAITS) + 1} attempts (last: {status or 'connection lost'})")

    def ask(self, query: str) -> list[dict[str, str]]:
        """The rows of one SPARQL question, each a dict of plain strings. Never from the cache."""
        body = urllib.parse.urlencode({"query": query, "format": "application/sparql-results+json"}).encode()
        status, answer = self._send(sparql.ENDPOINT, body, {"Accept": "application/sparql-results+json"})
        if status != 200:
            raise SourceError(f"{sparql.ENDPOINT} answered {status}")
        try:
            return [{key: cell["value"] for key, cell in row.items()} for row in json.loads(answer)["results"]["bindings"]]
        except (ValueError, KeyError, TypeError) as error:
            raise SourceError(f"{sparql.ENDPOINT} answered with something that is not a table") from error

    def stored(self, celex: str) -> Path:
        return self.cache / (celex.replace("/", "_") + ".html.gz")

    def page(self, celex: str) -> Page:
        """The English page of one document. ``status`` is 200, or one of ``NO_PAGE`` with an empty body."""
        if not sparql.is_celex(celex):
            raise SourceError(f"{celex!r} is not a number this connector may ask for")
        stored = self.stored(celex)
        if stored.exists():
            self.from_cache += 1
            fetched = datetime.fromtimestamp(stored.stat().st_mtime, timezone.utc).strftime(STAMP_FORMAT)
            return Page(200, gzip.decompress(stored.read_bytes()), fetched)
        address = RESOURCE + urllib.parse.quote(celex)
        status, body = self._send(address, None, {"Accept": "application/xhtml+xml, text/html;q=0.8", "Accept-Language": "eng"})
        if status in NO_PAGE:
            return Page(status, b"", None)
        if status != 200:
            raise SourceError(f"{address} answered {status}")  # the site says no, and it is not asked again
        part = stored.with_suffix(".part")
        part.write_bytes(gzip.compress(body, 5))
        os.replace(part, stored)
        return Page(200, body, datetime.now(timezone.utc).strftime(STAMP_FORMAT))


def wanted_from_mentions(rows: Iterable[Mapping[str, Any]]) -> dict[str, bool]:
    """Every act a row names, and whether its text is wanted: when a document carries the act out, or a law (not only a regulation) names it."""
    out: dict[str, bool] = {}
    for row in rows:
        celex = sparql.celex_of(row["act"])
        text = row.get("relation") == "carries_out" or str(row.get("document_id", "")).startswith("law:")
        out[celex] = out.get(celex, False) or (text and bool(re.fullmatch(r"3\d{4}[A-Z]\d{4}(?:\(\d+\))?", celex)))
    return out


def read_wanted(text: str) -> dict[str, bool]:
    if text.lstrip()[:1] == "[":
        return wanted_from_mentions(json.loads(text))
    if text.lstrip()[:1] == "{":
        return wanted_from_mentions(json.loads(line) for line in text.splitlines() if line.strip())
    out: dict[str, bool] = {}
    for line in text.splitlines():
        if words := line.split("#")[0].split():
            celex = sparql.celex_of(words[0])
            out[celex] = out.get(celex, False) or "text" in words[1:]
    return out


NO_TEXT: dict[str, Any] = {"text_read": False, "layout": None, "recitals": [], "articles": [], "annexes": [], "parts_not_read": 0}
TEXT_FIELDS = (*NO_TEXT, "parser_version")


def run_acts(out: Path, cache: Path, wanted: Mapping[str, bool] | Iterable[str], fetcher: Fetcher | None = None, retrieved_at: str | None = None,
             before: Iterable[Mapping[str, Any]] = (), most: int = MOST_PAGES) -> dict[str, Any]:
    """``wanted``: each CELEX number, with whether its text is wanted; a plain list wants the text of all."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    asked_for = dict(wanted) if isinstance(wanted, Mapping) else dict.fromkeys(wanted, True)
    not_numbers = sorted(c for c in asked_for if not sparql.is_celex(c))  # "32007*0069": the document's link does not say which kind of act
    numbers = sorted(set(asked_for) - set(not_numbers))
    about: dict[str, dict[str, Any]] = {}
    versions: dict[str, str] = {}
    for batch in sparql.batches(numbers):
        about.update(sparql.metadata(fetcher.ask(sparql.about_query(batch))))
        versions.update(sparql.newest(fetcher.ask(sparql.consolidated_query(batch)), retrieved_at[:10]))
    had = {r["celex"]: r for r in before if r.get("text_read") and r.get("parser_version") == acts.PARSER_VERSION}
    records, no_page, no_text, left, unknown, fetched, kept = [], [], [], [], [], 0, 0
    for celex in numbers:
        if celex not in about:
            unknown.append(celex)
            continue
        text: dict[str, Any] = dict(NO_TEXT, parser_version=None)
        provenance: dict[str, Any] = {"page_url": RESOURCE + urllib.parse.quote(celex), "retrieved_at": retrieved_at, "page_sha256": None, "text_retrieved_at": None}
        if asked_for[celex] and (old := had.get(celex)):
            text = {key: old[key] for key in TEXT_FIELDS}
            provenance |= {key: old["provenance"][key] for key in ("page_sha256", "text_retrieved_at")}
            kept += 1
        elif asked_for[celex] and not fetcher.stored(celex).exists() and fetched >= most:
            left.append(celex)
        elif asked_for[celex]:
            fetched += not fetcher.stored(celex).exists()
            page = fetcher.page(celex)
            if page.status != 200:
                no_page.append({"celex": celex, "reason": f"answered {page.status}"})
            else:
                text = {**acts.read_act(page.body.decode("utf-8", "replace")), "parser_version": acts.PARSER_VERSION}
                provenance |= {"page_sha256": hashlib.sha256(page.body).hexdigest(), "text_retrieved_at": page.fetched_at}
                if not text["text_read"]:
                    no_text.append(celex)
        records.append({"id": f"celex:{celex}", "celex": celex, "document_url": PAGE_URL + celex, "kind": sparql.kind_of(celex), **about[celex],
                        "consolidated": versions.get(celex), **text, "passages": [], "provenance": provenance})
    read = [r for r in records if r["text_read"]]
    failures = []
    if numbers and len(unknown) > max(5, MOST_WITHOUT_DATA * len(numbers)):
        failures.append(f"too_many_numbers_the_source_does_not_know: {len(unknown)}")
    if len(no_text) > max(5, MOST_WITHOUT_TEXT * (len(read) + len(no_text))):
        failures.append(f"too_many_pages_without_text: {len(no_text)}")
    if signed := [r["celex"] for r in read if any(acts.ENDS.match(line) for a in r["articles"][-1:] for line in a["text"].split("\n"))]:
        failures.append(f"text_goes_on_after_the_signatures: {len(signed)}")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "eurlex", "connector_version": __version__, "parser_version": acts.PARSER_VERSION, "retrieved_at": retrieved_at, "attribution": ATTRIBUTION,
        "licence": LICENCE, "licence_verified": True, "requests": len(fetcher.requested), "from_cache": fetcher.from_cache,
        "wanted": len(asked_for), "texts_wanted": sum(map(bool, asked_for.values())), "records": len(records), "texts_read": len(read), "texts_kept_from_before": kept,
        "left_for_the_next_run": len(left), "no_english_page": no_page, "pages_without_text": no_text, "not_known_to_the_source": unknown, "not_a_number": not_numbers,
        "without_an_english_title": sum(not r["document_title"] for r in records), "recitals": sum(len(r["recitals"]) for r in read), "articles": sum(len(r["articles"]) for r in read),
        "acts_with_parts_not_read": sum(bool(r["parts_not_read"]) for r in read), "parts_not_read": sum(r["parts_not_read"] for r in read),
        "by_kind": dict(sorted(Counter(r["kind"] for r in records).items())), "by_layout": dict(sorted(Counter(str(r["layout"]) for r in read).items())),
        "not_stored": "footnotes, the text of the annexes, and the names of those who signed",
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eurlex", description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    com = commands.add_parser("acts", help="the EU acts Norwegian law names: data on each, and the English text of those carried out")
    com.add_argument("--wanted", type=Path, required=True, help="CELEX numbers, or rows of the table eu_act_mention")
    dec = commands.add_parser("decisions", help="the decisions of the EEA Joint Committee")
    for c, file, most in ((com, "eu_acts.jsonl", MOST_PAGES), (dec, "eea_decisions.jsonl", 8000)):
        c.add_argument("--out", type=Path, required=True)
        c.add_argument("--cache", type=Path, required=True)
        c.add_argument("--before", type=Path, help=f"{file} from an earlier run")
        c.add_argument("--most", type=int, default=most, help="the most pages asked for in one run")
    args = parser.parse_args(argv)
    try:
        before = [json.loads(line) for line in args.before.read_text("utf-8").splitlines()] if args.before else []
        if args.command == "acts":
            manifest = run_acts(args.out, args.cache, read_wanted(args.wanted.read_text("utf-8")), before=before, most=args.most)
        else:
            from . import eea  # noqa: PLC0415  the other half of the connector; `acts` works without it

            manifest = eea.run_decisions(args.out, args.cache, before=before, most=args.most)
    except (SourceError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
