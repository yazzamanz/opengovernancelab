"""SHACL publication gate for law-graph JSON (pyshacl)."""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Any

from rdflib import Graph
from rdflib.namespace import RDF, SH

from .rdf_export import graph_dict_to_rdf


def _shapes_candidates() -> list[Path]:
    paths: list[Path] = []
    try:
        pkg = resources.files("law_graph_agent")
        packaged = pkg.joinpath("shapes/law_graph.shacl.ttl")
        if packaged.is_file():
            paths.append(Path(str(packaged)))
    except (FileNotFoundError, ModuleNotFoundError, TypeError, AttributeError):
        pass
    paths.append(Path(__file__).resolve().parent / "shapes" / "law_graph.shacl.ttl")
    return paths


def load_shapes_graph(path: Path | None = None) -> Graph:
    shapes_file = path
    if shapes_file is None:
        shapes_file = next((p for p in _shapes_candidates() if p.is_file()), None)
    if shapes_file is None or not shapes_file.is_file():
        raise FileNotFoundError(
            "SHACL shapes not found; expected law_graph_agent/shapes/law_graph.shacl.ttl"
        )
    graph = Graph()
    graph.parse(shapes_file, format="turtle")
    return graph


def _messages_from_report(results_graph: Graph) -> list[str]:
    messages: list[str] = []
    for result in results_graph.subjects(RDF.type, SH.ValidationResult):
        parts: list[str] = []
        for msg in results_graph.objects(result, SH.resultMessage):
            parts.append(str(msg))
        focus = results_graph.value(result, SH.focusNode)
        path = results_graph.value(result, SH.resultPath)
        value = results_graph.value(result, SH.value)
        detail = []
        if focus is not None:
            detail.append(f"focus={focus}")
        if path is not None:
            detail.append(f"path={path}")
        if value is not None:
            detail.append(f"value={value}")
        text = "; ".join(parts) if parts else "SHACL violation"
        if detail:
            text = f"{text} ({', '.join(detail)})"
        messages.append(text)
    return messages


def validate_graph_shacl(
    graph_dict: dict[str, Any],
    *,
    shapes_path: Path | None = None,
) -> list[str]:
    """Return SHACL violation messages (empty list means the graph conforms)."""
    try:
        from pyshacl import validate
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "pyshacl is required for the SHACL gate; pip install -e '.[dev]'"
        ) from exc

    data = graph_dict_to_rdf(graph_dict)
    shapes = load_shapes_graph(shapes_path)
    conforms, results_graph, _results_text = validate(
        data,
        shacl_graph=shapes,
        inference="none",
        abort_on_first=False,
        allow_infos=False,
        allow_warnings=False,
        meta_shacl=False,
        advanced=True,
        inplace=False,
        serialize_report_graph=False,
    )
    if conforms:
        return []
    if isinstance(results_graph, Graph):
        messages = _messages_from_report(results_graph)
        if messages:
            return messages
    return [str(_results_text).strip() or "SHACL validation failed"]
