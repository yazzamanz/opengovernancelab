#!/usr/bin/env python3
"""Orchestrate PG / SQLite, Oxigraph, and AGE; write results/benchmark_results.json."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _common import (  # noqa: E402
    DEFAULT_GRAPH,
    RESULTS_PATH,
    load_graph,
    load_queries,
)
from run_age import run_engine as run_age  # noqa: E402
from run_oxigraph import run_engine as run_oxigraph  # noqa: E402
from run_pg import run_engine as run_pg  # noqa: E402


def _parity_against_gold(engine_result: dict) -> bool | None:
    if engine_result.get("status") != "ok":
        return None
    return bool(engine_result.get("parity_ok"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    parser.add_argument(
        "--out",
        type=Path,
        default=RESULTS_PATH,
    )
    parser.add_argument(
        "--pg-engine",
        choices=("auto", "postgres", "sqlite"),
        default="auto",
        help="SQL engine for the recursive-CTE baseline (auto prefers Postgres).",
    )
    args = parser.parse_args(argv)

    graph = load_graph(args.graph)
    queries = load_queries()
    engines = {
        "sql": run_pg(graph, prefer=args.pg_engine),
        "oxigraph": run_oxigraph(graph),
        "age": run_age(graph),
    }

    # Cross-engine parity vs gold (and vs SQL when SQL succeeded).
    sql_ok = engines["sql"].get("status") == "ok"
    for name, result in engines.items():
        result["parity_vs_gold"] = _parity_against_gold(result)
        if sql_ok and result.get("status") == "ok" and name != "sql":
            mismatches = []
            for spec in queries["queries"]:
                qid = spec["id"]
                left = engines["sql"]["queries"][qid]["result"]
                right = result["queries"][qid]["result"]
                if left != right:
                    mismatches.append(qid)
            result["parity_vs_sql"] = not mismatches
            result["sql_mismatches"] = mismatches

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "graph": str(args.graph),
        "node_count": len(graph.get("nodes") or []),
        "edge_count": len(graph.get("edges") or []),
        "query_ids": [spec["id"] for spec in queries["queries"]],
        "reference": "gold answers in queries.json; SQL engine is the operational baseline",
        "engines": engines,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")

    ran = [item for item in engines.values() if item.get("status") == "ok"]
    if not ran:
        return 2
    if any(item.get("parity_ok") is False for item in ran):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
