"""Who the sections that regulations are made under let make them, in the law's own words (issue #593).

One row for each sentence ``ogl_publish.rulepower`` finds in a section that the header of some regulation names as its
basis. The words are Lovdata's; that the sentence gives the power to the body is this project's program, and nobody has reviewed it.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..build import Build
from ..rulepower import powers
from ..tables import Column, Table

METHOD, METHOD_VERSION = "words_that_let_a_body_make_regulations", 2
RULE_POWER = Table(
    name="rule_power", sources=("laws_pack", "regulations_pack"),
    description="A sentence of a section that a regulation names as its basis, and the bodies the sentence lets make regulations. Found by a program, not reviewed by anyone.",
    key=("section_id", "ordinal"), indexes=(("section_id", "ordinal"),),
    columns=(
        Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("ordinal", "integer", nullable=False, description="the order of the sentences found in the section, from 1"),
        Column("quote", nullable=False, description="the sentence, word for word but for line breaks"),
        Column("bodies", "json", nullable=False, description="the bodies the sentence names, in its own words"),
        Column("method", nullable=False), Column("method_version", "integer", nullable=False), Column("review_status", nullable=False, description="unreviewed on every row"),
    ))


def run(build: Build, options: Mapping[str, Any]) -> None:
    basis = {r["to_id"] for r in build.rows("reference") if r["type"] == "HJEMLER" and r["to_kind"] == "section" and r["to_id"]}
    sections = {r["id"]: r for r in build.rows("section") if r["id"] in basis}
    rows = [{"section_id": key, "document_id": s["document_id"], "ordinal": n, "quote": p["quote"], "bodies": p["bodies"],
             "method": METHOD, "method_version": METHOD_VERSION, "review_status": "unreviewed"}
            for key, s in sections.items() for n, p in enumerate(powers(s["text"]), start=1)]
    build.add(RULE_POWER, rows)
    text = {key: " ".join((s["text"] or "").split()) for key, s in sections.items()}
    build.check_none("rule power: every sentence stands word for word in its section", [f"{r['section_id']} {r['ordinal']}" for r in rows if r["quote"] not in text[r["section_id"]]])
    build.check_none("rule power: every body named stands in its sentence", [f"{r['section_id']} {r['ordinal']}" for r in rows if not r["bodies"] or not all(b.lower() in r["quote"].lower() for b in r["bodies"])])
    build.notes["rule_power"] = {"basis_sections": len(sections), "with_a_body": len({r["section_id"] for r in rows}), "sentences": len(rows), "reviewed": 0}
