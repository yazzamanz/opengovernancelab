"""Work in a ministry and its agencies that automation and AI might ease (``ogl_publish.ministrywork``).

Two inputs meet here: the drafts of kind ``ministry_work`` (``--model-drafts``) and the figures and quotes in ``core/publish/sources/issue_facts.jsonl``. A row there says where
its words stand, and the build shows what ``scripts/fact_words.py`` found (``--fact-words``); a row that neither says so nor says why not stops the build (issue #1121). A piece of work whose figure or source does not hold is left out, and the notes say why.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from .. import factwords
from ..build import Build
from ..issuefacts import Facts, row_faults
from ..kommunebrief import marking_faults
from ..ministry import MINISTRIES
from ..ministrywork import KIND, TABLE, rows_of
from ..modeltext import REVIEW_STATUS, mark
from ..tables import Column, Table
from . import publishedguidance
from .kommunebrief import words_of
from .ministryissue import FACTS, unmatched
from .modeltext import INPUT, drafts_of

MINISTRY_WORK = Table(
    name=TABLE, sources=(INPUT, FACTS),
    description="Work in a ministry or an agency under it that automation and AI might ease. A language model picked it, wrote the text and set the assumption; what the work takes today is a source's figure. Not reviewed by anyone.",
    key=("ministry", "work"), indexes=(("ministry", "position"),),
    columns=(
        Column("ministry", nullable=False), Column("work", nullable=False, description="a short name, unique within the ministry"),
        Column("position", "integer", nullable=False, description="the order it was written in; no ranking"),
        Column("agency", nullable=False, description="who does the work"), Column("title", nullable=False), Column("what", nullable=False, description="what could be automated or eased"),
        Column("gives", nullable=False, description="what speaks for it"),
        Column("facts", "json", nullable=False, description="what the work takes today and what is known of it, each figure and quote with its source, as in the topics of ministry_issue"),
        Column("assumed", "json", nullable=False, description="shares, the per cent of the work the model assumed could be freed (low, mid, high), basis, why, and facts: the sources beside it, with SSB's calculated shares and what a year of work costs. The same on every row of a ministry"),
        Column("frees", "json", nullable=False, description="for each part of the work somebody has counted: today, and for each assumed share the full-time equivalents (fte) and what they are paid (worth, kroner), and for SSB's calculated share the full-time equivalents, worked out by the build. No saving in a budget. Empty where nobody has counted the work"),
        Column("human", nullable=False, description="what people must still do and answer for"), Column("against", nullable=False, description="what speaks against it"),
        Column("lacks", description="what was looked for and not found"),
        Column("written_on", nullable=False), Column("edited_on"), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"), Column("mark", nullable=False, description="the words that stand beside the text wherever it is shown"),
    ))
TABLES = (MINISTRY_WORK,)
MARKING = "ministry work: every row carries generated_by, review_status unreviewed and the AI mark"


def run(build: Build, options: Mapping[str, Any]) -> None:
    drafts = drafts_of(build, KIND)
    build.check_none("ministry work: every line names its model and version, its day and review_status unreviewed", [(d.get("ministry"), faults) for d in drafts if (faults := marking_faults(d))])
    build.check_none("ministry work: every line is of a ministry that is there today, and none has two", [m for m, n in Counter(d.get("ministry") for d in drafts).items() if n > 1 or m not in MINISTRIES])
    if FACTS not in {i.name for i in build.inputs}:
        build.notes[TABLE] = {"drafts": len(drafts), "shown": 0, "why": "the build lacks the figures and quotes it rests on"}
        return
    facts = publishedguidance.rows_of(build.input(FACTS).path)
    build.check_none("ministry work: every figure or quote has its source and address, and says where its words stand or why not", [f"{r['id']}: {fault}" for r in facts for fault in row_faults(r)])
    found = words_of(build)
    build.check_none("ministry work: every fragment a figure or quote looks for has fitted one place in its source at least once", unmatched(found, facts))
    rows, refused = rows_of([d for d in drafts if d.get("ministry") in MINISTRIES], Facts(facts, found))
    build.add(replace(MINISTRY_WORK, sources=(*MINISTRY_WORK.sources, factwords.INPUT)) if found.read else MINISTRY_WORK, rows)
    # Read again, apart from the code that let them in.
    build.check_none(MARKING, [r["work"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                              and r["mark"] == mark("proposal", r["generated_by"], r["written_on"], r["edited_on"]))])
    build.check_none("ministry work: time that could be freed stands with the share it rests on, and a row without it says why", [r["work"] for r in rows if not (r["frees"] or r["lacks"]) or any(x["share"] <= 0 or x["fte"] <= 0 for f in r["frees"] for x in (*f["assumed"].values(), f["calculated"]))])
    build.notes[TABLE] = {"drafts": len(drafts), "shown": len(rows), "with_a_figure": sum(bool(r["frees"]) for r in rows), "refused": refused, "words_gone_from_source": unmatched(found, facts, new=False), "reviewed": 0,
                          "what_the_gate_does_not_see": "whether the assumption is a fair one, whether SSB's share of one occupation holds for the others beside it, and whether freed time is used well"}
