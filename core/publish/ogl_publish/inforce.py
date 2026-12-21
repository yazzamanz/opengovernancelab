"""Whether a law or regulation was in force on the day of the pack, read from Lovdata's own field (issue #255).

Lovdata's packs of current law hold laws that Stortinget has passed and that are not yet in force: the forvaltningslov
of 2025 says "Kongen bestemmer" and nothing else. The field ``dd.dateInForce`` ("I kraft fra") is the only place the
packs say so. This module reads that field, as the law graph keeps it in ``date_in_force_raw``, against one date: the
day Lovdata made the pack. Nothing is looked up elsewhere and no date is made up.

On the packs of 19 December 2026 the 766 laws give these shapes: one date (525), several dates (103), dates and
"Kongen bestemmer" (63), "Kongen bestemmer" alone (24), no field (27), and a tail of prose ("Ikkje i kraft",
"Inntektsåret 1998", "2018-01-01 – 2027-12-31"). Read against that day: 616 in force, 12 in part, 65 open,
45 not in force and 28 not read; of 5,307 regulations 4,810, 24, 20, 162 and 291.

The states:

- ``in_force``: every date the field gives is on or before the day, and it says nothing is left for someone to decide.
- ``in_force_in_part``: one date is on or before the day and another is after it. Some part is not in force yet; which
  part the field does not say.
- ``in_force_open``: dates on or before the day, none after, and the field also says the King or the ministry decides
  ("Kongen bestemmer", "departementet bestemmer"). The data does not say whether every part has been set in force.
- ``not_in_force``: no date on or before the day, and the field says nothing else than dates after it and who decides
  ("2027-01-01", "Kongen bestemmer", "2027-01-01, Kongen bestemmer"), or it says "Ikke/Ikkje i kraft".
- ``not_read``: no field, or no date on or before the day and other words beside them ("Inntektsåret 1998",
  "Budsjettåret 2026, departementet bestemmer", "Når endringer i overenskomst trer i kraft"). A year in words may well
  be in force; nothing is said of these.

What is not a date of entry into force: a date after a dash is the end of a temporary law ("2018-01-01 – 2027-12-31");
a date after "med virkning fra" is the date an act has effect from, often back in time. Both are left out.
"""

from __future__ import annotations

import re
from typing import Any

STATES = ("in_force", "in_force_in_part", "in_force_open", "not_in_force", "not_read")
NOT_SETTLED = ("in_force_in_part", "in_force_open", "not_in_force")  # the states a page must say in words

_DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_UNTIL = re.compile(r"\s+[–—-]\s+[^,]*")  # "2018-01-01 – 2027-12-31": the second date is the end, not a start
_EFFECT_FROM = re.compile(r",?\s*med virkning fr[aå][^,]*", re.IGNORECASE)
_DECIDES = re.compile(r"\b(?:kongen|departementet)\s+(?:bestemmer|fastset(?:ter)?)\b", re.IGNORECASE)
_NOT_IN_FORCE = re.compile(r"\bikk(?:e|je)\s+i\s+kraft\b", re.IGNORECASE)


def read(raw: str | None, as_of: str | None) -> dict[str, Any]:
    """The state of one document on the day ``as_of`` (YYYY-MM-DD), with the earliest date ahead of it.

    ``as_of`` missing gives ``state: None``: a date cannot be read against no day.
    """
    out: dict[str, Any] = {"state": None, "next": None}
    if not as_of:
        return out
    text = (raw or "").strip()
    starts = _EFFECT_FROM.sub("", _UNTIL.sub("", text))
    dates = _DATE.findall(starts)
    past = [d for d in dates if d <= as_of]
    ahead = sorted(d for d in dates if d > as_of)
    decides = bool(_DECIDES.search(text))
    out["next"] = ahead[0] if ahead else None
    if _NOT_IN_FORCE.search(text) and not past:
        out["state"] = "not_in_force"
    elif past:
        out["state"] = "in_force_in_part" if ahead else "in_force_open" if decides else "in_force"
    elif (ahead or decides) and not re.sub(r"[\s,.;]+", "", _DECIDES.sub("", _DATE.sub("", starts))):
        out["state"] = "not_in_force"
    else:
        out["state"] = "not_read"
    return out
