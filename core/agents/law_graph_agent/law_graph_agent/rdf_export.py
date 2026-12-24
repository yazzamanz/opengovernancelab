"""Convert a law-graph JSON document to a simple RDF graph.

Ontology: https://opengovernancelab.no/law-graph#
Node IRIs are derived from JSON ids. Vedlegg A edges become predicates.
Invalid date strings are kept as plain literals so the SHACL gate can reject them.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, XSD

LG = Namespace("https://opengovernancelab.no/law-graph#")
ID_BASE = "https://opengovernancelab.no/law-graph/id/"

TYPE_CLASS: dict[str, URIRef] = {
    "law": LG.Law,
    "forskrift": LG.Forskrift,
    "chapter": LG.Chapter,
    "section": LG.Section,
    "paragraph": LG.Paragraph,
    "outside_text": LG.OutsideText,
    "condition": LG.Condition,
    "reference": LG.Reference,
}

EDGE_PREDICATES: dict[str, URIRef] = {
    "CONTAINS": LG.CONTAINS,
    "HJEMLER": LG.HJEMLER,
    "HJEMMEL_IN_TEXT": LG.HJEMMEL_IN_TEXT,
    "HENVISER_TIL": LG.HENVISER_TIL,
    "TOLKER": LG.TOLKER,
    "FORARBEIDER_TIL": LG.FORARBEIDER_TIL,
    "IMPLEMENTERER": LG.IMPLEMENTERER,
    "ENDRER": LG.ENDRER,
    "OPPHEVER": LG.OPPHEVER,
}

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATE_FIELDS = ("valid_from", "valid_to")
_STRING_FIELDS = (
    "title",
    "short_title",
    "lov_id",
    "source_path",
    "eli",
    "number",
    "number_first",
    "number_last",
    "citation",
    "href",
    "target_law",
    "target_section",
    "law_id",
    "chapter_id",
    "parent_chapter_id",
    "section_id",
    "parent_id",
    "status",
    "source_anchor",
    "kind",
    "trigger",
    "text",
    "date_in_force_raw",
)


def node_iri(node_id: str) -> URIRef:
    """Stable IRI for a JSON node id (ids contain colons; quote them)."""
    return URIRef(ID_BASE + quote(str(node_id), safe=""))


def _date_literal(value: Any) -> Literal:
    """ISO dates become xsd:date; anything else stays a plain string for SHACL."""
    if isinstance(value, str) and _ISO_DATE_RE.match(value):
        return Literal(value, datatype=XSD.date)
    return Literal(str(value))


def graph_dict_to_rdf(graph_dict: dict[str, Any]) -> Graph:
    """Build an rdflib Graph from a law_graph JSON dict (nodes + edges)."""
    rdf = Graph()
    rdf.bind("lg", LG)
    rdf.bind("xsd", XSD)

    nodes = graph_dict.get("nodes") or []
    edges = graph_dict.get("edges") or []
    iri_by_id: dict[str, URIRef] = {}

    for node in nodes:
        if not isinstance(node, dict) or not node.get("id"):
            continue
        node_id = str(node["id"])
        iri = node_iri(node_id)
        iri_by_id[node_id] = iri
        node_type = node.get("type")
        cls = TYPE_CLASS.get(str(node_type) if node_type is not None else "")
        if cls is not None:
            rdf.add((iri, RDF.type, cls))
        else:
            rdf.add((iri, RDF.type, LG.Unknown))
        rdf.add((iri, LG.id, Literal(node_id)))
        if node_type is not None:
            rdf.add((iri, LG.type, Literal(str(node_type))))

        for field in _STRING_FIELDS:
            if field not in node or node[field] is None:
                continue
            rdf.add((iri, LG[field], Literal(str(node[field]))))

        for field in _DATE_FIELDS:
            if field not in node or node[field] is None:
                continue
            rdf.add((iri, LG[field], _date_literal(node[field])))

        if "ordinal" in node and node["ordinal"] is not None:
            try:
                rdf.add((iri, LG.ordinal, Literal(int(node["ordinal"]), datatype=XSD.integer)))
            except (TypeError, ValueError):
                rdf.add((iri, LG.ordinal, Literal(str(node["ordinal"]))))

        if "resolved" in node and node["resolved"] is not None:
            rdf.add((iri, LG.resolved, Literal(bool(node["resolved"]), datatype=XSD.boolean)))

    for edge in edges:
        if not isinstance(edge, dict):
            continue
        edge_type = edge.get("type")
        from_id = edge.get("from")
        to_id = edge.get("to")
        if from_id is None or to_id is None or edge_type is None:
            continue
        pred = EDGE_PREDICATES.get(str(edge_type), LG[str(edge_type)])
        src = iri_by_id.get(str(from_id), node_iri(str(from_id)))
        dst = iri_by_id.get(str(to_id), node_iri(str(to_id)))
        rdf.add((src, pred, dst))
        for field in _DATE_FIELDS:
            if field not in edge or edge[field] is None:
                continue
            # Edge dates are not first-class in the predicate model; skip reification.

    return rdf


def _nt_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    )


def graph_dict_to_ntriples(graph_dict: dict[str, Any]) -> bytes:
    """Serialize the same triples as ``graph_dict_to_rdf`` without an rdflib Graph.

    Used by the corpus Oxigraph load: rdflib Turtle serialization of ~620k nodes
    is too slow for the Phase 1B benchmark.
    """
    lines: list[str] = []
    iri_by_id: dict[str, str] = {}

    def iri(node_id: str) -> str:
        cached = iri_by_id.get(node_id)
        if cached is None:
            cached = f"<{node_iri(node_id)}>"
            iri_by_id[node_id] = cached
        return cached

    rdf_type = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
    for node in graph_dict.get("nodes") or []:
        if not isinstance(node, dict) or not node.get("id"):
            continue
        node_id = str(node["id"])
        subj = iri(node_id)
        node_type = node.get("type")
        cls = TYPE_CLASS.get(str(node_type) if node_type is not None else "")
        cls_iri = f"<{cls}>" if cls is not None else f"<{LG.Unknown}>"
        lines.append(f"{subj} {rdf_type} {cls_iri} .")
        lines.append(f'{subj} <{LG.id}> "{_nt_escape(node_id)}" .')
        if node_type is not None:
            lines.append(f'{subj} <{LG.type}> "{_nt_escape(str(node_type))}" .')
        for field in _STRING_FIELDS:
            if field not in node or node[field] is None:
                continue
            lines.append(
                f'{subj} <{LG[field]}> "{_nt_escape(str(node[field]))}" .'
            )
        for field in _DATE_FIELDS:
            if field not in node or node[field] is None:
                continue
            value = node[field]
            if isinstance(value, str) and _ISO_DATE_RE.match(value):
                lines.append(
                    f'{subj} <{LG[field]}> "{value}"^^<http://www.w3.org/2001/XMLSchema#date> .'
                )
            else:
                lines.append(f'{subj} <{LG[field]}> "{_nt_escape(str(value))}" .')
        if "ordinal" in node and node["ordinal"] is not None:
            try:
                ordinal = int(node["ordinal"])
                lines.append(
                    f'{subj} <{LG.ordinal}> "{ordinal}"^^<http://www.w3.org/2001/XMLSchema#integer> .'
                )
            except (TypeError, ValueError):
                lines.append(
                    f'{subj} <{LG.ordinal}> "{_nt_escape(str(node["ordinal"]))}" .'
                )
        if "resolved" in node and node["resolved"] is not None:
            flag = "true" if node["resolved"] else "false"
            lines.append(
                f'{subj} <{LG.resolved}> "{flag}"^^<http://www.w3.org/2001/XMLSchema#boolean> .'
            )

    for edge in graph_dict.get("edges") or []:
        if not isinstance(edge, dict):
            continue
        edge_type = edge.get("type")
        from_id = edge.get("from")
        to_id = edge.get("to")
        if from_id is None or to_id is None or edge_type is None:
            continue
        pred = EDGE_PREDICATES.get(str(edge_type), LG[str(edge_type)])
        lines.append(f"{iri(str(from_id))} <{pred}> {iri(str(to_id))} .")

    return ("\n".join(lines) + "\n").encode("utf-8")
