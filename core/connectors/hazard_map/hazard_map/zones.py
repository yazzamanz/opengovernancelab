"""The hazard zones: NVE's for flood, landslides in steep terrain and quick clay, and Kartverket's for storm surge.

Two kinds of maps are kept apart all the way to the reader:

* **Mapped zones.** Somebody has calculated or surveyed the place. NVE also publishes which areas have been mapped, so "outside the zone"
  and "never mapped" are two answers and not one.
* **Coarse maps** (NVE's aktsomhetskart). Made by a computer for the whole country from the terrain. A place in one is to be looked into. They are too
  large to fetch, so each place is asked for by its own points.
"""

from __future__ import annotations

import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence
from urllib.parse import urlencode

from . import geo, gml, web

NVE = "https://kart.nve.no/enterprise/rest/services"
SURGE = "https://wfs.geonorge.no/skwms1/wfs.stormflo_havniva"
PAGE = 1000
ACCURACY = 1  # metres a zone's line may be moved by when NVE thins it for us; the zones themselves are less exact than this

# level -> (service, layer). A level is how rare the event is; "k" is the same flood with the climate NVE expects in 2100.
FLOOD = {"20": ("Flomsoner2", 14), "200": ("Flomsoner2", 17), "200k": ("Flomsoner2", 21), "1000": ("Flomsoner2", 19), "1000k": ("Flomsoner2", 22)}
SLIDE = {"100": ("Skredfaresoner3", 6), "1000": ("Skredfaresoner3", 7), "5000": ("Skredfaresoner3", 8)}
FLOOD_MAPPED, SLIDE_MAPPED, CLAY = ("Flomsoner2", 0), ("Skredfaresoner3", 0), ("SkredKvikkleire2", 0)
SURGE_LAYERS = {"200": "Stormflo200År_KlimaÅrNå", "200k": "Stormflo200År_KlimaÅr2100", "1000": "Stormflo1000År_KlimaÅrNå", "1000k": "Stormflo1000År_KlimaÅr2100"}
SURGE_NAMESPACE = "https://skjema.geonorge.no/SOSI/produktspesifikasjon/StormfloHavniva/20240220"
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


def read_surge(points: Sequence[geo.Point], fetch: Callable[..., bytes] = web.fetch, at_once: int = 2, sleep: Callable[[float], None] = time.sleep,
               minutes: float = 40, clock: Callable[[], float] = time.monotonic) -> dict[str, list[tuple[list[geo.Ring], dict[str, Any]]]]:
    """The storm surge areas that hold one of the points, for each level. The whole country is four gigabytes, so only these are asked for.

    The service stops answering a program that asks for much at once (seen twice on 26 December 2026, after some 1,400 questions). So it is asked by two at a
    time, and not for what is known: a place outside the 1000 year level is outside the 200 year level of the same climate too, and only the others are asked for that.
    When it has not answered everything in ``minutes``, the run stops: a file without some of the areas would call places clear that are not.
    """
    batch, until = 20, clock() + minutes * 60

    def requests(level: str, some: Sequence[geo.Point]) -> list[bytes]:
        """The answer. When there is none, the service is given time; and a question it runs out of time on is then asked in halves."""
        for pause in (60, 180, None):
            if clock() > until:
                raise web.SourceError(f"{SURGE} had not answered everything after {minutes:.0f} minutes")
            try:
                return [request(level, some)]
            except web.SourceError as error:
                if pause is not None:
                    sleep(pause)
                elif len(some) == 1 or "timed out" not in str(error):
                    raise
        half = len(some) // 2
        return [*requests(level, some[:half]), *requests(level, some[half:])]

    def request(level: str, some: Sequence[geo.Point]) -> bytes:
        holds = "".join(f'<fes:Intersects><fes:ValueReference>app:område</fes:ValueReference><gml:Point gml:id="p{i}" srsName="urn:ogc:def:crs:EPSG::25833"><gml:pos>{x:.1f} {y:.1f}</gml:pos></gml:Point></fes:Intersects>'
                        for i, (x, y) in enumerate(some))
        rule = f'<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0" xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:app="{SURGE_NAMESPACE}">{f"<fes:Or>{holds}</fes:Or>" if len(some) > 1 else holds}</fes:Filter>'
        answer = fetch(f"{SURGE}?{urlencode({'service': 'WFS', 'version': '2.0.0', 'request': 'GetFeature', 'typeNames': 'app:' + SURGE_LAYERS[level], 'srsName': 'urn:ogc:def:crs:EPSG::25833', 'FILTER': rule})}")
        if b"FeatureCollection" not in answer[:4000]:
            raise web.SourceError(f"{SURGE} did not answer with areas: {answer[:200]!r}")
        return answer
    found: dict[str, dict[str, Any]] = {level: {} for level in SURGE_LAYERS}
    asked = sorted(set(points))  # neighbours are asked for together
    with ThreadPoolExecutor(at_once) as pool:
        for rare, often in (("1000", "200"), ("1000k", "200k")):
            for level, ordered in ((rare, asked), (often, None)):
                if ordered is None:
                    held = geo.Index(found[rare].values())
                    ordered = [p for p in asked if held.holding(p)]
                for answers in pool.map(lambda some: requests(level, some), [ordered[i:i + batch] for i in range(0, len(ordered), batch)]):
                    for answer in answers:
                        for node in gml.features(io.BytesIO(answer), frozenset({SURGE_LAYERS[level]})):
                            found[level][gml.word(node, "lokalId")] = (gml.lines(node), {})
    return {level: [rows[name] for name in sorted(rows)] for level, rows in found.items()}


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
    not answer; ``clear`` mapped at the level asked for, and outside. With several buildings the first of these that fits one of them is said.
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
