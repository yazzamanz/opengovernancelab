#!/usr/bin/env python3
"""Fail when docs/contract/CONTRACT.md has no usable YAML front matter.

PR #25's scripts/docs_lint.py is not on main. This check covers the shared
data contract only, and it uses the same required fields as that convention
(type, status, date, source, related, labelled sources). It does not require
docs/INDEX.md, which is also not on main.
"""

from __future__ import annotations

import datetime
import re
import sys
from pathlib import Path

import yaml


class DuplicateKeyError(Exception):
    """Front matter repeats a YAML key. PyYAML would otherwise keep the last one."""

    def __init__(self, key: object) -> None:
        self.key = key
        super().__init__(key)


class UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate keys instead of keeping the last value."""


def _construct_unique_mapping(loader: yaml.SafeLoader, node: yaml.Node) -> dict:
    loader.flatten_mapping(node)
    mapping: dict = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=False)
        if key in mapping:
            raise DuplicateKeyError(key)
        mapping[key] = loader.construct_object(value_node, deep=False)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)

ALLOWED_STATUS = {"draft", "proposed", "accepted", "superseded", "rejected"}
ALLOWED_KINDS = {"independent", "government", "vendor", "owner"}
SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
FRONT = re.compile(r"\A---[ \t]*\r?\n(.*?\r?\n)---[ \t]*\r?\n", re.DOTALL)
CANVAS_NEEDLE = "cursor.com/canvas"

# The contract this repository publishes for issue #3.
REQUIRED_ISSUES = {3}
REQUIRED_PRS = {21, 22, 26}


def front_matter_errors(text: str) -> list[str]:
    """Return errors. An empty list means the front matter is present and valid."""
    if text.startswith("\ufeff"):
        text = text[1:]
    if CANVAS_NEEDLE in text.lower():
        return ["contains a private-canvas URL"]
    if not text.startswith("---"):
        return ["missing YAML front matter"]
    match = FRONT.match(text)
    if not match:
        return ["starts with --- but front matter is not closed"]
    try:
        loaded = yaml.load(match.group(1), Loader=UniqueKeyLoader)
    except DuplicateKeyError as exc:
        return [f"duplicate YAML key {exc.key!r}"]
    except yaml.YAMLError as exc:
        return [f"front matter YAML is invalid ({exc.__class__.__name__})"]
    except ValueError:
        # An unquoted impossible date (2026-02-30) raises from the timestamp
        # constructor. Report it. Do not traceback.
        return ["date must be YYYY-MM-DD"]
    if not isinstance(loaded, dict):
        return ["front matter must be a mapping"]
    return _validate(loaded)


def check_contract(path: Path) -> list[str]:
    if not path.is_file():
        return [f"{path.as_posix()}: file is missing"]
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [f"{path.as_posix()}: is not valid UTF-8"]
    return [f"{path.as_posix()}: {message}" for message in front_matter_errors(text)]


def _validate(data: dict) -> list[str]:
    errors: list[str] = []
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("title must be a non-empty string")
    if data.get("type") != "contract":
        errors.append("type must be contract")
    status = data.get("status")
    if status not in ALLOWED_STATUS:
        errors.append(
            f"status {status!r} is not one of {', '.join(sorted(ALLOWED_STATUS))}"
        )
    if _as_date(data.get("date")) is None:
        errors.append("date must be YYYY-MM-DD")
    source = data.get("source")
    if not isinstance(source, str) or not source.strip():
        errors.append("source must be plain text")
    errors.extend(_related_errors(data.get("related")))
    errors.extend(_sources_errors(data.get("sources")))
    return errors


def _related_errors(related: object) -> list[str]:
    if not isinstance(related, dict):
        return ["related must be a mapping of issues and prs"]
    errors: list[str] = []
    unknown = sorted(set(related) - {"issues", "prs"})
    if unknown:
        errors.append(f"related has unknown keys: {', '.join(unknown)}")
    try:
        issues = _int_set(related.get("issues"))
    except ValueError:
        errors.append("related.issues must be a list of integers")
        issues = set()
    try:
        prs = _int_set(related.get("prs"))
    except ValueError:
        errors.append("related.prs must be a list of integers")
        prs = set()
    missing_issues = sorted(REQUIRED_ISSUES - issues)
    missing_prs = sorted(REQUIRED_PRS - prs)
    if missing_issues:
        errors.append(f"related.issues is missing {missing_issues}")
    if missing_prs:
        errors.append(f"related.prs is missing {missing_prs}")
    return errors


def _sources_errors(sources: object) -> list[str]:
    if not isinstance(sources, list) or not sources:
        return ["sources must be a non-empty list of labelled sources"]
    errors: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(sources, start=1):
        where = f"sources[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be a mapping")
            continue
        sid = item.get("id")
        if not isinstance(sid, str) or not SLUG.fullmatch(sid):
            errors.append(f"{where}.id must be a lowercase slug")
        elif sid in seen:
            errors.append(f"duplicate source id {sid!r}")
        else:
            seen.add(sid)
        url = item.get("url")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            errors.append(f"{where}.url must be an http(s) URL")
        kind = item.get("kind")
        if kind not in ALLOWED_KINDS:
            errors.append(
                f"{where}.kind {kind!r} is not one of {', '.join(sorted(ALLOWED_KINDS))}"
            )
    return errors


def _as_date(value: object) -> str | None:
    if isinstance(value, datetime.datetime):
        return None
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, str) and DATE.fullmatch(value):
        try:
            datetime.date.fromisoformat(value)
        except ValueError:
            return None
        return value
    return None


def _int_set(value: object) -> set[int]:
    if not isinstance(value, list):
        raise ValueError
    numbers: set[int] = set()
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValueError
        numbers.add(item)
    return numbers


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0]) if args else Path(__file__).resolve().parents[1]
    path = root / "docs" / "contract" / "CONTRACT.md"
    errors = check_contract(path)
    for error in errors:
        print(error)
    if errors:
        print(f"contract-front-matter: {len(errors)} error(s)", file=sys.stderr)
        return 1
    print("contract-front-matter: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
