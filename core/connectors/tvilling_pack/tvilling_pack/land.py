"""Kartverket and Natural Earth: the background of the map (``base.json``) and the smallest areas SSB counts people in (``krets-COUNTY.json``)."""

from __future__ import annotations

import io
import json
import re
import tarfile
from collections import defaultdict
from typing import Any

from hazard_map.geo import Index, clip_ring
from ogl_publish.tvilling.maps import utm33

from .shape import line, lines_in, joined, outline, ring, rings, thin_together, word
from .web import SourceError, Web, blocks

GEONORGE = "https://nedlasting.geonorge.no/geonorge/Basisdata"
WORLD = "https://registry.npmjs.org/world-atlas/-/world-atlas-2.0.2.tgz"  # Natural Earth 1:10m, public domain
# ISO 3166 numbers of the countries that can be seen when the map is zoomed all the way out.
NEIGHBOURS = {"752", "246", "643", "208", "233", "276", "616", "428", "440", "112", "826", "528", "804", "372", "056", "203", "352", "234"}
WINDOW = (-14.0, 49.0, 74.0, 81.5)  # degrees
KINDS = {"by": 0, "tettsted": 1, "tettbebyggelse": 1, "bydel": 2, "bygdelagBygd": 2, "fjord": 3, "havområde": 3, "innsjø": 3, "fjellområde": 4, "vidde": 4, "dalføre": 4, "landskapsområde": 4,
         "øyISjø": 5, "øygruppeISjø": 5, "isbre": 5, "flyplass": 6}
SPARSE = 9000  # metres: the same name is written once within this
AGES = ("00-05", "06-15", "16-19", "20-24", "25-29", "30-49", "50-59", "60-66", "67-69", "70-79", "080+")


def _neighbours(web: Web) -> list[list[int]]:
    with tarfile.open(fileobj=io.BytesIO(web.bytes(WORLD)), mode="r:gz") as archive:
        world = json.load(archive.extractfile("package/countries-10m.json"))  # type: ignore[arg-type]
    (sx, sy), (tx, ty) = world["transform"]["scale"], world["transform"]["translate"]
    arcs = []
    for arc in world["arcs"]:
        x = y = 0
        points = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            points.append((x * sx + tx, y * sy + ty))
        arcs.append(points)
    out = []
    for country in world["objects"]["countries"]["geometries"]:
        if country.get("id") not in NEIGHBOURS:
            continue
        for polygon in [country["arcs"]] if country["type"] == "Polygon" else country["arcs"]:
            points = [p for n in polygon[0] for p in (arcs[n] if n >= 0 else arcs[~n][::-1])[1:]]
            points = clip_ring([(x + 360 if country["id"] == "643" and x < -20 else x, y) for x, y in points], WINDOW)
            curved = []  # a straight line in degrees is not straight on the map
            for a, b in zip(points, [*points[1:], *points[:1]]):
                pieces = max(1, int(abs(a[0] - b[0]) + abs(a[1] - b[1])))
                curved += [utm33(a[0] + (b[0] - a[0]) * i / pieces, a[1] + (b[1] - a[1]) * i / pieces) for i in range(pieces)]
            if r := ring(curved, 1500, 2e8):
                out.append(r)
    return out


def _names(places: bytes, borders: bytes, people: dict[str, int]) -> list[list[Any]]:
    """``[name, east, north, sort, weight, kommune]``, the largest first. The weight orders the names and is not shown: the residents of the kommune, or a part of them."""
    title = {word(k, "kommunenummer"): (word(k, "kommunenavn") or "").split(" - ")[0] for k in blocks(borders, "Kommune")}
    index = Index((lines_in(k), word(k, "kommunenummer")) for k in blocks(borders, "Kommune"))
    out, seen = [], set()
    for text in blocks(places, "StedsnavnTekst"):
        kind, name = word(text, "navneobjekttype"), word(text, "fulltekst") or word(text, "streng")
        if kind not in KINDS or not name or not (points := lines_in(text)):
            continue
        x, y = (round(sum(p[i] for p in points[0]) / len(points[0])) for i in (0, 1))
        square = (name, x // SPARSE, y // SPARSE)
        if square in seen or (kind == "by" and word(text, "språk") not in (None, "norsk") and name not in title.values()):
            continue
        seen.add(square)
        kommune = next(iter(index.holding((x, y))), None) if KINDS[kind] < 3 else None
        residents = people.get(kommune or "", 0)
        out.append([name, x, y, KINDS[kind], residents if name == title.get(kommune) else residents // (4 if kind == "by" else 14), kommune])
    return sorted(out, key=lambda n: (-n[4], n[3], n[0], n[1]))


def base(web: Web, people: dict[str, int]) -> dict[str, Any]:
    files = web.gml(f"{GEONORGE}/N1000Kartdata/GML/Basisdata_0000_Norge_25833_N1000Kartdata_GML.zip")
    part = lambda name: next(data for file, data in files.items() if name in file)  # noqa: E731
    cover, heights, traffic, borders = part("Arealdekke"), part("Hoyde"), part("Samferdsel"), part("AdministrativeOmrader")
    areas = lambda name: [points for feature in blocks(cover, name) for points in lines_in(feature)]  # noqa: E731
    at_least = [(int(float(word(h, "minhøyde") or 0)), lines_in(h)) for h in blocks(heights, "Høydelag")]
    roads = defaultdict(list)
    for road in blocks(traffic, "Veglenke"):
        roads[(word(road, "vegkategori") or " ")[0]] += lines_in(road)
    chains = lambda lines: [line(path, 130) for path in joined(lines)]  # noqa: E731
    border = lambda name: chains([points for feature in blocks(borders, name) for points in lines_in(feature)])  # noqa: E731
    lakes = [lines_in(feature) for name in ("Innsjø", "Elv") for feature in blocks(cover, name)]
    out = {
        "sea": rings(outline(areas("Havflate")), 110, 60_000),
        **{f"h{low}": rings(outline([points for height, lines in at_least if height >= low for points in lines]), 350, 1.2e6) for low in (600, 1200, 1800)},
        "coast": [line(path, 110) for path in joined(areas("Kystkontur"))],
        "lakes": [r for lake in lakes if ring(lake[0], 90, 8e5) for r in rings(lake, 90, 1e5)],
        "ice": rings(areas("SnøIsbre"), 200, 5e5), "built": rings(areas("Tettbebyggelse"), 120, 4e5),
        "E": chains(roads["E"]), "R": chains(roads["R"]), "rail": chains([points for feature in blocks(traffic, "Bane") for points in lines_in(feature)]),
        "fy": border("Fylkesgrense"), "kg": border("Kommunegrense"), "near": _neighbours(web), "names": _names(part("Stedsnavn"), borders, people),
    }
    if empty := [name for name, content in out.items() if not content]:
        raise SourceError(f"Kartverket's N1000 has nothing for {', '.join(empty)}")
    return out


def kretser(web: Web, year: int) -> list[dict[str, Any]]:
    """Every grunnkrets with its number, name, kommune and borders."""
    out = []
    for data in web.gml(f"{GEONORGE}/Grunnkretser{year}/GML/Basisdata_0000_Norge_25833_Grunnkretser{year}_GML.zip").values():
        for krets in blocks(data, "Grunnkrets"):
            out.append({"number": word(krets, "grunnkretsnummer"), "name": word(krets, "grunnkretsnavn"), "kommune": word(krets, "kommunenummer"), "rings": lines_in(krets)})
    if len(out) < 13_000:
        raise SourceError(f"Kartverket's file has {len(out)} grunnkretser, and there are some 14,000")
    return out


def krets_files(web: Web, areas: list[dict[str, Any]], year: int) -> dict[str, dict[str, list[Any]]]:
    """For each county and kommune: ``[name, number, [residents, 0–5, 6–15, 67 and older, 80 and older], borders]``. The residents are None where SSB has no such krets (04362)."""
    people: dict[str, dict[str, int]] = defaultdict(dict)
    for county in sorted({krets["kommune"][:2] for krets in areas}):  # every krets of the county, those that are no more too: the address is short
        for (number, age, *_), n in web.ssb("04362", Region=f"{county}??????", Alder=list(AGES), ContentsCode=["Personer"], Tid=[str(year)]).items():
            if n is not None:
                people[number][age] = n
    out: dict[str, dict[str, list[Any]]] = defaultdict(lambda: defaultdict(list))
    for krets, thin in zip(areas, thin_together([krets["rings"] for krets in areas], 22)):
        of = people.get(krets["number"])
        some = lambda *ages: sum(of.get(age, 0) for age in ages)  # noqa: E731,B023
        count = [some(*AGES), some("00-05"), some("06-15"), some("67-69", "70-79", "080+"), some("080+")] if of else None
        out[krets["kommune"][:2]][krets["kommune"]].append([krets["name"], krets["number"], count, [line(path, 0) for path in thin]])
    return out


def bydel_shapes(areas: list[dict[str, Any]], bydel_of: dict[str, str]) -> dict[str, list[list[int]]]:
    inside: dict[str, list[Any]] = defaultdict(list)
    for krets in areas:
        if krets["number"] in bydel_of:
            inside[bydel_of[krets["number"]]] += krets["rings"]
    return {code: rings(outline(pieces), 40, 25_000) for code, pieces in sorted(inside.items()) if re.fullmatch(r"\d{6}", code)}


