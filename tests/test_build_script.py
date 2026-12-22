"""The build script says in which step it stopped, and shows the end of that step's log (issue #189).

The real script is run with a stand-in for Python that installs nothing and fails in the step that builds the law
graph, with packs and Stortinget's law cases already in place so that nothing is fetched.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "netlify_build.sh"

FAKE_PYTHON = """#!/usr/bin/env bash
# Stands in for Python: the install passes, the law graph fails with exit code 2 after writing a line.
if [ "$1" = "-m" ] && [ "$2" = "pip" ]; then exit 0; fi
case "$*" in
  *build_corpus_graph.py*) echo "the packs could not be read: a stand-in failure"; exit 2 ;;
esac
exit 0
"""


@pytest.mark.skipif(shutil.which("bash") is None or shutil.which("sha256sum") is None, reason="needs bash and sha256sum")
def test_a_failed_build_names_its_step_and_shows_the_log_of_that_step(tmp_path):
    python = tmp_path / "python"
    python.write_text(FAKE_PYTHON, "utf-8")
    python.chmod(0o755)
    packs, cases, work = tmp_path / "packs", tmp_path / "stortinget", tmp_path / "work"
    packs.mkdir()
    cases.mkdir()
    for pack in ("gjeldende-lover", "gjeldende-sentrale-forskrifter"):
        (packs / f"{pack}.tar.bz2").write_bytes(b"not a pack")
    (cases / "stortinget_law_cases_2026-2027.jsonl").write_text("", "utf-8")
    env = {**os.environ, "PYTHON": str(python), "OGL_WORK_DIR": str(work), "OGL_PACKS_DIR": str(packs),
           "OGL_STORTINGET_DIR": str(cases)}
    run = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
    assert run.returncode == 2
    assert 'build stopped in step "law graph" with exit code 2' in run.stderr
    assert f"-- the last lines of {work}/graph.log" in run.stderr
    assert "the packs could not be read: a stand-in failure" in run.stderr
    assert "== is the graph sound" not in run.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_a_build_that_stops_at_its_first_step_names_that_step(tmp_path):
    env = {**os.environ, "PYTHON": "false", "OGL_WORK_DIR": str(tmp_path / "work")}
    run = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
    assert run.returncode == 1
    assert 'build stopped in step "install" with exit code 1' in run.stderr


def test_the_build_script_passes_every_input_the_build_takes():
    """An input the build can read but the nightly build never passes is a table that never reaches the portal (#238).
    --retrieved-at is not a file of data. --model-drafts has no file yet: the first drafts come with issue #201, which
    adds the line to the script and takes the option out of the exceptions here (issue #256)."""
    import argparse
    import re

    from ogl_publish import __main__ as cli

    source = Path(cli.__file__).read_text("utf-8")
    options = set(re.findall(r'build\.add_argument\("(--[a-z-]+)"', source)) - {"--out", "--publish", "--retrieved-at", "--model-drafts"}
    assert "--rundskriv-comments" in options
    script = SCRIPT.read_text("utf-8")
    call = script[script.index("-m ogl_publish build"):]
    call = call[:call.index("--publish")]
    missing = sorted(option for option in options if option not in call)
    assert not missing, f"the build script does not pass {missing}"


def test_the_build_script_runs_the_nav_connector_before_the_build():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert script.index("-m nav_no guides") < script.index("ogl_publish build") < script.index('--nav-guides "$NAVDIR/nav_guides.jsonl"')
    assert script.index("-m nav_no statements") < script.index("ogl_publish build") < script.index('--nav-statements "$NAVDIR/nav_statements.jsonl"')
    assert "OGL_NAV_DIR" in script


def test_the_build_script_runs_the_helsedirektoratet_connector_before_the_build():
    script = SCRIPT.read_text("utf-8")
    connector = script.index("-m helsedirektoratet commentaries")
    assert connector < script.index("-m ogl_publish build")
    assert 'OGL_HELSEDIR_DIR' in script


def test_a_night_without_the_kommune_boundaries_still_publishes(tmp_path):
    """Kartverket's boundaries are a map beside the build (issue #160): with them the export gets the file, and without them it goes on."""
    script = (Path(__file__).parents[1] / "scripts" / "netlify_build.sh").read_text("utf-8")
    part = script[script.index('step "kommune boundaries'):script.index('step "plain files"')]
    run = 'set -euo pipefail\nstep() { :; }\n' + part + 'echo "ARGS" ${borders[@]+"${borders[@]}"}\n'
    env = {"PATH": os.environ["PATH"], "WORK": str(tmp_path), "PYTHON": "false"}
    without = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert without.returncode == 0 and without.stdout.splitlines()[-1] == "ARGS" and "could not be read" in without.stderr
    (tmp_path / "kartverket" / "kommunegrenser.json").write_text("{}", "utf-8")
    given = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert given.returncode == 0 and given.stdout.splitlines()[-1] == f"ARGS --kommune-borders {tmp_path}/kartverket/kommunegrenser.json"


def test_the_build_script_starts_udir_early_and_waits_for_it_before_the_build():
    """Twelve minutes of polite reading runs beside the rest; a failure must stop the build, not leave the documents out (#152)."""
    script = SCRIPT.read_text("utf-8")
    assert script.index("-m udir guidance") < script.index('step "Lovdata\'s packs"') < script.index('wait "$udir_pid"') < script.index("-m ogl_publish build")
    assert "OGL_UDIR_DIR" in script
