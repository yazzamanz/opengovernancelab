"""Forms in Oppgaveregisteret and the laws, sections and regulations each form states as its legal basis.

The register lists the forms state bodies use to collect information from businesses. Each form states its legal
basis: a law by Lovdata's date code (``LOV-2022-05-12-28``), a reference in free text (``§§ 3-2b, 8-2``) and the
regulations under that law. This module turns one form into a form record and one ``service_legal_link`` per
law, section and regulation it states. The links have the shape the public-service connector writes, so
``ogl_ontology.links.asserted`` resolves them without change.

Nothing is inferred. A section is read only after a ``§`` sign. A reference that names no section gives one link
to the law. What the source wrote is kept beside what was read (``reference_as_written``, ``date_code_as_written``).

The register names bodies and forms, not persons. No field that could hold a person's name is read.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

API = "https://data.brreg.no/oppgaveregisteret/api/skjema"
FORM_PAGE = API + "/{guid}"
PREDICATE = "https://data.brreg.no/oppgaveregisteret#lovhjemmel"  # this connector's name for the source's field
_CODE_RE = re.compile(r"^(LOV|FOR)-(\d{4})-(\d{2})-(\d{2})(?:-(\d{1,5}))?$")
_URL_IN_REFERENCE_RE = re.compile(r"https?://(?:www\.)?lovdata\.no/\S+", re.IGNORECASE)
_NUMBER = r"\d+\s?[a-zæøå]-\d+[a-zæøå]?|\d+[a-zæøå]?(?:-\d+[a-zæøå]?){0,2}"  # 2 A-1, or 19, 3a, 3-2b, 3-3-1
_FIRST_RE = re.compile(r"\s*(" + _NUMBER + r")(?![\w.-]*\d)", re.IGNORECASE)
_NEXT_RE = re.compile(r"\s*(?:,|og|samt|/|eller)\s*(" + _NUMBER + r")(?![\w.-]*\d)", re.IGNORECASE)
# Parts of a reference that hold a number which is not a section number.
_NOT_A_SECTION_RE = re.compile(
    r"\(\d+\)|\bnr\.?\s*\d+\w?(?:\s*(?:,|og|til|-|–)\s*\d+\w?\b(?!-))*|\b(?:første|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende)"
    r"(?:\s*(?:,|og)\s*(?:første|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende))*\s+"
    r"(?:ledd|punktum)|\b\d+\.\s*(?:ledd|punktum)|\bbokstav\s+\w\b|\bkap(?:ittel|\.)?\s*\d+\w?", re.IGNORECASE)


def lovdata_url(date_code: str | None) -> str | None:
    """The Lovdata address of a law or regulation from the register's date code, or None when it is not one."""
    found = _CODE_RE.match((date_code or "").strip())
    if not found:
        return None
    kind, year, month, day, number = found.groups()
    stem = f"{year}-{month}-{day}" + (f"-{int(number)}" if number else "")
    return f"https://lovdata.no/dokument/{'NL/lov' if kind == 'LOV' else 'SF/forskrift'}/{stem}"


def sections_in(reference: str | None) -> list[str]:
    """The section numbers a free-text reference states, in order, each as written after its ``§`` sign.

    ``§§ 3-2b, 8-2`` gives ``3-2b`` and ``8-2``; ``§ 7-5 åttende og niende ledd`` gives ``7-5``. A number that
    stands without a ``§`` before it (``18-9``, ``kap. 6``) is not read: it could be anything.
    """
    text = _NOT_A_SECTION_RE.sub(" ", reference or "")
    found: list[str] = []
    for chunk in text.split("§")[1:]:
        first = _FIRST_RE.match(chunk)
        if not first:
            continue
        numbers, at = [first.group(1)], first.end()
        while True:
            more = _NEXT_RE.match(chunk, at)
            if not more:
                break
            numbers.append(more.group(1))
            at = more.end()
        found += [n for n in numbers if n not in found]
    return found


def link_id(form_id: str, target_url: str | None, reference: str | None) -> str:
    text = "\n".join([form_id, target_url or "", reference or ""])
    return "link:" + hashlib.sha256(text.encode()).hexdigest()[:20]


def _text(value: Any) -> str | None:
    return re.sub(r"\s+", " ", value).strip() or None if isinstance(value, str) else None


def _codes(items: Any) -> list[str]:
    return [i["kode"] for i in items or [] if isinstance(i, dict) and i.get("kode")]


def build_form(item: dict[str, Any], retrieved_at: str, licence: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """One form record and its stated legal links."""
    guid = item["guid"]
    form_id = f"service:brreg:{guid}"  # the id Felles datakatalog's eight Brønnøysund forms already have
    page = FORM_PAGE.format(guid=guid)
    owner = item.get("eier") or {}
    group = item.get("maalgruppe") or {}
    purpose = item.get("formaal") or {}
    provenance = {"source": "oppgaveregisteret", "source_url": API, "source_uri": page, "licence": licence,
                  "attribution": "Brønnøysundregistrene, Oppgaveregisteret", "retrieved_at": retrieved_at}
    links: list[dict[str, Any]] = []

    def add(kind: str, stated: dict[str, Any], parent: str | None) -> None:
        reference = _text(stated.get("henvisning"))
        code = _text(stated.get("dato"))
        url_in_reference = _URL_IN_REFERENCE_RE.search(reference or "")
        base = lovdata_url(code)
        # An address the source wrote out is used as it is. Otherwise the address is built from the date code,
        # with one link per section the reference states.
        numbers = sections_in(reference) if base and not url_in_reference else []
        targets = [url_in_reference.group(0).rstrip(".,;")] if url_in_reference else \
            [f"{base}/§{n}" for n in numbers] if numbers else [base]
        for target in targets:
            identity = link_id(form_id, target, f"{kind}|{code}|{reference}")
            if any(l["id"] == identity for l in links):
                continue
            links.append({
                "type": "service_legal_link", "id": identity, "service_id": form_id, "service_uri": page,
                "target_url": target, "target_kind_as_stated": kind, "asserted_by": "source",
                "predicate": PREDICATE, "pattern": "address_in_reference" if url_in_reference else "date_code_and_reference" if base else "no_readable_target",
                "title_as_written": _text(stated.get("tittel")), "date_code_as_written": code,
                "reference_as_written": reference, "under_law_date_code": parent,
                "sections_read_from_reference": numbers,
                # "§§ 32-41" can be one section or a span of sections; it is kept as written and looked up as one
                "reference_may_be_a_span": bool(reference) and "§§" in reference and len(numbers) == 1 and numbers[0].count("-") == 1,
                "reference_without_a_section_sign": bool(reference) and "§" not in reference and not url_in_reference,
                "provenance": provenance})

    for law in item.get("lovhjemler") or []:
        add("law", law, None)
        for regulation in law.get("forskrifter") or []:
            add("regulation", regulation, _text(law.get("dato")))
    form = {
        "type": "reporting_form", "id": form_id, "identifier": guid, "uri": page,
        "title": _text(item.get("navn")), "form_number": _text(item.get("nummer")),
        "status_as_written": item.get("statustype"), "approved_as_written": item.get("godkjenningsdato"),
        "owner": {"id": str(owner["organisasjonsnummer"]) if owner.get("organisasjonsnummer") else None,
                  "id_scheme": "no-orgnr", "name": _text(owner.get("etatsnavn"))},
        "purpose": _text(purpose.get("fritekst")), "purpose_categories": _codes(purpose.get("kategorier")),
        "reporting_forms": _codes(item.get("rapporteringsformer")),
        "target_group": {
            "units_stated": group.get("antall"),
            "industry_codes": sorted({c["verdi"] for g in group.get("naeringsgrupper") or [] for c in g.get("naeringskoder") or [] if c.get("verdi")}),
            "organisation_forms": sorted({o.get("kode") or o.get("verdi") for g in group.get("naeringsgrupper") or []
                                          for o in g.get("organisasjonsformer") or [] if isinstance(o, dict) and (o.get("kode") or o.get("verdi"))}),
            "only_with_employees": group.get("gjelderKunVedAnsatte")},
        "web_addresses": [a for a in item.get("nettadresser") or [] if isinstance(a, str)],
        "legal_link_count": len(links), "provenance": provenance,
    }
    return form, links
