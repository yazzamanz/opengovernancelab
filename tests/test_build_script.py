"""The build script says in which step it stopped, and shows the end of that step's log (issue #189).

The real script is run with a stand-in for Python that installs nothing and fails in the step that builds the law
graph, with packs and Stortinget's law cases already in place so that nothing is fetched.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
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
    packs, cases, lovtidend, work = tmp_path / "packs", tmp_path / "stortinget", tmp_path / "lovtidend", tmp_path / "work"
    for folder in (packs, cases, lovtidend):
        folder.mkdir()
    for pack in ("lovtidend-avd1-2026", "lovtidend-avd2-2026"):  # read before the law graph; nothing is fetched
        (lovtidend / f"{pack}.tar.bz2").write_bytes(b"not a pack")
    for pack in ("gjeldende-lover", "gjeldende-sentrale-forskrifter"):
        (packs / f"{pack}.tar.bz2").write_bytes(b"not a pack")
    (cases / "stortinget_law_cases_2026-2027.jsonl").write_text("", "utf-8")
    env = {**os.environ, "PYTHON": str(python), "OGL_WORK_DIR": str(work), "OGL_PACKS_DIR": str(packs),
           "OGL_STORTINGET_DIR": str(cases), "OGL_LOVTIDEND_DIR": str(lovtidend)}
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


# Inputs the build can read and the nightly build does not pass yet, each with what it waits for. A line goes when the script passes it.
NOT_PASSED_YET: dict[str, str] = {}


def test_the_build_script_passes_every_input_the_build_takes():
    """An input the build can read but the nightly build never passes is a table that never reaches the portal (#238).
    --retrieved-at is not a file of data. The drafts a model wrote are files of this repository; the next test holds them."""
    import argparse
    import re

    from ogl_publish import __main__ as cli

    source = Path(cli.__file__).read_text("utf-8")
    options = set(re.findall(r'build\.add_argument\("(--[a-z-]+)"', source)) - {"--out", "--publish", "--retrieved-at"}
    assert "--rundskriv-comments" in options
    script = SCRIPT.read_text("utf-8")
    call = script[script.index("-m ogl_publish build"):]
    call = call[:call.index("--publish")]
    assert '${links[@]+"${links[@]}"}' in call
    # The publishers' documents are passed by a list the script fills with the files that are in the stored copy.
    assert '"${publishers[@]}"' in call
    call += " ".join(re.findall(r"publishers\+=\((--[a-z-]+) ", script))
    call += " ".join(re.findall(r"links\+=\((--[a-z-]+) ", script))   # passed only when there is a stored check (issue #424)
    assert '${guides[@]+"${guides[@]}"}' in call
    call += " ".join(re.findall(r"guides\+=\((--[a-z-]+) ", script))   # passed only when a guide page could be read (issue #454)
    assert '${outlook[@]+"${outlook[@]}"}' in call
    call += " ".join(re.findall(r"outlook\+=\((--[a-z-]+) ", script))   # one for each source that could be read (issue #636)
    assert '${fact_words[@]+"${fact_words[@]}"}' in call
    call += " ".join(re.findall(r"fact_words=\((--[a-z-]+) ", script))   # passed when the file was made (issue #669)
    assert '${reference[@]+"${reference[@]}"}' in call
    call += " ".join(re.findall(r"reference=\((--[a-z-]+) ", script))   # passed when at least one of the three sites was read (issue #1120)
    assert '${ministries[@]+"${ministries[@]}"}' in call
    call += " ".join(re.findall(r"ministries\+=\((--[a-z-]+) ", script))   # each passed only when its source could be read (issue #634)
    assert '${previews[@]+"${previews[@]}"}' in call
    call += " ".join(re.findall(r"previews\+=\((--[a-z-]+) ", script))   # passed only when the forms' definitions could be read (issue #910)
    missing = sorted(option for option in options if option not in call)
    assert missing == sorted(NOT_PASSED_YET), f"the build script does not pass {missing}; waiting: {sorted(NOT_PASSED_YET)}"


def _draft_files() -> list[Path]:
    """Every file of drafts a model wrote that the repository holds: those named so, and all in core/publish/drafts."""
    core = SCRIPT.parents[1] / "core"
    return sorted({*core.rglob("*model_drafts.jsonl"), *(core / "publish" / "drafts").glob("*.jsonl")})


def test_every_file_of_drafts_in_the_repository_reaches_the_build(tmp_path):
    """The texts in one joined file, and the sections AI found (live by the owner's yes of 23 December 2026, PR #481) in a file of their own, as is what was read out of circulars."""
    import json

    script, root = SCRIPT.read_text("utf-8"), SCRIPT.parents[1]
    own = ["core/publish/drafts/duty_finds.jsonl", "core/publish/drafts/circular_requirements.jsonl", "core/publish/drafts/duty_services.jsonl", "core/publish/drafts/rule_faults.jsonl"]   # the last two by the owner's yes of 24 December (issue #641) and 25 December 2026 (issue #697)
    assert re.findall(r"^\s*--model-drafts (\S+)", script, re.M) == ['"$WORK/model_drafts.jsonl"', *own]
    (join,) = [line for line in script.splitlines() if line.endswith('> "$WORK/model_drafts.jsonl"')]
    subprocess.run(["bash", "-c", join], cwd=root, env={**os.environ, "WORK": str(tmp_path)}, check=True)
    joined = [json.loads(line) for line in (tmp_path / "model_drafts.jsonl").read_text("utf-8").splitlines()]
    files = [f for f in _draft_files() if f not in [root / name for name in own]]
    assert len(files) == len(_draft_files()) - len(own)
    assert len(files) >= 2 and sorted(d["id"] for d in joined) == sorted(json.loads(line)["id"] for f in files for line in f.read_text("utf-8").splitlines())
    assert {"description", "decision_sheet", "kommune_brief", "service_type", "service_type_description", "service_type_catalogue_service", "section_service_tie", "service_count_tie"} <= {d["kind"] for d in joined}


def test_the_build_script_looks_up_the_service_types_from_the_file_of_drafts():
    """Issue #495: the list of services is a model's draft, so the step that looks up its sections is given it by the option, and nothing else reads it."""
    script = SCRIPT.read_text("utf-8")
    (line,) = [x for x in script.splitlines() if "-m ogl_ontology.services" in x]
    assert "--model-drafts core/publish/drafts/service_types.jsonl" in line


def test_the_build_script_runs_the_helsedirektoratet_connector_before_the_build():
    script = SCRIPT.read_text("utf-8")
    connector = script.index("-m helsedirektoratet commentaries")
    assert connector < script.index("-m ogl_publish build")
    assert 'OGL_HELSEDIR_DIR' in script


def test_the_build_script_reads_regelide_at_a_pinned_commit_before_the_build():
    """Issue #209: one file at a full commit id, so a newer catalogue comes in only by a reviewed change; rdflib reads it."""
    import re

    script = SCRIPT.read_text("utf-8")
    connector = script.index("-m public_services regelide")
    assert connector < script.index("-m ogl_publish build")
    assert re.search(r"^REGELIDE_COMMIT=[0-9a-f]{40}$", script, re.M)
    assert re.search(r"^REGELIDE_KOMMUNE_COMMIT=[0-9a-f]{40}$", script, re.M) and '--commit "$REGELIDE_KOMMUNE_COMMIT"' in script   # issue #866
    assert '--commit "$REGELIDE_COMMIT"' in script and "OGL_REGELIDE_DIR" in script
    assert '-e ".[conformance]"' in script   # rdflib and pyshacl, which the connector needs for JSON-LD and the SHACL gate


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


# --- the sources are asked beside the rest (issue #432) -------------------------------------------------------------------

ASKED = ("stortinget hearings", "stortinget law-cases", "oppgaveregisteret forms", "kor duties", "public_services fdk", "ssb_pxweb population",
         "ssb_pxweb service-users", "ssb_pxweb accounts", "ssb_pxweb function-totals", "ssb_pxweb duty-indicators", "helsedirektoratet commentaries",
         "public_services regelide", "public_services regelide-kommune")

# Stands in for Python and curl: writes down when each command starts and ends. A connector takes a fifth of a second. The one
# named by FAILS ends with exit code 2 at once. The build itself ends the script, so nothing after it is run.
RECORDING_PYTHON = """#!/usr/bin/env bash
if [ "$1" = "-c" ]; then echo "2025-2026 2026-2027"; exit 0; fi
if [ "$1" = "scripts/step_store.py" ]; then echo "run x" >> "$WORK/store-tally"; while [ "$1" != "--" ]; do shift; done; shift; fi  # the step it is asked to run
if [ "$1" = "-m" ]; then what="$2 $3"; else what="$(basename "$1")"; fi
echo "start $what" >> "$CALLS"
if [ "$what" = "build_corpus_graph.py" ]; then sleep "${GRAPH_TAKES:-0.1}"; if [ "$what" = "$FAILS" ]; then exit 2; fi; fi
if [ "$what" = "ogl_publish build" ]; then echo "$*" > "$CALLS.build"; fi
case "$2" in
  stortinget|regjeringen|oppgaveregisteret|kor|public_services|ssb_pxweb|helsedirektoratet|kommune_outlook|dfo_statsregnskap|altinn_resources|reference_series)
    if [ "$what" = "$FAILS" ]; then echo "a stand-in failure of $what"; exit 2; fi
    sleep "${SOURCE_TAKES:-0.2}" ;;
  ogl_publish) exit 7 ;;
esac
while [ $# -gt 0 ]; do if [ "$1" = "--out" ]; then out="$2"; fi; shift; done
case "$what" in
  "stortinget hearings") echo "{}" > "$out/stortinget_hearing_list_2026-2027.jsonl" ;;
  "regjeringen consultation-feed") echo "{}" > "$out/consultation_feed.jsonl" ;;
  "dfo_statsregnskap appropriations") echo "{}" > "$out/state_budget_lines.jsonl" ;;
  "stortinget session") echo "{}" > "$out/stortinget_decisions_2026-2027.jsonl" ;;
  "stortinget audits") echo "{}" > "$out/storting_audits.jsonl" ;;
  "ssb_pxweb state-services") echo "{}" > "$out/ssb_state_services.jsonl" ;;
  "stortinget law-cases") echo "{}" > "$out/stortinget_law_cases_2026-2027.jsonl" ;;
  "oppgaveregisteret forms") echo "{}" > "$out/oppgaveregisteret_forms.jsonl" ;;
  "kor duties") echo "{}" > "$out/kor_duties.jsonl" ;;
  "altinn_resources forms") echo "{}" > "$out/altinn_forms.jsonl" ;;
  "public_services fdk") echo "{}" > "$out/fdk_services.jsonl" ;;
  "public_services regelide-kommune") echo "{}" | tee "$out/regelide_kommune.manifest.json" "$out/regelide_kommune_services.jsonl" > "$out/regelide_kommune_forms.jsonl" ;;
  "public_services regelide") echo "{}" | tee "$out/regelide_services.manifest.json" "$out/regelide_services.jsonl" > "$out/regelide_legal_links.jsonl" ;;
  "ogl_ontology.duties "*) mkdir -p "$out"; echo "{}" > "$out/kommune_duty_sections.jsonl" ;;
  "helsedirektoratet commentaries") echo "{}" > "$out/helsedirektoratet_commentaries.jsonl" ;;
  "helsedirektoratet guides") echo "{}" > "$out/helsedirektoratet_guides.jsonl" ;;
  "kommune_outlook all") mkdir -p "$out"; echo "{}" > "$out/outlook_dsb.json"; echo "[outlook] dsb: read" ;;
  "reference_series read") echo "{}" > "$out/reference_series.jsonl"; echo "[reference] nve: 10 series" ;;
  "lovtidend origin") echo "{}" > "$out/law_origin.jsonl" ;;
  "lovtidend changes") echo "{}" > "$out/law_changes.jsonl" ;;
  "lovtidend repeals") echo "{}" > "$out/repeals.jsonl" ;;
  "lovtidend local") echo "{}" > "$out/local_regulations.jsonl" ;;
  "ogl_ontology.services "*) echo "{}" > "$out/service_types.jsonl" ;;
  "fact_words.py") if [ "$what" = "$FAILS" ]; then exit 1; fi; echo "{}" > "$out"; echo "[words] 1 places" ;;
  "run_asserted.py") echo "{}" | tee "$WORK/form-links/service_law_links_asserted.jsonl" > "$WORK/kor-links/service_law_links_asserted.jsonl" ;;
  "run_kommune_costs.py") echo "{}" | tee "$out/group_links.jsonl" > "$out/kommune_service_costs.jsonl" ;;
esac
echo "end $what" >> "$CALLS"
"""


def _recorded(tmp_path, fails: str = "", packs: bool = True, python_code: str | None = None,
              laws_announced: tuple[str, ...] = ("lovtidend-avd1-2026", "lovtidend-avd2-2026"), **more: str) -> tuple[subprocess.CompletedProcess, list[str]]:
    tmp_path.mkdir(exist_ok=True)
    python, calls = tmp_path / "python", tmp_path / "calls"
    python.write_text(python_code or RECORDING_PYTHON, "utf-8")
    python.chmod(0o755)
    folders = {name: tmp_path / name for name in ("packs", "lovtidend", "publishers")}
    for folder in folders.values():
        folder.mkdir(exist_ok=True)
    for pack in ("gjeldende-lover", "gjeldende-sentrale-forskrifter") if packs else ():
        (folders["packs"] / f"{pack}.tar.bz2").write_bytes(b"not a pack")
    for pack in laws_announced:   # avd. I and avd. II are both there, so that nothing is fetched
        (folders["lovtidend"] / f"{pack}.tar.bz2").write_bytes(b"not a pack")
    clean = {k: v for k, v in os.environ.items() if not k.startswith("OGL_")}
    env = {**clean, "PYTHON": str(python), "WORK": str(tmp_path / "work"), "OGL_WORK_DIR": str(tmp_path / "work"), "CALLS": str(calls), "FAILS": fails, **more,
           **{f"OGL_{name.upper()}_DIR": str(folder) for name, folder in folders.items()}}
    # No dist/ of this checkout is touched: the script is run from a folder of its own.
    place = tmp_path / "checkout" / "scripts"
    place.mkdir(parents=True, exist_ok=True)
    shutil.copy(SCRIPT, place)
    for drafts in _draft_files():  # the script joins them; a checkout has them
        copy = place.parent / drafts.relative_to(SCRIPT.parents[1])
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(drafts, copy)
    run = subprocess.run(["bash", str(place / SCRIPT.name)], env=env, capture_output=True, text=True, timeout=60)
    return run, calls.read_text("utf-8").splitlines()


needs_bash = pytest.mark.skipif(shutil.which("bash") is None or shutil.which("sha256sum") is None, reason="needs bash and sha256sum")


@needs_bash
def test_the_sources_are_asked_while_the_law_graph_is_made_and_all_are_there_before_the_build(tmp_path):
    run, calls = _recorded(tmp_path)
    assert run.returncode == 7, run.stderr  # it came as far as the build
    graph = calls.index("start build_corpus_graph.py")
    for first in ("stortinget law-cases", "oppgaveregisteret forms", "ssb_pxweb population", "helsedirektoratet commentaries"):
        assert calls.index(f"start {first}") < calls.index(f"end {first}") and calls.index(f"end {first}") > graph, first
    build = calls.index("start ogl_publish build")
    for what in ASKED:
        assert f"end {what}" in calls[:build], what
    # Each input is there before the step that reads it.
    assert calls.index("end kor duties") < calls.index("start run_asserted.py")
    assert calls.index("end ssb_pxweb duty-indicators") < calls.index("start run_kommune_groups.py")


@needs_bash
def test_no_publisher_is_asked_for_two_things_at_once(tmp_path):
    _, calls = _recorded(tmp_path)
    # KOR reads its licence in Felles datakatalog, and Oppgaveregisteret and KOR are both Brønnøysundregistrene's.
    for group in (("dfo_statsregnskap",), ("oppgaveregisteret", "kor", "public_services"), ("ssb_pxweb",), ("stortinget",), ("regjeringen",), ("helsedirektoratet",)):
        open_now = 0
        for call in calls:
            when, what = call.split(" ", 1)
            if what.split()[0] in group:
                open_now += 1 if when == "start" else -1
                assert open_now in (0, 1), call


@needs_bash
@pytest.mark.parametrize("what", ASKED)
def test_a_source_that_cannot_be_read_stops_the_script_before_the_build(tmp_path, what):
    run, calls = _recorded(tmp_path, fails=what)
    assert run.returncode == 1
    assert "could not be read" in run.stderr and f"a stand-in failure of {what}" in run.stderr
    assert "start ogl_publish build" not in calls


NAMED = {"stortinget": "Stortinget", "oppgaveregisteret": "Oppgaveregisteret", "kor": "Kommunalt rapporteringsregister (KOR)", "public_services": "Felles datakatalog",
         "public_services regelide": "Regel-IDE's service catalogue", "public_services regelide-kommune": "Regel-IDE's list of kommune services", "ssb_pxweb": "SSB", "helsedirektoratet": "Helsedirektoratet"}


@needs_bash
@pytest.mark.parametrize("what", ASKED)
def test_a_dead_source_stops_the_build_at_the_next_step_and_the_last_line_names_it(tmp_path, what):
    run, calls = _recorded(tmp_path, fails=what, GRAPH_TAKES="2")
    assert run.returncode == 1
    last = run.stderr.splitlines()[-1]
    assert re.match(r'build stopped: step "[^"]+", exit code 1, most memory used .+; because of a source: ', last)
    assert last.endswith(f": {NAMED.get(what) or NAMED[what.split()[0]]} could not be read, or its answer did not pass the checks")
    assert f"a stand-in failure of {what}" in run.stderr  # what the connector said itself
    assert "start check_graph.py" not in calls  # nothing more is made for a build that cannot be


@needs_bash
def test_every_pack_of_local_regulations_is_read_and_handed_to_the_build(tmp_path):
    """Issue #276: the closed years and this year's pack go to the connector together, and its file and Regel-IDE's list go to the build."""
    folder = tmp_path / "lovtidend"
    folder.mkdir()
    (folder / "lovtidend-avd2-2001-2025.tar.bz2").write_bytes(b"not a pack")
    noted = RECORDING_PYTHON.replace('echo "start $what" >> "$CALLS"', 'echo "start $what" >> "$CALLS"; if [ "$what" = "lovtidend local" ]; then echo "$*" > "$CALLS.local"; fi')
    run, calls = _recorded(tmp_path, python_code=noted)
    assert run.returncode == 7 and calls.index("end lovtidend local") < calls.index("start ogl_publish build")   # the stand-in ends the script at the build
    asked = (tmp_path / "calls.local").read_text("utf-8")
    assert re.findall(r"--pack \S+/(\S+)", asked) == ["lovtidend-avd2-2001-2025.tar.bz2", "lovtidend-avd2-2026.tar.bz2"]
    build = (tmp_path / "calls.build").read_text("utf-8")
    assert "/local-regulations/local_regulations.jsonl" in build and "--regelide-kommune " in build


@needs_bash
def test_a_pack_that_cannot_be_fetched_is_named_in_the_last_line(tmp_path):
    curl = tmp_path / "bin" / "curl"
    curl.parent.mkdir()
    curl.write_text("#!/bin/sh\nexit 22\n", "utf-8")
    curl.chmod(0o755)
    run, _ = _recorded(tmp_path, packs=False, PATH=f"{curl.parent}{os.pathsep}{os.environ['PATH']}")
    assert run.returncode == 22
    assert "Lovdata's pack gjeldende-lover could not be read" in run.stderr.splitlines()[-1]


@needs_bash
def test_a_build_that_stops_for_another_reason_blames_no_source(tmp_path):
    run, calls = _recorded(tmp_path, fails="build_corpus_graph.py", SOURCE_TAKES="20")  # the sources are still being asked, and are ended with the build
    assert run.returncode == 2 and "start stortinget hearings" in calls and "end stortinget hearings" not in calls
    assert run.stderr.splitlines()[-1].startswith('build stopped: step "law graph", exit code 2, most memory used ') and "because of a source" not in run.stderr


@needs_bash
def test_the_definitions_of_forms_are_read_when_both_lists_are_there_and_never_stop_the_build(tmp_path):
    """Issue #910: without them the catalogue of solutions says that the previews were not fetched."""
    run, calls = _recorded(tmp_path / "read")
    given = (tmp_path / "read" / "calls.build").read_text("utf-8")
    assert run.returncode == 7 and "--form-definitions " in given and "altinn_forms.jsonl" in given and "[previews]" not in run.stdout, run.stderr
    start = calls.index("start altinn_resources forms")
    assert max(calls.index("end public_services fdk"), calls.index("end oppgaveregisteret forms")) < start < calls.index("end altinn_resources forms") < calls.index("start ogl_publish build")
    run, _ = _recorded(tmp_path / "failed", fails="altinn_resources forms")
    assert run.returncode == 7, run.stderr
    assert "--form-definitions" not in (tmp_path / "failed" / "calls.build").read_text("utf-8") and "[previews] the forms' definitions could not be read" in run.stdout


MINISTRY_SOURCES = {"dfo_statsregnskap appropriations": ("state-budget", ("--state-budget", "--storting-budget")), "stortinget session": ("storting-budget", ("--storting-budget",)),
                    "stortinget audits": ("storting-audits", ("--storting-audits",)), "ssb_pxweb state-services": ("state-services", ("--state-services",))}


@needs_bash
@pytest.mark.parametrize("what", ["", *MINISTRY_SOURCES])
def test_a_night_when_a_source_of_the_ministries_pages_fails_goes_on_without_that_part_and_says_so(tmp_path, what):
    """What the page then says is held by test_ministry.py: that the part was not fetched, with the way to the source (issue #634)."""
    run, calls = _recorded(tmp_path, fails=what)
    assert run.returncode == 7 and "start ogl_publish build" in calls, run.stderr
    name, left_out = MINISTRY_SOURCES.get(what, ("", ()))
    call = (tmp_path / "calls.build").read_text("utf-8")
    options = {o for _, some in MINISTRY_SOURCES.values() for o in some}
    assert {o for o in options if o + " " in call} == options - set(left_out)
    assert ("could not be read: the ministries' pages say" in run.stderr) is bool(what) and (not what or f"[ministries] {name} could not be read" in run.stderr)


@needs_bash
def test_a_night_without_the_feed_of_the_ministries_goes_on_with_an_empty_file_and_says_so(tmp_path):
    """The one source the build can do without: regjeringen.no may refuse, and the page then says that it could not be read (issue #121)."""
    run, calls = _recorded(tmp_path, fails="regjeringen consultation-feed")
    assert run.returncode == 7 and "start ogl_publish build" in calls, run.stderr
    assert "page goes out without the ministries' consultations" in run.stderr and "a stand-in failure of regjeringen" in run.stderr
    assert (tmp_path / "work" / "hearings" / "consultation_feed.jsonl").read_text("utf-8") == ""


@needs_bash
def test_the_newest_list_a_person_saved_is_used_and_the_feed_is_then_not_asked_for(tmp_path):
    lists = tmp_path / "lists"
    lists.mkdir()
    for day in ("2026-12-25", "2027-01-20"):
        (lists / f"{day}.csv").write_text(day, "utf-8")
    stand_in = RECORDING_PYTHON.replace('case "$what" in\n', 'case "$what" in\n  "regjeringen saved-list") echo "$given" > "$out/consultation_list.jsonl" ;;\n')
    stand_in = stand_in.replace("while [ $# -gt 0 ]; do if", 'given="$4 $6"\nwhile [ $# -gt 0 ]; do if')
    run, calls = _recorded(tmp_path, python_code=stand_in, OGL_MINISTRY_LISTS_DIR=str(lists))
    assert run.returncode == 7 and "start regjeringen consultation-feed" not in calls, run.stderr
    assert (tmp_path / "work" / "hearings" / "consultation_feed.jsonl").read_text("utf-8") == f"{lists}/2027-01-20.csv 2027-01-20\n"


@needs_bash
@pytest.mark.parametrize("whole, used", [(True, "today"), (False, "2026-12-25")])
def test_a_list_the_site_gives_goes_before_the_saved_one_unless_it_cannot_be_read(tmp_path, whole, used):
    lists = tmp_path / "lists"
    lists.mkdir()
    (lists / "2026-12-25.csv").write_text("saved", "utf-8")
    refuse = "" if whole else 'if [[ "$given" == *ministry-list* ]]; then exit 2; fi; '
    stand_in = RECORDING_PYTHON.replace('case "$what" in\n', 'case "$what" in\n  "regjeringen fetch-list") mkdir -p "$out"; echo x > "$out/2027-02-01.csv" ;;\n'
                                        f'  "regjeringen saved-list") {refuse}echo "$given" > "$out/consultation_list.jsonl" ;;\n')
    stand_in = stand_in.replace("while [ $# -gt 0 ]; do if", 'given="$4 $6"\nwhile [ $# -gt 0 ]; do if')
    run, _ = _recorded(tmp_path, python_code=stand_in, OGL_MINISTRY_LISTS_DIR=str(lists))
    assert run.returncode == 7, run.stderr
    assert (tmp_path / "work" / "hearings" / "consultation_feed.jsonl").read_text("utf-8").strip().endswith("2027-02-01" if used == "today" else used)


@needs_bash
def test_a_saved_list_that_cannot_be_read_leaves_the_feed_to_be_asked_for(tmp_path):
    (tmp_path / "2026-12-25.csv").write_text("not the list", "utf-8")
    run, calls = _recorded(tmp_path, fails="regjeringen saved-list", OGL_MINISTRY_LISTS_DIR=str(tmp_path))
    assert run.returncode == 7 and "end regjeringen consultation-feed" in calls, run.stderr


@needs_bash
def test_a_guide_page_that_cannot_be_read_does_not_stop_the_build_and_the_log_says_so(tmp_path):
    """Issue #454: Helsedirektoratet's guides stand where the build has a text of its own to fall back on."""
    run, calls = _recorded(tmp_path / "read")
    given = (tmp_path / "read" / "calls.build").read_text("utf-8")
    assert run.returncode == 7 and "--service-guides " in given and "helsedirektoratet_guides.jsonl" in given and "[guides]" not in run.stdout
    assert calls.index("end helsedirektoratet commentaries") < calls.index("start helsedirektoratet guides") < calls.index("end helsedirektoratet guides") < calls.index("start ogl_publish build")
    run, calls = _recorded(tmp_path / "failed", fails="helsedirektoratet guides")
    assert run.returncode == 7, run.stderr   # it came as far as the build, with the comments and without the guides
    given = (tmp_path / "failed" / "calls.build").read_text("utf-8")
    assert "--service-guides" not in given and "--rundskriv-comments" in given and "[guides] not every page" in run.stdout
    assert "because of a source" not in run.stderr and "start check_graph.py" in calls   # no source is blamed, and no step stops for it


@needs_bash
def test_the_sources_words_go_to_the_build_and_a_night_without_them_goes_on(tmp_path):
    """Issue #669: a source that does not answer stops nothing. The facts then say on the page that their words are missing."""
    run, _ = _recorded(tmp_path / "read")
    assert run.returncode == 7 and "--fact-words " in (tmp_path / "read" / "calls.build").read_text("utf-8") and "[words] 1 places" in run.stdout
    run, _ = _recorded(tmp_path / "failed", fails="fact_words.py")
    assert run.returncode == 7, run.stderr
    assert "--fact-words" not in (tmp_path / "failed" / "calls.build").read_text("utf-8") and "[words] not every source gave its words" in run.stdout


@needs_bash
def test_a_night_without_the_reference_series_goes_on_and_the_log_says_so(tmp_path):
    """Issue #1120."""
    run, _ = _recorded(tmp_path / "read")
    assert run.returncode == 7 and "--reference-series " in (tmp_path / "read" / "calls.build").read_text("utf-8") and "[reference] nve: 10 series" in run.stdout
    run, _ = _recorded(tmp_path / "failed", fails="reference_series read")
    assert run.returncode == 7, run.stderr
    assert "--reference-series" not in (tmp_path / "failed" / "calls.build").read_text("utf-8") and "[reference] none of the three sites could be read" in run.stdout


@needs_bash
def test_a_night_without_the_kommunes_outlook_goes_on_and_the_log_says_so(tmp_path):
    """Issue #636: what other publishers say of a kommune is a part of its page, and the page stands without it."""
    run, _ = _recorded(tmp_path / "read")
    assert run.returncode == 7 and "--kommune-outlook " in (tmp_path / "read" / "calls.build").read_text("utf-8") and "[outlook] dsb: read" in run.stdout
    run, _ = _recorded(tmp_path / "failed", fails="kommune_outlook all")
    assert run.returncode == 7, run.stderr
    assert "--kommune-outlook" not in (tmp_path / "failed" / "calls.build").read_text("utf-8") and "[outlook] not every source could be read" in run.stdout
    assert "because of a source" not in run.stderr


@needs_bash
@pytest.mark.parametrize("files, said", [
    ({"memory.peak": "3221225472", "memory.max": "8589934592", "memory.events": "low 0\noom 2\noom_kill 1\n"}, "most memory used 3072 MB (limit 8192 MB), processes ended for lack of memory: 1"),
    ({"memory.peak": "1048576", "memory.max": "max", "memory.events": "oom_kill 0\n"}, "most memory used 1 MB (no limit known), processes ended for lack of memory: 0"),
    ({"memory/memory.max_usage_in_bytes": "2097152", "memory/memory.limit_in_bytes": "4194304", "memory/memory.oom_control": "under_oom 0\noom_kill 3\n"},
     "most memory used 2 MB (limit 4 MB), processes ended for lack of memory: 3"),
    ({"memory/memory.max_usage_in_bytes": "2097152", "memory/memory.limit_in_bytes": "9223372036854771712"},
     "most memory used 2 MB (no limit known), processes ended for lack of memory: not known"),
    ({}, "most memory used not known (no limit known), processes ended for lack of memory: not known"),
])
def test_the_last_line_says_what_the_container_says_of_its_memory(tmp_path, files, said):
    group = tmp_path / "group"
    for name, text in files.items():
        (group / name).parent.mkdir(parents=True, exist_ok=True)
        (group / name).write_text(text + "\n", "utf-8")
    run, _ = _recorded(tmp_path, fails="build_corpus_graph.py", OGL_CGROUP_DIR=str(group))
    assert run.stderr.splitlines()[-1] == f'build stopped: step "law graph", exit code 2, {said}'


@needs_bash
@pytest.mark.parametrize("store", [True, False])
def test_helsedirektoratets_comments_of_an_earlier_build_are_kept_only_with_a_store(tmp_path, store):
    script = SCRIPT.read_text("utf-8")
    start = script.index("ask_helsedirektoratet() {")
    lines = 'from_source() { shift; echo "$@"; }\n' + script[start:script.index("\n}\n", start) + 3] + "ask_helsedirektoratet"
    run = subprocess.run(["bash", "-euo", "pipefail", "-c", lines], capture_output=True, text=True, check=True, cwd=tmp_path,
                         env={**os.environ, "PYTHON": "echo", "HDDIR": str(tmp_path), "WORK": str(tmp_path), "STORE": "/kept" if store else ""})
    asked = run.stdout.splitlines()[0]
    assert "helsedirektoratet commentaries" in asked and ("--last-good /kept/helsedirektoratet" in asked) is store


@needs_bash
def test_a_second_run_in_the_same_work_folder_does_not_show_what_the_first_ones_requests_said(tmp_path):
    _recorded(tmp_path)
    for job, line in (("stortinget", "[store] stortinget: asked, nothing is kept"), ("helsedirektoratet", "[comments] from the first run")):
        with (tmp_path / "work" / f"{job}.log").open("a", encoding="utf-8") as log:
            log.write(line + "\n")
    (tmp_path / "calls").unlink()
    run, calls = _recorded(tmp_path)
    assert run.returncode == 7 and "start stortinget law-cases" not in calls  # its files are there from the first run
    assert "[store] stortinget:" not in run.stdout and "[comments]" not in run.stdout


@needs_bash
@pytest.mark.parametrize("sent, code", [(signal.SIGTERM, 143), (signal.SIGHUP, 129)])
def test_a_build_that_is_ended_from_outside_still_writes_its_last_line(tmp_path, monkeypatch, sent, code):
    def end_it(command, env, timeout, **_):
        # Bash cannot trap a signal that was ignored when it started, and under nohup SIGHUP is: the script is started as Netlify would.
        script = subprocess.Popen(command, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                                  preexec_fn=lambda: signal.signal(sent, signal.SIG_DFL))
        calls = Path(env["CALLS"])
        for _ in range(200):
            if calls.exists() and "start build_corpus_graph.py" in calls.read_text("utf-8"):
                break
            time.sleep(0.05)
        else:
            os.killpg(script.pid, signal.SIGKILL)
            pytest.fail("the script did not come to the law graph in 10 seconds")
        os.killpg(script.pid, sent)
        out, err = script.communicate(timeout=timeout)
        return subprocess.CompletedProcess(command, script.returncode, out, err)
    monkeypatch.setattr(subprocess, "run", end_it)
    run, _ = _recorded(tmp_path, GRAPH_TAKES="30")
    assert run.returncode == code
    # Another shell in the group can write its own "Hangup ..." job note after the build's line, so the line is one of the last five (#1066).
    last = run.stderr.splitlines()[-5:]
    assert any(line.startswith(f'build stopped: step "law graph", exit code {code}, most memory used ') for line in last), last


@needs_bash
@pytest.mark.parametrize("sent, code", [(signal.SIGTERM, 143), (signal.SIGHUP, 129)])
def test_the_last_line_is_written_also_when_the_signal_comes_while_the_script_is_stopping(tmp_path, sent, code):
    """Issue #1130: the command that runs is ended first, and the script's own signal comes 0 to 20 ms later, while its handler writes. The script's own
    lines are run, with a command that waits in place of the build. Before the fix about one in six of these said nothing of where it stopped."""
    script = SCRIPT.read_text("utf-8")
    start, step, end = (script.index(words) for words in ("memory() {", 'STEP="start"', f"trap 'ended {code}' {sent.name[3:]}\n"))
    handlers = script[start:script.index('rm -f "$WORK/failed-source"', start)] + script[step:script.index("\n", end)]
    lines = f'set -euo pipefail\n{handlers}\nSTEP="law graph"\nsleep 30 &\necho ready\nsleep 30\n'

    def said(n: int) -> tuple[int, str]:
        place = tmp_path / str(n)
        place.mkdir()
        run = subprocess.Popen(["bash", "-c", lines], env={**os.environ, "WORK": str(place)}, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                               preexec_fn=lambda: signal.signal(sent, signal.SIG_DFL))
        try:
            run.stdout.readline()
            time.sleep(0.02)   # the command it waits for has started
            for child in subprocess.run(["pgrep", "-P", str(run.pid)], capture_output=True, text=True).stdout.split():
                os.kill(int(child), sent)
            time.sleep(n % 40 * 0.0005)
            if run.poll() is None:
                os.kill(run.pid, sent)
            return n, run.communicate(timeout=30)[1]
        finally:
            if run.poll() is None:
                os.killpg(run.pid, signal.SIGKILL)

    with ThreadPoolExecutor(8) as several:
        silent = [n for n, err in several.map(said, range(400)) if f'build stopped: step "law graph", exit code {code}, most memory used ' not in err]
    assert silent == []


@needs_bash
def test_nothing_the_shell_says_later_comes_after_the_last_line(tmp_path):
    """Issue #930: bash reports a killed command when it gets to it, which can be after the script's last line. When it
    does depends on timing, so here a line is written to stderr right after the script's own handler, as the shell would."""
    script = SCRIPT.read_text("utf-8")
    start = script.index("stopped() {")
    handler = script[start:script.index("\n}\n", start) + 3]
    lines = f"memory() {{ echo 'memory said'; }}\n{handler}STEP='law graph'\nfalse || {{ stopped || true; echo 'Hangup  a late report' >&2; }}"
    run = subprocess.run(["bash", "-euo", "pipefail", "-c", lines], capture_output=True, text=True, timeout=60, env={**os.environ, "WORK": str(tmp_path)})
    assert run.returncode == 0, run.stderr
    assert run.stderr.splitlines()[-1] == 'build stopped: step "law graph", exit code 1, memory said'


@needs_bash
def test_the_last_line_has_the_connectors_own_words_of_what_was_wrong(tmp_path):
    fake = RECORDING_PYTHON.replace('echo "a stand-in failure of $what"; exit 2', 'echo "error: SSB table 12364: HTTP 400 from https://data.ssb.no/x"; exit 2')
    assert fake != RECORDING_PYTHON
    run, _ = _recorded(tmp_path, fails="ssb_pxweb accounts", python_code=fake)
    assert run.stderr.splitlines()[-1].endswith("SSB could not be read, or its answer did not pass the checks (SSB table 12364: HTTP 400 from https://data.ssb.no/x)")


# --- the local regulations (issue #276) -----------------------------------------------------------------------------------


@needs_bash
def test_the_build_script_reads_every_pack_of_lovtidend_avd_ii_it_holds_and_hands_the_file_to_the_build(tmp_path):
    """The avd. II packs and no avd. I pack go to the connector, and what it wrote goes to the build."""
    stand_in = RECORDING_PYTHON.replace('if [ "$what" = "ogl_publish build" ]', 'if [ "$what" = "lovtidend local" ]; then echo "$*" > "$CALLS.local"; fi\nif [ "$what" = "ogl_publish build" ]')
    run, calls = _recorded(tmp_path, python_code=stand_in)
    assert run.returncode == 7, run.stderr
    call = (tmp_path / "calls.local").read_text("utf-8").split()
    assert [call[i + 1] for i, word in enumerate(call) if word == "--pack"] == [str(tmp_path / "lovtidend" / "lovtidend-avd2-2026.tar.bz2")]
    out = call[call.index("--out") + 1]
    assert calls.index("end lovtidend local") < calls.index("start ogl_publish build")
    assert f"--local-regulations {out}/local_regulations.jsonl" in (tmp_path / "calls.build").read_text("utf-8")


@needs_bash
def test_a_pack_of_lovtidend_avd_ii_that_cannot_be_fetched_is_named_in_the_last_line(tmp_path):
    """The packs are asked from api.lovdata.no only. A stand-in for curl gives Lovdata's list and refuses the pack."""
    curl = tmp_path / "bin" / "curl"
    curl.parent.mkdir()
    curl.write_text('#!/bin/sh\necho "$*" >> "$CALLS.curl"\ncase "$*" in\n  */publicData/list) while [ "$1" != "-o" ]; do shift; done\n'
                    "    echo '[{\"filename\": \"lovtidend-avd2-2026.tar.bz2\"}]' > \"$2\" ;;\n  *) exit 22 ;;\nesac\n", "utf-8")
    curl.chmod(0o755)
    stand_in = RECORDING_PYTHON.replace('if [ "$1" = "-c" ]; then', f'if [ "$1" = "-c" ] && [ -n "$3" ]; then exec {sys.executable} "$@"; fi\nif [ "$1" = "-c" ]; then')
    run, _ = _recorded(tmp_path, python_code=stand_in, laws_announced=("lovtidend-avd1-2026",), PATH=f"{curl.parent}{os.pathsep}{os.environ['PATH']}")
    assert run.returncode == 22, run.stderr
    assert "Lovdata's pack lovtidend-avd2-2026.tar.bz2 could not be read" in run.stderr.splitlines()[-1]
    asked = (tmp_path / "calls.curl").read_text("utf-8")
    assert "https://api.lovdata.no/v1/publicData/get/lovtidend-avd2-2026.tar.bz2" in asked and "https://lovdata.no" not in asked


# What is made beside the law graph (issue #900): each stand-in's name, and what the last lines say when it fails.
BESIDE = {"run_asserted.py": "The legal bases of the forms and of the duties in KOR", "lovtidend repeals": "Norsk Lovtidend", "lovtidend origin": "Norsk Lovtidend",
          "lovtidend changes": "Norsk Lovtidend", "lovtidend in-force": "Norsk Lovtidend", "lovtidend local": "Norsk Lovtidend"}
FAILS_BESIDE = RECORDING_PYTHON.replace('case "$2" in', 'if [ "$what" = "$FAILS" ]; then echo "a stand-in failure of $what"; exit 2; fi\ncase "$2" in', 1)


@needs_bash
def test_what_needs_no_graph_is_made_beside_the_steps_that_do_and_is_there_before_the_build(tmp_path):
    slow = RECORDING_PYTHON.replace('case "$2" in', 'case "$2" in\n  lovtidend|lexifina|kartverket) sleep 0.2 ;;\n  *) ;;\nesac\nif [ "$what" = "check_graph.py" ]; then sleep 0.5; fi\ncase "$2" in', 1)
    run, calls = _recorded(tmp_path, python_code=slow, GRAPH_TAKES="2")
    assert run.returncode == 7, run.stderr
    began, ended, build = calls.index("start build_corpus_graph.py"), calls.index("end build_corpus_graph.py"), calls.index("start ogl_publish build")
    for what in ("lovtidend repeals", "lovtidend origin", "lovtidend changes", "lovtidend in-force", "lovtidend local", "lexifina check"):
        assert calls.index(f"end {what}") > began and calls.index(f"end {what}") < ended, what
    assert calls.index("start run_asserted.py") < calls.index("end check_graph.py")
    assert calls[:build].count("end run_asserted.py") == 2
    # The three steps that hold the whole graph in memory never run at the same time.
    whole = [c for c in calls if c.split(" ", 1)[1].startswith(("check_graph.py", "ogl_ontology.duties", "ogl_ontology.services"))]
    assert [c.split(" ", 1)[0] for c in whole] == ["start", "end"] * 3


@needs_bash
@pytest.mark.parametrize("what", BESIDE)
def test_what_fails_beside_the_law_graph_stops_the_script_before_the_build_with_its_own_words(tmp_path, what):
    run, calls = _recorded(tmp_path, fails=what, python_code=FAILS_BESIDE)
    assert run.returncode == 1
    assert f"{BESIDE[what]} could not be read" in run.stderr and f"a stand-in failure of {what}" in run.stderr
    assert "start ogl_publish build" not in calls


@needs_bash
@pytest.mark.parametrize("what", ["lexifina fetch", "lexifina check", "kartverket boundaries"])
def test_a_night_without_lexifina_or_kartverket_still_comes_to_the_build(tmp_path, what):
    run, calls = _recorded(tmp_path, fails=what, python_code=FAILS_BESIDE)
    assert run.returncode == 7 and "start ogl_publish build" in calls
    if what.startswith("lexifina"):
        assert "NO EARLIER LAW VERSIONS in this build" in run.stderr and f"a stand-in failure of {what}" in run.stderr
