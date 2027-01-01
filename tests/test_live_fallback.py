"""The build reads the live site at its Netlify address when the portal's own domain does not answer (issue #729).

The real step is cut out of the build script and run with a stand-in for curl, which answers only for the hosts it is
told to, and a stand-in for Python, which says what address the comparison was given and fails when nothing was fetched.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOMAIN, NETLIFY = "https://forvaltningstvilling.no", "https://main--forvaltningstvilling.netlify.app"

CURL = """#!/usr/bin/env bash
while [ $# -gt 1 ]; do if [ "$1" = "-o" ]; then out="$2"; shift; fi; shift; done
case " $ANSWERS " in *" ${1%/data/*} "*) echo '{}' > "$out"; exit 0 ;; esac
echo "curl: (6) Could not resolve host: ${1#https://}" >&2
exit 6
"""
PYTHON = """#!/usr/bin/env bash
echo "compared with $4"
test -f "$3/build.json"
"""


def run_step(tmp_path: Path, url: str, answers: str) -> subprocess.CompletedProcess:
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    step = script[script.index('LIVE="${OGL_LIVE_URL'):script.index("# A decision sheet whose cited")]
    for name, text in (("curl", CURL), ("python", PYTHON)):
        (tmp_path / name).write_text(text, "utf-8")
        (tmp_path / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "PYTHON": str(tmp_path / "python"),
           "WORK": str(tmp_path / "work"), "PACKS": str(tmp_path / "packs"), "build": "b0", "URL": url, "ANSWERS": answers}
    env.pop("OGL_LIVE_URL", None)
    return subprocess.run(["bash", "-euo", "pipefail", "-c", step + '\necho "goes on with $LIVE"'], env=env,
                          capture_output=True, text=True, timeout=60)


needs_bash = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


@needs_bash
def test_the_netlify_address_is_read_when_the_domain_does_not_answer(tmp_path):
    run = run_step(tmp_path, DOMAIN, NETLIFY)
    assert run.returncode == 0, run.stderr
    assert f"compared with {NETLIFY}" in run.stdout and f"goes on with {NETLIFY}" in run.stdout
    assert f"could not fetch {DOMAIN}/data/build.json (curl: (6)" in run.stderr


@needs_bash
def test_a_build_that_gives_up_says_which_addresses_failed_and_why_in_one_line(tmp_path):
    run = run_step(tmp_path, DOMAIN, "")
    assert run.returncode == 1 and "goes on" not in run.stdout
    last = run.stderr.strip().splitlines()[-1]
    assert last.startswith("the live site could not be read:")
    for address in (DOMAIN, NETLIFY):
        assert f"{address}/data/build.json (curl: (6) Could not resolve host: {address.removeprefix('https://')}" in last


@needs_bash
def test_another_site_is_never_compared_with_this_one(tmp_path):
    run = run_step(tmp_path, "https://example.netlify.app", NETLIFY)
    assert run.returncode == 1 and NETLIFY not in run.stdout + run.stderr


@needs_bash
def test_the_domain_is_read_when_it_answers(tmp_path):
    run = run_step(tmp_path, DOMAIN, f"{DOMAIN} {NETLIFY}")
    assert run.returncode == 0 and f"goes on with {DOMAIN}" in run.stdout and "could not" not in run.stderr
