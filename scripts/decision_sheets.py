#!/usr/bin/env python3
"""Which decision sheets fall out because a section they cite reads otherwise, and what to write in them (issue #520).

    python scripts/decision_sheets.py list DATABASE.sqlite [--drafts FILE] [--before OLDER.sqlite]
    python scripts/decision_sheets.py check DATABASE.sqlite LIVE_FOLDER [--stop]

Each sheet holds one checksum of the text of every section it cites (``sections_sha256``). When a word of one of them changes, in
the law or because this project reads the pack better, the build leaves the whole sheet out.

**list** is for whoever renews them. It looks each sheet of the file of drafts up in the law of a build and prints, for each one
that no longer fits: the checksum it has, the one it would have now, and the sections to read again. With ``--before``, a build
from before the change, it names the sections whose text differs. It writes to no file: a new checksum says that the sheet was
read again beside the sections as they now stand, and only the one who has done that can say so. Exits 1 when a sheet is affected.

**check** is for the build script. ``LIVE_FOLDER`` holds ``decision_sheets.json`` from the site that is live. It warns about every
sheet the new build leaves out, and with ``--stop`` it exits 1 when one that is live now is lost because of a section it cites.
It does the same for the AI summary of the whole country: ``build.json`` of the live site says whether it is shown there and on which
figures. The summary rests on this project's own counts, so a pull request that adds to what is counted can take it off the page. With
``--stop`` that exits 1 and names the counts; when only SSB's figures changed it warns, since no pull request did that.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from ogl_publish import countrybrief
from ogl_publish.decisionsheet import KIND, cited_sections, form_faults, sections_fingerprint
from ogl_publish.modeltext import Sources
from ogl_publish.store import manifest_of

DRAFTS = Path(__file__).resolve().parents[1] / "core" / "publish" / "drafts" / "model_drafts.jsonl"
# Reasons that come from the figures or the service areas. Every other reason comes from the law a sheet cites.
NOT_THE_LAW = frozenset({"figures_changed", "figure_not_in_build", "figure_without_a_year_or_a_source", "table_not_in_build", "not_the_key_of_the_table", "service_area_not_in_build"})

OWN_COUNTS = frozenset({"rules", "services"})   # figures of the country's summary that this project counts or ties itself (ogl_publish.countrybrief)


def opened(database: Path) -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def law_of(database: Path) -> Sources:
    db = opened(database)
    return Sources.of([dict(r) for r in db.execute('SELECT * FROM "document"')], [dict(r) for r in db.execute('SELECT * FROM "section"')])


def refused_in(database: Path) -> list[dict[str, Any]]:
    """The sheets the build left out, with the reasons in full, from its notes."""
    return (manifest_of(opened(database))["notes"].get(KIND) or {}).get("refused") or []


def sheets_in(drafts: Path) -> list[dict[str, Any]]:
    lines = [json.loads(line) for line in drafts.read_text("utf-8").splitlines() if line.strip()]
    return [d for d in lines if d.get("kind") == KIND]


def affected(sheets: list[dict[str, Any]], law: Sources, before: Sources | None = None) -> list[dict[str, Any]]:
    """The sheets whose cited sections are not the ones they were written from: old and new checksum, and the sections."""
    out = []
    for sheet in sheets:
        if faults := form_faults(sheet):
            raise ValueError(f"{sheet.get('id')}: the sheet itself is wrong, and stops the build: {faults[0][1]}")
        cited, missing = cited_sections(sheet, law)
        now = None if missing else sections_fingerprint(cited)
        if now == sheet["sections_sha256"]:
            continue
        changed = None if before is None else [k for k in cited if k not in before.sections or sections_fingerprint({k: cited[k]}) != sections_fingerprint({k: before.sections[k]})]
        out.append({"id": sheet["id"], "was": sheet["sections_sha256"], "now": now, "sections": list(cited), "changed": changed, "missing": missing})
    return out


def list_(args: argparse.Namespace) -> int:
    sheets = sheets_in(args.drafts)
    found = affected(sheets, law_of(args.database), law_of(args.before) if args.before else None)
    for sheet in found:
        print(f"{sheet['id']}\n  sections_sha256 now in the file: {sheet['was']}")
        print(f"  sections_sha256 after a reread:  {sheet['now'] or 'none: a citation leads to no section of this build'}")
        for name, why in sheet["missing"]:
            print(f"  leads nowhere: fact {name} ({why})")
        named = sheet["changed"] if sheet["changed"] is not None else sheet["sections"]
        print("  sections with another text: " if sheet["changed"] is not None else "  read again: ", ", ".join(named) or "none; the older build does not fit the sheet either", sep="")
    print(f"{len(found)} of {len(sheets)} decision sheets are affected")
    return 1 if found else 0


def lost(refused: list[dict[str, Any]], live: set[str]) -> list[str]:
    """The sheets that are live now and that the new build leaves out because of the law they cite."""
    return [r["id"] for r in refused if r["id"] in live and any(why.split(":")[0] not in NOT_THE_LAW for why in r["reasons"])]


def counts_that_moved(new: dict[str, Any], live: dict[str, Any]) -> list[str]:
    """This project's own counts that the country's summary rests on and that read otherwise than in the build that is live."""
    was, now = live.get("figures") or {}, new.get("figures") or {}
    return [f"{n} {was[n]} -> {now[n]}" for n in now if n in was and n.split(":")[0] in OWN_COUNTS and countrybrief.as_read(n, was[n]) != countrybrief.as_read(n, now[n])]


def check_summary(args: argparse.Namespace) -> int:
    """The summary of the whole country: 1 when it is live and this build loses it to one of the project's own counts, or to its own form."""
    new = manifest_of(opened(args.database))["notes"].get(countrybrief.KIND) or {}
    if not new.get("refused"):
        return 0
    why = "; ".join(reason for r in new["refused"] for reason in r["reasons"])
    try:
        live = json.loads((args.live / "build.json").read_text("utf-8"))["notes"].get(countrybrief.KIND) or {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        live = None
    where = "not compared with the live site" if live is None else "ON THE LIVE SITE NOW" if live.get("shown") else "not on the live site either"
    moved = counts_that_moved(new, live or {})
    print(f"[summary] WARNING: the AI summary of the whole country (#landet) is left out ({where}): {why}" + (f". Counts that moved: {', '.join(moved)}" if moved else ""), file=sys.stderr)
    form = any(reason.split(":")[0] != "figures_changed" for r in new["refused"] for reason in r["reasons"])
    if not (live and live.get("shown") and (moved or form)):
        return 0
    print("[summary] Read the summary again beside the new figures, change what no longer holds, and write the checksum above in figures_sha256 of country_brief-EAK in "
          f"{DRAFTS.name}: \"When the country's summary goes out\" in docs/contract/CONTRACT.md", file=sys.stderr)
    return 1


def check(args: argparse.Namespace) -> int:
    summary, sheets = check_summary(args), check_sheets(args)
    return 1 if args.stop and (summary or sheets) else 0


def check_sheets(args: argparse.Namespace) -> int:
    refused = refused_in(args.database)
    if not refused:
        print("[sheets] no decision sheet is left out")
        return 0
    try:
        live = {s["id"] for s in json.loads((args.live / "decision_sheets.json").read_text("utf-8"))["sheets"]}
    except (OSError, ValueError, KeyError, TypeError):
        live = None
    gone = lost(refused, live or set())
    for r in refused:
        where = "not compared with the live site" if live is None else "ON THE LIVE SITE NOW" if r["id"] in live else "not on the live site either"
        print(f"[sheets] WARNING: decision sheet {r['id']} is left out ({where}): {'; '.join(r['reasons'])}", file=sys.stderr)
    if gone:
        print(f"[sheets] a section cited by {', '.join(gone)} reads otherwise than when the sheet was written. Read the sections again, then renew the sheet: "
              "scripts/decision_sheets.py list, and \"When a cited section's text changes\" in docs/contract/CONTRACT.md", file=sys.stderr)
    return 1 if gone else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="decision_sheets", description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    lister = commands.add_parser("list", help="the affected sheets and their new checksums")
    lister.add_argument("database", type=Path, help="the database of a build with the law as it now reads (python -m ogl_publish load)")
    lister.add_argument("--drafts", type=Path, default=DRAFTS)
    lister.add_argument("--before", type=Path, help="the database of a build from before the change")
    lister.set_defaults(run=list_)
    checker = commands.add_parser("check", help="warn about sheets the new build leaves out")
    checker.add_argument("database", type=Path)
    checker.add_argument("live", type=Path, help="the folder with decision_sheets.json and build.json from the live site")
    checker.add_argument("--stop", action="store_true", help="exit 1 when a sheet that is live is lost because of a section it cites, or the country's summary because of a count of our own")
    checker.set_defaults(run=check)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
