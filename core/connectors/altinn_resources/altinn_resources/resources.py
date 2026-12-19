"""One record per resource in Altinn's resource registry, and the level of government of the body that owns it.

A resource is what access in Altinn is given to: a form or app, a message box, a data interface, a consent. Most
are not services people receive. The record keeps what the registry says and adds one thing: ``level``, read from
Enhetsregisteret for the organisation number the registry gives as owner.
"""

from __future__ import annotations

from typing import Any, Mapping

API = "https://platform.altinn.no/resourceregistry/api/v1/resource/resourcelist"
ENHET_API = "https://data.brreg.no/enhetsregisteret/api/enheter"
FDK_URI = "https://platform.altinn.no/resourceRegistry/"  # how Felles datakatalog writes the address of the same resource
LEVELS = ("stat", "fylkeskommune", "kommune", "interkommunalt", "kommunal_sektor", "annet")
# Organisation forms that say the level by themselves.
_BY_FORM = {"KOMM": "kommune", "FYLK": "fylkeskommune", "IKS": "interkommunalt", "STAT": "stat"}
# Institutional sector codes of Enhetsregisteret: 6100 is the state's own administration, 6500 kommune and fylkeskommune.
_STATE_SECTOR, _LOCAL_SECTOR = "6100", "6500"


def resource_id(identifier: str) -> str:
    return f"altinn:resource:{identifier}"


def level_of(unit: Mapping[str, Any] | None) -> dict[str, Any]:
    """The level of government of one unit of Enhetsregisteret, and what it was read from.

    The organisation form decides where it can (a kommune, a fylkeskommune, an interkommunalt selskap, the state).
    Otherwise the sector decides: the state's administration is ``stat``; the local sector without a form that
    tells kommune from fylkeskommune is ``kommunal_sektor``. Everything else is ``annet``. Nothing is read from
    the unit's name.
    """
    if not unit:
        return {"level": None, "basis": "not_found_in_enhetsregisteret", "organisation_form": None, "sector_code": None}
    form = (unit.get("organisasjonsform") or {}).get("kode")
    sector = (unit.get("institusjonellSektorkode") or {}).get("kode")
    if form in _BY_FORM:
        level, basis = _BY_FORM[form], "organisation_form"
    elif sector == _STATE_SECTOR:
        level, basis = "stat", "sector_code"
    elif sector == _LOCAL_SECTOR:
        level, basis = "kommunal_sektor", "sector_code"
    else:
        level, basis = "annet", "neither_form_nor_sector_says"
    return {"level": level, "basis": basis, "organisation_form": form, "sector_code": sector}


def _text(value: Any) -> dict[str, str]:
    return {k: v for k, v in value.items() if isinstance(v, str) and v.strip()} if isinstance(value, dict) else {}


def build_resource(item: Mapping[str, Any], levels: Mapping[str, Mapping[str, Any]], retrieved_at: str, licence: str | None) -> dict[str, Any]:
    authority = item.get("hasCompetentAuthority") or {}
    orgnr = str(authority.get("organization") or "").strip()
    level = levels.get(orgnr) or {"level": None, "basis": "owner_has_no_organisation_number" if not orgnr else "not_looked_up",
                                  "organisation_form": None, "sector_code": None}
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
        "owner_organisation_form": level["organisation_form"], "owner_sector_code": level["sector_code"],
        "available_for": list(item.get("availableForType") or []),
        "delegable": item.get("delegable"), "visible": item.get("visible"),
        "homepage": item.get("homepage") or None,
        "keywords": sorted({str(k.get("word")) for k in item.get("keywords") or [] if isinstance(k, dict) and k.get("word")}),
        "references": [{"source": r.get("referenceSource"), "type": r.get("referenceType"), "reference": r.get("reference")}
                       for r in item.get("resourceReferences") or [] if isinstance(r, dict)],
        "created_at": item.get("createdAt"), "updated_at": item.get("updatedAt"),
        "provenance": {"source": "altinn_resource_registry", "source_url": API, "licence": licence, "licence_verified": False,
                       "attribution": "Digitaliseringsdirektoratet, Altinn ressursregister", "retrieved_at": retrieved_at,
                       "level_source": "Brønnøysundregistrene, Enhetsregisteret" if level["basis"] in ("organisation_form", "sector_code", "neither_form_nor_sector_says") else None},
    }
