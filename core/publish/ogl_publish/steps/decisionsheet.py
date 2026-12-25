"""Decision sheets a model has written, let into the build only through ``ogl_publish.decisionsheet`` (issue #464).

The input is the build's file of drafts (``--model-drafts``): the lines of kind ``decision_sheet``. ``steps.modeltext``
takes the others. A sheet whose form is wrong stops the build. A sheet that no longer fits tonight's law or figures is left
out whole, and the build's notes give its id and the reasons, never its words.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..decisionsheet import FEWEST_OPTIONS, KIND, POINTS, check, form_faults, grounds_now, statements
from ..modeltext import REVIEW_STATUS, Sources, mark
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of
from .servicecosts import COSTS

DECISION_SHEET = Table(
    name="decision_sheet", sources=(INPUT, "law_graph"),
    description="One decision with \"as today\" and at least two other courses, all set against the same points, written by a language model. "
                "No option is scored, ranked or called the best. Not reviewed by anyone.",
    key=("id",), indexes=(("region_code", "id"),),
    columns=(
        Column("id", nullable=False),
        Column("region_code", description="the kommune the decision is taken in; null when the sheet is not about one"),
        Column("service_area_id", description="the service area it is about; null when it is about none"),
        Column("written_on", nullable=False, description="the day the model wrote the sheet (YYYY-MM-DD)"),
        Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="the words that stand beside the text wherever it is shown: AI wrote it, model, date, not validated"),
        Column("question", nullable=False, description="the decision as a question"),
        Column("instead_of", description="the title of the matter in the kommune's summary that is about the same, so that a page shows it once; null when there is none"),
        Column("headline", "json", nullable=False, description="what is going on, in one statement: kind (fakta, analyse or forslag), text, and the ids of the facts it rests on"),
        Column("who_decides", "json", description="a statement; null when no fact says who"),
        Column("decide_by", "json", description="date (or null) and a statement; null when no fact gives one"),
        Column("why_now", "json", nullable=False, description="two or three statements of kind fakta"),
        Column("as_today", "json", nullable=False, description="to go on as today, an option as the others with field null; shown first"),
        Column("options", "json", nullable=False, description="at least two other courses, from at least two fields: title, field, what, points, weakest_point (point and why) and against"),
        Column("unknowns", "json", nullable=False, description="what is not known, and what it would change"),
        Column("facts", "json", nullable=False, description="id, from (section, source or build), statement, publisher, title, url, read_on, sections (as the citations of model_text, each with role) figure (table, key, column, value, unit, period) and exact (label, url and value of each part of the figure, where SSB has an address for exactly that)"),
    ))
TABLES = (DECISION_SHEET,)

# The rules of form_faults, each a hard check of its own, so that the log says which one a sheet breaks.
RULES = {
    "marking": "every sheet names its model and version, its day and review_status unreviewed",
    "form": "every sheet has the fields of the format and no other, so no score and no best option",
    "options": "every sheet has at least two options besides as today, from at least two fields",
    "points": "every option has the same points; one that is not assessed says so with null",
    "weakest_point": "every option names its weakest point, one that is not assessed when there is one",
    "cites_nothing": "every claim names a fact, and every fact its source",
    "no_section": "every sheet has sections of a law among its facts, and what the law says of an option rests on one",
    "figure_typed_in": "no text holds a figure typed in; the build writes it from its own source",
    "moves_money": "no sheet proposes to take money from one group and give it to another; that is a political question",
}


def run(build: Build, options: Mapping[str, Any]) -> None:
    sheets = drafts_of(build, KIND)
    sources = Sources.of(build.rows("document"), build.rows("section"))
    tables = {name: (table, build.rows(name)) for name, table in build.tables.items()}
    areas = {r["service_area_id"] for r in build.rows("service_area_link")} if "service_area_link" in tables else set()
    broken: dict[str, list[str]] = {rule: [] for rule in RULES}
    rows, refused = [], []
    for number, sheet in enumerate(sheets, start=1):
        if faults := form_faults(sheet):
            for rule, where in faults:
                broken[rule].append(f"sheet {number}: {where}")
            continue
        row, reasons = check(sheet, sources, tables, areas)
        if row is None:
            refused.append({"id": sheet["id"], "region_code": sheet["region_code"], "service_area_id": sheet["service_area_id"], "reasons": reasons,
                            "question": sheet["question"], "mark": mark("proposal", sheet["generated_by"], sheet["written_on"]), "now": grounds_now(sheet, tables)})
        else:
            rows.append(row)
    for rule, words in RULES.items():
        build.check_none(f"decision sheet: {words}", broken[rule])
    twice = sorted(k for k, n in Counter([r["id"] for r in rows] + [r["id"] for r in refused]).items() if n > 1)
    build.check_none("decision sheet: no sheet is there twice", twice)
    of_figures = (COSTS,) if any(i.name == COSTS for i in build.inputs) else ()  # the figures' source is named with the answer
    build.add(replace(DECISION_SHEET, sources=(*sources_of(build, DECISION_SHEET, KIND), *of_figures)), [r for r in rows if r["id"] not in twice])

    # What was written is read again, apart from the code that let it in.
    build.check_none("decision sheet: every row carries generated_by, review_status unreviewed and the AI mark",
                     [r["id"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                    and r["mark"] == mark("proposal", r["generated_by"], r["written_on"]))])
    build.check_none("decision sheet: every row sets as today and the others against the same points",
                     [r["id"] for r in rows if len(r["options"]) < FEWEST_OPTIONS or any(tuple(o["points"]) != POINTS for o in (r["as_today"], *r["options"]))])
    build.check_none("decision sheet: every claim of a row leads to a section, an address or a figure of the build", [r["id"] for r in rows if not _all_lead_somewhere(r)])
    build.notes["decision_sheet"] = {
        "sheets": len(sheets), "shown": len(rows), "refused": sorted(refused, key=lambda r: r["id"]), "reviewed": 0,
        "what_the_gate_does_not_see": "whether an outside page says what the fact says it does, whether an analysis follows from its facts, whether a figure is the right one for the words around it, "
                                      "a figure or a recommendation told in words the rules do not know, whether the named weakest point is the weakest, whether a course is missing, and whether a proposal is wise",
    }


def _all_lead_somewhere(row: Mapping[str, Any]) -> bool:
    leads = {f["id"] for f in row["facts"] if f["sections"] or f["figure"] or (f["url"] and f["publisher"])}
    return all(s["facts"] and set(s["facts"]) <= leads for _, s in statements(row))
