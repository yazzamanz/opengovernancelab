"""Circulars and guides the state has published, by title, day and address only (issue #497).

``published_circulars.jsonl`` and ``published_guides.jsonl`` in ``core/publish/sources`` are made by ``scripts/published_guidance.py`` from two
lists: regjeringen.no's own of the ministries' circulars, and that of DFØ's collection Kudos. Nobody here has read the documents, so the table says who published what and when, and
**never that a document still holds or fits the law of today**. A document is tied to a law or a regulation only when its title or its description
in Kudos names it, whoever published it (issue #721). A program finds the name, and the tie is unreviewed.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ogl_ontology.ids.citation import citation_names, other_spellings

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
        Column("id", nullable=False), Column("title", nullable=False, description="as the list gives it"), Column("kind", nullable=False, description="rundskriv, veileder or retningslinjer, by the list; normal for a document from Statens vegvesen whose title has an N number or calls it a normal, which Statens vegvesen says sets requirements"),
        Column("issuers", "json", nullable=False, description="who published or owns it, by the list"), Column("published", nullable=False, description="the day the list gives (YYYY-MM-DD); in Kudos often 1 January, when only the year is known"),
        Column("ministries", "json", nullable=False, description="the ministry or ministries it stands with; Stortinget for a body Stortinget has chosen"),
        Column("placed_by", nullable=False, description="issuer: a ministry published it; budget: a body did, and the ministry is the one whose part of the state budget for 2026 the body stands in; stortinget: Sivilombudet did, which Stortinget chooses"),
        Column("url", nullable=False, description="the document's page at regjeringen.no or in Kudos"), Column("publisher_url", description="its address at the publisher, when the list has one"),
        Column("listed_in", nullable=False, description="regjeringen.no or Kudos"), Column("read_on", nullable=False, description="the day the list was read"),
        Column("laws", "json", nullable=False, description="ids of the laws of the build that the title or the description names, found by a program"),
        Column("regulations", "json", nullable=False, description="ids of the regulations of the build that they name, found in the same way"),
        Column("named_in", "json", nullable=False, description="where the names stand: title, description (the one Kudos has) or both"),
        Column("review_status", description="unreviewed when laws or regulations is not empty: no person has checked the tie"),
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


class Regulations:
    """The regulations of a build by the names they go by. A name that two of them have says nothing of which is meant, so it names neither."""

    def __init__(self, documents: Iterable[Mapping[str, Any]]) -> None:
        by_name: dict[str, set[str]] = defaultdict(set)
        for d in documents:
            if d["kind"] == "forskrift":
                for name in {n for names in citation_names("forskrift", d["lov_id"], d["title"], d["short_title"]) for n in names if "forskrift" in n and len(n) > 14}:
                    for spelling in (name, *other_spellings(name)):
                        by_name[spelling.lower()].add(d["id"])
        self.ids = {n: next(iter(ids)) for n, ids in by_name.items() if len(ids) == 1}
        longest_first = sorted(self.ids, key=lambda n: (-len(n), n))
        self._name = re.compile(rf"(?<![\w-])({'|'.join(map(re.escape, longest_first))})s?(?![\w-])", re.IGNORECASE) if longest_first else None

    def read(self, text: str) -> list[str]:
        return list(dict.fromkeys(self.ids[m[1].lower()] for m in self._name.finditer(text))) if self._name else []


def run(build: Build, options: Mapping[str, Any]) -> None:
    rows = [r for name in INPUTS for r in rows_of(build.input(name).path)]
    wrong = faults(rows)
    build.check_none("published guidance: every document stands once, with title, issuer, ministry, day and the address its list gives", wrong)
    if wrong:
        return
    reader, regulations = Reader(build.rows("document"), (), None, kinds=("law",)), Regulations(build.rows("document"))   # regulations are read by Regulations
    out = []
    for r in rows:
        laws, rules, places = [], [], []
        for place, texts in (("title", [r["title"]]), ("description", r.get("names_in_description") or [])):
            on = [law["document_id"] for t in texts for law in reader.read(t)["laws"]]
            under = [key for t in texts for key in regulations.read(t)]
            laws, rules = laws + on, rules + under
            if on or under:
                places.append(place)
        out.append({**{c.name: r.get(c.name) for c in PUBLISHED_GUIDANCE.columns}, "laws": list(dict.fromkeys(laws)), "regulations": list(dict.fromkeys(rules)), "named_in": places,
                    "review_status": "unreviewed" if places else None})
    build.add(PUBLISHED_GUIDANCE, out)
    build.notes["published_guidance"] = {"documents": len(out), "by_list": dict(Counter(r["listed_in"] for r in out)), "name_a_law": sum(bool(r["laws"]) for r in out), "name_a_regulation": sum(bool(r["regulations"]) for r in out),
                                          "normals": sum(r["kind"] == "normal" for r in out)}
