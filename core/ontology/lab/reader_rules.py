"""Hold each reader's rules to its version: rules that change need a new METHOD_VERSION (issue #289, F-03).

    python core/ontology/lab/reader_rules.py                      # what is wrong, if anything
    python core/ontology/lab/reader_rules.py record METHOD        # after METHOD_VERSION is raised
    python core/ontology/lab/reader_rules.py record METHOD --same-answers "how that was checked"

``reader_rules.json`` holds, for each reader and each of its versions, a checksum of the rules that version read with.
``problems`` names every reader whose rules are not those recorded for the version it states.
``tests/test_reader_rules.py`` fails on any of them. ``labelled_counts.py`` beside this file then asks for a new
labelled count when the version is raised.

**What the rules are.** The definitions the reader starts from (``rules_start_at``) and everything they use, followed
through the project's own modules: functions, patterns, word lists, limits. A start written ``function:name`` is for a
reader that is a part of a longer function: only the statements of that function that use ``name``, and what those
statements use. Comments, docstrings, type hints, layout, and the names METHOD and METHOD_VERSION are not rules.

**A rewrite that reads the same.** Renaming a function changes the checksum and not the answers. ``--same-answers``
records the new checksum under the same version, with a sentence that says how it was checked. The sentence is a claim
for the reviewer of the pull request to test; this file cannot.

What this cannot see: a method reached only through an object (``builder.add_edge``), a changed library, and a changed
data file.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import sys
from collections.abc import Iterable, Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import CORE, reader_constant, stated_readers  # noqa: E402

PINS = Path(__file__).with_name("reader_rules.json")
_DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
# Fields that say nothing about what is read. type_params is new in Python 3.12 and must not change a checksum.
_NOT_RULES = {"annotation", "returns", "type_comment", "type_ignores", "type_params", "ctx", "kind"}


def _fields(node: ast.AST) -> Iterable[tuple[str, Any]]:
    for name, value in ast.iter_fields(node):
        if name in _NOT_RULES or value is None or value == []:
            continue
        if name == "body" and isinstance(node, _DEFINITIONS) and ast.get_docstring(node, clean=False) is not None:
            value = value[1:]
        yield name, value


def _dump(value: Any) -> str:
    """The syntax tree as text. ``ast.dump`` is not used: it writes the same tree differently from one Python to the next."""
    if isinstance(value, ast.AST):
        return f"{type(value).__name__}({','.join(f'{name}={_dump(child)}' for name, child in _fields(value))})"
    if isinstance(value, list):
        return f"[{','.join(map(_dump, value))}]"
    return repr(value)


def _walk(node: ast.AST) -> Iterable[ast.AST]:
    yield node
    for _, value in _fields(node):
        for child in value if isinstance(value, list) else [value]:
            if isinstance(child, ast.AST):
                yield from _walk(child)


def _names(node: ast.AST, context: type) -> set[str]:
    return {n.id for n in _walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, context)}


def _binds(node: ast.stmt) -> set[str]:
    """The names of a block that a statement gives a value to, or changes in place (``WORDS.update(…)``)."""
    if isinstance(node, _DEFINITIONS):
        return {node.name}
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return set()
    return _names(node, ast.Load if isinstance(node, ast.Expr) else ast.Store)


class _Module:
    def __init__(self, path: Path) -> None:
        self.path, self.tree = path, ast.parse(path.read_text("utf-8"))
        self.bound: dict[str, list[ast.stmt]] = {}
        for node in self.tree.body:
            for name in _binds(node):
                self.bound.setdefault(name, []).append(node)
        self.imported: dict[str, tuple[Path, str]] = {}
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom) and (source := _module_file(path, node.module, node.level)):
                self.imported.update({alias.asname or alias.name: (source, alias.name) for alias in node.names})


@lru_cache(maxsize=None)
def _module(path: Path) -> _Module:
    return _Module(path)


def _module_file(importer: Path, module: str | None, level: int) -> Path | None:
    """The project's own file an import names, or None for a library."""
    parts = (module or "").split(".") if module else []
    if level:
        places = [importer.parents[level - 1]]
    else:
        places = sorted({p.parent for pattern in ("*", "*/*") for p in CORE.glob(f"{pattern}/{parts[0]}") if (p / "__init__.py").exists()})
    for place in places:
        base = place.joinpath(*parts)
        for file in (base / "__init__.py", base.with_suffix(".py")):
            if file.is_file():
                return file
    return None


def rules_of(path: Path, starts: Iterable[str]) -> dict[str, str]:
    """Every rule a reader uses, as ``{module and name: its syntax tree}``."""
    _module.cache_clear()
    found: dict[str, str] = {}
    waiting: list[tuple[Path, str]] = []

    def use(file: Path, names: Iterable[str]) -> None:
        waiting.extend((file, name) for name in names if not reader_constant(name))

    for start in starts:
        function, _, local = start.partition(":")
        if local:
            _part_of_function(path, function, local, found, use)
        elif function not in _module(path).bound:
            raise ValueError(f"{path.name} has no {function}")
        else:
            use(path, [function])
    while waiting:
        file, name = waiting.pop()
        module, key = _module(file), f"{_where(file)}:{name}"
        if key in found:
            continue
        if name in module.bound:
            found[key] = "".join(map(_dump, module.bound[name]))
            for node in module.bound[name]:
                use(file, _names(node, ast.Load))
        elif name in module.imported:
            source, original = module.imported[name]
            if original not in _module(source).bound and original not in _module(source).imported:
                raise ValueError(f"{_where(file)} imports {original} from {_where(source)}, which has no such rule to follow")
            use(source, [original])
    return found


def _part_of_function(path: Path, function: str, local: str, found: dict[str, str], use: Any) -> None:
    body = next((n.body for n in _module(path).tree.body if isinstance(n, _DEFINITIONS) and n.name == function), [])
    chosen = {i for i, node in enumerate(body) if local in _names(node, ast.Load) | _binds(node)}
    if not chosen:
        raise ValueError(f"{path.name} has no {function} that uses {local}")
    waiting = list(chosen)
    while waiting:
        used = _names(body[waiting.pop()], ast.Load)
        for i, node in enumerate(body):
            # A loop's variables belong to the loop: another loop that also says "text" is not where this one's came from.
            if i not in chosen and not isinstance(node, (ast.For, ast.While)) and _binds(node) & used:
                chosen.add(i)
                waiting.append(i)
    found[f"{_where(path)}:{function}:{local}"] = "".join(_dump(body[i]) for i in sorted(chosen))
    for i in chosen:
        use(path, _names(body[i], ast.Load))


def _where(path: Path) -> str:
    return path.relative_to(CORE).as_posix() if path.is_relative_to(CORE) else path.name


def checksum(path: Path, starts: Iterable[str]) -> str:
    return hashlib.sha256(json.dumps(rules_of(path, starts), sort_keys=True).encode()).hexdigest()


def problems(readers: Mapping[str, tuple[Any, Path]] | None = None, pins: Path = PINS) -> list[str]:
    """Every reader whose rules are not those recorded for the version it states. An empty list means none has changed unseen."""
    readers = stated_readers() if readers is None else readers
    recorded = json.loads(pins.read_text("utf-8"))["readers"]
    wrong = [f"{method}: rules are recorded and no reader states this method" for method in recorded if method not in readers]
    for method, (version, path) in readers.items():
        if method not in recorded:
            wrong.append(f"{method}: the reader has a version and its rules are not recorded in {pins.name}")
            continue
        versions = recorded[method]["versions"]
        numbers = [v["method_version"] for v in versions]
        if numbers != sorted(set(numbers)):
            wrong.append(f"{method}: the versions in {pins.name} are not in rising order: {numbers}")
        newest = versions[-1]
        if newest["method_version"] != version:
            wrong.append(f"{method}: the reader is version {version} and the newest recorded rules are those of version {newest['method_version']}. "
                         f"Run: python core/ontology/lab/reader_rules.py record {method}")
        elif checksum(path, recorded[method]["rules_start_at"]) not in _checksums(newest):
            wrong.append(f"{method}: the rules have changed and the reader is still version {version}. Raise its METHOD_VERSION and record the new rules, "
                         "or, if every answer is the same as before, record them with --same-answers")
    return wrong


def _checksums(version: Mapping[str, Any]) -> list[str]:
    return [version["rules"], *(r["rules"] for r in version.get("same_answers", []))]


def record(method: str, same_answers: str | None = None, readers: Mapping[str, tuple[Any, Path]] | None = None, pins: Path = PINS) -> str | None:
    """Write the rules of a reader as they are now. Returns why not, when nothing is written."""
    readers = stated_readers() if readers is None else readers
    data = json.loads(pins.read_text("utf-8"))
    if method not in readers or method not in data["readers"]:
        return f"{method}: a new reader needs METHOD and METHOD_VERSION in its module, and an entry with rules_start_at in {pins.name}"
    version, path = readers[method]
    entry = data["readers"][method]
    now, versions = checksum(path, entry["rules_start_at"]), entry["versions"]
    newest = versions[-1] if versions else None
    if newest and version < newest["method_version"]:
        return f"{method}: version {newest['method_version']} is recorded, and the reader says {version}"
    if newest and version == newest["method_version"]:
        if now in _checksums(newest):
            return f"{method}: these rules are already recorded for version {version}"
        if not (same_answers or "").strip():
            return f"{method}: version {version} was recorded with other rules. Raise METHOD_VERSION, or say with --same-answers how it was checked that no answer changed"
        newest.setdefault("same_answers", []).append({"rules": now, "checked": same_answers})
    elif same_answers:
        return f"{method}: version {version} is new, so --same-answers does not apply"
    else:
        versions.append({"method_version": version, "rules": now})
    pins.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command")
    add = commands.add_parser("record", help="write the rules of one reader as they are now")
    add.add_argument("method")
    add.add_argument("--same-answers", metavar="HOW", help="the version is the same: how it was checked that no answer changed")
    args = parser.parse_args(argv)
    if args.command == "record":
        refused = record(args.method, args.same_answers)
        print(refused or f"ok: recorded {args.method}")
        return 1 if refused else 0
    found = problems()
    print("\n".join(found) or "ok: every reader has the rules recorded for its version")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
