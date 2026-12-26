#!/usr/bin/env python3
"""Run one Python step of the build, or take what it made last time when nothing it read has changed (issue #432).

    python scripts/step_store.py --store FOLDER --name NAME --out PATH [--out PATH] -- script.py args
    python scripts/step_store.py --store FOLDER --name NAME --out PATH [--out PATH] -- -m module args

**What a step rests on is recorded, not listed by hand.** While the step runs, every file it opens for reading and every
folder it lists is written down (Python's audit events, also in the processes it forks). That covers its inputs, its own
source files and the data files beside them. Each is written down with a checksum of what it held when it was read, and must
hold the same when the step has ended. A file or folder the step makes from nothing is no ground; one it adds to and then reads, or adds to
as its output, keeps the step out of the store. So does anything that is there and cannot be read: that is not the same as
nothing being there. The step's output is kept with those checksums. Next time it is
taken from the store only when all of them have the same checksum, the command is the same, and Python and every installed
package have the same version. Anything else runs the step.

**A store can be missing or damaged, and the build is still right.** Every kept file has its checksum. If one does not fit,
if the store has another format, or if the store cannot be read or written, the step runs as if there were no store. A
step that fails is never kept. A step that starts another program, opens a database or uses the network is not kept either:
what it rests on would not be known. That holds for a process of multiprocessing that is started anew (``spawn``,
``forkserver``) as for any other program. When a step only asks whether something is there (``os.path.exists``, ``isfile``,
``stat``), the answer is written down: what kind of thing it is, the size of a file, where a link leads. Three things are not
seen, and no stored step may rest on them: an environment variable, when a file was last changed, and a file that a library in
C opens or asks for by its name.

**The time a source was asked** (``retrieved_at`` in a .jsonl or .json file) counts with its day and not its hour. The same
answer fetched twice in a day is then the same input. A kept output can so carry an earlier hour than a new run would
write. The build leaves these times out of what it publishes (``COVERS`` in ogl_publish/steps/forms.py and origin.py).

Without ``--store`` (or with an empty one) the step just runs. The store is a folder; scripts/netlify_build.sh says where.
"""

from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import importlib.metadata
import importlib.util
import json
import multiprocessing
import os
import platform
import re
import runpy
import shutil
import stat
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any

FORMAT = 1
# Folders that hold what a build makes or what an installer put there. A name in this list is not part of a folder's listing.
NOT_LISTED = {"__pycache__", ".git", ".venv", "venv", ".netlify", ".netlify-work", "dist", "build", ".pytest_cache", "node_modules"}
SYSTEM = ("/proc/", "/sys/", "/dev/", "/etc/", "/usr/", "/lib/", "/lib64/")
NOT_FOLLOWED = {"a new program", "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "socket.connect", "socket.getaddrinfo", "urllib.Request"}
_TIME = re.compile(rb'("retrieved_at": ?"\d{4}-\d{2}-\d{2})T[0-9:.]+(?:Z|\+00:00)"')


class NotKept(RuntimeError):
    """Why the output of a step is not put in the store, or not taken from it."""


def runtime() -> dict[str, Any]:
    """Python and every installed package, by version: a new parser under the same code can give another answer."""
    packages = sorted({f"{d.metadata['Name']} {d.version}" for d in importlib.metadata.distributions()})
    return {"python": sys.version, "machine": platform.machine(), "packages": packages}


def sha256_of(path: Path, whole: bool = False) -> str:
    """Checksum of a file. For the check of inputs, a time a source was asked counts as its day (see the top)."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        if not whole and path.suffix in (".jsonl", ".json"):
            for line in handle:
                digest.update(_TIME.sub(rb'\1"', line) if b"retrieved_at" in line else line)
        else:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    return digest.hexdigest()


def listing_of(folder: Path) -> str:
    names = sorted(n for n in os.listdir(folder) if n not in NOT_LISTED and not n.endswith((".pyc", ".egg-info")))
    return hashlib.sha256("\n".join(names).encode("utf-8", "surrogateescape")).hexdigest()


THERE, ITSELF = "there", "there itself"  # what a step was told of a place it did not read: with links followed, and without


def told_of(kind: str, path: str) -> str | None:
    """What a step that asks for a place is told of it, as far as it is the same in a new checkout: not when it was changed."""
    try:
        said = os.stat(path, follow_symlinks=kind == THERE)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        return f"cannot be told ({type(error).__name__})"
    if stat.S_ISREG(said.st_mode):
        return f"a file of {said.st_size} bytes, {'' if said.st_mode & 0o111 else 'not '}to be run"
    return f"a link to {os.readlink(path)}" if stat.S_ISLNK(said.st_mode) else "a folder" if stat.S_ISDIR(said.st_mode) else "something else"


def state_of(kind: str, path: str) -> str | None:
    """What the store compares for one file or folder; None when nothing is there, and only then. Raises NotKept when something is
    there and what it holds cannot be told: that is never the same as nothing."""
    if kind in (THERE, ITSELF):
        return told_of(kind, path)
    try:
        mode = os.stat(path).st_mode
        if kind == "folder":
            return listing_of(Path(path)) if stat.S_ISDIR(mode) else "not a folder"
        if stat.S_ISREG(mode):
            return sha256_of(Path(path))
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        raise NotKept(f"{path} is there and could not be read ({type(error).__name__})") from error
    if stat.S_ISDIR(mode):
        return "a folder"
    raise NotKept(f"{path} is no ordinary file")


class Places:
    """The places that are no grounds of a step, or are covered by something else. Taken before the step, which can change Python's path."""

    def __init__(self, log: Path, ignored: list[Path]) -> None:
        # Covered by the versions of Python and of the packages.
        self.installed = tuple(str(Path(p)) + os.sep for p in {sys.prefix, sys.base_prefix, *(p for p in sys.path if "site-packages" in p)})
        self.ignored = [str(log), *(str(p.absolute()) for p in ignored)]

    def only_faster(self, path: str) -> bool:
        """What can make the step faster and never changes what it makes. Its own output is not among it: a step that reads what
        an earlier run left there rests on that."""
        return any(path == o or path.startswith(o + os.sep) for o in self.ignored)

    def skip(self, path: str) -> bool:
        return path.startswith(self.installed + SYSTEM) or path + os.sep in self.installed or self.only_faster(path)


class Recorder:
    """Writes down what this process, and the processes it forks, read and list, **with what it held at that moment**.

    What a file held when it was first read is what the step rests on. When the step has ended it must still hold the same;
    if not, the step is not kept, whatever way it was changed: written, replaced, moved or removed, by the step or by another."""

    def __init__(self, log: Path, places: Places) -> None:
        self.file = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
        self.places = places
        self.on = True
        self.seen: set[tuple[str, str]] = set()
        self.here = threading.local()  # set while the recorder itself reads: that is not the step

    def __call__(self, event: str, args: tuple[Any, ...]) -> None:
        if not self.on or getattr(self.here, "busy", False):
            return
        self.here.busy = True
        try:
            self._note(event, args)
        finally:
            self.here.busy = False

    def _note(self, event: str, args: tuple[Any, ...]) -> None:
        if event == "open":
            name, _mode, flags = args
            if isinstance(name, int) or name is None:
                return
            flags = flags if isinstance(flags, int) else 0
            path, given = self._place(name, getattr(self.here, "beside", None))
            if path is None:
                return
            if flags & (os.O_WRONLY | os.O_RDWR) and flags & os.O_TRUNC:
                self._write("written", path)  # begun from nothing: what it held before can never be read
            elif flags & (os.O_WRONLY | os.O_RDWR) and not os.path.lexists(path):
                self._write("begun", path, "read too" if flags & os.O_RDWR else None)  # from nothing, because nothing was there
            elif flags & os.O_WRONLY:
                self._write("added to", path, os.path.realpath(path))  # cannot be read through this opening, but still holds the old
            else:
                self._ground("folder" if os.path.isdir(path) else "read", path, given)
        elif event in ("os.listdir", "os.scandir"):
            path, given = self._place("", args[0]) if isinstance(args[0], int) else self._place(args[0] if args[0] is not None else ".", None)
            if path is not None:
                self._ground("folder", path, given)
        elif event == "os.mkdir":
            path, _ = self._place(args[0], args[2])
            if path is not None and not os.path.lexists(path):
                self._write("made", path)
        elif event in ("os.rename", "os.link", "os.symlink"):  # what stands at the new place is what stood at the old one
            new, _ = self._place(args[1], args[-1])
            if event == "os.symlink":
                old, given = (None, None) if new is None else self._stands_at(os.path.join(os.path.dirname(new), os.fsdecode(args[0])))
            else:
                old, given = self._place(args[0], args[2])
            if old is None or new is None:
                return
            if os.path.isdir(old):
                self._write("unknown", f"a moved or linked folder, {os.path.basename(old)}")  # its files are not looked through
            else:
                self._ground("read", old, given)
                self._write("put", new, old)
        elif event in (THERE, ITSELF):  # not an event of Python's: see watch_questions
            path, given = self._place(*args)
            if path is not None:
                self._ground(event, path, given)
        elif event == "sqlite3.connect":  # SQLite opens its files itself, so what it reads is not seen
            self._write("database", self._stands_at(os.fsdecode(args[0]))[0])
        elif event in NOT_FOLLOWED:
            self._write("unknown", event)

    def _place(self, name: Any, folder: int | None) -> tuple[str | None, str | None]:
        """As ``_stands_at``, also for a name that is given beside an open folder (``dir_fd``) or as the open folder itself. The path
        is None when that folder's place cannot be told."""
        name = os.fsdecode(name)
        if folder is None or folder < 0 or os.path.isabs(name):
            return self._stands_at(name)
        try:
            base = os.readlink(f"/proc/self/fd/{folder}")
            if os.path.isdir(base) and os.path.samestat(os.stat(base), os.fstat(folder)):
                return self._stands_at(os.path.join(base, name))
        except OSError:
            pass
        self._write("unknown", "an open folder whose place cannot be told")
        return None, None

    def _stands_at(self, name: str) -> tuple[str, str | None]:
        """The full path of a name, and the name as it was given when that has to be looked up anew. ``..`` after a linked folder
        leads to the folder above the one the link names (issue #514), so such a name is also written down as it was given: the link
        can be pointed at another folder later."""
        path = os.path.abspath(name)
        given = None
        if os.pardir in name.split(os.sep):
            given = os.path.join(os.getcwd(), name)
            if os.path.realpath(given) != os.path.realpath(path):
                folder, last = os.path.split(given)
                path = os.path.realpath(given) if last in ("", os.curdir, os.pardir) else os.path.join(os.path.realpath(folder), last)
        return path, given

    def _ground(self, kind: str, path: str, given: str | None = None) -> None:
        """``given`` is the same place by the name the step used, when that name has to be looked up anew."""
        self._ground_at(kind, path)
        if given is not None:
            self._ground_at(kind, given, path)

    def _ground_at(self, kind: str, path: str, stands_at: str | None = None) -> None:
        if path.endswith(".pyc"):  # a module read from its compiled file: the source is what counts
            with contextlib.suppress(ValueError):
                source = importlib.util.source_from_cache(path)
                path = source if os.path.exists(source) else path
        if kind == "folder" and os.path.basename(path) == "__pycache__":
            return  # Python fills it as the step runs, under names of its own while it writes: the sources beside it are what count
        if (kind, path) not in self.seen and not self.places.skip(path):
            self.seen.add((kind, path))
            try:
                self._write(kind, path, state_of(kind, path), stands_at)
            except NotKept as reason:
                self._write("unknown", str(reason))

    def _write(self, kind: str, what: str, state: str | None = None, stands_at: str | None = None) -> None:
        os.write(self.file, (json.dumps([kind, what, state, stands_at or what]) + "\n").encode("utf-8"))


def watch_new_programs(recorder: Recorder) -> None:
    """Write down every program that is started, also where Python raises no audit event for it.

    ``multiprocessing`` starts a new Python (``spawn`` and ``forkserver``) straight through this one function, as ``subprocess``
    does after its own event. A new Python has no recorder, so what it reads would go unseen."""
    import _posixsubprocess

    start = _posixsubprocess.fork_exec

    def fork_exec(*args: Any) -> int:
        recorder("a new program", ())
        return start(*args)

    _posixsubprocess.fork_exec = fork_exec


def watch_opens_beside_a_folder(recorder: Recorder) -> None:
    """Python's event for an opened file does not say that its name was given beside an open folder (``dir_fd``)."""
    import posix

    start = os.open

    def open_(path: Any, flags: int, mode: int = 0o777, *, dir_fd: int | None = None) -> int:
        before = getattr(recorder.here, "beside", None)
        recorder.here.beside = dir_fd
        try:
            return start(path, flags, mode, dir_fd=dir_fd)
        finally:
            recorder.here.beside = before

    os.supports_dir_fd.add(open_)
    os.open = posix.open = open_  # type: ignore[assignment]


def watch_questions(recorder: Recorder) -> None:
    """Python has no event for a step that only asks whether something is there (issue #508). Every way to ask that comes with Python
    (``os.path``, ``pathlib``, ``glob``, ``shutil``) goes through these four functions. Python's own import asks elsewhere, and what it
    finds is seen as it is opened or listed. Raises NotKept when this Python asks in another way: then it would go unseen."""
    tell: Any = recorder

    def watched(ask: Any, follows: bool) -> Any:
        def asked(path: Any, *args: Any, dir_fd: int | None = None, **more: Any) -> Any:
            if not isinstance(path, int):
                tell(THERE if more.get("follow_symlinks", follows) else ITSELF, (path, dir_fd))
            return ask(path, *args, **more) if dir_fd is None else ask(path, *args, dir_fd=dir_fd, **more)
        for can in (os.supports_dir_fd, os.supports_fd, os.supports_follow_symlinks, os.supports_effective_ids):
            if ask in can:
                can.add(asked)
        return asked

    for name, follows in (("stat", True), ("access", True), ("lstat", False), ("readlink", False)):
        setattr(os, name, watched(getattr(os, name), follows))
    heard: list[Any] = []  # the store's own questions, which are no grounds of the step
    tell = lambda *asked: heard.append(asked)  # noqa: E731
    for ask in (os.path.exists, os.path.isfile, os.path.isdir, os.path.lexists, os.path.islink, lambda p: Path(p).exists(), lambda p: Path(p).is_file()):
        heard.clear()
        ask(__file__ + ".none")
        if not heard:
            raise NotKept("this Python asks whether a file is there in a way that is not seen")
    tell = recorder


def recorded(log: Path, places: Places, outs: list[Path]) -> list[list[str | None]]:
    """[kind, path, state] of everything the step read or listed. The state is None for a place that was not there: it must still
    not be there for the output to be taken. Raises NotKept when something the step rests on cannot be told."""
    wrote: set[str] = set()
    begun: set[str] = set()  # files and folders the step made where nothing was
    folders: set[str] = set()  # the folders among them
    added_to: set[str] = set()
    rests_on: dict[tuple[str, str], str | None] = {}
    asked_for: dict[tuple[str, str], str] = {}  # the places the step only asked for, and where each of them stands
    was_not_there: set[str] = set()  # and that is a ground: with something there, the step would have read or kept it
    real_outs = [os.path.realpath(out) for out in outs]

    def in_out(path: str) -> bool:
        return any(path == out or path.startswith(out + os.sep) for out in real_outs)

    def own_folder(path: str) -> str | None:
        return next((f for f in (path, *map(str, Path(path).parents)) if f in folders), None) if folders else None

    for line in log.read_text("utf-8").splitlines():
        kind, path, state, stands_at = json.loads(line)
        if kind == "unknown":
            raise NotKept(f"the step used {path}")
        if kind == "database":
            if not places.only_faster(path):
                raise NotKept(f"the step used the database {os.path.basename(path)}")
        elif kind == "written":
            wrote.add(path)
            begun.discard(path)
        elif kind == "begun":
            wrote.add(path)
            begun.add(path)
            if state or in_out(os.path.realpath(path)):
                was_not_there.add(path)
        elif kind == "made":
            folders.add(path)
        elif kind == "added to":
            if path not in wrote:
                added_to.add(state)
        elif kind == "put":
            (wrote.add if state in wrote else wrote.discard)(path)
        elif kind in ("read", THERE, ITSELF) and stands_at in wrote:  # a file the step made itself, from nothing, is no ground
            if stands_at in begun:
                was_not_there.add(stands_at)
        elif own := own_folder(stands_at):  # nor is what stands in a folder it made itself
            was_not_there.add(own)
        elif (kind, path) in rests_on:
            if rests_on[kind, path] != state:  # two processes saw it differently
                raise NotKept(f"{path} changed while the step ran")
        else:
            rests_on[kind, path] = state
            if kind in (THERE, ITSELF):
                asked_for[kind, path] = stands_at
    if any(map(in_out, added_to)):
        raise NotKept("the step added to what its output held before")
    for (kind, path), state in rests_on.items():
        stands_at = asked_for.get((kind, path))
        if state is None and stands_at and (stands_at in wrote or own_folder(stands_at)):
            continue  # it asked, nothing was there, and it made it: that nothing was there is the ground
        if state_of(kind, path) != state or kind == "read" and os.path.realpath(path) in added_to:
            raise NotKept(f"{path} changed while the step ran")
    return [[kind, path, state] for (kind, path), state in rests_on.items()] + [["read", path, None] for path in sorted(was_not_there)]


def files_under(path: Path) -> list[Path]:
    return sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]


def keep(entry: Path, key: dict[str, Any], rests_on: list[list[str | None]], outs: list[Path], said: str) -> None:
    """Write the entry beside the old one and put it in its place when it is whole."""
    scratch = entry.with_name(entry.name + ".writing")
    shutil.rmtree(scratch, ignore_errors=True)
    scratch.mkdir(parents=True)
    files = []
    for number, out in enumerate(outs):
        if not out.exists():
            raise NotKept(f"{out} was not made")
        for path in files_under(out):
            name = f"{len(files)}.gz"
            with path.open("rb") as source, gzip.GzipFile(scratch / name, "wb", compresslevel=1, mtime=0) as target:
                shutil.copyfileobj(source, target, 1 << 20)
            files.append({"stored": name, "out": number, "path": path.relative_to(out).as_posix(), "sha256": sha256_of(path, whole=True)})
    manifest = {"format": FORMAT, "key": key, "rests_on": rests_on, "files": files, "said": said}
    body = json.dumps(manifest, ensure_ascii=False, sort_keys=True)
    (scratch / "entry.json").write_text(json.dumps({"sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(), "entry": body}), "utf-8")
    shutil.rmtree(entry, ignore_errors=True)
    scratch.rename(entry)


def take(entry: Path, key: dict[str, Any], outs: list[Path]) -> str:
    """Put the kept output in place and give back what the step said. Raises NotKept, with the reason, when it does not hold."""
    if not (entry / "entry.json").exists():
        raise NotKept("nothing is kept for it")
    whole = json.loads((entry / "entry.json").read_text("utf-8"))
    if hashlib.sha256(whole["entry"].encode("utf-8")).hexdigest() != whole["sha256"]:
        raise NotKept("the entry is damaged")
    manifest = json.loads(whole["entry"])
    if manifest["format"] != FORMAT:
        raise NotKept("the store has another format")
    for part, value in key.items():
        if manifest["key"].get(part) != value:
            raise NotKept(f"another {part}")
    for kind, path, state in manifest["rests_on"]:
        if state_of(kind, path) != state:
            raise NotKept(f"changed: {os.path.relpath(path)}")
    # Unpacked beside the place first, so that a damaged file leaves nothing of itself behind.
    unpacked: list[tuple[Path, Path]] = []
    try:
        for file in manifest["files"]:
            out = outs[file["out"]]
            target = out if file["path"] == "." else out / file["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            beside = target.with_name(target.name + ".from-store")
            unpacked.append((beside, target))
            with gzip.open(entry / file["stored"], "rb") as source, beside.open("wb") as handle:
                shutil.copyfileobj(source, handle, 1 << 20)
            if sha256_of(beside, whole=True) != file["sha256"]:
                raise NotKept(f"the kept {file['path']} is damaged")
        for beside, target in unpacked:
            beside.replace(target)
    finally:
        for beside, _ in unpacked:
            beside.unlink(missing_ok=True)
    return manifest["said"]


class _Tee:
    """Standard output that is also kept: what a step says is part of what it made."""

    def __init__(self, to: Any) -> None:
        self.to, self.parts = to, []

    def write(self, text: str) -> int:
        self.parts.append(text)
        return self.to.write(text)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.to, name)


def tally(file: Path | None, name: str, reused: bool) -> None:
    """One line per step, for the build script to count: "reused 7 of 10 steps"."""
    if file:
        with file.open("a", encoding="utf-8") as handle:
            handle.write(f"{'reused' if reused else 'run'} {name}\n")


def execute(command: list[str]) -> int:
    """Run the step in this process, as ``python script.py args`` or ``python -m module args`` would."""
    module = command[0] == "-m"
    sys.argv = command[1:] if module else command
    sys.path[0] = os.getcwd() if module else str(Path(command[0]).resolve().parent)
    try:
        runpy.run_module(command[1], run_name="__main__", alter_sys=True) if module else runpy.run_path(command[0], run_name="__main__")
    except SystemExit as stop:
        if isinstance(stop.code, str):
            print(stop.code, file=sys.stderr)
            return 1
        return int(stop.code or 0)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(prog="step_store", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--store", default="", help="the folder of the store; empty for none")
    parser.add_argument("--name", required=True, help="the step's own name in the store")
    parser.add_argument("--out", type=Path, action="append", required=True, help="a file or folder the step makes")
    parser.add_argument("--ignore", type=Path, action="append", default=[], help="a file or folder that can only make the step faster, never change its output")
    parser.add_argument("--tally", type=Path, help="a file to add a line to: whether the step was reused or run")
    at = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:at])
    command = argv[at + 1:]
    if not command or not re.fullmatch(r"[a-z0-9-]+", args.name):
        parser.error("a name in small letters and a command after -- are needed")
    if not args.store:
        tally(args.tally, args.name, False)
        return execute(command)

    entry = Path(args.store).absolute() / args.name
    key = {"command": [os.getcwd(), *command, *(str(o) for o in args.out)], "runtime": runtime(), "store_code": sha256_of(Path(__file__))}
    try:
        said = take(entry, key, args.out)
        sys.stdout.write(said)
        print(f"[store] {args.name}: taken from the store", file=sys.stderr)
        tally(args.tally, args.name, True)
        return 0
    except NotKept as reason:
        print(f"[store] {args.name}: run, {reason}", file=sys.stderr)
    except Exception as error:  # a store that cannot be read is no store
        print(f"[store] {args.name}: run, the store could not be read ({type(error).__name__}: {error})", file=sys.stderr)

    tally(args.tally, args.name, False)
    with tempfile.TemporaryDirectory(prefix="step-store-") as scratch:
        log = Path(scratch) / "read"
        places = Places(log, args.ignore)
        recorder = Recorder(log, places)
        multiprocessing.set_start_method("fork", force=True)  # a forked process is recorded too; one started anew is not
        try:
            watch_new_programs(recorder)
            watch_opens_beside_a_folder(recorder)
            watch_questions(recorder)
        except (ImportError, AttributeError, NotKept):
            recorder("a new program", ())  # it could do one of them unseen, so nothing it makes is kept
        sys.addaudithook(recorder)
        out = _Tee(sys.stdout)
        with contextlib.redirect_stdout(out):
            code = execute(command)
        recorder.on = False
        sys.stdout.flush()
        if code == 0:
            try:
                keep(entry, key, recorded(log, places, args.out), args.out, "".join(out.parts))
            except Exception as error:  # what the step made is there; only the store goes without
                shutil.rmtree(entry, ignore_errors=True)
                print(f"[store] {args.name}: not kept ({error})", file=sys.stderr)
        return code


if __name__ == "__main__":
    raise SystemExit(main())
