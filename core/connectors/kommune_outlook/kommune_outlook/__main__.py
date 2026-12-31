"""Command line entry.

    python -m kommune_outlook all --out DIR            every source; one that cannot be read is named and left out
    python -m kommune_outlook dsb --out DIR            only the ones named

Writes ``outlook_{source}.json`` per source. A source that fails its checks, or cannot be read, leaves no file.

Exit codes: 0 every source asked for was written; 1 at least one was not (the others are written).
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import importlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import common

# Each is a module here with read() -> common.Found. One whose answer is of another shape has its own document() too.
SOURCES = ("dsb", "climate", "hazard", "damage", "supply", "folkehelse", "meetings", "grants", "ahead")
# An answer that breaks off half way is an HTTPException and not an OSError: left out here, one such answer ended the run and took every source after it along.
FAULTS = (common.SourceError, http.client.HTTPException, OSError, KeyError, TypeError, ValueError, IndexError, AttributeError)


def rules(source: str) -> str:
    """A checksum of the code that reads a source: an answer read by other code is not used again."""
    here = Path(__file__).resolve().parent
    return hashlib.sha256(b"\0".join((here / name).read_bytes() for name in ("common.py", f"{source}.py"))).hexdigest()


def kept(path: Path | None, source: str) -> dict | None:
    """What an earlier run read, or None when there is none, it is damaged, or other code read it."""
    try:
        held = json.loads(path.read_text("utf-8")) if path else {}
        found = held["found"] if held.get("rules") == rules(source) else {}
        return found if found.get("ok") is True and found["source"] == source and _at(found) else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _at(found: dict) -> datetime:
    return datetime.fromisoformat(found["retrieved_at"].replace("Z", "+00:00"))


def _write(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    half = path.with_name(path.name + f".{os.getpid()}")   # never half a file under the name itself
    half.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    half.replace(path)


def run(source: str, out: Path, retrieved_at: str | None = None) -> dict:
    """Read one source and write its file. What was read is kept in the folder OGL_KEPT_DIR, and used when the source cannot be read:
    ``retrieved_at`` is always the day the figures were fetched. A source with ``KEPT_DAYS`` is not asked again before what is held is older than that."""
    module, now = importlib.import_module(f".{source}", __package__), datetime.now(timezone.utc)
    path = out / f"outlook_{source}.json"
    path.unlink(missing_ok=True)  # an earlier run's answer is never taken for this one's
    days, folder = getattr(module, "KEPT_DAYS", 0), os.environ.get("OGL_KEPT_DIR")
    store = Path(folder) / "kommune_outlook" / path.name if folder else None
    held = kept(store, source)
    if held and timedelta(0) <= now - _at(held) < timedelta(days=days):
        print(f"[outlook] {source}: not asked, the figures fetched {held['retrieved_at'][:10]} are used")
        found = held
    else:
        try:
            found = getattr(module, "document", common.document)(module.read(), retrieved_at or now.strftime("%Y-%m-%dT%H:%M:%SZ"))
            if not found["ok"]:
                raise common.SourceError("the answer did not pass the checks: " + "; ".join(found["failures"][:5]))
        except FAULTS as error:
            if not held:
                raise
            print(f"[outlook] {source} could not be read, the figures fetched {held['retrieved_at'][:10]} are used: {type(error).__name__}: {error}")
            found = held
        else:
            if store:
                try:
                    _write(store, {"rules": rules(source), "found": found})
                except OSError as error:   # what was read is there; only the next build goes without
                    print(f"[outlook] {source} was read but not kept: {error}")
    _write(path, found)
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
            print(f"[outlook] {source}: {len(found['measures'])} measures, {len(found['rows'])} rows, {len({r['region_code'] for r in found['rows'] if 'region_code' in r})} kommuner")
        except FAULTS as error:
            missed += 1
            print(f"[outlook] {source} could not be read: {type(error).__name__}: {error}")   # the build's log keeps the lines that start like this
    return 1 if missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
