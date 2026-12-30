"""The users of eleven public services by age, what one costs, and the hours worked in the country, as tables (issue #933). How they are reckoned: ``ogl_publish.serviceuse``.

A figure SSB no longer has leaves these tables out and says so in the build's notes; it never stops the rest of the portal.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .. import serviceuse
from ..build import Build
from ..tables import Column, Table
from .ministries import SSB

SERVICE_USE = Table(
    name=serviceuse.USERS, sources=(SSB,), description="How many used a public service, in each of SSB's own age groups, in the newest year SSB has for all of them.", key=("service", "age_from"),
    columns=(Column("service", nullable=False), Column("age_from", "integer", nullable=False), Column("age_to", "integer", description="null: and older"), Column("users", "integer", nullable=False), Column("year", "integer", nullable=False),
             Column("reckoned", "boolean", nullable=False, description="true for a group that is the difference between two of SSB's"), Column("links", "json", nullable=False, description="words, url and data_url: SSB's table and the extract that was read")))
SERVICE_COST = Table(
    name=serviceuse.COST, sources=(SSB,), description="What a public service cost in all, and for one user: SSB's sum divided by SSB's number of users in the same year. An average, at the prices of that year.", key=("service",),
    columns=(Column("service", nullable=False), Column("ordinal", "integer", nullable=False), Column("provider", nullable=False, description="who gives the service by law: kommune, fylkeskommune or stat"), Column("title", nullable=False), Column("one", nullable=False, description="what one user is called"), Column("many", nullable=False), Column("what", nullable=False, description="what is counted"),
             Column("note", description="what a reader must know about the number"), Column("kroner", "integer", nullable=False), Column("year", "integer", nullable=False), Column("users_that_year", "integer", nullable=False), Column("kroner_for_one", "integer", nullable=False), Column("links", "json", nullable=False)))
WORK_HOURS = Table(
    name=serviceuse.HOURS, sources=(SSB,), description="Hours worked in Norway by what the work is for, since 1970. SSB's industries, put together by this project.", key=("group", "year"),
    columns=(Column("group", nullable=False), Column("ordinal", "integer", nullable=False), Column("year", "integer", nullable=False), Column("title", nullable=False), Column("what", nullable=False), Column("million_hours", "real", nullable=False),
             Column("hours_a_week", "real", nullable=False, description="for each resident: the hours of the year divided by the mean of the residents at its start and its end, and by 52")))
TYPES = ("service_use", "service_cost", "industry_hours", "residents_by_year")


def run(build: Build, options: Mapping[str, Any]) -> None:
    marks = tuple(f'"type": "{t}"' for t in TYPES)
    records = [json.loads(line) for line in Path(build.input(SSB).path).read_text("utf-8").splitlines() if any(m in line for m in marks)]
    if not records:   # a file from before these figures were read
        return
    try:
        (users, cost), hours = serviceuse.rows(records), serviceuse.hour_rows(records)
    except serviceuse.Missing as missing:
        build.notes["service_use"] = {"made": False, "missing": str(missing)}
        return
    build.add(SERVICE_USE, users)
    build.add(SERVICE_COST, cost)
    build.add(WORK_HOURS, hours)
    build.check_none("service use: no service has fewer than one user, or a cost of nothing", [c["service"] for c in cost if c["users_that_year"] < 1 or c["kroner"] <= 0] + [f"{u['service']} {u['age_from']}" for u in users if u["users"] < 0])
    build.check_none("service use: the age groups of a service follow each other and never overlap", [
        f"{a['service']} {a['age_from']}" for a, b in zip(users, users[1:]) if a["service"] == b["service"] and (a["age_to"] is None or a["age_to"] >= b["age_from"])])
    build.check_none("service use: every service says who gives it: the kommune, the fylkeskommune or the state", [c["service"] for c in cost if c["provider"] not in serviceuse.PROVIDERS])
    build.check_none("service use: no group of industries has less than no hours", [f"{h['group']} {h['year']}" for h in hours if h["million_hours"] < 0])
    build.notes["service_use"] = {"made": True, "services": len(cost), "use_years": sorted({u["year"] for u in users}), "cost_years": sorted({c["year"] for c in cost}), "hours": [min(h["year"] for h in hours), max(h["year"] for h in hours)]}
