"""Command line entry.

    python -m reference_series read --out DIR

Writes ``reference_series.jsonl``: one line of type ``reference_source`` for each source, read or not and then why, and one of type ``reference_series`` for each series.
``reference_series.manifest.json`` beside it has the checksum. SSB's series are not here: ``python -m ssb_pxweb state-services`` reads them, so that SSB is asked by one job.

Exit codes: 0 at least one source was read; 1 none was, and no file is written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from public_services.http import SourceError

from . import __version__, norskpetroleum, nve, statnett
from .common import Found, Site, failures, record

FILE, MANIFEST = "reference_series.jsonl", "reference_series.manifest.json"
SOURCES: dict[str, Callable[[Any], Found]] = {"norskpetroleum": norskpetroleum.read, "nve": nve.read, "statnett": statnett.read}
FAULTS = (SourceError, KeyError, TypeError, ValueError, IndexError, AttributeError)   # another shape than the one it had is a source that could not be read


def run(out: Path, retrieved_at: str | None = None, sources: Mapping[str, Callable[[Any], Found]] = SOURCES, site: Callable[[], Any] = Site) -> dict[str, Any]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    records, missed = [], {}
    for name, read in sources.items():
        try:
            found = read(site())
            if wrong := failures(found):
                raise SourceError("; ".join(wrong[:5]))
        except FAULTS as error:
            missed[name] = f"{type(error).__name__}: {error}"
            records.append({"type": "reference_source", "source": name, "read": False, "why": missed[name]})
            print(f"[reference] {name} could not be read: {missed[name]}")   # the build's log keeps the lines that start like this
            continue
        records.append({"type": "reference_source", "source": name, "read": True, "read_on": retrieved_at[:10], "read_from": list(found.read_from), "attribution": found.attribution,
                        "licence": {"claimed": found.licence, "verified": found.licence_verified, "evidence": found.licence_evidence}})
        records += [record(s, name, retrieved_at[:10]) for s in found.series]
        print(f"[reference] {name}: {len(found.series)} series, {sum(len(s.values) for s in found.series)} figures")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode("utf-8")
    manifest = {"connector": "reference_series", "connector_version": __version__, "retrieved_at": retrieved_at, "records": len(records), "missed": missed, "ok": not missed,
                "outputs": {FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}}
    out.mkdir(parents=True, exist_ok=True)
    (out / FILE).unlink(missing_ok=True)   # an earlier run's answer is never taken for this one's
    if len(missed) < len(sources):
        (out / FILE).write_bytes(body)
        (out / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reference_series", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("command", choices=("read",))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    return 1 if len(run(args.out)["missed"]) == len(SOURCES) else 0


if __name__ == "__main__":
    raise SystemExit(main())
