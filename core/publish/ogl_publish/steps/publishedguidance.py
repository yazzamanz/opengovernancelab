"""Circulars and guides the state has published, by title, day and address only (issue #497).

``published_circulars.jsonl`` and ``published_guides.jsonl`` in ``core/publish/sources`` are made by ``scripts/published_guidance.py`` from two
lists: regjeringen.no's own of the ministries' circulars, and that of DFØ's collection Kudos. Nobody here has read the documents, so the table says who published what and when, and
**never that a document still holds or fits the law of today**. A law named in a title is found by a program and is an unreviewed tie.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .hearings import Reader

CIRCULARS, GUIDES = "published_circulars", "published_guides"
_SOURCES = Path(__file__).resolve().parents[2] / "sources"
# input -> (file, source, attribution)
INPUTS = {CIRCULARS: (_SOURCES / "published_circulars.jsonl", "ministry-circulars", "Kilde: regjeringen.no, listen over departementenes rundskriv."),
          GUIDES: (_SOURCES / "published_guides.jsonl", "kudos", "Kilde: Kudos (DFØ), listen over veiledere og retningslinjer fra staten.")}
PLACED = ("issuer", "budget", "stortinget")
LISTS = {"regjeringen.no": "https://www.regjeringen.no/no/dokumenter/", "Kudos": "https://kudos.dfo.no/dokument/"}

PUBLISHED_GUIDANCE = Table(
    name="published_guidance", sources=(CIRCULARS, GUIDES, "law_graph"),
    description="A circular or guide the state has published since 2016, by title, day and address. The document itself is not read, and the row does not say that it still holds.",
    key=("id",), indexes=(("published", "id"),),
    columns=(
        Column("id", nullable=False), Column("title", nullable=False, description="as the list gives it"), Column("kind", nullable=False, description="rundskriv, veileder or retningslinjer, by the list"),
        Column("issuers", "json", nullable=False, description="who published or owns it, by the list"), Column("published", nullable=False, description="the day the list gives (YYYY-MM-DD); in Kudos often 1 January, when only the year is known"),
        Column("ministries", "json", nullable=False, description="the ministry or ministries it stands with; Stortinget for a body Stortinget has chosen"),
        Column("placed_by", nullable=False, description="issuer: a ministry published it; budget: a body did, and the ministry is the one whose part of the state budget for 2026 the body stands in; stortinget: Sivilombudet did, which Stortinget chooses"),
        Column("url", nullable=False, description="the document's page at regjeringen.no or in Kudos"), Column("publisher_url", description="its address at the publisher, when the list has one"),
        Column("listed_in", nullable=False, description="regjeringen.no or Kudos"), Column("read_on", nullable=False, description="the day the list was read"),
        Column("laws", "json", nullable=False, description="ids of the laws of the build that the title names, found by a program"),
        Column("review_status", description="unreviewed when laws is not empty: no person has checked the tie"),
    ))
TABLES = (PUBLISHED_GUIDANCE,)
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def rows_of(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def faults(rows: list[dict[str, Any]]) -> list[str]:
    """What is wrong with the file, in words. Empty when it can be used."""
    found = [f"{key} is there {n} times" for key, n in Counter(r["id"] for r in rows).items() if n > 1]
    for r in rows:
        if not (r["title"] and r["kind"] and r["issuers"] and r["ministries"] and r["placed_by"] in PLACED):
            found.append(f"{r['id']} lacks a title, a kind, an issuer or a ministry")
        if not (_DAY.fullmatch(r["published"]) and _DAY.fullmatch(r["read_on"])):
            found.append(f"{r['id']} lacks a day")
        if r["listed_in"] not in LISTS or not r["url"].startswith(LISTS[r["listed_in"]]):
            found.append(f"{r['id']} has another address than its list")
    return found


def run(build: Build, options: Mapping[str, Any]) -> None:
    rows = [r for name in INPUTS for r in rows_of(build.input(name).path)]
    wrong = faults(rows)
    build.check_none("published guidance: every document stands once, with title, issuer, ministry, day and the address its list gives", wrong)
    if wrong:
        return
    reader = Reader(build.rows("document"), (), None)
    out = []
    for r in rows:
        laws = [law["document_id"] for law in reader.read(r["title"])["laws"]]
        out.append({**{c.name: r.get(c.name) for c in PUBLISHED_GUIDANCE.columns}, "laws": laws, "review_status": "unreviewed" if laws else None})
    build.add(PUBLISHED_GUIDANCE, out)
    build.notes["published_guidance"] = {"documents": len(out), "by_list": dict(Counter(r["listed_in"] for r in out)), "name_a_law": sum(bool(r["laws"]) for r in out)}
