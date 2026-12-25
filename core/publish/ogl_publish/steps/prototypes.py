"""Demos AI agents have built of services, each with what the agent met on the way (issue #638).

A demo is a folder of plain files beside the portal (``demo/<slug>/``), with invented cases and a band that says so. What this
step takes is a line of kind ``service_prototype`` in the drafts: which service, when and from what it was built, how many of
the test cases it passed the first time and passes now, what was missing, and what a professional must settle. The export stops
when the folder a line names is not there (``export``); ``tests/test_demos.py`` runs each demo's test cases and holds ``now`` to them.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from datetime import date
from typing import Any

from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of

KIND = "service_prototype"
MARKING = "service prototypes: every row is unreviewed and says which model wrote it and when"
PATH = re.compile(r"demo/[a-z0-9]+(?:-[a-z0-9]+)*/")
BUILT_FROM = ("build_basis", "law_and_guides")

PROTOTYPE = Table(
    name=KIND, sources=(INPUT,),
    description="A demo of a service, built by a language model, with invented cases. Not reviewed by anyone, and not a service anyone can use.",
    key=("id",), indexes=(("service_type_id",),),
    columns=(
        Column("id", nullable=False), Column("service_type_id", nullable=False),
        Column("path", nullable=False, description="the demo's folder on the portal's site: demo/{slug}/"), Column("title_nb", nullable=False),
        Column("first_built_on", nullable=False, description="the day the first version was built (YYYY-MM-DD)"),
        Column("built_from", nullable=False, description="build_basis (the service's build basis alone) or law_and_guides"),
        Column("first_run", "json", nullable=False, description="how the first version did: passed, of (test cases) and gaps (how many the agent reported); null where nobody counted"),
        Column("now", "json", nullable=False, description="the test cases it passes now: passed, of, and the day they were run (on)"),
        Column("gaps_nb", "json", nullable=False, description="what the agent found missing, in short Norwegian sentences"),
        Column("open_nb", "json", nullable=False, description="what a professional must settle, in short Norwegian sentences"),
        Column("written_on", nullable=False), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
TABLES = (PROTOTYPE,)


def _day(value: Any) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def _count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def shape_faults(line: Mapping[str, Any]) -> list[str]:
    """The fields of a line that are not as the contract has them."""
    first, now = line.get("first_run"), line.get("now")
    said = lambda value: isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value)  # noqa: E731
    good = {
        "title_nb": isinstance(line.get("title_nb"), str) and bool(line["title_nb"].strip()), "first_built_on": _day(line.get("first_built_on")),
        "built_from": line.get("built_from") in BUILT_FROM, "gaps_nb": said(line.get("gaps_nb")), "open_nb": said(line.get("open_nb")),
        "first_run": isinstance(first, Mapping) and set(first) == {"passed", "of", "gaps"} and all(v is None or _count(v) for v in first.values()),
        "now": isinstance(now, Mapping) and set(now) == {"passed", "of", "on"} and _count(now["passed"]) and _count(now["of"]) and _day(now["on"]),
    }
    return [name for name, ok in good.items() if not ok]


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = drafts_of(build, KIND)
    if not lines:
        return
    build.check_none(MARKING, [line.get("id") for line in lines if marking_faults(line)])
    build.check_none("service prototypes: every line has the fields of the contract", [(line.get("id"), faults) for line in lines if (faults := shape_faults(line))])
    build.check_none("service prototypes: every path is a folder under demo/ with a plain name", [line.get("id") for line in lines if not PATH.fullmatch(str(line.get("path")))])
    build.check_none("service prototypes: no demo is there twice", [k for name in ("id", "path") for k, n in Counter(line.get(name) for line in lines).items() if n > 1])
    types = {r["id"] for r in build.rows("service_type")} if "service_type" in build.tables else set()
    build.check_none("service prototypes: every demo is of a service type of this build", [line.get("id") for line in lines if line.get("service_type") not in types])
    build.check_none("service prototypes: no demo passes more test cases than there are",
                     [line["id"] for line in lines if not shape_faults(line) for run in (line["first_run"], line["now"]) if None not in (run["passed"], run["of"]) and run["passed"] > run["of"]])
    names = [c.name for c in PROTOTYPE.columns if c.name != "service_type_id"]
    build.add(replace(PROTOTYPE, sources=sources_of(build, PROTOTYPE, KIND)), [{"service_type_id": line.get("service_type"), **{n: line.get(n) for n in names}} for line in lines])
    build.notes[KIND] = {"demos": len(lines), "reviewed": 0}
