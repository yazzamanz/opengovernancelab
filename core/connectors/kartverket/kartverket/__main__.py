"""Command line entry.

    python -m kartverket boundaries --out data/derived/kartverket

Asks Kartverket's open interface for the list of kommuner and the area of each (358 requests, about a minute), and writes
``kommunegrenser.json`` and ``kommunegrenser.manifest.json``.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``);
2 a source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__, boundaries

AT_ONCE = 4
TRIES = 3
LICENCE = {
    "claimed": "CC-BY-4.0",
    "evidence": "Kartverket's own metadata for the dataset Administrative enheter kommuner in Geonorge says 'Åpne data' and "
                "'Creative Commons BY 4.0 (CC BY 4.0)' with a link to the licence (read on 2026-12-22).",
    "attribution": "© Kartverket, Administrative enheter kommuner",
    "verified": True,
}


class SourceError(RuntimeError):
    pass


def http_json(address: str, timeout: float = 60.0) -> Any:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-kartverket/{__version__}", "Accept": "application/json"})
    for left in reversed(range(TRIES)):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as error:
            if not left:
                raise SourceError(f"{address} could not be read: {type(error).__name__}: {error}") from error
            time.sleep(2)


def run(out: Path, get: Callable[[str], Any] = http_json, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    codes = sorted(k["kommunenummer"] for k in get(boundaries.API))
    with ThreadPoolExecutor(AT_ONCE) as pool:
        areas = list(pool.map(lambda code: get(f"{boundaries.API}/{code}/omrade?utkoordsys={boundaries.CRS}"), codes))
    try:
        found = {code: boundaries.outline(area) for code, area in zip(codes, areas)}
    except (KeyError, TypeError, IndexError, ValueError) as error:
        raise SourceError(f"an area could not be read: {type(error).__name__}: {error}") from error
    failures = []
    if not codes:
        failures.append("no_kommuner")
    if any(area.get("kommunenummer") != code for code, area in zip(codes, areas)):
        failures.append("an_area_answered_for_another_kommune")
    if without := sorted(code for code, rings in found.items() if not rings):
        failures.append("kommuner_without_an_area: " + ", ".join(without))
    # No time of fetching in the file: the same boundaries give the same file.
    body = json.dumps({"source": boundaries.DATASET, "read_from": boundaries.API, "licence": LICENCE["claimed"], "licence_verified": LICENCE["verified"],
                       "attribution": LICENCE["attribution"], "changed_by_this_project": f"simplified: a line can be off by {boundaries.TOLERANCE_METRES:.0f} metres",
                       "unit": "ten-thousandths of a degree, longitude then latitude (EPSG:4258)", "kommuner": found}, ensure_ascii=False, separators=(",", ":")).encode()
    manifest = {"connector": "kartverket", "connector_version": __version__, "retrieved_at": retrieved_at, "source": boundaries.API, "dataset": boundaries.DATASET,
                "kommuner": len(found), "rings": sum(map(len, found.values())), "points": sum(len(r) // 2 for rings in found.values() for r in rings),
                "tolerance_metres": boundaries.TOLERANCE_METRES, "licence": LICENCE,
                "outputs": {"kommunegrenser.json": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures}
    out.mkdir(parents=True, exist_ok=True)
    (out / "kommunegrenser.json").write_bytes(body)
    (out / "kommunegrenser.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kartverket", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("boundaries", help="the outline of every kommune, simplified")
    one.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = run(args.out)
    except (SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "licence"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
