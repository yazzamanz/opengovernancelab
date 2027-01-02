"""The national checklists for building permits, with the place in the law each point names (issue #637).

Three things are kept apart, each in a table of its own:

- ``checklist_point`` is DiBK's: the point's words, theme, types of application, day and legal basis, word for word, from the
  copy that travels with the code (``ogl_ontology.checklists``). A slip in it is shown and never mended.
- ``checklist_reading`` is what a language model read each wording to name, looked up in this build. ``state`` says what was found.
- ``checklist_doubt`` is a language model's analysis: a point where the cited place seems to be about something else.

The readings and the doubts are lines of the drafts given with ``--model-drafts``, and nothing here calls a model. "In the build"
says that the place is there, not that it is the right basis. A doubt rests on a quote from the section: when the words are no
longer there, the law has changed since it was written, and the doubt is left out and counted.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ogl_ontology.checklists import DOUBT, READING, key, readings_by_key
from ogl_ontology.ids import resolve_legal_ref
from ogl_ontology.ids.citation import law_names, regulation_names

from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table
from .modeltext import drafts_of, sources_of
from .moreduties import _spaces

INPUT, DRAFTS = "building_checklists", "model_drafts"
SOURCE, ATTRIBUTION = "dibk", "Kilde: Direktoratet for byggkvalitet (DiBK)"
MARKING = "building checklists: every reading and every doubt is unreviewed and says which model wrote it and when"
STATES = ("in_build", "not_in_build", "no_text", "no_such_ledd", "local_plan", "outside")
VERDICTS = ("other_part", "other_place")
EMPTY_TEXT = re.compile(r"\(?\s*(?:ikke gitt|opphevet|oppheva)\b[^\n]{0,80}\)?\.?", re.IGNORECASE)  # what the source writes where a section has no rule

_MADE = (
    Column("written_on", nullable=False, description="the day the model wrote it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
    Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
)
POINT = Table(
    name="checklist_point", sources=(INPUT,),
    description="A point of the national checklists for building permits, in the publisher's own words.",
    key=("id",),
    columns=(
        Column("id", nullable=False, description="checklist_point:{owner}:{number}"),
        Column("owner", nullable=False, description="who owns the point, by the number the source gives: an organisation number or a kommune number"),
        Column("owner_name", nullable=False, description="DiBK, KOSTRA or a kommune"), Column("number", nullable=False, description="the point's own number, such as 1.12"),
        Column("name", nullable=False, description="the point's words"), Column("theme"),
        Column("categories", "json", nullable=False, description="the types of application the point is in, by DiBK's codes"),
        Column("updated", nullable=False, description="the day the publisher last updated the point"),
        Column("basis", "json", nullable=False, description="each legal basis as the publisher writes it: as_written, link, and the categories and the updated day of the point where it "
                                                             "stands, since a point can have a basis in one type of application and none in another"),
    ))
PLACE = Table(
    name=READING, sources=(DRAFTS, INPUT, "law_graph", "laws_pack"),
    description="A place one legal basis of a checklist point names, as a language model read the words, looked up in this build. Not reviewed by anyone.",
    key=("point_id", "basis", "place"), indexes=(("section_id", "point_id"),),
    columns=(
        Column("point_id", nullable=False), Column("basis", "integer", nullable=False, description="which basis of the point, counted from 1"),
        Column("place", "integer", nullable=False, description="which place of that basis, counted from 1"),
        Column("as_written", nullable=False), Column("document_id"), Column("section_number"), Column("chapter"), Column("ledd", "json", description="the ledd the words name"),
        Column("section_id", description="set when the document has exactly one section with the number"),
        Column("state", nullable=False, description="in_build; not_in_build (which does not say repealed); no_text (the section is there and has no words, or is repealed); no_such_ledd (the section has fewer ledd; "
                                                     "said only where the ledd are counted); local_plan (a kommune's own plan); outside (a guide or other words that name no place in the law)"),
        Column("changed_after", "json", description="the dates of the acts that Lovdata's note names as having changed the section, when they are after the point was updated. Null where no such note is read: "
                                                     "a regulation, or no section"),
        *_MADE,
    ))
DOUBTS = Table(
    name=DOUBT, sources=(DRAFTS, INPUT, "law_graph"),
    description="A checklist point where a language model finds that the cited place is about something else than the point asks, and another model, asked apart, found the same. Not reviewed by anyone.",
    key=("id",), indexes=(("point_id",),),
    columns=(
        Column("id", nullable=False), Column("point_id", nullable=False), Column("basis_as_written", nullable=False),
        Column("verdict", nullable=False, description="other_part (another part of the same section fits) or other_place (the section is about something else)"),
        Column("section_id", nullable=False, description="the cited section, where the quote stands"),
        Column("should_be", description="the place the model proposes; null when it found none"),
        Column("should_be_section_id", description="the section of that place, when the build has exactly one"),
        Column("why_nb", nullable=False, description="why, in one or two Norwegian sentences by the model"), Column("quote", nullable=False, description="the section's own words that show it"),
        Column("checked_by", "json", nullable=False, description="the other model that was asked, and found the same"), *_MADE,
    ))
TABLES = (POINT, PLACE, DOUBTS)


def holds(path: Path) -> bool:
    """Whether a file of drafts has readings of the checklists."""
    return any(json.loads(line).get("kind") == READING for line in Path(path).read_text("utf-8").splitlines() if f'"{READING}"' in line)


def read_on(path: str | Path) -> str:
    return json.loads(Path(path).read_text("utf-8"))["read"]


def point_id(owner: str, number: str) -> str:
    return f"checklist_point:{owner}:{number}"


def points_of(source: Mapping[str, Any]) -> list[dict[str, Any]]:
    """One row for each point. The source's file has a row for each set of legal bases; what differs between them stands on the basis."""
    rows: dict[str, dict[str, Any]] = {}
    for p in source["points"]:
        row = rows.setdefault(point_id(p["owner"], p["id"]), {
            "id": point_id(p["owner"], p["id"]), "owner": p["owner"], "owner_name": source["owners"][p["owner"]], "number": p["id"], "name": p["name"], "theme": p["theme"],
            "categories": [], "updated": "", "basis": []})
        row["categories"] = sorted({*row["categories"], *p["categories"]})
        row["updated"] = max(row["updated"], p["updated"])
        for b in p["basis"]:
            same = next((x for x in row["basis"] if key(x) == key(b)), None)
            if same is None:
                row["basis"].append({**b, "categories": sorted(p["categories"]), "updated": p["updated"]})
            else:
                same.update(categories=sorted({*same["categories"], *p["categories"]}), updated=max(same["updated"], p["updated"]))
    return list(rows.values())


def _number(value: Any) -> str:
    return "".join(str(value).split()).lower()


class Places:
    """The documents, chapters and sections of the build, for looking a named place up."""

    def __init__(self, build: Build, wanted: Iterable[str]) -> None:
        wanted = set(wanted)
        rows = list(build.rows("document"))
        self.documents = {d["id"] for d in rows} & wanted
        # A place written with a law's name is read against the build's own documents: the list in the repository is from one day (issue #1589).
        law, rule = ({d["id"].partition(":")[2].removesuffix("-0"): d for d in rows if d["id"].startswith(kind + ":")} for kind in ("law", "forskrift"))
        self.in_force = (dict.fromkeys(law), law_names(law), regulation_names({i: (d["title"], d["short_title"]) for i, d in rule.items()}))
        self.chapters = {(c["document_id"], _number(c["number"])) for c in build.rows("chapter") if c["document_id"] in wanted}
        self.sections: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
        self.by_id: dict[str, Mapping[str, Any]] = {}
        for s in build.rows("section"):
            if s["document_id"] in wanted:
                self.sections.setdefault((s["document_id"], _number(s["number"])), []).append(s)
                self.by_id[s["id"]] = s
        self.changes: dict[str, set[str]] = {}
        for c in build.rows("section_change"):
            if c["section_id"] in self.by_id and c["act_date"] and c["role"] != "commencement":
                self.changes.setdefault(c["section_id"], set()).add(c["act_date"])

    def find(self, cite: Mapping[str, Any]) -> tuple[str, Mapping[str, Any] | None]:
        """The state of a named place, and its section when the document has exactly one with the number."""
        if cite["what"] in ("local", "outside"):
            return {"local": "local_plan", "outside": "outside"}[cite["what"]], None
        if cite["document"] not in self.documents or "chapter" in cite and (cite["document"], _number(cite["chapter"])) not in self.chapters:
            return "not_in_build", None
        if "section" not in cite:
            return "in_build", None
        found = self.sections.get((cite["document"], _number(cite["section"])), [])
        if len(found) != 1:
            return ("in_build" if found else "not_in_build"), None
        section = found[0]
        if section["status"] == "repealed" or not (section["text"] or "").strip() or EMPTY_TEXT.fullmatch(section["text"].strip()):
            return "no_text", section
        if section["ledd"] and any(n > section["ledd"] for n in cite.get("ledd") or []):  # 0 says that the ledd are not counted
            return "no_such_ledd", section
        return "in_build", section

    def section_of(self, words: str | None) -> str | None:
        """The section a proposed place names, when the build has exactly one."""
        read = resolve_legal_ref(words, *self.in_force) if words else None
        if not read or len(read["sections"]) != 1:
            return None
        found = self.sections.get((read["law_graph_id"], _number(read["sections"][0])), [])
        return found[0]["id"] if len(found) == 1 else None


def run(build: Build, options: Mapping[str, Any]) -> None:
    readings, doubts = drafts_of(build, READING), drafts_of(build, DOUBT)
    if not readings:
        return
    source = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    points = points_of(source)
    unmarked = [d.get("id") for d in readings + doubts if marking_faults(d)] + [
        d.get("id") for d in doubts if not all(isinstance((d.get("checked_by") or {}).get(k), str) and d["checked_by"][k].strip() for k in ("model", "version"))]
    build.check_none(MARKING, unmarked)
    build.check_none("building checklists: no draft is there twice", [k for k, n in Counter(d.get("id") for d in readings + doubts).items() if n > 1])
    by_key = readings_by_key({"readings": readings})
    build.check_none("building checklists: every wording of a legal basis has a reading", sorted({b["as_written"] for p in points for b in p["basis"] if key(b) not in by_key}))
    used = {key(b) for p in points for b in p["basis"]}
    build.check_none("building checklists: every reading belongs to a point", sorted({r["as_written"] for r in readings if not all((r["as_written"], link) in used for link in r["links"])}))

    places = Places(build, {c["document"] for r in readings for c in r["cites"] if "document" in c})
    rows, cited = [], {}
    for p in points:
        for n, b in enumerate(p["basis"], start=1):
            reading = by_key.get(key(b))
            for m, cite in enumerate(reading["cites"] if reading else [], start=1):
                state, section = places.find(cite)
                if section is not None:
                    cited.setdefault((p["id"], b["as_written"]), []).append(section)
                noted = section is not None and section["document_id"].startswith("law:")
                rows.append({
                    "point_id": p["id"], "basis": n, "place": m, "as_written": b["as_written"], "document_id": cite.get("document"), "section_number": cite.get("section"), "chapter": cite.get("chapter"),
                    "ledd": cite.get("ledd"), "section_id": section["id"] if section else None, "state": state,
                    "changed_after": sorted(d for d in places.changes.get(section["id"], ()) if d > b["updated"]) if noted else None,
                    "written_on": reading["written_on"], "generated_by": reading["generated_by"], "review_status": reading["review_status"]})

    known = {p["id"]: {b["as_written"] for b in p["basis"]} for p in points}
    shown, lost = [], []
    for d in doubts:
        where = next((s for s in cited.get((point_id(d["owner"], d["point"]), d["basis_as_written"]), []) if d["quote"] and _spaces(d["quote"]) in _spaces(s["text"] or "")), None)
        if where is None:
            lost.append(d["id"])
            continue
        shown.append({"id": d["id"], "point_id": point_id(d["owner"], d["point"]), "section_id": where["id"], "should_be_section_id": places.section_of(d["should_be"]),
                      **{k: d[k] for k in ("basis_as_written", "verdict", "should_be", "why_nb", "quote", "checked_by", "written_on", "generated_by", "review_status")}})
    build.check_none("building checklists: every doubt is about a legal basis its point has", [d["id"] for d in doubts if d["basis_as_written"] not in known.get(point_id(d["owner"], d["point"]), ())])
    build.check_none("building checklists: every doubt says which of the two it is, and why", [d["id"] for d in doubts if d["verdict"] not in VERDICTS or not d["why_nb"].strip()])

    build.add(POINT, points)
    build.add(replace(PLACE, sources=sources_of(build, PLACE, READING)), rows)
    build.add(replace(DOUBTS, sources=sources_of(build, DOUBTS, DOUBT) if doubts else DOUBTS.sources), shown)
    build.notes[INPUT] = {
        "read": source["read"], "read_from": source["address"], "about": source["about"], "files": {k: v["sha256"] for k, v in source["files"].items()},
        "points": len(points), "points_by_owner": dict(Counter(p["owner_name"] for p in points)), "points_with_a_basis": sum(bool(p["basis"]) for p in points),
        "points_with_a_section": len({r["point_id"] for r in rows if r["section_id"]}), "places": len(rows), "places_by_state": dict(sorted(Counter(r["state"] for r in rows).items())),
        "sections": len({r["section_id"] for r in rows if r["section_id"]}), "doubts": len(doubts), "doubts_shown": len(shown), "doubts_left_out_quote_not_in_the_section": sorted(lost), "reviewed": 0,
        "what_is_not_here": "the publisher's guidance texts, outcomes and rules; whether a place is the right basis; a letter, a number or a sentence under a ledd",
    }
