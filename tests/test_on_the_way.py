"""The list "Dette arbeider vi med" is read from the issues, and never holds a reader's words or stops a build (issue #645)."""

from __future__ import annotations

import http.client
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import on_the_way  # noqa: E402

NOW = datetime(2026, 12, 24, 15, tzinfo=timezone.utc)
PART = "Why\n\n### På portalen\n**Kart**\nFinn kommunen i et kart.\n\n---\nend"


def issue(number, **over):
    return {"number": number, "body": PART, "state": "open", "state_reason": None, "closed_at": None, "author_association": "OWNER",
            "labels": [{"name": name} for name in over.pop("labels", ["portal"])], **over}


def pull(title="", **over):
    return {"title": title, "body": "", "state": "open", "draft": False, "merged_at": None, "author_association": "OWNER", **over}


def states(issues, pulls=()):
    rows, left_out = on_the_way.cards(list(issues), list(pulls), NOW)
    return {row["issue"]: row["state"] for row in rows}, left_out


def test_how_far_an_issue_has_come_is_read_from_the_pull_requests():
    merged = {"state": "closed", "merged_at": "2026-12-20T10:00:00Z"}
    pulls = [pull("A page (#1)"), pull("x", body="Works on #2. Not #3 though."), pull("Part (#4)", **merged), pull("Draft (#5)", draft=True),
             pull("Given up (#6)", state="closed"), pull("From outside (#7)", author_association="NONE")]
    assert states([issue(n) for n in range(1, 8)], pulls)[0] == {1: "waiting", 2: "waiting", 3: "planned", 4: "partly", 5: "planned", 6: "planned", 7: "planned"}


def test_a_finished_issue_stands_for_thirty_days_and_one_given_up_does_not():
    closed = {"state": "closed", "state_reason": "completed"}
    found, _ = states([issue(1, **closed, closed_at="2026-12-20T10:00:00Z"), issue(2, **closed, closed_at="2026-11-01T10:00:00Z"),
                       issue(3, state="closed", state_reason="not_planned", closed_at="2026-12-20T10:00:00Z")])
    assert found == {1: "live"}


def test_a_readers_words_and_words_that_go_stale_are_left_out():
    found, left_out = states([
        issue(1, labels=["portal", "feedback:feil"]), issue(2, author_association="NONE"), issue(3, labels=["ux"]), issue(4, body="no part"),
        issue(5, body=PART.replace("Finn", "Lagt ut: finn")), issue(6, body=PART.replace("Finn", "https://example.org finn")), issue(7, body=PART.replace("Finn", "Finn " * 90))])
    assert found == {} and [line.split(":")[0] for line in left_out] == ["#1", "#2", "#4", "#5", "#6", "#7"]


WISH = "Why\n\n### Ønske\n**Kart**\nFinn kommunen i et kart.\n"


def test_a_wish_is_a_ready_issue_in_our_words_that_no_open_pull_request_names():
    ready = {"labels": ["agent-ready"], "body": WISH}
    rows, left_out = on_the_way.wishes(
        [issue(1, **ready), issue(2, **ready), issue(3, **ready), issue(4, labels=["agent-ready", "priority:1-now"], body=WISH), issue(5, labels=["agent-ready", "feedback:ide"], body=WISH),
         issue(6, labels=["agent-ready"]), issue(7, **{**ready, "labels": ["ux"]}), issue(8, author_association="NONE", **ready), issue(9, state="closed", **ready)],
        [pull("Taken (#2)", author_association="NONE", draft=True), pull("Given up (#3)", state="closed")])
    assert [row["issue"] for row in rows] == [4, 3, 1] and rows[0] == {"issue": 4, "title": "Kart", "text": "Finn kommunen i et kart."}
    assert [line.split(":")[0] for line in left_out] == ["wish #5", "wish #6", "wish #8"]


def test_the_ways_to_give_are_in_the_file_only_when_the_switch_has_an_address(tmp_path, monkeypatch):
    out, ready = tmp_path / "on_the_way.json", [issue(1, labels=["agent-ready"], body=WISH)]
    made = lambda: json.loads(out.read_text("utf-8")).get("giving")  # noqa: E731
    monkeypatch.setattr(on_the_way, "SPONSORS", "")
    on_the_way.read(out, "", answers(ready, []), NOW)
    assert made() is None
    monkeypatch.setattr(on_the_way, "SPONSORS", "https://github.com/sponsors/x")
    on_the_way.read(out, "", answers(ready, []), NOW)
    live = json.loads(out.read_text("utf-8"))
    assert made() == {"sponsors": "https://github.com/sponsors/x", "wishes": [{"issue": 1, "title": "Kart", "text": "Finn kommunen i et kart."}]}
    on_the_way.read(out, "https://live", answers(None, None, live), NOW)
    assert made() == live["giving"]   # GitHub does not answer: the wishes of the live site are kept
    on_the_way.read(out, "https://live", answers(None, None, {**live, "giving": {"wishes": [{"issue": "x"}]}}), NOW)
    assert made()["wishes"] == []
    monkeypatch.setattr(on_the_way, "SPONSORS", "")
    on_the_way.read(out, "https://live", answers(None, None, live), NOW)
    assert made() is None   # closed here is closed, whatever the live site has


def answers(issues, pulls, live=None):
    def get(url):
        if url.startswith("https://live"):
            if live is None:
                raise OSError("404")
            return live
        if issues is None:
            raise http.client.IncompleteRead(b"[")
        return issues if "/issues?" in url else pulls
    return get


def test_github_not_answering_keeps_the_live_list_with_its_date_or_writes_nothing(tmp_path):
    out = tmp_path / "data" / "on_the_way.json"
    on_the_way.read(out, "", answers([issue(1)], []), NOW)
    first = json.loads(out.read_text("utf-8"))
    assert first == {"read_on": "2026-12-24", "cards": [{"issue": 1, "title": "Kart", "text": "Finn kommunen i et kart.", "state": "planned", "closed_on": None}]}
    kept = {**first, "read_on": "2026-12-20"}
    assert "2026-12-20" in on_the_way.read(out, "https://live", answers(None, None, kept), NOW) and json.loads(out.read_text("utf-8")) == kept
    for live in (None, {"cards": "x"}, []):
        assert "without the list" in on_the_way.read(out, "https://live", answers(None, None, live), NOW) and not out.exists()


def test_more_than_one_page_is_read_and_an_endless_answer_is_not():
    many = [pull(str(n)) for n in range(150)]
    assert len(on_the_way.pages(lambda url: many[:100] if url.endswith("&page=1") else many[100:], "pulls?state=all")) == 150
    with pytest.raises(ValueError):
        on_the_way.pages(lambda url: many[:100], "pulls?state=all")


def test_the_build_writes_the_file_after_the_check_and_the_page_reads_it_without_words_of_its_own():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    line = next(x for x in script.splitlines() if "scripts/on_the_way.py --out" in x)
    assert "dist/data/on_the_way.json" in line and "|| echo" in line and script.index("scripts/check_export.py \"") < script.index(line)
    page = (ROOT / "site" / "portal" / "src" / "front.js").read_text("utf-8")
    assert 'fetch("data/on_the_way.json")' in page and "const LATER" not in page
    assert all(f"{state}: [" in page for state in ("waiting", "partly", "planned"))
