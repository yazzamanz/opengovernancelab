"""A case in Lovlab: one goal, the sections that decide it today, and a proposal (the owner, 27 December 2026: "Oppdatering og utvikling av lovverk som forenkler installasjon av slike boenheter").

A case is an AI model's work, as lines in the files given with ``--model-drafts``: one of kind ``lab_case`` with the summary, what has to be decided, what is
weighed and the ways to go, and one of kind ``lab_case_section`` for each section it rests on, with what the section protects and, for a few, new words. Nobody has
reviewed them. Every claim names sections of the case or published sources, which stand in ``core/publish/sources/lab_case_sources.json`` with their own words.

The build looks the words of each section up. A section that is no longer in force, or has other words, is left out and noted, and so is a claim with nothing left to rest on.
When a section with new words is left out, the whole case is, since the proposal no longer fits the law. A number in the text must stand in what the text rests on.
**What the check cannot see**: whether the words mean what the model took them to mean, and whether a source still says what it said on the day it was read.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import OPEN_DOCUMENTS, SHORT_QUOTES, Build
from ..modeltext import REVIEW_STATUS, day_nb, marking_faults
from ..tables import Column, Table
from .modeltext import EDITED_ON, INPUT, drafts_of, sources_of
from .moreduties import _spaces

KIND, SECTION_KIND = "lab_case", "lab_case_section"
SOURCES = "lab_case_sources"
FILE = Path(__file__).resolve().parents[2] / "sources" / "lab_case_sources.json"
SOURCE = "short quotes from published reports, each with its address"
ATTRIBUTION = "Hvert sitat står med utgiver, tittel og lenke."
MARKING = "lab cases: every text names the model that made it, is unreviewed and says so"
GROUPS, ROLES, WAYS_IN = ("house", "plot", "life"), ("change", "opens", "keep"), ("ledd", "line")
_MARKS = {"id", "kind", "written_on", "generated_by", "review_status"}
CLAIMS = ("summary", "notice")                                                # lists of claims
NAMED = {"decisions": ("who", "what"), "ways": ("title", "what", "pro", "con"), "path": ("when", "what")}   # lists of rows with a claim in "what"
FIELDS = _MARKS | {"case", "title", "question", "weighing", "weighing_rule", "missing", *CLAIMS, *NAMED}
SECTION_FIELDS = _MARKS | {"case", "group", "role", "section_id", "quote", "protects", "effect", "change", "pro", "con"}
WEIGHED = {"title", "floor", "compare", "sections", "sources"}
SOURCE_FIELDS = {"id", "publisher", "title", "language", "url", "read_on", "until", "words", "reuse_basis"}
# Offentleglova covers what Norwegian public bodies have published themselves. Every other publisher, a consultant for a public body too, is quoted on the right to quote.
NORWEGIAN_PUBLIC_BODIES = {"Direktoratet for byggkvalitet", "Arbeidsgruppen for plan og byggesak, mai 2025"}
_NAMED_SECTION = re.compile(r"§§?\s*[\d-]+[a-z]?")
_NUMBER = re.compile(r"\d+(?:,\d+)?")

_MARK_COLUMNS = (
    Column("written_on", nullable=False, description="the day the model wrote it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
    Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    EDITED_ON,
    Column("mark", nullable=False, description="the words that stand beside it wherever it is shown: AI wrote it, model, date, not validated"),
)
_CLAIM = "a claim is text, sections and sources: what it rests on"
CASE = Table(
    name=KIND, sources=(INPUT, SOURCES, "law_graph"),
    description="A case in Lovlab: one goal and what an AI model proposes to change in the rules to reach it. Unreviewed.",
    key=("case",),
    columns=(
        Column("id", nullable=False), Column("case", nullable=False, description="its name in the address, #lab/sak/<case>"), Column("title", nullable=False), Column("question", nullable=False),
        Column("summary", "json", nullable=False, description=_CLAIM), Column("decisions", "json", nullable=False, description="who decides, and what: a claim"),
        Column("notice", "json", nullable=False, description="what no single source shows: claims"),
        Column("weighing", "json", nullable=False, description="what is weighed: the floor that is never traded away, and what is compared above it"), Column("weighing_rule", nullable=False),
        Column("ways", "json", nullable=False, description="the ways to go, each with for and against; none is ranked"), Column("path", "json", nullable=False, description="when, and what: a claim"),
        Column("missing", "json", nullable=False, description="what the case leaves out"), Column("quoted", "json", nullable=False, description="the published sources it names, each with its own words"),
        *_MARK_COLUMNS,
    ))
SECTION = Table(
    name=SECTION_KIND, sources=(INPUT, "law_graph"),
    description="A section that decides a case in Lovlab today: what it protects, what it means for the case, and for a few new words. An AI model's reading, unreviewed.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("case", nullable=False), Column("ordinal", "integer", nullable=False),
        Column("group", nullable=False, description="house (decided once), plot (decided every time) or life (after people have moved in, and who gets a home)"),
        Column("role", nullable=False, description="change (new words are proposed), opens (allows it today) or keep (can stand)"),
        Column("section_id", nullable=False), Column("document_id", nullable=False), Column("quote", nullable=False, description="the section's own words, as they stand in this build"),
        Column("protects", nullable=False), Column("effect", nullable=False, description="what it means for the case"),
        Column("change", "json", description="as: a new ledd last in the section, or a new line; after: the line it stands under; words: the new words"),
        Column("pro"), Column("con"), *_MARK_COLUMNS,
    ))
TABLES = (CASE, SECTION)


def mark(line: Mapping[str, Any]) -> str:
    edited = f", endret av KI {day_nb(line['edited_on'])}" if line.get("edited_on") else ""
    return f"Skrevet av KI ({line['generated_by']['model']} {line['generated_by']['version']}, {day_nb(line['written_on'])}){edited}. Ikke validert."


def claims_of(case: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
    """Every statement in a case that must rest on something."""
    for name in CLAIMS:
        yield from case[name]
    for name in NAMED:
        yield from (row["what"] for row in case[name])


def _filled(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _change_fault(change: Any) -> bool:
    return not isinstance(change, dict) or set(change) != {"as", "after", "words"} or change["as"] not in WAYS_IN or not _filled(change["words"]) or _filled(change["after"]) != (change["as"] == "line")


def section_made_wrong(line: Mapping[str, Any]) -> list[str]:
    faults = marking_faults(line)
    if set(line) - {"edited_on"} != SECTION_FIELDS:
        return [*faults, "fields"]
    changes = line["role"] == "change"
    return faults + [name for name, wrong in (("group", line["group"] not in GROUPS), ("role", line["role"] not in ROLES), *((k, not _filled(line[k])) for k in ("quote", "protects", "effect")),
                                              ("change", _change_fault(line["change"]) if changes else line["change"] is not None), ("for and against", _filled(line["pro"]) != changes or _filled(line["con"]) != changes)) if wrong]


def made_wrong(line: Mapping[str, Any], sections: set[str], sources: set[str]) -> list[str]:
    """What is wrong with how a case is marked and made. One such case stops the build."""
    faults = marking_faults(line)
    if set(line) - {"edited_on"} != FIELDS:
        return [*faults, "fields"]
    if any(not isinstance(row, dict) or set(row) != set(keys) or not all(_filled(row[k]) for k in keys if k != "what") for name, keys in NAMED.items() for row in line[name]):
        return [*faults, "rows"]
    if any(set(w) != WEIGHED or not all(_filled(w[k]) for k in ("title", "floor", "compare")) for w in line["weighing"]):
        return [*faults, "weighing"]
    claims = list(claims_of(line))
    if any(not isinstance(c, dict) or set(c) != {"text", "sections", "sources"} or not _filled(c["text"]) for c in claims):
        return [*faults, "claims"]
    grounds = [*claims, *line["weighing"]]
    return faults + [name for name, wrong in (("a claim rests on nothing", any(not c["sections"] and not c["sources"] for c in grounds)), ("unknown section", any(set(c["sections"]) - sections for c in grounds)),
                                              ("unknown source", any(set(c["sources"]) - sources for c in grounds)), ("one way only", len(line["ways"]) < 2), ("empty", not all(line[k] for k in (*CLAIMS, *NAMED, "weighing", "missing")) or not _filled(line["weighing_rule"]))) if wrong]


def numbers_without_ground(text: str, grounds: str) -> list[str]:
    """Numbers in a text that do not stand in what it rests on. The number of a section is no figure."""
    return [n for n in _NUMBER.findall(_NAMED_SECTION.sub("", text)) if n not in _NUMBER.findall(grounds)]


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines, ties = drafts_of(build, KIND), drafts_of(build, SECTION_KIND)
    if not lines and not ties:
        return
    published = {s["id"]: s for s in json.loads(Path(build.input(SOURCES).path).read_text("utf-8"))["sources"]}
    build.check_none("lab cases: a published source has its own words, an address and the day it was read", [s["id"] for s in published.values() if set(s) != SOURCE_FIELDS or not all(_filled(s[k]) for k in ("publisher", "title", "language", "read_on", "words")) or not str(s["url"]).startswith("https://")])
    build.check_none("lab cases: every quote has the ground its publisher gives", [s["id"] for s in published.values() if s.get("reuse_basis") != (OPEN_DOCUMENTS if s["publisher"] in NORWEGIAN_PUBLIC_BODIES else SHORT_QUOTES)])
    of_case = {line.get("case"): {t.get("section_id") for t in ties if t.get("case") == line.get("case")} for line in lines}
    wrong = [(t.get("id"), faults) for t in ties if (faults := section_made_wrong(t))] + [(line.get("id"), faults) for line in lines if (faults := made_wrong(line, of_case[line.get("case")], set(published)))]
    build.check_none("lab cases: every line is marked and made as it must be", wrong)
    build.check_none("lab cases: nothing is there twice, and every section belongs to a case", [i for i, n in Counter([x.get("id") for x in (*lines, *ties)] + [(t.get("case"), t.get("section_id")) for t in ties]).items() if n > 1] + [t.get("id") for t in ties if t.get("case") not in of_case])
    if wrong:
        return
    sections = {s["id"]: s for s in build.rows("section") if s["status"] == "in_force"}
    rows, left_out = [], []
    for i, tie in enumerate(ties):
        section = sections.get(tie["section_id"])
        words = [tie["quote"], *([tie["change"]["after"]] if tie["change"] and tie["change"]["after"] else [])]
        if section is None or any(_spaces(w) not in _spaces(section["text"] or "") for w in words):
            left_out.append({"id": tie["id"], "reason": "section_not_in_force" if section is None else "words_not_there"})
        else:
            rows.append({k: v for k, v in tie.items() if k != "kind"} | {"ordinal": i, "document_id": section["document_id"], "mark": mark(tie)})
    gone, broken = {x["id"] for x in left_out}, set()
    for tie in ties:
        if tie["id"] in gone and tie["role"] == "change":
            broken.add(tie["case"])
    here = {(r["case"], r["section_id"]) for r in rows}
    cases, loose = [], []
    for line in lines:
        if line["case"] in broken:
            left_out.append({"id": line["id"], "reason": "a_section_it_changes_is_left_out"})
            continue
        rest = lambda c, case=line["case"]: {**c, "sections": [s for s in c["sections"] if (case, s) in here]}
        stands = lambda c: bool(c["sections"] or c["sources"])
        kept = {**line, **{name: [c for c in map(rest, line[name]) if stands(c)] for name in (*CLAIMS, "weighing")}, **{name: [r for r in ({**row, "what": rest(row["what"])} for row in line[name]) if stands(r["what"])] for name in NAMED}}
        used = {s for c in (*claims_of(kept), *kept["weighing"]) for s in c["sources"]}
        loose += [(line["id"], n, c["text"]) for c in claims_of(kept) for n in numbers_without_ground(c["text"], " ".join([sections[s]["text"] or "" for s in c["sections"]] + [published[s]["words"] for s in c["sources"]]))]
        cases.append({k: v for k, v in kept.items() if k != "kind"} | {"quoted": [s for s in published.values() if s["id"] in used], "mark": mark(line)})
    rows = [r for r in rows if r["case"] not in broken]
    loose += [(r["id"], n, r[k]) for r in rows for k in ("protects", "effect", "pro", "con") if r[k] for n in numbers_without_ground(r[k], sections[r["section_id"]]["text"] or "")]
    build.check_none("lab cases: a number in the text stands in what the text rests on", loose)
    build.add(replace(CASE, sources=tuple(dict.fromkeys((*sources_of(build, CASE, KIND), SOURCES)))), cases)
    build.add(replace(SECTION, sources=sources_of(build, SECTION, SECTION_KIND)), rows)
    build.check_none(MARKING, [r["id"] for r in (*cases, *rows) if not (r["review_status"] == REVIEW_STATUS and r["mark"] == mark(r))])   # what was written is read again
    build.notes["lab_cases"] = {"cases": len(cases), "sections": len(rows), "left_out": left_out, "reviewed": 0}
