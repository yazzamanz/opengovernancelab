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
    # The publishers' documents are passed by a list the script fills with the files that are in the stored copy.
    assert '"${publishers[@]}"' in call
    call += " ".join(re.findall(r"publishers\+=\((--[a-z-]+) ", script))
    missing = sorted(option for option in options if option not in call)
    assert not missing, f"the build script does not pass {missing}"


def test_the_build_script_runs_the_helsedirektoratet_connector_before_the_build():
    script = SCRIPT.read_text("utf-8")
    connector = script.index("-m helsedirektoratet commentaries")
    assert connector < script.index("-m ogl_publish build")
    assert 'OGL_HELSEDIR_DIR' in script


RECORDING_PYTHON = """#!/usr/bin/env bash
# Stands in for Python: writes the files the steps before Lovtidend avd. II count, and stops at its connector after
# writing down how it was called.
if [ "$1" = "-m" ] && [ "$2" = "pip" ]; then exit 0; fi
case "$*" in
  *run_asserted.py*) mkdir -p "$4" && : > "$4/service_law_links_asserted.jsonl" ;;
  *"-m ogl_ontology.duties"*) out="${@: -1}"; mkdir -p "$out" && : > "$out/kommune_duty_sections.jsonl" ;;
  *"-m lovtidend origin"*) out="${@: -1}"; mkdir -p "$out" && : > "$out/law_origin.jsonl" ;;
  *"-m kor duties"*) out="${@: -1}"; mkdir -p "$out" && : > "$out/kor_duties.jsonl" ;;
  *"-m lovtidend in-force"*) out="${@: -1}"; mkdir -p "$out" && : > "$out/in_force_decrees.jsonl" ;;
  *"-m lovtidend changes"*) out="${@: -1}"; mkdir -p "$out" && : > "$out/law_changes.jsonl" ;;
  *"-m lovtidend local"*) echo "$*" > "$CALLS"; exit 3 ;;
esac
exit 0
"""


@pytest.mark.skipif(shutil.which("bash") is None or shutil.which("sha256sum") is None, reason="needs bash and sha256sum")
def test_the_build_script_reads_every_pack_of_lovtidend_avd_ii_it_holds(tmp_path):
    """Issue #276: the local regulations are read from the avd. II packs beside the avd. I ones, and nothing else."""
    python = tmp_path / "python"
    python.write_text(RECORDING_PYTHON, "utf-8")
    python.chmod(0o755)
    packs, cases, forms, lovtidend, work = (tmp_path / n for n in ("packs", "stortinget", "forms", "lovtidend", "work"))
    for folder in (packs, cases, forms, lovtidend):
        folder.mkdir()
    for pack in ("gjeldende-lover", "gjeldende-sentrale-forskrifter"):
        (packs / f"{pack}.tar.bz2").write_bytes(b"not a pack")
    (cases / "stortinget_law_cases_2026-2027.jsonl").write_text("", "utf-8")
    (forms / "oppgaveregisteret_forms.jsonl").write_text("{}\n", "utf-8")
    for pack in ("lovtidend-avd1-2001-2025", "lovtidend-avd1-2026", "lovtidend-avd2-2001-2025", "lovtidend-avd2-2026"):
        (lovtidend / f"{pack}.tar.bz2").write_bytes(b"not a pack")
    calls = tmp_path / "calls.txt"
    env = {**os.environ, "PYTHON": str(python), "OGL_WORK_DIR": str(work), "OGL_PACKS_DIR": str(packs), "OGL_STORTINGET_DIR": str(cases),
           "OGL_FORMS_DIR": str(forms), "OGL_LOVTIDEND_DIR": str(lovtidend), "CALLS": str(calls)}
    run = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
    assert run.returncode == 3, run.stderr
    assert 'build stopped in step "Norsk Lovtidend avd. II: local regulations" with exit code 3' in run.stderr
    call = calls.read_text("utf-8").split()
    assert call[:3] == ["-m", "lovtidend", "local"]
    assert [call[i + 1] for i, word in enumerate(call) if word == "--pack"] == [
        str(lovtidend / "lovtidend-avd2-2001-2025.tar.bz2"), str(lovtidend / "lovtidend-avd2-2026.tar.bz2")]
    assert call[call.index("--out") + 1] == str(work / "local-regulations")


def test_the_build_script_passes_the_local_regulations_the_connector_wrote():
    script = SCRIPT.read_text("utf-8")
    assert script.index("-m lovtidend local") < script.index("-m ogl_publish build")
    assert '--local-regulations "$WORK/local-regulations/local_regulations.jsonl"' in script


def test_the_build_script_reads_lovtidends_in_force_decrees_from_the_packs_it_has():
    """Issue #283: the same packs as for where each act came from, read before the build, and the file handed to it."""
    script = SCRIPT.read_text("utf-8")
    line = next(x for x in script.splitlines() if "-m lovtidend in-force" in x)
    assert '"${lovtidend_packs[@]}"' in line and '--out "$WORK/in-force"' in line
    assert script.index("lovtidend_packs+=") < script.index(line) < script.index("-m ogl_publish build")
    assert '--in-force-decrees "$WORK/in-force/in_force_decrees.jsonl"' in script
