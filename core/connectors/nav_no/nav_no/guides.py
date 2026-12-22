"""Nav's veiledere to sosialtjenesteloven: which documents there are, what each says of itself, and the words that may cite a section.

Arbeids- og velferdsdirektoratet lists its veiledere on one page of nav.no, under the heading "Veiledere til
sosialtjenesteloven", each as a PDF. The address of a PDF holds a checksum of the file and changes with every revision,
so the files are found through that page and never by a fixed address.

**The words** are kept as passages, one for each page of the PDF, with Nav's own links to Lovdata on it. They are for reading
citations in the build (``ogl_publish.citedin``), which ties the document to the sections it names. The build publishes the
title, the dates, the address and the sentence that names a section (issue #456), not the rest of the text. The names of authors in the files' properties are not read.

**Licence.** No licence for these documents was found on nav.no (22 Dec 2026), so none is claimed.

Nav's rundskriv, hovednr. 35 to this law among them, are published at lovdata.no only, and are not read.
"""

from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import urljoin

SITE = "https://www.nav.no"
LIST_PAGE = f"{SITE}/samarbeidspartner/tolkning-sosialtjenesteloven"
HEADING_ID = "veiledere-til-sosialtjenesteloven"
ISSUER = "Arbeids- og velferdsdirektoratet"
KIND = "Veileder"  # Nav's own word; ``listed_guides`` refuses a file that is not called one
LICENCE = "not stated by Nav for these documents"
ATTRIBUTION = "Kilde: Arbeids- og velferdsdirektoratet"
PDF = re.compile(r"^https://www\.nav\.no/_/attachment/inline/[0-9a-f-]{36}:[0-9a-f]{40}/[^/?#]+\.pdf$")
MONTHS = {m: n for n, m in enumerate(("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september",
                                      "oktober", "november", "desember"), start=1)}
_CHANGED = re.compile(rf"sist\s+(?:oppdatert|revidert)\s*:?\s*(?:(\d{{1,2}})\.\s*)?({'|'.join(MONTHS)})\s+(\d{{4}})", re.IGNORECASE)
_DAY = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)")
# Nav links to Lovdata Pro ("…/pro/#document/NL/lov/2009-12-18-131/§12"). The same place in the open form is what the build reads.
_PRO, _OPEN = "https://lovdata.no/pro/#document/", "https://lovdata.no/dokument/"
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


def passages(pages: list[str], links: list[list[dict[str, str]]]) -> list[dict[str, Any]]:
    """One passage for each page of the PDF, with Nav's links to Lovdata on it; ``anchor`` opens the PDF at that page.

    A table of contents comes last, so that a section is found where the document deals with it. A citation that runs
    over from one page to the next is not joined; none did on 22 Dec 2026.
    """
    out = []
    for number, (page, on_page) in enumerate(zip(pages, links, strict=True), start=1):
        text = " ".join(re.sub(r"[•▪●\uf0b7]", ";", re.sub(r"(?<=\w)-[ ]?\n\s*(?=\w)", "-", page)).split())   # "Nav-/loven" over two lines is one word
        to_lovdata = [{**link, "href": link["href"].replace(_PRO, _OPEN)} for link in on_page if "lovdata.no" in link["href"]]
        if text:
            out.append({"heading": f"Side {number} i PDF-en", "anchor": f"page={number}", "text": text, **({"links": to_lovdata} if to_lovdata else {})})
    contents = {f"page={n}" for n, page in enumerate(pages, start=1) if _CONTENTS.search(page)}
    return sorted(out, key=lambda p: p["anchor"] in contents)
