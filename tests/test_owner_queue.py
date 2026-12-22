"""The owner's queue (issue #213). The GitHub answers here are made for the tests; none is read."""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("owner_queue", ROOT / "scripts" / "owner_queue.py")
q = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = q
SPEC.loader.exec_module(q)

NOW = dt.datetime(2027, 1, 20, 12, tzinfo=dt.timezone.utc)


def item(number, *names, body="", state="open", pull=False, title=None):
    row = {"number": number, "title": title or f"Item {number}", "body": body, "state": state,
           "created_at": "2027-01-01T00:00:00Z", "labels": [{"name": n} for n in names]}
    if pull:
        row["pull_request"] = {}
    return row


def event(kind, day, label=q.LABEL):
    row = {"event": kind, "created_at": f"2027-01-{day:02d}T10:00:00Z"}
    if label and kind in ("labeled", "unlabeled"):
        row["label"] = {"name": label}
    return row


def build(rows):
    """``rows``: (item, events). Returns what ``read`` returns."""
    items = {i["number"]: i for i, _ in rows}
    return items, [a for i, events in rows for a in q.asks(i["number"], i, events)]


def test_an_item_with_no_blocks_line_is_flagged() -> None:
    items, asks = build([(item(1, q.LABEL, body="It blocks a lot, see #2."), [event("labeled", 4)])])
    text = q.page(items, asks, NOW)
    assert "**no `Blocks:` line**" in text
    assert "**Flagged:** 1 with no `Blocks:` line in the body: [#1]" in text


def test_a_blocks_line_is_not_flagged_and_one_in_a_comment_or_code_does_not_count() -> None:
    assert q.blocks("Text\n**Blocks:** #12, #34 and #12\n") == [12, 34]
    assert q.blocks("- Blocks: the pilot") == []
    assert q.blocks("<!-- Blocks: #1 -->\n```\nBlocks: #2\n```") is None
    assert q.blocks(None) is None


def test_every_waiting_item_is_on_the_page_ranked_and_oldest_first_within_a_rank() -> None:
    items, asks = build([
        (item(1, q.LABEL), [event("labeled", 2)]),
        (item(2, q.LABEL, body="Blocks: #20"), [event("labeled", 9)]),
        (item(3, q.LABEL, body="Blocks: #21"), [event("labeled", 8)]),
        (item(4, q.LABEL, body="Blocks: #22, #20", pull=True), [event("labeled", 5)]),
        (item(5, q.LABEL, body="Blocks: #23"), [event("labeled", 3)]),
    ])
    items[20] = item(20, "priority:1-now")
    items[21] = item(21, "priority:2-next")
    items[22] = item(22, "priority:3-later")
    items[23] = item(23, "priority:1-now", state="closed")  # no longer blocked
    assert [(place, a.number) for place, a in q.queue(items, asks)] == [(1, 4), (1, 2), (2, 3), (4, 5), (5, 1)]
    text = q.page(items, asks, NOW)
    for number in (1, 2, 3, 4, 5):
        assert any(line.startswith("| ") and f"#{number}]" in line.split("|")[2] for line in text.splitlines())
    assert "/pull/4)" in text


def test_asked_and_answered_are_counted_per_week_with_empty_weeks() -> None:
    _, asks = build([
        (item(1, q.LABEL), [event("labeled", 4)]),
        (item(2), [event("labeled", 5), event("unlabeled", 19)]),
    ])
    # 4 and 5 January 2027 are Monday and Tuesday of week 1; 19 January is in week 3.
    assert q.weeks(asks, NOW) == [("2027-W01", 2, 0), ("2027-W02", 0, 0), ("2027-W03", 0, 1)]
    assert "| 2027-W02 | 0 | 0 |" in q.page({1: item(1, q.LABEL), 2: item(2)}, asks, NOW)


def test_taking_the_label_off_moves_the_item_out_and_counts_it_answered() -> None:
    before = build([(item(1, q.LABEL), [event("labeled", 4)])])
    after = build([(item(1), [event("labeled", 4), event("unlabeled", 6)])])
    assert [a.number for _, a in q.queue(*before)] == [1]
    assert q.queue(*after) == []
    assert q.weeks(after[1], NOW)[0] == ("2027-W01", 1, 1)


def test_closing_answers_and_a_label_on_a_closed_item_waits() -> None:
    merged = q.asks(1, item(1, q.LABEL, state="closed"), [event("labeled", 4), event("closed", 6, None)])
    assert [a.answered.day for a in merged] == [6]
    asked_later = q.asks(2, item(2, q.LABEL, state="closed"), [event("closed", 3, None), event("labeled", 4)])
    assert [a.answered for a in asked_later] == [None]
    again = q.asks(3, item(3, q.LABEL), [event("labeled", 4), event("closed", 5, None), event("reopened", 7, None)])
    assert [(a.asked.day, a.answered and a.answered.day) for a in again] == [(4, 5), (7, None)]


def test_other_labels_are_not_asks_and_a_label_without_an_event_counts_from_the_opening() -> None:
    assert q.asks(1, item(1), [event("labeled", 4, "priority:1-now"), event("closed", 5, None)]) == []
    assert [a.asked.day for a in q.asks(2, item(2, q.LABEL), [])] == [1]


def test_a_title_cannot_break_the_table_or_mention_anyone() -> None:
    items, asks = build([(item(1, q.LABEL, title="a | b <img> @someone [x](y)"), [event("labeled", 4)])])
    text = q.page(items, asks, NOW)
    assert "a \\| b \\<img\\> @\u200bsomeone \\[x\\](y)" in text


def test_read_takes_history_from_every_page_of_events_and_the_blocked_items() -> None:
    unlabelled = item(7)
    waiting = item(8, q.LABEL, body="Blocks: #9")
    filler = [{"event": "subscribed", "created_at": "2027-01-02T00:00:00Z", "issue": item(6)}] * 100
    second = [dict(event("labeled", 4), issue=unlabelled), dict(event("unlabeled", 5), issue=unlabelled),
              dict(event("labeled", 6), issue=waiting)]
    asked_for = []

    def get(path):
        asked_for.append(path)
        if "/issues/events?" in path:
            return filler if path.endswith("page=1") else second
        if "labels=owner-decision" in path:
            return [waiting]
        assert path == "repos/o/r/issues/9"
        return item(9, "priority:2-next")

    items, asks = q.read("o/r", get)
    assert [(a.number, a.answered is None) for a in asks] == [(7, False), (8, True)]
    assert [place for place, _ in q.queue(items, asks)] == [2]
    assert "repos/o/r/issues/events?per_page=100&page=2" in asked_for
