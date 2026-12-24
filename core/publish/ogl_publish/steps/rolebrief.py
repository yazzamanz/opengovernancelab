"""The briefs a model has written for the roles, let into the build only through ``ogl_publish.rolebrief`` (issue #159).

A brief that fails one check is left out whole, and the build's notes give the role and the reasons. A brief that is not
marked as rule 4 in AGENTS.md asks stops the build.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..kommunebrief import marking_faults
from ..modeltext import REVIEW_STATUS, Sources, mark
from ..rolebrief import KIND, ROLES, check
from ..tables import Column, Table
from .kommunebrief import KOMMUNE_BRIEF, _named
from .modeltext import INPUT, MARKS_HELD_BY, drafts_of, sources_of

ROLE_BRIEF = Table(
    name=KIND, sources=(INPUT, "law_graph"),
    description="What is going on for one role the portal is made for, and what it has to decide, written by a language model from law in this build and named outside sources. Not reviewed by anyone.",
    key=("role",),
    columns=(Column("role", nullable=False, description=", ".join(ROLES)),
             *(replace(c, description=c.description.replace("for this kommune", "for this role")) for c in KOMMUNE_BRIEF.columns if c.name not in ("region_code", "facts")),
             Column("facts", "json", nullable=False, description="id, statement, from (source), publisher, title, url, read_on, passages (the source's own words) and sections (section_id and quote, for a fact that rests on law in this build)")))
TABLES = (ROLE_BRIEF,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    briefs = drafts_of(build, KIND)
    if not briefs:
        return
    sources = Sources.of(build.rows("document"), build.rows("section"))
    build.check_none("role brief: every brief names its model and version, its day and review_status unreviewed", [(b.get("role"), faults) for b in briefs if (faults := marking_faults(b))])
    build.check_none("role brief: no role has two", [role for role, n in Counter(b.get("role") for b in briefs).items() if n > 1])
    rows, refused = {}, []
    for brief in briefs:
        if marking_faults(brief):
            continue
        row, reasons = check(brief, sources)
        if row is None:
            refused.append({"role": brief.get("role"), "reasons": reasons})
        else:
            rows[row["role"]] = row
    build.add(replace(ROLE_BRIEF, sources=sources_of(build, ROLE_BRIEF, KIND)), list(rows.values()))
    # What was written is read again, apart from the code that let it in.
    build.check_none(MARKS_HELD_BY[KIND], [r["role"] for r in rows.values() if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                                                     and r["mark"] == mark("summary", r["generated_by"], r["written_on"]))])
    build.check_none("role brief: every statement rests on a fact with a publisher, an address and the source's own words",
                     [r["role"] for r in rows.values() if any(not set(names) or not set(names) <= {f["id"] for f in r["facts"] if f["publisher"] and f["url"] and f["passages"]} for names in _named(r))])
    build.notes[KIND] = {
        "briefs": len(briefs), "shown": len(rows), "refused": sorted(refused, key=lambda r: str(r["role"])), "reviewed": 0,
        "what_the_gate_does_not_see": "whether an outside page says what the fact says it does, whether an analysis follows from its facts, whether it fits the reader, and whether a proposal is wise",
    }
