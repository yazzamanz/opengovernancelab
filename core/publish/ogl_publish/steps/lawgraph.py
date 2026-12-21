"""The law graph as tables: documents, chapters, sections with their text, and the references between them.

Input is the combined graph of Lovdata's two packs (``law_graph_agent/benchmarks/build_corpus_graph.py``).
Nothing is added to what the graph says. A reference the graph could not place on a node is kept, with the
words and the link as the source wrote them, and ``to_id`` empty.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "law_graph"
DOCUMENT_KINDS = ("law", "forskrift")
REFERENCE_TYPES = ("HENVISER_TIL", "HJEMLER", "HJEMMEL_IN_TEXT", "ENDRER", "OPPHEVER")
# What a regulation's header names as the basis it is issued under. "hjemmel i" in running text is HJEMMEL_IN_TEXT (issue #174).
HEADER_BASIS = "metadata basedOn"

DOCUMENT = Table(
    name="document", description="A law or a regulation in Lovdata's packs of current law.", sources=(INPUT,),
    key=("id",), indexes=(("kind", "id"), ("lov_id",)), search=("title", "short_title"),
    columns=(
        Column("id", nullable=False, description="law:{lov_id} or forskrift:{lov_id}"),
        Column("kind", nullable=False, description="law or forskrift"),
        Column("lov_id", description="date and number as Lovdata writes them, YYYY-MM-DD-N"),
        Column("title", nullable=False), Column("short_title"), Column("eli"), Column("dokid"),
        Column("source_path", description="the file in the pack"),
        Column("valid_from"), Column("valid_to"),
        Column("sections", "integer", nullable=False, description="sections in the document"),
        Column("referred_by", "integer", nullable=False, description="references that land on the document itself, not on a section of it"),
        Column("referred_by_all", "integer", nullable=False, description="references that land on the document or on any section of it"),
        Column("referred_by_others", "integer", nullable=False,
               description="of referred_by_all, those that come from another document; a document's references to itself are left out"),
    ))

CHAPTER = Table(
    name="chapter", description="A heading in a document. A heading under another names it in parent_chapter_id.", sources=(INPUT,),
    key=("id",), indexes=(("document_id", "id"),),
    columns=(Column("id", nullable=False), Column("document_id", nullable=False), Column("parent_chapter_id"),
             Column("number"), Column("title")))

SECTION = Table(
    name="section", description="A section (paragraf) or article of a document, with its text as the pack has it.", sources=(INPUT,),
    key=("id",), indexes=(("document_id", "ordinal"), ("document_id", "number"), ("chapter_id",)), search=("title", "text"),
    columns=(
        Column("id", nullable=False), Column("document_id", nullable=False),
        Column("ordinal", "integer", nullable=False, description="the section's place in its document, counted from 1 in the order of the source"),
        Column("chapter_id"),
        Column("number", nullable=False, description="not unique in a document: a part or annex may start again at 1"),
        Column("number_first", description="set when the article stands for a run of sections"), Column("number_last"),
        Column("title"), Column("status"), Column("source_anchor"),
        Column("text", description="the paragraphs of the section in order, one per line"),
        Column("referred_by", "integer", nullable=False, description="references that land on this section"),
    ))

REFERENCE = Table(
    name="reference", sources=(INPUT,),
    description="One reference from a document or section to another, as the source states it. The source's own links and "
                "header fields, and citations read from its text; ``evidence`` says which.",
    key=("id",), indexes=(("to_id", "type", "id"), ("to_document_id", "type", "id"), ("from_document_id", "type", "id"), ("from_section_id",)),
    columns=(
        Column("id", nullable=False, description="20 hex digits of sha256 over type, from and to"),
        Column("type", nullable=False, description="HENVISER_TIL, HJEMLER (the basis a regulation's header states), HJEMMEL_IN_TEXT (the words \"hjemmel i\" in running text, mostly a mention), ENDRER or OPPHEVER"),
        Column("from_id", nullable=False), Column("from_kind", nullable=False),
        Column("from_document_id", nullable=False), Column("from_section_id"),
        Column("to_id", description="the node the reference lands on; empty when the graph could not place it"),
        Column("to_kind", nullable=False, description="law, forskrift, section, chapter, or not_placed"),
        Column("to_document_id"),
        Column("citation", description="the words of the reference, when it is not placed"),
        Column("href", description="the link as the source wrote it, when it is not placed"),
        Column("target_law"), Column("target_section"),
        Column("evidence", description="what in the source the reference was read from"),
    ))

TABLES = (DOCUMENT, CHAPTER, SECTION, REFERENCE)


def reference_id(kind: str, source: str, target: str) -> str:
    return hashlib.sha256(f"{kind}\n{source}\n{target}".encode("utf-8")).hexdigest()[:20]


def run(build: Build, options: Mapping[str, Any]) -> None:
    graph = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    nodes = {str(n["id"]): n for n in graph["nodes"]}
    document_of: dict[str, str] = {}
    section_of: dict[str, str] = {}
    for node_id, node in nodes.items():
        kind = node["type"]
        if kind in DOCUMENT_KINDS:
            document_of[node_id] = node_id
        elif kind in ("chapter", "section"):
            document_of[node_id] = node["law_id"]
            if kind == "section":
                section_of[node_id] = node_id
    for node_id, node in nodes.items():
        if node["type"] == "paragraph":
            section_of[node_id] = node["section_id"]
            document_of[node_id] = document_of[node["section_id"]]
    for node_id, node in nodes.items():  # a condition stands under a section or a paragraph
        if node["type"] == "condition" and node.get("parent_id") in document_of:
            document_of[node_id] = document_of[node["parent_id"]]
            if node["parent_id"] in section_of:
                section_of[node_id] = section_of[node["parent_id"]]

    texts: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for node in nodes.values():
        if node["type"] == "paragraph" and node.get("text"):
            texts[node["section_id"]].append((int(node.get("ordinal") or 0), node["text"]))

    references: list[dict[str, Any]] = []
    lands_on: Counter[str] = Counter()
    not_from_a_known_node = 0
    for edge in graph["edges"]:
        if edge["type"] not in REFERENCE_TYPES:
            continue
        source, target = str(edge["from"]), nodes.get(str(edge["to"]))
        if source not in document_of or target is None:
            not_from_a_known_node += 1
            continue
        placed = target["type"] != "reference"
        row = {
            "id": reference_id(edge["type"], source, str(edge["to"])), "type": edge["type"],
            "from_id": source, "from_kind": nodes[source]["type"], "from_document_id": document_of[source],
            "from_section_id": section_of.get(source),
            "to_id": target["id"] if placed else None, "to_kind": target["type"] if placed else "not_placed",
            "to_document_id": document_of.get(target["id"]) if placed else None,
            "citation": None if placed else target.get("citation"), "href": None if placed else target.get("href"),
            "target_law": None if placed else target.get("target_law"), "target_section": None if placed else target.get("target_section"),
            "evidence": edge.get("evidence"),
        }
        references.append(row)
        if placed:
            lands_on[target["id"]] += 1

    sections_in: Counter[str] = Counter(n["law_id"] for n in nodes.values() if n["type"] == "section")
    lands_in: Counter[str] = Counter(r["to_document_id"] for r in references if r["to_document_id"])
    lands_in_from_others: Counter[str] = Counter(r["to_document_id"] for r in references if r["to_document_id"] and r["from_document_id"] != r["to_document_id"])
    build.add(DOCUMENT, ({
        "id": n["id"], "kind": n["type"], "lov_id": n.get("lov_id"), "title": n["title"], "short_title": n.get("short_title"),
        "eli": n.get("eli"), "dokid": n.get("dokid"), "source_path": n.get("source_path"), "valid_from": n.get("valid_from"),
        "valid_to": n.get("valid_to"), "sections": sections_in[n["id"]], "referred_by": lands_on[n["id"]],
        "referred_by_all": lands_in[n["id"]], "referred_by_others": lands_in_from_others[n["id"]],
    } for n in nodes.values() if n["type"] in DOCUMENT_KINDS))
    build.add(CHAPTER, ({"id": n["id"], "document_id": n["law_id"], "parent_chapter_id": n.get("parent_chapter_id"),
                         "number": n.get("number"), "title": n.get("title")} for n in nodes.values() if n["type"] == "chapter"))
    place: Counter[str] = Counter()

    def next_place(document: str) -> int:
        place[document] += 1
        return place[document]

    build.add(SECTION, ({
        "id": n["id"], "document_id": n["law_id"], "ordinal": next_place(n["law_id"]), "chapter_id": n.get("chapter_id"), "number": str(n["number"]),
        "number_first": n.get("number_first"), "number_last": n.get("number_last"), "title": n.get("title"), "status": n.get("status"),
        "source_anchor": n.get("source_anchor"), "text": "\n".join(text for _, text in sorted(texts.get(n["id"], []))) or None,
        "referred_by": lands_on[n["id"]],
    } for n in nodes.values() if n["type"] == "section"))
    build.add(REFERENCE, references)

    documents = {r["id"] for r in build.rows("document")}
    sections = {r["id"] for r in build.rows("section")}
    chapters = {r["id"] for r in build.rows("chapter")}
    in_graph = Counter(n["type"] for n in nodes.values())
    edges_in_graph = sum(1 for e in graph["edges"] if e["type"] in REFERENCE_TYPES)
    build.check("lawgraph: every document, chapter and section of the graph is a row",
                (len(documents), len(chapters), len(sections)) == (in_graph["law"] + in_graph["forskrift"], in_graph["chapter"], in_graph["section"]),
                f"{len(documents)} documents, {len(chapters)} chapters, {len(sections)} sections")
    build.check("lawgraph: every reference edge of the graph is a row", len(references) == edges_in_graph and not_from_a_known_node == 0,
                f"{len(references)} rows for {edges_in_graph} edges; {not_from_a_known_node} edges from or to a node that is not in the graph")
    build.check_none("lawgraph: every section stands in a document that is a row",
                     (r["id"] for r in build.rows("section") if r["document_id"] not in documents))
    build.check_none("lawgraph: every chapter a section or chapter names is a row",
                     [r["id"] for r in build.rows("section") if r["chapter_id"] is not None and r["chapter_id"] not in chapters]
                     + [r["id"] for r in build.rows("chapter") if r["parent_chapter_id"] is not None and r["parent_chapter_id"] not in chapters])
    known = documents | sections | chapters
    build.check_none("lawgraph: a placed reference lands on a row", (r["id"] for r in references if r["to_id"] is not None and r["to_id"] not in known))
    build.check_none("lawgraph: a legal basis (HJEMLER) is one a regulation's header states, never one read from running text",
                     (r["id"] for r in references if r["type"] == "HJEMLER" and (r["evidence"] != HEADER_BASIS or r["from_kind"] != "forskrift")))
    build.check("lawgraph: the graph is not empty", bool(documents) and bool(sections), f"{len(documents)} documents, {len(sections)} sections")
    meta = graph.get("meta", {})
    dates = meta.get("pack_dates") or {}
    if dates:
        # When the law data is from is read from the graph, which has it from the packs. It is not typed by hand.
        build.state(INPUT, as_of="; ".join(f"{name} {dates[name]}" for name in sorted(dates)))
    build.notes["law_graph"] = {key: meta.get(key) for key in ("schema_version", "source", "pack_dates", "files", "documents",
                                                               "documents_without_sections", "resolved_reference_edges")}
    build.notes["law_graph"]["references_not_placed"] = sum(1 for r in references if r["to_id"] is None)
