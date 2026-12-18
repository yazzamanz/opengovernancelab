"""CONTRACT.md must carry YAML front matter. A file without it fails."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import contract_front_matter as cf  # noqa: E402

CONTRACT = ROOT / "docs" / "contract" / "CONTRACT.md"

VALID = """---
title: Open Governance Lab shared data contract
type: contract
date: "2026-12-18"
status: proposed
source: "Issue #3 draft"
related:
  issues: [3]
  prs: [21, 22, 26]
sources:
  - id: issue-3
    url: https://github.com/yazzamanz/opengovernancelab/issues/3
    kind: owner
---

# Body
"""


def test_repository_contract_has_front_matter():
    assert cf.check_contract(CONTRACT) == []
    text = CONTRACT.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "type: contract" in text.split("---", 2)[1]
    assert "status: proposed" in text.split("---", 2)[1]


def test_missing_file_fails(tmp_path: Path):
    errors = cf.check_contract(tmp_path / "CONTRACT.md")
    assert errors and "file is missing" in errors[0]


def test_missing_front_matter_fails():
    errors = cf.front_matter_errors("# Open Governance Lab\n\nNo front matter.\n")
    assert errors == ["missing YAML front matter"]


def test_unclosed_front_matter_fails():
    errors = cf.front_matter_errors("---\ntitle: x\n")
    assert errors == ["starts with --- but front matter is not closed"]


def test_empty_front_matter_fails():
    errors = cf.front_matter_errors("---\n{}\n---\n\n# x\n")
    assert any("type must be contract" in error for error in errors)
    assert any("source must be plain text" in error for error in errors)
    assert any("sources must be a non-empty list" in error for error in errors)


def test_valid_front_matter_passes():
    assert cf.front_matter_errors(VALID) == []


@pytest.mark.parametrize(
    "replacement, needle",
    [
        ("type: notes", "type must be contract"),
        ("status: published", "status "),
        ("source: 1", "source must be plain text"),
        ("kind: rumour", "kind "),
    ],
)
def test_bad_field_fails(replacement: str, needle: str):
    if replacement.startswith("kind:"):
        text = VALID.replace("kind: owner", replacement)
    elif replacement.startswith("source:"):
        text = VALID.replace('source: "Issue #3 draft"', "source: 1")
    else:
        old = replacement.split(":", 1)[0]
        text = VALID.replace(
            next(line for line in VALID.splitlines() if line.startswith(old + ":")),
            replacement,
        )
    errors = cf.front_matter_errors(text)
    assert any(needle in error for error in errors), errors


def test_related_list_fails():
    text = VALID.replace(
        "related:\n  issues: [3]\n  prs: [21, 22, 26]\n",
        "related: [3, 21]\n",
    )
    errors = cf.front_matter_errors(text)
    assert any("related must be a mapping" in error for error in errors)


def test_cli_on_repository_root_passes():
    assert cf.main([str(ROOT)]) == 0


def test_cli_on_tree_without_contract_fails(tmp_path: Path):
    assert cf.main([str(tmp_path)]) == 1
