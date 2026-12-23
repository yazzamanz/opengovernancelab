"""How many people, households or cases a service reached in the whole country, as SSB counts them, latest year.

One cell for each count in ``COUNTS``. SSB's own table, label, year and mark are kept. The connector does not say which
service a count belongs to; that is the project's draft, in ``core/ontology``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError, get_json

from . import pxweb

RECORD_TYPE = "service_count"
KOMMUNER = {"KOKkommuneregion0000": ["EAK"]}          # the whole country in SSB's tables on kommuner
FYLKESKOMMUNER = {"KOKfylkesregion0000": ["EAFK"]}    # and in those on fylkeskommuner
CARE = {"Region": ["0"], "Alder": ["Ialt"]}           # table 11642: every age, in the course of the year

# The variables that say which part of the figure the cell is, such as one kind of care: the figure's own name does not say it.
PART_OF = ("KOKpasientgruppe0001", "KOKutdanningsniv0000", "TenesteType")

# The id of a count -> SSB's table, the cell's contents code and the value code of every other variable.
COUNTS: dict[str, tuple[str, str, Mapping[str, list[str]]]] = {
    "elever-videregaaende": ("12609", "KOSkantelevvgo0000", FYLKESKOMMUNER),
    "laerlinger": ("12609", "KOSkantlaerl0000", FYLKESKOMMUNER),
    "oppfolgingstjenesten": ("11966", "KOSungdomiot0000", FYLKESKOMMUNER),
    "voksne-videregaaende": ("13586", "KOSelevlaerlvgo20000", FYLKESKOMMUNER),
    "tannhelse": ("14752", "KOSundersoktbeha0000", {**FYLKESKOMMUNER, "KOKpasientgruppe0001": ["prioritertepers"]}),
    "skoleskyss-grunnskole": ("11970", "KOSelevskysskp0000", KOMMUNER),
    "skoleskyss-videregaaende": ("11843", "KOSeleverrettsky0000", {**FYLKESKOMMUNER, "KOKutdanningsniv0000": ["VGS"]}),
    "sfo": ("11975", "KOSsfokp0000", KOMMUNER),
    "individuelt-tilrettelagt": ("12222", "KOSelevspesu0000", {**KOMMUNER, "KOKtrinn0000": ["0"]}),
    "forsterket-norsk": ("12234", "KOSelevsnkp0000", KOMMUNER),
    "voksenopplaering": ("12237", "KOSvokselev0000", KOMMUNER),
    "kulturskole": ("14523", "KOSmusikkelev0000", KOMMUNER),
    "bibliotekbesoek": ("11758", "KOSbesoktotalt0000", KOMMUNER),
    "sosialhjelp": ("13995", "KOSsosantkliente0000", KOMMUNER),
    "kvalifiseringsprogram": ("12160", "KOSdeltakere0000", KOMMUNER),
    "introduksjonsstoenad": ("12269", "KOSintromottaker0002", KOMMUNER),
    "norskopplaering": ("11309", "Deltakere", {"Bokommuen": ["0"], "Kjonn": ["0"]}),
    "midlertidig-botilbud": ("12015", "KOStotmidlbo0000", KOMMUNER),
    "tildelt-bolig": ("13140", "KOStildeltbolig0000", KOMMUNER),
    "fastlege": ("12005", "KOSantallpasient0000", KOMMUNER),
    "assistanse": ("11642", "Brukere1", {**CARE, "TenesteType": ["03"]}),
    "stoettekontakt": ("11642", "Brukere1", {**CARE, "TenesteType": ["09"]}),
    "omsorgsstoenad": ("11642", "Brukere1", {**CARE, "TenesteType": ["11"]}),
    "drikkevann": ("13143", "KOSVREGAntperson0000", KOMMUNER),
    "avloep": ("13144", "KOSAVLOPTILKNYTT0000", KOMMUNER),
    "byggesoeknader": ("12676", "KOSbyggesokalleb0000", KOMMUNER),
}


def read(retrieved_at: str, get=get_json, counts: Mapping[str, tuple[str, str, Mapping[str, list[str]]]] = COUNTS) -> list[dict[str, Any]]:
    """One record for each count. A cell SSB leaves without a figure is ``None`` with SSB's mark, never zero."""
    records = []
    for name, (table, contents, select) in counts.items():
        url = pxweb.data_url(table, {**select, "ContentsCode": [contents], "Tid": "top(1)"})
        dataset = get(url)
        pxweb.check(dataset, table)
        if len(dataset["value"]) != 1:
            raise SourceError(f"SSB table {table}: {len(dataset['value'])} cells where one was asked for ({name})")
        ((codes, value),) = pxweb.cells(dataset)
        cell = dict(zip(dataset["id"], codes))
        records.append({
            "type": RECORD_TYPE, "id": f"ssb:count:{name}", "table": table, "contents_code": contents,
            "contents_label": pxweb.labels(dataset, "ContentsCode").get(contents, contents), "year": cell["Tid"], "count": value,
            "part_label": next((pxweb.labels(dataset, v)[cell[v]] for v in PART_OF if v in cell), None),
            "mark": pxweb.statuses(dataset).get(0) if value is None else None,
            "cell": {k: v for k, v in cell.items() if k not in ("ContentsCode", "Tid")},
            "provenance": {"source_url": url, "table_updated": dataset.get("updated"), "retrieved_at": retrieved_at},
        })
    return records
