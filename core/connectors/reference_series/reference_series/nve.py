"""What NVE expects of electricity in Norway, from the workbook that comes with its newest long-term analysis.

Only NVE's base case is taken, and only the years ahead: the workbook also has 2023, as statistics and
for production as it would be with normal weather, but SSB is the source here for what was measured. The site asks for
20 seconds between two questions, so the four take over a minute.
"""

from __future__ import annotations

import re

from public_services.http import SourceError

from .common import FORECAST, Found, Get, Series, link_to, page, sheets, words

START = "https://www.nve.no/energi/analyser-og-statistikk/langsiktig-kraftmarkedsanalyse/"
PUBLISHER = "Norges vassdrags- og energidirektorat (NVE)"
MADE, USED = "Produksjon i Norden", "Forbruk i Norden"
UNIT = "TWh"
PRODUCTION = (("Sum", "production", "Strøm laget i Norge"), ("Vannkraft", "water", "Vannkraft"), ("Vindkraft på land", "wind", "Vindkraft på land"), ("Havvind", "sea-wind", "Vindkraft til havs"), ("Solkraft", "sun", "Solkraft"))
USE = (("Sum", "use", "Strøm brukt i Norge"), ("Landbasert industri", "industry", "Industri på land"), ("Transport", "transport", "Transport"), ("Datasentre", "data-centres", "Datasentre"), ("Petroleums-næringen", "petroleum", "Olje- og gassnæringen"))
NOTES = {"production": "Tallene gjelder et år med vanlig vær.", "use": "Tapet i strømnettet er med."}


def norway(rows: list[dict[str, str | float]], title: str) -> dict[str, dict[int, float]]:
    """The first table of a sheet: its columns by heading, with the years of the base case for Norway."""
    if not str(rows[0].get("A", "")).startswith(title) or "[TWh]" not in str(rows[0]["A"]) or [rows[1].get("A"), rows[1].get("B")] != ["Land", "År"] or rows[2].get("A") != "Norge":
        raise SourceError(f"NVE's workbook: the table {title} has another shape than before")
    heads = {letter: str(name) for letter, name in rows[1].items() if letter not in "AB"}
    found: dict[str, dict[int, float]] = {name: {} for name in heads.values()}
    for n, row in enumerate(rows[2:]):
        if n and (row.get("A") or not row):
            break
        if year := re.fullmatch(r"B(20\d\d)", str(row.get("B"))):
            for letter, name in heads.items():
                if isinstance(row.get(letter), float):
                    found[name][int(year[1])] = round(row[letter], 6)
    return found


def read(get: Get) -> Found:
    tree = page(get(START))
    analyses = sorted({m[1]: a.get("href") for a in tree.iter("a") if (m := re.search(r"/langsiktig-kraftmarkedsanalyse-(20\d\d)/?$", a.get("href") or ""))}.items())
    if not analyses:
        raise SourceError(f"{START}: found no analysis")
    at = link_to(tree, START, rf"/langsiktig-kraftmarkedsanalyse-{analyses[-1][0]}/?$")[0]
    own = page(get(at))
    edition = words(own.xpath("//h1")[0])
    book = link_to(own, at, r"/vedlegg[^/]*\.xlsx$")[0]
    held = sheets(get(book), (MADE, USED))
    made, used = norway(held[MADE], "Kraftproduksjon i Norden"), norway(held[USED], "Kraftforbruk i Norden")
    series = []
    for table, wanted, group in ((made, PRODUCTION, "power-production-ahead"), (used, USE, "power-use-ahead")):
        for name, key, title in wanted:
            if len(table.get(name, {})) < 3:
                raise SourceError(f"NVE's workbook: no figures ahead for {name}")
            series.append(Series(f"nve-{key}", "electricity", group, title, UNIT, PUBLISHER, at, tuple((y, v, FORECAST) for y, v in sorted(table[name].items())), book, "basisbanen", edition, NOTES.get(key)))
    return Found("nve", (START, at, book), "Kilde: Norges vassdrags- og energidirektorat (NVE)", None, False,
                 "NVE states NLOD for what lies on api.nve.no. The workbook lies elsewhere, and no licence was found beside it (read on 2026-12-28).", tuple(series))
