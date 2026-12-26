"""The kommuner's coming political meetings, and what the council is to decide or has just decided (issue #822).

The input is ``outlook_meetings.json`` from ``python -m kommune_outlook meetings``: the calendars that 59 kommuner publish on their own sites
in a form a program may read. The connector keeps only titles that point to no person, property, application or complaint, and counts the
rest. **This step looks again, with checks of its own,** and the build stops if something shaped like that has come through (AGENTS.md rule 3).

A kommune with no row is one whose calendar no program can read, or that has nothing coming. It is never one that holds no meetings.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "kommune_meetings"
TYPE = "kommune_meetings"
SOURCE = "kommune_own_sites"
KINDS = ("coming", "held")
COUNCIL = re.compile(r"kommunestyre|heradsstyre|bystyre|formannskap", re.I)
# Two words with a capital in a row, a property's number, a street and its number, an e-mail address, a long number.
POINTS_TO_SOMEONE = re.compile(r"\b[A-ZÆØÅ][\w'’-]+\s+(?:[A-ZÆØÅ]\.\s*)*[A-ZÆØÅ][\w'’-]+|\b(?:gnr|bnr|gbnr)\b|(?:vegen|veien|gata|gate|vei|veg)\s+\d|@|\d{6}|\b(?:søknad|klage|dispensasjon)\b")

KOMMUNE_MEETING = Table(
    name="kommune_meeting", sources=(INPUT,), key=("region_code", "ordinal"), indexes=(("region_code",),),
    description="A coming political meeting in a kommune, or the newest one its kommunestyre or formannskap has held, from the kommune's own site. Only for kommuner whose calendar a program may read.",
    columns=(
        Column("region_code", nullable=False), Column("ordinal", "integer", nullable=False, description="coming meetings by day, then the one that was held"),
        Column("kind", nullable=False, description="coming or held, on the day the calendar was read"), Column("body", nullable=False, description="who meets, in the kommune's own words"),
        Column("held_on", nullable=False, description="the day of the meeting (YYYY-MM-DD)"), Column("starts_at", description="HH:MM, when the calendar has it"),
        Column("url", nullable=False, description="this meeting on the kommune's own site"),
        Column("matters_listed", "integer", nullable=False, description="how many matters the agenda had; 0 when none was published"),
        Column("matters", "json", nullable=False, description="titles from the agenda of a kommunestyre or formannskap that a program let through as pointing to no person or property; never the whole agenda unless it says so by its number"),
        Column("read_on", nullable=False, description="the day the calendar was read"),
    ))
TABLES = (KOMMUNE_MEETING,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    whole = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    build.check("kommune meetings: the connector's own checks passed", whole["ok"], "; ".join(whole["failures"]))
    known, ordinal, rows = {r["region_code"] for r in build.rows("kommune_population")}, Counter(), []
    for row in whole["rows"]:
        if row["region_code"] in known:
            rows.append({**row, "ordinal": ordinal[row["region_code"]], "read_on": whole["retrieved_at"][:10]})
            ordinal[row["region_code"]] += 1
    build.check_none("kommune meetings: nothing points to a person or a property", [f"{r['region_code']} {r['held_on']}" for r in rows if any(POINTS_TO_SOMEONE.search(t) for t in (r["body"], *r["matters"]))])
    build.check_none("kommune meetings: only a kommunestyre or formannskap has titles, and never more than the agenda",
                     [f"{r['region_code']} {r['held_on']}" for r in rows if (r["matters"] and not COUNCIL.search(r["body"])) or len(r["matters"]) > r["matters_listed"]])
    build.check_none("kommune meetings: every meeting has a kind, a day and an address on the web",
                     [f"{r['region_code']} {r['held_on']}" for r in rows if r["kind"] not in KINDS or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["held_on"]) or not r["url"].startswith("https://")])
    build.add(KOMMUNE_MEETING, rows)
    build.notes["kommune_meetings"] = {"kommuner": len(ordinal), "coming": sum(r["kind"] == "coming" for r in rows), "titles": sum(len(r["matters"]) for r in rows),
                                       "matters_in_the_agendas": sum(r["matters_listed"] for r in rows), "asked": whole["notes"]["asked"], "missed": sorted(whole["notes"]["missed"])}
