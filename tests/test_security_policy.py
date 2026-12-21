"""SECURITY.md (issue #270): it is there, the README leads to it, its links resolve and it says how to report."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _docs_lint():
    spec = importlib.util.spec_from_file_location("docs_lint_for_security", ROOT / "scripts" / "docs_lint.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_readme_links_to_the_security_policy() -> None:
    assert "](SECURITY.md)" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_links_in_the_security_policy_resolve() -> None:
    # docs_lint reads only docs/, so its link check is applied to this file here.
    text = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert _docs_lint()._link_errors(ROOT, "SECURITY.md", text) == []


def test_the_policy_says_how_to_report_privately() -> None:
    text = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert "Report a vulnerability" in text
    assert "becomes a public issue" in text
    assert "no paid bounty" in text.lower()
