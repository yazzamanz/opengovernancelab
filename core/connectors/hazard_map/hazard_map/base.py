"""The base map, from Kartverket's N250: the kommune's own border, sea, lakes, built-up areas, the larger roads and the names of places.

It is only there so that a reader finds the way. It is thinned to ``TOLERANCE`` metres and no building is held against it.
"""

from __future__ import annotations

import io
import json
import math
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Callable, Mapping

from . import geo, gml, web

ORDER = "https://nedlasting.geonorge.no/api/codelists/area/442cae64-b447-478d-b384-545bc1d9ab48"
FILE = "https://nedlasting.geonorge.no/geonorge/Basisdata/N250Kartdata/GML/{name}"
DATASET = "442cae64-b447-478d-b384-545bc1d9ab48"
TOLERANCE = 25.0
SMALLEST_LAKE = 60_000.0  # square metres
SMALLEST_BUILT = 40_000.0
NAMES = {"by": 1, "tettsted": 1, "tettbebyggelse": 2, "bydel": 2, "bygdelagBygd": 3, "grend": 3}
WATER = {"Havflate": "sea", "Innsjø": "lakes", "InnsjøRegulert": "lakes", "Elv": "lakes", "Tettbebyggelse": "built", "BymessigBebyggelse": "built"}


def county_names(get: Callable[[str], Any] = web.fetch_json) -> dict[str, str]:
    """The Norwegian name of each county: Geonorge has "Nordland – Nordlánnda" and the like."""
    return {a["code"]: a["name"].split(" – ")[0] for a in sorted(get(ORDER), key=lambda a: a["code"]) if a["type"] == "fylke"}


def counties(get: Callable[[str], Any] = web.fetch_json) -> list[str]:
    return list(county_names(get))


def file_name(dataset: str, code: str, fetch: Callable[..., bytes] = web.fetch) -> str:
    """What Geonorge calls the file with this dataset for one county."""
    order = {"orderLines": [{"metadataUuid": dataset, "areas": [{"code": code, "type": "fylke"}], "formats": [{"name": "GML"}], "projections": [{"code": "25833"}]}]}
    return json.loads(fetch("https://nedlasting.geonorge.no/api/order", json.dumps(order).encode(), {"Content-Type": "application/json"}))["files"][0]["name"]


def fetch_county(code: str, cache: Path | None) -> bytes:
    def get() -> bytes:
        return web.fetch(FILE.format(name=file_name(DATASET, code)), timeout=300)
    return web.kept(cache, f"n250-{code}.zip", get)


def read_county(packed: bytes) -> dict[str, Any]:
    out: dict[str, Any] = {"kommuner": {}, "sea": [], "lakes": [], "built": [], "roads": [], "names": []}
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        def features(part: str, names: frozenset[str]) -> Any:
            for name in archive.namelist():
                if part in name and name.endswith(".gml"):
                    with archive.open(name) as stream:
                        yield from gml.features(stream, names)
        for node in features("AdministrativeOmrader", frozenset({"Kommune"})):
            entry = out["kommuner"].setdefault(gml.word(node, "kommunenummer"), {"name": gml.word(node, "navn") or gml.word(node, "kommunenavn"), "rings": []})
            entry["rings"] += [r for ring in gml.lines(node) if (r := geo.simple_ring(ring, TOLERANCE))]
        for node in features("Arealdekke", frozenset(WATER)):
            kind = WATER[gml.local(node)]
            rings = [ring for ring in gml.lines(node) if len(ring) > 3]
            if not rings or (kind != "sea" and geo.area_of(rings[0]) < (SMALLEST_LAKE if kind == "lakes" else SMALLEST_BUILT)):
                continue
            thin = [r for ring in rings if (r := geo.simple_ring(ring, TOLERANCE)) and geo.area_of(r) > TOLERANCE * TOLERANCE * 4]
            if thin:
                out[kind].append((geo.box_of(thin), thin))
        for node in features("Samferdsel", frozenset({"Veglenke"})):
            kind = gml.word(node, "vegkategori")
            if kind in ("E", "R", "F") and gml.word(node, "typeVeg") == "enkelBilveg" or kind in ("E", "R", "F") and "Bilveg" in (gml.word(node, "typeVeg") or ""):
                for line in gml.lines(node):
                    if len(line) > 1:
                        out["roads"].append((geo.box_of([line]), "F" if kind == "F" else "E", geo.simplify(line, TOLERANCE)))
        seen = set()
        for node in features("Stedsnavn", frozenset({"StedsnavnTekst"})):
            kind, text = gml.word(node, "navneobjekttype"), gml.word(node, "fulltekst")
            number = gml.word(node, "stedsnummer")
            if kind in NAMES and text and number not in seen and (places := gml.lines(node)):
                seen.add(number)
                out["names"].append((*places[0][0], NAMES[kind], text))
    return out


def joined(roads: list[tuple[Any, str, list[geo.Point]]]) -> list[tuple[Any, str, list[geo.Point]]]:
    """Roads that go on from end to end, as one line: fewer numbers in the file."""
    ends: dict[tuple[str, int, int], list[int]] = {}
    for n, (_, kind, line) in enumerate(roads):
        for p in (line[0], line[-1]):
            ends.setdefault((kind, round(p[0]), round(p[1])), []).append(n)
    used, out = set(), []
    for n, (_, kind, line) in enumerate(roads):
        if n in used:
            continue
        used.add(n)
        line = list(line)
        for _ in range(2):  # on from the last point, then turned round and on from the first
            while True:
                here = ends[kind, round(line[-1][0]), round(line[-1][1])]
                following = [m for m in here if m not in used]
                if len(here) != 2 or not following:
                    break
                used.add(following[0])
                new = roads[following[0]][2]
                line += new[1:] if math.dist(new[0], line[-1]) < math.dist(new[-1], line[-1]) else new[-2::-1]
            line.reverse()
        thin = geo.simplify(line, TOLERANCE)
        out.append((geo.box_of([thin]), kind, thin))
    return out


def _county(job: tuple[str, Path | None]) -> dict[str, Any]:
    return read_county(fetch_county(*job))


def read(cache: Path | None = None, codes: list[str] | None = None) -> dict[str, Any]:
    whole: dict[str, Any] = {"kommuner": {}, "sea": [], "lakes": [], "built": [], "roads": [], "names": []}
    with ProcessPoolExecutor(2) as pool:
        for part in pool.map(_county, [(code, cache) for code in codes or counties()]):
            whole["kommuner"].update(part["kommuner"])
            for key in ("sea", "lakes", "built", "roads", "names"):
                whole[key] += part[key]
    whole["roads"] = joined(whole["roads"])
    return whole


def of_kommune(whole: Mapping[str, Any], box: geo.Box) -> dict[str, Any]:
    """What lies in the box, in whole metres from its lower left corner."""
    origin = (box[0], box[1])

    def areas(rows: list[Any]) -> list[list[list[int]]]:
        out = []
        for at, rings in rows:
            if geo.meet(at, box):
                cut = rings if at[0] >= box[0] and at[1] >= box[1] and at[2] <= box[2] and at[3] <= box[3] else [r for ring in rings if (r := geo.clip_ring(ring, box))]
                if cut:
                    out.append([geo.flat(r, origin) for r in cut])
        return out
    return {**{key: areas(whole[key]) for key in ("sea", "lakes", "built")},
            "roads": {k: [geo.flat(line, origin) for at, kind, line in whole["roads"] if kind == k and geo.meet(at, box)] for k in ("E", "F")},
            "names": [[round(x - box[0]), round(y - box[1]), size, text] for x, y, size, text in whole["names"] if box[0] <= x <= box[2] and box[1] <= y <= box[3]]}
