"""Fetch the report chapter by chapter and read the ministries' tables and texts."""

from __future__ import annotations

import http.client
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from html.parser import HTMLParser
from typing import Any

from public_services.http import RedirectRefused, same_site_opener

from . import __version__

# The address of a report cannot be worked out from its year: the site gives every document its own number.
# Only reports that have been read with all hard checks passing are listed. Others can be tried with --url.
REPORTS = {
    "2026-2027": {"name": "Meld. St. 4 (2026–2027)",
                  "url": "https://www.regjeringen.no/no/dokumenter/meld.-st.-4-20262027/id3176102/"},
}
MAX_CHAPTERS = 60
PAUSE_SECONDS = 0.5
OPEN = same_site_opener("regjeringen.no")  # a redirect to another site is not read as the ministry's page (issue #519)

_SESSION_RE = re.compile(r"(\d{4})\s*[–−-]+\s*(\d{4})")  # the report writes the dash three ways, once doubled
_NUMBER_RE = re.compile(r"^(\d+)(?:[-.](\d+))?$")  # "35-31" and "35.20" are point 31 and 20 of request 35
_HEADING_RE = re.compile(r"^Vedtak(?:\s+nr\.?)?\s*(\d+)(?:[-.](\d+))?\b")
_BOUNDARIES = {"p", "li", "ul", "ol", "td", "th", "tr", "table", "thead", "tbody", "blockquote", "div", "section",
               "h1", "h2", "h3", "h4", "h5", "h6"}
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}

Get = Callable[[str], "bytes | None"]
AGENT = f"opengovernancelab-regjeringen/{__version__}"


class SourceError(RuntimeError):
    pass


def check_session(session: str) -> str:
    match = re.fullmatch(r"(\d{4})-(\d{4})", session)
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        raise ValueError(f"a session is written like 2026-2027, got {session!r}")
    return session


def session_in(text: str | None) -> str | None:
    """The session named in a table cell or a heading, or None when the years are not one session."""
    match = _SESSION_RE.search(text or "")
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        return None
    return f"{match.group(1)}-{match.group(2)}"


def chapter_url(report_url: str, chapter: int) -> str:
    return f"{report_url}?ch={chapter}"


def http_get(address: str, attempts: int = 3, timeout: float = 120.0) -> bytes | None:
    """The page, or None when the site answers that it does not exist (that is how the last chapter is found)."""
    request = urllib.request.Request(address, headers={"User-Agent": AGENT})
    last = "no attempt made"
    for attempt in range(attempts):
        try:
            with OPEN(request, timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            last = f"HTTP {error.code}"
        except RedirectRefused as error:
            raise SourceError(str(error)) from error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            last = f"{type(error).__name__}: {error}"
        if attempt + 1 < attempts:
            time.sleep(2 * (attempt + 1))
    raise SourceError(f"gave up on {address} after {attempts} attempts; last problem: {last}")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def robots_get(address: str, timeout: float = 60.0) -> tuple[int | None, bytes]:
    """The status and the body of robots.txt, asked for once. A redirect is not followed, and no answer is None."""
    request = urllib.request.Request(address, headers={"User-Agent": AGENT})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b""
    except (OSError, http.client.HTTPException):
        return None, b""


class _Reader(HTMLParser):
    """The document part of a chapter page as a flat list of headings, quotes, texts and tables."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: list[tuple[str, Any, Any]] = []
        self._inside = 0  # depth of <div> below the document container; 0 is outside it
        self._text: list[str] = []
        self._heading: str | None = None
        self._quote = 0
        self._tables: list[dict[str, Any]] = []
        self._cell: list[str] | None = None
        self._cell_is_head = False

    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self._text)).strip()
        self._text = []
        if not text:
            return
        if self._cell is not None:
            self._cell.append(text)
        elif self._tables:
            return  # a caption or a note inside the table frame
        elif self._heading is not None:
            self.events.append(("heading", self._heading, text))
        else:
            self.events.append(("quote" if self._quote else "text", None, text))

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        given = dict(attributes)
        if not self._inside:
            if tag == "div" and "data-longdoc-content" in given:
                self._inside = 1
            return
        if tag not in _BOUNDARIES:
            return
        self._flush()
        if tag == "div":
            self._inside += 1
        elif tag in _HEADINGS:
            self._heading = given.get("class") or ""
        elif tag == "blockquote":
            self._quote += 1
        elif tag == "table":
            self._tables.append({"head": [], "rows": []})
        elif tag == "tr" and self._tables:
            self._tables[-1]["rows"].append([])
        elif tag in ("td", "th") and self._tables:
            self._cell, self._cell_is_head = [], tag == "th"

    def handle_endtag(self, tag: str) -> None:
        if not self._inside or tag not in _BOUNDARIES:
            return
        self._flush()
        if tag == "div":
            self._inside -= 1
        elif tag in _HEADINGS:
            self._heading = None
        elif tag == "blockquote":
            self._quote = max(0, self._quote - 1)
        elif tag in ("td", "th") and self._cell is not None and self._tables:
            table, text = self._tables[-1], " ".join(self._cell)
            if self._cell_is_head:
                table["head"].append(text)
            elif table["rows"]:
                table["rows"][-1].append(text)
            self._cell = None
        elif tag == "table" and self._tables:
            table = self._tables.pop()
            self.events.append(("table", table["head"], [row for row in table["rows"] if row]))

    def handle_data(self, data: str) -> None:
        if self._inside:
            self._text.append(data)


def events(markup: str) -> list[tuple[str, Any, Any]]:
    reader = _Reader()
    reader.feed(markup)
    reader.close()
    return reader.events


def _is_status_table(head: list[str]) -> bool:
    return len(head) == 4 and head[0].lower().startswith("sesjon") and head[1].lower().startswith("vedtak")


def _status(written: str) -> bool | None | str:
    word = written.strip().lower().rstrip(".")
    if word == "ja":
        return True
    if word == "nei":
        return False
    return None if not word else "unknown"


def read_chapter(markup: str) -> dict[str, Any]:
    """One chapter: its heading, the rows of the status table, the text about each request and what was not read.

    Under a request's heading, the quotes that come before any other text are the request as the report words it.

    A chapter without a status table is not a ministry's chapter; its other tables are returned as they are.
    """
    heading, rows, entries, other_tables, problems = None, [], [], [], []
    section, title, entry = None, None, None
    for kind, detail, value in events(markup):
        if kind == "table":
            if not _is_status_table(detail):
                other_tables.append({"head": detail, "rows": value})
                continue
            for cells in value:
                number = _NUMBER_RE.match(cells[1].strip()) if len(cells) == 4 else None
                status = _status(cells[3]) if len(cells) == 4 else "unknown"
                if number is None or status == "unknown":
                    problems.append({"problem": "row_not_read", "cells": cells})
                    continue
                rows.append({"session": session_in(cells[0]), "session_as_written": cells[0], "number": int(number.group(1)),
                             "point": int(number.group(2)) if number.group(2) else None, "keyword": cells[2],
                             "reporting_ends": status, "status_as_written": cells[3], "status_heading": detail[3]})
        elif kind == "heading":
            if "K-DEL-SEKSJON" in detail:
                section, title, entry = value, None, None
            elif "K-DEL-" in detail:  # the chapter heading, and "Fotnoter" at the end of some chapters
                heading, entry = heading or value, None
            elif _HEADING_RE.match(value):
                found = _HEADING_RE.match(value)
                entry = {"session_in_section": session_in(section), "section": section, "number": int(found.group(1)),
                         "point": int(found.group(2)) if found.group(2) else None, "title": title, "heading": value,
                         "quoted": [], "text": []}
                entries.append(entry)
            elif "K-TIT-MTIT" in detail or ("K-TIT-MUTIT" in detail and "MUTIT2" not in detail):
                title, entry = value, None  # the heading over one or more requests
            elif "K-TIT-UNDERTIT" in detail:
                title, entry = None, None  # the minister a group of requests belongs to
            elif entry is not None:
                entry["text"].append(value)  # a heading inside a ministry's text
        elif entry is not None:
            # The request is quoted first. A quote after the ministry's text has begun is a committee remark or a
            # proposal the ministry cites, and belongs to its text.
            entry["quoted" if kind == "quote" and not entry["text"] else "text"].append(value)
    return {"heading": heading, "rows": rows, "entries": entries, "other_tables": other_tables, "problems": problems}


def follow_up_id(report: str, chapter: int, session: str | None, number: int, point: int | None) -> str:
    tail = f"{number}.{point}" if point is not None else str(number)
    return f"regjeringen:follow_up:{report}:{chapter}:{session or 'unknown'}:{tail}"


def build(report: str, name: str, chapter: int, read: dict[str, Any], provenance: dict[str, Any]) -> list[dict[str, Any]]:
    """One record per request a ministry reports on: the table row, and the text when the chapter has one.

    Row and text are put together by request number (and point) inside the chapter. The session is the table's;
    when the table does not give a session, it is the one in the heading the text stands under.
    """
    ministry = re.sub(r"^\d+\s+", "", read["heading"] or "")
    texts: dict[tuple[int, int | None], list[dict[str, Any]]] = {}
    for entry in read["entries"]:
        texts.setdefault((entry["number"], entry["point"]), []).append(entry)
    rows_per_key: dict[tuple[int, int | None], int] = {}
    for row in read["rows"]:
        rows_per_key[(row["number"], row["point"])] = rows_per_key.get((row["number"], row["point"]), 0) + 1

    def record(row: dict[str, Any] | None, entry: dict[str, Any] | None) -> dict[str, Any]:
        base = row or entry
        in_section = entry["session_in_section"] if entry else None
        session = (row["session"] if row else None) or in_section
        return {
            "type": "government_follow_up", "id": follow_up_id(report, chapter, session, base["number"], base["point"]),
            "report": name, "report_session": report, "chapter": chapter, "ministry": ministry,
            "session": session, "session_as_written": row["session_as_written"] if row else None,
            "session_in_section": in_section,
            "number": base["number"], "point": base["point"], "in_table": row is not None,
            "keyword": row["keyword"] if row else None,
            "reporting_ends": row["reporting_ends"] if row else None,
            "status_as_written": row["status_as_written"] if row else None,
            "status_heading": row["status_heading"] if row else None,
            "title": entry["title"] if entry else None, "heading": entry["heading"] if entry else None,
            "request_text_in_report": "\n".join(entry["quoted"]) if entry and entry["quoted"] else None,
            "follow_up_text": "\n".join(entry["text"]) if entry and entry["text"] else None,
            "provenance": provenance,
        }

    records, used, waiting = [], set(), []
    for row in read["rows"]:
        key = (row["number"], row["point"])
        found = [e for e in texts.get(key, []) if id(e) not in used]
        if rows_per_key[key] > 1 or len(found) > 1:  # the same number in two sessions: the section must agree
            found = [e for e in found if e["session_in_section"] == row["session"]]
        if len(found) == 1:
            used.add(id(found[0]))
        elif row["session"] is None:
            waiting.append(len(records))  # a row without a session takes the text nothing else took
        records.append(record(row, found[0] if len(found) == 1 else None))
    for place in waiting:
        row = read["rows"][place]
        left = [e for e in texts.get((row["number"], row["point"]), []) if id(e) not in used]
        if len(left) == 1:
            used.add(id(left[0]))
            records[place] = record(row, left[0])
    records += [record(None, entry) for entry in read["entries"] if id(entry) not in used]
    return records
