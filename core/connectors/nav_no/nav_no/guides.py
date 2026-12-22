"""Nav's veiledere to sosialtjenesteloven: which documents there are, and which sections each one cites.

Arbeids- og velferdsdirektoratet lists its veiledere on one page of nav.no, under the heading "Veiledere til
sosialtjenesteloven", each as a PDF. The address of a PDF holds a checksum of the file and changes with every revision,
so the files are found through that page and never by a fixed address.

**A section is tied to a veileder by the veileder's own citation**, in one of two ways:

- ``publisher_link``: the PDF links the citation to the section's address at Lovdata. The address is read, never asked for.
- ``cited_in_text``: the words name a law right before the sign ("sotjl. § 18"), read by ``ogl_ontology.ids``.

A § with no law named right before it, or with a name two current laws share ("forvaltningsloven", of 1967 and of 2025), is not
tied to anything. It is listed with the reason. Nothing is guessed.

**What is kept** is the title, the dates the document gives, the address and the citations. The text is not republished.
The names of authors in the files' properties are not read.

**Licence.** No licence for these documents was found on nav.no (22 Dec 2026), so none is claimed.

Nav's rundskriv, hovednr. 35 to this law among them, are published at lovdata.no only, and are not read.
"""

from __future__ import annotations

import html
import re
from bisect import bisect_right
from collections import Counter
from typing import Any
from urllib.parse import unquote, urljoin

from ogl_ontology.ids import resolve_legal_ref
from ogl_ontology.ids.citation import MARK, read_places

from .pdftext import read_pdf

SITE = "https://www.nav.no"
LIST_PAGE = f"{SITE}/samarbeidspartner/tolkning-sosialtjenesteloven"
HEADING_ID = "veiledere-til-sosialtjenesteloven"
ISSUER = "Arbeids- og velferdsdirektoratet"
LICENCE = "not stated by Nav for these documents"
ATTRIBUTION = "Kilde: Arbeids- og velferdsdirektoratet (nav.no)"
PDF = re.compile(r"^https://www\.nav\.no/_/attachment/inline/[0-9a-f-]{36}:[0-9a-f]{40}/[^/?#]+\.pdf$")
MONTHS = {m: n for n, m in enumerate(("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september",
                                      "oktober", "november", "desember"), start=1)}
_CHANGED = re.compile(rf"sist\s+(?:oppdatert|revidert)\s*:?\s*(?:(\d{{1,2}})\.\s*)?({'|'.join(MONTHS)})\s+(\d{{4}})", re.IGNORECASE)
_DAY = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)")
_LINK = re.compile(r"^https?://(?:www\.)?lovdata\.no/(?:pro/#)?(?:document|dokument)/(NL/lov|SF/forskrift)/(\d{4}-\d{2}-\d{2}(?:-\d+)?)/§\s*(\d+(?:-\d+)*\s?[a-zæøå]?)$", re.IGNORECASE)
# The one word right before the sign, and the words that make it part of another document's title ("forskrift til forvaltningsloven §§ 2 til 7").
_NAME = re.compile(r"(?:(?<=\s)|(?<=[(«;/])|^)([A-Za-zÆØÅæøå][\w\u200b-]*\.?),?\s*$")
_OTHER_TITLE = re.compile(r"(?:forskrift\w*|endring\w*|rundskriv\w*)\s+(?:til|om|etter|i|av)\s+$", re.IGNORECASE)
_CONTENTS = re.compile(r"^\s*(?:as)?innhold(?:sfortegnelse)?\s*$", re.IGNORECASE | re.MULTILINE)


class NotAllowed(ValueError):
    """An address this reader may not ask for."""


class LayoutChanged(ValueError):
    """The page is not laid out as this reader knows it."""


def allowed(address: str) -> str:
    if address != LIST_PAGE and not PDF.match(address):
        raise NotAllowed(f"{address} is neither Nav's list of veiledere nor a PDF on nav.no")
    return address


def _text(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def listed_guides(markup: str) -> list[dict[str, str]]:
    """The veiledere under the heading, in the page's order: title as Nav writes it in the link, and address."""
    start = re.search(rf'<h(\d)[^>]*\bid="{HEADING_ID}"', markup)
    if not start:
        raise LayoutChanged(f"no heading {HEADING_ID} on {LIST_PAGE}")
    after = re.compile(rf"<h[1-{start[1]}][\s>]").search(markup, start.end())
    found = []
    for href, label in re.findall(r'<a\s[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', markup[start.end():after.start() if after else None], re.DOTALL):
        address = urljoin(LIST_PAGE, html.unescape(href))
        if not PDF.match(address):
            continue
        title = re.sub(r"\s*\(pdf\s*\)?\s*$", "", _text(label), flags=re.IGNORECASE)
        if not title.lower().startswith("veileder"):
            raise LayoutChanged(f"a file under the heading is not called a veileder: {title}")
        found.append({"title": title, "address": address})
    return found


def slug(title: str) -> str:
    """The title as a short name for ids: it stays when the file is revised, which the address does not."""
    plain = title.lower().translate(str.maketrans({"æ": "ae", "ø": "o", "å": "a"}))
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def dates(first_page: str) -> dict[str, str | None]:
    """The dates on the front page: a full date there, and "Sist oppdatert november 2026" as 2026-11, with no day made up."""
    day, changed = _DAY.search(first_page), _CHANGED.search(first_page)
    last = None
    if changed:
        last = f"{changed[3]}-{MONTHS[changed[2].lower()]:02d}" + (f"-{int(changed[1]):02d}" if changed[1] else "")
    return {"published": f"{day[3]}-{int(day[2]):02d}-{int(day[1]):02d}" if day else None, "last_changed": last}


def _document(kind: str, lov_id: str) -> str:
    # A law Lovdata gives no number has number 0 in the graph (1967-02-10-0).
    return ("law:" if kind == "NL/lov" else "forskrift:") + (lov_id if lov_id.count("-") == 3 else lov_id + "-0")


def citations(pages: list[str], links: list[list[str]]) -> dict[str, Any]:
    """The sections a document cites: ``sections`` one per law and section, ``citations_linked`` how many
    places in the text they were read from, and ``not_linked`` the places that gave no section, each with the reason.

    A citation may run over a line or a page. The page given is the first one that cites the section outside the table of
    contents, where there is one.
    """
    text, starts = "", []
    for page in pages:
        starts.append(len(text))
        text += re.sub(r"[•▪●\uf0b7]", ";", page) + "\n"
    text = re.sub(r"-[ ]?\n", lambda m: "-" + "\u200b" * (len(m[0]) - 1), text)   # "Nav-/loven" over two lines; the places keep their offsets
    contents = {n for n, page in enumerate(pages, start=1) if _CONTENTS.search(page)}
    found: dict[tuple[str, str], dict[str, Any]] = {}
    not_linked: list[dict[str, Any]] = []
    at = linked = 0

    def add(document: str, number: str, page: int, basis: str, written: str | None) -> None:
        kept = found.setdefault((document, number), {"document_id": document, "section_number": number, "link_basis": basis, "cited_as": None, "pages": []})
        if basis == "publisher_link":
            kept["link_basis"] = basis
        kept["cited_as"] = kept["cited_as"] or written
        kept["pages"].append(page)

    while mark := MARK.search(text, at):
        at = mark.end()
        if not mark["sign"]:
            continue
        page = bisect_right(starts, mark.start())
        places = read_places(text, mark.start(), ("section",))
        if not places:
            not_linked.append({"cited_as": mark["sign"], "page": page, "reason": "no_number_after_the_sign"})
            continue
        at = places["end"]
        name = _NAME.search(text, max(0, mark.start() - 80), mark.start())
        where = " ".join(text[mark.start():at].replace("\u200b", "").split())
        if not name or _OTHER_TITLE.search(text, max(0, name.start(1) - 40), name.start(1)):
            not_linked.append({"cited_as": where, "page": page, "reason": "no_law_named_right_before"})
            continue
        written = " ".join((name[1].replace("\u200b", "") + " " + where).split())
        read = resolve_legal_ref(written)
        if not read["law_graph_id"] or not read["sections"]:
            reason = "name_shared_by_two_laws" if read["status"] == "ambiguous_name" else "word_before_is_no_current_law_or_regulation"
            not_linked.append({"cited_as": written, "page": page, "reason": reason})
            continue
        linked += 1
        for number in read["sections"]:
            add(read["law_graph_id"], number, page, "cited_in_text", written)
    for page, addresses in enumerate(links, start=1):
        for address in addresses:
            if to := _LINK.match(unquote(address)):
                add(_document(to[1], to[2]), re.sub(r"\s", "", to[3]).lower(), page, "publisher_link", None)
    for row in found.values():
        cited_on = row.pop("pages")
        row["page"] = min([p for p in cited_on if p not in contents] or cited_on)
    return {"sections": [found[k] for k in sorted(found)], "citations_linked": linked, "not_linked": not_linked}
