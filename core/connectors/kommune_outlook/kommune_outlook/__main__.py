"""Command line entry.

    python -m kommune_outlook all --out DIR            every source; one that cannot be read is named and left out
    python -m kommune_outlook dsb --out DIR            only the ones named

Writes ``outlook_{source}.json`` per source. A source that fails its checks, or cannot be read, leaves no file.

Exit codes: 0 every source asked for was written; 1 at least one was not (the others are written).
"""

from __future__ import annotations

import argparse
import importlib
import json
from datetime import datetime, timezone
from pathlib import Path

from . import common

# Each is a module here with read() -> common.Found.
SOURCES = ("dsb", "climate")


def run(source: str, out: Path, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path = out / f"outlook_{source}.json"
    path.unlink(missing_ok=True)  # an earlier run's answer is never taken for this one's
    found = common.document(importlib.import_module(f".{source}", __package__).read(), retrieved_at)
    if not found["ok"]:
        raise common.SourceError("the answer did not pass the checks: " + "; ".join(found["failures"][:5]))
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(found, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kommune_outlook", description=__doc__.split("\n\n")[0])
    parser.add_argument("source", nargs="+", choices=("all", *SOURCES))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    missed = 0
    for source in SOURCES if "all" in args.source else args.source:
        try:
            found = run(source, args.out)
            print(f"[outlook] {source}: {len(found['measures'])} measures, {len(found['rows'])} rows, {len({r['region_code'] for r in found['rows']})} kommuner")
        except (common.SourceError, OSError, KeyError, TypeError, ValueError, IndexError, AttributeError) as error:
            missed += 1
            print(f"[outlook] {source} could not be read: {type(error).__name__}: {error}")   # the build's log keeps the lines that start like this
    return 1 if missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
