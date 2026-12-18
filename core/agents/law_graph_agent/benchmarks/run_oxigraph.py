#!/usr/bin/env python3
"""Load the gold graph as RDF into Oxigraph and run SPARQL equivalents.

Uses pyoxigraph when installed; otherwise OXIGRAPH_URL HTTP; otherwise skip.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

# Allow `python run_oxigraph.py` from the benchmarks directory or repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _common import (  # noqa: E402
    DEFAULT_GRAPH,
    bind_template,
    load_graph,
    load_queries,
    normalize_result,
    skip_payload,
    time_call,
)


def _rdf_ntriples(graph: dict[str, Any]) -> bytes:
    from law_graph_agent.rdf_export import graph_dict_to_ntriples

    return graph_dict_to_ntriples(graph)


def _sparql_rows_pyoxigraph(store, sparql: str) -> list[dict[str, Any]]:
    solutions = store.query(sparql)
    variables = list(solutions.variables)
    rows: list[dict[str, Any]] = []
    for solution in solutions:
        row: dict[str, Any] = {}
        for var in variables:
            term = solution[var]
            name = getattr(var, "value", str(var))
            row[str(name)] = None if term is None else getattr(term, "value", str(term))
        rows.append(row)
    return rows


def run_pyoxigraph(graph: dict[str, Any]) -> dict[str, Any]:
    from pyoxigraph import RdfFormat, Store

    ntriples = _rdf_ntriples(graph)
    store = Store()
    start = time.perf_counter()
    store.load(ntriples, format=RdfFormat.N_TRIPLES)
    load_ms = round((time.perf_counter() - start) * 1000.0, 3)
    queries = load_queries()
    out: dict[str, Any] = {}
    for spec in queries["queries"]:
        sparql = bind_template(spec["sparql"], spec.get("params") or {})

        def _run(sparql=sparql):
            return _sparql_rows_pyoxigraph(store, sparql)

        rows, latency, raw_ms = time_call(_run)
        kind = spec.get("result_kind", "id_list")
        if kind == "id_list":
            normalized = normalize_result(kind, rows)
        else:
            normalized = normalize_result(
                kind,
                [
                    {
                        "section_id": row.get("sid") or row.get("section_id"),
                        "fan_in": int(float(row.get("fan_in"))),
                    }
                    for row in rows
                ],
            )
        gold = spec.get("gold")
        out[spec["id"]] = {
            "query_latency_ms": latency,
            "raw_timings_ms": raw_ms,
            "result": normalized,
            "parity_ok": True if gold is None else normalized == gold,
            "gold": gold,
        }
    return {
        "engine": "oxigraph",
        "backend": "pyoxigraph",
        "status": "ok",
        "load_time_ms": load_ms,
        "queries": out,
        "parity_ok": all(item["parity_ok"] for item in out.values()),
    }


def run_http(graph: dict[str, Any], base_url: str) -> dict[str, Any]:
    ntriples = _rdf_ntriples(graph)
    store_url = base_url.rstrip("/") + "/store"
    query_url = base_url.rstrip("/") + "/query"
    start = time.perf_counter()
    req = urllib.request.Request(
        store_url,
        data=ntriples,
        method="POST",
        headers={"Content-Type": "application/n-triples"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()
    load_ms = round((time.perf_counter() - start) * 1000.0, 3)

    def query_http(sparql: str) -> list[dict[str, Any]]:
        body = urllib.parse.urlencode({"query": sparql}).encode("utf-8")
        qreq = urllib.request.Request(
            query_url,
            data=body,
            method="POST",
            headers={"Accept": "application/sparql-results+json"},
        )
        with urllib.request.urlopen(qreq, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        rows = []
        for binding in payload.get("results", {}).get("bindings", []):
            rows.append({key: val.get("value") for key, val in binding.items()})
        return rows

    queries = load_queries()
    out: dict[str, Any] = {}
    for spec in queries["queries"]:
        sparql = bind_template(spec["sparql"], spec.get("params") or {})

        def _run(sparql=sparql):
            return query_http(sparql)

        rows, latency, raw_ms = time_call(_run)
        kind = spec.get("result_kind", "id_list")
        if kind == "id_list":
            normalized = normalize_result(kind, rows)
        else:
            normalized = normalize_result(
                kind,
                [
                    {
                        "section_id": row.get("sid") or row.get("section_id"),
                        "fan_in": int(float(row["fan_in"])),
                    }
                    for row in rows
                ],
            )
        gold = spec.get("gold")
        out[spec["id"]] = {
            "query_latency_ms": latency,
            "raw_timings_ms": raw_ms,
            "result": normalized,
            "parity_ok": True if gold is None else normalized == gold,
            "gold": gold,
        }
    return {
        "engine": "oxigraph",
        "backend": "http",
        "url": base_url,
        "status": "ok",
        "load_time_ms": load_ms,
        "queries": out,
        "parity_ok": all(item["parity_ok"] for item in out.values()),
    }


def run_engine(graph: dict[str, Any]) -> dict[str, Any]:
    try:
        import pyoxigraph  # noqa: F401
    except ImportError:
        pyoxigraph = None
    if pyoxigraph is not None:
        try:
            return run_pyoxigraph(graph)
        except Exception as exc:  # noqa: BLE001
            pyox_error = f"pyoxigraph failed: {exc}"
        else:
            pyox_error = None
    else:
        pyox_error = "pyoxigraph not installed"

    url = os.environ.get("OXIGRAPH_URL")
    if url:
        try:
            return run_http(graph, url)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            return skip_payload("oxigraph", f"{pyox_error}; HTTP {url} failed: {exc}")
    return skip_payload(
        "oxigraph",
        f"{pyox_error}; set OXIGRAPH_URL or pip install pyoxigraph",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    args = parser.parse_args(argv)
    result = run_engine(load_graph(args.graph))
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    if result.get("status") != "ok":
        return 2
    return 0 if result.get("parity_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
