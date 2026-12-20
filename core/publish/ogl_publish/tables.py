"""What a table in a build is: its columns, its key, and how its rows are written.

One description of a table is used three times: to check rows when the build writes them, to create the table
in the serving database, and to describe the field in the API document. Adding a layer or a value case is
adding tables here and a step that fills them; nothing else in the build, the store or the API needs to know.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

TYPES = {"text": str, "integer": int, "real": (int, float), "boolean": bool, "json": (dict, list)}


class TableError(ValueError):
    """A row does not fit its table. The build stops; nothing is published."""


@dataclass(frozen=True)
class Column:
    name: str
    type: str = "text"
    nullable: bool = True
    description: str = ""

    def __post_init__(self) -> None:
        if self.type not in TYPES:
            raise TableError(f"column {self.name!r}: unknown type {self.type!r}")


@dataclass(frozen=True)
class Table:
    name: str
    description: str
    columns: tuple[Column, ...]
    key: tuple[str, ...]
    indexes: tuple[tuple[str, ...], ...] = ()
    search: tuple[str, ...] = ()  # columns that word search reads
    sources: tuple[str, ...] = field(default=())  # names of the build inputs the rows come from

    def __post_init__(self) -> None:
        names = [c.name for c in self.columns]
        if len(names) != len(set(names)):
            raise TableError(f"table {self.name!r}: a column is named twice")
        for group in (self.key, *self.indexes, self.search):
            for name in group:
                if name not in names:
                    raise TableError(f"table {self.name!r}: {name!r} is not a column")
        if not self.key:
            raise TableError(f"table {self.name!r}: a table needs a key")

    def column(self, name: str) -> Column:
        return next(c for c in self.columns if c.name == name)

    def check(self, row: Mapping[str, Any]) -> dict[str, Any]:
        """The row with every column present, or a TableError that says what is wrong."""
        unknown = set(row) - {c.name for c in self.columns}
        if unknown:
            raise TableError(f"table {self.name!r}: row has fields that are not columns: {sorted(unknown)}")
        out: dict[str, Any] = {}
        for column in self.columns:
            value = row.get(column.name)
            if value is None:
                if not column.nullable:
                    raise TableError(f"table {self.name!r}: {column.name!r} is missing in row {dict(row)!r:.200}")
            elif not isinstance(value, TYPES[column.type]) or (column.type in ("integer", "real") and isinstance(value, bool)):
                raise TableError(f"table {self.name!r}: {column.name!r} is {type(value).__name__}, expected {column.type}")
            out[column.name] = value
        return out


def write_table(table: Table, rows: Iterable[Mapping[str, Any]], folder: Path) -> dict[str, Any]:
    """Write the rows as JSON Lines in key order. The same rows give the same bytes, in whatever order they come."""
    checked = [table.check(row) for row in rows]
    checked.sort(key=lambda row: tuple("" if row[k] is None else str(row[k]) for k in table.key))
    seen: set[tuple[Any, ...]] = set()
    for row in checked:
        key = tuple(row[k] for k in table.key)
        if key in seen:
            raise TableError(f"table {table.name!r}: two rows have the key {key!r}")
        seen.add(key)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{table.name}.jsonl"
    digest = hashlib.sha256()
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in checked:
            line = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
            handle.write(line)
            digest.update(line.encode("utf-8"))
    return {"table": table.name, "file": f"tables/{path.name}", "rows": len(checked), "sha256": digest.hexdigest()}


def read_table(folder: Path, name: str) -> Iterable[dict[str, Any]]:
    with (folder / f"{name}.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)
