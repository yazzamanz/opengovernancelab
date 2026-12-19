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
_YEAR = r"(?!(?:1[89]|20)\d{2}(?![\w-]))"  # a bare 1987 or 2024 is a year, not a section
_NUMBER = _YEAR + r"(?:\d+\s?[a-zæøå]-\d+[a-zæøå]?|\d+[a-zæøå]?(?:-\d+[a-zæøå]?){0,2})"  # 2 A-1, or 19, 3a, 3-2b, 3-3-1
_ITEM_RE = re.compile(r"\s*(" + _NUMBER + r")(?![\w.-]*\d)", re.IGNORECASE)
_SEPARATOR_RE = re.compile(r"\s*(?:,|og|samt|/|eller)(?=\s*\d)", re.IGNORECASE)
# "§§ 4-1 til 4-3", "§§ 3 - 6", "§§ 8–9": from one section to another. A hyphen with no space is not read as a
# span here, because "32-41" can also be one section number.
_SPAN_RE = re.compile(r"\s*(?:til(?:\s+og\s+med)?|t\.o\.m\.?|–|—|\s-|-\s)\s*(" + _NUMBER + r")(?![\w.-]*\d)", re.IGNORECASE)
# Parts of a reference that hold a number which is not a section number.
_NOT_A_SECTION_RE = re.compile(
    r"\(\d+\)|\bnr\.?\s*\d+\w?(?:\s*(?:,|og|til|-|–)\s*\d+\w?\b(?!-))*|\b(?:første|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende)"
    r"(?:\s*(?:,|og)\s*(?:første|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende))*\s+"
    r"(?:ledd|punktum)|\b\d+\.\s*(?:ledd|punktum)|\bbokstav\s+\w\b|\bkap(?:ittel|\.)?\s*\d+\w?", re.IGNORECASE)
# After the first section, a reference may go on to name another document ("jf. forskrift 12. juni 2010 nr. 815
# § 3"). Sections after that belong to the other document and are not read.
_OTHER_DOCUMENT_RE = re.compile(
    r"\b(?:forskrift|lov)\w*\s+(?:av\s+|om\s+|\d)|\b[\wæøå-]*(?:forskrift(?:en|a)|lov(?:en|a))\b", re.IGNORECASE)


def lovdata_url(date_code: str | None) -> str | None:
    """The Lovdata address of a law or regulation from the register's date code, or None when it is not one.

    The short form is used (``https://lovdata.no/lov/2022-05-12-28``), which is the form the register itself
    writes when it gives an address. It names the document by kind, date and number and nothing else: no
    folder of Lovdata's site is guessed.
    """
    found = _CODE_RE.match((date_code or "").strip())
    if not found:
        return None
    kind, year, month, day, number = found.groups()
    stem = f"{year}-{month}-{day}" + (f"-{int(number)}" if number else "")
    return f"https://lovdata.no/{'lov' if kind == 'LOV' else 'forskrift'}/{stem}"


def read_reference(reference: str | None) -> dict[str, list[str]]:
    """The sections a free-text reference states, and the spans of sections it states, each as written.

    ``§§ 3-2b, 8-2`` gives the sections ``3-2b`` and ``8-2``; ``§ 7-5 åttende og niende ledd`` gives ``7-5``.
    ``§§ 4-1 til 4-3`` gives the span ``4-1 til 4-3`` and no section: which sections lie between is not in
    the reference. A number that stands without a ``§`` before it (``18-9``, ``kap. 6``) is not read.
    """
    text = reference or ""
    first_sign = text.find("§")
    if first_sign >= 0:
        other = _OTHER_DOCUMENT_RE.search(text, first_sign)
        text = text[:other.start()] if other else text
    text = _NOT_A_SECTION_RE.sub(" ", text)
    sections: list[str] = []
    spans: list[str] = []
    for chunk in text.split("§")[1:]:
        at = 0
        while True:
            item = _ITEM_RE.match(chunk, at)
            if not item:
                break
            at = item.end()
            span = _SPAN_RE.match(chunk, at)
            if span:
                at = span.end()
                written = re.sub(r"\s+", " ", chunk[item.start(1):at]).strip()
                if written not in spans:
                    spans.append(written)
            elif item.group(1) not in sections:
                sections.append(item.group(1))
            separator = _SEPARATOR_RE.match(chunk, at)
            if not separator:
                break
            at = separator.end()
    return {"sections": sections, "spans": spans}


def sections_in(reference: str | None) -> list[str]:
    return read_reference(reference)["sections"]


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
        written_out = [a.rstrip(".,;)") for a in _URL_IN_REFERENCE_RE.findall(reference or "")]
        base = lovdata_url(code)
        read = read_reference(reference) if base and not written_out else {"sections": [], "spans": []}
        # An address the source wrote out is used as it is, one link per address. Otherwise the address is built
        # from the date code, with one link per section the reference states.
        targets = written_out or ([f"{base}/§{n}" for n in read["sections"]] if read["sections"] else [base])
        for target in targets:
            identity = link_id(form_id, target, f"{kind}|{code}|{reference}")
            if any(l["id"] == identity for l in links):
                continue
            links.append({
                "type": "service_legal_link", "id": identity, "service_id": form_id, "service_uri": page,
                "target_url": target, "target_url_built_by": None if written_out else "connector" if base else None,
                "target_kind_as_stated": kind, "asserted_by": "source", "predicate": PREDICATE,
                "pattern": "address_in_reference" if written_out else "date_code_and_reference" if base else "no_readable_target",
                "title_as_written": _text(stated.get("tittel")), "date_code_as_written": code,
                "reference_as_written": reference, "under_law_date_code": parent,
                "sections_read_from_reference": read["sections"], "spans_as_written": read["spans"],
                # A span is not expanded. "§§ 32-41" can be one section or a span; it is looked up as one section.
                "reference_may_be_a_span": bool(read["spans"]) or (
                    bool(reference) and "§§" in reference and len(read["sections"]) == 1 and read["sections"][0].count("-") == 1),
                "reference_without_a_section_sign": bool(reference) and "§" not in reference and not written_out,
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
