"""Lovtidend's decrees on entry into force, set beside the laws Lovdata's field does not say are wholly in force (issue #283).

``document.in_force_state`` is read from one field in the pack of current laws (issue #255), and that field can lag: on
19 December 2026 LOV-2026-12-18-91 said "Kongen bestemmer" while FOR-2026-12-18-2989, announced the same day, set parts
of it in force from 1 January 2027. The connector ``lovtidend in-force`` reads those decrees. This step gives one row
for each law that is ``not_in_force`` or ``in_force_in_part`` and has a decree, with the decrees and what their dates
say on the day of the pack. ``in_force_state`` itself is not changed: a reader sees both statements and where each is from.

**What the dates say** (``state``), for a law the field calls ``not_in_force``:

- ``set``: a decree has a date on or before the day of the pack. The law, or a part of it, is in force by that decree.
- ``ahead``: the decrees' dates are all after that day.
- null: no date to go by, or the law is ``in_force_in_part`` and the field has already said the most a decree can.

**A decree on an earlier decree** (kind ``change``: put off, withdrawn, corrected) unsettles those before it, and its own
date is often the day of that decision and not of entry into force (FOR-2013-12-13-1449, "Utsatt ikrafttredelse av …",
has 2013-12-13). So neither its dates nor those of the decrees before it are used, only those of later decrees. All of
them are still listed. The error is on the side of keeping the field's word and not calling a law in force.

**Never "the whole law".** A decree's title may lack "Delt" and still set only a part in force (FOR-2019-06-21-785), so
``in_part`` false means only that no title or condition says a part. Which sections are meant is not read.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Mapping
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .origin import COVERS, _lines, records_sha256  # noqa: F401  (the checksum of a Lovtidend file: without the night it was fetched)

INPUT = "in_force_decrees"
# On 19 December 2026 the two packs gave 2,136 decrees.
FEWEST_DECREES = 1_800
READ_FOR = ("not_in_force", "in_force_in_part")

IN_FORCE_DECREE = Table(
    name="in_force_decree", sources=(INPUT,),
    description="A law Lovdata's field does not say is wholly in force, with the decrees in Norsk Lovtidend that set it or parts of it in force.",
    key=("document_id",),
    columns=(
        Column("document_id", nullable=False, description="the law, a document of this build that is not_in_force or in_force_in_part"),
        Column("state", description="set (a decree's date is on or before in_force_as_of), ahead (all dates are after it), or null; only for a law that is not_in_force"),
        Column("date", description="with set: the first date on or before that day; with ahead: the first date after it"),
        Column("in_part", "boolean", nullable=False, description="whether a decree used for state says it is for a part, or has a condition; false does not say the whole law is meant"),
        Column("decrees", "json", nullable=False, description="every decree found for the law, oldest first: {id, legacy_id, title, kind, published, date_in_force_raw, dates}"),
    ))

TABLES = (IN_FORCE_DECREE,)


def read(decrees: list[Mapping[str, Any]], as_of: str) -> dict[str, Any]:
    """What a law's decrees, oldest first, say on the day ``as_of``: ``state``, ``date`` and ``in_part``."""
    last_change = max((i for i, d in enumerate(decrees) if d["kind"] == "change"), default=-1)
    used = [d for d in decrees[last_change + 1:] if d["dates"]]
    past = [d for d in used if d["dates"][0] <= as_of]
    if past:
        # A part when any of them says so, or when a date is still ahead.
        return {"state": "set", "date": min(d["dates"][0] for d in past), "in_part": any(d["in_part"] for d in used) or any(d["dates"][-1] > as_of for d in used)}
    if used:
        return {"state": "ahead", "date": min(d["dates"][0] for d in used), "in_part": any(d["in_part"] for d in used)}
    return {"state": None, "date": None, "in_part": any(d["in_part"] for d in decrees)}


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = _lines(build.input(INPUT).path)
    by_law: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        for law in record["laws"]:
            by_law[law].append(record)
    rows = []
    for document in build.rows("document"):
        decrees = sorted(by_law.get(document["id"], ()), key=lambda r: (r["published"] or r["id"].split(":", 1)[1], r["id"]))
        if not decrees or document["in_force_state"] not in READ_FOR:
            continue
        said = read(decrees, document["in_force_as_of"])
        if document["in_force_state"] != "not_in_force":
            said.update(state=None, date=None)
        rows.append({"document_id": document["id"], **said,
                     "decrees": [{"id": r["decree"], **{k: r[k] for k in ("legacy_id", "title", "kind", "published", "date_in_force_raw", "dates")}} for r in decrees]})
    build.add(IN_FORCE_DECREE, rows)
    newest = max((r["published"][:10] for r in records if r.get("published")), default=None)
    if newest:
        build.state(INPUT, as_of=newest)

    build.check("in-force decrees: the packs of Lovtidend were read whole", len(records) >= options.get("fewest_in_force_decrees", FEWEST_DECREES),
                f"{len(records)} decrees; at least {options.get('fewest_in_force_decrees', FEWEST_DECREES)}")
    build.check_none("in-force decrees: no decree is there twice", [k for k, n in Counter(r["id"] for r in records).items() if n > 1])
    build.check_none("in-force decrees: every date is a day, and the dates stand in order",
                     [r["id"] for r in records if r["dates"] != sorted(r["dates"]) or not all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) for d in r["dates"])])
    raw = {d["id"]: d for d in build.rows("document")}
    build.notes["in_force_decrees"] = {
        "decrees_read": len(records), "newest": newest, "laws_with_a_decree_beside_the_field": len(rows),
        "set_in_force_by_a_decree_the_field_lacks": sorted(r["document_id"] for r in rows if r["state"] == "set"),
        "date_ahead_the_field_lacks": sorted(r["document_id"] for r in rows if r["state"] == "ahead" and not raw[r["document_id"]]["in_force_next"]),
        "what_is_not_here": "which sections a decree sets in force; decrees on regulations; decrees whose title names the law without date and number",
    }
