"""The text of every law and regulation, the forms as they are drawn, and the demos: the files the page fetches when a window is opened.

``read_documents`` goes through ``data/doc/`` once and gathers what other steps need from it, so that the 6,000 files are read one time.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from ..address import SITE
from ..people import without_people
from .common import Files, Source, key, tail
from .supervisors import supervisors_in

TEXT_FILES = 60
FORMS_IN_A_FILE = 18
FIELD_KINDS = ("heading", "text", "notice", "short", "long", "date", "time", "address", "file", "person", "organisation", "map", "other", "one", "many", "list", "group", "repeated")
WORD = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*")
PORTAL = f"{SITE}/"


class Documents:
    """What ``data/doc/`` says, by the page's own key for a document (``l1997-06-13-55``)."""

    def __init__(self) -> None:
        self.texts: dict[str, dict[str, Any]] = {}
        self.words: dict[str, int] = {}
        self.notes: dict[str, int] = {}
        self.short: dict[str, str] = {}
        self.ministries: dict[str, list[str]] = {}
        self.supervisors: dict[str, list[list[Any]]] = {}


def _coming(source: Source) -> dict[str, list[list[Any]]]:
    words, out = source.read("coming_words.json"), defaultdict(list)
    for row in source.read("coming_changes.json")["rows"]:
        for part in row["parts"]:
            out[key(row["document_id"])].append([row["date"], part["change"], part["part"], part["note"], [[w["says"], w["words"]] for w in words.get(part["id"], [])],
                                                 row["act_id"] and row["act_id"].replace(":", "/"), row["act_title"]])
    return out


def _acts(content: dict[str, Any], place: dict[str, int]) -> tuple[list[list[Any]], dict[str, Any]]:
    """The acts that changed the document, newest first, with the sections each changed; and what is known of where each came from."""
    acts: dict[str, list[Any]] = {}
    for section_id, change in content["section_changes"].items():
        for row in change["rows"]:
            if row["act_href"] and row["role"] != "commencement":
                act = acts.setdefault(row["act_href"], [row["act_date"], row["act_href"], row["act_short_title"] or row["act_title"], []])
                if section_id in place and place[section_id] not in act[3]:
                    act[3].append(place[section_id])
    for row in content["last_change"]:
        act = acts.setdefault(row["act_href"], [row["act_href"].split("/")[1][:10], row["act_href"], None, []])
        if len(act) == 4:
            act.append(row["in_force"])
    origins = {}
    for act_id, origin in content["origins"].items():
        href = act_id.replace(":", "/")
        origins[href] = [origin["title"], [[n["part"], n["text"]] for n in origin["named"]], origin["law_decision_url"], origin["proposed_by"], origin["handling"]]
        if href in acts and not acts[href][2]:
            acts[href][2] = origin["title"]
    return sorted(acts.values(), key=lambda act: act[0] or "", reverse=True), origins


def _text(source: Source, name: str, content: dict[str, Any], coming: dict[str, list[list[Any]]]) -> dict[str, Any]:
    document = content["document"]
    chapter_place = {chapter[0]: i for i, chapter in enumerate(content["chapters"])}
    chapters = [[None if str(chapter[2]).startswith("kapittel") else chapter[2], chapter[3]] for chapter in content["chapters"]]
    place, sections = {}, []
    for section in content["sections"]:
        place[section["id"]] = len(sections)
        title = section["title"]
        if title and re.fullmatch(r"§ ?" + re.escape(str(section["number"])), title):
            title = None
        notes = (content["section_changes"].get(section["id"]) or {}).get("notes") or []
        sections.append([section["number"], title, section["text"], tail(section["id"]), chapter_place.get(section["chapter_id"]), 0 if section["status"] == "in_force" else 1, notes, section["pictures"] or 0])
    acts, origins = _acts(content, place)
    prepared: dict[str, list[list[Any]]] = {}
    if "preparatory_works" in (content["legal_sources"] or []):
        for act in source.read(f"legal_sources/{name}.json")["preparatory_works"]["acts"]:
            prepared.setdefault(act["act_id"].replace(":", "/"), []).append([act["recommendation"], act["url"]])
    referring: dict[str, tuple[str, set[int]]] = {}
    for row in content["referred_by"]:
        if row[1] != document["id"] and ":" in row[1]:
            sections_named = referring.setdefault(row[1], (row[0], set()))[1]
            if len(row) > 4 and row[4] in place:
                sections_named.add(place[row[4]])
    return {"t": document["title"], "n": document["short_title"], "d": document["dokid"], "f": document["date_in_force_raw"], "st": document["in_force_state"],
            "rp": document["will_be_repealed_by"], "m": document["ministries"], "c": chapters, "s": sections, "h": acts, "o": origins, "p": prepared,
            "k": sorted(coming.get(key(document["id"]), []), key=lambda row: row[0] or "9"), "r": [[key(i), title, sorted(named)] for i, (title, named) in referring.items()]}


def read_documents(source: Source) -> Documents:
    coming, out = _coming(source), Documents()
    for name, content in source.each("doc"):
        document = content["document"]
        k = key(document["id"])
        text = out.texts[k] = _text(source, name, content, coming)
        outside = source.read(f"outside_text/{name}.json") if source.has(f"outside_text/{name}.json") else None
        out.words[k] = sum(len(WORD.findall(f"{s[1] or ''} {s[2] or ''}")) for s in text["s"]) + _words_outside(outside)
        if noted := _notes(source, name, content):
            out.notes[k] = noted
        out.short[k] = (document["short_title"] or document["title"]).split(" – ")[0]
        out.ministries[k] = document["ministries"]
        if named := supervisors_in(content["sections"]):
            out.supervisors[k] = named
    return out


def _notes(source: Source, name: str, content: dict[str, Any]) -> int:
    """About how many characters the authorities have written about the sections, and the requirements AI found in circulars, as the page writes
    them out for a reader's own AI (``nedlasting.js``). Each has its heading, its date and its address as well, and that is what is added."""
    rows = [row for rows in (content.get("section_comments") or {}).values() for row in rows]
    n = sum(len(row["comment"] or row["quote"] or "") + 330 for row in rows)
    if "circular_requirements" in (content["legal_sources"] or []):
        found = source.read(f"legal_sources/{name}.json")["circular_requirements"]["sections"]
        n += sum(sum(len(row[part] or "") for part in ("quote", "asks", "difference", "law_quote")) + 390 for rows in found.values() for row in rows)
    return n


def _words_outside(content: dict[str, Any] | None) -> int:
    """The words in the texts that stand outside the sections (tables, annexes). A text that is held back is not in the file, and so not counted."""
    return sum(len(WORD.findall(text or "")) for text in content["texts"].values()) if content else 0


def write_texts(files: Files, documents: Documents) -> dict[str, int]:
    """The laws in files of about the same size. Returns which file each is in."""
    sized = sorted(((len(json.dumps(text, ensure_ascii=False).encode("utf-8")), k) for k, text in documents.texts.items()), key=lambda row: (-row[0], row[1]))
    size, held = [0] * TEXT_FILES, [{} for _ in range(TEXT_FILES)]
    for length, k in sized:
        least = size.index(min(size))
        size[least] += length
        held[least][k] = documents.texts[k]
    for i, texts in enumerate(held):
        files.write(f"t-{i}.json", texts)
    return {k: i for i, texts in enumerate(held) for k in texts}


def _field(field: dict[str, Any]) -> list[Any]:
    """Only these parts of a field are copied; a part of the source that is not named here goes no further. The words are held to the same rule for names as the previews (issue #1160)."""
    return [FIELD_KINDS.index(field["kind"]), without_people(field.get("label")), without_people(field.get("help")), (1 if field.get("required") else 0) + (2 if field.get("sometimes") else 0),
            [without_people(option) for option in field["options"]] if field.get("options") is not None else None, [_field(inner) for inner in field["fields"]] if field.get("fields") else None]


def write_form_pictures(files: Files, source: Source) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """The forms whose owner has published the definition. Returns them, and the place in the list of the one that belongs to a form or a service."""
    drawn, of = [], {}
    for _, content in source.each("form_preview"):
        drawn.append({"t": without_people(content["title"]), "u": content["web_address"], "j": content["definition_address"], "on": content["retrieved_at"][:10], "n": content["field_count"],
                      "p": [[without_people(page["title"]), 1 if page.get("sometimes") else 0, [_field(f) for f in page["fields"]]] for page in content["pages"]]})
        for owner in content["forms"] + content["services"]:
            of.setdefault(owner, len(drawn) - 1)
    for i in range(0, len(drawn), FORMS_IN_A_FILE):
        files.write(f"skj-{i // FORMS_IN_A_FILE}.json", drawn[i:i + FORMS_IN_A_FILE])
    return drawn, of


def write_demos(files: Files, site: Path, prototypes: list[dict[str, Any]]) -> None:
    """Each demo as one page with its scripts inside, since the page shows it in a frame."""
    for name in sorted({p["path"].split("/")[1] for p in prototypes}):
        folder = site / "demo" / name
        page = (folder / "index.html").read_text("utf-8")
        page = re.sub(r'<script src="([^"/]+)"></script>', lambda m: "<script>" + (folder / m[1]).read_text("utf-8").replace("</script", "<\\/script") + "</script>", page)
        page = page.replace('href="tests.json"', f'href="{PORTAL}demo/{name}/tests.json" target="_blank"').replace('href="../../', f'target="_blank" href="{PORTAL}')
        files.write(f"demo-{name}.json", {"h": page})
