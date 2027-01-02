"""A kommune's own figures on a topic, beside kommuner of its size (issue #753).

A member of a kommunestyre chooses a kommune, a topic or both. This step puts SSB's key figures (``ogl_ontology.groups.topics``) on the
topics, and works out where each kommune stands among the kommuner in the same group of size.

**A place is not a mark.** ``lowest`` says that the figure is lower than in nine of ten kommuner of the size, and nothing about whether that
is good: few children in special education can be good teaching or children who do not get what they need. No kommune is ranked, and no
figure is added to another.

**The groups of size are this project's own** (``country.SIZES``). The limits are the figures nine of ten, three of four and half of the
kommuner in the group are above. A group with fewer than ``FEWEST_TO_COMPARE`` figures has no limits.

**A figure that cannot be right** (above 100 per cent of the children, or below zero) is kept as SSB has it, marked ``doubtful``, and is in no
limit. A zero where a zero cannot be is treated as a figure that was not given.

**What this project works out itself** is marked ``own_arithmetic``: net operating expenditure per resident on the topic's KOSTRA functions, and
the counts SSB does not divide by residents, and the shares of one figure in another (``share_of``). SSB's own key figures are written down as they are.

**The years before a kommune got a new number** are SSB's figures under the old one, where only the number changed: ``numbers_then`` names it. A
kommune that came of a split has none for those years (issue #891).

**A figure SSB gives by quarter** (sick leave, table 12451) is shown as the average of four quarters, worked out here and marked
``own_arithmetic``: the figure for ``year`` is of the last four quarters SSB has, and each year before it of the four quarters that end in the same
quarter that year. ``quarters`` names SSB's four quarters for ``year`` and ``period`` says them in words. A kommune without a figure for one of
the four has no average, never one of three (issue #1525).
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from statistics import quantiles
from typing import Any

from ogl_ontology.groups.topics import load_figures, load_topics

from ..build import Build
from ..country import SIZES, size_of
from ..tables import Column, Table
from .servicecosts import COSTS, WHOLE, _lines

FEWEST_TO_COMPARE = 10
PLACES = ("lowest", "low", "middle", "high", "highest")
LIMITS = ("tenth", "quarter", "median", "three_quarters", "nine_tenths")
SPENT = "brukt-"   # the id of what is spent on a topic per resident
FEES = ("vann-og-avfall",)   # paid by those who use it: the net figure says nothing of what the service costs
QUARTER = re.compile(r"^\d{4}K[1-4]$")   # SSB's code for a quarter: 2026K3
YEARS = 5

TOPIC = Table(
    name="topic", sources=("law_graph",),
    description="A topic a reader can choose. This project's own division of KOSTRA functions and laws.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("ordinal", "integer", nullable=False), Column("label", nullable=False), Column("covers", nullable=False, description="what is in the topic, in our words"),
        Column("functions", "json", nullable=False, description="the KOSTRA functions counted under it"),
        Column("laws", "json", nullable=False, description="the laws set beside it, those that are in this build; the choice is this project's"),
        Column("service_area_id", description="the service area with the same name on the kommune's page, where there is one"),
    ))
TOPIC_FIGURE = Table(
    name="topic_figure", sources=(COSTS,),
    description="One key figure of a topic: what it is, where SSB has it, and the figure for the whole country.",
    key=("id",), indexes=(("topic_id", "id"),),
    columns=(
        Column("id", nullable=False), Column("ordinal", "integer", nullable=False), Column("topic_id", nullable=False), Column("label", nullable=False, description="our words for the figure"),
        Column("unit", nullable=False), Column("decimals", "integer", nullable=False),
        Column("table_number", nullable=False, description="the number of SSB's table"), Column("contents_code", nullable=False, description="SSB's code for the figure, or for what it is worked out from; two with a comma between where one is divided by the other"),
        Column("choice", "json", nullable=False, description="`VARIABLE=value,value` for each variable the table has of its own: the rows the figure is made of"),
        Column("own_arithmetic", "boolean", nullable=False, description="whether this project worked the figure out from SSB's"),
        Column("divided_by", description="residents, or whole where the figure is one of SSB's figures as a percentage of another; empty when it is SSB's own"),
        Column("year", nullable=False, description="the latest year most kommuner have a figure for"), Column("country", "real", description="the figure for the whole country that year; empty when there is none"),
        Column("country_years", "json", nullable=False, description="year to figure for the whole country, as far back as the figure of a kommune goes"),
        Column("kommuner", "integer", nullable=False, description="how many kommuner have a figure that year, the doubtful ones not counted"),
        Column("table_updated", description="when SSB last changed the table"),
        Column("quarters", "json", nullable=False, description="SSB's four quarters the figure for `year` is the average of, such as 2025K4 to 2026K3; empty for a figure of a whole year"),
        Column("period", description="the same four quarters in words; empty for a figure of a whole year"),
    ))
TOPIC_FIGURE_SIZE = Table(
    name="topic_figure_size", sources=(COSTS,),
    description="The figures of the kommuner in one group of size: the values a tenth, a quarter, half, three quarters and nine tenths of them are at or below.",
    key=("figure_id", "size"),
    columns=(Column("figure_id", nullable=False), Column("size", "integer", nullable=False, description="the group's place in country.SIZES"), Column("kommuner", "integer", nullable=False),
             *(Column(limit, "real", description="empty when fewer than ten kommuner have a figure") for limit in LIMITS)))
TOPIC_FIGURE_KOMMUNE = Table(
    name="topic_figure_kommune", sources=(COSTS,),
    description="The same figure for one kommune, five years where SSB has them, and where it stands among kommuner of its size.",
    key=("figure_id", "region_code"), indexes=(("region_code", "figure_id"),),
    columns=(
        Column("figure_id", nullable=False), Column("topic_id", nullable=False), Column("region_code", nullable=False), Column("region_name", nullable=False),
        Column("value", "real", description="the figure for the year in topic_figure; empty when SSB has none"),
        Column("doubtful", "boolean", nullable=False, description="the figure cannot be right, and is not compared"),
        Column("place", description="lowest, low, middle, high or highest among kommuner of its size; no judgement"),
        Column("place_before", description="the same for the year before"),
        Column("years", "json", nullable=False, description="year to figure, as SSB has them"),
        Column("numbers_then", "json", nullable=False, description="year to the kommune's old number, for the years SSB has the figure under that; empty when all are under today's number. For a figure by quarter the key is the quarter, such as 2023K4"),
    ))
TABLES = (TOPIC, TOPIC_FIGURE, TOPIC_FIGURE_SIZE, TOPIC_FIGURE_KOMMUNE)


def limits_of(values: Sequence[float]) -> tuple[float, ...] | None:
    """What a tenth, a quarter, half, three quarters and nine tenths of the values are at or below."""
    if len(values) < FEWEST_TO_COMPARE:
        return None
    twentieths = quantiles(values, n=20, method="inclusive")
    return tuple(round(twentieths[i], 4) for i in (1, 4, 9, 14, 17))


def place_of(value: float, limits: Sequence[float]) -> str:
    tenth, quarter, _, three_quarters, nine_tenths = limits
    return "lowest" if value < tenth else "low" if value < quarter else "highest" if value > nine_tenths else "high" if value > three_quarters else "middle"


def share(part: Mapping[str, float], whole: Mapping[str, float], decimals: int) -> dict[str, float]:
    """The part as a percentage of the whole, for the years both have; a whole of nothing gives no share."""
    return {year: round(value / whole[year] * 100, decimals) for year, value in part.items() if whole.get(year)}


def _latest(years: Mapping[str, Mapping[str, float]]) -> str | None:
    """The latest year at least half as many kommuner have a figure for as in the best year: a year only some have reported is not shown as the year."""
    most = max((len(v) for v in years.values()), default=0)
    return max((year for year, v in years.items() if len(v) * 2 >= most), default=None) if most else None


def quarter_before(quarter: str, n: int) -> str:
    """The quarter ``n`` quarters before ``quarter``, in SSB's code."""
    at = int(quarter[:4]) * 4 + int(quarter[5]) - 1 - n
    return f"{at // 4}K{at % 4 + 1}"


def windows(last: str, years: int = YEARS) -> dict[str, list[str]]:
    """Year to the four quarters its figure is the average of: the four that end in ``last``, and the four that end in the same quarter each year before."""
    ends = [quarter_before(last, 4 * n) for n in range(years)]
    return {end[:4]: [quarter_before(end, n) for n in (3, 2, 1, 0)] for end in reversed(ends)}


def averaged(given: Mapping[str, float], of: Mapping[str, Sequence[str]], decimals: int) -> dict[str, float]:
    """The average of the four quarters of each year, for the years all four have a figure. None is made of three."""
    return {year: round(sum(given[q] for q in quarters) / len(quarters), decimals) for year, quarters in of.items() if all(given.get(q) is not None for q in quarters)}


def in_words(quarters: Sequence[str]) -> str:
    """``["2025K4", ..., "2026K3"]`` as a reader says it: 4. kvartal 2025 til 3. kvartal 2026."""
    first, last = quarters[0], quarters[-1]
    if first[:4] == last[:4]:
        return f"{first[5]}. til {last[5]}. kvartal {last[:4]}"
    return f"{first[5]}. kvartal {first[:4]} til {last[5]}. kvartal {last[:4]}"


def run(build: Build, options: Mapping[str, Any]) -> None:
    kommuner = {k["region_code"]: k for k in _lines(build.input(COSTS).path)}
    if not any(k.get("topics") for k in kommuner.values()):
        build.notes["topics"] = {"figures": 0, "why": "the accounts were read before the connector asked for the topics' figures"}
        return
    in_build = {d["id"] for d in build.rows("document")}
    residents = {r["region_code"]: r["residents"] for r in build.rows("kommune_population") if r["group_id"] == WHOLE and r["series"] == "registered"}
    size = {code: size_of(n) for code, n in residents.items()}
    topics, first = load_topics(), next(k["topics"] for k in kommuner.values() if k.get("topics"))
    build.add(TOPIC, [{"id": t.id, "ordinal": n, "label": t.label, "covers": t.covers, "functions": list(t.functions), "laws": [law for law in t.laws if law in in_build], "service_area_id": t.service_area}
                      for n, t in enumerate(topics)])

    spent = defaultdict(dict)
    if "kommune_function_spending" in build.tables:
        for r in build.rows("kommune_function_spending"):
            spent[r["region_code"]][r["function"]] = r
    figures, sizes, rows, without = [], [], [], []

    def add(figure: dict[str, Any], values: dict[str, dict[str, float]], possible, country: Mapping[str, float], cell: str | None = None, quarters: Mapping[str, Sequence[str]] | None = None) -> None:
        by_year: dict[str, dict[str, float]] = defaultdict(dict)
        for code, years in values.items():
            for year, value in years.items():
                by_year[year][code] = value
        year = _latest(by_year)
        if year is None:
            without.append(figure["id"])
            return
        limits: dict[str, dict[int, tuple[float, ...] | None]] = {}
        for y in (year, str(int(year) - 1)):
            groups = {n: [v for code, v in by_year.get(y, {}).items() if size.get(code) == n and possible(v)] for n in range(len(SIZES))}
            limits[y] = {n: limits_of(found) for n, found in groups.items()}
            if y == year:
                sizes.extend({"figure_id": figure["id"], "size": n, "kommuner": len(found), **dict(zip(LIMITS, limits[y][n] or [None] * len(LIMITS)))} for n, found in groups.items())

        def place(code: str, y: str) -> str | None:
            value, found = by_year.get(y, {}).get(code), limits[y].get(size.get(code, -1))
            return place_of(value, found) if value is not None and found and possible(value) else None
        of_year = list((quarters or {}).get(year, ()))
        figures.append({**figure, "ordinal": len(figures), "year": year, "country": country.get(year), "country_years": dict(sorted(country.items())), "kommuner": sum(possible(v) for v in by_year[year].values()),
                        "quarters": of_year, "period": in_words(of_year) if of_year else None})
        for code, kommune in sorted(kommuner.items()):
            value, own = by_year[year].get(code), dict(sorted(values.get(code, {}).items()))
            under = ((kommune.get("topics") or {}).get("read_under") or {}).get(cell) or {}
            rows.append({"figure_id": figure["id"], "topic_id": figure["topic_id"], "region_code": code, "region_name": kommune["region_name"], "value": value,
                         "doubtful": value is not None and not possible(value), "place": place(code, year), "place_before": place(code, str(int(year) - 1)), "years": own,
                         "numbers_then": {q: under[q] for y in own for q in (quarters[y] if quarters else (y,)) if q in under}})

    for f in load_figures():
        values, country = {}, dict(first["country"].get(f.cell) or {})
        for code, kommune in kommuner.items():
            given = ((kommune.get("topics") or {}).get("figures") or {}).get(f.cell) or {}
            values[code] = {year: value for year, value in given.items() if value or not f.zero_is_missing}
            if f.share_of:
                values[code] = share(values[code], (kommune["topics"]["figures"] if kommune.get("topics") else {}).get(f.share_of) or {}, f.decimals)
        if f.share_of:
            country = share(country, first["country"].get(f.share_of) or {}, f.decimals)
        quarters = None
        if any(QUARTER.match(q) for given in values.values() for q in given):
            last = _latest({q: {c: v[q] for c, v in values.items() if q in v} for q in {q for v in values.values() for q in v}})
            quarters = windows(last) if last else {}
            values = {code: averaged(given, quarters, f.decimals) for code, given in values.items()}
            country = averaged(country, quarters, f.decimals)
        if f.per_residents:   # only the latest year: the build has the residents of one year
            last = _latest({y: {c: v[y] for c, v in values.items() if y in v} for y in {y for v in values.values() for y in v}})
            everyone = sum(residents.values())
            values = {code: {last: round(v[last] / residents[code] * f.per_residents, f.decimals)} for code, v in values.items() if last in v and residents.get(code)}
            country = {last: round(country[last] / everyone * f.per_residents, f.decimals)} if last in country and everyone else {}
        add({"id": f.id, "topic_id": f.topic, "label": f.label, "unit": f.unit, "decimals": f.decimals, "table_number": f.table, "contents_code": ",".join(f.contents), "choice": [f"{name}={','.join(values)}" for name, values in f.choices.items()],
             "own_arithmetic": bool(f.per_residents or f.share_of or quarters is not None), "divided_by": "residents" if f.per_residents else "whole" if f.share_of else None, "table_updated": first["tables_updated"].get(f.table)}, values, f.possible, country, f.cell, quarters)
    for t in topics:
        if not t.functions or t.id in FEES or not spent:
            continue
        year = next(iter(next(iter(spent.values())).values()))["year"]
        sums = {code: sum(of[f]["net"] for f in t.functions if f in of) for code, of in spent.items() if residents.get(code) and any(f in of for f in t.functions) and all(of[f]["net"] is not None for f in t.functions if f in of)}
        add({"id": SPENT + t.id, "topic_id": t.id, "label": f"Kommunens netto driftsutgifter til {t.label[0].lower() + t.label[1:]} per innbygger", "unit": "kroner", "decimals": 0, "table_number": "12367", "contents_code": "KOSbelop0000",
             "choice": [], "own_arithmetic": True, "divided_by": "residents", "table_updated": None},
            {code: {year: round(net * 1000 / residents[code])} for code, net in sums.items()}, lambda value: True,
            {year: round(sum(sums.values()) * 1000 / sum(residents[c] for c in sums))} if sums else {})
    build.add(TOPIC_FIGURE, figures)
    build.add(TOPIC_FIGURE_SIZE, sizes)
    build.add(TOPIC_FIGURE_KOMMUNE, rows)

    known = {t.id for t in topics}
    build.check_none("topics: every figure is on a topic of the list", sorted({f["topic_id"] for f in figures} - known))
    same = {(n["region_code"], n["old_code"]): n["changed_on"][:4] for n in build.rows("kommune_earlier_number") if n["how"] == "new_number"} if "kommune_earlier_number" in build.tables else {}
    build.check_none("topics: a figure from an old number is from before the change, and the kommune only changed its number",
                     [f"{r['figure_id']} {r['region_code']} {y}" for r in rows for y, number in r["numbers_then"].items() if y >= same.get((r["region_code"], number), "")])
    build.check_none("topics: a figure that cannot be right has no place", [f"{r['figure_id']} {r['region_code']}" for r in rows if r["doubtful"] and r["place"]])
    build.check_none("topics: no more than one in twenty of a figure's kommuner has one that cannot be right",
                     [f["id"] for f in figures if sum(r["doubtful"] for r in rows if r["figure_id"] == f["id"]) * 20 > len(kommuner)] if len(kommuner) >= 20 else [])
    build.notes["topics"] = {"figures": len(figures), "without_figures": without, "doubtful": sum(r["doubtful"] for r in rows),
                             "laws_not_in_this_build": sorted({law for t in topics for law in t.laws} - in_build)}
