"""The measured figures the game on the map starts from, and Norway's trade in goods (issue #1181, part 3). Beside ``simulator``, whose figures are for every page of SIM Norge.

Nothing here is a guess. A figure is read from a source, or reckoned from figures that were, and says how. Each names the challenges, measures or choices of the game it belongs to.
What was read by hand is quoted: the words stand among what is known in that part of the game, which ``scripts/source_passages.mjs`` looks up once a week.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .simulator import BASE, BN, LAST, READ, RECKONED, _figures_not_said, _links

FIGURE, TRADE = "simulator_map_figure", "simulator_map_trade"
SSB = "Statistisk sentralbyrå"
WORKING_AGES, OLD_AGE = (20, 66), 80        # as on the page about the future of the country (``perspectives``)
KOMMUNE_WORKING, KOMMUNE_MAIN = "group:age:19-66", "MMMM"
# SSB's two-digit groups of goods (SITC) in the groups the game shows. The first code of a pair that ends in * stands for all that begin with it and are in no other group.
GOODS: dict[str, tuple[str, tuple[str, ...]]] = {
    "oil": ("Olje og drivstoff", ("32", "33")), "gas": ("Gass", ("34",)), "power": ("Strøm", ("35",)), "fish": ("Fisk og sjømat", ("03",)), "food": ("Annen mat og drikke", ("0*", "1*")),
    "metal": ("Metaller og malm", ("28", "67", "68")), "raw": ("Tre, papir og råvarer", ("2*", "63", "64")), "med": ("Medisiner", ("54",)), "chem": ("Kjemikalier, plast og gjødsel", ("5*",)),
    "car": ("Biler og andre kjøretøy", ("78",)), "ship": ("Skip, fly og tog", ("79",)), "mach": ("Maskiner og elektronikk", ("7*",)), "build": ("Byggevarer, tekstil og metallvarer", ("6*",)),
    "cons": ("Klær, møbler og andre ferdigvarer", ("8*",)), "other": ("Annet", ("4*", "9*")),
}
ALL, EUROPE, ASIA = "00", "10", "40"
OUTSIDE_EUROPE = {"CN": ASIA, "US": None}    # the countries shown by themselves that are not in Europe, and the part of the world they are taken from
REST = {EUROPE: "Resten av Europa", ASIA: "Resten av Asia", ALL: "Resten av verden"}
NEAR = .0005                                 # how far the groups may be from SSB's own total, as a share: what SSB holds back is in the total alone

# The line of the connector -> its name, the number to multiply by, the unit, and what in the game it belongs to.
FROM_SSB: dict[str, tuple[str, float, str, tuple[str, ...]]] = {
    "homes_finished": ("Boliger som ble ferdige", 1, "boliger", ("kind1", "homes")), "building_workers": ("Folk som jobbet i bygg og anlegg", 1, "tusen personer", ("kind1",)),
    "low_income": ("Folk med lav inntekt fire år på rad", 1, "personer", ("kind1", "cash1")), "social_help": ("Kommunene betalte ut i sosialhjelp", 1e-6, BN, ("kind1", "cash1")),
    "rent_one_room": ("Leie for ett rom, i snitt", 1, "kroner i måneden", ("kind1", "cash1")), "care_places": ("Plasser på sykehjem og andre institusjoner", 1, "plasser", ("omsorg", "carehomes")),
    "care_day_cost": ("Et døgn på institusjon kostet kommunene", 1, "kroner", ("carehomes",)), "school_cost": ("Grunnskolen kostet, med lokaler og skyss", 1e-6, BN, ("schoolai",)),
    "after_school_cost": ("Skolefritidsordningen kostet", 1e-6, BN, ("schoolai",)), "upper_school_cost": ("Videregående opplæring og fagskoler kostet fylkene", 1e-6, BN, ("upperai",)),
    "university_cost": ("Universiteter og høyskoler kostet", 1e-3, BN, ("uniai",)),
}


def goods_of(codes: Mapping[str, float | None]) -> dict[str, float]:
    """SSB's two-digit groups added up in the game's groups, in billions. A group SSB has no figure for adds nothing: ``trade_rows`` holds the sum against SSB's own total."""
    named = {code: group for group, (_, own) in GOODS.items() for code in own if not code.endswith("*")}
    first = {code[0]: group for group, (_, own) in GOODS.items() for code in own if code.endswith("*")}
    sums = dict.fromkeys(GOODS, 0.0)
    for code, value in codes.items():
        if len(code) == 2:
            sums[named.get(code) or first[code[0]]] += (value or 0) / 1e6
    return sums


def trade_rows(records: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """One row for each country and the rest of each part of the world, and one for each county, with what is wrong in words. With a fault there are no rows."""
    records = list(records)
    found = {(r["way"], r["place"]): r for r in records if r["type"] == "map_trade"}
    if not found:
        return [], ["SSB's trade by country"]
    rows: list[dict[str, Any]] = []
    wrong: list[str] = []
    countries = [place for way, place in found if way == "sold" and place not in REST]
    sums = {key: goods_of(r["goods"]) for key, r in found.items()}
    for way, place in found:
        whole = (found[way, place]["goods"].get("-") or 0) / 1e6
        if abs(sum(sums[way, place].values()) - whole) > NEAR * whole:
            wrong.append(f"the goods {way} for {place} do not add up to SSB's total")
    if {r["year"] for r in found.values()} != {found["sold", ALL]["year"]}:
        wrong.append("the two ways of the trade are not from the same year")
    inside = {EUROPE: [c for c in countries if c not in OUTSIDE_EUROPE], ASIA: [c for c in countries if OUTSIDE_EUROPE.get(c) == ASIA]}
    without = {EUROPE: inside[EUROPE], ASIA: inside[ASIA], ALL: [EUROPE, ASIA, *(c for c, part in OUTSIDE_EUROPE.items() if part is None and c in countries)]}

    def put(kind: str, place: str, name: str, record: Mapping[str, Any], how: str | None, sold: Mapping[str, float | None], bought: Mapping[str, float | None] | None) -> None:
        rows.append({"id": f"{kind}:{place}", "kind": kind, "place": place, "title": name, "year": int(record["year"]), "sold": {k: None if v is None else round(v, 3) for k, v in sold.items()},
                     "bought": bought and {k: round(v, 3) for k, v in bought.items()}, "how": how, "links": _links(record)})

    for place in countries:
        put("country", place, found["sold", place]["name"], found["sold", place], None, sums["sold", place], sums["bought", place])
    for place, others in without.items():
        rest = {way: {g: sums[way, place][g] - sum(sums[way, o][g] for o in others) for g in GOODS} for way in ("sold", "bought")}
        wrong += [f"more is {way} for the countries in {place} than for the whole: {g}" for way, goods in rest.items() for g, v in goods.items() if v < -.001]
        rest = {way: {g: max(0.0, v) for g, v in goods.items()} for way, goods in rest.items()}
        put("rest", place, REST[place], found["sold", place], "SSBs tall for hele området, uten landene som står for seg selv.", rest["sold"], rest["bought"])
    for r in records:
        if r["type"] == "map_made" and r["place"] != "0":      # the whole country is the sum of the rest
            goods = {r["goods_names"][code]: None if v is None else v / 1e3 for code, v in r["goods"].items()}
            put("county", r["place"], r["name"].split(" - ")[0], r, None, goods, None)
    return ([], wrong) if wrong else (rows, [])


def held_faults(held: Mapping[str, Any], on_map: Iterable[Mapping[str, Any]]) -> list[str]:
    """What is wrong with the figures for the map that were read by hand."""
    on_map = list(on_map)
    said = {p for line in on_map for k in line.get("known") or () for p in k.get("passages") or ()}
    found = []
    for f in held.get("map") or ():
        words = [*f.get("passages", ()), f.get("said_as") or ""]
        numbers = [f["value"]] if f.get("series") is None else list(f["series"].values())
        found += [f"{f['key']}: {passage!r} is not among what is known in the game" for passage in f.get("passages") or ["no words"] if passage not in said]
        if not f.get("said_as"):
            found += [f"{f['key']}: {number} is not in the source's words" for number in numbers if _figures_not_said(_written(number), words)]
        elif f["said_as"] not in " ".join(f["passages"]):
            found.append(f"{f['key']}: {f['said_as']!r} is not in the source's words")
        if not (str(f.get("url")).startswith("https://") and f.get("publisher") and len(f.get("read_on", "")) == 10):
            found.append(f"{f['key']}: no address, publisher or day")
    return found


def _written(number: float) -> str:
    whole = f"{abs(number):,.10g}" if isinstance(number, float) and number % 1 else f"{abs(int(number)):,}"
    return whole.replace(",", " ").replace(".", ",")


def figure_rows(records: Iterable[Mapping[str, Any]], held: Mapping[str, Any], people: Iterable[Mapping[str, Any]], figures: Iterable[Mapping[str, Any]], trade: Iterable[Mapping[str, Any]],
                kommuner: Iterable[Mapping[str, Any]] = ()) -> tuple[list[dict[str, Any]], list[str]]:
    """The figures, one row each, and what could not be made because a source lacks it. ``figures`` and ``people`` are the simulator's own rows, ``kommuner`` the rows of ``kommune_population``."""
    records = list(records)
    lines = {r["line"]: r for r in records if r["type"] == "map_figure"}
    figures = {f["key"]: f for f in figures}
    gases = next((r for r in records if r["type"] == "simulation_figure" and r["line"] == "gases"), None)
    rows: list[dict[str, Any]] = []
    missing: list[str] = []

    def put(key: str, name: str, unit: str, year: int, kind: str, belongs_to: Iterable[str], links: list[dict[str, str]], value: float | None = None, series: Mapping[str, float] | None = None, how: str | None = None,
            publisher: str = SSB, note: str | None = None, read_on: str | None = None) -> None:
        rows.append({"key": key, "title": name, "value": value, "unit": unit, "year": year, "kind": kind, "how": how, "belongs_to": list(belongs_to), "publisher": publisher, "links": links, "note": note, "series": series, "read_on": read_on})

    def line(name: str) -> tuple[dict[str, float], int] | None:
        years = {y: v for y, v in lines.get(name, {}).get("years", {}).items() if v is not None}
        if not years:
            missing.append(name)
            return None
        return years, int(max(years))

    for name, (title, times, unit, belongs_to) in FROM_SSB.items():
        if read := line(name):
            years, last = read
            put(name, title, unit, last, READ, belongs_to, _links(lines[name]), value=round(years[str(last)] * times, 6), series={y: round(v * times, 6) for y, v in years.items()})
    if (day := next((r for r in rows if r["key"] == "care_day_cost"), None)):
        put("care_place_year", "En plass på institusjon koster i året", "millioner kroner", day["year"], RECKONED, ("carehomes",), day["links"], value=round(day["value"] * 365 / 1e6, 2), how="SSBs tall for ett døgn, ganget med 365.")
    if (state := line("office_state")) and (kommune := line("office_kommuner")) and state[1] == kommune[1]:
        put("office_public", "Saksbehandling og kontorarbeid i stat og kommune", "årsverk", state[1], RECKONED, ("pubai", "ki"), _links(lines["office_state"]), value=state[0][str(state[1])] + kommune[0][str(state[1])],
            how="SSBs heltidsekvivalenter i yrkesgruppene 24, 33 og 4, i staten og kommunene, lagt sammen.")

    ages: dict[int, list[int]] = {}
    for p in people:
        at = ages.setdefault(p["year"], [0, 0])
        at[0] += p["residents"] if WORKING_AGES[0] <= p["age"] <= WORKING_AGES[1] else 0
        at[1] += p["residents"] if p["age"] >= OLD_AGE else 0
    per_old = {str(y): round(working / old, 2) for y, (working, old) in sorted(ages.items()) if BASE <= y <= LAST}
    put("working_per_old", "Folk mellom 20 og 66 år for hver person på 80 år eller mer", "personer", LAST, RECKONED, ("folk", "omsorg"), [{"words": "SSB, tabell 14740", "url": "https://www.ssb.no/statbank/table/14740"}],
        series=per_old, how="SSBs framskriving av folketallet, hovedalternativet: folk fra 20 til 66 år delt på folk som er 80 eller eldre.")
    now = {k["region_code"]: k["residents"] for k in kommuner if k["group_id"] == KOMMUNE_WORKING and k["series"] == "registered"}
    ahead = [k for k in kommuner if k["group_id"] == KOMMUNE_WORKING and k["series"] == KOMMUNE_MAIN]
    if now and ahead:
        last = max(k["year"] for k in ahead)
        then = {k["region_code"]: k["residents"] for k in ahead if k["year"] == last}
        both = now.keys() & then.keys()
        put("kommuner_fewer_working", f"Kommuner med færre mellom 19 og 66 år i {last} enn i dag", f"av {len(both)} kommuner", int(last), RECKONED, ("folk",), [{"words": "SSB, tabell 14746", "url": "https://www.ssb.no/statbank/table/14746"}],
            value=sum(then[k] < now[k] for k in both), how="SSBs framskriving av hver kommune, hovedalternativet, målt mot folketallet i dag.")
    else:
        missing.append("kommuner_fewer_working")

    oil = {str(figures["oil_2025"]["year"]): figures["oil_2025"]["value"], **figures["oil_forecast"]["series"]}
    put("oil_path", "Olje og gass produsert", figures["oil_forecast"]["unit"], figures["oil_forecast"]["year"], READ, ("olje",), [*figures["oil_2025"]["links"], *figures["oil_forecast"]["links"]], series=oil,
        publisher=figures["oil_forecast"]["publisher"], note=figures["oil_forecast"]["note"], read_on=figures["oil_forecast"]["read_on"])
    abroad = [r for r in trade if r["kind"] != "county"]
    if abroad:
        total = {way: sum(sum(r[way].values()) for r in abroad) for way in ("sold", "bought")}
        fuel = sum(r["sold"]["oil"] + r["sold"]["gas"] for r in abroad)
        year, links, how = abroad[0]["year"], abroad[0]["links"], "Regnet fra SSBs tabell over varer til og fra alle land. Olje, kull, drivstoff og gass er regnet sammen."
        put("oil_share_sold", "Olje og gass av varene vi solgte til andre land", "prosent", year, RECKONED, ("olje",), links, value=round(fuel / total["sold"] * 100, 1), how=how)
        put("trade_without_oil", "Solgt minus kjøpt når olje og gass ikke er med i salget", BN, year, RECKONED, ("olje",), links, value=round(total["sold"] - fuel - total["bought"], 1), how=how)
    years = {y: round(v / 1e3, 2) for y, v in (gases or {}).get("years", {}).items() if v is not None}
    if "1990" in years:
        put("gases_by_year", "Utslipp av klimagasser", "millioner tonn", int(max(years)), READ, ("utslipp",), _links(gases), value=years[max(years)], series=years)
    for f in held.get("map") or ():
        put(f["key"], f["title"], f["unit"], f["year"], READ, f["belongs_to"], [{"words": f["publisher"], "url": f["url"]}], value=f.get("value"), series=f.get("series"), publisher=f["publisher"], note=f.get("note"), read_on=f["read_on"])
    goals = {f["key"]: f for f in held.get("map") or ()}
    for key in ("gases_goal_2030", "gases_goal_2035"):
        if "1990" in years and key in goals:
            f = goals[key]
            put(f"{key}_tonnes", f"Så mye kan slippes ut hvis målet for {f['year']} nås", "millioner tonn", f["year"], RECKONED, ("utslipp",), [*_links(gases), {"words": f["publisher"], "url": f["url"]}],
                value=round(years["1990"] * (1 - f["value"] / 100), 1), how=f"SSBs tall for 1990, minus {f['value']} prosent.")
    return rows, missing
