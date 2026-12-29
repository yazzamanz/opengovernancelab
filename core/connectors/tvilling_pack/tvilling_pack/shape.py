"""Lines and areas as the page reads them: whole metres in EPSG:25833, the first point and then the step to each next one."""

from __future__ import annotations

import re
import struct
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from html import unescape

from hazard_map.geo import area_of, flat, simple_ring, simplify

Point = tuple[float, float]
Line = list[Point]


def lines_in(feature: str) -> list[Line]:
    """Every ``gml:posList`` of a feature."""
    out = []
    for text in re.findall(r"<gml:posList[^>]*>([^<]+)", feature):
        numbers = text.split()
        out.append([(round(float(x)), round(float(y))) for x, y in zip(numbers[::2], numbers[1::2])])
    return out


def word(feature: str, name: str) -> str | None:
    found = re.search(rf"<app:{name}>([^<]*)", feature)
    return unescape(found[1]).strip() or None if found else None


def ring(points: Sequence[Sequence[float]], tolerance: float, least: float = 0.0) -> list[int] | None:
    """A thinned ring that ends where it began, or None when it is smaller than ``least`` square metres. A narrow one that would be thinned away is thinned less."""
    whole = [(p[0], p[1]) for p in points]
    if len(whole) < 4 or area_of(whole) <= least:
        return None
    thin = simple_ring(whole, tolerance) or simple_ring(whole, tolerance / 5) or simple_ring(whole, 0)
    return flat([*thin, thin[0]], (0, 0)) if thin else None


def rings(many: Iterable[Sequence[Sequence[float]]], tolerance: float, least: float = 0.0) -> list[list[int]]:
    return [r for points in many if (r := ring(points, tolerance, least))]


def line(points: Sequence[Sequence[float]], tolerance: float) -> list[int]:
    return flat(simplify([(p[0], p[1]) for p in points], tolerance), (0, 0))


def _side(a: Point, b: Point) -> tuple[Point, Point]:
    return (a, b) if a < b else (b, a)


def outline(areas: Iterable[Line]) -> list[Line]:
    """The outer borders of areas that lie beside each other: a side two of them share is no border."""
    sides: Counter[tuple[Point, Point]] = Counter(_side(a, b) for points in areas for a, b in zip(points, points[1:]) if a != b)
    beside: dict[Point, list[Point]] = defaultdict(list)
    for (a, b), times in sides.items():
        if times % 2:
            beside[a].append(b)
            beside[b].append(a)
    used: set[tuple[Point, Point]] = set()
    out = []
    for start, neighbours in beside.items():
        for after in neighbours:
            if _side(start, after) in used:
                continue
            path, here, there = [start], start, after
            while True:
                used.add(_side(here, there))
                path.append(there)
                here = there
                free = [p for p in beside[here] if _side(here, p) not in used]
                if here == start or not free:
                    break
                there = free[0]
            if path[0] == path[-1] and len(path) > 3:
                out.append(path)
    return out


def joined(pieces: list[Line]) -> list[Line]:
    """Pieces of roads or borders put end to end where exactly two meet, so that thinning does not stop at every crossing."""
    ends: dict[Point, list[int]] = defaultdict(list)
    for i, piece in enumerate(pieces):
        ends[piece[0]].append(i)
        ends[piece[-1]].append(i)
    used: set[int] = set()
    out = []
    for i, piece in enumerate(pieces):
        if i in used:
            continue
        used.add(i)
        path = list(piece)
        for _ in range(2):  # from one end, and then from the other
            while len(ends[path[-1]]) == 2 and (free := [j for j in ends[path[-1]] if j not in used]):
                used.add(free[0])
                more = pieces[free[0]]
                path += more[1:] if more[0] == path[-1] else more[::-1][1:]
            path.reverse()
        out.append(path)
    return out


def thin_together(areas: list[list[Line]], tolerance: float) -> list[list[Line]]:
    """Areas that cover the land, thinned so that neighbours still meet: a stretch between two points where three areas meet is thinned once for both sides."""
    beside: dict[Point, set[Point]] = defaultdict(set)
    for one in areas:
        for points in one:
            for a, b in zip(points, points[1:]):
                beside[a].add(b)
                beside[b].add(a)
    kept: dict[tuple[Point, ...], Line] = {}

    def stretch(points: Line) -> Line:
        back = points[::-1]
        known = (points[0], points[1], points[-1])
        if known in kept:
            return kept[known]
        thin = simplify(points, tolerance) if points <= back else simplify(back, tolerance)[::-1]
        kept[known] = thin
        kept[back[0], back[1], back[-1]] = thin[::-1]
        return thin

    out = []
    for one in areas:
        thinned = []
        for points in one:
            points = points[:-1] if points[0] == points[-1] else points
            if len(points) < 4:
                continue
            corners = [i for i, p in enumerate(points) if len(beside[p]) > 2] or [points.index(min(points))]  # the same place whichever side it is seen from
            if len(corners) == 1:
                corners = sorted({corners[0], (corners[0] + len(points) // 2) % len(points)})
            path: Line = []
            for a, b in zip(corners, [*corners[1:], corners[0] + len(points)]):
                path += stretch([points[i % len(points)] for i in range(a, b + 1)])[:-1]
            if len(path) >= 3:
                thinned.append(path)
        out.append(thinned)
    return out


# --- a shapefile, read without a library for it

def table(dbf: bytes) -> list[dict[str, str]]:
    """The rows of a dBASE file as text. The files here say nothing of their letters, and are in Windows' (cp1252)."""
    count, start, width = struct.unpack("<IHH", dbf[4:12])
    fields, at = [], 32
    while dbf[at] != 0x0D:
        fields.append((dbf[at:at + 11].split(b"\0")[0].decode("ascii"), dbf[at + 16]))
        at += 32
    out = []
    for i in range(count):
        at = start + i * width + 1  # the first byte says whether the row is deleted
        row = {}
        for name, size in fields:
            row[name] = dbf[at:at + size].decode("cp1252", "replace").strip("\0 ")
            at += size
        if dbf[start + i * width:start + i * width + 1] != b"*":
            out.append(row)
    return out


def points(shp: bytes) -> list[tuple[float, float] | None]:
    """The points of a shapefile, one for each row. None for a row that has no place."""
    out: list[tuple[float, float] | None] = []
    at = 100
    while at < len(shp):
        size, kind = struct.unpack(">i", shp[at + 4:at + 8])[0] * 2, struct.unpack("<i", shp[at + 8:at + 12])[0]
        if kind not in (0, 1, 11, 21):
            raise ValueError(f"the shapefile holds shapes of kind {kind}, and not points")
        out.append(struct.unpack("<2d", shp[at + 12:at + 28]) if kind else None)
        at += 8 + size
    return out
