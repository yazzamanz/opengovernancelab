"""Statistics Norway: residents by age, tax and pension by age, administration, public work by occupation, the bydeler, the KOSTRA groups, earlier names of kommuner, and electricity."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from .shape import rings
from .web import SourceError, Web

KLASS = "https://data.ssb.no/api/klass/v1"
CITIES = {"0301": "Oslo", "1103": "Stavanger", "4601": "Bergen", "5001": "Trondheim"}
SINCE = 2016
ALL = "????"  # every code of four figures: an address with all 357 kommuner in it is too long for SSB
STATBANK = "https://www.ssb.no/statbank/table/"
# The three years the page shows (flater.js, ``ys``), the state and the kommuner with their fylker in table 11418, and the same two in table 09174.
OCCUPATION_YEARS = ("2023", "2024", "2025")
SECTORS = {"6100": "nr24_", "6500": "nr25_"}
PRICE_AREAS = {"NO1": "Sørøst-Norge", "NO2": "Sørvest-Norge", "NO3": "Midt-Norge", "NO4": "Nord-Norge", "NO5": "Vest-Norge"}
USE = (("Husholdninger", "4"), ("Tertiærnæringer", "3"), ("Kraftintensiv industri", "2.2"), ("Bergverksdrift og utvinning av råolje og naturgass", "2.1"))


def table(number: str) -> list[str]:
    return [f"SSB, tabell {number}", STATBANK + number]


def ages(web: Web, year: int) -> dict[str, Any]:
    """Every kommune's residents by one-year age: registered this year (07459), and projected in the main alternative after it (14746)."""
    kommuner = sorted(c["code"] for c in web.json(f"{KLASS}/classifications/131/codesAt", date=f"{year}-01-01")["codes"] if c["code"] != "9999")
    one = [f"{age:03d}" for age in range(105)] + ["105+"]
    now = web.ssb("07459", Region=ALL, Alder="*", ContentsCode=["Personer1"], Tid=[str(year)])
    codes = sorted({age for _, age, *_ in now})
    if len(codes) != len(one):
        raise SourceError(f"SSB table 07459 has {len(codes)} ages, not {len(one)}")
    last = max(int(y) for y in web.json("https://data.ssb.no/api/pxwebapi/v2/tables/14746/metadata", lang="no", outputFormat="json-stat2")["dimension"]["Tid"]["category"]["index"])
    later: dict[tuple[str, ...], Any] = {}
    for first in range(year + 1, last + 1, 10):  # SSB gives at most 800,000 cells at a time
        years = [str(y) for y in range(first, min(first + 10, last + 1))]
        later.update(web.ssb("14746", Region=ALL, Alder="*", ContentsCode=["Personer"], Tid=years))
    known = set(kommuner)
    whole = {**{(r, a, t): n for (r, a, _, t), n in now.items() if r in known}, **{(r, a, t): n for (r, a, _, t), n in later.items() if r in known}}
    empty = [key for key, n in whole.items() if n is None]
    if empty:
        raise SourceError(f"SSB has no figure for {len(empty)} of the residents by age, first {empty[0]}")
    return {"from": year, "kommuner": {k: [[whole[k, age, str(y)] for age in codes] for y in range(year, last + 1)] for k in kommuner}}


def money_by_age(web: Web) -> dict[str, Any]:
    """Tax, and taxable benefits from folketrygden (pension, disability and the like; not occupational pension), on average for everybody of the age, in kroner (10942)."""
    cells = web.ssb("10942", HovedLikning=["25", "31"], Alder="*", ContentsCode=["GjAlle"], Tid="top(1)")
    year = next(iter(cells))[3]
    groups = sorted({age for _, age, *_ in cells} - {"17+"})
    edge = lambda age: (int(age[:2]), None if age.endswith("+") else int(age[3:]))  # noqa: E731
    return {name: {"year": int(year), "ages": [[*edge(age), cells[part, age, "GjAlle", year]] for age in groups]} for name, part in (("tax", "25"), ("pen", "31"))}


def administration(web: Web, kommuner: list[str]) -> dict[str, dict[str, int]]:
    """Net operating expenditure on administration (function 120) for each resident, for every year since 2020 (12362)."""
    cells = web.ssb("12362", KOKkommuneregion0000=ALL, KOKfunksjon0000=["120"], KOKart0000=["AGD2"], ContentsCode=["KOSbelopinnbygge0000"], Tid="from(2020)")
    out: dict[str, dict[str, int]] = defaultdict(dict)
    known = set(kommuner)
    for (code, *_, year), kroner in cells.items():
        if kroner is not None and code in known:
            out[code][year] = round(kroner)
    return dict(out)


def occupations(web: Web) -> list[list[Any]]:
    """Public work by occupation: ``[code, name, {year: [labour cost in billions of kroner, full-time equivalents, the state's part of the cost]}]``.

    SSB has no labour cost by occupation. What is here is this project's reckoning: the labour cost of the state and of the kommuner (09174) is shared out on the
    four-figure occupations of each (11418) by full-time equivalents times average monthly pay. SSB withholds small occupations, so the full-time equivalents
    are a little too few, and their cost is carried by the others.
    """
    years = list(OCCUPATION_YEARS)
    names = web.json("https://data.ssb.no/api/pxwebapi/v2/tables/11418/metadata", lang="no", outputFormat="json-stat2")["dimension"]["Yrke"]["category"]["label"]
    cells = web.ssb("11418", MaaleMetode=["02", "11"], Yrke="*", Sektor=list(SECTORS), Kjonn=["0"], AvtaltVanlig=["0"], ContentsCode=["Manedslonn"], Tid=years)
    costs = {(nace, year): million for (nace, _, year), million in web.ssb("09174", NACE=list(SECTORS.values()), ContentsCode=["LKostnader"], Tid=years).items()}
    codes = sorted({key[1] for key in cells if len(key[1]) == 4 and key[1].isdigit()})
    out: dict[str, dict[str, list[float]]] = defaultdict(dict)
    for year in years:
        for sector, nace in SECTORS.items():
            weight = {}
            for code in codes:
                pay, fte = (cells.get((kind, code, sector, "0", "0", "Manedslonn", year)) for kind in ("02", "11"))
                if pay and fte:
                    weight[code] = (pay * fte, fte)
            if not weight or not costs.get((nace, year)):
                raise SourceError(f"SSB has no pay by occupation (11418) or no labour cost (09174) for sector {sector} in {year}")
            total = sum(share for share, _ in weight.values())
            for code, (share, fte) in weight.items():
                billion = costs[nace, year] * share / total / 1000
                row = out[code].setdefault(year, [0.0, 0, 0.0])
                row[0] += billion
                row[1] += fte
                row[2] += billion if sector == "6100" else 0.0
    return [[code, names[code], {year: [round(cost, 4), int(fte), round(state, 4)] for year, (cost, fte, state) in out[code].items()}] for code in sorted(out)]


def bydeler(web: Web, shapes: dict[str, list[list[int]]], year: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """The bydeler of the four largest cities by age since 2016 (10826), and the median income, debt and wealth (05854, ``bydel2.json``)."""
    names = web.json("https://data.ssb.no/api/pxwebapi/v2/tables/10826/metadata", lang="no", outputFormat="json-stat2")["dimension"]["Region"]["category"]["label"]
    # Oslo's bydeler of today end with an "a"; without it the code is the bydel before its borders were changed.
    codes = [c for c in names if c[:6] in shapes and (len(c) == 7 if c.startswith("0301") else len(c) == 6)]
    years = [str(y) for y in range(SINCE, year + 1)]
    count: dict[str, dict[str, list[int]]] = {c: {y: [0] * 106 for y in years} for c in codes}
    for (code, age, _, y), n in web.ssb("10826", Region=codes, Alder="*", ContentsCode=["Personer"], Tid=years).items():
        count[code][y][min(105, int(age[:3]))] += n or 0
    rows, measures, four = [], {name: {} for name in ("b-old", "b-small", "b-school", "b-people")}, {}
    for code in codes:
        short, all_years = code[:6], {y: n for y, n in count[code].items() if sum(n)}
        rows.append([short, names[code], CITIES[short[:4]], sum(count[code][years[-1]]), 0])
        share = lambda a, b: {y: round(100 * sum(n[a:b]) / sum(n), 1) for y, n in all_years.items()}  # noqa: E731,B023
        measures["b-old"][short], measures["b-small"][short], measures["b-school"][short] = share(80, 106), share(0, 6), share(6, 16)
        if years[0] in all_years:  # a bydel with new borders since then has no change to show
            measures["b-people"][short] = {y: round(100 * (sum(n) / sum(all_years[years[0]]) - 1), 1) for y, n in all_years.items()}
        four["b" + short] = {y: [sum(n[:18]), sum(n[18:67]), sum(n[67:80]), sum(n[80:])] for y, n in all_years.items()}
    kinds = ("MedianBtoInnt", "MedianGjeld", "MedianBtoFormue")
    income = web.ssb("05854", Region=codes, Alder=["999D"], ContentsCode=list(kinds), Tid=f"from({SINCE - 1})")
    money_years = sorted({key[3] for key in income})
    if money_years[0] != str(SINCE - 1):
        raise SourceError("SSB table 05854 does not begin with the year the page counts from")
    return {"rows": rows, "measures": measures, "ages": four, "shapes": {c: s for c, s in shapes.items() if c in {row[0] for row in rows}}}, \
           {"years": money_years, "of": {code: [[income[code, "999D", kind, y] for y in money_years] for kind in kinds] for code in codes}}


def bydel_of_krets(web: Web, year: int) -> dict[str, str]:
    """Which bydel each grunnkrets lies in, by Klass 103 (bydeler) and 1 (grunnkretser)."""
    rows = web.json(f"{KLASS}/classifications/103/correspondsAt", targetClassificationId=1, date=f"{year}-01-01")["correspondenceItems"]
    return {row["targetCode"]: row["sourceCode"] for row in rows}


def kostra_groups(web: Web, year: int) -> dict[str, Any]:
    """The group each kommune is in, and SSB's own words for the group (Klass 112). A version is used when SSB has published which kommuner its groups hold: on 28 December 2026
    the version of 2026 had none, so the groups of 2020 still hold. ``version`` says which it is."""
    number = lambda code: int(re.sub(r"\D", "", code))  # noqa: E731
    for about in sorted(web.json(f"{KLASS}/classifications/112")["versions"], key=lambda version: version["validFrom"], reverse=True):
        version = web.json(f"{KLASS}/versions/{about['id']}")
        tables = {int(m[1]): t["_links"]["self"]["href"] for t in version["correspondenceTables"] if (m := re.search(r"Kommuneinndeling (\d{4})$", t["name"])) and int(m[1]) <= year}
        if tables:
            return {"version": f"{version['name']}, kommuner i {max(tables)}", "of": {row["targetCode"]: number(row["sourceCode"]) for row in web.json(tables[max(tables)])["correspondenceMaps"]},
                    "names": {number(item["code"]): (item["notes"] or item["name"]).strip() for item in version["classificationItems"]}}
    raise SourceError("SSB has published no table of which kommuner the KOSTRA groups hold")


def earlier_names(web: Web, kommuner: list[str], year: int) -> dict[str, list[str]]:
    """The kommuner of today that a name from 1994 or later has led to (Klass 131), so that a law that uses the old name is found."""
    after: dict[str, set[str]] = defaultdict(set)
    names: dict[str, set[str]] = defaultdict(set)
    for change in web.json(f"{KLASS}/classifications/131/changes", **{"from": "1994-01-01", "to": f"{year + 1}-01-01"})["codeChanges"]:
        after[change["oldCode"]].add(change["newCode"])
        names[change["oldName"].split(" - ")[0]].add(change["oldCode"])
    today = set(kommuner)

    def led_to(code: str, seen: frozenset[str] = frozenset()) -> set[str]:
        return {code} if code in today else {end for new in after[code] - seen for end in led_to(new, seen | {code})}
    return {name: sorted(ends) for name, codes in sorted(names.items()) if (ends := set().union(*(led_to(code) for code in codes)))}


def _series(name: str, unit: str, values: dict[int, float | None], source: list[str]) -> dict[str, Any]:
    first = min(year for year, value in values.items() if value is not None)
    last = max(year for year, value in values.items() if value is not None)
    return {"name": name, "unit": unit, "y": first, "v": [values.get(year) for year in range(first, last + 1)], "last": last, "src": source}


def electricity(web: Web) -> dict[str, Any]:
    """The parts of ``lag-ref.json`` from SSB: electricity made and used (08307), who uses it (14489), and farmed salmon until the series stops (07326)."""
    thousands = lambda n: None if n is None else round(n / 1000, 1)  # noqa: E731
    out: dict[str, Any] = {}
    made = web.ssb("08307", ContentsCode=["ProdTotal", "VannKraft", "VindKraft", "Bruttoforbruk"], Tid="from(1960)")
    for key, code, name in (("prod", "ProdTotal", "Strøm, produksjon"), ("use", "Bruttoforbruk", "Strøm, forbruk"), ("wind", "VindKraft", "Vindkraft, produksjon"), ("water", "VannKraft", "Vannkraft, produksjon")):
        out[key] = _series(name, "TWh", {int(y): thousands(n) for (c, y), n in made.items() if c == code}, table("08307"))
    used = web.ssb("14489", Forbrukargruppe=["2.12", "2.2", "4"], ContentsCode=["Forbruk"], Tid="*")
    for key, code, name in (("pet", "2.12", "Strøm til olje- og gassutvinning"), ("ind", "2.2", "Strøm til kraftintensiv industri"), ("hus", "4", "Strøm til husholdninger")):
        out[key] = _series(name, "TWh", {int(y): thousands(n) for (c, _, y), n in used.items() if c == code}, table("14489"))
    salmon = {int(y): n for (*_, y), n in web.ssb("07326", Region=["0"], Fiskeslag=["80"], ContentsCode=["Mengde"], Tid="*").items()}
    out["farm"] = _series("Oppdrettslaks solgt", "tonn", salmon, [f"SSB, tabell 07326. Serien stopper i {max(salmon)}", STATBANK + "07326"])
    return out


def power_areas(web: Web, features: list[dict[str, Any]]) -> dict[str, Any]:
    """Electricity made and used in the five price areas over the last twelve months (14093 and 14092), with NVE's borders. None where SSB withholds a month.
    What is used is what reaches the users. ``loss`` is what is lost in the grid (with SSB's statistical difference), which SSB has for the whole country only (14091):
    without it the areas added up are far more than Norway sells abroad (16 against 8 TWh in the twelve months to November 2026)."""
    months = "top(12)"
    made = web.ssb("14093", Prisomraade=list(PRICE_AREAS), ContentsCode=["ProdTotal"], Tid=months)
    used = web.ssb("14092", Prisomraade=list(PRICE_AREAS), Forbrukargruppe=["0", *(code for _, code in USE)], ContentsCode=["ForbrukTotal"], Tid=months)
    if {key[-1] for key in made} != {key[-1] for key in used}:
        raise SourceError("SSB's tables 14092 and 14093 do not end with the same month")
    whole = web.ssb("14091", Produk2=["6"], ContentsCode=["Kraft"], Tid=months)
    if {key[-1] for key in made} != {key[-1] for key in whole}:
        raise SourceError("SSB's table 14091 does not end with the same month as 14093")

    def year(values: list[Any]) -> float | None:
        return None if len(values) != 12 or None in values else round(sum(values) / 1e6, 1)
    out = []
    for feature in features:
        area = feature["attributes"]["budomr"].replace(" ", "")
        use = lambda code: year([n for (a, c, *_), n in used.items() if a == area and c == code])  # noqa: E731,B023
        out.append([PRICE_AREAS[area], year([n for (a, *_), n in made.items() if a == area]), use("0"), [[name, use(code)] for name, code in USE], rings(feature["geometry"]["rings"], 900, 1e8)])
    return {"to": max(key[-1] for key in made).replace("M", "-"), "loss": year(list(whole.values())), "area": out}
