"""What Statnett expects of electricity in Norway, from the key figures that come with its newest long-term market analysis.

Statnett has one middle course and three others for how much electricity is used. All are forecasts, the first year too.
"""

from __future__ import annotations

import re

from public_services.http import SourceError

from .common import FORECAST, Found, Get, Series, link_to, page, sheets

PAGE = "https://www.statnett.no/planer-for-stromnettet/langsiktig-markedsanalyse/"
PUBLISHER = "Statnett"
BOTH, USES = "Forbruk og produksjon Norden", "Norsk forbruk"
UNIT = "TWh"
MIDDLE = "Medium"
PRODUCTION = (("Sum produksjon", "production", "Strøm laget i Norge"), ("Vannkraft", "water", "Vannkraft"), ("Landvind", "wind", "Vindkraft på land"), ("Havvind", "sea-wind", "Vindkraft til havs"), ("Solkraft", "sun", "Solkraft"))
USE = (("Sum forbruk", "use", "Strøm brukt i Norge"), ("Kraftintensiv industri og næring", "industry", "Industri og næring som bruker mye strøm"), ("Transport", "transport", "Transport"), ("Datasenter", "data-centres", "Datasentre"),
       ("Petroleum", "petroleum", "Olje- og gassnæringen"))
OTHERS = {"Lav vekst": "low", "Høy med overskudd": "high-surplus", "Høy med underskudd": "high-deficit"}
NOTES = {"production": "Tallene er et snitt for år med ulikt vær.", "use": "Tapet i strømnettet er med."}
LETTERS = "DEFGHIJKLMNOPQRSTUVWXYZ"

Rows = list[dict[str, "str | float"]]


def block(rows: Rows, name: str) -> dict[str, dict[int, float]]:
    """The table that has ``name`` in column B: its lines by the words in column C, with the years above it."""
    at = [n for n, row in enumerate(rows) if row.get("B") == name and row.get("C")]
    if len(at) != 1 or not at[0]:
        raise SourceError(f"Statnett's workbook: {len(at)} tables called {name}, not one")
    years: dict[str, int] = {}
    for letter in LETTERS:
        year = rows[at[0] - 1].get(letter)
        if not isinstance(year, float) or not 2000 < year < 2101 or year <= max(years.values(), default=0):
            break
        years[letter] = int(year)
    found: dict[str, dict[int, float]] = {}
    for n, row in enumerate(rows[at[0]:]):
        if n and (row.get("B") in (*OTHERS, MIDDLE, "Sverige") or isinstance(row.get("D"), float) and not row.get("C")):
            break
        if row.get("C"):
            found[str(row["C"])] = {year: round(row[letter], 6) for letter, year in years.items() if isinstance(row.get(letter), float)}
    return found


def _is(rows: Rows, says: str) -> None:
    top = " ".join(str(row.get("B", "")) for row in rows[1:4])
    if says not in top or "gjennomsnittlig TWh" not in top:
        raise SourceError(f"Statnett's workbook: a sheet no longer says {says} and TWh")


def read(get: Get) -> Found:
    book, called = link_to(page(get(PAGE)), PAGE, r"/nokkeltall-langsiktig-markedsanalyse-[^/]*\.xlsx$")
    named = re.search(r"Langsiktig markedsanalyse (\d{4}-\d{4})", called)
    if not named:
        raise SourceError(f"{PAGE}: the key figures are called {called}")
    held = sheets(get(book), (BOTH, USES))
    _is(held[BOTH], f"- {MIDDLE}")
    _is(held[USES], "forbruksutvikling")
    middle = block(held[BOTH], "Norge")
    others = {name: block(held[USES], name).get("Sum forbruk", {}) for name in OTHERS}
    series = []

    def put(key: str, group: str, title: str, years: dict[int, float], scenario: str) -> None:
        if len(years) < 3:
            raise SourceError(f"Statnett's workbook: no figures ahead for {title} ({scenario})")
        series.append(Series(f"statnett-{key}", "electricity", group, title, UNIT, PUBLISHER, PAGE, tuple((y, v, FORECAST) for y, v in sorted(years.items())), book, scenario, f"Langsiktig markedsanalyse {named[1]}",
                             NOTES.get(key.split("-")[0])))

    for wanted, group in ((PRODUCTION, "power-production-ahead"), (USE, "power-use-ahead")):
        for name, key, title in wanted:
            put(key, group, title, middle.get(name, {}), MIDDLE)
    for name, key in OTHERS.items():
        put(f"use-{key}", "power-use-ahead", "Strøm brukt i Norge", others[name], name)
    return Found("statnett", (PAGE, book), "Kilde: Statnett", None, False, "No licence was found on the page or in the workbook (read on 2026-12-28).", tuple(series))
