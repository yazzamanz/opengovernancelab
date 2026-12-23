"""What a team, or an AI agent, needs to build a service: the build basis (issue #191).

``data/build_basis/<service>.json`` holds one service taken all the way: what the service is, the terms, the rates with
their dates, the data it needs and where the data is, the rules in the order they apply, the steps, what people decide,
what it costs, where the sources disagree, what is missing, and test cases with their answers. ``data/solutions.json``
holds systems that already do a service, and catalogues where more can be found.

**Every word of it is a draft an AI session wrote.** The file says which model and when (``generated_by``) and is
``unreviewed``. ``check_basis`` refuses a file that does not say so, a claim with no source, and a rule nobody can follow back.

**A quote from a law or a regulation names its section**, and the build looks it up word for word in the text of that
day (``quotes`` lists them). A quote that is no longer there marks the rule as one to read again. Other sources, such as
Udir's answers, are named with address and date and are not read again.

``fees.py`` runs the rules of the first service on the test cases, so the logic is known to hold together.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator, Mapping
from importlib import resources
from typing import Any

from ..ids.legal import law_graph_id

PREFIX = "service_type:"
LEGAL = ("law", "regulation")   # kinds of source whose sections are in the law graph
SOURCE_KINDS = (*LEGAL, "regulation_notes", "interpretation", "guidance", "calculation", "agreement", "api", "statistics", "local_practice")
SOURCE_STATES = ("current", "older_wording", "partly_outdated", "not_in_force")
RULE_KINDS = ("condition", "calculation", "deadline", "duty", "discretion")
DECIDED_BY = ("system", "person")
TEST_ORIGINS = ("official", "worked_out")   # the answer is a public body's own, or the draft's
SOLUTION_KINDS = ("open_source", "source_available", "shared_public", "commercial")
CATALOGUE_STATES = ("open", "planned")
SECTIONS = ("terms", "parameters", "data_needed", "rules", "data_protection", "costs", "conflicts", "insights")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DOCUMENT = re.compile(r"^(LOV|FOR)-(\d{4}-\d{2}-\d{2}(?:-\d+)?)$")
_KIND = {"LOV": "lov", "FOR": "forskrift"}


def load_bases() -> dict[str, dict[str, Any]]:
    """Every written build basis, by the id of its service type."""
    folder = resources.files(__package__).joinpath("data", "build_basis")
    files = sorted((f for f in folder.iterdir() if f.name.endswith(".json")), key=lambda f: f.name)
    found = {}
    for file in files:
        basis = json.loads(file.read_text("utf-8"))
        if file.name != basis["service_type"].removeprefix(PREFIX) + ".json":
            raise ValueError(f"{file.name}: the file is named by its service type, {basis['service_type']}")
        found[basis["service_type"]] = basis
    return found


def load_solutions() -> dict[str, Any]:
    return json.loads(resources.files(__package__).joinpath("data", "solutions.json").read_text("utf-8"))


def document_id(document: str) -> str:
    """``FOR-2005-12-16-1478`` as the law graph names it."""
    match = _DOCUMENT.match(document)
    if not match:
        raise ValueError(f"{document} is not LOV-… or FOR-…")
    return law_graph_id(match.group(2), _KIND[match.group(1)])


def _items(basis: Mapping[str, Any]) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Everything in the basis that rests on a source, with a name a person can find it by."""
    for part in SECTIONS:
        for number, item in enumerate(basis[part], 1):
            yield f"{part} {item.get('id') or item.get('term') or item.get('title') or number}", item
    if basis.get("in_use"):
        yield "in_use", basis["in_use"]


def quotes(basis: Mapping[str, Any]) -> list[dict[str, str]]:
    """Every quote from a law or a regulation: where it is used, the document, the section and the words."""
    legal = {s["id"]: s for s in basis["sources"] if s["kind"] in LEGAL}
    return [{"used_in": where, "source": b["source"], "document_id": document_id(legal[b["source"]]["document"]), "section": b["section"], "quote": b["quote"]}
            for where, item in _items(basis) for b in item["basis"] if b["source"] in legal and b.get("quote")]


def _drafted(name: str, record: Mapping[str, Any]) -> None:
    by = record.get("generated_by") or {}
    if not by.get("model") or not _DATE.match(str(by.get("version"))) or record.get("review_status") != "unreviewed":
        raise ValueError(f"{name}: says which model wrote it and when, and is unreviewed")


def check_basis(basis: Mapping[str, Any], known: Iterable[str]) -> None:
    """Raise ``ValueError`` when a file breaks a rule. What the law says is checked in the build, not here."""
    name = basis["service_type"]
    if name not in set(known):
        raise ValueError(f"{name}: not a known service type")
    _drafted(name, basis)
    sources = {s["id"]: s for s in basis["sources"]}
    if len(sources) != len(basis["sources"]):
        raise ValueError(f"{name}: a source is there twice")
    for s in basis["sources"]:
        if s["kind"] not in SOURCE_KINDS or s["state"] not in SOURCE_STATES or not _DATE.match(str(s.get("read_on"))) or bool(s.get("url")) == bool(s.get("document")):
            raise ValueError(f"{name}: source {s['id']} needs a known kind and state, the day it was read, and either an address or a document")
        if s["state"] != "current" and not s.get("state_note"):
            raise ValueError(f"{name}: source {s['id']} is not current and does not say why")
    for where, item in _items(basis):
        for b in item["basis"]:
            source = sources.get(b["source"])
            if source is None:
                raise ValueError(f"{name}: {where} rests on {b['source']}, which is not among the sources")
            if source["kind"] in LEGAL and not (b.get("section") and b.get("quote")):
                raise ValueError(f"{name}: {where} rests on {b['source']} without the section and its words")
        if not item["basis"] and not where.startswith("costs"):   # a cost line may say only that there is no figure
            raise ValueError(f"{name}: {where} has no source")
    rules = [r["id"] for r in basis["rules"]]
    if len(set(rules)) != len(rules):
        raise ValueError(f"{name}: a rule id is used twice")
    for r in basis["rules"]:
        if r["kind"] not in RULE_KINDS or r["decided_by"] not in DECIDED_BY or (r["kind"] == "discretion" and r["decided_by"] != "person"):
            raise ValueError(f"{name}: rule {r['id']} has a known kind and says who decides; discretion is a person's")
    named = {r for step in basis["process"] for r in step["rules"]} | {r for d in basis["data_needed"] for r in d["used_by"]}
    if named - set(rules) or set(rules) - {r for step in basis["process"] for r in step["rules"]}:
        raise ValueError(f"{name}: every rule belongs to a step, and a step or a data source names no rule that is not there")
    if [step.get("step") for step in basis["process"]] != list(range(1, len(basis["process"]) + 1)):
        raise ValueError(f"{name}: the steps are numbered from 1, in order")
    tests = [t["id"] for t in basis["tests"]]
    if len(set(tests)) != len(tests):
        raise ValueError(f"{name}: a test id is used twice")
    for t in basis["tests"]:
        if t["origin"] not in TEST_ORIGINS or (t["origin"] == "official") != (t.get("source") in sources):
            raise ValueError(f"{name}: test {t['id']} has an official answer with its source, or one the draft worked out")
    for p in basis["parameters"]:
        dated = [v for v in p["values"] if "from" in v]
        if not p["values"] or [v["from"] for v in dated] != sorted({v["from"] for v in dated}) or (len(p["values"]) > 1 and len(dated) != len(p["values"])):
            raise ValueError(f"{name}: rate {p['id']} has a value for each period, in order")


def check_solutions(found: Mapping[str, Any], known: Iterable[str]) -> None:
    known = set(known)
    _drafted("solutions", found)
    everything = [*found["solutions"], *found["shared_parts"], *found["catalogues"]]
    if len({e["id"] for e in everything}) != len(everything):
        raise ValueError("solutions: an id is used twice")
    for entry in everything:
        if not entry["url"].startswith("https://") or not _DATE.match(entry["checked_on"]):
            raise ValueError(f"solutions: {entry['id']} has an https address and the day it was looked at")
    for entry in [*found["solutions"], *found["shared_parts"]]:
        if entry["kind"] not in SOLUTION_KINDS or bool(entry["licence"]) != (entry["kind"] == "open_source"):
            raise ValueError(f"solutions: {entry['id']} is open source with a licence that was read, or another kind without one")
    for entry in found["solutions"]:
        if not entry["service_types"] or not set(entry["service_types"]) <= known:
            raise ValueError(f"solutions: {entry['id']} belongs to known service types")
    for entry in found["catalogues"]:
        if entry["state"] not in CATALOGUE_STATES:
            raise ValueError(f"solutions: {entry['id']} is open or planned")


def rate(basis: Mapping[str, Any], name: str, day: str) -> float:
    """The value of a rate on a day (``YYYY-MM-DD``). A day no value covers is an error, never the nearest value."""
    values = next(p["values"] for p in basis["parameters"] if p["id"] == name)
    for v in values:
        if v.get("from", "") <= day <= v.get("to", "9999"):
            return v["value"]
    raise ValueError(f"{name}: no value for {day}")
