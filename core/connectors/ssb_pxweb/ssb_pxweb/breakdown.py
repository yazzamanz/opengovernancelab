"""What the spending on each KOSTRA function is made of, in the whole country, latest year.

``READS`` is the list of what is asked for. Three kinds of figures come back:

* **how the money was used** on every function and on every group of SSB's: wages, purchases, depreciation, what is bought in place of
  the kommune's own production, and transfers (table 12367, the kommune with its enterprises);
* **the parts of running a building**, for the six functions that are buildings (tables 12905 and 12559), and of the kommune's roads (12183);
* **what SSB counts inside a function** where it gives no kroner for the parts: teaching hours, places in private and municipal barnehager, days
  in an institution, hours at home, doctors and physiotherapists.

One record for each read and function, with SSB's own codes and names. Which of the parts add up to what, and what they are called on the
portal, is decided in ``ogl_publish.steps.kostraparts``, not here. A cell SSB leaves without a figure is left out, never written as zero.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from . import pxweb
from .accounts import COUNTRY, SCOPE

RECORD_TYPE = "function_breakdown"
KOMMUNER = {"KOKkommuneregion0000": [COUNTRY]}
AMOUNT = {"ContentsCode": ["KOSbelop0000"]}
FUNCTION, ART = "KOKfunksjon0000", "KOKart0000"
BUILDINGS = ["130", "221", "222", "261", "381", "386"]

# id -> the table, what is asked for, the variable whose values are the parts, and the functions the figures belong to (None: the table says it).
READS: dict[str, tuple[str, Mapping[str, Sequence[str] | str], str, Sequence[str] | None]] = {
    "use": ("12367", {**KOMMUNER, "KOKregnskapsomfa0000": [SCOPE], FUNCTION: "*", **AMOUNT,
                      ART: ["AGD10", "AGD4", "AG16", "AGD50", "A590", "AGD59", "AGD51", "AG2", "A370", "AG3", "AG34"]}, ART, None),
    "building": ("12905", {**KOMMUNER, FUNCTION: BUILDINGS, **AMOUNT, ART: ["AG1", "AGD36", "AGD38", "AGD39"]}, ART, None),
    "rent": ("12559", {**KOMMUNER, FUNCTION: BUILDINGS, **AMOUNT, ART: ["A190"]}, ART, None),
    "roads": ("12183", {**KOMMUNER, "ContentsCode": ["KOSntodrutgvedl0000", "KOSbtodrutglysko0000"]}, "ContentsCode", ["332"]),
    "teaching-hours": ("11974", {**KOMMUNER, "ContentsCode": ["KOStund0000", "KOStspesukp0000", "KOStsnkp0000", "KOSttspkp0000", "KOStmmkp0000", "KOSttegnsp0000", "KOStfinsk0000"]},
                       "ContentsCode", ["202"]),
    "barnehage-places": ("12216", {**KOMMUNER, "ContentsCode": ["KOSkorrald0000"], "KOKeierforhold0000": ["1", "4", "5"]}, "KOKeierforhold0000", ["201"]),
    "institution-days": ("12292", {**KOMMUNER, "ContentsCode": ["KOSinstoppholdsd0000", "KOSliggedogntids0000"]}, "ContentsCode", ["253"]),
    "home-hours": ("12292", {**KOMMUNER, "ContentsCode": ["KOSgjtimerprakti0000", "KOSgjtimerhjsyk0000"]}, "ContentsCode", ["257", "258"]),
    "doctors": ("11996", {**KOMMUNER, "ContentsCode": ["KOSlegeaarsverk0000"], FUNCTION: ["241"], "KOKavtaleform0000": ["privatfastlege", "ansattkommunal", "turnusl", "utenavtale"]},
                "KOKavtaleform0000", None),
    "physiotherapists": ("11995", {**KOMMUNER, "ContentsCode": ["KOSfysioaarsverk0001"], FUNCTION: ["241"], "KOKavtaleform0000": ["tilskudd", "fastlonnet", "turnus"]},
                         "KOKavtaleform0000", None),
    "assistance": ("05973", {"KommStorleik": ["L"], "ContentsCode": ["Bidrag", "Laan"]}, "ContentsCode", ["281"]),
}


def read(retrieved_at: str, get=pxweb.ask, reads: Mapping[str, tuple] = READS) -> list[dict[str, Any]]:
    """The records, in the order of ``READS`` and then of SSB's functions."""
    records: list[dict[str, Any]] = []
    for name, (table, selection, part_of, functions) in reads.items():
        url = pxweb.data_url(table, {**selection, "Tid": "top(1)"})
        dataset = get(url)
        pxweb.check(dataset, table)
        names, found = pxweb.labels(dataset, part_of), {}
        for codes, value in pxweb.cells(dataset):
            cell = dict(zip(dataset["id"], codes))
            if value is None:
                continue
            for function in functions or [cell[FUNCTION]]:
                record = found.setdefault(function, {
                    "type": RECORD_TYPE, "id": f"ssb:breakdown:{name}:{function}", "read": name, "table": table, "function": function, "year": cell["Tid"], "parts": {}, "names": {},
                    "provenance": {"source_url": url, "table_updated": dataset.get("updated"), "retrieved_at": retrieved_at}})
                record["parts"][cell[part_of]], record["names"][cell[part_of]] = value, names.get(cell[part_of], cell[part_of])
        records += found.values()
    return records
