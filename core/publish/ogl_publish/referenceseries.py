"""Yearly series for what Norway gets out of nature: what was, what is, and what the publisher itself expects (issue #1120).

For the page ``#simnorge/ressurser``, for SIM Norge and for anyone who works with the data file. Every figure is a source's own, from ``python -m reference_series`` or from SSB's file. A
forecast is always the publisher's, never this project's and never a model's. A sum this project has made says so on the series (``summed``). What was looked for and is not here has a
line of its own in ``GAPS``, and a source that could not be read for this build is named.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

VALUES, SERIES, GAP = "reference_series", "reference_series_about", "reference_series_gap"
MEASURED, FORECAST = "measured", "forecast"
SECTORS = {"oil_gas": "Olje og gass", "electricity": "Strøm", "fish_farming": "Fiskeoppdrett", "fishing": "Fiske", "minerals": "Mineraler"}
SSB = "ssb"
SOURCES = {"norskpetroleum": ("oil_gas", "Norskpetroleum.no"), SSB: ("electricity", "SSB"), "nve": ("electricity", "NVE"), "statnett": ("electricity", "Statnett")}
INPUT_SOURCES = {"nve": "nve-kraftmarkedsanalyse"}   # the name the pages know a source by, where it is another (SOURCE_PAGES in core.js and plainpages.py)
PAGES = {"norskpetroleum": "https://www.norskpetroleum.no/", SSB: "https://www.ssb.no/statbank/table/08307", "nve": "https://www.nve.no/energi/analyser-og-statistikk/langsiktig-kraftmarkedsanalyse/",
         "statnett": "https://www.statnett.no/planer-for-stromnettet/langsiktig-markedsanalyse/"}

# SSB's lines (``ssb_pxweb.reference``): the picture they belong in, what a reader calls them, and what a reader must know.
_FIVE = "Før 1960 har SSB bare tall for 1950 og 1955."
FROM_SSB: dict[str, tuple[str, str, str | None]] = {
    "production": ("power-production", "Strøm laget i Norge", _FIVE),
    "water": ("power-production", "Vannkraft", _FIVE),
    "wind": ("power-production", "Vindkraft", None),
    "sun": ("power-production", "Solkraft", None),
    "heat": ("power-production", "Varmekraft", "Strøm laget av gass, avfall og annet som brenner."),
    "use": ("power-use", "Strøm brukt i Norge", f"Tapet i strømnettet er med. {_FIVE}"),
    "bought": ("power-trade", "Strøm kjøpt fra andre land", None),
    "sold": ("power-trade", "Strøm solgt til andre land", None),
    "households": ("power-users", "Husholdninger", "Boliger, hytter og fritidshus."),
    "industry": ("power-users", "Kraftintensiv industri", "For eksempel aluminium, stål, papir og kjemiske råvarer."),
    "petroleum": ("power-users", "Olje- og gassnæringen", None),
    "transport": ("power-users", "Transport og lagring", "Strøm til biler som lades hjemme, er ikke med her."),
    "information": ("power-users", "Informasjon og kommunikasjon", "Datasentre er ikke skilt ut."),
}
# What issue #1120 asked for and this table does not have, with why, and where a person can look.
GAPS: tuple[dict[str, str], ...] = (
    {"id": "oil-gas-fields", "sector": "oil_gas", "title": "Tall for hvert felt", "text": "Sokkeldirektoratet har produksjon og reserver for hvert felt. Vi har bare tatt med tallene for hele sokkelen.", "url": "https://factpages.sodir.no/no/field"},
    {"id": "power-by-day", "sector": "electricity", "title": "Strøm dag for dag", "text": "Statnett viser produksjon og forbruk for hver dag. Her har vi bare med hele år, og de er fra SSB.",
     "url": "https://www.statnett.no/for-aktorer-i-kraftbransjen/tall-og-data-fra-kraftsystemet/"},
    {"id": "fish-farming", "sector": "fish_farming", "title": "Fiskeoppdrett", "text": "Vi har ikke hentet inn tallene ennå. SSB har dem til og med 2019, og Fiskeridirektoratet har årene etter.", "url": "https://www.ssb.no/statbank/table/07326"},
    {"id": "fishing", "sector": "fishing", "title": "Fiske", "text": "Vi har ikke hentet inn tallene ennå. Fiskeridirektoratet har statistikk over fangsten.", "url": "https://www.fiskeridir.no/statistikk-tall-og-analyse"},
    {"id": "minerals", "sector": "minerals", "title": "Mineraler", "text": "Vi har ikke hentet inn tallene ennå. Direktoratet for mineralforvaltning har dem i «Harde fakta om mineralnæringen».", "url": "https://www.dirmin.no/hardefakta"},
)


def ssb_series(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """SSB's lines in the shape of the others. A line this list does not name is left out, and a year with no figure is no year."""
    lines = {r["line"]: r for r in records}
    found = []
    for name, (group, title, note) in FROM_SSB.items():
        r = lines.get(name)
        values = [{"year": int(y), "value": v, "kind": MEASURED} for y, v in sorted(r["years"].items()) if v is not None] if r else []
        if values:
            found.append({"id": f"ssb-{name}", "source": SSB, "sector": "electricity", "group": group, "title": title, "unit": r["unit"], "publisher": "Statistisk sentralbyrå",
                          "page": f"https://www.ssb.no/statbank/table/{r['table']}", "data_url": r["provenance"]["source_url"], "scenario": None, "edition": f"oppdatert {_day(r['provenance']['table_updated'])}",
                          "note": note, "summed": None, "read_on": r["provenance"]["retrieved_at"][:10], "values": values})
    return found


def _day(stamp: str) -> str:
    return ".".join(reversed(stamp[:10].split("-")))


def rows(series: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """One row for each series, and one for each series and year. The second says all a figure needs by itself."""
    about, values = [], []
    for n, s in enumerate(series):
        about.append({**{k: s[k] for k in ("id", "source", "sector", "group", "title", "unit", "publisher", "page", "data_url", "scenario", "edition", "note", "summed", "read_on")}, "ordinal": n})
        values += [{"series": s["id"], "year": v["year"], "value": v["value"], "unit": s["unit"], "kind": v["kind"], "publisher": s["publisher"], "url": s["page"], "read_on": s["read_on"]} for v in s["values"]]
    return about, values


def of(read: Callable[[str], list[dict[str, Any]] | None]) -> dict[str, Any] | None:
    """The tables as one answer, or None in a build without them."""
    about, values, gaps = read(SERIES), read(VALUES), read(GAP)
    if not about or not values:
        return None
    years: dict[str, list[dict[str, Any]]] = {}
    for v in sorted(values, key=lambda v: v["year"]):
        years.setdefault(v["series"], []).append({"year": v["year"], "value": int(v["value"]) if v["value"] == int(v["value"]) else v["value"], "kind": v["kind"]})
    series = [{**{k: v for k, v in s.items() if k != "ordinal"}, "values": years[s["id"]]} for s in sorted(about, key=lambda s: s["ordinal"])]
    held = {s["sector"] for s in series} | {g["sector"] for g in gaps or []}
    return {"sectors": [{"id": k, "title": v} for k, v in SECTORS.items() if k in held], "series": series, "not_here": [{k: v for k, v in g.items() if k != "ordinal"} for g in sorted(gaps or [], key=lambda g: g["ordinal"])]}
