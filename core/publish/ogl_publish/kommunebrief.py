"""The gate in front of a kommune's brief: a summary a model wrote of what is going on in one kommune (issue #160).

A brief says what is going on, what is changing, patterns across sources, decisions with alternatives, and what is not
known. No model is called here or on the portal: a brief is one line of kind ``kommune_brief`` in the file of drafts that
a build is given with ``--model-drafts``, written earlier, and it reaches the build only through this module.
``ogl_publish.modeltext`` is the same kind of gate for text that rests on law; a brief rests on figures and on what public
bodies have published, so what is checked is another thing.

**What a brief must keep to**, or it is left out whole:

1. Every statement says what it is: ``fakta`` (a source says it), ``analyse`` (the model reads it out of the facts) or
   ``forslag`` (the model proposes it). An alternative under a decision is always a proposal.
2. Every statement names the facts it rests on, and each is one of two kinds: a figure this build holds
   (``pop:80+:2040``), or an outside fact with a publisher, a title, an address and the day it was read.
3. The brief holds no figure. Where one belongs, the text has the figure's id in braces (``{pop:80+:2040}``), the statement
   names it among its facts, and the build writes what SSB says. Digits may stand only in a year, a date, the number of an
   NOU and an age. What an outside source gives in figures is told in words, with the source beside it.
4. The figures of the build are the ones the model read: the brief carries a fingerprint of them. When SSB's figures change,
   an analysis may no longer follow, so the brief goes out until it is read and written again.
5. A pattern rests on at least two sources, and a decision has at least two alternatives, from different fields.
6. In the summary of a kommune, of the country and of a ministry, every outside fact has its proof (``ogl_publish.factwords``): the source's own words, or the
   address of exactly its figures at SSB, or a plain reason why there is none. A fact with none of them stops the build (issues #669 and #1050).

**What the gate cannot see.** Whether an outside page says what the fact says it does, whether an analysis follows from its
facts, whether a word ("dobles") fits the figures, and whether a proposal is wise. Text that passes is still unreviewed,
and says so.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from . import factwords, ssbexact
from .decisionsheet import _is_day, are_passages
from .modeltext import REVIEW_STATUS, mark

KIND = "kommune_brief"
GIVEN_BY_SSB = ("pop", "key", "land")  # the first word of the ids of figures SSB prints; every other figure of a brief is worked out from them
KINDS = ("fakta", "analyse", "forslag")
STATUSES = ("vedtatt", "på høring", "foreslått", "pågår", "ventet", "uavklart")
FIELDS = {"id", "kind", "region_code", "written_on", "generated_by", "review_status", "headline", "summary", "changes", "patterns", "decisions", "unsure",
          "facts", "sources", "figures_sha256"}
UNREAD = "council_unread"   # only on a kommune's brief, and only when the council's own decision on the budget could not be read (issue #635)
NOT_TEXT = FIELDS - {"headline", "summary", "changes", "patterns", "decisions", "unsure"} | {"facts", "until", "ministry", "edited_on", UNREAD}   # ids, dates and marks
NBSP = "\u00a0"
STATBANK = "https://www.ssb.no/statbank/table/"
CARE = ("cost:omsorg-aktivisering", "cost:omsorg-hjemme", "cost:omsorg-institusjon")
SCHOOL = ("cost:grunnskole", "cost:skolefritidsordning")
LINES = {"omsorg": ("Omsorgstjenestene", CARE), "skole": ("Grunnskole og SFO", SCHOOL)}
KEY = {"net_operating_result": "Netto driftsresultat", "free_reserve": "Disposisjonsfond", "net_loan_debt": "Netto lånegjeld",
       "uncovered_overspending": "Merforbruk som ikke er dekket inn (under null når det finnes)", "net_interest": "Netto renter"}
_PLACE = re.compile(r"\{([^{}]*)\}")
_MONTH = "januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember"
_UNIT = "kr|kroner|millioner|milliarder|prosent|promille|innbyggere|personer|ansatte|barn|plasser"
# The only digits a text may hold: a date, the number of an NOU, an age and a year.
_ALLOWED = re.compile(rf"\b\d{{1,2}}\. (?:{_MONTH})\b|\bNOU (?:19|20)\d\d: \d+\b|\b(?:over|under) \d{{1,2}} år\b|\b\d{{1,2}} til \d{{1,2}} år\b|\b\d{{1,2}} år og eldre\b"
                      rf"|(?<![\d,.{NBSP}])(?:19|20)\d\d(?![\d%{NBSP}]|,\d| ?%| (?:{_UNIT})\b)")



def document_of(url: str) -> str:
    """The document an address leads to, without the place in it. Two chapters of one budget are one source, whatever they are called."""
    return url.split("#")[0].rstrip("/")


@dataclass(frozen=True)
class Figure:
    """A figure of the build: its value, how it is written inside a text, the sentence this project's code writes of it, and SSB's table."""

    value: float
    text: str
    statement: str
    table: str
    title: str
    exact: tuple[Mapping[str, Any], ...] = ()  # the addresses of exactly these figures at SSB (ssbexact)
    publisher: str = "SSB"
    url: str | None = None   # the address of what is not a table of SSB's (ogl_publish.countrybrief)
    calculated: bool = False   # this project's own arithmetic on the years ahead: no source says it, so no statement may call it a fact (ogl_publish.ministrybrief)
    given: bool | None = None  # whether the source prints this very figure; None where the id says it (GIVEN_BY_SSB)
    origin: str | None = None  # the document the figure comes from, where the address is another: two figures of one budget are one source

    @property
    def source(self) -> dict[str, str]:
        if self.url:
            return {"publisher": self.publisher, "title": self.title, "url": self.url}
        return {"publisher": self.publisher, "title": f"Tabell {self.table}: {self.title}", "url": STATBANK + self.table}


def number(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}".replace(",", NBSP).replace(".", ",").replace("-", "−")


def amount(thousands: float) -> str:
    """The size of a change in money, given in thousands of kroner. The text says whether it is more or less."""
    size = abs(thousands)
    return f"{number(size / 1e6, 1)}{NBSP}milliarder kroner" if size >= 1e6 else f"{number(size / 1000)}{NBSP}millioner kroner"


def money(thousands: float) -> str:
    """An amount given in thousands of kroner, written as the portal's own pages write it: 57 mill. kr, 39,5 mill. kr."""
    return f"{number(thousands / 1000, 1).removesuffix(',0')} mill. kr"


class Figures:
    """The figures of a build that a brief may name, by kommune."""

    def __init__(self, population: Iterable[Mapping[str, Any]], key_figures: Iterable[Mapping[str, Any]], costs: Iterable[Mapping[str, Any]],
                 forecasts: Iterable[Mapping[str, Any]], lines: Iterable[Mapping[str, Any]] = ()) -> None:
        self.people, self.series = {}, {}
        for r in population:
            if r["series"] in ("registered", "MMMM"):
                at = (r["region_code"], r["group_id"].removeprefix("group:age:"), r["year"])
                self.people[at], self.series[at] = r["residents"], r["series"]
        costs, forecasts = list(costs), list(forecasts)
        self.lines = {r["id"]: r for r in lines}   # the lines of cost: which functions, which age group, which year
        self.of_line = {(r["region_code"], r["cost_id"]): r for r in costs}
        self.ahead = {(r["region_code"], r["cost_id"], r["year"]): r for r in forecasts if r["alternative"] == "MMMM"}
        self.key: dict[tuple[str, str, str], Mapping[str, Any]] = {}
        for r in key_figures:
            self.key[(r["region_code"], r["figure"], r["year"])] = r
        self.names = {r["region_code"]: r["region_name"] for r in costs}
        self.net = {(r["region_code"], r["cost_id"]): r["net"] for r in costs}
        self.change = {(r["region_code"], r["cost_id"], r["year"]): r["net_change"] for r in forecasts if r["alternative"] == "MMMM"}

    def _residents(self, code: str, group: str, year: str) -> int:
        return self.people[(code, group, year)]

    def _expected(self, code: str, group: str, year: str) -> str:
        """The words that tell a figure of the years ahead from one that is counted: a projection is not what will happen."""
        return "" if self.series[(code, group, year)] == "registered" else ", etter SSBs framskriving"

    def _at_ssb(self, code: str, group: str, *years: str) -> tuple[Mapping[str, Any], ...]:
        found = (ssbexact.residents(code, group, year, self.people[(code, group, year)], None if self.series[(code, group, year)] == "registered" else "MMMM") for year in years)
        return tuple(p for p in found if p)

    def _sum_at_ssb(self, code: str, ids: Iterable[str], year: str) -> tuple[Mapping[str, Any], ...]:
        """What was spent on the lines, on how many residents, and how many there will be: the parts of a sum of ours."""
        ids = [i for i in ids if i in self.lines]
        if not ids:
            return ()
        parts = [p for i in ids for p in ssbexact.parts_of("service_area_forecast_kommune", "net_change", self.ahead[(code, i, year)], self.lines[i], self.of_line[(code, i)])]
        spent = ssbexact.spending(code, [f for i in ids for f in self.lines[i]["functions"]], "net", self.lines[ids[0]]["year"], sum(self.net[(code, i)] for i in ids))
        return tuple({p["url"]: p for p in ([spent] if spent else []) + [p for p in parts if "/" + ssbexact.ACCOUNTS + "/" not in p["url"]]}.values())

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
            return Figure(value, number(value), f"{who(parts[1])} i {parts[2]}{self._expected(code, parts[1], parts[2])}: {number(value)}.", *people, self._at_ssb(code, parts[1], parts[2]))
        if kind == "diff":
            first, then = self._residents(code, parts[1], parts[2]), self._residents(code, parts[1], parts[3])
            return Figure(then - first, number(abs(then - first)), f"{who(parts[1])}: {number(first)} i {parts[2]} og {number(then)} i {parts[3]}{self._expected(code, parts[1], parts[3])}, en endring på {number(then - first)}.", *people, self._at_ssb(code, parts[1], parts[2], parts[3]))
        if kind == "per80":
            working, old = self._residents(code, "19-66", parts[1]), self._residents(code, "80+", parts[1])
            return Figure(round(working / old, 1), number(working / old, 1), f"Innbyggere 19–66 år for hver innbygger 80 år og eldre i {parts[1]}{self._expected(code, '80+', parts[1])}: {number(working / old, 1)} ({number(working)} delt på {number(old)}).", *people, self._at_ssb(code, "19-66", parts[1]) + self._at_ssb(code, "80+", parts[1]))
        if kind == "sum":
            codes = parts[3].split(",")
            value = sum(self._residents(k, parts[1], parts[2]) for k in codes)
            names = [self.names[k] for k in codes]   # which kommuner, so that a reader can add them up from the source
            return Figure(value, number(value), f"{who(parts[1])} i {parts[2]}, {', '.join(names[:-1])} og {names[-1]} lagt sammen{self._expected(codes[0], parts[1], parts[2])}: {number(value)}.", *people,
                          tuple({**p, "label": f"{self.names[k]}: {p['label'][0].lower()}{p['label'][1:]}"} for k in codes for p in self._at_ssb(k, parts[1], parts[2])))
        if kind in ("key", "land"):
            row = self.key[(code, parts[1], parts[2])]
            value = row["value"] if kind == "key" else row["country"]
            region = (row.get("number_then") or code) if kind == "key" else ssbexact.COUNTRY_OF_KOMMUNER   # SSB keeps the years before a new number under the old one
            return Figure(value, number(value, 1), f"{KEY[parts[1]]} i {parts[2]}{'' if kind == 'key' else ', landet'}: {number(value, 1)} prosent av brutto driftsinntekter.", "12143", "Nøkkeltall for kommunens økonomi",
                          tuple(p for p in [ssbexact.key_figure(region, parts[1], parts[2], value)] if p))
        if kind in LINES and parts[1] == "add":
            label, lines = LINES[kind]
            net, change = sum(self.net[(code, line)] for line in lines), sum(self.change[(code, line, parts[2])] for line in lines)
            in_billions = f" ({number(change / 1e6, 1)} milliarder)" if abs(change) >= 1e6 else ""
            return Figure(change, amount(change), f"{label}: {money(net)} netto i dag. Med samme beløp per innbygger i aldersgruppen er endringen "
                                  f"{money(change)}{in_billions} fram til {parts[2]}. Regnet ut av prosjektet, ikke en prognose.", "12367", "KOSTRA-regnskapet, ganget med SSBs framskriving (tabell 14746)",
                          self._sum_at_ssb(code, lines, parts[2]))
        return None


def loose_digits(text: str) -> list[str]:
    """The digits of ``text`` that are neither a figure's place nor a year, a date, the number of an NOU or an age."""
    return re.findall(r"\d[\d,.]*", _ALLOWED.sub(" ", _PLACE.sub(" ", text)))


def fingerprint(values: Mapping[str, float]) -> str:
    """One hash of the figures a brief rests on, so the file can say which ones were read without holding any of them.

    A whole float is the same figure as the integer: SSB gives 7, and the database's ``real`` column gives it back as 7.0. Each is
    written as the build holds it: a whole number as 7, but ``per80``, a quotient the build works out to one decimal, as 12.0.
    A ``per80`` with no value raises ``ValueError``: there is no figure for the text to have been read against."""
    if missing := sorted(name for name, v in values.items() if name.startswith("per80:") and v is None):
        raise ValueError(f"no value for {', '.join(missing)}: a figure that is missing cannot be fingerprinted")
    plain = {name: float(v) if name.startswith("per80:") else int(v) if isinstance(v, float) and v.is_integer() else v for name, v in values.items()}
    return hashlib.sha256("\n".join(f"{name}={plain[name]!r}" for name in sorted(plain)).encode()).hexdigest()


def _is_basis(told: Any) -> bool:
    """What was read in the place of the council's decision: a document in words and its day, or ``read`` null when no budget could be read at all."""
    if not isinstance(told, Mapping) or set(told) != {"read", "dated"}:
        return False
    read, dated = told["read"], told["dated"]
    return dated is None if read is None else isinstance(read, str) and 10 <= len(read.strip()) <= 160 and not loose_digits(read) and (dated is None or _is_day(dated))


def _texts(part: Any) -> Iterator[str]:
    """Every string of the brief that a reader may meet."""
    if isinstance(part, str):
        yield part
    elif isinstance(part, Mapping):
        for key, value in part.items():
            if key not in NOT_TEXT:
                yield from _texts(value)
    elif isinstance(part, list):
        for value in part:
            yield from _texts(value)


def _statements(brief: Mapping[str, Any]) -> Iterator[tuple[str, str, list[str], str]]:
    """(where, kind, facts, text) for every statement of the brief. A text without facts of its own shares those beside it."""
    def one(where: str, s: Mapping[str, Any]) -> tuple[str, str, list[str], str]:
        return where, s["kind"], s["facts"], s["text"]

    yield one("headline", brief["headline"])
    for s in brief["summary"]:
        yield one("summary", s)
    for c in brief["changes"]:
        yield one("changes", c["fact"])
        yield one("changes", c["here"])
        yield "changes", "fakta", c["fact"]["facts"], f"{c['title']} {c['when']}"
    for p in brief["patterns"]:
        yield one("patterns", p)
        yield "patterns", p["kind"], p["facts"], p["title"]
    for d in brief["decisions"]:
        yield one("decisions", d["why"])
        shared = sorted({f for part in (d["why"], *d["options"]) for f in part["facts"]})
        yield "decisions", "forslag", shared, f"{d['title']} {d['when']}"
        for o in d["options"]:
            yield "decisions", "forslag", o["facts"], " ".join((o["field"], o["title"], o["gives"], o["costs"]))
    for i in brief.get("ideas", ()):   # only a ministry's brief has them (ogl_publish.ministrybrief)
        yield "ideas", "forslag", i["facts"], " ".join((i["title"], i["what"], i["gives"], i["needs"]))


def fact_ids(brief: Mapping[str, Any]) -> list[str]:
    """The facts the brief names, in the order a reader meets them."""
    return list(dict.fromkeys(f for _, _, facts, _ in _statements(brief) for f in facts))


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
    if "edited_on" in brief:   # some of the text was changed after it was written (issues #709 and #841); a text written again has a new written_on in its place
        try:
            if date.fromisoformat(brief["edited_on"]) <= date.fromisoformat(brief["written_on"]):
                faults.append("edited_on")
        except (KeyError, TypeError, ValueError):
            faults.append("edited_on")
    return faults


_DECIDED = re.compile(r"(?:\b|budsjett)ved(?:tatt|tak|tok|teke|tekne)\w*", re.I)
_NOT_DECIDED = re.compile(r"forsl[aå]g|framlegg|innstilling|\binnst\b|tilråding|formannskap|kommunedirektør|rådm[aåe]nn|(?:til|for|før) vedtak|vedtak skjer|forventet vedtak|vedtak(?:es|ast)\b|(?:vert|blir) ved(?:teke|tatt)", re.I)
_BUDGET_YEAR = re.compile(r"budsjett\w*(?: for)? (20\d\d)", re.I)
_PLAN_FROM = re.compile(r"(?:økonomiplan|økonomi- og handlingsplan|handlingsprogram)\w*(?: for)? (20\d\d)\s*[-–]", re.I)   # asked only where no budget year stands: a plan can begin the year after its budget
_MINUTES = re.compile(r"(?:protokoll|møtebok)\b.*(?:kommunestyr|bystyr|heradsstyr).*(?:oktober |november |desember |\b\d\d?\.\s?1[0-2]\.\s?)(20\d\d)", re.I)


def names_council_decision(title: str, written_on: str) -> bool:
    """True when a source's title says that it is the kommunestyre's own decision on the budget that is next, or the one in force.

    The budget for a year is decided in the last months of the year before, so a text written from November on is about next year's.
    The minutes of a council's meeting in those months count too. The title is all the build has; that the document says so is for
    the reader of the draft to check."""
    day = date.fromisoformat(written_on)
    year = day.year + (day.month >= 11)
    if (minutes := _MINUTES.search(title)) and int(minutes[1]) == year - 1:
        return True
    return str(year) in (_BUDGET_YEAR.findall(title) or _PLAN_FROM.findall(title)) and bool(_DECIDED.search(title)) and not _NOT_DECIDED.search(title)


def proof_faults(brief: Mapping[str, Any]) -> list[str]:
    """The outside facts of a draft that show no proof and do not say why. A fault here stops the build (issue #669)."""
    facts = brief.get("facts")
    return [f"{fault}: {name}" for name, fact in facts.items() for fault in (factwords.faults(fact) if isinstance(fact, Mapping) else ["fact_without_proof"])] if isinstance(facts, Mapping) else []


def check(brief: Mapping[str, Any], figures: Any, key: str = "region_code", more: tuple[str, ...] = (), words: factwords.Words | None = None) -> tuple[dict[str, Any] | None, list[str]]:
    """``(row, [])`` for a brief that may be shown, or ``(None, reasons)``. It is taken whole or not at all.

    ``key`` is the field that says whom the brief is for (a kommune here, a role in ``ogl_publish.rolebrief``, a ministry in
    ``ogl_publish.ministrybrief``), and ``more`` the parts this kind has beside the common ones. ``words`` finds the source's
    words for a fact that says where they stand (``find``); without it such a fact is shown with no proof."""
    if set(brief) - ({UNREAD} if brief.get("kind") == KIND else set()) - {"edited_on"} != FIELDS - {"region_code"} | {key, *more} or not isinstance(brief["facts"], Mapping):
        return None, ["brief_not_read"]   # a text in a field nothing checks would pass unread
    try:
        return _check(brief, figures, key, more, words or factwords.Words())
    except (AttributeError, KeyError, TypeError):
        return None, ["brief_not_read"]


def _check(brief: Mapping[str, Any], figures: Any, key: str, more: tuple[str, ...], words: factwords.Words) -> tuple[dict[str, Any] | None, list[str]]:
    outside, sources, code = brief["facts"], brief["sources"], brief[key]
    statements = list(_statements(brief))
    reasons: list[str] = []
    facts: list[dict[str, Any]] = []
    comes_from: dict[str, str] = {}
    read: dict[str, Figure] = {}
    for name in fact_ids(brief):
        if name in outside:
            fact, source = outside[name], sources.get(outside[name]["source"])
            if not source or not all(source.get(k) for k in ("publisher", "title", "url", "read_on")) or not source["url"].startswith("https://"):
                reasons.append(f"source_not_named: {name}")
                continue
            if loose := loose_digits(fact["statement"]):
                reasons.append(f"figure_typed_in: {name}: {', '.join(loose)}")
            if _PLACE.search(fact["statement"]):
                reasons.append(f"figure_not_among_its_facts: {name}")
            # A fact may lead to its own chapter, but only of the document its source names, and says itself which day it was read.
            if document_of(str(fact.get("url", source["url"]))) != document_of(source["url"]) or not _is_day(fact.get("read_on", source["read_on"])):
                reasons.append(f"source_not_named: {name}")
            if not are_passages(fact.get("passages", [])):
                reasons.append(f"passage_not_whole: {name}")
            if "ssb" in fact and not ssbexact.is_look(fact["ssb"], str(fact.get("url", source["url"])), code):
                reasons.append(f"figures_not_named: {name}")
                continue
            comes_from[name] = document_of(source["url"])
            if "find" in fact and (factwords.faults(fact) or words.moved_law(fact)):
                reasons.append(f"{'place_not_read' if factwords.faults(fact) else 'law_in_another_state'}: {name}")
            seen = words.of(fact, str(fact.get("url", source["url"])), code, source) if factwords.faults(fact) == [] and "find" in fact else {"passages": list(fact.get("passages", [])), "no_proof": fact.get("no_proof"), "also": [], "places": [], "audit": []}
            proof = "words" if seen["passages"] else "ssb" if "ssb" in fact else None
            facts.append({"id": name, "statement": fact["statement"], "from": "source", **{k: source[k] for k in ("publisher", "title", "url", "read_on")}, **{k: fact[k] for k in ("url", "read_on") if k in fact}, "exact": [ssbexact.looked_at(fact["ssb"], str(fact.get("url", source["url"])))] if "ssb" in fact else [], "worked_out": False, "proof": proof, **seen, **({"asked_on": fact["asked_on"]} if "asked_on" in fact else {})})
            continue
        figure = figures.of(name, code)
        if figure is None:
            reasons.append(f"fact_not_held: {name}")
            continue
        read[name], comes_from[name] = figure, figure.origin or (figure.source["url"] if not figure.url else f"{figure.publisher}-{figure.table}".lower())
        ours = not figure.given if figure.given is not None else name.split(":")[0] not in GIVEN_BY_SSB or any(p["rows"] > 1 for p in figure.exact)
        facts.append({"id": name, "statement": figure.statement, "from": "build", **figure.source, "read_on": None, "exact": list(figure.exact), "passages": [], "worked_out": ours,
                      "proof": "worked_out" if ours else "ssb" if figure.exact else None, "no_proof": None, "also": [], "places": [],
                      **({"calculated": True} if figure.calculated else {})})
    reasons += getattr(figures, "faults", lambda _: [])(brief)   # what one kind of brief may not say (ogl_publish.ministrybrief)
    for where, kind, names, text in statements:
        if kind not in KINDS:
            reasons.append(f"kind_not_known: {where}")
        if not names:
            reasons.append(f"rests_on_nothing: {where}")
        if kind == "fakta" and (ours := [n for n in names if n in read and read[n].calculated]):
            reasons.append(f"arithmetic_called_a_fact: {where}: {', '.join(ours)}")
        if strange := [n for n in _PLACE.findall(text) if n not in names or n in outside]:
            reasons.append(f"figure_not_among_its_facts: {where}: {', '.join(strange)}")
    reasons += [f"figure_not_among_its_facts: unsure: {n}" for text in brief["unsure"] for n in _PLACE.findall(text)]
    reasons += [f"figure_typed_in: {', '.join(loose)}: {text[:60]}" for text in _texts(brief) if (loose := loose_digits(text))]
    as_read = getattr(figures, "as_read", lambda _, value: value)   # the country's own counts are held to their first digits (ogl_publish.countrybrief)
    if not any(r.startswith("fact_not_held") for r in reasons) and (now := fingerprint({n: as_read(n, f.value) for n, f in read.items()})) != brief["figures_sha256"]:
        reasons.append(f"figures_changed: {now}")
    for p in brief["patterns"]:
        if len({comes_from[n] for n in p["facts"] if n in comes_from}) < 2:
            reasons.append("pattern_from_one_source")
    for d in brief["decisions"]:
        if len(d["options"]) < 2 or len({o["field"] for o in d["options"]}) < 2:
            reasons.append("decision_without_alternatives")
    if brief.get(UNREAD) is not None and not _is_basis(brief[UNREAD]):
        reasons.append("council_unread_not_told")
    if brief["kind"] == KIND and brief.get(UNREAD) is None and not any(names_council_decision(s["title"], brief["written_on"]) for s in sources.values()):
        reasons.append("council_decision_not_named")   # an old plan or a proposal would stand as the kommune's budget (issue #779)
    if any(c["status"] not in STATUSES for c in brief["changes"]):
        reasons.append("status_not_known")
    if reasons:
        return None, list(dict.fromkeys(reasons))

    def filled(part: Any) -> Any:
        if isinstance(part, str):
            return _PLACE.sub(lambda m: read[m.group(1)].text, part)
        if isinstance(part, Mapping):
            return {k: filled(v) for k, v in part.items()}
        return [filled(v) for v in part] if isinstance(part, list) else part

    made = {k: brief["generated_by"][k] for k in ("model", "version")}
    changes = [{k: c.get(k) for k in ("title", "when", "status", "until", "fact", "here")} for c in brief["changes"]]
    return {key: code, "written_on": brief["written_on"], "generated_by": made, "review_status": REVIEW_STATUS, "mark": mark("summary", made, brief["written_on"], brief.get("edited_on")),
            "edited_on": brief.get("edited_on"), **{k: filled(brief[k]) for k in ("headline", "summary")}, "changes": filled(changes), **{k: filled(brief[k]) for k in ("patterns", "decisions", "unsure", *more)},
            "facts": facts, **({UNREAD: brief.get(UNREAD)} if brief["kind"] == KIND else {})}, []
