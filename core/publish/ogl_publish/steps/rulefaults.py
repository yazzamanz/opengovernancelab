"""Possible faults in laws, regulations, circulars and other public sources, each with its proof and a proposed correction.

The input is the lines of kind ``rule_fault`` among the drafts (``core/publish/drafts/rule_faults.jsonl``): two language models read the
rules, one looking for faults and one going through every find without having made it. No lawyer has checked them. What a line must
have is in ``ogl_publish.rulefaults``.

For a finding in a law or a regulation the build looks the words up in the text it has, every time it runs. Words that are gone are
shown as a changed text and not as a fixed fault: only a line somebody has closed after reading the new text is called fixed. A
source the build does not read (a circular, a register) is shown with the day it was last read. Nothing is dropped in silence.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..rulefaults import BASES, KIND, NO_MINISTRY, STATES, TYPES, amendment, counts, order, place_key, shape_faults, stands_in, state_of
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of

MARKING = "rule faults: every row is unreviewed and says which models wrote and checked it, and when"

RULE_FAULT = Table(
    name=KIND, sources=(INPUT, "law_graph"),
    description="A possible fault in a law, a regulation, a circular or another public source, found by language models, with the words, what they do not fit with and a proposed correction. "
                "Not reviewed by a lawyer or by the body responsible.",
    key=("id",), indexes=(("document_id",), ("section_id",)),
    columns=(
        Column("id", nullable=False), Column("document_id", description="the law or regulation it stands in; empty for a source that is not in the law graph"),
        Column("section_id", description="the section, when the build has it"), Column("title", nullable=False, description="the document's short title, or its title"),
        Column("source_kind", nullable=False, description="law, forskrift or other"), Column("place", nullable=False), Column("url", nullable=False, description="where a reader opens the text"),
        Column("publisher", description="who publishes a source that is not in the law graph"),
        Column("responsible", "json", nullable=False, description="who can see to a correction: the ministries Lovdata names for the document, or the body behind another source"),
        Column("type", nullable=False, description=", ".join(TYPES)),
        Column("weight", "integer", nullable=False, description="1 can lead to a wrong answer or act, 2 sends the reader wrong or leaves a doubt, 3 tidying; a model's judgement and not a measured figure"),
        Column("basis", nullable=False, description="source_says (the publisher or the body itself says it), text_shows (seen by reading the two texts) or models_agree (a judgement two models share)"),
        Column("mentions_kommune", "boolean", nullable=False), Column("quote", nullable=False, description="the source's own words"),
        Column("wrong_nb", nullable=False, description="what is wrong, written by a model"), Column("why_nb", nullable=False, description="what it can lead to, written by a model"),
        Column("against", "json", nullable=False, description="what it does not fit with: title, place, quote, url, section_id, and stands (whether the words are still there)"),
        Column("against_note_nb", description="what else speaks for it, such as a footnote by Lovdata"),
        Column("fix", "json", description="from and to: the words to change; empty when somebody has to make a choice first"),
        Column("fix_nb", nullable=False, description="the proposed correction in words, written by a model"),
        Column("amendment_nb", description="the correction as one sentence to copy, put together by the build from fix"),
        Column("coming_nb", description="a change that is adopted and not yet in force"),
        Column("state", nullable=False, description="open (the words still stand), text_changed (they do not, and nobody has read the new text yet), fixed or not_a_fault"),
        Column("held_on", description="the day the source was last read: the day of Lovdata's pack, or the day somebody opened another source"),
        Column("closed", "json", description="how, on, now (the source's new words), source and why_nb, when somebody has read the source again and closed the finding"),
        Column("written_on", nullable=False), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("checked_by", "json", description="the model that went through the find, and its version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
TABLES = (RULE_FAULT,)


class _Text:
    """The words of the build's documents by place. A number can stand twice in a document, so a place gives every section that has it."""

    def __init__(self, build: Build, documents: set[str]) -> None:
        self.documents = {d["id"]: d for d in build.rows("document") if d["id"] in documents}
        self.sections: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self.outside: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for s in build.rows("section"):
            if s["document_id"] in self.documents:
                self.sections[s["document_id"], place_key(s["number"])].append(s)
        for t in build.rows("outside_text") if "outside_text" in build.tables else ():
            if t["document_id"] in self.documents:
                self.outside[t["document_id"]].append(t)

    def look_up(self, document_id: str, place: str | None, quote: str | None) -> tuple[dict[str, Any] | None, bool]:
        """The section or text a place names, and whether the words stand there. The one that has the words is chosen before one that has not."""
        if place is None or quote is None:
            return None, document_id in self.documents
        found = self.sections.get((document_id, place_key(place)), [])
        for s in found:
            if stands_in(quote, f"{s['title'] or ''}\n{s['text'] or ''}"):
                return s, True
        for t in self.outside.get(document_id, []):
            if stands_in(quote, t["text"]):
                return dict(t, id=None), True
        return (found[0] if found else None), False

    def name(self, document_id: str) -> str:
        document = self.documents.get(document_id)
        return (document["short_title"] or "").split(" – ")[0] or document["title"] if document else document_id.replace("law:", "lov ").replace("forskrift:", "forskrift ")

    def url(self, document_id: str, part: dict[str, Any] | None) -> str:
        kind, number = document_id.split(":", 1)
        document = self.documents.get(document_id) or {}
        return (part or {}).get("lovdata_url") or document.get("eli") or f"https://lovdata.no/{'lov' if kind == 'law' else 'forskrift'}/{number.removesuffix('-0')}"


def _row(line: Mapping[str, Any], texts: _Text) -> dict[str, Any]:
    where, document_id = line["where"], line["where"].get("document_id")
    if document_id:
        document = texts.documents.get(document_id)
        part, stands = texts.look_up(document_id, where["place"], line["quote"])
        own = {"section_id": (part or {}).get("id"), "title": texts.name(document_id), "source_kind": "law" if document_id.startswith("law:") else "forskrift", "url": texts.url(document_id, part),
               "publisher": None, "responsible": (document or {}).get("ministries") or [NO_MINISTRY], "held_on": (document or {}).get("in_force_as_of")}
        title = (document or {}).get("title")
    else:
        stands, title = None, None
        own = {"section_id": None, "title": where["title"], "source_kind": "other", "url": where["url"], "publisher": where["publisher"], "responsible": [where["responsible"]], "held_on": where["read_on"]}
    against = []
    for a in line["against"]:
        part, there = texts.look_up(a["document_id"], a["place"], a["quote"])
        against.append({"document_id": a["document_id"], "section_id": (part or {}).get("id"), "title": texts.name(a["document_id"]), "place": a["place"], "quote": a["quote"],
                        "url": texts.url(a["document_id"], part), "stands": there})
    same = ("id", "type", "weight", "basis", "mentions_kommune", "quote", "wrong_nb", "why_nb", "against_note_nb", "fix", "fix_nb", "coming_nb", "closed", "written_on", "generated_by", "checked_by", "review_status")
    return {**{k: line[k] for k in same}, "document_id": document_id, "place": where["place"], **own, "against": against, "amendment_nb": amendment(line, title), "state": state_of(line, stands)}


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = drafts_of(build, KIND)
    if not lines:
        return
    faults = [(line.get("id"), found) for line in lines if (found := shape_faults(line))]
    build.check_none("rule faults: every line has its words, its place, its proof and its marks, as the contract has them", faults)
    if faults:
        build.check_none(MARKING, [])
        return
    ids = counts(lines, "id")
    build.check_none("rule faults: no finding is there twice", [k for k, n in ids.items() if n > 1])
    texts = _Text(build, {i for line in lines for i in (line["where"].get("document_id"), *(a["document_id"] for a in line["against"])) if i})
    rows = sorted((_row(line, texts) for line in {line["id"]: line for line in lines}.values()), key=order)
    build.add(replace(RULE_FAULT, sources=sources_of(build, RULE_FAULT, KIND)), rows)
    # What was written is read again, apart from the code that let it in.
    build.check_none(MARKING, [r["id"] for r in rows if r["review_status"] != "unreviewed" or not r["generated_by"].get("model") or not r["generated_by"].get("version") or not r["written_on"]
                               or r["basis"] == "models_agree" and not (r["checked_by"] or {}).get("model")])
    build.check_none("rule faults: every finding says who can see to a correction and where its words stand", [r["id"] for r in rows if not r["responsible"] or not r["url"].startswith("https://")])
    build.check_none("rule faults: none is called fixed without the source's new words, and the day they were read", [r["id"] for r in rows if r["state"] == "fixed" and not (r["closed"] and r["closed"]["now"] and r["closed"]["on"])])
    build.check_none("rule faults: every row has a known state, type and basis", [r["id"] for r in rows if r["state"] not in STATES or r["type"] not in TYPES or r["basis"] not in BASES])
    build.notes[KIND] = {
        "findings": len(rows), "by_state": counts(rows, "state"), "by_type": counts(rows, "type"), "by_weight": {str(k): n for k, n in counts(rows, "weight").items()}, "by_basis": counts(rows, "basis"),
        "words_changed_and_not_read_again": [r["id"] for r in rows if r["state"] == "text_changed"],
        "counterpart_changed": [r["id"] for r in rows if any(not a["stands"] for a in r["against"])], "reviewed": 0}
