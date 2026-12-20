"""One build loaded into one database file that is only read.

The file is SQLite. It is made once from a build's tables, never written again, and named by the build's id.
Serving a new build is putting a new file beside the old one and moving the pointer; going back is moving it
back. Any number of API processes can read the same file, and a file can be copied to as many machines as the
load needs. The tables and the queries are plain SQL, so a loader into PostgreSQL can replace this module
without a change to the steps or the API routes (ADR 0002).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .tables import read_table

SQL_TYPES = {"text": "TEXT", "integer": "INTEGER", "real": "REAL", "boolean": "INTEGER", "json": "TEXT"}
BATCH = 5000


def _name(name: str) -> str:
    if not name.replace("_", "").isalnum():
        raise ValueError(f"not a table or column name: {name!r}")
    return f'"{name}"'


def load(build_dir: Path, out_dir: Path) -> Path:
    """Make ``<build id>.sqlite`` from a build that passed. Returns the path; an existing file for the build is kept."""
    manifest = json.loads((build_dir / "build.json").read_text("utf-8"))
    if not manifest["passed"]:
        raise ValueError(f"build {manifest['build_id']} did not pass its checks and is not loaded")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{manifest['build_id']}.sqlite"
    if target.exists():
        return target
    scratch = out_dir / f".{manifest['build_id']}.sqlite.writing"
    scratch.unlink(missing_ok=True)
    db = sqlite3.connect(scratch)
    try:
        db.execute("PRAGMA journal_mode=OFF")
        db.execute("PRAGMA synchronous=OFF")
        db.execute("CREATE TABLE build (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.executemany("INSERT INTO build VALUES (?, ?)", [("manifest", json.dumps(manifest, ensure_ascii=False, sort_keys=True))])
        for table in manifest["tables"]:
            columns = table["columns"]
            names = [c["name"] for c in columns]
            defs = ", ".join(f"{_name(c['name'])} {SQL_TYPES[c['type']]}{'' if c['nullable'] else ' NOT NULL'}" for c in columns)
            key = ", ".join(_name(k) for k in table["key"])
            db.execute(f"CREATE TABLE {_name(table['table'])} ({defs}, PRIMARY KEY ({key})) WITHOUT ROWID" if not table["search"]
                       else f"CREATE TABLE {_name(table['table'])} ({defs}, PRIMARY KEY ({key}))")
            json_columns = {c["name"] for c in columns if c["type"] == "json"}
            insert = f"INSERT INTO {_name(table['table'])} VALUES ({', '.join('?' for _ in names)})"
            batch: list[tuple[Any, ...]] = []
            count = 0
            for row in read_table(build_dir / "tables", table["table"]):
                batch.append(tuple(json.dumps(row[n], ensure_ascii=False, sort_keys=True) if n in json_columns and row[n] is not None
                                   else row[n] for n in names))
                if len(batch) >= BATCH:
                    db.executemany(insert, batch)
                    count += len(batch)
                    batch.clear()
            db.executemany(insert, batch)
            count += len(batch)
            if count != table["rows"]:
                raise ValueError(f"table {table['table']}: the manifest says {table['rows']} rows and the file has {count}")
            for number, index in enumerate(table["indexes"]):
                db.execute(f"CREATE INDEX {_name(table['table'] + '_ix' + str(number))} ON {_name(table['table'])} ({', '.join(_name(c) for c in index)})")
            if table["search"]:
                fts = _name(table["table"] + "_fts")
                fields = ", ".join(_name(c) for c in table["search"])
                # unicode61 keeps æ, ø and å as letters of their own; no stemming, so a word is found as written
                # or by its beginning ("barnehage*").
                db.execute(f"CREATE VIRTUAL TABLE {fts} USING fts5({fields}, content={_name(table['table'])}, "
                           "tokenize=\"unicode61 remove_diacritics 0\")")
                db.execute(f"INSERT INTO {fts} (rowid, {fields}) SELECT rowid, {fields} FROM {_name(table['table'])}")
        db.commit()
        db.execute("PRAGMA optimize")
    finally:
        db.close()
    scratch.replace(target)
    target.chmod(0o444)
    return target


def open_readonly(path: Path) -> sqlite3.Connection:
    """A connection for the thread that opens it. A connection is not shared between threads."""
    db = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    return db


def manifest_of(db: sqlite3.Connection) -> dict[str, Any]:
    return json.loads(db.execute("SELECT value FROM build WHERE key = 'manifest'").fetchone()[0])
