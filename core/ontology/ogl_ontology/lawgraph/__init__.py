"""Questions asked of the law graph itself (value examples 1, 3 and 4 of the proposal).

* ``referring_to``: every provision in other laws and regulations that refers
  to one section or law, or is issued under it (value example 1).
* ``most_referenced``: the sections and documents that most other documents
  refer to (the starting point for value example 4).
* ``eu_acts``: the EU acts that Norwegian laws and regulations cite, by CELEX
  number (the starting point for value example 3).

All three read the edges the law graph already has (``HENVISER_TIL`` and
``HJEMLER``). Nothing is inferred. What the graph does not hold cannot be
found: it has current laws and central regulations only, so circulars, court
decisions and preparatory works are never in an answer. A reference written
in running text without a link in Lovdata's source may be missing.

A citation of an EU act is not a statement that the provision implements it.

**What kind of document** (``document_kinds``). The two packs hold more than laws and regulations.
``collection`` is the folder Lovdata files the document under, read from its ``dokid``: ``nl`` (laws),
``sf`` (regulations), ``del`` (delegations of authority), ``ins`` (instructions) and ``stv`` (Storting
resolutions, mostly on taxes and duties). ``act_kind`` marks a law that is an amendment act, a repeal act
or an act on entry into force. Lovdata gives no flag for that, so it is read from the title and says so
(``act_kind_basis: title``); a law whose title does not start in one of the known ways gets none. Such acts
stay in the laws pack until their changes are merged, and they refer to the laws they change, so the
counts of referring documents give them apart.

``HJEMLER`` edges are of two kinds, told apart by their evidence. One comes
from a regulation's own header, which names the provisions it is issued
under. The other comes from running text that says "hjemmel i". Only the
first is counted as "issued under"; the second is reported under its own name.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ..ids.resolve_legal_ref import resolve_legal_ref

REFERENCE_EDGES = ("HENVISER_TIL", "HJEMLER")
DOCUMENT_TYPES = ("law", "forskrift")
# Lovdata writes a link to an EU act as eu/<celex>, sometimes followed by "*" or by a part of the act (/a119).
_CELEX_RE = re.compile(r"^eu/(3\d{4}[a-z]\d{4})(?:\*|/.*)?$", re.IGNORECASE)
CELEX_KINDS = {"L": "directive", "R": "regulation", "D": "decision", "H": "recommendation"}
COLLECTIONS = {"nl": "law", "sf": "regulation", "del": "delegation", "ins": "instruction", "stv": "storting_resolution"}
# How Lovdata titles acts that only change, repeal or put into force other laws. "Lov om endring av juridisk
# kjønn" is a law in its own right: an amendment act says "endring(er) i".
_ACT_KINDS = (
    ("amendment_act", re.compile(r"^Lov om (?:midlertidige? )?endring(?:er|ar)? i\b", re.IGNORECASE)),
    ("repeal_act", re.compile(r"^Lov om opphev(?:ing|else) av\b", re.IGNORECASE)),
    ("entry_into_force_act", re.compile(r"^Lov om ikraft(?:tredelse|setting|setjing|setting)\b", re.IGNORECASE)),
)
HEADER_BASIS = "metadata basedOn"  # the regulation's own header names the provision it is issued under


def collection_of(node: Mapping[str, Any]) -> str | None:
    """The folder Lovdata files the document under (``sf``, ``del``, ``ins``, ``stv``, ``nl``), from its ``dokid``."""
    folder = str(node.get("dokid") or "").split("/")[0].lower()
    return folder if folder in COLLECTIONS else None


def act_kind_of(node: Mapping[str, Any]) -> str | None:
    """``amendment_act``, ``repeal_act`` or ``entry_into_force_act`` for a law titled as one, else None."""
    if node.get("type") != "law":
        return None
    title = str(node.get("title") or "")
    return next((kind for kind, pattern in _ACT_KINDS if pattern.match(title)), None)


class LawGraph:
    """The parts of a law-graph file the questions need, indexed once."""

    def __init__(self, nodes: Iterable[Mapping[str, Any]], edges: Iterable[Mapping[str, Any]]):
        self.documents: dict[str, dict[str, Any]] = {}
        self.sections: dict[str, dict[str, Any]] = {}
        self.references: dict[str, dict[str, Any]] = {}
        self._parent: dict[str, str] = {}
        self._by_number: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.sections_of_document: dict[str, list[str]] = defaultdict(list)
        for node in nodes:
            kind, node_id = node["type"], node["id"]
            if kind in DOCUMENT_TYPES:
                self.documents[node_id] = {"id": node_id, "type": kind, "eli": node.get("eli"),
                                           "title": node.get("short_title") or node.get("title"),
                                           "collection": collection_of(node), "act_kind": act_kind_of(node)}
            elif kind == "section":
                self.sections[node_id] = {"id": node_id, "number": node.get("number"), "title": node.get("title"),
                                          "document": node.get("law_id")}
                if node.get("law_id"):
                    self.sections_of_document[node["law_id"]].append(node_id)
                if node.get("number") and node.get("law_id"):
                    self._by_number[(node["law_id"], str(node["number"]).lower())].append(node_id)
            elif kind == "reference":
                self.references[node_id] = {"id": node_id, "citation": node.get("citation"), "href": node.get("href")}
            elif kind == "chapter":
                self._parent[node_id] = node.get("law_id")
            elif node.get("section_id"):
                self._parent[node_id] = node["section_id"]
            elif node.get("paragraph_id"):
                self._parent[node_id] = node["paragraph_id"]
        self.incoming: dict[str, list[tuple[str, str]]] = defaultdict(list)
        self.outgoing_references: dict[str, list[tuple[str, str]]] = defaultdict(list)
        self.edge_counts: dict[str, int] = defaultdict(int)
        for edge in edges:
            self.edge_counts[edge["type"]] += 1
            if edge["type"] in REFERENCE_EDGES:
                relation = relation_of(edge)
                self.incoming[edge["to"]].append((relation, edge["from"]))
                if edge["to"] in self.references:
                    self.outgoing_references[edge["to"]].append((relation, edge["from"]))

    @classmethod
    def load(cls, path: Path) -> "LawGraph":
        data = json.loads(Path(path).read_text("utf-8"))
        return cls(data["nodes"], data["edges"])

    def section_of(self, node_id: str) -> str | None:
        """The section a node is, or sits inside. None for a document or a chapter."""
        seen = 0
        while node_id is not None and node_id not in self.sections and seen < 6:
            node_id, seen = self._parent.get(node_id), seen + 1
        return node_id if node_id in self.sections else None

    def document_of(self, node_id: str) -> str | None:
        if node_id in self.documents:
            return node_id
        section = self.section_of(node_id)
        if section:
            return self.sections[section]["document"]
        parent = self._parent.get(node_id)
        return parent if parent in self.documents else None

    def find_sections(self, document: str, number: str) -> list[str]:
        return list(self._by_number.get((document, number.lower()), []))


RELATIONS = ("ISSUED_UNDER", "HJEMMEL_IN_TEXT", "HENVISER_TIL")


def relation_of(edge: Mapping[str, Any]) -> str:
    """``ISSUED_UNDER`` for a legal basis from a regulation's header, ``HJEMMEL_IN_TEXT`` for one from running text."""
    if edge["type"] != "HJEMLER":
        return edge["type"]
    return "ISSUED_UNDER" if edge.get("evidence") == HEADER_BASIS else "HJEMMEL_IN_TEXT"


def _sources(graph: LawGraph, targets: Iterable[str], own_document: str | None) -> dict[str, dict[str, Any]]:
    """Referring documents for the target nodes, without the targets' own document."""
    found: dict[str, dict[str, Any]] = {}
    for edge_type, source in (pair for target in targets for pair in graph.incoming.get(target, [])):
        document = graph.document_of(source)
        if document is None or document == own_document:
            continue
        slot = found.setdefault(document, {"sections": {}, "edge_types": set(), "edges": 0})
        slot["edges"] += 1
        slot["edge_types"].add(edge_type)
        section = graph.section_of(source)
        if section:
            slot["sections"].setdefault(section, set()).add(edge_type)
    return found


def referring_to(graph: LawGraph, ref: str, laws: Mapping[str, str | None] | None = None) -> dict[str, Any]:
    """Value example 1: who refers to this section or law.

    For a section, ``referring`` lists the documents that refer to that
    section. Documents that refer only to the law as a whole are counted in
    ``totals`` and not listed. For a whole law, ``referring`` lists the
    documents that refer to the law or to any section of it. References from
    inside the same law are counted apart and not listed.
    """
    resolved = resolve_legal_ref(ref, laws)
    query = {"input": ref, "document": resolved["law_graph_id"], "section_number": resolved["section_number"],
             "section": None, "scope": "section" if resolved["section_number"] else "document", "status": "ok"}
    out: dict[str, Any] = {"type": "referring_to", "query": query, "referring": [], "totals": {},
                           "not_in_the_graph": ["circulars (rundskriv)", "court decisions", "preparatory works",
                                                "regulations that are not central", "earlier versions of the law"]}
    document = resolved["law_graph_id"]
    if not document or document not in graph.documents:
        query["status"] = "document_not_in_graph" if document else "not_a_legal_reference"
        return out
    query["title"] = graph.documents[document]["title"]
    target = document
    if resolved["section_number"]:
        found = graph.find_sections(document, resolved["section_number"])
        if len(found) != 1:
            query["status"] = "section_not_found_in_graph" if not found else "section_number_ambiguous_in_graph"
            return out
        target = query["section"] = found[0]
        query["section_title"] = graph.sections[target]["title"]

    targets = [target] if target != document else [document, *graph.sections_of_document.get(document, [])]
    sources = _sources(graph, targets, own_document=document)
    for other in sorted(sources, key=lambda d: (graph.documents[d]["type"], d)):
        slot = sources[other]
        out["referring"].append({
            **graph.documents[other],
            "relations": sorted(slot["edge_types"]),
            "edges": slot["edges"],
            "sections": [{"id": s, "number": graph.sections[s]["number"], "title": graph.sections[s]["title"],
                          "relations": sorted(kinds)} for s, kinds in sorted(slot["sections"].items())],
        })
    own = sum(1 for t in targets for _, source in graph.incoming.get(t, []) if graph.document_of(source) == document)
    law_node = _sources(graph, [document], own_document=document)
    out["totals"] = {
        "referring_documents": len(out["referring"]),
        "referring_laws": sum(1 for r in out["referring"] if r["type"] == "law"),
        "referring_regulations": sum(1 for r in out["referring"] if r["type"] == "forskrift"),
        "referring_laws_in_their_own_right": sum(1 for r in out["referring"] if r["type"] == "law" and not r["act_kind"]),
        "referring_acts_that_amend_repeal_or_put_into_force": sum(1 for r in out["referring"] if r["act_kind"]),
        "referring_by_collection": dict(sorted(Counter(str(r["collection"]) for r in out["referring"]).items())),
        "referring_sections": sum(len(r["sections"]) for r in out["referring"]),
        "issued_under_it": sum(1 for r in out["referring"] if "ISSUED_UNDER" in r["relations"]),
        "say_hjemmel_in_text_only": sum(1 for r in out["referring"] if "HJEMMEL_IN_TEXT" in r["relations"]
                                        and "ISSUED_UNDER" not in r["relations"]),
        "references_from_the_same_document": own,
        "documents_referring_to_the_law_as_a_whole_only": len(set(law_node) - set(sources)) if target != document else None,
        "of_which_refer_to_the_law_node": len(law_node) if target == document else None,
    }
    return out


def most_referenced(graph: LawGraph, level: str = "section", limit: int = 25) -> dict[str, Any]:
    """Value example 4, first step: what most other documents refer to.

    Counts distinct other documents, so a law that cites itself often does
    not rise. A high count means many provisions depend on the text. It is
    not a finding that the provision is unclear, outdated or in conflict.

    Acts that only amend, repeal or put into force other laws are counted apart
    (``of_which_amending_acts``) and do not decide the order: they name the laws
    they change and leave the pack once the change is merged.
    """
    if level not in ("section", "document"):
        raise ValueError("level must be 'section' or 'document'")
    counts: dict[str, set[str]] = defaultdict(set)
    for target, edges in graph.incoming.items():
        if level == "section":
            if target not in graph.sections:
                continue
            key, own = target, graph.sections[target]["document"]
        else:
            key = own = graph.document_of(target)
            if key is None:
                continue
        for _, source in edges:
            document = graph.document_of(source)
            if document and document != own:
                counts[key].add(document)
    amending = {key: sum(1 for d in documents if graph.documents.get(d, {}).get("act_kind"))
                for key, documents in counts.items()}
    ranked = sorted(counts.items(), key=lambda item: (amending[item[0]] - len(item[1]), item[0]))[:limit]
    rows = []
    for key, documents in ranked:
        apart = {"referring_documents": len(documents), "of_which_amending_acts": amending[key],
                 "referring_documents_without_amending_acts": len(documents) - amending[key]}
        if level == "section":
            section = graph.sections[key]
            parent = graph.documents.get(section["document"], {})
            rows.append({"id": key, "number": section["number"], "title": section["title"],
                         "document": section["document"], "document_title": parent.get("title"), **apart})
        else:
            rows.append({**graph.documents[key], **apart})
    return {"type": "most_referenced", "level": level, "counted": "distinct other documents with a reference or legal basis",
            "ordered_by": "referring_documents_without_amending_acts",
            "targets_with_a_reference": len(counts), "rows": rows,
            "is_not": "a finding that a provision is unclear, outdated or in conflict with another"}


def document_kinds(graph: LawGraph) -> dict[str, Any]:
    """How many documents of each kind the graph holds, so that a count says what it counts."""
    laws = [d for d in graph.documents.values() if d["type"] == "law"]
    others = [d for d in graph.documents.values() if d["type"] != "law"]
    acts = Counter(d["act_kind"] for d in laws if d["act_kind"])
    return {
        "type": "document_kinds",
        "laws": {"documents": len(laws), "laws_in_their_own_right": len(laws) - sum(acts.values()),
                 **{kind + "s": acts.get(kind, 0) for kind, _ in _ACT_KINDS}},
        "regulations_pack": {"documents": len(others),
                             **{COLLECTIONS[c] + "s": n for c, n in sorted(Counter(str(d["collection"]) for d in others).items())
                                if c in COLLECTIONS},
                             "without_a_known_collection": sum(1 for d in others if d["collection"] is None)},
        "act_kind_basis": "title",
        "act_kind_note": "Lovdata gives no flag for an amendment act. The kind is read from how the title starts, "
                         "so an act titled another way is counted as a law in its own right.",
    }


def celex(href: str | None) -> str | None:
    match = _CELEX_RE.match(href or "")
    return match.group(1).upper() if match else None


def eu_acts(graph: LawGraph, limit: int | None = None) -> dict[str, Any]:
    """Value example 3, first step: EU acts cited in Norwegian laws and regulations, by CELEX number."""
    acts: dict[str, dict[str, Any]] = {}
    read = 0
    not_read: list[str] = []
    for reference_id, edges in graph.outgoing_references.items():
        href = graph.references[reference_id]["href"] or ""
        number = celex(href)
        if not number:
            if href.startswith("eu/"):
                not_read.append(href)  # a treaty, or a form of link this code does not know
            continue
        read += 1
        act = acts.setdefault(number, {"celex": number, "kind": CELEX_KINDS.get(number[5], "other"),
                                       "citations": set(), "eur_lex": f"https://eur-lex.europa.eu/legal-content/NO/TXT/?uri=CELEX:{number}",
                                       "cited_in": defaultdict(set)})
        act["citations"].add(graph.references[reference_id]["citation"])
        for _, source in edges:
            document = graph.document_of(source)
            if document:
                section = graph.section_of(source)
                act["cited_in"][document].add(section) if section else act["cited_in"][document]
    rows = []
    for number in sorted(acts, key=lambda n: (-len(acts[n]["cited_in"]), n)):
        act = acts[number]
        rows.append({
            "celex": number, "kind": act["kind"], "eur_lex": act["eur_lex"],
            "citations": sorted(c for c in act["citations"] if c),
            "cited_in": [{**graph.documents[d], "sections": sorted(s for s in sections if s)}
                         for d, sections in sorted(act["cited_in"].items())],
        })
    documents = {d["id"] for row in rows for d in row["cited_in"]}
    return {
        "type": "eu_acts_cited",
        "acts": len(rows),
        "by_kind": {k: sum(1 for r in rows if r["kind"] == k) for k in sorted({r["kind"] for r in rows})},
        "citing_documents": len(documents),
        "citing_laws": sum(1 for d in documents if graph.documents[d]["type"] == "law"),
        "citing_regulations": sum(1 for d in documents if graph.documents[d]["type"] == "forskrift"),
        "is_not": "a statement that the Norwegian provision implements the act; it is a citation in the text",
        "eu_links_read": read,
        "eu_links_not_read": len(not_read),
        "eu_links_not_read_examples": sorted(set(not_read))[:10],
        "rows": rows[:limit] if limit else rows,
    }
