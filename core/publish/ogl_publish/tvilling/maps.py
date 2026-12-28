"""``map.json``: the outline of every kommune and what the hazard map says of the whole country. The zones of one kommune the page reads from ``data/farekart/`` itself."""

from __future__ import annotations

import math
from typing import Any

from .common import Files, Source

KINDS = {"school": "Skole", "nursing_home": "Sykehjem", "hospital": "Sykehus", "fire_station": "Brannstasjon", "police": "Politistasjon", "town_hall": "Rådhus", "airport": "Flyplass"}


def utm33(lon: float, lat: float) -> tuple[int, int]:
    """Degrees (EPSG:4258) as whole metres in EUREF89 / UTM zone 33 (EPSG:25833), by Krüger's series. Off by less than a metre in all of Norway."""
    axis, flattening = 6378137.0, 1 / 298.257222101
    n = flattening / (2 - flattening)
    radius = axis / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    series = (n / 2 - 2 * n**2 / 3 + 5 * n**3 / 16, 13 * n**2 / 48 - 3 * n**3 / 5, 61 * n**3 / 240)
    e = 2 * math.sqrt(n) / (1 + n)
    p, away = math.radians(lat), math.radians(lon - 15)
    t = math.sinh(math.atanh(math.sin(p)) - e * math.atanh(e * math.sin(p)))
    north, east = math.atan2(t, math.cos(away)), math.atanh(math.sin(away) / math.sqrt(1 + t * t))
    x = east + sum(a * math.cos(2 * j * north) * math.sinh(2 * j * east) for j, a in enumerate(series, 1))
    y = north + sum(a * math.sin(2 * j * north) * math.cosh(2 * j * east) for j, a in enumerate(series, 1))
    return round(500000 + 0.9996 * radius * x), round(0.9996 * radius * y)


def steps(points: list[tuple[int, int]]) -> list[int]:
    """A line as the page reads it: the first point, and then how far it is to each next one."""
    out = [*points[0]]
    for a, b in zip(points, points[1:]):
        out += (b[0] - a[0], b[1] - a[1])
    return out


def write_map(files: Files, source: Source, bydeler: dict[str, Any]) -> bool:
    """False, and no file, when the export has no kommune borders: there is then nothing to draw a map from."""
    if not source.has("kommunegrenser.json"):
        return False
    kommuner = {code: [steps([utm33(ring[i] / 1e4, ring[i + 1] / 1e4) for i in range(0, len(ring), 2)]) for ring in rings] for code, rings in source.read("kommunegrenser.json")["kommuner"].items()}
    hazards = source.read("farekart.json") if source.has("farekart.json") else None
    files.write("map.json", {
        "k": kommuner, "b": bydeler,
        "land": hazards["outline"] if hazards else [ring for rings in kommuner.values() for ring in rings],
        "in": [[*place[:2], KINDS.get(place[2], place[2]), *place[3:]] for place in hazards["in_zone"]] if hazards else [],
        "lines": hazards["exposed"] if hazards else [], "read": hazards["read_on"] if hazards else None, "files": [k["code"] for k in hazards["kommuner"]] if hazards else []})
    return True
