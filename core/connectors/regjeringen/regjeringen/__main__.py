"""Command line entry.

    python -m regjeringen requests 2026-2027 --out data/derived/regjeringen

Reads the report on requests that was presented in that session (it covers the
session before, and older requests the ministries still report on). Writes
``government_follow_up_{session}.jsonl`` and ``government_follow_up_{session}.manifest.json``.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 the source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, report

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="regjeringen", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("requests", help="the report on requests presented in one session")
    one.add_argument("session", help="the session the report was presented in, for example 2026-2027")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--url", help="front page of the report on regjeringen.no, when the session is not a known one")
    one.add_argument("--name", help="for example 'Meld. St. 4 (2026–2027)'")
    one.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run(args.out, args.session, args.url, args.name, retrieved_at=args.retrieved_at)
    except ValueError as error:
        parser.error(str(error))
    except (report.SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("licence", "chapters")}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
