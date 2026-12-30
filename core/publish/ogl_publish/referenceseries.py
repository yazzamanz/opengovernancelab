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
SOURCES = {"norskpetroleum": ("oil_gas", "Norskpetroleum.no"), SSB: ("electricity", "SSB"), "nve": ("electricity", "NVE"), "statnett": ("electricity", "Statnett"), "fiskeridir": ("fishing", "Fiskeridirektoratet"),
           "dirmin": ("minerals", "Direktoratet for mineralforvaltning")}
INPUT_SOURCES = {"nve": "nve-kraftmarkedsanalyse"}   # the name the pages know a source by, where it is another (SOURCE_PAGES in core.js and plainpages.py)
PAGES = {"norskpetroleum": "https://www.norskpetroleum.no/", SSB: "https://www.ssb.no/statbank/table/08307", "nve": "https://www.nve.no/energi/analyser-og-statistikk/langsiktig-kraftmarkedsanalyse/",
         "statnett": "https://www.statnett.no/planer-for-stromnettet/langsiktig-markedsanalyse/", "fiskeridir": "https://www.fiskeridir.no/statistikk-tall-og-analyse", "dirmin": "https://www.dirmin.no/hardefakta"}

# SSB's lines (``ssb_pxweb.reference``): the picture they belong in, what a reader calls them, and what a reader must know.
_ENDED = "SSB sluttet med disse tallene etter 2019. De kommer fra Fiskeridirektoratet, som har årene etter. De to har litt ulike tall for noen av de samme årene."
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
    "salmon": ("farmed", "Oppdrettslaks, solgt", _ENDED),
    "trout": ("farmed", "Regnbueørret fra oppdrett, solgt", _ENDED),
}
FARMED = ("salmon", "trout")
# SSB's lines of power made and used in each price area (tables 14093 and 14092) come month by month. A year is the sum of its twelve months, and only a year SSB has all twelve for.
AREAS = {"no1": "Sørøst-Norge (NO1)", "no2": "Sørvest-Norge (NO2)", "no3": "Midt-Norge (NO3)", "no4": "Nord-Norge (NO4)", "no5": "Vest-Norge (NO5)"}
BY_AREA = {f"{way}-{a}": (f"power-area-{a}", f"Strøm {word} i {name}") for a, name in AREAS.items() for way, word in (("made", "laget"), ("used", "brukt"))}
_MONTHS = "Vi har lagt sammen SSBs tall for hver måned. Bare år der SSB har tall for alle tolv månedene, er med."
_OTHER = "Dette er fra en annen tabell enn tallene for hele landet (08307). De fem områdene lagt sammen trenger ikke bli det samme som tallet for hele landet."
# What issue #1120 asked for and this table does not have, with why, and where a person can look.
GAPS: tuple[dict[str, str], ...] = (
    {"id": "oil-gas-fields", "sector": "oil_gas", "title": "Tall for hvert felt", "text": "Sokkeldirektoratet har produksjon og reserver for hvert felt. Vi har bare tatt med tallene for hele sokkelen.", "url": "https://factpages.sodir.no/no/field"},
    {"id": "power-by-day", "sector": "electricity", "title": "Strøm dag for dag", "text": "Statnett viser produksjon og forbruk for hver dag. Her har vi bare med hele år, og de er fra SSB.",
     "url": "https://www.statnett.no/for-aktorer-i-kraftbransjen/tall-og-data-fra-kraftsystemet/"},
    {"id": "power-by-month", "sector": "electricity", "title": "Strøm måned for måned", "text": "SSB har tall for hver måned i hvert prisområde fra 2020. Her har vi bare med hele år.", "url": "https://www.ssb.no/statbank/table/14093"},
    {"id": "fish-farming-ahead", "sector": "fish_farming", "title": "Anslag framover", "text": "Vi har ikke funnet et anslag for årene som kommer hos Fiskeridirektoratet.", "url": "https://www.fiskeridir.no/statistikk-tall-og-analyse/data-og-statistikk-om-akvakultur"},
    {"id": "fishing-ahead", "sector": "fishing", "title": "Anslag framover", "text": "Vi har ikke funnet et anslag for fangsten. Kvotene for neste år sier hvor mye det er lov å fiske, ikke hvor mye noen venter blir fisket, så de er ikke med.", "url": "https://www.fiskeridir.no/yrkesfiske"},
    {"id": "fish-stocks", "sector": "fishing", "title": "Hvor mye fisk det er i havet", "text": "Fiskeridirektoratet viser hvor store bestandene er. De tallene er regnet ut av forskere og ikke målt, så de er ikke med her.", "url": "https://www.fiskeridir.no/statistikk-tall-og-analyse/data-og-statistikk-om-yrkesfiske/fiskebestander"},
    {"id": "fishing-places", "sector": "fishing", "title": "Der det fiskes og der fisken gyter", "text": "Redskap i sjøen og gyteområder er steder på et kart, ikke tall for hvert år. Derfor er de ikke på denne siden.",
     "url": "https://portal.fiskeridir.no/portal/apps/sites/#/yggdrasil"},
    {"id": "minerals-before", "sector": "minerals", "title": "Årene før 2016", "text": "Filene fra Direktoratet for mineralforvaltning har de siste ti årene. Eldre tall står i rapportene fra hvert år, og dem har vi ikke lest.", "url": "https://www.dirmin.no/hardefakta"},
    {"id": "minerals-deposits", "sector": "minerals", "title": "Forekomstene NGU kjenner til", "text": "Da vi prøvde 27., 28. og 29. desember 2026, svarte NGU med en feil (503) da vi spurte hva programmer får lese hos dem. Da leser vi ikke kartet deres.",
     "url": "https://geo.ngu.no/kart/mineralressurser_mobil/?lang=nor"},
    {"id": "minerals-ahead", "sector": "minerals", "title": "Anslag framover", "text": "Vi har ikke funnet et anslag for årene som kommer hos Direktoratet for mineralforvaltning.", "url": "https://www.dirmin.no/kunnskap-og-statistikk"},
)


def ssb_series(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """SSB's lines in the shape of the others. A line this list does not name is left out, and a year with no figure is no year."""
    lines = {r["line"]: r for r in records}
    found = []
    for name, (group, title, note) in FROM_SSB.items():
        r = lines.get(name)
        values = [{"year": int(y), "value": v, "kind": MEASURED} for y, v in sorted(r["years"].items()) if v is not None] if r else []
        if values:
            found.append({"id": f"ssb-{name}", "source": SSB, "sector": "fish_farming" if name in FARMED else "electricity", "group": group, "title": title, "unit": r["unit"], "publisher": "Statistisk sentralbyrå",
                          "page": f"https://www.ssb.no/statbank/table/{r['table']}", "data_url": r["provenance"]["source_url"], "scenario": None, "edition": f"oppdatert {_day(r['provenance']['table_updated'])}",
                          "note": note, "summed": None, "read_on": r["provenance"]["retrieved_at"][:10], "values": values})
    for name, (group, title) in BY_AREA.items():
        r = lines.get(name)
        values = [{"year": y, "value": total, "kind": MEASURED} for y, total in whole_years(r["months"])] if r and "months" in r else []
        if values:
            found.append({"id": f"ssb-{name}", "source": SSB, "sector": "electricity", "group": group, "title": title, "unit": r["unit"], "publisher": "Statistisk sentralbyrå",
                          "page": f"https://www.ssb.no/statbank/table/{r['table']}", "data_url": r["provenance"]["source_url"], "scenario": None, "edition": f"tabell {r['table']}, oppdatert {_day(r['provenance']['table_updated'])}",
                          "note": _OTHER, "summed": _MONTHS, "read_on": r["provenance"]["retrieved_at"][:10], "values": values})
    return found


def whole_years(months: Mapping[str, float | None]) -> list[tuple[int, float]]:
    """``2020M01``: figure -> (year, the sum of its months), for each year that has a figure for all twelve. A month with no figure leaves its year out; it is never nought."""
    years = sorted({int(m[:4]) for m in months})
    return [(y, sum(months[f"{y}M{n:02d}"] for n in range(1, 13))) for y in years if all(months.get(f"{y}M{n:02d}") is not None for n in range(1, 13))]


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
