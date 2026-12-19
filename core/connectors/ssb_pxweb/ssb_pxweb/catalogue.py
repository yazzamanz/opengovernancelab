"""SSB's own list of tables in Statistikkbanken, and the variables of the tables asked for (issue #15).

``tables`` reads the whole list: one ``ssb_table`` record per table with its title, period, variable names and
the subject paths SSB files it under. ``variables`` reads the metadata of named tables: one ``ssb_table_variable``
record per variable, with its value codes.

Value codes are read only for the tables that are named. Asking for the metadata of every table is thousands of
requests, and nothing here needs it.
"""

from __future__ import annotations

from typing import Any, Callable

from public_services.http import SourceError, get_json

from .pxweb import BASE, codes, labels, metadata_url

Get = Callable[[str], Any]
PAGE_SIZE = 1000
DEFAULT_TABLES = ("14746", "07459", "12367", "11642", "12209", "11805")


def tables_url(page: int, lang: str = "no", page_size: int = PAGE_SIZE) -> str:
    return f"{BASE}/tables?lang={lang}&pageSize={page_size}&pageNumber={page}"


def table_record(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": f"ssb:table:{row['id']}", "type": "ssb_table", "table": row["id"], "label": row.get("label"),
        "updated": row.get("updated"), "first_period": row.get("firstPeriod"), "last_period": row.get("lastPeriod"),
        "time_unit": row.get("timeUnit"), "category": row.get("category"), "subject_code": row.get("subjectCode"),
        "variable_names": list(row.get("variableNames") or []),
        "paths": [[{"id": step.get("id"), "label": step.get("label")} for step in path] for path in row.get("paths") or []],
        "link": f"https://www.ssb.no/statbank/table/{row['id']}",
    }


def tables(get: Get = get_json) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Every table SSB lists, and what SSB itself says the count is."""
    rows: list[dict[str, Any]] = []
    stated, pages, page = None, None, 1
    while pages is None or page <= pages:
        answer = get(tables_url(page))
        if not isinstance(answer, dict) or not isinstance(answer.get("tables"), list) or not isinstance(answer.get("page"), dict):
            raise SourceError("SSB's list of tables did not answer with tables and a page")
        stated, pages = answer["page"].get("totalElements"), answer["page"].get("totalPages") or 1
        rows += answer["tables"]
        page += 1
    records = sorted((table_record(row) for row in rows if row.get("id")), key=lambda r: r["table"])
    return records, {"tables_stated_by_the_source": stated, "pages_read": page - 1, "rows_without_an_id": sum(not row.get("id") for row in rows)}


def variables(table: str, get: Get = get_json) -> list[dict[str, Any]]:
    """One record per variable of one table, in the order the table lays them out."""
    dataset = get(metadata_url(table))
    if not isinstance(dataset, dict) or not str(dataset.get("label", "")).startswith(f"{table}:"):
        raise SourceError(f"SSB table {table}: the metadata is for another table or is not readable")
    roles = dataset.get("role") or {}
    out = []
    for position, name in enumerate(dataset.get("id") or []):
        value_codes, value_labels = codes(dataset, name), labels(dataset, name)
        out.append({
            "id": f"ssb:table:{table}:{name}", "type": "ssb_table_variable", "table": table, "table_label": dataset.get("label"),
            "table_updated": dataset.get("updated"), "variable": name, "position": position,
            "label": dataset["dimension"][name].get("label"),
            "role": next((role for role, names in roles.items() if name in (names or [])), None),
            "values": len(value_codes), "value_codes": value_codes, "value_labels": {code: value_labels.get(code) for code in value_codes},
        })
    return out
