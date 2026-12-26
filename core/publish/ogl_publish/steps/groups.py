"""Which groups a law or a service is about, let into the build only through ``ogl_publish.groups``."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..groups import KIND, check, mark, marked
from ..modeltext import marking_faults
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of

MARKING = "group ties: every row carries generated_by, review_status unreviewed and the AI mark"

GROUP_TIE = Table(
    name=KIND, sources=(INPUT, "law_graph"),
    description="A group of people or organisations a law puts duties on or gives something, or a service is for, as a language model read it. Not reviewed by anyone.",
    key=("id",), indexes=(("about",),),
    columns=(
        Column("id", nullable=False), Column("about", nullable=False, description="the law (document) or the service type"),
        Column("group_id", nullable=False, description="one of ogl_publish.groups.GROUPS"),
        Column("role", nullable=False, description="regulated (a duty or a limit) or receives (a right, a service or money)"),
        Column("section_id", description="the section the words stand in; null for a service"),
        Column("quote", nullable=False, description="the words it rests on, looked up in the section, or in the service type's own words for who gets it"),
        Column("written_on", nullable=False, description="the day the model read it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="the words that stand beside it wherever it is shown: AI read it, model, date, not validated"),
    ))
TABLES = (GROUP_TIE,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    ties = drafts_of(build, KIND)
    if not ties:
        return
    laws = {d["id"]: d for d in build.rows("document") if d["kind"] == "law"}
    wanted = {t.get("section_id") for t in ties}
    sections = {s["id"]: s for s in build.rows("section") if s["id"] in wanted}
    recipients = {s["id"]: s["recipients"] for s in build.rows("service_type")} if "service_type" in build.tables else {}
    build.check_none("group ties: every tie names its model and version, its day and review_status unreviewed", [(t.get("id"), faults) for t in ties if (faults := marking_faults(t))])
    build.check_none("group ties: no tie is there twice", [k for k, n in Counter((t.get("about"), t.get("group_id"), t.get("role")) for t in ties).items() if n > 1])
    rows, refused = [], []
    for tie in ties:
        if marking_faults(tie):
            continue
        if reasons := check(tie, laws, sections, recipients):
            refused.append({"id": tie["id"], "reasons": reasons})
        else:
            rows.append({k: tie[k] for k in tie if k != "kind"} | {"mark": mark(tie["generated_by"], tie["written_on"])})
    build.add(replace(GROUP_TIE, sources=sources_of(build, GROUP_TIE, KIND)), rows)
    build.check_none(MARKING, [r["id"] for r in rows if not marked(r)])   # what was written is read again
    build.notes[KIND] = {
        "ties": len(ties), "shown": len(rows), "refused": sorted(refused, key=lambda r: r["id"]), "reviewed": 0,
        "what_the_check_does_not_see": "whether the words mean what the model took them to mean, and what the law says about the group elsewhere",
    }
