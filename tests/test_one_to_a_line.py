"""Lists that every new page adds to are kept one entry to a line, in alphabetical order (issue #620).

On one long line, two pull requests that each add a page always conflict, and approved work must be merged and tested again."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHARE = (ROOT / "site/portal/src/share.js").read_text("utf-8")


def _entries(text: str, start: str, end: str) -> list[str]:
    a = text.index(start) + len(start)
    return [line.strip().rstrip(",") for line in text[a:text.index(end, a)].splitlines() if line.strip()]


@pytest.mark.parametrize("name", ["PLAIN_LISTS", "MENU_OF", "AREA_OF"])
def test_a_list_by_address_has_one_address_to_a_line(name: str):
    entries = _entries(SHARE, f"const {name} = {{\n", "\n};")
    keys = [re.fullmatch(r'"?([a-z-]*)"?: "[a-z-]+"', entry) for entry in entries]
    assert all(keys), entries
    names = [key.group(1) for key in keys]
    assert names == sorted(set(names))


def test_the_router_has_one_address_to_a_line():
    lines = _entries(SHARE, "  const go = ", "(shown = \"\", home())")
    names = [re.fullmatch(r'(?:: )?name === "([a-z-]+)" \? .+', line) for line in lines if line != ":"]
    assert all(names), lines
    found = [name.group(1) for name in names]
    assert found == sorted(set(found)) and len(found) == SHARE[SHARE.index("  const go = "):SHARE.index("  go.then(")].count('name === "')


def test_the_builds_steps_and_the_paged_lists_stand_one_to_a_line():
    build = (ROOT / "core/publish/ogl_publish/__main__.py").read_text("utf-8")
    steps = _entries(build, "from .steps import (  # one to a line, in alphabetical order (issue #620)\n", "\n    )")
    check = (ROOT / "scripts/check_export.py").read_text("utf-8")
    paged = _entries(check, "PAGED = (\n", "\n)")
    assert len(steps) > 20 and steps == sorted(set(steps)) and all(step.isidentifier() for step in steps)
    assert len(paged) > 5 and paged == sorted(set(paged)) and all(re.fullmatch(r'"/[a-z-]+"', route) for route in paged)
