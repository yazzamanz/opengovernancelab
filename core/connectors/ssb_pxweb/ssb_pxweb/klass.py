"""Kommune codes from SSB Klass (classification 131) for one date."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable

from public_services.http import SourceError, get_json

BASE = "https://data.ssb.no/api/klass/v1"
KOMMUNE = 131
UNKNOWN = "9999"  # "Uoppgitt": a code in the classification, not a kommune

Get = Callable[[str], Any]


def codes_at_url(on: str, klass: int = KOMMUNE) -> str:
    return f"{BASE}/classifications/{klass}/codesAt.json?date={on}"


def codes_range_url(on: str, klass: int = KOMMUNE) -> str:
    day_after = (date.fromisoformat(on) + timedelta(days=1)).isoformat()
    return f"{BASE}/classifications/{klass}/codes.json?from=1838-01-01&to={day_after}"


def kommuner_at(on: str, get: Get = get_json) -> list[dict[str, str]]:
    """Kommuner valid on ``on`` (YYYY-MM-DD): code, name and the date this code-and-name pair became valid.

    Klass starts a new validity period when a kommune changes name, so
    ``valid_from`` is the start of the current name, not of the code.
    """
    current = {c["code"]: c["name"] for c in get(codes_at_url(on)).get("codes", []) if c["code"] != UNKNOWN}
    started: dict[str, str] = {}
    for row in get(codes_range_url(on)).get("codes", []):
        start, end = row.get("validFromInRequestedRange"), row.get("validToInRequestedRange")
        if row["code"] in current and start and start <= on and (not end or on < end):
            started[row["code"]] = start
    missing = sorted(set(current) - set(started))
    if missing:
        raise SourceError(f"Klass {KOMMUNE}: no validity period on {on} for {', '.join(missing[:5])}")
    return [{"code": code, "name": current[code], "valid_from": started[code]} for code in sorted(current)]
