"""Which outside links an exported folder carries, and where: what ``scripts/link_status.py`` asks for (issue #424).

``ogl_publish export`` writes the list in parts, ``data/outside_links/1.json`` and on, and ``data/outside_links.json`` names them with
their size and checksum. The weekly check fetches that one file from the site that is live, and the parts it names, and needs no build.
Nothing is asked for here.

**The parts are cut by size** (issue #1049): the addresses in order, and a new part before one would pass ``PART_BYTES``. The export stops
at a file over its limit, and the list grows with every page that has outside links. Cut by letter or by kind, one part would still grow
without end: a third of the list is hosts that begin with "d". What the links answered, ``data/link_status.json``, has a row for each of
them and is cut the same way (issue #1056).

**The addresses the project makes at Lovdata are not in it**: a section's and a chapter's ``lovdata_url`` and a document's own ``eli``
in ``data/doc/``, wherever else they stand. Nearly every section has one: with them the list was 31.5 MB, more than a host takes of one
file, and no build could be put on the site (issue #504). Every other address at Lovdata is in it, such as what a form, a register
or a text gives (issue #505). None is ever asked (AGENTS.md rule 2). Each is only held against what the build has: whether it has a
form Lovdata uses (``has_lovdata_form``), and whether the law or regulation it names is in the data (``in_data``). ``lovdata_check``
counts them, for the build notes and ``LOVDATA_FILE``. An address that names a document the data does not have is not thereby
wrong, and the document is not thereby repealed: the data holds the law that is in force, from Lovdata's packs.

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

from .address import SITE
from .splits import FOLDERS as _SPLIT_FOLDERS

FILE = "data/outside_links.json"  # names the parts
PARTS = "data/outside_links/"
STATUS_FILE = "data/link_status.json"  # names the parts of what the links answered
STATUS_PARTS = "data/link_status/"
PART_BYTES = 4_000_000  # about a quarter of what the export takes of one file
LOVDATA_FILE = "data/lovdata_addresses.json"  # the counts of what the addresses at Lovdata were held against, and those that do not fit
OWN_FILES = (FILE, STATUS_FILE, "data/links_noted.json", LOVDATA_FILE)
PLACES_KEPT = 3
# Where the same addresses stand by another key: the pages of a service are in data/kommune_local/ too, the services on a section's page in data/state_services.json,
# and the parts of a large file in the whole file (issue #1332).
SAID_ELSEWHERE = ("data/service_pages/", "data/section_state/", *_SPLIT_FOLDERS)


def host_of(url: str) -> str:
    return (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")


def is_under(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def is_lovdata(url: str) -> bool:
    try:
        return is_under(host_of(url), "lovdata.no")
    except ValueError:
        return False


# The fields where the project's own files repeat a document's or a section's address: those places are not counted for an address it made.
REPEATED_IN = ("eli", "url")


def made_here(url: str, file: str, name: str | None) -> bool:
    """Whether this is an address at Lovdata the project's connector made from the pack: a section's or a chapter's, or a document's own."""
    return is_lovdata(url) and (name == "lovdata_url" or (name == "eli" and file.startswith("data/doc/")))


# The forms of address Lovdata uses for a document, as they were held before #504 (scripts/link_status.py at 91f5032), and Nav's
# circulars, which Lovdata publishes at nav/rundskriv/ and this project reads there (steps/circularrequirements.py).
_LOVDATA_FORM = re.compile(r"https://(?:www\.)?lovdata\.no/(?:eli/[^\s?#]+|(?:pro/#|)dokument/[^\s?#]+(?:\?[^\s#]*)?(?:#\S+)?|(?:lov|forskrift)/\S+|nav/rundskriv/[^\s?#/]+(?:#\S+)?)?")
_LAW_IN_ADDRESS = re.compile(r"/(lov|forskrift)/(\d{4})[/-](\d\d)[/-](\d\d)(?:[/-](\d+))?")


def has_lovdata_form(url: str) -> bool:
    return bool(_LOVDATA_FORM.fullmatch(url))


def law_named(url: str) -> tuple[str, str, int] | None:
    """The document an address at Lovdata names: kind, date and number. Lovdata writes the number with and without a zero before it."""
    found = _LAW_IN_ADDRESS.search(url)
    return ("law" if found[1] == "lov" else "forskrift", f"{found[2]}-{found[3]}-{found[4]}", int(found[5] or 0)) if found else None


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
    in_data: bool | None = None  # for an address at Lovdata that names a law or regulation: whether the export has that document


def collect(dist: Path) -> dict[str, Link]:
    """Every outside address in the export's files but those the project made at Lovdata, with where it stands. Addresses inside the law's own text are text, not links."""
    links: dict[str, Link] = {}
    made: set[str] = set()  # the addresses the project made at Lovdata
    repeated: dict[str, list[tuple[str, str | None, str | None, str | None]]] = {}  # places at Lovdata that may repeat one, held until all are read

    def add(url: str, file: str, name: str | None, row: str | None, page: str | None, held: bool = True) -> Link | None:
        if made_here(url, file, name):
            made.add(url)
            return None
        if held and name in REPEATED_IN and is_lovdata(url):
            repeated.setdefault(url, []).append((file, name, row, page))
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
    # What a form, a register or a text gives at Lovdata is listed. Where the project only repeats the address it made itself, it is not.
    for url, places in repeated.items():
        if url not in made:
            for place in places:
                add(url, *place, held=False)
    # /tvilling/ is made from data/ and a pack from outside the build (issue #1153): what it adds is the addresses that stand nowhere in data/ and are not the portal's own.
    known = set(links)
    for path in sorted((dist / "tvilling").glob("*.json")):
        for url, name, _ in _values(json.loads(path.read_text("utf-8")), "", None):
            if url not in known and host_of(url) != host_of(SITE) and not is_lovdata(url):  # at Lovdata, as for the site's own files below
                add(url, path.relative_to(dist).as_posix(), name or None, None, None)
    for path in sorted(p for p in (*dist.iterdir(), *dist.glob("parts/*"), *dist.glob("demo/*/*")) if p.suffix in (".html", ".js", ".txt")):  # the portal's own files with the parts that come later, and the demos beside it
        for url in _IN_PAGE.findall(path.read_text("utf-8")):
            if "${" not in url and not url.startswith(_NAMES_ONLY) and not is_lovdata(url):  # at Lovdata, the project's own pages and demos give no address of a source
                add(html.unescape(url), path.relative_to(dist).as_posix(), None, None, None)
    # The SSB tables a source line names by number become links on the page. The plain pages hold them as links already (issue #767).
    for path in sorted((dist / "les").rglob("*.html")):
        for url in dict.fromkeys(_STATBANK.findall(path.read_text("utf-8"))):
            add(url, path.relative_to(dist).as_posix(), None, None, None)
    listed = dist / "data" / "documents.json"
    if listed.is_file():
        documents = {law_named("/" + row[0].replace("law:", "lov:").replace(":", "/")) for row in json.loads(listed.read_text("utf-8"))}
        for link in links.values():
            if is_lovdata(link.url) and (named := law_named(link.url)):
                link.in_data = named in documents
    return links


def lovdata_check(links: Mapping[str, Link]) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """What the addresses at Lovdata in the list were held against, as counts, and those that do not fit: an address that does not
    have a form Lovdata uses, or that names a law or regulation the data does not have. Nothing is asked."""
    at_lovdata = [links[url] for url in sorted(links) if is_lovdata(url)]
    misfits = [{"url": link.url, "has_lovdata_form": has_lovdata_form(link.url), "names_a_document": link.in_data is not None, "in_data": link.in_data,
                "places": link.places, "carried_by": link.carried_by}
               for link in at_lovdata if not has_lovdata_form(link.url) or link.in_data is False]
    counts = {"addresses": len(at_lovdata), "has_lovdata_form": sum(has_lovdata_form(link.url) for link in at_lovdata),
              "without_lovdata_form": sum(not has_lovdata_form(link.url) for link in at_lovdata),
              "names_a_document": sum(link.in_data is not None for link in at_lovdata), "document_in_data": sum(link.in_data is True for link in at_lovdata),
              "document_not_in_data": sum(link.in_data is False for link in at_lovdata), "do_not_fit": len(misfits), "asked": 0}
    return counts, misfits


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
