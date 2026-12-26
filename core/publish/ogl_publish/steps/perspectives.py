"""The three perspectives of the Twin: SSB's figures, the laws under each theme and what a model makes of them, let in only through ``ogl_publish.perspectives``."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..groups import mark
from ..modeltext import marking_faults
from ..perspectives import BRIEF, FIGURE, FIGURES, SSB_RECORD, TIE, check_brief, check_tie, figure_rows, filled, marked
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of

SSB = "ssb_state_services"
MARKING_TIES = "perspective ties: every row carries generated_by, review_status unreviewed and the AI mark"
MARKING_BRIEFS = "perspective briefs: every row carries generated_by, review_status unreviewed and the AI mark"

_MARKS = (
    Column("written_on", nullable=False, description="the day the model wrote it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
    Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    Column("mark", nullable=False, description="the words that stand beside it wherever it is shown: AI, model, date, not validated"),
)
PERSPECTIVE_FIGURE = Table(
    name=FIGURE, sources=(SSB,), description="One of SSB's figures for the whole country, by year, under a theme of the three perspectives in the Twin.", key=("id",), indexes=(("theme", "position"),),
    columns=(
        Column("id", nullable=False), Column("theme", nullable=False, description="one of ogl_publish.perspectives.THEMES"), Column("position", "integer", nullable=False, description="0 for the figure in the picture"),
        Column("title", nullable=False), Column("unit", nullable=False, description="empty for a plain number"), Column("decimals", "integer", nullable=False), Column("note", description="what a reader needs to read the figure right"),
        Column("years", "json", nullable=False, description="year to figure, in the unit shown; a year SSB has none for is left out"), Column("projected", "json", nullable=False, description="the years SSB projects, in its main alternative"),
        Column("summed", "boolean", nullable=False, description="whether this project added or divided SSB's figures"), Column("table", nullable=False, description="SSB's table"),
        Column("url", nullable=False, description="the table's page at SSB"), Column("data_url", nullable=False, description="what the build asked SSB for"),
    ))
PERSPECTIVE_TIE = Table(
    name=TIE, sources=(INPUT, "law_graph"), description="A law a language model reads as carrying a theme, with words from one section. A choice, not a complete list, and not reviewed by anyone.", key=("id",), indexes=(("theme",),),
    columns=(
        Column("id", nullable=False), Column("about", nullable=False, description="the law (document)"), Column("theme", nullable=False), Column("section_id", nullable=False, description="the section the words stand in"),
        Column("quote", nullable=False, description="the words it rests on, looked up in the section"), *_MARKS,
    ))
PERSPECTIVE_BRIEF = Table(
    name=BRIEF, sources=(INPUT, SSB), description="What a language model makes of the figures of one perspective: what stands out, and what can be done. The build puts the figures in. Not reviewed by anyone.", key=("id",),
    columns=(
        Column("id", nullable=False), Column("perspective", nullable=False), Column("headline", nullable=False), Column("notice", "json", nullable=False, description="what stands out, in sentences"),
        Column("ways", "json", nullable=False, description="at least two proposals, each with what, gives (for) and costs (against)"), *_MARKS,
    ))
TABLES = (PERSPECTIVE_FIGURE, PERSPECTIVE_TIE, PERSPECTIVE_BRIEF)


def run(build: Build, options: Mapping[str, Any]) -> None:
    figures = _figures(build)
    ties, briefs = drafts_of(build, TIE), drafts_of(build, BRIEF)
    refused: list[dict[str, Any]] = []
    shown = {FIGURE: len(figures)}
    if ties:
        laws = {d["id"]: d for d in build.rows("document") if d["kind"] == "law"}
        wanted = {t.get("section_id") for t in ties}
        sections = {s["id"]: s for s in build.rows("section") if s["id"] in wanted}
        build.check_none("perspective ties: no tie is there twice", [k for k, n in Counter((t.get("about"), t.get("theme")) for t in ties).items() if n > 1])
        rows = _let_in(build, "perspective ties", ties, lambda t: check_tie(t, laws, sections), refused)
        build.add(replace(PERSPECTIVE_TIE, sources=sources_of(build, PERSPECTIVE_TIE, TIE)), [_row(t) for t in rows])
        build.check_none(MARKING_TIES, [r["id"] for r in build.rows(TIE) if not marked(r)])   # what was written is read again
        shown[TIE] = len(rows)
    if briefs and figures:
        build.check_none("perspective briefs: one for each perspective", [k for k, n in Counter(b.get("perspective") for b in briefs).items() if n > 1])
        rows = _let_in(build, "perspective briefs", briefs, lambda b: check_brief(b, figures), refused)
        put = lambda text: filled(text, figures)  # noqa: E731
        build.add(replace(PERSPECTIVE_BRIEF, sources=sources_of(build, PERSPECTIVE_BRIEF, BRIEF)),
                  [_row({k: b[k] for k in b if k not in ("read_with", "moved")} | {"headline": put(b["headline"]), "notice": [put(n) for n in b["notice"]], "ways": [{k: put(v) for k, v in w.items()} for w in b["ways"]]}) for b in rows])
        build.check_none(MARKING_BRIEFS, [r["id"] for r in build.rows(BRIEF) if not marked(r)])
        shown[BRIEF] = len(rows)
    if figures or ties or briefs:
        build.notes["perspectives"] = {
            "shown": shown, "figures_not_there": sorted(set(FIGURES) - set(figures)), "refused": sorted(refused, key=lambda r: r["id"]), "reviewed": 0,
            "what_the_check_does_not_see": "whether another law matters more to a theme, and whether what the model makes of the figures is right",
        }


def _figures(build: Build) -> dict[str, dict[str, Any]]:
    """The figures by id. A file from before SSB was asked for them has none, and then the page has none."""
    if SSB not in {i.name for i in build.inputs}:
        return {}
    records = [json.loads(line) for line in Path(build.input(SSB).path).read_text("utf-8").splitlines() if line.strip()]
    if not any(r["type"] == SSB_RECORD for r in records):
        return {}
    rows = figure_rows(records)
    build.add(PERSPECTIVE_FIGURE, rows)
    build.check_none("perspective figures: every figure is there", sorted(set(FIGURES) - {r["id"] for r in rows}))
    return {r["id"]: r for r in rows}


def _let_in(build: Build, what: str, lines: list[Any], check: Any, refused: list[dict[str, Any]]) -> list[dict[str, Any]]:
    build.check_none(f"{what}: every line names its model and version, its day and review_status unreviewed", [(line.get("id"), faults) for line in lines if (faults := marking_faults(line))])
    rows = []
    for line in lines:
        if marking_faults(line):
            continue
        if reasons := check(line):
            refused.append({"id": line["id"], "reasons": reasons})
        else:
            rows.append(line)
    return rows


def _row(line: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in line.items() if k != "kind"} | {"mark": mark(line["generated_by"], line["written_on"])}
