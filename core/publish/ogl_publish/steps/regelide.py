"""Regel-IDE's open service catalogue, set on the sections it names (issue #209).

Regel-IDE is a catalogue of public services for families with a seriously ill child, curated by FinnurO and published
in CPSV-AP-NO with NLOD 2.0 stated in its own data. The connector ``public_services`` reads one pinned file of it
(``python -m public_services regelide``); this step reads what the connector wrote.

- **It is a machine proposal, not a public body's catalogue.** The catalogue says of itself that a program made it and
  that an AI checked it, not a person. Every row is ``suggested`` and ``unreviewed``, carries ``generated_by``, and a
  hard check holds it there. The catalogue does not name the model; ``generated_by`` says so instead of guessing.
- **Each legal basis is an ELI address at section level.** It is set on a section of this build only when the ELI of
  a document in the build is the ELI's document part, and exactly one section of that document has the number. Every
  other address is kept with the reason it was not set, and counted. Nothing is guessed: no near number, no other
  document of the same date.
- **No person is named.** The catalogue's contact points and anything about who made or checked it are not read. The
  actor catalogue of the same repository states no licence and is not read at all.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "regelide"
# The terms the build states for the input. The catalogue states NLOD 2.0 in its own data, so the licence is verified; run() checks the statement again.
SOURCE, LICENCE, ATTRIBUTION = "regel-ide (FinnurO), read by public_services", "NLOD-2.0", "Kilde: Regel-IDE, åpen tjenestekatalog (FinnurO)"
COVERS = ("the pinned commit and file sha256 from the connector's manifest, and the service and legal-link records "
          "without the time of each fetch")
NOT_MAPPED = ("not_a_section_eli", "document_not_in_build", "section_not_in_document", "section_number_not_unique")
ELI_RE = re.compile(r"^(?P<document>https://lovdata\.no/eli/(?:lov|forskrift)/\d{4}/\d{2}/\d{2}/\d+)(?:/[a-z]{3})?(?:/§(?P<number>[^/]+))?$")

SERVICE = Table(
    name="regelide_service", sources=(INPUT,),
    description="A public service as Regel-IDE's open catalogue describes it: a machine proposal checked by an AI, not by a person, and not a public body's register.",
    key=("id",),
    columns=(
        Column("id", nullable=False, description="service:regelide:{the catalogue's identifier}"),
        Column("uri", nullable=False, description="the service's address in the catalogue"),
        Column("title", nullable=False), Column("description", description="the catalogue's own words, written by a program"),
        Column("authorities", "json", nullable=False, description="the bodies the catalogue names as competent: name and organisation number where it gives one"),
        Column("life_events", "json", nullable=False, description="the life events the catalogue groups the service under, by title"),
        Column("legal_bases", "integer", nullable=False, description="the section addresses the catalogue states for the service"),
        Column("legal_bases_in_build", "integer", nullable=False, description="of those, the ones set on a section of this build"),
        Column("generated_by", nullable=False, description="what made the entry, as the catalogue states it"),
        Column("link_class", nullable=False, description="suggested on every row"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

BASIS = Table(
    name="regelide_service_basis", sources=(INPUT,),
    description="One section address (Lovdata ELI) Regel-IDE states as legal basis for a service, set on a section of this build where it maps exactly.",
    key=("service_id", "eli"), indexes=(("section_id", "service_id"), ("document_id", "service_id")),
    columns=(
        Column("service_id", nullable=False), Column("eli", nullable=False, description="the address as the catalogue states it"),
        Column("ref", description="the catalogue's name for it, such as 'folketrygdloven § 9-10'"),
        Column("document_id", description="the document of this build whose ELI is the address's document part"),
        Column("section_number", description="the number after § in the address"),
        Column("section_id", description="the one section of the document with that number; empty when not mapped"),
        Column("in_build", "boolean", nullable=False),
        Column("not_mapped", description="why it is not set on a section: " + ", ".join(NOT_MAPPED)),
    ))

TABLES = (SERVICE, BASIS)


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _files(manifest: str | Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    path = Path(manifest)
    return (json.loads(path.read_text("utf-8")), _lines(path.parent / "regelide_services.jsonl"),
            _lines(path.parent / "regelide_legal_links.jsonl"))


def records_sha256(manifest: str | Path) -> str:
    """A checksum of what was read, not of when: the pin, and the records without their provenance."""
    pinned, services, links = _files(manifest)
    digest = hashlib.sha256(json.dumps({k: pinned.get(k) for k in ("commit", "file", "file_sha256")}, sort_keys=True).encode("utf-8") + b"\n")
    for record in services + links:
        digest.update(json.dumps({k: v for k, v in record.items() if k != "provenance"}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def _text(value: Mapping[str, str] | None) -> str | None:
    value = value or {}
    return next((value[k] for k in ("nb", "nn", "no", "und", "en") if value.get(k)), None) or next(iter(value.values()), None)


def generated_by(pinned: Mapping[str, Any]) -> str:
    return (f"Regel-IDE {pinned.get('catalogue_version') or '(no version stated)'}, {pinned.get('catalogue_modified') or 'no date stated'}: "
            "a machine proposal checked by an AI, as the catalogue states; the catalogue does not name the model")


def place(eli: str, documents: Mapping[str, str], sections: Mapping[tuple[str, str], list[str]]) -> dict[str, Any]:
    """Where an ELI address lands in this build, or why it does not. Exact matches only."""
    match = ELI_RE.match(urllib.parse.unquote(eli))
    if not match or not match["number"]:
        return {"document_id": None, "section_number": None, "section_id": None, "not_mapped": "not_a_section_eli"}
    number, document = match["number"].strip(), documents.get(match["document"])
    if document is None:
        return {"document_id": None, "section_number": number, "section_id": None, "not_mapped": "document_not_in_build"}
    found = sections.get((document, number), [])
    if len(found) != 1:
        return {"document_id": document, "section_number": number, "section_id": None,
                "not_mapped": "section_not_in_document" if not found else "section_number_not_unique"}
    return {"document_id": document, "section_number": number, "section_id": found[0], "not_mapped": None}


def run(build: Build, options: Mapping[str, Any]) -> None:
    pinned, services, links = _files(build.input(INPUT).path)
    build.state(INPUT, as_of=pinned.get("catalogue_modified"))
    documents = {r["eli"]: r["id"] for r in build.rows("document") if r.get("eli")}
    sections: dict[tuple[str, str], list[str]] = {}
    for row in build.rows("section"):
        sections.setdefault((row["document_id"], row["number"]), []).append(row["id"])
    made_by = generated_by(pinned)

    bases: dict[tuple[str, str], dict[str, Any]] = {}
    for link in links:
        eli = link.get("legal_resource_uri") or link.get("target_url")
        if eli and (link["service_id"], eli) not in bases:
            bases[(link["service_id"], eli)] = {"service_id": link["service_id"], "eli": eli, "ref": _text(link.get("legal_resource_title")),
                                                **place(eli, documents, sections)}
    basis_rows = [dict(b, in_build=b["section_id"] is not None) for b in bases.values()]

    service_rows = []
    for record in services:
        own = [b for b in basis_rows if b["service_id"] == record["id"]]
        service_rows.append({
            "id": record["id"], "uri": record["uri"], "title": _text(record.get("title")) or record["id"], "description": _text(record.get("description")),
            "authorities": [{"name": _text(a.get("name")), "organisation_number": a.get("id") if a.get("id_scheme") == "no-orgnr" else None}
                            for a in record.get("competent_authority") or [] if a.get("role") == "competent_authority"],
            "life_events": sorted({_text(e.get("label")) or e.get("uri") for e in record.get("events") or []}),
            "legal_bases": len(own), "legal_bases_in_build": sum(1 for b in own if b["in_build"]),
            "generated_by": made_by, "link_class": "suggested", "review_status": "unreviewed",
        })
    build.add(SERVICE, service_rows)
    build.add(BASIS, basis_rows)

    known = {r["id"] for r in service_rows}
    build.check("regelide: the connector's run passed its own checks", pinned.get("ok") is True, f"failures: {pinned.get('failures')}")
    build.check("regelide: the catalogue was read whole", len(service_rows) == pinned.get("services_in_file") and service_rows != [],
                f"{len(service_rows)} services read; the file holds {pinned.get('services_in_file')}")
    build.check("regelide: the catalogue states NLOD 2.0 for itself and every service",
                pinned.get("catalogue_licence") == "http://publications.europa.eu/resource/authority/licence/NLOD_2_0" and not pinned.get("services_without_nlod"),
                f"catalogue: {pinned.get('catalogue_licence')}; services without: {pinned.get('services_without_nlod')}")
    build.check("regelide: the catalogue is read at a pinned commit", bool(re.fullmatch(r"[0-9a-f]{40}", str(pinned.get("commit")))), str(pinned.get("commit")))
    build.check_none("regelide: every service is suggested, unreviewed and says what made it",
                     [r["id"] for r in service_rows if (r["link_class"], r["review_status"]) != ("suggested", "unreviewed") or not r["generated_by"]])
    build.check_none("regelide: every legal basis belongs to a service read", [b["eli"] for b in basis_rows if b["service_id"] not in known])
    build.check_none("regelide: a basis is either set on a section or says why not",
                     [b["eli"] for b in basis_rows if b["in_build"] == (b["not_mapped"] is not None) or (b["not_mapped"] and b["not_mapped"] not in NOT_MAPPED)])
    not_mapped = sorted({(b["eli"], b["not_mapped"]) for b in basis_rows if b["not_mapped"]})
    build.notes["regelide"] = {
        "commit": pinned.get("commit"), "file": pinned.get("file"), "file_sha256": pinned.get("file_sha256"),
        "catalogue_version": pinned.get("catalogue_version"), "catalogue_modified": pinned.get("catalogue_modified"),
        "catalogue_statement": pinned.get("catalogue_statement"), "generated_by": made_by,
        "services": len(service_rows), "legal_bases": len(basis_rows), "distinct_addresses": len({b["eli"] for b in basis_rows}),
        "addresses_mapped": len({b["eli"] for b in basis_rows if b["in_build"]}), "addresses_not_mapped": len(not_mapped),
        "not_mapped_by_reason": dict(Counter(reason for _, reason in not_mapped)),
        "not_mapped": [{"eli": eli, "reason": reason} for eli, reason in not_mapped],
        "sections_with_a_service": len({b["section_id"] for b in basis_rows if b["section_id"]}),
        "what_is_not_here": "the requirements, appeal bodies, channels and the catalogue's own sub-section (ledd) references; the actor catalogue; "
                            "contact points; review by a person",
    }
