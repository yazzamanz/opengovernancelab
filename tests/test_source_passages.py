"""The script that looks our quotes up at their sources (issue #583). Nothing is fetched here."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import NODE, needs_node

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl"


def ask(expression: str):
    code = f"import * as m from {json.dumps((ROOT / 'scripts' / 'source_passages.mjs').as_uri())}; console.log(JSON.stringify({expression}));"
    return json.loads(subprocess.run([NODE, "--input-type=module", "-e", code], capture_output=True, text=True, check=True, timeout=30).stdout)


@needs_node
def test_a_quote_is_found_over_line_breaks_and_not_when_a_word_is_changed():
    page = json.dumps("Eit utsegn er at vi\n går tom for\u00a0folk før vi går tomme for pengar.")
    assert ask(f'm.missing({page}, ["vi går tom for folk før", "vi går tomme for folk"])') == ["vi går tomme for folk"]


@needs_node
@pytest.mark.parametrize("robots, path, may", [
    ("", "/a", True), ("User-agent: *\nDisallow: /", "/a", False), ("\ufeffUser-agent: *\nDisallow: /", "/a", False), ("User-agent: *\nDisallow:", "/a", True), ("User-agent: *\nDisallow: /a\nAllow: /a/b", "/a/b/c", True),
    ("User-agent: other\nDisallow: /", "/a", True), ("User-agent: *\nDisallow: /*.pdf$", "/x/y.pdf", False), ("User-agent: opengovernancelab\nDisallow: /b\n\nUser-agent: *\nDisallow: /", "/a", True)])
def test_robots_txt_is_obeyed(robots, path, may):
    assert ask(f"m.allowed({json.dumps(robots)}, {json.dumps(path)})") is may


@needs_node
def test_every_outside_fact_of_the_sheets_is_looked_up_or_has_no_quote():
    drafts = [json.loads(line) for line in DRAFTS.read_text("utf-8").splitlines()]
    sheets = [d for d in drafts if d["kind"] == "decision_sheet"]
    summaries = [f for d in drafts if d["kind"] in ("kommune_brief", "country_brief", "role_brief") for f in d["facts"].values() if f.get("source")]
    facts = [f for s in sheets for f in s["facts"].values() if f["from"] == "source"]
    listed = ask(f"[...m.quotedIn((await import('node:fs')).readFileSync({json.dumps(str(DRAFTS))}, 'utf8').split('\\n')).values()].flat().length")
    assert listed == sum(len(f.get("passages", [])) for f in [*facts, *summaries]) > sum(len(f["passages"]) for f in facts) > 0
    assert {f["publisher"] for f in facts if not f["passages"]} <= {"SSB"}, "a table has no sentence to quote; every other source has its words here"


@needs_node
@pytest.mark.parametrize("found, lost, unread, code", [(90, 0, 0, 0), (89, 1, 0, 1), (80, 1, 3, 1), (90, 0, 1, 2), (0, 0, 31, 1), (0, 0, 0, 1)])
def test_a_lost_quote_fails_the_check_and_a_silent_site_only_warns(found, lost, unread, code):
    """The weekly workflow fails on 1 and warns on 2 (issue #648). When nothing could be read, nothing was checked, and that is a 1."""
    assert ask(f"m.verdict({found}, {lost}, {unread})") == code


def test_the_weekly_workflow_can_write_nothing_and_holds_no_secret():
    words = (ROOT / ".github" / "workflows" / "source-passages.yml").read_text("utf-8")
    assert "contents: read" in words and ": write" not in words and "secrets." not in words and "github.token" not in words
    assert "schedule:" in words and "node scripts/source_passages.mjs" in words and "persist-credentials: false" in words
