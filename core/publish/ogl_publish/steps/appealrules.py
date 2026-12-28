"""Where to complain about a decision on each service: who decides, the time limit and where to send it (issue #571).

The input is the lines of kind ``appeal_rule`` among the drafts (``core/publish/drafts/appeal_rules.jsonl``), one for each law or
regulation a service rests on. A language model read what the act says about complaints and wrote each answer in plain words, with the
act's own words it rests on. Two lines have the general rule in forvaltningsloven, one for kommuner and one for the state.

**The step puts the lines on the services.** A service gets the rules of every act its sections stand in. A rule can be for some sections of
the act only, or for a named service; a rule for no section in particular is for the sections no other rule of the act took. When a service gets
two rules of one act with different answers, each must say which decisions it is for (``about_nb``), or the build stops: a reader cannot choose between two blocks with the same heading (issue #1086).

**Three things an answer can be:**

- ``own``: the act says it itself. The words are looked up in this build, and the answer is not shown when they are gone;
- ``general``: the model found no rule of its own in the act, so the general rule in forvaltningsloven is given, and the page says that it is that;
- ``unread``: nobody can say. The act has not been read, its words have changed, it has a section on complaints the model has not read, or no
  section is known for the service. The general rule is then **not** put in its place as if it held.

**Not every complaint is about an individual decision.** Admission to barnehage, some health services and complaints about an election follow rules of their own,
and forvaltningsloven § 27 on what the letter must say does not hold for them. Such a rule has ``instead``: what holds there, in the act's own words. Where § 27 does hold, but only for some of the decisions, the rule has ``also`` beside it.

**A public body's own page** may stand beside the act where the act names a body that has handed the task on and no act in the packs says so. The page
is named with its address and the day it was read. It never stands alone, and its words are not looked up again by the build.

**Outdated law.** A section that is not in force is not used, and neither are words that cite a provision this build has found to be gone
(``outdated_reference``).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from ogl_ontology.services import basis_document

from ..build import Build
from ..modeltext import Sources, is_day, marking_faults
from ..rulefaults import plain, stands_in
from ..tables import Column, Table
from .euacts import _members
from .modeltext import INPUT as DRAFTS, MARKS_HELD_BY, drafts_of, sources_of
from .stateservices import LEVEL as STATE

KIND, TABLE_NAME = "appeal_rule", "service_type_appeal"
KOMMUNE, LEVELS = "kommune", ("kommune", STATE)
NOTES = ("instead", "also")   # what stands beside the three answers: in place of the words on an individual decision and its letter, or with them
PARTS = ("body", "deadline", "send_to")
OWN, GENERAL, UNREAD = "own", "general", "unread"
REASONS = ("not_read", "words_changed", "section_not_read", "outdated_reference", "no_section")
FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "document", "general", "read_sections", "rules"}
RULE_FIELDS = {"levels", "sections", "services", "adds", "about_nb", "written_on", "no_appeal", *NOTES, *PARTS}   # written_on: the day of a rule written later than its line
SOURCE_FIELDS = {"publisher", "title", "url", "last_changed", "read_on"}
GENERAL_LAW = "LOV-1967-02-10"
FEW_GONE = 5
_COMPLAINT = re.compile("klag", re.IGNORECASE)
_DOCUMENT = re.compile(r"(?:LOV|FOR)-\d{4}-\d{2}-\d{2}(?:-\d+)?")

SERVICE_TYPE_APPEAL = Table(
    name=TABLE_NAME, sources=(DRAFTS, "law_graph"),
    description="Where to complain about a decision on a service, the time limit and who decides, as a language model read it in the acts the service rests on. Not reviewed by anyone.",
    key=("service_type_id", "ordinal"),
    columns=(
        Column("service_type_id", nullable=False), Column("ordinal", "integer", nullable=False),
        Column("document_ids", "json", nullable=False, description="the acts the rule is for; empty when no section is known for the service"),
        Column("about", description="which decisions the rule is for, in the model's words; empty when it is for all under the acts"),
        Column("no_appeal", "json", description="set when the act gives no right to complain, with the parts of an answer; the three below are then empty"),
        Column("instead", "json", description="set when the words that hold for an individual decision under forvaltningsloven, and for its letter (§ 27), do not hold here: what holds instead, with the parts of an answer"),
        Column("also", "json", description="set when the act says more on when those words hold, or on what one is told: they stand, with this beside them, with the parts of an answer"),
        *(Column(part, "json", description=f"{what}: state ({OWN}, {GENERAL} or {UNREAD}), text (the model's plain words; null when unread), reason (for unread: {', '.join(REASONS)}) and "
                                           "passages (document_id, section_id and quote, the act's own words; or source, a public body's page, and quote)")
          for part, what in zip(PARTS, ("who decides the complaint", "the time limit", "where to send it"), strict=True)),
        Column("generated_by", "json", nullable=False, description="the model that read the acts: model and version"), Column("written_on", nullable=False, description="the day it did (YYYY-MM-DD)"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
TABLES = (SERVICE_TYPE_APPEAL,)


def _passage_holds(p: Mapping[str, Any]) -> bool:
    if set(p) == {"source", "quote"}:   # a public body's own page, for what no act in the packs says
        return set(p["source"]) == SOURCE_FIELDS and all(p["source"].values()) and p["source"]["url"].startswith("https://") and bool(p["quote"].strip())
    return set(p) == {"document", "section", "quote"} and bool(_DOCUMENT.fullmatch(p["document"]) and p["quote"].strip())


def _answer_faults(answer: Any) -> bool:
    return not (isinstance(answer, Mapping) and set(answer) == {"answer_nb", "passages"} and answer["answer_nb"].strip().endswith(".") and answer["passages"]
                and all(map(_passage_holds, answer["passages"])) and any("document" in p for p in answer["passages"]))


def line_faults(lines: Iterable[Mapping[str, Any]]) -> list[tuple[str, str]]:
    """What is wrong with the lines, each with its id."""
    faults, seen = [], Counter()
    for x in lines:
        name = str(x.get("id"))
        if marking_faults(x) or set(x) != FIELDS or not _DOCUMENT.fullmatch(str(x["document"])):
            faults.append((name, "the line is not made or marked as it must be"))
            continue
        seen[(x["document"], x["general"])] += 1
        if not x["rules"] or any(not set(r) <= RULE_FIELDS or not r.get("levels") or not set(r["levels"]) <= set(LEVELS) for r in x["rules"]):
            faults.append((name, "a rule has a field that is not known, or does not say whether it is for the kommuner or the state"))
        elif any("written_on" in r and not is_day(r["written_on"]) for r in x["rules"]):
            faults.append((name, "a rule has a day that is not a day"))
        elif any(_answer_faults(r[k]) for r in x["rules"] for k in (*PARTS, "no_appeal", *NOTES) if k in r):
            faults.append((name, "an answer has no sentence, or not the words it rests on"))
        elif any("no_appeal" in r and any(k in r for k in PARTS) for r in x["rules"]):
            faults.append((name, "a rule says both that one cannot complain and how to do it"))
        elif x["general"] is not None and (x["general"] not in LEVELS or x["document"] != GENERAL_LAW or len(x["rules"]) != 1 or not all(k in x["rules"][0] for k in PARTS)):
            faults.append((name, "the general rule must be one rule in forvaltningsloven with all three answers"))
    faults += [(str(key), "there are two lines for it") for key, n in seen.items() if n > 1]
    return faults + [(level, "the general rule is not there") for level in LEVELS if seen and not seen[(GENERAL_LAW, level)]]


def _number(text: str) -> str:
    return re.sub(r"\s", "", text).lower()


def _covers(pattern: str, number: str) -> bool:
    """``5-*`` is every section of chapter 5 of an act that numbers its sections by chapter."""
    return _number(number).startswith(_number(pattern[:-1])) if pattern.endswith("*") else _number(pattern) == _number(number)


def rules_for(line: Mapping[str, Any], level: str, service: str, numbers: Iterable[str]) -> list[Mapping[str, Any]]:
    """The rules of one act for a service that rests on the sections ``numbers`` of it. A rule with ``adds`` stands beside the one for the rest."""
    here = [r for r in line["rules"] if level in r["levels"]]
    named = [r for r in here if service in r.get("services", ())]
    if named:
        return named
    left, found = set(numbers), []
    for r in here:
        if r.get("sections") and "services" not in r and (hit := {n for n in numbers if any(_covers(p, n) for p in r["sections"])}):
            found.append(r)
            left -= set() if r.get("adds") else hit
    rest = [r for r in here if not r.get("sections") and "services" not in r]
    return [r for r in here if r in found or (left and r in rest)]


class _Law:
    """The acts of this build, and whether they still say what the model read."""

    def __init__(self, build: Build, lines: Iterable[Mapping[str, Any]]) -> None:
        self.at = Sources.of(build.rows("document"), build.rows("section"))
        gone = build.rows("outdated_reference") if "outdated_reference" in build.tables else []
        self.gone: dict[str, list[str]] = {}
        for r in gone:
            if not r["set_aside"]:
                self.gone.setdefault(r["section_id"], []).append(r["citation"])
        self.complaints: dict[str, set[str]] = {}
        for s in build.rows("section"):
            if _COMPLAINT.search((s["title"] or "") + " " + (s["text"] or "")):
                self.complaints.setdefault(s["document_id"], set()).add(_number(s["number"]))
        self.whole = self._without_sections(build, {basis_document(p["document"] + " § 1")[0] for x in lines for r in x["rules"] for k in (*PARTS, "no_appeal", *NOTES) if k in r for p in r[k]["passages"] if "document" in p and p["section"] is None})
        self.failed: set[tuple[str, str | None]] = set()

    def _without_sections(self, build: Build, wanted: set[str]) -> dict[str, str]:
        """The text of the acts that have no section, such as a short decision to delegate: the law graph has only their title, so it is read from the pack."""
        paths = {self.at.documents[d]["source_path"]: d for d in wanted if d in self.at.documents}
        found: dict[str, str] = {}
        for name in ("laws_pack", "regulations_pack"):
            if len(found) < len(paths):
                for path, text in _members(Path(build.input(name).path)):
                    if path in paths:
                        body = BeautifulSoup(text, "lxml").find("main")
                        found[paths[path]] = body.get_text(" ") if body else ""
        return found

    def passage(self, p: Mapping[str, Any]) -> tuple[dict[str, Any], str | None]:
        """The words with the ids of where they stand, and the reason they cannot be used, or None."""
        if "source" in p:   # its words are not in the packs: the page is named, with the day it was read
            return {"document_id": None, "section_id": None, "quote": p["quote"], "source": p["source"]}, None
        document, _ = basis_document(p["document"] + " § 1")
        known = self.at.documents.get(document)
        in_force = known is not None and known["in_force_state"] != "not_in_force"
        if p["section"] is None:
            ok = in_force and stands_in(p["quote"], self.whole.get(document))
            return {"document_id": document if known else None, "section_id": None, "quote": p["quote"]}, None if ok else self._fail(p)
        keys = self.at.at(document, p["section"])
        says = lambda s: s["status"] == "in_force" and any(stands_in(p["quote"], words) for words in (s["text"], s["title"]))  # noqa: E731
        found = next((k for k in keys if in_force and says(self.at.sections[k])), None)
        place = {"document_id": document if known else None, "section_id": found or next(iter(keys), None), "quote": p["quote"]}
        if found is None:
            return place, self._fail(p)
        return place, "outdated_reference" if any(plain(c) and plain(c) in plain(p["quote"]) for c in self.gone.get(found, ())) else None

    def _fail(self, p: Mapping[str, Any]) -> str:
        self.failed.add((p["document"], p["section"]))
        return "words_changed"

    def answer(self, said: Mapping[str, Any], state: str = OWN) -> dict[str, Any]:
        places, reasons = zip(*map(self.passage, said["passages"]), strict=True)
        reason = next((r for r in reasons if r), None)
        if reason:   # the words are not shown: they are not the act's any more
            return unread(reason, [{**p, "quote": None} for p in places if p["document_id"]])
        return {"state": state, "text": said["answer_nb"], "reason": None, "passages": list(places)}

    def new_sections(self, document: str, line: Mapping[str, Any]) -> list[dict[str, Any]]:
        """The sections of the act that speak of complaints and that the model has not read: the act may have a rule of its own now."""
        new = self.complaints.get(document, set()) - {_number(n) for n in line["read_sections"]}
        return [{"document_id": document, "section_id": k, "quote": None} for k in self.at.order.get(document, ()) if _number(self.at.sections[k]["number"]) in new]


def unread(reason: str, passages: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"state": UNREAD, "text": None, "reason": reason, "passages": passages or []}


def _merged(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rules that say the same in the same words stand once, with the acts and the words of all of them."""
    kept: dict[Any, dict[str, Any]] = {}
    for r in rows:
        said = lambda a: a and (a["state"], a["text"], a["reason"], a["reason"] and tuple(p["section_id"] for p in a["passages"]))  # noqa: E731
        key = (r["about"], *(said(r[k]) for k in (*PARTS, "no_appeal", *NOTES)))
        if key not in kept:
            kept[key] = r
            continue
        first = kept[key]
        first["document_ids"] += [d for d in r["document_ids"] if d not in first["document_ids"]]
        for k in (*PARTS, "no_appeal", *NOTES):
            if r[k]:
                first[k] = {**first[k], "passages": first[k]["passages"] + [p for p in r[k]["passages"] if p not in first[k]["passages"]]}
    return list(kept.values())


def not_told_apart(rows: Iterable[Mapping[str, Any]]) -> list[tuple[str, str, str]]:
    """The service, the act and ``about`` where two rules of a service are for the same act and nothing says which decisions each is for."""
    seen = Counter((r["service_type_id"], d, r["about"] or "") for r in rows for d in r["document_ids"])
    return sorted(key for key, n in seen.items() if n > 1)


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = drafts_of(build, KIND)
    if not lines or "service_type" not in build.tables:
        return
    faults = line_faults(lines)
    build.check_none("appeal rules: every line is marked, stands once, and has the words each answer rests on", faults)
    if faults:   # the build stops
        return
    law = _Law(build, lines)
    general = {x["general"]: {k: law.answer(x["rules"][0][k], GENERAL) for k in PARTS} for x in lines if x["general"]}
    by_document = {basis_document(x["document"] + " § 1")[0]: x for x in lines if not x["general"]}
    marks = {k: next(x for x in lines if x["general"])[k] for k in ("generated_by", "written_on", "review_status")}
    bases: dict[str, dict[str, list[str]]] = {}
    for b in build.rows("service_type_basis"):
        if b["in_build"]:
            bases.setdefault(b["service_type_id"], {}).setdefault(b["document_id"], []).append(law.at.sections[b["section_id"]]["number"])
    rows, counted = [], Counter()
    for t in build.rows("service_type"):
        level, found = STATE if t["level"] == STATE else KOMMUNE, []
        nothing = lambda reason, documents: {"document_ids": documents, "about": None, "no_appeal": None, **dict.fromkeys(NOTES), **{k: unread(reason) for k in PARTS}, **marks}  # noqa: E731
        for document, numbers in bases.get(t["id"], {}).items():
            line = by_document.get(document)
            rules = rules_for(line, level, t["id"], numbers) if line else []
            if not rules:
                found.append(nothing("not_read", [document]))
            new = law.new_sections(document, line) if rules else []
            for r in rules:
                written_on = r.get("written_on", line["written_on"])
                rest = {k: unread("section_not_read", new) for k in PARTS} if new else general[level]
                no = law.answer(r["no_appeal"]) if "no_appeal" in r else None
                if no and no["state"] == UNREAD:   # what took the right to complain away is gone: nobody can say what holds
                    no, r = None, {"about_nb": r.get("about_nb"), **{k: r["no_appeal"] for k in PARTS}}
                found.append({"document_ids": [document], "about": r.get("about_nb"), "no_appeal": no, **{k: law.answer(r[k]) if k in r else None for k in NOTES}, **{k: None if no else law.answer(r[k]) if k in r else rest[k] for k in PARTS},
                              **{k: line[k] for k in marks}, "written_on": written_on})
        merged = _merged(found or [nothing("no_section", [])])
        rows += [{"service_type_id": t["id"], "ordinal": n, **r} for n, r in enumerate(merged, start=1)]
        states = {a["state"] for r in merged for a in (*(r[k] for k in PARTS), r["no_appeal"]) if a}
        counted[(level, "unread" if states == {UNREAD} else "partly" if UNREAD in states else "read")] += 1
        counted[(level, "own")] += OWN in states
    build.add(replace(SERVICE_TYPE_APPEAL, sources=sources_of(build, SERVICE_TYPE_APPEAL, KIND)), rows)
    build.check_none("appeal rules: two rules of one act for a service each say which decisions they are for", not_told_apart(rows))
    build.check_none(MARKS_HELD_BY[TABLE_NAME], [r["service_type_id"] for r in rows if r["review_status"] != "unreviewed" or not r["written_on"] or not all(r["generated_by"].get(k) for k in ("model", "version"))])
    # An act that is changed takes its words away. Many gone at once is not changed acts but a file read wrongly.
    build.check("appeal rules: the words the answers rest on stand in this build's law", len(law.failed) <= max(FEW_GONE, len(lines) // 5), f"{len(law.failed)} places are not there: {sorted(map(str, law.failed))[:5]}")
    build.notes["appeal_rules"] = {
        "acts_read": len(by_document), "words_gone": sorted(f"{d} {s or ''}".strip() for d, s in law.failed),
        **{level: {k: counted[(level, k)] for k in ("read", "partly", "unread", "own")} for level in LEVELS}, "reviewed": 0}
