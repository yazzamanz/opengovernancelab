"""Stored drafts a model wrote, let into the build only through the gate in ``ogl_publish.modeltext`` (issue #256).

The input is a file of drafts, one JSON object per line. No model is called: the drafts were written earlier. A draft
that passes is one row of ``model_text``. A draft that fails one check is left out whole, and the build's notes give
its id and the reasons, never its words. A draft that is not marked as rule 4 in AGENTS.md asks stops the build.
The lines of a kind in ``OWN_GATE`` are left to the step that has a gate for them.

``guard`` runs last in every build, with or without drafts: a table that carries ``generated_by`` is text or a value a
model made, and only ``model_text`` and the tables in ``OWN_GATE`` may, so a later step cannot take model text past a gate. The one exception is
``COUNTS_BY_A_MODEL``: the tables of the accuracy count (issue #198), which hold answers from fixed lists and no sentence. Their own step checks that.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..modeltext import OUTCOMES, REVIEW_STATUS, Sources, check_draft, mark, marking_faults
from ..tables import Column, Table
from . import accuracy

INPUT = "model_drafts"
OWN_GATE = {"decision_sheet": "ogl_publish.decisionsheet"}  # a kind of draft with a table of the same name -> the gate in front of it

MODEL_TEXT = Table(
    name="model_text", sources=(INPUT, "law_graph"),
    description="A text a language model wrote, that passed the citation and premise gate. Not reviewed by anyone.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("kind", nullable=False, description="answer, proposal or summary"),
        Column("question", description="the question the text answers, as it was put; set on every answer"),
        Column("written_on", nullable=False, description="the day the model wrote the text (YYYY-MM-DD)"),
        Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("outcome", nullable=False, description="answered, premise_corrected or declined (no claims, the model gave no answer)"),
        Column("premise_findings", "json", nullable=False, description="what the question takes for granted and the build contradicts: finding, mention, and "
                                                                        "text, a sentence this project's code wrote from the build; shown before the claims"),
        Column("claims", "json", nullable=False, description="the text: each claim with text and citations (section_id, document_id, number, quote, "
                                                              "in_force_state, in_force_note)"),
        Column("mark", nullable=False, description="the words that stand beside the text wherever it is shown: AI wrote it, model, date, not validated"),
    ))
TABLES = (MODEL_TEXT,)
COUNTS_BY_A_MODEL = tuple(t.name for t in accuracy.TABLES if any(c.name == "generated_by" for c in t.columns))


def drafts_of(build: Build, own: str | None = None) -> list[Any]:
    """The lines of the file of drafts: those of the kind ``own``, or without it every line no other step takes. No line is in neither."""
    lines = [json.loads(line) for line in Path(build.input(INPUT).path).read_text("utf-8").splitlines() if line.strip()]
    kinds = [d.get("kind") if isinstance(d, dict) and isinstance(d.get("kind"), str) else None for d in lines]
    return [d for d, kind in zip(lines, kinds, strict=True) if (kind == own if own else kind not in OWN_GATE)]


def run(build: Build, options: Mapping[str, Any]) -> None:
    drafts = drafts_of(build)
    sources = Sources.of(build.rows("document"), build.rows("section"))
    rows, refused, badly_marked = [], [], []
    for number, draft in enumerate(drafts, start=1):
        if faults := marking_faults(draft) if isinstance(draft, dict) else ["draft"]:
            badly_marked.append((f"line {number}", faults))
            continue
        row, reasons = check_draft(draft, sources)
        if row is None:
            refused.append({"id": draft["id"], "reasons": reasons})
        else:
            rows.append(row)
    ids = Counter([r["id"] for r in rows] + [r["id"] for r in refused])
    twice = sorted(k for k, n in ids.items() if n > 1)
    build.add(MODEL_TEXT, [r for r in rows if r["id"] not in twice])

    build.check_none("model text: every draft names its model and version, its day and review_status unreviewed", badly_marked)
    build.check_none("model text: no draft is there twice", twice)
    # What was written is read again, apart from the code that let it in.
    build.check_none("model text: every row carries generated_by, review_status unreviewed and the AI mark",
                     [r["id"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                    and r["mark"] == mark(r["kind"], r["generated_by"], r["written_on"]))])
    build.check_none("model text: every claim cites a section of this build that is not repealed, in a document not marked as not in force",
                     [r["id"] for r in rows for c in r["claims"] if not c["citations"] or any(
                         x["section_id"] not in sources.sections or sources.sections[x["section_id"]]["status"] == "repealed"
                         or sources.state(sources.sections[x["section_id"]]["document_id"], r["written_on"]) in (None, "not_in_force") for x in c["citations"])])
    build.check_none("model text: no question with a false premise is simply answered",
                     [r["id"] for r in rows if r["outcome"] not in OUTCOMES or (r["premise_findings"] and r["outcome"] == "answered")])
    build.notes["model_text"] = {
        "drafts": len(drafts), "shown": len(rows), "refused": sorted(refused, key=lambda r: r["id"]),
        "refused_by_reason": dict(sorted(Counter(reason for r in refused for reason in r["reasons"]).items())),
        "shown_with_a_corrected_premise": sum(1 for r in rows if r["premise_findings"]), "reviewed": 0,
        "what_the_gate_does_not_see": "whether a claim follows from the section it cites, whether it names the right one of the section's ledd, a letter or number under a ledd, a ledd inside a numbered part (\"nr. 4 sjette ledd\"), and a false premise about what a section says",
    }


def guard(build: Build, options: Mapping[str, Any]) -> None:
    build.check_none(f"model text: no table but {', '.join((MODEL_TEXT.name, *OWN_GATE))} and the accuracy count carries generated_by, so none goes past a gate",
                     sorted(name for name, table in build.tables.items() if name not in (MODEL_TEXT.name, *OWN_GATE, *COUNTS_BY_A_MODEL) and any(c.name == "generated_by" for c in table.columns)))
