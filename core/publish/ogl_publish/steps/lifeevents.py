"""Life events: what happens to people from the first day to the last, and all that is tied to it (the owner, 29 December 2026: "Kanskje det the missing link i hele tvillingen vår").

A life event stands in the middle. People meet it, SSB counts it, services answer it, and through the services it reaches the sections of law, the forms, the solutions that
exist, the demos and the possible faults in the rules. A proposal to make the event simpler belongs to it, and keeps the prototypes that show the proposal.

The events, what each service asks of a person, and the proposals are drafts by a language model, three kinds of line in the files given with ``--model-drafts``:

- ``life_event``: what happens, three things one needs, a question to work on, the age it stands at, and the name of SSB's count of it, if there is one.
- ``life_event_service``: one service one meets in the event, and what it asks. Another event, or another service in one, is another line, and nothing else.
- ``simplification_proposal``: one way to make the event simpler, the few questions only the person can answer, and its prototypes.

Nothing else is written by a model here. ``life_event_link`` is worked out by the build: one row for each thing an event reaches, with the services it goes through.
No count is made up: an event without one of SSB's has none.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table
from .kostrafunctions import INPUT as SSB
from .modeltext import INPUT, drafts_of, sources_of

EVENT, SERVICE, PROPOSAL = "life_event", "life_event_service", "simplification_proposal"
KINDS = (EVENT, SERVICE, PROPOSAL)
COUNT = "life_event_count"    # the type of SSB's record, and the table
LINK = "life_event_link"
ASKS = ("application", "automatic", "offer", "dispute")
INFORMATION = ("person_and_family", "income_and_wealth", "employment", "home_and_property", "health", "education", "bank_account", "enterprise")
STAGES = ("outline", "full")
MARKED = {k: f"life events: every row of {k} is unreviewed and says which model wrote it and when" for k in KINDS}
WELL_MADE = "life events: every line has the fields of the contract"
FEWER = "life events: no service is usual in an event with more people than SSB counts as its new recipients"
# SSB's counts of the new recipients of one service in a year: no event with more people than that can have most of them send it in
RECIPIENTS = {"nye-aap": "service_type:stat-arbeidsavklaringspenger-aap", "nye-ufoere": "service_type:stat-ufoeretrygd"}
_MARKS = (
    Column("written_on", nullable=False, description="the day the model wrote the row (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
    Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
)

LIFE_EVENT = Table(
    name=EVENT, sources=(INPUT,),
    description="Something that happens in a life and that sends people to public bodies, such as having a child or a death in the family. Chosen and described by a language model; not reviewed by anyone.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("label", nullable=False), Column("short_label", nullable=False),
        Column("typical_age", "real", nullable=False, description="where on a line from birth to death the event stands: a model's choice, to put the events in order, and not a figure"),
        Column("needs", "json", nullable=False, description="three things one needs when it happens, as the person would say it"),
        Column("question", nullable=False, description="a question to work on to make the event simpler"),
        Column("priority_list", "json", description="publisher and url, when a public body has the event on its own list of life events to work on (Digdir has seven); null for the others"),
        *_MARKS,
    ))
LIFE_EVENT_SERVICE = Table(
    name=SERVICE, sources=(INPUT,),
    description="A service one meets in a life event, and what it asks of the person, as a language model read it. Nobody has measured it, and not everyone meets every service.",
    key=("id",), indexes=(("life_event_id",), ("service_type_id",)),
    columns=(
        Column("id", nullable=False), Column("life_event_id", nullable=False), Column("service_type_id", nullable=False),
        Column("asks", nullable=False, description="application (one must send something in), automatic (it comes by itself), offer (one takes part, with no form that counts) or dispute (only when something is wrong or contested)"),
        Column("instead_of_group", description="services of the event with the same mark are instead of each other, so that they count as one form"),
        Column("information", "json", nullable=False, description=f"what one must tell or prove: {', '.join(INFORMATION)}; empty unless asks is application"),
        Column("usual", "boolean", nullable=False, description="most people in the event must send it in; the others are for some of them, by income, health or choice"),
        *_MARKS,
    ))
SIMPLIFICATION_PROPOSAL = Table(
    name=PROPOSAL, sources=(INPUT,),
    description="A proposal to make a life event simpler, by a language model. Not reviewed, not measured, and not decided by anyone.",
    key=("id",), indexes=(("life_event_id",),),
    columns=(
        Column("id", nullable=False), Column("life_event_id", nullable=False), Column("label", nullable=False), Column("what", nullable=False, description="what happens instead"),
        Column("questions", "json", nullable=False, description="what only the person can answer: question_nb, and answers, each with answer_nb and the service_types it starts"),
        Column("prototypes", "json", nullable=False, description="the prototypes that show the proposal: title_nb and stage (outline: the general form every event has; full: worked out from the conditions in the law)"),
        *_MARKS,
    ))
LIFE_EVENT_COUNT = Table(
    name=COUNT, sources=(SSB, INPUT),
    description="How many a life event happens to in a year in the whole country, as SSB counts it. Which figure belongs to which event is a model's draft.",
    key=("life_event_id",),
    columns=(
        Column("life_event_id", nullable=False), Column("count_id", nullable=False), Column("count", "integer", nullable=False, description="SSB's figure for the whole country"),
        Column("words", nullable=False, description="who or what is counted, in this project's words (a model's draft)"), Column("contents_label", nullable=False, description="SSB's own name for the figure"),
        Column("parts", "integer", nullable=False, description="1 when SSB gives the figure itself; more when it is the sum, made here, of that many figures of SSB's"),
        Column("ssb_table", nullable=False), Column("year", nullable=False), Column("source_url", nullable=False), Column("table_updated"),
        *_MARKS,
    ))
LIFE_EVENT_LINK = Table(
    name=LINK, sources=(INPUT,),
    description="Everything a life event reaches, worked out from the other tables: one row for each thing, with the services it goes through.",
    key=("life_event_id", "to_kind", "to_id"), indexes=(("to_kind", "to_id"),),
    columns=(
        Column("life_event_id", nullable=False),
        Column("to_kind", nullable=False, description="the table of the other end: service_type, section, document, form, service_solution, service_prototype, rule_fault, service_count, simplification_proposal"),
        Column("to_id", nullable=False), Column("through", "json", nullable=False, description="the services of the event the link goes through; empty for its own services and proposals"),
        Column("by_section", "json", nullable=False, description="the sections it goes through, for a form and a possible fault: both stand on the same section as the service"),
    ))
TABLES = (LIFE_EVENT, LIFE_EVENT_SERVICE, SIMPLIFICATION_PROPOSAL, LIFE_EVENT_COUNT, LIFE_EVENT_LINK)
MARK_FIELDS = {"id", "kind", "written_on", "generated_by", "review_status"}
FIELDS = {
    EVENT: MARK_FIELDS | {"label_nb", "short_nb", "typical_age", "needs_nb", "question_nb", "priority_list", "count", "count_words"},
    SERVICE: MARK_FIELDS | {"life_event", "service_type", "asks", "instead_of_group", "information", "usual"},
    PROPOSAL: MARK_FIELDS | {"life_event", "label_nb", "what_nb", "questions", "prototypes"},
}


def event_id(line: Mapping[str, Any]) -> str:
    return "life_event:" + str(line["id"]).removeprefix("life-event-")


def _said(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _questions_ok(questions: Any) -> bool:
    return (isinstance(questions, list) and bool(questions)
            and all(isinstance(q, dict) and set(q) == {"question_nb", "answers"} and _said(q["question_nb"]) and isinstance(q["answers"], list) and len(q["answers"]) > 1
                    and all(isinstance(a, dict) and set(a) == {"answer_nb", "service_types"} and _said(a["answer_nb"]) and isinstance(a["service_types"], list) for a in q["answers"]) for q in questions))


def shape_faults(line: Mapping[str, Any]) -> list[str]:
    """The fields of a line that are not as the contract has them."""
    kind = line["kind"]
    if extra := set(line) ^ FIELDS[kind]:
        return ["fields: " + ", ".join(sorted(extra))]
    if kind == EVENT:
        listed, needs = line["priority_list"], line["needs_nb"]
        good = {
            "id": str(line["id"]).startswith("life-event-"), "words": all(_said(line[k]) for k in ("label_nb", "short_nb", "question_nb")),
            "typical_age": isinstance(line["typical_age"], (int, float)) and not isinstance(line["typical_age"], bool) and 0 <= line["typical_age"] <= 110,
            "needs_nb": isinstance(needs, list) and len(needs) == 3 and all(map(_said, needs)),
            "priority_list": listed is None or (isinstance(listed, dict) and set(listed) == {"publisher", "url"} and str(listed["url"]).startswith("https://") and _said(listed["publisher"])),
            "count": (line["count"] is None) == (line["count_words"] is None) and (line["count"] is None or (_said(line["count"]) and _said(line["count_words"]))),
        }
    elif kind == SERVICE:
        told = line["information"]
        good = {
            "asks": line["asks"] in ASKS, "usual": isinstance(line["usual"], bool) and (line["asks"] == "application" or not line["usual"]),
            "information": isinstance(told, list) and len(set(told)) == len(told) and not set(told) - set(INFORMATION) and bool(told) == (line["asks"] == "application"),
            "instead_of_group": line["instead_of_group"] is None or (_said(line["instead_of_group"]) and line["asks"] == "application"),
        }
    else:
        shown = line["prototypes"]
        good = {
            "words": _said(line["label_nb"]) and _said(line["what_nb"]), "questions": _questions_ok(line["questions"]),
            "prototypes": isinstance(shown, list) and all(isinstance(p, dict) and set(p) == {"title_nb", "stage"} and _said(p["title_nb"]) and p["stage"] in STAGES for p in shown),
        }
    return [name for name, ok in good.items() if not ok]


def _marks(line: Mapping[str, Any]) -> dict[str, Any]:
    return {k: line[k] for k in ("written_on", "generated_by", "review_status")}


def _records(build: Build) -> dict[str, dict[str, Any]]:
    """SSB's counts this build has read, by the name of the count."""
    if SSB not in {i.name for i in build.inputs}:
        return {}
    return {r["id"].rsplit(":", 1)[1]: r for line in Path(build.input(SSB).path).read_text("utf-8").splitlines() if line.strip() and (r := json.loads(line)).get("type") == COUNT}


def _too_many(services: Iterable[Mapping[str, Any]], counts: Iterable[Mapping[str, Any]], records: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """The services marked usual in an event with more people in a year than SSB counts as the service's new recipients in all (issue #1392).
    Most of the 199 161 adults in psychiatric care cannot apply for AAP each year when SSB counts 65 303 new recipients of it."""
    most = {service: record["count"] for name, service in RECIPIENTS.items() if (record := records.get(name)) and record["count"]}
    people = {row["life_event_id"]: row["count"] for row in counts}
    return sorted(s["id"] for s in services if s["usual"] and s["service_type_id"] in most and people.get(s["life_event_id"], 0) > most[s["service_type_id"]])


def _counts(build: Build, events: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """SSB's counts that an event names. One SSB gives no figure for, or that this build has not read, is left out and named in the note."""
    if not (records := _records(build)):
        return [], []
    rows, without = [], []
    for line in events:
        if not line["count"]:
            continue
        if not (record := records.get(line["count"])) or not record["count"]:
            without.append(line["count"])
            continue
        rows.append({"life_event_id": event_id(line), "count_id": record["id"], "count": record["count"], "words": line["count_words"], "contents_label": record["contents_label"], "parts": record["parts"],
                     "ssb_table": record["table"], "year": record["year"], "source_url": record["provenance"]["source_url"], "table_updated": record["provenance"].get("table_updated"), **_marks(line)})
    return rows, sorted(set(without))


def _links(build: Build, services: list[dict[str, Any]], proposals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    have = lambda name: build.rows(name) if name in build.tables else []  # noqa: E731
    reached: dict[tuple[str, str, str], tuple[set[str], set[str]]] = defaultdict(lambda: (set(), set()))
    sections, documents, onward = defaultdict(set), defaultdict(set), defaultdict(set)
    for row in have("service_type_basis"):
        if row["section_id"]:
            sections[row["service_type_id"]].add(row["section_id"])
        if row["document_id"] and row["in_build"]:
            documents[row["service_type_id"]].add(row["document_id"])
    for row in have("form_link"):
        if row["to_kind"] == "section" and row["to_id"]:
            onward[row["to_id"]].add(("form", row["form_id"]))
    for row in have("rule_fault"):
        if row["section_id"] and row["state"] == "open":
            onward[row["section_id"]].add(("rule_fault", row["id"]))
    of_service = defaultdict(set)
    for row in have("service_solution"):
        for service in row["service_types"]:
            of_service[service].add(("service_solution", row["id"]))
    for row in have("service_prototype"):
        of_service[row["service_type_id"]].add(("service_prototype", row["id"]))
    for row in have("service_count"):
        for service in row["service_types"]:
            of_service[service].add(("service_count", row["id"]))
    for tie in services:
        event, service = tie["life_event_id"], tie["service_type_id"]
        reached[event, "service_type", service]  # its own service: through nothing
        for kind, to in {("section", s) for s in sections[service]} | {("document", d) for d in documents[service]} | of_service[service]:
            reached[event, kind, to][0].add(service)
        for section in sections[service]:
            for kind, to in onward[section]:
                reached[event, kind, to][0].add(service)
                reached[event, kind, to][1].add(section)
    for row in proposals:
        reached[row["life_event_id"], PROPOSAL, row["id"]]
    return [{"life_event_id": event, "to_kind": kind, "to_id": to, "through": sorted(through), "by_section": sorted(by)} for (event, kind, to), (through, by) in sorted(reached.items())]


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = {kind: drafts_of(build, kind) for kind in KINDS}
    if not lines[EVENT]:
        return
    every = [line for kind in KINDS for line in lines[kind]]
    for kind in KINDS:
        build.check_none(MARKED[kind], [line.get("id") for line in lines[kind] if marking_faults(line)])
    faults = [(line.get("id"), found) for line in every if (found := shape_faults(line))]
    build.check_none(WELL_MADE, faults)
    build.check_none("life events: no line is there twice", [k for k, n in Counter(line.get("id") for line in every).items() if n > 1])
    if faults:
        return
    known = {r["id"] for r in build.rows("service_type")} if "service_type" in build.tables else set()
    events = {event_id(line): line for line in lines[EVENT]}
    own = defaultdict(set)
    for line in lines[SERVICE]:
        own[line["life_event"]].add(line["service_type"])
    build.check_none("life events: every service and every proposal is of an event on the list", [line["id"] for line in (*lines[SERVICE], *lines[PROPOSAL]) if line["life_event"] not in events])
    build.check_none("life events: every service is a service type of this build", sorted({line["service_type"] for line in lines[SERVICE]} - known))
    build.check_none("life events: every event has a service, and none twice",
                     [*(e for e in events if not own[e]), *(k for k, n in Counter((x["life_event"], x["service_type"]) for x in lines[SERVICE]).items() if n > 1)])
    build.check_none("life events: an answer in a proposal starts only services of its own event",
                     [line["id"] for line in lines[PROPOSAL] if {s for q in line["questions"] for a in q["answers"] for s in a["service_types"]} - own[line["life_event"]]])

    services = [{"id": "life_event_service:" + line["id"].removeprefix("life-event-service-"), "life_event_id": line["life_event"], "service_type_id": line["service_type"],
                 **{k: line[k] for k in ("asks", "instead_of_group", "information", "usual")}, **_marks(line)} for line in lines[SERVICE]]
    proposals = [{"id": "simplification_proposal:" + line["id"].removeprefix("simplification-proposal-"), "life_event_id": line["life_event"], "label": line["label_nb"], "what": line["what_nb"],
                  "questions": line["questions"], "prototypes": line["prototypes"], **_marks(line)} for line in lines[PROPOSAL]]
    build.add(replace(LIFE_EVENT, sources=sources_of(build, LIFE_EVENT, EVENT)), [
        {"id": e, "label": line["label_nb"], "short_label": line["short_nb"], "typical_age": float(line["typical_age"]), "needs": line["needs_nb"], "question": line["question_nb"],
         "priority_list": line["priority_list"], **_marks(line)} for e, line in events.items()])
    build.add(replace(LIFE_EVENT_SERVICE, sources=sources_of(build, LIFE_EVENT_SERVICE, SERVICE)), services)
    build.add(replace(SIMPLIFICATION_PROPOSAL, sources=sources_of(build, SIMPLIFICATION_PROPOSAL, PROPOSAL)), proposals)
    counts, without = _counts(build, lines[EVENT])
    build.check_none(FEWER, _too_many(services, counts, _records(build)))
    if counts:
        build.add(replace(LIFE_EVENT_COUNT, sources=sources_of(build, LIFE_EVENT_COUNT, EVENT)), counts)
    links = _links(build, services, proposals)
    build.add(replace(LIFE_EVENT_LINK, sources=sources_of(build, LIFE_EVENT_LINK, SERVICE)), links)
    build.notes["life_events"] = {"events": len(events), "services": len(services), "proposals": len(proposals), "counts": len(counts), "counts_read_without_a_figure": without,
                                  "links": dict(sorted(Counter(r["to_kind"] for r in links).items())), "reviewed": 0}
