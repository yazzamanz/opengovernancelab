"""What a language model wrote about the coming changes, let in only when it rests on the change as this build has it (issue #568).

The input is the build's files of drafts (``--model-drafts``): the lines of the kinds ``change_brief`` and ``change_pattern``.

A **brief** is about one act's changes in one law or regulation from one day (``document_id``, ``act_id``, ``date``; the last two may be null):
what changes, what a kommune should find out and, for some, a choice with at least two ways to go, each with what speaks for and
against it. A **pattern** is something seen across at least two briefs.

A draft is left out whole, and the build's notes say why, when

- the change is not in the build: the day has come, or Lovdata's note is another;
- the change's words are not those the model read. ``rests_on`` is a checksum over the notes, the new words and the sections' text. The notes give
  the checksum of today. It is changed only by someone who has read the text again;
- the text has a number that stands neither in those words nor in the names of the law and the act. A sum of money belongs in the act's
  own words, which stand beside the text;
- a pattern has fewer than two of its briefs left.

That is no fault in the build. A draft that is not marked as rule 4 in AGENTS.md asks stops it. The gate does not see whether a sentence
follows from the act, or whether a way to go is wise.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from ..build import Build
from ..modeltext import REVIEW_STATUS, mark, marking_faults
from ..tables import Column, Table
from .comingchanges import COMING_CHANGE
from .modeltext import INPUT, drafts_of

BRIEF, PATTERN = "change_brief", "change_pattern"
MARKING = "change texts: every row carries generated_by, review_status unreviewed and the AI mark"
LONGEST = {"title": 90, "what": 700, "clarify": 220, "question": 160, "way": 160, "for": 260, "against": 260}

CHANGE_TEXT = Table(
    name="change_text", sources=(INPUT, *COMING_CHANGE.sources),
    description="What a coming change means for a kommune, written by a language model from the change's own words. Not reviewed by anyone.",
    key=("id",), indexes=(("document_id",),),
    columns=(
        Column("id", nullable=False), Column("kind", nullable=False, description=f"{BRIEF} (one change) or {PATTERN} (seen across several)"),
        Column("document_id", description="the law or regulation that changes; null on a pattern"), Column("act_id", description="as coming_change.act_id"), Column("date", description="as coming_change.date"),
        Column("title", nullable=False), Column("what", nullable=False, description="what changes, or for a pattern what the model sees"),
        Column("clarify", "json", nullable=False, description="what a kommune should find out, one sentence each"),
        Column("choice", "json", description="question, and ways: at least two, each with way, for and against. Null when the model has none to set out"),
        Column("rests_on", "json", nullable=False, description="the ids of the coming changes a brief rests on, or of the briefs a pattern rests on"),
        Column("written_on", nullable=False, description="the day the model wrote the text (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="the words that stand beside the text wherever it is shown: AI wrote it, model, date, not validated"),
    ))
TABLES = (CHANGE_TEXT,)

Group = tuple[str, str | None, str | None]


def group_of(row: Mapping[str, Any]) -> Group:
    return row["document_id"], row.get("act_id"), row.get("date")


def basis_of(rows: Iterable[Mapping[str, Any]], section_text: Mapping[str, str], document_text: Mapping[str, str]) -> str:
    """The words a brief about these rows rests on. A row from a document's header has no words of its own, so it rests on the whole document."""
    pieces = []
    for r in sorted(rows, key=lambda r: r["id"]):
        pieces.append([r["part"], r["change"], r["timing"], r["note"], r["wording"], section_text.get(r["section_id"] or "", ""), document_text.get(r["document_id"], "") if r["stands_under"] == "header" else ""])
    return json.dumps(pieces, ensure_ascii=False)


def checksum(basis: str) -> str:
    return hashlib.sha256(basis.encode()).hexdigest()[:16]


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def _words(draft: Mapping[str, Any]) -> list[tuple[str, Any]]:
    choice = draft.get("choice") or {}
    return [("title", draft.get("title")), ("what", draft.get("what")), *(("clarify", c) for c in draft.get("clarify") or ()),
            *([("question", choice.get("question"))] if choice else []), *((k, w.get(k)) for w in choice.get("ways") or () for k in ("way", "for", "against"))]


def faults_of(draft: Mapping[str, Any], known: str) -> list[str]:
    """What is wrong with a draft's words, against the text it may take its numbers from."""
    words = _words(draft)
    faults = []
    if any(not isinstance(text, str) or not text.strip() for _, text in words):
        return ["a_text_is_missing"]
    if any(len(text) > LONGEST[name] for name, text in words):
        faults.append("a_text_is_too_long")
    if draft.get("choice") and len(draft["choice"].get("ways") or ()) < 2:
        faults.append("a_choice_with_one_way")
    if unknown := sorted(set().union(*(_numbers(text) for _, text in words)) - _numbers(known)):
        faults.append(f"number_not_in_the_change: {', '.join(unknown)}")
    return faults


def run(build: Build, options: Mapping[str, Any]) -> None:
    briefs, patterns = drafts_of(build, BRIEF), drafts_of(build, PATTERN)
    marked = {id(d): marking_faults(d) for d in briefs + patterns}
    build.check_none("change texts: every draft names its model and version, its day and review_status unreviewed", [(d.get("id"), f) for d in briefs + patterns if (f := marked[id(d)])])
    build.check_none("change texts: no draft is there twice", [k for k, n in Counter(str(d.get("id")) for d in briefs + patterns).items() if n > 1])

    documents = {r["id"]: r for r in build.rows("document")}
    groups: dict[Group, list[Mapping[str, Any]]] = defaultdict(list)
    for r in build.rows("coming_change"):
        groups[group_of(r)].append(r)
    wanted = {group_of({"document_id": None, **d}) for d in briefs}
    of_header = {k[0] for k in wanted if any(r["stands_under"] == "header" for r in groups.get(k, ()))}
    of_section = {r["section_id"] for k in wanted for r in groups.get(k, ()) if r["section_id"]}
    section_text: dict[str, str] = {}
    by_document: dict[str, list[str]] = defaultdict(list)
    for s in build.rows("section"):
        if s["id"] in of_section:
            section_text[s["id"]] = f"{s['title']}\n{s['text'] or ''}"
        if s["document_id"] in of_header:
            by_document[s["document_id"]].append(f"{s['number']} {s['title']}\n{s['text'] or ''}")
    document_text = {k: "\n".join(v) for k, v in by_document.items()}

    rows: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []

    def put(draft: Mapping[str, Any], group: Group, rests_on: list[str]) -> None:
        rows.append({"id": draft["id"], "kind": draft["kind"], "document_id": group[0], "act_id": group[1], "date": group[2], "title": draft["title"], "what": draft["what"],
                     "clarify": list(draft.get("clarify") or ()), "choice": draft.get("choice"), "rests_on": rests_on, "written_on": draft["written_on"], "generated_by": draft["generated_by"],
                     "review_status": REVIEW_STATUS, "mark": mark("summary", draft["generated_by"], draft["written_on"])})

    shown: dict[str, str] = {}
    for draft in briefs:
        if marked[id(draft)]:
            continue
        group = group_of({"document_id": None, **draft})
        if group not in groups:
            refused.append({"id": draft["id"], "reasons": ["change_not_in_build"]})
            continue
        basis = basis_of(groups[group], section_text, document_text)
        if draft.get("rests_on") != checksum(basis):
            refused.append({"id": draft["id"], "reasons": ["the_change_has_other_words_now"], "rests_on_now": checksum(basis)})
            continue
        names = " ".join(f"{d} {documents[d]['title']} {documents[d]['short_title']}" if d in documents else d for d in group[:2] if d)
        if faults := faults_of(draft, f"{basis} {names} {group[2] or ''}"):
            refused.append({"id": draft["id"], "reasons": faults})
            continue
        shown[draft["id"]] = " ".join(text for _, text in _words(draft)) + f" {group[2] or ''}"
        put(draft, group, sorted(r["id"] for r in groups[group]))
    for draft in patterns:
        if marked[id(draft)]:
            continue
        left = [b for b in dict.fromkeys(draft.get("briefs") or ()) if b in shown]
        faults = ["fewer_than_two_briefs_left"] if len(left) < 2 else faults_of(draft, " ".join(shown[b] for b in left))
        if faults:
            refused.append({"id": draft["id"], "reasons": faults})
        else:
            put(draft, (None, None, None), left)  # type: ignore[arg-type]
    build.add(CHANGE_TEXT, sorted({r["id"]: r for r in rows}.values(), key=lambda r: (r["kind"], r["date"] or "9999", r["id"])))

    # What was written is read again, apart from the code that let it in.
    build.check_none(MARKING, [r["id"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                             and r["mark"] == mark("summary", r["generated_by"], r["written_on"]))])
    changes = {r["id"] for r in build.rows("coming_change")}
    build.check_none("change texts: every brief rests on a coming change of this build, and every pattern on two briefs",
                     [r["id"] for r in rows if not r["rests_on"] or not set(r["rests_on"]) <= (changes if r["kind"] == BRIEF else set(shown)) or (r["kind"] == PATTERN and len(r["rests_on"]) < 2)])
    build.notes["change_texts"] = {
        "drafts": len(briefs) + len(patterns), "shown": len(rows), "refused": sorted(refused, key=lambda r: str(r["id"])), "reviewed": 0,
        "what_the_gate_does_not_see": "whether a sentence follows from the change it is about, whether something the change does is left out, and whether a way to go is wise",
    }
