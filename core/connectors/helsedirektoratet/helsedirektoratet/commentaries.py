"""Read Helsedirektoratet's lovkommentarer: per section, the law text it quotes and the directorate's own comment.

Helsedirektoratet publishes some of its rundskriv as a law "med kommentarer": a page per chapter, and on it one block
per section with the section's text (quoted from Lovdata, marked so) and "Helsedirektoratets kommentarer". Each block
names its section in a ``data-lovdata-url`` such as ``NL/lov/1999-07-02-63/§2-1`` and carries Lovdata's own anchor
(``kapittel-2-paragraf-1``) as its id. So a comment is tied to a section of this project's build by the publisher's own
markup, not by a guess.

A page's first heading is the chapter's. The rundskriv's own title is what the page's breadcrumb calls the page above it,
``/rundskriv/<name>-med-kommentarer`` (issue #261); it is never made from the address.

**Licence.** Helsedirektoratet states that content fetched from helsedirektoratet.no is under the Norwegian licence for
public data (NLOD) and that Helsedirektoratet is to be named as the source (helsedirektoratet.no/om-oss/apne-data-api/
om-api-tjenesten, read 21 Dec 2026). That page is about its open data APIs; these are ordinary web pages, so the build does
not mark the licence as verified (rule 6). The law text the page quotes is not kept: it is Lovdata's, and the build has it.

**What is asked for.** The addresses the sitemap lists under ``/rundskriv/<name>-med-kommentarer/``. The sitemap leaves out
the rundskriv to helse- og omsorgstjenesteloven, the one with most on a kommune's duties (seen 22 Dec 2026), so its own
first page is asked for too, and the chapters it links to. robots.txt allows ``/rundskriv/``. One page at a time, with a pause.

One rundskriv is not called "med kommentarer" and has the same markup all the same: the one on people without permanent
residence, which comments on each section of a regulation (``NAMED``). There some comments are split: "§ 5" is followed by blocks
of their own for "§ 5 bokstav a" and so on. Such a block has no link to Lovdata, but its heading names the section of the block
above it, so its text is put after that section's comment, under its own heading. A block whose heading names another section
is listed as not read.
"""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

SITE = "https://www.helsedirektoratet.no"
SITEMAP = f"{SITE}/sitemap.xml"
LICENCE = "NLOD (as Helsedirektoratet states it for its open data; not marked verified for these pages)"
ATTRIBUTION = "Kilde: Helsedirektoratet"
NAMED = ("personer-uten-fast-opphold-i-riket--rett-til-helse-og-omsorgstjenester-og-dekning-av-utgifter",)
_NAMES = "|".join(("[a-z0-9-]+-med-kommentarer", *map(re.escape, NAMED)))
PAGE = re.compile(rf"^https://www\.helsedirektoratet\.no/rundskriv/({_NAMES})/([A-Za-z0-9-]+)$")
COVER = re.compile(rf"^https://www\.helsedirektoratet\.no/rundskriv/({_NAMES})$")
NOT_IN_THE_SITEMAP = tuple(f"{SITE}/rundskriv/{name}" for name in ("helse-og-omsorgstjenesteloven-med-kommentarer", *NAMED))
LOVDATA_URL = re.compile(r"^(NL|SF)/(lov|forskrift)/(\d{4}-\d{2}-\d{2}-\d+)/")
FOOTER = re.compile(r"\n*(?:Lukk\s*)?Siste faglige endring:\s*(\d{1,2}\.\s*\w+\s+\d{4}).*$", re.S)
MONTHS = {m: n for n, m in enumerate(("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september",
                                      "oktober", "november", "desember"), start=1)}
LETTER = re.compile(r"^§\s*(\d+(?:-\d+)?(?:\s?[a-z])?)\s+bokstav\s+[a-zæøå]\b")   # "§ 5 bokstav a – retten til …"
ANCHOR = re.compile(r"^(?:kapittel-[0-9a-z-]+-)?paragraf-[0-9a-z-]+$")


def _date(text: str) -> str | None:
    """"31. mai 2024" as 2024-05-31; None for a form not known."""
    match = re.match(r"(\d{1,2})\.\s*(\w+)\s+(\d{4})$", " ".join(text.split()))
    if not match or match.group(2).lower() not in MONTHS:
        return None
    return f"{match.group(3)}-{MONTHS[match.group(2).lower()]:02d}-{int(match.group(1)):02d}"


class NotAllowed(ValueError):
    """An address this reader may not ask for."""


def allowed(address: str) -> str:
    if address != SITEMAP and not PAGE.match(address) and not COVER.match(address):
        raise NotAllowed(f"{address} is not a page of a rundskriv this reader has been given")
    return address


def pages_in_sitemap(xml: str) -> list[str]:
    """The chapter pages of every "…-med-kommentarer" rundskriv the sitemap lists, sorted, each once."""
    found = {html.unescape(u).strip().rstrip("/") for u in re.findall(r"<loc>([^<]+)</loc>", xml)}
    return sorted(u for u in found if PAGE.match(u))


def chapters_of(cover: str, markup: str) -> list[str]:
    """The chapter pages a rundskriv's own first page links to, each once, in the page's order."""
    found = (urljoin(cover, html.unescape(u)).split("#")[0].rstrip("/") for u in re.findall(r'href="([^"]+)"', markup))
    return list(dict.fromkeys(u for u in found if PAGE.match(u) and u.startswith(cover + "/")))


class _Blocks(HTMLParser):
    """Walks the page and collects, per section block, the lovdata address, the anchor, the heading and the comment text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict[str, Any]] = []
        self.first_heading: list[str] = []
        self.crumbs: list[tuple[str, list[str]]] = []   # the breadcrumb's links: address and text
        self._in_h1 = False
        self._trail = 0          # depth inside the breadcrumb's <nav> elements
        self._crumb: list[str] | None = None
        self._items = 0          # open <li> elements in the breadcrumb
        self._skip = 0           # inside <script> or <style>
        self._quote = 0          # depth inside the quoted law text (<section class="… lovdata-raw-content">)
        self._heading: list[str] | None = None
        self._comment: list[str] | None = None
        self._h3: list[str] | None = None
        self._divs = 0           # open <div> elements
        self._block_at: int | None = None   # the depth of the open section block's own <div>

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag in ("script", "style"):
            self._skip += 1
            return
        elif tag == "h1":
            self._in_h1 = True
        elif tag == "nav" and (self._trail or "brødsmule" in (a.get("aria-label") or "").lower()):
            self._trail += 1
        elif tag == "li" and self._trail:
            self._items += 1
        elif tag == "a" and self._items:
            self._crumb = []
            self.crumbs.append((a.get("href") or "", self._crumb))
        if tag == "div":
            self._divs += 1
        if tag == "div" and "b-collapsible--background" in classes:
            self._flush()
            self.blocks.append({"lovdata_url": None, "anchor": None, "heading": "", "comment": "", "last_changed": None, "of_letter": False})
            self._block_at = self._divs
        elif tag == "span" and "b-collapsible__heading" in classes and self.blocks and not self.blocks[-1]["heading"]:
            self._heading = []
        elif tag == "section" and "lovdata-raw-content" in classes:
            self._quote += 1
        elif self._quote and tag == "section":
            self._quote += 1
        elif tag == "article" and "legalArticle" in classes and self.blocks and self.blocks[-1]["lovdata_url"] is None:
            self.blocks[-1]["lovdata_url"] = a.get("data-lovdata-url")
            self.blocks[-1]["anchor"] = a.get("id")
        elif tag == "h3" and not self._quote and not (self._comment is not None and self.blocks[-1]["of_letter"]):
            self._h3 = []
        elif tag == "div" and "t-body-text" in classes and self._block_at is not None and self._comment is None and LETTER.match(self.blocks[-1]["heading"]):
            self.blocks[-1]["of_letter"] = True
            self._comment = []
        elif self._comment is not None and tag in ("p", "li", "br", "h3", "h4", "h5", "tr"):
            self._comment.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "div":
            if self._block_at is not None and self._divs == self._block_at:
                self._flush()          # the block is closed: what follows is not its comment
                self._block_at = None
            self._divs -= 1
        elif tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif tag == "h1":
            self._in_h1 = False
        elif tag == "nav" and self._trail:
            self._trail -= 1
        elif tag == "li" and self._items:
            self._items -= 1
        elif tag == "a":
            self._crumb = None
        elif tag == "span" and self._heading is not None:
            self.blocks[-1]["heading"] = " ".join("".join(self._heading).split())
            self._heading = None
        elif tag == "section" and self._quote:
            self._quote -= 1
        elif tag == "h3" and self._h3 is not None:
            text = " ".join("".join(self._h3).split())
            self._h3 = None
            if text == "Helsedirektoratets kommentarer" and self.blocks:
                self._comment = []
            elif self._comment is not None and text:  # a heading inside the comment ("Første ledd"): the comment goes on under it
                self._comment.append(f"\n{text}\n")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._in_h1:
            self.first_heading.append(data)
        if self._crumb is not None:
            self._crumb.append(data)
        if self._heading is not None:
            self._heading.append(data)
        if self._h3 is not None:
            self._h3.append(data)
        elif self._comment is not None and not self._quote:
            self._comment.append(data)

    def _flush(self) -> None:
        if self._comment is not None and self.blocks:
            text = "\n".join(" ".join(line.split()) for line in "".join(self._comment).split("\n"))
            text = re.sub(r"\n{2,}", "\n\n", text).strip()
            # The block ends in the page's own controls and the date of the last change: kept as a date, not as comment.
            tail = FOOTER.search(text)
            if tail:
                self.blocks[-1]["last_changed"] = _date(tail.group(1))
                text = text[:tail.start()].strip()
            self.blocks[-1]["comment"] = text
        self._comment = None

    def close(self) -> None:
        super().close()
        self._flush()


def _letters_joined(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The blocks, with the text of a "§ 5 bokstav a" put after the comment to § 5 when that is the section above it."""
    joined: list[dict[str, Any]] = []
    for block in blocks:
        above = joined[-1] if joined else None
        if block["of_letter"] and block["comment"] and above and (above["lovdata_url"] or "").endswith("/§" + LETTER.match(block["heading"]).group(1).replace(" ", "")):
            above["comment"] = "\n\n".join(t for t in (above["comment"], block["heading"], block["comment"]) if t)
            above["last_changed"] = max(filter(None, (above["last_changed"], block["last_changed"])), default=None)
        else:
            joined.append(block)
    return joined


def read_page(markup: str, address: str) -> dict[str, Any]:
    """Every section block on one chapter page: the section it is about and the directorate's comment to it."""
    match = PAGE.match(address)
    if not match:
        raise NotAllowed(address)
    parser = _Blocks()
    parser.feed(markup)
    parser.close()
    chapter_heading = " ".join("".join(parser.first_heading).split()) or None
    above = address.rsplit("/", 1)[0]
    title = next((name for href, parts in parser.crumbs
                  if urljoin(address, href).rstrip("/") == above and (name := " ".join("".join(parts).split()))), None)
    records, unread = [], []
    for block in _letters_joined(parser.blocks):
        where = LOVDATA_URL.match(block["lovdata_url"] or "")
        anchor = block["anchor"] or ""
        if not where or not ANCHOR.match(anchor):
            unread.append(block["heading"] or block["lovdata_url"] or "a block without a heading")
            continue
        kind, number = ("law" if where.group(2) == "lov" else "forskrift"), where.group(3)
        records.append({
            "id": f"helsedirektoratet:{match.group(1)}:{number}:{anchor}",
            "rundskriv": match.group(1), "rundskriv_title": title, "chapter_heading": chapter_heading, "chapter_page": match.group(2), "page_url": address, "section_url": f"{address}#{anchor}",
            "document_id": f"{kind}:{number}", "section_id": f"section:{number}:{anchor}", "lovdata_url": block["lovdata_url"],
            "heading": block["heading"], "comment": block["comment"] or None, "comment_characters": len(block["comment"] or ""),
            "last_changed": block["last_changed"],
        })
    return {"title": title, "records": records, "blocks": len(parser.blocks), "unread": unread, "host": urlparse(address).netloc}
