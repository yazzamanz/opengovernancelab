"""What a section said before it changed, kept from one build to the next on the site itself (issue #466, part 1).

Lovdata's open packs hold the law as it stands, so what a change replaced is gone the next night. The site that is live
still has it: ``data/doc/<document>.json`` holds every section's text. Before a new build takes its place, the documents
that differ are read from there, and the wording that is about to go is carried over into the new folder. The live site is
the store: there is no key, no other service and nothing in the repository.

**What is published**, all of it law text the site has published before:

- ``data/section_history.json``: everything kept, in one file, and a checksum of each document. The next build reads this one.
- ``data/section_versions.json``: which sections changed, day by day, newest first. No text.
- ``data/section_versions/<document>.json``: the earlier wordings of the sections of one document.

**It begins the first night this runs** and does not reach back. ``since`` is that day.

**The days are those of Lovdata's packs in which our copy changed.** They are not the day a change took effect or was
passed; the section's own note says that.

**History is never lost in silence.** The live ``data/build.json`` says whether the site has a history, and the checksum of
its file. When it has one and the file cannot be read, is not that very file (an old copy from a cache, or a deploy half
way), or a document that differs cannot be read, ``Unreadable`` is raised and the build stops.

**A change in our own reader is not a change in the law.** A document whose file in Lovdata's pack is the same, byte for
byte, has not changed, whatever we now make of it. When the file and the reader both changed the same night, the two
cannot be told apart, and the wording is kept with ``our_reader_changed: true``.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import tarfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .modeltext import closed_up

FORMAT = 1
FLAG = "has_section_history"  # in data/build.json
CHECKSUM = "section_history_sha256"  # there too: of the very file FILE is in that build
FILE = "data/section_history.json"
PACK_OF = {"law": "laws", "forskrift": "regulations"}
AT_ONCE = 6
WAITS = (2, 5, 15)  # seconds before each new try
Fetch = Callable[[str], bytes]


class Unreadable(RuntimeError):
    """The live site's own files cannot be read, so what it has kept cannot be carried over."""


class NotThere(Exception):
    """The live site answered that it has no such file."""


def fetcher(address: str, waits: Iterable[float] = WAITS, opener: Callable[..., Any] = urllib.request.urlopen) -> Fetch:
    """Reads one file of the live site, and tries again when the network or the host fails."""
    pauses = tuple(waits)

    def fetch(relative: str) -> bytes:
        for pause in (*pauses, None):
            try:
                request = urllib.request.Request(f"{address.rstrip('/')}/{relative}", headers={"User-Agent": "opengovernancelab-build", "Cache-Control": "no-cache"})
                with opener(request, timeout=60) as answer:
                    data = answer.read()
                if relative.endswith(".json"):
                    json.loads(data)  # a page that says "try again later" with 200 is a failure too
                return data
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    raise NotThere(relative) from None
                why = f"HTTP {error.code}"
            except ValueError:
                why = "what came is not JSON"
            except (OSError, EOFError) as error:  # a timeout, a reset, a name that is not found
                why = str(error) or type(error).__name__
            except Exception as error:  # http.client's own faults, such as an answer cut short
                why = type(error).__name__
            if pause is None:
                raise Unreadable(f"{relative} could not be read from the live site after {len(pauses) + 1} tries: {why}")
            time.sleep(pause)
        raise AssertionError("not reached")

    return fetch


# --- what tonight's build holds ------------------------------------------------------------------------------------------

def _said(text: str | None) -> str:
    """The words. Spaces, line breaks and a space before a mark do not count: our own reader put one there until issue #1530."""
    return closed_up(text)


def _checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:20]


def text_checksum(sections: Iterable[Mapping[str, Any]]) -> str:
    """Of the sections' ids, titles and words, in whatever order they come. Spaces, line breaks and a space before a mark do not count."""
    return _checksum("\n".join(sorted(f"{s['id']}\t{_said(s['title'])}\t{_said(s['text'])}" for s in sections)).encode("utf-8"))


def pack_checksums(packs: Iterable[Path]) -> dict[str, str]:
    """The checksum of each document's file in Lovdata's packs, by its name there."""
    found: dict[str, str] = {}
    for pack in packs:
        with tarfile.open(pack) as archive:
            for member in archive:
                if member.isfile():
                    found[member.name] = _checksum(archive.extractfile(member).read())  # type: ignore[union-attr]
    return found


def reader_checksum(root: Path) -> str:
    """Of the source that makes a section's text out of a file in the pack. ``root`` is the repository."""
    digest = hashlib.sha256()
    parts = [*sorted((root / "core/agents/law_graph_agent/law_graph_agent").glob("*.py")), root / "core/agents/law_graph_agent/benchmarks/build_corpus_graph.py",
             Path(__file__).parent / "steps" / "lawgraph.py"]
    for path in parts:
        digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()[:20]


def _of_document(db: sqlite3.Connection, document: str) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute('SELECT id, title, text FROM "section" WHERE document_id = ? ORDER BY ordinal', (document,))]


# --- one night to the next --------------------------------------------------------------------------------------------------

def _read(fetch: Fetch, relative: str) -> Any:
    try:
        return json.loads(fetch(relative))
    except NotThere:
        raise Unreadable(f"{relative} is not on the live site, and it should be") from None
    except ValueError:
        raise Unreadable(f"{relative} on the live site is not JSON") from None


def live_history(fetch: Fetch, new_site: bool = False) -> tuple[dict[str, Any] | None, str]:
    """The history the live site has kept and the id of its build. None only when the live build itself says it has none, or
    when the caller says that the site is new and the site answers that there is no build."""
    if new_site:
        # The switch is for an address with nothing at all. One wrong 404 for a site that is there does not make it new.
        there = []
        for relative in ("data/build.json", "index.html"):
            try:
                there.append(fetch(relative))
            except NotThere:
                continue
        if not there:
            return None, ""
    about = _read(fetch, "data/build.json")
    build = (about.get("build") or {}).get("id") if isinstance(about, dict) else None
    if not build:
        raise Unreadable("data/build.json on the live site is not a build")
    if about.get(FLAG) is not True:
        return None, build
    try:
        data = fetch(FILE)
    except NotThere:
        raise Unreadable(f"{FILE} is not on the live site, and its data/build.json says that it is") from None
    if hashlib.sha256(data).hexdigest() != about.get(CHECKSUM):
        raise Unreadable(f"{FILE} on the live site is not the one its data/build.json names: an old copy, or a deploy half way")
    history = json.loads(data)
    whole = isinstance(history, dict) and history.get("format") == FORMAT and all(isinstance(history.get(k), t) for k, t in
                                                                                  (("since", str), ("reader", str), ("documents", dict), ("days", list), ("versions", dict)))
    if not whole:
        raise Unreadable(f"{FILE} on the live site is not a history this code can read")
    return history, build


def advance(db: sqlite3.Connection, raw: Mapping[str, str], reader: str, fetch: Fetch | None, new_site: bool = False) -> tuple[dict[str, Any], bool]:
    """Tonight's history: the live site's, and the wordings tonight's build is about to replace; and whether it begins tonight.

    ``raw`` is ``pack_checksums`` and ``fetch`` reads the live site; None when there is no live site to read.
    """
    documents = {r["id"]: r for r in map(dict, db.execute('SELECT id, kind, source_path, in_force_as_of FROM "document"'))}
    missing = sorted(k for k, d in documents.items() if d["source_path"] not in raw or not d["in_force_as_of"])
    if missing:
        raise ValueError(f"{len(missing)} document(s) have no file in the packs or no day, first: {missing[:3]}")
    now = {k: [raw[d["source_path"]], text_checksum(_of_document(db, k)), d["in_force_as_of"]] for k, d in sorted(documents.items())}
    before, live = live_history(fetch, new_site) if fetch else (None, "")
    newest = max(d["in_force_as_of"] for d in documents.values())
    if before is None:
        return {"format": FORMAT, "since": newest, "reader": reader, "documents": now, "days": [], "versions": {}}, True

    was: dict[str, list[str]] = before["documents"]
    # The same file in the pack, or the same words: nothing changed. Only what differs in both is read from the live site.
    differs = sorted(k for k in now.keys() & was.keys() if now[k][0] != was[k][0] and now[k][1] != was[k][1])

    def old_sections(document: str) -> dict[str, dict[str, Any]]:
        relative = f"data/doc/{document.replace(':', '-')}.json"
        page = _read(fetch, relative)  # type: ignore[arg-type]
        if page.get("build") != live:
            raise Unreadable(f"{relative} on the live site is of another build than its data/build.json")
        return {s["id"]: s for s in page["sections"]}

    with ThreadPoolExecutor(AT_ONCE) as pool:
        old = dict(zip(differs, pool.map(old_sections, differs), strict=True))

    versions = {d: {s: list(rows) for s, rows in of.items()} for d, of in before["versions"].items()}
    tonight: dict[str, dict[str, Any]] = {}

    def on(day: str) -> dict[str, Any]:
        return tonight.setdefault(day, {"day": day, "changed": {}, "new": {}, "gone": {}, "new_documents": [], "gone_documents": []})

    other_reader = reader != before["reader"]
    for document in differs:
        day, last_seen = now[document][2], was[document][2]
        new = {s["id"]: s for s in _of_document(db, document)}
        for key, section in old[document].items():
            stands = new.get(key)
            if stands and (_said(stands["title"]), _said(stands["text"])) == (_said(section["title"]), _said(section["text"])):
                continue
            kept = versions.setdefault(document, {}).setdefault(key, [])
            kept.insert(0, {"title": section["title"], "text": section["text"], "seen_first": _first_seen(before, document, key, kept), "seen_last": last_seen,
                            "seen_replaced_on": day, "section_gone": stands is None, "our_reader_changed": other_reader})
            on(day)["changed" if stands else "gone"].setdefault(document, []).append(key)
        if added := [k for k in new if k not in old[document]]:
            on(day)["new"][document] = added
    for document in sorted(now.keys() - was.keys()):
        on(now[document][2])["new_documents"].append(document)
    for document in sorted(was.keys() - now.keys()):
        on(newest)["gone_documents"].append(document)
    return {"format": FORMAT, "since": before["since"], "reader": reader, "documents": now, "days": _with(before["days"], tonight.values()), "versions": versions}, False


def _first_seen(before: Mapping[str, Any], document: str, section: str, kept: list[Mapping[str, Any]]) -> str:
    """The first day our copy had the wording that now goes: when it replaced another, when it came, or the day the keeping began."""
    came = [d["day"] for d in before["days"] if section in d["new"].get(document, ()) or document in d["new_documents"]]
    return max([before["since"], *came, *(v["seen_replaced_on"] for v in kept[:1])])


def _with(days: Iterable[Mapping[str, Any]], more: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Both lists as one, newest day first. A second build on packs of one day adds to that day."""
    out: dict[str, dict[str, Any]] = {}
    for entry in (*days, *more):
        day = out.setdefault(entry["day"], {"day": entry["day"], "changed": {}, "new": {}, "gone": {}, "new_documents": [], "gone_documents": []})
        for what in ("changed", "new", "gone"):
            for document, sections in entry[what].items():
                day[what][document] = list(dict.fromkeys([*day[what].get(document, ()), *sections]))
        for what in ("new_documents", "gone_documents"):
            day[what] = list(dict.fromkeys([*day[what], *entry[what]]))
    return [out[d] for d in sorted(out, reverse=True)]


def files(history: Mapping[str, Any]) -> dict[str, Any]:
    """The files of the exported folder, by name."""
    return {
        FILE: history,
        "data/section_versions.json": {"since": history["since"], "days": history["days"]},
        **{f"data/section_versions/{document.replace(':', '-')}.json": {"document_id": document, "since": history["since"], "sections": sections}
           for document, sections in sorted(history["versions"].items())},
    }


def summary(history: Mapping[str, Any], began: bool) -> str:
    """One line for the build's log."""
    kept = sum(len(rows) for of in history["versions"].values() for rows in of.values())
    if began:
        return f"[history] no earlier history on the live site: it begins empty, with the law of {history['since']}"
    return f"[history] {kept} earlier wordings kept in {len(history['versions'])} documents since {history['since']}"
