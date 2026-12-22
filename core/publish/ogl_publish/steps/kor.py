"""The reporting duties the state has put on kommuner, as Kommunalt rapporteringsregister (KOR) states them (issue #235).

Brønnøysundregistrene keeps the register (kommuneloven § 16-2, KOR-forskriften). The connector ``kor`` reads it, and
``ogl_ontology.links.asserted`` looks every stated legal basis up in Lovdata's packs. Nothing is inferred here: a link is the
register's own statement, and no link is made from a duty's name or purpose.

**Licence.** ``licence_verified`` follows what the connector wrote on each record. It is true only when the connector, in that run,
read Brønnøysundregistrene's own entry for the register in Felles datakatalog and it stated NLOD 2.0.

Each basis that lands on a section is set beside this project's drafts: whether the section is a duty candidate, and whether the
reporting reader marks it. That is a comparison of two lists, not a judgement of either.

**A basis that is not in the packs is never called repealed.** ``target_status`` says ``not_in_current_pack`` and nothing more.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .forms import COVERS, _lines, live_address, records_sha256  # noqa: F401  (the time of fetching is left out of the checksum in the same way)

DUTIES, LINKS = INPUTS = ("kor_duties", "kor_links")
# The register holds 79 on 22 December 2026. Far fewer means that it was not read whole.
FEWEST_DUTIES = 40
HOW_IT_COMES = ("periodic", "event", "application")

KOR_DUTY = Table(
    name="kor_duty", sources=(DUTIES,),
    description="A reporting duty the state has put on kommuner or fylkeskommuner, as Kommunalt rapporteringsregister states it: a form or a data delivery, not a section of law.",
    key=("id",), indexes=(("owner_name", "id"),),
    columns=(
        Column("id", nullable=False, description="kor:{the register's id for the duty}"), Column("title", nullable=False, description="the duty's own name in the register"),
        Column("number", description="the owner's own number, where it has one"),
        Column("owner_name", description="the body that manages the duty, by its name in Enhetsregisteret; empty when that register has no body with the number"),
        Column("owner_organisation_number"),
        Column("purpose", description="the purpose as the register states it"),
        Column("areas", "json", nullable=False, description="the register's areas"),
        Column("how_it_comes", "json", nullable=False, description="periodic, event or application"),
        Column("times_per_year", "real", description="for a periodic duty, as the register states it"),
        Column("deadlines", "json", nullable=False, description="the deadlines in a year, as month-day"),
        Column("timing_as_written", description="more on when it is sent in, in the register's free text"),
        Column("asks_for", "json", nullable=False, description="the register's kinds of information asked for"),
        Column("asks_for_as_written", description="other information asked for, in the register's free text"),
        Column("attachments_as_written", description="attachments it requires, in the register's free text"),
        Column("reuses", "json", nullable=False, description="the data sources the register names for the duty"),
        Column("medium", description="electronic, on paper or both, in the register's words"), Column("audience_note", description="more on whom it falls on, in the register's free text"),
        Column("organisation_forms", "json", nullable=False, description="how many units of each kind the register says it falls on: KOMM kommuner, FYLK fylkeskommuner, KF and FKF their companies"),
        Column("minutes_electronic", "integer", description="the register's estimate of the minutes one electronic submission takes; 0 can mean that none is stated"),
        Column("minutes_paper", "integer", description="the same on paper"),
        Column("submissions_per_year", "integer", description="as the body wrote it: some give the sum for the country, some what one kommune sends. Not to be multiplied into a total"),
        Column("other_basis", "json", nullable=False, description="a basis that is not a law, such as a budget decision"),
        Column("web_address", description="the first web address the register gives that is not known to be dead; when all are, the first"),
        Column("web_link_not_found_on", description="the day that address was tried and answered 404 or 410; empty when it did not"),
        Column("register_page", description="the duty's page in the register, for a person to read"),
        Column("approved_on", description="the day the register last approved the entry"),
        Column("source_uri", nullable=False, description="the duty's address in the register's API"),
        Column("legal_bases", "integer", nullable=False), Column("legal_bases_in_the_packs", "integer", nullable=False),
    ))

KOR_LINK = Table(
    name="kor_link", sources=(LINKS, DUTIES, "kommune_duties"),
    description="One legal basis a duty in KOR states, looked up in Lovdata's packs. The register's own statement; nothing is inferred.",
    key=("id",), indexes=(("to_id", "duty_id"), ("to_document_id", "duty_id"), ("duty_id", "id")),
    columns=(
        Column("id", nullable=False), Column("duty_id", nullable=False),
        Column("to_id", description="the section or document the basis lands on in this build; empty when it lands on none"),
        Column("to_kind", description="section, law or forskrift"), Column("to_document_id", description="the document the basis names, in this build or not"),
        Column("target_status", nullable=False, description="current, not_in_current_pack or unresolved, as the resolver gives it"),
        Column("section_number", description="the section the basis states, as read"), Column("reference_as_written"), Column("title_as_written"),
        Column("title_names_another_document", "boolean", description="the title the register writes and the title of the document its code names share no word"),
        Column("target_url", description="the address on lovdata.no that follows from the register's date code; for a person to open"),
        Column("on_the_duty_list", "boolean", description="whether the section is a duty candidate of this project; null when the basis lands on no section"),
        Column("on_the_reporting_list", "boolean", description="whether the reporting reader marks the section; null when the basis lands on no section"),
    ))

TABLES = (KOR_DUTY, KOR_LINK)


def licence_of(path: str | Path) -> tuple[str | None, bool]:
    """The licence the connector wrote on the records, and whether it read it from the publisher in the same run. Every record must say so."""
    stated = {(r["provenance"].get("licence"), r["provenance"].get("licence_verified") is True) for r in _lines(str(path))}
    return stated.pop() if len(stated) == 1 else (None, False)


def run(build: Build, options: Mapping[str, Any]) -> None:
    duties, links = _lines(build.input(DUTIES).path), _lines(build.input(LINKS).path)
    documents, sections = {r["id"] for r in build.rows("document")}, {r["id"] for r in build.rows("section")}
    approved = [d["approved_on"] for d in duties if d["approved_on"]]
    if approved:
        for name in INPUTS:
            build.state(name, as_of=max(approved))   # no time of fetching goes into the build
    lists = {column: {r["section_id"] for r in build.rows(table)} for column, table in (("on_the_duty_list", "duty_candidate"), ("on_the_reporting_list", "reporting_duty"))}

    rows = []
    for link in links:
        target = link.get("to")
        lands = target if target in sections or target in documents else None
        rows.append({
            "id": link["id"], "duty_id": link["from"], "to_id": lands, "to_kind": lands.split(":")[0] if lands else None, "to_document_id": link.get("to_document"),
            "target_status": link.get("target_status") or "unresolved", "section_number": link.get("section_number"),
            "reference_as_written": link.get("reference_as_written"), "title_as_written": link.get("title_as_written"),
            "title_names_another_document": link.get("title_as_written_names_another_document"), "target_url": link.get("target_url"),
            **{column: lands in listed if lands in sections else None for column, listed in lists.items()},
        })
    stated, landing = Counter(r["duty_id"] for r in rows), Counter(r["duty_id"] for r in rows if r["to_id"])
    build.add(KOR_DUTY, ({
        "id": d["id"], "title": d["name"], "number": d["number"], "owner_name": d["owner"]["name"], "owner_organisation_number": d["owner"]["id"], "purpose": d["purpose"],
        "areas": d["areas"], "how_it_comes": d["how_it_comes"], "times_per_year": d["times_per_year"], "organisation_forms": d["organisation_forms"],
        "minutes_electronic": d["minutes_electronic"], "minutes_paper": d["minutes_paper"], "submissions_per_year": d["submissions_per_year"],
        "other_basis": d["other_basis"], **live_address(d), "register_page": d.get("register_page"), **{k: d.get(k) or [] for k in ("deadlines", "asks_for", "reuses")},
        **{k: d.get(k) for k in ("timing_as_written", "asks_for_as_written", "attachments_as_written", "medium", "audience_note")}, "approved_on": d["approved_on"], "source_uri": d["uri"],
        "legal_bases": stated[d["id"]], "legal_bases_in_the_packs": landing[d["id"]],
    } for d in duties))
    build.add(KOR_LINK, rows)

    build.check("kor: the register was read whole", len(duties) >= FEWEST_DUTIES, f"{len(duties)} duties; at least {FEWEST_DUTIES}")
    build.check_none("kor: every stated basis belongs to a duty that is a row", sorted({r["duty_id"] for r in rows} - {d["id"] for d in duties}))
    build.check_none("kor: a basis the resolver calls current lands on a document or section of this build",
                     [r["id"] for r in rows if (r["target_status"] == "current") != bool(r["to_id"])])
    build.check_none("kor: the licence is marked verified only when every record says that the publisher stated it",
                     [name for name in INPUTS if build.input(name).licence_verified and not licence_of(build.input(DUTIES).path)[1]])
    named = {r["to_id"] for r in rows if r["to_kind"] == "section"}
    build.notes["kor"] = {
        "duties": len(duties), "owners": len({d["owner"]["id"] for d in duties}), "stated_bases": len(rows),
        "by_status": dict(Counter(r["target_status"] for r in rows)), "sections_named": len(named), "duties_that_name_a_section": len({r["duty_id"] for r in rows if r["to_kind"] == "section"}),
        "sections_on_the_duty_list": len(named & lists["on_the_duty_list"]), "sections_on_the_reporting_list": len(named & lists["on_the_reporting_list"]),
        "owners_not_in_enhetsregisteret": sorted({d["owner"]["id"] for d in duties if not d["owner"]["name"]}),
        "approved_first": min(approved, default=None), "approved_last": max(approved, default=None),
    }
