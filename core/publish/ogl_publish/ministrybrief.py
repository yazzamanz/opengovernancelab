"""The figures of a ministry that an AI summary of it may name (kind ``ministry_brief``, issue #634).

The summary goes through the same gate as a kommune's brief (``ogl_publish.kommunebrief``). It has one part more, ``ideas``: ways to use AI, digital
tools or simpler rules, each with what it gives, what it needs, and the facts it rests on. What Riksrevisjonen found is not a figure: a brief names it as an
outside fact, with the address of the recommendation it is read in.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import Any

from . import ssbexact
from .address import NAME
from .kommunebrief import NBSP, STATBANK, Figure, amount, number
from .ministry import LINES, MAIN, RIGHT, landing_of

KIND = "ministry_brief"
MORE = ("ideas",)
FEWEST_IDEAS = 2
OWN = NAME
BUDGET = "statsbudsjettet"   # a chapter and the sum of them all are one source
AHEAD = "14740"   # SSB's projection of the residents by age


def kroner(value: float) -> str:
    """The size of an amount in kroner."""
    return amount(value / 1000)


def signed(value: float) -> str:
    return ("−" if value < 0 else "") + kroner(value)


def in_words(value: float, unit: str) -> str:
    decimals = 1 if isinstance(value, float) and value != round(value) and abs(value) < 1000 else 0
    return number(value, decimals) + ("" if unit in ("personer", "prosent") else f"{NBSP}{unit}")


def whole(value: float, unit: str) -> str:
    """As ``in_words``, for a sentence that stands alone: the text of a brief writes the word "prosent" itself."""
    return in_words(value, unit) + (" prosent" if unit == "prosent" else "")


# A grade belongs to Riksrevisjonen's audit, never to a ministry (issue #709). A brief is on a ministry's page, so it says what was found and
# gives no grade: not in a grade's own words, not to the ministry, and not by calling a criticism the strongest. The model's words are not the
# source's, so a grade in them could be read as given to more than Riksrevisjonen graded.
_AS_GRADE = (
    re.compile(r"kritikkverdig|\bikk?j?e (?:er )?tilfredss?till", re.I),   # a grade's own words, whatever they are said of
    re.compile(r"departement(?:et|ene)\b[^.]{0,60}?\b(?:fikk|får|har fått)\s+(?:\w+\s+){0,2}?(?:kritikk(?:en)?\b|karakter(?:en)?\b)", re.I),
    re.compile(r"\b(?:kritikk|karakter)\w*\b[^.]*\bstrengeste\b|\bstrengeste\s+(?:kritikk|karakter)", re.I),
)


def rests_on(decision: Mapping[str, Any], brief: Mapping[str, Any]) -> list[list[str]]:
    """``[publisher, title, address]`` of each source the facts of a decision's why rest on, each once (issue #1312).

    The page links a suggestion to the first of these and to nothing else, never to another report of the same ministry. A source whose publisher the
    why names comes first, then the other outside sources, then the figures of the build. Empty when the why rests on no fact with an address.
    """
    facts = {f["id"]: f for f in brief.get("facts", [])}
    why = decision.get("why") or {}
    own = [facts[name] for name in why.get("facts", []) if name in facts and facts[name].get("url")]
    out: dict[str, list[str]] = {}
    for f in sorted(own, key=lambda f: (not (f.get("publisher") and f["publisher"] in why.get("text", "")), f["from"] == "build")):
        out.setdefault(f["url"], [f.get("publisher") or "", f.get("title") or f["statement"], f["url"]])
    return list(out.values())


def grounds(said: Mapping[str, Any] | None, brief: Mapping[str, Any]) -> list[list[Any]]:
    """``[statement, publisher, title, address]`` for each fact a sentence of the brief rests on, in the sentence's own order (issue #1367).

    The statement is the fact in words, with its figure. A claim such as "there will be fewer pupils" is then shown with how many and by whose count.
    """
    facts = {f["id"]: f for f in brief.get("facts", [])}
    held = [facts[name] for name in (said or {}).get("facts", []) if name in facts and facts[name].get("url")]
    return [[f["statement"].replace("\u00a0", " "), f.get("publisher") or "", f.get("title") or "", f["url"]] for f in held]


AUDITOR = "Riksrevisjonen"


def link_faults(brief: Mapping[str, Any]) -> list[str]:
    """The decisions whose link would not be the source they rest on: one with no source, or one whose why names Riksrevisjonen and does not rest on a report of it first."""
    faults = []
    for d in brief.get("decisions", []):
        sources = rests_on(d, brief)
        if not sources or (AUDITOR in (d.get("why") or {}).get("text", "") and sources[0][0] != AUDITOR):
            faults.append(d["title"])
    return faults


def _said(part: Any) -> Iterator[str]:
    if isinstance(part, str):
        yield part
    elif isinstance(part, (Mapping, list)):
        for value in (v for k, v in part.items() if k != "find") if isinstance(part, Mapping) else part:   # what a fact is looked up with is never shown (ogl_publish.factwords)
            yield from _said(value)


def grade_faults(brief: Mapping[str, Any]) -> list[str]:
    """The sentences of a brief that read as a grade of the ministry."""
    return list(dict.fromkeys(text for text in _said(brief) if any(pattern.search(text) for pattern in _AS_GRADE)))


_FACTOR = {line["id"]: line.get("factor", 1) for line in LINES}


def _parts(*found: Mapping[str, Any] | None) -> tuple[Mapping[str, Any], ...]:
    return tuple(p for p in found if p)


def age_group(line: Mapping[str, Any]) -> str:
    band = line["bands"][0]
    return "all" if (band["from"], band["to"]) == (0, None) else f"{band['from']}+" if band["to"] is None else f"{band['from']}-{band['to']}"


def at_ssb(line: Mapping[str, Any], year: str) -> dict[str, Any] | None:
    """The address of one year of a line at SSB, with the figure as SSB writes it: a line in millions of tonnes is in thousands there."""
    if line["kind"] == RIGHT:
        return ssbexact.residents("0", age_group(line), year, line["years"][year])
    quarters = "top%2841%29" in line["data_url"]   # SSB has the line by quarter, and the year is ours
    factor = _FACTOR.get(line["id"], 1)
    unit = "" if factor == 1 else " (SSB har tallet i tusen)" if factor > 1 else " (SSB har tallet i tusen tonn)"
    return ssbexact.as_asked(line["data_url"], f"{line['title']}, {year}{unit}", [f"{year}K{q}" for q in range(1, 5)] if quarters else [year], round(line["years"][year] / factor, 6))


class MinistryFigures:
    """The figures of ``ministry.landing_of`` by id, each with the sentence that says what it is a figure of."""

    def __init__(self, rows: Callable[[str], Iterable[Mapping[str, Any]] | None]) -> None:
        self.rows = rows
        self.pages: dict[str, dict[str, Any]] = {}

    def faults(self, brief: Mapping[str, Any]) -> list[str]:
        """What the gate refuses in a brief of a ministry beside what it refuses in every brief."""
        return [f"grade_told_of_ministry: {text[:80]}" for text in grade_faults(brief)]

    def of(self, name: str, ministry: str) -> Figure | None:
        """The figure ``name`` of the ministry, or None when the build does not hold it."""
        page = self.pages.setdefault(ministry, landing_of(self.rows, ministry))
        try:
            return self._of(name.split(":"), ministry, page)
        except (KeyError, IndexError, TypeError, ZeroDivisionError, StopIteration, ValueError):
            return None

    def _of(self, parts: list[str], ministry: str, page: Mapping[str, Any]) -> Figure | None:
        kind, budget = parts[0], page["budget"]
        if kind in ("budget", "chapter", "group"):
            year, before = budget["year"], budget["year_before"]
            if kind == "budget":
                row, what = budget, f"{ministry}, utgifter uten lån og kapital" + (" og uten overføringen til oljefondet" if budget["apart"]["oil_fund"]["now"] else "")
                source = ("sum", "Statsbudsjettet for departementet", OWN, f"#departementer/{ministry}/budsjett")
            elif kind == "chapter":
                row = next(c for c in budget["chapters"] if c["chapter"] == parts[1])
                what = f"Kapittel {int(row['chapter'])} {row['chapter_title']}"
                source = (row["chapter"], f"Statsbudsjettet {year}, vedtaket" if budget["adopted_by"] == "stortinget" else "Bevilgninger", "Stortinget" if budget["adopted_by"] == "stortinget" else "DFØ", row["url"])
            else:
                row = next(g for g in budget["groups"] if g["group"] == parts[1])
                what = f"{ministry}, {GROUP_WORDS[parts[1]]}"
                source = ("sum", "Statsbudsjettet for departementet", OWN, f"#departementer/{ministry}/budsjett")
            old, new, last = row["before"], row["now"], parts[-1]
            value, text = {"now": (new, kroner(new)), "before": (old, kroner(old)), "change": (new - old, kroner(new - old)),
                           "percent": (round(100 * (new - old) / old, 1), number(abs(100 * (new - old) / old), 1))}[last]
            return Figure(value, text, f"{what}: {kroner(old)} i vedtatt budsjett for {before} og {kroner(new)} for {year}, en endring på {signed(new - old)}.", source[0], source[1], publisher=source[2], url=source[3], given=False, origin=BUDGET)
        if kind == "staff":
            staff = page["staff"]
            years = staff["fte"]   # staff:now, or staff:change:2016
            before, last = parts[2] if parts[1] == "change" else min(years), max(years)
            value = {"now": years[last], "change": years[last] - years[before]}[parts[1]]
            return Figure(value, number(abs(value)), f"Avtalte årsverk i {ministry} med underliggende virksomheter: {number(years[before])} i {before} og {number(years[last])} i {last}.", staff["table"], "Ansatte i staten, etter enhet",
                          _parts(*(ssbexact.as_asked(staff["data_url"].replace("%2CAnsatte", ""), f"Avtalte årsverk, {y}", [y], years[y]) for y in dict.fromkeys((before, last) if parts[1] == "change" else (last,)))), given=parts[1] == "now")
        if kind == "line":
            line = next(r for r in page["lines"] if r["id"] == parts[1])
            now, unit, year = line["value"], line["unit"], line["year"]
            if parts[2] == "now":
                return self._line(line, now, in_words(now, unit), f"{line['title']}: {whole(now, unit)} i {year}.", (year,), given=not line["summed"])
            if parts[2] == "since":
                old = line["years"][parts[3]]
                return self._line(line, now - old, in_words(abs(now - old), unit), f"{line['title']}: {whole(old, unit)} i {parts[3]} og {whole(now, unit)} i {year}.", (parts[3], year))
            then = next(a["value"] for a in line["ahead"] if a["alternative"] == MAIN and a["year"] == parts[3])
            value, text = {"ahead": (then, in_words(then, unit)), "change": (then - now, in_words(abs(then - now), unit)), "percent": (round(100 * (then - now) / now), number(abs(100 * (then - now) / now)))}[parts[2]]
            said = f"{line['title']}: {whole(now, unit)} i {year} og {whole(then, unit)} i {parts[3]}"
            if line["kind"] == RIGHT:   # everyone of the age, so the figure ahead is SSB's own
                return Figure(value, text, f"{said}, etter SSBs hovedalternativ.", AHEAD, "Framskrevet folkemengde etter alder", _parts(at_ssb(line, year), ssbexact.national_ahead(age_group(line), parts[3], then)), given=False)
            return self._ours(line, ministry, value, text, f"{said}, hvis like stor del av hver aldersgruppe bruker tjenesten som i dag. Regnet ut av prosjektet, ikke en prognose.")
        if kind == "cost":
            line = next(r for r in page["lines"] if r["id"] == parts[1])
            cost = line["cost"]
            if parts[2] == "each":
                return self._ours(line, ministry, cost["each"], f"{number(cost['each'])}{NBSP}kroner", f"{line['title']}: kapittel {int(cost['chapter'])} for {cost['year']} delt på antallet i {line['year']} gir {number(cost['each'])} kroner for hver.")
            change = next(a["change"] for a in cost["ahead"] if a["alternative"] == MAIN and a["year"] == parts[2])
            return self._ours(line, ministry, change, kroner(change), f"{line['title']}: med samme beløp for hver som i budsjettet for {cost['year']}, gir alder alene en endring på {signed(change)} fram til {parts[2]}. Regnet ut av prosjektet, ikke en prognose.")
        return None

    def _line(self, line: Mapping[str, Any], value: float, text: str, statement: str, years: tuple[str, ...], given: bool = False) -> Figure:
        return Figure(value, text, statement, line["table"], line["title"], _parts(*(at_ssb(line, y) for y in years)), given=given)

    def _ours(self, line: Mapping[str, Any], ministry: str, value: float, text: str, statement: str) -> Figure:
        """A figure no source gives: our arithmetic, named as ours and shown on the ministry's own page with what it is made of."""
        return Figure(value, text, statement, line["table"], f"Regnestykke: {line['title']}", publisher=OWN, url=f"#departementer/{ministry}/brukere", calculated=True, given=False,
                      origin=STATBANK + line["table"])   # arithmetic on a table is no second source


GROUP_WORDS = {"operations": "drift", "investment": "investeringer", "transfers_within_state": "overføringer til andre statlige regnskaper", "transfers_to_kommuner": "overføringer til kommuner og fylkeskommuner",
               "transfers_to_others": "overføringer til andre, for eksempel personer, helseforetak og organisasjoner"}
