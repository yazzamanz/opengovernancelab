"""Local regulations from Norsk Lovtidend avd. II, each with the sections it is made under (issue #276).

The connector ``lovtidend local`` reads Lovdata's open packs of avd. II: the regulations a kommune, a fylkeskommune or a
regional state body makes under a law (renovasjon, vann og avløp, feiing, parkering, hjortevilt, politivedtekter and
the like). This step puts them into two tables:

- ``local_regulation``, one row per regulation, with who made it and the area it applies to, as the header writes them;
- ``local_regulation_basis``, one row per link in the header's list of legal bases ("Hjemmel"), set on the section or
  the document of this build it names where that is a row of the build.

**It is Lovdata's statement.** The list of legal bases is the header's own (``basedOn``), not read from running text.
Who made the regulation is the words of the header's line, and the level (kommune or fylkeskommune) is set only when
those words name one of their bodies. The kommune is the one "Gjelder for" names, as the pack names it: the pack gives
no kommune number, and this step makes none.

**Nothing is called repealed.** The packs hold regulations as they were announced. A regulation missing from this
year's pack, or one that a later regulation changes, is not thereby repealed; the table has no column that says so.

**Counts only.** Nothing here ranks a kommune or a regulation.

**Licence.** The packs are from Lovdata's open data. Lovdata's list of the files names no licence for them, so the
input has ``licence_verified: false``, as for avd. I. The owner said yes on 26 December 2026 to these packs
from api.lovdata.no.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "local_regulations"
FIRST_YEAR = 2001
# The two packs held 22,713 regulations on 21 December 2026. Far fewer means a pack was not read whole.
FEWEST_REGULATIONS = 20_000
COVERS = "the records, in the file's order, without the time of fetching and the checksum of the pack each was read from"
LEVELS = ("kommune", "fylkeskommune")
PLACED = ("section", "document", "no_such_section", "several_sections", "not_in_build", "not_read")

_ID = re.compile(r"^forskrift:(\d{4})-\d{2}-\d{2}-\d+$")

LOCAL_REGULATION = Table(
    name="local_regulation", sources=(INPUT,),
    description="A local regulation announced in Norsk Lovtidend avd. II from 2001 on, with who made it and the area it "
                "applies to as Lovdata's header writes them.",
    key=("id",), indexes=(("kommune_name", "date"), ("issuer_level", "date"), ("date",)), search=("title",),
    columns=(
        Column("id", nullable=False, description="forskrift:{date}-{number}, from the header's FOR- id"),
        Column("legacy_id", nullable=False, description="the header's id as Lovdata writes it, FOR-YYYY-MM-DD-N"),
        Column("dokid", description="Lovdata's document id, LTII/forskrift/…"),
        Column("title", nullable=False), Column("short_title"),
        Column("date", nullable=False, description="the date in the regulation's id, YYYY-MM-DD"),
        Column("published", description="when Lovtidend announced it, as the header writes it"),
        Column("date_in_force_raw", description="the header's 'I kraft fra', as written"),
        Column("applies_to", description="the header's 'Gjelder for', as written: a kommune, several, or a county"),
        Column("issued_by", description="the words after 'Fastsatt av' in the header's line, as written, up to the first date written as day, month name "
                                        "and year (a date written another way stays in); where several bodies share that date, all of them; "
                                        "empty for 'ved kgl.res.' and any line of another shape"),
        Column("issuer_level", description="kommune or fylkeskommune when issued_by names one of their bodies; empty for a state body and anything else, "
                                           "and when issued_by names a state body before the first of theirs"),
        Column("kommune_name", description="the kommune 'Gjelder for' names, when it names exactly one and the issuer is a kommune body; as the pack names it, with no number"),
        Column("kommune_county", description="the county 'Gjelder for' names with that kommune, as written then"),
        Column("legal_basis_text", description="the header's line on who made it and under which law, as written"),
        Column("bases", "integer", nullable=False, description="links in the header's list of legal bases"),
        Column("bases_on_a_section", "integer", nullable=False, description="of those, links that land on a section of this build"),
        Column("changes", "json", nullable=False, description="the documents the header says it changes, as written (forskrift/…)"),
        Column("source_file", nullable=False, description="the file in Lovtidend's pack the header was read from"),
        Column("pack", nullable=False, description="the pack the file is in"),
    ))

LOCAL_REGULATION_BASIS = Table(
    name="local_regulation_basis", sources=(INPUT, "laws_pack", "regulations_pack"),
    description="One link in a local regulation's list of legal bases, set on the section or document of this build it names.",
    key=("id",), indexes=(("section_id", "regulation_id"), ("document_id", "regulation_id"), ("regulation_id", "ordinal")),
    columns=(
        Column("id", nullable=False, description="the regulation's id, a bar and the link's place in the list"),
        Column("regulation_id", nullable=False),
        Column("ordinal", "integer", nullable=False, description="the link's place in the header's list, from 1"),
        Column("href", nullable=False, description="the link as the header writes it, e.g. lov/1981-03-13-6/§26"),
        Column("document_id", description="law:… or forskrift:… the link names; empty when the link is of another shape"),
        Column("section_number", description="the number after § in the link, as written; empty when it names a whole document"),
        Column("section_id", description="the section of this build with that number in that document; empty unless placed is section"),
        Column("placed", nullable=False, description="section: one section of the document in this build has the number, upper and lower case read alike; document: "
                                                     "the link names the whole document, which is a row; no_such_section: the document "
                                                     "is a row and none of its sections has the number (not thereby repealed); "
                                                     "several_sections: more than one has it, and none is chosen; not_in_build: the "
                                                     "document is not a row of this build; not_read: the link is of another shape"),
    ))

TABLES = (LOCAL_REGULATION, LOCAL_REGULATION_BASIS)


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    """A checksum of what the records say, not of when or from which night's pack they were read."""
    digest = hashlib.sha256()
    for record in _lines(path):
        if isinstance(record.get("provenance"), dict):
            record = dict(record, provenance={k: v for k, v in record["provenance"].items() if k not in ("retrieved_at", "pack_sha256")})
        digest.update(json.dumps(record, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = _lines(build.input(INPUT).path)
    documents = {r["id"] for r in build.rows("document")}
    section_document = {r["id"]: r["document_id"] for r in build.rows("section")}
    numbered: dict[tuple[str, str], list[str]] = {}
    for row in build.rows("section"):
        # Lovdata writes the letter in a number both ways: § 15a-4 in a link, § 15A-4 in the document.
        numbered.setdefault((row["document_id"], str(row["number"]).lower()), []).append(row["id"])
    regulations: list[dict[str, Any]] = []
    bases: list[dict[str, Any]] = []
    for record in records:
        provenance = record.get("provenance") or {}
        on_a_section = 0
        links = record.get("legal_basis") or []
        for ordinal, link in enumerate(links, start=1):
            document, number, section = link.get("document"), link.get("section_number"), None
            found = numbered.get((document, number.lower()), []) if number else []
            if not link.get("read") or not document:
                placed = "not_read"
            elif document not in documents:
                placed = "not_in_build"
            elif not number:
                placed = "document"
            elif len(found) == 1:
                placed, section = "section", found[0]
            else:
                placed = "several_sections" if found else "no_such_section"
            on_a_section += placed == "section"
            bases.append({"id": f"{record['id']}|{ordinal}", "regulation_id": record["id"], "ordinal": ordinal, "href": link["href"],
                          "document_id": document, "section_number": number, "section_id": section, "placed": placed})
        regulations.append({
            "id": record["id"], "legacy_id": record["legacy_id"], "dokid": record.get("dokid"),
            "title": record.get("title") or record["legacy_id"], "short_title": record.get("short_title"), "date": record["date"],
            "published": record.get("published"), "date_in_force_raw": record.get("date_in_force_raw"),
            "applies_to": record.get("applies_to"), "issued_by": record.get("issued_by"), "issuer_level": record.get("issuer_level"),
            "kommune_name": record.get("kommune_name"), "kommune_county": record.get("kommune_county"),
            "legal_basis_text": record.get("legal_basis_text"), "bases": len(links), "bases_on_a_section": on_a_section,
            "changes": list(record.get("changes_documents") or []),
            "source_file": provenance.get("file") or "", "pack": provenance.get("pack") or "",
        })
    build.add(LOCAL_REGULATION, regulations)
    build.add(LOCAL_REGULATION_BASIS, bases)
    newest = max((r["date"] for r in regulations), default=None)
    if newest:
        build.state(INPUT, as_of=newest)

    build.check("local regulations: the packs of Lovtidend avd. II were read whole", len(regulations) >= options.get("fewest_local_regulations", FEWEST_REGULATIONS),
                f"{len(regulations)} regulations; at least {options.get('fewest_local_regulations', FEWEST_REGULATIONS)}")
    build.check_none("local regulations: every id is a regulation's, dated 2001 or later, and agrees with its date",
                     [r["id"] for r in regulations if not (found := _ID.match(r["id"])) or int(found.group(1)) < FIRST_YEAR
                      or r["id"][10:20] != r["date"]])
    build.check_none("local regulations: no regulation is there twice", [i for i, n in Counter(r["id"] for r in regulations).items() if n > 1])
    build.check_none("local regulations: every row names the file and pack it was read from", [r["id"] for r in regulations if not (r["source_file"] and r["pack"])])
    build.check_none("local regulations: a level is kommune or fylkeskommune, and only where the header names who made it",
                     [r["id"] for r in regulations if r["issuer_level"] is not None and (r["issuer_level"] not in LEVELS or not r["issued_by"])])
    build.check_none("local regulations: a kommune is named only for a regulation a kommune body made",
                     [r["id"] for r in regulations if r["kommune_name"] and r["issuer_level"] != "kommune"])
    build.check_none("local regulations: a link set on a section lands on a section of this build, in the document it names",
                     [b["id"] for b in bases if b["placed"] == "section" and section_document.get(b["section_id"]) != b["document_id"]])
    build.check_none("local regulations: only a link set on a section names a section",
                     [b["id"] for b in bases if b["placed"] != "section" and b["section_id"] is not None])
    build.check_none("local regulations: a link set on a document names a document of this build",
                     [b["id"] for b in bases if b["placed"] == "document" and b["document_id"] not in documents])
    build.check_none("local regulations: every link is placed in one of the known ways", [b["id"] for b in bases if b["placed"] not in PLACED])

    placed = Counter(b["placed"] for b in bases)
    build.notes["local_regulations"] = {
        "regulations": len(regulations), "first_year": FIRST_YEAR, "newest": newest,
        "by_issuer_level": dict(sorted(Counter(str(r["issuer_level"]) for r in regulations).items())),
        "with_one_kommune_named": sum(1 for r in regulations if r["kommune_name"]),
        "kommune_names": len({r["kommune_name"] for r in regulations if r["kommune_name"]}),
        "legal_basis_links": len(bases), "links_by_placement": dict(sorted(placed.items())),
        "sections_with_a_local_regulation": len({b["section_id"] for b in bases if b["placed"] == "section"}),
        "regulations_without_a_link": sum(1 for r in regulations if not r["bases"]),
        "what_is_not_here": "regulations announced before 2001; a kommune number (the pack gives none); whether a regulation "
                            "is still in force (a regulation missing from this year's pack is not thereby repealed)",
    }
