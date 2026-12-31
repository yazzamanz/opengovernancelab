"""Warnings sent for each kommune, and buildings on ground that is mapped as exposed to flood, slides and storm surge.

* **NVE** (the warnings on varsom.no): days in the last five whole years with a warning of flood, or of debris slides and slush flows,
  at yellow level or higher, and at orange or red. One request a year for each kind. Warnings are what NVE expected, not what
  happened, and a warning covers a region, seldom one kommune. Today's warnings are not here: the portal is built once a night, so
  each row links to the kommune's own page on varsom.no instead.
* **Statistics Norway (SSB)**: buildings inside hazard zones and precaution areas ("aktsomhetsområder"), one request per table;
  the newest year is used. SSB laid the maps of NVE and Kartverket over the register of buildings.

How a day is counted. NVE's warning day runs from 07 to 07 and carries the date it starts. NVE's list holds the last version of
each day's warning; should a warning come twice for a day, the one published last is used, and of two different warnings the higher
level. A day counts once. A warning that was lowered to green before the day is not counted.

What the maps do not say. Precaution areas cover the country and are wide: a building inside one may be quite safe. Hazard zones are
mapped only in some places, and SSB writes 0 both where no building is inside a zone and where nobody has mapped. So where a kommune
has neither a building nor a road in any zone of that hazard, the row has a mark and not a 0.

Left out: avalanche warnings are given for regions that cut through kommuner, so a count per kommune would not be NVE's.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date
from itertools import product
from typing import Any
from urllib.parse import quote

from .common import KOMMUNER, Found, Measure, Row, SourceError, Tie, http_json

NVE = "https://api01.nve.no/hydrology/forecast"
VARSOM = "https://www.varsom.no/flom-og-jordskred/varsling/"
TABLES = "https://data.ssb.no/api/pxwebapi/v2/tables/"
KEPT_DAYS = 7   # both publishers' figures here change once a year, and the site is built many times a day
YEARS = 5
LEVELS = {"-1", "0", "1", "2", "3", "4"}  # not assessed, green, yellow, orange, red
# The kind of warning: its interface, NVE's names for it, and the words used here.
KINDS = {
    "flood": ("flood/v1.0.10", ("Flomfare",), "flom", "Flomfare"),
    "landslide": ("landslide/v1.0.10", ("Jord", "Sørpe", "Flomskred"), "jordskred, flomskred og sørpeskred", "Jord-, sørpe- og flomskredfare"),
}
# What the law asks of the kommune, and what NVE pays for. They bear on every kommune, whatever its figure, so they name no answer.
DUTY = Tie("law", "Kommunen plikter å treffe forholdsregler mot naturskader slik som bestemt i plan- og bygningsloven § 11-8 tredje ledd bokstav a og § 28-1, samt ved nødvendige sikringstiltak.",
           "LOV-1994-03-25-7", "20")
SAFE_GROUND = Tie("law", "Grunn kan bare bebygges, eller eiendom opprettes eller endres, dersom det er tilstrekkelig sikkerhet mot fare eller vesentlig ulempe som følge av natur- eller miljøforhold.",
                  "LOV-2008-06-27-71", "28-1")
GRANT = "https://www.nve.no/naturfare/oekonomiske-stoetteordninger-til-kartlegging-og-sikring-mot-naturfare/tilskudd-til-kartlegging-av-flomfare/"   # read 2026-12-29
MAPPING = tuple(Tie("advice", quote, url=GRANT) for quote in (
    "Det kan søkes om tilskudd til å kartlegge faresoner for flom langs vassdrag der det i dag finnes eksisterende bebyggelse.", "Kommunen sender inn søknad innen 1. juli."))


@dataclass(frozen=True)
class Zone:
    """One measure from SSB. ``zones`` are the kinds that show whether the hazard is mapped in a kommune at all; none where the map covers the country."""
    measure: Measure
    table: str
    variable: str
    code: str
    name: str                      # SSB's own name for the code: checked, so that a code given a new meaning stops the source
    column: str = "Bygninger"
    zones: tuple[str, ...] = ()
    unmapped: str = ""


FLOOD_ZONES = ("01_flom20", "02_flom200", "03_flom1000", "04_flom200klima")
CLAY_ZONES = ("05_kvikkleire_hf", "06_kvikkleire_mf", "07_kvikkleire_lf")
COLUMNS = {"Bygninger": "Bygninger", "Veger": "Veger (km)", "IgangTillatelser": "Igangsettingstillatelser for bygninger siste 4 år"}
_WIDE = "Grovt kart som dekker hele landet. Det viser hvor faren bør undersøkes, ikke at bygningene er utsatt. Alle bygninger er med, også garasjer og uthus."
_ZONE = "Bare noen områder er kartlagt i detalj, så utenfor sonene er det ikke nødvendigvis trygt. Alle bygninger er med, også garasjer og uthus."
_NO_ZONE = "Kanskje ikke kartlagt: SSB har verken bygninger eller veger i kartlagte {} i kommunen. Det kan bety at det ikke er kartlagt, og ikke at det er trygt."


def _query(table: str, form: str, choices: list[tuple[str, str]]) -> str:
    said = [("lang", "no"), *([("outputFormat", "html"), ("outputFormatParams", "IncludeTitle")] if form == "html" else [("outputFormat", form)]), *choices]
    return f"{TABLES}{table}/data?" + "&".join(f"{quote(k, safe='')}={quote(v, safe=',*()')}" for k, v in said)


def _zone(id: str, label: str, asked: str, note: str, table: str, variable: str, code: str, name: str, ties: tuple[Tie, ...] = (), **more: Any) -> Zone:
    unit = "tillatelser" if table == "14348" else "bygninger"
    return Zone(Measure(f"ssb-{id}", "hazard", label, asked, "modelled", "Statistisk sentralbyrå (SSB)", f"https://www.ssb.no/statbank/table/{table}", unit, note, ties=ties), table, variable, code, name, **more)


_WHOLE, _PART = "Bygninger innen aktsomhetsområder for naturfare: ", "Bygninger innen kartlagte naturfarearealer: "
ZONES = (
    _zone("flood-zone-buildings", "Bygninger i kartlagt flomsone", _PART + "Flom, 200-årsflom med klimapådrag for 2100",
          "Bygninger som kan nås av en flom som i snitt kommer hvert 200. år, med klimaet som er ventet i 2100. " + _ZONE,
          "13902", "Naturfare", "04_flom200klima", "Flom, 200-årsflom med klimapådrag for 2100", ties=MAPPING, zones=FLOOD_ZONES, unmapped=_NO_ZONE.format("flomsoner")),
    _zone("quick-clay-high-buildings", "Bygninger i kvikkleiresone med høy faregrad", _PART + "Kvikkleire, høy faregrad",
          "Soner der det kan gå et større kvikkleireskred, og der faregraden er satt til høy. Null betyr at kommunen bare har soner med middels eller lav faregrad. " + _ZONE,
          "13902", "Naturfare", "05_kvikkleire_hf", "Kvikkleire, høy faregrad", zones=CLAY_ZONES, unmapped=_NO_ZONE.format("kvikkleiresoner")),
    _zone("flood-area-buildings", "Bygninger der flom kan være en fare", _WHOLE + "Flom", _WIDE, "14345", "AktsomhetsOmr", "01_flom", "Flom"),
    _zone("debris-slide-area-buildings", "Bygninger der jordskred og flomskred kan være en fare", _WHOLE + "Jord- og flomskred", _WIDE, "14345", "AktsomhetsOmr", "06_jord_og_flomskred", "Jord- og flomskred"),
    _zone("avalanche-area-buildings", "Bygninger der snøskred kan være en fare", _WHOLE + "Snøskred, tiltaksklasse s2 med skog",
          "Tallet regner med at skogen som står der nå, holder igjen snø. Hogges den, kan flere bli utsatt. " + _WIDE, "14345", "AktsomhetsOmr", "03_snoskred_s2_mskog", "Snøskred, tiltaksklasse s2 med skog"),
    _zone("storm-surge-2100-buildings", "Bygninger som stormflo kan nå i 2100", _WHOLE + "Stormflo, 200-års med klimapådrag for 2100",
          "Stormflo som i snitt kommer hvert 200. år, med havnivået som er ventet i 2100. Beregnet fra høyden på terrenget. Bølger er ikke med. Kommuner uten kyst har null. Alle bygninger er med, også garasjer og naust.",
          "14345", "AktsomhetsOmr", "13_stormflo2100_200", "Stormflo, 200-års med klimapådrag for 2100"),
    _zone("permits-in-hazard-zone", "Tillatelser til å bygge i kartlagt faresone, siste fire år", "Igangsettingstillatelser for bygninger siste 4 år: Naturfareområde",
          "Bygninger som fikk igangsettingstillatelse de fire årene før 1. januar, og som ligger i en kartlagt sone for flom, kvikkleire eller skred. Tallet sier ikke om bygningen er sikret, eller om sonen var kjent da tillatelsen ble gitt.",
          "14348", "NaturfareAktsom", "01_fare", "Naturfareområde", ties=(SAFE_GROUND,), column="IgangTillatelser", zones=("*",), unmapped=_NO_ZONE.format("faresoner")),
)


class Table:
    """SSB's answer (JSON-stat2) for a whole table, refused when it is not whole."""

    def __init__(self, table: str, answer: Any, variable: str):
        self.table, self.variable = table, variable
        if not isinstance(answer, dict) or not str(answer.get("label", "")).startswith(f"{table}:") or answer.get("id") != ["Region", variable, "ContentsCode", "Tid"]:
            raise SourceError(f"SSB table {table}: the answer is not that table")
        self.names = {v: answer["dimension"][v]["category"]["label"] for v in answer["id"]}
        codes = [sorted(i, key=i.get) for i in (answer["dimension"][v]["category"]["index"] for v in answer["id"])]
        cells = list(product(*codes))
        if len(cells) != len(answer["value"]):
            raise SourceError(f"SSB table {table}: another number of figures than asked for")
        self.cells = dict(zip(cells, answer["value"]))
        self.kinds, self.periods = codes[1], sorted(codes[3])
        self.kommuner = [c for c in codes[0] if len(c) == 4 and not c.startswith("2")]  # 21xx is Svalbard
        self.updated = str(answer.get("updated") or "")[:10]

    def check_name(self, variable: str, code: str, expected: str) -> None:
        if self.names[variable].get(code) != expected:
            raise SourceError(f"SSB table {self.table}: {variable} {code} is now {self.names[variable].get(code)!r}, not {expected!r}")

    def at(self, region: str, kind: str, column: str, period: str) -> int | float:
        value = self.cells.get((region, kind, column, period))
        # SSB has a figure in every cell of these tables; an empty one is something new, and must not become a 0 or a mark by itself.
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise SourceError(f"SSB table {self.table}: {region}, {kind}, {column}, {period} is {value!r}")
        return value


def _table_address(table: str) -> str:
    z = next(z for z in ZONES if z.table == table)
    return _query(table, "json-stat2", [("valueCodes[Region]", "*"), (f"valueCodes[{z.variable}]", "*"), ("valueCodes[ContentsCode]", "*"), ("valueCodes[Tid]", "*")])


def shown_at(z: Zone, region: str, period: str) -> str:
    """The address of this one figure at SSB, as a page a person can open."""
    return _query(z.table, "html", [("valueCodes[Region]", region), (f"valueCodes[{z.variable}]", z.code), ("valueCodes[ContentsCode]", z.column), ("valueCodes[Tid]", period)])


def _warning_days(answers: dict[int, Any], names: tuple[str, ...]) -> dict[str, dict[str, int]]:
    """The level of each day with a warning, by kommune: ``{kommune: {day: level}}``."""
    last: dict[tuple[str, str], dict[str, Any]] = {}  # the version published last, by warning and day
    for year, answer in answers.items():
        if not isinstance(answer, list) or not answer:
            raise SourceError(f"NVE has no warnings in {year}; the answer is not whole")
        for w in answer:
            day, level = w["ValidFrom"][:10], str(w["ActivityLevel"])
            if day[:4] != str(year) or level not in LEVELS or not str(w["DangerTypeName"]).startswith(names) or not isinstance(w["MunicipalityList"], list):
                raise SourceError(f"NVE's warning {w.get('Id')} is not in the shape known: {day}, level {level}, {w.get('DangerTypeName')}")
            if w.get("CapStatus") != "actual":
                continue  # a test or an exercise
            before = last.get((w["MasterId"], day))
            if before is None or w["PublishTime"] > before["PublishTime"]:
                last[w["MasterId"], day] = w
    out: dict[str, dict[str, int]] = defaultdict(dict)
    for (_, day), w in last.items():
        for m in w["MunicipalityList"]:
            out[m["Id"]][day] = max(out[m["Id"]].get(day, 0), int(w["ActivityLevel"]))
    return out


def _warning_measures(kind: str, first: int, last: int) -> tuple[tuple[Measure, int], tuple[Measure, int]]:
    _, _, words, name = KINDS[kind]
    counted = ("Varsler, ikke hendelser: Tallet sier ikke om det faktisk gikk galt. Et varsel gjelder som regel et større område, ikke bare kommunen. "
               "Hver dag telles én gang, etter det siste varselet NVE sendte for dagen. Lenken viser varslene som gjelder nå.")
    common = {"topic": "hazard", "basis": "warnings", "publisher": "Norges vassdrags- og energidirektorat (NVE), varsom.no", "page": VARSOM, "unit": "dager"}
    duty = (DUTY,) if kind == "flood" else ()   # once is enough
    return ((Measure(id=f"nve-{kind}-warning-days", label=f"Dager med varsel om {words}, {first}–{last}", asked=f"{name}, aktivitetsnivå 2 (gult), 3 (oransje) og 4 (rødt)", note="Gult, oransje eller rødt nivå. " + counted, ties=duty, **common), 2),
            (Measure(id=f"nve-{kind}-warning-days-high", label=f"Dager med oransje eller rødt varsel om {words}, {first}–{last}", asked=f"{name}, aktivitetsnivå 3 (oransje) og 4 (rødt)", note="De to høyeste nivåene. " + counted, **common), 3))


def read(get: Callable[[str], Any] = http_json, today: date | None = None) -> Found:
    last = (today or date.today()).year - 1
    first = last - YEARS + 1
    years = range(first, last + 1)
    tables = {t: _table_address(t) for t in dict.fromkeys(z.table for z in ZONES)}
    asked = {(kind, y): f"{NVE}/{path}/api/Warning/1/{y}-01-01/{y}-12-31" for kind, (path, *_) in KINDS.items() for y in years}
    region = f"{NVE}/flood/v1.0.10/api/Region/"
    addresses = [*tables.values(), region, *asked.values()]
    with ThreadPoolExecutor(3) as pool:
        got = dict(zip(addresses, pool.map(get, addresses)))

    ssb = {t: Table(t, got[a], next(z.variable for z in ZONES if z.table == t)) for t, a in tables.items()}
    kommuner = ssb["13902"].kommuner
    if len(kommuner) > KOMMUNER or any(t.kommuner != kommuner for t in ssb.values()):
        raise SourceError("SSB's tables do not have the same kommuner, or have more than there are")
    # varsom.no's address is made of the names of the fylke and the kommune, as NVE's own list has them.
    pages = {m["Id"]: f"{VARSOM}varsel/{quote(c['Name'])}/{quote(m['Name'])}/" for c in got[region] for m in c["MunicipalityList"]}
    if missing := set(kommuner) - set(pages):
        raise SourceError(f"NVE's list of kommuner lacks {sorted(missing)[:5]}")

    measures: list[Measure] = []
    rows: list[Row] = []
    for kind, (_, names, *_) in KINDS.items():
        days = _warning_days({y: got[asked[kind, y]] for y in years}, names)
        if strange := {k for k in days if k not in pages}:
            raise SourceError(f"NVE warns for numbers that are not kommuner today: {sorted(strange)[:5]}")
        for m, lowest in _warning_measures(kind, first, last):
            measures.append(m)
            rows += [Row(m.id, k, f"{first}-01-01/{last}-12-31", value=sum(level >= lowest for level in days.get(k, {}).values()), url=pages[k]) for k in kommuner]

    zones = ssb["13902"]
    for z in ZONES:
        table = ssb[z.table]
        table.check_name(z.variable, z.code, z.name)
        table.check_name("ContentsCode", z.column, COLUMNS[z.column])
        table.check_name("Region", "0", "Hele landet")
        within = zones.kinds if z.zones == ("*",) else z.zones
        period = table.periods[-1]
        measures.append(replace(z.measure, country=((period, table.at("0", z.code, z.column, period)),)))
        for k in kommuner:
            value = table.at(k, z.code, z.column, period)
            bare = not value and within and not any(zones.at(k, kind, column, period) for kind in within for column in ("Bygninger", "Veger"))
            rows.append(Row(z.measure.id, k, period, value=None if bare else value, mark=z.unmapped if bare else None, url=shown_at(z, k, period)))
    return Found(
        source="hazard", read_from=addresses,
        licence="SSB: CC BY 4.0. NVE: Norsk lisens for offentlige data (NLOD)",
        licence_verified=True,
        licence_evidence="Read 2026-12-24. SSB: https://www.ssb.no/diverse/lisens says 'Vi benytter lisensen Creative Commons Navngivelse 4.0 Internasjonal (CC BY 4.0)'. "
                         "NVE: https://api.nve.no/doc/flomvarsling/ says 'Data som ligger på api.nve.no er lisensiert under Norsk lisens for offentlige data (NLOD)'.",
        attribution="Kilder: Norges vassdrags- og energidirektorat (NVE), varsom.no; Statistisk sentralbyrå (SSB), med kart fra NVE og Kartverket",
        measures=measures, rows=rows,
        notes={"country_from": "SSB's own figure for the whole country; none is made here. NVE gives none.",
               "updated": {t: table.updated for t, table in ssb.items()},
               "split": "NVE has placed its warnings from before 2024 on today's kommuner itself; a warning for the old Ålesund (1507) stands on both Ålesund (1508) and Haram (1580)."})
