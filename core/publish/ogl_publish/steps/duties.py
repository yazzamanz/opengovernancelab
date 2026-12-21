"""Candidate sections that put a duty on a kommune or fylkeskommune, as a draft nobody has reviewed (issue #122).

The rows come from this project's own reader (``ogl_ontology.duties``), run on the law graph: it marks a section
whose words put a duty on a kommune or fylkeskommune ("Kommunen skal …"), on a body or service of one ("Kommunestyret
skal …", "Barnevernstjenesten skal …"), or say so in a passive that names it. It reads the words and nothing else. Every row is a candidate for a person to judge and has ``review_status: unreviewed``.

How often the reader is right, and what it misses, was counted for version 2 of the reader by the AI session that wrote
it (``core/ontology/lab/duty_pattern_test``); the part version 1 also marks was read by a second session as well. The figures the API states belong to that version.
A build given rows from another version is stopped: the figures would no longer be about the rows.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "kommune_duties"
MEASURED_METHOD, MEASURED_VERSION = "subject_beside_duty_verb", 2
FORMS = ("kommune", "body", "shared", "passive", "present")
# The reader marks about 500 sections of law. Far fewer means the reader was not run on the laws whole.
FEWEST_CANDIDATES = 200

DUTY_CANDIDATE = Table(
    name="duty_candidate", sources=(INPUT,),
    description="A section of a law whose words may put a duty on a kommune or fylkeskommune. A candidate, not reviewed by anyone.",
    key=("id",), indexes=(("document_id", "id"), ("section_id",)),
    columns=(
        Column("id", nullable=False), Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("chapter_title", description="the heading the section stands under, as the reader wrote it down"),
        Column("levels", nullable=False, description="kommune, fylkeskommune, or fylkeskommune+kommune: who the words put the duty on, themselves or through a body of theirs"),
        Column("statements", "json", nullable=False, description="each sentence the reader marked: sentence, the words that marked it, form (kommune, body, shared, passive or present), paragraph, followed_by_not"),
        Column("also_states_a_right", "boolean", nullable=False, description="the section also has words that give someone a right"),
        Column("every_statement_followed_by_not", "boolean", nullable=False,
               description="every marked sentence has 'ikke' right after the verb: the section may say what a kommune shall not do"),
        Column("method", nullable=False), Column("method_version", "integer", nullable=False),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

TABLES = (DUTY_CANDIDATE,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = [json.loads(line) for line in Path(build.input(INPUT).path).read_text("utf-8").splitlines() if line.strip()]
    sections = {r["id"]: r["document_id"] for r in build.rows("section")}
    rows = [{
        "id": r["id"], "section_id": r["section"], "document_id": r["law"], "chapter_title": r.get("chapter_title"),
        "levels": "+".join(sorted(r["levels"])),
        "statements": [{"sentence": s["sentence"], "words": s["words"], "form": s.get("form"), "paragraph": s.get("paragraph"), "followed_by_not": bool(s.get("followed_by_not"))}
                       for s in r["statements"]],
        "also_states_a_right": bool(r.get("also_states_a_right")), "every_statement_followed_by_not": bool(r.get("every_statement_followed_by_not")),
        "method": r["method"], "method_version": r["method_version"], "review_status": r["review_status"],
    } for r in records]
    build.add(DUTY_CANDIDATE, rows)

    build.check("duties: the reader was run on the laws whole", len(rows) >= FEWEST_CANDIDATES, f"{len(rows)} candidates; at least {FEWEST_CANDIDATES}")
    build.check_none("duties: every candidate is a section of this build, in the document the reader names",
                     [r["id"] for r in rows if sections.get(r["section_id"]) != r["document_id"]])
    build.check_none("duties: no section is a candidate twice", [s for s, n in Counter(r["section_id"] for r in rows).items() if n > 1])
    build.check_none("duties: every candidate is unreviewed", [r["id"] for r in rows if r["review_status"] != "unreviewed"])
    build.check_none("duties: the rows are from the version of the reader that was measured",
                     [r["id"] for r in rows if (r["method"], r["method_version"]) != (MEASURED_METHOD, MEASURED_VERSION)])
    build.check_none("duties: every marked sentence says in which form", [r["id"] for r in rows if not all(s["form"] in FORMS for s in r["statements"])])
    build.check_none("duties: every candidate has a sentence that was marked", [r["id"] for r in rows if not r["statements"] or not all(s["sentence"] for s in r["statements"])])
    kinds = {r["id"]: r["kind"] for r in build.rows("document")}
    # A law that is passed and not in force is in the pack too (issue #255). Its candidates are kept and named here, so a
    # count of duties in force can leave them out. On the packs of 19 Dec 2026 there are 9, in two laws (version 2 of the reader).
    not_in_force = {r["id"] for r in build.rows("document") if r.get("in_force_state") == "not_in_force"}
    build.check_none("duties: every candidate stands in a law (regulations are not read)", [r["id"] for r in rows if kinds.get(r["document_id"]) != "law"])
    build.notes["duties"] = {
        "candidates": len(rows), "laws_with_a_candidate": len({r["document_id"] for r in rows}), "by_level": dict(Counter(r["levels"] for r in rows)),
        "also_states_a_right": sum(1 for r in rows if r["also_states_a_right"]),
        "method": MEASURED_METHOD, "method_version": MEASURED_VERSION, "reviewed": 0,
        "regulations": "not read",
        "in_laws_not_in_force": sorted(r["id"] for r in rows if r["document_id"] in not_in_force),
    }
