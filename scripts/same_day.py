#!/usr/bin/env python3
"""What Stortinget answered earlier today, for the next build of the same day (issue #432).

    python scripts/same_day.py take --store FOLDER --out FOLDER SESSION [SESSION]
    python scripts/same_day.py keep --store FOLDER --out FOLDER SESSION [SESSION]
    python scripts/same_day.py older --store FOLDER --out FOLDER SESSION [SESSION]
    python scripts/same_day.py keep|older --what hearing-lists --store FOLDER --out FOLDER SESSION [SESSION]
    python scripts/same_day.py take|keep --what state-budget|storting-budget|storting-audits|state-services|form-definitions|reference-series|ssb-population|... --store FOLDER --out FOLDER [SESSION]

Every build asks Stortinget for every law case of two sessions: about 300 calls, one after another, which is longer than
everything else the build does before it. The service does not say which cases have changed. So a build may take the answers
an earlier build got **on the same day, in UTC**, and never older ones. The nightly build does not call ``take``: it asks for
every case. The portal says on which day Stortinget was read.

**take** puts the files in ``--out`` and ends with 0, or says why not and ends with 1; the build then asks Stortinget. It
takes them only when all of this holds: they were asked for today; for these sessions; by the connector as it is now, with the
same Python and packages; the connector's own checks passed; and each file has the checksum the connector wrote for it.
With ``--what`` the same holds for the four files behind the ministries' pages (issue #634), each kept by itself, so that a deploy by day
asks DFØ, Stortinget and SSB for none of them again, for the definitions of forms in Altinn (issue #910), for the reference series (issue #1120),
and for SSB's figures on the kommuner (issue #951).
**older** is for when Stortinget could not be read, in a deploy preview or a build on someone's own machine and nowhere else (issue #832). It takes
the newest stored answers whatever day they are from, and prints that day; the portal shows it as the day Stortinget was read. They may come from an
earlier version of the connector, but must be whole. Production and the nightly build are refused: they stop, and the live site stays as it was.
The lists of committee hearings (``--what hearing-lists``, issue #881) are kept for this alone: they are two requests, a hearing or a deadline can come
any hour, and every build asks for them. ``take`` refuses them.
**keep** stores the files the connector has just written. It never stops a build: what cannot be stored is asked for again.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import os
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, NamedTuple

from step_store import runtime

FORMAT = 1


class What(NamedTuple):
    """One thing that is asked for once a day: where it is kept, who is asked, by which connector, and the records and manifest it writes."""

    kept_as: str
    publisher: str
    connector: str
    records: str   # with {session} when there is one file for each session
    manifest: str


LAW_CASES, HEARING_LISTS = "law-cases", "hearing-lists"
ASKED = {
    LAW_CASES: What("stortinget-today.json.gz", "Stortinget", "stortinget", "stortinget_law_cases_{session}.jsonl", "stortinget_law_cases_{session}.manifest.json"),
    HEARING_LISTS: What("stortinget-hearings-kept.json.gz", "Stortinget", "stortinget", "stortinget_hearing_list_{session}.jsonl", "stortinget_hearing_list_{session}.manifest.json"),
    "storting-budget": What("storting-budget-today.json.gz", "Stortinget", "stortinget", "stortinget_decisions_{session}.jsonl", "stortinget_{session}.manifest.json"),
    "storting-audits": What("storting-audits-today.json.gz", "Stortinget", "stortinget", "storting_audits.jsonl", "storting_audits.manifest.json"),
    "state-budget": What("state-budget-today.json.gz", "DFØ", "dfo_statsregnskap", "state_budget_lines.jsonl", "state_budget.manifest.json"),
    "state-services": What("state-services-today.json.gz", "SSB", "ssb_pxweb", "ssb_state_services.jsonl", "ssb_state_services.manifest.json"),
    # What the kommune pages and the service areas are made from (issue #951).
    "ssb-accounts": What("ssb-accounts-today.json.gz", "SSB", "ssb_pxweb", "ssb_kommune_accounts.jsonl", "ssb_kommune_accounts.manifest.json"),
    "ssb-duty-indicators": What("ssb-duty-indicators-today.json.gz", "SSB", "ssb_pxweb", "ssb_duty_indicators.jsonl", "ssb_duty_indicators.manifest.json"),
    "ssb-function-totals": What("ssb-function-totals-today.json.gz", "SSB", "ssb_pxweb", "ssb_kostra_function_totals.jsonl", "ssb_kostra_function_totals.manifest.json"),
    "ssb-population": What("ssb-population-today.json.gz", "SSB", "ssb_pxweb", "ssb_population_by_age.jsonl", "ssb_population.manifest.json"),
    "ssb-service-users": What("ssb-service-users-today.json.gz", "SSB", "ssb_pxweb", "ssb_service_users.jsonl", "ssb_service_users.manifest.json"),
    # Oil, gas and electricity year by year (issue #1120). Kept only when every one of the three sites was read.
    "reference-series": What("reference-series-today.json.gz", "norskpetroleum.no, NVE and Statnett", "reference_series", "reference_series.jsonl", "reference_series.manifest.json"),
    "form-definitions": What("form-definitions-today.json.gz", "Altinn", "altinn_resources", "altinn_forms.jsonl", "altinn_forms.manifest.json"),
}
NAME = ASKED[LAW_CASES].kept_as


class NotToday(ValueError):
    """Why the stored answers are not taken."""


def names(session: str, what: str = LAW_CASES) -> tuple[str, str]:
    return ASKED[what].records.format(session=session), ASKED[what].manifest.format(session=session)


def code_sha256(what: str = LAW_CASES) -> str:
    digest = hashlib.sha256()
    spec = importlib.util.find_spec(ASKED[what].connector)
    if spec is None or not spec.origin:
        raise NotToday(f"the connector {ASKED[what].connector} is not installed")
    for path in [Path(__file__), *sorted(Path(spec.origin).parent.rglob("*.py"))]:
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def key(sessions: list[str], what: str = LAW_CASES) -> dict[str, Any]:
    return {"format": FORMAT, "sessions": sessions, "code": code_sha256(what), "runtime": runtime()}


def checked(files: Mapping[str, str], sessions: list[str], today: str, what: str = LAW_CASES, any_day: bool = False) -> None:
    """Raises NotToday unless the files are the whole answer of today (or an earlier day) for these sessions, by what the connector wrote of them itself."""
    for session in sessions:
        records, manifest_name = names(session, what)
        manifest = json.loads(files[manifest_name])
        if manifest.get("session", session) != session or ("{session}" in ASKED[what].records and "session" not in manifest) or manifest["ok"] is not True:
            raise NotToday(f"the run for {session or what} did not pass its checks")
        if manifest["retrieved_at"][:10] > today or (manifest["retrieved_at"][:10] != today and not any_day):
            raise NotToday(f"{ASKED[what].publisher} was read on {manifest['retrieved_at'][:10]}, and today is {today}")
        if hashlib.sha256(files[records].encode("utf-8")).hexdigest() != manifest["outputs"][records]["sha256"]:
            raise NotToday(f"{records} is not the file the connector wrote")


def take(store: Path, out: Path, sessions: list[str], today: str, what: str = LAW_CASES) -> None:
    if what == HEARING_LISTS:
        raise NotToday("the lists of hearings are asked for in every build")
    kept = store / ASKED[what].kept_as
    if not kept.exists():
        raise NotToday("nothing is kept")
    whole = json.loads(gzip.decompress(kept.read_bytes()))
    if whole["key"] != key(sessions, what):
        raise NotToday("other sessions, another connector or another Python")
    checked(whole["files"], sessions, today, what)
    _write(whole["files"], out, sessions, what)


def _write(files: Mapping[str, str], out: Path, sessions: list[str], what: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for session in sessions:
        for name in reversed(names(session, what)):  # the records last: the build looks for them to see whether it must ask
            (out / name).write_text(files[name], "utf-8", newline="")


def may_use_older(environment: Mapping[str, str]) -> bool:
    """Only a deploy preview at Netlify, or a build that runs neither there nor in a workflow. A build started by a hook is the nightly one."""
    if environment.get("INCOMING_HOOK_TITLE") or environment.get("INCOMING_HOOK_URL"):
        return False
    if environment.get("NETLIFY") or environment.get("CONTEXT"):
        return environment.get("CONTEXT") == "deploy-preview"
    return not (environment.get("CI") or environment.get("GITHUB_ACTIONS"))


def older(store: Path, out: Path, sessions: list[str], today: str, what: str = LAW_CASES, environment: Mapping[str, str] = os.environ) -> str:
    """The day of the answers taken: the earliest, when the sessions were read on two days."""
    if not may_use_older(environment):
        raise NotToday("older answers are never used in production, the nightly build or a workflow")
    kept = store / ASKED[what].kept_as
    if not kept.exists():
        raise NotToday("nothing is kept")
    whole = json.loads(gzip.decompress(kept.read_bytes()))
    if (whole["key"]["format"], whole["key"]["sessions"]) != (FORMAT, sessions):
        raise NotToday("what is kept is for other sessions")
    checked(whole["files"], sessions, today, what, any_day=True)
    _write(whole["files"], out, sessions, what)
    return min(json.loads(whole["files"][names(session, what)[1]])["retrieved_at"][:10] for session in sessions)


def keep(store: Path, out: Path, sessions: list[str], today: str, what: str = LAW_CASES) -> None:
    files = {name: (out / name).read_bytes().decode("utf-8") for session in sessions for name in names(session, what)}
    checked(files, sessions, today, what)
    store.mkdir(parents=True, exist_ok=True)
    scratch = store / (ASKED[what].kept_as + ".writing")
    scratch.write_bytes(gzip.compress(json.dumps({"key": key(sessions, what), "files": files}, ensure_ascii=False).encode("utf-8"), mtime=0))
    scratch.replace(store / ASKED[what].kept_as)


def main(argv: list[str] | None = None, today: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog="same_day", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("command", choices=("take", "keep", "older"))
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--what", choices=tuple(ASKED), default=LAW_CASES)
    parser.add_argument("sessions", nargs="*")
    args = parser.parse_args(argv)
    if ("{session}" in ASKED[args.what].records) != bool(args.sessions):
        parser.error(f"--what {args.what} {'needs' if not args.sessions else 'has'} {'a session' if not args.sessions else 'no sessions'}")
    said = "stortinget" if args.what == LAW_CASES else args.what
    today = today or datetime.now(timezone.utc).date().isoformat()
    if args.command == "older":
        try:
            day = older(args.store, args.out, args.sessions or [""], today, args.what)
        except Exception as error:  # any doubt: the build stops, as it would have
            print(f"[store] {said}: no older answers used, {error if isinstance(error, NotToday) else f'{type(error).__name__}: {error}'}")
            return 1
        print(f"[store] {said}: {ASKED[args.what].publisher} could not be read, so THIS BUILD USES THE ANSWERS OF {day}. Production never does")
        return 0
    try:
        (take if args.command == "take" else keep)(args.store, args.out, args.sessions or [""], today, args.what)
    except Exception as error:  # any doubt: the source is asked
        print(f"[store] {said}: {'asked' if args.command == 'take' else 'not kept'}, {error if isinstance(error, NotToday) else f'{type(error).__name__}: {error}'}")
        return 1 if args.command == "take" else 0
    print(f"[store] {said}: {'the answers of earlier today are used' if args.command == 'take' else 'kept, for when Stortinget cannot be read' if args.what == HEARING_LISTS else 'kept for the rest of the day'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
