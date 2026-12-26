"""Fit the shape of cod and herring in SIM Norge's model to the official stock and landings.

The five numbers are the heaviest a fish gets (kg), how fast it grows, the age at which half spawn, the age at which half are caught, and the
pressure before the first year. The first two are only settled together: a heavier fish that grows slower weighs about the same at the ages that
count, so neither is a finding about cod or herring. Everything else comes from the file: the stock's own years, its natural death and its first
age. The search is a plain random climb with a fixed seed, so it gives the same answer every time:

    PYTHONPATH=core/publish python scripts/fit_fish.py            # prints the numbers for all years, and for the years to 2008
    PYTHONPATH=core/publish python scripts/fit_fish.py --write    # and puts them in core/publish/sources/simulator_figures.json

Fitted to 2008 only, the model is then held against 2009 and later, which it has not seen: that is `error` in simulator.json.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import Any

from ogl_publish.simulator import fish_run

FILE = Path(__file__).resolve().parents[1] / "core/publish/sources/simulator_figures.json"
FROM = {"cod": (13.5, .14, 7.2, 5, .6), "her": (.4, .3, 4, 4.5, .2)}    # where the search starts
TRIES, NARROWER_EVERY = 20000, 2500


def miss(stock: dict[str, Any], fitted: list[float], last: int) -> float:
    """How far the model is from the official stock and landings, from the third year to `last`: the mean squares of the two, as shares, added."""
    if min(fitted) <= 0 or fitted[1] > .6:
        return 9
    first, years = stock["years"][0][0], {row[0]: row for row in stock["years"]}
    spawners, landed, _ = fish_run(stock, fitted)
    off = lambda got, column: [math.log(got[y] / years[y][column]) ** 2 for y in got if first + 2 <= y <= last and years[y][column]]  # noqa: E731
    return sum(sum(o) / len(o) for o in (off(spawners, 1), off(landed, 2)))


def fit(stock: dict[str, Any], start: tuple[float, ...], last: int) -> list[float]:
    draw, best, step = random.Random(1), list(start), .25
    least = miss(stock, best, last)
    for i in range(TRIES):
        tried = [x * math.exp(draw.gauss(0, step)) if draw.random() < .5 else x for x in best]
        if (got := miss(stock, tried, last)) < least:
            best, least = tried, got
        if i % NARROWER_EVERY == NARROWER_EVERY - 1:
            step *= .6
    return [float(f"{x:.6g}") for x in best]


def main() -> None:
    text = FILE.read_text("utf-8")
    held = json.loads(text)
    for stock_id, stock in held["fish"].items():
        for name, last in (("fitted_to_2008", 2008), ("fitted", stock["years"][-1][0])):
            start = FROM[stock_id] if name == "fitted_to_2008" else tuple(stock["fitted_to_2008"])
            found = fit(stock, start, last)
            print(stock_id, name, found, "miss", round(miss(stock, found, last), 5), "in the file", round(miss(stock, stock[name], last), 5))
            text = text.replace(f'"{name}": {json.dumps(stock[name])}', f'"{name}": {json.dumps(found)}')    # the file is laid out by hand, so only the numbers change
            stock[name] = found
    if "--write" in sys.argv:
        FILE.write_text(text, "utf-8")


if __name__ == "__main__":
    main()
