#!/usr/bin/env python3
"""Load the gold graph into Apache AGE and run openCypher equivalents.

Requires PostgreSQL with the AGE extension. Docker image example:
  docker run --name ogl-age -e POSTGRES_PASSWORD=ogl -p 5433:5432 -d apache/age:release_PG17_1.7.0
Then: DATABASE_URL=postgresql://postgres:ogl@localhost:5433/postgres
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (  # noqa: E402
    DEFAULT_GRAPH,
    bind_template,
    load_graph,
    load_queries,
    normalize_result,
    skip_payload,
    time_call,
)

GRAPH_NAME = "ogl_bench"
LABELS = {
    "law": "Law",
    "forskrift": "Forskrift",
    "chapter": "Chapter",
    "section": "Section",
    "paragraph": "Paragraph",
    "outside_text": "OutsideText",
    "condition": "Condition",
    "reference": "Reference",
}


def postgres_dsn() -> str:
    # Prefer a dedicated AGE DSN so corpus runs can keep PostgreSQL 17 and AGE
    # on different ports (e.g. postgres:17 on 5435, apache/age on 5434).
    return (
        os.environ.get("BENCH_AGE_DSN")
        or os.environ.get("DATABASE_URL")
        or os.environ.get("BENCH_PG_DSN", "dbname=ogl_bench")
    )


def try_connect():
    try:
        import psycopg
    except ImportError:
        try:
            import psycopg2 as psycopg  # type: ignore
        except ImportError:
            return None, "psycopg/psycopg2 not installed"
    try:
        conn = psycopg.connect(postgres_dsn())
        conn.autocommit = True
        return conn, None
    except Exception as exc:  # noqa: BLE001
        return None, f"postgres connect failed: {exc}"


def _cypher_str(value: Any) -> str:
    if value is None:
        return "null"
    text = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{text}'"


def _age_setup(conn) -> None:
    with conn.cursor() as cur:
        cur.execute("LOAD 'age'")
        cur.execute('SET search_path = ag_catalog, "$user", public')
        cur.execute("CREATE EXTENSION IF NOT EXISTS age")


def _drop_graph(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM ag_catalog.ag_graph WHERE name = %s",
            (GRAPH_NAME,),
        )
        if cur.fetchone():
            cur.execute(f"SELECT drop_graph('{GRAPH_NAME}', true)")


def _exec_cypher(conn, query: str, columns: str = "v agtype") -> list[tuple]:
    sql = f"SELECT * FROM cypher('{GRAPH_NAME}', $$ {query} $$) AS ({columns})"
    with conn.cursor() as cur:
        cur.execute(sql)
        try:
            return cur.fetchall()
        except Exception:
            return []


def _cypher_map(props: dict[str, Any]) -> str:
    parts = [f"{key}: {_cypher_str(value)}" for key, value in props.items() if value is not None]
    return "{" + ", ".join(parts) + "}"


def load_age(conn, graph: dict[str, Any]) -> float:
    """Bulk-load vertices and edges through AGE label tables.

    Cypher UNWIND+MATCH CREATE does not finish the ~620k-node corpus in
    reasonable time; the label tables are the reproducible load path.
    """
    import json
    import time

    start = time.perf_counter()
    _age_setup(conn)
    _drop_graph(conn)
    with conn.cursor() as cur:
        cur.execute(f"SELECT create_graph('{GRAPH_NAME}')")

    labels = sorted({LABELS.get(str(n.get("type")), "Unknown") for n in graph.get("nodes") or []})
    rels = sorted({str(e["type"]) for e in graph.get("edges") or []})
    with conn.cursor() as cur:
        for label in labels:
            cur.execute("SELECT create_vlabel(%s, %s)", (GRAPH_NAME, label))
        for rel in rels:
            cur.execute("SELECT create_elabel(%s, %s)", (GRAPH_NAME, rel))

        by_label: dict[str, list[tuple[str]]] = {label: [] for label in labels}
        for node in graph.get("nodes") or []:
            label = LABELS.get(str(node.get("type")), "Unknown")
            law_id = node.get("law_id")
            if law_id in (None, "") and node.get("type") in {"law", "forskrift"}:
                law_id = node["id"]
            props = {"id": node["id"]}
            if law_id:
                props["law_id"] = law_id
            if node.get("number") is not None:
                props["number"] = node["number"]
            by_label[label].append((json.dumps(props, ensure_ascii=False),))
        # Batch inserts — a single executemany of ~500k Paragraph rows can stall
        # for tens of minutes on apache/age; page through in chunks.
        page = int(os.environ.get("BENCH_AGE_PAGE", "5000"))
        for label, rows in by_label.items():
            for offset in range(0, len(rows), page):
                cur.executemany(
                    f'INSERT INTO {GRAPH_NAME}."{label}" (properties) VALUES (%s::agtype)',
                    rows[offset : offset + page],
                )

        gid_by_id: dict[str, Any] = {}
        for label in labels:
            cur.execute(f'SELECT id, properties FROM {GRAPH_NAME}."{label}"')
            for gid, props in cur.fetchall():
                payload = props
                if isinstance(payload, str):
                    payload = json.loads(payload)
                elif not isinstance(payload, dict):
                    payload = json.loads(str(payload))
                node_id = payload.get("id")
                if isinstance(node_id, str):
                    gid_by_id[node_id] = gid

        by_rel: dict[str, list[tuple[Any, Any]]] = {rel: [] for rel in rels}
        for edge in graph.get("edges") or []:
            src = gid_by_id.get(str(edge["from"]))
            dst = gid_by_id.get(str(edge["to"]))
            if src is None or dst is None:
                continue
            by_rel[str(edge["type"])].append((src, dst))
        page = int(os.environ.get("BENCH_AGE_PAGE", "5000"))
        for rel, rows in by_rel.items():
            for offset in range(0, len(rows), page):
                cur.executemany(
                    f'INSERT INTO {GRAPH_NAME}."{rel}" (start_id, end_id, properties) '
                    f"VALUES (%s, %s, '{{}}'::agtype)",
                    rows[offset : offset + page],
                )
    return round((time.perf_counter() - start) * 1000.0, 3)


def run_engine(graph: dict[str, Any]) -> dict[str, Any]:
    conn, error = try_connect()
    if conn is None:
        return skip_payload("age", error or "postgres unavailable")
    try:
        try:
            _age_setup(conn)
        except Exception as exc:  # noqa: BLE001
            return skip_payload(
                "age",
                "Apache AGE extension not available "
                f"({exc}). Docker: apache/age:release_PG17_1.7.0 (see README.md).",
            )
        load_ms = load_age(conn, graph)
        queries = load_queries()
        out: dict[str, Any] = {}
        for spec in queries["queries"]:
            cypher = bind_template(spec["cypher"], spec.get("params") or {})
            kind = spec.get("result_kind", "id_list")
            columns = "section_id agtype, fan_in agtype" if kind == "fan_in" else "id agtype"

            def _run(cypher=cypher, columns=columns):
                return _exec_cypher(conn, cypher, columns=columns)

            rows, latency, raw_ms = time_call(_run)
            if kind == "fan_in":
                mapped = [
                    {"section_id": row[0], "fan_in": int(str(row[1]).strip('"'))}
                    for row in rows
                ]
                normalized = normalize_result(kind, mapped)
            else:
                normalized = normalize_result(kind, rows)
            gold = spec.get("gold")
            out[spec["id"]] = {
                "query_latency_ms": latency,
                "raw_timings_ms": raw_ms,
                "result": normalized,
                "parity_ok": True if gold is None else normalized == gold,
                "gold": gold,
            }
        return {
            "engine": "age",
            "status": "ok",
            "dsn": postgres_dsn(),
            "graph": GRAPH_NAME,
            "load_time_ms": load_ms,
            "queries": out,
            "parity_ok": all(item["parity_ok"] for item in out.values()),
        }
    finally:
        conn.close()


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
