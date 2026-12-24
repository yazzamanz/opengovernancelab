"""Which service meets a kommune's duty, and which duties we found no service for (issue #641).

Two language models read each section of a law that may put a duty on a kommune, each without seeing the other's answer, and said what
the duty asks for and which services on the project's own list (``service_type``) meet it. Where they differed, a third reading by the
first model, with both answers beside the text, decided. The answers are lines of kind ``duty_service`` in a file of drafts
(``--model-drafts``). No model is called here.

``sort`` keeps three things apart, so that a rule for how a case is handled does not look like a duty without a service:

- ``service``: something a resident, a business or an association receives or can ask for.
- ``how``: a rule for how a service or a case is handled.
- ``own``: a duty on the kommune itself: its organisation, its budget, its plans.
- ``not_a_duty``: read in full, the models found no duty on a kommune. The candidate stays on its own list; a model takes nothing off it.

A row of sort ``service`` with no service says that the project's list has none that covers the duty. It never says that a kommune fails it.

**The gate.** The quoted words must stand word for word in the section as this build has it, and the section must still be on one of the
two lists of candidates; otherwise the line is left out and counted. A line that is not marked as rule 4 in AGENTS.md asks stops the build.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..modeltext import REVIEW_STATUS, marking_faults
from ..tables import Column, Table
from .lawgraph import INPUT
from .moreduties import _spaces, files_with, lines_of

KIND = "duty_service"
SORTS = ("service", "how", "own", "not_a_duty")
MOST_SERVICES = 3
LINE_FIELDS = {"id", "kind", "section_id", "sort", "service_types", "what", "quote", "agreed", "unsure", "written_on", "generated_by", "also_read_by", "review_status"}
MARKING = "duty services: every row names both models, its day and the AI mark, and is unreviewed"

DUTY_SERVICE = Table(
    name="duty_service", sources=(INPUT, "kommune_duties"),
    description="What a section that may put a duty on a kommune asks for, and the services on the project's list that meet it, as two language models read it. Not reviewed by anyone.",
    key=("id",), indexes=(("section_id",), ("document_id",)),
    columns=(
        Column("id", nullable=False), Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("sort", nullable=False, description="service, how, own or not_a_duty: what the models say the duty asks for"),
        Column("service_types", "json", nullable=False, description="the ids of the services that meet the duty; empty when none on the list does, and always for own and not_a_duty"),
        Column("what", description="what the user receives, in a few words a model wrote; only when sort is service"),
        Column("quote", nullable=False, description="the words of the section the answer rests on, as they stand in this build"),
        Column("agreed", "boolean", nullable=False, description="the two readers gave the same answer; false when a third reading decided"),
        Column("unsure", "boolean", nullable=False, description="a reader said that a careful person could answer otherwise, or the two readers differed"),
        Column("generated_by", "json", nullable=False, description="model and version of the first reader, which also made the third reading"),
        Column("also_read_by", "json", nullable=False, description="model and version of the second reader"),
        Column("written_on", nullable=False, description="the day the models read the section (YYYY-MM-DD)"),
        Column("mark", nullable=False, description="the words that stand beside the row wherever it is shown"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
TABLES = (DUTY_SERVICE,)


def is_line(line: Any) -> bool:
    return isinstance(line, dict) and line.get("kind") == KIND


def line_faults(line: Mapping[str, Any], known: set[str]) -> list[str]:
    """What is wrong with how a line is marked and made."""
    faults = list(marking_faults(line))
    if extra := set(line) ^ LINE_FIELDS:
        return [*faults, "fields: " + ", ".join(sorted(extra))]
    second, services = line["also_read_by"], line["service_types"]
    if not (isinstance(second, dict) and second.get("model") and second.get("version")) or second == line["generated_by"]:
        faults.append("also_read_by")
    if line["sort"] not in SORTS:
        faults.append("sort")
    if not isinstance(services, list) or len(services) > MOST_SERVICES or len(set(services)) != len(services) or set(services) - known or (services and line["sort"] not in ("service", "how")):
        faults.append("service_types")
    if bool(line["what"]) != (line["sort"] == "service") or not str(line["quote"] or "").strip():
        faults.append("what or quote")
    if not isinstance(line["agreed"], bool) or not isinstance(line["unsure"], bool) or not (line["agreed"] or line["unsure"]):
        faults.append("agreed or unsure")
    return faults


def mark(line: Mapping[str, Any]) -> str:
    named = lambda who: f"{who['model']} {who['version']}"  # noqa: E731
    day = ".".join(str(int(part)) for part in reversed(line["written_on"].split("-")))
    return (f"Lest av KI: {named(line['generated_by'])}, {day}. {named(line['also_read_by'])} leste paragrafen for seg og "
            + ("svarte det samme. " if line["agreed"] else "svarte noe annet. En tredje lesning, også av KI, avgjorde. ") + "Ikke validert av et menneske.")


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = [line for line in lines_of(build) if is_line(line)]
    if not lines:
        return
    sections = {r["id"]: r for r in build.rows("section")}
    candidates = {r["section_id"] for name in ("duty_candidate", "more_duty") for r in build.rows(name)}
    known = {r["id"] for r in build.rows("service_type")}
    rows, badly_made, left_out = [], [], Counter()
    for line in lines:
        section = sections.get(line.get("section_id"))
        if faults := line_faults(line, known):
            badly_made.append((line.get("id"), faults))
        elif section is None or section["status"] == "repealed":
            left_out["the section is not in this build, or is repealed"] += 1
        elif _spaces(line["quote"]) not in _spaces(section["text"] or ""):
            left_out["the words are not in the section as it stands now"] += 1
        elif section["id"] not in candidates:
            left_out["the section is on neither list of duty candidates"] += 1
        else:
            rows.append({"id": "duty_service:" + section["id"].split(":", 1)[1], "document_id": section["document_id"], "quote": _spaces(line["quote"]), "mark": mark(line),
                         **{k: line[k] for k in ("section_id", "sort", "service_types", "what", "agreed", "unsure", "generated_by", "also_read_by", "written_on", "review_status")}})
    rows.sort(key=lambda r: r["id"])
    build.add(replace(DUTY_SERVICE, sources=DUTY_SERVICE.sources + files_with(build, is_line)), rows)
    build.check_none("duty services: every line is made and marked as it must be, and names services on the list", badly_made)
    build.check_none("duty services: no section is answered twice", [s for s, n in Counter(x.get("section_id") for x in lines).items() if n > 1])
    build.check_none(MARKING, [r["id"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["also_read_by"].get("model") and r["written_on"]
                                                              and r["mark"].startswith("Lest av KI") and r["review_status"] == REVIEW_STATUS)])
    build.notes["duty_services"] = {"rows": len(rows), "by_sort": dict(sorted(Counter(r["sort"] for r in rows).items())),
                                    "service_and_none_on_the_list": sum(r["sort"] == "service" and not r["service_types"] for r in rows),
                                    "third_reading": sum(not r["agreed"] for r in rows), "lines": len(lines), "lines_left_out": dict(sorted(left_out.items())), "reviewed": 0}
