"""Read tables from SSB Statistikkbanken (PxWebApi v2) as JSON-stat2."""

from __future__ import annotations

import re
from math import prod
from typing import Any, Callable, Iterator, Mapping, Sequence
from urllib.parse import urlencode

from public_services.http import SourceError, get_json

BASE = "https://data.ssb.no/api/pxwebapi/v2"
MAX_CELLS = 800_000  # the limit SSB states at /config on 2026-12-19

Get = Callable[[str], Any]


def ask(url: str) -> Any:
    """SSB's answer to one of this connector's own requests. They are the same each time, so a 400 is a passing fault at SSB and not in
    the request: it is asked once more (issue #547). An error names the table."""
    try:
        return get_json(url, once_more=frozenset({400}))
    except SourceError as error:
        table = re.search(r"/tables/(\d+)/", url)
        raise type(error)(f"SSB {'table ' + table[1] if table else 'Klass'}: {error}") from error


def data_url(table: str, selection: Mapping[str, Sequence[str] | str], lang: str = "no") -> str:
    """Address of a data extract. ``selection`` maps a variable to its value codes.

    A value may be a list of codes or one pattern such as ``*`` or ``????``. A
    variable that is left out is summed over by SSB when the table allows it.
    """
    query = [("lang", lang), ("outputFormat", "json-stat2")]
    for variable, codes in selection.items():
        text = codes if isinstance(codes, str) else ",".join(codes)
        query.append((f"valueCodes[{variable}]", text))
    return f"{BASE}/tables/{table}/data?{urlencode(query)}"


def metadata_url(table: str, lang: str = "no") -> str:
    return f"{BASE}/tables/{table}/metadata?{urlencode([('lang', lang), ('outputFormat', 'json-stat2')])}"


def fetch(table: str, selection: Mapping[str, Sequence[str] | str], get: Get = get_json) -> dict:
    dataset = get(data_url(table, selection))
    check(dataset, table)
    return dataset


def check(dataset: Any, table: str) -> None:
    """Refuse an answer that is not a complete JSON-stat2 dataset for ``table``."""
    if not isinstance(dataset, dict) or dataset.get("class") != "dataset":
        raise SourceError(f"SSB table {table}: the answer is not a JSON-stat dataset")
    if not str(dataset.get("label", "")).startswith(f"{table}:"):
        raise SourceError(f"SSB table {table}: the answer is for another table ({dataset.get('label')!r})")
    ids, sizes, values = dataset.get("id"), dataset.get("size"), dataset.get("value")
    if not isinstance(ids, list) or not isinstance(sizes, list) or len(ids) != len(sizes):
        raise SourceError(f"SSB table {table}: 'id' and 'size' do not match")
    if not isinstance(values, list):
        raise SourceError(f"SSB table {table}: 'value' is not a list")
    if len(values) != prod(sizes):
        raise SourceError(f"SSB table {table}: {len(values)} values for {prod(sizes)} cells")
    for name, size in zip(ids, sizes):
        if len(codes(dataset, name)) != size:
            raise SourceError(f"SSB table {table}: variable {name} has the wrong number of codes")


def codes(dataset: Mapping[str, Any], variable: str) -> list[str]:
    """The value codes of one variable, in the order the values are laid out."""
    index = dataset["dimension"][variable]["category"]["index"]
    if isinstance(index, list):
        return [str(code) for code in index]
    return [code for code, _ in sorted(index.items(), key=lambda item: item[1])]


def labels(dataset: Mapping[str, Any], variable: str) -> dict[str, str]:
    return dict(dataset["dimension"][variable]["category"].get("label") or {})


def cells(dataset: Mapping[str, Any]) -> Iterator[tuple[tuple[str, ...], Any]]:
    """Every cell as (codes in the order of ``dataset['id']``, value). The last variable varies fastest."""
    axes = [codes(dataset, name) for name in dataset["id"]]
    values = dataset["value"]
    position = [0] * len(axes)
    for value in values:
        yield tuple(axis[i] for axis, i in zip(axes, position)), value
        for d in range(len(axes) - 1, -1, -1):
            position[d] += 1
            if position[d] < len(axes[d]):
                break
            position[d] = 0


def statuses(dataset: Mapping[str, Any]) -> dict[int, str]:
    """SSB's marks for cells without a figure (``.`` not possible, ``..`` not available, ``:`` withheld), by cell position."""
    status = dataset.get("status") or {}
    if isinstance(status, list):
        return {i: mark for i, mark in enumerate(status) if mark}
    return {int(i): mark for i, mark in status.items()}
