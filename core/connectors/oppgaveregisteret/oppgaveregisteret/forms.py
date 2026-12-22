"""Forms in Oppgaveregisteret and the laws, sections and regulations each form states as its legal basis.

The register lists the forms state bodies use to collect information from businesses. Each form states its legal
basis: a law by Lovdata's date code (``LOV-2022-05-12-28``), a reference in free text (``§§ 3-2b, 8-2``) and the
regulations under that law. This module turns one form into a form record and one ``service_legal_link`` per
law, section and regulation it states. The links have the shape the public-service connector writes, so
``ogl_ontology.links.asserted`` resolves them without change.

Nothing is inferred. A section is read after a ``§`` sign, or after what stands in its place (``$ 10``, ``paragraf 18``),
or when the whole reference is numbers with a hyphen (``9-3``). A letter after a space (``§ 6 b``) can be a part of the
number or a point in section 6: the link says both, and the resolver looks up which it is. A span (``§ 7-5-10 til § 7-5-12``) gives every section from the first to the last. A reference that names no
section gives one link to the law. What the source wrote is kept beside what was read (``reference_as_written``, ``date_code_as_written``).

The register names bodies and forms, not persons. No field that could hold a person's name is read.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from ogl_ontology.ids.citation import expand_range

from .links_check import kept, whole

API = "https://data.brreg.no/oppgaveregisteret/api/skjema"
FORM_PAGE = API + "/{guid}"
REGISTER_PAGE = "https://data.brreg.no/oppgaveregisteret/oppslag/skjema/{guid}"  # the register's own page for a person to read
PREDICATE = "https://data.brreg.no/oppgaveregisteret#lovhjemmel"  # this connector's name for the source's field
_CODE_RE = re.compile(r"^(LOV|FOR)-(\d{4})-(\d{2})-(\d{2})(?:-(\d{1,5}))?$")
_URL_IN_REFERENCE_RE = re.compile(r"https?://(?:www\.)?lovdata\.no/\S+", re.IGNORECASE)
_YEAR = r"(?!(?:1[89]|20)\d{2}(?![\w-]))"  # a bare 1987 or 2024 is a year, not a section
_NUMBER = _YEAR + r"(?:\d+\s?[a-zæøå]-\d+[a-zæøå]?|\d+[a-zæøå]?(?:-\d+[a-zæøå]?){0,2})"  # 2 A-1, or 19, 3a, 3-2b, 3-3-1
_ITEM_RE = re.compile(r"\s*(" + _NUMBER + r")(?![\w.-]*\d)", re.IGNORECASE)
_SEPARATOR_RE = re.compile(r"\s*(?:,|og|samt|/|eller)(?=\s*\d)", re.IGNORECASE)
# "§§ 4-1 til 4-3", "§§ 3 - 6", "§§ 8–9": from one section to another. A hyphen with no space is not read as a
# span here, because "32-41" can also be one section number. The last section may have its own sign ("§ 7-5-10 til § 7-5-12").
_SPAN_RE = re.compile(r"\s*(?:til(?:\s+og\s+med)?|t\.o\.m\.?|–|—|\s-|-\s)[\s§$]*(" + _NUMBER + r")(?![\w.-]*\d)", re.IGNORECASE)
# A reference that is section numbers and nothing else, with no sign: "9-3", "6-7, 10-1 og 11-4". Each has a hyphen: a number
# without one ("19") can be a chapter too, and is not read. Three digits at most, so that a date is not read.
_BARE_NUMBER = r"\d{1,3}[a-zæøå]?(?:-\d{1,3}[a-zæøå]?){1,2}"
_BARE_LIST_RE = re.compile(rf"\s*{_BARE_NUMBER}(?:\s*(?:,|og|samt|eller)\s*{_BARE_NUMBER})*\s*\.?\s*", re.IGNORECASE)
# "$" is the same key as "§" with another shift, and "paragraf" is the sign in words; each counts only before a number.
_SIGN_RE = re.compile(r"(?:§|\$(?=\s*\d)|\bparagraf(?:en|ene)?\s+(?=\d))[\s§]*", re.IGNORECASE)
# "§ 6 b" is section 6 b or point b in section 6. "h)" is always a point, and "i" or "å" with more after it is a word.
_LETTER_RE = re.compile(r"\s(?![iå]\s)([a-zæøå])(?![\w)])", re.IGNORECASE)
# Parts of a reference that hold a number which is not a section number.
_NOT_A_SECTION_RE = re.compile(
    r"\(\d+\)|\bnr\.?\s*\d+\w?(?:\s*(?:,|og|til|-|–)\s*\d+\w?\b(?!-))*|\b(?:første|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende)"
    r"(?:\s*(?:,|og)\s*(?:første|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende))*\s+"
    r"(?:ledd|punktum)|(?<![\w-])\d+(?:\.\s*|-)(?:ledd|punktum)|\bbokstav\s+\w\b|\bkap(?:ittel|\.)?\s*\d+\w?", re.IGNORECASE)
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


def _may_be_spans(numbers: list[str]) -> bool:
    """True when each number written without a sign could as well be a span: "1-3" is section 1-3 or 1 to 3, "9-3" is one."""
    pairs = [re.fullmatch(r"(\d+)-(\d+)", n) for n in numbers]
    return all(p and int(p[1]) < int(p[2]) for p in pairs)


def _with_letter(text: str, number: re.Match[str]) -> tuple[str, int]:
    """The number, with the letter that stands after a space ("6 b"), and where the reading ended."""
    letter = _LETTER_RE.match(text, number.end()) if number.group(1)[-1].isdigit() else None
    return (f"{number.group(1)} {letter.group(1)}", letter.end()) if letter else (number.group(1), number.end())


def read_reference(reference: str | None) -> dict[str, Any]:
    """The sections a free-text reference states, and the spans of sections it states, each as written.

    ``§§ 3-2b, 8-2`` gives the sections ``3-2b`` and ``8-2``; ``§ 7-5 åttende og niende ledd`` gives ``7-5``.
    ``§§ 4-1 til 4-3`` and ``§ 4-1 til § 4-3`` give the span as written and the sections 4-1, 4-2 and 4-3. ``between``
    holds the sections that are in ``sections`` only because they lie inside a span: the reference does not write their
    numbers. A span that cannot be counted (``§§ 3a til 3c``, ``§§ 4-1 til 5-3``) gives its two ends, and is in
    ``not_counted``. ``9-3`` alone gives ``9-3``; ``19`` and ``kap. 6`` are not read, and neither is ``1-3``, which can
    be one section or three (``may_be_a_span``). ``§ 6 b`` gives ``6 b``, with its space: whether that is a section 6b is
    not known here.
    """
    text = reference or ""
    if _BARE_LIST_RE.fullmatch(text):
        numbers = list(dict.fromkeys(re.findall(_BARE_NUMBER, text, re.IGNORECASE)))
        may_be = _may_be_spans(numbers)
        return {"sections": [] if may_be else numbers, "spans": [], "between": [], "not_counted": [], "may_be_a_span": may_be}
    if first_sign := _SIGN_RE.search(text):
        other = _OTHER_DOCUMENT_RE.search(text, first_sign.start())
        text = text[:other.start()] if other else text
    text = _NOT_A_SECTION_RE.sub(" ", text)
    sections: list[str] = []
    written_out: set[str] = set()
    spans: list[str] = []
    not_counted: list[str] = []
    at = 0
    while sign := _SIGN_RE.search(text, at):
        at = sign.end()
        while item := _ITEM_RE.match(text, at):
            first, at = _with_letter(text, item)
            numbers = [first]
            if span := _SPAN_RE.match(text, at):
                last, at = _with_letter(text, span)
                written = re.sub(r"\s+", " ", text[item.start(1):at]).strip()
                counted = expand_range(first, last)
                if written not in spans:
                    spans.append(written)
                    if counted is None:
                        not_counted.append(written)
                written_out.add(last)
                numbers = counted or [first, last]
            written_out.add(first)
            sections += [n for n in numbers if n not in sections]
            separator = _SEPARATOR_RE.match(text, at)
            if not separator:
                break
            at = separator.end()
    # "§§ 32-41" can be one section or a span; it is looked up as one section.
    may_be = "§§" in (reference or "") and not spans and len(sections) == 1 and sections[0].count("-") == 1
    return {"sections": sections, "spans": spans, "between": [n for n in sections if n not in written_out],
            "not_counted": not_counted, "may_be_a_span": bool(not_counted) or may_be}


def sections_in(reference: str | None) -> list[str]:
    return read_reference(reference)["sections"]


def link_id(form_id: str, target_url: str | None, reference: str | None) -> str:
    text = "\n".join([form_id, target_url or "", reference or ""])
    return "link:" + hashlib.sha256(text.encode()).hexdigest()[:20]


def _text(value: Any) -> str | None:
    return re.sub(r"\s+", " ", value).strip() or None if isinstance(value, str) else None


def _codes(items: Any) -> list[str]:
    return [i["kode"] for i in items or [] if isinstance(i, dict) and i.get("kode")]


def legal_links(item: dict[str, Any], owner_id: str, page: str, provenance: dict[str, Any], predicate: str) -> list[dict[str, Any]]:
    """The links one record states in ``lovhjemler``. Kommunalt rapporteringsregister writes the field the same way, and its connector uses this too."""
    links: list[dict[str, Any]] = []

    def add(kind: str, stated: dict[str, Any], parent: str | None) -> None:
        reference = _text(stated.get("henvisning"))
        code = _text(stated.get("dato"))
        written_out = [a.rstrip(".,;)") for a in _URL_IN_REFERENCE_RE.findall(reference or "")]
        base = lovdata_url(code)
        read = read_reference(reference) if base and not written_out else read_reference(None)
        # An address the source wrote out is used as it is, one link per address. Otherwise the address is built
        # from the date code, with one link per section the reference states. "6 b" gets the address of section 6 and
        # says what the number is with its letter; the packs say whether there is such a section.
        targets: list[tuple[str | None, str | None]] = [(a, None) for a in written_out or ([] if read["sections"] else [base])]
        for number in read["sections"] if not written_out else []:
            plain, _, letter = number.rpartition(" ") if re.search(r"\d [^\W\d]$", number) else (number, "", "")
            targets.append((f"{base}/§{plain}", f"{plain}{letter}".lower() if letter else None))
        for target, lettered in targets:
            identity = link_id(owner_id, target, f"{kind}|{code}|{reference}" + (f"|{lettered}" if lettered else ""))
            if any(l["id"] == identity for l in links):
                continue
            links.append({
                "type": "service_legal_link", "id": identity, "service_id": owner_id, "service_uri": page,
                "target_url": target, "target_url_built_by": None if written_out else "connector" if base else None,
                "target_kind_as_stated": kind, "asserted_by": "source", "predicate": predicate,
                "pattern": "address_in_reference" if written_out else "date_code_and_reference" if base else "no_readable_target",
                "title_as_written": _text(stated.get("tittel")), "date_code_as_written": code,
                "reference_as_written": reference, "under_law_date_code": parent,
                "sections_read_from_reference": read["sections"], "spans_as_written": read["spans"],
                # True for a section whose number the reference does not write: it lies between the ends of a span.
                "section_between_the_ends_of_a_span": target is not None and target.rpartition("/§")[2] in read["between"],
                "section_with_the_letter_after_a_space": lettered,
                "reference_may_be_a_span": read["may_be_a_span"],
                "reference_without_a_section_sign": bool(reference) and "§" not in reference and not written_out,
                "provenance": provenance})

    for law in item.get("lovhjemler") or []:
        add("law", law, None)
        for regulation in law.get("forskrifter") or []:
            add("regulation", regulation, _text(law.get("dato")))
    return links


def _written(value: Any) -> str | None:
    """A text as it is written, with its lines: the register's lists are lines that start with a dash."""
    if not isinstance(value, str):
        return None
    lines = [re.sub(r"[^\S\n]+", " ", line).strip() for line in value.replace("\r", "\n").split("\n")]
    return "\n".join(line for line in lines if line) or None


def _said(items: Any, field: str = "verdi") -> list[str]:
    """The register's own words for each item of a list, each once and in its order."""
    return list(dict.fromkeys(t for i in items or [] if isinstance(i, dict) and (t := _text(i.get(field)))))


def _whole_number(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def hours_per_year(minutes_electronic: int | None, minutes_paper: int | None, submissions: int | None, paper_share: int | None) -> float | None:
    """Hours all submissions of a form take in a year: the register's minutes times its submissions.

    When the register gives a time for both ways, they are weighed by the share it says comes on paper. A time of 0 is
    a time that is not stated. None when there is nothing to count from.
    """
    electronic, paper = minutes_electronic or None, minutes_paper or None
    if not submissions or not (electronic or paper):
        return None
    if electronic and paper:
        share = min(max(paper_share or 0, 0), 100) / 100
        minutes = share * paper + (1 - share) * electronic
    else:
        minutes = electronic or paper
    return round(submissions * minutes / 60, 1)


def _occasion(use: dict[str, Any]) -> dict[str, Any]:
    """When a form is sent in: how often, the deadlines, what sets it off, and what it is for, as the register writes it."""
    deadlines = [f"{int(d['month']):02d}-{int(d['date']):02d}" for d in use.get("tidsfrister") or []
                 if isinstance(d, dict) and str(d.get("month") or "").isdigit() and str(d.get("date") or "").isdigit()]
    times = use.get("antallPerioderPrAar")
    return {"kind": _text(use.get("navn")), "times_per_year": times if isinstance(times, (int, float)) and times > 0 else None,
            "deadlines": sorted(set(deadlines)), "event": _text((use.get("hendelseskategori") or {}).get("navn")),
            "application": _text((use.get("soknadstype") or {}).get("verdi")), "gives": _written(use.get("rettighet")),
            "leads_to": _written(use.get("rapporteringsplikt")), "note": _written(use.get("kommentar"))}


def content(item: dict[str, Any]) -> dict[str, Any]:
    """What the register says the form asks for, of whom, how often and how long it takes. Its words and numbers; the hours are worked out from them."""
    time, group, attached = item.get("tidsbruk") or {}, item.get("maalgruppe") or {}, item.get("vedleggskrav") or {}
    electronic, paper = _whole_number(time.get("elektronisk")), _whole_number(time.get("papir"))
    submissions, share = _whole_number(time.get("antallPrAar")), _whole_number(time.get("prosentandelPapir"))
    industries = {_text(c.get("verdi")): _text(c.get("navn")) for g in group.get("naeringsgrupper") or [] for c in g.get("naeringskoder") or [] if _text(c.get("verdi"))}
    return {
        "asks_for": _said(item.get("skjemainnhold")), "asks_for_as_written": _written(item.get("skjemainnholdAndreOpplysninger")),
        "attachments": _said(attached.get("kategorier")), "attachments_as_written": _written(attached.get("fritekst")),
        "reuses": _said(item.get("datakilder"), "navn"), "occasions": [_occasion(u) for u in item.get("bruksomraader") or [] if isinstance(u, dict)],
        "minutes_electronic": electronic, "minutes_paper": paper, "submissions_per_year": submissions, "paper_share_pct": share,
        "hours_per_year": hours_per_year(electronic, paper, submissions, share),
        "purposes": _said((item.get("formaal") or {}).get("kategorier")), "medium": _text((item.get("medium") or {}).get("verdi")),
        "languages": _said(item.get("spraakMaalformer")), "eea": _text((item.get("eoesTilpasset") or {}).get("verdi")),
        "industries": [{"code": code, "title": industries[code]} for code in sorted(industries)],
        "organisation_forms": sorted({t for g in group.get("naeringsgrupper") or [] for t in _said(g.get("organisasjonsformer"), "navn")}),
        "only_with_employees": group.get("gjelderKunVedAnsatte") is True, "audience_note": _written(group.get("tilleggsopplysninger")),
    }


def build_form(item: dict[str, Any], retrieved_at: str, licence: str, checked: dict[str, Any] | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """One form record and its stated legal links. ``checked`` is the last look at the register's web addresses (``links_check``)."""
    checked = kept() if checked is None else checked
    addresses = [whole(a) for a in item.get("nettadresser") or [] if isinstance(a, str) and a.strip()]
    guid = item["guid"]
    form_id = f"service:brreg:{guid}"  # the id Felles datakatalog's eight Brønnøysund forms already have
    page = FORM_PAGE.format(guid=guid)
    owner = item.get("eier") or {}
    group = item.get("maalgruppe") or {}
    purpose = item.get("formaal") or {}
    provenance = {"source": "oppgaveregisteret", "source_url": API, "source_uri": page, "licence": licence,
                  "attribution": "Brønnøysundregistrene, Oppgaveregisteret", "retrieved_at": retrieved_at}
    links = legal_links(item, form_id, page, provenance, PREDICATE)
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
        "web_addresses": addresses, "web_addresses_not_found": [a for a in addresses if a in checked["not_found"]],
        "web_addresses_checked_on": checked["checked_on"],
        "register_page": REGISTER_PAGE.format(guid=guid), "content": content(item),
        "legal_link_count": len(links), "provenance": provenance,
    }
    return form, links
