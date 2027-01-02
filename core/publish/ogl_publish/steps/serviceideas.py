"""Ideas for giving a service in another way, let into the build only through ``ogl_publish.serviceideas`` (issue #160)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..modeltext import Sources, marking_faults
from ..serviceideas import KIND, check, marked
from ..tables import Column, Table
from .modeltext import EDITED_ON, INPUT, drafts_of, sources_of

MARKING = "service ideas: every row carries generated_by, review_status unreviewed and the AI mark"

SERVICE_IDEA = Table(
    name=KIND, sources=(INPUT, "law_graph"),
    description="A way to give a service to more people with the same people at work, written by a language model from named sources. Not reviewed by anyone, and not ranked.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("areas", "json", nullable=False, description="the service areas it is for, or all for work every service has"),
        Column("way", nullable=False, description="digital, ai, own_tool, simpler, tasks, together or prevent"),
        Column("title", nullable=False), Column("gives", nullable=False, description="what speaks for it"), Column("costs", nullable=False, description="what speaks against it"),
        Column("law", "json", nullable=False, description="what sections open for it or limit it: claims with text and citations, as in model_text"),
        Column("needs_new_law", "boolean", nullable=False, description="the model says a law or regulation has to be changed first"),
        Column("examples", "json", nullable=False, description="who did it, what they did, what was measured (null: nothing found), and source with publisher, title, url and read_on"),
        Column("written_on", nullable=False, description="the day the model wrote it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
        EDITED_ON,
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="the words that stand beside it wherever it is shown: AI wrote it, model, date, not validated"),
    ))
TABLES = (SERVICE_IDEA,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    ideas = drafts_of(build, KIND)
    if not ideas:
        return
    sources = Sources.of(build.rows("document"), build.rows("section"))
    areas = {r["service_area_id"] for r in build.rows("service_area_link")} if "service_area_link" in build.tables else set()
    badly_marked = [(i.get("id"), faults) for i in ideas if (faults := marking_faults(i))]
    build.check_none("service ideas: every idea names its model and version, its day and review_status unreviewed", badly_marked)
    build.check_none("service ideas: no idea is there twice", [k for k, n in Counter(i.get("id") for i in ideas).items() if n > 1])
    rows, refused = {}, []
    for idea in ideas:
        if marking_faults(idea):
            continue
        row, reasons = check(idea, sources, areas)
        if row is None:
            refused.append({"id": idea["id"], "reasons": reasons})
        else:
            rows[row["id"]] = row
    build.add(replace(SERVICE_IDEA, sources=sources_of(build, SERVICE_IDEA, KIND)), list(rows.values()))
    build.check_none(MARKING, [r["id"] for r in rows.values() if not marked(r)])   # what was written is read again
    build.notes[KIND] = {
        "ideas": len(ideas), "shown": len(rows), "refused": sorted(refused, key=lambda r: r["id"]), "reviewed": 0,
        "what_the_gate_does_not_see": "whether a page says what the example says it does, whether what worked in one place works in another, whether the law allows it in the case at hand, and whether the idea is wise",
    }
