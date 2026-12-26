#!/usr/bin/env python3
"""Before a build is made from a law graph: is the graph sound, whatever packs it was built from?

    python scripts/check_graph.py CORPUS_GRAPH.json

The test suites run on two pinned packs and check counts that hold for those packs alone. A nightly build reads
the packs of that night, which no suite has run on. This runs the checks that must hold for any packs:

- the schema check of the law graph agent gives no error;
- no node id and no edge id stands twice, and every edge goes between nodes that are there;
- every section stands in a document and under a heading that are there;
- no file of the packs was left out because the parser could not read it;
- the graph is not much smaller than one would expect of Lovdata's two packs.

- ten named laws are there, each with at least half the sections it had when the list was written, and
  forvaltningsloven has a § 28 with text (named by QA; a law that is repealed must be taken off the list by hand,
  and until then the build stops, which is the point: someone should look);
- no paragraph holds the text of the list points that follow it, run together (issue #471: the law's words shown twice);
- every word that stands under a section in the file is in the section's text, in the same order (issue #488). The parser
  compares each section with the file as it reads it, and names in the graph those where a word is left out;
- at least nine in ten documents name a ministry, as Lovdata's header does: far fewer means the field was renamed;
- every word of a document that stands outside its sections (annexes and other text) is in the text beside them, in the same
  order (issue #515). The parser compares each document with its file, headings and all, and any difference stops the build;
- every picture in a document is counted on the section or the text it stands in, so that the page can say that it is not shown
  (issue #516);
- no such text lists private persons, as a sanctions list does, has a birth date or a national id in it, names an applicant that may be a person, or has anything that looks like a name and is not on
  the list of names someone has read (law_graph_agent.private_persons.NAMES_READ): those are held back (AGENTS.md, section 4, rule 3);
- where a name that was read and may not be shown is taken out (NAMES_HELD, issue #546), the text says so in as many places as the graph counts;
- at least nine in ten sections have text, and at least six in ten references land on a node.

Exits 1 with what failed. It prints, and does not judge, what may change from night to night (how many documents,
how many sections share a number).
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core" / "agents" / "law_graph_agent"))

from law_graph_agent.private_persons import NAME_LEFT_OUT, is_about_private_persons  # noqa: E402
from law_graph_agent.validate import validate_graph  # noqa: E402

# Lovdata's two packs have held about 750 laws and 5,300 other documents. Far fewer means a pack was cut short or
# was not the pack; the bound is wide on purpose and is not a count anyone must keep up to date.
FEWEST_DOCUMENTS = 4000
FEWEST_SECTIONS = 60000
# Laws that must be there, with half the number of sections each had in the packs of 16 December 2026.
NAMED_LAWS = {
    "law:1814-05-17-0": ("Grunnloven", 61), "law:1967-02-10-0": ("forvaltningsloven", 35), "law:2018-06-22-83": ("kommuneloven", 94),
    "law:2011-06-24-30": ("helse- og omsorgstjenesteloven", 45), "law:2005-06-17-64": ("barnehageloven", 38),
    "law:2023-06-09-30": ("opplæringslova", 101), "law:2008-06-27-71": ("plan- og bygningsloven", 131),
    "law:2016-05-27-14": ("skatteforvaltningsloven", 75), "law:2005-05-20-28": ("straffeloven", 200), "law:2005-06-17-62": ("arbeidsmiljøloven", 98),
}
# An act that takes the place of a named law, with half the sections it had in the same packs. While both stand in the
# pack (the forvaltningslov of 1967, 71 sections, and that of 20 June 2025 no. 81, 100 sections, both in the pack of
# 16 December 2026) each of them must meet its own floor, and each must have the section that must have text. When
# one of them is gone from the pack, the checks hold for the one that is there. At least one must be there.
ALSO_KNOWN_AS = {"law:1967-02-10-0": {"law:2025-06-20-81": 50}}
MUST_HAVE_TEXT = ("law:1967-02-10-0", "28", "forvaltningsloven § 28")
LEAST_SHARE_WITH_TEXT = 0.90   # 0.96 on the packs of 16 and 18 December 2026
LEAST_SHARE_WITH_MINISTRY = 0.90   # all but one document in the packs of 23 December 2026
LEAST_SHARE_LANDING = 0.60     # 0.74 on the same packs


def sections_with_repeated_text(nodes: list[dict]) -> list[str]:
    """The sections where a paragraph holds the text of two or more of the paragraphs right after it, run together.

    That is what a list read twice looks like. One paragraph that ends with the words of the next is not counted: laws
    do write "fylkeskommuner" and then "kommuner". Nor are a few signs, such as two points that both read "– – –".
    """
    paragraphs: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for n in nodes:
        if n["type"] == "paragraph" and n.get("text"):
            paragraphs[str(n["section_id"])].append((int(n.get("ordinal") or 0), re.sub(r"\s+", "", n["text"])))
    found = []
    for section, rows in paragraphs.items():
        texts = [text for _, text in sorted(rows)]
        for i, text in enumerate(texts):
            after, held = "", 0
            for following in texts[i + 1:]:
                if after + following not in text:
                    break
                after, held = after + following, held + 1
            if held > 1 and len(after) >= 12:
                found.append(section)
                break
    return found


def check(graph: dict) -> tuple[list[str], dict]:
    failed: list[str] = []
    nodes, edges, meta = graph["nodes"], graph["edges"], graph.get("meta", {})
    by_type = Counter(n["type"] for n in nodes)
    errors = validate_graph(graph)
    if errors:
        failed.append(f"the schema check gives {len(errors)} errors; first: {errors[:3]}")
    ids = Counter(str(n["id"]) for n in nodes)
    twice = [i for i, n in ids.items() if n > 1]
    if twice:
        failed.append(f"{len(twice)} node ids stand twice; first: {twice[:3]}")
    edge_twice = [i for i, n in Counter(str(e["id"]) for e in edges).items() if n > 1]
    if edge_twice:
        failed.append(f"{len(edge_twice)} edge ids stand twice; first: {edge_twice[:3]}")
    loose = [e["id"] for e in edges if str(e["from"]) not in ids or str(e["to"]) not in ids]
    if loose:
        failed.append(f"{len(loose)} edges go to or from a node that is not there; first: {loose[:3]}")
    kinds = {str(n["id"]): n["type"] for n in nodes}
    homeless = [n["id"] for n in nodes if n["type"] == "section"
                and (kinds.get(str(n.get("law_id"))) not in ("law", "forskrift") or kinds.get(str(n.get("chapter_id"))) != "chapter")]
    if homeless:
        failed.append(f"{len(homeless)} sections stand in no document or under no heading; first: {homeless[:3]}")
    left_out = meta.get("files_left_out") or []
    if left_out:
        failed.append(f"{len(left_out)} files were left out because the parser could not read them; first: {left_out[:3]}")
    documents = by_type["law"] + by_type["forskrift"]
    if documents < FEWEST_DOCUMENTS or by_type["section"] < FEWEST_SECTIONS:
        failed.append(f"the graph has {documents} documents and {by_type['section']} sections; fewer than {FEWEST_DOCUMENTS} and {FEWEST_SECTIONS} is not Lovdata's two packs whole")
    in_law = Counter(str(n.get("law_id")) for n in nodes if n["type"] == "section")
    def floors(law: str, fewest: int) -> dict[str, int]:
        return {law: fewest, **ALSO_KNOWN_AS.get(law, {})}

    for law, (name, fewest) in NAMED_LAWS.items():
        there = {i: floor for i, floor in floors(law, fewest).items() if kinds.get(i) == "law"}
        if not there:
            failed.append(f"{name} ({' or '.join(floors(law, fewest))}) is not in the graph")
        for i, floor in there.items():
            if in_law[i] < floor:
                failed.append(f"{name} ({i}) has {in_law[i]} sections; fewer than {floor} is less than half of what it had")
    with_text = {str(n["section_id"]) for n in nodes if n["type"] == "paragraph" and n.get("text")}
    law, wanted, name = MUST_HAVE_TEXT
    has_it = {str(n.get("law_id")) for n in nodes if n["type"] == "section" and str(n.get("number")) == wanted and str(n["id"]) in with_text}
    ids = [i for i in floors(law, 0) if kinds.get(i) == "law"] or [law]   # each of them that is in the pack; the named one if none is
    for i in ids:
        if i not in has_it:
            failed.append(f"{name} is not there with text" + (f" ({i})" if len(floors(law, 0)) > 1 else ""))
    share_text = (sum(1 for n in nodes if n["type"] == "section" and str(n["id"]) in with_text) / by_type["section"]) if by_type["section"] else 0.0
    if share_text < LEAST_SHARE_WITH_TEXT:
        failed.append(f"{share_text:.1%} of sections have text; fewer than {LEAST_SHARE_WITH_TEXT:.0%}")
    share_ministry = (sum(1 for n in nodes if n["type"] in ("law", "forskrift") and n.get("ministries")) / documents) if documents else 0.0
    if share_ministry < LEAST_SHARE_WITH_MINISTRY:
        failed.append(f"{share_ministry:.1%} of documents name a ministry; fewer than {LEAST_SHARE_WITH_MINISTRY:.0%}")
    repeated = sections_with_repeated_text(nodes)
    if repeated:
        failed.append(f"{len(repeated)} sections have a paragraph that repeats the list points after it; first: {repeated[:3]}")
    words_left_out = meta.get("sections_with_words_left_out")
    if words_left_out is None:
        failed.append("the graph does not say whether a section's text was compared with the file")
    elif words_left_out:
        failed.append(f"{len(words_left_out)} sections have words in the file that are not in their text, or not in their order; first: {words_left_out[:3]}")
    outside = [n for n in nodes if n["type"] == "outside_text"]
    outside_left_out = meta.get("documents_with_outside_text_left_out")
    if outside_left_out is None:
        failed.append("the graph does not say whether the text outside the sections was compared with the file")
    elif outside_left_out:
        failed.append(f"{len(outside_left_out)} documents have words outside their sections that are not in the text, or not in their order; first: {outside_left_out[:3]}")
    not_told = meta.get("documents_with_pictures_not_told_of")
    if not_told is None:
        failed.append("the graph does not say whether every picture was counted")
    elif not_told:
        failed.append(f"{len(not_told)} documents have pictures that no section and no text tells of; first: {not_told[:3]}")
    named = [n["id"] for n in outside if n.get("text") and is_about_private_persons(n.get("title") or "", n["text"], n.get("tables") or 0, str(n["id"]))]
    if named:
        failed.append(f"{len(named)} texts outside the sections are about private persons and are not held back; first: {named[:3]}")
    not_said = [n["id"] for n in outside if n.get("names_left_out") and (n.get("text") or "").count(NAME_LEFT_OUT) < n["names_left_out"]]
    if not_said:
        failed.append(f"{len(not_said)} texts outside the sections have a name taken out and do not say where; first: {not_said[:3]}")
    references = [e for e in edges if e["type"] != "CONTAINS"]
    share_landing = (sum(1 for e in references if kinds.get(str(e["to"])) not in (None, "reference")) / len(references)) if references else 0.0
    if share_landing < LEAST_SHARE_LANDING:
        failed.append(f"{share_landing:.1%} of references land on a node; fewer than {LEAST_SHARE_LANDING:.0%}")
    seen = {"share_of_sections_with_text": round(share_text, 4), "share_of_references_landing": round(share_landing, 4),
            "share_of_documents_with_a_ministry": round(share_ministry, 4),
            "sections_with_repeated_text": len(repeated),
            "sections_with_words_left_out": None if words_left_out is None else len(words_left_out), "texts_outside_sections": len(outside), "pictures_not_shown": meta.get("pictures"), "texts_held_back": sorted(n["id"] for n in outside if n.get("withheld")),
            "texts_with_a_name_taken_out": sorted(n["id"] for n in outside if n.get("names_left_out")),
            "documents_with_outside_text_left_out": None if outside_left_out is None else len(outside_left_out), "nodes": len(nodes), "edges": len(edges), "documents": documents, "laws": by_type["law"], "sections": by_type["section"],
            "pack_dates": meta.get("pack_dates"), "files": meta.get("files"), "same_document_id": len(meta.get("same_document_id") or []),
            "sections_sharing_a_number_within_a_document": meta.get("sections_sharing_a_number_within_a_document"),
            "reference_edges_to_a_shared_section_number": meta.get("reference_edges_to_a_shared_section_number")}
    return failed, seen


def main(argv: list[str]) -> int:
    graph = json.loads(Path(argv[0]).read_text("utf-8"))
    failed, seen = check(graph)
    print(json.dumps({"seen": seen, "failed": failed}, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
