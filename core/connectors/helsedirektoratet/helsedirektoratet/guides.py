"""Read the few pages of Helsedirektoratet's guides (veiledere) that say in plain words what a service is (issue #454).

Some service types are only named by the law. Helsedirektoratet's guides say what such a service is for. This reader asks for the
pages in ``PAGES`` and nothing else: one page for each service, chosen by hand. It keeps the page's running text, one line per
paragraph or list item, as the directorate wrote it; the build picks the sentences and looks each one up again in this text.

What the page sets out as a quotation (``<blockquote>``) is not kept: it may be someone else's words. The guide's title is what the
page's breadcrumb calls the guide, and the date is the page's own "Siste faglige endring". Neither is made from the address.

**Licence.** As for the comments (``commentaries``): NLOD is stated for the directorate's open data, not for these ordinary web
pages, so the licence is not marked as verified (rule 6). robots.txt allows ``/veiledere/`` (read 23 Dec 2026).
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin

from .commentaries import SITE, NotAllowed, _date

IPLOS = f"{SITE}/veiledere/registrering-av-iplos-data-i-kommunen/rapportering-av-tjenester-med-definisjoner-og-rapporteringskrav"
PAGES = (
    f"{IPLOS}/dagaktivitetstilbud",
    f"{IPLOS}/helsetjenester-i-hjemmet",
    f"{IPLOS}/praktisk-bistand-daglige-gjoremal",
    f"{IPLOS}/stottekontakt",
    f"{SITE}/veiledere/psykososiale-tiltak-ved-kriser-ulykker-og-katastrofer/innledning-og-begrepsbruk/begrepsbruk",
)
CHANGED = re.compile(r"Siste faglige endring:\s*(\d{1,2}\.\s*\w+\s+\d{4})")
LINE = ("p", "li", "br", "h2", "h3", "h4", "h5", "tr")


def allowed(address: str) -> str:
    if address not in PAGES:
        raise NotAllowed(f"{address} is not one of the guide pages this reader is written for")
    return address


def guide_address(address: str) -> str:
    """The front page of the guide a page belongs to: /veiledere/<guide>."""
    return "/".join(address.split("/")[:5])


class _Page(HTMLParser):
    """The page's heading, its breadcrumb, its running text and everything else as one text (for the date)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.heading: list[str] = []
        self.body: list[str] = []
        self.all: list[str] = []
        self.crumbs: list[tuple[str, list[str]]] = []
        self._divs = 0
        self._body_at: int | None = None    # the depth of the running text's own <div>
        self._quote = self._trail = self._skip = 0
        self._in_h1 = False
        self._crumb: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "div":
            self._divs += 1
            if self._body_at is None and "t-body-text" in (a.get("class") or "").split():
                self._body_at = self._divs
                self.body.append("\n")
        elif tag == "h1":
            self._in_h1 = True
        elif tag == "nav" and (self._trail or "brødsmule" in (a.get("aria-label") or "").lower()):
            self._trail += 1
        elif tag == "a" and self._trail:
            self._crumb = []
            self.crumbs.append((a.get("href") or "", self._crumb))
        elif tag == "blockquote":
            self._quote += 1
        if tag in LINE and self._body_at is not None:
            self.body.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif tag == "div":
            if self._body_at == self._divs:
                self._body_at = None
            self._divs -= 1
        elif tag == "h1":
            self._in_h1 = False
        elif tag == "nav" and self._trail:
            self._trail -= 1
        elif tag == "a":
            self._crumb = None
        elif tag == "blockquote" and self._quote:
            self._quote -= 1
        if tag in LINE and self._body_at is not None:
            self.body.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        self.all.append(data)
        if self._in_h1:
            self.heading.append(data)
        if self._crumb is not None:
            self._crumb.append(data)
        if self._body_at is not None and not self._quote:
            self.body.append(" ".join(data.split("\n")))


def _words(parts: list[str]) -> str:
    return " ".join("".join(parts).split())


def read_page(markup: str, address: str) -> dict[str, Any] | None:
    """The page as one record, or None when it has no running text, no heading or no guide in its breadcrumb."""
    allowed(address)
    parser = _Page()
    parser.feed(markup)
    parser.close()
    lines = [line for raw in "".join(parser.body).split("\n") if (line := " ".join(raw.split()))]
    guide = guide_address(address)
    title = next((name for href, parts in parser.crumbs if urljoin(address, href).rstrip("/") == guide and (name := _words(parts))), None)
    heading = _words(parser.heading)
    if not (lines and title and heading):
        return None
    changed = CHANGED.search(_words(parser.all))
    return {"id": "helsedirektoratet:" + address.removeprefix(SITE + "/"), "guide_url": guide, "guide_title": title, "page_title": heading, "page_url": address,
            "last_changed": _date(changed.group(1)) if changed else None, "text": "\n".join(lines)}
