"""The state budget: what comes in and goes out, what each ministry has, the lines behind each group, and the laws an AI has tied to them."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .common import Files, Source

# The groups of state_budget.json, as the page's picture joins them.
INCOME = {"tax_people": "intax_people", "social_security": "intax_people", "vat": "invat", "fees": "invat", "employers": "inemployers", "tax_companies": "intax_companies",
          "returns": "inreturns", "other": "inreturns", "fund": "infund"}
SPENDING = {"pension": "pension", "sick": "sick", "families": "families", "jobless": "jobless", "students": "jobless", "power": "power", "housing": "power", "kommuner": "kommuner",
            "hospitals": "hospitals", "care": "care", "schools": "schools", "state": "state", "defence": "defence", "roads": "roads", "abroad": "abroad", "business": "business",
            "farming": "business", "associations": "associations", "lenders": "associations", "others": "associations"}


def _model(row: dict[str, Any]) -> str:
    by = row.get("generated_by") or {}
    return " ".join(str(by[k]) for k in ("model", "version") if by.get(k))


def _note(group: dict[str, Any], year: int | None) -> list[Any] | None:
    """What an AI wrote on why a group's amount moves: ``[text, [[address, words]], model, written on, the budget year it is about]`` (issue #1309)."""
    note = group.get("note")
    return note and [note["text"], [[link["url"], link["words"]] for link in note.get("links") or []], _model(note), note.get("written_on"), year]


def flows(source: Source) -> dict[str, Any]:
    """Billions of kroner, one decimal, for every year the build has. A group of income has its note as a fourth item, or None."""
    budget, over = source.state_budget, source.read("twin_time.json")["budgets"]
    billions = lambda rows: {row["id"]: [round(amount / 1e9, 1) for amount in row["amounts"]] for row in rows}  # noqa: E731
    return {"years": over["years"], "in": [[g["id"], g["title"], g["what"], _note(g, budget.get("year"))] for g in budget["income"]], "out": [[g["id"], g["title"], g["what"]] for g in budget["receivers"]],
            "ain": billions(over["income"]), "aout": billions(over["receivers"])}


def ministries(source: Source) -> dict[str, Any]:
    """``depadm``: for each ministry, in millions of kroner, what it has to run itself (its own chapter, post 1) before and now, what it and its agencies have to run
    themselves before and now, and all it has; then Stortinget's decision for its own chapter, post 1 (null when the build has none), and the three largest posts
    for running costs in the rest of its budget, ``[chapter, chapter title, post, post title, now]`` (issue #1310: they are not all agencies' wages, premises and IT).
    ``grant``: all it has, in billions."""
    amounts = dict(zip(source.pyramid["ministries"], source.pyramid["budget"]["amounts"]))
    sums: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    decided: dict[str, str | None] = {}
    rest: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for line in source.state_budget["spending_lines"]:
        if line["post_group"] == "operations":
            of, own = sums[line["ministry"]], line["chapter_title"] == line["ministry"] and line["post"] == 1
            for i, year in enumerate(("before", "now")):
                of[2 + i] += line[year] or 0
                if own:
                    of[i] += line[year] or 0
            if own:
                decided.setdefault(line["ministry"], line["source_url"] if line.get("source") == "stortinget" and line.get("source_url") else None)
            elif line["now"]:
                rest[line["ministry"]].append(line)
    largest = lambda name: [[line["chapter"], line["chapter_title"], line["post"], line["post_title"], round(line["now"] / 1e6, 1)]  # noqa: E731
                            for line in sorted(rest[name], key=lambda line: -line["now"])[:3]]
    return {"depadm": {name: [*(round(n / 1e6) for n in (*four, amounts.get(name) or 0)), decided.get(name), largest(name)] for name, four in sums.items() if name.endswith("departementet")},
            "grant": [round((amount or 0) / 1e9, 3) for amount in source.pyramid["budget"]["amounts"]], "grantm": source.pyramid["ministries"]}


def _tied(tie: dict[str, Any], line: dict[str, Any]) -> bool:
    return line["chapter"].zfill(4) == tie["budget_chapter"] and (not tie["posts"] or line["post"] in {post["post"] for post in tie["posts"]})


def paid_by_law(source: Source) -> dict[int, list[list[Any]]]:
    """``{law: [[spending before, now], [income before, now], ties]}`` in billions, by the ties an AI proposed. A budget line is counted once for a law.

    ``ties`` says what the sums are made of (issue #1309), the largest first: ``[side (0 spending, 1 income), chapter, chapter title, posts, before, now, why, model, written on]``.
    ``posts`` is ``[[post, title]]`` as the tie names them, and empty when the tie is the whole chapter; the amounts are millions of kroner. ``why`` is
    the tie's own words, written by the model named, on that day. A line that two ties of a law share is in both of them, and once in the sums."""
    lines = {"spending": source.state_budget["spending_lines"], "income": source.state_budget["income_lines"]}
    found: dict[int, dict[str, dict[tuple[Any, ...], tuple[int, int]]]] = {}
    ties: dict[int, list[list[Any]]] = defaultdict(list)
    for tie in source.read("budget_ties.json"):
        if tie["document_id"] in source.rules:
            law = source.rules[tie["document_id"]]
            of = found.setdefault(law, {"spending": {}, "income": {}})[tie["side"]]
            own = [(line["before"] or 0, line["now"] or 0) for line in lines[tie["side"]] if _tied(tie, line)]
            for line in lines[tie["side"]]:
                if _tied(tie, line):
                    of[line["chapter"], line["post"], line["post_title"]] = (line["before"] or 0, line["now"] or 0)
            if own:
                ties[law].append([int(tie["side"] == "income"), tie["budget_chapter"], tie.get("chapter_title"), [[post["post"], post.get("title")] for post in tie["posts"] or []],
                                  *(round(sum(pair[i] for pair in own) / 1e6, 1) for i in (0, 1)), tie.get("why"), _model(tie), tie.get("written_on")])
    return {law: [*([round(sum(pair[i] for pair in sides[side].values()) / 1e9, 3) for i in (0, 1)] for side in ("spending", "income")), sorted(ties[law], key=lambda tie: -tie[5])]
            for law, sides in found.items() if any(sides.values())}


def write_lines(files: Files, source: Source) -> None:
    """``budsjett.json``: the lines behind each group of the picture, by chapter, with Stortinget's own decision for each."""
    ties = source.read("budget_ties.json")
    addresses: list[str] = []
    chapters: dict[str, dict[tuple[str, str], list[Any]]] = {}
    laws: dict[str, dict[int, dict[tuple[Any, ...], int]]] = defaultdict(lambda: defaultdict(dict))
    for side, lines in (("spending", source.state_budget["spending_lines"]), ("income", source.state_budget["income_lines"])):
        for line in lines:
            group = INCOME.get(line.get("income_group")) if side == "income" else "out" + SPENDING[line["receiver"]] if line.get("receiver") in SPENDING else None
            if group is None:
                continue
            row = chapters.setdefault(group, {}).setdefault((line["chapter"], line["chapter_title"]), [line["chapter"], line["chapter_title"], 0, 0, -1, [], line.get("ministry") or ""])
            before, now = line["before"] or 0, line["now"] or 0
            row[2] += before
            row[3] += now
            if row[4] < 0 and line["source"] == "stortinget" and line["source_url"]:
                if line["source_url"] not in addresses:
                    addresses.append(line["source_url"])
                row[4] = addresses.index(line["source_url"])
            row[5].append([line["post"], line["post_title"], round(before / 1e6, 1), round(now / 1e6, 1)])
            for tie in ties:
                if tie["side"] == side and tie["document_id"] in source.rules and _tied(tie, line):
                    laws[group][source.rules[tie["document_id"]]][line["chapter"], line["post"], line["post_title"]] = now
    out = {}
    for group, rows in chapters.items():
        biggest = sorted(rows.values(), key=lambda row: -max(row[2], row[3]))
        out[group] = [[[*row[:2], round(row[2] / 1e6, 1), round(row[3] / 1e6, 1), row[4], sorted(row[5], key=lambda post: -post[3]), row[6]] for row in biggest],
                      sorted(([law, round(sum(posts.values()) / 1e6, 1)] for law, posts in laws[group].items()), key=lambda pair: -pair[1])]
    files.write("budsjett.json", {"u": addresses, "g": out})
