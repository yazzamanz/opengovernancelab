"""What SIM Norge starts from, for the whole country: SSB's own cells (the owner, 26 December 2026).

Two kinds of record:

- ``simulation_figure``: one line of ``FIGURES``, with SSB's figure for every year asked for. A line with ``adds`` is the sum over the
  codes of that one variable, which SSB gives no total for; the record says so.
- ``simulation_age``: the residents of one age on 1 January in every year of SSB's projection, in the main alternative and in the one
  with no migration, and as registered in the years of ``HELD_AGAINST`` (``alternative`` is then null). Women and men are added.

The connector works nothing out from them. What is reckoned, and how, is in the build (``ogl_publish.simulator``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .state_services import _asked, _provenance

FIGURE, AGE = "simulation_figure", "simulation_age"
PROJECTED, REGISTERED = "14740", "07459"
MAIN, NO_MIGRATION = ALTERNATIVES = ("MMM", "MM0")
LAST = "from(2010)"                                              # the years the model is held against, and the ten years of growth before it starts
HELD_AGAINST = ("2010", "2016", "2019", "2025")
OUTLAY = {"Sektor": ["C_OFF"]}                                   # what the public sector spends, by purpose
AIR = {"UtslpEnergivare": ["VT0"], "UtslpKomp": ["A10"]}
TRADE = {"Land": ["00"]}
AGES = {"15-19": "15-19", "20-24": "20-24", "25-39": "25-39", "40-54": "40-54", "55-66": "55-66", "67-74": "67-74"}

# The id of a line -> SSB's table, the contents code, the value codes of the other variables, the variable whose codes are added, and the years.
FIGURES: dict[str, dict[str, Any]] = {
    "value": {"table": "09189", "contents": "Priser", "select": {"Makrost": ["bnpb.nr23_9fn"]}},
    "value_fixed": {"table": "09189", "contents": "Faste", "select": {"Makrost": ["bnpb.nr23_9fn"]}},
    "hours": {"table": "09174", "contents": "Timeverk", "select": {"NACE": ["nr23_6fn"]}},
    "workers": {"table": "09174", "contents": "Sysselsatte", "select": {"NACE": ["nr23_6"]}},
    "work_years": {"table": "09174", "contents": "SysselsattNorm", "select": {"NACE": ["nr23_6"]}},
    "care_work_years": {"table": "09174", "contents": "SysselsattNorm", "select": {"NACE": ["pub2X86_88"]}},
    "growth_ahead": {"table": "12880", "contents": "BNPFastland", "select": {}},
    "prices_ahead": {"table": "12880", "contents": "KPI", "select": {}},
    "oil_price_ahead": {"table": "12880", "contents": "OljePrisKr", "select": {}},
    "spent": {"table": "14669", "contents": "Belop", "select": {**OUTLAY, "Art": ["E"], "Formaal": ["0"]}},
    "spent_health": {"table": "14669", "contents": "Belop", "select": {**OUTLAY, "Art": ["E"], "Formaal": ["07"]}},
    "spent_education": {"table": "14669", "contents": "Belop", "select": {**OUTLAY, "Art": ["E"], "Formaal": ["09"]}},
    "spent_families": {"table": "14669", "contents": "Belop", "select": {**OUTLAY, "Art": ["E"], "Formaal": ["104"]}},
    "spent_sick": {"table": "14669", "contents": "Belop", "select": {**OUTLAY, "Art": ["E"], "Formaal": ["101"]}},
    "spent_old": {"table": "14669", "contents": "Belop", "select": {**OUTLAY, "Art": ["E"], "Formaal": ["102"]}},
    "paid_sick": {"table": "14669", "contents": "Belop", "select": {**OUTLAY, "Art": ["B6"], "Formaal": ["101"]}},
    "paid_old": {"table": "14669", "contents": "Belop", "select": {**OUTLAY, "Art": ["B6"], "Formaal": ["102"]}},
    "gases": {"table": "13931", "contents": "UtslippCO2ekvival", "select": {**AIR, "UtslpTilLuft": ["0"]}, "years": "*"},
    "gases_oil": {"table": "13931", "contents": "UtslippCO2ekvival", "select": {**AIR, "UtslpTilLuft": ["1"]}},
    "gases_farms": {"table": "13931", "contents": "UtslippCO2ekvival", "select": {**AIR, "UtslpTilLuft": ["7"]}},
    "bought": {"table": "08809", "contents": "Verdi", "select": {**TRADE, "ImpEks": ["1"], "SITC": ["-"]}},
    "bought_food": {"table": "08809", "contents": "Verdi", "select": {**TRADE, "ImpEks": ["1"], "SITC": ["0", "1"]}, "adds": "SITC"},
    "bought_goods": {"table": "08809", "contents": "Verdi", "select": {**TRADE, "ImpEks": ["1"], "SITC": ["78", "8"]}, "adds": "SITC"},
    "bought_other": {"table": "08809", "contents": "Verdi", "select": {**TRADE, "ImpEks": ["1"], "SITC": ["3", "4", "9"]}, "adds": "SITC"},
    "sold": {"table": "08809", "contents": "Verdi", "select": {**TRADE, "ImpEks": ["2"], "SITC": ["-"]}},
    "sold_oil": {"table": "08809", "contents": "Verdi", "select": {**TRADE, "ImpEks": ["2"], "SITC": ["33", "34"]}, "adds": "SITC"},
    "sold_power": {"table": "08809", "contents": "Verdi", "select": {**TRADE, "ImpEks": ["2"], "SITC": ["35"]}},
    "sold_fish": {"table": "09283", "contents": "Verdi", "select": {**TRADE, "VareGrupper1": ["000"]}},
    "sold_farmed": {"table": "09283", "contents": "Verdi", "select": {**TRADE, "VareGrupper1": ["110", "160"]}, "adds": "VareGrupper1"},
    "water_power": {"table": "08307", "contents": "VannKraft", "select": {}, "years": "from(1991)"},
    "wheat": {"table": "07480", "contents": "Hvete", "select": {}, "years": "from(1995)"},
    "barley": {"table": "07480", "contents": "Bygg", "select": {}, "years": "from(1995)"},
    "oats": {"table": "07480", "contents": "Havre", "select": {}, "years": "from(1995)"},
    **{f"at_work_{age}": {"table": "06445", "contents": "Sysselsatte", "select": {"Region": ["0"], "Kjonn": ["0"], "Alder": [code]}} for age, code in AGES.items()},
}


def figures(retrieved_at: str, get=pxweb.ask, lines: Mapping[str, Mapping[str, Any]] = FIGURES) -> list[dict[str, Any]]:
    """One record for each line. A year SSB leaves without a figure is ``None``, and so is a sum that lacks a part; never zero."""
    records = []
    for name, line in lines.items():
        url, dataset = _asked(get, line["table"], {**line["select"], "ContentsCode": [line["contents"]], "Tid": line.get("years", LAST)})
        split = [v for v, size in zip(dataset["id"], dataset["size"]) if v != "Tid" and size > 1]
        if split != ([line["adds"]] if line.get("adds") else []):
            raise SourceError(f"SSB table {line['table']}: {name} came back split by {', '.join(split) or 'nothing'}")
        parts: dict[str, list[float | None]] = {}
        for codes, value in pxweb.cells(dataset):
            parts.setdefault(dict(zip(dataset["id"], codes))["Tid"], []).append(value)
        records.append({"type": FIGURE, "id": f"ssb:simulation:{name}", "line": name, "table": line["table"], "contents_code": line["contents"],
                        "contents_label": pxweb.labels(dataset, "ContentsCode").get(line["contents"], line["contents"]), "added_over": line.get("adds"),
                        "cell": dict(line["select"]), "years": {year: None if None in values else round(sum(values), 6) for year, values in sorted(parts.items())},
                        "provenance": _provenance(url, dataset, retrieved_at)})
    return records


def ages(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    """The residents of every age, one record per age: in both alternatives of the projection for every year, and as registered."""
    records = []
    both = {"Kjonn": ["1", "2"], "Alder": "*"}
    for alternative, table, select in (*((a, PROJECTED, {**both, "InnvandrLandbakgr": ["00"], "Framskriv": [a], "ContentsCode": ["Folkemengde"], "Tid": "*"}) for a in ALTERNATIVES),
                                       (None, REGISTERED, {"Region": ["0"], **both, "ContentsCode": ["Personer1"], "Tid": list(HELD_AGAINST)})):
        url, dataset = _asked(get, table, select)
        found: dict[str, dict[str, int]] = {}
        for codes, value in pxweb.cells(dataset):
            if value is None:
                raise SourceError(f"SSB table {table}: a number of residents is missing")
            cell = dict(zip(dataset["id"], codes))
            years = found.setdefault(cell["Alder"], {})
            years[cell["Tid"]] = years.get(cell["Tid"], 0) + value
        records += [{"type": AGE, "id": f"ssb:simulation-age:{alternative or 'registered'}:{age}", "alternative": alternative, "age": int(age.rstrip("+")), "and_older": age.endswith("+"), "table": table,
                     "years": dict(sorted(years.items())), "provenance": _provenance(url, dataset, retrieved_at)} for age, years in sorted(found.items())]
    return records
