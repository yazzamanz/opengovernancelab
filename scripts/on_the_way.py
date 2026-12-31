#!/usr/bin/env python3
"""What "Dette arbeider vi med" on the portal says, read from the issues on GitHub (issue #645).

    python scripts/on_the_way.py --out FILE [--live URL]

The list was written by hand in the page and went out of date. Now an issue is on the list when it has the label ``portal``
and a part with this form in its text:

    ### På portalen
    **Title in Norwegian**
    One paragraph in Norwegian: what the reader gets.

The words say what it is for and never how far it has come: that is read here, from GitHub, each time the portal is built.

    waiting   the issue is open, and an open pull request that is not a draft names it
    partly    the issue is open, and a merged pull request names it
    planned   the issue is open, and no pull request does
    live      the issue was closed as completed in the last ``LIVE_DAYS`` days

A pull request names an issue with ``#N`` in its title, or with "Closes #N" or "Works on #N" (also "Fixes") in its text.

**Whose words are let in.** Anyone can open an issue here, but only those with write access can set a label. Issues made from
the portal's form (every label that starts with ``feedback``) are never let in, since their words are a reader's. An issue or
a pull request by someone from outside does not count. A part that is too long, has an address in it or says how far the
work has come is left out, and the log says why.

**When GitHub does not answer**, the file on the live site is taken as it is, with the day it was read. With none there
either, no file is written and the page only links to the issues. Neither stops the build: this always ends with 0.

**The wishes under "Bidra" (issue #1531)** are in the same file, under ``giving``: the open issues with the label ``agent-ready``
and a part with the same form under the heading ``### Ønske``. A wish that an open pull request names, whoever sent it, is
taken and is left out. ``giving`` is there only when ``SPONSORS`` below has an address, and without it the pages show nothing
of the two ways to give. The two are opened together, by that one line (docs/design/2026-12-31-giving-ai-capacity.md).

It asks GitHub's open API without a login, about ten requests. The portal asks nothing while someone reads (rule 9).
"""

from __future__ import annotations

import argparse
import http.client
import json
import re
import sys
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

API = "https://api.github.com/repos/yazzamanz/opengovernancelab"
LABEL = "portal"
WISH_LABEL = "agent-ready"
# The address of the owner's page on GitHub Sponsors. Empty: neither way to give is shown. What must be in place first is in
# docs/design/2026-12-31-giving-ai-capacity.md, and only the owner says when it is.
SPONSORS = ""
LIVE_DAYS = 30
MOST_PAGES = 20
STATES = ("waiting", "partly", "planned", "live")
INSIDE = {"OWNER", "MEMBER", "COLLABORATOR"}
PART = re.compile(r"^### På portalen[ \t]*\n+\*\*(?P<title>[^\n]+?)\*\*[ \t]*\n+(?P<text>[^\n]+)", re.MULTILINE)
WISH = re.compile(PART.pattern.replace("På portalen", "Ønske"), re.MULTILINE)
NAMES = re.compile(r"\b(?:closes|fixes|works on) #(\d+)", re.IGNORECASE)
HOW_FAR = re.compile(r"\b(?:gjenstår|lagt ut|hittil|ennå|foreløpig|første utkast|snart)\b", re.IGNORECASE)
TITLE_MOST, TEXT_MOST = 70, 260

Ask = Callable[[str], Any]


def ask(url: str) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": "opengovernancelab-build", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


def pages(get: Ask, path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for page in range(1, MOST_PAGES + 1):
        some = get(f"{API}/{path}&per_page=100&page={page}")
        if not isinstance(some, list):
            raise ValueError(f"{path}: the answer is not a list")
        rows += some
        if len(some) < 100:
            return rows
    raise ValueError(f"{path}: more than {MOST_PAGES} pages")


def words(body: str | None, part: re.Pattern[str] = PART, heading: str = "På portalen") -> tuple[str, str] | str:
    """The title and the text for the portal, or why they cannot be used."""
    found = part.search((body or "").replace("\r\n", "\n"))
    if not found:
        return f'no part "### {heading}" with a title and a text'
    title, text = found["title"].strip(), found["text"].strip()
    if len(title) > TITLE_MOST or len(text) > TEXT_MOST:
        return f"the title is over {TITLE_MOST} characters or the text over {TEXT_MOST}"
    if "://" in title + text or "@" in title + text:
        return "there is an address in the words"
    if HOW_FAR.search(title + " " + text):
        return "the words say how far the work has come, which goes out of date"
    return title, text


def named(pull: dict[str, Any]) -> set[int]:
    return {int(n) for n in re.findall(r"#(\d+)", pull["title"]) + NAMES.findall(pull.get("body") or "")}


def cards(issues: list[dict[str, Any]], pulls: list[dict[str, Any]], now: datetime) -> tuple[list[dict[str, Any]], list[str]]:
    """The list as the page shows it, and one line for each issue that was left out."""
    waiting: set[int] = set()
    merged: set[int] = set()
    for pull in pulls:
        if pull["author_association"] not in INSIDE:
            continue
        if pull["state"] == "open" and not pull["draft"]:
            waiting |= named(pull)
        elif pull.get("merged_at"):
            merged |= named(pull)
    rows, left_out = [], []
    for issue in issues:
        labels = {label["name"] for label in issue["labels"]}
        if LABEL not in labels or "pull_request" in issue:
            continue
        number = issue["number"]
        if issue["author_association"] not in INSIDE or any(name.startswith("feedback") for name in labels):
            left_out.append(f"#{number}: the words may be a reader's")
            continue
        closed_on = None
        if issue["state"] == "closed":
            closed = datetime.fromisoformat(issue["closed_at"].replace("Z", "+00:00"))
            if issue.get("state_reason") != "completed" or now - closed > timedelta(days=LIVE_DAYS):
                continue
            state, closed_on = "live", closed.date().isoformat()
        else:
            state = "waiting" if number in waiting else "partly" if number in merged else "planned"
        said = words(issue.get("body"))
        if isinstance(said, str):
            left_out.append(f"#{number}: {said}")
            continue
        priority = min((name for name in labels if name.startswith("priority:")), default="priority:9")
        rows.append(((STATES.index(state), priority, -number), {"issue": number, "title": said[0], "text": said[1], "state": state, "closed_on": closed_on}))
    return [row for _, row in sorted(rows, key=lambda pair: pair[0])], left_out


def wishes(issues: list[dict[str, Any]], pulls: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """The wishes nobody has taken, the ones to do first at the top, and one line for each issue that was left out."""
    taken = {number for pull in pulls if pull["state"] == "open" for number in named(pull)}
    rows, left_out = [], []
    for issue in issues:
        labels, number = {label["name"] for label in issue["labels"]}, issue["number"]
        if WISH_LABEL not in labels or "pull_request" in issue or issue["state"] != "open" or number in taken:
            continue
        if issue["author_association"] not in INSIDE or any(name.startswith("feedback") for name in labels):
            left_out.append(f"wish #{number}: the words may be a reader's")
            continue
        said = words(issue.get("body"), WISH, "Ønske")
        if isinstance(said, str):
            left_out.append(f"wish #{number}: {said}")
            continue
        priority = min((name for name in labels if name.startswith("priority:")), default="priority:9")
        rows.append(((priority, -number), {"issue": number, "title": said[0], "text": said[1]}))
    return [row for _, row in sorted(rows, key=lambda pair: pair[0])], left_out


def kept_wishes(kept: dict[str, Any]) -> list[dict[str, Any]]:
    """The wishes of the file on the live site, or none where it has no list this program wrote."""
    giving = kept.get("giving")
    rows = giving.get("wishes") if isinstance(giving, dict) else None
    good = isinstance(rows, list) and all(isinstance(w, dict) and isinstance(w.get("issue"), int) and w.get("title") and w.get("text") for w in rows)
    return rows if good and rows else []


def sound(kept: Any) -> bool:
    """Is this a file this program wrote? The live site may answer with a page of its own."""
    return (isinstance(kept, dict) and bool(re.fullmatch(r"\d{4}-\d\d-\d\d", str(kept.get("read_on")))) and isinstance(kept.get("cards"), list)
            and all(isinstance(c, dict) and isinstance(c.get("issue"), int) and c.get("state") in STATES and c.get("title") and c.get("text") for c in kept["cards"]))


def read(out: Path, live: str, get: Ask = ask, now: datetime | None = None) -> str:
    """Write the file and return the line for the log."""
    now = now or datetime.now(timezone.utc)
    out.unlink(missing_ok=True)
    try:
        issues = pages(get, f"issues?labels={LABEL}&state=all")
        pulls = pages(get, "pulls?state=all")
        rows, left_out = cards(issues, pulls, now)
        answer: Any
        answer, line = {"read_on": now.date().isoformat(), "cards": rows}, f"{len(rows)} issues read from GitHub" + "".join(f"\nleft out {why}" for why in left_out)
        if SPONSORS:
            found, missed = wishes(pages(get, f"issues?labels={WISH_LABEL}&state=open"), pulls)
            answer["giving"] = {"sponsors": SPONSORS, "wishes": found}
            line += f"\n{len(found)} wishes read from GitHub" + "".join(f"\nleft out {why}" for why in missed)
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError) as wrong:
        line = f"GitHub could not be read ({wrong})"
        try:
            answer = get(live.rstrip("/") + "/data/on_the_way.json") if live else None
        except (OSError, http.client.HTTPException, ValueError):
            answer = None
        if not sound(answer):
            return line + ": the page goes out without the list, and links to the issues"
        giving = {"sponsors": SPONSORS, "wishes": kept_wishes(answer)}
        answer = {key: value for key, value in answer.items() if key != "giving"} | ({"giving": giving} if SPONSORS else {})   # the switch is this build's, not the live site's
        line += f": the list on the live site is kept, read on {answer['read_on']}"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(answer, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    return line


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--live", default="", help="the address of the site that is live")
    given = parser.parse_args(argv)
    print("[on the way] " + read(given.out, given.live))
    return 0


if __name__ == "__main__":
    sys.exit(main())
