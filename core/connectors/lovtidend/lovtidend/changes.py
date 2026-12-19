"""Which parts of which laws an act changes, from the markings Lovdata puts in the act itself.

From 2022 on, and for most acts from 2024 on, Lovdata marks each change in an amending act with an attribute
that names what is changed:

    <article class="change" data-change-part="lov/1997-02-28-19/§22-9"> … </article>

The four attributes are ``data-change-part``, ``data-add-new-part``, ``data-move-part`` and
``data-repeal-part``. One attribute can hold several paths separated by spaces. A move is written
``from;;to``. Lovdata does not document the format, so the reader knows only the shapes below and reads
nothing else: a path of another shape is listed in the manifest with the file and the value, and gives no record.

    lov/1997-02-28-19                          the whole law
    lov/1997-02-28-19/§22-9                    a section (also §23a, §4A-5)
    lov/1997-02-28-19/kap5A   …/KAPITTEL_5-1   a chapter, written two ways
    lov/1997-02-28-19/del2                     a part
    …/§22-9/ledd/2/setning/1                   steps inside a section: ledd, setning, nummer, bokstav, avsnitt
    …/overskrift                               a heading

An act without markings has not thereby changed nothing. Before 2022 no act has them.
"""

from __future__ import annotations

import hashlib
import re
import tarfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

ATTRIBUTES = {"change": "change", "add-new": "add", "move": "move", "repeal": "repeal"}
_ATTRIBUTE_RE = re.compile(r'data-(change|add-new|move|repeal)-part="([^"]*)"')
_DOCUMENT_RE = re.compile(r"^(?P<kind>lov|forskrift)/(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<number>\d+))?(?P<rest>(?:/.*)?)$")
_UNIT_RES = (("section", re.compile(r"^§(?P<value>\d+[A-Za-z]?(?:-\d+[A-Za-z]?)*)$")),
             ("chapter", re.compile(r"^kap(?P<value>[0-9IVXLivxl]+[A-Za-z]?)$")),
             ("chapter", re.compile(r"^KAPITTEL_(?P<value>\d+(?:-\d+)*)$")),
             ("part", re.compile(r"^del(?P<value>\d+)$")))
_STEPS = {"ledd": re.compile(r"^\d+$"), "setning": re.compile(r"^\d+$"), "nummer": re.compile(r"^\d+$"),
          "bokstav": re.compile(r"^[a-zæøå]$"), "avsnitt": re.compile(r"^(?:\d+|[IVX]+)$")}
_CHANGED_RE = re.compile(r'<dd class="changesToDocuments"[^>]*>(.*?)</dd>', re.DOTALL)
_LISTED_RE = re.compile(r"(?<![\w/])(lov|forskrift)/(\d{4}-\d{2}-\d{2})(?:-(\d+))?(?!\d)")


def document_id(kind: str, date: str, number: str | None) -> str:
    if kind == "lov":
        return f"law:{date}-{int(number) if number else 0}"
    return f"forskrift:{date}-{number}" if number else f"forskrift:{date}"


def read_path(text: str) -> dict[str, Any] | None:
    """One path read into its document, unit and steps, or None when it is not of a known shape."""
    found = _DOCUMENT_RE.match(text)
    if not found:
        return None
    tokens = [t for t in found["rest"].split("/")[1:]] if found["rest"] else []
    if "" in tokens:
        return None
    unit_kind = unit = None
    heading = False
    steps: list[dict[str, str]] = []
    position = 0
    if tokens and tokens[0] not in _STEPS and tokens[0] != "overskrift":
        for kind, pattern in _UNIT_RES:
            matched = pattern.match(tokens[0])
            if matched:
                unit_kind, unit = kind, matched["value"]
                break
        else:
            return None
        position = 1
    while position < len(tokens):
        token = tokens[position]
        if token == "overskrift" and position == len(tokens) - 1:
            heading = True
            position += 1
        elif token in _STEPS and position + 1 < len(tokens) and _STEPS[token].match(tokens[position + 1]):
            steps.append({"kind": token, "value": tokens[position + 1]})
            position += 2
        else:
            return None
    return {"path": text, "document": document_id(found["kind"], found["date"], found["number"]),
            "unit_kind": unit_kind, "unit": unit, "steps": steps, "heading": heading}


def read_attribute(kind: str, value: str) -> tuple[list[dict[str, Any]], list[str]]:
    """The changes one attribute names, and the items in it that could not be read."""
    changes, not_read = [], []
    for item in value.split():
        ends = item.split(";;")
        if kind == "move":
            parsed = [read_path(end) for end in ends]
            if len(ends) != 2 or None in parsed:
                not_read.append(item)
                continue
            changes.append({"change": "move", **parsed[0], "moved_to": parsed[1]})
        else:
            parsed_one = read_path(item) if len(ends) == 1 else None
            if parsed_one is None:
                not_read.append(item)
                continue
            changes.append({"change": ATTRIBUTES[kind], **parsed_one, "moved_to": None})
    if not value.split():
        not_read.append(value)
    return changes, not_read


def change_id(act: str, change: str, path: str, moved_to: str | None, occurrence: int) -> str:
    digest = hashlib.sha256(f"{act}\n{change}\n{path}\n{moved_to or ''}\n{occurrence}".encode()).hexdigest()
    return f"law_change:{digest[:20]}"


def acts_in(pack: Path) -> Iterator[tuple[str, str]]:
    with tarfile.open(pack) as archive:
        for member in archive:
            if member.isfile() and member.name.rsplit("/", 1)[-1].startswith("nl-") and member.name.endswith(".xml"):
                yield member.name, archive.extractfile(member).read().decode("utf-8", "replace")


def read_act(act: str, name: str, markup: str, provenance: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The change records of one act, and what the act's file held."""
    listed_block = _CHANGED_RE.search(markup[:60000])
    listed = {document_id(kind, date, number) for kind, date, number in _LISTED_RE.findall(listed_block.group(1))} if listed_block else set()
    records, not_read, spaced = [], [], []
    seen: dict[tuple[str, str, str | None], int] = {}
    attributes = items = 0
    for kind, value in _ATTRIBUTE_RE.findall(markup):
        attributes += 1
        items += len(value.split())
        if value != value.strip():
            spaced.append(value)
        changes, unread = read_attribute(kind, value)
        not_read += [{"file": name, "attribute": f"data-{kind}-part", "value": text} for text in unread]
        for change in changes:
            key = (change["change"], change["path"], (change["moved_to"] or {}).get("path"))
            seen[key] = seen.get(key, 0) + 1
            records.append({
                "type": "law_change", "id": change_id(act, *key, seen[key]), "act": act, **change,
                "attribute": f"data-{kind}-part", "document_in_the_acts_list": change["document"] in listed,
                "provenance": provenance,
            })
    return records, {"attributes": attributes, "items": items, "not_read": not_read, "listed_documents": len(listed),
                     "values_with_surrounding_space": spaced}
