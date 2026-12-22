"""Sections that make a kommune report, document or keep a register: a draft nobody has reviewed (issue #235).

The rows come from this project's own reader (``ogl_ontology.reporting``), run here on the duty candidates of the build
(``duty_candidate``), those of laws and those of central regulations. It reads the words of the marked sentences and nothing
else, so a duty the duty readers do not mark is not here. How often the reader is right was counted by two AI sessions
(``core/ontology/lab/reporting_test``), and a build with another version of it is stopped.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from ogl_ontology.reporting import ASKS_FOR, RECIPIENTS, of_duty

from ..build import Build
from ..tables import Column, Table
from .duties import INPUT

MEASURED_METHOD, MEASURED_VERSION = "reporting_words_in_a_kommune_duty", 1
# The reader finds 113 on the packs of 19 December 2026. Far fewer means that the duty readers were not run on everything.
FEWEST_ROWS = 60

REPORTING_DUTY = Table(
    name="reporting_duty", sources=(INPUT,),
    description="A section of a law or a central regulation whose words may make a kommune or fylkeskommune report, document or keep a register. A candidate, not reviewed by anyone.",
    key=("id",), indexes=(("document_id", "id"), ("section_id",)),
    columns=(
        Column("id", nullable=False), Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("asks_for", "json", nullable=False, description="one or more of report, document and register"),
        Column("recipients", "json", nullable=False, description="who the words say gets it: state, own_council, both, or an empty list when they name nobody the reader knows"),
        Column("statements", "json", nullable=False, description="each marked sentence, once per thing it asks for: sentence, duty_words, asks_for, asked_with (the words that say so), "
                                                                "recipient, recipient_as_written, paragraph"),
        Column("method", nullable=False), Column("method_version", "integer", nullable=False),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

TABLES = (REPORTING_DUTY,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    rows = []
    for duty in build.rows("duty_candidate"):
        found = of_duty({"section": duty["section_id"], "section_number": None, "section_title": None, "law": duty["document_id"], "law_title": None,
                         "levels": duty["levels"], "statements": duty["statements"]})
        if found:
            rows.append({"id": found["id"], "section_id": found["section"], "document_id": found["law"], "asks_for": found["asks_for"], "recipients": found["recipients"],
                         "statements": found["statements"], "method": found["method"], "method_version": found["method_version"], "review_status": found["review_status"]})
    build.add(REPORTING_DUTY, rows)

    build.check("reporting: the reader was run on the duty candidates of laws and regulations", len(rows) >= FEWEST_ROWS, f"{len(rows)} rows; at least {FEWEST_ROWS}")
    build.check_none("reporting: every row is unreviewed", [r["id"] for r in rows if r["review_status"] != "unreviewed"])
    build.check_none("reporting: the rows are from the version of the reader that was measured",
                     [r["id"] for r in rows if (r["method"], r["method_version"]) != (MEASURED_METHOD, MEASURED_VERSION)])
    build.check_none("reporting: every row says what is asked for, with a marked sentence for each",
                     [r["id"] for r in rows if not r["asks_for"] or set(r["asks_for"]) != {s["asks_for"] for s in r["statements"]} or not set(r["asks_for"]) <= set(ASKS_FOR)
                      or not set(r["recipients"]) <= set(RECIPIENTS) or not all(s["sentence"] and s["asked_with"] for s in r["statements"])])
    kinds = {r["id"]: r["kind"] for r in build.rows("document")}
    not_in_force = {r["id"] for r in build.rows("document") if r.get("in_force_state") == "not_in_force"}
    build.notes["reporting"] = {
        "rows": len(rows), "documents": len({r["document_id"] for r in rows}), "kinds_of_document": dict(Counter(kinds[r["document_id"]] for r in rows)),
        "asks_for": {kind: sum(kind in r["asks_for"] for r in rows) for kind in ASKS_FOR}, "to_the_state": sum("state" in r["recipients"] for r in rows),
        "method": MEASURED_METHOD, "method_version": MEASURED_VERSION, "reviewed": 0,
        "in_documents_not_in_force": sorted(r["id"] for r in rows if r["document_id"] in not_in_force),
    }
