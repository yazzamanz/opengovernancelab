"""What a kommune should see coming, per kommune, from open sources: its preparedness, the natural hazards and what they have caused, how water and networks reach people and the climate it is to plan for (issue #636), and how its people are doing (issue #676).

The input is one file per source from ``python -m kommune_outlook``: what was measured, one row per kommune, and the sentences of
law or of the publisher's advice that bear on a measure. ``basis`` says how a figure came to be known, and the page says it in words.

**An answer is not a finding.** What a kommune answers in a survey is its own word. Where the law asks for something and the kommune
answers that it does not have it, the two are set side by side, and nobody here says that the law is broken.

**The tie from an answer to a sentence is this project's reading**, ``curated`` and ``unreviewed``. The sentence must stand word for word
in the section in tonight's law. When it does not, because the law has changed, the tie is left out and the build's notes name it.

**A missing answer is a mark, never a "Nei" and never zero.** Nothing is scored, and no kommune is ranked.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "kommune_outlook_"   # and the name of the source: kommune_outlook_dsb
# The connector's name for a source, and the name the pages know it by (SOURCE_PAGES in core.js and plainpages.py).
SOURCES = {"dsb": "dsb-kommuneundersokelsen", "climate": "klimaservicesenter", "hazard": "nve-ssb-naturfare", "damage": "nve-dsb-hendelser", "supply": "vann-og-nett", "folkehelse": "folkehelsestatistikk"}
COVERS = "the measures, the rows and the licence; not when they were fetched"
BASES = ("self_reported", "survey", "registered", "modelled", "warnings")
FEWEST_KOMMUNER = 300   # fewer, and the measure must say why


def _words(text: str | None) -> str:
    """One kind of space, and none before a comma or a full stop: Lovdata's text has one there after a link."""
    return re.sub(r" (?=[,.;])", "", " ".join((text or "").split()))


def document(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text("utf-8"))


def records_sha256(path: str | Path) -> str:
    whole = document(path)
    return hashlib.sha256(json.dumps([whole[k] for k in ("measures", "rows", "licence")], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def tables(sources: tuple[str, ...]) -> tuple[Table, Table, Table]:
    inputs = tuple(INPUT + s for s in sources)
    return (
        Table(name="kommune_outlook_measure", sources=inputs, key=("id",),
              description="What is measured per kommune, in the publisher's words, and how it came to be known.",
              columns=(
                  Column("id", nullable=False), Column("ordinal", "integer", nullable=False, description="the order of the source"), Column("topic", nullable=False),
                  Column("label", nullable=False, description="a short name, by this project"), Column("asked", nullable=False, description="the publisher's own words: the question or the statistic"),
                  Column("basis", nullable=False, description="self_reported (the kommune's own answer), survey (what people answered), registered, modelled, or warnings (sent out, not events)"),
                  Column("publisher", nullable=False), Column("page", nullable=False, description="where a person can open it"), Column("unit"),
                  Column("note", description="what the figure does not say"), Column("covers", description="why not every kommune has a row, when so"),
                  Column("country", "json", nullable=False, description="the same figure for the whole country as the publisher gives it: a list of [period, figure]; empty when there is none"),
                  Column("attention", description="higher or lower: on which side of the country a kommune should look closer; this project's reading, not the publisher's"),
                  Column("answers", "json", nullable=False, description="how many kommuner gave each answer, counted by this project; empty for a measure in figures"),
              )),
        Table(name="kommune_outlook_figure", sources=inputs, key=("measure_id", "region_code", "period"), indexes=(("region_code", "measure_id"),),
              description="One measure for one kommune and period, as the publisher gives it: a figure, an answer, or a mark that says why there is neither.",
              columns=(
                  Column("measure_id", nullable=False), Column("region_code", nullable=False, description="the kommune's number"), Column("period", nullable=False),
                  Column("value", "real"), Column("text", description="the publisher's word, such as Ja"), Column("mark", description="why there is no figure and no answer"),
                  Column("url", description="the address of exactly this figure, where there is one"),
              )),
        Table(name="kommune_outlook_tie", sources=(*inputs, "law_graph"), key=("measure_id", "ordinal"),
              description="A sentence of law, or of the publisher's advice, that bears on a measure. Which sentence bears on which answer is this project's reading, not reviewed.",
              columns=(
                  Column("measure_id", nullable=False), Column("ordinal", "integer", nullable=False), Column("kind", nullable=False, description="law or advice"),
                  Column("quote", nullable=False, description="word for word"), Column("document_id"), Column("section_id"), Column("section_number"),
                  Column("url", description="where the advice stands"), Column("answers", "json", nullable=False, description="the answers the sentence is shown beside; empty for a sentence that bears on the measure whatever the figure is"),
                  Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
              )))


def _document_id(reference: str) -> str:   # FOR-2011-08-22-894 -> forskrift:2011-08-22-894
    kind, _, rest = reference.partition("-")
    return {"FOR": "forskrift", "LOV": "law"}[kind] + ":" + rest


def run(build: Build, options: Mapping[str, Any]) -> None:
    sources = tuple(name.removeprefix(INPUT) for name in (i.name for i in build.inputs) if name.startswith(INPUT))
    measure_table, figure_table, tie_table = tables(sources)
    sections: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for row in build.rows("section"):
        sections[row["document_id"], row["number"]].append(row)
    known = {r["region_code"] for r in build.rows("kommune_population")}
    measures, figures, ties, gone, unknown = [], [], [], [], set()
    for source in sources:
        whole = document(build.input(INPUT + source).path)
        build.check(f"kommune outlook, {source}: the connector's own checks passed", whole["ok"], "; ".join(whole["failures"]))
        unknown |= {r["region_code"] for r in whole["rows"]} - known
        rows = [r for r in whole["rows"] if r["region_code"] in known]
        counts: dict[str, Counter[str]] = defaultdict(Counter)
        for r in rows:
            figures.append({"measure_id": r["measure"], **{k: r.get(k) for k in ("region_code", "period", "value", "text", "mark", "url")}})
            if r.get("text"):
                counts[r["measure"]][r["text"]] += 1
        for m in whole["measures"]:
            measures.append({**{k: m[k] for k in ("id", "topic", "label", "asked", "basis", "publisher", "page", "unit", "note", "covers")},
                             "country": m.get("country") or [], "attention": m.get("attention"), "ordinal": len(measures), "answers": dict(sorted(counts[m["id"]].items()))})
            for tie in m["ties"]:
                row = {"measure_id": m["id"], "ordinal": len(ties), "kind": tie["kind"], "quote": tie["quote"], "document_id": None, "section_id": None, "section_number": None,
                       "url": tie["url"], "answers": tie["answers"], "link_class": "curated", "review_status": "unreviewed"}
                if tie["kind"] == "law":
                    found = [s for s in sections[_document_id(tie["document"]), tie["section"]] if _words(tie["quote"]) in _words(s["text"])]
                    if len(found) != 1:
                        gone.append(f"{m['id']}: {tie['document']} § {tie['section']}")
                        continue
                    row |= {"document_id": found[0]["document_id"], "section_id": found[0]["id"], "section_number": found[0]["number"]}
                ties.append(row)
    build.add(measure_table, measures)
    build.add(figure_table, figures)
    build.add(tie_table, ties)

    have = Counter(f["measure_id"] for f in {(f["measure_id"], f["region_code"]): f for f in figures}.values())
    build.check_none("kommune outlook: every figure belongs to a measure that is described", {f["measure_id"] for f in figures} - {m["id"] for m in measures})
    build.check_none("kommune outlook: a row has a figure, an answer or a mark, and only one of them",
                     [f"{f['measure_id']} {f['region_code']}" for f in figures if sum(f[k] is not None for k in ("value", "text", "mark")) != 1])
    build.check_none("kommune outlook: every measure says how it is known", [m["id"] for m in measures if m["basis"] not in BASES])
    if len(known) >= FEWEST_KOMMUNER:   # a build with every kommune
        build.check_none(f"kommune outlook: a measure has at least {FEWEST_KOMMUNER} kommuner, or says why not", [m["id"] for m in measures if have[m["id"]] < FEWEST_KOMMUNER and not m["covers"]])
    build.check_none("kommune outlook: every tie to a sentence is unreviewed and has a place to open", [t["measure_id"] for t in ties if t["review_status"] != "unreviewed" or not (t["section_id"] or t["url"])])
    build.notes["kommune_outlook"] = {"sources": list(sources), "measures": len(measures), "kommuner": len({f["region_code"] for f in figures}), "ties": len(ties),
                                      "sentences_not_in_tonights_law": gone, "kommuner_not_in_the_build": sorted(unknown)}
