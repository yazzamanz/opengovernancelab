"""Which sections a choice in the simulator touches (the owner, 26 December 2026: "integrate it with lovlab to make it possible to explore scenarios and what laws and regulations must change").

The choices are the simulator's own, in ``core/publish/sources/scenario_choices.json``: the id, the range and what it is today. Which sections a choice
touches is an AI model's reading, as lines of kind ``scenario_law`` in the files given with ``--model-drafts``, and how: the law must change
(``change``), it may have to, depending on how the choice is carried out (``may_change``), it can be done under the law as it stands (``today``), the Storting decides it each year (``yearly``), or an international agreement binds
it (``treaty``). Nobody has reviewed them. Each rests on words in the section, and the build looks those up: a tie whose words are gone, or whose section
is not in force, is left out and noted. **What the check cannot see**: whether the words mean what the model took them to mean.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..modeltext import REVIEW_STATUS, marking_faults
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of
from .moreduties import _spaces

KIND = "scenario_law"
CHOICES = "scenario_choices"
FILE = Path(__file__).resolve().parents[2] / "sources" / "scenario_choices.json"
SOURCE = "this project's choices in the simulator"
ATTRIBUTION = "Valgene er prosjektets egne."
FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "world", "choice", "direction", "law_group", "section_id", "quote", "why"}
MARKING = "scenario laws: every tie names the model that made it, is unreviewed and says why"
WORLDS, GROUPS, DIRECTIONS = ("n", "k"), ("change", "may_change", "today", "yearly", "treaty"), ("up", "down")
SHOWN = (None, "percent", "from_today")   # how the page writes a value: as it stands, a share times 100, or the difference from today
GOALS = ("needs", "resources", "environment", "trade", "value", "tools")   # the last serves all five

CHOICE = Table(
    name="scenario_choice", sources=(CHOICES,),
    description="A choice in the simulator, for the country (n) or for a kommune (k).",
    key=("world", "choice"),
    columns=(
        Column("world", nullable=False, description="n for Norway, k for a kommune"), Column("choice", nullable=False), Column("ordinal", "integer", nullable=False),
        Column("title", nullable=False, description="in Norwegian"), Column("unit", description="in Norwegian; empty for a choice that is only on or off"),
        Column("goal", description="one of the owner's five goals, or tools for what serves all of them: " + ", ".join(GOALS)),
        Column("shown", description="percent: a share, written times 100; from_today: the difference from today; empty: as it stands"),
        Column("today", "real", nullable=False, description="where the simulator starts: a premise of its own, not a measured figure"), Column("least", "real", nullable=False), Column("most", "real", nullable=False),
        Column("course", "json", description="today's course for each term, when it changes by itself; empty when it stays as it is today"),
    ))
LAW = Table(
    name=KIND, sources=(INPUT, "law_graph"),
    description="A section that a choice in the simulator touches, and how. An AI model's ties, unreviewed.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("world", nullable=False), Column("choice", nullable=False), Column("ordinal", "integer", nullable=False),
        Column("direction", nullable=False, description="up or down: which way from today the tie is for"),
        Column("law_group", nullable=False, description="change, may_change, today, yearly or treaty"),
        Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("quote", nullable=False, description="the words of the section it rests on, as they stand in this build"),
        Column("why", nullable=False, description="in Norwegian"),
        Column("written_on", nullable=False, description="the day the model made it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="the words that stand beside it wherever it is shown: AI made it, model, date, not validated"),
    ))
TABLES = (CHOICE, LAW)


def mark(line: Mapping[str, Any]) -> str:
    return f"Lest av KI ({line['generated_by']['model']} {line['generated_by']['version']}, {line['written_on']}). Ikke validert."


def made_wrong(line: Mapping[str, Any], known: set[tuple[str, str]]) -> list[str]:
    """What is wrong with how a line is marked and made. One such line stops the build."""
    faults = marking_faults(line)
    if set(line) != FIELDS:
        return [*faults, "fields"]
    return faults + [name for name, wrong in (("why", not line["why"]), ("quote", not str(line["quote"] or "").strip()), ("law_group", line["law_group"] not in GROUPS), ("direction", line["direction"] not in DIRECTIONS),
                                              ("choice", (line["world"], line["choice"]) not in known)) if wrong]


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = drafts_of(build, KIND)
    if not lines:
        return
    choices = [{**c, "ordinal": i} for i, c in enumerate(json.loads(Path(build.input(CHOICES).path).read_text("utf-8"))["choices"])]
    known = {(c["world"], c["choice"]) for c in choices}
    build.check_none("scenario laws: a choice has a range that holds what it is today", [c["choice"] for c in choices if c["world"] not in WORLDS or c["shown"] not in SHOWN or c["goal"] not in (None, *GOALS) or not c["least"] <= c["today"] <= c["most"]])
    build.check_none("scenario laws: every line is marked and made as it must be", [(line.get("id"), faults) for line in lines if (faults := made_wrong(line, known))])
    build.check_none("scenario laws: no tie is there twice", [i for i, n in Counter(line.get("id") for line in lines).items() if n > 1])
    sections = {s["id"]: s for s in build.rows("section") if s["status"] == "in_force"}
    rows, left_out = [], []
    for i, line in enumerate(lines):
        if made_wrong(line, known):
            continue
        section = sections.get(line["section_id"])
        if section is None or _spaces(line["quote"]) not in _spaces(section["text"] or ""):
            left_out.append({"id": line["id"], "reason": "section_not_in_force" if section is None else "words_not_there"})
        else:
            rows.append({k: v for k, v in line.items() if k != "kind"} | {"ordinal": i, "document_id": section["document_id"], "mark": mark(line)})
    build.add(CHOICE, choices)
    build.add(replace(LAW, sources=sources_of(build, LAW, KIND)), rows)
    build.check_none(MARKING, [r["id"] for r in rows if not (r["why"] and r["review_status"] == REVIEW_STATUS and r["mark"] == mark(r))])   # what was written is read again
    build.notes["scenario_laws"] = {"choices": len(choices), "ties": len(rows), "left_out": left_out, "reviewed": 0}
