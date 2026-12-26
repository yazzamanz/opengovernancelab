"""The whole build in four layers, one side per ministry: what the pyramid in Utforsk draws (issue #497).

Laws are at the top, then regulations, then what the state has published to guide the reader, then services and forms. A
law or a regulation stands with the ministry or ministries Lovdata's header names. Guidance, services and forms name no
ministry of law: each stands with the ministry of the documents it names most, which is worked out here and said so. Guidance
that is known by its title only stands with the ministry that published it, or that the publisher belongs to in the state budget.
Every link is one the build holds. Nothing is scored or ranked.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from collections.abc import Mapping
from typing import Any

from . import groups, ministry, perspectives, statebudget

LAYERS = ("law", "forskrift", "guidance", "service", "form")


def _has(db: sqlite3.Connection, table: str) -> bool:
    return db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone() is not None


def tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("document", "reference", "section", "outside_text", *(t for t in ("document_change", "rundskriv_comment", "circular_requirement", "published_guidance", "service_type", "service_type_basis", "form", "form_link", "ministry_budget", statebudget.TABLE) if _has(db, t)), *groups.tables(lambda t: _has(db, t)), *perspectives.tables(lambda t: _has(db, t)))


def _budget(db: sqlite3.Connection, ministries: list[str]) -> dict[str, Any] | None:
    """What Stortinget granted each ministry for the newest year and the one before it, in the order of ``ministries``, where the income comes from and who gets the money first: the same total as on the ministry's own page. None when the
    build has no budget; a ministry with no total of its own (Statsministerens kontor and Stortinget) has None."""
    held = {m: budget for m, rows in _by_ministry(db).items() if (budget := ministry.budget_of(rows))}
    if not held:
        return None
    first, whole = next(iter(held.values())), statebudget.of(ministry.rows_of(db)(statebudget.TABLE)) or {}
    return {"year": first["year"], "year_before": first["year_before"], "amounts": [held[m]["now"] if m in held else None for m in ministries], "amounts_before": [held[m]["before"] if m in held else None for m in ministries],
            "income": whole.get("income", []), "receivers": whole.get("receivers", []), "receivers_by": whole.get("receivers_by"), "balance": whole.get("balance", [])}


def _by_ministry(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = {}
    for r in (ministry.rows_of(db)("ministry_budget") or ()):
        found.setdefault(r["ministry"], []).append(r)
    return found


def _json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _address(url: str | None) -> str | None:
    """What two addresses to one document have in common: at regjeringen.no the id, elsewhere the address itself."""
    if not url:
        return None
    found = re.search(r"/(id\d+)(?:[/?#]|$)", url) if "regjeringen.no/" in url else None
    return found[1] if found else re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


def _guidance(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """Each published document once, with how many times it is tied to each law or regulation."""
    found: dict[str, dict[str, Any]] = {}

    def tie(key: str, document_id: str, times: int, **node: Any) -> None:
        held = found.setdefault(key, {"node": node, "names": Counter()})
        held["names"][document_id] += times
        held["node"].update({mark: True for mark in ("tied_by_program", "unreviewed") if node.get(mark)})  # one unread tie marks the document

    if _has(db, "rundskriv_comment"):
        for r in db.execute('SELECT issuer, rundskriv, document_id, COUNT(*) AS times, MIN(rundskriv_title) AS title, MIN(document_url) AS front, MIN(page_url) AS page, MIN(document_kind) AS kind, '
                            'MAX(link_basis = \'cited_in_text\') AS by_program, MAX(review_status = \'unreviewed\') AS unreviewed '
                            'FROM "rundskriv_comment" GROUP BY issuer, rundskriv, document_id ORDER BY issuer, rundskriv, document_id'):
            tie(f"guidance:{r['issuer']}:{r['rundskriv']}", r["document_id"], r["times"], t="guidance", name=r["title"] or r["rundskriv"], url=r["front"] or r["page"], kind=r["kind"], issuer=r["issuer"],
                tied_by_program=bool(r["by_program"]) or None, unreviewed=bool(r["unreviewed"]) or None)
    if _has(db, "circular_requirement"):
        for r in db.execute('SELECT issuer, circular_id, circular_title, circular_kind, publisher_url, section_document_id, COUNT(*) AS times, MIN(generated_by) AS generated_by, MIN(checked_by) AS checked_by, '
                            'MAX(read_on) AS read_on, MAX(review_status = \'unreviewed\') AS unreviewed FROM "circular_requirement" '
                            "GROUP BY circular_id, section_document_id ORDER BY circular_id, section_document_id"):
            key = f"guidance:{r['issuer']}:{r['publisher_url'].rstrip('/').rsplit('/', 1)[-1]}"
            if key in found:  # the directorate's own comments to the same law are there already
                continue
            tie(f"guidance:{r['issuer']}:{r['circular_id']}", r["section_document_id"], r["times"], t="guidance", name=r["circular_title"], url=r["publisher_url"], kind=r["circular_kind"],
                issuer=r["issuer"], tied_by_ai=True, unreviewed=bool(r["unreviewed"]), generated_by=_json(r["generated_by"]), checked_by=_json(r["checked_by"]), read_on=r["read_on"])
    if _has(db, "published_guidance"):
        # Known by title and address only. A document that is there already, with the sections it names, is not drawn twice.
        there = {_address(g["node"]["url"]) for g in found.values()} | {(g["node"]["issuer"], g["node"]["name"].casefold()) for g in found.values()}
        for r in db.execute('SELECT * FROM "published_guidance" ORDER BY id'):
            issuers, names = _json(r["issuers"]), [*_json(r["laws"]), *_json(r["regulations"])]
            if {_address(r["url"]), _address(r["publisher_url"]) or "", *((i, r["title"].casefold()) for i in issuers)} & there:
                continue
            found[f"guidance:{r['id']}"] = {"names": Counter(names), "ministries": _json(r["ministries"]), "node": {
                "t": "guidance", "name": r["title"], "url": r["url"], "kind": r["kind"], "issuer": ", ".join(issuers), "published": r["published"], "listed_in": r["listed_in"], "placed_by": r["placed_by"],
                "tied_by_program": True if names else None, "named_in": _json(r["named_in"]) or None, "unreviewed": True if names else None}}
    return found


def of(db: sqlite3.Connection, decrees: Mapping[str, Any]) -> dict[str, Any]:
    """``ministries``, ``nodes`` and ``links``. A node's ``m`` and a link's two numbers are places in the lists they point to."""
    from . import api
    nodes: list[dict[str, Any]] = []
    at: dict[str, int] = {}
    named: dict[str, list[str]] = {}

    def add(key: str, ministries: list[str], **node: Any) -> None:
        at[key], named[key] = len(nodes), ministries
        nodes.append({"id": key, **{k: v for k, v in node.items() if v is not None}})

    # What the source has as a picture is not carried, and the window over the document says so (issues #516 and #619). One in a text held back is not told of.
    pictures = dict(db.execute('SELECT document_id, SUM(pictures) FROM (SELECT document_id, pictures FROM "section" UNION ALL SELECT document_id, pictures FROM "outside_text" WHERE withheld IS NULL) '
                               'GROUP BY document_id HAVING SUM(pictures) > 0'))
    documents = db.execute('SELECT id, kind, title, short_title, ministries, eli, in_force_state, in_force_next FROM "document" ORDER BY kind != \'law\', id').fetchall()
    changed = dict(db.execute('SELECT document_id, MAX(in_force) FROM "document_change" GROUP BY document_id')) if _has(db, "document_change") else {}
    for d in documents:
        waits = {} if d["in_force_state"] == "in_force" else {"in_force_state": d["in_force_state"], "in_force_next": d["in_force_next"], "in_force_decree": api.brief_decree(decrees, d["id"])}
        add(d["id"], json.loads(d["ministries"]) if d["ministries"] else [], t=d["kind"], name=api.docName(d["title"], d["short_title"]), eli=d["eli"], changed=changed.get(d["id"]), **waits,
            **({"pictures": pictures[d["id"]]} if d["id"] in pictures else {}))
    links = {(at[r[0]], at[r[1]]) for r in db.execute('SELECT DISTINCT from_document_id, to_document_id FROM "reference" WHERE type = \'HJEMLER\' AND to_document_id IS NOT NULL '
                                                     "AND from_document_id <> to_document_id") if r[0] in at and r[1] in at}
    left_out = Counter()

    def under(key: str, names: Mapping[str, int], stands: list[str] | None = None, **node: Any) -> None:
        """A node that stands with the ministry named by most of its ties; on a tie, the first by name. With no document in the build it has no place.
        One whose ministry is known (``stands``) has its place without a tie."""
        here = {d: n for d, n in names.items() if d in at}
        if stands:
            add(key, stands, **node)
            links.update((at[key], at[d]) for d in here)
            return
        if not here:
            left_out[node["t"]] += 1
            return
        count: Counter[str] = Counter()
        for d, n in here.items():
            count.update({m: n for m in named[d][:1]})
        add(key, [min(count, key=lambda m: (-count[m], m))] if count else [], **node)
        links.update((at[key], at[d]) for d in here)

    for key, g in sorted(_guidance(db).items()):
        under(key, g["names"], g.get("ministries"), **g["node"])
    if _has(db, "service_type"):
        for st in api.service_types_of(db):
            under(st["id"], Counter(b["document_id"] for b in st["legal_basis"] if b["in_build"] and b["document_id"]), t="service", name=st["label"],
                  unreviewed=st["review_status"] == "unreviewed", generated_by=st["generated_by"], drafted=st["drafted"])
    if _has(db, "form"):
        ties: dict[str, Counter[str]] = {}
        for form, document in db.execute('SELECT form_id, to_document_id FROM "form_link" WHERE to_document_id IS NOT NULL'):
            ties.setdefault(form, Counter())[document] += 1
        for f in db.execute('SELECT id, number, title, owner_name FROM "form" ORDER BY id').fetchall():
            under(f["id"], ties.get(f["id"], {}), t="form", name=f["title"], number=f["number"], owner_name=f["owner_name"])
    ministries = sorted({m for names in named.values() for m in names})
    place = {m: i for i, m in enumerate(ministries)}
    for node in nodes:
        node["m"] = [place[m] for m in named[node["id"]]]
    return {"ministries": ministries, "nodes": nodes, "links": [list(pair) for pair in sorted(links)], "budget": _budget(db, ministries), "groups": groups.of(db, at, lambda t: _has(db, t)), "perspectives": perspectives.of(db, at, lambda t: _has(db, t)), "left_out": {"forms": left_out["form"], "services": left_out["service"], "guidance": left_out["guidance"]},
            "without_a_ministry": sum(not n["m"] for n in nodes)}
