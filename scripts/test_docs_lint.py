"""Failing cases for every docs-lint rule.

Fixtures pr21-lab.md, pr22-adr.md and pr24-notes.md are the files from those
pull requests. pr24-notes.md is the copy merged to main (front matter status
draft). The law-graph suite does not collect this file.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "scripts" / "fixtures"
sys.path.insert(0, str(REPO / "scripts"))

import docs_lint  # noqa: E402

NOTES_ROW = (
    "| [docs/notes/project-knowledge-base.md](notes/project-knowledge-base.md) "
    "| notes | draft | 2026-12-18 | PRs #21, #22, #25 |"
)


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _index(*rows: str) -> str:
    body = "\n".join(rows)
    return (
        "# Documentation index\n\n"
        "Rows stay listed after this sentence.\n\n"
        "| Path | Type | Status | Date | Related issues / PRs |\n"
        "| --- | --- | --- | --- | --- |\n"
        f"{body}\n"
    )


def _design(status: str = "draft", date: str = "2026-12-18", kind: str = "government") -> str:
    return f"""---
title: Example design
type: design
date: {date}
status: {status}
related:
  issues: [3]
  prs: [21]
sources:
  - id: example
    url: https://example.org/spec
    kind: {kind}
---

# Example design

See [the note](../note.md).
"""


def _tree(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/architecture.md", "# Architecture\n")
    _write(root, "docs/INDEX.md", _index(
        "| [docs/architecture.md](architecture.md) | architecture | — | 2026-12-18 | — |"
    ))
    return root


def _add_row(root: Path, row: str) -> None:
    index = root / "docs" / "INDEX.md"
    text = index.read_text(encoding="utf-8")
    if not row.endswith("\n"):
        row += "\n"
    index.write_text(text + row, encoding="utf-8")


def _errors(root: Path) -> str:
    return "\n".join(docs_lint.lint(root).errors)


def test_repository_passes() -> None:
    report = docs_lint.lint(REPO)
    assert report.errors == [], report.errors
    text = (REPO / "docs" / "INDEX.md").read_text(encoding="utf-8")
    assert NOTES_ROW in text


def test_cli_exits_zero_and_one(tmp_path: Path) -> None:
    ok = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "docs_lint.py")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr
    root = _tree(tmp_path)
    _write(root, "docs/design/sneaky.md", "# No front matter\n")
    bad = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "docs_lint.py"), str(root)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert bad.returncode == 1
    assert "front matter is required" in bad.stdout


def test_unindexed_governed_file_without_front_matter_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/design/sneaky.md", "# Sneaky\n\nNo front matter.\n")
    joined = _errors(root)
    assert "docs/design/sneaky.md: front matter is required" in joined
    assert "docs/design/sneaky.md: is not listed in docs/INDEX.md" in joined


def test_real_adr_table_is_not_accepted_as_loose_status(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    destination = root / "docs" / "adr" / "0001-national-core-vs-tenant-configuration.md"
    destination.parent.mkdir(parents=True)
    shutil.copy(FIXTURES / "pr22-adr.md", destination)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(root, "Lovgraf_Norge_Digdir_Strategi.pdf", "%PDF\n")
    joined = _errors(root)
    assert "is not an exact status word" in joined
    assert "missing a Related row" in joined


def test_adr_table_with_exact_fields_passes(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | proposed |
| **Date** | 2026-12-18 |
| **Related** | issues #22; PRs #22 |

See [the note](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).
""",
    )
    _add_row(
        root,
        "| [docs/adr/0001-national-core-vs-tenant-configuration.md]"
        "(adr/0001-national-core-vs-tenant-configuration.md) "
        "| adr | proposed | 2026-12-18 | issues #22; PRs #22 |",
    )
    assert docs_lint.lint(root).errors == []


def test_metadata_table_is_rejected_outside_the_adr_path(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/design/table-only.md",
        """# Design

| | |
| --- | --- |
| **Status** | draft |
| **Date** | 2026-12-18 |
| **Related** | — |
""",
    )
    assert "front matter is required" in _errors(root)


def test_adr_table_must_be_the_first_block(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

A paragraph sits before the table.

| | |
| --- | --- |
| **Status** | proposed |
| **Date** | 2026-12-18 |
| **Related** | — |
""",
    )
    assert "metadata table must be the first block" in _errors(root)


def test_adr_status_must_be_an_exact_word(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | Accepted by nobody |
| **Date** | 2026-12-18 |
| **Related** | — |
""",
    )
    joined = _errors(root)
    assert "Accepted by nobody" in joined
    assert "is not an exact status word" in joined


def test_adr_table_requires_a_date_row(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | proposed |
| **Related** | — |
""",
    )
    assert "missing a Date row" in _errors(root)


def test_adr_related_must_match_the_index(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | proposed |
| **Date** | 2026-12-18 |
| **Related** | issues #1; PRs #22 |

See [the note](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).
""",
    )
    _add_row(
        root,
        "| [docs/adr/0001-national-core-vs-tenant-configuration.md]"
        "(adr/0001-national-core-vs-tenant-configuration.md) "
        "| adr | proposed | 2026-12-18 | issues #22; PRs #22 |",
    )
    assert "related issues/PRs do not match the metadata table" in _errors(root)


def test_merged_notes_file_passes_with_draft_front_matter(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(root, "core/agents/law_graph_agent/mission.md", "mission\n")
    destination = root / "docs" / "notes" / "project-knowledge-base.md"
    destination.parent.mkdir(parents=True)
    shutil.copy(FIXTURES / "pr24-notes.md", destination)
    _add_row(root, NOTES_ROW)
    assert docs_lint.lint(root).errors == [], docs_lint.lint(root).errors


def test_notes_type_is_governed(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/notes/project-note.md",
        """---
title: Project note
type: notes
date: 2026-12-18
status: draft
---

# Project note

See [the note](../note.md).
""",
    )
    _write(root, "docs/note.md", "note\n")
    _add_row(
        root,
        "| [docs/notes/project-note.md](notes/project-note.md) | notes | draft | 2026-12-18 | — |",
    )
    assert docs_lint.lint(root).errors == []
    _write(root, "docs/notes/unlisted.md", "# Knowledge base\n\nNo front matter.\n")
    joined = _errors(root)
    assert "docs/notes/unlisted.md: front matter is required" in joined


def test_subfolder_and_uppercase_suffix_are_governed(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/design/sub/x.md", "# Nested\n")
    _write(root, "docs/design/UPPER.MD", "# Upper\n")
    joined = _errors(root)
    assert "docs/design/sub/x.md: front matter is required" in joined
    assert "docs/design/UPPER.MD: front matter is required" in joined


def test_invalid_calendar_date_is_reported(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/design/bad-date.md", _design(date="2026-02-30"))
    _add_row(
        root,
        "| [docs/design/bad-date.md](design/bad-date.md) | design | draft | 2026-02-30 | issues #3; PRs #21 |",
    )
    joined = _errors(root)
    assert "docs/design/bad-date.md:" in joined
    assert "not a real calendar date" in joined


def test_index_keeps_a_row_after_prose(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/kept.md", _design())
    _write(
        root,
        "docs/INDEX.md",
        """# Documentation index

| Path | Type | Status | Date | Related issues / PRs |
| --- | --- | --- | --- | --- |
| [docs/architecture.md](architecture.md) | architecture | — | 2026-12-18 | — |

This sentence used to end the table.

| [docs/design/kept.md](design/kept.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |
""",
    )
    _write(root, "docs/architecture.md", "# Architecture\n")
    assert docs_lint.lint(root).errors == [], docs_lint.lint(root).errors


def test_broken_relative_link_and_status_mismatch(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/design/extra.md", _design().replace("../note.md", "missing.md"))
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | accepted | 2026-12-18 | issues #3; PRs #21 |",
    )
    joined = _errors(root)
    assert "does not resolve" in joined
    assert "status 'accepted' does not match front matter 'draft'" in joined


def test_bad_source_kind_and_folder_mismatch(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design(kind="academic").replace("type: design", "type: research", 1))
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | research | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    joined = _errors(root)
    assert "kind 'academic'" in joined
    assert "does not match folder design" in joined


def test_private_canvas_url_fails_anywhere_under_docs(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/lab/results/note.md", "https://cursor.com/canvas/private\n")
    assert "private-canvas URL" in _errors(root)


def test_title_is_required(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design().replace("title: Example design", "title: ''", 1))
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert "title must be a non-empty string" in _errors(root)


def test_type_must_be_allowed(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design().replace("type: design", "type: banana", 1))
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert "type 'banana' is not one of" in _errors(root)


def test_front_matter_type_must_match_folder(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design().replace("type: design", "type: research", 1))
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert "type 'research' does not match folder design" in _errors(root)


def test_status_must_be_allowed(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design(status="waffle"))
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert "status 'waffle' is not one of" in _errors(root)


def test_date_must_be_yyyy_mm_dd(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design(date="'18 Dec 2026'"))
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert "date must be YYYY-MM-DD" in _errors(root)


def test_source_id_url_and_duplicates(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    body = _design().replace(
        """  - id: example
    url: https://example.org/spec
    kind: government
""",
        """  - id: Not A Slug
    url: notaurl
    kind: government
  - id: example
    url: https://example.org/spec
    kind: government
  - id: example
    url: https://example.org/other
    kind: owner
""",
    )
    _write(root, "docs/design/extra.md", body)
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    joined = _errors(root)
    assert ".id must be a lowercase slug" in joined
    assert ".url must be an http(s) URL" in joined
    assert "duplicate source id 'example'" in joined


def test_index_date_must_match_front_matter(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design())
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-19 | issues #3; PRs #21 |",
    )
    assert "date '2026-12-19' does not match front matter '2026-12-18'" in _errors(root)


def test_index_related_must_match_front_matter(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design())
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #4; PRs #21 |",
    )
    assert "related issues/PRs do not match front matter" in _errors(root)


def test_missing_index_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    (root / "docs" / "INDEX.md").unlink()
    assert "docs/INDEX.md is missing" in _errors(root)


def test_duplicate_index_rows_are_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design())
    row = "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |"
    _add_row(root, row)
    _add_row(root, row)
    assert "duplicate path docs/design/extra.md" in _errors(root)


def test_angle_bracket_link_resolves(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    text = _design().replace("[the note](../note.md)", "[the note](<../note.md>)")
    _write(root, "docs/design/extra.md", text)
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert docs_lint.lint(root).errors == [], docs_lint.lint(root).errors


def test_index_path_may_not_escape_the_repository(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/INDEX.md",
        """# Documentation index

| Path | Type | Status | Date | Related issues / PRs |
| --- | --- | --- | --- | --- |
| docs/../../outside.md | design | draft | 2026-12-18 | — |
""",
    )
    assert "must stay inside the repository" in _errors(root)


def test_index_ignores_a_pipe_line_before_the_header(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design())
    _write(root, "docs/architecture.md", "# Architecture\n")
    _write(
        root,
        "docs/INDEX.md",
        """# Documentation index

| not a header |
| Path | Type | Status | Date | Related issues / PRs |
| --- | --- | --- | --- | --- |
| [docs/architecture.md](architecture.md) | architecture | — | 2026-12-18 | — |
| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |
""",
    )
    assert docs_lint.lint(root).errors == [], docs_lint.lint(root).errors


def test_adr_table_may_omit_the_title(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 2026-12-18 |
| **Related** | issues #22; PRs #22 |

See [the note](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).
""",
    )
    _add_row(
        root,
        "| [docs/adr/0001-national-core-vs-tenant-configuration.md]"
        "(adr/0001-national-core-vs-tenant-configuration.md) "
        "| adr | proposed | 2026-12-18 | issues #22; PRs #22 |",
    )
    assert docs_lint.lint(root).errors == [], docs_lint.lint(root).errors


def test_adr_table_can_start_on_the_status_row(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """| **Status** | Proposed |
| **Date** | 2026-12-18 |
| **Related** | issues #22; PRs #22 |

See [the note](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).
""",
    )
    _add_row(
        root,
        "| [docs/adr/0001-national-core-vs-tenant-configuration.md]"
        "(adr/0001-national-core-vs-tenant-configuration.md) "
        "| adr | proposed | 2026-12-18 | issues #22; PRs #22 |",
    )
    assert docs_lint.lint(root).errors == [], docs_lint.lint(root).errors


def test_index_reports_a_missing_column(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/architecture.md", "# Architecture\n")
    _write(
        root,
        "docs/INDEX.md",
        """# Documentation index

| Path | Type | Status | Related issues / PRs |
| --- | --- | --- | --- |
| [docs/architecture.md](architecture.md) | architecture | — | — |
""",
    )
    assert "docs/INDEX.md: table is missing a date column" in _errors(root)


def test_index_link_keeps_a_trailing_angle_bracket(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    name = "extra.md>"
    _write(root, f"docs/design/{name}", _design())
    _add_row(
        root,
        f"| [docs/design/{name}](design/{name}) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert docs_lint.lint(root).errors == [], docs_lint.lint(root).errors


def test_unlabeled_related_numbers_are_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/architecture.md", "# Architecture\n")
    _write(
        root,
        "docs/INDEX.md",
        """# Documentation index

| Path | Type | Status | Date | Related issues / PRs |
| --- | --- | --- | --- | --- |
| [docs/architecture.md](architecture.md) | architecture | — | 2026-12-18 | 21 |
""",
    )
    assert "not labelled issues or PRs" in _errors(root)


def test_adr_index_type_must_be_adr(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 2026-12-18 |
| **Related** | issues #22; PRs #22 |

See [the note](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).
""",
    )
    _add_row(
        root,
        "| [docs/adr/0001-national-core-vs-tenant-configuration.md]"
        "(adr/0001-national-core-vs-tenant-configuration.md) "
        "| design | proposed | 2026-12-18 | issues #22; PRs #22 |",
    )
    assert "does not match folder adr" in _errors(root)


def test_index_type_is_required(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design())
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) |  | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert "path and type are required" in _errors(root)


def test_boolean_is_not_an_issue_number(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    text = _design().replace("issues: [3]", "issues: [true]", 1)
    _write(root, "docs/design/extra.md", text)
    _add_row(
        root,
        "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #1; PRs #21 |",
    )
    assert "related.issues must be a list of integers" in _errors(root)


def test_non_markdown_files_are_not_scanned_for_links(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/lab/results/note.json", "See [missing](missing.md).\n")
    assert docs_lint.lint(root).errors == []


def _indexed_design(root: Path, body: str, row: str | None = None) -> None:
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", body)
    _add_row(
        root,
        row
        or "| [docs/design/extra.md](design/extra.md) | design | draft | 2026-12-18 | issues #3; PRs #21 |",
    )


def test_missing_docs_directory_is_an_error(tmp_path: Path) -> None:
    assert docs_lint.lint(tmp_path).errors == ["docs/ is missing"]


def test_link_outside_the_repository_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(root, _design().replace("../note.md", "../../../outside.md"))
    assert "points outside the repository" in _errors(root)


def test_absolute_link_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(root, _design().replace("../note.md", "/etc/passwd"))
    assert "is absolute" in _errors(root)


def test_source_must_be_plain_text(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(root, _design().replace("date: 2026-12-18", "date: 2026-12-18\nsource: 1", 1))
    assert "source must be plain text" in _errors(root)


def test_related_must_be_a_mapping(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(root, _design().replace("related:\n  issues: [3]\n  prs: [21]\n", "related: [3]\n"))
    assert "related must be a mapping" in _errors(root)


def test_related_rejects_unknown_keys(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(
        root,
        _design().replace("related:\n  issues: [3]\n  prs: [21]\n", "related:\n  foo: [1]\n"),
    )
    assert "related has unknown keys" in _errors(root)


def test_sources_must_be_a_list(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    body = _design().replace(
        """sources:
  - id: example
    url: https://example.org/spec
    kind: government
""",
        "sources:\n  id: example\n",
    )
    _indexed_design(root, body)
    assert "sources must be a list" in _errors(root)


def test_source_entry_must_be_a_mapping(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    body = _design().replace(
        """sources:
  - id: example
    url: https://example.org/spec
    kind: government
""",
        "sources:\n  - example\n",
    )
    _indexed_design(root, body)
    assert "sources[1] must be a mapping" in _errors(root)


def test_adr_index_status_must_match_the_table(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 2026-12-18 |
| **Related** | issues #22; PRs #22 |

See [the note](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).
""",
    )
    _add_row(
        root,
        "| [docs/adr/0001-national-core-vs-tenant-configuration.md]"
        "(adr/0001-national-core-vs-tenant-configuration.md) "
        "| adr | draft | 2026-12-18 | issues #22; PRs #22 |",
    )
    assert "status 'draft' does not match metadata table 'proposed'" in _errors(root)


def test_adr_index_date_must_match_the_table(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 2026-12-18 |
| **Related** | issues #22; PRs #22 |

See [the note](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).
""",
    )
    _add_row(
        root,
        "| [docs/adr/0001-national-core-vs-tenant-configuration.md]"
        "(adr/0001-national-core-vs-tenant-configuration.md) "
        "| adr | proposed | 2026-12-19 | issues #22; PRs #22 |",
    )
    assert "date '2026-12-19' does not match metadata table '2026-12-18'" in _errors(root)


def test_index_type_must_match_folder_on_its_own(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(
        root,
        _design(),
        "| [docs/design/extra.md](design/extra.md) | research | draft | 2026-12-18 | issues #3; PRs #21 |",
    )
    assert "docs/INDEX.md: docs/design/extra.md type 'research' does not match folder design" in _errors(root)


def test_index_type_must_match_front_matter_on_its_own(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(root, _design().replace("type: design", "type: research", 1))
    assert "does not match front matter 'research'" in _errors(root)


def test_unclosed_front_matter_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(root, "---\ntitle: Example design\ntype: design\n")
    assert "starts with --- but front matter is not closed" in _errors(root)


def test_front_matter_must_be_a_mapping(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(root, "---\n- just a list\n---\n# Example\n")
    assert "front matter must be a mapping" in _errors(root)


def test_invalid_yaml_front_matter_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _indexed_design(root, "---\ntitle: [\n---\n# Example\n")
    assert "front matter YAML is invalid" in _errors(root)


def test_adr_table_requires_a_status_row(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Date** | 2026-12-18 |
| **Related** | — |
""",
    )
    assert "metadata table is missing a Status row" in _errors(root)


def test_invalid_utf8_outside_a_convention_folder(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    (root / "docs" / "stray.md").write_bytes(b"\xff\xfe not utf-8\n")
    assert "docs/stray.md: is not valid UTF-8" in _errors(root)


def test_invalid_utf8_convention_file_is_not_listed(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    path = root / "docs" / "notes" / "bad.md"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"# \xff\xfe\n")
    assert "docs/notes/bad.md: is not listed in docs/INDEX.md" in _errors(root)


def test_index_row_for_a_missing_file_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _add_row(
        root,
        "| [docs/design/missing.md](design/missing.md) | design | draft | 2026-12-18 | — |",
    )
    assert "docs/INDEX.md: lists docs/design/missing.md, which is not a file" in _errors(root)


def test_adr_date_cell_must_be_exact(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 18 Dec 2026 |
| **Related** | — |
""",
    )
    assert "metadata table Date row must be an exact YYYY-MM-DD" in _errors(root)


def test_adr_related_cell_must_be_labelled(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "docs/adr/0001-national-core-vs-tenant-configuration.md",
        """# ADR title

| | |
| --- | --- |
| **Status** | Proposed |
| **Date** | 2026-12-18 |
| **Related** | 22 |
""",
    )
    assert "metadata table related is invalid" in _errors(root)


def test_index_requires_a_related_column(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/architecture.md", "# Architecture\n")
    _write(
        root,
        "docs/INDEX.md",
        """# Documentation index

| Path | Type | Status | Date |
| --- | --- | --- | --- |
| [docs/architecture.md](architecture.md) | architecture | — | 2026-12-18 |
""",
    )
    assert "docs/INDEX.md: table is missing a related column" in _errors(root)


def test_index_without_a_table_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/INDEX.md", "# Documentation index\n\nNo table here.\n")
    assert "docs/INDEX.md: no table with columns Path, Type, Status, Date" in _errors(root)


def test_unlisted_front_matter_is_an_error(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/design/extra.md", _design())
    assert "has front matter" not in _errors(root)
    assert "docs/design/extra.md: is not listed in docs/INDEX.md" in _errors(root)
