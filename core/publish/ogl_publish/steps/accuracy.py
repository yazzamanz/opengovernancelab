"""How often the graph is right, counted on a drawn sample (issues #198 and #116).

The input is written by ``core/ontology/lab/run_graph_accuracy.py result`` from the count, the graph's answer and the
second reading that are kept beside it. The count was made once, on the packs and the code the note ``accuracy``
names. It is not made again each night, and the figures are about that graph and that sample.

**The count is an AI session's draft.** Every row is ``unreviewed``, and a hard check holds it there. A second check
counts the figures again from the rows, so that no figure stands without the rows it is counted from.

**No sentence a model wrote is in these tables.** The rows carry ``generated_by``, which ``modeltext.guard`` allows here
because every answer is one of a fixed list, and a hard check holds that. The reader's notes stay in the files beside
the count.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ogl_ontology.accuracy import LINK_OUTCOMES, SIDES, figures

from ..build import Build
from ..tables import Column, Table

INPUT = "graph_accuracy"
MARKING = "accuracy: every row is unreviewed and says who counted, with agent, model and date"  # modeltext.guard lets the tables through only when this check has passed
WHO = (Column("counted_by", nullable=False, description="who read the source and gave the answer"),
       Column("generated_by", "json", nullable=False, description="the agent and model that gave the answer, and the date"),
       Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"))

FIGURE = Table(
    name="accuracy_figure", sources=(INPUT,), key=("id",),
    description="One measured share: hits of so many judged, with Wilson's 95 per cent interval. Counted from the rows of the other accuracy tables.",
    columns=(
        Column("id", nullable=False), Column("value_case", nullable=False, description="UC1 (what refers to a section) or UC5 (legal bases services state)"),
        Column("measure", nullable=False, description="precision, found (the share of what is there that the graph has) or whole_statement"),
        Column("stage", nullable=False, description="first: as counted; second: after every difference was read again"),
        Column("hits", "integer", nullable=False), Column("of", "integer", nullable=False), Column("share", "real"),
        Column("low", "real"), Column("high", "real"), Column("unsure", "integer", nullable=False, description="left out of the share because the reader could not tell")))

SECTION = Table(
    name="accuracy_section", sources=(INPUT,), key=("id",), description="A section in the sample, with what the count and the graph found that refers to it.",
    columns=(
        Column("id", nullable=False), Column("document_id", nullable=False), Column("document_title", nullable=False), Column("number", nullable=False),
        Column("group", nullable=False, description="few, some or many: how many places the word search brought up"),
        Column("places_read", "integer", nullable=False), Column("both", "integer", nullable=False), Column("only_count", "integer", nullable=False),
        Column("only_graph", "integer", nullable=False), Column("unsure", "integer", nullable=False), *WHO))

REFERENCE = Table(
    name="accuracy_reference", sources=(INPUT,), key=("id",), indexes=(("section_id", "id"),),
    description="A reference to a section in the sample that the count, the graph or both have.",
    columns=(
        Column("id", nullable=False), Column("section_id", nullable=False), Column("document_id", nullable=False), Column("document_title", nullable=False),
        Column("place", nullable=False, description="the section's anchor in the source, header, or outside (text outside the document's sections)"),
        Column("found_by", nullable=False, description="both, count, graph or unsure"), Column("by_range", "boolean", nullable=False),
        Column("verdict", description="after the second reading: graph_missed, reader_wrong, graph_wrong, reader_missed or outside"),
        Column("cause", description="link_in_the_source or outside_sections, where the reason is known"), *WHO))

LINK = Table(
    name="accuracy_link", sources=(INPUT,), key=("id",), description="A legal basis a form states, as a reader reads it, and where it landed.",
    columns=(
        Column("id", nullable=False), Column("form", nullable=False), Column("reference_as_written"), Column("title_as_written"),
        Column("stated", nullable=False, description="section, sections, document or unsure"), Column("stated_document"), Column("stated_numbers", "json", nullable=False),
        Column("landed_document"), Column("landed_number"),
        Column("outcome", nullable=False, description="right, wrong, missed, right_document, not_in_the_packs or unsure"),
        Column("not_covered", "json", description="of several stated sections, those no link of the form lands on; empty where one or none is stated"), *WHO))

TABLES = (FIGURE, SECTION, REFERENCE, LINK)
FOUND_BY, CAUSES = ("both", "count", "graph", "unsure"), (None, "link_in_the_source", "outside_sections")
VERDICTS = (None, *SIDES["graph"], *SIDES["count"])
STATED = ("section", "sections", "document", "unsure")


def run(build: Build, options: Mapping[str, Any]) -> None:
    result = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    build.add(FIGURE, result["figures"])
    build.add(SECTION, result["sections"])
    without_notes = lambda rows: [{k: v for k, v in r.items() if k != "note"} for r in rows]  # noqa: E731
    build.add(REFERENCE, without_notes(result["references"]))
    build.add(LINK, without_notes(result["links"]))
    judged = [*result["sections"], *result["references"], *result["links"]]
    build.check("accuracy: every figure is the count of its rows", figures(result["references"], result["links"]) == result["figures"], f"{len(result['figures'])} figures")
    build.check_none(MARKING,
                     [r["id"] for r in judged if r["review_status"] != "unreviewed" or not r["counted_by"] or not all((r.get("generated_by") or {}).get(k) for k in ("agent", "model", "date"))])
    build.check_none("accuracy: every answer is one of the fixed lists, so no text a model wrote is here",
                     [r["id"] for r in result["references"] if r["found_by"] not in FOUND_BY or r["verdict"] not in VERDICTS or r["cause"] not in CAUSES]
                     + [r["id"] for r in result["links"] if r["outcome"] not in LINK_OUTCOMES or r["stated"] not in STATED])
    by_section = {s["id"]: Counter() for s in result["sections"]}
    for r in result["references"]:
        by_section.setdefault(r["section_id"], Counter())[r["found_by"]] += 1
    build.check_none("accuracy: every section's counts are the count of its rows",
                     [s["id"] for s in result["sections"] if (s["both"], s["only_count"], s["only_graph"], s["unsure"])
                      != tuple(by_section[s["id"]][k] for k in ("both", "count", "graph", "unsure"))]
                     + sorted(set(by_section) - {s["id"] for s in result["sections"]}))
    build.notes["accuracy"] = {k: result[k] for k in ("measured_on", "counted_by", "generated_by", "review_status", "measured", "sections_in_the_frame", "links_in_the_frame")}
