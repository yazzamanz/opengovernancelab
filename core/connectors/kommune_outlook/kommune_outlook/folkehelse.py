"""Public health and living conditions per kommune, from the open statistics bank the municipal public health profiles are made from (Folkehelsestatistikk).

Helsedirektoratet is responsible for the statistics and FHI runs the bank and its open API. Each table is asked once, for every place and
year, with one answer to each of its other questions, the same as on the page of the bank that ``page`` opens, so a reader finds the same figure.

Eight tables are read, not the hundred there are: those a kommune's own services can do something about. The figures are shown beside the
country's. They are not added together to a score, and no kommune is ranked; the forskrift on this overview advises against such an index.

A figure the bank hides (few people) or does not have (the survey was not held) is a mark in the bank's own sense, never a zero.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .common import Found, Measure, Row, SourceError, Tie, http_json

API = "https://statistikk-data.fhi.no/api/open/v1/nokkel/table/"
PAGE = "https://statistikk.fhi.no/nokkel/"
YEARS = 5   # the latest figures kept per kommune
# The bank's own signs (GET table/{id}/flag), said in plain words.
MARKS = {":": "Skjult av hensyn til personvernet", ".": "Undersøkelsen er ikke gjennomført", "..": "Mangler hos Helsedirektoratet"}
SMALL = "I små kommuner kan tallet svinge mye fra år til år."
PUPILS = "Tallene er fra Ungdata-undersøkelsen, som kommunene ikke har hvert år. Se på årstallet."

OVERVIEW = Tie("law", "Kommunen skal ha nødvendig oversikt over helsetilstanden i befolkningen og de positive og negative faktorer som kan virke inn på denne.", "LOV-2011-06-24-29", "5")
STRATEGY = Tie("law", "Oversikten etter § 5 annet ledd skal inngå som grunnlag for arbeidet med kommunens planstrategi.", "LOV-2011-06-24-29", "6")


@dataclass(frozen=True)
class Asked:
    table: int
    page: str          # the page of the bank with the same choices
    choices: dict[str, str]
    measure: Measure


def _asked(table: int, page: str, choices: dict[str, str], name: str, label: str, asked: str, attention: str, note: str, unit: str = "prosent", basis: str = "registered", ties: tuple[Tie, ...] = ()) -> Asked:
    return Asked(table, PAGE + page, choices, Measure(id=f"fh-{name}", topic="health", label=label, asked=asked, basis=basis, publisher="Helsedirektoratet", page=PAGE + page,
                                                      unit=unit, note=note, attention=attention, ties=ties))


ASKED = (
    _asked(583, "8kNzs8MeNNeJ5gk-p1j3dqxCt7HfwRqSsza0FgfXpnA", {"ALDER": "0_17", "INNVKAT": "0", "MAAL": "ant_eu60", "MEASURE_TYPE": "RATE"}, "low-income-children",
           "Barn i familier med lav inntekt", "Barn og unge under 18 år i husholdninger med inntekt under 60 prosent av medianen i landet, over tre år", "higher",
           "Hva det koster å bo, varierer mye mellom kommunene. Tallet er derfor ikke et enkelt mål på velferd.", ties=(OVERVIEW, STRATEGY)),
    _asked(806, "i3N0KFT6BnAVWmKSPDB4z7rKNSNlzW-dI5lQLURfrCE", {"KJONN": "0", "SPM_ID": "479", "TRINN": "7", "MEASURE_TYPE": "MEIS"}, "bullying",
           "Elever i 7. trinn som blir mobbet", "Elever på 7. trinn som har opplevd mobbing fra andre elever de siste månedene, snitt av tre skoleår (standardisert)", "higher",
           "Tallet er elevenes egne svar i Elevundersøkelsen. " + SMALL, basis="survey"),
    _asked(348, "TJ2C40t6vUWQoE1Hkb6aCHgVxcKi_FIsx1kDkPGkplU", {"KJONN": "0", "ALDER": "1_6", "NIVA_PLAGET": "ganske_veldigmyeplaget", "SOES": "0", "MEASURE_TYPE": "MEIS"}, "loneliness",
           "Ungdommer som er mye plaget av ensomhet", "Elever på ungdomsskolen som svarer at de har vært ganske eller veldig mye plaget av å føle seg ensomme siste uke (standardisert)", "higher", PUPILS, basis="survey"),
    _asked(375, "9kTwiAUHExdmpCeHdEb25CNwCqYyhXKZio-PrwP7YbQ", {"KJONN": "0", "ALDER": "1_6", "LOKALTILBUD": "svaertnoksabra", "SOES": "0", "MEASURE_TYPE": "MEIS"}, "meeting-places",
           "Ungdommer som er fornøyd med steder å møtes", "Elever på ungdomsskolen som synes tilbudet av lokaler for å treffe andre unge på fritida er svært eller nokså bra (standardisert)", "lower", PUPILS, basis="survey"),
    _asked(370, "FEh3FmY9SjEIMKlfUdTVsYEpvPANOd8zuBYrEh1pBhU", {"KJONN": "0", "ALDER": "15_24", "KODEGRUPPE": "P01_P29ogP70_P99", "MEASURE_TYPE": "MEIS"}, "mental-health-young",
           "Unge som har søkt hjelp for psykiske plager", "Innbyggere mellom 15 og 24 år som har vært hos fastlege eller legevakt med psykiske symptomer og lidelser i løpet av året, per 1000 (standardisert)", "higher",
           "Et høyt tall kan bety at flere har det vanskelig, men også at det er lett å få time hos legen.", unit="per 1000"),
    _asked(809, "AxRkSGHxtZ2lotKnKrFgytCPzQicw7TvsS60NYQzjmI", {"KJONN": "0", "ALDER": "15_29", "UTDANN": "0", "MEASURE_TYPE": "MEIS"}, "neet",
           "Unge som verken er i jobb eller utdanning", "Innbyggere mellom 15 og 29 år som ikke er i arbeid, utdanning eller opplæring (standardisert)", "higher", SMALL),
    _asked(396, "6kasEK_NZZ4YH3L6DUcuxBBVEb_ZKCfwX6DV7rXGaWE", {"MEASURE_TYPE": "RATE"}, "flu-vaccine",
           "Eldre som er vaksinert mot influensa", "Innbyggere over 65 år som er registrert vaksinert mot influensa", "lower",
           "Vaksiner som ikke er meldt inn til vaksinasjonsregisteret, mangler i tallet. Et lavt tall kan altså skyldes manglende registrering."),
    _asked(1004, "O-8MDGl8eJ346ybzlnQqnpczy1g4Jak-o2puzTt1vt0", {"KJONN": "0", "ALDER": "75_120", "MEASURE_TYPE": "RATE"}, "living-alone-75",
           "Eldre som bor alene", "Innbyggere på 75 år og over som bor i en husholdning med én person, 1. januar", "higher", "Å bo alene er ikke det samme som å være ensom."),
)


def places(categories: list[dict[str, Any]]) -> list[str]:
    """Every place code in the tree: the country, fylker, kommuner, and smaller places."""
    return [code for c in categories for code in (c["value"], *places(c.get("children") or []))]


def rows_of(name: str, dataset: dict[str, Any]) -> tuple[list[Row], tuple[tuple[str, float], ...]]:
    """The latest figures of each kommune, and the country's figures for the same table."""
    order = dataset["id"]
    codes = [dataset["dimension"][d]["category"]["index"] for d in order]
    if any(len(c) != 1 for d, c in zip(order, codes) if d not in ("GEO", "AAR")) or len(dataset["value"]) != len(codes[order.index("GEO")]) * len(codes[order.index("AAR")]):
        raise SourceError(f"{name}: the answer is not one figure per place and year")
    years = dataset["dimension"]["AAR"]["category"]["label"]
    given: dict[str, dict[str, Any]] = {}
    for key, value in zip(itertools.product(*codes), dataset["value"]):
        cell = dict(zip(order, key))
        if isinstance(value, bool) or not isinstance(value, (int, float)) and value not in MARKS:
            raise SourceError(f"{name}: the sign {value!r} is not one the bank explains")
        given.setdefault(cell["GEO"], {})[cell["AAR"]] = value
    out: list[Row] = []
    for code, by_year in sorted(given.items()):
        if code == "0":
            continue
        have = [y for y in sorted(by_year) if not isinstance(by_year[y], str)][-YEARS:]
        last = max(by_year)
        out += [Row(name, code, years[y], value=round(by_year[y], 1)) for y in have]
        # The newest period is hidden or missing: said, also when an older figure stands, so that nobody takes that one for the newest.
        if isinstance(by_year[last], str) and (not have or not isinstance(given.get("0", {}).get(last, ""), str)):
            out.append(Row(name, code, years[last], mark=MARKS[by_year[last]]))
    country = tuple((years[y], round(v, 1)) for y, v in sorted(given.get("0", {}).items()) if not isinstance(v, str))
    if not country:
        raise SourceError(f"{name}: no figure for the country")
    return out, country


def read(get: Callable[..., Any] = http_json) -> Found:
    measures, rows = [], []
    for a in ASKED:
        dimensions = {d["code"]: d["categories"] for d in get(f"{API}{a.table}/dimension")["dimensions"]}
        if unknown := set(dimensions) - {"GEO", "AAR", *a.choices}:
            raise SourceError(f"table {a.table} asks something new: {sorted(unknown)}")
        kommuner = [c for c in places(dimensions["GEO"]) if len(c) == 4 and c.isdigit()]
        body = {"dimensions": [{"code": "GEO", "filter": "item", "values": ["0", *kommuner]}, {"code": "AAR", "filter": "all", "values": ["*"]},
                               *({"code": code, "filter": "item", "values": [choice]} for code, choice in a.choices.items())],
                "response": {"format": "json-stat2", "maxRowCount": 100000}}
        found, country = rows_of(a.measure.id, get(f"{API}{a.table}/data", body=body))
        rows += found
        measures.append(Measure(**{**vars(a.measure), "country": country}))
    return Found(source="folkehelse", read_from=[f"{API}{a.table}/data" for a in ASKED], licence=None, licence_verified=False,
                 licence_evidence="The API's own description (https://statistikk-data.fhi.no/swagger/OpenApi_v1/swagger.json, info.license, read on 2026-12-26) names NLOD 2.0. "
                 "It does not say whether that covers the figures too, and no page of the bank was found that does. It is a public body's own statistics.",
                 attribution="Kilde: Helsedirektoratet, Folkehelsestatistikk", measures=measures, rows=rows)
