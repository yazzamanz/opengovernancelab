"""The amending acts' own markings of the sections they change (issue #206, after #119 and #72).

From 2024 on, every act in Norsk Lovtidend that lists the laws it changes also marks, in its own text, each part it
changes (``data-change-part="lov/1997-02-28-19/§22-9"`` and three more attributes). The connector ``lovtidend``
reads the markings (``python -m lovtidend changes``). This step looks each marked section up in the build's own
sections and keeps one row per act, section and kind of change: ``ENDRER_DEL`` in the law graph's words, made by
``ogl_ontology.lawchain.change_links``.

The note under a section (``section_change``) is Lovdata's other statement of what changed the section. Set against
the markings it leaves some acts out. Each row says whether the note names the act, so the history of a section can
add what the note leaves out and say where it comes from.

**The section is looked up, never made from the path.** A marking gives no row when it names a chapter, a part or
a whole law; a law not in the build; a section the build does not have under that number today; or a number that
the same act or a later one moves a whole section from or to, since the number may then mean another section. Those
are counted in the build notes, by kind.

**From which year.** The year from which every act that lists the laws it changes also marks the parts it changes is
read from the connector's manifest, which counts both per year (``every_act_marked_from``). It is not written here.
Before that year an act without markings has not thereby changed nothing, and the absence of a row says nothing.

**Licence.** The same open packs of Lovtidend as ``origin``: Lovdata's list of the files names no licence, so the
input has ``licence_verified: false``. The owner decided on 20 December 2026 that the source is used and named.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ogl_ontology.lawchain import change_links, every_act_marked_from, notes_against_markings

from ..build import Build
from ..tables import Column, Table
from .origin import records_sha256

INPUT = "law_changes"
MANIFEST = "law_changes.manifest.json"  # written by the connector beside law_changes.jsonl
COVERS = "the records, in the file's order, without the time of fetching and the checksum of the pack each was read from"
# On 21 December 2026 the markings of 2024 to 2026 alone gave 3,410 act and section pairs that the graph has (issue #206).
# Far fewer means a pack of Lovtidend was not read whole.
FEWEST_ROWS = 2_500

_ACT = re.compile(r"^law:(\d{4})-\d{2}-\d{2}-\d+$")

SECTION_CHANGE_MARKING = Table(
    name="section_change_marking", sources=(INPUT,),
    description="A section an amending act marks, in its own text in Norsk Lovtidend, as one it changes, with whether the note under the section names the act.",
    key=("id",), indexes=(("section_id",), ("act_id",)),
    columns=(
        Column("id", nullable=False, description="the id of the ENDRER_DEL link: act, section and kind of change"),
        Column("act_id", nullable=False, description="law:{date}-{number}, the act that carries the marking"),
        Column("section_id", nullable=False, description="the section of this build the marked number was looked up to"),
        Column("document_id", nullable=False, description="the law the section stands in"),
        Column("change", nullable=False, description="the kind the attribute names: change, add, move (from this section) or repeal"),
        Column("paths", "json", nullable=False, description="the marked paths as the act writes them, for example lov/1997-02-28-19/§22-9/ledd/2"),
        Column("in_note", "boolean", nullable=False, description="whether the note under the section names the act"),
        Column("source_file", nullable=False, description="the act's file in Lovtidend's pack"),
    ))

TABLES = (SECTION_CHANGE_MARKING,)


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def run(build: Build, options: Mapping[str, Any]) -> None:
    path = Path(build.input(INPUT).path)
    manifest_path = path.parent / MANIFEST
    manifest = json.loads(manifest_path.read_text("utf-8")) if manifest_path.exists() else {}
    build.check("markings: the connector's run passed its own checks", manifest.get("ok") is True,
                f"{manifest_path.name}: " + ("missing" if not manifest else f"ok is {manifest.get('ok')!r}"))
    written = ((manifest.get("outputs") or {}).get(path.name) or {}).get("sha256")
    same = written == hashlib.sha256(path.read_bytes()).hexdigest()
    # The file says when it was read, so its checksum is another one each time and is named only when the check fails (#432).
    build.check("markings: the manifest is the one written with the records", same,
                "the manifest names the checksum of the records" if same else f"the manifest names {written}")

    sections = build.rows("section")
    by_number: dict[tuple[str, str], list[str]] = defaultdict(list)
    for section in sections:
        by_number[(section["document_id"], str(section["number"]).lower())].append(section["id"])
    documents = {r["id"] for r in build.rows("document")}
    links, summary = change_links(_lines(path), documents, lambda document, number: list(by_number.get((document, number.lower()), [])))

    roles: dict[tuple[str, str], set[str | None]] = defaultdict(set)
    for r in build.rows("section_change"):
        if r["section_id"] and r["act_id"]:
            roles[(r["section_id"], r["act_id"])].add(r["role"])
    named = set(roles)
    section_document = {r["id"]: r["document_id"] for r in sections}
    rows = [{"id": link["id"], "act_id": link["from"], "section_id": link["to"], "document_id": section_document.get(link["to"]),
             "change": link["change"], "paths": link["paths"], "in_note": (link["to"], link["from"]) in named,
             "source_file": (link.get("provenance") or {}).get("file")} for link in links]
    build.add(SECTION_CHANGE_MARKING, rows)

    build.check("markings: the packs of Lovtidend were read whole", len(rows) >= FEWEST_ROWS, f"{len(rows)} rows; at least {FEWEST_ROWS}")
    build.check_none("markings: every row lands on a section of the build", [r["id"] for r in rows if r["document_id"] is None])
    build.check_none("markings: every act has the id of a law", sorted({r["act_id"] for r in rows if not _ACT.match(r["act_id"])}))
    build.check_none("markings: every row keeps the paths the act writes", [r["id"] for r in rows if not r["paths"]])

    by_year = manifest.get("by_year") or {}
    against = notes_against_markings(({"from": section, "to": act} for section, act in named), links, by_year)
    build.notes["markings"] = {
        "rows": len(rows), "acts": len({r["act_id"] for r in rows}), "sections": len({r["section_id"] for r in rows}),
        "every_act_marked_from": every_act_marked_from(by_year),
        "first_year_with_markings": manifest.get("first_year_with_markings"),
        "marked_changes_by_status": summary["by_status"],
        "pairs_by_year_of_the_act": against["by_year_of_the_act"],
        "pairs_not_named_in_the_note": len(against["not_named_in_the_note"]),
        # The note names the act, but only as the one that set when a change applies. No row is added for it; the page shows it because it marks the section.
        "pairs_the_note_names_only_as_commencement": len({(r["section_id"], r["act_id"]) for r in rows if roles.get((r["section_id"], r["act_id"])) == {"commencement"}}),
        "items_the_connector_could_not_read": manifest.get("items_not_read_count"),
        "is": "the sections each act marks as ones it changes, looked up in today's law; one row per act, section and kind of change",
        "what_is_not_here": "a marking of a chapter, a part or a whole law; a section not in today's law under that number; a number an act has "
                            "moved a whole section from or to since; what the change said",
    }
