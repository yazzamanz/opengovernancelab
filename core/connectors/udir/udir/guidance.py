"""Read Udir's rundskriv and veiledere: what each is, when it was last changed, and the words that may cite a section.

**Which documents.** Udir keeps two lists itself, "Rundskriv og veiledere" for barnehage and for skole og opplæring
(``LISTS``). The documents are those the lists link to on udir.no, and every chapter page under each one's own address.
Nothing is chosen here. A document the lists hold on another site is named in the manifest and not read.

**What a page says of itself** is in its own ``<meta>`` fields: its kind (``contenttype``: "Rundskriv", "Veiledning"),
when it was published and last changed, and Udir's word on its status (``validity``, ``historic``). They are kept as Udir
writes them. A kind says nothing of whether a document binds.

**The words.** The page's own text is kept as passages (a paragraph, a list item, a table row), each with the heading it
stands under and that heading's anchor, so that a citation can be read where it stands. The menu, the table of contents
and the page's controls are not text. The build reads citations in the passages, and quotes the one that names a section (issue #456).

**Licence.** Udir states NLOD for the data on data.udir.no (udir.no/om-udir/data/vilkar-for-bruk, read 22 Dec 2026). No
licence was found stated for the ordinary web pages, so none is marked as verified (AGENTS.md section 4, rule 6).

**What is asked for.** The two lists and the pages they lead to, one at a time, with a pause. robots.txt disallows
``/api/`` and four other folders; ``allowed`` refuses every address outside the two folders the documents stand in.
"""

from __future__ import annotations

import re
from html import unescape
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup, Tag

SITE = "https://www.udir.no"
LISTS = (f"{SITE}/regelverk-og-tilsyn/barnehage/rundskriv-og-veiledere/", f"{SITE}/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-veiledere/")
SITEMAP = f"{SITE}/sitemap.xml"
LICENCE = "not stated by Udir for these web pages"
ATTRIBUTION = "Kilde: Utdanningsdirektoratet"
PAGE = re.compile(r"https://www\.udir\.no/(?:regelverk-og-tilsyn|regelverkstolkninger)/[^?#\s]+/")
# Not text of the document: the menu, the table of contents, the search field and the page's own controls.
NOT_TEXT = "script, style, nav, form, dialog, button, .link-tree-group, .go-to-top, .abstract-block__byline"
HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
PASSAGES = (*HEADINGS, "p", "li", "tr", "blockquote", "summary", "dt", "dd")


class NotAllowed(ValueError):
    """An address this reader may not ask for."""


class NotRead(ValueError):
    """A page that does not have the form this reader knows."""


def allowed(address: str) -> str:
    if address != SITEMAP and (not PAGE.fullmatch(address) or ".." in unquote(address)):
        raise NotAllowed(f"{address} is not a page under /regelverk-og-tilsyn/ or /regelverkstolkninger/ on udir.no")
    return address


def changes_in_sitemap(xml: str) -> dict[str, str]:
    """Page -> when Udir says it was last changed, as written, for the pages this reader may ask for that have such a time."""
    found = {unescape(address).strip(): changed.strip() for address, changed in re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", xml)}
    return {address: changed for address, changed in found.items() if PAGE.fullmatch(address)}


def _words(text: str) -> str:
    return " ".join(text.replace("\u00ad", "").split())


def _address(base: str, href: str) -> str:
    """An address without its query and fragment, with the slash Udir ends its pages with."""
    parts = urlsplit(urljoin(base, href.strip()))
    return f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/')}/"


def _main(markup: str) -> tuple[BeautifulSoup, Tag]:
    soup = BeautifulSoup(markup, "lxml")
    main = soup.find("main")
    if not isinstance(main, Tag):
        raise NotRead("the page has no <main>")
    return soup, main


def documents_in_list(markup: str, address: str) -> tuple[dict[str, str], dict[str, str]]:
    """The documents one of Udir's lists links to: ``{address: title}`` on udir.no, and those on other sites.

    The links are those under the heading "Veiledere og rundskriv"; what stands under the next heading ("Se også") is not in the list.
    """
    _, main = _main(markup)
    heading = next((h for h in main.find_all(HEADINGS) if _words(h.get_text()).lower() == "veiledere og rundskriv"), None)
    if heading is None:
        raise NotRead(f"{address} has no heading 'Veiledere og rundskriv'")
    here: dict[str, str] = {}
    elsewhere: dict[str, str] = {}
    for found in heading.find_all_next(["a", *HEADINGS]):
        if found.name != "a":
            break
        href, title = found.get("href") or "", _words(found.get_text())
        if found.find_parent("main") is None or not title or href.startswith("#"):
            continue
        target = _address(address, href)
        (here if PAGE.fullmatch(target) else elsewhere)[target] = title
    return here, elsewhere


def chapters_of(markup: str, address: str) -> list[str]:
    """The chapter pages that one page of a document links to: every address under the document's own, in the page's order."""
    _, main = _main(markup)
    found = (_address(address, a["href"]) for a in main.find_all("a", href=True))
    return list(dict.fromkeys(a for a in found if a.startswith(address) and a != address and PAGE.fullmatch(a)))


def _day(value: str | None) -> str | None:
    match = re.match(r"\d{4}-\d{2}-\d{2}(?=$|T)", value or "", re.IGNORECASE)
    return match.group() if match else None


def _passages(main: Tag) -> list[dict[str, Any]]:
    """The page's text in its own order. A passage inside another one is read with the outer one, once."""
    for unwanted in main.select(NOT_TEXT):
        unwanted.decompose()
    out: list[dict[str, Any]] = []
    heading, anchor = None, None
    for part in main.find_all(PASSAGES):
        if part.find_parent(PASSAGES) is not None:
            continue
        for note in part.find_all("sup"):
            note.decompose()
        for line in part.find_all(["br", "p", "li", "td", "th"]):
            line.insert_before(" ")
        text = _words(part.get_text())
        if not text:
            continue
        if part.name in HEADINGS:
            heading = text
            holder = part if part.get("id") else part.find(id=True)
            anchor = holder.get("id") if isinstance(holder, Tag) else None
        links = [{"href": a["href"].strip(), "text": _words(a.get_text())} for a in part.find_all("a", href=True) if "lovdata.no" in a["href"]]
        # Text the page sets out as a quotation is someone else's: the law's, or a third party's. The build does not quote it as Udir's.
        others = part.name == "blockquote" or part.find_parent("blockquote") is not None
        out.append({"heading": heading, "anchor": anchor, "text": text, **({"links": links} if links else {}), **({"quotes_others": True} if others else {})})
    return out


def read_page(markup: str, address: str) -> dict[str, Any]:
    """One page of a document: what Udir says it is, and its passages."""
    allowed(address)
    soup, main = _main(markup)
    meta: dict[str, str] = {}
    for field in soup.find_all("meta", attrs={"name": True}):
        meta.setdefault(field["name"], _words(field.get("content") or ""))
    title = meta.get("udirtitle") or _words(h1.get_text() if (h1 := main.find("h1")) else "")
    if not title or not meta.get("contenttype"):
        raise NotRead(f"{address} does not say its title and kind")
    return {
        "page_title": title, "kind": meta["contenttype"], "published": _day(meta.get("published_date")), "last_changed": _day(meta.get("lastchanged")),
        "publisher_status": meta.get("validity") or None, "historic": meta.get("historic") == "1", "language": meta.get("language") or None,
        "passages": _passages(main),
    }
