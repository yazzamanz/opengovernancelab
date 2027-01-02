"""What a team, or an AI agent, needs to build a service: the build basis (issue #191).

A basis holds one service taken all the way: what the service is, the terms, the rates with
their dates, the data it needs and where the data is, the rules in the order they apply, the steps, what people decide,
what it costs, where the sources disagree, what is missing, and test cases with their answers. Beside the bases stands a
list of systems that already do a service, and catalogues where more can be found.

**Every word of it is a draft an AI session wrote, so it is read only from the files given with ``--model-drafts``.** A basis
is many lines there, one for each source, rule, requirement and test and one for each other part (``basis_lines``), and
``bases_of`` puts them together again; a system is one line (``solution_lines``, ``solutions_of``). No code names the file.
Each line says which model wrote it (``generated_by``: model and version) and when (``written_on``), and is ``unreviewed``. ``check_basis`` refuses a basis that does not say so, a claim with no source, and a rule nobody can follow back.

**A quote from a law or a regulation names its section**, and the build looks it up word for word in the text of that
day (``quotes`` lists them). A quote that is no longer there marks the rule as one to read again. Other sources, such as
Udir's answers, are named with address and date and are not read again.

**What a first agent lacked is part of the template.** On 22 December 2026 an agent built a prototype from the first basis
alone and noted 43 gaps. So a basis also holds the fields of the application, the statuses of a case, what the letter must
say, sample data with the hard cases, what each field in a test means, and ``choices``: what a prototype may do where the
sources are silent, and who decides it for real.

``fees.py`` runs the rules of the first service on the test cases, so the logic is known to hold together.

**A service that is not about a payment showed two more parts** (the licence to serve alcohol). ``statements`` are the bodies
the kommune must or may hear before it decides. ``local_settings`` are what each kommune must decide itself, with what
applies until it has. ``test_words`` gives the fields and values of the tests in Norwegian, so the page can show any test.

**Every requirement in the sources is accounted for.** ``requirements`` lists each sentence with a duty word in the sections
the basis quotes (``duty_sentences`` finds them), and what the circulars, guides and handbooks ask for, in our own words with the source's sentences beside them. Each
names the rules that carry it, or says why it is outside. Every rule has a ``control``: the question a test agent asks of a
finished system, and what the system must show. Every test names its rules, and a rule a system may decide alone has a test.
``compliance.py`` reads what such a system writes about each transaction.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

from ..ids.legal import law_graph_id

PREFIX = "service_type:"
BASIS, SOLUTION = "service_build_basis", "service_solution"   # the kinds of line in the file of drafts, each named by its table
MARKS = ("written_on", "generated_by", "review_status")   # what every line, basis and system carries
EACH = ("sources", "rules", "requirements", "tests")   # parts with one line for each entry; every other part is one line
PLACES = {"solution": "solutions", "shared_part": "shared_parts", "catalogue": "catalogues"}
LEGAL = ("law", "regulation")   # kinds of source whose sections are in the law graph
SOURCE_KINDS = (*LEGAL, "regulation_notes", "interpretation", "guidance", "calculation", "agreement", "api", "statistics", "local_practice")
SOURCE_STATES = ("current", "older_wording", "partly_outdated", "not_in_force")
RULE_KINDS = ("condition", "calculation", "deadline", "duty", "discretion")
DECIDED_BY = ("system", "person")
TEST_ORIGINS = ("official", "worked_out")   # the answer is a public body's own, or the draft's
SOLUTION_KINDS = ("open_source", "source_available", "shared_public", "commercial")
CATALOGUE_STATES = ("open", "planned")
SECTIONS = ("terms", "parameters", "data_needed", "rules", "data_protection", "costs", "conflicts", "insights",
            "letter", "lookups", "sample_data", "local_settings", "statements")
SAMPLE_FORMATS = ("official", "made_up")   # the shape a publisher's own specification gives, or one the draft made for a prototype
TEST_KINDS_THE_PAGE_KNOWS = {"fee", "period", "income", "household", "settlement", "deadline"}   # of the two first services; others bring test_words
OUTSIDE = ("other_matter", "organisation", "other_body", "data_protection", "wording")   # why no rule carries a requirement
_DUTY = re.compile(r"\b(skal|må|plikter|plikt|forbudt|kan ikke|kan bare|har rett|har krav|kan kreve|krevje|pliktar|krevjast|kan berre|kan ikkje|kreves|senest|innen|innan|ikke overstige|gjelder ikke)\b", re.I)
_SENTENCE = re.compile(r"(?<=[.;:])\s+(?=[A-ZÆØÅ«(])|\n+")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CLOCK = re.compile(r"^\d{2}:\d{2}$")
_DOCUMENT = re.compile(r"^(LOV|FOR)-(\d{4}-\d{2}-\d{2}(?:-\d+)?)$")
_KIND = {"LOV": "lov", "FOR": "forskrift"}


def _line(kind: str, id_: str, record: Mapping[str, Any], rest: Mapping[str, Any]) -> dict[str, Any]:
    return {"id": id_.replace("_", "-"), "kind": kind, **rest, **{k: record[k] for k in MARKS}}


def basis_lines(basis: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The basis as lines for the file of drafts. The first says how many entries each part in ``EACH`` has, so that a lost line is seen."""
    id_, parts = basis["service_type"], {k: v for k, v in basis.items() if k not in ("service_type", *MARKS, "edited_on")}
    start = "build-basis-" + id_.removeprefix(PREFIX)
    lines = [_line(BASIS, start, basis, {"service_type": id_, "part": "parts", "content": {p: len(parts[p]) if p in EACH else None for p in parts}})]
    if "edited_on" in basis:
        lines[0]["edited_on"] = basis["edited_on"]
    for part, content in parts.items():
        entries = [(f"{start}-{part}-{n}", c) for n, c in enumerate(content, 1)] if part in EACH else [(f"{start}-{part}", content)]
        lines += [_line(BASIS, name, basis, {"service_type": id_, "part": part, "content": c}) for name, c in entries]
    return lines


def solution_lines(found: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_line(SOLUTION, "system-" + entry["id"], entry, {"place": place, "content": {k: v for k, v in entry.items() if k not in MARKS}})
            for place, part in PLACES.items() for entry in found[part]]


def bases_of(lines: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Every build basis among the lines, by the id of its service type. ``ValueError`` when a line is missing, there twice or marked otherwise than the rest."""
    own: dict[str, list[Mapping[str, Any]]] = {}
    for line in lines:
        if line.get("kind") == BASIS:
            own.setdefault(line["service_type"], []).append(line)
    found = {}
    for id_, of_it in own.items():
        first = of_it[0]
        for line in of_it:
            _drafted(line["id"], line)
            if any(line.get(k) != first.get(k) for k in ("generated_by", "written_on")):
                raise ValueError(f"{line['id']}: names another model or day than the rest of the basis")
        if len({line["id"] for line in of_it}) != len(of_it):
            raise ValueError(f"{id_}: a line is there twice")
        holds = next((line["content"] for line in of_it if line["part"] == "parts"), None)
        by_part: dict[str, list[Any]] = {}
        for line in of_it:
            by_part.setdefault(line["part"], []).append(line["content"])
        by_part.pop("parts", None)
        if holds is None or set(by_part) - set(holds) or any(len(by_part.get(p, [])) != (1 if n is None else n) for p, n in holds.items()):
            raise ValueError(f"{id_}: a line is missing, or one is there that the first line does not count")
        # One mark stands for the whole basis, so it says the latest day AI changed any of its lines.
        edited = [line["edited_on"] for line in of_it if "edited_on" in line]
        if any(not _DATE.match(str(day)) or day <= first["written_on"] for day in edited):
            raise ValueError(f"{id_}: edited_on is a day after the basis was written")
        found[id_] = {"service_type": id_, **{k: first[k] for k in MARKS}, **({"edited_on": max(edited)} if edited else {}),
                      **{p: by_part[p][0] if n is None else by_part.get(p, []) for p, n in holds.items()}}
    return found


def solutions_of(lines: Iterable[Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """The systems, shared parts and catalogues among the lines, each with the model that wrote it."""
    found: dict[str, list[dict[str, Any]]] = {part: [] for part in PLACES.values()}
    for line in lines:
        if line.get("kind") == SOLUTION:
            if line.get("place") not in PLACES:
                raise ValueError(f"{line.get('id')}: its place is one of {', '.join(PLACES)}")
            found[PLACES[line["place"]]].append({**line["content"], **{k: line.get(k) for k in MARKS}})
    return found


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
    items = [*_items(basis), *((f"requirements {n}", {"basis": [r]}) for n, r in enumerate(basis["requirements"], 1))]
    return [{"used_in": where, "source": b["source"], "document_id": document_id(legal[b["source"]]["document"]), "section": b["section"], "quote": b["quote"]}
            for where, item in items for b in item["basis"] if b["source"] in legal and b.get("quote")]


def duty_sentences(text: str) -> list[str]:
    """The sentences of a section that say what someone must, may not or can demand. A duty put in other words is not found."""
    sentences = (re.sub(r"\s+", " ", s).strip().rstrip("]") for s in _SENTENCE.split(text or ""))
    return list(dict.fromkeys(s for s in sentences if len(s) >= 15 and _DUTY.search(s)))


def _drafted(name: str, record: Mapping[str, Any]) -> None:
    """The version is the model's, and the day stands in ``written_on``: a day in the place of the version is refused (issue #976)."""
    by = record.get("generated_by") or {}
    if not by.get("model") or not by.get("version") or _DATE.match(str(by["version"])) or not _DATE.match(str(record.get("written_on"))) or record.get("review_status") != "unreviewed":
        raise ValueError(f"{name}: says which model and version wrote it, and when, and is unreviewed")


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
        if not (r.get("control") or {}).get("ask") or not isinstance(r["control"].get("evidence"), list):
            raise ValueError(f"{name}: rule {r['id']} has a control: what a test agent asks, and what the system must show")
    named = {r for step in basis["process"] for r in step["rules"]} | {r for d in basis["data_needed"] for r in d["used_by"]}
    if named - set(rules) or set(rules) - {r for step in basis["process"] for r in step["rules"]}:
        raise ValueError(f"{name}: every rule belongs to a step, and a step or a data source names no rule that is not there")
    if [step.get("step") for step in basis["process"]] != list(range(1, len(basis["process"]) + 1)):
        raise ValueError(f"{name}: the steps are numbered from 1, in order")
    _check_parts_to_build_from(name, basis, set(rules))
    _check_requirements(name, basis, sources, set(rules))
    tests = [t["id"] for t in basis["tests"]]
    if len(set(tests)) != len(tests):
        raise ValueError(f"{name}: a test id is used twice")
    for t in basis["tests"]:
        if t["origin"] not in TEST_ORIGINS or (t["origin"] == "official") != (t.get("source") in sources):
            raise ValueError(f"{name}: test {t['id']} has an official answer with its source, or one the draft worked out")
        if not t.get("rules") or set(t["rules"]) - set(rules):
            raise ValueError(f"{name}: test {t['id']} names the rules it tries")
    tried = {r for t in basis["tests"] for r in t["rules"]}
    untried = [r["id"] for r in basis["rules"] if r["decided_by"] == "system" and r["kind"] != "duty" and r["id"] not in tried]
    if untried:
        raise ValueError(f"{name}: a system may decide {', '.join(untried)} alone, and no test tries it")
    for p in basis["parameters"]:
        dated = [v for v in p["values"] if "from" in v]
        if not p["values"] or [v["from"] for v in dated] != sorted({v["from"] for v in dated}) or (len(p["values"]) > 1 and len(dated) != len(p["values"])):
            raise ValueError(f"{name}: rate {p['id']} has a value for each period, in order")


def _check_requirements(name: str, basis: Mapping[str, Any], sources: Mapping[str, Any], rules: set[str]) -> None:
    for n, q in enumerate(basis["requirements"], 1):
        source = sources.get(q["source"])
        if source is None or not (q.get("section") and q.get("quote") if source["kind"] in LEGAL else q.get("says")):
            raise ValueError(f"{name}: requirement {n} names a source, with the section and its words when it is a law, and what it says otherwise")
        if "words" in q and (source["kind"] in LEGAL or not isinstance(q["words"], list) or not q["words"] or not all(isinstance(w, str) and w.strip() for w in q["words"])):
            raise ValueError(f"{name}: requirement {n} gives the source's own words as a list of sentences, and only for a source that is not a law")
        if bool(q.get("rules")) == bool(q.get("outside")) or set(q.get("rules", [])) - rules or q.get("outside", OUTSIDE[0]) not in OUTSIDE:
            raise ValueError(f"{name}: requirement {n} has the rules that carry it, or a known reason to be outside")
    groundless = rules - {r for q in basis["requirements"] for r in q.get("rules", [])}
    if groundless:
        raise ValueError(f"{name}: {', '.join(sorted(groundless))} carries no requirement from a source")


def _people(value: Any) -> Iterator[str]:
    """The ids of people in a sample: what a field that points at a person holds."""
    if isinstance(value, Mapping):
        if "born" in value and "id" not in value:
            yield "a birth date and no id"
        for key, held in value.items():
            if key in ("identifikator", "applicant", "child", "parents") or key == "id" and {"relation", "born"} & set(value):
                yield from held if isinstance(held, list) else [held]
            else:
                yield from _people(held)
    elif isinstance(value, list):
        for held in value:
            yield from _people(held)


def _words(value: Any) -> Iterator[str]:
    """Every field name and every word in a test; a date and a time of day need no translation."""
    if isinstance(value, Mapping):
        for key, held in value.items():
            yield key
            yield from _words(held)
    elif isinstance(value, list):
        for held in value:
            yield from _words(held)
    elif isinstance(value, str) and not _DATE.match(value) and not _CLOCK.match(value):
        yield value


def _check_parts_to_build_from(name: str, basis: Mapping[str, Any], rules: set[str]) -> None:
    for part in ("application", "statuses", "letter", "sample_data", "test_format"):
        if not basis.get(part):
            raise ValueError(f"{name}: {part} is empty; an agent cannot build the service without it")
    for item in [*basis["application"], *basis["choices"], *basis["local_settings"], *basis["statements"]]:
        if not item["rules"] or set(item["rules"]) - rules:
            raise ValueError(f"{name}: {item['id']} names the rules it belongs to")
    for c in basis["choices"]:
        if not (c.get("because") and c.get("who_decides")):
            raise ValueError(f"{name}: choice {c['id']} says why it is needed and who decides it")
    for s in basis["local_settings"]:
        if not isinstance(s.get("needed"), bool) or not s.get("default"):
            raise ValueError(f"{name}: local setting {s['id']} says whether it is needed and what applies until the kommune has decided")
    for s in basis["statements"]:
        if not isinstance(s.get("required"), bool) or not (s.get("who") and s.get("when") and s.get("deadline") and s.get("asks_about")):
            raise ValueError(f"{name}: statement {s['id']} says who is heard, about what, when and by what deadline, and whether the law requires it")
    for x in basis["lookups"]:
        if not x.get("label") or not isinstance(x.get("text"), str) or not _DATE.match(x.get("as_of", "")) or not x.get("groups") or not all(g.get("value") and g.get("label") for g in x["groups"]):
            raise ValueError(f"{name}: lookup {x['id']} has a label, a text (it may be empty), the day it holds for, and groups, each with a value and a label")
    statuses = {s["id"] for s in basis["statuses"]}
    reached = {n for s in basis["statuses"] for n in s["next"]} | {basis["statuses"][0]["id"]}
    if reached != statuses:
        raise ValueError(f"{name}: every status can be reached, and leads only to statuses that are there")
    for s in basis["sample_data"]:
        if s["format"] not in SAMPLE_FORMATS:
            raise ValueError(f"{name}: sample {s['id']} says whose format it is")
        if re.search(r"\d{11}", json.dumps(s)):
            raise ValueError(f"{name}: sample {s['id']} holds something that looks like a national identity number")
        if any(not str(who).startswith("SYNTETISK-") for who in _people(s)):
            raise ValueError(f"{name}: everyone in sample {s['id']} has an id that begins with SYNTETISK-")
    explained = {f.strip() for row in basis["test_format"] for f in row["field"].split(",")}
    unexplained = {k for t in basis["tests"] for k in (*t["given"], *t["expect"])} - explained
    if unexplained:
        raise ValueError(f"{name}: the tests use {', '.join(sorted(unexplained))}, which test_format does not explain")
    own_kinds = {t["kind"] for t in basis["tests"]} - {"event"} - TEST_KINDS_THE_PAGE_KNOWS
    if own_kinds and "test_words" not in basis:
        raise ValueError(f"{name}: the page does not know these kinds of tests; give their words in test_words")
    if "test_words" in basis:
        wordless = {w for t in basis["tests"] if own_kinds or t["kind"] == "event" for w in (*_words(t["given"]), *_words(t["expect"]))} - {w["word"] for w in basis["test_words"]}
        if wordless:
            raise ValueError(f"{name}: the tests use {', '.join(sorted(wordless))}, which test_words does not have in Norwegian")


def check_solutions(found: Mapping[str, Any], known: Iterable[str]) -> None:
    known = set(known)
    everything = [*found["solutions"], *found["shared_parts"], *found["catalogues"]]
    if len({e["id"] for e in everything}) != len(everything):
        raise ValueError("solutions: an id is used twice")
    for entry in everything:
        _drafted(f"solutions: {entry['id']}", entry)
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
