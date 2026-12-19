"""Command line entry.

    python -m dfo_statsregnskap appropriations --out data/derived/budget_state [--zip FILE]

Writes ``state_budget_lines.jsonl`` and ``state_budget.manifest.json``. Without
``--zip`` the file is downloaded from DFØ.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 the source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, appropriations

LINES_FILE = "state_budget_lines.jsonl"
MANIFEST_FILE = "state_budget.manifest.json"
STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
LICENCE = {
    "claimed": None,
    "evidence": "The files and https://statsregnskapet.dfo.no/last-ned were not checked for a licence statement. "
                "To be confirmed with DFØ.",
    "attribution": "Kilde: Direktoratet for forvaltning og økonomistyring (DFØ), statsregnskapet.no",
    "verified": False,
}


class SourceError(RuntimeError):
    pass


def download(url: str = appropriations.SOURCE_URL, attempts: int = 3, timeout: float = 120.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": f"opengovernancelab-dfo/{__version__}"})
    last = "no attempt made"
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            last = f"{type(error).__name__}: {error}"
            if attempt + 1 < attempts:
                time.sleep(2 * (attempt + 1))
    raise SourceError(f"gave up on {url} after {attempts} attempts; last problem: {last}")


def run(out: Path, zip_bytes: bytes, source: str, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    digest = hashlib.sha256(zip_bytes).hexdigest()
    provenance = {"source": "dfo", "source_url": appropriations.SOURCE_URL, "source_sha256": digest,
                  "licence": LICENCE["claimed"], "licence_verified": LICENCE["verified"],
                  "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
    try:
        records, facts = appropriations.build(appropriations.read_rows(zip_bytes), provenance)
    except (appropriations.FormatError, ValueError, KeyError) as error:
        raise SourceError(f"the appropriations file could not be read: {error}") from error
    failures = []
    if not records:
        failures.append("no_lines")
    if facts["type_mismatches"]:
        failures.append("post_type_disagrees_with_post_number")
    if facts["post_id_mismatches"]:
        failures.append("post_id_disagrees_with_kapittel")
    if len({r["id"] for r in records}) != len(records):
        failures.append("duplicate_ids")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "dfo_statsregnskap", "connector_version": __version__, "retrieved_at": retrieved_at,
        "source": source, "source_url": appropriations.SOURCE_URL, "source_sha256": digest,
        "unit": "NOK", **facts, "licence": LICENCE,
        "outputs": {LINES_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / LINES_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dfo_statsregnskap", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("appropriations", help="state budget appropriations per chapter and post")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--zip", type=Path, help="DFØ's zip file, already downloaded")
    one.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        zip_bytes = args.zip.read_bytes() if args.zip else download()
        manifest = run(args.out, zip_bytes, "file" if args.zip else "download", args.retrieved_at)
    except (SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    summary = {k: v for k, v in manifest.items() if k not in ("licence", "years")}
    summary["years"] = {y: manifest["years"][y] for y in sorted(manifest["years"])[-2:]}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
