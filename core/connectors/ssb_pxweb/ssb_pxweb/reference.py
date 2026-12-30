"""Electricity in Norway and farmed fish year by year, for the table of reference series (issue #1120). SSB's own cells, and nothing is worked out here.

One record of type ``reference_line`` for each line. A year SSB has no figure for is ``None``. Table 08307 has every fifth year before 1960, and those are the years the record has. Table 07326
on farmed fish ended with 2019; Fiskeridirektoratet, whose figures they are, has the years after (the connector ``reference_series``). Tables 14093 and 14092 give power made and used in each
price area month by month, from 2020; their lines have ``months`` (``2020M01``: MWh) in place of ``years``, and a month SSB has no figure for is ``None`` there too.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .state_services import _asked, _provenance

LINE = "reference_line"
BALANCE, USERS, FARMED, AREA_MADE, AREA_USED = "08307", "14489", "07326", "14093", "14092"
# The id of a line -> the contents code in 08307, and the user group in 14489.
MADE = {"production": "ProdTotal", "water": "VannKraft", "wind": "VindKraft", "sun": "Solkraft", "heat": "VarmeKraft", "bought": "Import", "sold": "Eksport", "use": "Bruttoforbruk"}
USED = {"households": "4", "industry": "2.2", "petroleum": "2.12", "transport": "3.01", "information": "3.04"}
FISH = {"salmon": "80", "trout": "82A"}
AREAS = ("NO1", "NO2", "NO3", "NO4", "NO5")   # the price areas, as SSB codes them
MADE_IN = {f"made-{a.lower()}": a for a in AREAS}
USED_IN = {f"used-{a.lower()}": a for a in AREAS}
# Table, the variable the lines are codes of, the lines, the unit, and what is asked.
QUESTIONS = ((BALANCE, "ContentsCode", MADE, "GWh", {"ContentsCode": list(MADE.values()), "Tid": "*"}),
             (USERS, "Forbrukargruppe", USED, "GWh", {"Forbrukargruppe": list(USED.values()), "ContentsCode": ["Forbruk"], "Tid": "*"}),
             (FARMED, "Fiskeslag", FISH, "tonn", {"Region": ["0"], "Fiskeslag": list(FISH.values()), "ContentsCode": ["Mengde"], "Tid": "*"}),
             (AREA_MADE, "Prisomraade", MADE_IN, "MWh", {"Prisomraade": list(MADE_IN.values()), "ContentsCode": ["ProdTotal"], "Tid": "*"}),
             (AREA_USED, "Prisomraade", USED_IN, "MWh", {"Prisomraade": list(USED_IN.values()), "Forbrukargruppe": ["0"], "ContentsCode": ["ForbrukTotal"], "Tid": "*"}))


def questions() -> list[tuple[str, dict[str, Any]]]:
    return [(table, select) for table, _, _, _, select in QUESTIONS]


def read(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    records = []
    for table, by, lines, unit, select in QUESTIONS:
        url, dataset = _asked(get, table, select)
        if split := [v for v, size in zip(dataset["id"], dataset["size"]) if v not in (by, "Tid") and size > 1]:
            raise SourceError(f"SSB table {table}: the lines came back split by {', '.join(split)}")
        units: Mapping[str, Any] = dataset["dimension"]["ContentsCode"]["category"].get("unit") or {}
        years: dict[str, dict[str, float | None]] = {}
        for codes, value in pxweb.cells(dataset):
            cell = dict(zip(dataset["id"], codes))
            years.setdefault(cell[by], {})[cell["Tid"]] = value
        labels = pxweb.labels(dataset, by)
        for name, code in lines.items():
            contents = code if by == "ContentsCode" else select["ContentsCode"][0]
            if units.get(contents, {}).get("base") != unit:
                raise SourceError(f"SSB table {table}: the unit of {contents} is not {unit}")
            found = dict(sorted(years[code].items()))
            monthly = [t for t in found if "M" in t]
            if monthly and len(monthly) != len(found):
                raise SourceError(f"SSB table {table}: years and months in one line")
            records.append({"type": LINE, "id": f"ssb:reference:{name}", "line": name, "table": table, "label": labels.get(code, code), "unit": unit, "months" if monthly else "years": found,
                            "provenance": _provenance(url, dataset, retrieved_at)})
    return records
