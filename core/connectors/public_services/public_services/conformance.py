"""Check an export against published SHACL rules and say whose fault each break is.

Needs ``rdflib`` and ``pyshacl`` (the ``conformance`` extra).

A plain pass/fail is of little use: real catalogues break the rules in a few
systematic ways. Each group of results therefore gets a ``cause``:

* ``source_data`` – the source itself breaks the rule. We copied it faithfully.
* ``connector`` – our export breaks the rule: we left something out, or our
  mapping is wrong. These are ours to fix, and ``gate`` fails on them.

How the cause is decided:

* **Pass-through sources** (the export is the source's own triples). A result is
  ``connector`` only when a rule asks for the class of a linked record and that
  record is missing from the export although its link is not one we fetch. In
  every other case the triples the rule complains about are the source's.
  When unsure we blame ourselves. A caller that can ask the source may pass
  ``source_types`` (record -> the types the source gives it). The break is then
  ours only if fetching the record would have satisfied the rule: the source
  holds the record with the class the rule asks for. A record the source does
  not describe (a plain web address), or describes as something else, is
  ``source_data``.
* **Mapped sources** (we wrote the triples). Every result is ``connector``,
  except groups listed in ``accepted`` with a written reason; those are reported
  as ``connector_accepted`` and do not fail the gate.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from importlib import resources
from pathlib import Path
from typing import Any, Callable, Iterable

from . import vocab as v

SH = "http://www.w3.org/ns/shacl#"

# CPSV-AP-NO SHACL rules shipped with the package (CC BY 4.0, Digitaliseringsdirektoratet).
NO_SHAPES_NAME = "reference/CPSV-AP-NO_shacl_shapes_v1.ttl"
NO_SHAPES_SHA256 = "4ea9b04099c73ecffe0adde1cb9a810c39ea97306641e12d8621a25efdfa9172"
NO_SHAPES_VERSION = "1.2.000 (dct:modified 2026-05-05)"
# Profile the pinned shapes were written for (adms:versionNotes "Tilpasset CPSV-AP-NO v.1.2.0").
CPSV_AP_NO_VERSION = "1.2.0"
NO_SHAPES_COMMIT = "d2c873467c2339bdf5356f7e5fe8429773f119e5"  # Informasjonsforvaltning/cpsv-ap-no

CLASS_CONSTRAINTS = frozenset({"ClassConstraintComponent", "NodeConstraintComponent", "OrConstraintComponent"})


class ShapesChanged(RuntimeError):
    """The SHACL file is not the pinned one, so results would not be comparable."""


def no_shapes_path() -> Path:
    """Path of the pinned Norwegian rules file inside the installed package."""
    return Path(str(resources.files("public_services").joinpath(NO_SHAPES_NAME)))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(
    data_path: Path,
    shapes_path: Path,
    shapes_name: str,
    export_mode: str = "passthrough",
    expected_sha256: str | None = None,
    accepted: Iterable[tuple[str, str, str]] = (),
    fetched_links: Iterable[str] = v.LINK_PREDICATES,
    source_types: Callable[[set[str]], dict[str, set[str]]] | None = None,
) -> dict[str, Any]:
    """Validate ``data_path`` and return the results grouped by rule, with causes.

    ``accepted`` holds ``(path, constraint, reason)`` for mapped sources.
    """
    import pyshacl
    import rdflib

    shapes_sha = sha256_file(shapes_path)
    if expected_sha256 and shapes_sha != expected_sha256:
        raise ShapesChanged(f"{shapes_path.name} has sha256 {shapes_sha}, expected {expected_sha256}")
    data = rdflib.Graph().parse(str(data_path), format="turtle")
    shapes = rdflib.Graph().parse(str(shapes_path), format="turtle")
    conforms, results, _ = pyshacl.validate(
        data, shacl_graph=shapes, inference="none", abort_on_first=False, meta_shacl=False
    )
    sh = rdflib.Namespace(SH)
    described = set(data.subjects())
    fetched = set(fetched_links)
    reasons = {(path, constraint): reason for path, constraint, reason in accepted}

    found = []
    unfetched: set[str] = set()
    for result in results.subjects(rdflib.RDF.type, sh.ValidationResult):
        severity = str(results.value(result, sh.resultSeverity)).rsplit("#", 1)[-1]
        path = str(results.value(result, sh.resultPath))
        constraint = str(results.value(result, sh.sourceConstraintComponent)).rsplit("#", 1)[-1]
        value = results.value(result, sh.value)
        missing = (
            constraint in CLASS_CONSTRAINTS
            and value is not None
            and not isinstance(value, rdflib.Literal)
            and value not in described
            and path not in fetched
        )
        if missing and isinstance(value, rdflib.URIRef):
            unfetched.add(str(value))
        wanted = {str(c) for c in shapes.objects(results.value(result, sh.sourceShape), sh["class"])}
        found.append((result, severity, path, constraint, value, missing, wanted))
    # Ask the source, when we can, what it holds about the records we did not fetch.
    in_source = source_types(unfetched) if (source_types and unfetched) else None

    def fetching_would_help(value: Any, wanted: set[str]) -> bool:
        if in_source is None or not isinstance(value, rdflib.URIRef):
            return True  # cannot tell: blame ourselves
        types = in_source.get(str(value))
        if types is None:
            return False  # the source does not describe it either
        return bool(types & wanted) if wanted else True

    counts: Counter[tuple[str, str, str, str]] = Counter()
    examples: dict[tuple[str, str, str, str], dict[str, str]] = {}
    focus: dict[tuple[str, str, str, str], set[str]] = {}
    for result, severity, path, constraint, value, missing, wanted in found:
        if export_mode == "mapped":
            cause = "connector_accepted" if (path, constraint) in reasons else "connector"
        elif missing and fetching_would_help(value, wanted):
            cause = "connector"  # the rule wants a record that we did not fetch
        else:
            cause = "source_data"
        key = (cause, severity, path, constraint)
        counts[key] += 1
        focus.setdefault(key, set()).add(str(results.value(result, sh.focusNode)))
        examples.setdefault(
            key,
            {
                "focus_node": str(results.value(result, sh.focusNode)),
                "value": str(value)[:200],
                "message": str(results.value(result, sh.resultMessage))[:300],
            },
        )
    groups = [
        {
            "cause": key[0],
            "severity": key[1],
            "path": key[2],
            "constraint": key[3],
            "count": count,
            "focus_nodes": len(focus[key]),
            "accepted_reason": reasons.get((key[2], key[3])) if key[0] == "connector_accepted" else None,
            "example": examples[key],
        }
        for key, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    by_cause = Counter()
    by_severity = Counter()
    for group in groups:
        by_cause[group["cause"]] += group["count"]
        by_severity[group["severity"]] += group["count"]
    return {
        "shapes": shapes_name,
        "shapes_sha256": shapes_sha,
        "export_mode": export_mode,
        "conforms": bool(conforms),
        "data_triples": len(data),
        "result_count": sum(counts.values()),
        "results_by_cause": dict(sorted(by_cause.items())),
        "results_by_severity": dict(sorted(by_severity.items())),
        "unfetched_records_checked_with_source": None
        if in_source is None
        else {"asked": len(unfetched), "described_by_source": len(in_source)},
        "groups": groups,
    }


def gate(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Groups that must be fixed by us. An empty list means the gate passes."""
    return [group for group in report["groups"] if group["cause"] == "connector"]


def check_no(
    data_path: Path,
    export_mode: str = "passthrough",
    source_types: Callable[[set[str]], dict[str, set[str]]] | None = None,
) -> dict[str, Any]:
    """Check against the pinned CPSV-AP-NO rules shipped with the package."""
    report = check(
        data_path,
        no_shapes_path(),
        f"CPSV-AP-NO SHACL {NO_SHAPES_VERSION}",
        export_mode=export_mode,
        expected_sha256=NO_SHAPES_SHA256,
        source_types=source_types,
    )
    report["shapes_commit"] = NO_SHAPES_COMMIT
    return report
