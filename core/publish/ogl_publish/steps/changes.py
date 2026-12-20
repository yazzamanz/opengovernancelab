"""What has changed a law, as Lovdata's packs say it (issues #119 and #120).

Two things in the packs tell of change, and both are Lovdata's own statements:

- **The note under a part of a law.** A section that has been changed ends with a note, "Endret ved lover 9 juni
  2006 nr. 17, …", where each act is a link. ``law_graph_agent.section_notes`` reads them. Here each link in a note
  is one row: the section, the act, and the words of the note. That is a section's history as far as the pack has it.
- **The header of a document.** It names the act that changed the document last and the date that change took
  effect. Here that is one row per act named. Laws and regulations both have it.

Nothing is worked out beyond that. A note says "endret", "tilføyd" or "opphevet" in Lovdata's own words, which are
kept and not sorted into kinds. What a change *said* is not here: the packs hold the law as it stands, not as it stood.
Only laws have notes that this reader takes; a regulation has its header alone.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from law_graph_agent import section_notes

from ..build import Build
from ..tables import Column, Table
from .euacts import _members

INPUTS = ("laws_pack", "regulations_pack")
_BY = re.compile(r'<dd class="lastChangedBy">(.*?)</dd>', re.DOTALL)
_IN_FORCE = re.compile(r'<dd class="lastChangeInForce">\s*(\d{4}-\d{2}-\d{2})\s*</dd>')
_DOKID = re.compile(r'<dd class="dokid">\s*[A-Z]+/(lov|forskrift)/(\d{4}-\d{2}-\d{2})(?:-(\d+))?\s*</dd>')
_LINK = re.compile(r'<a href="((?:lov|forskrift)/(\d{4}-\d{2}-\d{2})(?:-(\d+))?)"[^>]*>[^<]*</a>(?:\s*fra\s*(\d{4}-\d{2}-\d{2}))?')
_ACT_DATE = re.compile(r"^(?:law|forskrift):(\d{4}-\d{2}-\d{2})")

SECTION_CHANGE = Table(
    name="section_change", sources=("laws_pack",),
    description="One act named in the note Lovdata writes under a part of a law about what has changed it.",
    key=("id",), indexes=(("section_id", "act_date"), ("document_id", "act_id"), ("act_id",)),
    columns=(
        Column("id", nullable=False, description="{note id}#{place of the link in the note, from 1}"),
        Column("document_id", nullable=False), Column("section_id", description="the section the note stands under, when it is a row of section"),
        Column("stands_under", nullable=False, description="section, chapter, future_section, document_change or document"),
        Column("anchor", description="the id of the element the note stands under, as the pack writes it"),
        Column("act_id", description="the act as a document id, law:… or forskrift:…, when the link is to a law or regulation"),
        Column("act_href", nullable=False, description="the link as written"),
        Column("act_date", description="the date in the act's id"),
        Column("role", description="amending_act, commencement or another role the note reader gives"),
        Column("note", nullable=False, description="the note's words, as written"),
    ))

DOCUMENT_CHANGE = Table(
    name="document_change", sources=INPUTS,
    description="The act a document's header names as the one that changed it last, and when that change took effect.",
    key=("document_id", "ordinal"), indexes=(("in_force", "document_id"), ("act_id",)),
    columns=(
        Column("document_id", nullable=False), Column("ordinal", "integer", nullable=False),
        Column("act_id", nullable=False), Column("act_href", nullable=False),
        Column("from_date", description="the date written after the act, where there is one"),
        Column("in_force", description="the header's date for when the last change took effect"),
        Column("sections_naming_the_act", "integer", nullable=False,
               description="sections of the document whose note names this act; 0 for a regulation, whose notes are not read"),
    ))

TABLES = (SECTION_CHANGE, DOCUMENT_CHANGE)


def _document_id(kind: str, date: str, number: str | None) -> str:
    return f"{'law' if kind == 'lov' else 'forskrift'}:{date}-{int(number) if number else 0}"


def run(build: Build, options: Mapping[str, Any]) -> None:
    documents = {r["id"] for r in build.rows("document")}
    sections = {r["id"] for r in build.rows("section")}
    notes, links, _ = section_notes.build(Path(build.input("laws_pack").path), build.input("laws_pack").retrieved_at or "")

    rows: list[dict[str, Any]] = []
    links_in_notes = 0
    for note in notes:
        for place, link in enumerate(note["links"], start=1):
            links_in_notes += 1
            target = link.get("target")
            date = _ACT_DATE.match(target or "")
            rows.append({
                "id": f"{note['id']}#{place}", "document_id": note["law"],
                "section_id": note.get("parent_node") if note.get("parent_kind") == "section" and note.get("parent_node") in sections else None,
                "stands_under": note.get("parent_kind") or "document", "anchor": note.get("parent_anchor"),
                "act_id": target, "act_href": link["href"], "act_date": date.group(1) if date else None, "role": link.get("role"), "note": note["text"],
            })
    build.add(SECTION_CHANGE, rows)

    named: Counter[tuple[str, str]] = Counter()  # (document, act) -> sections of the document whose note names the act
    for document, act, _section in {(r["document_id"], r["act_id"], r["section_id"]) for r in rows if r["section_id"] and r["act_id"]}:
        named[(document, act)] += 1

    last: list[dict[str, Any]] = []
    headers_with_a_change = 0
    not_in_graph = 0
    not_read = 0
    for name in INPUTS:
        for _member, html in _members(Path(build.input(name).path)):
            head = html[:html.find("</header>")] if "</header>" in html else html[:20000]
            found, dokid = _BY.search(head), _DOKID.search(head)
            if not found:
                continue
            if not dokid:
                not_read += 1
                continue
            headers_with_a_change += 1
            document = _document_id(*dokid.groups())
            if document not in documents:
                not_in_graph += 1
                continue
            in_force = _IN_FORCE.search(head)
            for ordinal, link in enumerate(_LINK.finditer(found.group(1)), start=1):
                href, date, number, from_date = link.groups()
                act = _document_id(href.split("/")[0], date, number)
                last.append({"document_id": document, "ordinal": ordinal, "act_id": act, "act_href": href, "from_date": from_date,
                             "in_force": in_force.group(1) if in_force else None, "sections_naming_the_act": named[(document, act)]})
    seen: set[tuple[str, int]] = set()
    unique = [r for r in last if (r["document_id"], r["ordinal"]) not in seen and not seen.add((r["document_id"], r["ordinal"]))]
    build.add(DOCUMENT_CHANGE, unique)

    build.check("changes: every link in a note under a part of a law is a row", len(rows) == links_in_notes, f"{len(rows)} rows, {links_in_notes} links in {len(notes)} notes")
    build.check_none("changes: every note stands in a law that is a row", sorted({r["document_id"] for r in rows} - documents))
    build.check_none("changes: every last change stands on a document that is a row", sorted({r["document_id"] for r in unique} - documents))
    build.check("changes: every header that names a last change is read", not_read == 0 and not_in_graph == 0,
                f"{not_read} headers whose document id was not read, {not_in_graph} whose document is not in the graph")
    build.check("changes: the packs are not without changes", bool(rows) and bool(unique), f"{len(rows)} links in notes, {len(unique)} acts in headers")
    build.notes["changes"] = {
        "notes": len(notes), "links_in_notes": len(rows), "links_under_a_section": sum(1 for r in rows if r["section_id"]),
        "sections_with_a_note": len({r["section_id"] for r in rows if r["section_id"]}),
        "links_to_a_law_or_regulation": sum(1 for r in rows if r["act_id"]),
        "headers_naming_a_last_change": headers_with_a_change, "documents_with_a_last_change": len({r["document_id"] for r in unique}),
        "headers_whose_document_is_not_in_the_graph": not_in_graph,
        "newest_change_in_force": max((r["in_force"] for r in unique if r["in_force"]), default=None),
        "what_is_not_here": "what a change said (the packs hold the law as it stands); notes under regulations; changes after the date of the packs",
    }
