"""How people say they are doing, from SSB's survey of the quality of life, and which ministry a model thinks each measure lies near (issue #1276).

What they are: ``ogl_publish.qualityoflife``. SSB's figures travel in the same file as the ministries' (``ssb_pxweb state-services``). A file from
before SSB was asked for them has none, and then the pages have none. The ties come with the drafts and are let in only when they are marked.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import ministry as ministry_figures
from .. import qualityoflife as own
from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of
from .ministries import SSB

MARKING = "quality ties: every row carries generated_by, review_status unreviewed and the AI mark"

QUALITY = Table(
    name=own.TABLE, sources=(SSB,), key=("measure", "group", "year"), indexes=(("group", "year"),),
    description="How people of 18 and over say they are doing: SSB's share with a low score, its mean and the number who answered, for one measure, group and year. Never for a kommune.",
    columns=(
        Column("measure", nullable=False, description="one of ogl_publish.qualityoflife.MEASURES"), Column("topic", nullable=False, description="SSB's topic: tilfredshet, mening or ensomhet"),
        Column("division", nullable=False, description="how SSB splits the people who answered; hele is everyone"), Column("group", nullable=False, description="one of ogl_publish.qualityoflife.GROUPS"),
        Column("year", "integer", nullable=False), Column("low", "real", description="per cent with a low score; for ensomhet, per cent much bothered by loneliness; null when SSB has none"),
        Column("mean", "real", description="the mean on SSB's scale from 0 to 10; null for ensomhet and when SSB has none"), Column("answered", "integer", description="how many answered, as SSB gives it"),
        Column("marks", "json", nullable=False, description="SSB's mark for each of low, mean and answered it left without a figure"),
        Column("ssb_measure", description="SSB's own name of the measure"), Column("ssb_group", description="SSB's own name of the group"), Column("ssb_low", description="SSB's own name of the share"),
        Column("ssb_mean", description="SSB's own name of the mean; null for ensomhet"), Column("table", nullable=False, description="SSB's table"),
        Column("url", nullable=False, description="the table's page at SSB"), Column("data_url", nullable=False, description="what the build asked SSB for"), Column("read_on", nullable=False, description="the day SSB was asked"),
    ))
QUALITY_TIE = Table(
    name=own.TIE, sources=(INPUT,), key=("id",), indexes=(("ministry",),),
    description="A measure of the quality of life a language model thinks lies near a ministry's field, with the groups to look at and why. A proposal, not a finding, and not reviewed by anyone.",
    columns=(
        Column("id", nullable=False), Column("ministry", nullable=False), Column("measure", nullable=False), Column("groups", "json", nullable=False, description="groups of the survey to show beside everyone"),
        Column("why", nullable=False, description="the model's reason, in words with no figure"), Column("written_on", nullable=False, description="the day the model wrote it (YYYY-MM-DD)"),
        Column("generated_by", "json", nullable=False, description="model and version"), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="the words that stand beside it wherever it is shown: AI, model, date, not validated"),
    ))
TABLES = (QUALITY, QUALITY_TIE)


def records_of(build: Build) -> list[dict[str, Any]]:
    if SSB not in {i.name for i in build.inputs}:
        return []
    return [json.loads(line) for line in Path(build.input(SSB).path).read_text("utf-8").splitlines() if f'"type": "{own.RECORD}"' in line]


def run(build: Build, options: Mapping[str, Any]) -> None:
    rows = own.rows_of(records_of(build))
    ties = drafts_of(build, own.TIE)
    if not rows and not ties:
        return
    shown: dict[str, int] = {}
    if rows:
        build.check_none("quality of life: every figure is a measure and group of SSB's survey, never a kommune, and a share has the number who answered", own.faults(rows))
        build.add(QUALITY, [{k: v for k, v in r.items()} for r in rows])
        shown[own.TABLE] = len(rows)
    refused = []
    if ties:
        build.check_none(f"{own.TIE}: every line names its model and version, its day and review_status unreviewed", [(t.get("id"), f) for t in ties if (f := marking_faults(t))])
        build.check_none(f"{own.TIE}: no measure is tied to one ministry twice", [k for k, n in Counter((t.get("ministry"), t.get("measure")) for t in ties).items() if n > 1])
        let_in = []
        for tie in ties:
            if marking_faults(tie):
                continue
            if reasons := own.check_tie(tie, ministry_figures.MINISTRIES):
                refused.append({"id": tie["id"], "reasons": reasons})
            else:
                let_in.append(own.tie_row(tie))
        build.add(replace(QUALITY_TIE, sources=sources_of(build, QUALITY_TIE, own.TIE)), let_in)
        build.check_none(MARKING, [r["id"] for r in build.rows(own.TIE) if not own.marked(r)])   # what was written is read again
        shown[own.TIE] = len(let_in)
    build.notes[own.TABLE] = {"shown": shown, "refused": sorted(refused, key=lambda r: r["id"]), "reviewed": 0,
                              "years": sorted({r["year"] for r in rows}), "what_the_check_does_not_see": "whether a measure is the right one for a ministry, and what caused a difference between groups"}
