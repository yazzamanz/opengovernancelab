"""What the public sector spends by kind, whom it pays, and how many in a service do administration: SSB's own cells (issue #1088).

One record of type ``public_work`` for each cell of the tables in ``LINES``: the line, the code of every variable but the year, SSB's
label for each, and the figure by year. The connector adds nothing up and sorts nothing. Which occupation is administration is a
language model's draft, and what is reckoned from it is worked out in the build (``ogl_publish.overhead``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .state_services import _asked, _provenance

RECORD = "public_work"
YEARS = "top(3)"
COUNTRY, FYLKER = {"KOKkommuneregion0000": ["EAK"]}, {"KOKfylkesregion0000": ["EAFK"]}
# The occupations: how many (11, converted to full-time) and their average monthly pay (02), in the state with the hospitals and in the kommuner and fylker.
EVERY_OCCUPATION = {"MaaleMetode": ["11", "02"], "Yrke": "*", "Sektor": ["6100", "6500"], "Kjonn": ["0"], "AvtaltVanlig": ["0"], "ContentsCode": ["Manedslonn"]}

# The id of a line -> SSB's table and what is asked for.
LINES: dict[str, dict[str, Any]] = {
    "spending": {"table": "14668", "select": {"Art": ["E", "B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "B812", "B9", "D", "W1"], "Sektor": ["C_OFF", "6100", "6500"], "ContentsCode": ["Belop"]}},
    "wages": {"table": "09174", "select": {"NACE": ["nr24_", "nr25_"], "ContentsCode": ["LKostnader", "Timeverk"]}},
    "occupations": {"table": "11418", "select": EVERY_OCCUPATION},
    "hospitals": {"table": "13953", "select": {"HelseReg": ["H00"], "HelseTjenomr": ["TOT"], "Yrke": ["TOT", "20a", "20b", "22", "23", "25"], "ContentsCode": ["Arsverk"]}},
    "care": {"table": "14533", "select": {**COUNTRY, "KOKyrker0000": ["TOT", "07a", "07b", "07e"], "ContentsCode": ["KOSARBAARSVERKST0000"]}},
    "kindergartens": {"table": "09339", "select": {"Region": ["0"], "EierforhBHage": ["01"], "StillSvalbard": ["00", "01", "01a", "01b", "07"], "ContentsCode": ["Arsverk"]}},
    "upper_secondary": {"table": "11900", "select": {**FYLKER, "ContentsCode": ["KOSarsvivgo0000", "KOSarsvled0000"]}},
    "child_welfare": {"table": "12305", "select": {**COUNTRY, "ContentsCode": ["KOSsumstillinger0000", "KOSsumfunksjon240000"]}},
    "dental": {"table": "14528", "select": {**FYLKER, "KOKyrkesgrupper0000": ["TOT", "06", "99"], "KOKsektor0000": ["offentlig"], "ContentsCode": ["KOSavtalteaarsve0000"]}},
}


def questions() -> list[tuple[str, dict[str, Any]]]:
    return [(line["table"], {**line["select"], "Tid": YEARS}) for line in LINES.values()]


def read(retrieved_at: str, get=pxweb.ask, lines: Mapping[str, Mapping[str, Any]] = LINES) -> list[dict[str, Any]]:
    """One record for each cell but the year. A year SSB leaves without a figure is ``None``, never zero. Of the occupations only those with four digits, and all together, are kept."""
    records = []
    for name, line in lines.items():
        url, dataset = _asked(get, line["table"], {**line["select"], "Tid": YEARS})
        labels = {variable: pxweb.labels(dataset, variable) for variable in dataset["id"]}
        found: dict[tuple[tuple[str, str], ...], dict[str, float | None]] = {}
        for codes, value in pxweb.cells(dataset):
            cell = dict(zip(dataset["id"], codes))
            year = cell.pop("Tid")
            if name == "occupations" and cell["Yrke"] != "0-9" and not (len(cell["Yrke"]) == 4 and cell["Yrke"].isdigit()):
                continue
            found.setdefault(tuple(cell.items()), {})[year] = value
        if not any(v is not None for years in found.values() for v in years.values()):
            raise SourceError(f"SSB table {line['table']}: {name} has no figure")
        for cell, years in found.items():
            if name == "occupations" and all(v is None for v in years.values()):
                continue   # an occupation nobody in the public sector has
            split = [(variable, code) for variable, code in cell if variable == "ContentsCode" or line["select"][variable] == "*" or len(line["select"][variable]) > 1]
            records.append({"type": RECORD, "id": f"ssb:public-work:{name}:" + ":".join(code for _, code in split), "line": name, "table": line["table"], "cell": dict(cell),
                            "labels": {variable: " ".join(labels[variable].get(code, code).split()) for variable, code in cell}, "years": dict(sorted(years.items())),
                            "provenance": _provenance(url, dataset, retrieved_at)})
    return records
