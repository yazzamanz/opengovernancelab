"""Do the exact addresses at SSB give the figures we show? (issue #582)

    python scripts/exact_figures.py FOLDER_OR_ADDRESS [--sample 24] [--seed 1]

Reads the AI texts of an exported folder (``dist``) or of the site at an address, takes a sample of the parts under ``exact``,
asks SSB for each as CSV and adds up the rows. The sum must be our figure. It asks at most one address every two seconds,
since SSB takes 30 a minute. Exit 1 when one differs, 2 when nothing could be compared. Never run by the build or the page.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
import time
import urllib.request
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

SHEETS = "data/decision_sheets.json"
COUNTRY = "data/country.json"
PAUSE = 2.1


def fetch(address: str) -> bytes:
    with urllib.request.urlopen(address, timeout=30) as answer:  # noqa: S310 (https only, see below)
        return answer.read()


def parts_in(value: Any) -> Iterator[Mapping[str, Any]]:
    """Every part under ``exact``, wherever it stands in an answer."""
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from (inner or []) if key == "exact" else parts_in(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from parts_in(inner)


def total(answer: bytes) -> float | None:
    """The rows of SSB's CSV added up; None when a row has no figure, so that a gap is never taken for a nought."""
    rows = list(csv.reader(io.StringIO(answer.decode("latin-1"))))[1:]
    try:
        return round(sum(float(row[-1]) for row in rows), 6) if rows else None
    except ValueError:
        return None


def differs(part: Mapping[str, Any], ask: Callable[[str], bytes]) -> str | None:
    """What is wrong with a part, or None when SSB gives our figure."""
    if not part["url"].startswith("https://data.ssb.no/"):
        return "the address is not SSB's"
    found = total(ask(part["url"].replace("outputFormat=html&outputFormatParams=IncludeTitle", "outputFormat=csv")))
    if part["value"] is None:   # told in words: the address must give figures, and there is none of ours to hold against them
        return None if found is not None else "SSB gives no figure there"
    return None if found is not None and abs(found - part["value"]) < 1e-6 else f"SSB gives {found}, we show {part['value']}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("where")
    parser.add_argument("--sample", type=int, default=24)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args(argv)
    folder = None if args.where.startswith("https://") else Path(args.where)
    parts: dict[str, Mapping[str, Any]] = {}

    def read(name: str) -> Any:
        return json.loads((folder / name).read_bytes() if folder else fetch(args.where.rstrip("/") + "/" + name))

    sheets = read(SHEETS)
    codes = sorted({s["region_code"] for s in sheets["sheets"] if s.get("region_code")})   # the kommuner with a sheet have a brief too
    country = [] if folder and not (folder / COUNTRY).exists() else [read(COUNTRY)]
    for answer in (sheets, *country, *(read(f"data/kommune/{code}.json") for code in codes)):
        parts |= {p["url"]: p for p in parts_in(answer)}
    chosen = random.Random(args.seed).sample(sorted(parts), min(args.sample, len(parts)))
    wrong = []
    for n, address in enumerate(chosen):
        if n:
            time.sleep(PAUSE)
        if why := differs(parts[address], fetch):
            wrong.append(f"{parts[address]['label']}: {why}\n  {address}")
    print(f"{len(parts)} exact addresses, {len(chosen)} asked, {len(wrong)} differ")
    print("\n".join(wrong))
    return 1 if wrong else 0 if chosen else 2


if __name__ == "__main__":
    sys.exit(main())
