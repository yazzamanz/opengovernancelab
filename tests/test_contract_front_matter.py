"""CONTRACT.md must carry YAML front matter. A file without it fails.

Each negative case below is the test that kills one hand mutant of
scripts/contract_front_matter.py. The mutant list is the QA set of 16.
"""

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
    assert any("title must be a non-empty string" in error for error in errors)
    assert any("source must be plain text" in error for error in errors)
    assert any("sources must be a non-empty list" in error for error in errors)


def test_valid_front_matter_passes():
    assert cf.front_matter_errors(VALID) == []


def test_canvas_url_fails():
    text = VALID.replace("# Body\n", "See cursor.com/canvas/private\n")
    assert cf.front_matter_errors(text) == ["contains a private-canvas URL"]


def test_bom_is_accepted():
    assert cf.front_matter_errors("\ufeff" + VALID) == []


def test_impossible_quoted_date_is_an_error():
    text = VALID.replace('date: "2026-12-18"', 'date: "2026-02-30"')
    errors = cf.front_matter_errors(text)
    assert any("date must be YYYY-MM-DD" in error for error in errors)


def test_impossible_unquoted_date_does_not_raise():
    text = VALID.replace('date: "2026-12-18"', "date: 2026-02-30")
    errors = cf.front_matter_errors(text)
    assert any("date must be YYYY-MM-DD" in error for error in errors)


def test_required_issue_is_checked():
    text = VALID.replace("issues: [3]", "issues: [9]")
    errors = cf.front_matter_errors(text)
    assert any("related.issues is missing" in error for error in errors)


def test_required_pr_is_checked():
    text = VALID.replace("prs: [21, 22, 26]", "prs: [21, 22]")
    errors = cf.front_matter_errors(text)
    assert any("related.prs is missing" in error for error in errors)


def test_source_id_must_be_a_lowercase_slug():
    text = VALID.replace("id: issue-3", "id: Not_A_Slug", 1)
    errors = cf.front_matter_errors(text)
    assert any("must be a lowercase slug" in error for error in errors)


def test_source_entry_must_be_a_mapping():
    text = VALID.replace(
        "sources:\n"
        "  - id: issue-3\n"
        "    url: https://github.com/yazzamanz/opengovernancelab/issues/3\n"
        "    kind: owner\n",
        "sources:\n  - just-a-string\n",
    )
    errors = cf.front_matter_errors(text)
    assert any("must be a mapping" in error for error in errors)


def test_date_pattern_rejects_compact_iso():
    text = VALID.replace('date: "2026-12-18"', 'date: "20261218"')
    errors = cf.front_matter_errors(text)
    assert any("date must be YYYY-MM-DD" in error for error in errors)


def test_duplicate_source_id_fails():
    extra = (
        "  - id: issue-3\n"
        "    url: https://example.com/again\n"
        "    kind: government\n"
    )
    text = VALID.replace("kind: owner\n", "kind: owner\n" + extra, 1)
    errors = cf.front_matter_errors(text)
    assert any("duplicate source id" in error for error in errors)


def test_url_scheme_is_checked():
    text = VALID.replace(
        "https://github.com/yazzamanz/opengovernancelab/issues/3",
        "ftp://example.com/contract",
    )
    errors = cf.front_matter_errors(text)
    assert any("url must be an http(s) URL" in error for error in errors)


def test_unknown_related_key_fails():
    text = VALID.replace("related:\n", "related:\n  note: leftover\n")
    errors = cf.front_matter_errors(text)
    assert any("unknown keys" in error for error in errors)


def test_title_must_be_a_non_empty_string():
    text = VALID.replace(
        "title: Open Governance Lab shared data contract\n",
        'title: ""\n',
    )
    errors = cf.front_matter_errors(text)
    assert errors == ["title must be a non-empty string"]


def test_non_mapping_front_matter_fails():
    text = "---\n- just\n- a\n- list\n---\n\n# x\n"
    assert cf.front_matter_errors(text) == ["front matter must be a mapping"]


def test_bool_is_not_an_integer():
    text = VALID.replace("issues: [3]", "issues: [true]")
    errors = cf.front_matter_errors(text)
    assert any("related.issues must be a list of integers" in error for error in errors)


def test_datetime_is_not_a_date():
    text = VALID.replace('date: "2026-12-18"', "date: 2026-12-18T11:31:00Z")
    errors = cf.front_matter_errors(text)
    assert any("date must be YYYY-MM-DD" in error for error in errors)


def test_empty_sources_list_fails():
    text = VALID.replace(
        "sources:\n"
        "  - id: issue-3\n"
        "    url: https://github.com/yazzamanz/opengovernancelab/issues/3\n"
        "    kind: owner\n",
        "sources: []\n",
    )
    errors = cf.front_matter_errors(text)
    assert any("sources must be a non-empty list" in error for error in errors)


def test_non_utf8_file_fails(tmp_path: Path):
    path = tmp_path / "CONTRACT.md"
    path.write_bytes(b"\xff\xfe\x00 not utf-8")
    errors = cf.check_contract(path)
    assert any("not valid UTF-8" in error for error in errors)


def test_duplicate_yaml_key_fails():
    text = VALID.replace(
        "title: Open Governance Lab shared data contract\n",
        "title: One\ntitle: Two\n",
    )
    errors = cf.front_matter_errors(text)
    assert any("duplicate YAML key" in error for error in errors)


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
