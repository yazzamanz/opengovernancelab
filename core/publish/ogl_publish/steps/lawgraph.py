"""The law graph as tables: documents, chapters, sections with their text, and the references between them.

Input is the combined graph of Lovdata's two packs (``law_graph_agent/benchmarks/build_corpus_graph.py``).
Nothing is added to what the graph says. A reference the graph could not place on a node is kept, with the
words and the link as the source wrote them, and ``to_id`` empty.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from law_graph_agent.eu_markers import acts_listed, later_marks, without_markers, without_markers_by_line
from law_graph_agent.private_persons import NAME_LEFT_OUT, is_about_private_persons

from .. import inforce
from ..build import Build
from ..tables import Column, Table

INPUT = "law_graph"
DOCUMENT_KINDS = ("law", "forskrift")
REFERENCE_TYPES = ("HENVISER_TIL", "HJEMLER", "HJEMMEL_IN_TEXT", "ENDRER", "OPPHEVER")
# What a regulation's header names as the basis it is issued under. "hjemmel i" in running text is HJEMMEL_IN_TEXT (issue #174).
HEADER_BASIS = "metadata basedOn"
# Where a link stands when it is outside the document's sections (issue #312).
PLACES = ("remarks", "outside_sections")

DOCUMENT = Table(
    name="document", description="A law or a regulation in Lovdata's packs of current law.", sources=(INPUT,),
    key=("id",), indexes=(("kind", "id"), ("lov_id",)), search=("title", "short_title"),
    columns=(
        Column("id", nullable=False, description="law:{lov_id} or forskrift:{lov_id}"),
        Column("kind", nullable=False, description="law or forskrift"),
        Column("lov_id", description="date and number as Lovdata writes them, YYYY-MM-DD-N"),
        Column("title", nullable=False), Column("short_title"), Column("eli"), Column("dokid"),
        Column("source_path", description="the file in the pack"),
        Column("ministries", "json", description="the names under \"Departement\" in Lovdata's header, as written and in its order, on the day of the pack; "
                                                "mostly one. Null when the header names none"),
        Column("valid_from"), Column("valid_to"),
        Column("date_in_force_raw", description="Lovdata's field \"I kraft fra\" as the pack writes it, for example \"Kongen bestemmer\""),
        Column("in_force_as_of", description="the day the pack was made (YYYY-MM-DD): the day in_force_state is read against"),
        Column("in_force_state", description="in_force, in_force_in_part, in_force_open, not_in_force or not_read: date_in_force_raw read against "
                                             "in_force_as_of (ogl_publish.inforce, issue #255)"),
        Column("in_force_next", description="the earliest date in date_in_force_raw after in_force_as_of, when there is one"),
        Column("will_repeal", "json", description="when the document is not_in_force: the documents in the build its own words say it repeals "
                                                  "(OPPHEVER to the whole document), each {id, title, short_title}; else null"),
        Column("will_be_repealed_by", "json", description="the documents not in force whose own words say they repeal this one, each "
                                                          "{id, title, short_title, in_force_next}; else null"),
        Column("sections", "integer", nullable=False, description="sections in the document"),
        Column("referred_by", "integer", nullable=False, description="references that land on the document itself, not on a section of it"),
        Column("referred_by_all", "integer", nullable=False, description="references that land on the document or on any section of it"),
        Column("referred_by_others", "integer", nullable=False,
               description="of referred_by_all, those that come from another document; a document's references to itself are left out"),
    ))

LATER_ACTS = ("for a text with \"►MX\" or \"►MZ\" in it (issue #544): one {mark, act, followed_from, list_id} for each such mark that the regulation's own list explains. "
              "followed_from is the date the list says the act is to be followed from in the EEA, null when the list gives none; list_id is the outside_text that has the list, "
              "the nearest one the text stands under. Null when there is no such mark, or the list does not explain it")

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
        Column("lovdata_url", description="the section's address at Lovdata, for a reader to open; built from what the pack file states, never "
                                          "checked against lovdata.no. Empty when sections of the document share it, or the file does not give it"),
        Column("lovdata_url_built_by", description="connector when lovdata_url is set: the pack states its parts, not the whole address"),
        Column("text", description="every text block of the section in order, one per line; a list point is a line of its own, with its number or letter first as the pack gives it"),
        Column("eu_markers_removed", "boolean", nullable=False,
               description="true when the pack's text or title has the editor's marks of a consolidated EU act (\"►M2 … ◄M2\", which act brought a "
                           "passage in) and they are taken out of text and title here (issue #502)"),
        Column("only_eu_markers", "boolean", nullable=False,
               description="true when the pack has nothing but such marks for the section's text, so that no words are missing here; false when a mark stood in the title alone"),
        Column("later_acts", "json", description=LATER_ACTS),
        Column("ledd", "integer", nullable=False, description="how many ledd the section has: the paragraphs the pack marks as ledd, and the parts of a section divided "
                                                       "\"(1)\", \"(2)\". 0 when that is not known: the pack marks none, or the section is divided \"1.\", \"5.1\" or \"A.\" (in the text or the margin), or \"(1)\" is followed by a heading only, "
                                                       "where the ledd stand inside the parts"),
        Column("pictures", "integer", nullable=False, description="how many pictures the source has here (issue #516). They are not carried: a page says so and links to Lovdata"),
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
        Column("own_section_number", description="a mark on a HENVISER_TIL row (issue #313): the source's link goes to another document, the words "
                                                 "beside it name none, and the document it stands in has a section with this number. The link can "
                                                 "go to the wrong document. It is not corrected; null on every other row"),
        Column("place", description="set when the source's link stands outside the document's sections (issue #312): remarks (in the remarks to the "
                                    "document, which explain it and are not binding) or outside_sections (the words before the first section, a "
                                    "delegation, an annex); null on every other row"),
    ))

OUTSIDE_TEXT = Table(
    name="outside_text", sources=(INPUT,),
    description="Text of a document that stands outside its sections (issue #515): an annex, an EU act, remarks, words before, between or after "
                "the sections. One row per run of text under one heading, in the order of the source. It is not a section and is in no count of sections.",
    key=("id",), indexes=(("document_id", "ordinal"),), search=("title", "text"),
    columns=(
        Column("id", nullable=False, description="outside_text:{document id}:{the source's anchor}, with --2 and so on when a section or a heading divides the text"),
        Column("document_id", nullable=False),
        Column("ordinal", "integer", nullable=False, description="the text's place among the document's texts outside the sections, counted from 1"),
        Column("after_sections", "integer", nullable=False, description="how many of the document's sections come before it: it stands after the section with this ordinal"),
        Column("title", description="the heading it stands under, as the pack has it; empty for text under none"),
        Column("headings_above", "json", nullable=False, description="the headings above that one, outermost first"),
        Column("part", "integer", nullable=False, description="2 and up when it is a later part of the text under the same heading"),
        Column("text", description="every text block in order, one per line; a table has one line per row, with \" | \" between the cells. Empty for a heading "
                                   "with no text under it, and when it is withheld"),
        Column("characters", "integer", nullable=False, description="how long text is"),
        Column("eu_markers_removed", "boolean", nullable=False, description="as for a section: the editor's marks of a consolidated EU act are taken out of text or title"),
        Column("only_eu_markers", "boolean", nullable=False, description="as for a section: the pack has nothing but such marks for the text; false when a mark stood in the heading alone"),
        Column("later_acts", "json", description=LATER_ACTS),
        Column("tables", "integer", nullable=False, description="how many tables the text has"),
        Column("pictures", "integer", nullable=False, description="how many pictures the source has here (issue #516). They are not carried: a page says so and links to Lovdata"),
        Column("withheld", description="why the text is not carried: private_persons when it reads as a list of private persons, has a birth date, a passport number or a national id in it, names an applicant not shown to be an organisation, or has what looks like a name that nobody has read; else null"),
        Column("names_left_out", "integer", nullable=False, description="in how many places \"[navn utelatt]\" stands for a name that may be a private person's (issue #546); a page says so and links to Lovdata"),
        Column("source_anchor"),
        Column("lovdata_url", description="its address at Lovdata, for a reader to open; built and left empty as for a section"),
        Column("lovdata_url_built_by", description="connector when lovdata_url is set"),
    ))

TABLES = (DOCUMENT, CHAPTER, SECTION, OUTSIDE_TEXT, REFERENCE)


# The first of a section's numbered parts: "1. Til person som ...". Its ledd stand inside it ("§ 6 nr. 4 sjette ledd"), and the graph has
# one paragraph for the whole part. A part written "(1)" is a ledd itself.
NUMBERED_PART = re.compile(r"1\s*[.)](?!\d)|1\s+(?=[A-ZÆØÅ])")


def reference_id(kind: str, source: str, target: str) -> str:
    return hashlib.sha256(f"{kind}\n{source}\n{target}".encode("utf-8")).hexdigest()[:20]


def _later_acts(text: str, anchor: str | None, lists: list[tuple[str, str, dict[str, tuple[str, str | None]]]]) -> list[dict[str, Any]] | None:
    """What the nearest list the text stands under says of the marks "MX" and "MZ" in it. ``lists`` has (anchor, id, acts) for the document.

    An anchor names the headings a text is under, outermost first: "kapittel-2-kapittel-1-paragraf-3" is under "kapittel-2-kapittel-1".
    """
    marks = later_marks(text)
    above = [one for one in lists if anchor and (anchor == one[0] or anchor.startswith(one[0] + "-"))] if marks else []
    nearest = [one for one in above if len(one[0]) == max(len(a) for a, _, _ in above)]
    if len(nearest) != 1:
        return None
    _, list_id, acts = nearest[0]
    return [{"mark": m, "act": acts[m][0], "followed_from": acts[m][1], "list_id": list_id} for m in marks if m in acts] or None


def _address_start(document_id: str) -> str:
    """How the address of a section of this document begins. A statute without a number has none there: ``law:1814-05-17-0`` is ``lov/1814-05-17``."""
    kind, _, lov_id = document_id.partition(":")
    number = lov_id[:10] if lov_id[10:] == "-0" else lov_id
    return f"https://lovdata.no/{'lov' if kind == 'law' else kind}/{number}/"


def _line(paragraph: Mapping[str, Any]) -> str:
    """A paragraph as a line of the section's text: a list point has its number or letter first, as the pack gives it (issue #471)."""
    label = str(paragraph.get("kind") or "").partition(":")[2]
    return " ".join(filter(None, (label, without_markers(paragraph["text"]))))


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
    with_words: set[str] = set()  # sections the source has some text for, a mark or more
    marked: set[str] = set()  # sections the marks of an EU act are taken out of (issue #502)
    ledd: Counter[str] = Counter(n["section_id"] for n in nodes.values() if n["type"] == "paragraph" and n.get("kind") == "ledd" and without_markers(n["text"]))
    for node in nodes.values():
        if node["type"] == "paragraph" and (str(node.get("kind")).partition(":")[0] == "nummer"  # numbered in the margin (issue #488)
                                            or node.get("kind") == "ledd" and NUMBERED_PART.match(without_markers(node.get("text") or ""))):
            ledd[node["section_id"]] = 0
        elif node["type"] == "section" and node.get("ledd_inside_parts"):  # "5.1", or "(1)" with only a heading after it (issue #522)
            ledd[node["id"]] = 0
    for node in nodes.values():
        if node["type"] == "paragraph" and node.get("text"):
            with_words.add(node["section_id"])
            if without_markers(node["text"]) != node["text"]:
                marked.add(node["section_id"])
            if line := _line(node):  # a paragraph can be a mark and nothing else
                texts[node["section_id"]].append((int(node.get("ordinal") or 0), line))
        elif node["type"] in ("chapter", "section") and node.get("title") and without_markers(node["title"]) != node["title"]:
            node["title"] = without_markers(node["title"])
            marked.add(node["id"])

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
            "evidence": edge.get("evidence"), "own_section_number": edge.get("own_section_number"), "place": edge.get("place"),
        }
        references.append(row)
        if placed:
            lands_on[target["id"]] += 1

    sections_in: Counter[str] = Counter(n["law_id"] for n in nodes.values() if n["type"] == "section")
    lands_in: Counter[str] = Counter(r["to_document_id"] for r in references if r["to_document_id"])
    lands_in_from_others: Counter[str] = Counter(r["to_document_id"] for r in references if r["to_document_id"] and r["from_document_id"] != r["to_document_id"])
    # Whether each document was in force on the day of its pack (issue #255): Lovdata's field read against that day.
    pack_day = {kind: (graph.get("meta", {}).get("pack_dates") or {}).get(pack, "")[:10] or None
                for kind, pack in (("law", "laws"), ("forskrift", "regulations"))}
    state = {key: {**inforce.read(n.get("date_in_force_raw"), pack_day[n["type"]]), "as_of": pack_day[n["type"]]}
             for key, n in nodes.items() if n["type"] in DOCUMENT_KINDS}
    # A document not in force that says in its own words that it repeals another document whole: the new law and the
    # one it will replace. Only a reference to the whole document counts; a repealed section of another law does not.
    will_repeal: dict[str, list[str]] = defaultdict(list)
    for r in references:
        if r["type"] == "OPPHEVER" and r["to_kind"] in DOCUMENT_KINDS and r["to_id"] != r["from_document_id"] \
                and state[r["from_document_id"]]["state"] == "not_in_force" and r["to_id"] not in will_repeal[r["from_document_id"]]:
            will_repeal[r["from_document_id"]].append(r["to_id"])
    will_be_repealed_by: dict[str, list[str]] = defaultdict(list)
    for source in sorted(will_repeal):
        for target in will_repeal[source]:
            will_be_repealed_by[target].append(source)

    def named(key: str, *more: str) -> dict[str, Any]:
        node = nodes[key]
        return {"id": key, "title": node["title"], "short_title": node.get("short_title"), **{m: state[key]["next"] for m in more}}

    build.add(DOCUMENT, ({
        "id": n["id"], "kind": n["type"], "lov_id": n.get("lov_id"), "title": n["title"], "short_title": n.get("short_title"),
        "eli": n.get("eli"), "dokid": n.get("dokid"), "source_path": n.get("source_path"), "ministries": n.get("ministries") or None, "valid_from": n.get("valid_from"),
        "valid_to": n.get("valid_to"), "date_in_force_raw": n.get("date_in_force_raw"), "in_force_as_of": state[n["id"]]["as_of"],
        "in_force_state": state[n["id"]]["state"], "in_force_next": state[n["id"]]["next"],
        "will_repeal": [named(k) for k in sorted(will_repeal[n["id"]])] or None,
        "will_be_repealed_by": [named(k, "in_force_next") for k in will_be_repealed_by[n["id"]]] or None,
        "sections": sections_in[n["id"]], "referred_by": lands_on[n["id"]],
        "referred_by_all": lands_in[n["id"]], "referred_by_others": lands_in_from_others[n["id"]],
    } for n in nodes.values() if n["type"] in DOCUMENT_KINDS))
    build.add(CHAPTER, ({"id": n["id"], "document_id": n["law_id"], "parent_chapter_id": n.get("parent_chapter_id"),
                         "number": n.get("number"), "title": n.get("title")} for n in nodes.values() if n["type"] == "chapter"))
    lists: dict[str, list[tuple[str, str, dict[str, tuple[str, str | None]]]]] = defaultdict(list)  # the lists of acts of each document (issue #544)
    for n in nodes.values():
        if n["type"] == "outside_text" and n.get("source_anchor") and (acts := acts_listed(n.get("text") or "")):
            lists[n["law_id"]].append((n["source_anchor"], n["id"], acts))
    place: Counter[str] = Counter()

    def next_place(document: str) -> int:
        place[document] += 1
        return place[document]

    build.add(SECTION, ({
        "id": n["id"], "document_id": n["law_id"], "ordinal": next_place(n["law_id"]), "chapter_id": n.get("chapter_id"), "number": str(n["number"]),
        "number_first": n.get("number_first"), "number_last": n.get("number_last"), "title": n.get("title"), "status": n.get("status"),
        "source_anchor": n.get("source_anchor"), "lovdata_url": n.get("lovdata_url"), "lovdata_url_built_by": n.get("lovdata_url_built_by"),
        "text": "\n".join(text for _, text in sorted(texts.get(n["id"], []))) or None,
        "eu_markers_removed": n["id"] in marked, "only_eu_markers": n["id"] in with_words and not texts.get(n["id"]),
        "later_acts": _later_acts("\n".join(text for _, text in texts.get(n["id"], [])), n.get("source_anchor"), lists[n["law_id"]]), "ledd": ledd[n["id"]], "pictures": n.get("pictures") or 0, "referred_by": lands_on[n["id"]],
    } for n in nodes.values() if n["type"] == "section"))
    # The marks of an EU act go here too (issue #502). A text that is held back has none to take out.
    outside_words = {n["id"]: without_markers_by_line(n.get("text") or "") for n in nodes.values() if n["type"] == "outside_text"}
    build.add(OUTSIDE_TEXT, ({
        "id": n["id"], "document_id": n["law_id"], "ordinal": n["ordinal"], "after_sections": n["after_sections"], "title": without_markers(n.get("title") or "") or None,
        "headings_above": [without_markers(h) for h in n.get("headings_above") or []], "part": n.get("part") or 1, "text": outside_words[n["id"]] or None,
        "characters": len(outside_words[n["id"]]), "only_eu_markers": bool(n.get("text")) and not outside_words[n["id"]], "eu_markers_removed": outside_words[n["id"]] != (n.get("text") or "") or without_markers(n.get("title") or "") != (n.get("title") or ""),
        "later_acts": _later_acts(outside_words[n["id"]], n.get("source_anchor"), lists[n["law_id"]]),
        "tables": n.get("tables") or 0, "pictures": n.get("pictures") or 0, "withheld": n.get("withheld"), "names_left_out": n.get("names_left_out") or 0, "source_anchor": n.get("source_anchor"),
        "lovdata_url": n.get("lovdata_url"), "lovdata_url_built_by": n.get("lovdata_url_built_by"),
    } for n in nodes.values() if n["type"] == "outside_text"))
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
    outside = build.rows("outside_text")
    build.check_none("lawgraph: every text outside the sections stands in a document that is a row, and after no more sections than it has",
                     (r["id"] for r in outside if r["document_id"] not in documents or not 0 <= r["after_sections"] <= sections_in[r["document_id"]]))
    build.check_none("lawgraph: a text about private persons is withheld, and what is withheld has no text",
                     (r["id"] for r in outside if (r["withheld"] and r["text"]) or is_about_private_persons(r["title"] or "", r["text"] or "", r["tables"], r["id"])
                      and not r["withheld"]))
    build.check_none("lawgraph: a text with a name taken out says so in each place",
                     (r["id"] for r in outside if (r["text"] or "").count(NAME_LEFT_OUT) < r["names_left_out"]))
    for whose, rows_of in (("a section's address", build.rows("section")), ("the address of a text outside the sections", outside)):
        addressed = [r for r in rows_of if r["lovdata_url"] is not None or r["lovdata_url_built_by"] is not None]
        # Two parts of the text under one heading have that heading's address; two headings, or two sections, never share one.
        same_address = Counter(url for url, _ in {(r["lovdata_url"], r["source_anchor"] if "part" in r else r["id"]) for r in addressed})
        build.check_none(f"lawgraph: {whose} at Lovdata is in its own document, is its alone, and says it was built",
                         (r["id"] for r in addressed if r["lovdata_url_built_by"] != "connector" or same_address[r["lovdata_url"]] > 1
                          or not (r["lovdata_url"] or "").startswith(_address_start(r["document_id"]))))
    build.check_none("lawgraph: every chapter a section or chapter names is a row",
                     [r["id"] for r in build.rows("section") if r["chapter_id"] is not None and r["chapter_id"] not in chapters]
                     + [r["id"] for r in build.rows("chapter") if r["parent_chapter_id"] is not None and r["parent_chapter_id"] not in chapters])
    known = documents | sections | chapters
    build.check_none("lawgraph: a placed reference lands on a row", (r["id"] for r in references if r["to_id"] is not None and r["to_id"] not in known))
    build.check_none("lawgraph: a legal basis (HJEMLER) is one a regulation's header states, never one read from running text",
                     (r["id"] for r in references if r["type"] == "HJEMLER" and (r["evidence"] != HEADER_BASIS or r["from_kind"] != "forskrift")))
    own_numbers = {(r["document_id"], r["number"].lower()) for r in build.rows("section")}
    build.check_none("lawgraph: a link marked with an own section number goes to another document, and its own has that number",
                     (r["id"] for r in references if r["own_section_number"] is not None and (
                         r["type"] != "HENVISER_TIL" or r["to_document_id"] == r["from_document_id"]
                         or (r["from_document_id"], r["own_section_number"].lower()) not in own_numbers)))
    build.check_none("lawgraph: a reference that stands outside the sections comes from the document itself, and its place is one of two",
                     (r["id"] for r in references if r["place"] is not None and (
                         r["place"] not in PLACES or r["type"] != "HENVISER_TIL" or r["from_section_id"] is not None)))
    build.check("lawgraph: the graph is not empty", bool(documents) and bool(sections), f"{len(documents)} documents, {len(sections)} sections")
    build.check_none("lawgraph: every document has an in-force state when the graph names the day of its pack",
                     [k for k, v in state.items() if v["as_of"] and v["state"] not in inforce.STATES])
    build.check_none("lawgraph: a ministry is a name, and a document names each once",
                     (r["id"] for r in build.rows("document") if r["ministries"] is not None and (
                         not all(isinstance(m, str) and m.strip() for m in r["ministries"]) or len(set(r["ministries"])) != len(r["ministries"]))))
    meta = graph.get("meta", {})
    dates = meta.get("pack_dates") or {}
    if dates:
        # When the law data is from is read from the graph, which has it from the packs. It is not typed by hand.
        build.state(INPUT, as_of="; ".join(f"{name} {dates[name]}" for name in sorted(dates)))
    build.notes["law_graph"] = {key: meta.get(key) for key in ("schema_version", "source", "pack_dates", "files", "documents",
                                                               "documents_without_sections", "resolved_reference_edges",
                                                               "links_whose_words_fit_an_own_section", "links_outside_sections", "links_to_a_later_act_left_out")}
    build.notes["law_graph"]["texts_outside_sections"] = {"texts": len(outside), "documents": len({r["document_id"] for r in outside}),
                                                         "characters": sum(r["characters"] for r in outside), "withheld": sorted(r["id"] for r in outside if r["withheld"]),
                                                         "partly_withheld": sorted(r["id"] for r in outside if r["names_left_out"])}
    build.notes["law_graph"]["references_not_placed"] = sum(1 for r in references if r["to_id"] is None)
    build.notes["law_graph"]["documents_without_a_ministry"] = sum(1 for r in build.rows("document") if r["ministries"] is None)
    build.notes["law_graph"]["in_force_states"] = {kind: {str(s): n for s, n in sorted(Counter(str(state[k]["state"]) for k, node in nodes.items()
                                                                                                if node["type"] == kind).items())}
                                                   for kind in DOCUMENT_KINDS}
    build.notes["law_graph"]["not_in_force"] = sorted(k for k, v in state.items() if v["state"] == "not_in_force")
