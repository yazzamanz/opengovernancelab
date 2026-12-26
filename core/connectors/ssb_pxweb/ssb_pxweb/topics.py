"""What SSB says about each topic a member of a kommunestyre asks about: schools, roads, water, building permits and so on.

The cells are KOSTRA's own key figures per kommune, over the last five years, each beside SSB's figure for the whole country. They are
written down unchanged, one record per kommune (``kommune_topic_figures``), since a record per cell would be about 25,000 records. Which topic
a figure belongs to and what it is called on the page is decided in ``ogl_ontology.groups.topics``, not here.

A table SSB cannot give today is left out and named in the manifest (``topic_tables_not_read``): the accounts the rest of the portal
stands on are not to fail with it. A refusal (401 or 403) is not passed over.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from public_services.http import Refused, SourceError

from . import pxweb
from .population import LICENCE
from .users import NATIONAL, REGION

RECORD_TYPE = "kommune_topic_figures"
YEARS = 5

TABLES: dict[str, list[str]] = {
    "11789": ["KOSAVLOPFornysis0000", "KOSAVLOPtilknikk0003", "KOSaarsgebyravlo0000"],
    "11791": ["KOSVREGLekkVann0000", "KOSVREGfornyetle0001", "KOSaarsgebyrvann0000"],
    "11816": ["KOSandelntodrutg0000", "KOSntodrutgveikm0000", "KOSandelgsavalle0000"],
    "11975": ["KOSandsfo69kp0000"],
    "12051": ["KOSvedlikeholdpe0000"],
    "12058": ["KOSandeltilsynao0000", "KOSbygningsbrpri0000", "KOSaarsverkialtp0000"],
    "12143": ["KOSbelopbrinv0000"],
    "12190": ["KOSkWHm20000", "KOSkrm20000"],
    "12195": ["KOSboligSper10000000", "KOSandelnyavslag0000", "KOSfainansstartp0000"],
    "12209": ["KOShjtj80aarover0001", "KOSsykhjand80aar0000", "KOSandelmhelseut0000", "KOSBDU253261oppd0000", "KOSlegetimperbeb0000", "KOSlegeprtitus0000", "KOSaarsverkprtit0001", "KOSandelhjemmebe0000", "KOSfysioprtitus0001"],
    "12232": ["KOSfdagergj0000"],
    "12255": ["KOSgrunnskolepoe0000", "KOSandles080000", "KOSandreg080000", "KOSgrstr20000", "KOSandelevspesu0000", "KOSregnind20000"],
    "12263": ["KOSaarsgebyravfa0000", "KOSandelmatgjbio0000"],
    "12279": ["KOSndubvinnbygge0000"],
    "12280": ["KOSbehandlingsti0001", "KOSbvbarnmelding0002", "KOSbvbarntiltakp0001", "KOSbarnmtiltuspa0000"],
    "12293": ["KOSinnbbolig80aa0000"],
    "12303": ["KOSgebrebebolig0000"],
    "13135": ["KOSbesokbiblinnb0000", "KOSmusikkandelba0000"],
    "13502": ["KOSandel150000", "KOSbarnaav0000", "KOSbhglgrunnb0000", "KOSutg020000"],
    "14019": ["KOSsosantkliente0000", "KOSantbu180000"],
    "14304": ["KOSgjsnsakbehtid0000", "KOSgjsnsakbehtid0001", "KOSbygsokinvlgdi0000", "KOSplanbehandkom0000"],
    "14523": ["KOSmusikkandelve0000"],
}
# The one table here with a variable of its own: the key figures of the economy, in per cent of gross operating income.
SELECT: dict[str, dict[str, list[str]]] = {"12143": {"KOKartkap0000": ["AGD23", "56", "KG31"]}}


def cell_id(table: str, contents: str, dimensions: Mapping[str, str] | None = None) -> str:
    """``12255:KOSgrunnskolepoe0000``, with the value of a table's own variable after it."""
    return ":".join([table, contents, *(value for _, value in sorted((dimensions or {}).items()))])


def expected() -> set[str]:
    """Every cell the connector asks for, by its id."""
    return {cell_id(table, c, {name: value}) for table, contents in TABLES.items() for c in contents for name, values in SELECT.get(table, {}).items() for value in values} | {
        cell_id(table, c) for table, contents in TABLES.items() if table not in SELECT for c in contents}


def read(kommuner: Sequence[Mapping[str, str]], get, retrieved_at: str) -> tuple[list[dict[str, Any]], list[str]]:
    """One record per kommune, and the tables SSB did not give. A cell without a figure is not in the record, so it can never be read as zero."""
    wanted = {k["code"]: k for k in kommuner}
    found: dict[str, dict[str, dict[str, Any]]] = {code: {} for code in wanted}
    country: dict[str, dict[str, Any]] = {}
    updated: dict[str, Any] = {}
    not_read = []
    for table, contents in TABLES.items():
        try:
            dataset = pxweb.fetch(table, {REGION: "*", **SELECT.get(table, {}), "ContentsCode": contents, "Tid": f"top({YEARS})"}, get)
        except Refused:
            raise
        except SourceError:
            not_read.append(table)
            continue
        updated[table] = dataset.get("updated")
        for codes, value in pxweb.cells(dataset):
            cell = dict(zip(dataset["id"], codes))
            region = cell[REGION]
            if value is None or (region != NATIONAL and region not in wanted):
                continue
            key = cell_id(table, cell["ContentsCode"], {name: cell[name] for name in SELECT.get(table, {})})
            (country if region == NATIONAL else found[region]).setdefault(key, {})[cell["Tid"]] = value
    provenance = {"source": "ssb", "source_url": pxweb.BASE + "/tables", "licence": LICENCE["claimed"], "licence_verified": LICENCE["verified"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
    return [{"type": RECORD_TYPE, "id": f"ssb:topics:{code}", "table": None, "tables_updated": updated,
             "region_klass": 131, "region_code": code, "region_name": k["name"], "region_valid_from": k["valid_from"], "figures": found[code], "country": country, "provenance": provenance}
            for code, k in sorted(wanted.items())], not_read
