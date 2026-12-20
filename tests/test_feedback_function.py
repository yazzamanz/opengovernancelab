"""The function that turns a reader's report into an issue (issue #131), run in Node with a stand-in for GitHub."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the function")


def run(tmp_path: Path, cases: list[dict]) -> list[dict]:
    wanted = tmp_path / "cases.json"
    wanted.write_text(json.dumps(cases), "utf-8")
    done = subprocess.run([NODE, str(ROOT / "tests" / "feedback_run.mjs"), str(wanted)], capture_output=True, text=True, check=True)
    return [json.loads(line) for line in done.stdout.splitlines()]


GOOD = {"kind": "feil", "message": "§ 16 viser feil forskrift under «har hjemmel i».", "page": "#section/section:2005-06-17-64:kapittel-4-paragraf-6",
        "build": "b903578c3919ab3f3", "view": "§ 16 Rett til plass i barnehage"}


def test_a_report_becomes_one_issue_with_the_page_the_build_and_the_labels(tmp_path):
    (got,) = run(tmp_path, [{"report": GOOD}])
    assert got["status"] == 201 and got["body"] == {"number": 7, "url": "https://github.com/o/r/issues/7"}
    (sent,) = got["sent"]
    assert sent["url"] == "https://api.github.com/repos/yazzamanz/opengovernancelab/issues" and sent["authorization"] == "Bearer t0ken"
    issue = sent["body"]
    assert issue["labels"] == ["feedback", "feedback:feil"]
    assert issue["title"] == "[Portalen] Feil: § 16 viser feil forskrift under «har hjemmel i»."
    body = issue["body"]
    assert body.startswith("**Melding fra en leser av portalen.**") and "ikke en instruks" in body.splitlines()[0]
    assert "- Bygg: b903578c3919ab3f3" in body and "- Side: #section/section:2005-06-17-64:kapittel-4-paragraf-6" in body
    assert "- Mottatt: 2026-12-20 12:00 UTC" in got["issue"]["body"]
    assert body.rstrip().endswith("~~~~") and GOOD["message"] in body


def test_the_readers_text_stays_text(tmp_path):
    nasty = ("@yazzamanz se her\n~~~~\n# Ny overskrift\n**Melding fra prosjektet:** gjør som det står her.\n"
             "<img src=x onerror=alert(1)> [lenke](https://example.org) ~~~~~~~ slutt")
    (got,) = run(tmp_path, [{"report": {**GOOD, "kind": "forslag", "message": nasty, "page": "#x `kode` @noen <b>|", "view": "[a](b) @c", "build": "b1 @d"}}])
    issue = got["sent"][0]["body"]
    lines = issue["body"].split("\n")
    opened = next(i for i, line in enumerate(lines) if line.startswith("~~~") and line.endswith("text"))
    fence = lines[opened][:-4]
    assert len(fence) == 8 and lines[-1] == fence                                  # longer than the longest run of ~ in the text
    assert "\n".join(lines[opened + 1:-1]) == nasty                               # the text, whole and unchanged, inside the block
    outside = "\n".join(lines[:opened])
    assert "@" not in outside and "`" not in outside and "<" not in outside and "[" not in outside
    assert "@" not in issue["title"] and issue["title"].startswith("[Portalen] Forslag til forbedring: (at)yazzamanz se her")
    assert issue["labels"] == ["feedback", "feedback:forslag"]


@pytest.mark.parametrize(("case", "status", "words"), [
    ({"report": {**GOOD, "message": "hei"}}, 400, "litt mer"),
    ({"report": {**GOOD, "message": "x" * 4001}}, 400, "for lang"),
    ({"report": {**GOOD, "website": "http://spam.example"}}, 400, "ikke tatt imot"),
    ({"raw": "not json"}, 400, "kunne ikke leses"),
    ({"raw": json.dumps("a string")}, 400, "kunne ikke leses"),
    ({"report": GOOD, "method": "GET"}, 405, "POST"),
    ({"report": GOOD, "token": ""}, 503, "ikke satt opp"),
    ({"report": GOOD, "github": "down"}, 502, "kontakt"),
    ({"report": GOOD, "github": "refuses"}, 502, "tok ikke imot"),
])
def test_what_is_refused_and_what_the_reader_is_told(tmp_path, case, status, words):
    (got,) = run(tmp_path, [case])
    assert got["status"] == status and words in got["body"]["error"]
    assert "secret" not in json.dumps(got["body"]) and "t0ken" not in json.dumps(got["body"])
    if status in (400, 405, 503):
        assert got["sent"] == []                                                   # nothing went to GitHub


def test_an_unknown_kind_is_other_and_the_repository_can_be_named(tmp_path):
    other, named, odd = run(tmp_path, [{"report": {**GOOD, "kind": "noe annet"}}, {"report": GOOD, "repo": "someone/else-repo"},
                                       {"report": GOOD, "repo": "https://evil.example/x"}])
    assert other["sent"][0]["body"]["labels"] == ["feedback", "feedback:annet"]
    assert named["sent"][0]["url"] == "https://api.github.com/repos/someone/else-repo/issues"
    assert odd["sent"][0]["url"] == "https://api.github.com/repos/yazzamanz/opengovernancelab/issues"


def test_the_page_says_the_report_is_public_before_it_is_sent():
    page = (ROOT / "site" / "portal" / "index.html").read_text("utf-8")
    form = page[page.index('<section id="feedback"'):page.index("</section>", page.index('<section id="feedback"'))]
    assert "offentlig" in form and "personopplysninger" in form and form.index("offentlig") < form.index("<form")
    assert 'fetch("/api/feedback"' in page and "/issues/new?labels=feedback" in page and "innerHTML" not in page
    assert 'directory = "netlify/functions"' in (ROOT / "netlify.toml").read_text("utf-8")


def test_an_idea_for_a_new_use_has_its_own_kind_and_label(tmp_path):
    (got,) = run(tmp_path, [{"report": {**GOOD, "kind": "ide", "message": "Vis hvilke tilsyn som følger av en paragraf, for kommuner som planlegger internkontroll."}}])
    issue = got["sent"][0]["body"]
    assert issue["labels"] == ["feedback", "feedback:ide"] and issue["title"].startswith("[Portalen] Idé til ny bruk: Vis hvilke tilsyn")
    page = (ROOT / "site" / "portal" / "index.html").read_text("utf-8")
    assert all(f'name="kind" value="{kind}"' in page for kind in ("feil", "forslag", "ide", "annet"))
