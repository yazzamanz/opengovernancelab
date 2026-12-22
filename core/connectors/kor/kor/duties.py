"""One reporting duty in KOR, and the laws, sections and regulations it states as its legal basis.

Kommunalt rapporteringsregister is kept by Brønnøysundregistrene (kommuneloven § 16-2, KOR-forskriften). The state body that
manages a duty reports it to the register. A duty here is a form or a data delivery, not a section of law: many can rest on
one section, and one can rest on several.

The register writes a legal basis the way Oppgaveregisteret does, so ``oppgaveregisteret.forms.legal_links`` reads it: one link
per law, section and regulation, and what was written is kept beside what was read. Nothing is inferred.

**What the figures are.** ``minutes_electronic`` and ``minutes_paper`` are the register's estimate of the time one submission
takes; its own page writes "minutter" after them. ``submissions_per_year`` is as the body wrote it, and bodies write it in two
ways: some give the sum for the country (357), some give what one kommune sends (1). They must not be multiplied into a total.

The register names bodies and forms. No field that could hold a person's name is read.
"""

from __future__ import annotations

import re
from typing import Any

from oppgaveregisteret.forms import _text, legal_links

API = "https://data.brreg.no/kommunalt-rapporteringsregister/api/rapporteringsplikter"
PREDICATE = "https://data.brreg.no/kommunalt-rapporteringsregister#lovhjemmel"  # this connector's name for the source's field
ATTRIBUTION = "Brønnøysundregistrene, Kommunalt rapporteringsregister"
HOW_IT_COMES = {"periodisk": "periodic", "hendelse": "event", "soknad": "application"}


def owner_number(item: dict[str, Any]) -> str | None:
    return (item.get("virksomhet") or {}).get("organisasjonsnummer") or None


def build_duty(item: dict[str, Any], owner_name: str | None, retrieved_at: str, licence: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """One record (``type: kor_duty``) and its stated legal links."""
    uuid = item["uuid"]
    duty_id, page = f"kor:{uuid}", f"{API}/{uuid}"
    provenance = {"source": "brreg-kor", "source_url": API, "source_uri": page, "licence": licence["claimed"], "licence_verified": licence["verified"],
                  "attribution": ATTRIBUTION, "retrieved_at": retrieved_at}
    links = legal_links(item, duty_id, page, provenance, PREDICATE)
    how, estimate, group = item.get("rapporteringstyper") or {}, item.get("belastningsestimat") or {}, item.get("maalgruppe") or {}
    other = item.get("annenHjemmel") or {}
    approved = re.match(r"\d{4}-\d{2}-\d{2}", str(item.get("godkjenningsdato") or ""))
    duty = {
        "type": "kor_duty", "id": duty_id, "identifier": uuid, "uri": page, "name": _text(item.get("navn")), "number": _text(item.get("nummer")),
        "owner": {"id": owner_number(item), "id_scheme": "no-orgnr", "name": owner_name},
        "purpose": _text(item.get("formaal")), "approved_on": approved.group(0) if approved else None,
        "how_it_comes": [ours for theirs, ours in HOW_IT_COMES.items() if how.get(theirs)],
        "times_per_year": (how.get("periodisk") or {}).get("rapporteringshyppighet"),
        "areas": [_text(a.get("beskrivelse")) or a["kode"] for a in item.get("rapporteringsomraader") or []],
        "organisation_forms": {o["kode"]: o.get("antall") for o in group.get("organisasjonsformer") or []},
        "minutes_electronic": estimate.get("elektronisk"), "minutes_paper": estimate.get("manuell"), "submissions_per_year": estimate.get("innsendelserPrAar"),
        "other_basis": [t for t in [*(_text(g.get("beskrivelse")) for g in other.get("grunnlag") or []), _text(other.get("annetGrunnlag"))] if t],
        "web_addresses": [a for a in item.get("nettadresser") or [] if isinstance(a, str)],
        "legal_link_count": len(links), "provenance": provenance,
    }
    return duty, links
