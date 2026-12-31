"""What the country has, how people fare, and what it lives by: one figure for the whole country in each line (the owner, 26 December 2026).

One record of type ``country_figure`` for each line of ``FIGURES``, with SSB's own figure for the last ten years SSB has. A line
with ``adds`` is the sum over the codes of that one variable, which SSB gives no total for; the record says so. Which part of the
Twin a figure belongs to, and what it is called there, is decided in the build (``ogl_publish.perspectives``) and not here.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .state_services import LAST_TEN, WHOLE, _asked, _provenance

FIGURE = "country_figure"
PUBLIC = {"Sektor": ["C_OFF"], "Art": ["E"]}
LAND = {"Region": ["0"]}

# The id of a line -> SSB's table, the contents code, the value codes of the other variables, and the variable whose codes are added.
FIGURES: dict[str, dict[str, Any]] = {
    "sysselsatte": {"table": "09174", "contents": "Sysselsatte", "select": {"NACE": ["nr23_6"]}},
    "offentlig-formue": {"table": "10788", "contents": "Beholdning", "select": {"Sektor": ["S13"], "Finanspost": ["BF9"], "Motsektor": ["S0"]}},
    "offentlige-utgifter": {"table": "14669", "contents": "Belop", "select": {**PUBLIC, "Formaal": ["0"]}},
    "kraft-laget": {"table": "08307", "contents": "ProdTotal", "select": {}},
    "kraft-brukt": {"table": "08307", "contents": "Nettoforbruk", "select": {}},
    "korn": {"table": "07479", "contents": "Korn", "select": {}},
    "jordbruksareal": {"table": "12659", "contents": "Jordbruksareal", "select": {"Region": ["0N"], "Driftsform": ["00"]}},
    "boliger": {"table": "06265", "contents": "Boliger", "select": {**LAND, "BygnType": "*"}, "adds": "BygnType"},
    "boliger-fullfoert": {"table": "05940", "contents": "Fullforte", "select": {**LAND, "Byggeareal": "*"}, "adds": "Byggeareal"},
    "trangbodd": {"table": "14902", "contents": "PersonerProsent", "select": {**LAND, "Trangboddhet": ["1"]}},
    "hoeyere-utdanning": {"table": "08921", "contents": "PersonPros", "select": {**LAND, "Kjonn": ["0"], "Alder": ["00000"], "UtdanNivaa": ["03a", "04a"]}, "adds": "UtdanNivaa"},
    "utdanning-utgifter": {"table": "14669", "contents": "Belop", "select": {**PUBLIC, "Formaal": ["09"]}},
    "klimagasser": {"table": "13931", "contents": "UtslippCO2ekvival", "select": {"UtslpTilLuft": ["0"], "UtslpEnergivare": ["VT0"], "UtslpKomp": ["A10"]}},
    "vernet-areal": {"table": "08936", "contents": "VernetAreal", "select": {**LAND, "VerneOmrader": ["0"]}},
    "levealder": {"table": "05375", "contents": "Levetid", "select": {"Kjonn": ["0"], "Alder": ["000"]}},
    "helse-utgifter": {"table": "14669", "contents": "Belop", "select": {**PUBLIC, "Formaal": ["07"]}},
    "uten-fastlege": {"table": "12005", "contents": "KOSantallpasient0001", "select": WHOLE},
    "tannlege-udekket": {"table": "06182", "contents": "Omsorg", "select": {"Omsorgstype": ["616"], "Kjonn": ["0"], "Alder": ["999"]}},
    "lavinntekt": {"table": "10459", "contents": "EU60", "select": {"Alder": ["999A"]}},
    "lavinntekt-barn": {"table": "10459", "contents": "EU60", "select": {"Alder": ["00-17"]}},
    "vann-avbrudd": {"table": "11787", "contents": "KOSVREGgjsnavbru0000", "select": WHOLE},
    "vann-lekkasje": {"table": "11787", "contents": "KOSVREGLekkVann0000", "select": WHOLE},
    "vann-oevelse": {"table": "11787", "contents": "KOSVREGBeredskap0000", "select": WHOLE},
    "forsvar-utgifter": {"table": "14669", "contents": "Belop", "select": {**PUBLIC, "Formaal": ["02"]}},
    "vold": {"table": "08484", "contents": "AnmLovbrPer1000", "select": {"LovbruddKrim": ["4AAAAA-4ZZZZz"]}},
    "trafikkdrepte": {"table": "06752", "contents": "SkaddDrept", "select": {"Skadegrad": ["01"]}},
    "tillit-rettsvesen": {"table": "13834", "contents": "AndelHoyTillit", "select": {"Tillit": ["03"], "Alder": ["999"], "Kjonn": ["0"]}},
    "tillit-politisk": {"table": "13834", "contents": "AndelHoyTillit", "select": {"Tillit": ["04"], "Alder": ["999"], "Kjonn": ["0"]}},
    "bnp-fastland": {"table": "09189", "contents": "Faste", "select": {"Makrost": ["bnpb.nr23_9fn"]}},
    "neet": {"table": "12423", "contents": "BosatteProsent", "select": {"Kjonn": ["0"], "Alder": ["15-29"], "UtdNivaa": ["TOT"], "InnvandrKat": ["A-G"], "HovArbStyrkStatus": ["NEET2"]}},
    "eksport": {"table": "07336", "contents": "Lpriser", "select": {"Produkter": ["nrtot"]}},
    "eksport-olje": {"table": "07336", "contents": "Lpriser", "select": {"Produkter": ["puboljegs"]}},
    "import": {"table": "09189", "contents": "Priser", "select": {"Makrost": ["imp.nrtot"]}},
    # What people notice in their own lives, for "Landet nå og framover" on the front page (the owner, 31 December 2026)
    "fruktbarhet": {"table": "04232", "contents": "SamlFruktbarhets", "select": LAND},
    "sykefravaer": {"table": "12441", "contents": "Sykdom", "select": {"Kjonn": ["0"], "NACE2007": ["00-99"], "Sykefraver2": ["Alt"]}},
    "reallonn": {"table": "14858", "contents": "ReallonnEndring", "select": {}},
    "priser": {"table": "14709", "contents": "KpiIndMnd", "select": {"Maaned": ["90"]}},
    "boligpris": {"table": "07230", "contents": "BruktBlindex", "select": {"Region": ["TOTAL"], "Boligtype": ["00"]}},
    "strompris": {"table": "09007", "contents": "KraftOgNettIAUStrSt", "select": {}},
    "formue-topp": {"table": "10318", "contents": "Nettoformue", "select": {"Desiler": ["10"]}},
    "ensomhet": {"table": "14597", "contents": "Ensomhet01", "select": {"Kjonn": ["0"], "Alder": ["18+"]}},
    "valgdeltakelse": {"table": "11590", "contents": "Deltakelse", "select": {"Kjonn": ["0"]}},
    "elbiler": {"table": "07849", "contents": "Personbil1", "select": {**LAND, "KjoringensArt": "*", "DrivstoffType": ["5"]}, "adds": "KjoringensArt"},
    "forskning": {"table": "11010", "contents": "UtgIaltFast", "select": {"Sektor": ["0"]}},
}


def _selection(line: Mapping[str, Any]) -> dict[str, Any]:
    return {**line["select"], "ContentsCode": [line["contents"]], "Tid": LAST_TEN}


def questions() -> list[tuple[str, dict[str, Any]]]:
    return [(line["table"], _selection(line)) for line in FIGURES.values()]


def read(retrieved_at: str, get=pxweb.ask, lines: Mapping[str, Mapping[str, Any]] = FIGURES) -> list[dict[str, Any]]:
    """One record for each line. A year SSB leaves without a figure is ``None``, and so is a sum that lacks a part; never zero."""
    records = []
    for name, line in lines.items():
        url, dataset = _asked(get, line["table"], _selection(line))
        split = [v for v, size in zip(dataset["id"], dataset["size"]) if v != "Tid" and size > 1]
        if split != ([line["adds"]] if line.get("adds") else []):
            raise SourceError(f"SSB table {line['table']}: {name} came back split by {', '.join(split) or 'nothing'}")
        parts: dict[str, list[float | None]] = {}
        for codes, value in pxweb.cells(dataset):
            parts.setdefault(dict(zip(dataset["id"], codes))["Tid"], []).append(value)
        years = {year: None if None in values else round(sum(values), 6) for year, values in sorted(parts.items())}
        records.append({"type": FIGURE, "id": f"ssb:country:{name}", "line": name, "table": line["table"], "contents_code": line["contents"],
                        "contents_label": pxweb.labels(dataset, "ContentsCode").get(line["contents"], line["contents"]), "added_over": line.get("adds"), "years": years,
                        "provenance": _provenance(url, dataset, retrieved_at)})
    return records
