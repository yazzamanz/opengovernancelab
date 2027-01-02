"""What SIM Norge starts from: Norway on 1 January 2026, made from sources, with every assumption named (the owner, 26 December 2026).

The model itself is ``site/portal/src/sim_model.js``. Every figure and every assumption it reckons with comes from here, and it stops when one is missing.
What is written in the model's own code is the form of each reckoning, the terms of Stortinget and how fine each scale is. Here are the figures, in three kinds that are never mixed:

- **read**: a source's own figure, from SSB (``simulation_figure``) or read by hand from the page the line names (``core/publish/sources/simulator_figures.json``);
- **reckoned**: this project's arithmetic on figures that were read. ``how`` says which;
- **assumed**: a guess a language model wrote, with its reason. These are lines of kind ``simulator_assumption`` among the drafts, and carry the model, the day and "unreviewed".

Amounts are billion kroner in the prices of 2025. The state budget is the shared one (``ogl_publish.statebudget``), sorted by what makes each part grow.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Callable, Container, Iterable, Mapping
from typing import Any
from urllib.parse import urlsplit

from . import statebudget
from .modeltext import day_nb

BASE, LAST = 2026, 2060                          # 1 January of each
FIGURE, PEOPLE, EARLIER_PEOPLE, FISH, ASSUMPTION, PLAN = "simulator_figure", "simulator_people", "simulator_earlier", "simulator_fish", "simulator_assumption", "simulator_plan"
READ, RECKONED, KNOWN = "read", "reckoned", "known"
EVENT = "simulator_event"                        # something large that may happen, which the reader puts in a year
MAP = "simulator_map"                            # the game on the map: the challenges nobody gets around, and what may happen on the way
FLOOR = "simulator_floor"                        # the game in two layers: what nobody should lack, and the economy on top
FISH_AGES = 13
MOST_AGE = 105
WEATHER = (1995, 2025)                           # the years SSB has both rivers and grain for without a gap
EARLIER = (2010, 2016, 2019)                     # years the model is held against: it is given the ages of the people and nothing else

# A figure of SSB's as it stands: key -> SSB's line (``ssb_pxweb.simulation``), the year, what to multiply with, what a reader calls it, and the unit.
BN, PCT = "milliarder kroner", "prosent"
_Y = BASE - 1
READ_FROM_SSB: dict[str, tuple[str, int, float, str, str]] = {
    "value_2025": ("value", _Y, 1e-3, "Verdiskapingen på fastlandet", BN),
    "work_years": ("work_years", _Y, 1, "Alle årsverk i Norge", "tusen årsverk"),
    "care_work_years": ("care_work_years", _Y, 1, "Årsverk i helse og omsorg", "tusen årsverk"),
    "spent_pensions": ("paid_old", _Y, 1e-3, "Det offentlige betaler i alderspensjon", BN),
    "spent_sickness": ("paid_sick", _Y, 1e-3, "Det offentlige betaler ut ved sykdom og uførhet", BN),
    "gases_1990": ("gases", 1990, 1e-3, "Utslipp av klimagasser i 1990", "millioner tonn"),
    "gases_oil": ("gases_oil", _Y, 1e-3, "Utslipp fra olje og gass", "millioner tonn"),
    "gases_farms": ("gases_farms", _Y, 1e-3, "Utslipp fra jordbruket", "millioner tonn"),
    "bought_food": ("bought_food", _Y, 1e-6, "Mat og drikke kjøpt fra andre land", BN),
    "bought_goods": ("bought_goods", _Y, 1e-6, "Biler og ferdige varer kjøpt fra andre land", BN),
    "bought_other": ("bought_other", _Y, 1e-6, "Drivstoff, oljer og annet kjøpt fra andre land", BN),
    "sold_oil": ("sold_oil", _Y, 1e-6, "Olje og gass solgt til andre land", BN),
    "sold_power": ("sold_power", _Y, 1e-6, "Kraft solgt til andre land", BN),
    "sold_farmed": ("sold_farmed", _Y, 1e-3, "Oppdrettsfisk solgt til andre land", BN),
    "oil_price_2025": ("oil_price_ahead", _Y, 1, "Oljeprisen i 2025", "kroner per fat"),
    **{f"at_work_{ages}": (f"at_work_{ages}", _Y, 1, f"I arbeid fra {ages.replace('-', ' til ')} år", PCT) for ages in ("15-19", "20-24", "25-39", "40-54", "55-66", "67-74")},
}
# What a reader calls each part of the budget, by what makes it grow. A part of the pyramid's river is split where two things drive it.
# A name covers what ``budget_group`` sends there; the page lists the chapters under it (issue #1030).
BUDGET_GROUPS = {"kom": "Kommuner og fylker", "pens": "Pensjon", "sick": "Sykdom, uførhet, familie og ledighet", "hosp": "Sykehus og helse", "def": "Forsvar og støtte til Ukraina", "edu": "Skole, studier, barnehage og forskning",
                 "road": "Vei, bane, fly og post", "rest": "Resten av staten", "oil": "Olje og gass, inn i oljefondet"}

INCOME_TITLES = {group: title for group, title, _ in statebudget.GROUPS}
# What a single number rests on. The words are the page's: a figure or an estimate that is published and linked, one reckoned from such figures, no change from today,
# a rule of the game that no source can have, or nothing but a guess.
RESTS_ON = {"source": "satt etter kilden", "reckoned": "regnet ut fra kilder", "today": "som i dag", "choice": "et valg i spillet", "judgement": "ingen kilde – skjønn"}
_JSON = {"links", "shape", "series", "residents", "weight", "mature", "caught", "start", "young", "quotas", "rule", "young_next", "error", "values", "generated_by", "known", "laws", "decide", "also", "belongs_to", "sold", "bought"}


class Missing(ValueError):
    """A figure the simulator cannot do without is not in the build's inputs. The simulator is then left out, and the rest of the build stands."""


def budget_group(line: Mapping[str, Any]) -> str:
    """Which part an ordinary expense goes in. The posts 60-69 are the state's transfers to kommuner and fylkeskommuner."""
    chapter = int(line["chapter"])
    if 60 <= line["post"] <= 69:
        return "kom"
    if chapter in (612, 666, 2670):
        return "pens"
    if 2530 <= chapter < 2662 or chapter in (845, 846):
        return "sick"
    if 700 <= chapter < 800 or 2700 <= chapter < 2800:
        return "hosp"
    if 1700 <= chapter < 1800:
        return "def"
    if 200 <= chapter < 300 or chapter == 2410:
        return "edu"
    return "road" if 1300 <= chapter < 1400 else "rest"


def budget_of(budget: Mapping[str, Any] | None) -> dict[str, Any]:
    """The shared state budget in the simulator's parts, billion kroner for the two years, and whether each year balances to the krone."""
    if budget is None or (budget["year_before"], budget["year"]) != (BASE, BASE + 1):
        raise Missing(f"the state budgets of {BASE} and {BASE + 1}")
    kroner: dict[str, list[int]] = {k: [0, 0] for k in BUDGET_GROUPS}

    def put(group: str, line: Mapping[str, Any], sign: int = 1) -> None:
        held = kroner.setdefault(group, [0, 0])
        for n, year in enumerate(("before", "now")):
            held[n] += sign * (line[year] or 0)

    held_by: dict[str, dict[str, list[Any]]] = {}               # what each part of the ordinary expenses is made of: chapter -> its name and the kroner of the later year
    aid, aid_url = 0, None
    for line in budget["spending_lines"]:
        if 150 <= int(line["chapter"]) <= 179 and line["now"]:      # with the capital to Norfund, which the shares of the budget leave out
            aid, aid_url = aid + line["now"], line["source_url"]
        if line["part"] == statebudget.ORDINARY:
            put(group := budget_group(line), line)
            held_by.setdefault(group, {}).setdefault(line["chapter"], [line["chapter_title"], 0])[1] += line["now"] or 0
        elif line["part"] == statebudget.PETROLEUM:
            put("oil", line, -1)
    for line in budget["income_lines"]:
        if line["part"] == statebudget.ORDINARY:
            put(line["income_group"], line)
        elif line["part"] == statebudget.PETROLEUM:
            put("oil", line)
        elif line["part"] == statebudget.FUND:
            put("fund", line)
    out = [k for k in BUDGET_GROUPS if k != "oil"]
    left = [sum(v[n] * (-1 if k in out else 1) for k, v in kroner.items() if k != "oil") for n in (0, 1)]
    return {"groups": {k: [n / 1e9 for n in v] for k, v in kroner.items()}, "left_over_kroner": left,
            "chapters": {k: [{"chapter": int(c), "title": title, "now": now / 1e9} for c, (title, now) in sorted(v.items(), key=lambda x: (-x[1][1], x[0])) if now] for k, v in held_by.items()}, "aid": aid / 1e9, "aid_url": aid_url}


def _links(*records: Mapping[str, Any]) -> list[dict[str, str]]:
    tables = {r["table"]: r["provenance"]["source_url"] for r in records}
    return [{"words": f"SSB, tabell {table}", "url": f"https://www.ssb.no/statbank/table/{table}", "data_url": url} for table, url in tables.items()]


def figure_rows(records: Iterable[Mapping[str, Any]], held: Mapping[str, Any], budget: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every figure the model starts from that is read or reckoned, one row each, with its links."""
    lines = {r["line"]: r for r in records if r["type"] == "simulation_figure"}
    rows: list[dict[str, Any]] = []
    values: dict[str, float] = {}

    def ssb(line: str, year: int) -> float:
        value = lines.get(line, {}).get("years", {}).get(str(year))
        if value is None:
            raise Missing(f"SSB's figure for {line} in {year}")
        return value

    def put(key: str, name: str, value: float | None, unit: str, year: int, kind: str, links: list[dict[str, str]], publisher: str = "Statistisk sentralbyrå", note: str | None = None, how: str | None = None,
            series: Mapping[str, float] | None = None, read_on: str | None = None) -> None:
        if value is not None:
            values[key] = value
        rows.append({"key": key, "title": name, "value": value, "unit": unit, "year": year, "kind": kind, "how": how, "publisher": publisher, "links": links, "note": note, "series": series, "read_on": read_on})

    def reckon(key: str, name: str, value: float | None, unit: str, year: int, how: str, *from_lines: str, more: Iterable[dict[str, str]] = (), **rest: Any) -> None:
        put(key, name, None if value is None else round(value, 6), unit, year, RECKONED, [*_links(*(lines[n] for n in from_lines)), *more], how=how, **rest)

    for key, (line, year, times, name, unit) in READ_FROM_SSB.items():
        put(key, name, round(ssb(line, year) * times, 6), unit, year, READ, _links(lines[line]))
    for f in held["figures"]:
        put(f["key"], f["title"], f.get("value"), f["unit"], f["year"], READ, [{"words": f["publisher"], "url": f["url"]}], f["publisher"], f["note"], series=f.get("series"), read_on=f["read_on"])

    prices = 1.0
    for year in (BASE, BASE + 1, BASE + 2):
        prices *= 1 + ssb("prices_ahead", year) / 100
        if year < BASE + 2:
            reckon(f"prices_{year}", f"Prisene i {year} målt mot {_Y}", prices, "ganger", year, "SSBs anslag for prisstigningen hvert år, ganget sammen.", "prices_ahead")
        reckon(f"oil_price_{year}", f"Oljeprisen i {year}, i {_Y}-penger", ssb("oil_price_ahead", year) / prices, "kroner per fat", year, "SSBs anslag for oljeprisen, delt på prisstigningen.", "oil_price_ahead", "prices_ahead")
    reckon("value_2026", "Verdiskapingen på fastlandet i 2026, i 2025-penger", values["value_2025"] * (1 + ssb("growth_ahead", BASE) / 100), BN, BASE, "Verdiskapingen i 2025 og SSBs anslag for veksten.", "value", "growth_ahead")
    growth = [ssb("value_fixed", y) / ssb("hours", y) for y in (_Y - 10, _Y)]
    reckon("growth_per_hour", "Vekst i verdier per arbeidstime", round((growth[1] / growth[0]) ** .1 * 100 - 100, 1), "prosent i året", _Y, f"Snittet fra {_Y - 10} til {_Y}: verdiskapingen i faste priser delt på timene i arbeid.", "value_fixed", "hours")
    bn = lambda line: ssb(line, _Y) / 1e3  # noqa: E731
    young = bn("spent_education") + bn("spent_families")
    care = bn("spent_health") + bn("spent_sick") - bn("paid_sick") + bn("spent_old") - bn("paid_old")
    reckon("spent_young", "Det offentlige bruker på utdanning, barn og familier", young, BN, _Y, "SSBs formål utdanning, og barn og familie, lagt sammen.", "spent_education")
    reckon("spent_care", "Det offentlige bruker på helse og omsorg", care, BN, _Y, "SSBs formål helse, og det av sykdom, uførhet og alderdom som ikke er utbetalt til folk.", "spent_health")
    reckon("spent_rest", "Alt annet det offentlige bruker penger på", bn("spent") - young - care - values["spent_pensions"] - values["spent_sickness"], BN, _Y, "Alle utgifter, uten pensjon, sykdom, utdanning, barn, helse og omsorg.", "spent")
    reckon("gases_rest", "Utslipp utenom olje, gass og jordbruk", ssb("gases", _Y) / 1e3 - values["gases_oil"] - values["gases_farms"], "millioner tonn", _Y, "Alle utslipp, uten olje, gass og jordbruk.", "gases")
    reckon("bought_input", "Maskiner og materialer kjøpt fra andre land", ssb("bought", _Y) / 1e6 - values["bought_food"] - values["bought_goods"] - values["bought_other"], BN, _Y, "Alt som er kjøpt, uten mat, ferdige varer, drivstoff og annet.", "bought")
    fish = ssb("sold_fish", _Y) / 1e3
    reckon("sold_wild", "Villfisk solgt til andre land", fish - values["sold_farmed"], BN, _Y, "All fisk, uten laks og ørret. Litt villaks og villørret er da regnet som oppdrett.", "sold_fish")
    reckon("sold_land", "Andre varer solgt til andre land", ssb("sold", _Y) / 1e6 - values["sold_oil"] - values["sold_power"] - fish, BN, _Y, "Alt som er solgt, uten olje, gass, kraft og fisk.", "sold", "sold_fish")
    reckon("power_water", "Vannkraft i et vanlig år", sum(ssb("water_power", y) for y in range(_Y - 9, _Y + 1)) / 1e4, "TWh", _Y, "Snittet for de siste ti årene.", "water_power")
    reckon("aid", "Bistand, i 2025-penger", budget["aid"] / values["prices_2027"], BN, BASE + 1, "Kapitlene 150 til 179 i det vedtatte budsjettet for 2027, delt på prisstigningen.", "prices_ahead",
           more=[{"words": "Stortingets vedtak om bistand", "url": budget["aid_url"]}])
    river = {y: ssb("water_power", y) for y in range(WEATHER[0], WEATHER[1] + 1)}
    beside = {y: [ssb("water_power", n) for n in range(y - 4, min(WEATHER[1], y + 4) + 1)] for y in river}
    wet = {y: river[y] / (sum(beside[y]) / len(beside[y])) for y in river}
    level = sum(wet.values()) / len(wet)
    reckon("water", "Våte og tørre år", None, "ganger et vanlig år", _Y, "Vannkraften hvert år målt mot de ni årene rundt.", "water_power", series={str(y): round(v / level, 3) for y, v in wet.items()})
    grain = {y: (ssb("wheat", y) + ssb("barley", y) + ssb("oats", y)) / 3 for y in river}
    middle, mean = sum(grain) / len(grain), sum(grain.values()) / len(grain)
    slope = sum((y - middle) * (v - mean) for y, v in grain.items()) / sum((y - middle) ** 2 for y in grain)
    reckon("grain", "Gode og dårlige kornår", None, "ganger et vanlig år", _Y, "Snittet av hvete, bygg og havre per dekar hvert år, målt mot den rette linjen gjennom alle årene.", "wheat",
           series={str(y): round(v / (mean + slope * (y - middle)), 3) for y, v in grain.items()})
    for k in held["known"]:
        put(k["id"], k["title"], None, k["unit"], int(k["id"][-4:]), KNOWN, [{"words": k["publisher"], "url": k["url"]}], k["publisher"], k["why"], series={k["id"][-4:]: k["value"]})
    workers = lines["workers"]
    put("workers", "Alle i arbeid", None, "tusen personer", _Y, KNOWN, _links(workers), series={str(y): ssb("workers", y) for y in (*EARLIER, _Y)}, note="Modellen regner dem ut fra alderen til folk alene, og får vite tallet bare for det siste året.")
    put("care_workers", "Alle årsverk i helse og omsorg", None, "tusen årsverk", _Y, KNOWN, _links(lines["care_work_years"]), series={str(y): ssb("care_work_years", y) for y in (*EARLIER, _Y)}, note="Modellen regner dem ut fra alderen til folk alene, og får vite tallet bare for det siste året.")
    return rows


def people_rows(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One row per year and age: the residents in SSB's main alternative, and the share that lives on and the moves in and out the two alternatives give.

    With no migration, a year's change is deaths alone, so the share that lives on is read from that alternative. What the main one has beyond it, are the moves.
    """
    held: dict[tuple[str, int], Mapping[str, int]] = {(r["alternative"], r["age"]): r["years"] for r in records if r["type"] == "simulation_age" and r["alternative"]}
    if len(held) != 2 * (MOST_AGE + 1):
        raise Missing("SSB's projection by age")
    main, alone = ([{y: held[alternative, age].get(str(y)) for y in range(BASE, LAST + 1)} for age in range(MOST_AGE + 1)] for alternative in ("MMM", "MM0"))
    if any(v is None for table in (main, alone) for years in table for v in years.values()):
        raise Missing(f"SSB's projection for every year from {BASE} to {LAST}")
    rows = []
    for y in range(BASE, LAST + 1):
        for age in range(MOST_AGE + 1):
            row = {"year": y, "age": age, "residents": main[age][y], "without_moves": alone[age][y], "lives_on": None, "moves": None}
            if y < LAST and age < MOST_AGE:
                last = age == MOST_AGE - 1      # the oldest group takes in everyone from 105, so the last two go on together
                now, then = alone[age][y] + (alone[MOST_AGE][y] if last else 0), alone[age + 1][y + 1]
                row["lives_on"] = round(min(1, then / now), 4) if now else .4
                row["moves"] = 0 if last else round(main[age + 1][y + 1] - main[age][y] * row["lives_on"])
            rows.append(row)
    return rows


def earlier_rows(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The registered residents by age in the years the model is held against, and in the year its figures are from."""
    held = {r["age"]: r["years"] for r in records if r["type"] == "simulation_age" and r["alternative"] is None}
    if len(held) != MOST_AGE + 1 or any(str(y) not in years for years in held.values() for y in (*EARLIER, _Y)):
        raise Missing("SSB's residents by age in earlier years")
    return [{"year": y, "residents": [held[age][str(y)] for age in range(MOST_AGE + 1)]} for y in (*EARLIER, _Y)]


def fish_shape(fitted: Iterable[float], first_age: int) -> tuple[list[float], list[float], list[float]]:
    """Weight, share that spawns and share that is caught at each of the 13 ages, from four fitted numbers."""
    heaviest, growth, spawns_at, caught_at = list(fitted)[:4]
    ages = range(first_age, first_age + FISH_AGES)
    return ([heaviest * (1 - math.exp(-growth * a)) ** 3 for a in ages], [1 / (1 + math.exp(-(a - spawns_at) / .6)) for a in ages], [1 / (1 + math.exp(-(a - caught_at) / .7)) for a in ages])


def fish_run(stock: Mapping[str, Any], fitted: Iterable[float]) -> tuple[dict[int, float], dict[int, float], list[float]]:
    """The stock and the landings each year when the model is told only the first year, the young fish and the pressure, and the fish at each age in the last year."""
    fitted = list(fitted)
    weight, mature, caught = fish_shape(fitted, stock["first_age"])
    years = {row[0]: row for row in stock["years"]}
    first, last, death = min(years), max(years), stock["death"]
    young = sum(years[y][3] for y in range(first, first + 6)) / 6
    n = [young * math.exp(-(death + fitted[4]) * a) for a in range(FISH_AGES)]
    spawners, landed = {}, {}
    for y in range(first, last + 1):
        n[0] = years[y][3]
        if y == first:
            times = years[y][1] / sum(a * b * c for a, b, c in zip(n, weight, mature))
            n = [n[0], *(a * times for a in n[1:])]
        spawners[y] = sum(a * b * c for a, b, c in zip(n, weight, mature))
        if y == last:
            break
        pressure = years[y][4] or years[y - 1][4]
        z = [pressure * s + death for s in caught]
        landed[y] = sum(a * w * (d - death) / d * (1 - math.exp(-d)) for a, w, d in zip(n, weight, z))
        left = [a * math.exp(-d) for a, d in zip(n, z)]
        n = [0, *left[:-1]]
        n[-1] += left[-1]
    return spawners, landed, n


def fish_error(stock: Mapping[str, Any], since: int = 2009) -> dict[str, float]:
    """How far off the model is for the years it was not fitted to, as the typical share of error: the stock and the landings."""
    spawners, landed, _ = fish_run(stock, stock["fitted_to_2008"])
    years = {row[0]: row for row in stock["years"]}
    off = lambda got, column: math.sqrt(sum(math.log(got[y] / years[y][column]) ** 2 for y in got if y >= since and years[y][column]) / sum(1 for y in got if y >= since and years[y][column]))  # noqa: E731
    return {"spawners": round(off(spawners, 1), 3), "landed": round(off(landed, 2), 3)}


def fish_rows(held: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Each stock as the model needs it: its shape by age, the fish at each age in 2026, and the real year classes the future is drawn from."""
    rows = []
    for stock_id, stock in held["fish"].items():
        weight, mature, caught = fish_shape(stock["fitted"], stock["first_age"])
        _, _, n = fish_run(stock, stock["fitted"])
        times = stock["years"][-1][1] / sum(a * b * c for a, b, c in zip(n, weight, mature))     # start at the official stock of 2026
        young = [row[3] for row in stock["years"] if row[0] < BASE]
        rows.append({"stock": stock_id, "title": stock["title"], "publisher": stock["publisher"], "url": stock["url"], "read_on": stock["read_on"], "safe": stock["safe"], "danger": stock["danger"], "death": stock["death"], "rule": stock["rule"],
                     "weight": [round(x, 6) for x in weight], "mature": [round(x, 6) for x in mature], "caught": [round(x, 6) for x in caught], "start": [round(n[0]), *(round(a * times) for a in n[1:])], "young": young,
                     "usual": round(sum(young[-20:]) / 20), "landed_2025": next(row[2] for row in stock["years"] if row[0] == _Y), "quotas": stock["quotas"], "young_next": stock["young_next"], "error": fish_error(stock)})
    return rows


def faults(held: Mapping[str, Any]) -> list[str]:
    """What is wrong with the file of figures read by hand, in words. Empty when it can be used."""
    keys = [f["key"] for f in held["figures"]]
    found = [f"{k} is there twice" for k in {k for k in keys if keys.count(k) > 1}]
    found += [f"{f['key']}: no address, publisher or day" for f in held["figures"] if not (str(f["url"]).startswith("https://") and f["publisher"] and len(f["read_on"]) == 10)]
    found += [f"{f['key']}: neither a figure nor a series" for f in held["figures"] if (f.get("value") is None) == (f.get("series") is None)]
    for stock_id, stock in held["fish"].items():
        years = [row[0] for row in stock["years"]]
        if years != list(range(years[0], BASE + 1)):
            found.append(f"{stock_id}: a year is missing")
        rule = stock.get("rule") or {}
        if not (all(isinstance(rule.get(k), (int, float)) for k in ("pressure", "highest", "rises_from", "rises_to", "lowest")) and rule.get("text") and str(rule.get("url")).startswith("https://") and rule.get("publisher") and len(rule.get("read_on", "")) == 10):
            found.append(f"{stock_id}: the agreed rule for fishing lacks a number, its words or its source")
    return found


def assumed_by(generated_by: Mapping[str, str], written_on: str, edited_on: str | None = None) -> str:
    """The words that stand beside every assumption, wherever it is shown (the ruling on PR 860, 26 December 2026)."""
    return f"Antakelse foreslått av KI ({generated_by['model']} {generated_by['version']}, {day_nb(written_on)}){f', endret av KI {day_nb(edited_on)}' if edited_on else ''}. Ikke validert."


def assumption_faults(lines: Iterable[Mapping[str, Any]]) -> list[str]:
    seen, found = set(), []
    for line in lines:
        name = str(line.get("id"))
        if not (line.get("title") and line.get("text")):
            found.append(f"{name}: no title or reason")
        for held in line.get("values", []):
            key = held.get("key")
            if key in seen:
                found.append(f"{key} is assumed twice")
            seen.add(key)
            if not isinstance(held.get("value"), (int, float)) or not held.get("what"):
                found.append(f"{key}: no number, or no words for what it is")
            if held.get("rests_on") not in RESTS_ON:
                found.append(f"{key}: does not say what it rests on")
            if held.get("rests_on") in ("source", "reckoned") and not (line.get("links") or held.get("links")):
                found.append(f"{key}: rests on a source the assumption does not link to")
            if held.get("rests_on") == "reckoned" and not held.get("how"):
                found.append(f"{key}: does not say how it is reckoned")
            if isinstance(held.get("value"), (int, float)) and not held.get("low", held["value"]) <= held["value"] <= held.get("high", held["value"]):
                found.append(f"{key}: outside its own range")
        links = [*line.get("links", []), *(link for held in line.get("values", []) for link in held.get("links", []))]
        found += [f"{name}: a link without words or address" for link in links if not (link.get("words") and str(link.get("url")).startswith("https://"))]
        found += [f"{name}: a link to a site's front page and not to the page itself" for link in links if not urlsplit(str(link.get("url"))).path.strip("/")]
    return found


# A set of choices as one line of text, the same in an address, in a plan and in Lovlab: n1:pension=0.5_1_1.5_2_2.5_3_3_3,oil=1. One number holds for all eight terms.
CODE = re.compile(r"n1:[a-zA-Z]+=-?\d+(\.\d+)?((_-?\d+(\.\d+)?){7})?(,[a-zA-Z]+=-?\d+(\.\d+)?((_-?\d+(\.\d+)?){7})?)*")
PLANS_ABOUT = ("player", "way")      # a whole plan one can play against, or one way to answer a question


def plan_faults(lines: Iterable[Mapping[str, Any]], assumed: Iterable[str]) -> list[str]:
    choices, found = {key.removeprefix("start_") for key in assumed if key.startswith("start_")}, []
    for line in lines:
        name = str(line.get("id"))
        if not (line.get("title") and line.get("text")) or line.get("about") not in PLANS_ABOUT or (line["about"] == "way") != bool(line.get("question")):
            found.append(f"{name}: no title or reason, or a way without the question it answers")
        code = str(line.get("code"))
        if not CODE.fullmatch(code):
            found.append(f"{name}: not a set of choices the model can read")
        else:
            found += [f"{name}: {key} is no choice in the model" for key in (part.split("=")[0] for part in code.removeprefix("n1:").split(",")) if key not in choices]
        found += [f"{name}: a link without words or address" for link in line.get("links", []) if not (link.get("words") and str(link.get("url")).startswith("https://"))]
    return found


EVENTS = ("robots", "office", "energy", "medicine", "school", "prices")      # what the model can reckon with (EVENTS in sim_model.js)


def event_faults(lines: Iterable[Mapping[str, Any]], assumptions: Iterable[Mapping[str, Any]], choices: Iterable[str]) -> list[str]:
    """What is wrong with the "what if" events, in words. Each says what is known, with sources, who gains and loses, what must be decided and which law is touched, in the law's own words."""
    held, known, found, seen = {str(a.get("id")) for a in assumptions}, set(choices), [], set()
    for line in lines:
        name = str(line.get("id"))
        if line.get("event") not in EVENTS or line["event"] in seen:
            found.append(f"{name}: no event the model has, or one that is there twice")
        seen.add(line.get("event"))
        if not all(line.get(k) for k in ("title", "question", "gains", "loses", "decide", "known", "laws")):
            found.append(f"{name}: lacks a title, a question, who gains or loses, what to decide, what is known or a law")
        if line.get("assumption") not in held:
            found.append(f"{name}: names no assumption with its numbers")
        if not (isinstance(line.get("year"), int) and BASE + 2 <= line["year"] < LAST and isinstance(line.get("spread"), int) and 1 <= line["spread"] <= 20):
            found.append(f"{name}: a year or a time to spread the model cannot use")
        found += [f"{name}: {key} is no choice in the model" for key in line.get("also", []) if key not in known]
        found += [f"{name}: something is said to be known without a source" for k in line.get("known", []) if not (k.get("text") and k.get("links") and all(x.get("words") and str(x.get("url")).startswith("https://") for x in k["links"]))]
        found += [f"{name}: a law without its place, its words or why it matters" for law in line.get("laws", []) if not (all(law.get(k) for k in ("place", "quote", "title", "why")) and str(law.get("document_id")).startswith("law:"))]
    return found


FLOOR_ABOUT = ("need", "project", "assumption", "law", "plan")
FLOOR_LAYERS = ("floor", "top")
FLOOR_CODE = re.compile(r"g1:[a-z0-9_]+=[0-5](,[a-z0-9_]+=[0-5])*")


def floor_faults(lines: Iterable[Mapping[str, Any]]) -> list[str]:
    """What is wrong with the game in two layers, in words: a need, a project, a law to change or a plan that lacks what the page must say beside it."""
    lines = list(lines)
    found = assumption_faults({**line, "text": line.get("text") or line.get("title")} for line in lines)
    found += [f"{key} is there twice" for key, n in Counter((line.get("about"), line.get("key")) for line in lines).items() if n > 1]
    projects = {line["key"]: line["shape"] for line in lines if line.get("about") == "project"}
    needs = {line["key"] for line in lines if line.get("about") == "need"}
    for line in lines:
        name, about, shape = str(line.get("id")), line.get("about"), line.get("shape") or {}
        if not isinstance(shape.get("order"), int):
            found.append(f"{name}: has no place among those of its kind")
        if about not in FLOOR_ABOUT:
            found.append(f"{name}: about nothing the game has")
        if about in ("project", "plan", "law") and not line.get("against"):
            found.append(f"{name}: does not say what speaks against it")
        if about == "need" and not (shape.get("group") in ("service", "market") and shape.get("guarantee") and shape.get("responsible") and line.get("laws")):
            found.append(f"{name}: does not say who has the duty, what the law secures, or whether a service covers it")
        if about == "project":
            if shape.get("layer") not in FLOOR_LAYERS or (shape["layer"] == "top" and any(".lack_" in v["key"] or ".supply_" in v["key"] for v in line["values"])):
                found.append(f"{name}: in no layer, or on top and still said to meet a need")
            found += [f"{name}: {shape[k]} is not in the game" for k, those in (("after", projects), ("fills", needs)) if shape.get(k) and shape[k] not in those]
            found += [f"{name}: {v['key']} is about no need or project" for v in line["values"] if not v["key"].startswith(line["key"] + ".") or ((m := re.search(r"\.(?:lack|supply|less|cheaper)_(\w+)$", v["key"])) and m[1] not in needs | set(projects))]
        if about == "law" and not (line.get("proposed") and line.get("gains") and line.get("laws") and shape.get("project") in projects):
            found.append(f"{name}: no proposed words, nothing for it, or no project it belongs to")
        if about == "plan" and not (FLOOR_CODE.fullmatch(str(shape.get("code"))) and {one.split("=")[0] for one in shape["code"][3:].split(",")} <= set(projects)):
            found.append(f"{name}: a plan the game cannot read")
        found += [f"{name}: something is said to be known without a source" for k in line.get("known", []) if not (k.get("text") and k.get("links") and all(x.get("words") and str(x.get("url")).startswith("https://") for x in k["links"]))]
        found += [f"{name}: a law without its place, its words or why it matters" for law in line.get("laws", []) if not (all(law.get(k) for k in ("place", "quote", "title", "why")) and str(law.get("document_id")).startswith(("law:", "forskrift:")))]
    return found


MAP_ABOUT = ("challenge", "happening", "measure", "choice")
MAP_SORTS = {"challenge": ("fixed", "adopted", "trend"), "happening": ("opening", "crisis")}
MAP_GOALS = ("needs", "resources", "environment", "trade", "value")      # the owner's five goals, as in scenario_choice
# What a happening or an answer to it does to the country, a year at a time from the year it comes. Every number is the language model's judgement. The last one stays for an answer, and for a happening that says so.
MAP_EFFECTS = {
    "cost": "mrd. kroner mer staten bruker i året", "work_years": "tusen flere årsverk som trengs", "power": "TWh mindre strøm til overs", "add": "mrd. kroner mer verdiskaping i året",
    "grown": "prosentpoeng mer av maten som er norsk", "buy": "mrd. kroner mindre kjøpt fra andre land", "sell": "mrd. kroner mer solgt til andre land",
}
# An answer may also say how much of the happening still hits (scale), what it puts into large and small watches of the sea or the air (few and many, billions a year) and the share of tries it stops (arms), and that a medicine is open to all.
MAP_ANSWERS = {*MAP_EFFECTS, "scale", "few", "many", "arms", "open"}
# What a measure does, for each time it is chosen: a list gives the first year, the second and so on, and the last one stays. The same words as above, and these. All of it is the language model's judgement.
MAP_MEASURE_EFFECTS = {
    **MAP_EFFECTS,
    "ai": "tusen årsverk KI gjør", "frees": "tusen ansatte som blir fri til noe annet", "lack": "tusen flere som strever uten hjelp til psykisk helse (mind) eller slutter på skolen i året (school)",
    "take": "tusen uten jobb på grunn av KI som får noe å gjøre, unge (young) og kontorfolk (office)", "will": "andel av dem uten jobb som vil over i helse og omsorg (care) eller bygg, industri og teknikk (trade)",
    "pay": "mill. kroner staten betaler i året for hver av dem", "new": "andel av det de lager som gir inntekter", "exports": "mill. kroner mer solgt til andre land i året for hver av dem", "keep": "mill. kroner staten får i året for hver jobb maskinene tar",
    "cleanFarm": "endring i utslippene fra jordbruket, som andel", "dmg": "endring i skadene fra flom og skred, som andel", "pace": "andel av arbeidet med rørene fram til 2045 som blir gjort i tillegg",
    "watch": "andel som er under oppsyn, av gassrørene (sea) eller viktige steder (air)", "arms": "andel av dem vi ser, som kan stanses, til havs (sea) eller i lufta (air)", "fix": "tiden en reparasjon tar, som andel av i dag",
}
# What an older measure turns up in the model: one of the choices ``sim_model.js`` already has, by so much each time.
MAP_LEVERS = ("oil", "power", "industry", "climate", "farm", "fish", "protect", "tech", "auto", "office", "open", "own", "health", "school")
# A measure says in one of these ways what it does: numbers of its own, one of the model's choices, projects the floor already has, or a rule of the game (part 4 of #1181).
MAP_DOES = ("effects", "values", "lever", "builds_on", "reckoned_by")
MAP_RECKONED = ("fleet", "ships", "open_ai", "in_kind", "in_cash")
_NUMBER = re.compile(r"\d+(?:[ \u00a0]\d{3})*(?:,\d+)?")


def numbers_in(*texts: Any) -> set[str]:
    return {n.replace("\u00a0", " ") for text in texts for n in _NUMBER.findall(str(text or ""))}


def _figures_not_said(text: Any, passages: list[str]) -> set[str]:
    """The figures in a text, years and names such as 1X and DHIS2 left out, that none of the passages has. Norwegian and English writing are one: 300 000 and 300,000, 239,2 and 239.2."""
    plain = re.sub(r"(?<=\d)[ \u00a0](?=\d{3}(?!\d))", "", str(text or ""))
    figures = {n for n in re.findall(r"(?<!\w)\d+(?:,\d+)?(?!\w)", plain) if not re.fullmatch(r"(?:19|20)\d\d|2100", n)}
    said = " | ".join(str(p) for p in passages)

    def written(figure: str) -> str:
        whole, _, part = figure.partition(",")
        groups = [whole[: len(whole) % 3 or 3], *re.findall(r"\d{3}", whole[len(whole) % 3 or 3:])]
        return r"(?<![\d.,])" + r"[ \u00a0,.]?".join(groups) + (rf"[.,]{part}" if part else "") + r"(?![.,]?\d)"

    return {n for n in figures if not re.search(written(n), said)}


def _map_words(line: Mapping[str, Any]) -> list[Any]:
    """Every sentence of a row that is the model's own: what it says must rest on what is known, or say how it came to it."""
    shape = line["shape"]
    ways = [way.get(k) for way in shape.get("ways", []) for k in ("title", "gains", "against", "after")]
    rule, watch = shape.get("rule") or {}, shape.get("watch") or {}
    return [line.get("title"), line.get("text"), line.get("gains"), line.get("against"), *(shape.get(k) for k in ("principle", "why", "sure", "unsure", "ai", "note", "how")), *shape.get("steps", []), *ways, rule.get("title"), rule.get("text"),
            watch.get("averted"), *(law.get("why") for law in line.get("laws", []))]


def _linked(link: Mapping[str, Any], front: bool = False) -> bool:
    """True when a link has words and leads to a page. A front page will do only where the words quoted from it are given, since they are looked up there."""
    return bool(link.get("words") and str(link.get("url")).startswith("https://") and (front or urlsplit(link["url"]).path.strip("/") or urlsplit(link["url"]).query))


def _measure_faults(line: Mapping[str, Any], ways_of: Mapping[str, int], floor: Container[str] | None) -> list[str]:
    """What is wrong with something the player can do: a measure, which is built or started, or a choice, which is a rule that is changed a step at a time."""
    name, shape, found = str(line.get("id")), line["shape"], []
    if not all(line.get(k) for k in ("title", "text", "gains", "against")):
        found.append(f"{name}: does not say what it is and what speaks for and against it")
    answers = shape.get("answers") or [{}]
    found += [f"{name}: {a.get('challenge')} is no challenge in the game, or has no such way" for a in answers if not 0 <= a.get("way", 0) < ways_of.get(a.get("challenge"), 0)]
    if (line["about"] == "choice") != str(line.get("key")).startswith("L:"):
        found.append(f"{name}: a choice is named with L: before it, and nothing else is")
    if line["about"] == "choice":
        return found if shape.get("step") else [*found, f"{name}: a choice without a step"]
    does = [k for k in MAP_DOES if shape.get(k)]
    if "KI antar" not in str(shape.get("how")) or not does or not (isinstance(shape.get("max"), int) or "lever" in does):
        found.append(f"{name}: does not say what the AI assumes, what it does or how many times it can be chosen")
    if len([k for k in does if k != "effects"]) > 1:
        found.append(f"{name}: says what it does in two ways, {' and '.join(does)}")
    lever = shape.get("lever")
    if lever and not (lever.get("key") in MAP_LEVERS and isinstance(lever.get("by"), (int, float)) and lever["by"]):
        found.append(f"{name}: {lever.get('key')} is no choice the model has, or it is not moved")
    if shape.get("reckoned_by") and shape["reckoned_by"] not in MAP_RECKONED:
        found.append(f"{name}: {shape['reckoned_by']} is no rule of the game")
    found += [f"{name}: {key} is no project on the floor" for key in shape.get("builds_on") or [] if floor is not None and key not in floor]
    values = shape.get("values") or []
    found += [f"{name}: {key} is there twice" for key, n in Counter(v.get("key") for v in values).items() if n > 1]
    for v in values:
        if not isinstance(v.get("value"), (int, float)) or not all(v.get(k) for k in ("key", "what", "unit", "how")) or v.get("rests_on") not in RESTS_ON:
            found.append(f"{name}: {v.get('key')} does not say what it is, its unit or what it rests on")
        elif v["rests_on"] in ("source", "reckoned") and not v.get("links"):
            found.append(f"{name}: {v['key']} is said to be reckoned from a source, and does not link to it")
        elif not all(_linked(x) for x in v.get("links", [])):
            found.append(f"{name}: {v['key']} has a link that leads to no page")
    found += [f"{name}: {key} is no effect of a measure" for key in shape.get("effects") or {} if key not in MAP_MEASURE_EFFECTS]
    return found


def map_faults(lines: Iterable[Mapping[str, Any]], floor: Container[str] | None = None) -> list[str]:
    """What is wrong with the game on the map, in words: a challenge or a happening that lacks what the page must say beside it, or a number nobody can trace. ``floor`` is the keys of the floor's projects, for the measures that take their numbers from there."""
    lines = list(lines)
    found = [f"{key} is there twice" for key, n in Counter((line.get("about"), line.get("key")) for line in lines).items() if n > 1]
    challenges = {line.get("key") for line in lines if line.get("about") == "challenge"}
    ways_of = {line.get("key"): len((line.get("shape") or {}).get("ways") or []) for line in lines if line.get("about") == "challenge"}
    named_here = {line.get("key") for line in lines if line.get("about") in ("measure", "choice")}
    linked = lambda k: bool(k.get("text") and k.get("links") and all(_linked(x, front=bool(k.get("passages"))) for x in k["links"]))  # noqa: E731
    for line in lines:
        name, about, shape = str(line.get("id")), line.get("about"), line.get("shape") or {}
        if about not in MAP_ABOUT or shape.get("sort") not in MAP_SORTS.get(about, (None,)) or not isinstance(shape.get("order"), int):
            found.append(f"{name}: about nothing the game has, or in no order")
            continue
        if about in ("measure", "choice"):
            found += _measure_faults(line, ways_of, floor)
        elif not (line.get("title") and line.get("text")) or len(shape.get("ways") or []) < 2 or not all(w.get("title") and w.get("gains") and w.get("against") for w in shape["ways"]):
            found.append(f"{name}: no title or text, or fewer than two ways to answer it with what speaks for and against each")
        found += [f"{name}: something is said to be known without a source or its words" for k in line.get("known", []) if not (linked(k) and k.get("passages") and all(k["passages"]))]
        found += [f"{name}: a year without a source" for d in shape.get("dates", []) if not (isinstance(d.get("year"), int) and linked(d))]
        if about == "challenge":
            if not all(shape.get(k) for k in ("principle", "steps", "why", "sure", "unsure", "ai")) or shape.get("goal") not in MAP_GOALS or not line.get("known"):
                found.append(f"{name}: does not say what is known, how it follows, what is sure and what is not")
            if not all(len(span := shape.get(k) or []) == 2 and BASE <= span[0] < span[1] <= LAST for k in ("decide", "bite")):
                found.append(f"{name}: does not say when to decide or when it bites")
        elif about == "happening":
            if not (line.get("gains") and line.get("against") and (shape.get("rule") or {}).get("text") and line.get("laws")):
                found.append(f"{name}: does not say who gains and loses, which law it touches or a new way to steer")
            if not (len(span := shape.get("span") or []) == 2 and BASE < span[0] <= span[1] < LAST):
                found.append(f"{name}: a year the model cannot use")
            found += [f"{name}: {key} is no challenge in the game" for key in shape.get("touches") or [None] if key not in challenges]
            if sum(k in shape for k in ("event", "effects", "watch")) != 1 or shape.get("event", EVENTS[0]) not in EVENTS:
                found.append(f"{name}: does nothing the model can reckon with, or two things at once")
            found += [f"{name}: {key} is no effect" for key in (shape.get("effects") or {}) if key not in MAP_EFFECTS]
            for way in shape.get("ways") or []:
                found += [f"{name}: {key} is no effect of an answer" for key in way.get("effects") or {"none": 0} if key not in MAP_ANSWERS]
                if not way.get("after"):
                    found.append(f"{name}: {way.get('title')} does not say what follows")
        gives = [way["gives"].get("measure") for way in shape.get("ways") or [] if way.get("gives")]
        needed = [*(key for k in ("ready", "needs", "bars", "with") for key in shape.get(k) or []), *gives, *([shape["cheaper"].get("measure")] if shape.get("cheaper") else [])]
        found += [f"{name}: {key} is no measure or choice in the game" for key in needed if key not in named_here]
        found += [f"{name}: a law without its place, its words or why it matters" for law in line.get("laws", []) if not (all(law.get(k) for k in ("place", "quote", "title", "why")) and str(law.get("document_id")).startswith(("law:", "forskrift:")))]
        said = shape.get("numbers") or []
        found += [f"{name}: {n.get('number')} does not say what it rests on" for n in said if n.get("rests_on") not in RESTS_ON or not n.get("how")]
        named = [str(n.get("number")) for n in said]
        found += [f"{name}: {n} is said to be known, but the source's words do not have it" for k in line.get("known", []) for n in sorted(_figures_not_said(k.get("text"), [*k.get("passages", []), *named]))]
        traced = numbers_in(*(k.get("text") for k in line.get("known", [])), *(d.get("text") for d in shape.get("dates", [])), *(d.get("year") for d in shape.get("dates", [])), shape.get("how")) | {n.get("number") for n in said}
        found += [f"{name}: {n} has neither a source nor a way it was reckoned" for n in sorted(numbers_in(*_map_words(line)) - traced)]
    return found


def map_of(rows_of: Callable[[str], list[dict[str, Any]] | None]) -> dict[str, Any] | None:
    """The challenges, what may happen and what can be done, for the game on the map, or None when the build has none. Apart from ``of``: no page but the game's own needs them."""
    def held(name: str) -> list[dict[str, Any]]:
        return [{k: json.loads(v) if k in _JSON and isinstance(v, str) else v for k, v in row.items()} for row in rows_of(name) or []]

    rows = held(MAP)
    if not rows:
        return None
    of_kind = lambda about: sorted((r for r in rows if r["about"] == about), key=lambda r: r["shape"]["order"])  # noqa: E731
    return {"base_year": BASE, "last_year": LAST, "effects": MAP_EFFECTS, "rests_on": RESTS_ON, "challenges": of_kind("challenge"), "happenings": of_kind("happening"), "measure_effects": MAP_MEASURE_EFFECTS, "measures": of_kind("measure"), "choices": of_kind("choice"),
            "figures": held("simulator_map_figure"), "trade": held("simulator_map_trade")}


def of(rows_of: Callable[[str], list[dict[str, Any]] | None], budget: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The whole file the model starts from, or None when the build has no simulator."""
    def held(name: str) -> list[dict[str, Any]]:      # a loaded build gives these columns as text
        return [{k: json.loads(v) if k in _JSON and isinstance(v, str) else v for k, v in row.items()} for row in rows_of(name) or []]

    figures = held(FIGURE)
    if not figures:
        return None
    people, series = held(PEOPLE), {f["key"]: f["series"] for f in figures if f["series"]}
    at = lambda year, column: [r[column] for r in people if r["year"] == year]  # noqa: E731
    years = range(BASE, LAST)
    births = [round(at(y + 1, "residents")[0] / sum(at(y, "residents")[20:45]), 5) for y in years]
    parts = budget_of(budget)
    return {
        "base_year": BASE, "last_year": LAST,
        "ages": {"start": at(BASE, "residents"), "lives": [at(y, "lives_on")[:-1] for y in years], "moves": [at(y, "moves")[:-1] for y in years], "births": births},
        "weather": {k: list(series[k].values()) for k in ("water", "grain")}, "oil": {"forecast": list(series["oil_forecast"].values())},
        "fish": {r["stock"]: {k: v for k, v in r.items() if k != "stock"} for r in held(FISH)}, "budget": {"left_over_kroner": parts["left_over_kroner"], "groups": [{"id": k, "title": BUDGET_GROUPS.get(k) or INCOME_TITLES[k], "before": before, "now": now, "chapters": parts["chapters"].get(k)} for k, (before, now) in parts["groups"].items()]}, "earlier": {str(r["year"]): r["residents"] for r in held(EARLIER_PEOPLE)},
        "figures": figures, "assumptions": held(ASSUMPTION), "plans": held(PLAN), "events": held(EVENT), "floor": held(FLOOR),
        "projection": {"residents": sum(at(LAST, "residents")), "without_moves": sum(at(LAST, "without_moves"))},
    }
