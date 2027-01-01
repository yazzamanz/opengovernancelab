#!/usr/bin/env python3
"""Before a new build replaces the one that is live: has it quietly lost something?

    python scripts/check_against_live.py DATABASE.sqlite LIVE_FOLDER [LIVE_ADDRESS] [--packs FOLDER]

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

When section ids are gone it also says which documents they belonged to (issue #1590): how many documents are gone and
how many are new, the new ones by kind, and up to twenty of those that are gone. A section id names its document but not
whether that is a law or a regulation, so the kind of a document that is gone is known only where the packs have it. With
``--packs FOLDER``, the folder with Lovdata's two packs the build was made from, each document that is gone is looked up
there: one the packs do not have either was taken away by the source, and one they still have was lost by our reader.
Without the folder that part says "not compared". None of this changes the limits or what stops a build.

Both switches are environment variables of the build, set where the build runs (on Netlify: by the owner, in the
site's settings), for one build, and taken away after.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
import tarfile
from pathlib import Path

WITHIN = 0.03
MOST_IDS_GONE = 0.02
MOST_NAMED = 20
PACKS = {"law": ("gjeldende-lover.tar.bz2", "nl"), "forskrift": ("gjeldende-sentrale-forskrifter.tar.bz2", "sf")}


def document_of(section_id: str) -> str:
    """The part of a section id that names its document: ``section:2005-06-17-64:paragraf-1`` gives ``2005-06-17-64``."""
    return section_id.split(":")[1] if section_id.count(":") >= 2 else ""


def in_packs(folder: Path) -> dict[str, str]:
    """Every document in Lovdata's two packs, by the name a section id gives it, with its kind."""
    found: dict[str, str] = {}
    for kind, (name, letters) in PACKS.items():
        file = re.compile(rf"(?:^|/){letters}-(\d{{4}})(\d{{2}})(\d{{2}})-(\d+)\.xml$")
        with tarfile.open(folder / name) as archive:
            for member in archive.getmembers():
                match = file.search(member.name)
                if member.isfile() and match:
                    year, month, day, number = match.groups()
                    found.setdefault(f"{year}-{month}-{day}-{int(number)}", kind)
    return found


def documents(db: sqlite3.Connection, live_ids: set[str], new_ids: set[str], packs: Path | None) -> dict:
    """Which documents the section ids that are gone and new belong to. It only tells; it stops nothing."""
    before, after = {document_of(i) for i in live_ids} - {""}, {document_of(i) for i in new_ids} - {""}
    gone, new = sorted(before - after), after - before
    kinds: dict[str, str] = {}
    for doc_id, kind in db.execute('SELECT id, kind FROM "document"'):
        kinds.setdefault(doc_id.split(":", 1)[-1], kind)
    new_by_kind: dict[str, int] = {}
    for key in new:
        new_by_kind[kinds.get(key, "not told")] = new_by_kind.get(kinds.get(key, "not told"), 0) + 1
    told = {"documents_gone": len(gone), "documents_new": len(new), "documents_new_by_kind": dict(sorted(new_by_kind.items())),
            "first_documents_gone": gone[:MOST_NAMED],
            # A document whose sections are all gone can still be a row in the new build: then the document is there and its text is not.
            "documents_gone_still_a_row_without_sections": sum(1 for key in gone if key in kinds)}
    if not gone:
        return told
    if packs is None:
        return {**told, "documents_gone_in_the_packs": "not compared: no folder with the packs was given (--packs)"}
    try:
        have = in_packs(packs)
    except (OSError, tarfile.TarError) as error:
        return {**told, "documents_gone_in_the_packs": f"not compared: the packs in {packs} could not be read ({type(error).__name__})"}
    lost = [key for key in gone if key in have]
    told["documents_gone_in_the_packs"] = {
        "not_in_the_packs_so_the_source_dropped_it": len(gone) - len(lost),
        "in_the_packs_so_our_reader_lost_it": len(lost),
        "lost_by_our_reader_by_kind": {kind: sum(1 for key in lost if have[key] == kind) for kind in PACKS if any(have[key] == kind for key in lost)},
        "first_lost_by_our_reader": lost[:MOST_NAMED],
        "kind_of_what_the_source_dropped": "not told: a section id does not say whether its document is a law or a regulation",
    }
    return told


def compare(database: Path, live: Path, packs: Path | None = None) -> tuple[list[str], dict]:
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
        seen.update(documents(db, live_ids, new_ids, packs))
        if share > MOST_IDS_GONE:
            failed.append(f"{len(gone)} of the live build's {len(live_ids)} section ids are gone ({share:.1%}); more than {MOST_IDS_GONE:.0%}")
    else:
        seen["section_ids"] = "the live build has no list of section ids to compare with"
    return failed, seen


def main(argv: list[str]) -> int:
    packs = None
    if "--packs" in argv:
        at = argv.index("--packs")
        packs, argv = (Path(argv[at + 1]) if at + 1 < len(argv) and argv[at + 1] else None), argv[:at] + argv[at + 2:]
    failed, seen = compare(Path(argv[0]), Path(argv[1]), packs)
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
