#!/usr/bin/env python3
"""Build a combined structure-only graph from the pinned laws + forskrifter packs.

Each Lovdata document is parsed independently, then merged. Reference node ids
are namespaced per document so identical citation slugs do not collide.
Forskrift documents already use ``forskrift:{lov_id}`` ids from the parser, so
date-nr collisions with statutes need no remap. basedOn / citation references
whose ``target_law`` + ``target_section`` match an existing document or section
node are rewritten onto that node.

A file the parser cannot read gives no node. It is listed in ``meta.files_left_out`` with the reason, for
both packs alike; any other error stops the build. The parser reads a document that has no sections as a
document with no children (a resolution with a heading only, or an old law written as running text), so in
the pinned packs the list is empty. ``meta.documents_without_sections`` counts them.

Two files can give the same document id: the laws pack has the Constitution in bokmål and in nynorsk under
``law:1814-05-17-0``. One file is kept and the other left out whole, so no document is a mix of two files.
The bokmål file (``<html lang="nb">``) is kept when there is one, else the first by file name. Both are
listed in ``meta.same_document_id``.

The combined JSON is a benchmark input, not a committed artifact.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tarfile
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from law_graph_agent.errors import InputError  # noqa: E402
from law_graph_agent.kept import Kept  # noqa: E402
from law_graph_agent.pack_member import parse_member  # noqa: E402
from law_graph_agent.packs import pack_date  # noqa: E402
from law_graph_agent.parser import parse_law_html  # noqa: E402

KEPT_LANGUAGE = "nb"
SHARED_NUMBER = ""  # in the section index: more than one section of the document carries this number
_LANG_RE = re.compile(r"<html[^>]*\blang=[\"']([a-zA-Z-]+)[\"']")

DEFAULT_LAWS = Path("/tmp/nlod/gjeldende-lover.tar.bz2")
DEFAULT_FORSKRIFT = Path("/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")
DEFAULT_OUT = Path("/tmp/nlod/corpus_graph.json")


def _iter_xml(pack: Path):
    with tarfile.open(pack, "r:bz2") as archive:
        for member in archive:  # in the order of the pack, unpacked once; a list of them first would unpack it twice
            if member.isfile() and member.name.lower().endswith(".xml"):
                extracted = archive.extractfile(member)
                if extracted is None:
                    continue
                yield member.name, extracted.read().decode("utf-8", errors="replace")


def _namespace_graph(graph: dict[str, Any]) -> dict[str, Any]:
    """Namespace reference ids per document; leave statute/forskrift ids alone."""
    doc = next(n for n in graph["nodes"] if n["type"] in {"law", "forskrift"})
    lov_id = str(doc.get("lov_id") or "")
    doc_key = doc["id"]
    id_map: dict[str, str] = {}
    for node in graph["nodes"]:
        old = str(node["id"])
        new = old
        if node["type"] == "reference":
            new = f"{doc_key}|{new}"
        id_map[old] = new

    nodes = []
    for node in graph["nodes"]:
        item = dict(node)
        item["id"] = id_map[str(node["id"])]
        for field in ("law_id", "chapter_id", "section_id", "parent_id"):
            value = item.get(field)
            if isinstance(value, str) and value in id_map:
                item[field] = id_map[value]
        nodes.append(item)

    edges = []
    for index, edge in enumerate(graph["edges"], start=1):
        item = dict(edge)
        item["from"] = id_map.get(str(edge["from"]), edge["from"])
        item["to"] = id_map.get(str(edge["to"]), edge["to"])
        item["id"] = f"edge:{item['type']}:{item['from']}:{item['to']}:{index}"
        edges.append(item)
    return {"nodes": nodes, "edges": edges, "doc": doc, "lov_id": lov_id}


def _shared_numbers(nodes: list[dict[str, Any]]) -> dict[str, int]:
    """How many sections in force share their number with another section of the same document, per kind of document."""
    kinds = {str(n["id"]): n["type"] for n in nodes if n["type"] in {"law", "forskrift"}}
    seen: dict[tuple[str, str], int] = {}
    for node in nodes:
        if node["type"] == "section" and node.get("number") and node.get("status") == "in_force" and node.get("law_id") in kinds:
            key = (str(node["law_id"]), str(node["number"]).lower())
            seen[key] = seen.get(key, 0) + 1
    out = {"law": 0, "forskrift": 0, "documents": 0}
    for document in {document for (document, _), count in seen.items() if count > 1}:
        out["documents"] += 1
    for (document, _), count in seen.items():
        if count > 1:
            out[kinds[document]] += count
    return out


def _parse_here(item: tuple[str, str]) -> tuple[str, str | None, dict[str, Any] | None, str | None]:
    """The same as ``pack_member.parse_member``, in this process. Any error but an unreadable document stops the build."""
    name, html = item
    try:
        graph = parse_law_html(html, source=name, validate=False)
    except InputError as error:  # the parser found nothing to build a document from
        return name, None, None, str(error)
    language = _LANG_RE.search(html[:2000])
    return name, language.group(1).lower() if language else None, graph, None


def build_corpus_graph(laws_pack: Path, forskrift_pack: Path, workers: int = 1) -> dict[str, Any]:
    """``workers`` above 1 reads the files in that many processes. The files come back in the order of the pack, so the
    graph is the same, byte for byte, whatever the number."""
    read: list[tuple[str, str | None, dict[str, Any]]] = []
    files: dict[str, int] = {}
    left_out: list[dict[str, str]] = []
    pool = None
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor

        pool = ProcessPoolExecutor(max_workers=workers)
    try:
        for label, pack in (("laws", laws_pack), ("regulations", forskrift_pack)):
            files[label] = 0
            # What the parser made of a file is kept for the next build where OGL_KEPT_DIR says so (law_graph_agent.kept).
            parsed_files = Kept.from_environment(f"graph-{label}", [Path(__file__)]).each(_iter_xml(pack), parse_member if pool else _parse_here, pool)
            for name, language, graph, reason in parsed_files:
                files[label] += 1
                if graph is None:
                    left_out.append({"file": name, "pack": label, "reason": str(reason)})
                    continue
                read.append((name, language, graph))
    finally:
        if pool:
            pool.shutdown()

    by_document: dict[str, list[tuple[str, str | None, dict[str, Any]]]] = {}
    for item in read:
        document = next(n for n in item[2]["nodes"] if n["type"] in {"law", "forskrift"})
        by_document.setdefault(str(document["id"]), []).append(item)
    same_id: list[dict[str, Any]] = []
    dropped: set[str] = set()
    for document_id, group in sorted(by_document.items()):
        if len(group) == 1:
            continue
        group = sorted(group, key=lambda item: (item[1] != KEPT_LANGUAGE, item[0]))
        same_id.append({"id": document_id, "kept": {"file": group[0][0], "language": group[0][1]},
                        "left_out": [{"file": name, "language": language} for name, language, _ in group[1:]]})
        dropped.update(name for name, _, _ in group[1:])
    parsed = [(name, graph) for name, _, graph in read if name not in dropped]

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen_nodes: set[str] = set()
    seen_edges: set[tuple[str, str, str]] = set()

    for _name, graph in parsed:
        merged = _namespace_graph(graph)
        for node in merged["nodes"]:
            node_id = str(node["id"])
            if node_id in seen_nodes:
                continue
            seen_nodes.add(node_id)
            nodes.append(node)
        for edge in merged["edges"]:
            key = (str(edge["type"]), str(edge["from"]), str(edge["to"]))
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edges.append(edge)

    nodes_by_id = {str(n["id"]): n for n in nodes}
    section_index: dict[tuple[str, str], str] = {}
    chapter_index: dict[tuple[str, str], str] = {}
    doc_index: dict[str, str] = {}
    for node in nodes:
        if node["type"] in {"law", "forskrift"} and node.get("lov_id"):
            key = str(node["lov_id"])
            # Index bare lov_id for statutes; forskrifter also under forskrift:{id}.
            if node["type"] == "law":
                doc_index[key] = str(node["id"])
            doc_index[f"{node['type']}:{key}"] = str(node["id"])
        if node["type"] == "chapter" and node.get("law_id") and node.get("number"):
            # A link to a chapter names its printed number (kap30, kapII). A document where two chapters carry the
            # same number (sub-chapters I, II under several chapters) gives neither: the link stays on the document.
            parent = nodes_by_id.get(str(node["law_id"]))
            parent_lov = str(parent.get("lov_id")) if parent else ""
            if parent_lov:
                keys = [(parent_lov, str(node["number"]).lower())]
                if parent and parent.get("type") == "forskrift":
                    keys.append((f"forskrift:{parent_lov}", str(node["number"]).lower()))
                for key in keys:
                    chapter_index[key] = SHARED_NUMBER if key in chapter_index and chapter_index[key] != str(node["id"]) else str(node["id"])
        if node["type"] == "section" and node.get("law_id") and node.get("number"):
            parent = nodes_by_id.get(str(node["law_id"]))
            parent_lov = str(parent.get("lov_id")) if parent else ""
            if parent_lov:
                keys = [(parent_lov, str(node["number"]).lower())]
                if parent and parent.get("type") == "forskrift":
                    keys.append((f"forskrift:{parent_lov}", str(node["number"]).lower()))
                for key in keys:
                    # Two sections of one document with the same number (a part or annex that starts again
                    # at § 1): Lovdata's link names the number alone, so neither is picked (issue #114).
                    section_index[key] = SHARED_NUMBER if key in section_index and section_index[key] != str(node["id"]) else str(node["id"])

    resolved_edges = 0
    shared_number_edges = 0
    chapter_edges = 0
    shared_chapter_edges = 0
    rewritten: list[dict[str, Any]] = []
    seen_rewritten: dict[tuple[str, str, str], dict[str, Any]] = {}
    for edge in edges:
        item = dict(edge)
        target = nodes_by_id.get(str(item["to"]))
        if target and target.get("type") == "reference":
            target_law = target.get("target_law")
            target_section = target.get("target_section")
            href = str(target.get("href") or "")
            resolved_id = None
            if target_law and not str(target_law).startswith("other:"):
                lookup_law = str(target_law)
                if href.startswith("forskrift/") or "/forskrift/" in href:
                    lookup_law = f"forskrift:{target_law}"
                if target_section:
                    found = section_index.get((lookup_law, str(target_section).lower()))
                    if found is None:
                        found = section_index.get((str(target_law), str(target_section).lower()))
                    if found == SHARED_NUMBER:
                        shared_number_edges += 1
                    resolved_id = found or None
                else:
                    target_chapter = target.get("target_chapter")
                    if target_chapter:
                        found = chapter_index.get((lookup_law, str(target_chapter).lower()))
                        if found is None:
                            found = chapter_index.get((str(target_law), str(target_chapter).lower()))
                        if found == SHARED_NUMBER:
                            shared_chapter_edges += 1
                        elif found:
                            resolved_id = found
                            chapter_edges += 1
                    if not resolved_id:
                        resolved_id = doc_index.get(lookup_law) or doc_index.get(str(target_law))
                    if not resolved_id:
                        resolved_id = doc_index.get(f"law:{target_law}")
            if resolved_id:
                item["to"] = resolved_id
                resolved_edges += 1
        key = (str(item["type"]), str(item["from"]), str(item["to"]))
        if key in seen_rewritten:
            if not item.get("own_section_number"):  # the same reference, with the other document named (issue #313)
                seen_rewritten[key].pop("own_section_number", None)
            continue
        seen_rewritten[key] = item
        item["id"] = f"edge:{item['type']}:{item['from']}:{item['to']}:{len(rewritten) + 1}"
        rewritten.append(item)

    with_sections = {str(n.get("law_id")) for n in nodes if n["type"] == "section"}
    return {
        "meta": {
            "schema_version": "1.3.0",
            "source": "gjeldende-lover+gjeldende-sentrale-forskrifter",
            "agent": "law_graph_agent",
            "resolved_reference_edges": resolved_edges,
            # Reference edges left on the reference node because the section number named is carried by more
            # than one section of the target document.
            "reference_edges_to_a_shared_section_number": shared_number_edges,
            # Links to a chapter (lov/.../kap30) placed on the chapter node, and those left on the document because
            # the chapter number is carried by more than one chapter of it (issue #127).
            "reference_edges_to_a_chapter": chapter_edges,
            "chapter_links_to_a_shared_chapter_number": shared_chapter_edges,
            # Links to a section of another document whose words name no document, where the document they stand in has a
            # section with that number (issue #313). Marked, not corrected.
            "links_whose_words_fit_an_own_section": sum(1 for e in rewritten if e.get("own_section_number")),
            # Links that stand outside the sections of their document, by place, and the targets left out because the act
            # was made after the document and the text does not give its date (issue #312).
            "links_outside_sections": dict(sorted(Counter(e["place"] for e in rewritten if e.get("place")).items())),
            "links_to_a_later_act_left_out": sum(g["meta"].get("links_to_a_later_act_left_out", 0) for _, g in parsed),
            # When Lovdata last changed each pack: the time of the newest file in it.
            "pack_dates": {"laws": pack_date(laws_pack), "regulations": pack_date(forskrift_pack)},
            "files": files,
            "documents": sum(1 for n in nodes if n["type"] in {"law", "forskrift"}),
            "documents_without_sections": sum(
                1 for n in nodes if n["type"] in {"law", "forskrift"} and str(n["id"]) not in with_sections),
            # Sections in force that carry the same number as another section of the same document. A regulation
            # whose numbering starts again in each chapter gives some; a rise here after a parser change is a
            # fault (issue #100: three-part numbers were cut to two, and thousands of sections then shared one).
            "sections_sharing_a_number_within_a_document": _shared_numbers(nodes),
            "files_left_out": left_out,
            # Sections where the parser's own comparison with the file found a word that is not in the text (issue #488).
            # scripts/check_graph.py stops a build when there is one.
            "sections_with_words_left_out": [section for _, g in parsed for section in g["meta"]["sections_with_words_left_out"]],
            # Documents where a word outside the sections is in no outside_text node (issue #515). check_graph.py stops a build on one.
            "documents_with_outside_text_left_out": [str(next(n["id"] for n in g["nodes"] if n["type"] in {"law", "forskrift"}))
                                                     for _, g in parsed if g["meta"]["outside_text_left_out"]],
            "pictures": sum(g["meta"]["pictures"] for _, g in parsed),
            # Documents with a picture that no node tells of (issue #516). check_graph.py stops a build on one.
            "documents_with_pictures_not_told_of": [str(next(n["id"] for n in g["nodes"] if n["type"] in {"law", "forskrift"}))
                                                    for _, g in parsed if g["meta"]["pictures_not_told_of"]],
            "files_left_out_count": len(left_out),
            "same_document_id": same_id,
            "files_left_out_for_same_document_id": len(dropped),
        },
        "nodes": nodes,
        "edges": rewritten,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--laws", type=Path, default=DEFAULT_LAWS)
    parser.add_argument("--forskrifter", type=Path, default=DEFAULT_FORSKRIFT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--workers", type=int, default=0, help="processes that read the files, 0 for as many as there are cores; the graph is the same whatever the number")
    args = parser.parse_args(argv)
    graph = build_corpus_graph(args.laws, args.forskrifter, workers=args.workers if args.workers > 0 else len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(graph, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "out": str(args.out),
                "nodes": len(graph["nodes"]),
                "edges": len(graph["edges"]),
                **{key: value for key, value in graph["meta"].items()
                   if key in ("resolved_reference_edges", "reference_edges_to_a_shared_section_number", "links_whose_words_fit_an_own_section",
                   "links_outside_sections", "links_to_a_later_act_left_out", "pack_dates", "files", "documents", "documents_without_sections",
                              "sections_sharing_a_number_within_a_document", "files_left_out", "same_document_id")},
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
