"""Which sections the last change of a law or a central regulation touched, and what rests on each (issues #120 and #754, value case 7).

Nothing new is read. A document's header names the act that changed it last (``document_change``), and the note under a
section names the acts that have changed that section (``section_change`` for laws, ``regulation_change_note`` for
regulations). Where both name the same act, Lovdata itself says the act touched the section. This step puts those
together, one row per document, act and section, and counts what the build has resting on the section: reporting forms that state it as legal basis, the project's draft
service types read from it, and whether it is a candidate for a duty on a kommune.

**It is the pack of one day, not a comparison of two.** The step does not hold yesterday's text against today's.
It says what Lovdata's notes say about the act the header names. So:

- A section the act repealed whole can be gone from the pack, and then it has no row. A document whose last change names
  no section is counted in the notes and is not said to be unchanged.
- A note names an act for several reasons: the act changed the section, added it, or set when a change applies. The
  reader's word for it is kept (``roles``); what the change said is not here.
- A note can stand under a chapter, an annex or a whole document. It does not say which sections the act touched, so
  no section gets a row for it. The documents where only such a note names the last change are counted. A chapter with
  no numbered sections is itself the section (issue #1036), and a note under it gives that section its row.

**The day** (``applies_from``) is the section's own: parts of one act often take effect on other days than the rest. It is
read from what the note says right after the act, "(i kraft 1 jan 2027)", by the reader of coming changes. When the note
gives the act no day there, the day in the document's header stands, and ``day_from`` says so. A header can name several
acts with one day; it is then the act's only when the header writes it after that act. When the note says that the
day is not decided, or only that the section will be changed, there is no day. A note can give the act several days: the
latest that had come on the day of the pack is shown, else the first to come, and ``other_days`` has the rest. A part that
applies already, on a day nothing gives, leaves the row without a day: the days of the other parts are all in ``other_days``,
since one of them alone would say that nothing has changed before it (issue #1040).

**"Straks"** (issue #1089). Many acts take effect "straks", and Lovdata's note then often gives no day. With Norsk Lovtidend's announcements
(``announcements.jsonl``, written by the connector ``lovtidend`` beside its repeals) a row without a day has the act's own sentence
(``at_once``) and the day the act was announced (``announced``). The sentence never becomes a day here: ``applies_from`` stays null. It is taken only when it is about
the whole act, or names the section, and not when the note says that the day is not decided or that the change is still to come.

**The counts are of links, nothing more.** A form that states a changed section as its legal basis may need a look;
nothing here says that it does. The service types and duty candidates are this project's own unreviewed drafts.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .comingchanges import read_note
from .pastyear import days_of

KINDS = ("law", "forskrift")
DAY_FROM = ("note", "header")
ANNOUNCEMENTS, FILE = "announcements", "announcements.jsonl"
COVERS = "the records, in the file's order"
# The packs held 39,864 acts on 28 December 2026. Far fewer means a pack was not read whole.
FEWEST_ANNOUNCEMENTS = 35_000

CHANGED_SECTION = Table(
    name="changed_section", sources=("laws_pack", "regulations_pack"),
    description="A section of a law or central regulation whose note names the act the document's header says changed it last, with what rests on the section.",
    key=("document_id", "act_id", "section_id"), indexes=(("applies_from", "document_id"), ("section_id",)),
    columns=(
        Column("document_id", nullable=False), Column("kind", nullable=False, description="law or forskrift: what the document is"),
        Column("act_id", nullable=False, description="the act the header names as the one that changed the document last"),
        Column("section_id", nullable=False),
        Column("in_force", description="the header's date for when the last change of the document applies from; it can lie ahead"),
        Column("applies_from", description="the day the act's change applies from for this section; null when the note says it is not decided, or no day is given"),
        Column("day_from", description="where applies_from is read: note (Lovdata's note under the section) or header (the note gives the act no day); null without a day"),
        Column("other_days", "json", nullable=False, description="other days for the act and this section, when parts of its change apply from different days"),
        Column("announced", description="only for a row without applies_from: the day the act was announced in Norsk Lovtidend (its header's Kunngjort). It is not the day the change applies from. Null when the packs do not have the act"),
        Column("at_once", description="only for a row without applies_from: the act's own sentence that this takes effect at once (\"trer i kraft straks\"), word for word; null when none was read"),
        Column("roles", "json", nullable=False, description="what the note reader takes the act to be in the section's note: amending_act, commencement or another"),
        Column("forms", "integer", description="reporting forms that state the section as legal basis; empty when the build has no forms"),
        Column("service_types", "integer", description="the project's unreviewed service types read from the section; empty when the build has none"),
        Column("duty_candidates", "integer", description="1 when the section is an unreviewed candidate for a duty on a kommune; empty when the build has none"),
    ))

TABLES = (CHANGED_SECTION,)


def _bare(act: str) -> str:
    """An act's date and number, without what it is called: a note without its links does not say whether the act is filed as a law or a regulation."""
    date, number = act.split(":", 1)[1][:10], act.split(":", 1)[1][11:]
    return f"{date}-{int(number or 0)}"


def day_of(notes: Iterable[str], act: str, header: str | None, as_of: str | None) -> tuple[str | None, str | None, list[str]]:
    """The day the act's change applies from for the section the notes stand under, where it is read, and the other days the notes give."""
    named = [said for note in notes for said in read_note(note) if _bare(said["act"]) == _bare(act)]
    in_note = {day for said in named for timing, day, _who in said["times"] if timing == "in_force" and day}
    if not named:  # a note whose verb is not known to the reader, as "Endrt ved": the act's own bracket is read all the same
        in_note = days_of(act, notes)
    # The header's day is for a change the note gives no day of its own: not for one still to be decided, or one that is only said to come.
    applied = any(not said["coming"] and not any(timing in ("in_force", "not_decided") for timing, _day, _who in said["times"]) for said in named)
    without = not named and not in_note or applied
    if applied and header and as_of and header > as_of:  # a day that has not come is not the day of a part that applies already
        header = None
    if applied and not header:
        return None, None, sorted(in_note)
    days = in_note | ({header} if without and header else set())
    if not days:
        return None, None, []
    come = [d for d in days if as_of and d <= as_of]
    day = max(come) if come else min(days)
    return day, "note" if day in in_note else "header", sorted(days - {day})


def records_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _number(number: str | None) -> str:
    return re.sub(r"[§\s.]", "", number or "").lower()


def said_at_once(announcement: Mapping[str, Any], number: str, names: Iterable[str | None], only_document: bool) -> str | None:
    """The act's sentence on what takes effect "straks", when it is about the section with this number in the document with these names.

    A sentence that does not name the law is used only when the act changes no other document of the build."""
    for said in announcement["at_once"]:
        if said["sections"] is None:
            return said["words"]
        named = any((name or "").lower().startswith(said["law"]) or f"({said['law']}" in (name or "").lower() for name in names) if said["law"] else only_document
        if named and _number(number) in said["sections"]:
            return said["words"]
    return None


def run(build: Build, options: Mapping[str, Any]) -> None:
    section_document = {r["id"]: r["document_id"] for r in build.rows("section")}
    documents = {r["id"]: r for r in build.rows("document")}
    last = {(r["document_id"], r["act_id"]): r for r in build.rows("document_change")}

    roles: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    notes: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    elsewhere = set()   # documents where a note under a chapter, an annex or the whole document names the last change
    for change in (*build.rows("section_change"), *build.rows("regulation_change_note")):
        if not change["section_id"] and (change["document_id"], change["act_id"]) in last:
            elsewhere.add(change["document_id"])
        key = (change["document_id"], change["act_id"], change["section_id"])
        if change["section_id"] and change["act_id"] and key[:2] in last:
            if (role := change["role"] or "not_read") not in roles[key]:
                roles[key].append(role)
            if change["note"] not in notes[key]:
                notes[key].append(change["note"])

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
            if basis["section_id"] and basis["source"] != "state":   # what a kommune provides: the list is on its page
                types[basis["section_id"]].add(basis["service_type_id"])
    if with_duties:
        for candidate in build.rows("duty_candidate"):
            duties[candidate["section_id"]] += 1

    with_announcements = any(i.name == ANNOUNCEMENTS for i in build.inputs)
    announcements = {}
    if with_announcements:
        records = [json.loads(line) for line in Path(build.input(ANNOUNCEMENTS).path).read_text("utf-8").splitlines() if line.strip()]
        fewest = options.get("fewest_announcements", FEWEST_ANNOUNCEMENTS)
        build.check("changed sections: the packs of Lovtidend were read whole", len(records) >= fewest, f"{len(records)} announcements; at least {fewest}")
        announcements = {r["act"]: r for r in records}
    changed_by: dict[str, set[str]] = defaultdict(set)
    for change in (*build.rows("section_change"), *build.rows("regulation_change_note"), *build.rows("document_change")):
        if change["act_id"]:
            changed_by[change["act_id"]].add(change["document_id"])
    numbers = {r["id"]: str(r["number"]) for r in build.rows("section")}

    acts_in_header = Counter(document for document, _act in last)

    def day(document: str, act: str, section: str) -> dict[str, Any]:
        header = last[(document, act)]
        own, read_from, others = day_of(notes[(document, act, section)], act, header["from_date"] or (header["in_force"] if acts_in_header[document] == 1 else None), documents[document]["in_force_as_of"])
        announcement = announcements.get(act) if own is None else None
        at_once = None
        if announcement and "amending_act" in roles[(document, act, section)]:
            named = [said for note in notes[(document, act, section)] for said in read_note(note) if _bare(said["act"]) == _bare(act)]
            # With a part still to come, as § 5-1 of barnevernsloven has, one mention without a day is of the part that applies.
            if any(not said["coming"] and not any(timing == "not_decided" for timing, _day, _who in said["times"]) for said in named):
                d = documents[document]
                at_once = said_at_once(announcement, numbers[section], (d["title"], d["short_title"]), len(changed_by[act]) == 1)
        return {"applies_from": own, "day_from": read_from, "other_days": others, "announced": announcement["announced"] if announcement else None, "at_once": at_once}

    rows = [{"document_id": document, "kind": documents[document]["kind"], "act_id": act, "section_id": section, "in_force": last[(document, act)]["in_force"],
             **day(document, act, section), "roles": sorted(found),
             "forms": len(forms[section]) if with_forms else None, "service_types": len(types[section]) if with_types else None,
             "duty_candidates": duties[section] if with_duties else None}
            for (document, act, section), found in sorted(roles.items())]
    sources = CHANGED_SECTION.sources + (("forms", "form_links") if with_forms else ()) + (("service_types",) if with_types else ()) + (("kommune_duties",) if with_duties else ()) + ((ANNOUNCEMENTS,) if with_announcements else ())
    build.add(replace(CHANGED_SECTION, sources=sources), rows)

    per_change: dict[tuple[str, str], int] = defaultdict(int)
    for row in rows:
        per_change[(row["document_id"], row["act_id"])] += 1
    build.check_none("changed sections: every section stands in the document of its row", [r["section_id"] for r in rows if section_document.get(r["section_id"]) != r["document_id"]])
    build.check_none("changed sections: a last change has as many rows as the sections the changes step counted as naming the act",
                     [f"{document} {act}" for (document, act), change in last.items() if per_change[(document, act)] != change["sections_naming_the_act"]])
    build.check("changed sections: each count is there exactly when the build has what it counts",
                all((r["forms"] is not None) == with_forms and (r["service_types"] is not None) == with_types and (r["duty_candidates"] is not None) == with_duties for r in rows),
                f"forms: {with_forms}, service types: {with_types}, duty candidates: {with_duties}")
    build.check_none("changed sections: a row has a day exactly when it says where the day is read",
                     [f"{r['document_id']} {r['section_id']}" for r in rows if (r["applies_from"] is None) != (r["day_from"] is None) or r["day_from"] not in (None, *DAY_FROM)])
    build.check_none("changed sections: what an act says of \"straks\" stands only where no day is known, in the act's own words and with the day it was announced",
                     [f"{r['document_id']} {r['section_id']}" for r in rows if (r["at_once"] and not ("straks" in r["at_once"] and r["announced"])) or (r["applies_from"] and (r["at_once"] or r["announced"]))])
    build.check("changed sections: the laws are not without a changed section", any(r["kind"] == "law" for r in rows), f"{len(rows)} rows")

    def counted(kind: str) -> dict[str, Any]:
        own = [r for r in rows if r["kind"] == kind]
        listed, with_a_change = {r["document_id"] for r in own}, {document for document, _act in last if documents[document]["kind"] == kind}
        return {"rows": len(own), "documents": len(listed), "sections": len({r["section_id"] for r in own}),
                "documents_whose_last_change_names_no_section": len(with_a_change - listed),
                "of_them_named_in_a_note_elsewhere_in_the_document": len((with_a_change - listed) & elsewhere),
                "day_from": {where: sum(r["day_from"] == where for r in own) for where in DAY_FROM}, "without_a_day": sum(r["day_from"] is None for r in own),
                "without_a_day_and_the_act_says_at_once": sum(bool(r["at_once"]) for r in own) if with_announcements else None,
                "without_a_day_and_the_act_not_in_lovtidend": sum(r["day_from"] is None and not r["announced"] for r in own) if with_announcements else None,
                "sections_with_a_form": len({r["section_id"] for r in own if r["forms"]}) if with_forms else None,
                "forms_on_a_changed_section": len(set().union(*(forms[r["section_id"]] for r in own))) if with_forms else None,
                "sections_with_a_service_type": len({r["section_id"] for r in own if r["service_types"]}) if with_types else None,
                "sections_that_are_duty_candidates": len({r["section_id"] for r in own if r["duty_candidates"]}) if with_duties else None}

    build.notes["changed_sections"] = {
        **{kind: counted(kind) for kind in KINDS},
        "is": "what Lovdata's notes say about the act the header names; one pack, not a comparison of two",
        "what_is_not_here": "sections an act repealed whole and that are gone from the pack; which sections a note under a chapter, an annex or a whole document is about; "
                            "local regulations; what a change said; any change but the last",
    }
