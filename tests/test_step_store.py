"""The store of what each step of the build made (issue #432): taken only when nothing the step read has changed."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "scripts" / "step_store.py"
SCRIPT = ROOT / "scripts" / "netlify_build.sh"
sys.path.insert(0, str(STORE.parent))

import step_store  # noqa: E402

# A step with its rules in a module of its own, a data file beside it, and an input. It counts its runs in a file.
STEP = """
import sys
from pathlib import Path
from rules import read
here = Path(__file__).parent
source, out = Path(sys.argv[1]), Path(sys.argv[2])
with open(here.parent / "runs", "a") as runs:
    runs.write("x")
out.mkdir(exist_ok=True)
(out / "rows.jsonl").write_text(read(source.read_text("utf-8")) + (here / "words.txt").read_text("utf-8"), "utf-8")
print("said by the step")
"""


@pytest.fixture
def step(tmp_path):
    code = tmp_path / "code"
    code.mkdir()
    (code / "step.py").write_text(STEP, "utf-8")
    (code / "rules.py").write_text("def read(text):\n    return text.upper()\n", "utf-8")
    (code / "words.txt").write_text("æøå\n", "utf-8")
    (tmp_path / "input.jsonl").write_text('{"a": 1, "retrieved_at": "2026-12-22T10:00:00Z"}\n', "utf-8")
    return tmp_path


def run(folder: Path, store: str | None = "store", out: str = "out", command: tuple[str, ...] | None = None) -> subprocess.CompletedProcess:
    command = command or (str(folder / "code" / "step.py"), str(folder / "input.jsonl"), str(folder / out))
    return subprocess.run([sys.executable, str(STORE), "--store", str(folder / store) if store else "", "--name", "a-step", "--out", str(folder / out),
                           "--", *command], cwd=folder, capture_output=True, text=True, timeout=60)


def runs(folder: Path) -> int:
    return len((folder / "runs").read_text())


def made(folder: Path, out: str = "out") -> bytes:
    return (folder / out / "rows.jsonl").read_bytes()


def test_an_unchanged_step_is_taken_from_the_store_with_its_words_and_its_files(step):
    first = run(step)
    assert first.returncode == 0, first.stderr
    before = made(step)
    (step / "out" / "rows.jsonl").unlink()
    second = run(step)
    assert runs(step) == 1 and "taken from the store" in second.stderr
    assert made(step) == before and second.stdout == first.stdout == "said by the step\n"


@pytest.mark.parametrize("name, text", [
    ("input.jsonl", '{"a": 2}\n'),                                            # the input
    ("code/rules.py", "def read(text):\n    return text.lower()\n"),          # the rules it reads by, in another module
    ("code/words.txt", "other words\n"),                                      # a data file beside the code
    ("code/step.py", STEP.replace("said by", "now said by")),                 # the step itself
])
def test_a_change_in_anything_the_step_read_runs_it_again(step, name, text):
    run(step)
    (step / name).write_text(text, "utf-8")
    again = run(step)
    assert runs(step) == 2 and f"changed: {name}" in again.stderr
    kept, said = made(step), again.stdout
    assert run(step, store=None).stdout == said and made(step) == kept  # what a build with no store makes


def test_a_new_file_in_a_folder_the_step_lists_runs_it_again(step):
    lister = step / "code" / "lister.py"
    lister.write_text("import sys, pathlib\n"
                      "names = sorted(p.name for p in (pathlib.Path(__file__).parent / 'parts').rglob('*.txt'))\n"
                      "pathlib.Path(sys.argv[1]).write_text(' '.join(names))\n", "utf-8")
    (step / "code" / "parts").mkdir()
    (step / "code" / "parts" / "a.txt").write_text("a", "utf-8")
    command = (str(lister), str(step / "list"))
    run(step, out="list", command=command)
    assert "taken from the store" in run(step, out="list", command=command).stderr
    (step / "code" / "parts" / "b.txt").write_text("b", "utf-8")
    run(step, out="list", command=command)
    assert (step / "list").read_text() == "a.txt b.txt"


def test_what_a_forked_process_reads_counts_too(step):
    forker = step / "code" / "forker.py"
    forker.write_text("import sys, pathlib\nfrom concurrent.futures import ProcessPoolExecutor\n"
                      "def read(path):\n    return pathlib.Path(path).read_text()\n"
                      "if __name__ == '__main__':\n"
                      "    with ProcessPoolExecutor(2) as pool:\n"
                      "        pathlib.Path(sys.argv[2]).write_text(''.join(pool.map(read, [sys.argv[1]])))\n", "utf-8")
    command = (str(forker), str(step / "input.jsonl"), str(step / "copy"))
    run(step, out="copy", command=command)
    assert "taken from the store" in run(step, out="copy", command=command).stderr
    (step / "input.jsonl").write_text("changed", "utf-8")
    run(step, out="copy", command=command)
    assert (step / "copy").read_text() == "changed"


def test_the_hour_a_source_was_asked_does_not_count_and_the_day_does(step):
    run(step)
    (step / "input.jsonl").write_text('{"a": 1, "retrieved_at": "2026-12-22T23:59:59Z"}\n', "utf-8")
    assert "taken from the store" in run(step).stderr
    (step / "input.jsonl").write_text('{"a": 1, "retrieved_at": "2026-12-23T00:00:01Z"}\n', "utf-8")
    assert "taken from the store" not in run(step).stderr


@pytest.mark.parametrize("damage", [
    lambda entry: (entry / "0.gz").write_bytes(b"not gzip"),
    lambda entry: (entry / "0.gz").write_bytes((entry / "0.gz").read_bytes()[:-9]),
    lambda entry: (entry / "0.gz").unlink(),
    lambda entry: (entry / "entry.json").write_text("{", "utf-8"),
    lambda entry: (entry / "entry.json").write_text((entry / "entry.json").read_text("utf-8").replace("said by", "sad by"), "utf-8"),
])
def test_a_damaged_store_gives_what_a_missing_one_gives(step, damage):
    run(step)
    before = made(step)
    damage(step / "store" / "a-step")
    again = run(step)
    assert again.returncode == 0 and runs(step) == 2 and again.stdout == "said by the step\n"
    assert made(step) == before
    assert sorted(p.name for p in (step / "out").iterdir()) == ["rows.jsonl"]  # nothing half unpacked is left
    assert "taken from the store" in run(step).stderr  # and the store is whole again


def test_a_store_that_cannot_be_written_does_not_stop_the_build(step):
    (step / "store").write_text("a file where the folder should be", "utf-8")
    done = run(step)
    assert done.returncode == 0 and "not kept" in done.stderr and made(step)


@pytest.mark.parametrize("line, why", [
    ("import subprocess; subprocess.run(['true'])", "subprocess.Popen"),
    ("import sqlite3; sqlite3.connect(':memory:')", "the database"),
    ("import socket; s = socket.socket(); s.settimeout(1); s.connect_ex(('127.0.0.1', 9))", "socket.connect"),
    ("import sys; sys.exit(3)", None),
])
def test_a_step_whose_grounds_are_not_known_or_that_fails_is_not_kept(step, line, why):
    other = step / "code" / "other.py"
    other.write_text(f"import sys, pathlib\npathlib.Path(sys.argv[1]).write_text('x')\n{line}\n", "utf-8")
    done = run(step, out="x", command=(str(other), str(step / "x")))
    assert done.returncode == (0 if why else 3)
    if why:
        assert f"not kept (the step used {why}" in done.stderr
    assert not (step / "store" / "a-step").exists()


@pytest.mark.parametrize("method", ["spawn", "forkserver"])
def test_a_step_that_starts_a_new_python_is_not_kept_and_never_stale(step, method):
    """A process started anew has no recorder, and Python raises no audit event for it: what it reads would go unseen."""
    starter = step / "code" / "starter.py"
    starter.write_text("import sys, pathlib, multiprocessing\nfrom concurrent.futures import ProcessPoolExecutor\n"
                       "def read(path):\n    return pathlib.Path(path).read_text()\n"
                       "if __name__ == '__main__':\n"
                       "    with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context(sys.argv[3])) as pool:\n"
                       "        pathlib.Path(sys.argv[2]).write_text(pool.submit(read, sys.argv[1]).result())\n", "utf-8")
    command = (str(starter), str(step / "input.jsonl"), str(step / "copy"), method)
    first = run(step, out="copy", command=command)
    assert first.returncode == 0 and "not kept (the step used a new program)" in first.stderr, first.stderr
    (step / "input.jsonl").write_text("changed", "utf-8")
    assert "taken from the store" not in run(step, out="copy", command=command).stderr
    assert (step / "copy").read_text() == "changed"


def test_a_place_on_pythons_path_that_is_no_file_does_not_leave_the_step_out(step, monkeypatch):
    """An editable install puts a placeholder on the path. A step that asks which packages there are looks for it as a file."""
    asks = step / "code" / "asks.py"
    monkeypatch.setenv("PYTHONPATH", "__editable__.finder.__path_hook__")
    asks.write_text("import sys, pathlib, importlib.metadata\n"
                    "pathlib.Path(sys.argv[1]).write_text(str(len(list(importlib.metadata.distributions())) > 0))\n", "utf-8")
    command = (str(asks), str(step / "x"))
    first = run(step, out="x", command=command)
    assert first.returncode == 0 and "not kept" not in first.stderr, first.stderr
    assert "taken from the store" in run(step, out="x", command=command).stderr


OPTIONAL = """
import sys, pathlib
out, extra, adds = sys.argv[1], sys.argv[2], sys.argv[3]
if adds == "itself":
    sys.path.append(extra)
try:
    value = open(extra).read()
except OSError:
    value = "default"
pathlib.Path(out).write_text(value)
"""


@pytest.mark.parametrize("adds", ["itself", "PYTHONPATH", "nowhere"])
def test_a_file_that_was_not_there_and_appears_runs_the_step_again(step, monkeypatch, adds):
    """A missing place is a ground too: it must still be missing for the output to be taken."""
    optional = step / "code" / "optional.py"
    optional.write_text(OPTIONAL, "utf-8")
    if adds == "PYTHONPATH":
        monkeypatch.setenv("PYTHONPATH", str(step / "extra.zip"))
    command = (str(optional), str(step / "x"), str(step / "extra.zip"), adds)
    run(step, out="x", command=command)
    assert "taken from the store" in run(step, out="x", command=command).stderr
    (step / "extra.zip").write_text("overridden", "utf-8")
    run(step, out="x", command=command)
    assert (step / "x").read_text() == "overridden"


def test_a_folder_that_was_not_there_and_appears_runs_the_step_again(step):
    lister = step / "code" / "lister.py"
    lister.write_text("import sys, os, pathlib\ntry:\n    names = os.listdir(sys.argv[2])\nexcept OSError:\n    names = ['none']\n"
                      "pathlib.Path(sys.argv[1]).write_text(' '.join(names))\n", "utf-8")
    command = (str(lister), str(step / "x"), str(step / "later"))
    run(step, out="x", command=command)
    assert "taken from the store" in run(step, out="x", command=command).stderr
    (step / "later").mkdir()
    (step / "later" / "a").write_text("", "utf-8")
    run(step, out="x", command=command)
    assert (step / "x").read_text() == "a"


# Each step rests on a place and changes it. The second run must give what a run with no store gives: it saw the change.
CHANGES_WHAT_IT_READ = {
    "written": "n = int(state.read_text()); state.write_text(str(n + 1)); say(n)",
    "opened to read and write": "f = open(state, 'r+'); n = int(f.read()); f.seek(0); f.write(str(n + 1)); f.close(); say(n)",
    "replaced": "n = int(state.read_text()); new = here / 'new'; new.write_text(str(n + 1)); os.replace(new, state); say(n)",
    "written through a link": "link = here / 'link'; link.exists() or link.symlink_to(state); n = int(link.read_text()); state.write_text(str(n + 1)); say(n)",
    "appended to and then read": "state.open('a').write('1'); n = len(state.read_text()) - 1; say(n)",
    "appended to and then read through a link": "link = here / 'link'; link.exists() or link.symlink_to(state); state.open('a').write('1'); n = len(link.read_text()) - 1; say(n)",
    "moved over a file it made": "t = here / 't'; t.write_text(''); os.replace(state, t); n = int(t.read_text()); state.write_text(str(n + 1)); say(n)",
    "removed": "n = int(state.read_text()) if state.exists() else 2; state.unlink(missing_ok=True); say(n)",
    "a folder listed and written into": "names = sorted(os.listdir(here / 'seen')); (here / 'seen' / f'{len(names)}').write_text(''); say(len(names) + 1)",
    "its own old output": "try:\n    n = int(out.read_text())\nexcept OSError:\n    n = 0\nsay(n + 1)",
}


@pytest.mark.parametrize("how", CHANGES_WHAT_IT_READ)
def test_a_step_that_changes_what_it_read_is_never_stale(step, how):
    changer = step / "code" / "changer.py"
    changer.write_text("import sys, os, pathlib\nout, state = map(pathlib.Path, sys.argv[1:3])\nhere = state.parent\n"
                       "say = lambda n: out.write_text(str(n))\n" + CHANGES_WHAT_IT_READ[how] + "\n", "utf-8")
    (step / "work").mkdir()
    (step / "work" / "seen").mkdir()
    (step / "work" / "state").write_text("1", "utf-8")
    command = (str(changer), str(step / "x"), str(step / "work" / "state"))
    first = run(step, out="x", command=command)
    assert first.returncode == 0 and (step / "x").read_text() == "1", first.stderr
    run(step, out="x", command=command)
    assert (step / "x").read_text() == "2"


def test_an_input_opened_to_read_and_write_and_only_read_is_a_ground(step):
    reader = step / "code" / "reader.py"
    reader.write_text("import sys, pathlib\nwith open(sys.argv[2], 'r+') as f:\n    v = f.read()\npathlib.Path(sys.argv[1]).write_text(v)\n", "utf-8")
    command = (str(reader), str(step / "x"), str(step / "in.txt"))
    (step / "in.txt").write_text("one", "utf-8")
    run(step, out="x", command=command)
    assert "taken from the store" in run(step, out="x", command=command).stderr
    (step / "in.txt").write_text("two", "utf-8")
    run(step, out="x", command=command)
    assert (step / "x").read_text() == "two"


def test_a_file_the_step_makes_for_itself_is_no_ground(step):
    maker = step / "code" / "maker.py"
    maker.write_text("import sys, pathlib, tempfile\nwith tempfile.TemporaryDirectory() as d:\n    t = pathlib.Path(d) / 't'\n    t.write_text('made')\n"
                     "    pathlib.Path(sys.argv[1]).write_text(t.read_text())\n", "utf-8")
    command = (str(maker), str(step / "x"))
    assert "not kept" not in run(step, out="x", command=command).stderr
    assert "taken from the store" in run(step, out="x", command=command).stderr


def test_a_step_that_adds_to_its_own_old_output_is_not_kept(step):
    adder = step / "code" / "adder.py"
    adder.write_text("import sys\nwith open(sys.argv[1], 'a') as f:\n    f.write('1')\n", "utf-8")
    (step / "x").write_text("old", "utf-8")
    assert "not kept" in run(step, out="x", command=(str(adder), str(step / "x"))).stderr
    run(step, out="x", command=(str(adder), str(step / "x")))
    assert (step / "x").read_text() == "old11"


SEEN_THROUGH_AN_OPEN_FOLDER = {
    "listed": "fd = os.open(d, os.O_RDONLY | os.O_DIRECTORY); say(sorted(os.listdir(fd)))",
    "scanned": "fd = os.open(d, os.O_RDONLY); say(sorted(e.name for e in os.scandir(fd)))",
    "walked": "say([sorted(files) for _, _, files, _ in os.fwalk(d)])",
    "a file opened beside it": "fd = os.open(d, os.O_RDONLY); say(os.read(os.open('in.txt', os.O_RDONLY, dir_fd=fd), 9))",
    "a file opened through posix": "import posix; fd = posix.open(d, os.O_RDONLY); say(os.read(posix.open('in.txt', os.O_RDONLY, dir_fd=fd), 9))",
    "a file moved beside it": "fd = os.open(d, os.O_RDONLY); os.rename('in.txt', 'at', src_dir_fd=fd, dst_dir_fd=fd); say((d / 'at').read_text()); os.rename(d / 'at', d / 'in.txt')",
}


@pytest.mark.parametrize("how", SEEN_THROUGH_AN_OPEN_FOLDER)
def test_what_is_seen_through_an_open_folder_is_a_ground(step, how):
    looker = step / "code" / "looker.py"
    looker.write_text("import sys, os, pathlib\nout, d = map(pathlib.Path, sys.argv[1:3])\nsay = lambda v: out.write_text(repr(v))\n"
                      + SEEN_THROUGH_AN_OPEN_FOLDER[how] + "\n", "utf-8")
    (step / "d").mkdir()
    (step / "d" / "in.txt").write_text("one", "utf-8")
    command = (str(looker), str(step / "x"), str(step / "d"))
    first = run(step, out="x", command=command)
    assert first.returncode == 0, first.stderr
    if "moved" not in how:
        assert "taken from the store" in run(step, out="x", command=command).stderr
    (step / "d" / "in.txt").write_text("two", "utf-8")
    (step / "d" / "more.txt").write_text("", "utf-8")
    run(step, out="x", command=command)
    told = (step / "x").read_text()
    run(step, store=None, out="x", command=command)
    assert told == (step / "x").read_text() and ("two" in told or "more.txt" in told)


BY_A_LINK_AND_UP = {
    "opened": "say((w / 'lnk' / '..' / 'in.txt').read_text())",
    "opened by a name from the working folder": "os.chdir(w); say(open('lnk/../in.txt').read())",
    "opened beside an open folder": "fd = os.open(w, os.O_RDONLY); say(os.read(os.open('lnk/../in.txt', os.O_RDONLY, dir_fd=fd), 9))",
    "listed": "say(sorted(n + (w / 'lnk' / '..' / n).read_text() for n in os.listdir(w / 'lnk' / '..') if n.endswith('.txt')))",
    "opened to read and write": "say(open(w / 'lnk' / '..' / 'in.txt', 'r+').read())",
    "linked to": "own = w / 'own'; own.is_symlink() or own.symlink_to('lnk/../in.txt'); say(own.read_text())",
}


@pytest.mark.parametrize("change", ["the file", "the link", "a folder becomes a link"])
@pytest.mark.parametrize("how", BY_A_LINK_AND_UP)
def test_up_from_a_linked_folder_is_the_folder_above_the_one_it_names(step, how, change):
    looker = step / "code" / "looker.py"
    looker.write_text("import sys, os, pathlib\nout, w = map(pathlib.Path, sys.argv[1:3])\nsay = lambda v: out.write_text(repr(v))\n" + BY_A_LINK_AND_UP[how] + "\n", "utf-8")
    w = step / "w"
    for folder, text in (("sub", "one"), ("other", "two")):
        (w / folder / "deep").mkdir(parents=True)
        (w / folder / "in.txt").write_text(text, "utf-8")
    (w / "in.txt").write_text("not this one", "utf-8")
    link = w / "lnk"
    link.mkdir() if change == "a folder becomes a link" else link.symlink_to(w / "sub" / "deep")
    command = (str(looker), str(step / "x"), str(w))
    first = run(step, out="x", command=command)
    assert first.returncode == 0, first.stderr
    again = run(step, out="x", command=command)
    assert "taken from the store" in again.stderr or how == "linked to", first.stderr + again.stderr
    if change == "the file":
        (w / "sub" / "in.txt").write_text("new", "utf-8")
    else:
        link.rmdir() if change == "a folder becomes a link" else link.unlink()
        link.symlink_to(w / "other" / "deep")
    run(step, out="x", command=command)
    told = (step / "x").read_text()
    run(step, store=None, out="x", command=command)
    assert told == (step / "x").read_text() and ("new" if change == "the file" else "two") in told


def test_a_file_the_step_made_is_no_ground_by_a_name_with_up_in_it_either(step):
    maker = step / "code" / "maker.py"
    maker.write_text("import sys, pathlib, tempfile\nwith tempfile.TemporaryDirectory() as d:\n    t = pathlib.Path(d) / 's'\n    t.mkdir()\n    (t / '..' / 't').write_text('made')\n"
                     "    pathlib.Path(sys.argv[1]).write_text((t / '..' / 't').read_text())\n", "utf-8")
    command = (str(maker), str(step / "x"))
    assert "not kept" not in run(step, out="x", command=command).stderr
    assert "taken from the store" in run(step, out="x", command=command).stderr


ASKS = {
    "os.path.exists": "say(os.path.exists(p))", "os.path.isfile": "say(os.path.isfile(p))", "os.path.lexists": "say(os.path.lexists(p))",
    "Path.exists": "say(p.exists())", "Path.is_file": "say(p.is_file())", "os.access": "say(os.access(p, os.R_OK))",
    "glob of a name": "import glob; say(len(glob.glob(str(p))))",
    "os.stat": "try:\n    os.stat(p); say('there')\nexcept OSError:\n    say('not')",
    "beside an open folder": "fd = os.open(p.parent / 'deep', os.O_RDONLY)\ntry:\n    os.stat('../cfg', dir_fd=fd); say('there')\nexcept OSError:\n    say('not')",
    "in a forked process": "import multiprocessing\nwith multiprocessing.Pool(1) as pool:\n    say(pool.map(os.path.exists, [str(p)]))",
    "through a linked folder and up": "say((p.parent / 'lnk' / '..' / 'cfg').exists())",
}


def _asker(step, code):
    asker = step / "code" / "asker.py"
    asker.write_text("import sys, os, pathlib\nout, p = map(pathlib.Path, sys.argv[1:3])\nsay = lambda v: out.write_text(repr(v))\n" + code + "\n", "utf-8")
    (step / "d" / "deep").mkdir(parents=True)
    (step / "d" / "lnk").symlink_to(step / "d" / "deep")
    return str(asker), str(step / "x"), str(step / "d" / "cfg")


def _same_as_without_a_store(step, command) -> str:
    run(step, out="x", command=command)
    told = (step / "x").read_text()
    run(step, store=None, out="x", command=command)
    assert told == (step / "x").read_text()
    return told


@pytest.mark.parametrize("how", ASKS)
def test_a_step_that_only_asks_whether_a_file_is_there_runs_again_when_that_changes(step, how):
    command = _asker(step, ASKS[how])
    first = run(step, out="x", command=command)
    assert first.returncode == 0, first.stderr
    assert "taken from the store" in run(step, out="x", command=command).stderr
    before = (step / "x").read_text()
    (step / "d" / "cfg").write_text("one", "utf-8")
    there = _same_as_without_a_store(step, command)
    assert there != before
    os.utime(step / "d" / "cfg", (1, 1))  # a new checkout gives every file a new time
    assert "taken from the store" in run(step, out="x", command=command).stderr
    (step / "d" / "cfg").unlink()
    assert _same_as_without_a_store(step, command) == before


@pytest.mark.parametrize("code, change", [
    ("say(p.stat().st_size)", lambda p: p.write_text("longer", "utf-8")),
    ("say(p.is_dir())", lambda p: (p.unlink(), p.mkdir())),
    ("say(p.is_symlink())", lambda p: (p.unlink(), p.symlink_to("deep"))),
    ("say(os.readlink(p.parent / 'lnk'))", lambda p: ((p.parent / "lnk").unlink(), (p.parent / "lnk").symlink_to("elsewhere"))),
    ("say(os.path.realpath(p.parent / 'lnk'))", lambda p: ((p.parent / "lnk").unlink(), (p.parent / "lnk").symlink_to("elsewhere"))),
    ("say(os.access(p, os.X_OK))", lambda p: p.chmod(0o755)),
])
def test_what_a_step_is_told_of_a_file_it_does_not_open_is_a_ground(step, code, change):
    command = _asker(step, code)
    (step / "d" / "cfg").write_text("one", "utf-8")
    run(step, out="x", command=command)
    before = (step / "x").read_text()
    assert "taken from the store" in run(step, out="x", command=command).stderr
    change(step / "d" / "cfg")
    assert _same_as_without_a_store(step, command) != before


@pytest.mark.parametrize("code", [
    "own = p.parent / 'own'\nif not own.exists():\n    own.mkdir()\nsay(own.is_dir())",
    "if not p.exists():\n    p.write_text('made')\nsay(p.read_text())",
    "if not p.exists():\n    new = p.with_name('new'); new.write_text('made'); os.replace(new, p)\nsay(p.read_text())",
    "import tempfile, shutil\nd = pathlib.Path(tempfile.mkdtemp()); (d / 'a').write_text('a'); say((d / 'a').exists() and not (d / 'b').exists()); shutil.rmtree(d)",
])
def test_a_step_that_makes_what_was_not_there_is_kept_and_runs_again_when_it_is(step, code):
    command = _asker(step, code)
    assert "not kept" not in run(step, out="x", command=command).stderr
    for made in ("own", "cfg"):
        path = step / "d" / made
        shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)
    assert "taken from the store" in run(step, out="x", command=command).stderr
    (step / "d" / "cfg").write_text("mine", "utf-8")
    _same_as_without_a_store(step, command)


def test_a_python_that_asks_in_an_unseen_way_keeps_nothing(tmp_path, monkeypatch):
    for name in ("stat", "lstat", "access", "readlink"):
        monkeypatch.setattr(os, name, getattr(os, name))
    log = tmp_path / "log"
    recorder = step_store.Recorder(log, step_store.Places(log, []))
    monkeypatch.setattr(os.path, "isfile", lambda path: False)  # stands in for one written in C
    with pytest.raises(step_store.NotKept, match="not seen"):
        step_store.watch_questions(recorder)


def test_the_stores_own_questions_are_no_grounds_of_the_step(tmp_path, monkeypatch):
    for name in ("stat", "lstat", "access", "readlink"):
        monkeypatch.setattr(os, name, getattr(os, name))
    log = tmp_path / "log"
    step_store.watch_questions(step_store.Recorder(log, step_store.Places(log, [])))
    assert log.read_text("utf-8") == ""
    os.path.exists(tmp_path / "asked")  # and the step's own are, from then on
    assert [json.loads(line)[:2] for line in log.read_text("utf-8").splitlines()] == [["there", str(tmp_path / "asked")]]


def test_what_is_there_and_cannot_be_read_is_not_the_same_as_nothing(tmp_path):
    os.mkfifo(tmp_path / "pipe")
    (tmp_path / "loop").symlink_to(tmp_path / "loop")
    for name in ("pipe", "loop"):
        with pytest.raises(step_store.NotKept):
            step_store.state_of("read", str(tmp_path / name))
    states = [step_store.state_of("read", str(tmp_path)), step_store.state_of("folder", str(tmp_path)), step_store.state_of("folder", str(STORE))]
    assert None not in states and step_store.state_of("read", str(tmp_path / "none")) is None is step_store.state_of("folder", str(tmp_path / "none"))


@pytest.mark.parametrize("code", ["f = open(state, 'a+'); f.write('1'); f.seek(0); say(len(f.read()))",
                                  "open(state, 'a').write('1'); say(len(state.read_text()))",
                                  "own = here / 'own'; own.mkdir(exist_ok=True); (own / str(len(os.listdir(own)))).write_text(''); say(len(os.listdir(own)))"])
def test_that_nothing_was_there_before_is_a_ground_when_the_step_would_have_seen_it(step, code):
    counter = step / "code" / "counter.py"
    counter.write_text("import sys, os, pathlib\nout, state = map(pathlib.Path, sys.argv[1:3])\nhere = state.parent\n"
                       "say = lambda n: out.write_text(str(n))\n" + code + "\n", "utf-8")
    command = (str(counter), str(step / "x"), str(step / "state"))
    for expected in "123":
        run(step, out="x", command=command)
        assert (step / "x").read_text() == expected


def test_an_output_folder_the_step_makes_and_lists_is_taken_when_it_is_not_there(step):
    lister = step / "code" / "lister.py"
    lister.write_text("import sys, os, pathlib\nout = pathlib.Path(sys.argv[1])\nout.mkdir(exist_ok=True)\n(out / 'a').write_text('a')\n"
                      "(out / 'names').write_text(' '.join(sorted(os.listdir(out))))\n", "utf-8")
    command = (str(lister), str(step / "x"))
    assert "not kept" not in run(step, out="x", command=command).stderr
    shutil.rmtree(step / "x")
    assert "taken from the store" in run(step, out="x", command=command).stderr
    (step / "x" / "z").write_text("", "utf-8")
    run(step, out="x", command=command)
    assert (step / "x" / "names").read_text() == "a names z"


def test_a_file_written_beside_and_moved_in_place_is_no_ground(step):
    mover = step / "code" / "mover.py"
    mover.write_text("import sys, os, pathlib\nout = pathlib.Path(sys.argv[1])\nnew = out.with_name('new')\nnew.write_text('made')\nos.replace(new, out)\nout.read_text()\n", "utf-8")
    command = (str(mover), str(step / "x"))
    assert "not kept" not in run(step, out="x", command=command).stderr
    (step / "x").unlink()
    assert "taken from the store" in run(step, out="x", command=command).stderr


def test_what_python_writes_in_its_own_folder_of_compiled_files_is_no_ground(step):
    walker = step / "code" / "walker.py"
    walker.write_text("import sys, pathlib\nhere = pathlib.Path(sys.argv[2])\npathlib.Path(sys.argv[1]).write_text(' '.join(sorted(p.name for p in here.rglob('*.py'))))\n", "utf-8")
    package = step / "package"
    (package / "__pycache__").mkdir(parents=True)
    (package / "a.py").write_text("", "utf-8")
    half_written = package / "__pycache__" / "a.cpython-312.pyc.140213"  # the name Python writes under before it moves the file in place
    half_written.write_text("", "utf-8")
    command = (str(walker), str(step / "x"), str(package))
    run(step, out="x", command=command)
    half_written.unlink()
    assert "taken from the store" in run(step, out="x", command=command).stderr
    (package / "b.py").write_text("", "utf-8")
    run(step, out="x", command=command)
    assert (step / "x").read_text() == "a.py b.py"


def test_the_number_of_cores_is_no_part_of_the_law_graphs_command():
    command = SCRIPT.read_text("utf-8").split("stored law-graph", 1)[1].split("tail -n", 1)[0]
    assert "nproc" not in command and "--workers" not in command  # another machine would then read every file again


def test_each_step_says_in_the_tally_whether_it_was_reused(step):
    def with_tally(store: str) -> None:
        subprocess.run([sys.executable, str(STORE), "--store", store, "--tally", str(step / "tally"), "--name", "a-step", "--out", str(step / "out"),
                        "--", str(step / "code" / "step.py"), str(step / "input.jsonl"), str(step / "out")], cwd=step, check=True, capture_output=True)
    for store in ("", str(step / "store"), str(step / "store")):
        with_tally(store)
    assert (step / "tally").read_text().splitlines() == ["run a-step", "run a-step", "reused a-step"]


def test_a_module_is_run_as_python_would_run_it(step):
    done = run(step, out="t", command=("-m", "json.tool", str(step / "code" / "in.json"), str(step / "t")))
    assert done.returncode != 0  # the file is not there, and the exit code comes through
    (step / "code" / "in.json").write_text("[1]", "utf-8")
    assert run(step, out="t", command=("-m", "json.tool", str(step / "code" / "in.json"), str(step / "t"))).returncode == 0
    assert json.loads((step / "t").read_text()) == [1]


# --- the build script ---------------------------------------------------------------------------------------------------


def _script() -> str:
    return "\n".join(line for line in SCRIPT.read_text("utf-8").splitlines() if not line.lstrip().startswith("#"))


def test_the_checks_and_the_steps_that_ask_a_source_always_run():
    script = _script()
    stored = re.findall(r"^\s*stored ([a-z-]+) --out \S+ -- (?:-m )?(\S+)", script, re.MULTILINE)
    assert len(stored) >= 6 and len({name for name, _ in stored}) == len(stored)
    for never in ("scripts/check_graph.py", "scripts/check_against_live.py", "scripts/decision_sheets.py", "scripts/check_export.py", "-m ogl_publish build",
                  "-m helsedirektoratet", "-m oppgaveregisteret", "-m kor", "-m ssb_pxweb", "-m public_services", "-m stortinget"):
        lines = [line for line in script.splitlines() if never in line]
        assert lines and all('"$PYTHON"' in line for line in lines), never


@pytest.mark.parametrize("tally, line", [("reused a\nrun b\nreused c\n", "reused 2 of 3 steps"), ("run a\nrun b\n", "reused 0 of 2 steps")])
def test_the_published_count_says_whether_there_was_a_store_and_how_much_came_from_it(tmp_path, tally, line):
    """Nobody without a login can read the host's log. ``data/store.json`` is public, and is the only file a store may change."""
    script = _script()
    found = script[script.index("store_found=false"):script.index("\nstored()")]
    counts = script[script.index("reused=$(grep"):script.index('echo "[store] reused')]
    writes = next(x for x in script.splitlines() if x.endswith("> dist/data/store.json"))
    (tmp_path / "dist" / "data").mkdir(parents=True)
    (tmp_path / "store-tally").write_text(tally, "utf-8")
    (tmp_path / "there").mkdir()
    for store, was_there in (("", False), (str(tmp_path / "gone"), False), (str(tmp_path / "there"), True)):
        subprocess.run(["bash", "-euo", "pipefail", "-c", f'WORK="{tmp_path}"\nSTORE="{store}"\n{found}\n{counts}\n{writes}'], cwd=tmp_path, check=True)
        said = json.loads((tmp_path / "dist" / "data" / "store.json").read_text("utf-8"))
        assert said == {"found": was_there, "reused": int(line.split()[1]), "steps": int(line.split()[3])}
    # asked before the first step could make the folder, written after the export and its check
    assert script.index("store_found=false") < script.index("\nstored law-graph")
    assert script.index("scripts/check_export.py") < script.index(writes)


@pytest.mark.parametrize("tally, line", [("reused a\nrun b\nreused c\n", "reused 2 of 3 steps"), ("run a\nrun b\n", "reused 0 of 2 steps")])
def test_the_script_says_in_one_line_how_many_steps_were_reused(tmp_path, tally, line):
    script = _script()
    says = script[script.index("reused=$(grep"):script.index('echo "[store] reused')] + next(x for x in script.splitlines() if x.startswith('echo "[store] reused'))
    (tmp_path / "store-tally").write_text(tally, "utf-8")
    done = subprocess.run(["bash", "-euo", "pipefail", "-c", f'WORK="{tmp_path}"\n{says}'], capture_output=True, text=True)
    assert done.stdout == f"[store] {line}\n", done.stderr
    # after every stored step, and never counting those of an earlier build
    assert script.rindex("\nstored ") < script.index(says) < script.index("-m ogl_publish build")
    assert script.index('rm -f "$WORK/store-tally"') < script.index("\nstored law-graph")


@pytest.mark.parametrize("env, store", [
    ({}, ""),
    ({"NETLIFY": "true"}, "/opt/build/cache/ogl-steps"),
    ({"NETLIFY": "true", "NETLIFY_BUILD_BASE": "/somewhere"}, "/somewhere/cache/ogl-steps"),
    ({"NETLIFY": "true", "OGL_STORE_DIR": ""}, ""),
    ({"OGL_STORE_DIR": "/mine"}, "/mine"),
])
def test_where_the_store_is(env, store):
    script = _script()
    lines = script[script.index('if [ -n "${OGL_STORE_DIR+set}"'):]
    lines = lines[:lines.index("\nfi\n") + 4]
    clean = {k: v for k, v in os.environ.items() if k not in ("NETLIFY", "NETLIFY_BUILD_BASE", "OGL_STORE_DIR")}
    done = subprocess.run(["bash", "-euc", lines + 'printf %s "$STORE"'], env={**clean, **env}, capture_output=True, text=True)
    assert done.stdout == store, done.stderr


def test_a_store_of_a_reader_that_is_named_may_be_used_by_a_kept_step(step):
    """law_graph_agent.kept makes a step faster and never changes what it makes, so it is no ground of the step."""
    other = step / "code" / "other.py"
    other.write_text("import sys, pathlib, sqlite3\nsqlite3.connect(sys.argv[2]).execute('CREATE TABLE IF NOT EXISTS t (a)')\n"
                     "pathlib.Path(sys.argv[1]).write_text('x')\n", "utf-8")
    command = [sys.executable, str(STORE), "--store", str(step / "store"), "--ignore", str(step / "files"), "--name", "a-step", "--out", str(step / "x"),
               "--", str(other), str(step / "x"), str(step / "files" / "a.sqlite")]
    (step / "files").mkdir()
    subprocess.run(command, cwd=step, check=True, capture_output=True)
    (step / "files" / "a.sqlite").unlink()
    assert "taken from the store" in subprocess.run(command, cwd=step, capture_output=True, text=True).stderr


@pytest.mark.parametrize("store, kept", [("", "none"), ("/mine", "/mine/files")])
def test_the_readers_store_is_beside_the_steps_store_and_away_with_it(store, kept):
    script = _script()
    lines = script[script.index("unset OGL_KEPT_DIR"):]
    lines = lines[:lines.index("\nstored()")]
    done = subprocess.run(["bash", "-euc", f'STORE="{store}"\n{lines}\nprintf %s "${{OGL_KEPT_DIR:-none}}"'], env={**os.environ, "OGL_KEPT_DIR": "/left/over"},
                          capture_output=True, text=True)
    assert done.stdout == kept, done.stderr
