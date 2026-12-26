"""Critical infrastructure held against the zones: hospitals, fire stations, police stations, town halls and airports as places, the railway and the
main roads as lines, and the transformer stations as one number for the whole country.

What is critical is not decided here. The list is DSB's ("Samfunnets kritiske funksjoner", 2016), and what is taken from it is what its owner publishes
openly with a position. The electricity supply is kept back to a national count: energiloven § 9-3 asks everyone to keep information that lays bare
weak points in it from others, and a map of which stations stand in a flood zone would be that.
"""

from __future__ import annotations

import io
import math
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import urlencode

from . import geo, gml, registers, web

SERVICES = "https://wfs.geonorge.no/skwms1/wfs."
ROADS = "https://nvdbapiles.atlas.vegvesen.no/vegnett/api/v4/veglenkesekvenser/segmentert"
KOMMUNER = "https://data.brreg.no/enhetsregisteret/api/enheter"
HOSPITAL_CODE, POLICE_CODE = "86.101", "84.240"
# Both codes also hold offices, purchasing, training and people who work alone under their own name. So a unit is only taken when its name says
# what is asked for. That also keeps out everyone who is registered under their own name.
HOSPITAL = re.compile(r"somatikk|sykehus\b|sjukehus\b|hospital\b|\bSNR\b|hospitalet\b", re.IGNORECASE)
NOT_A_HOSPITAL = re.compile(r"\badm|støtte|stab\b|drift|innkjøp|partner|pasientreiser|hotell|\bikt\b|hemit|bygg|nødnett|\bamk\b|kontor|apotek|kjøkken|vaskeri|ambulanse|legevakt|\blab|habiliter|rehab|stråle|hjelpemid|senter|forskningsveien|stadion|sophies minde|brochs gate|noklus|privat|militær", re.IGNORECASE)
POLICE = re.compile(r"pol[it]+stasjon|politihus|lensmannskontor", re.IGNORECASE)
NOT_POLICE = re.compile(r"fellestjenester|it-enhet", re.IGNORECASE)
# Forskningsveien, Ullevål stadion and Sophies Minde are addresses of Oslo universitetssykehus, which stands at some forty and names Ullevål, Rikshospitalet, Aker and Radiumhospitalet; Professor Brochs gate is an address of St. Olavs hospital with "enheter" only.
ONE_HOSPITAL = 400.0  # metres: units of a hospital stand at several addresses round the same yard
ONE_STATION = 100.0  # metres: another police district can have a unit at the same station, with a name and an address of its own
STEP = 10.0  # metres of line that are held against the zones as one
# How rare an event a road or a railway is held against. The building rules do not cover them, so this is our own choice, and the page says so.
LINE_LEVELS = {"flood": ("20", "200", "200k"), "slide": ("100", "1000")}
LINES = ("rail", "road")

Get = Callable[..., Any]


def service(name: str, feature: str, fetch: Callable[..., bytes] = web.fetch, cache: Path | None = None) -> bytes:
    query = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": f"app:{feature}", "srsName": "urn:ogc:def:crs:EPSG::25833"}
    answer = web.kept(cache, f"wfs-{name}-{feature}.xml", lambda: fetch(f"{SERVICES}{name}?{urlencode(query)}", timeout=300))
    if b"FeatureCollection" not in answer[:4000]:
        raise web.SourceError(f"wfs.{name} did not answer with {feature}: {answer[:200]!r}")
    return answer


class Kommuner:
    """Which kommune a place is in, by Kartverket's own borders."""

    def __init__(self, whole: Mapping[str, Any]) -> None:
        self.areas = geo.Index([(entry["rings"], code) for code, entry in whole["kommuner"].items()], cell=10000.0)

    def at(self, place: geo.Point) -> str | None:
        return next(iter(self.areas.holding(place)), None)


def fire_stations(where: Kommuner, fetch: Callable[..., bytes] = web.fetch, cache: Path | None = None) -> list[dict[str, Any]]:
    out = []
    for node in gml.features(io.BytesIO(service("brannstasjoner", "Brannstasjon", fetch, cache)), frozenset({"Brannstasjon"})):
        place, name = gml.lines(node)[0][0], gml.word(node, "brannstasjon")
        if code := where.at(place):
            out.append({"id": f"brann-{node.get(gml.GML + 'id').split('.')[-1]}", "kind": "fire_station", "name": f"{name} brannstasjon", "kommune": code, "place": place, "others": 0, "pupils": None})
    return out


def airports(where: Kommuner, fetch: Callable[..., bytes] = web.fetch, cache: Path | None = None) -> list[dict[str, Any]]:
    """Avinor's airports. Those on Svalbard are left out with the rest of Svalbard."""
    out = []
    for node in gml.features(io.BytesIO(service("lufthavnpunkt_avinor", "Lufthavn", fetch, cache)), frozenset({"Lufthavn"})):
        place = gml.lines(node)[0][0]
        if code := where.at(place):
            out.append({"id": f"fly-{gml.word(node, 'ICAOKode')}", "kind": "airport", "name": gml.word(node, "lufthavnnavn"), "kommune": code, "place": place, "others": 0, "pupils": None})
    return out


def hospital_name(name: str) -> str:
    """"HELSE FØRDE HF FØRDE SENTRALSJUKEHUS" and "... - SOMATIKK": the word that only says which part of the health service it is, is left out."""
    return re.sub(r"\s*[-,]?\s*\bsomatikk\b\s*", " ", name, flags=re.IGNORECASE).strip(" ,-").replace("Hf,", "HF").replace(" Snr ", " sjukehuset i ").replace("Sykeshus", "sykehus").replace("Universitetssy", "universitetssy").replace("Universitetssj", "universitetssj")


def hospitals(get: Get = web.fetch_json) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    found, lost = registers.units_at("hospital", HOSPITAL_CODE, lambda name: bool(HOSPITAL.search(name)) and not NOT_A_HOSPITAL.search(name), get, ONE_HOSPITAL)
    for p in (*found, *lost):
        p["name"] = hospital_name(p["name"])
    return found, lost


def police_stations(get: Get = web.fetch_json) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    return registers.units_at("police", POLICE_CODE, lambda name: bool(POLICE.search(name)) and not NOT_POLICE.search(name), get, ONE_STATION)


def town_halls(get: Get = web.fetch_json) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The address each kommune is registered at. That is where it is led from; it can have offices elsewhere."""
    rows = [k for k in get(f"{KOMMUNER}?{urlencode({'organisasjonsform': 'KOMM', 'size': 500})}")["_embedded"]["enheter"] if not k.get("slettedato")]

    def locate(row: Mapping[str, Any]) -> geo.Point | None:
        address = row.get("forretningsadresse") or {}
        return registers.at_address(get, registers.street(address.get("adresse") or []), address.get("kommunenummer"))
    with ThreadPoolExecutor(registers.AT_ONCE) as pool:
        places = list(pool.map(locate, rows))
    found, lost = [], []
    for row, place in sorted(zip(rows, places), key=lambda p: p[0]["organisasjonsnummer"]):
        base = {"kind": "town_hall", "name": "Rådhuset (adressen til kommunen)", "kommune": (row.get("forretningsadresse") or {}).get("kommunenummer")}
        if place:
            found.append({**base, "id": row["organisasjonsnummer"], "place": place, "others": 0, "pupils": None})
        else:
            lost.append(base)
    return found, lost


# ---- the lines ---------------------------------------------------------------------------------------------------

def rail_name(name: str | None) -> str:
    """The line a piece belongs to: "Rørosbanen spor mot Solørbanen" is Rørosbanen. The two lines Østfoldbanen has are kept apart."""
    if not name or name.startswith("Norsk jernbanemuseum"):
        return "Andre spor"
    first = re.match(r"(Østfoldbanen (?:vestre|østre) linje|\S*ban(?:en|a)\b)", name)
    return first[1] if first else "Spor ved Oslo S og Alnabru" if name.startswith(("Oslo S", "Alnabru", "Godssporet Alnabru")) else "Andre spor"


def railway(where: Kommuner, fetch: Callable[..., bytes] = web.fetch, cache: Path | None = None) -> list[dict[str, Any]]:
    """The railway in use, one row for each piece. The service gives most pieces twice, once from each end, and one is kept."""
    out, seen = [], set()
    for node in gml.features(io.BytesIO(service("banenettverk", "Banelenke", fetch, cache)), frozenset({"Banelenke"})):
        if gml.word(node, "banestatus") != "I":
            continue
        for line in gml.lines(node):
            ends = tuple(sorted((tuple(round(v) for v in line[0]), tuple(round(v) for v in line[-1])))) + (round(_length(line)),)
            if len(line) > 1 and ends not in seen:
                seen.add(ends)
                name = rail_name(gml.word(node, "banenavn"))
                out.append({"kind": "rail", "name": name, "kommune": None, "medium": gml.word(node, "medium"), "line": line})
    return out


def main_roads(get: Get = web.fetch_json, cache: Path | None = None) -> list[dict[str, Any]]:
    """The E roads and riksveier in use, from Statens vegvesen: the road itself, without junctions, lay-bys, ferries and the second of two lanes that run apart."""
    import json

    def county(number: str) -> bytes:
        rows, start = [], None
        while True:
            fields = {"vegsystemreferanse": "EV,RV", "detaljniva": "VT,VTKB", "trafikantgruppe": "K", "arm": "false", "fylke": number, "antall": 1000, **({"start": start} if start else {})}
            answer = get(f"{ROADS}?{urlencode(fields)}", headers={"X-Client": "hazard-map"})
            for r in answer["objekter"]:
                about = r["vegsystemreferanse"]
                if r["type"] == "HOVED" and r["typeVeg"] != "Bilferje" and about["vegsystem"]["fase"] == "V" and "sideanlegg" not in about and "kryssystem" not in about:
                    rows.append([about["vegsystem"]["vegkategori"], about["vegsystem"]["nummer"], f"{r['kommune']:04d}", r["geometri"].get("medium"), r["geometri"]["wkt"]])
            following = (answer["metadata"].get("neste") or {}).get("start")
            if not answer["objekter"] or not following or following == start:
                return json.dumps(rows).encode()
            start = following
    counties = sorted({c for c in _counties(get)})
    with ThreadPoolExecutor(3) as pool:
        packed = list(pool.map(lambda c: web.kept(cache, f"nvdb-{c}.json", lambda: county(c)), counties))
    out = []
    for part in packed:
        for category, number, kommune, medium, wkt in json.loads(part):
            line = [(float(p.split()[0]), float(p.split()[1])) for p in wkt[wkt.index("(") + 1:wkt.rindex(")")].split(",")]
            if len(line) > 1:
                out.append({"kind": "road", "name": f"E{number}" if category == "E" else f"Rv. {number}", "kommune": kommune, "medium": medium, "line": line})
    return out


def _counties(get: Get) -> list[str]:
    from . import base
    return [str(int(code)) for code in base.counties(get)]


def _length(line: Sequence[geo.Point]) -> float:
    return sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def pieces(line: Sequence[geo.Point], step: float = STEP) -> list[tuple[geo.Point, geo.Point]]:
    """The line cut into pieces of at most ``step`` metres."""
    out = []
    for a, b in zip(line, line[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        at = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
        out += zip(at, at[1:])
    return out


def held(lines: Sequence[Mapping[str, Any]], nve: Mapping[str, Any], where: Kommuner) -> tuple[list[dict[str, Any]], list[tuple[str, str, str, list[geo.Point]]]]:
    """Metres of every road and railway line in each kommune: in all, in a tunnel, and outside the tunnels in each kind of zone, with the stretches
    that are in one (kommune, kind, hazard, line). ``mapped`` is how much of it stands where NVE has looked in full, so that no zone is not taken for no danger."""
    of = {"flood": geo.Index([r for level in LINE_LEVELS["flood"] for r in nve["flood"][level]]), "slide": geo.Index([r for level in LINE_LEVELS["slide"] for r in nve["slide"][level]]),
          "clay": geo.Index(nve["clay"]), "flood_mapped": geo.Index(nve["flood_mapped"]), "slide_mapped": geo.Index(nve["slide_mapped"])}
    sums: dict[tuple[str, str, str], dict[str, float]] = defaultdict(lambda: defaultdict(float))
    drawn = []
    for row in lines:
        line, kind = row["line"], row["kind"]
        code = row["kommune"] or where.at(line[len(line) // 2])
        if code is None:  # the middle can stand a little outside the borders as they are thinned here
            code = next((c for p in line if (c := where.at(p))), None)
        if code is None:
            continue
        sum_ = sums[code, kind, row["name"]]
        length = _length(line)
        sum_["metres"] += length
        if row["medium"] == "U":
            sum_["tunnel"] += length
            continue
        box = geo.box_of([line])
        near = {name: found for name, index in of.items() if (found := [sides for rings, _ in index.meeting(box) if (sides := geo.facing(rings, box))])}
        if not near:
            continue
        cut = pieces(line)
        middle = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in cut]
        inside: dict[str, list[bool]] = {name: [any(geo.crossed(m, sides) for sides in found) for m in middle] for name, found in near.items()}
        hazards = [h for h in ("flood", "slide", "clay") if h in inside]
        for n, (a, b) in enumerate(cut):
            long = math.dist(a, b)
            for name, hits in inside.items():
                if hits[n]:
                    sum_[name] += long
            if any(inside[h][n] for h in hazards):
                sum_["any"] += long
        for h in hazards:
            run: list[geo.Point] = []
            for (a, b), hit in zip([*cut, (cut[-1][1], cut[-1][1])], [*inside[h], False]):
                if hit:
                    run = [*(run or [a]), b]
                elif run:
                    drawn.append((code, kind, h, geo.simplify(run, 8.0)))
                    run = []
    names = ("metres", "tunnel", "flood", "slide", "clay", "any", "flood_mapped", "slide_mapped")
    return [{"kommune": code, "kind": kind, "name": name, **{k: round(s.get(k, 0)) for k in names}} for (code, kind, name), s in sorted(sums.items())], drawn


def power_stations(nve: Mapping[str, Any], fetch: Callable[..., bytes] = web.fetch, cache: Path | None = None) -> dict[str, int]:
    """How many of the transformer stations NVE publishes stand in a zone, for the whole country. Nothing about one station leaves this function."""
    flood = geo.Index([r for level in nve["flood"].values() for r in level])
    slide = geo.Index([r for level in nve["slide"].values() for r in level])
    clay = geo.Index(nve["clay"])
    out = {"all": 0, "flood": 0, "slide": 0, "clay": 0, "in_any": 0}
    for node in gml.features(io.BytesIO(service("nettanlegg", "EL_Transformatorstasjon", fetch, cache)), frozenset({"EL_Transformatorstasjon"})):
        place = gml.lines(node)[0][0]
        found = {"flood": bool(flood.holding(place)), "slide": bool(slide.holding(place)), "clay": bool(clay.holding(place))}
        out["all"] += 1
        out["in_any"] += any(found.values())
        for name, hit in found.items():
            out[name] += hit
    return out
