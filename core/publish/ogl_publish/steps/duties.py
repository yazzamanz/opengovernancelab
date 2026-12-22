"""Candidate sections that put a duty on a kommune or fylkeskommune, as a draft nobody has reviewed (issue #122).

The rows come from this project's own reader (``ogl_ontology.duties``), run on the law graph: it marks a section
whose words put a duty on a kommune or fylkeskommune ("Kommunen skal …"), on a body or service of one ("Kommunestyret
skal …", "Barnevernstjenesten skal …"), or say so in a passive that names it. It reads the words and nothing else. Every row is a candidate for a person to judge and has ``review_status: unreviewed``.

How often the reader is right, and what it misses, was counted for version 2 of the reader by two AI sessions,
one of them the session that wrote it (``core/ontology/lab/duty_pattern_test``). The figures the API states belong to that version.
A build given rows from another version is stopped: the figures would no longer be about the rows.

The same words are looked for in central regulations (``ogl_ontology.duties.regulations``), as a method of its own with
its own count of hits and misses (``core/ontology/lab/duty_regulation_test``). ``method`` tells the two apart. A row from
one method in a document of the other kind stops the build, so that no figure for laws stands beside a regulation.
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
# The kind of document each method was measured on, and the version that was.
MEASURED = {"law": (MEASURED_METHOD, MEASURED_VERSION), "forskrift": ("subject_beside_duty_verb_in_regulations", 1)}
KOMMUNELOVEN = "law:2018-06-22-83"
FORMS = ("kommune", "body", "shared", "passive", "present")
# The reader marks about 500 sections of law and 700 of regulations. Far fewer means it was not run on the packs whole.
FEWEST_CANDIDATES = 200

DUTY_CANDIDATE = Table(
    name="duty_candidate", sources=(INPUT,),
    description="A section of a law or a central regulation whose words may put a duty on a kommune or fylkeskommune. A candidate, not reviewed by anyone.",
    key=("id",), indexes=(("document_id", "id"), ("section_id",)),
    columns=(
        Column("id", nullable=False), Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("chapter_title", description="the heading the section stands under, as the reader wrote it down"),
        Column("levels", nullable=False, description="kommune, fylkeskommune, or fylkeskommune+kommune: who the words put the duty on, themselves or through a body of theirs"),
        Column("statements", "json", nullable=False, description="each sentence the reader marked: sentence, the words that marked it, form (kommune, body, shared, passive or present), paragraph, followed_by_not"),
        Column("also_states_a_right", "boolean", nullable=False, description="the section also has words that give someone a right"),
        Column("every_statement_followed_by_not", "boolean", nullable=False,
               description="every marked sentence has 'ikke' right after the verb: the section may say what a kommune shall not do"),
        Column("under_kommuneloven", "boolean", nullable=False,
               description="the document is kommuneloven, or a regulation that states kommuneloven as its legal basis; outside counts leave these duties out"),
        Column("method", nullable=False, description="subject_beside_duty_verb for a law, subject_beside_duty_verb_in_regulations for a regulation; each was measured apart"),
        Column("method_version", "integer", nullable=False),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

TABLES = (DUTY_CANDIDATE,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = [json.loads(line) for line in Path(build.input(INPUT).path).read_text("utf-8").splitlines() if line.strip()]
    sections = {r["id"]: r["document_id"] for r in build.rows("section")}
    kinds = {r["id"]: r["kind"] for r in build.rows("document")}
    of_kommuneloven = {KOMMUNELOVEN} | {r["from_document_id"] for r in build.rows("reference") if r["type"] == "HJEMLER" and r["to_document_id"] == KOMMUNELOVEN}
    rows = [{
        "id": r["id"], "section_id": r["section"], "document_id": r["law"], "chapter_title": r.get("chapter_title"),
        "levels": "+".join(sorted(r["levels"])),
        "statements": [{"sentence": s["sentence"], "words": s["words"], "form": s.get("form"), "paragraph": s.get("paragraph"), "followed_by_not": bool(s.get("followed_by_not"))}
                       for s in r["statements"]],
        "also_states_a_right": bool(r.get("also_states_a_right")), "every_statement_followed_by_not": bool(r.get("every_statement_followed_by_not")),
        "under_kommuneloven": r["law"] in of_kommuneloven,
        "method": r["method"], "method_version": r["method_version"], "review_status": r["review_status"],
    } for r in records]
    build.add(DUTY_CANDIDATE, rows)

    by_kind = {kind: [r for r in rows if kinds.get(r["document_id"]) == kind] for kind in MEASURED}
    for kind, words in (("law", "laws"), ("forskrift", "regulations")):
        build.check(f"duties: the reader was run on the {words} whole", len(by_kind[kind]) >= FEWEST_CANDIDATES, f"{len(by_kind[kind])} candidates; at least {FEWEST_CANDIDATES}")
    build.check_none("duties: every candidate is a section of this build, in the document the reader names",
                     [r["id"] for r in rows if sections.get(r["section_id"]) != r["document_id"]])
    build.check_none("duties: no section is a candidate twice", [s for s, n in Counter(r["section_id"] for r in rows).items() if n > 1])
    build.check_none("duties: every candidate is unreviewed", [r["id"] for r in rows if r["review_status"] != "unreviewed"])
    build.check_none("duties: the rows are from the version of the reader that was measured",
                     [r["id"] for r in rows if (r["method"], r["method_version"]) not in MEASURED.values()])
    build.check_none("duties: every row is from the method that was measured on its kind of document",
                     [r["id"] for r in rows if MEASURED.get(kinds.get(r["document_id"]), (None,))[0] != r["method"]])
    build.check_none("duties: every marked sentence says in which form", [r["id"] for r in rows if not all(s["form"] in FORMS for s in r["statements"])])
    build.check_none("duties: every candidate has a sentence that was marked", [r["id"] for r in rows if not r["statements"] or not all(s["sentence"] for s in r["statements"])])
    # A law that is passed and not in force is in the pack too (issue #255). Its candidates are kept and named here, so a
    # count of duties in force can leave them out. On the packs of 19 Dec 2026 there are 9, in two laws (version 2 of the reader).
    not_in_force = {r["id"] for r in build.rows("document") if r.get("in_force_state") == "not_in_force"}

    def noted(kind: str, documents: str) -> dict[str, Any]:
        found = by_kind[kind]
        return {"candidates": len(found), f"{documents}_with_a_candidate": len({r["document_id"] for r in found}), "by_level": dict(Counter(r["levels"] for r in found)),
                "also_states_a_right": sum(r["also_states_a_right"] for r in found), "outside_kommuneloven": sum(not r["under_kommuneloven"] for r in found),
                "method": MEASURED[kind][0], "method_version": MEASURED[kind][1], "reviewed": 0,
                f"in_{documents}_not_in_force": sorted(r["id"] for r in found if r["document_id"] in not_in_force)}

    build.notes["duties"] = {**noted("law", "laws"), "regulations": noted("forskrift", "regulations")}
