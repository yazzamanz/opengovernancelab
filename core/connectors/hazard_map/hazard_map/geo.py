"""The little geometry the map needs, in metres (EUREF89 UTM zone 33, EPSG:25833), with no library.

A ring is a list of (x, y) points and closes by itself. An area is a list of rings; a place is inside it when a line out of the place
crosses the rings an odd number of times, so a hole is a ring like the others.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Callable, Iterable, Sequence

Point = tuple[float, float]
Ring = Sequence[Point]
Box = tuple[float, float, float, float]


def box_of(rings: Iterable[Ring]) -> Box:
    xs, ys = zip(*(p for ring in rings for p in ring))
    return min(xs), min(ys), max(xs), max(ys)


def meet(a: Box, b: Box, margin: float = 0.0) -> bool:
    return a[0] <= b[2] + margin and b[0] <= a[2] + margin and a[1] <= b[3] + margin and b[1] <= a[3] + margin


def inside(place: Point, rings: Iterable[Ring]) -> bool:
    x, y = place
    within = False
    for ring in rings:
        ax, ay = ring[-1]
        for bx, by in ring:
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                within = not within
            ax, ay = bx, by
    return within


def facing(rings: Iterable[Ring], box: Box) -> list[tuple[Point, Point]]:
    """The sides of the rings that a line out of a place in the box, to the right, can cross. With these, many places in one box are asked for quickly."""
    out = []
    for ring in rings:
        a = ring[-1]
        for b in ring:
            if (a[1] >= box[1] or b[1] >= box[1]) and (a[1] <= box[3] or b[1] <= box[3]) and (a[0] >= box[0] or b[0] >= box[0]):
                out.append((a, b))
            a = b
    return out


def crossed(place: Point, sides: Iterable[tuple[Point, Point]]) -> bool:
    x, y = place
    within = False
    for (ax, ay), (bx, by) in sides:
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            within = not within
    return within


def distance(place: Point, rings: Iterable[Ring]) -> float:
    """Metres from the place to the nearest line of the rings, also when the place is inside."""
    x, y = place
    least = math.inf
    for ring in rings:
        ax, ay = ring[-1]
        for bx, by in ring:
            dx, dy = bx - ax, by - ay
            length = dx * dx + dy * dy
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length)) if length else 0.0
            least = min(least, (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2)
            ax, ay = bx, by
    return math.sqrt(least)


def simplify(points: Sequence[Point], tolerance: float) -> list[Point]:
    """Fewer points, each one left out within ``tolerance`` of the line (Douglas-Peucker). The ends are kept."""
    if len(points) < 3:
        return list(points)
    keep, spans, least = {0, len(points) - 1}, [(0, len(points) - 1)], tolerance * tolerance
    while spans:
        first, last = spans.pop()
        ax, ay = points[first]
        dx, dy = points[last][0] - ax, points[last][1] - ay
        length, furthest, at = dx * dx + dy * dy, least, None
        for i in range(first + 1, last):
            px, py = points[i][0] - ax, points[i][1] - ay
            t = max(0.0, min(1.0, (px * dx + py * dy) / length)) if length else 0.0
            off = (px - t * dx) ** 2 + (py - t * dy) ** 2
            if off > furthest:
                furthest, at = off, i
        if at is not None:
            keep.add(at)
            spans += [(first, at), (at, last)]
    return [points[i] for i in sorted(keep)]


def simple_ring(ring: Ring, tolerance: float) -> list[Point]:
    """A ring with fewer points, not closed by a last point; empty when nothing of it is left at this tolerance."""
    points = list(ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring)
    if len(points) < 3:
        return []
    far = max(range(len(points)), key=lambda i: (points[i][0] - points[0][0]) ** 2 + (points[i][1] - points[0][1]) ** 2)
    line = simplify(points[: far + 1], tolerance)[:-1] + simplify(points[far:] + points[:1], tolerance)[:-1]
    return line if len(line) >= 3 else []


def clip_ring(ring: Ring, box: Box) -> list[Point]:
    """The part of a ring inside a box (Sutherland-Hodgman). Parts that were apart may be joined along the box's edge."""
    out = list(ring)
    for axis, limit, sign in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        points, out = out, []
        if not points:
            return []
        a = points[-1]
        a_in = (a[axis] - limit) * sign >= 0
        for b in points:
            b_in = (b[axis] - limit) * sign >= 0
            if a_in != b_in:
                t = (limit - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            if b_in:
                out.append(b)
            a, a_in = b, b_in
    return out if len(out) >= 3 else []


def area_of(ring: Ring) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, [*ring[1:], ring[0]]))) / 2


class Index:
    """Areas found by the squares of a grid they touch, so that a place is held against few of them."""

    def __init__(self, items: Iterable[tuple[Sequence[Ring], Any]], cell: float = 2000.0) -> None:
        self.cell, self.items, self.cells = cell, [], defaultdict(list)
        for rings, about in items:
            if not rings:
                continue
            box = box_of(rings)
            self.items.append((box, rings, about))
            for i in range(int(box[0] // cell), int(box[2] // cell) + 1):
                for j in range(int(box[1] // cell), int(box[3] // cell) + 1):
                    self.cells[i, j].append(len(self.items) - 1)

    def near(self, place: Point, margin: float = 0.0) -> list[tuple[Sequence[Ring], Any]]:
        x, y = place
        found = {n for i in range(int((x - margin) // self.cell), int((x + margin) // self.cell) + 1)
                 for j in range(int((y - margin) // self.cell), int((y + margin) // self.cell) + 1) for n in self.cells.get((i, j), ())}
        return [self.items[n][1:] for n in sorted(found) if meet(self.items[n][0], (x, y, x, y), margin)]

    def meeting(self, box: Box) -> list[tuple[Sequence[Ring], Any]]:
        """The areas whose own box meets this one: all that can hold a point in it."""
        found = {n for i in range(int(box[0] // self.cell), int(box[2] // self.cell) + 1)
                 for j in range(int(box[1] // self.cell), int(box[3] // self.cell) + 1) for n in self.cells.get((i, j), ())}
        return [self.items[n][1:] for n in sorted(found) if meet(self.items[n][0], box)]

    def holding(self, place: Point, wanted: Callable[[Any], bool] = lambda _: True) -> list[Any]:
        return [about for rings, about in self.near(place) if wanted(about) and inside(place, rings)]


def flat(points: Iterable[Point], origin: Point) -> list[int]:
    """Whole metres from the origin for the first point, then each step from the one before: short numbers for the file."""
    out: list[int] = []
    x, y = 0, 0
    for px, py in points:
        nx, ny = round(px - origin[0]), round(py - origin[1])
        out += [nx - x, ny - y]
        x, y = nx, ny
    return out
