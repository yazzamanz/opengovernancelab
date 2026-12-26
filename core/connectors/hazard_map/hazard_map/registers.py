"""Which schools and nursing homes there are, and where: Udir's and Brønnøysundregistrene's registers for the names,
Kartverket for the address and for the buildings the cadastre has as a school or a nursing home.

A register has one place for each school, often at its address by the road. The buildings are what a flood reaches, so each building of the
right type is given to the nearest school or nursing home within ``REACH`` metres, and those points are held against the zones. With no such
building the register's own place is used, and the row says so.
"""

from __future__ import annotations

import io
import math
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import quote, urlencode

from . import geo, gml, web

SCHOOLS = "https://data-nsr.udir.no/v4"
UNITS = "https://data.brreg.no/enhetsregisteret/api/underenheter"
ADDRESSES = "https://ws.geonorge.no/adresser/v1/sok"
BUILDINGS = "https://wfs.geonorge.no/skwms1/wfs.matrikkelen-bygningspunkt"
NURSING_CODE = "87.102"  # Sykehjemstjenester in the standard for industries that applies from 2025
# Units under that code where nobody lives: kitchens, laundries and offices. The register does not mark them; their own name does.
NOT_A_HOME = re.compile(r"kjøkken|vaskeri|kontor|administrasjon|stabsfun", re.IGNORECASE)
SCHOOL_CATEGORIES = ("1", "2")  # primary and lower secondary, and upper secondary
# The cadastre's building types. The first list is used when a place has one near; the second only when it has none of the first.
TYPES = {"school": (("613", "614", "615", "616"), ("619",)), "nursing_home": (("721",), ("722", "729")), "hospital": (("719",), ()), "police": (("821",), ()), "fire_station": (("822",), ()),
         "airport": (("411",), ())}
STANDING = {"TB", "FA", "MB"}  # in use, finished, or allowed in use before it is finished; the others are only planned or being built
REACH = 300.0
AIRPORT_REACH = 1700.0  # an airport's own place is the middle of the runway, and its terminal and tower can stand far from it
SAME_PLACE = 30.0
AT_ONCE = 4

Get = Callable[..., Any]


def utm33(lat: float, lon: float) -> geo.Point:
    """EUREF89 latitude and longitude to UTM zone 33 (Krüger's series to the fourth order; within a centimetre in Norway)."""
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    n = f / (2 - f)
    big = a / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    alpha = (n / 2 - 2 * n**2 / 3 + 5 * n**3 / 16 + 41 * n**4 / 180, 13 * n**2 / 48 - 3 * n**3 / 5 + 557 * n**4 / 1440, 61 * n**3 / 240 - 103 * n**4 / 140, 49561 * n**4 / 161280)
    phi, lam = math.radians(lat), math.radians(lon - 15.0)
    e = 2 * math.sqrt(n) / (1 + n)
    t = math.sinh(math.atanh(math.sin(phi)) - e * math.atanh(e * math.sin(phi)))
    xi, eta = math.atan2(t, math.cos(lam)), math.atanh(math.sin(lam) / math.sqrt(1 + t * t))
    x = eta + sum(c * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, c in enumerate(alpha, 1))
    y = xi + sum(c * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, c in enumerate(alpha, 1))
    return 500000 + k0 * big * x, k0 * big * y


def at_address(get: Get, street: str | None, kommune: str | None) -> geo.Point | None:
    """Where Kartverket has this address. Two house numbers ("Hoveveien 2-4") are asked for by the first."""
    if not street or not kommune:
        return None
    words = re.sub(r"(?<=\d)\s*[-–/]\s*\d+\s*$", "", re.sub(r"(?<=\d) (?=[A-Za-z]$)", "", street))
    asked: list[dict[str, str]] = [{"adressetekst": words}]
    if parts := re.fullmatch(r"(.+?)\s+(\d+)", words):  # "Schweigaards gate 34" can be there only as 34A, 34B and so on
        asked.append({"adressenavn": parts[1], "nummer": parts[2]})
    for fields in asked:
        if found := get(f"{ADDRESSES}?{urlencode({**fields, 'kommunenummer': kommune}, quote_via=quote)}")["adresser"]:
            return utm33(found[0]["representasjonspunkt"]["lat"], found[0]["representasjonspunkt"]["lon"])
    return None


def schools(get: Get = web.fetch_json) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Every active school in Udir's register that is in Norway, and those that could not be placed: neither by the register nor by their address."""
    listed = {e["Organisasjonsnummer"]: e for c in SCHOOL_CATEGORIES for e in get(f"{SCHOOLS}/enheter/skolekategori/{c}")["EnhetListe"]
              if e["ErAktiv"] and e["ErSkole"] and not e["Kommunenummer"].startswith(("25", "21", "99"))}
    with ThreadPoolExecutor(AT_ONCE) as pool:
        whole = list(pool.map(lambda number: get(f"{SCHOOLS}/enhet/{number}"), sorted(listed)))
    def locate(e: Mapping[str, Any]) -> geo.Point | None:
        at = e.get("Koordinat") or {}
        if at.get("Breddegrad") and at.get("Lengdegrad"):
            return utm33(at["Breddegrad"], at["Lengdegrad"])
        address = e.get("Beliggenhetsadresse") or {}
        return at_address(get, street([address.get("Adresse") or ""]), e["Kommune"]["Kommunenummer"]) if address.get("Land") in (None, "Norge") else None
    with ThreadPoolExecutor(AT_ONCE) as pool:
        places = list(pool.map(locate, whole))
    out: list[dict[str, Any]] = []
    without: list[dict[str, Any]] = []
    for e, place in zip(whole, places):
        if place is None:
            without.append({"kind": "school", "name": e["Navn"], "kommune": e["Kommune"]["Kommunenummer"]})
            continue
        out.append({"id": e["Organisasjonsnummer"], "kind": "school", "name": e["Navn"], "kommune": e["Kommune"]["Kommunenummer"], "place": place, "others": 0,
                    "pupils": e.get("Elevtall") or None})
    return out, without


def street(lines: Sequence[str]) -> str | None:
    return next((line.strip() for line in lines if re.search(r"\d", line) and not re.match(r"(?i)\s*(postboks|pb\b)", line)), None)


def nursing_homes(get: Get = web.fetch_json) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Every unit registered as a nursing home, at the place of its address, and those whose address could not be placed.

    A unit whose name says kitchen, laundry or office is left out. Several units at one address (wards) are one place on the map, with the count of the others.
    """
    return units_at("nursing_home", NURSING_CODE, lambda name: not NOT_A_HOME.search(name), get)


def units_at(kind: str, code: str, keep: Callable[[str], bool], get: Get = web.fetch_json, same_place: float = SAME_PLACE) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The units registered under one code whose name is kept, one row for each place, and those whose address could not be placed."""
    units, page = [], 0
    while True:
        answer = get(f"{UNITS}?{urlencode({'naeringskode': code, 'size': 500, 'page': page})}")
        units += [u for u in answer.get("_embedded", {}).get("underenheter", []) if not u.get("nedleggelsesdato") and u["naeringskode1"]["kode"] == code and keep(u["navn"])]
        page += 1
        if page >= answer["page"]["totalPages"]:
            break

    def locate(unit: Mapping[str, Any]) -> geo.Point | None:
        address = unit.get("beliggenhetsadresse") or {}
        return at_address(get, street(address.get("adresse") or []), address.get("kommunenummer"))

    units.sort(key=lambda u: u["organisasjonsnummer"])
    with ThreadPoolExecutor(AT_ONCE) as pool:
        places = list(pool.map(locate, units))
    out: list[dict[str, Any]] = []
    for unit, place in sorted(zip(units, places), key=lambda p: -(p[0].get("antallAnsatte") or 0)):  # the largest unit gives the name
        if place is None:
            continue
        kommune = unit["beliggenhetsadresse"]["kommunenummer"]
        same = next((h for h in out if h["kommune"] == kommune and math.dist(h["place"], place) <= same_place), None)
        if same:
            same["others"] += 1
        else:
            out.append({"id": unit["organisasjonsnummer"], "kind": kind, "name": plain_name(unit["navn"]), "kommune": kommune, "place": place, "others": 0, "pupils": None})
    return out, [{"kind": kind, "name": plain_name(u["navn"]), "kommune": (u.get("beliggenhetsadresse") or {}).get("kommunenummer")} for u, p in zip(units, places) if p is None]


SMALL = {"og", "i", "på", "for", "av", "til", "ved"}
KEPT = {"AS", "HF", "SA", "BA", "BHT", "HDO", "KF", "NKS"}


def plain_name(name: str) -> str:
    """Enhetsregisteret writes every name in capitals. "SOLBAKKEN SYKEHJEM AS" is shown as "Solbakken sykehjem AS"."""
    if name != name.upper():
        return name
    general = {"sykehjem", "sjukeheim", "sykeheim", "omsorgssenter", "omsorgsenter", "helsesenter", "bosenter", "aldershjem", "avdeling", "avd", "institusjon", "institusjonstjenester", "bo", "behandlingssenter", "servicesenter",
               "helse", "omsorg", "senter", "helsetun", "bofellesskap", "aldersheim", "pleie", "rehabilitering", "korttidsavdeling", "kommune", "dag", "døgn", "sykehus", "sykehuset", "sjukehus", "sjukehuset", "hospital", "politistasjon", "politistasjonsdistrikt", "politihus", "lensmannskontor", "lufthavn", "diakonale", "heim", "hjem", "tjenester", "sykehjemstjenester"}
    words = [w if w in KEPT or re.search(r"\d", w) else w.lower() if i and re.sub(r"\W", "", w).lower() in SMALL | general else "-".join(part[:1] + part[1:].lower() for part in w.split("-")) for i, w in enumerate(name.split())]
    return " ".join(words)


NAMESPACE = "http://skjema.geonorge.no/SOSI/produktspesifikasjon/Matrikkelen-Bygningspunkt/20211101"


def buildings(types: Sequence[str], fetch: Callable[..., bytes] = web.fetch, cache: Path | None = None) -> list[dict[str, Any]]:
    """The place and type of every standing building of these types in the cadastre, one request for each type."""
    def ask(kind: str) -> bytes:
        rule = (f'<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0" xmlns:app="{NAMESPACE}"><fes:PropertyIsEqualTo>'
                f"<fes:ValueReference>app:bygningstype</fes:ValueReference><fes:Literal>{kind}</fes:Literal></fes:PropertyIsEqualTo></fes:Filter>")
        query = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": "app:Bygning", "srsName": "urn:ogc:def:crs:EPSG::25833", "FILTER": rule}
        return web.kept(cache, f"buildings-{kind}.xml", lambda: fetch(f"{BUILDINGS}?{urlencode(query)}", timeout=300))
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(ask, types))
    out = {}
    for answer in answers:
        for node in gml.features(io.BytesIO(answer), frozenset({"Bygning"})):
            if gml.word(node, "bygningsstatus") in STANDING and (found := gml.lines(node)):
                number = gml.word(node, "bygningsnummer")
                out[number] = {"id": number, "type": gml.word(node, "bygningstype"), "place": found[0][0]}
    return [out[number] for number in sorted(out)]


def give_buildings(places: Sequence[dict[str, Any]], stock: Sequence[Mapping[str, Any]]) -> int:
    """Set ``points`` and ``from_building`` on every place; the number of school and nursing home buildings that belong to none is returned."""
    grid: dict[tuple[str, int, int], list[dict[str, Any]]] = defaultdict(list)
    reach = {kind: AIRPORT_REACH if kind == "airport" else REACH for kind in TYPES}
    for p in places:
        p["near"] = [[], []]
        size = reach.get(p["kind"], REACH)
        grid[p["kind"], int(p["place"][0] // size), int(p["place"][1] // size)].append(p)
    left = 0
    for b in stock:
        kind, order = next((k, i) for k, lists in TYPES.items() for i, types in enumerate(lists) if b["type"] in types)
        i, j = int(b["place"][0] // reach[kind]), int(b["place"][1] // reach[kind])
        close = [(math.dist(p["place"], b["place"]), p["id"], p) for a in (-1, 0, 1) for c in (-1, 0, 1) for p in grid.get((kind, i + a, j + c), ())]
        if close and min(close)[0] <= reach[kind]:
            min(close)[2]["near"][order].append(tuple(b["place"]))
        elif order == 0 and kind in ("school", "nursing_home"):
            left += 1
    for p in places:
        first, second = p.pop("near")
        p["points"], p["from_building"] = first or second or [p["place"]], bool(first or second)
        if p["kind"] == "airport" and first:
            p["points"] = [p["place"], *first]
    return left
