"""The gate in front of ideas for giving a service in another way (issue #160).

An idea says what a kommune can do so that the same people can give the service to more: digital help, AI, a small tool the
kommune makes itself, a simpler way to work, prevention, or doing it with others. A language model writes it before the
build, as one line of kind ``service_idea`` in the files of drafts given with ``--model-drafts``. No model is called here.
The owner set the frame on 24 December 2026: an idea is about how the work is done, and never about taking money from one
group and giving it to another, which is a political question.

**What an idea must keep to**, or it is left out whole:

1. It names a kind of idea in ``WAYS`` and at least one service area of the build, or ``all`` for work every service has.
2. It says what speaks for it and what speaks against it. No sentence holds a figure: what was measured somewhere is told in
   words, with the source beside it.
3. What it says about the law passes ``modeltext.check_claim``: every claim cites a section of this build that is not
   repealed, and a quotation stands there word for word.
4. An example names who did it, what they did and what was measured, or that nothing was, with the publisher, the title, an
   https address and the day the page was read.
5. It rests on something: at least one example or one claim about the law.
6. No sentence proposes to move money between groups (``MOVES_MONEY``).

**What the gate cannot see.** Whether a page says what the example says it does, whether what worked in one kommune works in
another, whether the law allows it in the case at hand, and whether an idea is wise. An idea that passes is still unreviewed.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from datetime import date
from typing import Any

from .kommunebrief import MOVES_MONEY, loose_digits
from .modeltext import REVIEW_STATUS, Sources, check_claim, mark

KIND = "service_idea"
EVERY_AREA = "all"
WAYS = ("digital", "ai", "own_tool", "simpler", "tasks", "together", "prevent")
FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "areas", "way", "title", "gives", "costs", "law", "needs_new_law", "examples"}
EXAMPLE = {"who", "did", "measured", "source"}
SOURCE = {"publisher", "title", "url", "read_on"}



def _day(text: Any) -> bool:
    try:
        return date.fromisoformat(text).isoformat() == text
    except (TypeError, ValueError):
        return False


def check(idea: Mapping[str, Any], sources: Sources, areas: Collection[str]) -> tuple[dict[str, Any] | None, list[str]]:
    """``(row, [])`` for an idea that may be shown, or ``(None, reasons)``. It is taken whole or not at all."""
    if set(idea) != FIELDS or not isinstance(idea["areas"], list) or not isinstance(idea["law"], list) or not isinstance(idea["examples"], list) or not isinstance(idea["needs_new_law"], bool):
        return None, ["idea_not_read"]   # a text in a field nothing checks would pass unread
    reasons: list[str] = []
    said = [idea["title"], idea["gives"], idea["costs"]]
    if idea["way"] not in WAYS:
        reasons.append(f"way_not_known: {idea['way']}")
    if not idea["areas"] or (strange := [a for a in idea["areas"] if a != EVERY_AREA and a not in areas]):
        reasons.append("area_not_in_build" + (f": {', '.join(map(str, strange))}" if idea["areas"] else ""))
    for example in idea["examples"]:
        if not isinstance(example, Mapping) or set(example) != EXAMPLE or not isinstance(example["source"], Mapping) or set(example["source"]) != SOURCE:
            return None, ["example_not_read"]
        source = example["source"]
        said += [example["who"], example["did"], *([example["measured"]] if example["measured"] is not None else [])]
        if not all(isinstance(source[k], str) and source[k].strip() for k in SOURCE) or not source["url"].startswith("https://") or not _day(source["read_on"]):
            reasons.append("source_not_named")
    if not all(isinstance(t, str) and t.strip() for t in said):
        return None, ["idea_not_read"]
    reasons += [f"figure_typed_in: {', '.join(loose)}: {t[:60]}" for t in said if (loose := loose_digits(t))]
    law = []
    for claim in idea["law"]:
        row, faults = check_claim(claim, sources, idea["written_on"])
        reasons += faults
        law.append(row)
    if not idea["law"] and not idea["examples"]:
        reasons.append("rests_on_nothing")
    if moved := [t[:60] for t in said if MOVES_MONEY.search(t)]:
        reasons.append(f"moves_money_between_groups: {moved[0]}")
    if reasons:
        return None, list(dict.fromkeys(reasons))
    return {k: idea[k] for k in ("id", "written_on", "generated_by", "review_status", "areas", "way", "title", "gives", "costs", "needs_new_law", "examples")} | {
        "law": law, "mark": mark("proposal", idea["generated_by"], idea["written_on"])}, []


def marked(row: Mapping[str, Any]) -> bool:
    return bool(row["generated_by"].get("model") and row["generated_by"].get("version") and row["review_status"] == REVIEW_STATUS
                and row["mark"] == mark("proposal", row["generated_by"], row["written_on"]))
