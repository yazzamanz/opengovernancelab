"""Hold each reader's labelled count to the version of the reader that made the data (issue #259, F-03).

    python core/ontology/lab/labelled_counts.py

A reader is a module under ``core/`` that states a ``METHOD_VERSION``. How often it is right was counted on a drawn
sample that two readers labelled. Each such test has a folder here with the draw (``sample.json``), the labels and
``counts.json``: one entry per version of the reader, saying which draw and which labels the count was made from.

``problems`` names every reader whose newest entry is not for the version in the code, or was not made from new
labels. ``tests/test_labelled_counts.py`` fails on any of them. An entry is written by the reader's own runner
(``run_duty_pattern_test.py count … --record DATE``), which first checks that the draw on the graph is the one in
``sample.json``.

A reader whose rules are changed while its ``METHOD_VERSION`` is left as it was is caught by ``reader_rules.py``
beside this file. ``NO_COUNT`` names the readers that have a version and no labelled count here, and why.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, NamedTuple

LAB = Path(__file__).parent
CORE = LAB.parents[1]
LABELS = {"builder": "labels_builder.json", "qa": "labels.json"}


class Question(NamedTuple):
    """The question a test's headline figures answer, and the groups of the draw it is asked of."""
    groups: tuple[str, ...]
    yes: Callable[[Mapping[str, Any]], bool]


QUESTIONS = {
    "subject_beside_duty_verb": Question(("marked", "marked_nynorsk", "unmarked"), lambda label: label["duty"] == "yes"),
    "words_of_a_right": Question(("candidates", "rights_not_candidates", "neither"),
                                 lambda label: label["right"] == "yes" and label.get("from_kommune") == "yes"),
}


# Readers with a version and no counts.json (issue #289). A line goes when the reader's labelled count comes.
NO_COUNT = {
    "hjemmel_i_in_text": "no labelled sample has been drawn",
    "eu_act_by_place_of_link": "QA's labels of version 1 are not in the repository; the API says that version 2 is not measured",
    "consultation_by_date": "a method under test that makes no link; its labels and its count are in run_consultation_date_test.py",
}

_CONSTANT = re.compile(r"((?:[A-Z]+_)*?)METHOD(_VERSION)?")


def reader_constant(name: str) -> bool:
    """Whether a name states a reader's method or version. A module with more than one reader puts a word before: HJEMMEL_METHOD."""
    return bool(_CONSTANT.fullmatch(name))


def stated_readers(root: Path = CORE) -> dict[str, tuple[Any, Path]]:
    """The version and the file of every reader under ``root``: a module that states a METHOD_VERSION, read without importing it."""
    found: dict[str, tuple[Any, Path]] = {}
    for path in sorted(root.rglob("*.py")):
        source = path.read_text("utf-8")
        if "METHOD_VERSION" not in source:
            continue
        stated: dict[str, Any] = {}
        for node in ast.parse(source).body:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
            for target in targets:
                if isinstance(target, ast.Name) and reader_constant(target.id):
                    stated[target.id] = node.value.value if isinstance(node.value, ast.Constant) else None
        for name in stated:
            if not name.endswith("_VERSION"):
                continue
            method = stated.get(name.removesuffix("_VERSION")) or f"(no METHOD in {path.relative_to(root)})"
            if method in found:
                raise ValueError(f"two modules state the method {method}")
            found[method] = (stated[name], path)
    return found


def declared_readers(root: Path = CORE) -> dict[str, Any]:
    """The method and version of every reader under ``root``."""
    return {method: version for method, (version, _) in stated_readers(root).items()}


def _load(path: Path) -> Any:
    return json.loads(path.read_text("utf-8"))


def fingerprint(path: Path) -> str:
    """A checksum of what a JSON file says. Spaces and the order of keys do not count as new labels."""
    return hashlib.sha256(json.dumps(_load(path), sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def entry_for(folder: Path, method: str, version: int, rests_on: Mapping[str, int], labelled_on: str) -> dict[str, Any]:
    """What ``counts.json`` says about the draw and the labels that stand in ``folder`` now."""
    question, sample = QUESTIONS[method], _load(folder / "sample.json")
    figures: dict[str, Any] = {}
    for reader, name in LABELS.items():
        labels = _load(folder / name)
        figures[reader] = {group: {"yes": sum(question.yes(labels[s]) for s in sample[group] if s in labels),
                                   "labelled": sum(s in labels for s in sample[group]), "drawn": len(sample[group])}
                           for group in question.groups}
    return {"method_version": version, "rests_on": dict(rests_on), "labelled_on": labelled_on, "sample": fingerprint(folder / "sample.json"),
            "labels": {reader: fingerprint(folder / name) for reader, name in LABELS.items()}, "pool": sample["_pool"], "figures": figures}


def problems_of(entries: list[dict[str, Any]], folder: Path, method: str, readers: Mapping[str, Any]) -> list[str]:
    """What is wrong with one reader's counts, given the versions stated in the code."""
    if not entries:
        return [f"{method}: no count is recorded"]
    newest, wrong = entries[-1], []
    versions = [e["method_version"] for e in entries]
    if versions != sorted(set(versions)):
        wrong.append(f"{method}: the versions in counts.json are not in rising order: {versions}")
    if newest["method_version"] != readers[method]:
        wrong.append(f"{method}: the reader is version {readers[method]} and the newest labelled count is for version {newest['method_version']}. "
                     "Draw a new sample, have it labelled, and record the count")
    for other, version in newest["rests_on"].items():
        if readers.get(other) != version:
            wrong.append(f"{method}: counted while {other} was version {version}; it is now version {readers.get(other)}, and this reader uses it")
    for reader in LABELS:
        if any(newest["labels"][reader] == earlier["labels"][reader] for earlier in entries[:-1]):
            wrong.append(f"{method}: the {reader} labels for version {newest['method_version']} are those of an earlier version")
    now = entry_for(folder, method, newest["method_version"], newest["rests_on"], newest["labelled_on"])
    if now != newest:
        parts = sorted(key for key in now if now[key] != newest.get(key))
        wrong.append(f"{method}: counts.json does not say what the draw and the labels beside it say ({', '.join(parts)})")
    if any(group["labelled"] != group["drawn"] for groups in now["figures"].values() for group in groups.values()):
        wrong.append(f"{method}: a drawn section has no label")
    return wrong


def problems(readers: Mapping[str, Any] | None = None, lab: Path = LAB) -> list[str]:
    """Every reader without a matching new labelled count. An empty list means each figure belongs to its reader."""
    readers = declared_readers() if readers is None else readers
    folders = {data["method"]: (path.parent, data["counts"]) for path in sorted(lab.glob("*/counts.json")) for data in [_load(path)]}
    wrong = [f"{method}: counts.json is there and no reader states this method" for method in folders if method not in readers]
    wrong += [f"{method}: counts.json is there, so its line in NO_COUNT must go" for method in folders if method in NO_COUNT]
    for method in readers:
        if method not in folders and method in NO_COUNT:
            continue
        if method not in folders:
            wrong.append(f"{method}: the reader states a METHOD_VERSION and has no counts.json")
        else:
            wrong += problems_of(folders[method][1], folders[method][0], method, readers)
    return wrong


def record(folder: Path, method: str, version: int, rests_on: Mapping[str, int], labelled_on: str) -> list[str]:
    """Write the count for ``version`` into ``counts.json``. Nothing is written when it would not hold."""
    path = folder / "counts.json"
    earlier = [e for e in (_load(path)["counts"] if path.exists() else []) if e["method_version"] != version]
    entries = [*earlier, entry_for(folder, method, version, rests_on, labelled_on)]
    wrong = problems_of(entries, folder, method, {**rests_on, method: version})
    if not wrong:
        path.write_text(json.dumps({"type": "labelled_counts", "method": method, "counts": entries}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return wrong


if __name__ == "__main__":
    found = problems()
    print("\n".join(found) or "ok: every reader has a labelled count for its version, or a stated reason for having none")
    raise SystemExit(1 if found else 0)
