"""What has changed a law, as Lovdata's packs say it (issues #119 and #120).

Two things in the packs tell of change, and both are Lovdata's own statements:

- **The note under a part of a law.** A section that has been changed ends with a note, "Endret ved lover 9 juni
  2006 nr. 17, …", where each act is a link. ``law_graph_agent.section_notes`` reads them. Here each link in a note
  is one row: the section, the act, and the words of the note. That is a section's history as far as the pack has it.
- **The header of a document.** It names the act that changed the document last and the date that change took
  effect. Here that is one row per act named. Laws and regulations both have it.

Nothing is worked out beyond that. A note says "endret", "tilføyd" or "opphevet" in Lovdata's own words, which are
kept and not sorted into kinds. What a change *said* is not here: the packs hold the law as it stands, not as it stood.

**A chapter that is the section** (issue #1036). A document with chapters and no numbered sections has each chapter as a row
of ``section``. A note under such a chapter is a note under that section, and gets its ``section_id``. A chapter with sections
in it does not: its note does not say which of them it is about.

**The title** (issue #1108). What has changed a law's title is said in the law's header and not under a part of it. Such a note
has the document and no section, and ``stands_under`` is ``title``.

**Notes under regulations** (issue #754) are read for one thing: which of them name the act that the regulation's own header
says changed it last. Those links are the rows of ``regulation_change_note``, a table of its own, so that nothing built on the
history of laws (``section_change``) takes a part of a regulation's history for the whole of it.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from law_graph_agent import section_notes
from law_graph_agent.kept import Kept
from lxml import html as lxml_html

from ..build import Build
from ..tables import Column, Table
from .euacts import _members

INPUTS = ("laws_pack", "regulations_pack")
_BY = re.compile(r'<dd class="lastChangedBy">(.*?)</dd>', re.DOTALL)
_IN_FORCE = re.compile(r'<dd class="lastChangeInForce">\s*(\d{4}-\d{2}-\d{2})\s*</dd>')
_DOKID = re.compile(r'<dd class="dokid">\s*[A-Z]+/(lov|forskrift)/(\d{4}-\d{2}-\d{2})(?:-(\d+))?\s*</dd>')
_LINK = re.compile(r'<a href="((?:lov|forskrift)/(\d{4}-\d{2}-\d{2})(?:-(\d+))?)"[^>]*>[^<]*</a>(?:\s*fra\s*(\d{4}-\d{2}-\d{2}))?')
_HREF = re.compile(r"^(lov|forskrift)/(\d{4}-\d{2}-\d{2})(?:-(\d+))?(?:/.*)?$")
# What the acts are called in notes under regulations, put as the note reader knows them from notes under laws. "Endringsforskriften" and the like are left as they are.
_NOUNS = ((re.compile(r"\bforskrifter\b", re.IGNORECASE), "lover"),
          (re.compile(r"\b(?:forskrift|(?:delegerings)?vedtak|instruks|meddelelse|kunngjøring|(?:kgl\.?\s*)?res\.|resolusjon)(?=\s|$)", re.IGNORECASE), "lov"))
_ACT_DATE = re.compile(r"^(?:law|forskrift):(\d{4}-\d{2}-\d{2})")

SECTION_ID = "the section the note stands under, when it is a row of section; also a chapter that is itself a row of section and has no section in it"

SECTION_CHANGE = Table(
    name="section_change", sources=("laws_pack",),
    description="One act named in a note Lovdata writes about what has changed a part of a law, or its title.",
    key=("id",), indexes=(("section_id", "act_date"), ("document_id", "act_id"), ("act_id",)),
    columns=(
        Column("id", nullable=False, description="{note id}#{place of the link in the note, from 1}"),
        Column("document_id", nullable=False), Column("section_id", description=SECTION_ID),
        Column("stands_under", nullable=False, description="section, chapter, future_section, document_change, document or title (the note in the header on what changed the law's title)"),
        Column("anchor", description="the id of the element the note stands under, as the pack writes it"),
        Column("act_id", description="the act as a document id, law:… or forskrift:…, when the link is to a law or regulation"),
        Column("act_href", nullable=False, description="the link as written"),
        Column("act_date", description="the date in the act's id"),
        Column("role", description="amending_act, commencement or another role the note reader gives"),
        Column("note", nullable=False, description="the note's words, as written"),
    ))

REGULATION_CHANGE_NOTE = Table(
    name="regulation_change_note", sources=("regulations_pack",),
    description="A link, in a note Lovdata writes under a part of a regulation, to the act the regulation's header names as the one that changed it last. Other links in the notes are not here.",
    key=("id",), indexes=(("section_id",), ("document_id", "act_id")),
    columns=(
        Column("id", nullable=False, description="{document id}#{place of the note in the file}#{place of the link in the note}, both from 1"),
        Column("document_id", nullable=False), Column("section_id", description=SECTION_ID),
        Column("stands_under", nullable=False, description="section, chapter (also an annex or a part), future_section or document"),
        Column("anchor", description="the id of the element the note stands under, as the pack writes it"),
        Column("act_id", nullable=False), Column("act_href", nullable=False, description="the link as written"),
        Column("role", nullable=False, description="amending_act, commencement or another role the note reader gives"),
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
               description="sections of the document whose note names this act; a note under a chapter or an annex is counted only when that part is itself a section"),
    ))

TABLES = (SECTION_CHANGE, REGULATION_CHANGE_NOTE, DOCUMENT_CHANGE)


def _document_id(kind: str, date: str, number: str | None) -> str:
    return f"{'law' if kind == 'lov' else 'forskrift'}:{date}-{int(number) if number else 0}"


def _with_sections_in_them(sections: set[str]) -> set[str]:
    """The ids that have another section in them: an anchor names the headings a part is under, outermost first."""
    return {":".join((head, anchor[:at])) for head, _, anchor in (s.rpartition(":") for s in sections) for at, sign in enumerate(anchor) if sign == "-"}


def _section_of(document: str, stands_under: str, anchor: str | None, sections: set[str], holding: set[str]) -> str | None:
    """The row of ``section`` a note stands under: a section, or a chapter that is the section itself and holds no other."""
    section = f"section:{document.split(':', 1)[1]}:{anchor}"
    if section not in sections or stands_under not in ("section", "chapter") or (stands_under == "chapter" and section in holding):
        return None
    return section


def _roles(note: Any) -> list[str]:
    """The role of each link in a note under a regulation: the reader of notes under laws, with the words for the acts put as it knows them."""
    def plain(words: str) -> str:
        for noun, known in _NOUNS:
            words = noun.sub(known, words)
        return words
    # The noun often stands inside the link ("ved <a>forskrifter 5 nov 2004 nr. 1448</a>"), and is then read with the words before it.
    inside = [(before, plain(" ".join(link.get_text().split()[:1])), section_notes.starts_with_a_day(link.get_text()))
              for before, link in section_notes._parts(note)]
    return section_notes.roles([(plain(before) + (" " + noun if noun in ("lov", "lover") else ""), day) for before, noun, day in inside])


def last_change_notes(item: tuple[str, str]) -> tuple[str, list[dict[str, Any]]] | None:
    """A regulation's id, and each link in its notes to an act that its header names as the one that changed it last. None when the header names none."""
    _name, markup = item
    head = markup[:markup.find("</header>")] if "</header>" in markup else markup[:20000]
    found, dokid = _BY.search(head), _DOKID.search(head)
    if not found or not dokid:
        return None
    last = {_document_id(href.split("/")[0], date, number) for href, date, number, _from in _LINK.findall(found.group(1))}
    rows: list[dict[str, Any]] = []
    if last and "changesToParent" in markup:
        root = lxml_html.document_fromstring(markup.encode("utf-8"), parser=lxml_html.HTMLParser(encoding="utf-8"))
        for position, element in enumerate(root.find_class("changesToParent"), start=1):
            targets = [_HREF.match(a.get("href") or "") for a in element.iter("a")]
            acts = [_document_id(*t.groups()) if t else None for t in targets]
            if not last & set(acts):
                continue
            parent = element.getparent()
            under = next((section_notes.PARENT_KINDS[c] for c in (parent.get("class") or "").split() if c in section_notes.PARENT_KINDS), "document")
            roles = _roles(BeautifulSoup(lxml_html.tostring(element, encoding="unicode", with_tail=False), "html.parser"))
            for place, (target, act, role) in enumerate(zip(targets, acts, roles, strict=True), start=1):
                if act in last:
                    rows.append({"place": f"{position}#{place}", "stands_under": under, "anchor": parent.get("id"), "act_id": act, "act_href": target.group(0),
                                 "role": role, "note": " ".join(element.text_content().split())})
    return _document_id(*dokid.groups()), rows


def run(build: Build, options: Mapping[str, Any]) -> None:
    documents = {r["id"] for r in build.rows("document")}
    sections = {r["id"] for r in build.rows("section")}
    holding = _with_sections_in_them(sections)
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
                "section_id": _section_of(note["law"], note.get("parent_kind") or "document", note.get("parent_anchor"), sections, holding),
                "stands_under": note.get("parent_kind") or "document", "anchor": note.get("parent_anchor"),
                "act_id": target, "act_href": link["href"], "act_date": date.group(1) if date else None, "role": link.get("role"), "note": note["text"],
            })
    build.add(SECTION_CHANGE, rows)

    in_regulations: list[dict[str, Any]] = []
    for read in Kept.from_environment("regulation-change-notes", [Path(__file__)]).each_on_all_cores(_members(Path(build.input("regulations_pack").path)), last_change_notes):
        for row in read[1] if read and read[0] in documents else ():
            in_regulations.append({"id": f"{read[0]}#{row.pop('place')}", "document_id": read[0],
                                   "section_id": _section_of(read[0], row["stands_under"], row["anchor"], sections, holding), **row})
    build.add(REGULATION_CHANGE_NOTE, in_regulations)

    named: Counter[tuple[str, str]] = Counter()  # (document, act) -> sections of the document whose note names the act
    for document, act, _section in {(r["document_id"], r["act_id"], r["section_id"]) for r in (*rows, *in_regulations) if r["section_id"] and r["act_id"]}:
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
    header = {(r["document_id"], r["act_id"]) for r in unique}
    build.check_none("changes: a note under a regulation is a row only when it names the act in the regulation's header", [r["id"] for r in in_regulations if (r["document_id"], r["act_id"]) not in header])
    build.check_none("changes: every note under a section of a regulation stands under a section that is a row", [r["id"] for r in in_regulations if r["stands_under"] == "section" and not r["section_id"]])
    build.check("changes: the packs are not without changes", bool(rows) and bool(unique), f"{len(rows)} links in notes, {len(unique)} acts in headers")
    build.notes["changes"] = {
        "notes": len(notes), "links_in_notes": len(rows), "links_under_a_section": sum(1 for r in rows if r["section_id"]),
        "sections_with_a_note": len({r["section_id"] for r in rows if r["section_id"]}),
        "notes_on_a_title": sum(1 for n in notes if n.get("parent_kind") == "title"), "laws_with_a_note_on_the_title": len({n["law"] for n in notes if n.get("parent_kind") == "title"}),
        "links_to_a_law_or_regulation": sum(1 for r in rows if r["act_id"]),
        "headers_naming_a_last_change": headers_with_a_change, "documents_with_a_last_change": len({r["document_id"] for r in unique}),
        "headers_whose_document_is_not_in_the_graph": not_in_graph,
        "links_to_the_last_change_under_a_part_of_a_regulation": dict(sorted(Counter(r["stands_under"] for r in in_regulations).items())),
        "newest_change_in_force": max((r["in_force"] for r in unique if r["in_force"]), default=None),
        "what_is_not_here": "what a change said (the packs hold the law as it stands); what the notes under regulations say of any change but the last; changes after the date of the packs",
    }
