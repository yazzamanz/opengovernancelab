"""Population by kommune and one-year age: registered (07459) and projected (14746)."""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Sequence

from public_services.http import SourceError, get_json

from . import pxweb

REGISTERED_TABLE = "07459"
REGISTERED_CONTENTS = "Personer1"
PROJECTED_TABLE = "14746"
DEFAULT_ALTERNATIVES = ("MMMM", "LLML", "HHMH")  # main, low and high national growth
KOMMUNE_PATTERN = "????"  # every four-character region code
YEARS_PER_REQUEST = 5
RECORD_TYPE = "population_by_age"
LICENCE = {
    "claimed": "CC-BY-4.0",
    "evidence": "https://www.ssb.no/en/diverse/lisens (the licence address SSB states at /api/pxwebapi/v2/config)",
    "attribution": "Kilde: Statistisk sentralbyrå",
    "verified": False,
}

_ALTERNATIVE_RE = re.compile(r"\(([A-Z0-9]{4})\)\s*$")


def alternatives_in(metadata: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    """Projection alternatives of the table: short name (``MMMM``) to contents code and label."""
    found: dict[str, dict[str, str]] = {}
    for code, label in pxweb.labels(metadata, "ContentsCode").items():
        match = _ALTERNATIVE_RE.search(label)
        if match:
            found[match.group(1)] = {"contents_code": code, "label": label}
    return found


def _empty(kommuner: Sequence[Mapping[str, str]], ages: Sequence[str], years: Sequence[str]) -> dict:
    return {k["code"]: {year: [None] * len(ages) for year in years} for k in kommuner}


def _fill(target: dict, dataset: Mapping[str, Any], ages: Sequence[str], contents: str | None = None) -> None:
    order = dataset["id"]
    at = {name: order.index(name) for name in ("Region", "Alder", "Tid", "ContentsCode")}
    age_at = {code: i for i, code in enumerate(ages)}
    for key, value in pxweb.cells(dataset):
        if contents is not None and key[at["ContentsCode"]] != contents:
            continue
        years = target.get(key[at["Region"]])
        if years is not None:
            years[key[at["Tid"]]][age_at[key[at["Alder"]]]] = value


def _record(table, updated, contents, series, alternative, label, kommune, ages, years, provenance) -> dict:
    return {
        "type": RECORD_TYPE,
        "id": f"ssb:table:{table}:{contents}:{kommune['code']}",
        "table": f"ssb:table:{table}",
        "table_updated": updated,
        "contents_code": contents,
        "series": series,
        "alternative": alternative,
        "alternative_label": label,
        "region_klass": 131,
        "region_code": kommune["code"],
        "region_name": kommune["name"],
        "region_valid_from": kommune["valid_from"],
        "age_codes": list(ages),
        "years": years,
        "provenance": provenance,
    }


def newest_year(metadata: Mapping[str, Any], at_most: str, table: str) -> str:
    """The newest year the table has, never later than ``at_most``.

    SSB publishes the population of 1 January some weeks into the year, so early in a year the
    table does not yet have this year; the year before is then the newest there is.
    """
    years = [y for y in pxweb.codes(metadata, "Tid") if y.isdigit() and int(y) <= int(at_most)]
    if not years:
        raise SourceError(f"SSB table {table} has no year up to {at_most}")
    return max(years, key=int)


def build(
    kommuner: Sequence[Mapping[str, str]],
    reference_year: str,
    alternatives: Iterable[str] = DEFAULT_ALTERNATIVES,
    get=get_json,
    retrieved_at: str | None = None,
) -> tuple[list[dict], dict]:
    """Fetch both tables and return (records, facts about the run).

    One record per kommune and series: the registered population in the newest year
    the registered table has, no later than ``reference_year``, and one projection per alternative for every year the
    table has. A kommune that a table does not list gets no record for that
    table and is named in the facts.
    """
    alternatives = list(alternatives)
    meta = get(pxweb.metadata_url(PROJECTED_TABLE))
    known = alternatives_in(meta)
    unknown = [a for a in alternatives if a not in known]
    if unknown:
        raise SourceError(f"SSB table {PROJECTED_TABLE} has no alternative {', '.join(unknown)}")
    years = pxweb.codes(meta, "Tid")
    ages = pxweb.codes(meta, "Alder")
    table_regions = set(pxweb.codes(meta, "Region"))
    contents = [known[a]["contents_code"] for a in alternatives]

    def provenance(table: str) -> dict:
        return {
            "source": "ssb",
            "source_url": f"{pxweb.BASE}/tables/{table}",
            "licence": LICENCE["claimed"],
            "licence_verified": LICENCE["verified"],
            "attribution": LICENCE["attribution"],
            "retrieved_at": retrieved_at,
        }

    reference_year = newest_year(get(pxweb.metadata_url(REGISTERED_TABLE)), reference_year, REGISTERED_TABLE)
    records: list[dict] = []
    registered = pxweb.fetch(
        REGISTERED_TABLE,
        {"Region": KOMMUNE_PATTERN, "Alder": "*", "ContentsCode": REGISTERED_CONTENTS, "Tid": reference_year},
        get,
    )
    if pxweb.codes(registered, "Alder") != ages:
        raise SourceError(f"SSB tables {REGISTERED_TABLE} and {PROJECTED_TABLE} do not use the same age codes")
    registered_regions = set(pxweb.codes(registered, "Region"))
    filled = _empty(kommuner, ages, [reference_year])
    _fill(filled, registered, ages)
    for kommune in kommuner:
        if kommune["code"] in registered_regions:
            records.append(
                _record(REGISTERED_TABLE, registered.get("updated"), REGISTERED_CONTENTS, "registered", None, None,
                        kommune, ages, filled[kommune["code"]], provenance(REGISTERED_TABLE))
            )

    projected = {code: _empty(kommuner, ages, years) for code in contents}
    updated = None
    for start in range(0, len(years), YEARS_PER_REQUEST):
        dataset = pxweb.fetch(
            PROJECTED_TABLE,
            {"Region": KOMMUNE_PATTERN, "Alder": "*", "ContentsCode": contents,
             "Tid": years[start:start + YEARS_PER_REQUEST]},
            get,
        )
        updated = dataset.get("updated")
        for code in contents:
            _fill(projected[code], dataset, ages, code)
    for alternative, code in zip(alternatives, contents):
        for kommune in kommuner:
            if kommune["code"] in table_regions:
                records.append(
                    _record(PROJECTED_TABLE, updated, code, "projected", alternative, known[alternative]["label"],
                            kommune, ages, projected[code][kommune["code"]], provenance(PROJECTED_TABLE))
                )

    codes = [k["code"] for k in kommuner]
    facts = {
        "kommuner": len(kommuner),
        "reference_year": reference_year,
        "projection_years": [years[0], years[-1]],
        "age_codes": len(ages),
        "alternatives": {a: known[a] for a in alternatives},
        "tables": {
            REGISTERED_TABLE: {"label": registered.get("label"), "updated": registered.get("updated")},
            PROJECTED_TABLE: {"label": meta.get("label"), "updated": meta.get("updated")},
        },
        "kommuner_not_in_registered_table": [c for c in codes if c not in registered_regions],
        "kommuner_not_in_projected_table": [c for c in codes if c not in table_regions],
        "cells_without_value": sum(
            1 for r in records for values in r["years"].values() for value in values if value is None
        ),
    }
    return records, facts
