"""Any CPSV-AP file (Turtle, N-Triples, RDF/XML, JSON-LD) as a source.

Needs ``rdflib``, which is an optional dependency used only here and in the
conformance check. The SPARQL and JSON sources do not need it.
"""

from __future__ import annotations

from pathlib import Path

from .. import vocab as v
from ..http import SourceError
from ..model import Row, SourceProfile, Term


def profile_for(path: Path, key: str, jurisdiction: str) -> SourceProfile:
    return SourceProfile(
        key=key,
        jurisdiction=jurisdiction,
        source_url=path.name,
        export_mode="passthrough",
        service_types=(v.CPSV_PUBLIC_SERVICE, v.CPSVNO_SERVICE),
    )


def load_rows(path: Path, rdf_format: str | None = None) -> list[Row]:
    import rdflib

    graph = rdflib.Graph()
    try:
        graph.parse(str(path), format=rdf_format or rdflib.util.guess_format(str(path)) or "turtle")
    except OSError as error:
        raise SourceError(f"cannot read {path}: {error.strerror or error}") from error
    except Exception as error:  # rdflib parsers raise their own unrelated error types
        detail = " ".join(str(error).split()) or type(error).__name__
        raise SourceError(f"cannot parse {path} as RDF: {detail}") from error
    rows: list[Row] = []
    for s, p, o in graph:
        subject = "_:" + str(s) if isinstance(s, rdflib.BNode) else str(s)
        if isinstance(o, rdflib.Literal):
            term = Term("literal", str(o), o.language, str(o.datatype) if o.datatype else None)
        elif isinstance(o, rdflib.BNode):
            term = Term("bnode", str(o))
        else:
            term = Term("uri", str(o))
        rows.append((subject, str(p), term))
    return rows
