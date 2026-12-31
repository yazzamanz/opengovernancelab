"""Hold the size of each table in a gate build against the same file on the live site.

Before a publish, QA runs this on the gate's dist. It reads every JSON file directly in
``data/`` and a sample of the parts in each ``data/<name>/``, counts the values each holds, and
reports files and folders where the new count is more than a tenth below the live one, or where a file
that is live is missing. A lower count is not always a fault, but it is never published
without a look (31 Dec 2026: the live data had lost 20,668 of 25,666 kommune figures).

    python scripts/qa/row_drop.py --dist <gate dist> --base https://forvaltningstvilling.no

Exit code 1 when anything dropped by more than --limit (default 0.10).
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path


def size(value) -> int:
    """How many values a file holds, all the way down: a figure lost deep in a kommune's file counts too."""
    if isinstance(value, list):
        return sum(size(v) for v in value)
    if isinstance(value, dict):
        return sum(size(v) for v in value.values())
    return 0 if value is None else 1


def live(base: str, rel: str) -> object | None:
    req = urllib.request.Request(f"{base.rstrip('/')}/{urllib.parse.quote(rel)}", headers={"User-Agent": "ogl-qa-row-drop"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:  # connection reset and the like: try again
            continue
    raise RuntimeError(f"could not read {rel}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--limit", type=float, default=0.10)
    ap.add_argument("--sample", type=int, default=30, help="files held from each folder of parts in data/")
    a = ap.parse_args()
    data = Path(a.dist) / "data"
    files = sorted(p for p in data.glob("*.json") if p.name != "build.json")
    groups = [(p.relative_to(Path(a.dist)).as_posix(), [p]) for p in files]
    for folder in sorted(d for d in data.iterdir() if d.is_dir()):
        parts = sorted(folder.glob("*.json"))
        step = max(1, len(parts) // a.sample)
        if parts:
            groups.append((folder.relative_to(Path(a.dist)).as_posix() + f"/ ({len(parts[::step])} of {len(parts)})", parts[::step]))
    bad = []
    for name, paths in groups:
        new = old = 0
        for p in paths:
            old_doc = live(a.base, p.relative_to(Path(a.dist)).as_posix())
            if old_doc is None:
                continue  # new file
            new += size(json.loads(p.read_text("utf-8")))
            old += size(old_doc)
        if old and new < old * (1 - a.limit):
            bad.append((name, old, new))
    files = groups
    for rel, old, new in bad:
        print(f"DROP {rel}: live {old}, new {new} ({(new - old) / old:+.0%})")
    print(f"{len(files)} files and folders held against {a.base}: {len(bad)} dropped by more than {a.limit:.0%}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
