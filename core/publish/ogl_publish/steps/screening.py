"""Counts per section and per document that a person can screen for simplification with (issue #123, value case 11).

Nothing new is read. The step counts what the tables before it already hold: what refers to a section from other
documents, the regulations issued under it, the acts its note names, and, when the build has them, the reporting
forms that state it as legal basis. It makes no score and no ranking of its own, and nothing here is a proposal:
a high count says that much hangs on a provision, not that it should be changed.

What the counts do not see is written into the API's caveats (``SCREENING_LIMITS`` in ``api.py``).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..tables import Column, Table

# A regulation's header names the provisions it is issued under. A HJEMLER edge read from the words "hjemmel i" in running
# text is often a mention of another provision and not the regulation's own basis (issue #174), so it is not counted here.
HEADER_BASIS = "metadata basedOn"

COUNTS = ("referring_documents", "regulations_under", "acts_in_notes", "forms", "duty_candidates")

SECTION_INDICATOR = Table(
    name="section_indicator", sources=("law_graph", "laws_pack"),
    description="Counts of what hangs on a section. One row per section with at least one count above zero.",
    key=("section_id",), indexes=(("document_id", "section_id"),),
    columns=(
        Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("references_from_others", "integer", nullable=False, description="references and legal bases that land on the section from another document"),
        Column("referring_documents", "integer", nullable=False, description="how many other documents those come from"),
        Column("regulations_under", "integer", nullable=False, description="regulations whose header states the section as their legal basis"),
        Column("acts_in_notes", "integer", nullable=False,
               description="acts the note under the section names as having changed it; 0 for every section of a regulation, whose notes are not read"),
        Column("forms", "integer", description="reporting forms that state the section as legal basis; empty when the build has no forms"),
        Column("duty_candidates", "integer",
               description="1 when the section is an unreviewed candidate for a duty on a kommune (duty_candidate); empty when the build has none"),
    ))

DOCUMENT_INDICATOR = Table(
    name="document_indicator", sources=("law_graph", "laws_pack"),
    description="The same counts for a whole document: what lands on it or on any of its sections. One row per document, also one that has no sections.",
    key=("document_id",), indexes=(),
    columns=(
        Column("document_id", nullable=False), Column("kind", nullable=False), Column("sections", "integer", nullable=False),
        Column("references_from_others", "integer", nullable=False), Column("referring_documents", "integer", nullable=False),
        Column("regulations_under", "integer", nullable=False, description="regulations whose header states the document, or a section of it, as their legal basis"),
        Column("acts_in_notes", "integer", nullable=False, description="distinct acts named in the notes under its sections; 0 for a regulation"),
        Column("sections_with_a_note", "integer", nullable=False),
        Column("forms", "integer", description="reporting forms that state the document or a section of it as legal basis; empty when the build has no forms"),
        Column("duty_candidates", "integer", description="its sections that are unreviewed candidates for a duty on a kommune; empty when the build has none"),
        Column("sections_with_a_count", "integer", nullable=False, description="its rows in section_indicator"),
    ))

TABLES = (SECTION_INDICATOR, DOCUMENT_INDICATOR)


def run(build: Build, options: Mapping[str, Any]) -> None:
    documents = {r["id"]: r for r in build.rows("document")}
    section_document = {r["id"]: r["document_id"] for r in build.rows("section")}
    with_forms = "form_link" in build.tables

    references: dict[str, int] = defaultdict(int)
    referring: dict[str, set[str]] = defaultdict(set)
    regulations: dict[str, set[str]] = defaultdict(set)
    for reference in build.rows("reference"):
        target, to_document, from_document = reference["to_id"], reference["to_document_id"], reference["from_document_id"]
        if not target or not to_document or from_document == to_document:
            continue  # not placed, or the document's own reference to itself
        for key in ({target, to_document} if target in section_document else {to_document}):
            references[key] += 1
            referring[key].add(from_document)
            if reference["type"] == "HJEMLER" and reference["evidence"] == HEADER_BASIS and reference["from_kind"] == "forskrift":
                regulations[key].add(from_document)

    acts: dict[str, set[str]] = defaultdict(set)
    noted: dict[str, set[str]] = defaultdict(set)
    for change in build.rows("section_change"):
        section = change["section_id"]
        if section and section in section_document:
            acts[section].add(change["act_id"] or change["act_href"])
            acts[section_document[section]].add(change["act_id"] or change["act_href"])
            noted[section_document[section]].add(section)

    forms: dict[str, set[str]] = defaultdict(set)
    if with_forms:
        for link in build.rows("form_link"):
            if link["to_id"] and link["to_id"] in section_document:
                forms[link["to_id"]].add(link["form_id"])
            if link["in_build"] and link["to_document_id"]:
                forms[link["to_document_id"]].add(link["form_id"])

    with_duties = "duty_candidate" in build.tables
    duties: dict[str, int] = defaultdict(int)
    if with_duties:
        for candidate in build.rows("duty_candidate"):
            duties[candidate["section_id"]] += 1
            duties[candidate["document_id"]] += 1

    def counts(key: str) -> dict[str, Any]:
        return {"references_from_others": references[key], "referring_documents": len(referring[key]), "regulations_under": len(regulations[key]),
                "acts_in_notes": len(acts[key]), "forms": len(forms[key]) if with_forms else None,
                "duty_candidates": duties[key] if with_duties else None}

    section_rows = []
    for section, document in section_document.items():
        row = counts(section)
        if any(row[name] for name in COUNTS):
            section_rows.append({"section_id": section, "document_id": document, **row})
    per_document: dict[str, int] = defaultdict(int)
    for row in section_rows:
        per_document[row["document_id"]] += 1
    document_rows = [{"document_id": key, "kind": document["kind"], "sections": document["sections"], **counts(key),
                      "sections_with_a_note": len(noted[key]), "sections_with_a_count": per_document[key]}
                     for key, document in documents.items()]

    sources = SECTION_INDICATOR.sources + (("forms", "form_links") if with_forms else ()) + (("kommune_duties",) if with_duties else ())
    build.add(replace(SECTION_INDICATOR, sources=sources), section_rows)
    build.add(replace(DOCUMENT_INDICATOR, sources=sources), document_rows)

    # The counts are made a second way from the tables themselves, so a slip in the loops above stops the build.
    placed = [r for r in build.rows("reference") if r["to_id"] and r["to_document_id"] and r["from_document_id"] != r["to_document_id"]]
    on_sections = sum(1 for r in placed if r["to_id"] in section_document)
    build.check("screening: the references counted on sections are the references that land on a section from another document",
                sum(r["references_from_others"] for r in section_rows) == on_sections, f"{sum(r['references_from_others'] for r in section_rows)} counted, {on_sections} in the table")
    build.check("screening: the references counted on documents are the references that land in a document from another",
                sum(r["references_from_others"] for r in document_rows) == len(placed), f"{sum(r['references_from_others'] for r in document_rows)} counted, {len(placed)} in the table")
    by_id = {r["id"]: r for r in build.rows("document")}
    build.check_none("screening: a document's count of references from others is the one the document table has",
                     [r["document_id"] for r in document_rows if r["references_from_others"] != by_id[r["document_id"]]["referred_by_others"]])
    build.check_none("screening: no regulation has a count of acts in notes (the notes of regulations are not read)",
                     [r["document_id"] for r in document_rows if r["kind"] != "law" and r["acts_in_notes"]])
    header = {r["from_document_id"] for r in placed if r["type"] == "HJEMLER" and r["evidence"] == HEADER_BASIS and r["from_kind"] == "forskrift"}
    build.check_none("screening: a regulation counted as issued under a document names it in its header, not only in its text",
                     [r["document_id"] for r in document_rows if r["regulations_under"] and not regulations[r["document_id"]] <= header])
    build.check_none("screening: every row of a section is a section of its document", [r["section_id"] for r in section_rows if r["section_id"] not in section_document])
    build.check("screening: the forms count is there exactly when the build has forms",
                all((r["forms"] is not None) == with_forms for r in section_rows + document_rows), f"forms in the build: {with_forms}")
    build.check("screening: the duty candidates counted are the rows of duty_candidate",
                not with_duties or sum(r["duty_candidates"] for r in document_rows) == len(build.rows("duty_candidate")) == sum(r["duty_candidates"] for r in section_rows),
                f"duty candidates in the build: {with_duties}")
    build.notes["screening"] = {
        "sections_with_a_count": len(section_rows), "documents": len(document_rows),
        "sections_with_a_regulation_under": sum(1 for r in section_rows if r["regulations_under"]),
        "sections_with_an_act_in_the_note": sum(1 for r in section_rows if r["acts_in_notes"]),
        "sections_with_a_form": sum(1 for r in section_rows if r["forms"]) if with_forms else None,
        "is": "counts of links already in the build; no score, no ranking, no proposal",
    }
