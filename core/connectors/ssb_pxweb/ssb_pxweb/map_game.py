"""What SIM Norge on the map starts from beside the figures of ``simulation``: SSB's own cells (issue #1181, part 3).

Three kinds of record:

- ``map_figure``: one line of ``LINES``, read and added as a line of ``simulation.FIGURES``.
- ``map_trade``: what Norway sold to or bought from one country or part of the world in the newest year, by two-digit group of goods (SITC).
- ``map_made``: what the mainland exports of one county were, by SSB's groups of goods, in the newest year.

The connector puts nothing in groups of its own. That, and what is reckoned, is in the build (``ogl_publish.mapfigures``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .simulation import _selection, figures
from .state_services import _asked, _provenance

FIGURE, TRADE, MADE = "map_figure", "map_trade", "map_made"
TRADED, MADE_IN = "08809", "10482"
WAYS = {"bought": "1", "sold": "2"}
# SSB's codes: all countries, Europe and Asia as wholes, and the countries that are shown by themselves.
PLACES = ("00", "10", "40", "GB", "DE", "NL", "SE", "PL", "FR", "DK", "BE", "FI", "US", "CN")
NEWEST, LATEST = "top(1)", "top(9)"
TRADE_ASKED = {"ImpEks": list(WAYS.values()), "Land": list(PLACES), "SITC": "*", "ContentsCode": ["Verdi"], "Tid": NEWEST}
MADE_ASKED = {"Region": "*", "SITC": "*", "ContentsCode": ["Verdi"], "Tid": NEWEST}
KOSTRA = {"KOKkommuneregion0000": ["EAK"], "KOKregnskapsomfa0000": ["A"], "KOKart0000": ["AGD10"]}
OFFICE = {"MaaleMetode": ["11"], "Yrke": ["24", "33", "4"], "Kjonn": ["0"], "AvtaltVanlig": ["0"]}

LINES: dict[str, dict[str, Any]] = {
    "homes_finished": {"table": "05940", "contents": "Fullforte", "select": {"Region": ["0"]}, "years": "*"},
    "building_workers": {"table": "11153", "contents": "Sysselsatt", "select": {"Kjonn": ["0"], "NACE2007": ["41-43"]}},
    "low_income": {"table": "10459", "contents": "Antall", "select": {"Alder": ["999A"]}},
    "social_help": {"table": "05973", "contents": "SosHjelp", "select": {"KommStorleik": ["L"]}},
    "rent_one_room": {"table": "09895", "contents": "Husleie", "select": {"Soner2": ["00"], "AntRom": ["1"]}},
    "care_places": {"table": "09929", "contents": "Plassar", "select": {"Region": ["0N"], "Eigarforhold": ["0"]}},
    "care_day_cost": {"table": "12209", "contents": "KOSBDU253261oppd0000", "select": {"KOKkommuneregion0000": ["EAK"]}},
    "school_cost": {"table": "12367", "contents": "KOSbelop0000", "select": {**KOSTRA, "KOKfunksjon0000": ["202", "222", "223"]}, "adds": "KOKfunksjon0000"},
    "after_school_cost": {"table": "12367", "contents": "KOSbelop0000", "select": {**KOSTRA, "KOKfunksjon0000": ["215"]}},
    "upper_school_cost": {"table": "12368", "contents": "KOSbelop0000", "select": {"KOKfylkesregion0000": ["EAFK"], "KOKregnskapsomfa0000": ["A"], "KOKart0000": ["AGD10"], "KOKfunksjon0000": ["FGF7"]}},
    "university_cost": {"table": "14669", "contents": "Belop", "select": {"Sektor": ["C_OFF"], "Art": ["E"], "Formaal": ["094"]}},
    "office_state": {"table": "11418", "contents": "Manedslonn", "select": {**OFFICE, "Sektor": ["6100"]}, "adds": "Yrke"},
    "office_kommuner": {"table": "11418", "contents": "Manedslonn", "select": {**OFFICE, "Sektor": ["6500"]}, "adds": "Yrke"},
}


def _by(get, table: str, select: Mapping[str, Any], *kept: str) -> tuple[str, dict[str, Any], str, dict[tuple[str, ...], float | None]]:
    """The cells of one table for its newest year, by the codes of the variables ``kept``."""
    url, dataset = _asked(get, table, select)
    if split := [v for v, size in zip(dataset["id"], dataset["size"]) if v not in kept and size > 1]:
        raise SourceError(f"SSB table {table}: the cells came back split by {', '.join(split)}")
    found, year = {}, ""
    for codes, value in pxweb.cells(dataset):
        cell = dict(zip(dataset["id"], codes))
        year = cell["Tid"]
        found[tuple(cell[v] for v in kept)] = value
    return url, dataset, year, found


def trade(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    url, dataset, year, found = _by(get, TRADED, TRADE_ASKED, "ImpEks", "Land", "SITC")
    names = pxweb.labels(dataset, "Land")
    kept = sorted({goods for _, _, goods in found if len(goods) == 2 or goods == "-"})
    return [{"type": TRADE, "id": f"ssb:map-trade:{way}:{place}", "way": way, "place": place, "name": names[place], "year": year, "table": TRADED, "unit": "1 000 kr",
             "goods": {goods: found[code, place, goods] for goods in kept}, "provenance": _provenance(url, dataset, retrieved_at)} for way, code in WAYS.items() for place in PLACES]


def made(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    """The counties of the newest year. A county that is no more has no figure there, and is left out."""
    url, dataset, year, found = _by(get, MADE_IN, MADE_ASKED, "Region", "SITC")
    names, goods = pxweb.labels(dataset, "Region"), pxweb.labels(dataset, "SITC")
    rows = {place: {code: found[place, code] for code in goods} for place in names}
    return [{"type": MADE, "id": f"ssb:map-made:{place}", "place": place, "name": names[place], "year": year, "table": MADE_IN, "unit": "mill. kr", "goods": row,
             "goods_names": {code: name.replace("¬", "").strip() for code, name in goods.items()}, "provenance": _provenance(url, dataset, retrieved_at)} for place, row in rows.items() if any(row.values())]


def _lines() -> dict[str, dict[str, Any]]:
    return {name: {"years": LATEST, **line} for name, line in LINES.items()}


def questions() -> list[tuple[str, dict[str, Any]]]:
    return [*((line["table"], _selection(line)) for line in _lines().values()), (TRADED, TRADE_ASKED), (MADE_IN, MADE_ASKED)]


def read(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    lines = [{**r, "type": FIGURE, "id": f"ssb:map:{r['line']}"} for r in figures(retrieved_at, get, _lines())]
    return [*lines, *trade(retrieved_at, get), *made(retrieved_at, get)]
