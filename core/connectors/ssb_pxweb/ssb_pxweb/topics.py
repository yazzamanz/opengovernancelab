"""What SSB says about each topic a member of a kommunestyre asks about: schools, roads, water, building permits and so on.

The cells are KOSTRA's own key figures per kommune, and some of SSB's other tables (work, new businesses, low income), over the last five years, each beside SSB's figure for the whole country where it has one. They are
written down unchanged, one record per kommune (``kommune_topic_figures``), since a record per cell would be about 25,000 records. Which topic
a figure belongs to and what it is called on the page is decided in ``ogl_ontology.groups.topics``, not here.

A table SSB cannot give today is left out and named on a line of the run's log: the accounts the rest of the portal
stands on are not to fail with it. A refusal (401 or 403) is not passed over.

SSB keeps the years before a kommune got a new number under the old one. Where only the number changed, they are read there, and
``read_under`` on the record says which (issue #891). Four of the tables outside KOSTRA write 0, and not a mark, for a number in the years
it was not in use; such a zero is no figure and is left out.

A table by quarter (``QUARTERLY``, sick leave in 12451) is read for the last twenty quarters and kept by SSB's own code for the quarter
(``2026K3``), unchanged. What is made of the quarters is worked out in the build, not here (issue #1525).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import product
from typing import Any

from public_services.http import Refused, SourceError

from . import klass, pxweb
from .population import LICENCE
from .users import NATIONAL, REGION

RECORD_TYPE = "kommune_topic_figures"
YEARS = 5
PLAIN_REGION, PLAIN_NATIONAL = "Region", "0"   # what the tables outside KOSTRA call the kommune and the whole country

TABLES: dict[str, list[str]] = {
    "06445": ["Sysselsatte"],
    "08764": ["EUskala60"],
    "10824": ["DeltakereProg1"],
    "11616": ["Bosatt", "Utpendlere"],
    "11789": ["KOSAVLOPFornysis0000", "KOSAVLOPtilknikk0003", "KOSaarsgebyravlo0000"],
    "11791": ["KOSVREGLekkVann0000", "KOSVREGfornyetle0001", "KOSaarsgebyrvann0000"],
    "11816": ["KOSandelntodrutg0000", "KOSntodrutgveikm0000", "KOSandelgsavalle0000"],
    "11820": ["KOSandelenslige80000", "KOSandelfodde0000", "KOSandelufor0000", "KOSnettoinn0000"],
    "11918": ["KOSandelA0000", "KOSarsverkA0000", "KOSarsverkAKOR0000"],
    "11950": ["KOSomdispdaland0000"],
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
    "12268": ["KOSnettodriftsut0004"],
    "12269": ["KOSintromottaker0003"],
    "12279": ["KOSndubvinnbygge0000"],
    "12280": ["KOSbehandlingsti0001", "KOSbvbarnmelding0002", "KOSbvbarntiltakp0001", "KOSbarnmtiltuspa0000"],
    "12282": ["KOSandlarergrsk0000"],
    "12293": ["KOSinnbbolig80aa0000"],
    "12303": ["KOSgebrebebolig0000"],
    "12451": ["Sykefraversprosent"],   # by quarter
    "13135": ["KOSbesokbiblinnb0000", "KOSmusikkandelba0000"],
    "13472": ["SysselEtterArbste", "SysselEtterBoste"],
    "13502": ["KOSandel150000", "KOSbarnaav0000", "KOSbhglgrunnb0000", "KOSutg020000"],
    "13526": ["KOSandeltettsted0000", "KOSbygsokrestrik0000", "KOSplanernyereen0000"],
    "13701": ["Foretak"],
    "14019": ["KOSsosantkliente0000", "KOSantbu180000"],
    "14304": ["KOSgjsnsakbehtid0000", "KOSgjsnsakbehtid0001", "KOSbygsokinvlgdi0000", "KOSplanbehandkom0000"],
    "14523": ["KOSmusikkandelve0000"],
}
# The tables with variables of their own, and the values asked for.
SELECT: dict[str, dict[str, list[str]]] = {
    "06445": {"Alder": ["15-74"], "Kjonn": ["0"]},
    "10824": {"Arbeidsmarkedsstatus": ["1"], "IntroAvbrudd": ["01"], "Kjonn": ["0"]},   # at work or in education, a year after the programme
    "11616": {"Alder": ["15-74"]},   # without the sex, SSB adds the two
    "11918": {"KOKfunksjon0000": ["FG2", "FGK1"], "KOKkostraomfang0000": ["A"]},
    "12143": {"KOKartkap0000": ["AGD23", "56", "KG31"]},   # in per cent of gross operating income
    "12282": {"KOKaldgrsk0000": ["04"], "KOKkjoenn0000": ["0"]},   # 60 years and older
    "13472": {"NACE2007": ["00-99"], "Sektor": ["ALLE", "A+B+D+E.0-1+9"]},   # every sector, and private
    "12451": {"Kjonn": ["0"]},   # both sexes, where the employees live
    "13701": {"Alder": ["000"], "ForetakVer": ["akt"], "Overleving": ["00"]},   # new this year, with activity
}
# The tables by quarter, and how many quarters are asked for: four for each of the years.
QUARTERLY: dict[str, int] = {"12451": 4 * YEARS}


def region_of(table: str) -> tuple[str, str]:
    """What the table calls the kommune, and its code for the whole country. KOSTRA's codes for figures start with KOS, and no others do."""
    return (REGION, NATIONAL) if TABLES[table][0].startswith("KOS") else (PLAIN_REGION, PLAIN_NATIONAL)


def _selection(table: str) -> dict[str, Any]:
    return {region_of(table)[0]: "*", **SELECT.get(table, {}), "ContentsCode": TABLES[table], "Tid": f"top({QUARTERLY.get(table, YEARS)})"}


def questions() -> list[tuple[str, dict[str, Any]]]:
    return [(table, _selection(table)) for table in TABLES]


def cell_id(table: str, contents: str, dimensions: Mapping[str, str] | None = None) -> str:
    """``12255:KOSgrunnskolepoe0000``, with the values of the table's own variables after it, in the order of the variables' names."""
    return ":".join([table, contents, *(value for _, value in sorted((dimensions or {}).items()))])


def expected() -> set[str]:
    """Every cell the connector asks for, by its id."""
    return {cell_id(table, c, dict(zip(SELECT.get(table, {}), values))) for table, contents in TABLES.items() for c in contents for values in product(*SELECT.get(table, {}).values())}


def joined(code: str, changes: Sequence[Mapping[str, str]], found: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, str]]]:
    """The figures of one kommune with the years before it only changed its number, and which old number each of those was read under.

    A year the number was not in use has no figure under it: SSB's zero there is dropped. Any other figure SSB gives under today's number stands."""
    figures: dict[str, dict[str, Any]] = {}
    under: dict[str, dict[str, str]] = {}
    numbers = [code, *(c["code"] for c in changes if c["how"] == klass.NEW_NUMBER)]
    for key in dict.fromkeys(key for number in numbers for key in found.get(number, {})):
        for year in sorted({year for number in numbers for year in found.get(number, {}).get(key, {})}):
            own, number = found[code].get(key, {}).get(year), klass.number_in(code, changes, year)
            if own or (own is not None and number == code):
                figures.setdefault(key, {})[year] = own
            elif number not in (None, code) and (then := found.get(number, {}).get(key, {}).get(year)) is not None:
                figures.setdefault(key, {})[year] = then
                under.setdefault(key, {})[year] = number
    return figures, under


def read(kommuner: Sequence[Mapping[str, str]], get, retrieved_at: str, earlier: Mapping[str, Sequence[Mapping[str, str]]] | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    """One record per kommune, and the tables SSB did not give. A cell without a figure is not in the record, so it can never be read as zero.

    ``earlier`` is ``klass.earlier_numbers``."""
    wanted = {k["code"]: k for k in kommuner}
    earlier = {code: list(changes) for code, changes in (earlier or {}).items() if code in wanted}
    old = {c["code"] for changes in earlier.values() for c in changes if c["how"] == klass.NEW_NUMBER}
    found: dict[str, dict[str, dict[str, Any]]] = {code: {} for code in {*wanted, *old}}
    first = "9999"   # the oldest year any of the tables gives
    country: dict[str, dict[str, Any]] = {}
    updated: dict[str, Any] = {}
    not_read = []
    for table in TABLES:
        region_name, national = region_of(table)
        try:
            dataset = pxweb.fetch(table, _selection(table), get)
        except Refused:
            raise
        except SourceError:
            not_read.append(table)
            continue
        updated[table] = dataset.get("updated")
        first = min(first, *(code[:4] for code in pxweb.codes(dataset, "Tid")))   # a quarter, 2021K4, is of its year
        for codes, value in pxweb.cells(dataset):
            cell = dict(zip(dataset["id"], codes))
            region = cell[region_name]
            if value is None or (region != national and region not in found):
                continue
            key = cell_id(table, cell["ContentsCode"], {name: cell[name] for name in SELECT.get(table, {})})
            (country if region == national else found[region]).setdefault(key, {})[cell["Tid"]] = value
    provenance = {"source": "ssb", "source_url": pxweb.BASE + "/tables", "licence": LICENCE["claimed"], "licence_verified": LICENCE["verified"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
    records = []
    for code, k in sorted(wanted.items()):
        changes = [c for c in earlier.get(code, ()) if c["changed_on"][:4] > first]
        figures, under = joined(code, changes, found)
        records.append({"type": RECORD_TYPE, "id": f"ssb:topics:{code}", "table": None, "tables_updated": updated,
                        "region_klass": 131, "region_code": code, "region_name": k["name"], "region_valid_from": k["valid_from"], "figures": figures, "country": country,
                        **({"earlier_numbers": changes, "read_under": under} if changes else {}), "provenance": provenance})
    return records, not_read
