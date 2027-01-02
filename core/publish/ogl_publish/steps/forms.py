"""Reporting forms and the legal basis each one states (issue #117; value case 5, the narrow form).

Brønnøysund's Oppgaveregisteret lists the forms state bodies use to collect information from businesses, and each
form states its legal basis. The connector ``oppgaveregisteret`` reads the register, and ``ogl_ontology.links.asserted``
looks every stated basis up in Lovdata's packs. This step puts the two into tables. Nothing is inferred here: a link
is the register's own statement, and no link is made from a form's name or purpose.

**Licence.** The register's data is published by Brønnøysundregistrene, which publishes its open data under NLOD;
the terms for this API have not been confirmed by the publisher. The input is therefore marked
``licence_verified: false``, and ``reuse_basis`` names the ground on which it is used. The owner decided on 22 December
2026 that what a public body has published needs no licence, so no page warns that none is confirmed (AGENTS.md rule 6).

**A basis that is not in the packs is never called repealed.** The packs hold current laws and central regulations.
A local regulation was never in them, and a law may have been replaced; the register may also be out of date.
``target_status`` says ``not_in_current_pack`` and nothing more.

**What the form asks for and how long it takes** (the register's own words and numbers) are lifted into columns, so that
forms can be counted and compared on them. ``hours_per_year`` is worked out: minutes per submission times submissions per
year. Both numbers are the owning body's own estimates in the register; nobody has measured them.

**The ministry** of a form is the one Enhetsregisteret has above the body that owns it, found by the body's organisation number in
``core/publish/sources/public_bodies.jsonl`` (``scripts/public_bodies.py``, issue #1562). A body the register has under no ministry, such as
Avinor AS or a fund, gets none: nothing is guessed from the name.

The register names bodies and forms. No field that could name a person is read.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from ..build import Build
from ..tables import Column, Table
from . import publishedguidance
from .stateservices import BODIES, BODIES_FILE

INPUTS = ("forms", "form_links")
# The register has held about 900 forms. Far fewer means it was not read whole.
FEWEST_FORMS = 300

FORM = Table(
    name="form", sources=("forms", BODIES),
    description="A reporting form in Brønnøysund's Oppgaveregisteret: a form a state body uses to collect information from businesses.",
    key=("id",), indexes=(("owner_name", "id"),), search=("title", "purpose"),
    columns=(
        Column("id", nullable=False, description="service:brreg:{the register's id for the form}"),
        Column("number", description="the form's number as the register writes it, for example BR-1080"),
        Column("title", nullable=False), Column("owner_name", description="the body that owns the form"),
        Column("owner_organisation_number", description="that body's organisation number"),
        Column("purpose", description="the purpose as the register states it"),
        Column("units_stated", "integer", description="how many units the register says the form applies to"),
        Column("web_address", description="the first web address the register gives for the form, not tried by this step. A Microsoft Safe Links wrapper is taken off"),
        Column("register_page", description="the form's page in the register, for a person to read"),
        Column("approved_on", description="the day the register last approved the form"),
        Column("purposes", "json", nullable=False, description="the register's kinds of purpose: control, statistics, tax, other"),
        Column("asks_for", "json", nullable=False, description="the register's kinds of information the form asks for"),
        Column("asks_for_as_written", description="other information the form asks for, in the register's free text"),
        Column("attachments", "json", nullable=False, description="the register's kinds of attachment the form requires"),
        Column("attachments_as_written", description="the attachments in the register's free text"),
        Column("reuses", "json", nullable=False, description="the registers the form takes information from, as the register states them"),
        Column("occasions", "json", nullable=False, description="when the form is sent in: kind, times_per_year, deadlines (month-day), event, application, gives, leads_to and note"),
        Column("minutes_electronic", "integer", description="the register's estimate of the minutes one electronic submission takes"),
        Column("minutes_paper", "integer", description="the same on paper"),
        Column("submissions_per_year", "integer", description="the register's number of submissions a year, for the whole country"),
        Column("paper_share_pct", "integer", description="the share of submissions the register says comes on paper"),
        Column("hours_per_year", "real", description="worked out here: submissions times minutes, weighed by the share on paper when both times are given. An estimate built on the owning body's estimates"),
        Column("medium", description="electronic, on paper or both, in the register's words"),
        Column("languages", "json", nullable=False), Column("eea", description="whether the form follows from EEA rules, in the register's words"),
        Column("industries", "json", nullable=False, description="the industries it applies to: code and title"),
        Column("organisation_forms", "json", nullable=False), Column("only_with_employees", "boolean", nullable=False),
        Column("audience_note", description="more on whom the form applies to, in the register's free text"),
        Column("source_uri", nullable=False, description="the form's address in the register's API"),
        Column("legal_bases", "integer", nullable=False, description="the legal bases the form states"),
        Column("legal_bases_in_the_packs", "integer", nullable=False, description="of those, the ones that land on a document or section in this build"),
        Column("ministry", description="the ministry Enhetsregisteret has above the owning body, by its organisation number; empty when the register has none"),
        Column("ministry_source", "json", description="the unit that was looked up in Enhetsregisteret: unit, url and read_on; empty with the ministry"),
    ))

FORM_LINK = Table(
    name="form_link", sources=("form_links", "forms"),
    description="One legal basis a form states, looked up in Lovdata's packs. The register's own statement; nothing is inferred.",
    key=("id",), indexes=(("to_id", "form_id"), ("to_document_id", "form_id"), ("form_id", "id"), ("target_status", "id")),
    columns=(
        Column("id", nullable=False), Column("form_id", nullable=False),
        Column("to_id", description="the section or document the basis lands on in this build; empty when it lands on none"),
        Column("to_kind", description="section, law or forskrift"),
        Column("to_document_id", description="the document the basis names, in this build or not"),
        Column("in_build", "boolean", nullable=False, description="whether to_document_id is a document of this build"),
        Column("target_status", nullable=False, description="current, not_in_current_pack or unresolved, as the resolver gives it"),
        Column("section_number", description="the section the basis states, as read"),
        Column("reference_as_written"), Column("title_as_written"),
        Column("title_names_another_document", "boolean", description="the title the register writes and the title and short title of the document its code names share no word; "
               "null when there is nothing to compare. It marks and decides nothing: the register may have the wrong code or the wrong title, or only a misspelt one"),
        Column("may_be_a_span", "boolean", nullable=False, description="the reference is or may be a span of sections, which is not expanded"),
        Column("target_url", description="the address on lovdata.no the register writes or that follows from its date code; for a person to open"),
        Column("date_code_as_written", description="the register's date code for the law or regulation (LOV-…, FOR-…), as written; null where it gives none"),
        Column("regulation_with_the_same_number", description="where the code says law and no current law has its number: the central regulation that has it. The link still follows the code"),
    ))

TABLES = (FORM, FORM_LINK)


def _lines(path: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


COVERS = "the records, in the file's order, without the time each was fetched"


def records_sha256(path: str | Path) -> str:
    """A checksum of what the register says, not of when it was read.

    The connector writes the time of fetching into every record. With that time in the checksum, a night when the
    register changed nothing would still give a new build id and new files. The time is left out here, and only here.
    """
    digest = hashlib.sha256()
    for record in _lines(str(path)):
        if isinstance(record.get("provenance"), dict):
            record = dict(record, provenance={k: v for k, v in record["provenance"].items() if k != "retrieved_at"})
        digest.update(json.dumps(record, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def _as_day(written: Any) -> str | None:
    found = re.match(r"(\d{2})\.(\d{2})\.(\d{4})\b", str(written or ""))
    return f"{found.group(3)}-{found.group(2)}-{found.group(1)}" if found else None


# The fields the connector puts under ``content``, by what stands when an older file of forms does not have them.
_LISTS = ("purposes", "asks_for", "attachments", "reuses", "occasions", "languages", "industries", "organisation_forms")
_VALUES = ("asks_for_as_written", "attachments_as_written", "minutes_electronic", "minutes_paper", "submissions_per_year", "paper_share_pct",
           "hours_per_year", "medium", "eea", "audience_note")


def plain_address(address: str | None) -> str | None:
    """The page an address goes to, when it was copied out of an e-mail through Microsoft's Safe Links (issue #1046).

    Such an address goes by Microsoft's link check and can carry the recipient of the e-mail in its parameters. The register's
    fault stands on the list of errors in sources; the link shown is the address it wraps.
    """
    try:
        parts = urlsplit(address or "")
    except ValueError:   # an address the register has wrong, such as a bracket in the host, is shown as it stands
        return address
    if not (parts.hostname or "").endswith(".safelinks.protection.outlook.com"):
        return address
    wrapped = parse_qs(parts.query).get("url", [""])[0]
    return wrapped if wrapped.startswith(("https://", "http://")) else address


def _content(form: dict[str, Any]) -> dict[str, Any]:
    content = form.get("content") or {}
    return {**{k: content.get(k) or [] for k in _LISTS}, **{k: content.get(k) for k in _VALUES}, "only_with_employees": bool(content.get("only_with_employees")),
            "web_address": plain_address((form.get("web_addresses") or [None])[0]), "register_page": form.get("register_page"), "approved_on": _as_day(form.get("approved_as_written"))}


def _newest_approval(forms: list[dict[str, Any]]) -> str | None:
    """The newest time a form was approved, as the register writes it (``23.01.2025 09:22:19``), as a date."""
    return max((day for form in forms if (day := _as_day(form.get("approved_as_written")))), default=None)


def ministries_of(path: str | Path = BODIES_FILE) -> dict[str, dict[str, Any]]:
    """The ministry and its source for each organisation number the list of bodies has. A number the list has under two ministries is left out."""
    found: dict[str, dict[str, Any]] = {}
    torn: set[str] = set()
    for r in publishedguidance.rows_of(path):
        number = str(r["organisation_number"])
        if number in found and found[number]["ministry"] != r["ministry"]:
            torn.add(number)
        found.setdefault(number, {"ministry": r["ministry"], "ministry_source": {"unit": r["register_name"], "url": r["url"], "read_on": r["read_on"]}})
    return {n: v for n, v in found.items() if n not in torn}


def run(build: Build, options: Mapping[str, Any]) -> None:
    ministries = ministries_of(build.input(BODIES).path)
    forms, links = _lines(build.input("forms").path), _lines(build.input("form_links").path)
    documents = {r["id"] for r in build.rows("document")}
    sections = {r["id"] for r in build.rows("section")}
    # No time of fetching goes into the build (it would make every night a new build). What the build says about how
    # fresh the register is comes from the register's own records: the newest approval of a form.
    newest = _newest_approval(forms)
    if newest:
        for name in INPUTS:
            build.state(name, as_of=newest)

    rows: list[dict[str, Any]] = []
    for link in links:
        target, document = link.get("to"), link.get("to_document")
        lands = target if target in sections or target in documents else None
        rows.append({
            "id": link["id"], "form_id": link["from"], "to_id": lands,
            "to_kind": (target or "").split(":")[0] or None if target else None, "to_document_id": document, "in_build": document in documents,
            "target_status": link.get("target_status") or "unresolved", "section_number": link.get("section_number"),
            "reference_as_written": link.get("reference_as_written"), "title_as_written": link.get("title_as_written"),
            "title_names_another_document": link.get("title_as_written_names_another_document"),
            "may_be_a_span": bool(link.get("reference_may_be_a_span")), "target_url": link.get("target_url"),
            "date_code_as_written": link.get("date_code_as_written"), "regulation_with_the_same_number": (link.get("regulation_with_the_same_number") or {}).get("id"),
        })
    stated, landing = Counter(r["form_id"] for r in rows), Counter(r["form_id"] for r in rows if r["to_id"])
    build.add(FORM, ({
        "id": f["id"], "number": f.get("form_number"), "title": f["title"], "owner_name": (f.get("owner") or {}).get("name"),
        "owner_organisation_number": (f.get("owner") or {}).get("id"), "purpose": f.get("purpose"),
        "units_stated": (f.get("target_group") or {}).get("units_stated"), **_content(f),
        "source_uri": f["uri"], "legal_bases": stated[f["id"]], "legal_bases_in_the_packs": landing[f["id"]],
        **ministries.get(str((f.get("owner") or {}).get("id")), {"ministry": None, "ministry_source": None}),
    } for f in forms))
    build.add(FORM_LINK, rows)

    known = {f["id"] for f in forms}
    build.check_none("forms: every stated basis belongs to a form that is a row", sorted({r["form_id"] for r in rows} - known))
    build.check_none("forms: a basis the resolver calls current lands on a document or section of this build",
                     [r["id"] for r in rows if r["target_status"] == "current" and not r["to_id"]])
    build.check_none("forms: a basis that is not current lands on nothing",
                     [r["id"] for r in rows if r["target_status"] != "current" and r["to_id"] and not r["in_build"]])
    build.check("forms: the register is not empty", len(forms) >= FEWEST_FORMS and len(rows) >= FEWEST_FORMS,
                f"{len(forms)} forms, {len(rows)} stated bases; fewer than {FEWEST_FORMS} is not the register whole")
    build.check("forms: the licence is not said to be the publisher's own word", not any(build.input(n).licence_verified for n in INPUTS),
                "the publisher has not confirmed the terms for this API; licence_verified may be true only on the publisher's written word. The ground for reuse is reuse_basis (AGENTS.md rule 6)")
    build.notes["forms"] = {
        "forms": len(forms), "bodies": len({(f.get("owner") or {}).get("name") for f in forms}), "stated_bases": len(rows),
        "by_status": dict(Counter(r["target_status"] for r in rows)), "landing_on_a_section": sum(1 for r in rows if r["to_kind"] == "section" and r["to_id"]),
        "hours_per_year": round(sum(r["hours_per_year"] or 0 for r in build.rows("form"))), "forms_with_hours": sum(1 for r in build.rows("form") if r["hours_per_year"] is not None),
        "landing_on_a_document": sum(1 for r in rows if r["to_id"] and r["to_kind"] != "section"),
        "sections_with_a_form": len({r["to_id"] for r in rows if r["to_kind"] == "section" and r["to_id"]}),
        "documents_with_a_form": len({r["to_document_id"] for r in rows if r["in_build"]}),
        "forms_with_a_ministry": sum(1 for r in build.rows("form") if r["ministry"]),
        "bodies_without_a_ministry": sorted({r["owner_name"] or "" for r in build.rows("form") if not r["ministry"]}),
        "forms_with_a_basis_not_in_the_packs": len({r["form_id"] for r in rows if r["target_status"] == "not_in_current_pack"}),
        "licence": "NLOD claimed by the connector; not confirmed by the publisher for this API",
    }
