"""What the API and the plain files say of an EU act beside its number (issue #577): read from the tables of ``steps.eutexts``.

Each function also answers for a build without those tables: the names are then null and nothing else changes. The page's reader
(site/portal/reader.js) has the same two rules, ``base`` and ``shard``, and a test holds the two together.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

SHARDS = 200
SUBJECT = 160  # characters of the subject in a list; an act's own page has all of it
NAMES = ("designation_no", "short_name", "subject", "eea_status", "in_force_in_eu")
LIST = ("act", "documents", "mentions", "documents_that_carry_it_out", *NAMES, "adopted", "documents_with_kommune_duties")
TEXT = ("part", "number", "heading", "title", "text", "withheld")


def base(act: str) -> str:
    """The act a link names, without the * Lovdata puts at the end of some, and without the number of a corrigendum."""
    return re.sub(r"r\(\d+\)$", "", act.rstrip("*").lower())


def shard(act: str) -> str:
    """Which file of ``data/eu_text`` holds an act."""
    value = 0
    for sign in base(act):
        value = (value * 31 + ord(sign)) % 1000003
    return f"{value % SHARDS:03d}"


def _has(db: sqlite3.Connection, table: str) -> bool:
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone())


def has_texts(db: sqlite3.Connection) -> bool:
    return _has(db, "eu_act")


def tables(db: sqlite3.Connection) -> tuple[str, ...]:
    """The tables a name and a status come from; none in a build without the EU's texts."""
    return tuple(t for t in ("eu_act", "eu_act_eea_decision") if _has(db, t))


def _cut(text: str | None) -> str | None:
    return text if text is None or len(text) <= SUBJECT else text[:SUBJECT].rsplit(" ", 1)[0].rstrip(" ,;:") + " …"


def _true(value: Any) -> bool | None:
    return None if value is None else bool(value)


def names(db: sqlite3.Connection, acts: Iterable[str]) -> dict[str, dict[str, Any]]:
    """What a list says of each act, by the act as the link writes it. An act with no record has null in every field."""
    asked = {act: base(act) for act in acts}
    known: dict[str, dict[str, Any]] = {}
    if asked and has_texts(db):
        wanted = sorted(set(asked.values()))
        for start in range(0, len(wanted), 500):
            part = wanted[start:start + 500]
            for row in db.execute(f'SELECT act, adopted, {", ".join(NAMES)} FROM "eu_act" WHERE act IN ({", ".join("?" * len(part))})', part):
                known[row["act"]] = {**{k: row[k] for k in (*NAMES, "adopted")}, "subject": _cut(row["subject"]), "in_force_in_eu": _true(row["in_force_in_eu"])}
    none = dict.fromkeys((*NAMES, "adopted"))
    return {act: known.get(number, none) for act, number in asked.items()}


def parts(db: sqlite3.Connection, column: str, key: str) -> dict[str | None, dict[str, list[str]]]:
    """The parts of an act the links in one section or document point to, in the order they are first named: by section, then by act."""
    found: dict[str | None, dict[str, list[str]]] = defaultdict(dict)
    for row in db.execute(f'SELECT section_id, act, part FROM "eu_act_mention" WHERE {column} = ? AND part IS NOT NULL GROUP BY section_id, act, part ORDER BY MIN(ordinal)', (key,)):
        found[row["section_id"]].setdefault(row["act"], []).append(row["part"])
    return found


def parts_of_document(db: sqlite3.Connection, document: str) -> dict[str, list[str]]:
    """The same for a document as a whole, wherever in it the links stand."""
    whole: dict[str, list[str]] = {}
    for row in db.execute('SELECT act, part FROM "eu_act_mention" WHERE document_id = ? AND part IS NOT NULL GROUP BY act, part ORDER BY MIN(ordinal)', (document,)):
        whole.setdefault(row["act"], []).append(row["part"])
    return whole


def with_names(db: sqlite3.Connection, rows: list[dict[str, Any]], of_act: Mapping[str, list[str]]) -> list[dict[str, Any]]:
    """The rows of a section or a document, with the name and status of each act and the parts its links point to."""
    named = names(db, (r["act"] for r in rows))
    return [{**r, **{k: named[r["act"]][k] for k in NAMES}, "parts": list(of_act.get(r["act"], ()))} for r in rows]


def list_rows(db: sqlite3.Connection, relation: str | None = None, after: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
    """Each EU act some document links, in the order of ``act``. ``relation`` keeps those at least one document carries out, or names."""
    duties = _has(db, "duty_candidate")
    sql = ("SELECT p.act, COUNT(*) AS documents, SUM(p.mentions) AS mentions, SUM(p.carries_out > 0) AS documents_that_carry_it_out, "
           + ("SUM(p.carries_out > 0 AND k.document_id IS NOT NULL)" if duties else "NULL") + ' AS documents_with_kommune_duties FROM "eu_act_document" AS p'
           + (' LEFT JOIN (SELECT DISTINCT document_id FROM "duty_candidate") AS k ON k.document_id = p.document_id' if duties else ""))
    args: list[Any] = []
    if after is not None:
        sql, args = sql + " WHERE p.act > ?", [after]
    sql += " GROUP BY p.act" + (f" HAVING SUM(p.{relation}) > 0" if relation in ("carries_out", "names") else "") + " ORDER BY p.act"
    if limit is not None:
        sql, args = sql + " LIMIT ?", [*args, limit]
    rows = [dict(r) for r in db.execute(sql, args)]
    named = names(db, (r["act"] for r in rows))
    return [{k: {**r, **named[r["act"]]}[k] for k in LIST} for r in rows]


def _forms(db: sqlite3.Connection) -> dict[str, dict[str, bool]]:
    """For each act, over every way its number is written: the documents that link it, and whether each says it carries it out."""
    found: dict[str, dict[str, bool]] = defaultdict(dict)
    for row in db.execute('SELECT act, document_id, carries_out FROM "eu_act_document"'):
        documents = found[base(row["act"])]
        documents[row["document_id"]] = documents.get(row["document_id"], False) or row["carries_out"] > 0
    return found


def _about(row: Mapping[str, Any], documents: Mapping[str, bool]) -> dict[str, Any]:
    carried = sum(documents.values())
    return {**dict(row), "annexes": json.loads(row["annexes"]), **{k: _true(row[k]) for k in ("in_force_in_eu", "eea_relevance", "text_read")},
            "carried_out_by": carried, "named_by": len(documents) - carried}


def decisions(db: sqlite3.Connection, act: str) -> list[dict[str, Any]]:
    """The decisions of the EEA Joint Committee that take the act in, oldest first."""
    if not _has(db, "eu_act_eea_decision"):
        return []
    return [dict(r, conditional=bool(r["conditional"]), original_agreement=bool(r["original_agreement"])) for r in db.execute('SELECT * FROM "eu_act_eea_decision" WHERE act = ? ORDER BY decided, decision_celex', (act,))]


def about(db: sqlite3.Connection, act: str) -> dict[str, Any] | None:
    """One act with the decisions that take it in and how many Norwegian documents link it; None when there is no record."""
    if not has_texts(db) or (row := db.execute('SELECT * FROM "eu_act" WHERE act = ?', (base(act),)).fetchone()) is None:
        return None
    documents: dict[str, bool] = {}
    # A number is written in few ways: as it is, with *, and with the number of a corrigendum. The index finds them all by how they begin.
    for r in db.execute('SELECT act, document_id, carries_out FROM "eu_act_document" WHERE act >= ? AND act < ?', (row["act"], row["act"] + "s")):
        if base(r["act"]) == row["act"]:
            documents[r["document_id"]] = documents.get(r["document_id"], False) or r["carries_out"] > 0
    return {**_about(row, documents), "decisions": decisions(db, row["act"])}


def shards(db: sqlite3.Connection, build: str) -> Iterable[tuple[str, dict[str, Any]]]:
    """Every act with its decisions and text, in ``SHARDS`` files, so that a page of one act fetches one of them."""
    linked, by_shard = _forms(db), defaultdict(list)
    for row in db.execute('SELECT * FROM "eu_act" ORDER BY act'):
        by_shard[shard(row["act"])].append(_about(row, linked[row["act"]]))
    for name in sorted(by_shard):
        yield name, {"build": build, "acts": {a["act"]: {
            "about": a, "decisions": decisions(db, a["act"]),
            "text": [[r[k] for k in TEXT] for r in db.execute(f'SELECT {", ".join(TEXT)} FROM "eu_act_text" WHERE act = ? ORDER BY ordinal', (a["act"],))]} for a in by_shard[name]}}
