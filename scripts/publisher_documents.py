#!/usr/bin/env python3
"""The stored copy of the publishers' documents that name sections: written once a week, read by every build (issue #152).

    python scripts/publisher_documents.py fetch --before FOLDER --out FOLDER --work FOLDER
    python scripts/publisher_documents.py read --out FOLDER [--address URL]

**fetch** is run by the workflow ``publisher-documents``. It runs the connectors for Udir, Nav and Bufdir, one after the
other and each at its own pace, and writes one file, ``publisher-documents.tar.gz``, for the release of the same name.
**read** is run by ``scripts/netlify_build.sh``. It fetches that file, checks it and unpacks it. It asks no publisher for
anything.

**The last good copy is kept.** Each source stands alone. When its site refuses, when a check of its connector fails, or
when it has far fewer records, documents or places with a section sign than the copy from before, the records from before
are kept, with the day they were fetched, and the run ends with exit code 1 so that it is seen. ``--accept NAME`` lets a
shorter list through, for the run after a person has looked.

**robots.txt is asked first**, each time, with the name the connector asks with. A page it disallows is not asked for. A site
that has none (404) has no rule; one that will not say (any other answer) is not read.

**Only passages that can be quoted under a section are in the copy, never a whole page** (issue #456). The release is public.
Each passage is cut to its citations (``excerpt``): the name of the law and the section numbers. Beside them, ``quotes`` has the
whole sentences that cite, as ``quoting.quotable`` lets them in: a public body's own words, never a third party's, and of a
letter only sentences on the law in general, so that what it says of a person's case stays out (AGENTS.md rule 3). The one sentence in which a document says whether it is binding is kept as it is; the build publishes it.
Two sources are kept whole, since what the build shows of them is their own words: the title and summary the court itself gives a decision (issue #153), and
the paragraphs of a committee's recommendation that name a section (issue #151). Their connectors have already left out what is not to be shown.
For these two a document that is in the copy from before is not asked for again, and one run asks for a bounded number, so the first copy is whole after a few runs.
The same holds for two sources from the EU's Publications Office (issue #577): the EU acts that Norwegian law links, with their text in English, and the decisions of the
EEA Joint Committee. Which acts are linked is read from Lovdata's two open packs, fetched from api.lovdata.no as the build does. Of every act linked the copy has the EU's data;
the text is read for those a law links or a document says it carries out.
The rows are the same as from the
connectors' own files; docs/lab/2026-12-22-stored-publisher-documents.md has the count.

**Only what changed is asked for, where the publisher says what did** (issue #432). Udir's site has no ETag and no
Last-Modified, but its sitemap has the time each page was last changed. A page with the same time as when it was read is not
asked for again, and its record is taken from the copy before. Every page is read anew when the reader's code or the rules for what is quoted have changed, and
at least every fourth week (``FULL_READ_DAYS``), in case a page changed without its time. The pages of Nav
and Bufdir are read each time. The index says of every page when it was last fetched and when what it says was last seen to change.

Exit codes of fetch: 0 every source was read anew; 1 a source was kept from before, or is missing. The file is written in
both cases. Exit codes of read: 0 unpacked; 1 the copy is not there, could not be fetched or is not whole.
With ``OGL_PUBLISHERS_OPTIONAL=1`` a copy that is not there gives 0 and an empty folder, for a site that has none yet.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import importlib
import importlib.metadata
import io
import json
import os
import re
import sys
import tarfile
import time
import urllib.error
import urllib.request
import urllib.robotparser
import zlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from ogl_publish import citedin, modeltext, quoting
from ogl_publish.steps import euacts, eutexts, legalsources, rundskrivcomments

COPY = "publisher-documents.tar.gz"
INDEX = "index.json"
ADDRESS = f"https://github.com/yazzamanz/opengovernancelab/releases/download/publisher-documents/{COPY}"
FORMAT = 1
LEAST_KEPT = 0.8  # of the copy from before: fewer than this and the list is taken to be short, not the publisher's work gone
FULL_READ_DAYS = 27  # the fourth weekly run after a full one is a full one
OLD_DAYS = 21  # three weekly runs have then not read the source
MOST_BYTES = 300_000_000  # unpacked; the EU's texts are most of it (issue #577)
MOST_PACK_BYTES = 200_000_000
# Pages one run asks the Publications Office for. At about a second each the two take under 40 of the workflow's 90 minutes.
MOST_ACTS, MOST_EEA_DECISIONS = 1100, 1100
MOST_ROBOTS = 1_000_000  # bytes; those of 22 Dec 2026 are under a thousand

# --- the words of a citation ----------------------------------------------------------------------------------------

LONGEST_NAME = 16  # words; the citation reader looks no further for a law's name (ogl_publish.modeltext)
_SIGNS = re.compile(r"§§?")
_NAME_WORD = re.compile(r"lov|forskrift|føresegn|reglement|regler|reglane|konvensjon|traktat|instruks|vedtekt", re.IGNORECASE)
# Where a title starts: "lov om barnehager", "forskrift 21. desember 2011 nr. 1471 om ...", "forskrift til ...".
_TITLE = re.compile(r"\W*(?:lov|\w*forskrift)(?:en|a)?\s+(?:(?:om|til|for|av|nr)\b|\d)", re.IGNORECASE)
_SENTENCE = re.compile(r"[.!?:;]\s+(?=[A-ZÆØÅ«])")
# The numbers after a sign, with the parts of a section between them: "§§ 4-6 første og annet ledd, 4-25 og 4-29".
_NUMBERS = re.compile(rf"(?:[\s,]*(?:§§?\s*)?(?:{modeltext._PART}|{citedin._JOINED.pattern.removesuffix('*')}|\d+(?:-\d+)*(?:[a-zæøå]|\s(?![iå]\s)[a-zæøå])?(?!\w)|[–—-](?=\s|\d)))*",
                      re.IGNORECASE)
_GLUED = re.compile(r"[^\s().,;:]*")  # what is written on to the number: "§ 10 a-e", "§ 7om"
_LAW_AFTER = re.compile(r"\s*(?:i|av)\s+", re.IGNORECASE)
# Words that go on with the sentence and not with a title: "§ 5 i forskrift om fosterhjem at alle ...".
_NOT_TITLE = re.compile(r"\W*(?:at|skal|kan|må|bør|vil|er|var|har|hadde|blir|ble|som|når|dersom|hvis|fordi|slik|ikke|gjelder|sier|står|fremgår|framgår|følger|fremkommer"
                        r"|stiller|gir|viser|regulerer|bestemmer|jfr?|jf\.)\b", re.IGNORECASE)
_ENDS_JOINED = re.compile(r"(?:,|[–—-]|(?<!\w)(?:og|eller|samt|til|jfr?\.?))\s*$", re.IGNORECASE)
_BRACKET = re.compile(r"\([^()§]*\s[^()§]*\)(?!\s*,?\s*§)")  # "(stønad til bedring av funksjonsevnen)", but not a name before a sign
_PART_OF_SECTION = re.compile(modeltext._PART, re.IGNORECASE)
CUT = " … "


def _words(text: str, start: int, end: int) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.compile(r"\S+").finditer(text, start, end)]


def _joined(text: str, words: list[tuple[int, int]], n: int) -> bool:
    """Whether word n goes on from the one before it as one name: "helse- og omsorgstjenesteloven", also written "helse og ..."."""
    word, before = text[slice(*words[n])], text[slice(*words[n - 1])]
    return before.rstrip(",").endswith("-") or before == "og" or word == "og"


def _span(text: str, sign: re.Match[str]) -> tuple[int, int]:
    """Where the words of the citation at one section sign start and end.

    The reader takes a law's name only where it stands right before the sign, or right after the number and "i" or "av".
    So the words before the sign are the last one, with what belongs to the same name, or a title that runs up to the sign.
    """
    sentence = max((m.end() for m in _SENTENCE.finditer(text, 0, sign.start())), default=0)
    before = _words(text, sentence, max(sentence, len(text[:sign.start()].rstrip(" ,\u00a0("))))[-LONGEST_NAME:]  # "forvaltningsloven (§ 2"
    start = sign.start()
    if before and text[slice(*before[-1])].strip(".,;:()").lower() not in modeltext._BEFORE_SIGN:
        first, last = len(before) - 1, text[slice(*before[-1])]
        titles = [n for n, (at, _) in enumerate(before) if _TITLE.match(text, at)]
        under = len(before) > 2 and text[slice(*before[-2])] in ("til", "etter", "under") and _NAME_WORD.search(text[slice(*before[-3])])
        if under:
            first = len(before) - 3  # "økonomiforskriften til barnehageloven § 7" is a section of the regulation
        elif _NAME_WORD.search(last):
            while first and _joined(text, before, first):
                first -= 1
        if titles and (not _NAME_WORD.search(last) or last.startswith("(")):
            first = min(first, titles[-1])  # "lov om barnehager (barnehageloven) § 16"
        start = before[first][0]
    end = _NUMBERS.match(text, sign.end()).end()  # type: ignore[union-attr]
    if not text[end - 1].isspace() or not re.search(r"\d", text[sign.end():end]):
        end = _GLUED.match(text, end).end()  # type: ignore[union-attr]
    if after := _LAW_AFTER.match(text, end):
        stop = _SENTENCE.search(text, end)
        words = _words(text, after.end(), stop.start() + 1 if stop else len(text))[:LONGEST_NAME]
        n = 0
        while n + 1 < len(words) and not _NAME_WORD.search(text[slice(*words[n])]) and _joined(text, words, n + 1):
            n += 1
        if words and _TITLE.match(text, words[0][0]):
            words = words[:next((n for n, (at, _) in enumerate(words) if _NOT_TITLE.match(text, at)), len(words))]
            end = next((to for at, to in words if text[at] == "(" and text[slice(at, to)].rstrip(".,;:").endswith(")")), words[-1][1])  # "(rettighetsforskriften)" ends it
        elif words and _NAME_WORD.search(text[slice(*words[n])]):
            end = words[n][1]
    elif _ENDS_JOINED.search(text, sign.end(), end) and (words := _words(text, end, len(text))):
        end = words[0][1]  # "§§ 2 og 3 og kapittel 4": the reader looks at what the list goes on with
    # "§ 10-5 b)": the bracket says that b is a point in a list and not a letter of the number. "(jf. § 14 a)" says no such thing.
    opened = text.count("(", 0, end) > text.count(")", 0, end) or text.startswith("(", start)
    return start, end + (text.startswith(")", end) and not opened)


def excerpt(text: str) -> str:
    """The citations in a passage, in order, with "…" where words were left out. Empty when it cites nothing."""
    spans: list[list[int]] = []
    for sign in _SIGNS.finditer(text):
        start, end = _span(text, sign)
        if spans and start <= spans[-1][1] + 1:
            spans[-1][1] = max(spans[-1][1], end)
        else:
            spans.append([start, end])
    return _BRACKET.sub("(…)", CUT.join(text[a:b].strip() for a, b in spans))


def _new_quotes(passage: Mapping[str, Any], quotes: list[str], seen: set[str]) -> list[str]:
    """Those of a passage's quotes that the build could show: it shows one for each section a page names, the first. So a quote is
    kept when it cites a law by name, or has the publisher's link, in words no quote before it on the page has."""
    kept = []
    for quote in quotes:
        names = (c for c in excerpt(quote).split(CUT) if _NAME_WORD.search(c) or re.search(r"[a-zæøå]{3}", c.partition("§")[0], re.IGNORECASE))
        cited = {" ".join(_PART_OF_SECTION.sub(" ", c).lower().split()) for c in names}  # "§ 4-1 første ledd" and "§ 4-1" are one section
        cited |= {link["text"].lower() for link in passage.get("links", ()) if link["text"] and link["text"] in quote}
        if cited - seen:
            kept.append(quote)
            seen |= cited
    return kept


def stored_record(record: Mapping[str, Any], letters: bool = False, from_pdf: bool = False, paragraphs: bool = True) -> dict[str, Any]:
    """A connector's record as the copy holds it: what the document is, its citations, and the passages that can be quoted.

    A record of a page that was not read (``left_out``) has no text and is kept whole: the build says what is missing.

    A letter's own words on whether it binds are not kept, since the build does not publish them."""
    if record.get("left_out"):
        return dict(record)
    passages: list[dict[str, Any]] = []
    seen: set[str] = set()
    for passage in record["passages"]:
        words = excerpt(passage["text"])
        if words or passage.get("links"):
            passages.append({"heading": passage["heading"], "anchor": passage["anchor"], "text": words, **({"links": passage["links"]} if passage.get("links") else {}),
                             **({"quotes": quotes, **({"quotes_whole": True} if quoting.is_whole(passage, quotes, paragraphs) else {})} if (quotes := _new_quotes(passage, quoting.quotable(passage, letters, from_pdf), seen)) else {})})
    kept = {k: v for k, v in record.items() if k != "passages"}
    if "names" in kept:  # the words before "(rettighetsforskriften)": as many as a title and its date can have (ogl_publish.ownnames)
        kept["names"] = [{**n, "before": " ".join(n["before"].split(" ")[-LONGEST_NAME - 6:])} if "before" in n else n for n in kept["names"]]
    return {**kept, "passages": passages, "binding_words": None if letters else citedin.binding_words(record["passages"])}


# --- the sources ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    """One file of the copy: the build's input of the same name, and the connector that reads it."""

    input: str
    site: str
    read: Callable[..., Mapping[str, Any]]  # (out, cache, asked) -> the connector's manifest; with ``whole``, also the records from before
    whole: bool = False  # kept as the connector wrote it, and a document read before is not asked for again
    # The modules that decide what the connector finds, when it can be told what is known already (``known=`` in read).
    delta: tuple[str, ...] = ()


class Refused(RuntimeError):
    """The site says no: by robots.txt, or by not giving it."""


class Asked:
    """robots.txt of each site, asked for once in a run, and a connector's own requests held to it."""

    def __init__(self, get: Callable[[str, str], tuple[int, str]] | None = None, sleep: Callable[[float], None] = time.sleep):
        self.get, self.sleep, self.rules = get or _robots_txt, sleep, {}
        self.runs: dict[str, Mapping[str, Any] | Exception] = {}

    def once(self, name: str, run: Callable[[], Mapping[str, Any]]) -> Mapping[str, Any]:
        """One run of a connector that writes two sources: the second is not asked for again, and fails when the first did."""
        if name not in self.runs:
            try:
                self.runs[name] = run()
            except Exception as error:
                self.runs[name] = error
        found = self.runs[name]
        if isinstance(found, Exception):
            raise found
        return found

    def rules_of(self, site: str, agent: str) -> urllib.robotparser.RobotFileParser:
        if (site, agent) not in self.rules:
            status, text = self.get(f"{site}/robots.txt", agent)
            if status not in (200, 404, 410):
                raise Refused(f"{site}/robots.txt answered {status}")
            rules = urllib.robotparser.RobotFileParser()
            rules.parse(text.splitlines() if status == 200 else [])
            self.rules[site, agent] = rules
        return self.rules[site, agent]

    def fetcher(self, connector: Any, agent: str, site: str, cache: Path, http: Callable[[str], Any]) -> Any:
        """The connector's own fetcher, with its own pause or the longer one robots.txt asks for.

        It waits that pause first: the site has just been asked for robots.txt, or by the connector's run before this one."""
        rules = self.rules_of(site, agent)

        def allowed(address: str) -> Any:
            if not rules.can_fetch(agent, address):
                raise Refused(f"robots.txt disallows {address}")
            return http(address)

        pause = max(connector.PAUSE_SECONDS, float(rules.crawl_delay(agent) or 0))
        self.sleep(pause)
        return connector.Fetcher(cache, pause=pause, http=allowed)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer to read, never an address to ask for: it could lead to any site."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _robots_txt(address: str, agent: str) -> tuple[int, str]:
    try:
        with urllib.request.build_opener(_NoRedirect).open(urllib.request.Request(address, headers={"User-Agent": agent}), timeout=60) as response:
            body = response.read(MOST_ROBOTS + 1)
            if len(body) > MOST_ROBOTS:
                raise Refused(f"{address} is larger than {MOST_ROBOTS} bytes")
            return response.status, body.decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, ""
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise Refused(f"{address} could not be fetched: {type(error).__name__}: {error}") from error


UDIR, NAV, BUFDIR = "https://www.udir.no", "https://www.nav.no", "https://www.bufdir.no"


def _udir(out: Path, cache: Path, asked: Asked, known: Mapping[str, Any]) -> Mapping[str, Any]:
    from udir import __main__ as connector
    return connector.run_guidance(out, cache, fetcher=asked.fetcher(connector, "opengovernancelab-udir", UDIR, cache, connector.http_page), known=known)


def _nav_guides(out: Path, cache: Path, asked: Asked) -> Mapping[str, Any]:
    from nav_no import __main__ as connector
    return connector.run_guides(out, cache, fetcher=asked.fetcher(connector, "opengovernancelab-nav", NAV, cache, connector.http_get))


def _nav_statements(out: Path, cache: Path, asked: Asked) -> Mapping[str, Any]:
    from nav_no import __main__ as connector
    return connector.run_statements(out, cache, fetcher=asked.fetcher(connector, "opengovernancelab-nav", NAV, cache, connector.http_get))


def _bufdir(out: Path, cache: Path, asked: Asked) -> Mapping[str, Any]:
    from bufdir import __main__ as connector
    return asked.once("bufdir", lambda: connector.run_documents(
        out, cache, fetcher=asked.fetcher(connector, "opengovernancelab-bufdir", BUFDIR, cache, connector.http_page)))


def _court_decisions(out: Path, cache: Path, asked: Asked, before: list[dict[str, Any]]) -> Mapping[str, Any]:
    from domstol import __main__ as connector
    return connector.run_decisions(out, cache, fetcher=asked.fetcher(connector, "opengovernancelab-domstol", DOMSTOL, cache, connector.http_get), before=before)


def _recommendations(out: Path, cache: Path, asked: Asked, before: list[dict[str, Any]]) -> Mapping[str, Any]:
    from stortinget import __main__ as connector
    from stortinget import api
    if not asked.rules_of(STORTINGET, "opengovernancelab-stortinget").can_fetch("opengovernancelab-stortinget", f"{api.BASE}/publikasjon"):
        raise Refused(f"robots.txt disallows {api.BASE}")
    return connector.run_recommendations(out, before=before)


def _pack(name: str, folder: Path) -> Path:
    """One of Lovdata's two open packs of current law, fetched once in a run from the address the build fetches it from."""
    path = folder / f"{name}.tar.bz2"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(f"{PACKS}/{path.name}", headers={"User-Agent": "opengovernancelab-build"}), timeout=300) as response:
            body = response.read(MOST_PACK_BYTES + 1)
        if len(body) > MOST_PACK_BYTES:
            raise Refused(f"{path.name} is larger than {MOST_PACK_BYTES} bytes")
        path.write_bytes(body)
    return path


def eu_mentions(packs: tuple[Path, ...]) -> list[dict[str, Any]]:
    """Every link to an EU act in the packs, as the build's own step reads them."""
    return [row for pack in packs for name, text in euacts._members(pack) for row in euacts.mentions_in(name, text)]


def _eurlex(cache: Path, asked: Asked) -> Any:
    """The connector's own fetcher, held to robots.txt. Its address on this site leads to the one of op.europa.eu, the same office's, and holds here too."""
    from eurlex import __main__ as connector
    rules, agent = asked.rules_of(EURLEX_RULES, "opengovernancelab-eurlex"), "opengovernancelab-eurlex"

    def http(address: str, *rest: Any) -> Any:
        if not rules.can_fetch(agent, address):
            raise Refused(f"robots.txt disallows {address}")
        return connector.http_send(address, *rest)

    return connector.Fetcher(cache, pause=max(connector.PAUSE_SECONDS, float(rules.crawl_delay(agent) or 0)), http=http)


def _eu_acts(out: Path, cache: Path, asked: Asked, before: list[dict[str, Any]]) -> Mapping[str, Any]:
    from eurlex import __main__ as connector
    packs = tuple(_pack(name, cache.parent / "lovdata-packs") for name in ("gjeldende-lover", "gjeldende-sentrale-forskrifter"))
    return connector.run_acts(out, cache, connector.wanted_from_mentions(eu_mentions(packs)), fetcher=_eurlex(cache, asked), before=before, most=MOST_ACTS)


def _eea_decisions(out: Path, cache: Path, asked: Asked, before: list[dict[str, Any]]) -> Mapping[str, Any]:
    from eurlex import eea
    return eea.run_decisions(out, cache, fetcher=_eurlex(cache, asked), before=before, most=MOST_EEA_DECISIONS)


EURLEX, EURLEX_RULES, PACKS = "https://publications.europa.eu", "https://op.europa.eu", "https://api.lovdata.no/v1/publicData/get"
DOMSTOL, STORTINGET = "https://www.domstol.no", "https://data.stortinget.no"
SOURCES = (Source("udir_guidance", UDIR, _udir, delta=("udir", "udir.guidance", "udir.__main__")), Source("nav_guides", NAV, _nav_guides), Source("nav_statements", NAV, _nav_statements),
           Source("bufdir_documents", BUFDIR, _bufdir), Source("bufdir_statements", BUFDIR, _bufdir),
           Source(legalsources.RECOMMENDATIONS, STORTINGET, _recommendations, whole=True), Source(legalsources.RULINGS, DOMSTOL, _court_decisions, whole=True),
           Source(eutexts.ACTS, EURLEX, _eu_acts, whole=True), Source(eutexts.DECISIONS, EURLEX, _eea_decisions, whole=True))
REUSE_BASIS = {**legalsources.REUSE_BASIS, **eutexts.REUSE_BASIS}
PUBLISHERS = {p.input: p for p in rundskrivcomments.DOCUMENTS}
FEWEST = {**{name: p.fewest_pages for name, p in PUBLISHERS.items()}, **legalsources.FEWEST, **eutexts.FEWEST}  # the build stops at fewer, so the copy never holds fewer


# --- the copy ---------------------------------------------------------------------------------------------------------


class NotWhole(ValueError):
    """A file that is not a copy this script wrote, or not all of it."""


def counts(lines: list[Mapping[str, Any]]) -> dict[str, int]:
    records = [r for r in lines if not r.get("left_out")]  # a page that was not read does not count as one that was
    return {"records": len(records), "documents": len({r["document_url"] for r in records}),
            "section_signs": sum(p["text"].count("§") for r in records for p in r["passages"])}


def too_short(name: str, now: Mapping[str, int], before: Mapping[str, int] | None) -> str | None:
    """Why a list is taken to be short, or None. Fewer than four fifths of what the copy from before holds is short."""
    if now["records"] < FEWEST[name]:
        return f"{now['records']} records; the build needs at least {FEWEST[name]}"
    fell = [f"{now[k]} {k.replace('_', ' ')}, {before[k]} before" for k in now if now[k] < LEAST_KEPT * before[k]] if before else []
    return "far fewer than before: " + "; ".join(fell) if fell else None


def rules_sha256(modules: tuple[str, ...]) -> str:
    """A checksum of the code that makes a record of a page: the connector's, the cut above, the citation reader it follows,
    and what may be quoted (issue #456): those rules, and what each publisher's documents are to them."""
    digest = hashlib.sha256(importlib.metadata.version("beautifulsoup4").encode("utf-8"))
    for path in [Path(__file__), Path(citedin.__file__), Path(modeltext.__file__), Path(quoting.__file__), *(Path(str(importlib.import_module(m).__file__)) for m in modules)]:
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    digest.update(repr([(p.input, p.letters, p.from_pdf, p.paragraphs) for p in PUBLISHERS.values()]).encode("utf-8"))
    return digest.hexdigest()


def known_pages(entry: Mapping[str, Any] | None, body: bytes | None, rules: str, today: str) -> dict[str, dict[str, Any]]:
    """What the copy from before knows of each page. Nothing when it was read by other rules, or every page is due to be read."""
    if not entry or not body or entry.get("rules") != rules or "full_read_on" not in entry:
        return {}
    if (date.fromisoformat(today) - date.fromisoformat(entry["full_read_on"])).days >= FULL_READ_DAYS:
        return {}
    records = {r["page_url"]: r for r in map(json.loads, body.decode("utf-8").splitlines())}
    return {address: {**page, "record": records[address]} for address, page in entry["pages"].items() if address in records}


def page_days(records: list[Mapping[str, Any]], before: bytes | None, had: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    """For each page, the day it was last fetched, and the day a fetch first gave what it says now. A page that was listed and
    not read (``left_out``) has neither."""
    def says(record: Mapping[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in record.items() if k != "provenance"}

    old = {_page(r): says(r) for r in map(json.loads, (before or b"").decode("utf-8").splitlines())}
    old_days = (had or {}).get("pages", {})
    days = {}
    for record in (r for r in records if not r.get("left_out")):
        address, fetched = _page(record), record["provenance"]["retrieved_at"][:10]
        same = address in old and old[address] == says(record)
        days[address] = {"fetched_on": fetched, "changed_on": (old_days.get(address, {}).get("changed_on") or (had or {})["fetched_on"]) if same else fetched}
    return days


def _page(record: Mapping[str, Any]) -> str:
    return record.get("page_url") or record["document_url"]


def _lines(records: list[Mapping[str, Any]]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode("utf-8")


def pack(index: Mapping[str, Any], files: Mapping[str, bytes]) -> bytes:
    """One file with the index first. The same content gives the same bytes."""
    inner = io.BytesIO()
    with tarfile.open(fileobj=inner, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name, body in {INDEX: (json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"), **files}.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(body)
            tar.addfile(entry, io.BytesIO(body))
    return gzip.compress(inner.getvalue(), mtime=0)


def unpack(packed: bytes) -> tuple[dict[str, Any], dict[str, bytes]]:
    """The index and the files it names, each with the size and the checksum the index gives. Nothing else in the file is read."""
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(packed)) as whole:
            inner = whole.read(MOST_BYTES + 1)
        if len(inner) > MOST_BYTES:
            raise NotWhole(f"the copy unpacks to more than {MOST_BYTES} bytes")
        with tarfile.open(fileobj=io.BytesIO(inner), mode="r:") as tar:
            def body(name: str) -> bytes:
                found = tar.extractfile(name)
                if found is None:
                    raise NotWhole(f"{name} is not a file")
                return found.read()

            index = json.loads(body(INDEX))
            if index["format"] != FORMAT:
                raise NotWhole(f"the copy has format {index['format']}, and this script reads {FORMAT}")
            files = {}
            for source in SOURCES:
                if entry := index["sources"].get(source.input):
                    found = body(f"{source.input}.jsonl")
                    if (len(found), hashlib.sha256(found).hexdigest()) != (entry["bytes"], entry["sha256"]):
                        raise NotWhole(f"{source.input}.jsonl does not have the size and checksum the index gives")
                    date.fromisoformat(entry["fetched_on"])
                    files[f"{source.input}.jsonl"] = found
            return index, files
    except (OSError, EOFError, zlib.error, tarfile.TarError, KeyError, TypeError, ValueError) as error:
        raise error if isinstance(error, NotWhole) else NotWhole(f"{type(error).__name__}: {error}") from error


# --- fetch ------------------------------------------------------------------------------------------------------------


def fetch(before: bytes | None, work: Path, today: str, sources: tuple[Source, ...] = SOURCES, asked: Asked | None = None,
          accept: str = "") -> tuple[bytes | None, dict[str, str]]:
    """The new copy, and why each source that was not read anew was not. None when there is nothing to keep at all."""
    old, old_files = unpack(before) if before is not None else ({"sources": {}}, {})
    asked = asked or Asked()
    index: dict[str, Any] = {"format": FORMAT, "written_on": today, "sources": {}, "not_read": {}}
    files: dict[str, bytes] = {}
    for source in sources:
        name, file, had = source.input, f"{source.input}.jsonl", old["sources"].get(source.input)
        try:
            earlier = ([json.loads(line) for line in old_files[file].decode("utf-8").splitlines()] if had else [],) if source.whole else ()
            rules = rules_sha256(source.delta) if source.delta else None
            known = known_pages(had, old_files.get(file), rules, today) if rules else {}
            manifest = source.read(work / "full", work / "cache" / source.site.split("//")[1], asked, *earlier, **({"known": known} if rules else {}))
            if not manifest["ok"]:
                raise Refused("a check of the connector failed: " + "; ".join(manifest["failures"]))
            full = [json.loads(line) for line in (work / "full" / file).read_text("utf-8").splitlines()]
            unchanged = set(manifest.get("pages_unchanged", ()))  # these are records of the copy, cut already
            records = [r if source.whole or _page(r) in unchanged else stored_record(r, PUBLISHERS[name].letters, PUBLISHERS[name].from_pdf, PUBLISHERS[name].paragraphs) for r in full]
            now = counts(records)
            if (why := too_short(name, now, None if accept == name else had and had["counts"])) is not None:
                raise Refused(why)
            pages = page_days(records, old_files.get(file), had)
            if rules:
                pages = {address: {**days, **manifest["page_facts"][address]} for address, days in pages.items()}
        except Exception as error:  # whatever went wrong, the copy from before stands, and the other sources are still read
            index["not_read"][name] = " ".join(f"{type(error).__name__}: {error}".split())[:300]
            if had:
                index["sources"][name], files[file] = had, old_files[file]
            continue
        body = _lines(records)
        index["sources"][name] = {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), "counts": now, "fetched_on": manifest["retrieved_at"][:10],
                                  "connector": f"{manifest['connector']} {manifest['connector_version']}", "attribution": manifest["attribution"],
                                  "reuse_basis": PUBLISHERS[name].reuse_basis if name in PUBLISHERS else REUSE_BASIS[name]}
        if rules:
            index["sources"][name] |= {"rules": rules, "full_read_on": had["full_read_on"] if had and unchanged else today}
        index["sources"][name] |= {"pages": pages, "pages_not_asked_for": len(unchanged)}
        files[file] = body
    return (pack(index, files) if files else None), index["not_read"]


# --- read -------------------------------------------------------------------------------------------------------------


def download(address: str, tries: int = 3, wait: float = 20.0, sleep: Callable[[float], None] = time.sleep) -> bytes | None:
    """The copy, or None when there is none. A release file is away for a moment while it is replaced, so a 404 is asked again."""
    for left in range(tries - 1, -1, -1):
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "opengovernancelab-build"}), timeout=60) as response:
                return response.read(MOST_BYTES)
        except urllib.error.HTTPError as error:
            if not left:
                if error.code == 404:
                    return None
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException):
            if not left:
                raise
        sleep(wait)
    return None


def report(index: Mapping[str, Any], today: str) -> list[str]:
    """What the build's log says of the copy: each source, how much, and how old."""
    lines = []
    for source in SOURCES:
        entry, why = index["sources"].get(source.input), index["not_read"].get(source.input)
        if not entry:
            lines.append(f"{source.input}: NOT IN THE COPY; the build is made without it" + (f" ({why})" if why else ""))
            continue
        days = (date.fromisoformat(today) - date.fromisoformat(entry["fetched_on"])).days
        lines.append(f"{source.input}: {entry['counts']['records']} records, fetched {entry['fetched_on']}, {days} days ago"
                     + (f"; {entry['pages_not_asked_for']} pages had not changed and were not asked for" if entry.get("pages_not_asked_for") else "")
                     + (f"; OLD: more than {OLD_DAYS} days" if days > OLD_DAYS else "") + (f"; the last run kept it from before ({why})" if why else ""))
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="publisher_documents", description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    com = commands.add_parser("fetch", help="run the connectors and write the copy (the weekly workflow)")
    com.add_argument("--before", type=Path, required=True, help=f"a folder with the {COPY} from before; empty on the first run")
    com.add_argument("--out", type=Path, required=True)
    com.add_argument("--work", type=Path, required=True, help="where the connectors write their own files and keep pages")
    com.add_argument("--accept", default="", choices=["", *(s.input for s in SOURCES)], help="let a shorter list of this source through")
    com = commands.add_parser("read", help="fetch the copy, check it and unpack it (the build)")
    com.add_argument("--out", type=Path, required=True)
    com.add_argument("--address", default=ADDRESS)
    args = parser.parse_args(argv)
    today = datetime.now(timezone.utc).date().isoformat()
    args.out.mkdir(parents=True, exist_ok=True)

    if args.command == "fetch":
        had = args.before / COPY
        copy, not_read = fetch(had.read_bytes() if had.exists() else None, args.work, today, accept=args.accept)
        if copy is None:
            print(json.dumps(not_read, ensure_ascii=False, indent=2))
            print("error: no source could be read and there is no copy from before; nothing is written", file=sys.stderr)
            return 1
        (args.out / COPY).write_bytes(copy)
        print("\n".join(report(unpack(copy)[0], today)))
        return 1 if not_read else 0

    for source in SOURCES:
        (args.out / f"{source.input}.jsonl").unlink(missing_ok=True)  # nothing from an earlier build is taken for this one
    try:
        packed = download(args.address)
        if packed is None:
            optional = os.environ.get("OGL_PUBLISHERS_OPTIONAL") == "1"
            print(f"NO STORED COPY at {args.address}. " + ("The build is made without the documents in it, since OGL_PUBLISHERS_OPTIONAL is 1." if optional else
                  "The build stops, so that the documents do not disappear from the portal. Start the workflow publisher-documents, which writes the "
                  "copy, or set OGL_PUBLISHERS_OPTIONAL=1 for one build without them."), file=sys.stdout if optional else sys.stderr)
            return 0 if optional else 1
        index, files = unpack(packed)
    except (NotWhole, OSError, http.client.HTTPException) as error:
        print(f"error: the stored copy could not be read: {error}", file=sys.stderr)
        return 1
    for name, body in files.items():
        (args.out / name).write_bytes(body)
    print("\n".join(report(index, today)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
