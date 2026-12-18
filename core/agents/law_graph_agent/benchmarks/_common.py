"""Shared helpers for the Phase 1B graph-store benchmark."""

from __future__ import annotations

import json
import os
import re
import statistics
import time
from pathlib import Path
from typing import Any, Callable, Iterable

BENCH_DIR = Path(__file__).resolve().parent
AGENT_DIR = BENCH_DIR.parent
QUERIES_PATH = BENCH_DIR / "queries.json"
DEFAULT_GRAPH = BENCH_DIR / "fixtures" / "gold_graph.json"
RESULTS_PATH = BENCH_DIR / "results" / "benchmark_results.json"
LOAD_SQL_PATH = BENCH_DIR / "load_postgres.sql"

_NAMED_PARAM = re.compile(r":([A-Za-z_][A-Za-z0-9_]*)")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_queries() -> dict[str, Any]:
    override = os.environ.get("BENCH_QUERIES")
    return load_json(Path(override) if override else QUERIES_PATH)


def load_graph(path: Path | None = None) -> dict[str, Any]:
    return load_json(path or DEFAULT_GRAPH)


def graph_path_from_env() -> Path:
    raw = os.environ.get("BENCH_GRAPH")
    return Path(raw) if raw else DEFAULT_GRAPH


def median_ms(samples: list[float]) -> float:
    if not samples:
        return 0.0
    return round(statistics.median(samples) * 1000.0, 3)


def time_call(
    fn: Callable[[], Any],
    *,
    repeats: int | None = None,
    warmup: int | None = None,
) -> tuple[Any, float, list[float]]:
    """Return ``(result, median_ms, raw_sample_ms)``.

    Warmup/repeat counts come from ``BENCH_WARMUP`` / ``BENCH_REPEATS`` when
    the kwargs are left unset (defaults: 1 warmup, 7 repeats).
    """
    if warmup is None:
        warmup = int(os.environ.get("BENCH_WARMUP", "1"))
    if repeats is None:
        repeats = int(os.environ.get("BENCH_REPEATS", "7"))
    result = None
    for _ in range(max(warmup, 0)):
        result = fn()
    samples: list[float] = []
    for _ in range(max(repeats, 1)):
        start = time.perf_counter()
        result = fn()
        samples.append(time.perf_counter() - start)
    raw_ms = [round(s * 1000.0, 3) for s in samples]
    return result, median_ms(samples), raw_ms


def sql_for_postgres(sql: str) -> str:
    return _NAMED_PARAM.sub(r"%(\1)s", sql)


def bind_template(template: str, params: dict[str, Any]) -> str:
    out = template
    for key, value in params.items():
        out = out.replace("{{" + key + "}}", str(value))
    return out


def normalize_id_list(rows: Iterable[Any]) -> list[str]:
    ids: list[str] = []
    for row in rows:
        if isinstance(row, dict):
            value = row.get("id") or row.get("fid") or next(iter(row.values()))
        elif isinstance(row, (list, tuple)):
            value = row[0]
        else:
            value = row
        ids.append(_strip_agtype(value))
    return sorted(set(ids))


def normalize_fan_in(rows: Iterable[Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        if isinstance(row, dict):
            section_id = _strip_agtype(row.get("section_id") or row.get("sid"))
            fan_in = int(row.get("fan_in"))
        else:
            section_id = _strip_agtype(row[0])
            fan_in = int(row[1])
        out.append({"section_id": section_id, "fan_in": fan_in})
    out.sort(key=lambda item: item["section_id"])
    return out


def normalize_result(kind: str, rows: Iterable[Any]) -> Any:
    if kind == "fan_in":
        return normalize_fan_in(rows)
    return normalize_id_list(rows)


def results_match(expected: Any, actual: Any) -> bool:
    return expected == actual


def _strip_agtype(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.startswith('"') and text.endswith('"'):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text[1:-1]
    return text


def node_row(node: dict[str, Any]) -> tuple[Any, ...]:
    node_id = str(node["id"])
    node_type = str(node.get("type") or "")
    law_id = node.get("law_id")
    if law_id in (None, "") and node_type in {"law", "forskrift"}:
        law_id = node_id
    return (
        node_id,
        node_type,
        law_id,
        node.get("number"),
        node.get("title"),
        node.get("eli"),
        node.get("valid_from"),
        node.get("valid_to"),
    )


def edge_row(edge: dict[str, Any]) -> tuple[Any, ...]:
    return (
        str(edge.get("id") or f"{edge['type']}:{edge['from']}:{edge['to']}"),
        str(edge["type"]),
        str(edge["from"]),
        str(edge["to"]),
    )


def skip_payload(engine: str, reason: str) -> dict[str, Any]:
    return {
        "engine": engine,
        "status": "skipped",
        "reason": reason,
        "load_time_ms": None,
        "queries": {},
        "parity_ok": None,
    }
