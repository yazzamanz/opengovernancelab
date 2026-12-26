"""Command line entry.

    python -m regjeringen requests 2026-2027 --out data/derived/regjeringen

Reads the report on requests that was presented in that session (it covers the
session before, and older requests the ministries still report on). Writes
``government_follow_up_{session}.jsonl`` and ``government_follow_up_{session}.manifest.json``.

    python -m regjeringen consultations --out data/derived/regjeringen

Reads the list of all ministry consultations since 2009, which regjeringen.no offers as one CSV file, in one
request. Writes ``consultations.jsonl``, ``consultations_summary.json`` and ``consultations.manifest.json``.

    python -m regjeringen consultation-pages --index DIR/consultations.jsonl --cache CACHE_DIR --year 2025 \\
        --out data/derived/regjeringen

Reads the page of each consultation in the index, and its list of responses, one request at a time with a
pause. Pages are cached in ``CACHE_DIR``, so a rerun asks for nothing twice. The cache holds the pages as the
site served them, names included: keep it outside the repository. Writes ``consultation_pages.jsonl`` and
``consultation_pages.manifest.json``, which hold no name of a sender and no text of a response.

    python -m regjeringen proposition-statements --cases DIR/stortinget_law_cases_2025-2026.jsonl \\
        --cache CACHE_DIR --out data/derived/regjeringen

Reads each proposition the law cases name, chapter by chapter with the same pause and cache, and keeps the
paragraphs that say a proposal was sent on consultation, with the dates as written. Writes
``proposition_consultation_statements.jsonl`` and its manifest.

    python -m regjeringen consultation-feed --out data/derived/regjeringen

Reads the 100 newest consultations from the site's RSS feed, in one request after robots.txt. The feed is asked for only
when robots.txt answers and does not close it; otherwise the command stops with exit code 2. Writes ``consultation_feed.jsonl`` and its
manifest. The feed has no deadlines.

    python -m regjeringen saved-list FILE --saved-on 2026-12-25 --out data/derived/regjeringen

Asks for nothing. Reads the list of all consultations (the file ``consultations`` asks for) from a file a person has saved in
their browser, since the site refuses programs that file. Keeps the consultations sent, or with a deadline, in the year before
the day it was saved, or later. Writes ``consultation_list.jsonl``, with ministry, deadline and status, and its manifest.

    python -m regjeringen circulars --out FOLDER [--id id3198347 ...] [--most 50]

Reads the ministries' circulars, only where regjeringen.no lets this client in, as it is. A refusal is the site's no, and the command is
not moved to another machine or network to get past it. It reads robots.txt first, the list, then the documents that are new or changed since the last run in ``FOLDER``, with their own files. The first refusal ends the run (exit code 2; what was read is kept).
Nothing it writes is for the portal before a person has looked (``look_at``).

    python -m regjeringen fetch-list --out FOLDER

Asks for that list itself, after robots.txt, and only when robots.txt answers and does not close it; otherwise exit code 2 and
nothing is written. Puts the file in ``FOLDER``, named by the day, for ``saved-list`` to read.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 the source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from kudos.people import names_a_person
from public_services.http import RedirectRefused

from . import __version__, circulars, consultations, feed, pages, propositions, report

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
LICENCE = {
    "claimed": "no licence stated",
    "evidence": "regjeringen.no states terms of use for pictures and video only (read on 2026-12-19). A white paper is "
                "a document from a public authority, which åndsverkloven § 14 leaves without copyright; that is our "
                "reading of the law, not a statement from the source.",
    "attribution": "Kilde: regjeringen.no",
    "verified": False,
}
MEANING = ("reporting_ends is the ministry's own view, taken from its table. Stortinget's control committee decides "
           "afterwards whether it agrees; that is not in this source.")


def _own_totals(tables: list[dict]) -> dict[str, dict[str, int | None]]:
    """The report's own count per session (its table 1.1): requests, and requests the ministries keep reporting on."""
    def whole(cell: str) -> int | None:
        digits = "".join(ch for ch in cell if ch.isdigit())
        return int(digits) if digits else None

    totals = {}
    for table in tables:
        if len(table["head"]) != 4 or not table["head"][0].lower().startswith("stortingssesjon"):
            continue
        for cells in table["rows"]:
            session = report.session_in(cells[0]) if len(cells) == 4 else None
            if session:
                totals[session] = {"requests": whole(cells[1]), "reporting_not_ended": whole(cells[3])}
    return totals


def run(out: Path, session: str, address: str | None = None, name: str | None = None, get: report.Get = report.http_get,
        retrieved_at: str | None = None, pause: float = report.PAUSE_SECONDS) -> dict:
    report.check_session(session)
    known = report.REPORTS.get(session, {})
    address, name = address or known.get("url"), name or known.get("name")
    if not address or not name:
        raise ValueError(f"no address is known for the report of {session}; give --url and --name")
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    records, chapters, own_tables, problems = [], [], [], []
    for number in range(1, report.MAX_CHAPTERS + 1):
        page = report.chapter_url(address, number)
        body = get(page)
        if body is None:
            break
        checksum = hashlib.sha256(body).hexdigest()
        read = report.read_chapter(body.decode("utf-8", errors="replace"))
        provenance = {"source": "regjeringen", "source_url": page, "source_sha256": checksum,
                      "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
        built = report.build(session, name, number, read, provenance) if read["rows"] or read["entries"] else []
        records += built
        problems += [{**problem, "chapter": number} for problem in read["problems"]]
        if not built:
            own_tables += read["other_tables"]
        chapters.append({"chapter": number, "heading": read["heading"], "url": page, "sha256": checksum, "bytes": len(body),
                         "rows": len(read["rows"]), "texts": len(read["entries"]), "records": len(built),
                         "other_tables": len(read["other_tables"])})
        if pause:
            time.sleep(pause)
    else:
        raise report.SourceError(f"{address} still answers after {report.MAX_CHAPTERS} chapters")
    if not chapters:
        raise report.SourceError(f"{address} has no chapter 1")

    in_table = [r for r in records if r["in_table"]]
    by_session: dict[str, Counter] = {}
    by_ministry: dict[str, Counter] = {}
    for row in in_table:
        status = {True: "ministry_ends_reporting", False: "reporting_continues", None: "no_status"}[row["reporting_ends"]]
        by_session.setdefault(str(row["session"]), Counter())[status] += 1
        by_ministry.setdefault(row["ministry"], Counter())[status] += 1
    own = _own_totals(own_tables)
    first = int(session[:4]) - 1
    covered = f"{first}-{first + 1}"  # the one session the report lists in full; older ones only where reporting goes on
    against_own = {}
    for listed, total in own.items():
        counted = by_session.get(listed, Counter())
        gives = {"reporting_not_ended": counted["reporting_continues"]}
        if listed == covered:
            gives["requests"] = sum(counted.values())
        else:
            total = {"reporting_not_ended": total["reporting_not_ended"]}
        against_own[listed] = {"report_says": total, "tables_give": gives}
    ids = Counter(r["id"] for r in records)
    several = Counter((r["session"], r["number"], r["point"]) for r in in_table)
    failures = []
    if not in_table:
        failures.append("no_rows")
    if any(count > 1 for count in ids.values()):
        failures.append("duplicate_ids")
    if problems:
        failures.append("rows_not_read")
    out.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    file_name = f"government_follow_up_{session}.jsonl"
    (out / file_name).write_bytes(body)
    manifest = {
        "connector": "regjeringen", "connector_version": __version__, "retrieved_at": retrieved_at,
        "report": name, "report_session": session, "report_url": address, "chapters": chapters,
        "records": len(records), "rows_in_tables": len(in_table),
        "rows_without_text": [r["id"] for r in in_table if r["follow_up_text"] is None],
        "texts_without_row": [r["id"] for r in records if not r["in_table"]],
        "rows_without_status": [r["id"] for r in in_table if r["reporting_ends"] is None],
        "rows_without_a_session_in_the_table": [r["id"] for r in in_table if report.session_in(r["session_as_written"]) is None],
        "rows_where_table_and_section_name_different_sessions": [
            r["id"] for r in in_table if r["session_in_section"] and r["session_in_section"] != r["session"]],
        "requests_reported_by_more_than_one_ministry": sorted(
            f"{s}:{n}" + (f".{p}" if p is not None else "") for (s, n, p), count in several.items() if count > 1),
        "by_session": {k: dict(sorted(v.items())) for k, v in sorted(by_session.items(), reverse=True)},
        "by_ministry": {k: dict(sorted(v.items())) for k, v in sorted(by_ministry.items())},
        "session_listed_in_full": covered,
        "against_the_reports_own_totals": dict(sorted(against_own.items(), reverse=True)),
        "status_headings": dict(sorted(Counter(r["status_heading"] for r in in_table).items())),
        "meaning_of_reporting_ends": MEANING,
        "problems": problems, "licence": LICENCE,
        "outputs": {file_name: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    (out / f"government_follow_up_{session}.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


CONSULTATION_NOTES = {
    "deadline_length": "Computed from the date sent and the deadline. The column Dager in the file is kept as written; "
                       "in most rows it is one less than the number of days between the two dates.",
    "marks": "under_six_weeks and under_twelve_weeks are deadline lengths under 42 and under 84 days. They are lengths, "
             "not findings. The rules allow a shorter deadline for some matters, EEA matters among them, and the file "
             "does not say which matters those are.",
    "ministry": "The ministry is the name the source gives today, for every year, not the ministry at the time.",
    "status": "The status is the source's own label, kept by hand by each ministry. Old rows can still say Under behandling.",
    "not_covered": "Consultations by directorates and other agencies, consultations before 2009, and matters that "
                   "were never sent on consultation.",
}


def run_consultations(out: Path, get: report.Get = report.http_get, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    body = get(consultations.URL)
    if body is None:
        raise report.SourceError(f"{consultations.URL} does not exist")
    checksum = hashlib.sha256(body).hexdigest()
    provenance = {"source": "regjeringen", "source_url": consultations.URL, "source_sha256": checksum,
                  "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
    try:
        records, problems = consultations.build(body, provenance)
    except consultations.FileError as error:
        raise report.SourceError(str(error)) from error
    ids = Counter(r["id"] for r in records)
    failures = []
    if not records:
        failures.append("no_rows")
    if problems:
        failures.append("rows_not_read")
    if any(count > 1 for count in ids.values()):
        failures.append("duplicate_ids")
    summary = consultations.summarise(records)
    difference = Counter("no_number_or_no_dates" if r["days_as_written_minus_days_between_dates"] is None
                         else {0: "equal", -1: "one_less"}.get(r["days_as_written_minus_days_between_dates"], "other")
                         for r in records)
    written = [r["days_as_written"] for r in records if r["days_as_written"] is not None]
    this_year = int(retrieved_at[:4])
    open_old = Counter(str(r["year_sent"]) for r in records
                       if r["status_as_written"] != "Ferdigbehandlet" and r["year_sent"] and r["year_sent"] <= this_year - 3)
    out.mkdir(parents=True, exist_ok=True)
    body_out = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    (out / "consultations.jsonl").write_bytes(body_out)
    summary_out = (json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode()
    (out / "consultations_summary.json").write_bytes(summary_out)
    manifest = {
        "connector": "regjeringen", "connector_version": __version__, "retrieved_at": retrieved_at,
        "source": {"url": consultations.URL, "sha256": checksum, "bytes": len(body), "requests": 1,
                   # The site serves the rows in another order on each fetch, so the checksum of the file changes
                   # while the rows are the same. This one is over the rows sorted, and tells whether they changed.
                   "rows_sorted_sha256": hashlib.sha256("\n".join(sorted(
                       ";".join(row) for row in consultations.rows(body))).encode()).hexdigest()},
        "consultations": len(records), "problems": problems,
        "by_status_as_written": dict(sorted(Counter(r["status_as_written"] for r in records).items())),
        "not_finished_and_sent_three_or_more_years_ago": {"consultations": sum(open_old.values()),
                                                          "by_year_sent": dict(sorted(open_old.items()))},
        "ministries_as_named_today": len({r["ministry_as_named_today"] for r in records}),
        "by_length_status": dict(sorted(Counter(r["length_status"] for r in records).items())),
        "days_as_written_against_days_between_dates": dict(sorted(difference.items())),
        "deadline_lengths": summary["all"],
        "exactly_six_weeks": sum(r["deadline_length_days"] == consultations.SIX_WEEKS for r in records),
        "exactly_twelve_weeks": sum(r["deadline_length_days"] == consultations.TWELVE_WEEKS for r in records),
        "what_the_column_dager_would_give": {"rows_with_a_number": len(written),
                                             "under_42": sum(d < consultations.SIX_WEEKS for d in written),
                                             "note": "Not used. Shown so that a figure built on Dager can be recognised."},
        "notes": CONSULTATION_NOTES, "licence": LICENCE,
        "outputs": {"consultations.jsonl": {"sha256": hashlib.sha256(body_out).hexdigest(), "bytes": len(body_out)},
                    "consultations_summary.json": {"sha256": hashlib.sha256(summary_out).hexdigest(), "bytes": len(summary_out)}},
        "failures": failures, "ok": not failures,
    }
    (out / "consultations.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


PAGE_PAUSE_SECONDS = 3.0
BACK_OFF_LIMIT = 5
NOT_KEPT = ("No name of a sender, no address of a response and no text of a response is kept. Only the number of "
            "responses in each of the source's own sender categories. The bodies invited to answer are counted, not listed.")


def http_page(address: str, timeout: float = 60.0) -> tuple[int, str, str | None]:
    """(status, page, Retry-After) for one address. A status the site answers with is returned, not raised."""
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-regjeringen/{__version__}"})
    try:
        with report.OPEN(request, timeout) as response:
            return response.status, response.read().decode("utf-8", "replace"), None
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace"), error.headers.get("Retry-After")
    except RedirectRefused as error:
        raise report.SourceError(str(error)) from error
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise report.SourceError(f"{address} could not be fetched: {type(error).__name__}: {error}") from error


class PageFetcher:
    """One request at a time, with a pause, a cache, back-off when the site says 429, and a stop at a challenge."""

    def __init__(self, cache: Path, pause: float = PAGE_PAUSE_SECONDS, http=http_page, sleep=time.sleep, allow=pages.allowed):
        self.cache, self.pause, self.http, self.sleep, self.allow = cache, pause, http, sleep, allow
        self.requested: list[str] = []
        self.from_cache = self.back_offs = 0
        cache.mkdir(parents=True, exist_ok=True)

    def get(self, address: str) -> str | None:
        self.allow(address)  # refuses any address but the shapes this reader may ask for
        stored = self.cache / (hashlib.sha256(address.encode()).hexdigest() + ".html")
        if stored.exists():
            self.from_cache += 1
            return stored.read_text("utf-8")
        for attempt in range(BACK_OFF_LIMIT + 1):
            if self.requested:
                self.sleep(self.pause)
            self.requested.append(address)
            status, markup, retry_after = self.http(address)
            if status == 429:
                self.back_offs += 1
                wait = float(retry_after) if (retry_after or "").isdigit() else self.pause * 2 ** (attempt + 2)
                self.sleep(min(wait, 600.0))
                continue
            if pages.is_challenge(markup) or status in (403, 503):
                raise pages.Challenge(f"{address} answered {status} with a page that is not the document")
            if status == 404:
                return None
            if status != 200:
                raise report.SourceError(f"{address} answered {status}")
            stored.write_text(markup, "utf-8")
            return markup
        raise report.SourceError(f"{address} kept answering 429 after {BACK_OFF_LIMIT} waits")


def run_pages(out: Path, index: Path, cache: Path, year: int | None = None, limit: int | None = None,
              page_ids: list[str] | None = None, fetcher: PageFetcher | None = None, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or PageFetcher(cache)
    with index.open(encoding="utf-8") as handle:
        listed = [json.loads(line) for line in handle if line.strip()]
    chosen = [r for r in listed if (year is None or r["year_sent"] == year) and (not page_ids or r["page_id"] in page_ids)]
    chosen.sort(key=lambda r: (r["sent"] or "", r["page_id"]), reverse=True)
    chosen = chosen[:limit] if limit else chosen
    records, unknown, gone, mismatched = [], [], [], []
    stopped = None
    for item in chosen:
        try:
            markup = fetcher.get(item["url"])
            if markup is None:
                gone.append(item["id"])
                continue
            read = pages.read_page(markup)
            if read is None:
                unknown.append(item["id"])  # a layout the reader does not know: listed, and nothing is read from it
                continue
            counts = None
            if read["has_a_list_of_responses"]:
                lists = []
                for number in range(1, pages.MAX_PAGES + 1):
                    part = pages.read_list(fetcher.get(pages.list_address(item["url"], number)) or "")
                    if part is None:
                        break
                    lists.append(part)
                    total = lists[0]["stated_total"]
                    if not part["categories"] or total is None or sum(len(p["categories"]) for p in lists) >= total:
                        break
                counts = pages.count_responses(lists) if lists else None
                if counts and counts["counted_equals_stated"] is False:
                    mismatched.append(item["id"])
        except pages.Challenge as error:
            stopped = str(error)
            break
        records.append({"type": "consultation_page", "id": item["id"], "page_id": item["page_id"], "url": item["url"],
                        **read, "responses": counts,
                        "provenance": {"source": "regjeringen", "source_url": item["url"], "licence": LICENCE["claimed"],
                                       "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}})
    failures = []
    if stopped:
        failures.append("stopped_at_a_challenge_page")
    if unknown:
        failures.append("page_layout_not_known")
    if len({r["id"] for r in records}) != len(records):
        failures.append("duplicate_ids")
    by_category: Counter[str] = Counter()
    for record in records:
        by_category.update((record["responses"] or {}).get("responses_by_sender_category", {}))
    out.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    (out / "consultation_pages.jsonl").write_bytes(body)
    manifest = {
        "connector": "regjeringen", "connector_version": __version__, "retrieved_at": retrieved_at,
        "index": {"file": index.name, "consultations": len(listed)},
        "chosen": {"year_sent": year, "limit": limit, "page_ids": page_ids, "consultations": len(chosen)},
        "pages_read": len(records), "pages_gone": gone, "pages_with_a_layout_not_known": unknown, "stopped": stopped,
        "requests": len(fetcher.requested), "answers_from_cache": fetcher.from_cache, "back_offs_on_429": fetcher.back_offs,
        "pause_seconds": fetcher.pause, "addresses_requested": fetcher.requested,
        "address_rule": "Only a consultation page and its list of responses (?showSvar=true, with &page=N) are requested.",
        "with_a_case_reference": sum(r["ministry_case"] is not None for r in records),
        "with_result_links": sum(bool(r["result_links"]) for r in records),
        "result_links": sum(len(r["result_links"]) for r in records),
        "with_a_list_of_responses": sum(r["has_a_list_of_responses"] for r in records),
        "responses_counted": sum((r["responses"] or {}).get("responses_counted", 0) for r in records),
        "responses_by_sender_category": dict(sorted(by_category.items())),
        "pages_where_counted_differs_from_stated": mismatched,
        "sender_categories_are": "the source's own words. A category is a count of responses, not of organisations, "
                                 "and the list of responses is not claimed to be complete.",
        "not_kept": NOT_KEPT, "licence": LICENCE,
        "outputs": {"consultation_pages.jsonl": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    (out / "consultation_pages.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


RESULTS_FILE = "consultation_results.jsonl"
FINISHED = "Ferdigbehandlet"
RESULTS_NOTES = (
    "A page is read only when the index says the consultation is finished ('Ferdigbehandlet'). In the 277 consultations sent in 2025, read whole on "
    "19 December 2026, every page that stated a result had that status and no page with another status stated one. That is one year's pages, "
    "not a rule of the site: a ministry that states a result without changing the status is not found.",
    "Only the consultation's own page is asked for. The list of responses is not asked for, so no name of a sender is fetched.",
    "A page that states no result says nothing about what became of the consultation. It is read again after a while, because the section is filled in by hand.",
    "No fetched page is kept. The record holds the title, the ministry, the links under 'Høringsresultat', and the day the page was read.",
)


def _days_between(earlier: str, later: str) -> int:
    return (datetime.strptime(later[:10], "%Y-%m-%d") - datetime.strptime(earlier[:10], "%Y-%m-%d")).days


def due_for_reading(listed: list[dict], known: dict[str, dict], today: str, since_year: int, reread_days: int, stop_after_days: int) -> list[dict]:
    """The finished consultations whose page should be read now: those never read first, newest first, then those read longest ago.

    A page that stated a result is not read again. One that stated none is read again when ``reread_days`` have gone
    since it was read, until ``stop_after_days`` have gone since the consultation was sent.
    """
    never, again = [], []
    for row in listed:
        if row["status_as_written"] != FINISHED or not row["sent"] or (row["year_sent"] or 0) < since_year:
            continue
        seen = known.get(row["id"])
        if seen is None:
            never.append(row)
        elif (not seen["result_links"] and _days_between(seen["read_on"], today) >= reread_days
              and _days_between(row["sent"], today) <= stop_after_days):
            again.append(row)
    never.sort(key=lambda r: (r["sent"], r["page_id"]), reverse=True)
    again.sort(key=lambda r: (known[r["id"]]["read_on"], r["page_id"]))
    return never + again


def run_results(out: Path, state: Path, since_year: int, budget: int = 150, reread_days: int = 180, stop_after_days: int = 5 * 365,
                get: report.Get = report.http_get, fetcher: PageFetcher | None = None, cache: Path | None = None, retrieved_at: str | None = None) -> dict:
    """The weekly read: the index in one request, then the pages of finished consultations that are due, at most ``budget`` of them.

    ``state`` is ``consultation_results.jsonl`` from the run before; it is read when it exists and the new file is
    written to ``out``. A run that stops at a challenge page or meets a layout it does not know says ``ok: false``,
    and still writes what it read, so the caller can decide to keep the file from before.
    """
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    today = retrieved_at[:10]
    index = run_consultations(out, get=get, retrieved_at=retrieved_at)
    with (out / "consultations.jsonl").open(encoding="utf-8") as handle:
        listed = [json.loads(line) for line in handle if line.strip()]
    known: dict[str, dict] = {}
    if state.exists():
        with state.open(encoding="utf-8") as handle:
            known = {r["id"]: r for r in (json.loads(line) for line in handle if line.strip())}
    before = len(known)
    due = due_for_reading(listed, known, today, since_year, reread_days, stop_after_days)
    chosen = due[:budget]
    with tempfile.TemporaryDirectory() as scratch:  # fetched pages are not kept after the run
        fetcher = fetcher or PageFetcher(cache or Path(scratch))
        unknown, gone, new_results = [], [], []
        stopped = None
        for row in chosen:
            try:
                markup = fetcher.get(pages.allowed_page(row["url"]))
            except pages.Challenge as error:
                stopped = str(error)
                break
            if markup is None:
                gone.append(row["id"])
                continue
            read = pages.read_page(markup)
            if read is None:
                unknown.append(row["id"])
                continue
            if read["result_links"] and not (known.get(row["id"]) or {}).get("result_links"):
                new_results.append(row["id"])
            known[row["id"]] = {
                "type": "consultation_page", "id": row["id"], "page_id": row["page_id"], "url": row["url"], "title": read["title"] or row["title"],
                "ministry_on_the_page": read["ministry_on_the_page"], "sent": row["sent"], "deadline": row["deadline"],
                "status_in_the_index": row["status_as_written"], "sections": read["sections"], "result_links": read["result_links"],
                "read_on": today, "times_read": (known.get(row["id"]) or {}).get("times_read", 0) + 1,
                "provenance": {"source": "regjeringen", "source_url": row["url"], "licence": LICENCE["claimed"],
                               "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}}
    failures = list(index["failures"])
    if stopped:
        failures.append("stopped_at_a_challenge_page")
    if unknown:
        failures.append("page_layout_not_known")
    records = sorted(known.values(), key=lambda r: int(r["page_id"]))
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    (out / RESULTS_FILE).write_bytes(body)
    manifest = {
        "connector": "regjeringen", "connector_version": __version__, "retrieved_at": retrieved_at,
        "index": {"consultations": len(listed), "finished_since": sum(1 for r in listed if r["status_as_written"] == FINISHED and (r["year_sent"] or 0) >= since_year)},
        "rule": {"since_year": since_year, "budget": budget, "reread_days": reread_days, "stop_after_days": stop_after_days, "status_read": FINISHED},
        "pages_known_before": before, "pages_known": len(records), "pages_due": len(due), "pages_chosen": len(chosen),
        "pages_left_for_a_later_run": len(due) - len(chosen), "pages_gone": gone, "pages_with_a_layout_not_known": unknown, "stopped": stopped,
        "requests": len(fetcher.requested) + 1, "back_offs_on_429": fetcher.back_offs, "pause_seconds": fetcher.pause,
        "addresses_requested": [consultations.URL, *fetcher.requested],
        "address_rule": "The index file, and the page of a consultation. No list of responses and no address with a parameter.",
        "with_result_links": sum(bool(r["result_links"]) for r in records), "result_links": sum(len(r["result_links"]) for r in records),
        "consultations_with_a_result_first_seen_in_this_run": new_results,
        "notes": RESULTS_NOTES, "licence": LICENCE,
        "outputs": {RESULTS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    (out / "consultation_results.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_propositions(out: Path, case_files: list[Path], cache: Path, case_ids: list[str] | None = None,
                     proposition_ids: list[str] | None = None, limit: int | None = None,
                     fetcher: PageFetcher | None = None, retrieved_at: str | None = None) -> dict:
    """What each proposition says about consultations: the paragraphs that state a sending, with their dates."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or PageFetcher(cache, allow=propositions.allowed)
    wanted: dict[str, list[str]] = {}
    for file in case_files:
        with file.open(encoding="utf-8") as handle:
            for line in handle:
                case = json.loads(line) if line.strip() else None
                if case and (not case_ids or str(case["source_id"]) in case_ids):
                    for proposition in case.get("proposition_ids") or []:
                        wanted.setdefault(proposition.rsplit(":", 1)[-1], []).append(case["id"])
    for proposition in proposition_ids or []:
        wanted.setdefault(proposition.rsplit(":", 1)[-1], [])
    chosen = sorted(wanted)[:limit] if limit else sorted(wanted)
    records, not_found, unknown = [], [], []
    stopped = None
    for proposition in chosen:
        try:
            front = fetcher.get(propositions.resolver_address(proposition))
            if front is None:
                not_found.append(proposition)
                continue
            located = propositions.page_and_chapters(front)
            if located is None:
                unknown.append(proposition)  # not laid out as a document in chapters: listed, nothing read from it
                continue
            page, chapters = located
            stated, not_consulted, read = [], 0, 0
            chapter = 0
            while chapter < chapters:
                chapter += 1
                markup = fetcher.get(propositions.chapter_address(page, chapter))
                if markup is None:
                    break
                # the front page links to the first chapter only; a chapter page lists them all
                chapters = max(chapters, (propositions.page_and_chapters(markup) or (page, 0))[1])
                found = propositions.statements(propositions.paragraphs(markup))
                read += 1
                not_consulted += found["not_consulted_sentences"]
                stated += [{"chapter": chapter, **s} for s in found["statements"]]
        except pages.Challenge as error:
            stopped = str(error)
            break
        records.append({"type": "proposition_consultation_statements", "id": f"regjeringen:proposition:{proposition}",
                        "proposition_id": proposition, "url": page, "cases": sorted(set(wanted[proposition])),
                        "chapters": chapters, "chapters_read": read, "statements": stated,
                        "not_consulted_sentences": not_consulted,
                        "provenance": {"source": "regjeringen", "source_url": page, "licence": LICENCE["claimed"],
                                       "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}})
    failures = []
    if stopped:
        failures.append("stopped_at_a_challenge_page")
    if unknown:
        failures.append("page_layout_not_known")
    if any(r["chapters_read"] != r["chapters"] for r in records):
        failures.append("chapters_missing")
    out.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    (out / "proposition_consultation_statements.jsonl").write_bytes(body)
    manifest = {
        "connector": "regjeringen", "connector_version": __version__, "retrieved_at": retrieved_at,
        "chosen": {"case_files": [f.name for f in case_files], "case_ids": case_ids, "limit": limit, "propositions": len(chosen)},
        "propositions_read": len(records), "propositions_not_found": not_found,
        "propositions_with_a_layout_not_known": unknown, "stopped": stopped,
        "chapters_read": sum(r["chapters_read"] for r in records),
        "statements": sum(len(r["statements"]) for r in records),
        "propositions_with_a_statement": sum(bool(r["statements"]) for r in records),
        "propositions_with_a_not_consulted_sentence": sum(r["not_consulted_sentences"] > 0 for r in records),
        "requests": len(fetcher.requested), "answers_from_cache": fetcher.from_cache, "back_offs_on_429": fetcher.back_offs,
        "pause_seconds": fetcher.pause, "addresses_requested": fetcher.requested,
        "address_rule": "Only the resolver address of a proposition, its page and its chapters (?ch=N) are requested.",
        "what_is_read": "A sending on consultation is read only where a full date stands beside it. A sending stated "
                        "with a year only, or without a date, is not read. The passage kept is a short quotation.",
        "licence": LICENCE,
        "outputs": {"proposition_consultation_statements.jsonl": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    (out / "proposition_consultation_statements.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_feed(out: Path, get: report.Get = report.http_get, retrieved_at: str | None = None,
             robots: Callable[[str], tuple[int | None, bytes]] = report.robots_get) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    if reason := feed.closed_by(*robots(feed.ROBOTS), agent=report.AGENT):
        raise report.SourceError(f"the feed was not asked for: {reason}")
    body = get(feed.URL)
    if body is None:
        raise report.SourceError(f"{feed.URL} does not exist")
    provenance = {"source": "regjeringen.no", "source_url": feed.URL, "retrieved_at": retrieved_at, "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"]}
    try:
        records = feed.build(body, provenance)
    except feed.FeedError as error:
        raise report.SourceError(f"the feed could not be read: {error}") from error
    failures = ["duplicate_ids"] if len({r["id"] for r in records}) != len(records) else []
    written = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    out.mkdir(parents=True, exist_ok=True)
    (out / "consultation_feed.jsonl").write_bytes(written)
    manifest = {
        "connector": "regjeringen", "connector_version": __version__, "retrieved_at": retrieved_at, "source_url": feed.URL, "requests": 2,
        "consultations": len(records), "newest": records[0]["published"], "oldest": records[-1]["published"], "without_a_summary": sum(r["summary"] is None for r in records),
        "what_is_not_here": "the deadline, the ministry as a field, the documents and the responses: the feed has none of them",
        "licence": LICENCE, "outputs": {"consultation_feed.jsonl": {"sha256": hashlib.sha256(written).hexdigest(), "bytes": len(written)}},
        "failures": failures, "ok": not failures,
    }
    (out / "consultation_feed.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_fetch_list(out: Path, get: report.Get = report.http_get, robots: Callable[[str], tuple[int | None, bytes]] = report.robots_get) -> dict:
    """The site's list of all consultations as a file, by a program, the day the site allows it. robots.txt is read first."""
    if reason := feed.closed_by(*robots(feed.ROBOTS), agent=report.AGENT, address=consultations.URL):
        raise report.SourceError(f"the list was not asked for: {reason}")
    body = get(consultations.URL)
    if body is None:
        raise report.SourceError(f"{consultations.URL} does not exist")
    try:
        rows = consultations.rows(body)
    except consultations.FileError as error:
        raise report.SourceError(f"what came is not the list: {error}") from error
    if not rows:
        raise report.SourceError("the list has no rows")
    day = datetime.now(ZoneInfo("Europe/Oslo")).date().isoformat()
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{day}.csv").write_bytes(body)
    return {"file": str(out / f"{day}.csv"), "rows": len(rows), "requests": 2, "ok": True}


LIST_DAYS_BACK = 365
# Consultations whose title names a private person. They are left out whole (AGENTS.md, rule 3), by the number of their page.
NAMES_A_PERSON = frozenset({"3164414"})


def run_saved_list(out: Path, saved: Path, saved_on: str) -> dict:
    """The consultations of the last year and later, from the site's own list as a person saved it. No request is made."""
    day = date.fromisoformat(saved_on)
    if day > datetime.now(timezone.utc).date() + timedelta(days=1):   # Norway is ahead of UTC
        raise ValueError(f"--saved-on {saved_on} is in the future")
    body = saved.read_bytes()
    provenance = {"source": "regjeringen.no", "source_url": consultations.URL, "retrieved_at": day.isoformat(), "retrieved_by": "a person, in a browser",
                  "source_sha256": hashlib.sha256(body).hexdigest(), "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"]}
    try:
        read, problems = consultations.build(body, provenance)
    except consultations.FileError as error:
        raise report.SourceError(f"{saved.name} is not the list from regjeringen.no: {error}") from error
    first = (day - timedelta(days=LIST_DAYS_BACK)).isoformat()
    without_a_date = [r["id"] for r in read if r["sent"] is None]
    kept = [r for r in read if r["page_id"] not in NAMES_A_PERSON and r["sent"] is not None and max(r["sent"], r["deadline"] or "") >= first]
    records = [{"type": "ministry_consultation", "id": r["id"], "page_id": r["page_id"], "url": r["url"], "title": r["title"], "summary": None,
                "published": r["sent"], "ministry": r["ministry_as_named_today"] or None, "deadline": r["deadline"],
                "status_as_written": r["status_as_written"] or None, "list_saved": day.isoformat(), "provenance": provenance}
               for r in sorted(kept, key=lambda r: (r["sent"], int(r["page_id"])), reverse=True)]
    failures = [name for name, failed in (("no_rows", not records), ("rows_not_read", problems),
                                          ("duplicate_ids", len({r["id"] for r in read}) != len(read)),
                                          ("sent_after_the_list_was_saved", any(r["published"] > day.isoformat() for r in records))) if failed]
    written = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    out.mkdir(parents=True, exist_ok=True)
    (out / "consultation_list.jsonl").write_bytes(written)
    manifest = {
        "connector": "regjeringen", "connector_version": __version__, "source_url": consultations.URL, "requests": 0, "saved_on": day.isoformat(),
        "source_sha256": provenance["source_sha256"], "rows_in_the_list": len(read), "kept_from": first, "consultations": len(records),
        "deadline_on_or_after_the_day_saved": sum((r["deadline"] or "") >= day.isoformat() for r in records),
        "without_a_deadline": sum(r["deadline"] is None for r in records), "left_out_without_a_date_sent": without_a_date,
        "left_out_because_the_title_names_a_private_person": sum(r["page_id"] in NAMES_A_PERSON for r in read), "problems": problems,
        "licence": LICENCE, "outputs": {"consultation_list.jsonl": {"sha256": hashlib.sha256(written).hexdigest(), "bytes": len(written)}},
        "failures": failures, "ok": not failures,
    }
    (out / "consultation_list.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="regjeringen", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("requests", help="the report on requests presented in one session")
    one.add_argument("session", help="the session the report was presented in, for example 2026-2027")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--url", help="front page of the report on regjeringen.no, when the session is not a known one")
    one.add_argument("--name", help="for example 'Meld. St. 4 (2026–2027)'")
    one.add_argument("--retrieved-at")
    two = commands.add_parser("consultations", help="the list of all ministry consultations since 2009")
    two.add_argument("--out", type=Path, required=True)
    two.add_argument("--retrieved-at")
    three = commands.add_parser("consultation-pages", help="the pages of consultations in the index: references, links, response counts")
    three.add_argument("--index", type=Path, required=True, help="consultations.jsonl from the consultations command")
    three.add_argument("--cache", type=Path, required=True, help="a folder outside the repository for the fetched pages")
    three.add_argument("--out", type=Path, required=True)
    three.add_argument("--year", type=int, help="only consultations sent in this year")
    three.add_argument("--limit", type=int, help="only the newest N of those chosen")
    three.add_argument("--page-id", action="append", help="only this page id; can be given more than once")
    three.add_argument("--retrieved-at")
    four = commands.add_parser("proposition-statements", help="what propositions say about the consultations behind them")
    four.add_argument("--cases", type=Path, action="append", default=[], help="stortinget_law_cases_{session}.jsonl; can be given more than once")
    four.add_argument("--case-id", action="append", help="only this Stortinget case; can be given more than once")
    four.add_argument("--proposition-id", action="append", help="a proposition by its regjeringen.no id (PRP…)")
    four.add_argument("--cache", type=Path, required=True, help="a folder outside the repository for the fetched pages")
    four.add_argument("--out", type=Path, required=True)
    four.add_argument("--limit", type=int)
    four.add_argument("--retrieved-at")
    five = commands.add_parser("consultation-results", help="the weekly read: which finished consultations state a result, and what")
    five.add_argument("--state", type=Path, required=True, help="consultation_results.jsonl from the run before; need not exist")
    five.add_argument("--out", type=Path, required=True)
    five.add_argument("--since-year", type=int, required=True, help="only consultations sent in this year or later")
    five.add_argument("--budget", type=int, default=150, help="at most this many pages in one run (150)")
    five.add_argument("--reread-days", type=int, default=180, help="a page that stated no result is read again after this many days (180)")
    five.add_argument("--retrieved-at")
    six = commands.add_parser("consultation-feed", help="the 100 newest consultations, from the site's RSS feed")
    six.add_argument("--out", type=Path, required=True)
    six.add_argument("--retrieved-at")
    seven = commands.add_parser("saved-list", help="the list of consultations, from a file a person saved in a browser")
    seven.add_argument("file", type=Path)
    seven.add_argument("--saved-on", required=True, help="the day the file was saved, YYYY-MM-DD")
    seven.add_argument("--out", type=Path, required=True)
    nine = commands.add_parser("circulars", help="the ministries' circulars, only where regjeringen.no lets this client in; it stops at the first refusal")
    nine.add_argument("--out", type=Path, required=True, help="a folder outside the repository; it keeps what earlier runs read")
    nine.add_argument("--id", action="append", default=[], help="only this document, as id3198347; can be given more than once")
    nine.add_argument("--most", type=int, default=50, help="at most this many documents in one run (50)")
    eight = commands.add_parser("fetch-list", help="ask for that list, only when the site's robots.txt answers and allows it")
    eight.add_argument("--out", type=Path, required=True, help="the folder the file is put in, named by the day")
    args = parser.parse_args(argv)
    try:
        if args.command == "proposition-statements":
            if not args.cases and not args.proposition_id:
                parser.error("give --cases or --proposition-id")
            manifest = run_propositions(args.out, args.cases, args.cache, args.case_id, args.proposition_id, args.limit, retrieved_at=args.retrieved_at)
        elif args.command == "consultation-results":
            if args.budget < 0 or args.reread_days < 1:
                parser.error("--budget must be 0 or more and --reread-days 1 or more")
            manifest = run_results(args.out, args.state, args.since_year, args.budget, args.reread_days, retrieved_at=args.retrieved_at)
        elif args.command == "consultation-pages":
            manifest = run_pages(args.out, args.index, args.cache, args.year, args.limit, args.page_id, retrieved_at=args.retrieved_at)
        elif args.command == "consultation-feed":
            manifest = run_feed(args.out, retrieved_at=args.retrieved_at)
        elif args.command == "circulars":
            for key in args.id:
                circulars.checked_id(key)   # before anything is asked for
            if args.most < 1:
                raise ValueError(f"--most is at least 1, got {args.most}")
            manifest = circulars.run(args.out, circulars.Site(), datetime.now(ZoneInfo("Europe/Oslo")).date().isoformat(), names_a_person, args.most, args.id)
            if manifest["stopped"]:
                print(json.dumps(manifest, ensure_ascii=False, indent=2))
                return 2
        elif args.command == "fetch-list":
            manifest = run_fetch_list(args.out)
        elif args.command == "saved-list":
            manifest = run_saved_list(args.out, args.file, args.saved_on)
        elif args.command == "consultations":
            manifest = run_consultations(args.out, retrieved_at=args.retrieved_at)
        else:
            manifest = run(args.out, args.session, args.url, args.name, retrieved_at=args.retrieved_at)
    except ValueError as error:
        parser.error(str(error))
    except (report.SourceError, circulars.Stop, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("licence", "chapters", "notes", "addresses_requested")}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
