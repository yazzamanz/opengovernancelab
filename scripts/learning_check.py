#!/usr/bin/env python3
"""Check the learning register, and count what runs and what is only prose (issue #212).

    python scripts/learning_check.py [ROOT]

Reads ``docs/learning/register.yaml``. Exits 1 and says why when an entry does not hold; a register of only prose
entries is honest and passes. No network: an origin such as ``#174`` is checked for its shape, not looked up on GitHub.

An entry with ``status: running`` names a mechanism that is run:

- ``<test file>::<test function>``: the file is one pytest collects (``testpaths`` in pyproject.toml) or one that a
  workflow names, and the function is in it. Neither the function nor the module (``pytestmark``) is marked skip or
  xfail. Other ways not to run a test (``skipif``, ``pytest.skip()`` in the body) are not seen.
- a script that a workflow or ``scripts/netlify_build.sh`` names.

The check shows that the mechanism exists and is run, not that it covers the whole rule. It reads no git history.
"""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from pathlib import Path

import yaml

REGISTER = "docs/learning/register.yaml"
STATUSES = ("running", "prose", "retired")
REQUIRED = ("id", "rule", "origin", "mechanism", "status", "measure")
OPTIONAL = ("quote", "note")
_ID = re.compile(r"[a-z0-9][a-z0-9-]*")
_NUMBER = re.compile(r"#[1-9][0-9]*")
_OFF = re.compile(r"\b(?:pytest\.)?mark\.(?:skip|xfail)\b")


def _file(root: Path, path: str) -> Path | None:
    """The file at ``path`` when it is a file inside the repository, written relative to its root."""
    found = (root / path).resolve()
    if Path(path).is_absolute() or not found.is_relative_to(root) or not found.is_file():
        return None
    return found


def _words(text: str) -> str:
    return " ".join(text.split())


def _runners(root: Path) -> str:
    """The lines of the workflows and the build script, comments left out: what they name is run."""
    files = [*sorted((root / ".github" / "workflows").glob("*.y*ml")), root / "scripts" / "netlify_build.sh"]
    return "\n".join(line for path in files if path.is_file()
                     for line in path.read_text("utf-8").splitlines() if not line.lstrip().startswith("#"))


def _testpaths(root: Path) -> list[str]:
    project = root / "pyproject.toml"
    if not project.is_file():
        return []
    options = tomllib.loads(project.read_text("utf-8")).get("tool", {}).get("pytest", {}).get("ini_options", {})
    return [path.rstrip("/") + "/" for path in options.get("testpaths", [])]


def _named(runners: str, path: str) -> bool:
    return re.search(rf"(?<![\w./-]){re.escape(path)}(?![\w/-])", runners) is not None


def _mechanism_fault(root: Path, mechanism: str) -> str | None:
    """Why ``mechanism`` is not something that runs, or None."""
    path, _, function = mechanism.partition("::")
    found = _file(root, path)
    if found is None:
        return f"mechanism {path!r} is not a file in the repository"
    runners = _runners(root)
    if Path(path).name.startswith("test_") and path.endswith(".py"):
        if not (_named(runners, path) or any(path.startswith(folder) for folder in _testpaths(root))
                or _named(runners, str(Path(path).parent))):
            return f"mechanism {path!r} is in no folder pytest collects and no workflow names it"
        if not function:
            return f"mechanism {path!r} names no test function (write {path}::test_...)"
        tree = ast.parse(found.read_text("utf-8"))
        defined = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == function]
        if not function.startswith("test_") or not defined:
            return f"mechanism {path!r} has no test function {function!r}"
        marks = list(defined[-1].decorator_list)   # of two definitions with one name, the last is the one that is run
        marks += [n.value for n in tree.body if isinstance(n, ast.Assign) and any(ast.unparse(t) == "pytestmark" for t in n.targets)]
        if any(_OFF.search(ast.unparse(mark)) for mark in marks):
            return f"mechanism {mechanism!r} is marked skip or xfail"
        return None
    if function:
        return f"mechanism {mechanism!r}: only a test file takes a function"
    if not _named(runners, path):
        return f"mechanism {path!r} is run by no workflow and not by the build"
    return None


def _entry_faults(root: Path, entry: dict) -> list[str]:
    faults = [f"has no {key}" for key in REQUIRED if key not in entry or entry[key] in (None, "", [])]
    faults += [f"has a field that is not known: {key}" for key in entry if key not in (*REQUIRED, *OPTIONAL)]
    faults += [f"{key} is not text" for key in ("id", "rule", "mechanism", "status", "measure", *OPTIONAL)
               if entry.get(key) is not None and not isinstance(entry[key], str)]
    if faults:
        return faults
    if not _ID.fullmatch(entry["id"]):
        faults.append("id is not small letters, digits and hyphens")

    origins = entry["origin"] if isinstance(entry["origin"], list) else [entry["origin"]]
    files = []
    for origin in origins:
        if isinstance(origin, str) and _NUMBER.fullmatch(origin):
            continue
        found = _file(root, origin) if isinstance(origin, str) else None
        if found is None or found == root / REGISTER:
            faults.append(f"origin {origin!r} is not an issue or pull request (#N) or a file in the repository")
        else:
            files.append(found)
    if files and not entry.get("quote"):
        faults.append("has a file as origin and no quote from it")
    elif entry.get("quote") and not any(_words(entry["quote"]) in _words(f.read_text("utf-8")) for f in files):
        faults.append("quote is in none of the origin files")

    status, mechanism = entry["status"], entry["mechanism"]
    if status not in STATUSES:
        faults.append(f"status {status!r} is not one of {', '.join(STATUSES)}")
    elif status == "running":
        fault = "is running and its mechanism is prose" if mechanism == "prose" else _mechanism_fault(root, mechanism)
        if fault:
            faults.append(fault)
    elif status == "prose" and mechanism != "prose":
        faults.append("is prose and names a mechanism (running, or mechanism: prose)")
    elif status == "retired" and not entry.get("note"):
        faults.append("is retired and no note says why")
    return faults


def check(root: Path) -> tuple[list[str], dict[str, int]]:
    """The faults of the register under ``root``, and the number of entries of each status."""
    root = root.resolve()
    counts = dict.fromkeys(STATUSES, 0)
    path = root / REGISTER
    if not path.is_file():
        return [f"{REGISTER} is missing"], counts
    try:
        data = yaml.safe_load(path.read_text("utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError) as error:
        return [f"{REGISTER} cannot be read: {' '.join(str(error).split())}"], counts
    entries = data.get("learnings") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        return [f"{REGISTER} has no list of learnings"], counts

    errors: list[str] = []
    seen: set[str] = set()
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            errors.append(f"entry {number}: is not a set of fields")
            continue
        name = str(entry.get("id") or f"entry {number}")
        errors.extend(f"{name}: {fault}" for fault in _entry_faults(root, entry))
        if name in seen:
            errors.append(f"{name}: id is used twice")
        seen.add(name)
        if entry.get("status") in STATUSES:
            counts[entry["status"]] += 1
    return errors, counts


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    errors, counts = check(Path(args[0]) if args else Path(__file__).resolve().parents[1])
    for error in errors:
        print(error)
    print(", ".join(f"{status}: {counts[status]}" for status in STATUSES))
    held = counts["running"] + counts["prose"]
    if held:
        print(f"running share: {counts['running']} of {held} ({round(100 * counts['running'] / held)} %), retired left out")
    if errors:
        print(f"learning-check: {len(errors)} error(s)", file=sys.stderr)
        return 1
    print("learning-check: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
