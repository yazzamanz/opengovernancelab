"""The learning register and its check (scripts/learning_check.py, issue #212).

The registers in these tests are made up; the last tests read the register of the repository, which is how CI runs the check.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import learning_check  # noqa: E402

PROSE = {"id": "a", "rule": "Look.", "origin": "#1", "mechanism": "prose", "status": "prose", "measure": "Findings."}
RUNNING = {**PROSE, "id": "b", "status": "running", "mechanism": "tests/test_x.py::test_x"}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    files = {
        "pyproject.toml": '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n',
        "tests/test_x.py": "import pytest\n\ndef test_x():\n    pass\n\n@pytest.mark.skip\ndef test_off():\n    pass\n",
        "elsewhere/test_y.py": "def test_y():\n    pass\n",
        "scripts/run.py": "",
        "scripts/by_hand.py": "",
        "scripts/netlify_build.sh": '# python scripts/by_hand.py\n"$PYTHON" scripts/run.py\n',
        "docs/note.md": "Do not let a string test\nstand in for looking.\n",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")
    return tmp_path


def faults(repo: Path, *entries: dict) -> list[str]:
    path = repo / learning_check.REGISTER
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({"learnings": list(entries)}), "utf-8")
    return learning_check.check(repo)[0]


def test_a_test_function_and_a_script_that_the_build_runs_are_mechanisms(repo: Path):
    assert faults(repo, PROSE, RUNNING, {**RUNNING, "id": "c", "mechanism": "scripts/run.py"}) == []


@pytest.mark.parametrize("mechanism, said", [
    ("tests/test_gone.py::test_x", "is not a file in the repository"),
    ("scripts/gone.py", "is not a file in the repository"),
    ("../outside.py", "is not a file in the repository"),
    ("tests/test_x.py::test_gone", "has no test function"),
    ("tests/test_x.py", "names no test function"),
    ("tests/test_x.py::test_off", "is marked skip or xfail"),
    ("elsewhere/test_y.py::test_y", "no folder pytest collects"),
    ("scripts/by_hand.py", "is run by no workflow"),
    ("docs/note.md", "is run by no workflow"),
    ("prose", "is running and its mechanism is prose"),
])
def test_running_without_something_that_runs_fails(repo: Path, mechanism: str, said: str):
    (error,) = faults(repo, {**RUNNING, "mechanism": mechanism})
    assert said in error


@pytest.mark.parametrize("origin", [None, "", [], "a chat", "#0", "# 12", "docs/gone.md", learning_check.REGISTER, ["#1", "a chat"], 12])
def test_an_origin_that_is_missing_or_not_an_issue_pull_request_or_file_fails(repo: Path, origin):
    assert faults(repo, {**PROSE, "origin": origin})
    assert faults(repo, {key: value for key, value in PROSE.items() if key != "origin"}) == ["a: has no origin"]


def test_a_file_as_origin_needs_words_that_are_in_it(repo: Path):
    entry = {**PROSE, "origin": "docs/note.md"}
    assert faults(repo, {**entry, "quote": "a string test stand in"}) == []   # the line break in the file is a space
    assert faults(repo, entry) == ["a: has a file as origin and no quote from it"]
    assert faults(repo, {**entry, "quote": "a test nobody wrote"}) == ["a: quote is in none of the origin files"]


@pytest.mark.parametrize("source", [
    "import pytest\npytestmark = pytest.mark.skip\ndef test_x():\n    pass\n",
    "import pytest\npytestmark = [pytest.mark.xfail(reason='x')]\ndef test_x():\n    pass\n",
    "from pytest import mark\n@mark.skip\ndef test_x():\n    pass\n",
    "import pytest\ndef test_x():\n    pass\n@pytest.mark.skip\ndef test_x():\n    pass\n",
])
def test_a_skip_on_the_module_or_written_in_another_way_fails(repo: Path, source: str):
    (repo / "tests" / "test_x.py").write_text(source, "utf-8")
    (error,) = faults(repo, RUNNING)
    assert "is marked skip or xfail" in error


def test_a_module_skipped_only_on_a_condition_still_runs(repo: Path):
    source = "import pytest\npytestmark = pytest.mark.skipif(False, reason='x')\ndef test_x():\n    pass\n"
    (repo / "tests" / "test_x.py").write_text(source, "utf-8")
    assert faults(repo, RUNNING) == []


def test_two_entries_with_one_id_fail(repo: Path):
    assert faults(repo, PROSE, PROSE) == ["a: id is used twice"]


@pytest.mark.parametrize("change", [{"status": "enforced"}, {"mechanism": "scripts/run.py"}, {"status": "retired"},
                                    {"mesure": "x"}, {"measure": ""}, {"rule": 3}, {"id": "A b"}])
def test_an_entry_that_does_not_fit_fails(repo: Path, change: dict):
    assert faults(repo, {**PROSE, **change})


def test_the_three_counts_are_printed_and_a_register_of_only_prose_passes(repo: Path, capsys):
    faults(repo, PROSE, {**PROSE, "id": "c"}, {**PROSE, "id": "d", "status": "retired", "note": "No longer."})
    assert learning_check.main([str(repo)]) == 0
    out = capsys.readouterr().out
    assert "running: 0, prose: 2, retired: 1" in out and "running share: 0 of 2 (0 %)" in out and "learning-check: ok" in out


def test_a_fault_gives_exit_code_1(repo: Path, capsys):
    faults(repo, PROSE, PROSE)
    assert learning_check.main([str(repo)]) == 1
    assert "a: id is used twice" in capsys.readouterr().out


def test_the_register_of_this_repository_holds():
    errors, counts = learning_check.check(ROOT)
    assert errors == []
    assert counts["running"] and counts["prose"]


def test_every_warning_of_qa_in_the_handover_note_is_in_the_register():
    note = "docs/notes/2026-12-21-handover-to-a-new-account.md"
    section = (ROOT / note).read_text("utf-8").split("### Warnings to a successor")[1].split("\n### ")[0]
    warnings = [" ".join(line[2:].split()) for line in section.splitlines() if line.startswith("- ")]
    entries = yaml.safe_load((ROOT / learning_check.REGISTER).read_text("utf-8"))["learnings"]
    quotes = [" ".join(e["quote"].split()) for e in entries if note in (e["origin"] if isinstance(e["origin"], list) else [e["origin"]])]
    assert len(warnings) == 8
    for warning in warnings:
        assert any(quote in warning for quote in quotes), warning
