"""What KOSTRA counts for a duty, beside the section that sets the duty (issue #233; the first is byggtilsyn, issue #215).

Two things of different kinds are put together:

- **A figure from SSB's KOSTRA**, per kommune, for the latest year, with the table's number. The kommuner report the figures
  to SSB themselves. They are written down as SSB gives them.
- **A tie from the figure to a section of a law.** It is this project's draft (``ogl_ontology/duties/data/kostra_indicators.json``),
  ``curated`` and ``unreviewed``; a hard check holds it there and the page marks it "Ikke validert". ``tie_basis`` says whether
  SSB's own label names the section or the project set the two side by side.

**A figure answers its own label and nothing more.** A number of supervisions does not say that a kommune meets its duty, and
zero does not say that it breaks it. No share of "kommuner that comply" is made here.

**A cell without a figure is empty with SSB's mark**, and is counted apart from zero. ``sum_over_kommuner`` is over the kommuner
that have a figure.

**A section that is not in the build** gives no row; the build's notes name the tie. The law is not called repealed for that.

**Licence.** SSB states CC BY 4.0; the contract does not mark it verified, so the input has ``licence_verified: false``.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import ogl_ontology.duties

from ..build import Build
from ..tables import Column, Table
from .kostrafunctions import COVERS, _lines, read_on, records_sha256  # noqa: F401  (the time and address of the fetch are left out in the same way)

TIES, FIGURES = INPUTS = ("kostra_indicator_ties", "kostra_indicator_figures")
TIES_FILE = Path(ogl_ontology.duties.__file__).parent / "data" / "kostra_indicators.json"
# Norway has 357 kommuner in 2026. Far fewer means the table was not read whole.
FEWEST_KOMMUNER = 300
TIE_BASES = ("label_names_the_section", "project_reading")

SECTION_KOSTRA_INDICATOR = Table(
    name="section_kostra_indicator", sources=INPUTS,
    description="One figure SSB's KOSTRA has for the kommuner, set beside the section of a law it bears on, with the table's number and the year. The figure is SSB's; the tie is this project's draft, not reviewed by anyone.",
    key=("id",), indexes=(("section_id", "id"),),
    columns=(
        Column("id", nullable=False), Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("table_number", nullable=False, description="the number of SSB's table, for example 13124"),
        Column("table_title", nullable=False, description="SSB's title of the table, without the years"),
        Column("table_page", nullable=False, description="the table's page at ssb.no, for a person to open"),
        Column("contents_code", nullable=False, description="SSB's code for what is counted"),
        Column("contents_label", nullable=False, description="SSB's own words for what is counted, with the unit"),
        Column("dimensions", "json", nullable=False, description="the table's other variables: SSB's code for each, with SSB's label for the value read"),
        Column("year", nullable=False, description="the year the figures are for: the latest in the table"),
        Column("kommuner", "integer", nullable=False, description="how many kommuner were read; the next three add up to it"),
        Column("kommuner_above_zero", "integer", nullable=False),
        Column("kommuner_zero", "integer", nullable=False, description="the kommuner whose figure is 0"),
        Column("kommuner_without_figure", "integer", nullable=False, description="the kommuner SSB gives no figure for; never read as 0"),
        Column("ssb_marks", "json", nullable=False, description="how many kommuner have each of SSB's marks in place of a figure"),
        Column("sum_over_kommuner", "integer", description="the figures added up by this project, over the kommuner that have one; empty when none has"),
        Column("table_updated", description="when SSB last updated the table"), Column("source_url", nullable=False, description="the table's address in SSB's API"),
        Column("tie_basis", nullable=False, description="label_names_the_section (SSB's own label names it) or project_reading"),
        Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

SECTION_KOSTRA_INDICATOR_KOMMUNE = Table(
    name="section_kostra_indicator_kommune", sources=(FIGURES,),
    description="The same figure for one kommune, as SSB gives it.",
    key=("indicator_id", "region_code"), indexes=(("region_code", "indicator_id"),),
    columns=(
        Column("indicator_id", nullable=False), Column("region_code", nullable=False, description="the kommune's number"), Column("region_name", nullable=False),
        Column("figure", "integer", description="empty when SSB gives none"),
        Column("ssb_mark", description="SSB's mark where there is no figure: '.' , '..' or ':'"),
    ))
TABLES = (SECTION_KOSTRA_INDICATOR, SECTION_KOSTRA_INDICATOR_KOMMUNE)


def run(build: Build, options: Mapping[str, Any]) -> None:
    ties = json.loads(Path(build.input(TIES).path).read_text("utf-8"))
    cells: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in _lines(build.input(FIGURES).path):
        cells[record["table"], record["contents_code"], json.dumps(record["dimensions"], sort_keys=True)].append(record)
    sections: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in build.rows("section"):
        sections[row["document_id"], row["number"]].append(row["id"])

    rows, per_kommune, no_section, no_figures, years_of = [], [], [], [], {}
    for tie in ties["ties"]:
        found = sections.get((tie["document_id"], tie["section_number"]), [])
        if len(found) != 1:   # none, or a number two sections share: nobody chooses between them
            no_section.append(tie["id"])
            continue
        records = cells.get((f"ssb:table:{tie['table']}", tie["contents"], json.dumps(tie["dimensions"], sort_keys=True)), [])
        if not records:
            no_figures.append(tie["id"])
            continue
        years_of[tie["id"]] = {year for r in records for year in r["years"]}
        year = max(years_of[tie["id"]])
        of_kommuner = [{"indicator_id": tie["id"], "region_code": r["region_code"], "region_name": r["region_name"],
                        "figure": r["years"].get(year), "ssb_mark": r["status"].get(year)} for r in records]
        per_kommune += of_kommuner
        figures = [r["figure"] for r in of_kommuner if r["figure"] is not None]
        first = records[0]
        rows.append({
            "id": tie["id"], "section_id": found[0], "document_id": tie["document_id"], "table_number": tie["table"], "table_title": tie["table_title"],
            "table_page": f"https://www.ssb.no/statbank/table/{tie['table']}", "contents_code": tie["contents"], "contents_label": first["contents_label"],
            "dimensions": {name: {"code": code, "label": first["dimension_labels"].get(name)} for name, code in tie["dimensions"].items()},
            "year": year, "kommuner": len(of_kommuner), "kommuner_above_zero": sum(f > 0 for f in figures), "kommuner_zero": figures.count(0),
            "kommuner_without_figure": len(of_kommuner) - len(figures), "ssb_marks": dict(sorted(Counter(r["ssb_mark"] for r in of_kommuner if r["ssb_mark"]).items())),
            "sum_over_kommuner": sum(figures) if figures else None, "table_updated": first["table_updated"], "source_url": first["provenance"]["source_url"],
            "tie_basis": tie["tie_basis"], "link_class": "curated", "review_status": ties["review_status"],
        })
    build.add(SECTION_KOSTRA_INDICATOR, rows)
    build.add(SECTION_KOSTRA_INDICATOR_KOMMUNE, per_kommune)
    if rows:
        build.state(FIGURES, as_of=max(r["year"] for r in rows))

    build.check("kostra indicators: every tie is unreviewed", ties["review_status"] == "unreviewed", f"the file says {ties['review_status']}")
    build.check_none("kostra indicators: every tie says what it rests on", [t["id"] for t in ties["ties"] if t["tie_basis"] not in TIE_BASES])
    build.check_none("kostra indicators: every tie to a section of this build has its figures", no_figures)
    build.check_none("kostra indicators: the figures of an indicator are for one year", [key for key, years in years_of.items() if len(years) != 1])
    build.check_none(f"kostra indicators: an indicator is read for at least {FEWEST_KOMMUNER} kommuner", [f"{r['id']}: {r['kommuner']}" for r in rows if r["kommuner"] < FEWEST_KOMMUNER])
    build.check_none("kostra indicators: a kommune has a figure or SSB's mark, and not both",
                     [f"{r['indicator_id']} {r['region_code']}" for r in per_kommune if (r["figure"] is None) == (r["ssb_mark"] is None)])
    build.check_none("kostra indicators: no figure is below zero", [f"{r['indicator_id']} {r['region_code']}" for r in per_kommune if (r["figure"] or 0) < 0])
    build.notes["kostra_indicators"] = {
        "indicators": len(rows), "sections": len({r["section_id"] for r in rows}), "tables": sorted({r["table_number"] for r in rows}),
        "years": sorted({r["year"] for r in rows}), "ties_with_no_section_in_this_build": no_section,
    }
