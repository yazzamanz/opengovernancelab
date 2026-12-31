"""The briefs a model has written, one per kommune, let into the build only through ``ogl_publish.kommunebrief`` (issue #160).

The input is the build's file of drafts (``--model-drafts``): the lines of kind ``kommune_brief``. ``steps.modeltext`` takes
the other lines. A brief that fails one check is left out whole, and the build's notes give the kommune and the reasons.
That is no fault in the build: when SSB's figures change, the briefs that rest on them go out until they are written
again. A brief that is not marked as rule 4 in AGENTS.md asks stops the build, and so does one with a fact that has no proof and
does not say why (``ogl_publish.factwords``, issue #669).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import factwords
from ..build import Build
from ..kommunebrief import Figures, check, marking_faults, proof_faults
from ..modeltext import REVIEW_STATUS, mark
from ..tables import Column, Table
from .modeltext import INPUT, drafts_of

FIGURES = ("kommune_population", "kommune_key_figure", "service_area_cost_kommune", "service_area_forecast_kommune")

BRIEF_COLUMNS = (
    Column("region_code", nullable=False),
    Column("written_on", nullable=False, description="the day the model wrote the brief (YYYY-MM-DD)"),
    Column("edited_on", description="null, or the day AI changed some of the text after it was written (YYYY-MM-DD); the mark says it too. A brief written again has a new written_on"),
    Column("generated_by", "json", nullable=False, description="model and version"),
    Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    Column("mark", nullable=False, description="the words that stand beside the text wherever it is shown: AI wrote it, model, date, not validated"),
    Column("headline", "json", nullable=False, description="kind (fakta, analyse or forslag), text, and the ids of the facts it rests on"),
    Column("summary", "json", nullable=False, description="statements, each as the headline"),
    Column("changes", "json", nullable=False, description="title, when, status, until, the fact, and what the model reads out of it for this kommune"),
    Column("patterns", "json", nullable=False, description="title and a statement that rests on at least two sources"),
    Column("decisions", "json", nullable=False, description="title, when, why, and at least two alternatives from different fields, each with gives, costs and facts"),
    Column("unsure", "json", nullable=False, description="what the model says it does not know"),
    Column("facts", "json", nullable=False, description="id, statement, from (build or source), publisher, title, url, read_on and exact (label, url and value of each part of the figure, where SSB has an address for exactly that), passages (the source's own words), proof (words, ssb, worked_out or null), no_proof (why there is none: refused, not_read or not_found), also (title and url of the other places the words stand) and, for a fact from outside, audit (the ids in ministry_audit whose words stand there when the page did not answer)"),
)
KOMMUNE_BRIEF = Table(
    name="kommune_brief", sources=(INPUT, "kommune_service_costs"),
    description="What is going on in one kommune, written by a language model from the figures of this build and named outside sources. Not reviewed by anyone.",
    key=("region_code",),
    columns=(*BRIEF_COLUMNS, Column("council_unread", "json", description="null, or what was read (read, dated) because the council's own decision on the budget could not be: the page says so beside the text")))
TABLES = (KOMMUNE_BRIEF,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    with_figures = all(t in build.tables for t in FIGURES)   # a build without --kommune-costs has no figure to put in a brief
    let_in(build, KOMMUNE_BRIEF, "kommune brief", Figures(*(build.rows(t) for t in FIGURES), build.rows("service_area_cost") if "service_area_cost" in build.tables else ()) if with_figures else None, proven=True)


def words_of(build: Build) -> factwords.Words:
    """Where this build finds the sources' own words: the file of them, when there is one, and the build's own tables."""
    given = {i.name: i for i in build.inputs}
    read = [json.loads(line) for line in Path(given[factwords.INPUT].path).read_text("utf-8").splitlines() if line.strip()] if factwords.INPUT in given else []
    survey, audits = given.get("kommune_outlook_dsb"), given.get("storting_audits")
    return factwords.Words(read, lambda name: build.rows(name) if name in build.tables else [], survey.retrieved_at if survey else None, audits.retrieved_at if audits else None)


def let_in(build: Build, table: Table, words: str, figures: Any, more: tuple[str, ...] = (), proven: bool = False) -> None:
    """The lines of the table's own kind, each checked against ``figures`` and written to the table, or left out with its reasons in the build's notes.

    ``figures`` is None in a build without them: then no brief is shown and there is no table. ``steps.countrybrief`` and
    ``steps.ministrybrief`` use the same door; ``more`` names the parts a brief of this kind has beside the common ones. With ``proven`` no
    fact goes through without its proof or a plain reason why it has none (issue #669).
    """
    key = table.key[0]   # whom a brief is of: a kommune, the country or a ministry
    briefs = drafts_of(build, table.name)
    build.check_none(f"{words}: every brief names its model and version, its day and review_status unreviewed",
                     [(b.get(key), faults) for b in briefs if (faults := marking_faults(b))])
    build.check_none(f"{words}: no {words.split()[0]} has two", [code for code, n in Counter(b.get(key) for b in briefs).items() if n > 1])
    found = words_of(build)
    if proven:
        build.check_none(f"{words}: every fact in the drafts has the source's own words, an exact address at SSB or a reason why not", [(b.get(key), faults) for b in briefs if (faults := proof_faults(b))])
        if found.read:
            table = replace(table, sources=(*table.sources, factwords.INPUT))
    rows, refused = [], []
    for brief in briefs:
        if marking_faults(brief):
            continue
        row, reasons = check(brief, figures, key, more, found) if figures else (None, [f"{words.split()[0]}_figures_not_in_build"])
        if row is None:
            refused.append({key: brief.get(key), "reasons": reasons})
        else:
            rows.append(row)
    if figures:
        build.add(table, list({r[key]: r for r in rows}.values()))

    # What was written is read again, apart from the code that let it in.
    build.check_none(f"{words}: every row carries generated_by, review_status unreviewed and the AI mark",
                     [r[key] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                             and r["mark"] == mark("summary", r["generated_by"], r["written_on"], r.get("edited_on")))])
    build.check_none(f"{words}: every statement rests on a fact with a publisher and an address",
                     [r[key] for r in rows if any(not set(names) or not set(names) <= {f["id"] for f in r["facts"] if f["publisher"] and f["url"]} for names in _named(r))])
    if proven:
        build.check_none(f"{words}: every fact that is shown has its proof beside it, or says why there is none",
                         [(r[key], f["id"]) for r in rows for f in r["facts"] if not _proved(f) and f["no_proof"] not in factwords.REASONS])
    build.notes[table.name] = {
        "briefs": len(briefs), "shown": len(rows), **({"proof": _count_of(rows, key)} if proven else {}), "refused": sorted(refused, key=lambda r: str(r[key])), "reviewed": 0,
        "what_the_gate_does_not_see": "whether an outside page says what the fact says it does, whether an analysis follows from its facts, whether a word fits the figures, and whether a proposal is wise",
    }


def _proved(fact: Mapping[str, Any]) -> bool:
    """Whether the proof a fact says it has is there. A sum of ours is worked out from the figures its statement and its address name."""
    return {"words": bool(fact["passages"]), "ssb": bool(fact["exact"]), "worked_out": fact["from"] == "build" and bool(fact["statement"] and fact["url"])}.get(fact["proof"], False)


def _count_of(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    facts = [(r[key], f) for r in rows for f in r["facts"]]
    return {"facts": len(facts), **{p: sum(f["proof"] == p for _, f in facts) for p in factwords.PROOFS}, "without": [f"{whose} {f['id']}: {f['no_proof']}" for whose, f in facts if not f["proof"]]}


def _named(row: Mapping[str, Any]) -> list[list[str]]:
    said = [row["headline"], *row["summary"], *row["patterns"], *(c[k] for c in row["changes"] for k in ("fact", "here")),
            *(part for d in row["decisions"] for part in (d["why"], *d["options"])), *row.get("ideas", ())]
    return [s["facts"] for s in said]
