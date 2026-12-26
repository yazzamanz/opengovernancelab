"""The ministries' circulars (rundskriv) at regjeringen.no: the list, and each document with its own files.

It runs only where regjeringen.no lets this client in, as it is. The site turned the project's cloud away with 403 on 25 December 2026. That is the
site's no to this program, and running it from another machine or network to get past that no is not allowed (rule 2 in AGENTS.md, as read by the
builder and project manager session on pull request 731). It gives its own name, reads robots.txt first in every run, and asks for one address at a time. **The first refusal ends the run**: any answer but 200 to a page it needs, a robot check, a redirect to an address of another kind, or a
robots.txt that is not given or closes the address, for every program, for this one or for AI agents by name. It never tries again, under another name or from another place.

The first idea for it is a script from the owner's own agent. The RSS feed is not asked for: robots.txt was reported to close it.

A fetched page is outside data. Nothing here goes to the portal: ``look_at`` says what a person must look at first, private persons' names among them.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import feed, pages

BASE = "https://www.regjeringen.no"
LIST = f"{BASE}/no/dokument/lover_regler/rundskriv/id1762/"
AGENT = "OpenGovernanceLab/0.1 (+https://github.com/yazzamanz/opengovernancelab)"
AI_AGENTS = ("ClaudeBot", "Claude-User", "Claude-SearchBot", "Claude-Web", "anthropic-ai", "GPTBot", "ChatGPT-User")   # a site that closes a page to these by name does not want this reader either
PAUSE_SECONDS = 3.0
MOST_BYTES = 50_000_000
MOST_REDIRECTS = 3
MOST_LIST_PAGES = 200
MOST_FILES = 20   # of one document; the rest are listed for a person
FEWEST_KEPT = 0.8   # a list with fewer rows than this part of the last one is taken to be cut short
_ID = re.compile(r"id\d{3,9}")
_LIST_PAGE = re.compile(re.escape(LIST) + r"(?:\?page=\d{1,3})?")
_DOCUMENT = re.compile(re.escape(BASE) + r"/no/dokument(?:er)?/(?:[a-z0-9_-]+/)*(id\d{3,9})/")
_FILE = re.compile(re.escape(BASE) + r"/contentassets/([0-9a-f]{32})/(?:[A-Za-z0-9_-]+/)*([A-Za-z0-9%._-]+\.(?:pdf|docx?|xlsx?|odt))(?:\?[A-Za-z0-9=&_-]*)?", re.IGNORECASE)


class Stop(RuntimeError):
    """The site says no, or something came that is not what was asked for. The run ends here."""


@dataclass(frozen=True)
class Answer:
    status: int
    body: bytes
    location: str | None = None


def checked_id(text: str) -> str:
    """An id is put in an address and in a name of a file, so it is "id" and digits and nothing else."""
    if not _ID.fullmatch(text):
        raise ValueError(f"an id is written like id3198347, got {text!r}")
    return text


def kind_of(address: str) -> str | None:
    """Which of the three kinds of address this reader may ask for it is, or None."""
    for kind, shape in (("list", _LIST_PAGE), ("document", _DOCUMENT), ("file", _FILE)):
        if shape.fullmatch(address):
            return kind
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def http(address: str, timeout: float = 60.0) -> Answer:
    """One request. A redirect is an answer to look at, and is not followed here."""
    try:
        with urllib.request.build_opener(_NoRedirect).open(urllib.request.Request(address, headers={"User-Agent": AGENT}), timeout=timeout) as response:
            body = response.read(MOST_BYTES + 1)
            if len(body) > MOST_BYTES:
                raise Stop(f"{address} is larger than {MOST_BYTES} bytes")
            return Answer(response.status, body)
    except urllib.error.HTTPError as error:
        return Answer(error.code, error.read(20_000), error.headers.get("Location"))
    except (OSError, urllib.error.URLError) as error:
        raise Stop(f"{address} did not answer: {type(error).__name__}: {error}") from error


def crawl_delay(robots: str) -> float:
    """The longest pause robots.txt asks of every program, of this one, or of an AI agent by name."""
    ours, longest, named, in_names = f"{AGENT} {' '.join(AI_AGENTS)}".lower(), 0.0, [], False
    for line in robots.splitlines():
        key, colon, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip().lower()
        if not colon:
            continue
        if key == "user-agent":
            named, in_names = [*named, value] if in_names else [value], True
            continue
        in_names = False
        if key == "crawl-delay" and any(name == "*" or (name and name in ours) for name in named) and re.fullmatch(r"\d+(\.\d+)?", value):
            longest = max(longest, float(value))
    return longest


class Site:
    """regjeringen.no, one request at a time. robots.txt is asked for first, once in a run, and every address is held to it, after a redirect too."""

    def __init__(self, http: Callable[[str], Answer] = http, sleep: Callable[[float], None] = time.sleep, pause: float = PAUSE_SECONDS):
        self.http, self.sleep, self.requested = http, sleep, [feed.ROBOTS]
        answer = http(feed.ROBOTS)
        self.robots = answer.body if answer.status == 200 else b""
        if (reason := self.closed(LIST, answer.status)) is not None:
            raise Stop(reason)
        self.pause = max(pause, crawl_delay(self.robots.decode("utf-8-sig")))

    def closed(self, address: str, status: int = 200) -> str | None:
        return feed.closed_by(status, self.robots, agent=f"{AGENT} {' '.join(AI_AGENTS)}", address=address)

    def get(self, address: str) -> tuple[str, bytes]:
        """The address that answered, and the body. An address of another kind than the one asked for is never asked."""
        kind, start = kind_of(address), address
        if kind is None:
            raise Stop(f"{address} is not an address this reader may ask for")
        for _ in range(MOST_REDIRECTS + 1):
            if reason := self.closed(address):
                raise Stop(f"{address}: {reason}")
            self.sleep(self.pause)
            self.requested.append(address)
            answer = self.http(address)
            if pages.is_challenge(answer.body[:20_000].decode("utf-8", "replace")) or answer.body.strip().startswith(b"error code:"):
                raise Stop(f"{address} answered with a robot check (HTTP {answer.status})")
            if answer.status in (301, 302, 303, 307, 308) and answer.location:
                to = urllib.parse.urljoin(address, answer.location).split("#")[0]
                if kind_of(to) != kind or (kind == "document" and document_id(to) != document_id(start)):
                    raise Stop(f"{address} sends us to {to}, which is not what was asked for")
                address = to
                continue
            if answer.status != 200:
                raise Stop(f"{address} answered HTTP {answer.status}")
            return address, answer.body
        raise Stop(f"{start} sends us on more than {MOST_REDIRECTS} times")


def document_id(address: str) -> str | None:
    found = _DOCUMENT.fullmatch(address)
    return found[1] if found else None


# --- the pages --------------------------------------------------------------------------------------------------------

_ITEM = re.compile(r'<li class="listItem".*?</li>', re.DOTALL)
_LINK = re.compile(r'<h2 class="title">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL)
_TOTAL = re.compile(r"av\s+(\d+)\s+treff")
_META = re.compile(r'<meta name="([^"]+)" content="([^"]*)"')
_FILE_LINK = re.compile(r'<a\b[^>]*\bhref="([^"]*/contentassets/[^"]+)"', re.IGNORECASE)
_NUMBER = re.compile(r"\b([A-Z]{1,3}-\d+/\d{2,4})\b")
META = {"DC.Title": "title", "DC.Creator": "ministry", "DC.Date": "date", "DC.Type.Status": "status"}


def _words(markup: str | None) -> str | None:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup or ""))).strip() or None


def listed(page: str) -> tuple[list[dict[str, Any]], int | None]:
    """The rows of one page of the list, and how many circulars the page says there are."""
    rows = []
    for item in _ITEM.findall(page):
        link = _LINK.search(item)
        address = urllib.parse.urljoin(BASE, html.unescape(link[1])).split("?")[0].split("#")[0] if link else ""
        if not link or (key := document_id(address)) is None:
            continue   # the caller holds the rows against the total the page states, so a row in another shape is seen
        fields = {name: _words(found[1]) if (found := re.search(rf'<span class="{name}">(.*?)</span>', item, re.DOTALL)) else None for name in ("date", "type", "department")}
        rows.append({"id": key, "url": address, "title": _words(link[2]), "date": fields["date"], "type": fields["type"], "ministry": fields["department"]})
    total = _TOTAL.search(page)
    return rows, int(total[1]) if total else None


def own_files(page: str) -> tuple[list[str], list[str]]:
    """The document's own files, and those it is not sure of.

    The site keeps the files of one document in one folder under /contentassets/. A page with several folders also cites others' files. Then the
    document's own are those of the folder with more than half of the files (H-3/26: four annexes, and two bills). When no folder has, nothing
    says which are which, so none is fetched. No more than ``MOST_FILES`` are. What is not fetched is listed for a person."""
    found = list(dict.fromkeys(urllib.parse.urljoin(BASE, html.unescape(href)).split("#")[0] for href in _FILE_LINK.findall(page)))
    known = [f for f in found if kind_of(f) == "file"]
    folder = {f: _FILE.fullmatch(f)[1].lower() for f in known}  # type: ignore[index]
    own = [f for f in known if 2 * sum(o == folder[f] for o in folder.values()) > len(known)]
    own = own[:MOST_FILES]
    return own, [f for f in found if f not in own]


def look_at(record: Mapping[str, Any], row: Mapping[str, Any], names_a_person: Callable[[str], bool], text: str) -> list[str]:
    """What a person must look at before the document is used for anything."""
    found = []
    if not record["title"] or not row["title"] or record["title"].casefold() != row["title"].casefold():
        found.append("the page's title is not the list's")
    if not record["number"]:
        found.append("no number was found in the title")
    if record["files_not_fetched"]:
        found.append("files were not fetched: another document's, or more than the reader takes")
    if names_a_person(text):
        found.append("the text may name a private person")
    return found


# --- a run ------------------------------------------------------------------------------------------------------------


def read_list(site: Site) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    total = None
    for number in range(1, MOST_LIST_PAGES + 1):
        found, stated = listed(site.get(LIST if number == 1 else f"{LIST}?page={number}")[1].decode("utf-8", "replace"))
        total = total if total is not None else stated
        new = [r for r in found if r["id"] not in rows]
        rows.update((r["id"], r) for r in new)
        if not new or (total is not None and len(rows) >= total):
            break
    if not rows or total is None or len(rows) != total:
        raise Stop(f"the list gave {len(rows)} circulars and says there are {total}")
    return list(rows.values())


def _write(path: Path, rows: list[Mapping[str, Any]]) -> None:
    part = path.with_suffix(".part")
    part.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), "utf-8")
    part.replace(path)


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line] if path.exists() else []


def run(out: Path, site: Site, today: str, names_a_person: Callable[[str], bool], most: int = 50, only: list[str] | None = None) -> dict[str, Any]:
    """The list, then the documents that are new or whose row in the list has changed, the newest first and at most ``most`` of them.

    ``out`` keeps what earlier runs read. A document is written once it is whole, so a run that is stopped loses nothing and the next goes on."""
    if most < 1:
        raise ValueError(f"at least one document is read in a run, got {most}")
    wanted = [checked_id(i) for i in only or []]
    rows = read_list(site)
    before = _read(out / "circulars_list.jsonl")
    if len(rows) < FEWEST_KEPT * len(before):
        raise Stop(f"the list has {len(rows)} circulars and had {len(before)}")
    out.mkdir(parents=True, exist_ok=True)
    _write(out / "circulars_list.jsonl", rows)
    done = {r["id"]: r for r in _read(out / "circulars.jsonl")}
    if missing := set(wanted) - {r["id"] for r in rows}:
        raise ValueError(f"not in the list: {', '.join(sorted(missing))}")
    due = [r for r in rows if (r["id"] in wanted if wanted else True) and (done.get(r["id"]) or {}).get("row") != r]
    read, stopped = [], None
    for row in due[:most]:
        try:
            address, body = site.get(row["url"])
            page = body.decode("utf-8", "replace")
            meta = {META[name]: html.unescape(value) or None for name, value in _META.findall(page) if name in META}
            if not meta.get("title") or not meta.get("date"):
                raise Stop(f"{address} has no title or no date where the reader looks for them, so its layout is not one it knows")
            files, unsure = own_files(page)
            fetched = [(f, site.get(f)[1]) for f in files]
        except Stop as error:
            stopped = str(error)
            break
        folder = out / "documents" / checked_id(row["id"])
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "page.html").write_bytes(body)
        kept = []
        for place, (file, content) in enumerate(fetched, start=1):
            name = f"{place}-{re.sub(r'[^A-Za-z0-9._-]', '_', urllib.parse.unquote(_FILE.fullmatch(file)[2]))[-80:]}"  # type: ignore[index]
            (folder / name).write_bytes(content)
            kept.append({"url": file, "file": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
        record = {"id": row["id"], "url": address, **{name: meta.get(name) for name in META.values()}, "row": row, "read_on": today, "page_sha256": hashlib.sha256(body).hexdigest(),
                  "files": kept, "files_not_fetched": unsure}
        number = _NUMBER.search(record["title"] or "")
        record["number"] = number[1] if number else None
        record["look_at"] = look_at(record, row, names_a_person, _words(re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.DOTALL | re.IGNORECASE)) or "")
        done[row["id"]] = record
        read.append(row["id"])
        _write(out / "circulars.jsonl", [done[k] for k in sorted(done)])
    return {"listed": len(rows), "read": len(read), "ids": read, "left_for_the_next_run": len(due) - len(read), "held_in_all": len(done), "no_longer_listed": sorted(set(done) - {r["id"] for r in rows}),
            "to_look_at": {i: done[i]["look_at"] for i in read if done[i]["look_at"]}, "requests": len(site.requested), "pause_seconds": site.pause, "stopped": stopped, "ok": stopped is None}
