"""The shape every source is written in, the checks it must pass, and the one way a source is asked.

A **series** is one line: a title, a unit, who says so and where, and one figure for each year. Each year is ``measured`` or ``forecast``. A forecast is always the
publisher's own, and nothing is worked out here but a sum the series itself tells of (``summed``). A year the publisher leaves empty is left out; it is never nought.
"""

from __future__ import annotations

import io
import math
import re
import time
import zipfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit

from lxml import etree, html

from public_services import http
from public_services.http import SourceError
from regjeringen.circulars import AI_AGENTS
from regjeringen.feed import closed_by

from . import __version__

AGENT = f"opengovernancelab-reference-series/{__version__}"
MEASURED, FORECAST = "measured", "forecast"
SECTORS = ("oil_gas", "electricity")
LONGEST_PAUSE = 30.0   # seconds; a site that asks for more between two questions is not asked
LARGEST = 60_000_000   # bytes, of one sheet unpacked
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RELATION = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

Get = Callable[[str], bytes]


@dataclass(frozen=True)
class Series:
    id: str                    # a slug of its own over all sources
    sector: str                # one of SECTORS
    group: str                 # the series that belong in one picture share a group
    title: str                 # what a reader calls it, in plain Norwegian
    unit: str
    publisher: str             # who the figures are from, as the source says
    page: str                  # where a person can open them
    values: tuple[tuple[int, float, str], ...]   # year, figure, measured or forecast
    data_url: str | None = None   # the file that was read, when it is another address than the page
    scenario: str | None = None   # the publisher's name for the future it describes, when it has several
    edition: str | None = None    # the publisher's name for the analysis, or the day the figures were updated
    note: str | None = None       # Norwegian: what a reader must know about the figure
    summed: str | None = None     # Norwegian: what this project has added up, when it has


@dataclass(frozen=True)
class Found:
    source: str
    read_from: tuple[str, ...]
    attribution: str
    licence: str | None        # what the publisher states for these figures, or None
    licence_verified: bool     # True only when the publisher's own words on the licence were read in this run (AGENTS.md, rule 6)
    licence_evidence: str
    series: tuple[Series, ...]


class Site:
    """Asks one site, one question at a time, by what its robots.txt says. A refusal or a page that is closed ends the source."""

    def __init__(self, get: Callable[..., tuple[int, bytes]] = http.read, sleep: Callable[[float], None] = time.sleep) -> None:
        self.get, self.sleep, self.rules, self.asked = get, sleep, {}, []

    def _robots(self, host: str) -> tuple[int, bytes, float]:
        if host not in self.rules:
            status, body = self.get(f"https://{host}/robots.txt", AGENT)
            pause = max([1.0, *(float(n) for n in re.findall(rb"(?im)^\s*crawl-delay\s*:\s*(\d+(?:\.\d+)?)", body))])
            if pause > LONGEST_PAUSE:
                raise SourceError(f"{host} asks for {pause:.0f} seconds between two questions")
            self.rules[host] = (status, body, pause)
        return self.rules[host]

    def __call__(self, address: str) -> bytes:
        parts = urlsplit(address)
        if parts.scheme != "https" or not parts.hostname:
            raise SourceError(f"{address} is not an https address")
        status, body, pause = self._robots(parts.hostname)
        # A site with no robots.txt (404 or 410) closes nothing. Any other answer than the file is a no.
        if status not in (404, 410) and (closed := closed_by(status, body, f"{AGENT} {' '.join(AI_AGENTS)}", address)):
            raise SourceError(f"{address} was not asked for: {closed}")
        self.sleep(pause)
        status, body = self.get(address, AGENT)
        if status != 200:
            raise SourceError(f"{address} answered HTTP {status}")
        self.asked.append(address)
        return body


def page(body: bytes) -> html.HtmlElement:
    return html.fromstring(body.decode("utf-8"))


def words(node: Any) -> str:
    return " ".join((node if isinstance(node, str) else node.text_content()).split())


def link_to(tree: html.HtmlElement, base: str, pattern: str) -> tuple[str, str]:
    """Address and words of the first link whose address matches."""
    for a in tree.iter("a"):
        address = urljoin(base, a.get("href") or "")
        if re.search(pattern, address):
            if urlsplit(address).hostname != urlsplit(base).hostname:
                raise SourceError(f"{base}: the link goes to another site")
            return address, words(a)
    raise SourceError(f"{base}: found no link like {pattern}")


def sheets(body: bytes, wanted: tuple[str, ...]) -> dict[str, list[dict[str, str | float]]]:
    """The sheets by name: a list of rows, each the filled cells by column letter. Row 1 of the sheet is number 0."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as book:
            def part(name: str):
                if book.getinfo(name).file_size > LARGEST:
                    raise SourceError(f"{name} in the workbook is too large")
                return etree.fromstring(book.read(name), parser)
            shared = ["".join(t.text or "" for t in s.iter(NS + "t")) for s in part("xl/sharedStrings.xml")]
            files = {r.get("Id"): r.get("Target") for r in part("xl/_rels/workbook.xml.rels")}
            names = {s.get("name"): files[s.get(RELATION)] for s in part("xl/workbook.xml").iter(NS + "sheet")}
            if gone := [w for w in wanted if w not in names]:
                raise SourceError(f"the workbook has no sheet called {gone[0]}")
            found = {}
            for name in wanted:
                rows: list[dict[str, str | float]] = []
                for row in part("xl/" + names[name].removeprefix("/").removeprefix("xl/")).iter(NS + "row"):
                    number = int(row.get("r"))
                    rows += [{} for _ in range(number - len(rows))]
                    for cell in row.iter(NS + "c"):
                        value = cell.find(NS + "v")
                        if value is None or value.text is None or cell.get("t") == "e":
                            continue
                        rows[number - 1][re.match(r"[A-Z]+", cell.get("r"))[0]] = " ".join(shared[int(value.text)].split()) if cell.get("t") == "s" else value.text if cell.get("t") == "str" else float(value.text)
                found[name] = rows
            return found
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError, IndexError) as error:
        raise SourceError(f"the workbook could not be read: {type(error).__name__}: {error}") from error


def failures(found: Found) -> list[str]:
    """What is wrong with what a source gave. Nothing wrong is an empty list."""
    out = [] if found.series else ["nothing was read"]
    ids = [s.id for s in found.series]
    out += [f"{i}: twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for s in found.series:
        years = [y for y, _, _ in s.values]
        if s.sector not in SECTORS or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", s.id) or not (s.title and s.unit and s.publisher and s.page.startswith("https://")):
            out.append(f"{s.id}: id, sector, title, unit, publisher or page")
        if not years or years != sorted(set(years)) or not all(1900 < y < 2101 for y in years):
            out.append(f"{s.id}: years")
        if any(kind not in (MEASURED, FORECAST) or isinstance(v, bool) or not math.isfinite(v) for _, v, kind in s.values):
            out.append(f"{s.id}: a figure or its kind")
        if [kind for _, _, kind in s.values] != sorted((kind for _, _, kind in s.values), reverse=True):   # measured before forecast
            out.append(f"{s.id}: a measured year after a forecast")
    return out


def record(s: Series, source: str, read_on: str) -> dict[str, Any]:
    return {"type": "reference_series", "source": source, "read_on": read_on, **asdict(s), "values": [{"year": y, "value": v, "kind": k} for y, v, k in s.values]}
