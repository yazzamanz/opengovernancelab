"""Stortinget's answers used again within the same UTC day, and never older ones (issue #432)."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import same_day  # noqa: E402

from ogl_publish.steps import lawcases  # noqa: E402

SESSIONS = ["2025-2026", "2026-2027"]
TODAY = "2026-12-22"


def answers(folder: Path, day: str = TODAY, ok: bool = True, time: str = "03:00:00") -> Path:
    """What the connector writes for each session: the records and a manifest with their checksum."""
    folder.mkdir(parents=True, exist_ok=True)
    for session in SESSIONS:
        records, manifest = same_day.names(session)
        body = json.dumps({"id": f"storting:case:{session}", "title": "Endringer i prøveloven – æøå", "provenance": {"retrieved_at": f"{day}T{time}Z"}}, ensure_ascii=False) + "\n"
        (folder / records).write_text(body, "utf-8")
        (folder / manifest).write_text(json.dumps({"session": session, "ok": ok, "retrieved_at": f"{day}T{time}Z",
                                                   "outputs": {records: {"sha256": hashlib.sha256(body.encode()).hexdigest()}}}), "utf-8")
    return folder


def do(command: str, tmp_path: Path, out: Path, today: str = TODAY, sessions: list[str] | None = None) -> int:
    return same_day.main([command, "--store", str(tmp_path / "store"), "--out", str(out), *(sessions or SESSIONS)], today=today)


def files(folder: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in folder.iterdir()} if folder.exists() else {}


def test_answers_of_the_same_day_are_taken_byte_for_byte(tmp_path):
    asked = answers(tmp_path / "asked")
    assert do("keep", tmp_path, asked) == 0 and do("take", tmp_path, tmp_path / "out") == 0
    assert files(tmp_path / "out") == files(asked)


@pytest.mark.parametrize("today", ["2026-12-23", "2026-12-21", "2027-12-22"])
def test_an_answer_of_another_day_is_never_taken(tmp_path, capsys, today):
    """Also when it was asked for a minute before midnight: the day in UTC is what counts."""
    do("keep", tmp_path, answers(tmp_path / "asked", time="23:59:00"))
    assert do("take", tmp_path, tmp_path / "out", today=today) == 1
    assert files(tmp_path / "out") == {} and f"read on {TODAY}, and today is {today}" in capsys.readouterr().out


def test_answers_asked_for_before_midnight_are_not_kept_after_it(tmp_path):
    assert do("keep", tmp_path, answers(tmp_path / "asked", time="23:58:00"), today="2026-12-23") == 0
    assert files(tmp_path / "store") == {}


def test_a_file_changed_to_say_today_is_not_believed(tmp_path):
    """The day is read from the connector's own manifest, and the records must have the checksum it wrote."""
    do("keep", tmp_path, answers(tmp_path / "asked"))
    kept = tmp_path / "store" / same_day.NAME
    whole = json.loads(gzip.decompress(kept.read_bytes()))
    records = same_day.names(SESSIONS[0])[0]
    whole["files"][records] = whole["files"][records].replace("prøveloven", "en annen lov")
    kept.write_bytes(gzip.compress(json.dumps(whole).encode()))
    assert do("take", tmp_path, tmp_path / "out") == 1 and files(tmp_path / "out") == {}


def test_any_doubt_means_that_stortinget_is_asked(tmp_path, monkeypatch):
    assert do("take", tmp_path, tmp_path / "out") == 1                               # nothing kept
    do("keep", tmp_path, answers(tmp_path / "failed", ok=False))
    assert do("take", tmp_path, tmp_path / "out") == 1                               # a run that failed its checks
    do("keep", tmp_path, answers(tmp_path / "asked"))
    assert do("take", tmp_path, tmp_path / "out", sessions=SESSIONS[:1]) == 1        # other sessions
    with monkeypatch.context() as patch:
        patch.setattr(same_day, "code_sha256", lambda: "another connector")
        assert do("take", tmp_path, tmp_path / "out") == 1
    (tmp_path / "store" / same_day.NAME).write_bytes(b"cut short")
    assert do("take", tmp_path, tmp_path / "out") == 1
    assert files(tmp_path / "out") == {}


KEPT_ALONE = [w for w in same_day.ASKED if w != same_day.LAW_CASES]


@pytest.mark.parametrize("what", KEPT_ALONE)
def test_the_files_behind_the_ministries_pages_are_kept_for_the_day_each_by_itself(tmp_path, what):
    """Issue #634: a deploy by day asks DFØ, Stortinget and SSB for none of them again, and yesterday's are never taken."""
    session = ["2026-2027"] if "{session}" in same_day.ASKED[what].records else []
    records, manifest = same_day.names(*(session or [""]), what)
    asked = tmp_path / "asked"
    asked.mkdir()
    (asked / records).write_text('{"id": "prøve"}\n', "utf-8")
    said = {"ok": True, "retrieved_at": f"{TODAY}T03:00:00Z", "outputs": {records: {"sha256": hashlib.sha256((asked / records).read_bytes()).hexdigest()}}, **({"session": session[0]} if session else {})}
    (asked / manifest).write_text(json.dumps(said), "utf-8")

    def run(command: str, out: Path, today: str = TODAY) -> int:
        return same_day.main([command, "--what", what, "--store", str(tmp_path / "store"), "--out", str(out), *session], today=today)
    assert run("take", tmp_path / "none") == 1 and run("keep", asked) == 0
    assert run("take", tmp_path / "out") == 0 and files(tmp_path / "out") == files(asked)
    assert run("take", tmp_path / "later", "2026-12-23") == 1 and files(tmp_path / "later") == {}
    assert [p.name for p in (tmp_path / "store").iterdir()] == [same_day.ASKED[what].kept_as]


def test_the_names_are_those_the_connectors_write():
    """A name spelled another way here would only mean that the source is asked at every deploy, and nobody would see it."""
    from dfo_statsregnskap import __main__ as dfo
    from ssb_pxweb import __main__ as ssb
    from stortinget import __main__ as storting

    for what, module in (("state-budget", dfo), ("state-services", ssb), ("storting-audits", storting), ("storting-budget", storting)):
        source = Path(str(module.__file__)).read_text("utf-8")
        assert all(name in source for name in same_day.ASKED[what][3:]), what


# --- the build script -----------------------------------------------------------------------------------------------------

FAKE = """#!/usr/bin/env bash
if [ "$1" = "-c" ]; then echo "2025-2026 2026-2027"; exit 0; fi
if [ "$1" = "scripts/same_day.py" ]; then echo "$2" >> "$CALLS"; [ "$2" = "keep" ] || exit "$HAS"; exit 0; fi
echo "asked $4" >> "$CALLS"
"""


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("store, hook, has, calls", [
    ("/store", {}, "0", ["take"]),
    ("/store", {}, "1", ["take", "asked", "keep"]),
    ("/store", {"INCOMING_HOOK_TITLE": "nightly"}, "0", ["asked", "keep"]),
    ("", {}, "0", ["asked"]),
])
def test_a_source_of_the_ministries_pages_is_asked_once_a_day(tmp_path, store, hook, has, calls):
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    start = script.index("once_a_day() {")
    python = tmp_path / "python"
    python.write_text(FAKE.replace('"asked $4"', '"asked"'), "utf-8")
    python.chmod(0o755)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("INCOMING_HOOK")}
    function = script[start:script.index("\n}\n", start) + 3]
    subprocess.run(["bash", "-euo", "pipefail", "-c", f'{function}\nonce_a_day state-budget records.jsonl "$PLACE" "" "$PYTHON" -m dfo'], check=True, cwd=ROOT,
                   env={**clean, **hook, "PYTHON": str(python), "STORE": store, "PLACE": str(tmp_path), "HAS": has, "CALLS": str(tmp_path / "calls")})
    assert (tmp_path / "calls").read_text().splitlines() == calls


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("store, hook, has, calls", [
    ("/store", {}, "0", ["take"]),                                                                     # by day, and there are answers of today
    ("/store", {}, "1", ["take", "asked 2025-2026", "asked 2026-2027", "keep"]),                        # by day, and there are none
    ("/store", {"INCOMING_HOOK_TITLE": "nightly"}, "0", ["asked 2025-2026", "asked 2026-2027", "keep"]),  # the nightly build asks for all
    ("/store", {"INCOMING_HOOK_URL": "https://x"}, "0", ["asked 2025-2026", "asked 2026-2027", "keep"]),
    ("", {}, "0", ["asked 2025-2026", "asked 2026-2027"]),                                              # no store
])
def test_when_the_script_asks_stortinget(tmp_path, store, hook, has, calls):
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    starts = (script.index(name) for name in ("from_source() {", "ask_stortinget() {"))
    function = "".join(script[start:script.index("\n}\n", start) + 3] for start in starts)
    python = tmp_path / "python"
    python.write_text(FAKE, "utf-8")
    python.chmod(0o755)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("INCOMING_HOOK")}
    subprocess.run(["bash", "-euo", "pipefail", "-c", f"{function}\nask_stortinget"], check=True, cwd=ROOT,
                   env={**clean, **hook, "PYTHON": str(python), "STORE": store, "CASES": str(tmp_path), "HAS": has, "CALLS": str(tmp_path / "calls")})
    assert (tmp_path / "calls").read_text().splitlines() == calls


# --- what the portal says --------------------------------------------------------------------------------------------------


def test_the_build_says_the_day_stortinget_was_read_and_not_the_time(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text("".join(json.dumps({"provenance": {"retrieved_at": at}}) + "\n" for at in ("2026-12-22T04:00:00Z", "2026-12-22T03:00:00Z")), "utf-8")
    assert lawcases.read_on(path) == "2026-12-22"
    source = (ROOT / "core" / "publish" / "ogl_publish" / "__main__.py").read_text("utf-8")
    assert "retrieved_at=lawcases.read_on(args.law_cases)" in source


@pytest.mark.skipif(shutil.which("node") is None and not os.environ.get("CI"), reason="node is needed to run the page's code")
def test_both_pages_say_when_stortinget_was_read_and_never_that_it_is_current(tmp_path):
    src = ROOT / "site" / "portal" / "src"

    def said(body: dict) -> dict | None:
        (tmp_path / "argument.json").write_text(json.dumps(body), "utf-8")
        done = subprocess.run([shutil.which("node"), str(ROOT / "tests" / "portal_view_run.js"), str(src), "stortingRead", str(tmp_path / "argument.json")],
                              capture_output=True, text=True, check=True)
        return json.loads(done.stdout)
    words = said({"provenance": [{"input": "law_origin"}, {"input": "storting_law_cases", "retrieved_at": "2026-12-22"}]})["children"][0]
    assert words.startswith("Lest fra Stortinget 22.12.2026.") and "er ikke med" in words
    assert not any(w in words.lower() for w in ("oppdatert", "gjeldende", "live", "sanntid"))
    assert said({"provenance": [{"input": "storting_law_cases", "retrieved_at": None}]}) is None  # a build made without the day says nothing
    source = (src / "storting.js").read_text("utf-8")
    views = [source[source.index(f"async function {name}("):] for name in ("lawDecisionsView", "lawDecisionView")]
    assert all("stortingRead(body)," in view[:view.index("\n}\n")] for view in views)
