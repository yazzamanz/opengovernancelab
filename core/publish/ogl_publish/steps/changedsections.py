"""Which sections a law's last change touched, and what rests on each (issue #120, value case 7).

Nothing new is read. A law's header names the act that changed it last (``document_change``), and the note under a
section names the acts that have changed that section (``section_change``). Where both name the same act, Lovdata
itself says the act touched the section. This step puts those together, one row per law, act and section, and
counts what the build has resting on the section: reporting forms that state it as legal basis, the project's draft
service types read from it, and whether it is a candidate for a duty on a kommune.

**It is the pack of one day, not a comparison of two.** The step does not hold yesterday's text against today's.
It says what Lovdata's notes say about the act the header names. So:

- A section the act repealed whole can be gone from the pack, and then it has no row. A law whose last change names
  no section is counted in the notes and is not said to be unchanged.
- A note names an act for several reasons: the act changed the section, added it, or set when a change applies. The
  reader's word for it is kept (``roles``); what the change said is not here.
- Only laws. The notes under regulations are not read.

**The counts are of links, nothing more.** A form that states a changed section as its legal basis may need a look;
nothing here says that it does. The service types and duty candidates are this project's own unreviewed drafts.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..tables import Column, Table

CHANGED_SECTION = Table(
    name="changed_section", sources=("laws_pack",),
    description="A section of a law whose note names the act the law's header says changed the law last, with what rests on the section.",
    key=("document_id", "act_id", "section_id"), indexes=(("in_force", "document_id"), ("section_id",)),
    columns=(
        Column("document_id", nullable=False), Column("act_id", nullable=False, description="the act the header names as the one that changed the law last"),
        Column("section_id", nullable=False),
        Column("in_force", description="the header's date for when the last change applies from; it can lie ahead"),
        Column("roles", "json", nullable=False, description="what the note reader takes the act to be in the section's note: amending_act, commencement or another"),
        Column("forms", "integer", description="reporting forms that state the section as legal basis; empty when the build has no forms"),
        Column("service_types", "integer", description="the project's unreviewed service types read from the section; empty when the build has none"),
        Column("duty_candidates", "integer", description="1 when the section is an unreviewed candidate for a duty on a kommune; empty when the build has none"),
    ))

TABLES = (CHANGED_SECTION,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    section_document = {r["id"]: r["document_id"] for r in build.rows("section")}
    last = {(r["document_id"], r["act_id"]): r for r in build.rows("document_change")}

    roles: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    for change in build.rows("section_change"):
        key = (change["document_id"], change["act_id"], change["section_id"])
        if change["section_id"] and change["act_id"] and key[:2] in last and (change["role"] or "not_read") not in roles[key]:
            roles[key].append(change["role"] or "not_read")

    with_forms, with_types, with_duties = "form_link" in build.tables, "service_type_basis" in build.tables, "duty_candidate" in build.tables
    forms: dict[str, set[str]] = defaultdict(set)
    types: dict[str, set[str]] = defaultdict(set)
    duties: dict[str, int] = defaultdict(int)
    if with_forms:
        for link in build.rows("form_link"):
            if link["to_id"]:
                forms[link["to_id"]].add(link["form_id"])
    if with_types:
        for basis in build.rows("service_type_basis"):
            if basis["section_id"]:
                types[basis["section_id"]].add(basis["service_type_id"])
    if with_duties:
        for candidate in build.rows("duty_candidate"):
            duties[candidate["section_id"]] += 1

    rows = [{"document_id": document, "act_id": act, "section_id": section, "in_force": last[(document, act)]["in_force"], "roles": sorted(found),
             "forms": len(forms[section]) if with_forms else None, "service_types": len(types[section]) if with_types else None,
             "duty_candidates": duties[section] if with_duties else None}
            for (document, act, section), found in sorted(roles.items())]
    sources = CHANGED_SECTION.sources + (("forms", "form_links") if with_forms else ()) + (("service_types",) if with_types else ()) + (("kommune_duties",) if with_duties else ())
    build.add(replace(CHANGED_SECTION, sources=sources), rows)

    per_change: dict[tuple[str, str], int] = defaultdict(int)
    for row in rows:
        per_change[(row["document_id"], row["act_id"])] += 1
    build.check_none("changed sections: every section stands in the law of its row", [r["section_id"] for r in rows if section_document.get(r["section_id"]) != r["document_id"]])
    build.check_none("changed sections: a last change has as many rows as the sections the changes step counted as naming the act",
                     [f"{document} {act}" for (document, act), change in last.items() if per_change[(document, act)] != change["sections_naming_the_act"]])
    build.check("changed sections: each count is there exactly when the build has what it counts",
                all((r["forms"] is not None) == with_forms and (r["service_types"] is not None) == with_types and (r["duty_candidates"] is not None) == with_duties for r in rows),
                f"forms: {with_forms}, service types: {with_types}, duty candidates: {with_duties}")
    build.check("changed sections: the laws are not without a changed section", bool(rows), f"{len(rows)} rows")
    law_ids = {r["id"] for r in build.rows("document") if r["kind"] == "law"}
    laws_with_a_change = {document for document, _act in last if document in law_ids}
    build.notes["changed_sections"] = {
        "rows": len(rows), "laws": len({r["document_id"] for r in rows}), "sections": len({r["section_id"] for r in rows}),
        "laws_whose_last_change_names_no_section": len(laws_with_a_change - {r["document_id"] for r in rows}),
        "sections_with_a_form": len({r["section_id"] for r in rows if r["forms"]}) if with_forms else None,
        "forms_on_a_changed_section": len(set().union(*(forms[r["section_id"]] for r in rows))) if with_forms and rows else (0 if with_forms else None),
        "sections_with_a_service_type": len({r["section_id"] for r in rows if r["service_types"]}) if with_types else None,
        "sections_that_are_duty_candidates": len({r["section_id"] for r in rows if r["duty_candidates"]}) if with_duties else None,
        "is": "what Lovdata's notes say about the act the header names; one pack, not a comparison of two",
        "what_is_not_here": "sections an act repealed whole and that are gone from the pack; regulations; what a change said; any change but the last",
    }
