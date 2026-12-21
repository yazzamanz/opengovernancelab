"""Which consultation in the index a proposition means when it says "sendt på høring 9. oktober 2024".

This is a method under test. It makes no link. ``match_statement`` gives the page it would point to and the
rule that chose it, so the result can be counted against labels read by people. Whether a suggested link is
ever published from it is decided from that count.

The rules, in the order they are tried:

1. **Deadline and sending date.** The proposition gives both. A consultation in the index with the same
   deadline, sent at most ``SENT_SLACK_WITH_DEADLINE`` days from the stated date, is the candidate. With several,
   those sent at most one day from the stated date are kept, and then the titles decide.
2. **Sending date and title.** No deadline is given, or rule 1 found nothing. Consultations sent at most one day
   from the stated date are candidates, and one is chosen only when its title shares a word with the passage or
   the proposition's title and no other candidate shares as many.

The ministry is not used: the passage often says only "departementet". A consultation that a directorate or
a county governor sent is not in the index and cannot be found.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Iterable, Mapping

# A change to which page is chosen is a new version (issue #289, core/ontology/lab/reader_rules.py).
METHOD = "consultation_by_date"
METHOD_VERSION = 1

SENT_SLACK_WITH_DEADLINE = 10
SENT_SLACK = 1
STEM = 6
# Words every consultation title and every passage has. They say nothing about which consultation is meant.
_COMMON = {"høring", "høyrin", "forsla", "framle", "endrin", "forskr", "depart", "regler", "reglar", "lovfor",
           "gjenno", "sendte", "utkast", "følgen", "instan", "alminn", "offent", "fristen"}
_WORD_RE = re.compile(r"[a-zæøåéèöäü]{5,}")


def _stems(text: str | None) -> set[str]:
    return {w[:STEM] for w in _WORD_RE.findall((text or "").lower())} - _COMMON


def _days(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def _by_title(rows: list[Mapping[str, Any]], words: set[str]) -> Mapping[str, Any] | None:
    scored = sorted(((len(_stems(r.get("title")) & words), r) for r in rows), key=lambda pair: -pair[0])
    if not scored or scored[0][0] == 0 or (len(scored) > 1 and scored[1][0] == scored[0][0]):
        return None
    return scored[0][1]


def match_statement(statement: Mapping[str, Any], index: Iterable[Mapping[str, Any]],
                    proposition_title: str | None = None) -> dict[str, Any] | None:
    """The index row one statement points to, with the rule that chose it. None when no rule chooses one."""
    sent, deadline = statement.get("sent_as_written"), statement.get("deadline_as_written")
    if not sent:
        return None
    rows = [r for r in index if r.get("sent")]
    words = _stems(statement.get("passage")) | _stems(proposition_title)

    def result(row: Mapping[str, Any], rule: str) -> dict[str, Any]:
        return {"page_id": str(row["page_id"]), "rule": rule, "sent_in_index": row["sent"],
                "days_between_stated_and_index": _days(row["sent"], sent)}

    if deadline:
        same = [r for r in rows if r.get("deadline") == deadline and _days(r["sent"], sent) <= SENT_SLACK_WITH_DEADLINE]
        if len(same) > 1:
            near = [r for r in same if _days(r["sent"], sent) <= SENT_SLACK]
            same = near or same
        if len(same) == 1:
            return result(same[0], "deadline_and_sending_date")
        if same:
            chosen = _by_title(same, words)
            return result(chosen, "deadline_sending_date_and_title") if chosen else None
    near = [r for r in rows if _days(r["sent"], sent) <= SENT_SLACK]
    chosen = _by_title(near, words)
    return result(chosen, "sending_date_and_title") if chosen else None


def match_proposition(record: Mapping[str, Any], index: Iterable[Mapping[str, Any]],
                      proposition_title: str | None = None) -> list[dict[str, Any]]:
    """Every page the statements of one proposition point to, once each, with the chapter of the first statement."""
    index = list(index)
    found: dict[str, dict[str, Any]] = {}
    for statement in record.get("statements") or []:
        match = match_statement(statement, index, proposition_title)
        if match and match["page_id"] not in found:
            found[match["page_id"]] = {**match, "chapter": statement.get("chapter"),
                                       "sent_as_written": statement.get("sent_as_written"),
                                       "deadline_as_written": statement.get("deadline_as_written")}
    return sorted(found.values(), key=lambda m: m["page_id"])
