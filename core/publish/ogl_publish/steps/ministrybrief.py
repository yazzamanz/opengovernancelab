"""The summaries of the ministries a model has written, let into the build only through the gate the kommuner's briefs go through (issue #634).

The input is the build's file of drafts (``--model-drafts``): the lines of kind ``ministry_brief``. Their figures are those of ``ogl_publish.ministry``, the
very ones the page shows, so the text and the tables under it cannot say two things.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .. import ministry
from ..build import Build
from ..ministrybrief import FEWEST_IDEAS, KIND, MORE, MinistryFigures
from ..tables import Column, Table
from .kommunebrief import BRIEF_COLUMNS, let_in
from .modeltext import INPUT

MINISTRY_BRIEF = Table(
    name=KIND, sources=(INPUT, "state_budget", "ssb_state_services", "storting_audits"),
    description="What is going on in one ministry's services, what Riksrevisjonen asks it to improve, and ways to do it better. Written by a language model from the figures of this build and named outside sources. Not reviewed by anyone.",
    key=("ministry",), columns=(Column("ministry", nullable=False), *(c for c in BRIEF_COLUMNS if c.name != "region_code"),
                                Column("edited_on", description="null, or the day AI changed the text after it was written (YYYY-MM-DD); the mark says it too"),
                                Column("ideas", "json", nullable=False, description="title, what, gives, needs and facts of each way to use AI, digital tools or simpler rules; every one is a proposal")))
TABLES = (MINISTRY_BRIEF,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    held = all(t in build.tables for t in ministry.TABLES)
    let_in(build, MINISTRY_BRIEF, "ministry brief", MinistryFigures(lambda name: build.rows(name) if name in build.tables else None) if held else None, MORE)
    if held:
        rows = build.rows(KIND)
        build.check_none("ministry brief: it is of a ministry that is there today, and has at least two ideas", [r["ministry"] for r in rows if r["ministry"] not in ministry.MINISTRIES or len(r["ideas"]) < FEWEST_IDEAS])
