"""The hazard zones: NVE's for flood, landslides in steep terrain and quick clay, and Kartverket's for storm surge.

Two kinds of maps are kept apart all the way to the reader:

* **Mapped zones.** Somebody has calculated or surveyed the place. NVE also publishes which areas have been mapped, so "outside the zone"
  and "never mapped" are two answers and not one.
* **Coarse maps** (NVE's aktsomhetskart). Made by a computer for the whole country from the terrain. A place in one is to be looked into. They are too
  large to fetch, so each place is asked for by its own points.
"""

from __future__ import annotations

import json
import math
import re
import tempfile
import time
import zipfile
from bisect import bisect_left, bisect_right
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from typing import IO, Any, Callable, Iterable, Mapping, Sequence
from urllib.parse import urlencode

from . import base, geo, web

NVE = "https://kart.nve.no/enterprise/rest/services"
SURGE = "fbb95c67-623f-430a-9fa5-9cfcea8366b3"  # Kartverket's dataset "Stormflo og havnivå" at Geonorge
SURGE_FILE = "https://nedlasting.geonorge.no/geonorge/Samfunnssikkerhet/StormfloHavniva/GML/{name}"
PAGE = 1000
ACCURACY = 1  # metres a zone's line may be moved by when NVE thins it for us; the zones themselves are less exact than this

# level -> (service, layer). A level is how rare the event is; "k" is the same flood with the climate NVE expects in 2100.
FLOOD = {"20": ("Flomsoner2", 14), "200": ("Flomsoner2", 17), "200k": ("Flomsoner2", 21), "1000": ("Flomsoner2", 19), "1000k": ("Flomsoner2", 22)}
SLIDE = {"100": ("Skredfaresoner3", 6), "1000": ("Skredfaresoner3", 7), "5000": ("Skredfaresoner3", 8)}
FLOOD_MAPPED, SLIDE_MAPPED, CLAY = ("Flomsoner2", 0), ("Skredfaresoner3", 0), ("SkredKvikkleire2", 0)
SURGE_LAYERS = {"200": "Stormflo200År_KlimaÅrNå", "200k": "Stormflo200År_KlimaÅr2100", "1000": "Stormflo1000År_KlimaÅrNå", "1000k": "Stormflo1000År_KlimaÅr2100"}
# The coarse maps, by the hazard each bears on. For avalanches it is the layer NVE made for safety class S3, the class of schools and nursing homes.
COARSE = {"flood": {"flom": ("Flomaktsomhet", 1)}, "clay": {"kvikkleire": ("KvikkleireskredAktsomhet", 0)},
          "slide": {"snoskred": ("SnoskredAktsomhet", 1), "steinsprang": ("SkredSteinAktR", 2), "jordskred": ("JordFlomskredAktsomhet", 1)}}

# How rare an event the building rules ask a NEW building of this kind to stand (TEK17 §§ 7-2 and 7-3, with DiBK's guidance: a school is in flood class F2
# and a nursing home in F3; both are in landslide class S3). The rules do not apply to a building that already stands; they are used as the yardstick.
# The same guidance puts hospitals, fire stations, police stations and other infrastructure of great importance to society in F3, and an office building,
# which a town hall is, in F2. A building that decides preparedness for a region or the country is not to stand in a flood zone at all.
F2 = {"flood": ("20", "200", "200k"), "surge": ("200", "200k"), "slide": ("100", "1000", "5000")}
F3 = {"flood": (*F2["flood"], "1000", "1000k"), "surge": (*F2["surge"], "1000", "1000k"), "slide": F2["slide"]}
ASKED = {"school": F2, "nursing_home": F3, "hospital": F3, "fire_station": F3, "police": F3, "town_hall": F2, "airport": F3}
NEAR = 50.0  # metres: a building is one point here, so its walls can stand in a zone that the point is beside

Query = Callable[[str, Mapping[str, Any]], Any]


def ask(address: str, fields: Mapping[str, Any]) -> Any:
    answer = web.fetch_json(address, fields)
    if "error" in answer:  # the service says 200 also when it could not answer
        raise web.SourceError(f"{address}: {json.dumps(answer['error'], ensure_ascii=False)[:200]}")
    return answer


def layer(service: str, number: int, fields: str, query: Query = ask, cache: Path | None = None) -> list[tuple[list[geo.Ring], dict[str, Any]]]:
    """Every area of one of NVE's layers. The count is asked for first, and a layer that comes back with fewer is an error."""
    def whole() -> bytes:
        address = f"{NVE}/{service}/MapServer/{number}/query"
        count = query(address, {"where": "1=1", "returnCountOnly": "true", "f": "json"})["count"]

        def page(start: int) -> list[Any]:
            return query(address, {"where": "1=1", "outFields": fields, "outSR": 25833, "returnGeometry": "true", "maxAllowableOffset": ACCURACY, "geometryPrecision": 1,
                                   "orderByFields": "objectid", "resultOffset": start, "resultRecordCount": PAGE, "f": "json"})["features"]
        with ThreadPoolExecutor(3) as pool:
            rows = [row for rows in pool.map(page, range(0, count, PAGE)) for row in rows]
        if len(rows) != count:
            raise web.SourceError(f"{service}/{number} has {count} areas and {len(rows)} came")
        return json.dumps(rows).encode()
    rows = json.loads(web.kept(cache, f"nve-{service}-{number}.json", whole))
    return [([[(x, y) for x, y, *_ in ring] for ring in (row.get("geometry") or {}).get("rings", []) if len(ring) > 3], row["attributes"]) for row in rows]


def read_nve(query: Query = ask, cache: Path | None = None) -> dict[str, Any]:
    flood = {level: layer(*at, "objectid,flomsoneid,lavpunkt", query, cache) for level, at in FLOOD.items()}
    levels: dict[str, set[str]] = {}
    for level, rows in flood.items():
        for _, about in rows:
            levels.setdefault(about["flomsoneid"], set()).add(level)
    clay = layer(*CLAY, "objectid,skredomrnavn,faregrad,kvikkleirestabilitetvurdering,objekttype,rapporturl", query, cache)
    return {"flood": flood, "flood_mapped": [(rings, {"levels": levels.get(a["flomsoneid"], set()), "url": link(a["rapporturl"]), "name": a["flomsonenavn"]})
                                             for rings, a in layer(*FLOOD_MAPPED, "objectid,flomsoneid,flomsonenavn,rapporturl", query, cache)],
            "slide": {level: layer(*at, "objectid", query, cache) for level, at in SLIDE.items()},
            "slide_mapped": [(rings, {"levels": set(re.findall(r"1/(\d+)", a["vurdertskredsannsynlighet"] or "")), "url": link(a["rapporturl"])})
                             for rings, a in layer(*SLIDE_MAPPED, "objectid,vurdertskredsannsynlighet,rapporturl", query, cache)],
            # NVE keeps an area it has looked into and found safe in the same layer, with the degree "Ingen": that is an answer, not a zone.
            "clay": [(rings, {"level": a["faregrad"], "url": link(a["rapporturl"])}) for rings, a in clay if a["faregrad"] != "Ingen" and a["kvikkleirestabilitetvurdering"] != 5],
            "clay_safe": [(rings, {"url": link(a["rapporturl"])}) for rings, a in clay if a["faregrad"] == "Ingen" or a["kvikkleirestabilitetvurdering"] == 5]}


def link(address: str | None) -> str | None:
    address = (address or "").strip()
    if address.startswith("www."):
        address = "https://" + address
    return address if re.fullmatch(r"https?://[^\s<>\"]+", address) else None


def surge_in(stream: IO[bytes], points: Sequence[geo.Point]) -> dict[str, dict[str, list[geo.Ring]]]:
    """The storm surge areas in one of Kartverket's files that hold one of the points, by level and by Kartverket's id.

    A county is up to eight gigabytes unpacked, and most of it is levels we do not use. So the features are told apart by their name before anything
    is read out of them. Whatever is not as expected is an error: an area that is passed over would call a school clear that is not.
    """
    named = {f"<app:{layer} ".encode(): level for level, layer in SURGE_LAYERS.items()}
    ordered, found, seen = sorted(set(points)), {level: {} for level in SURGE_LAYERS}, 0
    rest, end = b"", b"</gml:featureMember>"
    while block := stream.read(1 << 22):
        *features, rest = (rest + block).split(end) if end in rest[-len(end):] + block else (rest + block,)
        for feature in features:
            seen += 1
            level = next((level for name, level in named.items() if name in feature[:400]), None)
            if level is None:
                continue
            rings = [[(float(x), float(y)) for x, y in zip(numbers[::2], numbers[1::2])] for text in re.findall(rb"<gml:posList[^>]*>([^<]*)<", feature) if (numbers := text.split())]
            name = re.search(rb"<app:lokalId>([^<]+)<", feature)
            if not rings or not name:
                raise web.SourceError("a storm surge area without an id or a border")
            x0, y0, x1, y1 = geo.box_of(rings)
            if any(y0 <= y <= y1 and geo.inside((x, y), rings) for x, y in ordered[bisect_left(ordered, (x0, -math.inf)):bisect_right(ordered, (x1, math.inf))]):
                found[level][name[1].decode()] = rings
    if not seen or b"</gml:FeatureCollection>" not in rest:
        raise web.SourceError("a storm surge file that is not whole, or is made in another way than before")
    return found


def _surge_county(job: tuple[str, Sequence[geo.Point], float]) -> dict[str, dict[str, list[geo.Ring]]]:
    code, points, until = job
    with tempfile.TemporaryDirectory() as folder:
        packed = Path(folder) / "county.zip"
        web.save(SURGE_FILE.format(name=base.file_name(SURGE, code)), packed, until=until)
        with zipfile.ZipFile(packed) as archive:
            files = [name for name in archive.namelist() if name.endswith(".gml")]
            if len(files) != 1:
                raise web.SourceError(f"{len(files)} files with storm surge, not one")
            with archive.open(files[0]) as stream:
                return surge_in(stream, points)


def read_surge(points: Sequence[geo.Point], counties: Mapping[str, str], today: str, read: Callable[[tuple[str, Sequence[geo.Point], float]], Any] = _surge_county, pool: Any = ProcessPoolExecutor,
               sleep: Callable[[float], None] = time.sleep, minutes: float = 40) -> tuple[dict[str, list[tuple[list[geo.Ring], dict[str, Any]]]], list[dict[str, str]]]:
    """The storm surge areas that hold one of the points, for each level, and the counties that could not be read, with the reason and the day (issue #850).

    Kartverket has one file for each county, four gigabytes in all. They are read as they come and not kept. Each stands alone: one that fails is
    tried once more when the others are done, and is then said to be missing. The map service can be asked for one place at a time, but it stopped
    answering the weekly job three times on 26 December 2026.
    """
    until, parts, why = time.time() + minutes * 60, {}, dict.fromkeys(counties, "")
    for pause in (0, 60):
        if not why:
            break
        sleep(pause)
        with pool(3) as workers:
            asked = {code: workers.submit(read, (code, points, until)) for code in why}
            for code, answer in asked.items():
                try:
                    parts[code] = answer.result()
                    del why[code]
                except Exception as error:  # whatever is wrong with one county, the others are kept, and this one is told of
                    why[code] = f"{type(error).__name__}: {error}"[:300]
    found = {level: [(rings, {}) for code in sorted(parts) for _, rings in sorted(parts[code][level].items())] for level in SURGE_LAYERS}  # an area can lie in two counties, with a part in each file
    if not why and (empty := [level for level, rows in found.items() if not rows]):  # every file was read, and not one place in the country is in this level: the layer has another name now
        found, why = {level: [] for level in SURGE_LAYERS}, dict.fromkeys(counties, f"no place in any area for {', '.join(empty)}: the files are made in another way than before")
    return found, [{"county": code, "name": counties[code], "reason": reason, "on": today} for code, reason in sorted(why.items())]


def in_coarse(at: tuple[str, int], points: Sequence[geo.Point], query: Query = ask) -> bool | None:
    """Is one of the points in this coarse map? None when NVE did not answer. The points must be close together: over the whole
    country the service answers "none" to a question with many points, also when there are some (seen 26 December 2026)."""
    shape = {"points": [[round(x, 1), round(y, 1)] for x, y in points], "spatialReference": {"wkid": 25833}}
    try:
        return query(f"{NVE}/{at[0]}/MapServer/{at[1]}/query", {"geometry": json.dumps(shape), "geometryType": "esriGeometryMultipoint", "inSR": 25833, "spatialRel": "esriSpatialRelIntersects",
                                                              "returnCountOnly": "true", "f": "json"})["count"] > 0
    except (web.SourceError, KeyError):
        return None


class Judge:
    """What the maps say of one school or nursing home, one hazard at a time.

    ``state``: ``in`` a zone of the kind its yardstick asks about; ``beyond`` only in the zone of a rarer event; ``near`` a zone (within ``NEAR`` metres);
    ``coarse`` not mapped in full, and in a coarse map; ``open`` not mapped in full, and not in a coarse map; ``unknown`` the coarse map did
    not answer, or the storm surge file for the county could not be read; ``clear`` mapped at the level asked for, and outside. With several buildings the first of these that fits one of them is said.
    """

    def __init__(self, nve: Mapping[str, Any], surge: Mapping[str, Any]) -> None:
        self.zones = {"flood": {level: geo.Index(rows) for level, rows in nve["flood"].items()}, "slide": {level: geo.Index(rows) for level, rows in nve["slide"].items()},
                      "surge": {level: geo.Index(rows) for level, rows in surge.items()}}
        self.clay, self.clay_safe = geo.Index(nve["clay"]), geo.Index(nve["clay_safe"])
        self.mapped = {"flood": geo.Index(nve["flood_mapped"]), "slide": geo.Index(nve["slide_mapped"])}

    def zoned(self, hazard: str, kind: str, points: Sequence[geo.Point]) -> tuple[dict[str, Any], list[geo.Point]]:
        """What the mapped zones say, and the points they do not settle."""
        if hazard == "clay":
            return self._clay(points)
        asked, levels = ASKED[kind][hazard], list(self.zones[hazard])
        rank = {level: i for i, level in enumerate(levels)}
        first: list[str | None] = [min((level for level in levels if self.zones[hazard][level].holding(p)), key=rank.get, default=None) for p in points]
        hit = [level for level in first if level in asked]
        url = next((a["url"] for p in points for a in (self.mapped[hazard].holding(p) if hazard in self.mapped else []) if a["url"]), None)
        out: dict[str, Any] = {"url": url} if url else {}
        if hit:
            return {"state": "in", "level": min(hit, key=rank.get), "points": len(hit), **out}, []
        if any(first):
            return {"state": "beyond", "level": min(filter(None, first), key=rank.get), "points": sum(1 for f in first if f), **out}, []
        if hazard == "surge":  # calculated for the whole coast, and what is fetched is only the areas that hold a point, so "near" cannot be said
            return {"state": "clear"}, []
        close = [(d, level) for level in asked for p in points for rings, _ in self.zones[hazard][level].near(p, NEAR) if (d := geo.distance(p, rings)) <= NEAR]
        if close:
            return {"state": "near", "level": min(close)[1], "metres": round(min(close)[0]), **out}, []
        # Mapped in full: somebody looked at events as rare as the yardstick asks about, here.
        rarest = {"5000"} if hazard == "slide" else {"1000", "1000k"} if ASKED[kind] is F3 else {"200", "200k", "1000", "1000k"}
        open_ = [p for p in points if not any(a["levels"] & rarest for a in self.mapped[hazard].holding(p))]
        partly = any(self.mapped[hazard].holding(p) for p in open_)
        return {"state": "clear" if not open_ else "open", **({"partly": True} if partly else {}), **out}, open_

    def _clay(self, points: Sequence[geo.Point]) -> tuple[dict[str, Any], list[geo.Point]]:
        rank = {"Høy": 0, "Middels": 1, "Lav": 2}
        hits = [a for p in points if (a := min(self.clay.holding(p), key=lambda a: rank.get(a["level"], 3), default=None))]
        if hits:
            worst = min(hits, key=lambda a: rank.get(a["level"], 3))
            return {"state": "in", "level": worst["level"], "points": len(hits), **({"url": worst["url"]} if worst["url"] else {})}, []
        close = [(d, a["level"]) for p in points for rings, a in self.clay.near(p, NEAR) if (d := geo.distance(p, rings)) <= NEAR]
        if close:
            return {"state": "near", "level": min(close)[1], "metres": round(min(close)[0])}, []
        # NVE says there can be quick clay outside the zones, also where it has looked. Only an area it has found safe is settled.
        open_ = [p for p in points if not self.clay_safe.holding(p)]
        return {"state": "open" if open_ else "clear"}, open_


def with_coarse(found: dict[str, Any], answers: Mapping[str, bool | None]) -> dict[str, Any]:
    """The answer for a place the zones did not settle, when the coarse maps have been asked."""
    said = sorted(name for name, yes in answers.items() if yes)
    if said:
        return {**found, "state": "coarse", "maps": said}
    return {**found, "state": "unknown"} if any(yes is None for yes in answers.values()) else found


def display(groups: Mapping[str, Iterable[tuple[Sequence[geo.Ring], Any]]], tolerance: float) -> dict[str, list[tuple[geo.Box, list[list[geo.Point]]]]]:
    """The zones as they are drawn: fewer points, and what is too small to see at this tolerance left out. Never used to decide where a building is."""
    out: dict[str, list[tuple[geo.Box, list[list[geo.Point]]]]] = {}
    for name, rows in groups.items():
        kept = out.setdefault(name, [])
        for rings, _ in rows:
            thin = [r for ring in rings if len(r := geo.simple_ring(ring, tolerance)) and geo.area_of(r) >= 4 * tolerance * tolerance]
            if thin:
                kept.append((geo.box_of(thin), thin))
    return out
