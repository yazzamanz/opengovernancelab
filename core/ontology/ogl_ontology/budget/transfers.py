"""The state budget's posts 60 to 69, "transfers to kommuner and fylkeskommuner", one by one (issue #14, first part).

For one year, every such post is put in one of two classes, by the side of the budget it stands on:

* ``transfer_out``: an expenditure post. Money from the state to kommuner or fylkeskommuner.
* ``payment_in``: an income post (chapters from 3000). Money from kommuner to the state, such as the
  kommune's own share of state child welfare.

Two more things are said about each post, and neither is a judgement:

* ``level_as_named``: which level the chapter's and the post's own names say the money goes to, read from the
  words "kommune" and "fylkeskommune" and nothing else. Most names say neither.
* ``curated_links``: the hand-written links of ``state_budget_links.csv`` that cover the post.

What a post pays for, in terms of services or KOSTRA functions, is not worked out here. That needs a person
who reads the budget proposition; this is the list such a person would start from.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from . import link_id, load_links

RECORD_TYPE = "state_transfers"
POST_GROUP = "transfers_to_kommuner"
_FYLKE_RE = re.compile(r"fylkeskommun|fylkesvei|fylkesveg|\bfylkene\b", re.IGNORECASE)
_KOMMUNE_RE = re.compile(r"(?<!fylkes)(?<![a-zæøå])kommun(?:e|en|er|ene|ar|ane|al|ale|alt)\b", re.IGNORECASE)


def level_as_named(*names: str) -> str:
    """``kommune``, ``fylkeskommune``, ``kommune og fylkeskommune`` or ``not_named``, from the words of the names."""
    text = " ".join(names)
    fylke, kommune = bool(_FYLKE_RE.search(text)), bool(_KOMMUNE_RE.search(text))
    if fylke and kommune:
        return "kommune og fylkeskommune"
    return "fylkeskommune" if fylke else "kommune" if kommune else "not_named"


def transfers(lines: Iterable[Mapping[str, Any]], year: int, links: Iterable[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Every post 60 to 69 of one year, classified, with the adopted amount in kroner."""
    links = list(links if links is not None else load_links())
    posts = []
    for line in lines:
        if line["year"] != year or line["post_group"] != POST_GROUP:
            continue
        # A hand-written link names either its posts or a whole post group of the chapter.
        covering = [link for link in links if link["kapittel"] == line["kapittel"]
                    and (line["post"] in link["posts"] if link["posts"] else link["post_group"] == POST_GROUP)]
        posts.append({
            "budget_line": line["id"], "kapittel": line["kapittel"], "kapittel_name": line["kapittel_name"], "post": line["post"],
            "post_name": line["post_name"], "department": line["fagdepartement"]["name"],
            "class": "payment_in" if line["side"] == "income" else "transfer_out",
            "adopted": line["adopted"], "appropriation": line["appropriation"],
            "level_as_named": level_as_named(line["kapittel_name"], line["post_name"]), "level_basis": "words_in_the_names",
            "curated_links": [{"id": link_id(link["id"]), "kind": link["kind"], "target": link["target"] or None, "level": link["level"]} for link in covering],
        })
    posts.sort(key=lambda p: (p["kapittel"], p["post"]))
    out = [p for p in posts if p["class"] == "transfer_out"]
    total = sum(p["adopted"] for p in out)

    def part(rows: list[dict[str, Any]]) -> dict[str, Any]:
        amount = sum(p["adopted"] for p in rows)
        return {"posts": len(rows), "adopted": amount, "share_of_adopted": round(amount / total, 4) if total else None}

    return {
        "type": RECORD_TYPE, "year": year, "posts": posts,
        "summary": {
            "posts": len(posts), "by_class": dict(Counter(p["class"] for p in posts)),
            "adopted_transfers_out": total, "adopted_payments_in": sum(p["adopted"] for p in posts if p["class"] == "payment_in"),
            "transfers_out_by_level_as_named": {level: part([p for p in out if p["level_as_named"] == level])
                                                for level in ("kommune", "fylkeskommune", "kommune og fylkeskommune", "not_named")},
            "transfers_out_with_a_curated_link": part([p for p in out if p["curated_links"]]),
            "transfers_out_without_a_curated_link": part([p for p in out if not p["curated_links"]]),
            "by_kind_of_curated_link": {kind: part([p for p in out if any(link["kind"] == kind for link in p["curated_links"])])
                                        for kind in sorted({link["kind"] for p in out for link in p["curated_links"]})},
            "largest_without_a_curated_link": [{"budget_line": p["budget_line"], "kapittel_name": p["kapittel_name"], "post_name": p["post_name"], "adopted": p["adopted"]}
                                               for p in sorted((p for p in out if not p["curated_links"]), key=lambda p: -p["adopted"])[:10]],
        },
        "what_is_not_here": "What each post pays for, as a service or a KOSTRA function. The names do not say it, and nothing is guessed.",
    }
