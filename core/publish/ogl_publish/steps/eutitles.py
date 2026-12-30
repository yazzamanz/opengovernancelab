"""A Norwegian working title for the new EU acts (issue #1366): drafts an AI model wrote before the build. Nobody has checked them.

EUR-Lex has no Norwegian titles, so a Norwegian reader found none of the acts of ``eu_change`` with their own words. A line of kind ``eu_title_no`` in a file
given with ``--model-drafts`` is one act: its number at EUR-Lex (``celex``), the English words it translates (``english``, what the EU's title says after its day,
as ``eu_change.subject`` has them) and the Norwegian words (``norwegian``). No model is called here.

The official English title stays on every row, and is what a link and a citation use. The Norwegian one stands beside it, never in its place, and the page says
where it stands that AI translated it (``mark``). A line whose act is no longer in ``eu_change``, or whose English words are not the act's words now, is not used:
the act shows only the official title, and the notes count the line. A line without its marks stops the build.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ..build import Build
from ..modeltext import REVIEW_STATUS, day_nb, marking_faults
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of, sources_of

KIND = "eu_title_no"
FIELDS = {"kind", "id", "celex", "english", "norwegian", "written_on", "generated_by", "review_status"}
MARKING = "EU titles in Norwegian: every row carries generated_by, review_status unreviewed and the AI mark"
CELEX = re.compile(r"3\d{4}[A-Z]\d{4}")

EU_TITLE_NO = Table(
    name=KIND, sources=(INPUT, "eu_new_acts"),
    description="A Norwegian working title for a new EU act of eu_change: an AI model's translation of the English title, and no official one. Not reviewed by anyone. The EU's English title applies.",
    key=("celex",),
    columns=(
        Column("celex", nullable=False, description="the act's number at EUR-Lex, as in eu_change"),
        Column("english", nullable=False, description="the English words that were translated: eu_change.subject, word for word"),
        Column("norwegian", nullable=False, description="the Norwegian working title"),
        Column("written_on", nullable=False, description="the day the model wrote it (YYYY-MM-DD)"), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("mark", nullable=False, description="that AI translated it, the model, the day, and that nobody has validated it"),
    ))
TABLES = (EU_TITLE_NO,)


def mark(line: Mapping[str, Any]) -> str:
    """The words that stand beside the Norwegian title wherever it is shown (the PM's ruling on issue #1366)."""
    return f"Norsk arbeidstittel, oversatt av KI ({line['generated_by']['model']} {line['generated_by']['version']}, {day_nb(line['written_on'])}) – ikke validert"


def made_wrong(line: Any) -> list[str]:
    """What is wrong with how a line is marked and made. One such line stops the build."""
    if not isinstance(line, dict):
        return ["line"]
    faults = marking_faults(line)
    if set(line) != FIELDS:
        return [*faults, "fields"]
    return faults + [name for name, wrong in (
        ("celex", not isinstance(line["celex"], str) or not CELEX.fullmatch(line["celex"])),
        ("english", not isinstance(line["english"], str) or not line["english"].strip()),
        ("norwegian", not isinstance(line["norwegian"], str) or not line["norwegian"].strip() or line["norwegian"].strip() == line["english"].strip())) if wrong]


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = drafts_of(build, KIND)
    if not lines:
        return
    wrong = [(line.get("id") if isinstance(line, dict) else None, faults) for line in lines if (faults := made_wrong(line))]
    build.check_none("EU titles in Norwegian: every line is marked and made as it must be", wrong)
    good = [line for line in lines if not made_wrong(line)]
    build.check_none("EU titles in Norwegian: an act has one translation", sorted(k for k, n in Counter(line["celex"] for line in good).items() if n > 1))
    subjects = {r["celex"]: r["subject"] for r in build.rows("eu_change")} if "eu_change" in build.tables else {}
    rows, left = [], Counter()  # type: ignore[var-annotated]
    for line in good:
        if line["celex"] not in subjects:
            left["act_not_in_eu_change"] += 1
        elif subjects[line["celex"]] != line["english"]:
            left["english_words_have_changed"] += 1
        else:
            rows.append({k: line[k] for k in ("celex", "english", "norwegian", "written_on", "generated_by", "review_status")} | {"mark": mark(line)})
    rows = list({r["celex"]: r for r in rows}.values())
    build.notes[KIND] = {"lines": len(lines), "rows": len(rows), "acts": len(subjects), "reviewed": 0, "not_used": dict(sorted(left.items()))}
    if "eu_change" not in build.tables:  # a build without the EU's new acts has nothing to put the titles beside
        return
    build.add(replace(EU_TITLE_NO, sources=sources_of(build, EU_TITLE_NO, KIND)), rows)
    build.check_none(MARKING, [r["celex"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS and r["mark"] == mark(r))])  # what was written is read again
