#!/usr/bin/env python3
"""Fetch the sources' own words for the facts in the AI summaries that say where the words stand (issue #669).

    python scripts/fact_words.py --drafts core/publish/drafts/model_drafts.jsonl --out FILE

A fact with ``find`` in the drafts names a page or a file and a few fragments to search for (``ogl_publish.factwords``). This program opens
each address once, finds the whole sentence or the whole line of a table round each fragment, and writes them to FILE for the build
(``--fact-words``). It does the same for the rows in ``core/publish/sources`` that a ministry's issues and its work that could be eased rest on (issues #1103, #1121). So no words are typed into a draft, and what the portal shows is what the source said when it was read.

**How a site is asked.** Through ``scripts/kommune_briefs/asking.py``: robots.txt first, lovdata.no and regjeringen.no never, and a site that
refuses programs is left alone. One address at a time is asked for per site, with a pause
as long as its robots.txt asks for. When the site resets the connection, the address or robots.txt is asked for once more after a pause; no other failure is.

**A source that does not answer stops nothing.** With ``OGL_KEPT_DIR`` (the build's cache) what was read is kept. It is used for
``KEPT_DAYS`` days without asking again, and for ``MOST_DAYS`` when the source does not answer, always with the day it was read. After that the fact stands
without proof, and the page says so. A source that was read and does not have the words is told apart: its line has ``why``
``not_found`` and the fragments in ``missing``. The cache also keeps every place that has ever given its words (``fitted``), so the line says
whether the place is ``new``: true when it has never fitted, as a typo or a row that was just written, and false when the source has changed since.
For a row of ``core/publish/sources`` only a new one stops the build; the other stays «not found» and is listed in the build's notes (issue #1287).
Without a kept earlier run nobody can tell, and the line has no ``new``.

Exit codes: 0 every place gave its words; 1 at least one did not (the file is written, and the log names them).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "kommune_briefs"))

import asking  # noqa: E402
import framsikt  # noqa: E402

from ogl_publish import factwords, ministryissue, ministrywork  # noqa: E402
from ogl_publish.kommunebrief import document_of  # noqa: E402

DRAFTS = HERE.parent / "core" / "publish" / "drafts" / "model_drafts.jsonl"
SOURCES = HERE.parent / "core" / "publish" / "sources"
KEPT_DAYS, MOST_DAYS, PAUSE = 6, 30, 2.0
FRAMSIKT = re.compile(r"https://[a-z]+\.framsikt\.net/[^#]+#/(?:generic|budsa)/([a-z0-9/-]+)")
KEPT = "fact_words.json"


def places(drafts: Iterable[Mapping[str, Any]]) -> dict[str, tuple[str, Mapping[str, Any]]]:
    """Every place outside the build that a fact of the drafts looks in: its key, its address and what to look for."""
    out = {}
    for draft in drafts:
        facts = draft.get("facts")
        for fact in facts.values() if isinstance(facts, Mapping) else ():
            if not isinstance(fact, Mapping) or not fact.get("find") or factwords.faults(fact):
                continue   # the gate says what is wrong with it
            url = fact.get("url") or draft["sources"][fact["source"]]["url"]
            for place in filter(factwords.outside, fact["find"]):
                out[factwords.key(url, place)] = (place.get("url", url), place)
    return out


def issue_places(drafts: Iterable[Mapping[str, Any]], sources: Path = SOURCES) -> dict[str, tuple[str, Mapping[str, Any]]]:
    """The same for what a ministry's issues and its work that could be eased rest on (issues #1103, #1121): Stortinget's requests, the ministries' proposals and the figures and quotes in ``core/publish/sources``."""
    if not any(d.get("kind") in (ministryissue.KIND, ministrywork.KIND) for d in drafts):
        return {}
    rows = [json.loads(line) for name in ("storting_requests", "ministry_priorities", "issue_facts") for line in (sources / f"{name}.jsonl").read_text("utf-8").splitlines() if line.strip()]
    return {factwords.key(url, place): (place.get("url", url), place) for row in rows if row.get("find") and not factwords.faults(row) for url in [factwords.asked_at(row)] for place in filter(factwords.outside, row["find"])}


def _pdf(body: bytes) -> tuple[list[str], list[str]]:
    """The text in blocks of one size each, so that a heading is not read as the start of the sentence under it, and the lines as they are set."""
    from kudos import pdf, remarks   # only when a file is read: it needs a package for it

    blocks, lines, before = [], pdf.lines(body), None
    for line in lines:
        kind = round(line.size, 1)
        blocks[-1:] = [remarks.add(blocks[-1], line.text)] if kind == before else [*blocks[-1:], line.text]
        before = kind
    return blocks, [line.text for line in lines]


def _row(m: re.Match[str]) -> str:
    """A row of a table as one line, with a bar between the cells. A row with a heading in it is no row: an old page uses a table to set the whole page."""
    if re.search(r"(?i)<h\d\b", m[0]):
        return m[0]
    cells = [" ".join(framsikt.plain(c).split()) for c in re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", m[0])]
    return f"<p>{html.escape(' | '.join(cells))}</p>"


def _blocks(page: str) -> str:
    """The page with a line break where a block begins, and nowhere else: a line break in the HTML itself is only a space (Stortinget's stand in the middle of a sentence)."""
    return re.sub(r"(?i)<(?=(?:p|li|ul|ol|h\d|div|section|table|dt|dd)\b)", "\n<", re.sub(r"\s*[\r\n]\s*", " ", page))


def text_of(url: str, get: Callable[[str], bytes] = asking.get) -> tuple[list[str], list[str]]:
    """The source as (the lines its sentences are looked for in, the lines its rows are looked for in)."""
    if chapter := FRAMSIKT.match(url):
        lines = framsikt.chapter(document_of(url), chapter[1]).splitlines()
        if not any(lines):
            raise OSError("the plan has no such chapter, or did not answer")
        return lines, lines
    body = get(url)
    if body[:5] == b"%PDF-":
        return _pdf(body)
    text = body.decode("utf-8-sig", "replace")
    if "<stortingsvedtak_liste" in text[:2000]:   # Stortinget's own list of what it decided in a session: a line for each decision
        lines = [" ".join(framsikt.plain(html.unescape(said)).split()) for said in re.findall(r"(?s)<stortingsvedtak_tekst>(.*?)</stortingsvedtak_tekst>", text)]
        return lines, lines
    if "<Cube><Cube time=" in "".join(text[:2000].split("\n")):   # the European Central Bank's file of rates: a line for each day and currency, as in a table
        lines = [f"{day} | {currency} | {rate}" for day, rates in re.findall(r'(?s)<Cube time="([\d-]+)">(.*?)</Cube>', text) for currency, rate in re.findall(r'currency="(\w+)" rate="([\d.]+)"', rates)]
        return lines, lines
    if "<html" in text[:2000].lower():
        text = framsikt.plain(re.sub(r"(?is)<tr\b.*?</tr>", _row, _blocks(text)))
    lines = text.replace("\t", " | ").splitlines()
    return lines, lines


def _kept(folder: str | None, today: date) -> dict[str, dict[str, Any]]:
    """What earlier runs found and is not too old, by key. A file of another shape is no answer."""
    try:
        held = json.loads((Path(folder) / KEPT).read_text("utf-8")) if folder else {}
        fresh = held["rows"] if held.get("reader") == reader() else []
        return {r["key"]: r for r in fresh if r["words"] and 0 <= (today - date.fromisoformat(r["read_on"])).days <= MOST_DAYS}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _fitted(folder: str | None) -> set[str] | None:
    """The places that have ever given their words, whatever code read them and however long ago (issue #1287). None when no earlier run was kept:
    then a fragment that fits nothing cannot be told from one that did before."""
    try:
        held = json.loads((Path(folder) / KEPT).read_text("utf-8")) if folder else None
        return None if held is None else {*held.get("fitted", []), *(r["key"] for r in held.get("rows", []) if r.get("words"))}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def reader() -> str:
    """The code that reads, as one hash: words found by other code are looked for again."""
    return hashlib.sha256(b"".join(Path(f).read_bytes() for f in (__file__, factwords.__file__, framsikt.__file__))).hexdigest()


def run(wanted: Mapping[str, tuple[str, Mapping[str, Any]]], today: date, folder: str | None = None, get: Callable[[str], bytes] = asking.get, pause: float = PAUSE) -> list[dict[str, Any]]:
    held, fitted = _kept(folder, today), _fitted(folder)
    young = {k for k, r in held.items() if today - date.fromisoformat(r["read_on"]) < timedelta(days=KEPT_DAYS)}
    sites: dict[str, dict[str, list[str]]] = {}
    for k in (k for k in wanted if k not in young):
        url = wanted[k][0]
        sites.setdefault(urllib.parse.urlsplit(url).netloc, {}).setdefault(url, []).append(k)
    found: dict[str, dict[str, Any]] = {k: held[k] for k in wanted if k in young}

    def ask(addresses: Mapping[str, list[str]]) -> None:
        def wait(url: str) -> None:
            time.sleep(max(pause, asking.delay(url)) if get is asking.get else pause)

        for n, (url, keys) in enumerate(addresses.items()):
            if n:
                wait(url)
            try:
                text, why = asking.once_more(lambda: text_of(url, get), lambda: wait(url), url), factwords.NOT_FOUND
            except (OSError, ValueError) as error:   # refused, no answer, or no file this program can read
                text, why = None, factwords.NOT_READ
                print(f"[words] {url} was not read: {error}")
            for k in keys:
                words = factwords.words_at(wanted[k][1], *text) if text else None
                if text and not words:
                    print(f"[words] {url} does not have all of {wanted[k][1].get('words', [])} {wanted[k][1].get('rows', [])}")
                found[k] = {"key": k, "url": url, "words": words, "read_on": today.isoformat() if words else None, "why": None if words else why,
                            **({"missing": factwords.missing_at(wanted[k][1], *text), **({} if fitted is None else {"new": k not in fitted})} if text and not words else {})} if words or text or k not in held else held[k]

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(ask, sites.values()))
    rows = [found[k] for k in sorted(wanted)]
    if folder:
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
            (Path(folder) / KEPT).write_text(json.dumps({"reader": reader(), "rows": [r for r in rows if r["words"]], "fitted": sorted((fitted or set()) | {r["key"] for r in rows if r["words"]})}, ensure_ascii=False), "utf-8")
        except OSError as error:   # what was read is there; only the next build goes without
            print(f"[words] what was read was not kept: {error}")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--drafts", type=Path, default=DRAFTS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    drafts = [json.loads(line) for line in args.drafts.read_text("utf-8").splitlines() if line.strip()]
    wanted = {**places(drafts), **issue_places(drafts)}
    rows = run(wanted, date.today(), os.environ.get("OGL_KEPT_DIR"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
    missing = sum(not r["words"] for r in rows)
    print(f"[words] {len(rows)} places, {len(rows) - missing} with the source's words, {missing} without")
    return int(missing > 0)


if __name__ == "__main__":
    sys.exit(main())
