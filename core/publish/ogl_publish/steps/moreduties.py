"""Sections that may put a duty on a kommune and that the first duty reader does not mark (issues #327 and #375).

Two finders, and every row says in ``found_by`` which of them has it:

- ``words``: written rules for forms the first reader does not know (``ogl_ontology.duties.otherwords``), run here on the law
  graph of the build.
- ``model``: a language model that read the section's text earlier. Its answers are lines of kind ``duty_find`` in the file of
  drafts (``--model-drafts``), and no model is called here. A row holds the words of the section the model pointed at, never
  words of its own. A second model read the same section without seeing the answer, and only sections both called a duty are in the file.

The rows stand in a table of their own and not among the duty candidates: the readers of kinds, reporting duties and
supervision were counted on the first reader's sections, and a model's answer is never added to a count a rule made.

**What the code decides over a model.** An election board that is not the kommune's (distriktsvalgstyret, opptellingsvalgstyret)
gives no kommune a duty: a find that falls only on such a board is left out, and one in a section that also names a kommune's or
fylkeskommune's body is kept as borderline, with the board named (issue #632). A find in a chapter is left out when the same
words stand in a find in a chapter inside it, so that they are counted once.

**The gate for a model's lines.** The words must stand word for word in the section as this build has it, so that a section that
has changed since the model read it falls out by itself. A line that is not marked as rule 4 in AGENTS.md asks stops the build.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ogl_ontology.duties import levels_named, other_boards_named, section_texts
from ogl_ontology.duties.otherwords import FORMS, in_other_words
from ogl_ontology.duties.regulations import regulation_texts

from ..build import Build
from ..modeltext import REVIEW_STATUS, marking_faults
from ..tables import Column, Table
from .duties import KOMMUNELOVEN
from .lawgraph import INPUT

KIND = "duty_find"
MODEL_LINES = "model_drafts"
MEASURED_METHOD, MEASURED_VERSION = "kommune_duty_in_other_words", 1
# The rules find 138 sections of laws and 166 of regulations on the packs of 22 December 2026.
FEWEST_BY_WORDS = 60
LINE_FIELDS = {"id", "kind", "section_id", "quote", "borderline", "written_on", "generated_by", "confirmed_by", "review_status"}
MARKING = "more duties: every row a model found names both models, its day and the AI mark, and is unreviewed"

MORE_DUTY = Table(
    name="more_duty", sources=(INPUT, "kommune_duties"),
    description="A section that may put a duty on a kommune or fylkeskommune and that the first duty reader does not mark: found by further word rules, by a language model, or by both. Not reviewed by anyone.",
    key=("id",), indexes=(("document_id", "id"), ("section_id",)),
    columns=(
        Column("id", nullable=False), Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("chapter_title", description="the heading the section stands under"),
        Column("found_by", "json", nullable=False, description="words (written rules), model (a language model read the section), or both"),
        Column("levels", nullable=False, description="kommune, fylkeskommune, or fylkeskommune+kommune: whom the words name. For a find by a model, whom the quoted words name, or else the whole section; empty when the section names neither, only for instance a school"),
        Column("statements", "json", nullable=False, description="each sentence the rules marked: sentence, the words that marked it, form (other_subject, present, passive, responsible, authority or ban), paragraph; empty when only the model found the section"),
        Column("only_a_ban", "boolean", nullable=False, description="the rules found nothing but a limit on what the kommune may do ('kan ikke', 'kan bare')"),
        Column("quote", description="the words of the section the model pointed at, as they stand in this build; null when the model did not find it"),
        Column("borderline", "boolean", description="one of the two models says the duty is only a limit on something the kommune may choose, or holds only when the kommune has chosen something, or that lawyers could differ; or the section also names an election board that is not the kommune's (other_boards); null when the model did not find it"),
        Column("other_boards", "json", nullable=False, description="the election boards the section names that are not a kommune's or a fylkeskommune's, for a find by a model; else empty"),
        Column("generated_by", "json", description="the model and version that found it; null when only the rules did"),
        Column("confirmed_by", "json", description="the model and version that read the section apart and also called it a duty; null when only the rules found it"),
        Column("written_on", description="the day the model read the section (YYYY-MM-DD)"),
        Column("mark", description="the words that stand beside a row a model found, wherever it is shown"),
        Column("under_kommuneloven", "boolean", nullable=False, description="the document is kommuneloven, or a regulation that states it as its legal basis"),
        Column("method", description="kommune_duty_in_other_words when the rules found it, else null"), Column("method_version", "integer"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
TABLES = (MORE_DUTY,)


def is_find(line: Any) -> bool:
    return isinstance(line, dict) and line.get("kind") == KIND


def _by_file(build: Build) -> dict[str, list[Any]]:
    """The lines of each file of drafts the build was given, by the name of its input."""
    return {i.name: [json.loads(line) for line in Path(i.path).read_text("utf-8").splitlines() if line.strip()]
            for i in build.inputs if i.name == MODEL_LINES or i.name.startswith(MODEL_LINES + "_")}


def lines_of(build: Build) -> list[Any]:
    """Every line of every file of drafts, in order."""
    return [line for lines in _by_file(build).values() for line in lines]


def files_with(build: Build, wanted: Callable[[Any], bool]) -> tuple[str, ...]:
    """The inputs that hold a line of the kind wanted, so that a table names the files its rows are from and no other."""
    return tuple(name for name, lines in _by_file(build).items() if any(map(wanted, lines)))


def _spaces(text: str) -> str:
    """One space between words and none before a mark: Lovdata's text gets "§ 13-7 , har" when a reference becomes a link, and the words are the same."""
    return re.sub(r" (?=[,.;:)])", "", " ".join(text.split()))


def mark(line: Mapping[str, Any]) -> str:
    named = lambda who: f"{who['model']} {who['version']}"  # noqa: E731
    day = ".".join(str(int(part)) for part in reversed(line["written_on"].split("-")))  # as the portal writes a day: 22.12.2026
    return f"Funnet av KI: {named(line['generated_by'])}, {day}. {named(line['confirmed_by'])} leste paragrafen for seg og er enig. Ikke validert av et menneske."


def line_faults(line: Mapping[str, Any]) -> list[str]:
    """What is wrong with how a line is marked and made. The marks are those every text by a model needs (``modeltext.marking_faults``)."""
    faults = list(marking_faults(line))
    if extra := set(line) ^ LINE_FIELDS:
        faults.append("fields: " + ", ".join(sorted(extra)))
    second = line.get("confirmed_by")
    if not (isinstance(second, dict) and second.get("model") and second.get("version")) or second == line.get("generated_by"):
        faults.append("confirmed_by")
    if not isinstance(line.get("borderline"), bool) or not str(line.get("quote") or "").strip():
        faults.append("borderline or quote")
    return faults


def falls_on_another_board(quote: str, text: str) -> bool:
    """Whether the duty falls only on an election board that is not the kommune's: by the quoted words where they name anybody, or else by the section."""
    who = quote if levels_named(quote) or other_boards_named(quote) else text
    return bool(other_boards_named(who)) and not levels_named(who)


def _said_again_inside(by_model: Mapping[str, Mapping[str, Any]], sections: Mapping[str, Mapping[str, Any]]) -> set[str]:
    """The chapters found whose words stand in a chapter inside them that is found too."""
    said = lambda section_id, line: _spaces(line["quote"]) in _spaces(sections[section_id]["text"])  # noqa: E731
    return {outer for inner in by_model for end in re.finditer("-kapittel-", inner)
            if (outer := inner[:end.start()]) in by_model and said(inner, by_model[outer])}


def run(build: Build, options: Mapping[str, Any]) -> None:
    nodes = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))["nodes"]
    first = {r["section_id"] for r in build.rows("duty_candidate")}
    marked = [{"section": s} for s in first]  # what the first reader marks is in the build already, so it is not run again
    by_words = {r["section"]: r for texts in (section_texts(nodes), regulation_texts(nodes)) for r in in_other_words({"records": marked, "texts": texts})["records"]}
    sections = {r["id"]: r for r in build.rows("section")}
    chapters = {r["id"]: r["title"] for r in build.rows("chapter")}
    of_kommuneloven = {KOMMUNELOVEN} | {r["from_document_id"] for r in build.rows("reference") if r["type"] == "HJEMLER" and r["to_document_id"] == KOMMUNELOVEN}

    lines, badly_marked, left_out = [line for line in lines_of(build) if is_find(line)], [], Counter()
    by_model: dict[str, Mapping[str, Any]] = {}
    for line in lines:
        section = sections.get(line.get("section_id"))
        if faults := line_faults(line):
            badly_marked.append((line.get("id"), faults))
        elif section is None or section["status"] == "repealed":
            left_out["the section is not in this build, or is repealed"] += 1
        elif _spaces(line["quote"]) not in _spaces(section["text"] or ""):
            left_out["the words are not in the section as it stands now"] += 1
        elif section["id"] in first:
            left_out["the first reader marks the section"] += 1
        elif falls_on_another_board(line["quote"], section["text"]):
            left_out["the duty falls on an election board that is not the kommune's"] += 1
        else:
            boards = other_boards_named(section["text"])
            by_model[section["id"]] = {**line, "borderline": line["borderline"] or bool(boards), "other_boards": boards}
    for section_id in _said_again_inside(by_model, sections):
        del by_model[section_id]
        left_out["the same words are found in a chapter inside it"] += 1

    rows = []
    for section_id in sorted(by_words.keys() | by_model.keys()):
        words, line = by_words.get(section_id), by_model.get(section_id)
        section = sections.get(section_id) or {"document_id": words["law"], "chapter_id": None}
        rows.append({
            "id": "more_duty:" + section_id.split(":", 1)[1], "section_id": section_id, "document_id": section["document_id"],
            "chapter_title": (words or {}).get("chapter_title") or chapters.get(section["chapter_id"]),
            "found_by": [name for name, has in (("words", words), ("model", line)) if has],
            "levels": "+".join(sorted({*(words["levels"] if words else ()), *(levels_named(line["quote"]) or levels_named(section["text"] or "") if line else ())})),
            "statements": [{k: s[k] for k in ("sentence", "words", "form", "paragraph")} for s in words["statements"]] if words else [],
            "only_a_ban": bool(words) and all(s["form"] == "ban" for s in words["statements"]) and not (line and not line["borderline"]),
            "quote": _spaces(line["quote"]) if line else None, "borderline": line["borderline"] if line else None,
            "other_boards": line["other_boards"] if line else [],
            "generated_by": line["generated_by"] if line else None, "confirmed_by": line["confirmed_by"] if line else None,
            "written_on": line["written_on"] if line else None, "mark": mark(line) if line else None,
            "under_kommuneloven": section["document_id"] in of_kommuneloven,
            "method": words["method"] if words else None, "method_version": words["method_version"] if words else None, "review_status": REVIEW_STATUS,
        })
    build.add(replace(MORE_DUTY, sources=MORE_DUTY.sources + files_with(build, is_find)), rows)

    build.check("more duties: the rules were run on laws and regulations whole", len(by_words) >= FEWEST_BY_WORDS, f"{len(by_words)} found by the rules; at least {FEWEST_BY_WORDS}")
    build.check_none("more duties: every line by a model is made and marked as it must be", badly_marked)
    build.check_none("more duties: no section is found by a model twice", [s for s, n in Counter(x.get("section_id") for x in lines).items() if n > 1])
    build.check_none("more duties: every row is a section of this build", [r["id"] for r in rows if r["section_id"] not in sections])
    build.check_none("more duties: no section is also a duty candidate", [r["id"] for r in rows if r["section_id"] in first])
    build.check_none("more duties: every row is unreviewed", [r["id"] for r in rows if r["review_status"] != "unreviewed"])
    build.check_none("more duties: every row says who found it, and has its words",
                     [r["id"] for r in rows if not r["found_by"] or ("words" in r["found_by"]) != bool(r["statements"]) or ("model" in r["found_by"]) != bool(r["quote"])
                      or not all(s["form"] in FORMS for s in r["statements"])])
    build.check_none("more duties: the rows are from the version of the rules that was measured",
                     [r["id"] for r in rows if r["method"] and (r["method"], r["method_version"]) != (MEASURED_METHOD, MEASURED_VERSION)])
    build.check_none(MARKING, [r["id"] for r in rows if (r["generated_by"] is not None) != ("model" in r["found_by"]) or r["generated_by"] is not None and not (
        r["generated_by"].get("model") and r["generated_by"].get("version") and r["confirmed_by"] and r["written_on"] and r["mark"].startswith("Funnet av KI") and r["review_status"] == REVIEW_STATUS)])

    kinds = {r["id"]: r["kind"] for r in build.rows("document")}
    not_in_force = {r["id"] for r in build.rows("document") if r.get("in_force_state") == "not_in_force"}

    def noted(kind: str) -> dict[str, Any]:
        found = [r for r in rows if kinds.get(r["document_id"]) == kind]
        return {"rows": len(found), "documents": len({r["document_id"] for r in found}), "found_by": dict(sorted(Counter("+".join(r["found_by"]) for r in found).items())),
                "only_a_ban": sum(r["only_a_ban"] for r in found), "borderline": sum(bool(r["borderline"]) for r in found), "outside_kommuneloven": sum(not r["under_kommuneloven"] for r in found),
                "in_documents_not_in_force": sum(r["document_id"] in not_in_force for r in found), "reviewed": 0}

    build.notes["more_duties"] = {"laws": noted("law"), "regulations": noted("forskrift"), "method": MEASURED_METHOD, "method_version": MEASURED_VERSION,
                                  "lines_by_a_model": len(lines), "lines_left_out": dict(sorted(left_out.items()))}
