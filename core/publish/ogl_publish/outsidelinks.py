"""Which outside links an exported folder carries, and where: what ``scripts/link_status.py`` asks for (issue #424).

``ogl_publish export`` writes the list as ``data/outside_links.json``, so the weekly check can fetch one file from the site
that is live and needs no build. Nothing is asked for here.

**Lovdata's addresses are not in it.** They are never asked (AGENTS.md rule 2), and nearly every section has one: with them the
list was 31.5 MB, more than a host takes of one file, and no build could be put on the site.

**An address with a slot for the kommune** ("{code}", which the page fills in as it draws) is listed for one kommune. As it stands
it opens for nobody, and one kommune tells whether the address works (issue #767).
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

FILE = "data/outside_links.json"
OWN_FILES = (FILE, "data/link_status.json", "data/links_noted.json")
PLACES_KEPT = 5


def host_of(url: str) -> str:
    return (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")


def is_under(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def is_lovdata(url: str) -> bool:
    try:
        return is_under(host_of(url), "lovdata.no")
    except ValueError:
        return False


_ADDRESS = re.compile(r"https?://\S+", re.IGNORECASE)
_IN_PAGE = re.compile(r"""["'`(](https?://[^\s"'`()<>\\]+)["'`)]""")
_STATBANK = re.compile(r'href="(https://www\.ssb\.no/statbank/table/\d{5})"')
_ANY_KOMMUNE, _ONE_KOMMUNE = "{code}", "0301"
_NAMES_ONLY = ("http://www.w3.org/",)  # the names of XML namespaces, which are not links
# The page of the portal that shows a row, by the file the row stands in.
_PAGES = {"data/forms.json": "#form/", "data/service_types.json": "#service-type/", "data/law_decisions.json": "#law-decision/"}


def _values(value: Any, name: str, owner: Mapping[str, Any] | None) -> Iterator[tuple[str, str, Mapping[str, Any] | None]]:
    """Every string in a JSON value that is an address, with the field it stands in and the nearest row with an id."""
    if isinstance(value, str):
        # What a register gives as a web address is a link on the portal's page whatever is written there ("Altinn.no").
        if _ADDRESS.fullmatch(value.strip()) or (name == "web_address" and value.strip()):
            yield value.strip(), name, owner
    elif isinstance(value, dict):
        owner = value if isinstance(value.get("id"), str) else owner
        for key, inner in value.items():
            yield from _values(inner, key, owner)
    elif isinstance(value, list):
        for inner in value:
            yield from _values(inner, name, owner)


@dataclass
class Link:
    url: str
    carried_by: list[dict[str, Any]] = field(default_factory=list)  # the first PLACES_KEPT
    places: int = 0  # how many times it is carried
    forms: list[tuple[str | None, str | None]] = field(default_factory=list)  # number and title of the forms whose page it is


def collect(dist: Path) -> dict[str, Link]:
    """Every outside address in the export's files but Lovdata's, with where it stands. Addresses inside the law's own text are text, not links."""
    links: dict[str, Link] = {}

    def add(url: str, file: str, name: str | None, row: str | None, page: str | None) -> Link | None:
        if is_lovdata(url):
            return None
        url = url.replace(_ANY_KOMMUNE, _ONE_KOMMUNE)
        link = links.setdefault(url, Link(url))
        link.places += 1
        place = {"file": file, "field": name, "id": row, "page": page}
        if len(link.carried_by) < PLACES_KEPT and place not in link.carried_by:
            link.carried_by.append(place)
        return link

    for path in sorted((dist / "data").rglob("*.json")):
        file = path.relative_to(dist).as_posix()
        # The search index holds no links, and the files about links would keep addresses that nothing carries any more.
        if file.startswith("data/search/") or file in OWN_FILES:
            continue
        content = json.loads(path.read_text("utf-8"))
        document = content["document"]["id"] if file.startswith("data/doc/") else None
        for url, name, owner in _values(content, "", None):
            row = (owner or {}).get("id") or document
            page = "#document/" + document if document else _PAGES[file] + row if file in _PAGES and row else None
            link = add(url, file, name or None, row, page)
            if link and file == "data/forms.json" and name == "web_address" and owner:
                link.forms.append((owner.get("number"), owner.get("title")))
    for path in sorted(p for p in (*dist.iterdir(), *dist.glob("demo/*/*")) if p.suffix in (".html", ".js", ".txt")):  # the portal's own files, and the demos beside it
        for url in _IN_PAGE.findall(path.read_text("utf-8")):
            if "${" not in url and not url.startswith(_NAMES_ONLY):
                add(html.unescape(url), path.relative_to(dist).as_posix(), None, None, None)
    # The SSB tables a source line names by number become links on the page. The plain pages hold them as links already (issue #767).
    for path in sorted((dist / "les").rglob("*.html")):
        for url in dict.fromkeys(_STATBANK.findall(path.read_text("utf-8"))):
            add(url, path.relative_to(dist).as_posix(), None, None, None)
    return links


def rows(links: Mapping[str, Link]) -> list[dict[str, Any]]:
    return [asdict(links[url]) for url in sorted(links)]


def read(path: Path) -> dict[str, Link]:
    return {row["url"]: Link(**{**row, "forms": [tuple(f) for f in row["forms"]]}) for row in json.loads(path.read_text("utf-8"))}
