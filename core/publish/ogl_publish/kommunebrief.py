"""The gate in front of a kommune's brief: a summary a model wrote of what is going on in one kommune (issue #160).

A brief says what is going on, what is changing, patterns across sources, decisions with alternatives, and what is not
known. No model is called here or on the portal: ``data/kommune_briefs.json`` holds briefs written earlier, and each
reaches a build only through this module. ``ogl_publish.modeltext`` is the same kind of gate for text that rests on law;
a brief rests on figures and on what public bodies have published, so what is checked is another thing.

**What a brief must keep to**, or it is left out whole:

1. Every statement says what it is: ``fakta`` (a source says it), ``analyse`` (the model reads it out of the facts) or
   ``forslag`` (the model proposes it). An alternative under a decision is always a proposal.
2. Every statement names the facts it rests on, and each is one of two kinds: a figure this build holds
   (``pop:80+:2040``), or an outside fact with a publisher, a title, an address and the day it was read.
3. Every number written in figures in a statement stands in a fact it names, to the decimals the statement gives.
4. The figures of the build are the ones the model read. When SSB's figures change, the brief is about something else than
   what the page shows beside it, so it goes out until it is written again.
5. A pattern rests on at least two sources, and a decision has at least two alternatives, from different fields.

**What the gate cannot see.** Whether an outside page says what the fact says it does, whether an analysis follows from its
facts, whether a word ("dobles") fits the figures, and whether a proposal is wise. Text that passes is still unreviewed,
and says so.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from .modeltext import REVIEW_STATUS, mark

BRIEFS = Path(__file__).resolve().parent / "data" / "kommune_briefs.json"
KINDS = ("fakta", "analyse", "forslag")
STATUSES = ("vedtatt", "på høring", "foreslått", "pågår", "ventet", "uavklart")
FIELDS = {"region_code", "written_on", "generated_by", "review_status", "headline", "summary", "changes", "patterns", "decisions", "unsure", "figures"}
NBSP = "\u00a0"
STATBANK = "https://www.ssb.no/statbank/table/"
CARE = ("cost:omsorg-aktivisering", "cost:omsorg-hjemme", "cost:omsorg-institusjon")
SCHOOL = ("cost:grunnskole", "cost:skolefritidsordning")
LINES = {"omsorg": ("Omsorgstjenestene", CARE), "skole": ("Grunnskole og SFO", SCHOOL)}
KEY = {"net_operating_result": "Netto driftsresultat", "free_reserve": "Disposisjonsfond", "net_loan_debt": "Netto lånegjeld"}
_NUMBER = re.compile(rf"\d+(?:{NBSP}\d{{3}})*(?:,\d+)?")


@dataclass(frozen=True)
class Figure:
    """A figure of the build: its value, the sentence this project's code writes of it, and SSB's table."""

    value: float
    statement: str
    table: str
    title: str


def number(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}".replace(",", NBSP).replace(".", ",").replace("-", "−")


class Figures:
    """The figures of a build that a brief may name, by kommune."""

    def __init__(self, population: Iterable[Mapping[str, Any]], key_figures: Iterable[Mapping[str, Any]], costs: Iterable[Mapping[str, Any]],
                 forecasts: Iterable[Mapping[str, Any]]) -> None:
        self.people = {(r["region_code"], r["group_id"].removeprefix("group:age:"), r["year"]): r["residents"]
                       for r in population if r["series"] in ("registered", "MMMM")}
        self.key: dict[tuple[str, str, str], Mapping[str, Any]] = {}
        for r in key_figures:
            self.key[(r["region_code"], r["figure"], r["year"])] = r
        self.net = {(r["region_code"], r["cost_id"]): r["net"] for r in costs}
        self.change = {(r["region_code"], r["cost_id"], r["year"]): r["net_change"] for r in forecasts if r["alternative"] == "MMMM"}

    def _residents(self, code: str, group: str, year: str) -> int:
        return self.people[(code, group, year)]

    def of(self, name: str, code: str) -> Figure | None:
        """The figure ``name`` of the kommune, or None when the build does not hold it."""
        try:
            return self._of(name.split(":"), code)
        except (KeyError, IndexError, TypeError, ZeroDivisionError):
            return None

    def _of(self, parts: list[str], code: str) -> Figure | None:
        def who(group: str) -> str:
            return "Innbyggere i alt" if group == "all" else "Innbyggere 80 år og eldre" if group == "80+" else f"Innbyggere {group.replace('-', '–')} år"

        people = ("14746", "SSBs framskriving, hovedalternativet, og registrerte innbyggere")
        kind = parts[0]
        if kind == "pop":
            value = self._residents(code, parts[1], parts[2])
            return Figure(value, f"{who(parts[1])} i {parts[2]}: {number(value)}.", *people)
        if kind == "diff":
            first, then = self._residents(code, parts[1], parts[2]), self._residents(code, parts[1], parts[3])
            return Figure(then - first, f"{who(parts[1])}: {number(first)} i {parts[2]} og {number(then)} i {parts[3]}, en endring på {number(then - first)}.", *people)
        if kind == "per80":
            working, old = self._residents(code, "19-66", parts[1]), self._residents(code, "80+", parts[1])
            return Figure(round(working / old, 1), f"Innbyggere 19–66 år for hver innbygger 80 år og eldre i {parts[1]}: {number(working / old, 1)} ({number(working)} delt på {number(old)}).", *people)
        if kind == "sum":
            codes = parts[3].split(",")
            value = sum(self._residents(k, parts[1], parts[2]) for k in codes)
            return Figure(value, f"{who(parts[1])} i {parts[2]}, {len(codes)} kommuner lagt sammen: {number(value)}.", *people)
        if kind in ("key", "land"):
            row = self.key[(code, parts[1], parts[2])]
            value = row["value"] if kind == "key" else row["country"]
            return Figure(value, f"{KEY[parts[1]]} i {parts[2]}{'' if kind == 'key' else ', landet'}: {number(value, 1)} prosent av brutto driftsinntekter.", "12143", "Nøkkeltall for kommunens økonomi")
        if kind in LINES and parts[1] == "add":
            label, lines = LINES[kind]
            net, change = sum(self.net[(code, line)] for line in lines), sum(self.change[(code, line, parts[2])] for line in lines)
            in_billions = f" ({number(change / 1e6, 1)} milliarder)" if abs(change) >= 1e6 else ""
            return Figure(change, f"{label}: {number(net / 1000, 1)} millioner kroner netto i dag. Med samme beløp per innbygger i aldersgruppen er endringen fram til {parts[2]} "
                                  f"{number(change / 1000, 1)} millioner kroner{in_billions}. Regnet ut av prosjektet, ikke en prognose.", "12367", "KOSTRA-regnskapet, ganget med SSBs framskriving (tabell 14746)")
        return None


def numbers_in(text: str) -> list[tuple[float, int]]:
    """Each number written in figures in ``text``, and how many decimals it is given with."""
    return [(float(m.group().replace(NBSP, "").replace(",", ".")), len(m.group().partition(",")[2])) for m in _NUMBER.finditer(text)]


def unsupported(text: str, statements: Iterable[str]) -> list[str]:
    """The numbers of ``text`` that stand in none of ``statements``, to the decimals ``text`` gives them with."""
    held = [value for s in statements for value, _ in numbers_in(s)]
    return [number(value, places) for value, places in numbers_in(text) if not any(abs(h - value) <= 0.5 * 10 ** -places + 1e-9 for h in held if places or h == value or h != int(h))]


def _statements(brief: Mapping[str, Any], national: Mapping[str, Any]) -> Iterator[tuple[str, str, list[str], str]]:
    """(where, kind, facts, text) for every statement of the brief. An alternative's three texts share its facts."""
    def one(where: str, s: Mapping[str, Any]) -> tuple[str, str, list[str], str]:
        return where, s["kind"], s["facts"], s["text"]

    yield one("headline", brief["headline"])
    for s in brief["summary"]:
        yield one("summary", s)
    for c in brief["changes"]:
        whole = {**national[c["national"]], **c} if "national" in c else c
        yield one("changes", whole["fact"])
        yield one("changes", whole["here"])
        yield "changes", "fakta", whole["fact"]["facts"], f"{whole['title']} {whole['when']}"
    for p in brief["patterns"]:
        yield one("patterns", p)
        yield "patterns", p["kind"], p["facts"], p["title"]
    for d in brief["decisions"]:
        yield one("decisions", d["why"])
        shared = sorted({f for part in (d["why"], *d["options"]) for f in part["facts"]})
        yield "decisions", "forslag", shared, d["title"]
        for o in d["options"]:
            yield "decisions", "forslag", o["facts"], " ".join((o["title"], o["gives"], o["costs"]))


def fact_ids(brief: Mapping[str, Any], national: Mapping[str, Any]) -> list[str]:
    """The facts the brief names, in the order a reader meets them."""
    return list(dict.fromkeys(f for _, _, facts, _ in _statements(brief, national) for f in facts))


def marking_faults(brief: Mapping[str, Any]) -> list[str]:
    """What is wrong with how a brief is marked. A fault here stops the build (AGENTS.md, rule 4)."""
    made, faults = brief.get("generated_by"), []
    if not isinstance(made, Mapping) or not all(isinstance(made.get(k), str) and made[k].strip() for k in ("model", "version")):
        faults.append("generated_by")
    if brief.get("review_status") != REVIEW_STATUS:
        faults.append("review_status")
    try:
        date.fromisoformat(brief["written_on"])
    except (KeyError, TypeError, ValueError):
        faults.append("written_on")
    return faults


def check(brief: Mapping[str, Any], shared: Mapping[str, Any], figures: Figures) -> tuple[dict[str, Any] | None, list[str]]:
    """``(row, [])`` for a brief that may be shown, or ``(None, reasons)``. It is taken whole or not at all."""
    outside, sources, national, code = shared["facts"], shared["sources"], shared["national"], brief["region_code"]
    if set(brief) != FIELDS:
        return None, ["brief_not_read"]   # a text in a field nothing checks would pass unread
    try:
        statements = list(_statements(brief, national))
    except (KeyError, TypeError):
        return None, ["brief_not_read"]
    reasons: list[str] = []
    facts: list[dict[str, Any]] = []
    said: dict[str, tuple[str, str]] = {}   # fact -> its sentence and where it comes from
    for name in fact_ids(brief, national):
        if name in outside:
            fact, source = outside[name], sources.get(outside[name]["source"])
            if not source or not all(source.get(k) for k in ("publisher", "title", "url", "read_on")) or not source["url"].startswith("https://"):
                reasons.append(f"source_not_named: {name}")
                continue
            said[name] = (fact["statement"], fact["source"])
            facts.append({"id": name, "statement": fact["statement"], "from": "source", **source})
            continue
        figure = figures.of(name, code)
        if figure is None:
            reasons.append(f"fact_not_held: {name}")
        elif brief["figures"].get(name) != figure.value:
            reasons.append(f"figure_changed: {name}")
        else:
            said[name] = (figure.statement, "ssb-" + figure.table)
            facts.append({"id": name, "statement": figure.statement, "from": "build", "publisher": "SSB", "title": f"Tabell {figure.table}: {figure.title}",
                          "url": STATBANK + figure.table, "read_on": None})
    for where, kind, names, text in statements:
        if kind not in KINDS:
            reasons.append(f"kind_not_known: {where}")
        if not names:
            reasons.append(f"rests_on_nothing: {where}")
        if set(names) <= set(said) and (loose := unsupported(text, [said[n][0] for n in names])):   # a fact that is not held is said above
            reasons.append(f"number_not_in_its_facts: {where}: {', '.join(loose)}")
    for p in brief["patterns"]:
        if len({said[n][1] for n in p["facts"] if n in said}) < 2:
            reasons.append("pattern_from_one_source")
    for d in brief["decisions"]:
        if len(d["options"]) < 2 or len({o["field"] for o in d["options"]}) < 2:
            reasons.append("decision_without_alternatives")
    changes = [{k: whole[k] for k in ("title", "when", "status", "until", "fact", "here")}
               for c in brief["changes"] for whole in [{**national[c["national"]], **c} if "national" in c else c]]
    if any(c["status"] not in STATUSES for c in changes):
        reasons.append("status_not_known")
    if any(numbers_in(text) for text in brief["unsure"] if not re.fullmatch(r"[^\d]*(?:(?:19|20)\d\d|\d{1,2}\. [a-zæøå]+)?(?:[^\d]*(?:(?:19|20)\d\d|\d{1,2}\. [a-zæøå]+))*[^\d]*", text)):
        reasons.append("number_without_a_fact: unsure")   # only a year or a date may stand there
    if reasons:
        return None, list(dict.fromkeys(reasons))
    made = {k: brief["generated_by"][k] for k in ("model", "version")}
    return {"region_code": code, "written_on": brief["written_on"], "generated_by": made, "review_status": REVIEW_STATUS, "mark": mark("summary", made, brief["written_on"]),
            "headline": brief["headline"], "summary": brief["summary"], "changes": changes, "patterns": brief["patterns"], "decisions": brief["decisions"],
            "unsure": brief["unsure"], "facts": facts}, []


def load(path: str | Path = BRIEFS) -> dict[str, Any]:
    return json.loads(Path(path).read_text("utf-8"))
