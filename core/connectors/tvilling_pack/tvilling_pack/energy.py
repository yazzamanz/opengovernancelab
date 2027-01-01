"""Oil and gas (Sokkeldirektoratet, norskpetroleum.no) and the electricity between Norway and other countries (Energy-Charts)."""

from __future__ import annotations

import io
import json
import re
import sys
import time
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from typing import Any
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from ogl_publish.tvilling.maps import utm33

from .shape import line, rings
from .web import Patience, SourceError, Web

TABLE = "https://factpages.sodir.no/public?/Factpages/external/tableview/{name}&rs:Command=Render&rc:Toolbar=false&rc:Parameters=f&IpAddress=not_used&CultureCode=nb-no&rs:Format=CSV&Top100=false"
SHAPES = "https://factmaps.sodir.no/api/rest/services/DataService/Data/MapServer/{layer}/query?where=1%3D1&outFields=*&outSR=25833&f=geojson&geometryPrecision=0&maxAllowableOffset=150"
PRODUCED = ("prfPrdOilNetMillSm3", "prfPrdGasNetBillSm3", "prfPrdNGLNetMillSm3", "prfPrdCondensateNetMillSm3", "prfPrdOeNetMillSm3")
RESERVES = ("fldRecoverableOE", "fldRemainingOE", "fldRemainingOil", "fldRemainingGas")
SEAS = {"North sea": "Nordsjøen", "Norwegian sea": "Norskehavet", "Barents sea": "Barentshavet"}
HOLDS = {"OIL": "Olje", "GAS": "Gass", "OIL/GAS": "Olje og gass", "GAS/CONDENSATE": "Gass og kondensat", "OIL/CONDENSATE": "Olje og kondensat"}
STATES = {"Producing": "I produksjon", "Shut down": "Stengt", "Approved for production": "Vedtatt utbygd"}
CARRIES = {"Gas": "gas", "Oil": "oil", "Condensate": "oil", "Co2 injection": "co2"}


def _title(name: str) -> str:
    return " ".join(word if any(c.isdigit() for c in word) else word.capitalize() for word in name.split())


def _parts(geometry: dict[str, Any] | None, single: str) -> list[Any]:
    return [] if not geometry else [geometry["coordinates"]] if geometry["type"] == single else geometry["coordinates"]


def oil(web: Web) -> dict[str, Any]:
    """Fields, pipelines and installations. The state's income from petroleum is not here: it is in the state budget, and the export adds it."""
    made: dict[int, dict[str, list[float]]] = defaultdict(dict)
    left: dict[int, dict[str, list[float]]] = defaultdict(dict)
    number = lambda text: float(text or 0)  # noqa: E731
    for row in web.csv(TABLE.format(name="field_production_yearly"), ("prfYear", "prfNpdidInformationCarrier", *PRODUCED)):
        made[int(row["prfNpdidInformationCarrier"])][row["prfYear"]] = [round(number(row[name]), 3) for name in PRODUCED]
    for row in web.csv(TABLE.format(name="field_reserves"), ("fldNpdidField", "fldVersion", *RESERVES)):
        left[int(row["fldNpdidField"])][row["fldVersion"]] = [round(number(row[name]), 2) for name in RESERVES]
    whole = {row["prfYear"]: [number(row[name]) for name in PRODUCED] for row in web.csv(TABLE.format(name="field_production_totalt_NCS_year__DisplayAllRows"), ("prfYear", *PRODUCED))}
    fields, pipes, places = [], [], []
    for feature in web.json(SHAPES.format(layer=7100))["features"]:
        p, i = feature["properties"], feature["properties"]["fldNpdidField"]
        borders = rings([ring for area in _parts(feature["geometry"], "Polygon") for ring in area], 120)
        fields.append([i, _title(p["fldName"]), HOLDS.get(p["fldHcType"], p["fldHcType"]), STATES[p["fldCurrentActivitySatus"]], SEAS[p["fldMainArea"]], p["cmpLongName"], p["fldDiscoveryYear"],
                       p["fldMainSupplyBase"], p["fldFactPageUrl"], borders, made.get(i, {}), left.get(i, {})])
    for feature in web.json(SHAPES.format(layer=6100))["features"]:
        p = feature["properties"]
        if feature["geometry"] and p["pplCurrentPhase"] != "DECOMMISSIONED":
            pipes.append([p["pplMapLabel"] or p["pplBelongsToName"], CARRIES.get(p["pplMedium"], "gas"), [line(path, 250) for path in _parts(feature["geometry"], "LineString") if len(path) > 1]])
    for feature in web.json(SHAPES.format(layer=6000))["features"]:
        p, on_land = feature["properties"], feature["properties"]["fclKind"] == "ONSHORE FACILITY"
        if p["fclPhase"] == "IN SERVICE" and p["fclNationCode2"] == "NO" and (feature["geometry"] or {}).get("coordinates") and (on_land or p["fclSurface"] == "Y" and p["fclFixedOrMoveable"] == "FIXED"):
            places.append([_title(p["fclName"]), *map(int, feature["geometry"]["coordinates"][:2]), int(on_land)])
    if len(fields) < 120 or not whole:
        raise SourceError(f"Sokkeldirektoratet gave {len(fields)} fields")
    return {"f": fields, "pipe": pipes, "fac": places, "tot": whole}


def oil_series(whole: dict[str, list[float]], this_year: int) -> dict[str, Any]:
    """All that has been produced each year, in million standard cubic metres of oil equivalents, until the last year that is over. The export adds the publishers' forecast."""
    years = sorted(int(year) for year in whole if int(year) < this_year)
    if years != list(range(years[0], this_year)):
        raise SourceError("Sokkeldirektoratet's production has a year without a figure")
    return {"name": "Olje og gass, produksjon", "unit": "mill. Sm³", "y": years[0], "v": [round(whole[str(year)][4], 1) for year in years], "last": years[-1],
            "src": ["Sokkeldirektoratet. Anslaget for årene som kommer: Sokkeldirektoratet og Energidepartementet", "https://www.norskpetroleum.no/en/production-and-exports/production-forecasts/"]}


# --- electricity between countries

NVE_2025 = ["NVE-RME, Driften av kraftsystemet 2025", "https://www.nve.no/media/20039/driften-av-kraftsystemet2025.pdf"]
NVE_2021 = ["NVE-RME, Driften av kraftsystemet 2021", "https://publikasjoner.nve.no/rme_rapport/2022/rme_rapport2022_03.pdf"]
SNL = ["Store norske leksikon", "https://snl.no/kraftutveksling_med_utlandet"]
# Read by an AI session on 28 December 2026 from the sources named on each row, and marked so in the pack. ``cap`` is MW out and in, ``av`` the per cent of it that was there in the year ``av_y``.
# ``p`` is a few points in degrees between the two ends, drawn as a line: not the surveyed course of a cable.
LINKS: list[dict[str, Any]] = [
    {"id": "dk", "api": "Denmark", "land": "Danmark", "name": "Skagerrak 1–4", "what": "Fire sjøkabler", "from": "Kristiansand", "to": "Tjele", "yr": "1977, 1993 og 2014", "cap": [1680, 1680], "av": [98, 98], "av_y": 2025, "note": None,
     "p": [[[58.260, 7.899], [58.129, 8.168], [57.126, 9.066], [56.479, 9.567]]], "src": [NVE_2025, SNL]},
    {"id": "nl", "api": "Netherlands", "land": "Nederland", "name": "NorNed", "what": "Sjøkabel, 580 km", "from": "Feda", "to": "Eemshaven", "yr": "2008", "cap": [723, 723], "av": [63, 67], "av_y": 2025,
     "note": "Kabelen tåler raske skift i retning dårlig. Siden 2022 er den kjørt med høyst 620 MW mens den venter på utbedring.",
     "p": [[[58.283, 6.865], [57.4, 6.2], [55.2, 5.6], [53.9, 6.3], [53.434, 6.866]]], "src": [NVE_2025, SNL]},
    {"id": "de", "api": "Germany", "land": "Tyskland", "name": "NordLink", "what": "Sjøkabel og linje, 625 km", "from": "Tonstad", "to": "Wilster", "yr": "2020–2021", "cap": [1444, 1444], "av": [80, 83], "av_y": 2025,
     "note": "Den tyske operatøren setter i perioder ned kapasiteten for å skjerme sitt eget nett.",
     "p": [[[58.668, 6.754], [58.266, 6.680], [57.0, 6.9], [55.2, 7.4], [54.1, 8.6], [53.919, 9.344]]], "src": [NVE_2025, SNL]},
    {"id": "gb", "api": "United Kingdom", "land": "Storbritannia", "name": "North Sea Link", "what": "Sjøkabel, om lag 720 km", "from": "Kvilldal", "to": "Blyth", "yr": "2021", "cap": [1400, 1400], "av": [92, 89], "av_y": 2025,
     "note": "Import til Norge er i perioder satt ned med opptil 200 MW fra mai 2025 til november 2026, av hensyn til det norske nettet.",
     "p": [[[59.517, 6.640], [59.2, 5.2], [57.6, 2.2], [55.9, -0.6], [55.128, -1.51]]], "src": [NVE_2025, SNL]},
    {"id": "se", "api": "Sweden", "land": "Sverige", "name": "Linjene til Sverige", "what": "Ni linjer over grensen", "from": "Østfold, Nea, Rana og Ofoten", "to": "Sverige", "yr": None, "cap": [3695, 3995], "av": None, "av_y": None,
     "note": "Kapasiteten er den høyeste som ble gitt til markedet i 2021. Det finnes ikke åpne tall for hver linje her, så tallet er summen av alle.",
     "p": [[[59.22, 11.35], [58.95, 12.1]], [[63.1, 11.7], [63.35, 12.9]], [[66.1, 14.1], [65.6, 15.6]], [[68.4, 17.4], [67.7, 17.8]]], "src": [NVE_2021, SNL]},
    {"id": "fi", "api": "Finland", "land": "Finland", "name": "Linjen til Finland", "what": "Én linje", "from": "Varangerbotn", "to": "Ivalo", "yr": None, "cap": [120, 120], "av": None, "av_y": None,
     "note": "Store norske leksikon oppgir 70 til 120 MW.", "p": [[[70.17, 28.55], [69.4, 27.8], [68.66, 27.55]]], "src": [SNL]},
]
SHOWN = ("id", "land", "name", "what", "from", "to", "yr", "cap", "av", "av_y", "src", "note")
FIRST_YEAR = 2015
FLOWS = "https://api.energy-charts.info/cbpf"
ENERGY_CHARTS = ["Energy-Charts, Fraunhofer ISE", "https://www.energy-charts.info/charts/power/chart.htm?c=NO"]
STATNETT_DATA = "https://driftsdata.statnett.no"
STATNETT = ["Statnett", "https://www.statnett.no/for-aktorer-i-kraftbransjen/tall-og-data-fra-kraftsystemet/"]
STATNETT_SECONDS = 1800
ENERGY_CHARTS_SECONDS = 3600  # on 29 December 2026 it gave no answer from 04:16 to 04:53 UTC, nor just after 06. The run waits an hour for it, and then asks Statnett
QUARTERS_A_WEEK, QUARTERS_A_YEAR = 4 * 24 * 7, 4 * 24 * 365
WAIT_FOR_ALL = 4 * 6  # quarters back from the newest
ENOUGH = 0.98  # of the quarters of a month
STILL = 0.0005  # GW: less than this is no flow
OSLO = ZoneInfo("Europe/Oslo")


def _link(about: dict[str, Any], flow: list[float | None], when: list[datetime], last: int, first_year: int, whole_months: bool) -> dict[str, Any]:
    """``m``: GWh out and in for each month from ``m0`` on. ``h``: MW out, hour by hour for the last week. ``ut`` and ``inn``: per cent of the last year, or of the time since ``since``.
    ``flow`` is in GW, and import is positive. With ``whole_months`` the figures may begin or stop inside a month: such a month is not shown, for its sum would be too low."""
    sums: dict[int, list[float]] = {}
    for at in range(last + 1):
        if (gigawatt := flow[at]) is not None:
            month = sums.setdefault((when[at].year - first_year) * 12 + when[at].month - 1, [0.0, 0.0])
            month[gigawatt >= 0] += abs(gigawatt) / 4
    if whole_months:
        asked = Counter((moment.year - first_year) * 12 + moment.month - 1 for moment in when[:last + 1])
        begins = (when[0].year - first_year) * 12 + when[0].month - 1
        if when[0].day > 1:
            sums.pop(begins, None)
        measured = Counter((when[at].year - first_year) * 12 + when[at].month - 1 for at in range(last + 1) if flow[at] is not None)
        sums = {month: sums[month] for month in sums if measured[month] >= ENOUGH * asked[month]}
    start = last - QUARTERS_A_WEEK + 1
    hours = [[v for v in flow[start + 4 * h:start + 4 * h + 4] if v is not None] for h in range(24 * 7)]
    year = [v for v in flow[max(0, last - QUARTERS_A_YEAR):last + 1] if v is not None]
    if not year:
        raise SourceError(f"no flow for {about['land']} in the last year")
    share = lambda test: round(100 * sum(map(test, year)) / len(year))  # noqa: E731
    return {**{name: about[name] for name in SHOWN}, "p": [[n for point in path for n in utm33(point[1], point[0])] for path in about["p"]],
            "m": [[round(n, 1) for n in sums[m]] if m in sums else None for m in range(12 * (when[last].year - first_year + 1))], "h": [round(-1000 * sum(q) / len(q)) if q else None for q in hours],
            "now": None if flow[last] is None else round(-1000 * flow[last]), "ut": share(lambda v: v < -STILL), "inn": share(lambda v: v > STILL), "top": [round(-1000 * min(year)), round(1000 * max(year))]}


def _layer(by: list[str], seconds: list[int], flows: dict[str, list[float | None]], first_year: int, whole_months: bool = False) -> dict[str, Any]:
    """The page's file. ``by`` is who measured or published the flow, by name and address: the page names it."""
    if len(seconds) <= QUARTERS_A_WEEK or any(b - a != 900 for a, b in zip(seconds[-QUARTERS_A_WEEK:], seconds[-QUARTERS_A_WEEK + 1:])):
        raise SourceError(f"{by[0]} does not answer with a figure for every quarter of an hour")
    # Every link still at once is a source that is out, as Statnett's map of flows was on 30 December 2026, and not a figure
    flows = {country: list(flow) for country, flow in flows.items()}
    for at in range(len(seconds)):
        if all(flow[at] is None or abs(flow[at] or 0) <= STILL for flow in flows.values()):
            for flow in flows.values():
                flow[at] = None
    moving = lambda at: sum(1 for flow in flows.values() if flow[at] is not None and abs(flow[at] or 0) > STILL)  # noqa: E731
    last = next((at for at in reversed(range(len(seconds))) if moving(at) >= 4), None)  # the newest quarters are sometimes only partly in
    if last is not None:  # one link can be some quarters behind the others: a little older, and with a figure for every link, is better
        last = next((at for at in range(last, max(-1, last - WAIT_FOR_ALL), -1) if moving(at) >= 4 and all(flow[at] is not None for flow in flows.values())), last)
    if last is None or last < QUARTERS_A_WEEK:
        raise SourceError(f"{by[0]} gave no flow")
    when = [datetime.fromtimestamp(second, OSLO) for second in seconds]
    since = when[0].date() if last < QUARTERS_A_YEAR else None
    return {"by": by, "since": since and since.isoformat(), "t": when[last].isoformat(), "m0": f"{first_year}-01", "h0": when[last - QUARTERS_A_WEEK + 1].isoformat(),
            "links": [_link(about, flows[about["id"]], when, last, first_year, whole_months) for about in LINKS]}


def _energy_charts(web: Web, today: date) -> dict[str, Any]:
    patience = Patience(until=time.monotonic() + ENERGY_CHARTS_SECONDS)
    seconds: list[int] = []
    flows: dict[str, list[float | None]] = {about["id"]: [] for about in LINKS}
    for year in range(FIRST_YEAR, today.year + 1):
        answer = web.json(FLOWS, patience=patience, country="no", start=f"{year}-01-01", end=min(today, date(year, 12, 31)).isoformat())
        by_country = {c["name"]: c["data"] for c in answer["countries"]}
        seconds += answer["unix_seconds"]
        for about in LINKS:
            flows[about["id"]] += by_country.get(about["api"]) or [None] * len(answer["unix_seconds"])
    return _layer(ENERGY_CHARTS, seconds, flows, FIRST_YEAR)


# Statnett's areas on the other side of each border: every one of them must have a figure before the country has one.
BORDERS = {"dk": {("NO2", "DK1")}, "nl": {("NO2", "NL")}, "de": {("NO2", "DE")}, "gb": {("NO2", "EN")}, "fi": {("NO4", "FI")}, "se": {("NO1", "SE3"), ("NO3", "SE2"), ("NO4", "SE1"), ("NO4", "SE2")}}


def _statnett(web: Web, today: date) -> dict[str, Any]:
    """The flow Statnett publishes for each border. MW, and out of the first area is positive. Some borders have one figure for each hour until 2025, and then one for each quarter.
    It is asked for everything updated since the first of January last year. On 29 December 2026 that was all it had, back to January 2024, 335 MB in seven minutes. Statnett calls
    ``PhysicalFlowMap/GetTranFlow``, which asks the same table, temporary (driftsdata.statnett.no/restapi/swagger/docs/v1)."""
    start = datetime(today.year - 1, 1, 1, tzinfo=OSLO)
    web.robots(STATNETT_DATA, "/restapi/PhysicalFlow/GetTranFlowUpdatedSince")
    body = web.bytes(f"{STATNETT_DATA}/restapi/PhysicalFlow/GetTranFlowUpdatedSince?UpdatedSince={start.astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}",
                     patience=Patience(until=time.monotonic() + STATNETT_SECONDS, timeout=900, waits=(60, 300)))
    if not body.rstrip().endswith(b"]"):
        raise SourceError("Statnett's answer is not a whole list")
    border = {pair: (country, 1) for country, pairs in BORDERS.items() for pair in pairs} | {pair[::-1]: (country, -1) for country, pairs in BORDERS.items() for pair in pairs}
    borders: dict[tuple[str, int], dict[int, dict[int, float]]] = defaultdict(lambda: defaultdict(dict))  # by country and which border, and by day: the second and the MW
    for m in re.finditer(rb"\{[^{}]*\}", body):  # one row at a time: a year is some hundred megabytes, most of it between other countries
        if b'"NO' not in m[0]:
            continue
        row = json.loads(m[0])
        pair = (row["OutAreaElspotId"], row["InAreaElspotId"])
        if pair in border and row["Value"] is not None:
            country, way = border[pair]
            second = int(row["MeasureDate"] // 1000)
            borders[country, hash(frozenset(pair))][second // 86400][second] = way * row["Value"]
    found: dict[int, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for (country, _), days in borders.items():
        for measured in days.values():
            hourly = all(second % 3600 == 0 for second in measured)  # a figure for an hour is the mean of it, and holds for each of its quarters
            for second, megawatt in measured.items():
                for quarter in range(4 if hourly else 1):
                    found[second + 900 * quarter][country].append(megawatt)
    if not found:
        raise SourceError("Statnett gave no flow over the Norwegian borders")
    seconds = list(range(min(found), max(found) + 1, 900))
    whole = lambda at, country: -sum(found[at][country]) / 1000 if at in found and len(found[at][country]) == len(BORDERS[country]) else None  # noqa: E731
    return _layer(STATNETT, seconds, {about["id"]: [whole(at, about["id"]) for at in seconds] for about in LINKS}, datetime.fromtimestamp(seconds[0], OSLO).year, whole_months=True)


def cables(web: Web, today: date) -> dict[str, Any]:
    """Energy-Charts has every month since 2015, and is asked first. When it does not answer, Statnett has the last week and the months since it began."""
    try:
        return _energy_charts(web, today)
    except (SourceError, KeyError) as error:
        why = f"Energy-Charts: {type(error).__name__}: {str(error)[:200]}"
        print(f"{why}. Statnett is asked.", file=sys.stderr, flush=True)
        try:
            layer = _statnett(web, today)
        except (SourceError, ValueError, KeyError) as other:
            raise SourceError(f"{why}. Statnett: {type(other).__name__}: {str(other)[:200]}") from other
        web.notes.append(why)
        return layer


# --- a workbook, read without a library for it

MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def sheet(packed: bytes, name: str | None = None) -> list[list[str | float | None]]:
    """The rows of a sheet in an .xlsx file: the one called ``name``, or the first."""
    with zipfile.ZipFile(io.BytesIO(packed)) as book:
        shared = [] if "xl/sharedStrings.xml" not in book.namelist() else ["".join(t.text or "" for t in si.iter(f"{MAIN}t")) for si in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))]
        links = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(book.read("xl/_rels/workbook.xml.rels"))}
        sheets = {s.get("name"): links[s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")] for s in ElementTree.fromstring(book.read("xl/workbook.xml")).iter(f"{MAIN}sheet")}
        if name is not None and name not in sheets:
            raise SourceError(f"the workbook has no sheet called {name}, only {', '.join(map(str, sheets))}")
        target = str(sheets[name] if name is not None else next(iter(sheets.values()))).lstrip("/")
        content = ElementTree.fromstring(book.read(target if target.startswith("xl/") else f"xl/{target}"))
    out = []
    for row in content.iter(f"{MAIN}row"):
        cells: list[str | float | None] = []
        for cell in row.iter(f"{MAIN}c"):
            letters, column = re.match(r"[A-Z]+", cell.get("r") or "A")[0], 0  # type: ignore[index]
            for letter in letters:
                column = 26 * column + ord(letter) - 64
            cells += [None] * (column - len(cells))
            value, kind = cell.findtext(f"{MAIN}v"), cell.get("t")
            if kind == "inlineStr":
                cells[column - 1] = "".join(t.text or "" for t in cell.iter(f"{MAIN}t"))
            elif value is not None:
                cells[column - 1] = shared[int(value)] if kind == "s" else value if kind in ("str", "b", "e") else float(value)
        out.append(cells)
    return out
