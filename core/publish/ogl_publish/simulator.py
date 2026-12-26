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
from collections.abc import Callable, Iterable, Mapping
from typing import Any
from urllib.parse import urlsplit

from . import statebudget
from .modeltext import day_nb

BASE, LAST = 2026, 2060                          # 1 January of each
FIGURE, PEOPLE, EARLIER_PEOPLE, FISH, ASSUMPTION = "simulator_figure", "simulator_people", "simulator_earlier", "simulator_fish", "simulator_assumption"
READ, RECKONED, KNOWN = "read", "reckoned", "known"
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
BUDGET_GROUPS = {"kom": "Kommuner og fylker", "pens": "Alderspensjon", "sick": "Sykepenger, uføretrygd og foreldrepenger", "hosp": "Sykehus og helse", "def": "Forsvar og støtte til Ukraina", "edu": "Skole, studier og barnehage",
                 "road": "Vei og bane", "rest": "Resten av staten", "oil": "Olje og gass, inn i oljefondet"}

INCOME_TITLES = {group: title for group, title, _ in statebudget.GROUPS}
# What a single number rests on. The words are the page's: a figure or an estimate that is published and linked, no change from today, or nothing but a guess.
RESTS_ON = {"source": "satt etter kilden", "today": "som i dag", "judgement": "ingen kilde – skjønn"}
_JSON = {"links", "series", "residents", "weight", "mature", "caught", "start", "young", "quotas", "rule", "young_next", "error", "values", "generated_by"}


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

    aid, aid_url = 0, None
    for line in budget["spending_lines"]:
        if 150 <= int(line["chapter"]) <= 179 and line["now"]:      # with the capital to Norfund, which the shares of the budget leave out
            aid, aid_url = aid + line["now"], line["source_url"]
        if line["part"] == statebudget.ORDINARY:
            put(budget_group(line), line)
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
    return {"groups": {k: [n / 1e9 for n in v] for k, v in kroner.items()}, "left_over_kroner": left, "aid": aid / 1e9, "aid_url": aid_url}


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


def assumed_by(generated_by: Mapping[str, str], written_on: str) -> str:
    """The words that stand beside every assumption, wherever it is shown (the ruling on PR 860, 26 December 2026)."""
    return f"Antakelse foreslått av KI ({generated_by['model']} {generated_by['version']}, {day_nb(written_on)}). Ikke validert."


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
            if held.get("rests_on") == "source" and not line.get("links"):
                found.append(f"{key}: rests on a source the assumption does not link to")
        found += [f"{name}: a link without words or address" for link in line.get("links", []) if not (link.get("words") and str(link.get("url")).startswith("https://"))]
        found += [f"{name}: a link to a site's front page and not to the page itself" for link in line.get("links", []) if not urlsplit(str(link.get("url"))).path.strip("/")]
    return found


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
        "fish": {r["stock"]: {k: v for k, v in r.items() if k != "stock"} for r in held(FISH)}, "budget": {"left_over_kroner": parts["left_over_kroner"], "groups": [{"id": k, "title": BUDGET_GROUPS.get(k) or INCOME_TITLES[k], "before": before, "now": now} for k, (before, now) in parts["groups"].items()]}, "earlier": {str(r["year"]): r["residents"] for r in held(EARLIER_PEOPLE)},
        "figures": figures, "assumptions": held(ASSUMPTION),
        "projection": {"residents": sum(at(LAST, "residents")), "without_moves": sum(at(LAST, "without_moves"))},
    }
