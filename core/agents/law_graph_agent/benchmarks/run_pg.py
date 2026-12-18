#!/usr/bin/env python3
"""Load the gold graph into PostgreSQL (plain tables + recursive CTE).

Falls back to in-process SQLite when Postgres is unavailable so the query
set can still be checked for parity.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (
    DEFAULT_GRAPH,
    LOAD_SQL_PATH,
    edge_row,
    load_graph,
    load_queries,
    node_row,
    normalize_result,
    skip_payload,
    sql_for_postgres,
    time_call,
)

SQLITE_SCHEMA = """
DROP TABLE IF EXISTS edges;
DROP TABLE IF EXISTS nodes;
CREATE TABLE nodes (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  law_id TEXT,
  number TEXT,
  title TEXT,
  eli TEXT,
  valid_from TEXT,
  valid_to TEXT
);
CREATE TABLE edges (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  from_id TEXT NOT NULL,
  to_id TEXT NOT NULL
);
CREATE INDEX nodes_type_idx ON nodes (type);
CREATE INDEX nodes_law_number_idx ON nodes (law_id, number);
CREATE INDEX edges_type_from_idx ON edges (type, from_id);
CREATE INDEX edges_type_to_idx ON edges (type, to_id);
"""


def postgres_dsn() -> str:
    return os.environ.get("DATABASE_URL") or os.environ.get(
        "BENCH_PG_DSN", "dbname=ogl_bench"
    )


def try_import_psycopg():
    try:
        import psycopg

        return psycopg
    except ImportError:
        try:
            import psycopg2 as psycopg  # type: ignore

            return psycopg
        except ImportError:
            return None


def connect_postgres():
    psycopg = try_import_psycopg()
    if psycopg is None:
        return None, "psycopg/psycopg2 not installed"
    try:
        conn = psycopg.connect(postgres_dsn())
        conn.autocommit = True
        return conn, None
    except Exception as exc:  # noqa: BLE001 — surface driver/connect errors
        return None, f"postgres connect failed: {exc}"


def load_postgres(conn, graph: dict[str, Any]) -> float:
    sql = LOAD_SQL_PATH.read_text(encoding="utf-8")
    start = time.perf_counter()
    with conn.cursor() as cur:
        cur.execute(sql)
        cur.executemany(
            "INSERT INTO nodes (id, type, law_id, number, title, eli, valid_from, valid_to) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            [node_row(node) for node in graph.get("nodes") or []],
        )
        cur.executemany(
            "INSERT INTO edges (id, type, from_id, to_id) VALUES (%s, %s, %s, %s)",
            [edge_row(edge) for edge in graph.get("edges") or []],
        )
        cur.execute("ANALYZE nodes")
        cur.execute("ANALYZE edges")
    return round((time.perf_counter() - start) * 1000.0, 3)


def load_sqlite(graph: dict[str, Any]) -> tuple[sqlite3.Connection, float]:
    conn = sqlite3.connect(":memory:")
    start = time.perf_counter()
    conn.executescript(SQLITE_SCHEMA)
    conn.executemany(
        "INSERT INTO nodes (id, type, law_id, number, title, eli, valid_from, valid_to) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [node_row(node) for node in graph.get("nodes") or []],
    )
    conn.executemany(
        "INSERT INTO edges (id, type, from_id, to_id) VALUES (?, ?, ?, ?)",
        [edge_row(edge) for edge in graph.get("edges") or []],
    )
    conn.commit()
    return conn, round((time.perf_counter() - start) * 1000.0, 3)


def run_sql_queries(execute, queries: dict[str, Any], *, postgres: bool) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for spec in queries["queries"]:
        sql = spec["sql"]
        params = spec.get("params") or {}
        if postgres:
            sql = sql_for_postgres(sql)

        def _run(sql=sql, params=params):
            return execute(sql, params)

        rows, latency, raw_ms = time_call(_run)
        kind = spec.get("result_kind", "id_list")
        normalized = normalize_result(kind, rows)
        gold = spec.get("gold")
        out[spec["id"]] = {
            "query_latency_ms": latency,
            "raw_timings_ms": raw_ms,
            "result": normalized,
            "parity_ok": True if gold is None else normalized == gold,
            "gold": gold,
        }
    return out


def run_engine(graph: dict[str, Any], *, prefer: str = "auto") -> dict[str, Any]:
    queries = load_queries()
    if prefer in {"auto", "postgres"}:
        conn, error = connect_postgres()
        if conn is not None:
            try:
                load_ms = load_postgres(conn, graph)

                def execute(sql: str, params: dict[str, Any]):
                    with conn.cursor() as cur:
                        cur.execute(sql, params)
                        return cur.fetchall()

                query_out = run_sql_queries(execute, queries, postgres=True)
                version = None
                with conn.cursor() as cur:
                    cur.execute("SHOW server_version")
                    version = cur.fetchone()[0]
                return {
                    "engine": "postgres",
                    "status": "ok",
                    "server_version": version,
                    "dsn": postgres_dsn(),
                    "load_time_ms": load_ms,
                    "queries": query_out,
                    "parity_ok": all(item["parity_ok"] for item in query_out.values()),
                }
            finally:
                conn.close()
        if prefer == "postgres":
            return skip_payload("postgres", error or "postgres unavailable")

    conn, load_ms = load_sqlite(graph)

    def execute_sqlite(sql: str, params: dict[str, Any]):
        cur = conn.execute(sql, params)
        return cur.fetchall()

    try:
        query_out = run_sql_queries(execute_sqlite, queries, postgres=False)
        return {
            "engine": "sqlite",
            "status": "ok",
            "note": "SQLite recursive-CTE smoke stand-in for PostgreSQL",
            "load_time_ms": load_ms,
            "queries": query_out,
            "parity_ok": all(item["parity_ok"] for item in query_out.values()),
        }
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    parser.add_argument(
        "--engine",
        choices=("auto", "postgres", "sqlite"),
        default="auto",
    )
    args = parser.parse_args(argv)
    graph = load_graph(args.graph)
    result = run_engine(graph, prefer=args.engine)
    import json

    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    if result.get("status") != "ok":
        return 2
    return 0 if result.get("parity_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
