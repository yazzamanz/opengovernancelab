"""What each outside link answered when it was last asked (issue #424): the stored result of ``scripts/link_status.py``.

The build asks nothing. It reads the records the checker wrote, one per address, so that the portal can say of a link that
did not work that it did not, with the day. An address the check has not seen has no row, and nothing is said of it.

**A dead link never stops a build.** The hard checks look at the records themselves: that each says what was seen and
when, and that nobody asked lovdata.no.

**No words from the pages.** The checker keeps the title of each page for a person to look at; it is not taken in here.

**Nothing more is claimed than what was seen.** A row says what one request got on one day. It does not say that a page
or a form is withdrawn, closed or replaced.
"""

from __future__ import annotations

import json
import re
import urllib.parse
from collections import Counter
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

from .. import privacy
from ..build import Build
from ..tables import Column, Table

INPUT = "link_status"
VERDICTS = {
    "ok": "it answered, and the page did not say that it is missing",
    "dead": "404 or 410, and nothing else",
    "moved_home": "it led to the front page of a site: the page itself was not there",
    "unclear": "another 4xx, or a page that answered 200 and seemed to say it is missing or not available: a person must look",
    "error": "no answer, or 5xx",
    "refused": "the site does not let a program look: 401, 403, 429, robots.txt, or a certificate the checker could not verify",
    "skipped": "never asked: lovdata.no, regjeringen.no, and what is no web address",
}
DEAD_STATUS = (404, 410)

LINK_STATUS = Table(
    name="link_status", sources=(INPUT,),
    description="What each outside address the portal carries answered when it was last asked, and where the portal carries it.",
    key=("url",), indexes=(("verdict", "url"),),
    columns=(
        Column("url", nullable=False, description="the address as the portal carries it"),
        Column("verdict", nullable=False, description="; ".join(f"{k}: {v}" for k, v in VERDICTS.items())),
        Column("http_status", "integer", description="the status of the last answer; empty when nothing answered or nothing was asked"),
        Column("final_url", description="where the redirects ended, without a query the site added; empty when there were none"),
        Column("names_the_form", "boolean", description="for a form's address: whether the page has the form's number or whole title. False is for a person to look at; it is not a dead link"),
        Column("why", description="the reason, where the verdict needs one"),
        Column("checked_on", nullable=False, description="the day it was asked"),
        Column("places", "integer", nullable=False, description="how many times the portal's files carried it at the check"),
        Column("carried_by", "json", nullable=False, description="the first five places: file, field, id of the row, and the page of the portal that shows it"),
    ))
TABLES = (LINK_STATUS,)
_LONG_NUMBER = re.compile(r"\d{11}")


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def checked_on(path: str | Path) -> str | None:
    """The day of the last check. An address it did not reach in its time keeps the day it was asked before."""
    return max((r["checked_on"] for r in _lines(path)), default=None)


def _is_lovdata(url: str | None) -> bool:
    try:
        host = (urllib.parse.urlsplit(url or "").hostname or "").rstrip(".")
    except ValueError:
        return False
    return host == "lovdata.no" or host.endswith(".lovdata.no")


def _is_day(text: str) -> bool:
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _safe(text: str | None) -> str | None:
    """An address an outside site gave, left out where it would stop the build's own check for private data (issue #258)."""
    return None if text and (privacy._EMAIL.search(text) or _LONG_NUMBER.search(text)) else text


def run(build: Build, options: Mapping[str, Any]) -> None:
    names = [c.name for c in LINK_STATUS.columns]
    records = _lines(build.input(INPUT).path)
    rows = [{**{n: r.get(n) for n in names}, "final_url": _safe(r.get("final_url"))} for r in records]
    build.add(LINK_STATUS, rows)
    build.check("link status: the check has records", bool(rows), f"{len(rows)} addresses")
    build.check_none("link status: no address is there twice", [u for u, n in Counter(r["url"] for r in rows).items() if n > 1])
    build.check_none("link status: every verdict is one the checker gives", [r["url"] for r in rows if r["verdict"] not in VERDICTS])
    build.check_none("link status: only an answer of 404 or 410 is called dead", [r["url"] for r in rows if r["verdict"] == "dead" and r["http_status"] not in DEAD_STATUS])
    build.check_none("link status: every record has the day it was asked", [r["url"] for r in rows if not _is_day(r["checked_on"])])
    build.check_none("link status: lovdata.no was not asked", [r["url"] for r in rows if _is_lovdata(r["url"]) and (r["verdict"] != "skipped" or r["http_status"] is not None)])
    counts = Counter(r["verdict"] for r in rows)
    build.notes["link_status"] = {
        "checked_on": checked_on(build.input(INPUT).path), "oldest_checked_on": min(r["checked_on"] for r in rows) if rows else None, "addresses": len(rows), "verdicts": {v: counts.get(v, 0) for v in VERDICTS},
        "not_offered_as_links": counts.get("dead", 0), "links_with_a_note": sum(counts.get(v, 0) for v in ("moved_home", "unclear", "error")),
        "form_pages_that_do_not_name_the_form": sum(1 for r in rows if r["names_the_form"] is False),
        "what_is_not_here": "whether a page says what the portal says it does, but for the number or title of a form; links that came to the portal after the check",
    }
