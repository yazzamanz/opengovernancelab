"""Region codes with the dates they were valid, from SSB Klass (issue #5).

Kommune and fylke codes changed in 2020 and 2024, and KOSTRA tables keep the old codes. So a region is written
down once per period in which Klass gives it one code and one name:

* ``region_period`` records, id ``region:{klass}:{code}@{valid_from}``, from Klass's own list of codes over the
  whole history of the classification;
* ``region_change`` records, one per row of Klass's list of changes: the code and name before, the code and
  name after, and the date. ``old_region`` is the period the old code had the day before and ``new_region`` the
  period the new code has on the day; either is null when Klass has no such period. A merger gives several rows with the same new code; a split gives several with the
  same old code. Nothing is worked out from the names.

Klass starts a new period when a kommune changes its name, so a code can have several periods.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Any, Callable

from public_services.http import SourceError, get_json

from .klass import BASE
from .pxweb import codes as table_codes
from .pxweb import metadata_url

Get = Callable[[str], Any]
CLASSIFICATIONS = {131: "kommune", 104: "fylke", 127: "fylkeskommune", 103: "bydel"}
FIRST_DAY = "1838-01-01"  # the first day Klass has kommuner for
UNSPECIFIED_NAME = "Uoppgitt"  # a code in the classification that is not a place
CHECK_DATES = ("2019-06-01", "2020-06-01", "2024-06-01", "2026-06-01")
KOSTRA_TABLE, KOSTRA_REGION = "12367", "KOKkommuneregion0000"


def region_id(klass: int, code: str, valid_from: str) -> str:
    return f"region:{klass}:{code}@{valid_from}"


def _next_day(day: str) -> str:
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def periods(klass: int, to: str, get: Get = get_json) -> list[dict[str, Any]]:
    """Every period Klass has for the classification, up to and including ``to``."""
    end = _next_day(to)
    rows = get(f"{BASE}/classifications/{klass}/codes.json?from={FIRST_DAY}&to={end}").get("codes", [])
    out = []
    for row in rows:
        start, stop = row.get("validFromInRequestedRange"), row.get("validToInRequestedRange")
        if not start or not stop:
            raise SourceError(f"Klass {klass}: code {row.get('code')} has no validity period")
        out.append({
            "id": region_id(klass, row["code"], start), "type": "region_period", "klass": klass, "level": CLASSIFICATIONS[klass],
            "code": row["code"], "name": row["name"], "valid_from": start,
            # Klass gives the first day the code is no longer valid. A period that runs to the end of what was asked for is still open.
            "valid_to": None if stop >= end else stop,
            "valid_from_is_first_day_in_klass": start == FIRST_DAY,
            "unspecified": row["name"] == UNSPECIFIED_NAME,
        })
    return sorted(out, key=lambda r: (r["code"], r["valid_from"]))


def valid_on(records: list[dict[str, Any]], day: str) -> list[dict[str, Any]]:
    return [r for r in records if r["valid_from"] <= day and (r["valid_to"] is None or day < r["valid_to"])]


# Klass has no table of changes between some old versions (fylkeskommune 1972 to 2003), and then answers 404 for the
# whole span. Only on that answer is the list asked for from a later day, and the manifest says from which. Any
# other failure, a timeout among them, stops the run: a list that starts in 2003 because the network failed would
# look like a complete one.
CHANGES_FROM = (FIRST_DAY, "2003-01-01")
NOT_FOUND = "HTTP 404"


def changes(klass: int, to: str, records: list[dict[str, Any]], get: Get = get_json, start: str = FIRST_DAY) -> list[dict[str, Any]]:
    """Klass's own list of changes from ``start``, each tied to the period before and the period after."""
    rows = get(f"{BASE}/classifications/{klass}/changes.json?from={start}&to={_next_day(to)}").get("codeChanges", [])
    by_code: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        by_code.setdefault(record["code"], []).append(record)

    def on(code: str, day: str) -> str | None:
        found = valid_on(by_code.get(code, []), day)
        return found[0]["id"] if len(found) == 1 else None

    out = []
    for row in rows:
        day = row["changeOccurred"]
        before = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
        out.append({
            "type": "region_change", "klass": klass, "level": CLASSIFICATIONS[klass], "change_date": day,
            "kind": "name" if row["oldCode"] == row["newCode"] else "code",
            "old_code": row["oldCode"], "old_name": row["oldName"], "new_code": row["newCode"], "new_name": row["newName"],
            # the period the old code had the day before, and the period the new code has on the day
            "old_region": on(row["oldCode"], before), "new_region": on(row["newCode"], day),
        })
    out.sort(key=lambda r: (r["change_date"], r["old_code"], r["new_code"]))
    for number, record in enumerate(out):
        record["id"] = f"region_change:{record['klass']}:{record['old_code']}>{record['new_code']}@{record['change_date']}"
    if len({r["id"] for r in out}) != len(out):
        raise SourceError(f"Klass {klass}: the same change is listed twice")
    return out


def build(to: str, get: Get = get_json, klasses: tuple[int, ...] = tuple(CLASSIFICATIONS), check_dates: tuple[str, ...] = CHECK_DATES,
          kostra: bool = True) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """All periods and changes, and the facts the hard checks rest on."""
    all_periods: list[dict[str, Any]] = []
    all_changes: list[dict[str, Any]] = []
    facts: dict[str, Any] = {"classifications": {}}
    for klass in klasses:
        records = periods(klass, to, get)
        moved, covered_from, refused = None, None, []
        for start in CHANGES_FROM:
            try:
                moved, covered_from = changes(klass, to, records, get, start), start
                break
            except SourceError as error:
                if NOT_FOUND not in str(error):
                    raise
                refused.append({"from": start, "answer": str(error)[:200]})
        if moved is None:
            raise SourceError(f"Klass {klass}: no list of changes from any of {CHANGES_FROM}")
        counts, differ = {}, []
        for day in (d for d in check_dates if d <= to):
            ours = {r["code"] for r in valid_on(records, day)}
            theirs = {c["code"] for c in get(f"{BASE}/classifications/{klass}/codesAt.json?date={day}").get("codes", [])}
            counts[day] = len([r for r in valid_on(records, day) if not r["unspecified"]])
            if ours != theirs:
                differ.append({"date": day, "only_in_periods": sorted(ours - theirs), "only_in_codes_at": sorted(theirs - ours)})
        first, last = (min((d for d in check_dates if d <= to), default=None), max((d for d in check_dates if d <= to), default=None))
        gone = sorted({r["code"] for r in valid_on(records, first)} - {r["code"] for r in valid_on(records, last)}) if first and last else []
        with_change = {c["old_code"] for c in moved if c["kind"] == "code"}
        facts["classifications"][str(klass)] = {
            "level": CLASSIFICATIONS[klass], "periods": len(records), "codes": len({r["code"] for r in records}),
            "open_periods": sum(r["valid_to"] is None for r in records), "changes": len(moved),
            "changes_cover_from": covered_from, "changes_refused_from": refused,
            "changes_by_kind": dict(Counter(c["kind"] for c in moved)),
            "changes_without_a_period_before": sum(c["old_region"] is None for c in moved),
            "changes_without_a_period_after": sum(c["new_region"] is None for c in moved),
            "regions_on": counts, "differs_from_codes_at": differ,
            "codes_gone_between_first_and_last_check_date": len(gone),
            "codes_gone_without_a_change_row": [code for code in gone if code not in with_change],
        }
        all_periods += records
        all_changes += moved
    if kostra and 131 in klasses:
        table = get(metadata_url(KOSTRA_TABLE))
        codes = [code for code in table_codes(table, KOSTRA_REGION) if len(code) == 4 and code.isdigit()]
        known = {r["code"] for r in all_periods if r["klass"] == 131}
        facts["kostra_table"] = {"table": KOSTRA_TABLE, "four_digit_region_codes": len(codes),
                                 "with_a_kommune_period": sum(code in known for code in codes),
                                 "not_a_kommune_code_in_klass": sorted(code for code in codes if code not in known)}
    return all_periods, all_changes, facts
