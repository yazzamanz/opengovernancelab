"""How often the graph is right, counted against a reading of the source (issues #198 and #116).

``measure`` puts a reader's count beside the graph's answer for the same sample and gives the rows and the figures.
Nothing is estimated and nothing is scored: every figure is k of n over rows that are listed. The rules for what
counts, and how the sample was drawn, are in ``core/ontology/lab/graph_accuracy_test/README.md``.

- **Precision** (``precision``): of what the graph has and could be judged, the share that is right.
- **Share found** (``found``): of what is there to find, the share the graph has.

``stage`` is ``first`` for the count as it was made, and ``second`` after every difference was read again.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

SIDES = {"graph": ("reader_missed", "graph_wrong", "outside"), "count": ("graph_missed", "reader_wrong")}
LINK_OUTCOMES = ("right", "wrong", "missed", "right_document", "not_in_the_packs", "unsure")


def interval(hits: int, of: int) -> tuple[float, float] | tuple[None, None]:
    """Wilson's 95 per cent interval for a share, to three decimals."""
    if not of:
        return None, None
    z, p = 1.96, hits / of
    centre, half = p + z * z / (2 * of), z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    return round(max(0.0, (centre - half) / (1 + z * z / of)), 3), round(min(1.0, (centre + half) / (1 + z * z / of)), 3)


def figure(key: str, case: str, name: str, stage: str, hits: int, of: int, unsure: int = 0) -> dict[str, Any]:
    low, high = interval(hits, of)
    return {"id": key, "value_case": case, "measure": name, "stage": stage, "hits": hits, "of": of,
            "share": round(hits / of, 3) if of else None, "low": low, "high": high, "unsure": unsure}


def compare_references(count: Iterable[Mapping[str, Any]], graph: Mapping[str, Iterable[Mapping[str, Any]]],
                       second: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One row for each reference the count or the graph has, and for each the reader was unsure of.

    A reference only one side has must have been read a second time, and nothing else may have been.
    """
    key = lambda r: (r["section"], r["document"], r["place"])  # noqa: E731
    counted = {key(r): r for r in count}
    answered = {(section, r["document"], r["place"]) for section, rows in graph.items() for r in rows}
    read_again = {key(r): r for r in second}
    out = []
    for where in sorted(answered | {k for k, r in counted.items() if r["answer"] in ("yes", "unsure")}):
        answer, in_graph = counted.get(where, {}).get("answer", "no"), where in answered
        row = {"section_id": where[0], "document_id": where[1], "place": where[2], "by_range": bool(counted.get(where, {}).get("by_range")),
               "found_by": "unsure" if answer == "unsure" else "both" if in_graph and answer == "yes" else "graph" if in_graph else "count",
               "verdict": None, "cause": None, "note": counted.get(where, {}).get("note")}
        if row["found_by"] in SIDES:
            again = read_again.pop(where, None)
            if again is None or again["verdict"] not in SIDES[row["found_by"]]:
                raise ValueError(f"{where}: found only by the {row['found_by']}, and the second reading does not say why")
            row.update(verdict=again["verdict"], cause=again.get("cause"), note=again.get("note") or row["note"])
        out.append(row)
    if read_again:
        raise ValueError(f"read a second time, but not a difference: {sorted(read_again)[:3]}")
    return out


def judge_link(stated: Mapping[str, Any], landed: Mapping[str, Any]) -> str:
    """Where one stated legal basis landed, against what the reader says it states. One of ``LINK_OUTCOMES``."""
    if stated["stated"] == "unsure":
        return "unsure"
    on_section = landed["landed_number"] is not None
    if stated["stated"] == "document":
        if on_section or landed["landed_document"] not in (None, stated["document"]):
            return "wrong"
        return "right_document" if landed["landed_document"] else "missed" if landed["document_in_packs"] else "not_in_the_packs"
    if on_section:
        same = landed["landed_document"] == stated["document"] and landed["landed_number"].lower() in stated["numbers"]
        return "right" if same else "wrong"
    if landed["landed_document"] not in (None, stated["document"]):
        return "wrong"
    return "missed" if landed["numbers_in_packs"] else "not_in_the_packs"


def compare_links(stated: Iterable[Mapping[str, Any]], landed: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in stated:
        answer = landed[row["link"]]
        several = row["stated"] == "sections" and set(row["numbers"]) == set(answer["numbers_in_packs"])
        out.append({"id": row["link"], "form": answer["form"], "reference_as_written": answer["reference"], "title_as_written": answer["title"],
                    "stated": row["stated"], "stated_document": row["document"], "stated_numbers": row["numbers"],
                    "landed_document": answer["landed_document"], "landed_number": answer["landed_number"], "outcome": judge_link(row, answer),
                    # a form that states several sections has one link for each; this says whether every one of them is there
                    "not_covered": sorted(set(row["numbers"]) - {n.lower() for n in answer["statement_lands_on"]}) if several else None,
                    "note": row.get("note")})
    return out


def figures(references: list[Mapping[str, Any]], links: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    by, verdicts, outcomes = Counter(r["found_by"] for r in references), Counter(r["verdict"] for r in references), Counter(r["outcome"] for r in links)
    right = by["both"] + verdicts["reader_missed"]
    several = [r for r in links if r["not_covered"] is not None]
    return [
        figure("uc1_precision_first", "UC1", "precision", "first", by["both"], by["both"] + by["graph"], by["unsure"]),
        figure("uc1_found_first", "UC1", "found", "first", by["both"], by["both"] + by["count"], by["unsure"]),
        figure("uc1_precision", "UC1", "precision", "second", right, right + verdicts["graph_wrong"], by["unsure"]),
        figure("uc1_found", "UC1", "found", "second", right, right + verdicts["graph_missed"], by["unsure"]),
        # a link counts as landing on a section when it does; a law named as a whole is not in these two
        figure("uc5_precision", "UC5", "precision", "first", outcomes["right"], outcomes["right"] + sum(r["outcome"] == "wrong" and r["landed_number"] is not None for r in links), outcomes["unsure"]),
        figure("uc5_found", "UC5", "found", "first", outcomes["right"],
               outcomes["right"] + sum(r["outcome"] in ("wrong", "missed") and r["stated"] != "document" for r in links), outcomes["unsure"]),
        figure("uc5_whole_statement", "UC5", "whole_statement", "first", sum(not r["not_covered"] for r in several), len(several)),
    ]


def measure(sample: Mapping[str, Any], count: Mapping[str, Any], links: Mapping[str, Any], graph: Mapping[str, Any], second: Mapping[str, Any]) -> dict[str, Any]:
    """The rows and the figures, with who counted and what was measured."""
    drawn = [dict(s, group=group) for group, rows in sample["sections"].items() for s in rows]
    if {r["section"] for r in count["rows"]} != {s["section"] for s in drawn} or [r["link"] for r in links["rows"]] != sample["links"]:
        raise ValueError("the count is not of the sample that was drawn")
    who = {"counted_by": count["counted_by"], "generated_by": count["generated_by"], "review_status": count["review_status"]}
    references = compare_references(count["rows"], graph["sections"], second["rows"])
    documents = graph["documents"]
    sections = []
    for s in drawn:
        mine = [r for r in references if r["section_id"] == s["section"]]
        by = Counter(r["found_by"] for r in mine)
        sections.append({"id": s["section"], "document_id": s["law"], "document_title": documents[s["law"]], "number": s["number"], "group": s["group"],
                         "places_read": s["places"], "both": by["both"], "only_count": by["count"], "only_graph": by["graph"], "unsure": by["unsure"], **who})
    rows = [dict(r, id="|".join((r["section_id"], r["document_id"], r["place"])), document_title=documents[r["document_id"]], **who) for r in references]
    judged = [dict(r, counted_by=links["counted_by"], generated_by=links["generated_by"], review_status=links["review_status"]) for r in compare_links(links["rows"], graph["links"])]
    return {"type": "graph_accuracy", "measured_on": count["counted_on"], **who, "measured": graph["measured"],
            "sections_in_the_frame": sample["sections_in_the_frame"], "links_in_the_frame": sample["links_in_the_frame"],
            "figures": figures(rows, judged), "sections": sections, "references": rows, "links": judged}
