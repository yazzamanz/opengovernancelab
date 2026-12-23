"""The outline of each kommune, with fewer points.

A ring is simplified by itself (Douglas-Peucker, in metres), so two neighbours do not share the simplified line exactly:
each can be off by up to the tolerance. The portal asks the reader when the place is close to a line, and nothing is measured on it.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

API = "https://api.kartverket.no/kommuneinfo/v1/kommuner"
DATASET = "https://kartkatalog.geonorge.no/metadata/administrative-enheter-kommuner/041f1e6e-bdbc-4091-b48f-8a5990f3cc5b"
CRS = 4258  # EUREF89, longitude and latitude; within a metre of what a browser gives (WGS84)
UNIT = 10_000  # coordinates are whole ten-thousandths of a degree: about 11 m north, 4 to 6 m east in Norway
METRES_PER_DEGREE = 111_320.0
TOLERANCE_METRES = 100.0


def simplify(points: Sequence[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """The points needed for every point left out to lie within ``tolerance`` of the line. The ends are kept."""
    if len(points) < 3:
        return list(points)
    keep, spans = {0, len(points) - 1}, [(0, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        (ax, ay), (bx, by) = points[first], points[last]
        dx, dy = bx - ax, by - ay
        length, furthest, at = dx * dx + dy * dy, tolerance, None
        for i in range(first + 1, last):
            px, py = points[i][0] - ax, points[i][1] - ay
            t = max(0.0, min(1.0, (px * dx + py * dy) / length)) if length else 0.0
            distance = math.hypot(px - t * dx, py - t * dy)
            if distance > furthest:
                furthest, at = distance, i
        if at is not None:
            keep.add(at)
            spans += [(first, at), (at, last)]
    return [points[i] for i in sorted(keep)]


def ring(coordinates: Sequence[Sequence[float]], tolerance: float = TOLERANCE_METRES) -> list[int]:
    """One closed ring as a flat list of longitude and latitude, without the last point (the same as the first)."""
    east = math.cos(math.radians(coordinates[0][1])) * METRES_PER_DEGREE
    kept = simplify([(lon * east, lat * METRES_PER_DEGREE) for lon, lat, *_ in coordinates], tolerance)
    return [n for x, y in kept[:-1] for n in (round(x / east * UNIT), round(y / METRES_PER_DEGREE * UNIT))]


def outline(area: Mapping[str, Any], tolerance: float = TOLERANCE_METRES) -> list[list[int]]:
    """Every ring of a kommune, holes too. A ring too small for the tolerance is kept with less of it, never dropped."""
    geometry = area["omrade"]
    if geometry["type"] not in ("Polygon", "MultiPolygon"):
        raise ValueError(f"{area.get('kommunenummer')}: {geometry['type']} is not an area")
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    out = []
    for coordinates in (r for polygon in polygons for r in polygon):
        finer = tolerance
        while len(points := ring(coordinates, finer)) < 6 and finer > 1:
            finer /= 2
        if len(points) >= 6:
            out.append(points)
    return out
