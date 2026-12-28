"""Which outside links an exported folder carries, and where: what ``scripts/link_status.py`` asks for (issue #424).

``ogl_publish export`` writes the list in parts, ``data/outside_links/1.json`` and on, and ``data/outside_links.json`` names them with
their size and checksum. The weekly check fetches that one file from the site that is live, and the parts it names, and needs no build.
Nothing is asked for here.

**The parts are cut by size** (issue #1049): the addresses in order, and a new part before one would pass ``PART_BYTES``. The export stops
at a file over its limit, and the list grows with every page that has outside links. Cut by letter or by kind, one part would still grow
without end: a third of the list is hosts that begin with "d". What the links answered, ``data/link_status.json``, has a row for each of
them and is cut the same way (issue #1056).

**Lovdata's addresses are not in it.** They are never asked (AGENTS.md rule 2), and nearly every section has one: with them the
list was 31.5 MB, more than a host takes of one file, and no build could be put on the site.

**An address with a slot for the kommune** ("{code}", which the page fills in as it draws) is listed for one kommune. As it stands
it opens for nobody, and one kommune tells whether the address works (issue #767).

**A file that repeats another file's addresses is not read** (``SAID_ELSEWHERE``), and an address is listed with its first
``PLACES_KEPT`` places: the weekly check fetches the whole list, and nobody needs the rest.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.parse
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

FILE = "data/outside_links.json"  # names the parts
PARTS = "data/outside_links/"
STATUS_FILE = "data/link_status.json"  # names the parts of what the links answered
STATUS_PARTS = "data/link_status/"
PART_BYTES = 4_000_000  # about a quarter of what the export takes of one file
OWN_FILES = (FILE, STATUS_FILE, "data/links_noted.json")
PLACES_KEPT = 3
# Where the same addresses stand by another key: the pages of a service are in data/kommune_local/ too, and the services on a section's page in data/state_services.json.
SAID_ELSEWHERE = ("data/service_pages/", "data/section_state/")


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
        if file.startswith(("data/search/", PARTS, STATUS_PARTS, *SAID_ELSEWHERE)) or file in OWN_FILES:
            continue
        content = json.loads(path.read_text("utf-8"))
        document = content["document"]["id"] if file.startswith("data/doc/") else None
        for url, name, owner in _values(content, "", None):
            row = (owner or {}).get("id") or document
            page = "#document/" + document if document else _PAGES[file] + row if file in _PAGES and row else None
            if file.startswith("data/kommune_local/"):
                page = "#kommune-lokalt/" + path.stem
            link = add(url, file, name or None, row, page)
            if link and file == "data/forms.json" and name == "web_address" and owner:
                link.forms.append((owner.get("number"), owner.get("title")))
    for path in sorted(p for p in (*dist.iterdir(), *dist.glob("parts/*"), *dist.glob("demo/*/*")) if p.suffix in (".html", ".js", ".txt")):  # the portal's own files with the parts that come later, and the demos beside it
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


def in_parts(listed: Iterable[Mapping[str, Any]], folder: str = PARTS) -> tuple[dict[str, Any], dict[str, str]]:
    """What the file that names the parts says, and the text of each part by its name, in ``folder``. No part is over ``PART_BYTES`` but one that holds a single larger row."""
    parts: list[list[str]] = []
    size = 0
    for row in listed:
        text = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        more = len(text.encode("utf-8")) + 1  # and the comma or the bracket after it
        if not parts or size + more > PART_BYTES:
            parts.append([])
            size = 1  # the first bracket
        parts[-1].append(text)
        size += more
    texts = {f"{folder}{number}.json": f"[{','.join(part)}]" for number, part in enumerate(parts, 1)}
    said = [{"file": name, "links": len(part), "bytes": len(data := texts[name].encode("utf-8")), "sha256": hashlib.sha256(data).hexdigest()}
            for name, part in zip(texts, parts, strict=True)]
    return {"links": sum(len(part) for part in parts), "parts": said}, texts


_PART = re.compile(re.escape(PARTS) + r"[1-9]\d{0,3}\.json")


def read(path: Path, fetch: Callable[[str], bytes] | None = None) -> dict[str, Link]:
    """The list from ``FILE`` and its parts. A part is read from the folder beside the file, or with ``fetch`` when there is no such folder.

    A part that is not there or is not the one the file names is a ValueError: a list that lacks some links must not pass for the whole.
    A file from before the list was in parts holds the links itself."""
    said = json.loads(path.read_text("utf-8"))
    if isinstance(said, dict):
        folder = path.parent / PARTS.removeprefix("data/")
        listed: list[dict[str, Any]] = []
        for part in said["parts"]:
            if not _PART.fullmatch(part["file"]):  # the file may come from the network, and this becomes a path
                raise ValueError(f"{part['file']!r} is not the name of a part")
            if folder.is_dir():
                data = (folder / part["file"].removeprefix(PARTS)).read_bytes()
            elif fetch:
                data = fetch(part["file"])
            else:
                raise ValueError(f"the parts are not beside {path}")
            if hashlib.sha256(data).hexdigest() != part["sha256"]:
                raise ValueError(f"{part['file']} is not the part the list names; the site may have been published anew in between")
            listed += json.loads(data)
        if len({row["url"] for row in listed}) != said["links"]:
            raise ValueError(f"the parts hold {len(listed)} links, and the list says {said['links']}")
    else:
        listed = said
    return {row["url"]: Link(**{**row, "forms": [tuple(f) for f in row["forms"]]}) for row in listed}
