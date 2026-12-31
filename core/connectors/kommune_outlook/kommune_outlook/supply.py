"""How well drinking water, mobile networks and broadband reach the people in each kommune.

Two sources, five requests in all (one of them to SSB's list of kommune numbers):

- **Drinking water**: the table "Drikkevannsforsyning" (341) in Folkehelsestatistikk, published by Helsedirektoratet through FHI's open
  interface, from what the waterworks report. It puts people into three groups: satisfactory, uncertain, or too little data. The
  interface gives the figures for the kommuner of 2026 also for earlier years.
- **Mobile and broadband**: the two workbooks "Dekning" and "Mobildekning" from Nkom's dekningsundersøkelse. They hold one year.

What it does not say: nothing here tells whether the mobile network or broadband stays up when the power goes. Coverage is computed
from what the operators report; what "Basis" means is told in Nkom's report "Tilgang til mobildata i Norge" for 2024, not in the
workbook. Power cuts are not here: RME publishes them per fylke, not per kommune (the energy minister's answer to
Stortinget no. 3153, 25 September 2025). Mattilsynet's file of waterworks, with reserve sources, is on a host whose robots.txt closes
it to programs.

Three traps. Where *all* the people belong to waterworks with too little data, the publisher writes 0 in the other two groups; that is a
missing figure, so it gets a mark here. Nkom writes names and no kommune numbers, and two names are used twice, so a name is read
together with its fylke. And Nkom advises against comparing mobile coverage for 2025 with earlier years: the method is new.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from itertools import product
from typing import Any
from urllib.parse import urljoin

from lxml import etree, html

from .common import KOMMUNER, Found, Measure, Row, SourceError, Tie, http_bytes

KLASS = "https://data.ssb.no/api/klass/v1/classifications/131/codesAt?date="
WATER = "https://statistikk-data.fhi.no/api/open/v1/nokkel/Table/341/data"
WATER_PAGE = "https://statistikk.fhi.no/nokkel/R43hWDsfplEBLxNs3kOWhhtPARMxhn0pXRZwbPhFfvI"
NKOM_PAGE = "https://nkom.no/statistikk/nedlasting-av-datasett"
KEPT_DAYS = 7   # the figures change once a year, and the site is built many times a day
YEARS = 5
DRINKING_WATER = "FOR-2016-12-22-1868"
# What the regulation asks of the waterworks, and of every kommune whoever owns the waterworks. Which sentences bear on the figures is an AI's reading.
WATER_TIES = (
    Tie("law", "Vannverkseieren skal sikre at vannforsyningssystemet er utstyrt og dimensjonert samt har driftsplaner og beredskapsplaner for å kunne levere tilstrekkelige mengder drikkevann til enhver tid.", DRINKING_WATER, "9"),
    Tie("law", "Kommunen skal i samsvar med sivilbeskyttelsesloven kapittel 5 og hensynet til samfunnssikkerhet gitt i plan- og bygningsloven påse at forsyningen av drikkevann vurderes og følges opp.", DRINKING_WATER, "26"),
)
STRONGER = Tie("advice", "I kommuner med forsterket ekom har utvalgte basestasjoner reservestrøm som varer i opptil tre døgn.", url="https://nkom.no/sikkerhet-og-beredskap/forsterket-ekom")
FYLKER = {"OSLO": "03", "ROGALAND": "11", "MØRE OG ROMSDAL": "15", "NORDLAND": "18", "ØSTFOLD": "31", "AKERSHUS": "32", "BUSKERUD": "33", "INNLANDET": "34",
          "VESTFOLD": "39", "TELEMARK": "40", "AGDER": "42", "VESTLAND": "46", "TRØNDELAG": "50", "TROMS": "55", "FINNMARK": "56"}
_X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

Get = Callable[..., bytes]


def _water(id: str, label: str, asked: str, note: str, ties: tuple[Tie, ...] = ()) -> Measure:
    return Measure(f"fhi-{id}", "supply", label, asked, "registered", "Helsedirektoratet", WATER_PAGE, "prosent", note, ties=ties)


def _nkom(id: str, label: str, asked: str, note: str, ties: tuple[Tie, ...] = ()) -> Measure:
    return Measure(f"nkom-{id}", "supply", label, asked, "modelled", "Nasjonal kommunikasjonsmyndighet (Nkom)", NKOM_PAGE, "prosent", note, ties=ties)


_OF = "Andel av innbyggerne som får vann fra et vannverk med minst 50 brukere. De som har egen brønn, er ikke med."
_POWER = "Tallet sier ikke om nettet virker når strømmen går."
# The measure, and the two choices that make it: INDIKATOR and NIVA.
WATER_MEASURES = (
    (_water("water-steady", "Innbyggere med stabil vannforsyning", "Leveringsstabilitet, tilfredsstillende: lik eller under 30 minutter ikke-planlagte avbrudd i året per tilknyttet innbygger",
            f"{_OF} Stabil betyr at vannet var borte uten varsel i høyst 30 minutter i året, i snitt per bruker. Resten hadde lengre avbrudd, eller vannverket har gitt for lite data.", WATER_TIES), "Lev", "1"),
    (_water("water-interrupted", "Innbyggere med vannverk som hadde lengre uvarslede avbrudd", "Leveringsstabilitet, usikker: mer enn 30 minutter ikke-planlagte avbrudd per tilknyttet innbygger per år",
            f"{_OF} Grensen er mer enn 30 minutter i året, i snitt for brukerne av vannverket. Det betyr ikke at alle mistet vannet. Noen vannverk kan ha ført opp 0 fordi feltet må fylles ut."), "Lev", "2"),
    (_water("water-clean", "Innbyggere med trygge vannprøver", "Hygienisk kvalitet, tilfredsstillende: minst 4 drikkevannsanalyser mht. E. coli, og minst 95 prosent av prøvene under grenseverdien",
            f"{_OF} Gjelder prøver for tarmbakterien E. coli. Resten hadde for mange prøver med funn, eller vannverket har tatt for få prøver eller gitt for lite data."), "Hyg", "1"),
)
# The measure, the workbook on Nkom's page, the sheet, the column and the two headings above it.
NKOM_MEASURES = (
    (_nkom("mobile-area", "Areal med mobildekning", "Arealdekning for 4G og 5G på kommunenivå, 4G + 5G, Basis",
           f"Andel av kommunens areal med signal utendørs fra minst ett mobilnett. I ytterkanten av dekningen er signalet svakt. Beregnet, ikke målt på stedet. {_POWER}", (STRONGER,)),
     "Mobildekning", "Dekning_mob_kommuner_areal", "I", "4G + 5G", "Basis"),
    (_nkom("mobile-homes", "Husstander med rask mobildekning", "Husstandsdekning for 4G og 5G på kommunenivå, 4G + 5G, ≥ 30",
           f"Andel av husstandene som trolig kan laste ned med minst 30 Mbit/s fra minst ett mobilnett, utendørs. Inne kan dekningen være dårligere. {_POWER}"),
     "Mobildekning", "Dekning_mob_kommuner_husstander", "J", "4G + 5G", "≥ 30"),
    (_nkom("fibre-homes", "Husstander som kan få fiber", "Dekning for fast bredbånd på kommunenivå, teknologidekning, Fiber",
           f"Andel av husstandene som har eller kan få fiber til vanlig pris. Det er ikke andelen som har kjøpt det. {_POWER}"),
     "Dekning", "Dekning_fbb_kommuner_husstander", "C", "Teknologidekning", "Fiber"),
    (_nkom("fast-homes", "Husstander som kan få raskt bredbånd", "Dekning for fast bredbånd på kommunenivå, hastighet – alle teknologier på fast bredbånd, ≥ 100",
           f"Andel av husstandene som har eller kan få minst 100 Mbit/s nedlasting, med kabel eller fast trådløst bredbånd. Mobil og satellitt er ikke med. {_POWER}"),
     "Dekning", "Dekning_fbb_kommuner_husstander", "J", "Hastighet - alle teknologier på fast bredbånd", "≥ 100"),
)
LABELS = {"INDIKATOR": {"Hyg": "hygienisk kvalitet", "Lev": "leveringsstabilitet"}, "MEASURE_TYPE": {"RATE": "prosent", "DEKNINGSGRAD": "andel tilknyttet vannverk"},
          "NIVA": {"1": "tilfredsstillende analyseresultater", "2": "usikre analyseresultater", "3": "mangelfulle/usikre data"}}
TOO_LITTLE = "Vannverkene har gitt for lite data til å vurdere dette"


def _json(data: bytes, address: str) -> Any:
    try:
        return json.loads(data)
    except ValueError as error:
        raise SourceError(f"{address} did not answer with JSON: {error}") from error


def _kommuner(answer: Any) -> dict[str, str]:
    names = {c["code"]: c["name"] for c in answer["codes"] if c["code"] != "9999"}  # "Uoppgitt"
    if len(names) != KOMMUNER:
        raise SourceError(f"SSB's list of kommuner has {len(names)}, not {KOMMUNER}")
    return names


def _water_question() -> bytes:
    chosen = [{"code": code, "filter": "item", "values": list(choices)} for code, choices in LABELS.items()]
    years = {"code": "AAR", "filter": "bottom", "values": [str(YEARS)]}  # FHI's word for the last ones; "top" gives the oldest
    return json.dumps({"dimensions": [{"code": "GEO", "filter": "all", "values": ["*"]}, years, *chosen], "response": {"format": "json-stat2", "maxRowCount": 50000}}).encode()


def _water_rows(answer: Any, kommuner: dict[str, str], today: date) -> tuple[list[Row], dict[str, Any]]:
    if answer.get("label") != "Drikkevannsforsyning" or set(answer["id"]) != {"GEO", "AAR", *LABELS}:
        raise SourceError("the water table is not the one expected")
    axes = {}
    for code in answer["id"]:
        category = answer["dimension"][code]["category"]
        index = category["index"]
        axes[code] = list(index) if isinstance(index, list) else sorted(index, key=index.get)
        if code in LABELS and {c: category["label"].get(c) for c in axes[code]} != LABELS[code]:
            raise SourceError(f"the water table has other choices for {code} than expected")
    flags = answer["extension"]["flags"]["label"]
    cells = list(product(*axes.values()))
    if len(cells) != len(answer["value"]):
        raise SourceError(f"the water table has {len(answer['value'])} figures, not {len(cells)}")
    order = [list(axes).index(c) for c in ("GEO", "AAR", "INDIKATOR", "NIVA", "MEASURE_TYPE")]
    at = {tuple(cell[i] for i in order): value for cell, value in zip(cells, answer["value"])}
    if {c for c in axes["GEO"] if len(c) == 4} != set(kommuner):
        raise SourceError("the water table does not have the kommuner of today")
    if any(not re.fullmatch(r"(\d{4})_\1", y) for y in axes["AAR"]) or len(axes["AAR"]) != YEARS or int(max(axes["AAR"])[:4]) < today.year - 3:
        raise SourceError(f"the water table has other years than expected: {axes['AAR']}")

    def number(*key: str) -> float | str:
        """A figure, or the publisher's words for why there is none. The interface puts its flag where the figure would stand."""
        value = at[key]
        if isinstance(value, str) and value in flags:
            return f"{flags[value]} (Helsedirektoratet)"
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise SourceError(f"the water table has {value!r} for {key}")
        return value

    rows: list[Row] = []
    country: dict[str, dict[str, float]] = {}
    beside: dict[str, dict[str, dict[str, float]]] = {}
    for region, year in product(["0", *sorted(kommuner)], sorted(axes["AAR"])):
        period = year[:4]
        groups = {i: [number(region, year, i, n, "RATE") for n in "123"] for i in ("Hyg", "Lev")}
        for shares in groups.values():
            if not any(isinstance(s, str) for s in shares) and abs(sum(shares) - 100) > 0.1:
                raise SourceError(f"the three groups for water do not make up the whole in {region} in {period}")
        for m, indicator, level in WATER_MEASURES:
            share, unknown = groups[indicator][int(level) - 1], groups[indicator][2]
            if region == "0":
                if isinstance(share, str):
                    raise SourceError(f"no figure for the whole country in {period}")
                country.setdefault(m.id, {})[period] = round(share, 1)
            elif isinstance(share, str):
                rows.append(Row(m.id, region, period, mark=share))
            elif not isinstance(unknown, str) and unknown > 99.95:
                rows.append(Row(m.id, region, period, mark=TOO_LITTLE))
            else:
                rows.append(Row(m.id, region, period, value=round(share, 1)))
        if region != "0":
            more = {"supply_not_known": groups["Lev"][2], "tests_not_known": groups["Hyg"][2], "connected": number(region, year, "Lev", "1", "DEKNINGSGRAD")}
            beside.setdefault(region, {})[period] = {k: round(v, 1) for k, v in more.items() if not isinstance(v, str)}
    return rows, {"country": country, "water": beside, "water_updated": str(answer.get("updated") or "")[:10]}


def _files(page: bytes) -> dict[str, tuple[str, str]]:
    """The two workbooks on Nkom's page and their year. The address changes with every edition, so it is read from the page."""
    out: dict[str, tuple[str, str]] = {}
    for line in html.fromstring(page).iter("tr"):
        name = re.fullmatch(r"(Dekning|Mobildekning) (20\d\d)", " ".join(line[0].text_content().split())) if len(line) else None
        links = [a for a in line.xpath(".//a/@href") if a.endswith(".xlsx")]
        if name and len(links) == 1:
            address = urljoin(NKOM_PAGE, links[0])
            if name[1] in out or not address.startswith("https://nkom.no/"):
                raise SourceError(f"Nkom's page has {name[1]} twice, or at another place than nkom.no")
            out[name[1]] = address, name[2]
    if len(out) != 2:
        raise SourceError(f"Nkom's page has {sorted(out)}, not the workbooks Dekning and Mobildekning")
    return out


def _sheet(data: bytes, sheet: str) -> list[dict[str, str]]:
    """The rows of one sheet, each as column letter to text."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    link = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            ids = [s.get(link) for s in etree.fromstring(book.read("xl/workbook.xml"), parser).iter(f"{_X}sheet") if s.get("name") == sheet]
            files = [r.get("Target") for r in etree.fromstring(book.read("xl/_rels/workbook.xml.rels"), parser) if r.get("Id") in ids]
            if len(files) != 1:
                raise SourceError(f"Nkom's workbook has {len(files)} sheets named {sheet}")
            shared = ["".join(s.itertext(f"{_X}t")) for s in etree.fromstring(book.read("xl/sharedStrings.xml"), parser).iter(f"{_X}si")]
            rows = etree.fromstring(book.read(f"xl/{files[0].removeprefix('/xl/')}"), parser).iter(f"{_X}row")
            return [{re.match("[A-Z]+", c.get("r"))[0]: " ".join((shared[int(v)] if c.get("t") == "s" else v).split())
                     for c in row if (v := c.findtext(f"{_X}v")) is not None} for row in rows]
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError) as error:
        raise SourceError(f"Nkom's workbook could not be opened: {type(error).__name__}: {error}") from error


def _nkom_rows(m: Measure, table: list[dict[str, str]], column: str, group: str, heading: str, period: str, kommuner: dict[str, str]) -> list[Row]:
    codes: dict[tuple[str, str], str] = {}
    for code, name in kommuner.items():
        for part in re.sub(r" \(.*\)$", "", name).split(" - "):  # "Kárášjohka - Karasjok", "Våler (Østfold)"
            codes[part.upper(), code[:2]] = code
    top = next((i for i, r in enumerate(table) if r.get("A") == "Kommune" and r.get("B") == "Fylke"), None)
    if not top or table[top].get(column) != heading:
        raise SourceError(f"{m.id}: column {column} is no longer {heading!r}")
    above = [v for c, v in sorted(table[top - 1].items()) if c <= column and v]  # the heading stands over the first of its columns
    if not above or above[-1] != group:
        raise SourceError(f"{m.id}: column {column} no longer stands under {group!r}")
    rows: dict[str, Row] = {}
    for line in table[top + 1:]:
        if not line.get("A") and not line.get("B"):
            continue
        code = codes.get((line.get("A", "").upper(), FYLKER.get(line.get("B", "").upper(), "")))
        if code is None or code in rows:
            raise SourceError(f"{m.id}: {line.get('A')!r} in {line.get('B')!r} is not one kommune of today, or stands twice")
        try:
            share = float(line[column])
        except (KeyError, ValueError) as error:
            raise SourceError(f"{m.id}: no figure for {code}") from error
        if not 0 <= share <= 1:
            raise SourceError(f"{m.id}: {share} for {code} is not a share")
        rows[code] = Row(m.id, code, period, value=round(share * 100, 1))
    if set(rows) != set(kommuner):
        raise SourceError(f"{m.id}: {len(rows)} kommuner, not {len(kommuner)}")
    return list(rows.values())


def read(get: Get = http_bytes, today: date | None = None) -> Found:
    today = today or date.today()
    klass = f"{KLASS}{today.isoformat()}"
    kommuner = _kommuner(_json(get(klass, headers={"Accept": "application/json"}), klass))
    answer = _json(get(WATER, data=_water_question(), headers={"Content-Type": "application/json", "Accept": "application/json"}), WATER)
    rows, notes = _water_rows(answer, kommuner, today)
    files = _files(get(NKOM_PAGE))
    books = {name: get(address) for name, (address, _) in files.items()}
    for m, book, sheet, column, group, heading in NKOM_MEASURES:
        rows += _nkom_rows(m, _sheet(books[book], sheet), column, group, heading, files[book][1], kommuner)
    return Found(
        source="supply",
        read_from=[klass, WATER, NKOM_PAGE, *(address for address, _ in files.values())],
        licence="Vann: NLOD 2.0. Mobil og bredbånd: ikke oppgitt",
        licence_verified=False,
        licence_evidence="Water: FHI's terms of use, https://www.fhi.no/om/om-nettstedet/om-www.fhi.no-og-vilkar-for-bruk, say that data from statistikk.fhi.no and the open interface at statistikk-data.fhi.no are under Norsk lisens for "
                         "offentlige data (NLOD) 2.0. Mobile and broadband: no licence was found on Nkom's download page or in its method document. So it is not verified for the "
                         "whole (all read 2026-12-24).",
        attribution="Kilder: Helsedirektoratet, Folkehelsestatistikk (Vannverksregisteret ved Folkehelseinstituttet), og Nasjonal kommunikasjonsmyndighet (Nkom), Dekningsundersøkelsen",
        measures=[*(replace(m[0], country=tuple(sorted(notes["country"][m[0].id].items()))) for m in WATER_MEASURES), *(m[0] for m in NKOM_MEASURES)],
        rows=rows,
        notes={**notes,
               "water_from": "connected: share of all people in the kommune who get water from a waterworks with at least 50 users; the publisher's own figure can pass 100. "
                             "supply_not_known and tests_not_known: share of those users whose waterworks gave too little data.",
               "mobile_break": "Nkom advises against comparing mobile coverage for 2025 with earlier years: one operator changed its method."},
    )
