"""Tests for scripts/docs_lint.py.

The default pytest paths in pyproject.toml stay on the law-graph suite.
This file is run by the docs-lint workflow.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import docs_lint  # noqa: E402


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _index(*rows: str) -> str:
    body = "\n".join(rows)
    return (
        "# Documentation index\n\n"
        "| Path | Type | Status | Date | Related issues / PRs |\n"
        "| --- | --- | --- | --- | --- |\n"
        f"{body}\n"
    )


def _design(status: str = "draft", kind: str = "government") -> str:
    return f"""---
title: Example design
type: design
date: 2026-12-18
status: {status}
source: voice discussion 18 Dec 2026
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


ADR = """# ADR: National core vs tenant configuration model for kommune deployment

| | |
| --- | --- |
| **Status** | **Proposed** — the deployment model below is a hypothesis to validate, not a settled decision. |
| **Date** | 2026-12-18 |
| **Discussion** | Design discussion with the repository owner on 18 December 2026 |

See
[`Lovgraf_Norge_Digdir_Strategi.pdf`](../../Lovgraf_Norge_Digdir_Strategi.pdf)
and
[`Lovgraf_Norge_Digdir_Strategi.NOTE.md`](../../Lovgraf_Norge_Digdir_Strategi.NOTE.md).

## Principle: Openness as counterweight and risk

See [Principle: Openness as counterweight and risk](#principle-openness-as-counterweight-and-risk).
"""

LAB = """# Public services connector: lab runs, 18 December 2026

Raw measurements are in [`results/`](results/).
"""


def _stage_repo(tmp_path: Path) -> Path:
    """Copy of this branch plus the two pre-convention documents."""
    root = tmp_path / "repo"
    shutil.copytree(REPO / "docs", root / "docs")
    _write(root, "scripts/docs_lint.py", "# stub\n")
    _write(root, ".github/workflows/docs-lint.yml", "name: docs-lint\n")
    _write(root, "Lovgraf_Norge_Digdir_Strategi.NOTE.md", "note\n")
    _write(root, "Lovgraf_Norge_Digdir_Strategi.pdf", "%PDF\n")
    _write(root, "docs/adr/0001-national-core-vs-tenant-configuration.md", ADR)
    _write(root, "docs/lab/public-services-lab-2026-12-18.md", LAB)
    _write(root, "docs/lab/results/norway.json", "{}\n")
    architecture = (root / "docs" / "architecture.md").read_text(encoding="utf-8")
    needle = "## Five-layer stack (charter proposal)"
    insert = (
        "## Decisions\n\n"
        "- [ADR 0001](adr/0001-national-core-vs-tenant-configuration.md)\n\n"
        + needle
    )
    architecture = architecture.replace(needle, insert, 1)
    _write(root, "docs/architecture.md", architecture)
    return root


def test_repository_passes() -> None:
    report = docs_lint.lint(REPO)
    assert report.errors == []
    assert report.notes == []


def test_cli_on_repository() -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "docs_lint.py")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "docs-lint: ok" in proc.stdout


def test_incoming_adr_and_lab_are_not_failed(tmp_path: Path) -> None:
    root = _stage_repo(tmp_path)
    report = docs_lint.lint(root)
    assert report.errors == []
    assert any(note.startswith("docs/adr/0001-") for note in report.notes)
    assert any("docs/lab/public-services-lab-2026-12-18.md" in note for note in report.notes)


def _add_index_row(root: Path, row: str) -> None:
    index = (root / "docs" / "INDEX.md").read_text(encoding="utf-8")
    marker = "issues #6, #8, #9, #23; PR #21 |\n"
    if marker not in index:
        raise AssertionError("index marker missing")
    if not row.endswith("\n"):
        row += "\n"
    _write(root, "docs/INDEX.md", index.replace(marker, marker + row, 1))


def test_indexed_adr_metadata_table_matches_proposed(tmp_path: Path) -> None:
    root = _stage_repo(tmp_path)
    _add_index_row(
        root,
        "| [docs/adr/0001-national-core-vs-tenant-configuration.md]"
        "(adr/0001-national-core-vs-tenant-configuration.md) "
        "| adr | proposed | 2026-12-18 | — |",
    )
    report = docs_lint.lint(root)
    assert report.errors == [], report.errors
    assert not any(note.startswith("docs/adr/0001-") for note in report.notes)


def test_indexed_lab_without_metadata_fails(tmp_path: Path) -> None:
    root = _stage_repo(tmp_path)
    _add_index_row(
        root,
        "| [docs/lab/public-services-lab-2026-12-18.md]"
        "(lab/public-services-lab-2026-12-18.md) "
        "| lab | — | 2026-12-18 | — |",
    )
    report = docs_lint.lint(root)
    assert any("no YAML front matter or metadata table" in error for error in report.errors)


def test_notes_type_is_governed(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root, "docs/note.md", "note\n")
    _write(
        root,
        "docs/INDEX.md",
        _index(
            "| [docs/notes/project-note.md](notes/project-note.md) | notes | draft | 2026-12-18 | — |"
        ),
    )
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
    _write(
        root,
        "docs/notes/project-knowledge-base.md",
        "# Knowledge base\n\nReference notes, no front matter yet.\n",
    )
    report = docs_lint.lint(root)
    assert report.errors == [], report.errors
    assert any("project-knowledge-base.md" in note for note in report.notes)

    listed = (root / "docs/notes/project-note.md").read_text(encoding="utf-8")
    _write(root, "docs/notes/project-note.md", listed.replace("type: notes", "type: design", 1))
    report = docs_lint.lint(root)
    assert any("does not match folder notes" in error for error in report.errors)


def test_private_canvas_url_fails_anywhere_under_docs(tmp_path: Path) -> None:
    root = _stage_repo(tmp_path)
    _write(
        root,
        "docs/lab/results/note.md",
        "See https://cursor.com/canvas/private for the review.\n",
    )
    report = docs_lint.lint(root)
    assert any("private-canvas URL" in error for error in report.errors)


def test_unlisted_front_matter_and_bad_kind(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root, "docs/note.md", "note\n")
    _write(root, "docs/INDEX.md", _index(
        "| [docs/note.md](note.md) | note | — | — | — |"
    ))
    _write(root, "docs/design/extra.md", _design(kind="academic"))
    report = docs_lint.lint(root)
    assert any("not listed in docs/INDEX.md" in error for error in report.errors)
    assert any("kind 'academic'" in error for error in report.errors)


def test_broken_relative_link_and_status_mismatch(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root, "docs/note.md", "note\n")
    _write(
        root,
        "docs/INDEX.md",
        _index(
            "| [docs/design/extra.md](design/extra.md) | design | accepted | 2026-12-18 | issues #3; PRs #21 |"
        ),
    )
    _write(root, "docs/design/extra.md", _design(status="draft").replace("../note.md", "missing.md"))
    report = docs_lint.lint(root)
    joined = "\n".join(report.errors)
    assert "does not resolve" in joined
    assert "status 'accepted' does not match front matter 'draft'" in joined
