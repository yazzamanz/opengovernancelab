"""Command line entry.

    python -m lexifina fetch --out FOLDER
    python -m lexifina check --versions FOLDER/lexifina_versions.jsonl --laws gjeldende-lover.tar.bz2 --pack lovtidend-avd1-…tar.bz2 [--pack …] --out FOLDER

    python -m lexifina pin --clone FOLDER        (a person, when a newer commit is taken in)

**fetch** reads lexifina/norway-law from raw.githubusercontent.com, each file at the commit ``pinned.json`` names, and writes every version of the
sections of the laws in ``history.LAWS``. A file that is there already for that commit is kept, and nothing is asked for.
**check** holds each version against Lovdata's packs and writes ``earlier_law_versions.json``, which ``ogl_publish export`` takes with
``--earlier-law-versions``. It asks no site for anything. A section that fails is held back, and the log says which.
For the other laws it takes the earlier wordings Norsk Lovtidend prints whole (``printed.py``). The log says how many there are, and why the rest have none.

Exit codes: 0 written; 1 a whole law has nothing left to show, or a check of the file failed (nothing is written); 2 the source could not be read.
"""

from __future__ import annotations

import argparse
import json
import sys
import tarfile
from pathlib import Path

from . import __version__, check, history, printed

VERSIONS, CHECKED = "lexifina_versions.jsonl", "earlier_law_versions.json"
FORMAT = 1


def fetch(out: Path) -> int:
    target = out / VERSIONS
    if target.is_file():
        with target.open(encoding="utf-8") as lines:
            if json.loads(next(lines, "{}")).get("commit") == history.COMMIT:
                print(f"[lexifina] the versions at {history.COMMIT[:9]} are there already")
                return 0
    pinned = json.loads(history.PINNED.read_text("utf-8"))
    if pinned["commit"] != history.COMMIT:
        raise history.SourceError("pinned.json was made for another commit than history.COMMIT")
    rows = history.fetch(pinned)
    out.mkdir(parents=True, exist_ok=True)
    first = {"type": "about", "repository": history.REPOSITORY, "commit": history.COMMIT, "licence": history.LICENCE, "as_of": history.AS_OF, "connector_version": __version__}
    target.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in (first, *rows)), "utf-8")
    print(f"[lexifina] {len(rows)} changes of a section in {len(history.LAWS)} laws, from {history.COMMIT[:9]}")
    return 0


def run_check(versions: Path, laws: Path, packs: list[Path], out: Path) -> int:
    about, *rows = (json.loads(line) for line in versions.read_text("utf-8").splitlines())
    named = check.notes(laws, {r["law"] for r in rows})
    announced = printed.acts_in(packs)
    acts = {act: a.lines for act, a in announced.items()}
    by_ai = check.read_lines()
    found = check.check(rows, acts, named, by_ai, about["as_of"], {act: a.in_force for act, a in announced.items()})
    sections = sum(len(x["sections"]) for x in found["laws"].values())
    print(f"[lexifina] {len(rows)} changes: " + ", ".join(f"{k} {n}" for k, n in found["changes"].items()) + f"; {sections} sections pass, {len(found['held_back'])} reasons to hold one back")
    for h in found["held_back"]:
        print(f"[lexifina] held back: {h['law']} § {h['number']}: {h['why']}" + (f" ({h['act']}, {h['day'] or 'no day'})" if "act" in h else ""))
    empty = [law for law, x in found["laws"].items() if not x["sections"]]
    if empty:
        print(f"error: nothing is left of {', '.join(empty)}", file=sys.stderr)
        return 1
    others, without = printed.build(printed.laws_in(laws), announced, max(announced)[:10], leave=found["laws"])
    print(f"[lexifina] from Norsk Lovtidend alone: {sum(len(x['sections']) for x in others.values())} sections in {len(others)} laws; none for " + ", ".join(f"{n} {why}" for why, n in without.items()))
    found["laws"] |= others
    out.mkdir(parents=True, exist_ok=True)
    body = {"format": FORMAT, "repository": about["repository"], "commit": about["commit"], "licence": about["licence"], "as_of": about["as_of"],
            "read_by": {k: by_ai[k] for k in ("generated_by", "read_on", "review_status")}, **found}
    (out / CHECKED).write_text(json.dumps(body, ensure_ascii=False, sort_keys=True) + "\n", "utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lexifina", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    fetcher = commands.add_parser("fetch")
    fetcher.add_argument("--out", type=Path, required=True)
    pinner = commands.add_parser("pin")
    pinner.add_argument("--clone", type=Path, required=True)
    checker = commands.add_parser("check")
    checker.add_argument("--versions", type=Path, required=True)
    checker.add_argument("--laws", type=Path, required=True)
    checker.add_argument("--pack", type=Path, action="append", required=True)
    checker.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "pin":
            history.PINNED.write_text(json.dumps(history.pin(history.read(args.clone)), indent=None, separators=(",", ":")).replace('{"law"', '\n{"law"') + "\n", "utf-8")
            return 0
        return fetch(args.out) if args.command == "fetch" else run_check(args.versions, args.laws, args.pack, args.out)
    except (history.SourceError, OSError, EOFError, ValueError, KeyError, tarfile.TarError) as error:
        print(f"error: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
