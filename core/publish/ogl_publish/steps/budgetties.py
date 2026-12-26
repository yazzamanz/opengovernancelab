"""Which posts of the state budget pay for what a law or a section is about, or bring in what it charges (the owner, 26 December 2026: "Make sure the Lovlab … uses this").

An AI model paired laws with the budget by reading both titles and the section. Nobody has reviewed the pairs. The file,
``core/publish/sources/budget_ties.json``, holds no amount: the amounts are the state budget's own, and the page joins them by chapter and post.

**A number of a post is used again for something else.** Chapter 225 post 62 was once free half days in SFO and is today a grant to SFO in
some areas. So each pair names the titles it was made for, and a pair whose titles the newest budget no longer has is left out and noted.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "budget_ties"
FILE = Path(__file__).resolve().parents[2] / "sources" / "budget_ties.json"
SOURCE = "this project's pairs of laws and posts of the state budget, made by an AI model, unreviewed"
ATTRIBUTION = "Koblingene mellom lov og budsjett er laget av KI og er ikke validert."
MARKING = "budget ties: every pair names the model that made it, is unreviewed and says why"
BUDGET = "state_budget_post"

BUDGET_TIE = Table(
    name=INPUT[:-1], sources=(INPUT, "law_graph"),
    description="A law, a chapter of it or a section, and the chapter and posts of the state budget that pay for what it is about, or bring in what it charges. An AI model's pairs, unreviewed. The amounts are for the whole post.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("document_id", nullable=False),
        Column("law_chapter", description="the chapter of the law, as its section numbers begin (8 for § 8-1); empty when the pair is for the whole law or for one section"),
        Column("section_number", description="the one section the pair is for"),
        Column("side", nullable=False, description="spending or income"), Column("budget_chapter", nullable=False, description="four digits, as in the state budget"), Column("chapter_title", nullable=False),
        Column("posts", "json", description="the posts and their titles; empty for the whole chapter without loans (posts 90 to 99)"),
        Column("why", nullable=False, description="how the two belong together, in Norwegian"),
        Column("link_class", nullable=False), Column("generated_by", nullable=False), Column("drafted", nullable=False), Column("review_status", nullable=False),
    ))


def covers(tie: Mapping[str, Any], document: str, number: str) -> bool:
    """Whether a pair is about a section. The page asks the same (``lab_money.js``)."""
    if tie["document_id"] != document:
        return False
    if tie["section_number"]:
        return tie["section_number"] == number
    return not tie["law_chapter"] or number.split("-")[0] == tie["law_chapter"]


def titles_gone(tie: Mapping[str, Any], budget: Mapping[tuple[str, int], tuple[str, str]]) -> bool:
    """Whether the budget no longer calls the chapter or one of the posts what it was called when the pair was made."""
    if tie["posts"] is None:
        return tie["chapter_title"] not in {chapter for (number, _), (chapter, _) in budget.items() if number == tie["budget_chapter"]}
    return any(budget.get((tie["budget_chapter"], p["post"])) != (tie["chapter_title"], p["title"]) for p in tie["posts"])


def run(build: Build, options: Mapping[str, Any]) -> None:
    source = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    about = source["about"]
    rows = [{**tie, **{k: about[k] for k in ("link_class", "generated_by", "drafted", "review_status")}} for tie in source["ties"]]
    build.check_none(MARKING, [r["id"] for r in rows if not (r["generated_by"] and r["why"] and r["review_status"] == "unreviewed" and r["side"] in ("spending", "income") and re.fullmatch(r"\d{4}", r["budget_chapter"]))])
    build.check_none("budget ties: no pair is there twice", sorted({r["id"] for r in rows if sum(x["id"] == r["id"] for x in rows) > 1}))
    numbers: dict[str, list[str]] = {}
    for s in build.rows("section"):
        numbers.setdefault(s["document_id"], []).append(s["number"] or "")
    known = [r for r in rows if any(covers(r, r["document_id"], n) for n in numbers.get(r["document_id"], []))]
    renamed: list[str] = []
    if BUDGET in build.tables:
        posts = build.rows(BUDGET)   # one row per year
        newest = max((p["year"] for p in posts), default=None)
        titles = {side: {(p["chapter"], p["post"]): (p["chapter_title"], p["post_title"]) for p in posts if p["side"] == side and p["year"] == newest and p["amount"]} for side in ("spending", "income")}
        renamed = [r["id"] for r in known if titles_gone(r, titles[r["side"]])]
    build.add(BUDGET_TIE, [r for r in known if r["id"] not in renamed])
    build.notes[INPUT] = {"pairs": len(known) - len(renamed), "law_or_section_not_in_the_build": [r["id"] for r in rows if r not in known], "the_budget_has_other_titles": renamed}
