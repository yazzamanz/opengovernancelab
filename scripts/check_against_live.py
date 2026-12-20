#!/usr/bin/env python3
"""Before a new build replaces the one that is live: has it quietly lost something?

    python scripts/check_against_live.py DATABASE.sqlite LIVE_FOLDER [LIVE_ADDRESS]

``LIVE_FOLDER`` holds what the build script fetched from the site that is live now: ``build.json`` and, when the
live build has one, ``section_ids.txt``. The new build is compared with it:

- the number of documents and of sections is within 3 per cent of the live build's, up or down;
- no more than 2 per cent of the live build's section ids are gone.

A night's packs change a little; a parser that starts dropping things changes a lot. Exits 1 when a bound is
passed, and the site keeps the build that is live. A real large change (a big reform taking effect) is let
through by setting ``OGL_ACCEPT_LARGE_CHANGE=1`` for that one build; the comparison is still printed.

With no live address (a build on a desk) and nothing to compare with, it says so and exits 0. With a live address
given, a build that could not be compared is stopped: the live site's files were not fetched, or what came was not
a build. Otherwise the strongest check would be skipped with only a log line to say so. The first build to a new
site has nothing to compare with; ``OGL_FIRST_BUILD=1`` lets that one through.

Both switches are environment variables of the build, set where the build runs (on Netlify: by the owner, in the
site's settings), for one build, and taken away after.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

WITHIN = 0.03
MOST_IDS_GONE = 0.02


def compare(database: Path, live: Path) -> tuple[list[str], dict]:
    build_file, ids_file = live / "build.json", live / "section_ids.txt"
    if not build_file.is_file():
        return [], {"compared": False, "why": "no live build was fetched"}
    try:
        before = {t["table"]: t["rows"] for t in json.loads(build_file.read_text("utf-8"))["tables"]}
    except (ValueError, KeyError, TypeError):
        return [], {"compared": False, "why": "what was fetched as the live build is not a build.json"}
    db = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    now = {name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in ("document", "section")}
    failed: list[str] = []
    seen: dict = {"compared": True, "live": {k: before.get(k) for k in now}, "new": now}
    for name, count in now.items():
        was = before.get(name)
        if not was:
            continue
        change = (count - was) / was
        seen[f"{name}_change"] = round(change, 4)
        if abs(change) > WITHIN:
            failed.append(f"{name}: {was} in the live build and {count} in the new one, a change of {change:+.1%}; more than {WITHIN:.0%}")
    if ids_file.is_file():
        live_ids = {line for line in ids_file.read_text("utf-8").split("\n") if line}
        new_ids = {row[0] for row in db.execute('SELECT id FROM "section"')}
        gone = sorted(live_ids - new_ids)
        share = len(gone) / len(live_ids) if live_ids else 0.0
        seen.update(live_section_ids=len(live_ids), section_ids_gone=len(gone), share_gone=round(share, 4), first_gone=gone[:5],
                    section_ids_new=len(new_ids - live_ids))
        if share > MOST_IDS_GONE:
            failed.append(f"{len(gone)} of the live build's {len(live_ids)} section ids are gone ({share:.1%}); more than {MOST_IDS_GONE:.0%}")
    else:
        seen["section_ids"] = "the live build has no list of section ids to compare with"
    return failed, seen


def main(argv: list[str]) -> int:
    failed, seen = compare(Path(argv[0]), Path(argv[1]))
    accepted = bool(failed) and os.environ.get("OGL_ACCEPT_LARGE_CHANGE") == "1"
    address = argv[2].strip() if len(argv) > 2 else ""
    first = os.environ.get("OGL_FIRST_BUILD") == "1"
    not_compared: list[str] = []
    if address and not seen["compared"] and not first:
        not_compared.append(f"the build could not be compared with the one that is live at {address}: {seen['why']}. "
                            "Nothing is published unchecked; set OGL_FIRST_BUILD=1 only for the first build to a new site")
    print(json.dumps({"seen": seen, "failed": failed + not_compared, "accepted_by_OGL_ACCEPT_LARGE_CHANGE": accepted,
                      "let_through_by_OGL_FIRST_BUILD": bool(address) and not seen["compared"] and first}, ensure_ascii=False, indent=2))
    return 1 if (failed and not accepted) or not_compared else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
