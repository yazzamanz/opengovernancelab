"""Read one of Bufdir's guidance documents: its title, kind, date and address, and the paragraphs that cite a section.

Bufdir (Barne-, ungdoms- og familiedirektoratet) publishes two lists that say how the law is to be applied:

- **Veiledere og retningslinjer**, ``/fagstotte/produkter/<name>/``: rundskriv, veiledere, retningslinjer and more. A
  document is one page, however long, and each heading has an id of its own.
- **Tolkningsuttalelser**, ``/fagstotte/barnevern-oppvekst/lover-og-regelverk/tolkningsuttalelser/<case>/``: the
  directorate's answers to questions about a section. The pages under ``tolkningsuttalelser-fra-bfd`` are the ministry's.

**What is kept.** The document's own title, date and address; a word for its kind when the title itself uses one; the
notice Bufdir has set at the top of some pages, word for word; and the paragraphs with a "§" in them, each with the
heading it stands under. The paragraphs are the input to the build's citation reader, which quotes the passage that names a
section (issue #456). No licence for these pages was found (22 Dec 2026); the build names the ground for reuse instead.

**What is not kept.** The lines at the top of a letter: they name who asked. Nothing here says that a document is
outdated, replaced or binding; only the document's own words may.
"""

from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

SITE = "https://www.bufdir.no"
SITEMAP = f"{SITE}/sitemap.xml"
PUBLISHER = "Bufdir"
ATTRIBUTION = "Kilde: Bufdir (Barne-, ungdoms- og familiedirektoratet)"
LICENCE = None  # none is stated on the pages read; the build says so, and on what ground it quotes them
LAW_PAGES = f"{SITE}/fagstotte/barnevern-oppvekst/lover-og-regelverk"
_NAME = r"([A-Za-z0-9_-]+)"
# The list a page is on, the address shape of its documents, and who wrote them.
LISTS: dict[str, tuple[re.Pattern[str], str]] = {
    "veiledere-og-retningslinjer": (re.compile(rf"^{re.escape(SITE)}/fagstotte/produkter/{_NAME}/$"), "Bufdir"),
    "tolkningsuttalelser": (re.compile(rf"^{re.escape(LAW_PAGES)}/tolkningsuttalelser/{_NAME}/$"), "Bufdir"),
    "tolkningsuttalelser-fra-bfd": (re.compile(rf"^{re.escape(LAW_PAGES)}/tolkningsuttalelser-fra-bfd/{_NAME}/$"), "Barne- og familiedepartementet"),
}
# The kind is a word of the document's own title. A title with none of them gives no kind.
KINDS = (("rundskriv", r"\w*rundskriv\w*"), ("retningslinje", r"retningslinje\w*"), ("veileder", r"\w*(?:veileder|rettleiar)(?:en|e|ar)?"),
         ("faglig anbefaling", r"faglige?\s+anbefaling\w*"), ("rutine", r"rutine\w*"), ("håndbok", r"håndbok\w*"), ("tiltakskort", r"tiltakskort\w*"))
MONTHS = {m: n for n, m in enumerate(("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september",
                                      "oktober", "november", "desember"), start=1)}
_LAST_CHANGED = re.compile(r"Sist faglig oppdatert\s*:?\s*(.*)$", re.IGNORECASE)
_ABOUT_ITS_OWN_STATE = re.compile(r"utdatert|oppdater|revider|revisjon", re.IGNORECASE)
_HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
_SHORT_NAME = re.compile(r"[\w-]+(?:loven|lova|forskriften|forskrifta)", re.IGNORECASE)
_IN_BRACKETS = re.compile(r"\(\s*(?:heretter\s+(?:kalt\s+)?)?(?P<name>[\w-]+(?:forskriften|forskrifta))\s*\)", re.IGNORECASE)
_BLOCKS = (*_HEADINGS, "p", "li", "td", "th", "blockquote", "dd", "dt", "figcaption")


class NotAllowed(ValueError):
    """An address this reader may not ask for."""


class UnknownLayout(ValueError):
    """The page is not in a form this reader knows."""


def place(address: str) -> tuple[str, str, str] | None:
    """The list, the document's name in the address and who wrote it, or None for any other address."""
    for listed, (shape, issuer) in LISTS.items():
        if match := shape.match(address):
            return listed, match.group(1), issuer
    return None


def allowed(address: str) -> str:
    if address != SITEMAP and place(address) is None:
        raise NotAllowed(f"{address} is not a document on one of Bufdir's lists of guidance")
    return address


def pages_in_sitemap(xml: str) -> list[str]:
    """Every document the sitemap has on the lists, sorted, each once."""
    found = {html.unescape(u).strip().rstrip("/") + "/" for u in re.findall(r"<loc>([^<]+)</loc>", xml)}
    return sorted(u for u in found if place(u))


def _spaces(text: str) -> str:
    return " ".join(text.split())


def _date(text: str) -> str | None:
    """"30.04.2024", "09. januar 2024" or "2024-04-30" as 2024-04-30; None for a form not known."""
    text = _spaces(text).lower()
    if match := re.match(r"(\d{4})-(\d{2})-(\d{2})(?!\d)", text):
        year, month, day = (int(n) for n in match.groups())
    elif match := re.match(r"(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})(?!\d)", text):
        day, month, year = (int(n) for n in match.groups())
    elif (match := re.match(r"(\d{1,2})\.?\s+([a-zæøå]+)\s+(\d{4})(?!\d)", text)) and match.group(2) in MONTHS:
        day, month, year = int(match.group(1)), MONTHS[match.group(2)], int(match.group(3))
    else:
        return None
    return f"{year:04d}-{month:02d}-{day:02d}" if 1 <= month <= 12 and 1 <= day <= 31 else None


def kind_of(title: str, listed: str) -> str | None:
    """The kind, by a word of the title; a document on a list of tolkningsuttalelser is one. None when the title says none."""
    if listed.startswith("tolkningsuttalelser"):
        return "tolkningsuttalelse"
    found = [(m.start(), kind) for kind, words in KINDS if (m := re.search(rf"(?<!\w){words}(?!\w)", title, re.IGNORECASE))]
    return min(found)[1] if found else None


def _published(main: Tag) -> tuple[str | None, str | None]:
    """The date a document on the list of veiledere gives, and the word it gives it by ("Publisert")."""
    for label in main.find_all("span", class_="bl-semibold"):
        time = label.find_next_sibling("time")
        if time is not None:
            return _date(str(time.get("datetime") or "")) or _date(time.get_text()), _spaces(label.get_text()).rstrip(": ")
    return None, None


def _letter_date(main: Tag, crumb: str) -> tuple[str | None, str | None]:
    """The date of a tolkningsuttalelse: its "Dato:" line, else the date its entry in the list starts with."""
    for line in main.find_all("li"):
        if match := re.match(r"Dato:\s*(.+)", _spaces(line.get_text())):
            if day := _date(match.group(1)):
                return day, "Dato"
    return (_date(crumb), "Dato i listen") if _date(crumb) else (None, None)


def _notice(main: Tag) -> tuple[str | None, str | None]:
    """The box Bufdir has set between the title and the text of some documents: its words, and "Sist faglig oppdatert" as a date.

    The words are Bufdir's own, whole paragraphs. Only a paragraph that speaks of the document being updated or revised is kept:
    the box is also used for other messages, and one that is only a link ("Les mer om …") says nothing.
    """
    holder = main.find(attrs={"data-epi-edit": "OnConsultation"})
    lines, changed, waits = [], None, False
    for p in holder.find_all("p") if holder else ():
        text = _spaces(p.get_text())
        if match := _LAST_CHANGED.match(text):    # the date stands after the words, or in a paragraph of its own
            changed = _date(match.group(1))
            waits = changed is None
        elif waits and _date(text):
            changed, waits = _date(text), False
        elif text and not (p.find("a") and text == _spaces("".join(a.get_text() for a in p.find_all("a")))):
            if _ABOUT_ITS_OWN_STATE.search(text):
                lines.append(text)
    return "\n".join(lines) or None, changed


def _own_words(main: Tag) -> list[tuple[Tag, str]]:
    """Each heading, paragraph, list point and cell with its own words, in order. One that holds others does not repeat theirs."""
    for unwanted in main.find_all(["script", "style", "nav", "aside", "svg", "button"]):
        unwanted.decompose()
    for shown_twice in main.find_all("h1", attrs={"aria-hidden": "true"}):
        shown_twice.decompose()
    for line_break in main.find_all("br"):
        line_break.replace_with(" ")
    words: dict[int, list[str]] = {}
    for string in main.find_all(string=True):
        if (owner := string.find_parent(_BLOCKS)) is not None:
            words.setdefault(id(owner), []).append(string)
    return [(block, _spaces("".join(words[id(block)]))) for block in main.find_all(_BLOCKS) if id(block) in words]


def _passages(blocks: list[tuple[Tag, str]], address: str) -> list[dict[str, Any]]:
    """The blocks with a "§" in them, each with the nearest heading above it and the id that heading can be reached by."""
    heading, anchor, passages = None, None, []
    for block, text in blocks:
        if block.name in _HEADINGS:
            heading, anchor = text, block.get("id") or anchor
        if "§" not in text:
            continue
        links = [{"text": _spaces(a.get_text()), "href": urljoin(address, a["href"])} for a in block.find_all("a", href=True)
                 if a.find_parent(_BLOCKS) is block and "lovdata.no/" in a["href"]]
        others = block.name in ("blockquote", "figcaption") or block.find_parent(["blockquote", "figure"]) is not None  # the law's words, or a third party's
        passages.append({"heading": heading, "anchor": anchor, "in_heading": block.name in _HEADINGS, "text": text, "links": links, **({"quotes_others": True} if others else {})})
    return passages


def _names(blocks: list[tuple[Tag, str]]) -> list[dict[str, str]]:
    """The short names the document itself gives an act: by a link to it at Lovdata, or in brackets after its title.

    ``{"name": "fosterhjemsforskriften", "href": …}`` or ``{"name": "rettighetsforskriften", "before": "… forskrift om …"}``.
    Which act a title is, is for the build to say: it has the titles.
    """
    found: list[dict[str, str]] = []
    for block, text in blocks:
        for a in block.find_all("a", href=True):
            name = _spaces(a.get_text()).strip(" .,;:()").lower()
            if a.find_parent(_BLOCKS) is block and "lovdata.no/" in a["href"] and _SHORT_NAME.fullmatch(name):
                found.append({"name": name, "href": a["href"]})
        for m in _IN_BRACKETS.finditer(text):
            found.append({"name": m["name"].lower(), "before": text[max(0, m.start() - 250):m.start()].rstrip()})
    return [n for i, n in enumerate(found) if n not in found[:i]]


def read_page(markup: str, address: str) -> dict[str, Any]:
    """One document. Raises ``UnknownLayout`` when the page has no title of its own."""
    where = place(address)
    if where is None:
        raise NotAllowed(address)
    listed, name, issuer = where
    main = BeautifulSoup(markup, "lxml").find("main")
    title = _spaces(main.find("h1").get_text()) if main and main.find("h1") else ""
    if not title:
        raise UnknownLayout(f"{address} has no title in its main part")
    crumbs = main.select("nav[aria-label='Du er her:'] li")
    crumb = _spaces(crumbs[-1].get_text()) if crumbs else ""
    day, label = _letter_date(main, crumb) if listed.startswith("tolkningsuttalelser") else _published(main)
    notice, changed = _notice(main)
    blocks = _own_words(main)
    passages = _passages(blocks, address)
    if listed.startswith("tolkningsuttalelser"):  # a letter may be about a person's case: a heading inside it is its words too
        passages = [{**p, "heading": None} for p in passages]
    return {"id": f"bufdir:{listed}:{name}", "publisher": PUBLISHER, "issuer": issuer, "list": listed, "document_title": title, "page_title": title,
            "document_url": address, "page_url": address, "kind": kind_of(title, listed), "published": day, "date_label": label, "last_changed": changed,
            "publisher_status": None, "publisher_notice": notice,
            "names": _names(blocks), "passages": passages,
            "signs_outside_passages": main.get_text().count("§") - sum(p["text"].count("§") for p in passages)}
