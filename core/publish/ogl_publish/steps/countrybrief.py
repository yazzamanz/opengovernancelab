"""The summary of the whole country a model has written for Stortinget, let into the build only through the gate the kommuner's briefs go through.

The input is the build's file of drafts (``--model-drafts``): the line of kind ``country_brief``. Its figures are those of
``ogl_publish.country``, the very ones the page shows, so the text and the tables under it cannot say two things.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..build import Build
from ..country import country_of
from ..countrybrief import KIND, CountryFigures
from ..kommunebrief import fact_ids
from ..tables import Table
from .kommunebrief import BRIEF_COLUMNS, FIGURES, let_in
from .modeltext import INPUT, drafts_of

COUNTRY_BRIEF = Table(
    name=KIND, sources=(INPUT, "law_graph", "kommune_service_costs"),
    description="What is going on in the whole country, for Stortinget: rules on kommuner, their economy and what comes. Written by a language model from the figures of this build and named outside sources. Not reviewed by anyone.",
    key=("region_code",), columns=BRIEF_COLUMNS)
TABLES = (COUNTRY_BRIEF,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    held = all(t in build.tables for t in (*FIGURES, "duty_candidate"))
    figures = CountryFigures(country_of(lambda name: build.rows(name) if name in build.tables else None)) if held else None
    let_in(build, COUNTRY_BRIEF, "country brief", figures)
    if figures:   # so that the next build can say which figure moved when the summary goes out (scripts/decision_sheets.py)
        build.notes[KIND]["figures"] = {n: f.value for b in drafts_of(build, KIND) for n in fact_ids(b) if n not in b["facts"] and (f := figures.of(n))}
