"""Electricity in Norway year by year, for the table of reference series: made, bought, sold and used (issue #1120). SSB's own cells, and nothing is worked out here.

One record of type ``reference_line`` for each line. A year SSB has no figure for is ``None``. Table 08307 has every fifth year before 1960, and those are the years the record has.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .state_services import _asked, _provenance

LINE = "reference_line"
BALANCE, USERS = "08307", "14489"
# The id of a line -> the contents code in 08307, and the user group in 14489.
MADE = {"production": "ProdTotal", "water": "VannKraft", "wind": "VindKraft", "sun": "Solkraft", "heat": "VarmeKraft", "bought": "Import", "sold": "Eksport", "use": "Bruttoforbruk"}
USED = {"households": "4", "industry": "2.2", "petroleum": "2.12", "transport": "3.01", "information": "3.04"}
QUESTIONS = ((BALANCE, "ContentsCode", MADE, {"ContentsCode": list(MADE.values()), "Tid": "*"}),
             (USERS, "Forbrukargruppe", USED, {"Forbrukargruppe": list(USED.values()), "ContentsCode": ["Forbruk"], "Tid": "*"}))


def questions() -> list[tuple[str, dict[str, Any]]]:
    return [(table, select) for table, _, _, select in QUESTIONS]


def read(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    records = []
    for table, by, lines, select in QUESTIONS:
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
            contents = code if by == "ContentsCode" else "Forbruk"
            if units.get(contents, {}).get("base") != "GWh":
                raise SourceError(f"SSB table {table}: the unit of {contents} is not GWh")
            records.append({"type": LINE, "id": f"ssb:reference:{name}", "line": name, "table": table, "label": labels.get(code, code), "unit": "GWh", "years": dict(sorted(years[code].items())), "provenance": _provenance(url, dataset, retrieved_at)})
    return records
