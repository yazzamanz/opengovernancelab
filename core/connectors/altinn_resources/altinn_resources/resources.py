"""One record per resource in Altinn's resource registry, and the level of government of the body that owns it.

A resource is what access in Altinn is given to: a form or app, a message box, a data interface, a consent. Most
are not services people receive. The record keeps what the registry says and adds ``level``, read from
Enhetsregisteret for the organisation number the registry gives as owner, and a mark on owners whose name says test.
"""

from __future__ import annotations

import re
from typing import Any, Mapping

API = "https://platform.altinn.no/resourceregistry/api/v1/resource/resourcelist"
ENHET_API = "https://data.brreg.no/enhetsregisteret/api/enheter"
FDK_URI = "https://platform.altinn.no/resourceRegistry/"  # how Felles datakatalog writes the address of the same resource
LEVELS = ("stat", "fylkeskommune", "kommune", "interkommunalt", "kommunal_sektor", "statlig_eid_virksomhet", "kommunalt_eid_virksomhet")
# Organisation forms that say the level by themselves.
_BY_FORM = {"KOMM": "kommune", "FYLK": "fylkeskommune", "IKS": "interkommunalt", "STAT": "stat"}
# Institutional sector codes of Enhetsregisteret. 6100 is the state's own administration, 6500 kommune and fylkeskommune.
_BY_ADMINISTRATION_SECTOR = {"6100": "stat", "6500": "kommunal_sektor"}
# Sectors that say who owns an undertaking outside the administration itself: the state's business operations and
# state-owned companies, Norges Bank, state lending institutions; municipal enterprises and municipally owned companies.
_BY_OWNERSHIP_SECTOR = {"1110": "statlig_eid_virksomhet", "1120": "statlig_eid_virksomhet", "3100": "statlig_eid_virksomhet",
                        "3900": "statlig_eid_virksomhet", "1510": "kommunalt_eid_virksomhet", "1520": "kommunalt_eid_virksomhet"}
_TEST_RE = re.compile(r"\btest", re.IGNORECASE)


def resource_id(identifier: str) -> str:
    return f"altinn:resource:{identifier}"


def _own(unit: Mapping[str, Any]) -> tuple[str | None, str | None]:
    """What one unit's own form or administration sector says, and which of the two said it."""
    form = (unit.get("organisasjonsform") or {}).get("kode")
    sector = (unit.get("institusjonellSektorkode") or {}).get("kode")
    if form in _BY_FORM:
        return _BY_FORM[form], "organisation_form"
    if sector in _BY_ADMINISTRATION_SECTOR:
        return _BY_ADMINISTRATION_SECTOR[sector], "sector_code"
    return None, None


def level_of(unit: Mapping[str, Any] | None, parents: list[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """The level of government of one unit of Enhetsregisteret, and what it was read from.

    In this order: the unit's own organisation form (a kommune, a fylkeskommune, an interkommunalt selskap, the
    state) or administration sector; then the same for the units above it, nearest first (Husbanken is a unit
    under a ministry); then a sector that says who owns an undertaking (a state-owned company, Norges Bank, a
    municipally owned company). When none of these says, the level is null: a private company or an association
    is not placed. Nothing is read from the unit's name.
    """
    empty = {"level": None, "basis": "not_found_in_enhetsregisteret", "organisation_form": None, "sector_code": None, "sector_name": None, "read_from_unit": None}
    if not unit:
        return empty
    sector = unit.get("institusjonellSektorkode") or {}
    out = {**empty, "organisation_form": (unit.get("organisasjonsform") or {}).get("kode"), "sector_code": sector.get("kode"), "sector_name": sector.get("beskrivelse")}
    level, basis = _own(unit)
    if level:
        return {**out, "level": level, "basis": basis}
    for parent in parents or []:
        level, basis = _own(parent)
        if level:
            return {**out, "level": level, "basis": f"unit_above:{basis}", "read_from_unit": parent.get("organisasjonsnummer")}
    if out["sector_code"] in _BY_OWNERSHIP_SECTOR:
        return {**out, "level": _BY_OWNERSHIP_SECTOR[out["sector_code"]], "basis": "ownership_sector_code"}
    return {**out, "basis": "form_and_sector_do_not_say"}


def _text(value: Any) -> dict[str, str]:
    return {k: v for k, v in value.items() if isinstance(v, str) and v.strip()} if isinstance(value, dict) else {}


def build_resource(item: Mapping[str, Any], levels: Mapping[str, Mapping[str, Any]], retrieved_at: str, licence: str | None) -> dict[str, Any]:
    authority = item.get("hasCompetentAuthority") or {}
    orgnr = str(authority.get("organization") or "").strip()
    level = levels.get(orgnr) or {"level": None, "basis": "owner_has_no_organisation_number" if not orgnr else "not_looked_up",
                                  "organisation_form": None, "sector_code": None, "sector_name": None, "read_from_unit": None}
    names = " ".join(str(v) for v in (authority.get("name") or {}).values() if isinstance(v, str))
    return {
        "id": resource_id(item["identifier"]),
        "type": "altinn_resource",
        "identifier": item["identifier"],
        "uri_in_felles_datakatalog": FDK_URI + item["identifier"],
        "title": _text(item.get("title")),
        "description": _text(item.get("description")),
        "resource_type": item.get("resourceType"),
        "status_as_written": item.get("status"),
        "owner": {"id": orgnr or None, "id_scheme": "no-orgnr" if orgnr else None, "orgcode": authority.get("orgcode"), "name": _text(authority.get("name"))},
        "level": level["level"], "level_basis": level["basis"],
        "owner_organisation_form": level["organisation_form"], "owner_sector_code": level["sector_code"], "owner_sector_name": level["sector_name"],
        "level_read_from_unit": level["read_from_unit"],
        # Read from the owner's name, and only this: "Testdepartementet", "Basefarm TEST". A test owner is kept and marked.
        "owner_name_says_test": bool(_TEST_RE.search(names)),
        "available_for": list(item.get("availableForType") or []),
        "delegable": item.get("delegable"), "visible": item.get("visible"),
        "homepage": item.get("homepage") or None,
        "keywords": sorted({str(k.get("word")) for k in item.get("keywords") or [] if isinstance(k, dict) and k.get("word")}),
        "references": [{"source": r.get("referenceSource"), "type": r.get("referenceType"), "reference": r.get("reference")}
                       for r in item.get("resourceReferences") or [] if isinstance(r, dict)],
        "created_at": item.get("createdAt"), "updated_at": item.get("updatedAt"),
        "provenance": {"source": "altinn_resource_registry", "source_url": API, "licence": licence, "licence_verified": False,
                       "attribution": "Digitaliseringsdirektoratet, Altinn ressursregister", "retrieved_at": retrieved_at,
                       "level_source": "Brønnøysundregistrene, Enhetsregisteret" if level["organisation_form"] or level["sector_code"] else None},
    }
