"""Which outside links an exported folder carries, and where: what ``scripts/link_status.py`` asks for (issue #424).

``ogl_publish export`` writes the list as ``data/outside_links.json``, so the weekly check can fetch one file from the site
that is live and needs no build. Nothing is asked for here.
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
# A section's own address at Lovdata, put together by the connector: about 93,000 of them, never asked for (lovdata.no is asked by
# no program), and 25 of the list's 31 MB, which is more than a file of the export may hold. The document's own address is kept.
NOT_LISTED = ("lovdata_url",)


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
    in_data: bool | None = None  # for an address at Lovdata that names a law or regulation: whether the export has that document


_LAW_IN_ADDRESS = re.compile(r"/(lov|forskrift)/(\d{4})[/-](\d\d)[/-](\d\d)(?:[/-](\d+))?")


def law_named(url: str) -> tuple[str, str, int] | None:
    """The document an address at Lovdata names: kind, date and number. Lovdata writes the number with and without a zero before it."""
    found = _LAW_IN_ADDRESS.search(url)
    return ("law" if found[1] == "lov" else "forskrift", f"{found[2]}-{found[3]}-{found[4]}", int(found[5] or 0)) if found else None


def collect(dist: Path) -> dict[str, Link]:
    """Every outside address in the export's files, with where it stands. Addresses inside the law's own text are text, not links."""
    links: dict[str, Link] = {}

    def add(url: str, file: str, name: str | None, row: str | None, page: str | None) -> Link:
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
            if name in NOT_LISTED and is_lovdata(url):
                continue
            row = (owner or {}).get("id") or document
            page = "#document/" + document if document else _PAGES[file] + row if file in _PAGES and row else None
            link = add(url, file, name or None, row, page)
            if file == "data/forms.json" and name == "web_address" and owner:
                link.forms.append((owner.get("number"), owner.get("title")))
    for path in sorted(p for p in dist.iterdir() if p.suffix in (".html", ".js", ".txt")):
        for url in _IN_PAGE.findall(path.read_text("utf-8")):
            if "${" not in url and not url.startswith(_NAMES_ONLY):
                add(html.unescape(url), path.name, None, None, None)
    listed = dist / "data" / "documents.json"
    if listed.is_file():
        documents = {law_named("/" + row[0].replace("law:", "lov:").replace(":", "/")) for row in json.loads(listed.read_text("utf-8"))}
        for link in links.values():
            if is_lovdata(link.url) and (named := law_named(link.url)):
                link.in_data = named in documents
    return links


def rows(links: Mapping[str, Link]) -> list[dict[str, Any]]:
    return [asdict(links[url]) for url in sorted(links)]


def read(path: Path) -> dict[str, Link]:
    return {row["url"]: Link(**{**row, "forms": [tuple(f) for f in row["forms"]]}) for row in json.loads(path.read_text("utf-8"))}
