"""Users of municipal services, as SSB's KOSTRA tables count them, for the latest year (issue #43).

The connector fetches the cells named in ``TABLES`` and writes them down
unchanged, one record per kommune and cell. A cell SSB gives no figure for
keeps SSB's mark in ``status`` and has no value.
"""

from __future__ import annotations

from itertools import product
from typing import Any, Mapping, Sequence

from public_services.http import get_json

from . import pxweb
from .population import LICENCE

RECORD_TYPE = "table_observation"
REGION = "KOKkommuneregion0000"
NATIONAL = "EAK"  # "Landet" in the KOSTRA tables
LATEST = "top(1)"

# table -> contents codes and the value codes of every other variable. A table may say which years (``tid``; the latest
# when not given) and that each record also carries SSB's figure for the whole country (``country_beside``: True, or the code
# of another of SSB's regions to set beside it).
TABLES: dict[str, dict[str, Any]] = {
    "14522": {"contents": ["KOSbhgbarn0000"],
              "select": {"KOKalder0000": ["F001-005"], "KOKeierforhold0000": ["0"], "KOKoppholdstid0000": ["0000"]}},
    "11980": {"contents": ["KOSelev0000"], "select": {"KOKeierfh0000": ["KP", "K"], "KOKtrinn0000": ["0"]}},
    "12275": {"contents": ["KOSbvbarntiltaka0000", "KOSbvbarntiltak30001"],
              "select": {"KOKalder0000": ["F000-017"], "KOKbvfunksjon0000": ["0"]}},
    "12003": {"contents": ["KOSomsorgantbruk0000"],
              "select": {"KOKalder0000": ["F000-120", "F000-066", "F067-079", "F080-120"], "KOKTenesteGrp0000": ["A", "B", "C"]}},
}


def cell_key(dimensions: Mapping[str, str]) -> str:
    """``variable=code`` pairs in variable-name order, joined by ``;``."""
    return ";".join(f"{name}={code}" for name, code in sorted(dimensions.items()))


def observation_id(table: str, contents: str, dimensions: Mapping[str, str], region: str) -> str:
    return f"ssb:table:{table}:{contents}:{cell_key(dimensions)}:{region}"


def build(
    kommuner: Sequence[Mapping[str, str]],
    tables: Mapping[str, Mapping[str, Any]] = TABLES,
    get=get_json,
    retrieved_at: str | None = None,
) -> tuple[list[dict], dict]:
    """Fetch every table and return (records, facts about the run)."""
    wanted = {k["code"]: k for k in kommuner}
    records: list[dict] = []
    facts: dict[str, Any] = {"kommuner": len(kommuner), "tables": {}}
    for table, spec in tables.items():
        dataset = pxweb.fetch(
            table, {REGION: "*", **spec["select"], "ContentsCode": spec["contents"], "Tid": spec.get("tid", LATEST)}, get
        )
        order = dataset["id"]
        years = pxweb.codes(dataset, "Tid")
        marks = pxweb.statuses(dataset)
        labels = {name: pxweb.labels(dataset, name) for name in order}
        others = [name for name in order if name not in (REGION, "ContentsCode", "Tid")]
        found: dict[tuple, dict[str, Any]] = {}
        national: dict[str, Any] = {}
        country: dict[tuple, dict[str, Any]] = {}
        beside = spec.get("country_beside")
        beside = NATIONAL if beside is True else beside
        for position, (key, value) in enumerate(pxweb.cells(dataset)):
            cell = dict(zip(order, key))
            dims = {name: cell[name] for name in others}
            slot = (cell[REGION], cell["ContentsCode"], cell_key(dims))
            if cell[REGION] == NATIONAL:
                national[f"{cell['ContentsCode']}:{cell_key(dims)}"] = value
            if beside and cell[REGION] == beside:
                country.setdefault(slot[1:], {})[cell["Tid"]] = value
            if cell[REGION] in wanted:
                entry = found.setdefault(slot, {"dims": dims, "years": {}, "status": {}})
                entry["years"][cell["Tid"]] = value
                if position in marks:
                    entry["status"][cell["Tid"]] = marks[position]
        regions = set(pxweb.codes(dataset, REGION))
        provenance = {
            "source": "ssb", "source_url": f"{pxweb.BASE}/tables/{table}", "licence": LICENCE["claimed"],
            "licence_verified": LICENCE["verified"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at,
        }
        before = len(records)
        for (region, contents, _), entry in sorted(found.items()):
            kommune = wanted[region]
            records.append({
                "type": RECORD_TYPE,
                "id": observation_id(table, contents, entry["dims"], region),
                "table": f"ssb:table:{table}",
                "table_updated": dataset.get("updated"),
                "contents_code": contents,
                "contents_label": labels["ContentsCode"].get(contents),
                "dimensions": entry["dims"],
                "dimension_labels": {name: labels[name].get(code) for name, code in entry["dims"].items()},
                "region_klass": 131,
                "region_code": region,
                "region_name": kommune["name"],
                "region_valid_from": kommune["valid_from"],
                "years": entry["years"],
                "status": entry["status"],
                **({"country_years": country.get((contents, cell_key(entry["dims"])), {})} if beside else {}),
                "provenance": provenance,
            })
        new = records[before:]
        cells_per_kommune = len(spec["contents"]) * len(list(product(*spec["select"].values())))
        facts["tables"][table] = {
            "label": dataset.get("label"),
            "updated": dataset.get("updated"),
            "year": years[-1],
            "records": len(new),
            "cells_expected_per_kommune": cells_per_kommune,
            "kommuner_not_in_table": sorted(set(wanted) - regions),
            "cells_without_value": sum(1 for r in new for v in r["years"].values() if v is None),
            "marks": sorted({m for r in new for m in r["status"].values()}),
            "national": national,
        }
    return records, facts
