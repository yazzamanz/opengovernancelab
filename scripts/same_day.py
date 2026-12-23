#!/usr/bin/env python3
"""What Stortinget answered earlier today, for the next build of the same day (issue #432).

    python scripts/same_day.py take --store FOLDER --out FOLDER SESSION [SESSION]
    python scripts/same_day.py keep --store FOLDER --out FOLDER SESSION [SESSION]

Every build asks Stortinget for every law case of two sessions: about 300 calls, one after another, which is longer than
everything else the build does before it. The service does not say which cases have changed. So a build may take the answers
an earlier build got **on the same day, in UTC**, and never older ones. The nightly build does not call ``take``: it asks for
every case. The portal says on which day Stortinget was read.

**take** puts the files in ``--out`` and ends with 0, or says why not and ends with 1; the build then asks Stortinget. It
takes them only when all of this holds: they were asked for today; for these sessions; by the connector as it is now, with the
same Python and packages; the connector's own checks passed; and each file has the checksum the connector wrote for it.
**keep** stores the files the connector has just written. It never stops a build: what cannot be stored is asked for again.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import stortinget
from step_store import runtime

FORMAT = 1
NAME = "stortinget-today.json.gz"


class NotToday(ValueError):
    """Why the stored answers are not taken."""


def names(session: str) -> tuple[str, str]:
    return f"stortinget_law_cases_{session}.jsonl", f"stortinget_law_cases_{session}.manifest.json"


def code_sha256() -> str:
    digest = hashlib.sha256()
    for path in [Path(__file__), *sorted(Path(str(stortinget.__file__)).parent.rglob("*.py"))]:
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def key(sessions: list[str]) -> dict[str, Any]:
    return {"format": FORMAT, "sessions": sessions, "code": code_sha256(), "runtime": runtime()}


def checked(files: Mapping[str, str], sessions: list[str], today: str) -> None:
    """Raises NotToday unless the files are the whole answer of today for these sessions, by what the connector wrote of them itself."""
    for session in sessions:
        records, manifest_name = names(session)
        manifest = json.loads(files[manifest_name])
        if manifest["session"] != session or manifest["ok"] is not True:
            raise NotToday(f"the run for {session} did not pass its checks")
        if manifest["retrieved_at"][:10] != today:
            raise NotToday(f"Stortinget was read on {manifest['retrieved_at'][:10]}, and today is {today}")
        if hashlib.sha256(files[records].encode("utf-8")).hexdigest() != manifest["outputs"][records]["sha256"]:
            raise NotToday(f"{records} is not the file the connector wrote")


def take(store: Path, out: Path, sessions: list[str], today: str) -> None:
    kept = store / NAME
    if not kept.exists():
        raise NotToday("nothing is kept")
    whole = json.loads(gzip.decompress(kept.read_bytes()))
    if whole["key"] != key(sessions):
        raise NotToday("other sessions, another connector or another Python")
    checked(whole["files"], sessions, today)
    out.mkdir(parents=True, exist_ok=True)
    for session in sessions:
        for name in reversed(names(session)):  # the records last: the build looks for them to see whether it must ask
            (out / name).write_text(whole["files"][name], "utf-8", newline="")


def keep(store: Path, out: Path, sessions: list[str], today: str) -> None:
    files = {name: (out / name).read_bytes().decode("utf-8") for session in sessions for name in names(session)}
    checked(files, sessions, today)
    store.mkdir(parents=True, exist_ok=True)
    scratch = store / (NAME + ".writing")
    scratch.write_bytes(gzip.compress(json.dumps({"key": key(sessions), "files": files}, ensure_ascii=False).encode("utf-8"), mtime=0))
    scratch.replace(store / NAME)


def main(argv: list[str] | None = None, today: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog="same_day", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("command", choices=("take", "keep"))
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("sessions", nargs="+")
    args = parser.parse_args(argv)
    today = today or datetime.now(timezone.utc).date().isoformat()
    try:
        (take if args.command == "take" else keep)(args.store, args.out, args.sessions, today)
    except Exception as error:  # any doubt: Stortinget is asked
        print(f"[store] stortinget: {'asked' if args.command == 'take' else 'not kept'}, {error if isinstance(error, NotToday) else f'{type(error).__name__}: {error}'}")
        return 1 if args.command == "take" else 0
    print(f"[store] stortinget: {'the answers of earlier today are used' if args.command == 'take' else 'kept for the rest of the day'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
