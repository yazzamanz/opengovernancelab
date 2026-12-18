"""Command line entry: ``python -m fdk_services --out data/derived/services``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .connector import ENDPOINT, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest the Digdir FDK public service catalog.")
    parser.add_argument("--out", type=Path, default=Path("data/derived/services"))
    parser.add_argument("--endpoint", default=ENDPOINT)
    parser.add_argument("--retrieved-at", default=None, help="Override the timestamp (UTC, ISO 8601).")
    args = parser.parse_args(argv)
    report = run(args.out, retrieved_at=args.retrieved_at, endpoint=args.endpoint)
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
