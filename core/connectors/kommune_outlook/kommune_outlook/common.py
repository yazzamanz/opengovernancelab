"""The shape every source is written in, the checks it must pass, and the one way a source is asked.

A **measure** says what is counted, in the publisher's words, who says so and how it came to be known (``basis``). A **row** is one
measure for one kommune and one period. A row has a ``value`` (a number) or a ``text`` (the publisher's own word, such as "Ja"),
or neither and then ``mark`` says why. A missing figure is never written as zero.
"""

from __future__ import annotations

import http.client
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import urlsplit

from . import __version__

AGENT = f"opengovernancelab-kommune-outlook/{__version__}"
TRIES = 3
TOPICS = ("preparedness", "climate", "hazard", "water", "work", "supply", "health")
# How the figure came to be known. The page says it in words beside every figure.
BASES = {
    "self_reported": "the kommune's own answer to a survey",
    "survey": "what people answered in a survey, such as pupils",
    "registered": "counted from a register or reported to the statistics",
    "modelled": "computed by the publisher with a model, such as a climate projection or a mapped flood zone",
    "warnings": "warnings the publisher has sent out, not events that happened",
}
# Norway has 357 kommuner in 2026. A source that covers fewer (only the coast, only those that answered) says so in `covers`.
KOMMUNER = 357


class SourceError(RuntimeError):
    """The source could not be read, or its answer is not in the shape it had when this was written."""


@dataclass(frozen=True)
class Tie:
    """A sentence that bears on a measure, word for word: of a law or regulation, or of the publisher's own advice.

    ``answers`` are the answers the sentence speaks to: a kommune that gave one of them is shown the sentence beside its answer.
    With no answers it bears on the measure whatever the figure is, and every kommune is shown it.
    Which sentence bears on which answer is this project's reading and is not reviewed by anyone.
    """

    kind: str                       # "law" or "advice"
    quote: str
    document: str | None = None     # "FOR-2011-08-22-894", for a law
    section: str | None = None      # "6", for a law
    url: str | None = None          # https address of the advice
    answers: tuple[str, ...] = ()


@dataclass(frozen=True)
class Measure:
    id: str            # a slug of its own over all sources: "dsb-ku-overall-ros"
    topic: str         # one of TOPICS
    label: str         # short, in plain Norwegian (bokmål), for the page
    asked: str         # the publisher's own words for what is measured: the question, the column, the statistic
    basis: str         # one of BASES
    publisher: str     # the publisher's name in Norwegian
    page: str          # https address a person can open and find this at
    unit: str | None = None   # in Norwegian: "kilometer", "prosent". None for a text answer
    note: str | None = None   # Norwegian: what the figure does not say, in one or two sentences
    covers: str | None = None  # Norwegian: why not every kommune has a row, when so
    ties: tuple[Tie, ...] = ()
    country: tuple[tuple[str, float], ...] = ()  # the same figure for the whole country, per period, as the publisher gives it
    attention: str | None = None  # "higher" or "lower": on which side of the country a kommune should look closer. This project's reading


@dataclass(frozen=True)
class Row:
    measure: str
    region_code: str           # the kommune's number today (2026)
    period: str                # "2026", "2071-2100", "2025-01-01/2025-12-31"
    value: float | int | None = None
    text: str | None = None
    mark: str | None = None    # why there is neither value nor text, in the publisher's words or ours in Norwegian
    url: str | None = None     # https address of exactly this kommune's figure, when there is one a person can open


@dataclass
class Found:
    source: str                # short name of the source: "dsb"
    read_from: list[str]       # the addresses asked
    licence: str | None        # what the publisher states, or None
    licence_verified: bool     # True only when the publisher itself states the licence for these data (AGENTS.md rule 6)
    licence_evidence: str      # where it is stated, with the day it was read, or that none was found
    attribution: str           # Norwegian
    measures: list[Measure]
    rows: list[Row]
    notes: dict[str, Any] = field(default_factory=dict)


def http_bytes(address: str, timeout: float = 60.0, data: bytes | None = None, headers: dict[str, str] | None = None) -> bytes:
    request = urllib.request.Request(address, data=data, headers={"User-Agent": AGENT, **(headers or {})})
    for left in reversed(range(TRIES)):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as error:   # an answer that breaks off half way is an HTTPException
            if not left or getattr(error, "code", 500) in (400, 401, 403, 404, 410):
                raise SourceError(f"{address} could not be read: {type(error).__name__}: {error}") from error
            time.sleep(30 if getattr(error, "code", 0) == 429 else 2)   # 429: too many questions in a minute, which SSB answers when the build asks for much else
    raise AssertionError("not reached")


def http_json(address: str, timeout: float = 60.0, body: Any = None) -> Any:
    data = None if body is None else json.dumps(body).encode()
    headers = {"Accept": "application/json", **({"Content-Type": "application/json"} if body is not None else {})}
    try:
        return json.loads(http_bytes(address, timeout, data, headers))
    except ValueError as error:
        raise SourceError(f"{address} did not answer with JSON: {error}") from error


def _public(address: str | None) -> bool:
    parts = urlsplit(address or "")
    return parts.scheme == "https" and "." in (parts.hostname or "") and not (parts.username or parts.password)


def failures(found: Found) -> list[str]:
    """What is wrong with what a source gave. Nothing wrong is an empty list."""
    out: list[str] = []
    ids = [m.id for m in found.measures]
    if not found.measures or not found.rows:
        out.append("nothing was read")
    if len(set(ids)) != len(ids):
        out.append("two measures have the same id")
    for m in found.measures:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", m.id) or m.topic not in TOPICS or m.basis not in BASES or not _public(m.page):
            out.append(f"{m.id}: id, topic, basis or page")
        for t in m.ties:
            if not t.quote or not (t.document and t.section if t.kind == "law" else t.kind == "advice" and _public(t.url)):
                out.append(f"{m.id}: a sentence with no place to find it")
    seen: set[tuple[str, str, str]] = set()
    kommuner: dict[str, set[str]] = {i: set() for i in ids}
    for r in found.rows:
        key = (r.measure, r.region_code, r.period)
        if key in seen:
            out.append(f"twice: {key}")
        seen.add(key)
        if r.measure not in kommuner:
            out.append(f"a row for a measure that is not described: {r.measure}")
            continue
        kommuner[r.measure].add(r.region_code)
        if not re.fullmatch(r"\d{4}", r.region_code) or not r.period:
            out.append(f"{key}: kommune or period")
        if (r.value is not None) + (r.text is not None) + (r.mark is not None) != 1:
            out.append(f"{key}: must have exactly one of value, text and mark")
        if isinstance(r.value, bool) or (isinstance(r.value, float) and r.value != r.value):
            out.append(f"{key}: value is not a number")
        if r.url is not None and not _public(r.url):
            out.append(f"{key}: url")
        if re.search(r"[\w.+-]+@[\w-]+\.\w", f"{r.text} {r.mark}"):
            out.append(f"{key}: an e-mail address")
    for m in found.measures:
        if len(kommuner[m.id]) < 300 and not m.covers:
            out.append(f"{m.id}: {len(kommuner[m.id])} kommuner, and no word of why")
        if len(kommuner[m.id]) > KOMMUNER + 5:
            out.append(f"{m.id}: {len(kommuner[m.id])} kommuner, more than there are")
    return out[:50]


def document(found: Found, retrieved_at: str) -> dict[str, Any]:
    """What is written to file: measures and rows in a fixed order, so the same answers give the same rows."""
    wrong = failures(found)
    return {
        "type": "kommune_outlook", "connector": "kommune_outlook", "connector_version": __version__, "source": found.source,
        "retrieved_at": retrieved_at, "read_from": found.read_from,
        "licence": {"claimed": found.licence, "verified": found.licence_verified, "evidence": found.licence_evidence, "attribution": found.attribution},
        "measures": [asdict(m) for m in found.measures],
        "rows": [{k: v for k, v in asdict(r).items() if v is not None} for r in sorted(found.rows, key=lambda r: (r.measure, r.region_code, r.period))],
        "notes": found.notes, "failures": wrong, "ok": not wrong,
    }
