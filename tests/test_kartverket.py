"""The kommune boundaries: simplified within the tolerance, every kommune there, and nothing written when the source fails."""

from __future__ import annotations

import json
import math
import os
import subprocess
from pathlib import Path

import pytest

from kartverket import boundaries
from kartverket.__main__ import SourceError, run


def area(code: str, *polygons: list) -> dict:
    return {"kommunenummer": code, "omrade": {"type": "MultiPolygon", "coordinates": list(polygons)}}


def square(lon: float, lat: float, side: float) -> list:
    return [[lon, lat], [lon + side, lat], [lon + side, lat + side], [lon, lat + side], [lon, lat]]


def source(areas: dict):
    def get(address: str):
        if address == boundaries.API:
            return [{"kommunenummer": code} for code in areas]
        return areas[address.removeprefix(boundaries.API + "/").split("/")[0]]
    return get


def test_a_simplified_line_is_never_further_off_than_the_tolerance():
    wave = [(x * 10.0, 80 * math.sin(x / 7) + 400 * math.sin(x / 90)) for x in range(1000)]
    kept = boundaries.simplify(wave, 100)
    assert len(kept) < 100 and kept[0] == wave[0] and kept[-1] == wave[-1] and set(kept) <= set(wave)

    def off(p):
        found = []
        for (ax, ay), (bx, by) in zip(kept, kept[1:]):
            t = max(0, min(1, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
            found.append(math.hypot(p[0] - ax - t * (bx - ax), p[1] - ay - t * (by - ay)))
        return min(found)
    assert max(map(off, wave)) <= 100 + 1e-6


def test_every_kommune_is_there_with_its_holes_and_small_islands(tmp_path: Path):
    hole, island = square(10.4, 60.4, 0.1), square(12, 60, 0.001)   # the island is about 55 by 110 metres
    manifest = run(tmp_path, source({"0002": area("0002", [square(10, 60, 1), hole], [island]), "0001": area("0001", [hole])}), "2026-12-22T00:00:00Z")
    found = json.loads((tmp_path / "kommunegrenser.json").read_text("utf-8"))
    assert manifest["ok"] and list(found["kommuner"]) == ["0001", "0002"] and [len(r) for r in found["kommuner"]["0002"]] == [8, 8, 8]
    assert found["kommuner"]["0001"] == [[104000, 604000, 105000, 604000, 105000, 605000, 104000, 605000]]
    assert found["licence"] == "CC-BY-4.0" and "Kartverket" in found["attribution"] and "2026-12-22" not in json.dumps(found)


def test_a_wrong_or_empty_answer_is_a_failure_and_a_source_that_fails_writes_nothing(tmp_path: Path):
    wrong = run(tmp_path / "a", source({"0001": area("0009", [square(10, 60, 1)]), "0002": area("0002")}))
    assert not wrong["ok"] and wrong["failures"] == ["an_area_answered_for_another_kommune", "kommuner_without_an_area: 0002"]
    with pytest.raises(SourceError):
        run(tmp_path / "b", source({"0001": {"kommunenummer": "0001", "omrade": {"type": "Point", "coordinates": [10, 60]}}}))
    assert not (tmp_path / "b").exists()


def test_a_night_without_the_kommune_boundaries_still_publishes(tmp_path):
    """Kartverket's boundaries are a map beside the build (issue #160): with them the export gets the file, and without them it goes on."""
    script = (Path(__file__).parents[1] / "scripts" / "netlify_build.sh").read_text("utf-8")
    part = script[script.index('step "kommune boundaries'):script.index('step "plain files"')]
    run = 'set -euo pipefail\nstep() { :; }\n' + part + 'echo "ARGS" ${borders[@]+"${borders[@]}"}\n'
    env = {"PATH": os.environ["PATH"], "WORK": str(tmp_path), "PYTHON": "false"}
    without = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert without.returncode == 0 and without.stdout.splitlines()[-1] == "ARGS" and "could not be read" in without.stderr
    (tmp_path / "kartverket" / "kommunegrenser.json").write_text("{}", "utf-8")
    given = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert given.returncode == 0 and given.stdout.splitlines()[-1] == f"ARGS --kommune-borders {tmp_path}/kartverket/kommunegrenser.json"
