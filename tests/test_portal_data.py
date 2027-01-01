"""The data part and the page part of a build (issue #903, ADR 0004): which data fits a commit, when it is taken, and what happens when it is not."""

from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import portal_data  # noqa: E402

SCRIPT = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
FLOW = yaml.safe_load((ROOT / ".github/workflows/portal-data.yml").read_text("utf-8"))
MADE, NOW = "2026-12-27T03:00:00Z", datetime(2026, 12, 27, 12, tzinfo=timezone.utc)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for name in ("core/publish/step.py", "core/publish/tests/test_step.py", "site/portal/src/core.js", "scripts/netlify_build.sh", "scripts/check_export.py", "docs/note.md"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(name, "utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


def test_only_a_change_to_what_the_data_is_made_from_gives_another_key(repo: Path):
    first = portal_data.key(repo)
    for page in ("site/portal/src/core.js", "site/portal/src/new.js", "docs/note.md", "scripts/check_export.py", "core/publish/tests/test_step.py"):
        (repo / page).write_text("changed", "utf-8")
        assert portal_data.key(repo) == first, page
    seen = {first}
    for data in ("core/publish/step.py", "scripts/netlify_build.sh", "core/publish/new.py", "a_file_nobody_has_named.txt"):
        (repo / data).write_text("changed", "utf-8")
        seen.add(portal_data.key(repo))
    (repo / "core/publish/new.py").unlink()
    seen.add(portal_data.key(repo))
    assert len(seen) == 6


def test_every_page_file_named_is_there_and_no_script_of_the_data_part_is_among_them():
    assert [name for name in portal_data.PAGE_FILES if not (ROOT / name).is_file()] == []
    part = SCRIPT[:SCRIPT.index("fi  # end of the data part")]
    run = {line for line in re.findall(r"scripts/\w+\.(?:py|mjs|sh)", "\n".join(x for x in part.splitlines() if not x.lstrip().startswith("#")))}
    assert "scripts/check_graph.py" in run and not run & portal_data.PAGE_FILES


def release(tmp_path: Path, repo: Path, *, leave_out: str = "", also: str = ""):
    """What the workflow keeps for ``repo``, and an opener that serves it. ``asked`` holds what was asked for."""
    parts = {}
    for name in (*portal_data.NEEDED, portal_data.BORDERS, *filter(None, [also])):
        if name != leave_out:
            parts[name] = tmp_path / name
            parts[name].write_bytes(name.encode() * 50)
    said = portal_data.keep(tmp_path / "kept", parts, "b123", MADE, repo)
    asked: list[str] = []
    law = {"day": "2026-12-26T02:31:00Z"}

    def opener(url: str, timeout: float = 0):
        asked.append(url)
        if url == portal_data.LOVDATA_LIST:
            return io.BytesIO(json.dumps([{"filename": p, "lastModified": law["day"]} for p in portal_data.PACKS]).encode())
        path = tmp_path / "kept" / url.rsplit("/", 1)[1]
        if not path.is_file():
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)  # type: ignore[arg-type]
        return path.open("rb")

    return said, opener, asked, law


def test_data_made_by_the_same_code_is_taken_whole(tmp_path: Path, repo: Path):
    said, opener, _, _ = release(tmp_path, repo)
    out = tmp_path / "taken"
    assert portal_data.take(out, 36, True, opener=opener, now=NOW, root=repo) == said
    assert {p.name for p in out.iterdir()} == {*portal_data.NEEDED, portal_data.BORDERS, "build", "made_at"}
    assert (out / portal_data.DATABASE).read_bytes() == b"portal.sqlite" * 50 and (out / "build").read_text() == "b123" and (out / "made_at").read_text() == MADE


@pytest.mark.parametrize("what, why", [("other code", "none is kept"), ("old", "9 hours old"), ("newer law", "newer gjeldende-lover"), ("cut", "not whole"),
                                       ("lacks", "it lacks gjeldende-lover"), ("more", "something it should not"), ("no answer", "could not be read"), ("not json", "could not be read")])
def test_data_that_does_not_fit_is_not_taken_and_nothing_is_left(tmp_path: Path, repo: Path, what: str, why: str):
    said, opener, _, law = release(tmp_path, repo, leave_out="gjeldende-lover.tar.bz2" if what == "lacks" else "", also="extra.txt" if what == "more" else "")
    packed = tmp_path / "kept" / f"portal-data-{said['key']}.tar.gz"
    if what == "other code":
        (repo / "core/publish/step.py").write_text("changed", "utf-8")
    elif what == "newer law":
        law["day"] = "2026-12-27T03:01:00Z"
    elif what == "cut":
        packed.write_bytes(packed.read_bytes()[:-5])
    elif what == "not json":
        packed.with_name(f"portal-data-{said['key']}.json").write_text("<html>", "utf-8")
    elif what == "no answer":
        def opener(url: str, timeout: float = 0):
            raise TimeoutError
    out = tmp_path / "taken"
    out.mkdir()
    (out / "from before").write_text("x", "utf-8")
    with pytest.raises(portal_data.NoData, match=why):
        portal_data.take(out, 8 if what == "old" else 36, True, opener=opener, now=NOW, root=repo)
    assert not out.exists()


def test_a_name_that_leads_out_of_the_folder_is_refused(tmp_path: Path, repo: Path):
    said, opener, _, _ = release(tmp_path, repo)
    packed = tmp_path / "kept" / f"portal-data-{said['key']}.tar.gz"
    with tarfile.open(packed, "w:gz") as tar:
        tar.add(tmp_path / "portal.sqlite", arcname="../escaped")
    small = packed.with_name(f"portal-data-{said['key']}.json")
    small.write_text(json.dumps({**said, "bytes": packed.stat().st_size, "sha256": portal_data._sha256(packed)}), "utf-8")
    with pytest.raises(portal_data.NoData, match="something it should not"):
        portal_data.take(tmp_path / "taken", 36, opener=opener, now=NOW, root=repo)
    assert not (tmp_path / "escaped").exists()


def test_newer_law_is_asked_for_only_when_it_matters_and_a_silent_lovdata_stops_nothing(tmp_path: Path, repo: Path):
    said, opener, asked, _ = release(tmp_path, repo)
    portal_data.take(None, 36, opener=opener, now=NOW, root=repo)
    assert portal_data.LOVDATA_LIST not in asked and not any(url.endswith(".tar.gz") for url in asked)  # "there" fetches nothing large

    def silent(url: str, timeout: float = 0):
        if url == portal_data.LOVDATA_LIST:
            raise TimeoutError
        return opener(url)

    assert portal_data.take(None, 36, True, opener=silent, now=NOW, root=repo) == said


# --- the build script --------------------------------------------------------------------------------------------------------

CHOICE = SCRIPT[SCRIPT.index('step "the data, when it is made already"'):SCRIPT.index("# The sources that are asked over the network")]


def choose(tmp_path: Path, there: bool, **env: str) -> list[str]:
    """Run the lines that choose, with a stand-in for Python: the arguments of ``take``, and what the script then does."""
    python = tmp_path / "python"
    fill = 'mkdir -p "$4"; echo b9 > "$4/build"; echo 2026-12-27T03:00:00Z > "$4/made_at"; echo db > "$4/portal.sqlite"; echo k > "$4/kommunegrenser.json"' if there else "exit 1"
    python.write_text(f'#!/usr/bin/env bash\necho "TAKE $*"\n{fill}\n', "utf-8")
    python.chmod(0o755)
    end = 'echo MAKES\nfi\necho "$data_taken $build $PACKS ${borders[*]:-} ${earlier_law[*]:-} $reused/$steps"; ls "$WORK/served"\n'
    run = subprocess.run(["bash", "-c", 'set -euo pipefail\nstep() { :; }\nbuild=none; PACKS=packs; reused=1; steps=1\n' + CHOICE + end], capture_output=True, text=True, timeout=30,
                         cwd=tmp_path, env={"PATH": "/usr/bin:/bin", "PYTHON": str(python), "WORK": "w", **env})
    assert run.returncode == 0 or not there, run.stderr
    return run.stdout.splitlines()


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_the_script_takes_the_data_on_netlify_and_then_makes_none(tmp_path: Path):
    said = choose(tmp_path, True, NETLIFY="true", CONTEXT="production")
    assert said == ["TAKE scripts/portal_data.py take --out w/portal-data --hours 36 --no-newer-law",
                    "true b9 w/portal-data --kommune-borders w/portal-data/kommunegrenser.json  0/0", "b9.sqlite"]


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_the_script_makes_the_data_when_there_is_none_or_it_is_not_to_be_taken(tmp_path: Path):
    assert choose(tmp_path, False, NETLIFY="true")[1] == "MAKES"
    assert choose(tmp_path, False)[0] == "MAKES"  # on a desk nobody asks for it
    assert choose(tmp_path, False, NETLIFY="true", OGL_TAKE_DATA="0")[0] == "MAKES"
    assert choose(tmp_path, False, NETLIFY="true", OGL_KEEP_DATA="out")[0] == "MAKES"  # the workflow never takes its own


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_the_nightly_build_takes_only_fresh_data_and_a_preview_does_not_ask_lovdata(tmp_path: Path):
    assert choose(tmp_path, True, NETLIFY="true", CONTEXT="production", INCOMING_HOOK_TITLE="Nightly build")[0].endswith("--hours 6 --no-newer-law")
    assert choose(tmp_path, True, NETLIFY="true", CONTEXT="deploy-preview")[0].endswith("--hours 36")


def test_the_checks_on_the_finished_site_run_whichever_way_the_data_came():
    pages = SCRIPT[SCRIPT.index("fi  # end of the data part"):]
    for check in ("scripts/check_against_live.py", "scripts/decision_sheets.py", "-m ogl_publish history", "-m ogl_publish export", "scripts/check_export.py"):
        assert check in pages, check
    assert "wait_for" not in pages and "stored " not in pages  # nothing after the line rests on a job of the data part


# --- the workflow -----------------------------------------------------------------------------------------------------------


def test_the_workflow_reads_other_sites_without_a_token_that_can_write():
    assert FLOW["permissions"] == {"contents": "read"}
    look, make, keep = (FLOW["jobs"][name] for name in ("look", "make", "keep"))
    assert "default_branch" in look["if"] and make["needs"] == "look" and keep["needs"] == "make"
    assert "permissions" not in look and "permissions" not in make and keep["permissions"] == {"contents": "write"}
    assert not any("actions/checkout" in s.get("uses", "") for s in keep["steps"])
    assert all(re.search(r"@[0-9a-f]{40}$", s["uses"]) for job in FLOW["jobs"].values() for s in job["steps"] if "uses" in s)


def test_the_workflow_makes_the_data_without_the_page_files():
    runs = [s.get("run", "") for s in FLOW["jobs"]["make"]["steps"]]
    assert next(i for i, r in enumerate(runs) if "page-side | xargs -0 rm -f" in r) < next(i for i, r in enumerate(runs) if "OGL_KEEP_DATA=out bash scripts/netlify_build.sh" in r)
    assert '"3.12"' in (ROOT / "netlify.toml").read_text("utf-8") and FLOW["jobs"]["make"]["steps"][1]["with"]["python-version"] == "3.12"


def test_the_answers_are_kept_when_making_the_data_runs_out_of_time():
    """Issue #1579: a job at its time limit is cancelled and nothing is kept. A step at its own limit has failed, and the step that keeps the answers still runs."""
    job = FLOW["jobs"]["make"]
    steps = {step.get("name"): step for step in job["steps"]}
    assert steps["Make the data"]["timeout-minutes"] + 5 <= job["timeout-minutes"]
    assert "!cancelled()" in steps["Keep the answers for the next run, also when this one stopped later on"]["if"]


def test_the_workflow_keeps_the_days_answers_outside_the_repository_and_asks_again_at_night():
    """Issue #951. A file in the repository would change the key of the data, and an answer of yesterday is refused by scripts/same_day.py."""
    steps = FLOW["jobs"]["make"]["steps"]
    at = {word: next(i for i, s in enumerate(steps) if word in s.get("uses", "") + s.get("run", "")) for word in ("cache/restore@", "store/today", "netlify_build.sh", "cache/save@")}
    assert list(at.values()) == sorted(at.values())
    restore, night, make, save = (steps[i] for i in at.values())
    assert restore["with"]["path"] == save["with"]["path"] and restore["with"]["key"] == save["with"]["key"] and restore["with"]["key"].startswith(restore["with"]["restore-keys"])
    assert all(line.startswith("${{ runner.temp }}/store/") for line in save["with"]["path"].split("\n") if line)
    assert night["if"] == "github.event_name == 'schedule'" and 'OGL_STORE_DIR="$RUNNER_TEMP/store"' in make["run"]
    assert save["continue-on-error"] is True
    assert {line.rsplit("/", 1)[1] for line in save["with"]["path"].split("\n") if line} == {"today", "ssb", "helsedirektoratet", "kartverket", "kommune_outlook"}  # the last two: in OGL_KEPT_DIR (issue #1071, PR 1520)
