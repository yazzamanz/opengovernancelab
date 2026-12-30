"""What has been proposed, asked for or adopted, and is not in force yet, for what a kommune must do; and what a kommune can answer (issue #1270).

Lines of kind ``coming_demand`` and ``coming_alternative`` in the files given with ``--model-drafts``. A language model read consultation papers, bills, the budget proposal and decisions of Stortinget.
Nobody has reviewed them. A line says how far it has come on the day it was read, and never that it will be so:

- ``adopted``: decided, not in force on that day, ``bill``: before Stortinget, ``consultation``: a paper has been out for comment, ``asked``: Stortinget has asked for it, ``signalled``: a ministry has said it is coming.

``effect`` has the four of ``state_demand`` and three more: ``may`` (the kommune can, and need not), ``possible`` (it is not settled what it would ask) and ``not_read`` (nobody here has read the paper, so nothing
is said about what it asks). Whether a deadline has passed is for the page to work out on the day it is read. A new service is new lines, and no code.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of
from .statedemands import AREAS, mark
from .statedemands import EFFECTS as DECIDED

KIND = "coming_demand"
ALTERNATIVE = "coming_alternative"
MARKING = "coming demands: every row says which model read it and when, and is unreviewed"
EFFECTS = (*DECIDED, "may", "possible", "not_read")
STAGES = ("adopted", "bill", "consultation", "asked", "signalled")
MARKS = {"id", "kind", "written_on", "generated_by", "checked_by", "review_status"}
FIELDS = {
    KIND: MARKS | {"area", "who", "effect", "stage", "stage_nb", "day", "label_nb", "law", "today_nb", "quote", "source", "url"},
    ALTERNATIVE: MARKS | {"area", "order", "title_nb", "for_nb", "against_nb", "rests_on"},
}
_MARKED = (
    Column("written_on", nullable=False), Column("generated_by", "json", nullable=False, description="model and version"), Column("checked_by", "json", description="the model that read it a second time; empty when none did"),
    Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"), Column("mark", nullable=False, description="the words that stand beside it wherever it is shown"),
)
COMING_DEMAND = Table(
    name=KIND, sources=(INPUT,),
    description="One thing proposed, asked for or adopted and not in force, that would change what a kommune must do, with the source's own words and how far it had come when it was read. Read by a language model; reviewed by nobody.",
    key=("id",), indexes=(("area",),),
    columns=(
        Column("id", nullable=False), Column("area", nullable=False), Column("falls_on", nullable=False, description="kommune, or both when it falls on the fylkeskommune too"),
        Column("effect", nullable=False, description=", ".join(EFFECTS)), Column("stage", nullable=False, description=", ".join(STAGES)), Column("stage_nb", nullable=False, description="how far it had come, in words"),
        Column("deadline", description="the last day to answer the consultation"), Column("force_from", description="the day it applies from, when that is decided"), Column("label_nb", nullable=False),
        Column("law", description="where it stands or would stand, as the source names it"), Column("today_nb", description="what applies today, written by a model"),
        Column("quote", description="the source's own words; empty only when the paper is not read"), Column("source_title", nullable=False), Column("url", nullable=False), *_MARKED,
    ))
COMING_ALTERNATIVE = Table(
    name=ALTERNATIVE, sources=(INPUT,),
    description="What a kommune can answer or do about coming demands in one area, with what speaks for and against it. A language model's proposal; reviewed by nobody.",
    key=("id",), indexes=(("area",),),
    columns=(
        Column("id", nullable=False), Column("area", nullable=False), Column("ordinal", "integer", nullable=False), Column("title_nb", nullable=False), Column("for_nb", nullable=False), Column("against_nb", nullable=False),
        Column("rests_on", "json", nullable=False, description="the coming demands it is about"), *_MARKED,
    ))
TABLES = (COMING_DEMAND, COMING_ALTERNATIVE)


def shape_faults(line: Mapping[str, Any]) -> list[str]:
    """The fields of a line that are not as the contract has them."""
    if extra := set(line) ^ FIELDS[line["kind"]]:
        return ["fields: " + ", ".join(sorted(extra))]
    said = lambda value: isinstance(value, str) and bool(value.strip())  # noqa: E731
    checked = line["checked_by"]
    good = {"area": line["area"] in AREAS, "checked_by": checked is None or (isinstance(checked, dict) and said(checked.get("model")) and said(checked.get("version")))}
    if line["kind"] == ALTERNATIVE:
        good |= {"words": all(said(line[k]) for k in ("title_nb", "for_nb", "against_nb")), "order": isinstance(line["order"], int), "rests_on": isinstance(line["rests_on"], list) and bool(line["rests_on"])}
    else:
        day = line["day"]
        kinds = {"adopted": ("from", None), "consultation": ("deadline", None)}.get(line["stage"], (None,))
        good |= {
            "words": all(said(line[k]) for k in ("stage_nb", "label_nb", "source")) and all(line[k] is None or said(line[k]) for k in ("law", "today_nb")),
            "who": line["who"] in ("kommune", "both"), "effect": line["effect"] in EFFECTS, "stage": line["stage"] in STAGES, "url": str(line["url"]).startswith("https://"),
            "quote": said(line["quote"]) or (line["quote"] is None and line["effect"] == "not_read"),
            "day": isinstance(day, dict) and set(day) == {"is", "on"} and day["is"] in kinds and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", day["on"] or "")) == (day["is"] is not None),
        }
    return [name for name, ok in good.items() if not ok]


def run(build: Build, options: Mapping[str, Any]) -> None:
    demands, alternatives = drafts_of(build, KIND), drafts_of(build, ALTERNATIVE)
    lines = [*demands, *alternatives]
    if not lines:
        return
    unmarked = [line.get("id") for line in lines if marking_faults(line)]
    wrong = [(line.get("id"), faults) for line in lines if (faults := shape_faults(line))]
    build.check_none(MARKING, unmarked)
    build.check_none("coming demands: every line has the fields of the contract", wrong)
    build.check_none("coming demands: no line is there twice", [k for k, n in Counter(line.get("id") for line in lines).items() if n > 1])
    if unmarked or wrong:
        return
    there = {line["id"]: line["area"] for line in demands}
    build.check_none("coming demands: every alternative rests on demands in its own area", [a["id"] for a in alternatives if {there.get(i) for i in a["rests_on"]} != {a["area"]}])
    marked = lambda line: {**{k: line[k] for k in ("id", "area", "written_on", "generated_by", "checked_by", "review_status")}, "mark": mark(line)}  # noqa: E731
    build.add(replace(COMING_DEMAND, sources=sources_of(build, COMING_DEMAND, KIND)), sorted((
        {**marked(r), **{k: r[k] for k in ("effect", "stage", "stage_nb", "label_nb", "law", "today_nb", "quote", "url")}, "falls_on": r["who"], "source_title": r["source"],
         "deadline": r["day"]["on"] if r["day"]["is"] == "deadline" else None, "force_from": r["day"]["on"] if r["day"]["is"] == "from" else None} for r in {r["id"]: r for r in demands}.values()), key=lambda r: r["id"]))
    build.add(replace(COMING_ALTERNATIVE, sources=sources_of(build, COMING_ALTERNATIVE, ALTERNATIVE)), sorted((
        {**marked(r), **{k: r[k] for k in ("title_nb", "for_nb", "against_nb", "rests_on")}, "ordinal": r["order"]} for r in {r["id"]: r for r in alternatives}.values()), key=lambda r: (r["area"], r["ordinal"])))
    build.notes["coming_demands"] = {"rows": len(there), "by_effect": dict(Counter(r["effect"] for r in demands)), "by_stage": dict(Counter(r["stage"] for r in demands)), "alternatives": len(alternatives)}
