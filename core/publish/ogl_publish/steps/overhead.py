"""What the public sector spends by kind, what its pay goes to, and administration in six services (issue #1088): see ``ogl_publish.overhead``."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..modeltext import REVIEW_STATUS, marking_faults
from ..overhead import ALL, GROUPS, KIND, LOCAL, OCCUPATION, RECORD, SERVICE, SERVICES, SPENDING, STATE, UNKNOWN, groups_of, mark, occupation_rows, service_rows, spending_rows, year_of
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of

SSB = "ssb_state_services"
MARKING = "occupations: every row carries generated_by, review_status unreviewed and the AI mark"
MOST_UNSORTED = 0.02   # of the pay: more than this in occupations nobody has sorted, and the picture would mislead

_SSB_AT = (Column("table", nullable=False, description="SSB's table"), Column("url", nullable=False, description="the table's page at SSB"), Column("data_url", nullable=False, description="what the build asked SSB for"))
PUBLIC_SPENDING = Table(
    name=SPENDING, sources=(SSB,), description="What the public sector spends in one year, by kind. The kinds but total and to_local add up to total.", key=("id",),
    columns=(
        Column("id", nullable=False), Column("who", nullable=False, description="all, state (with the hospitals) or local (kommuner and fylkeskommuner). What the state gives the kommuner is in state and not in all"),
        Column("kind", nullable=False, description="total, one of ogl_publish.overhead.KINDS, or to_local: the part of sent_on that goes from the state to the kommuner and fylkeskommuner"),
        Column("year", nullable=False), Column("million_kroner", "integer", nullable=False), Column("million_hours", "real", description="hours worked; only on wages"),
        Column("codes", "json", nullable=False, description="SSB's codes that were added; one with minus was taken away"), *_SSB_AT,
    ))
OCCUPATION_GROUP = Table(
    name=OCCUPATION, sources=(INPUT, SSB), description="An occupation in the public sector, with the group a language model put it in and its part of the wages and hours. The sorting is not reviewed by anyone.", key=("id",),
    columns=(
        Column("id", nullable=False, description="SSB's code for the occupation (STYRK-08)"), Column("title", nullable=False, description="SSB's name for it"),
        Column("group_id", nullable=False, description="one of ogl_publish.overhead.GROUPS; ukjent where the occupation is not known or not sorted"),
        *(Column(f"{who}_{name}", kind, nullable=False, description=words + (" in the state with the hospitals" if who == STATE else " in kommuner and fylkeskommuner")) for who in (STATE, LOCAL) for name, kind, words in (
            ("full_time", "real", "full-time equivalents, as SSB counts them"), ("million_kroner", "real", "its part of the wages: full-time equivalents times average pay, set to SSB's sum"),
            ("million_hours", "real", "its part of the hours: by full-time equivalents, set to SSB's sum"))),
        Column("written_on", nullable=False, description="the day the model sorted it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"), Column("mark", nullable=False, description="the words that stand beside the sorting wherever it is shown"),
    ))
SERVICE_ADMINISTRATION = Table(
    name=SERVICE, sources=(SSB,), description="How many of the staff of a service do administration, by the roles SSB counts there. The services count in different ways and are not to be compared or added.", key=("id",),
    columns=(
        Column("id", nullable=False), Column("title", nullable=False), Column("year", nullable=False), Column("full_time", "real", nullable=False, description="full-time equivalents in all"),
        Column("administration", "real", nullable=False, description="full-time equivalents in the roles counted"), Column("counted", "json", nullable=False, description="SSB's names for the roles counted; this project's choice"),
        Column("note", description="what a reader needs to read the share right"), *_SSB_AT, Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row"),
    ))
TABLES = (PUBLIC_SPENDING, OCCUPATION_GROUP, SERVICE_ADMINISTRATION)


def run(build: Build, options: Mapping[str, Any]) -> None:
    drafts = drafts_of(build, KIND)
    build.check_none("occupations: every line names its model and version, its day and review_status unreviewed", [(d.get("id"), faults) for d in drafts if (faults := marking_faults(d))])
    build.check_none("occupations: every line names a group there is", [d["id"] for d in drafts if d.get("group_id") not in GROUPS])
    build.check_none("occupations: no occupation is sorted twice", [code for code, n in Counter(d.get("code") for d in drafts).items() if n > 1])
    records = _records(build)
    year = year_of(records)
    sorted_in = {d["code"]: d for d in drafts if not marking_faults(d) and d.get("group_id") in GROUPS}
    if not year or not sorted_in:   # SSB's figures or the sorting is not there: the page says it has no picture
        return
    spending, services = spending_rows(records, year), service_rows(records)
    any_draft = next(iter(sorted_in.values()))
    occupations = []
    for row in occupation_rows(records, sorted_in, year):
        by = sorted_in.get(row["id"], any_draft)
        occupations.append({**row, "written_on": by["written_on"], "generated_by": by["generated_by"], "review_status": by["review_status"], "mark": mark(by["generated_by"], by["written_on"])})
    build.add(PUBLIC_SPENDING, spending)
    build.add(replace(OCCUPATION_GROUP, sources=sources_of(build, OCCUPATION_GROUP, KIND)), occupations)
    build.add(SERVICE_ADMINISTRATION, services)
    build.check_none(MARKING, [r["id"] for r in build.rows(OCCUPATION) if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS and r["mark"] == mark(r["generated_by"], r["written_on"]))])
    of = {(r["who"], r["kind"]): r["million_kroner"] for r in spending}
    apart = {who: of.get((who, "total"), 0) - sum(v for (w, kind), v in of.items() if w == who and kind not in ("total", "to_local")) for who in (ALL, STATE, LOCAL)}
    build.check_none("public spending: the kinds add up to SSB's total", [f"{who}: {n} million kroner apart" for who, n in apart.items() if abs(n) > 5])
    work = groups_of(occupations)
    build.check_none("public work: the groups of occupations add up to the wages in SSB's accounts",
                     [who for who in (STATE, LOCAL) if abs(sum(g["million_kroner"] for g in work[who].values()) - of.get((who, "wages"), 0)) > 0.002 * of.get((who, "wages"), 1)])
    unsorted = sum(work[who][UNKNOWN]["million_kroner"] for who in (STATE, LOCAL)) / max(1, of.get((ALL, "wages"), 1))
    build.check("public work: hardly any of the pay is in occupations nobody has sorted", unsorted <= MOST_UNSORTED, f"{unsorted:.1%} of the pay")
    build.check_none("services: administration is a part of the staff", [r["id"] for r in services if not 0 < r["administration"] < r["full_time"]])
    build.notes["overhead"] = {
        "year": year, "occupations": len(occupations), "not_sorted": sorted(r["id"] for r in occupations if r["id"] not in sorted_in), "services_without_figures": sorted(set(SERVICES) - {r["id"] for r in services}), "reviewed": 0,
        "administration_million_kroner": round(sum(work[who][g]["million_kroner"] for who in (STATE, LOCAL) for g, (_, admin) in GROUPS.items() if admin)),
        "what_the_check_does_not_see": "whether an occupation is in the right group, and paperwork done by those who work with people",
    }


def _records(build: Build) -> list[dict[str, Any]]:
    if SSB not in {i.name for i in build.inputs}:
        return []
    return [r for line in Path(build.input(SSB).path).read_text("utf-8").splitlines() if f'"{RECORD}"' in line and (r := json.loads(line))["type"] == RECORD]
