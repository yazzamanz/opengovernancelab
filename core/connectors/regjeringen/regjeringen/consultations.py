"""The list of ministry consultations (høringer) that regjeringen.no offers as one CSV file.

    https://www.regjeringen.no/no/dokument/hoyringar/oversyn-over-hoyringssaker/id546535/ExportAll/

One row per consultation since 2009: name, address, ministry, date sent, deadline, days and status.

Three things in the file are not what they look like, and the records say so:

* **``Dager`` is not the number of days between the two dates.** In most rows it is one less. The length
  of a deadline is computed here from the two dates; ``Dager`` is kept as written.
* **The ministry is the name the source gives today**, for every year. A ministry that has changed its
  name, or taken over a field, has its present name on old rows too.
* **The status is kept by hand** by each ministry. Old rows still say "Under behandling".

A deadline length is a length. The rules allow a shorter deadline for some matters (EEA matters among them),
and the file does not say which matters those are, so no row is called a breach of anything.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date
from statistics import median
from typing import Any

URL = "https://www.regjeringen.no/no/dokument/hoyringar/oversyn-over-hoyringssaker/id546535/ExportAll/"
HEADER = ["Høringsnavn", "Url", "Departement", "Utsendt", "Frist", "Dager", "Status"]
HOST = "https://www.regjeringen.no/"
SIX_WEEKS, TWELVE_WEEKS = 42, 84
_PAGE_ID_RE = re.compile(r"/id(\d+)/?$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


class FileError(RuntimeError):
    pass


def consultation_id(page_id: str) -> str:
    return f"regjeringen:consultation:{page_id}"


def _date(text: str) -> date | None:
    found = _DATE_RE.match(text.strip())
    if not found:
        return None
    try:
        return date(int(found.group(1)), int(found.group(2)), int(found.group(3)))
    except ValueError:
        return None


def rows(body: bytes) -> list[list[str]]:
    """The rows under the header. The file is UTF-8 with a byte order mark, fields separated by semicolons."""
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise FileError(f"the file is not UTF-8: {error}") from error
    read = list(csv.reader(io.StringIO(text), delimiter=";"))
    if not read or read[0] != HEADER:
        raise FileError(f"the first line is not the expected header: {read[0] if read else 'empty file'}")
    return [row for row in read[1:] if row]


def build(body: bytes, provenance: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """One record per row, and the rows that could not be made into a record."""
    records, problems = [], []
    for number, row in enumerate(rows(body), start=2):
        if len(row) != len(HEADER):
            problems.append({"line": number, "problem": "not_seven_fields", "fields": len(row)})
            continue
        title, address, ministry, sent_text, deadline_text, days_text, status = (cell.strip() for cell in row)
        page = _PAGE_ID_RE.search(address)
        if page is None or not address.startswith(HOST):
            problems.append({"line": number, "problem": "no_page_id_in_the_address", "address": address})
            continue
        sent, deadline = _date(sent_text), _date(deadline_text)
        between = (deadline - sent).days if sent and deadline else None
        if between is None:
            length_status = "a_date_is_missing_or_unreadable"
        elif between < 0:
            length_status = "deadline_before_sent"
        elif between == 0:
            length_status = "deadline_on_the_day_sent"
        else:
            length_status = "ok"
        length = between if length_status == "ok" else None
        written = int(days_text) if re.fullmatch(r"-?\d+", days_text) else None
        records.append({
            "type": "consultation", "id": consultation_id(page.group(1)), "page_id": page.group(1), "url": address,
            "title": title, "ministry_as_named_today": ministry, "sent": sent.isoformat() if sent else None,
            "sent_as_written": sent_text, "deadline": deadline.isoformat() if deadline else None,
            "deadline_as_written": deadline_text, "year_sent": sent.year if sent else None,
            "days_between_dates": between, "deadline_length_days": length, "length_status": length_status,
            "days_as_written": written, "days_as_written_raw": days_text,
            "days_as_written_minus_days_between_dates": (written - between) if written is not None and between is not None else None,
            "under_six_weeks": (length < SIX_WEEKS) if length is not None else None,
            "under_twelve_weeks": (length < TWELVE_WEEKS) if length is not None else None,
            "status_as_written": status, "provenance": provenance,
        })
    return records, problems


def _cell(group: list[dict[str, Any]]) -> dict[str, Any]:
    lengths = [r["deadline_length_days"] for r in group if r["deadline_length_days"] is not None]
    return {"consultations": len(group), "with_a_deadline_length": len(lengths),
            "median_days": median(lengths) if lengths else None,
            "under_six_weeks": sum(1 for d in lengths if d < SIX_WEEKS),
            "under_twelve_weeks": sum(1 for d in lengths if d < TWELVE_WEEKS)}


def summarise(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts and deadline lengths in all, per year sent, per ministry, and per ministry and year."""
    by_year: dict[str, list] = {}
    by_ministry: dict[str, list] = {}
    by_both: dict[str, dict[str, list]] = {}
    for record in records:
        year = str(record["year_sent"]) if record["year_sent"] else "no_date"
        by_year.setdefault(year, []).append(record)
        by_ministry.setdefault(record["ministry_as_named_today"], []).append(record)
        by_both.setdefault(record["ministry_as_named_today"], {}).setdefault(year, []).append(record)
    return {
        "all": _cell(records),
        "by_year_sent": {year: _cell(group) for year, group in sorted(by_year.items())},
        "by_ministry_as_named_today": {name: _cell(group) for name, group in sorted(by_ministry.items())},
        "by_ministry_as_named_today_and_year_sent": {
            name: {year: _cell(group) for year, group in sorted(years.items())} for name, years in sorted(by_both.items())},
    }
