#!/usr/bin/env python3
"""What waits on the owner: one ranked queue, and what was asked and answered each week (issue #213).

    python scripts/owner_queue.py [--repo OWNER/NAME] [--out PAGE.md]

Everything is read from GitHub with ``gh api``; nothing is written there. The page is printed, or written to
``--out``. It is not committed: it is true at the time it is made.

- An item is an issue or a pull request with the label ``owner-decision``. A question that is only in a comment or
  a chat is not seen.
- Asked: when the label was put on. Answered: when the label was taken off, or the item was closed or merged while
  it had the label. A label put on a closed item waits until it is taken off.
- Rank: a line ``Blocks: #12, #34`` in the item's body. The rank is the highest priority label among the open items
  the line names. An item with no such line is flagged and ranked last. Oldest first within a rank.

The page takes titles, numbers, labels and dates from GitHub, and no login or free text from a body or a comment.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

LABEL = "owner-decision"
REPO = "yazzamanz/opengovernancelab"
PRIORITIES = ("priority:1-now", "priority:2-next", "priority:3-later")
NO_PRIORITY = len(PRIORITIES) + 1
NO_BLOCKS_LINE = len(PRIORITIES) + 2
RANK_WORDS = {
    **{n: f"{n}: blocks {name}" for n, name in enumerate(PRIORITIES, 1)},
    NO_PRIORITY: f"{NO_PRIORITY}: blocks no open item with a priority",
    NO_BLOCKS_LINE: f"{NO_BLOCKS_LINE}: no Blocks: line",
}
_HIDDEN = re.compile(r"<!--.*?-->|```.*?```|~~~.*?~~~", re.DOTALL)
_BLOCKS = re.compile(r"(?im)^[ \t]*(?:[-*][ \t]+)?\**Blocks\**[ \t]*:\**(.*)$")
_NUMBER = re.compile(r"(?<![\w/])#(\d+)\b")


@dataclass
class Ask:
    number: int
    asked: dt.datetime
    answered: dt.datetime | None = None


def _time(text: str) -> dt.datetime:
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(dt.timezone.utc)


def labels(item: dict) -> set[str]:
    return {label["name"] for label in item.get("labels", [])}


def asks(number: int, item: dict, events: list[dict]) -> list[Ask]:
    """Each time the item was put to the owner, with when that ended. ``events`` are GitHub's issue events."""
    events = [e for e in events if e["event"] in ("closed", "reopened")
              or e["event"] in ("labeled", "unlabeled") and e["label"]["name"] == LABEL]
    if LABEL in labels(item) and not any(e["event"] == "labeled" for e in events):
        # Labelled when it was opened, with no event for it.
        events.append({"event": "labeled", "created_at": item["created_at"], "label": {"name": LABEL}})
    found: list[Ask] = []
    waiting: Ask | None = None
    labelled = False
    for event in sorted(events, key=lambda e: (_time(e["created_at"]), e.get("id", 0))):
        kind, when = event["event"], _time(event["created_at"])
        if kind == "labeled":
            labelled = True
        elif kind == "unlabeled":
            labelled = False
        if kind == "labeled" or kind == "reopened" and labelled:
            if waiting is None:
                waiting = Ask(number, when)
                found.append(waiting)
        elif kind in ("unlabeled", "closed") and waiting is not None:
            waiting.answered, waiting = when, None
    return found


def blocks(body: str | None) -> list[int] | None:
    """The numbers on the body's ``Blocks:`` lines, or None when it has no such line."""
    lines = _BLOCKS.findall(_HIDDEN.sub("", body or ""))
    if not lines:
        return None
    return list(dict.fromkeys(int(n) for line in lines for n in _NUMBER.findall(line)))


def rank(blocked: list[int] | None, items: dict[int, dict]) -> int:
    if blocked is None:
        return NO_BLOCKS_LINE
    found = [PRIORITIES.index(name) + 1
             for n in blocked if items.get(n, {}).get("state") == "open"
             for name in labels(items[n]) if name in PRIORITIES]
    return min(found, default=NO_PRIORITY)


def queue(items: dict[int, dict], all_asks: list[Ask]) -> list[tuple[int, Ask]]:
    waiting = [(rank(blocks(items[a.number].get("body")), items), a) for a in all_asks if a.answered is None]
    return sorted(waiting, key=lambda row: (row[0], row[1].asked, row[1].number))


def weeks(all_asks: list[Ask], now: dt.datetime) -> list[tuple[str, int, int]]:
    """(ISO week, asked, answered) for every week from the first ask to ``now``, empty weeks included."""
    if not all_asks:
        return []

    def monday(when: dt.datetime) -> dt.date:
        return when.date() - dt.timedelta(days=when.weekday())

    rows = []
    week = monday(min(a.asked for a in all_asks))
    while week <= monday(now):
        year, number, _ = week.isocalendar()
        rows.append((f"{year}-W{number:02d}", sum(monday(a.asked) == week for a in all_asks),
                     sum(a.answered is not None and monday(a.answered) == week for a in all_asks)))
        week += dt.timedelta(days=7)
    return rows


def _plain(title: str) -> str:
    """A title as table text: no cell break, no markup, no link and no mention."""
    text = " ".join(title.split())
    text = re.sub(r"([\\`*_\[\]<>|])", r"\\\1", text)
    return re.sub(r"@(?=\w)", "@\u200b", text)


def _link(number: int, items: dict[int, dict], repo: str) -> str:
    kind = "pull" if "pull_request" in items.get(number, {}) else "issues"
    return f"[#{number}](https://github.com/{repo}/{kind}/{number})"


def page(items: dict[int, dict], all_asks: list[Ask], now: dt.datetime, repo: str = REPO) -> str:
    rows = queue(items, all_asks)
    answered = sum(a.answered is not None for a in all_asks)
    out = [
        "# What waits on the owner",
        "",
        f"Read from GitHub on {now:%Y-%m-%d %H:%M} UTC. {len(rows)} waiting; "
        f"{len(all_asks)} asked and {answered} answered in all.",
        "",
        f"Only issues and pull requests with the label `{LABEL}` are here. A question that is only in a comment "
        "or a chat is not.",
        "",
    ]
    if rows:
        out += ["| Rank | Item | What | Asked | Days | Blocks |", "| --- | --- | --- | --- | --- | --- |"]
        for place, ask in rows:
            item = items[ask.number]
            blocked = blocks(item.get("body"))
            if blocked is None:
                named = "**no `Blocks:` line**"
            else:
                named = ", ".join(_link(n, items, repo) for n in blocked) or "the line names no item"
            out.append(f"| {place} | {_link(ask.number, items, repo)} | {_plain(item['title'])} | "
                       f"{ask.asked:%Y-%m-%d} | {(now - ask.asked).days} | {named} |")
        out += ["", "Rank: " + "; ".join(RANK_WORDS.values()) + ". Oldest first within a rank."]
        flagged = [ask.number for _, ask in rows if blocks(items[ask.number].get("body")) is None]
        if flagged:
            out += ["", f"**Flagged:** {len(flagged)} with no `Blocks:` line in the body: "
                    + ", ".join(_link(n, items, repo) for n in flagged) + "."]
    else:
        out.append("Nothing waits.")
    out += ["", "## Asked and answered per week", "",
            "Answered means the label was taken off, or the item was closed or merged with it on.", ""]
    if all_asks:
        out += ["| Week | Asked | Answered |", "| --- | --- | --- |"]
        out += [f"| {week} | {a} | {b} |" for week, a, b in weeks(all_asks, now)]
    else:
        out.append("Nothing has been asked with the label.")
    return "\n".join(out) + "\n"


def _get(path: str) -> object:
    done = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(done.stdout)


def _pages(path: str, get=_get) -> list[dict]:
    # By page number: `gh api --paginate` can stop after the first page without saying so.
    rows: list[dict] = []
    join = "&" if "?" in path else "?"
    number = 1
    while True:
        batch = get(f"{path}{join}per_page=100&page={number}")
        rows += batch
        if len(batch) < 100:
            return rows
        number += 1


def read(repo: str, get=_get) -> tuple[dict[int, dict], list[Ask]]:
    """The items the page needs, and every ask GitHub's events hold."""
    events: dict[int, list[dict]] = {}
    items: dict[int, dict] = {}
    asked: set[int] = set()
    for event in _pages(f"repos/{repo}/issues/events", get):
        issue = event.get("issue")
        if not issue:
            continue
        number = issue["number"]
        events.setdefault(number, []).append(event)
        items[number] = issue
        if event["event"] in ("labeled", "unlabeled") and event["label"]["name"] == LABEL:
            asked.add(number)
    for issue in _pages(f"repos/{repo}/issues?state=all&labels={LABEL}", get):
        items[issue["number"]] = issue
        asked.add(issue["number"])
    all_asks = [a for n in sorted(asked) for a in asks(n, items[n], events.get(n, []))]
    for ask in all_asks:
        if ask.answered is None:
            # The blocked items, as they are now.
            for number in blocks(items[ask.number].get("body")) or []:
                try:
                    items[number] = get(f"repos/{repo}/issues/{number}")
                except subprocess.CalledProcessError as error:
                    if "HTTP 404" not in (error.stderr or ""):
                        raise
    return items, all_asks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=REPO)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    items, all_asks = read(args.repo)
    text = page(items, all_asks, dt.datetime.now(dt.timezone.utc), args.repo)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
