"""What it costs a kommune to run its services, and how much of them it delivers: the cells behind the production cost per service.

Two things are read for the latest year, and written as **one compact record per kommune** beside the accounts:

* ``amounts``: from the accounts per function (SSB table 12367, the kommune with its enterprises), the kommune's own production,
  what it buys in place of it, what it pays out as transfers, and wages, for the functions in ``FUNCTIONS``;
* ``counts``: from KOSTRA's tables of the services, how many cases, applications, children or users there were, and what was paid
  out in the schemes where the accounts do not show it: booked as wages, or as a service bought from another kommune.

Which functions and counts make up a service is decided in ``ogl_ontology.groups.production``, not here. A cell without a figure
is ``None`` with SSB's mark, never zero. The counts read by ``users`` (barnehage, school, care) are not asked for again.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from public_services.http import get_json

from . import pxweb
from .accounts import SCOPE
from .population import LICENCE

RECORD_TYPE = "kommune_production"
REGION = "KOKkommuneregion0000"
ACCOUNTS_TABLE = "12367"
FUNCTIONS = ("120", "201", "202", "211", "213", "215", "221", "222", "223", "232", "234", "242", "244", "251", "252", "253", "257", "258", "261",
             "275", "276", "281", "283", "301", "302", "303", "329", "370", "383")
ARTS = {"AGD4": "own", "AGD51": "bought", "AG34": "transfers", "AG16": "wages"}
# table -> the cells: contents codes, and one value code for every other variable
COUNTS: dict[str, dict[str, Any]] = {
    "13995": {"contents": ["KOSsosantkliente0000", "KOSBidrag0000"], "select": {}},
    "12160": {"contents": ["KOSstonad0000"], "select": {}},
    "12269": {"contents": ["KOSintromottaker0002", "KOStotintrostona0000"], "select": {}},
    "12870": {"contents": ["KOSbvbarnust0000"], "select": {"KOKalder0000": "F000-024"}},
    "12597": {"contents": ["KOSbyggesokalleb0000", "KOSoppretgruneie0000", "KOSeierseksjoner0000"], "select": {}},
    "12596": {"contents": ["KOSoppmaalingsfa0004"], "select": {}},
    "11970": {"contents": ["KOSelevskysskp0000"], "select": {}},
    "11975": {"contents": ["KOSsfok0000"], "select": {}},
    "14523": {"contents": ["KOSmusikkelev0000"], "select": {}},
    "11758": {"contents": ["KOSbesoktotalt0000"], "select": {}},
    "12292": {"contents": ["KOSinstoppholdsd0000"], "select": {}},
    "12275": {"contents": ["KOSbvbarntiltaka0000"], "select": {"KOKalder0000": "F000-024", "KOKbvfunksjon0000": "0"}},
}


def count_key(table: str, contents: str, select: Mapping[str, str]) -> str:
    """``table:contents``, and the other value codes after a second colon when the table has any."""
    return ":".join([table, contents, *([";".join(f"{n}={c}" for n, c in sorted(select.items()))] if select else [])])


def build(kommuner: Sequence[Mapping[str, str]], get=get_json, retrieved_at: str | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """One record per kommune, and facts about the tables read."""
    records = {k["code"]: {
        "type": RECORD_TYPE, "id": f"ssb:{RECORD_TYPE}:{k['code']}", "table": None, "region_klass": 131, "region_code": k["code"], "region_name": k["name"], "region_valid_from": k["valid_from"],
        "year": None, "unit": "1000 NOK", "amounts": {}, "counts": {}, "count_years": {}, "marks": {}, "sources": [],
        "provenance": {"source": "ssb", "licence": LICENCE["claimed"], "licence_verified": LICENCE["verified"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at},
    } for k in kommuner}
    facts: dict[str, Any] = {}

    def read(table: str, selection: dict[str, Any]):
        dataset = pxweb.fetch(table, {REGION: "*", **selection, "Tid": "top(1)"}, get)
        absent = sorted(set(records) - set(pxweb.codes(dataset, REGION)))
        facts[table] = {"label": dataset.get("label"), "updated": dataset.get("updated"), "kommuner_not_in_table": absent}
        for record in records.values():
            record["sources"].append({"table": f"ssb:table:{table}", "table_updated": dataset.get("updated")})
        marks = pxweb.statuses(dataset)
        for position, (codes, value) in enumerate(pxweb.cells(dataset)):
            cell = dict(zip(dataset["id"], codes))
            if cell[REGION] in records:
                yield records[cell[REGION]], cell, value, marks.get(position)

    for record, cell, value, mark in read(ACCOUNTS_TABLE, {"KOKregnskapsomfa0000": [SCOPE], "KOKfunksjon0000": list(FUNCTIONS), "KOKart0000": list(ARTS), "ContentsCode": ["KOSbelop0000"]}):
        record["year"] = cell["Tid"]
        record["amounts"].setdefault(cell["KOKfunksjon0000"], {})[ARTS[cell["KOKart0000"]]] = value
        if mark:
            record["marks"][f"{cell['KOKfunksjon0000']}:{ARTS[cell['KOKart0000']]}"] = mark
    for table, spec in COUNTS.items():
        for record, cell, value, mark in read(table, {**{n: [c] for n, c in spec["select"].items()}, "ContentsCode": spec["contents"]}):
            key = count_key(table, cell["ContentsCode"], spec["select"])
            record["counts"][key], record["count_years"][key] = value, cell["Tid"]
            if mark:
                record["marks"][key] = mark
    return list(records.values()), facts
