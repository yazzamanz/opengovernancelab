"""Sections that give a state body supervision, or a sanction, a kommune can meet: a draft nobody has reviewed (issue #234).

The rows come from this project's own reader (``ogl_ontology.supervision``), run here on the law graph of the build. It reads
the words and nothing else. ``duty_kind`` is a guess from whether the words name a kommune. How often the reader is right was
counted by two AI sessions (``core/ontology/lab/supervision_test``), and a build with another version of it is stopped.

Each row where the supervision is over a kommune is set beside the duty candidates of issue #122: those in the sections its
section refers to. A run of sections written "§§ 10-1 til 10-8" is linked by the source at its two ends only, so the list
can lack some between them.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ogl_ontology.supervision import DUTY_KIND, FORMS, POWERS, supervision_powers

from ..build import Build
from ..tables import Column, Table
from .lawgraph import INPUT

MEASURED_METHOD, MEASURED_VERSION = "state_body_beside_supervision_or_sanction", 1
# The reader finds 26 on the packs of 19 December 2026. Far fewer means that it was not run on the laws whole.
FEWEST_OVER_A_KOMMUNE = 15

SUPERVISION_POWER = Table(
    name="supervision_power", sources=(INPUT, "kommune_duties"),
    description="A section of a law whose words may give a state body supervision, or a sanction, that a kommune can meet. A candidate, not reviewed by anyone.",
    key=("id",), indexes=(("document_id", "id"), ("section_id",)),
    columns=(
        Column("id", nullable=False), Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("power", nullable=False, description="supervision or sanction"),
        Column("over", nullable=False, description="kommune: the words name a kommune or fylkeskommune as the one it falls on, or say that chapter 30 of kommuneloven holds; "
                                                   "law: the words are about whether the law is followed and name nobody"),
        Column("duty_kind", nullable=False, description="kommuneplikt when over is kommune, aktorplikt when it is law: a guess from the words, never a legal finding"),
        Column("chapter_30_applies", "boolean", nullable=False, description="the section names chapter 30 of kommuneloven"),
        Column("statements", "json", nullable=False, description="each sentence the reader marked: sentence, the words that marked it, form, paragraph"),
        Column("duty_sections_referred_to", "json", description="supervision over a kommune only: the sections of the same law that this section refers to, by number or by "
                                                                "chapter, and that are duty candidates (duty_candidate.section_id); null on other rows"),
        Column("duty_candidates_in_law", "integer", nullable=False, description="how many duty candidates the law has in all"),
        Column("method", nullable=False), Column("method_version", "integer", nullable=False),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

TABLES = (SUPERVISION_POWER,)


def _duties_referred_to(build: Build, wanted: set[str], duty_sections: set[str]) -> dict[str, list[str]]:
    """For each wanted section, the duty candidates among the sections of its own law that it refers to."""
    parent = {c["id"]: c["parent_chapter_id"] for c in build.rows("chapter")}
    under: dict[str, set[str]] = defaultdict(set)
    for section in build.rows("section"):
        chapter, seen = section["chapter_id"], set()
        while chapter and chapter not in seen:
            seen.add(chapter)
            under[chapter].add(section["id"])
            chapter = parent.get(chapter)
    found: dict[str, set[str]] = {s: set() for s in wanted}
    for r in build.rows("reference"):
        if r["from_section_id"] in wanted and r["to_id"] and r["to_document_id"] == r["from_document_id"]:
            found[r["from_section_id"]] |= {r["to_id"]} if r["to_kind"] == "section" else under.get(r["to_id"], set()) if r["to_kind"] == "chapter" else set()
    return {s: sorted((targets - {s}) & duty_sections) for s, targets in found.items()}


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = supervision_powers(json.loads(Path(build.input(INPUT).path).read_text("utf-8"))["nodes"])["records"]
    duty_rows = build.rows("duty_candidate")
    in_law = Counter(r["document_id"] for r in duty_rows)
    named = {r["section"] for r in records if (r["power"], r["over"]) == ("supervision", "kommune")}
    referred = _duties_referred_to(build, named, {r["section_id"] for r in duty_rows})
    rows = [{
        "id": r["id"], "section_id": r["section"], "document_id": r["law"], "power": r["power"], "over": r["over"], "duty_kind": r["duty_kind"],
        "chapter_30_applies": r["chapter_30_applies"], "statements": r["statements"],
        "duty_sections_referred_to": referred[r["section"]] if (r["power"], r["over"]) == ("supervision", "kommune") else None,
        "duty_candidates_in_law": in_law[r["law"]], "method": r["method"], "method_version": r["method_version"], "review_status": r["review_status"],
    } for r in records]
    build.add(SUPERVISION_POWER, rows)

    sections = {r["id"]: r["document_id"] for r in build.rows("section")}
    over_a_kommune = [r for r in rows if r["over"] == "kommune"]
    build.check("supervision: the reader was run on the laws whole", len(over_a_kommune) >= FEWEST_OVER_A_KOMMUNE,
                f"{len(over_a_kommune)} over a kommune; at least {FEWEST_OVER_A_KOMMUNE}")
    build.check_none("supervision: every row is a section of this build, in the law the reader names",
                     [r["id"] for r in rows if sections.get(r["section_id"]) != r["document_id"]])
    build.check_none("supervision: every row is unreviewed", [r["id"] for r in rows if r["review_status"] != "unreviewed"])
    build.check_none("supervision: the rows are from the version of the reader that was measured",
                     [r["id"] for r in rows if (r["method"], r["method_version"]) != (MEASURED_METHOD, MEASURED_VERSION)])
    build.check_none("supervision: the kind of duty follows from whom the power falls on",
                     [r["id"] for r in rows if r["power"] not in POWERS or DUTY_KIND.get(r["over"]) != r["duty_kind"]])
    build.check_none("supervision: every row has a marked sentence, and each says in which form",
                     [r["id"] for r in rows if not r["statements"] or not all(s["sentence"] and s["form"] in FORMS for s in r["statements"])])
    not_in_force = {r["id"] for r in build.rows("document") if r.get("in_force_state") == "not_in_force"}
    build.notes["supervision"] = {
        "rows": len(rows), "laws": len({r["document_id"] for r in rows}), "power_and_over": dict(Counter(f"{r['power']}_{r['over']}" for r in rows)),
        "method": MEASURED_METHOD, "method_version": MEASURED_VERSION, "reviewed": 0, "regulations": "not read", "appeals": "not read",
        "in_laws_not_in_force": sorted(r["id"] for r in rows if r["document_id"] in not_in_force),
    }
