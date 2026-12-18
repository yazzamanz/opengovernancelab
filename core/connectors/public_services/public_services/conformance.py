"""Check an export against published SHACL rules and classify what fails.

Needs ``rdflib`` and ``pyshacl`` (optional dependencies).

A plain pass/fail is of little use here: real catalogues break the rules in a
few systematic ways. The report therefore groups violations by property and
rule, with a count and one example each, so each group can be assigned to its
cause: the source data, or our own mapping.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

SH = "http://www.w3.org/ns/shacl#"


def check(data_path: Path, shapes_path: Path, shapes_name: str) -> dict[str, Any]:
    import pyshacl
    import rdflib

    data = rdflib.Graph().parse(str(data_path), format="turtle")
    shapes = rdflib.Graph().parse(str(shapes_path), format="turtle")
    conforms, results, _ = pyshacl.validate(
        data, shacl_graph=shapes, inference="none", abort_on_first=False, meta_shacl=False
    )
    sh = rdflib.Namespace(SH)
    counts: Counter[tuple[str, str, str]] = Counter()
    examples: dict[tuple[str, str, str], dict[str, str]] = {}
    focus: dict[tuple[str, str, str], set[str]] = {}
    for result in results.subjects(rdflib.RDF.type, sh.ValidationResult):
        key = (
            str(results.value(result, sh.resultSeverity)).rsplit("#", 1)[-1],
            str(results.value(result, sh.resultPath)),
            str(results.value(result, sh.sourceConstraintComponent)).rsplit("#", 1)[-1],
        )
        counts[key] += 1
        focus.setdefault(key, set()).add(str(results.value(result, sh.focusNode)))
        examples.setdefault(
            key,
            {
                "focus_node": str(results.value(result, sh.focusNode)),
                "value": str(results.value(result, sh.value))[:200],
                "message": str(results.value(result, sh.resultMessage))[:300],
            },
        )
    groups = [
        {
            "severity": key[0],
            "path": key[1],
            "constraint": key[2],
            "count": count,
            "focus_nodes": len(focus[key]),
            "example": examples[key],
        }
        for key, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return {
        "shapes": shapes_name,
        "conforms": bool(conforms),
        "data_triples": len(data),
        "result_count": sum(counts.values()),
        "groups": groups,
    }
