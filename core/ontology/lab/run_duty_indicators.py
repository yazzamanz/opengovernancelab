"""Set Menon 2022's indicators beside the section each measures and the KOSTRA table that has its figure (issue #233).

    python core/ontology/lab/run_duty_indicators.py GRAPH.json --figures ssb_duty_indicators.jsonl --out DIR

``report_requirements/menon2022_indicators.json`` gives the sections, as the report names them.
``report_requirements/menon2022_kostra.json`` gives the tables and the rule that turns one kommune's figure into yes
or no. The script looks each section up in the graph, asks whether the duty reader marks it, and counts kommuner. It
writes ``duty_indicators.json`` into ``DIR``, with counts for the whole country and no kommune by name.

A count answers the question written beside it and no other. It is not a statement that a kommune meets the duty.
Every link is ``review_status: unreviewed``: a person has not read the rows against the report.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping

sys.path.insert(0, str(Path(__file__).parent))

from ogl_ontology.duties import candidates  # noqa: E402
from ogl_ontology.duties.regulations import regulation_candidates  # noqa: E402
from ogl_ontology.lawgraph import LawGraph  # noqa: E402
from run_report_requirements import check_ref, load, marks  # noqa: E402

ANSWERS = ("yes", "no", "cannot_tell", "not_applicable", "no_figure")
RULES = ("yes_no", "above_zero", "all_of", "at_most", "year_after")
LIMITS = (
    "A count answers its own question. It is not Menon's measure, and not a count of kommuner that meet or break the duty.",
    "The kommuner report the figures to SSB themselves.",
    "A kommune without a figure is counted as no_figure and never as no.",
    "A section that is not in the graph is not in the packs of current law read here. That does not say it is repealed.",
)


def answer(rule: Mapping[str, Any], cells: Mapping[str, float | None]) -> str:
    """One kommune's figures under one rule."""
    if rule["kind"] == "all_of" and cells["whole"] == 0:
        return "not_applicable"
    if rule["kind"] == "at_most" and cells["cases"] == 0:
        return "not_applicable"
    figure = cells["figure"]
    if figure is None:
        return "no_figure"
    if rule["kind"] == "yes_no":
        return {1: "yes", 0: "no"}.get(figure, "cannot_tell")
    if rule["kind"] == "above_zero":
        return "yes" if figure > 0 else "no"
    if rule["kind"] == "at_most":
        return "yes" if figure <= rule["limit"] else "no"
    if rule["kind"] == "all_of":
        if cells["whole"] is None:
            return "no_figure"
        return "cannot_tell" if figure > cells["whole"] else "yes" if figure == cells["whole"] else "no"
    if rule["kind"] == "year_after":
        if figure < 1900 or figure == rule["year"]:
            return "cannot_tell"
        return "yes" if figure > rule["year"] else "no"
    raise ValueError(f"unknown rule {rule['kind']!r}")


def count(measure: Mapping[str, Any], figures: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """How many kommuner give each answer. Stops when a cell of the measure is missing or there is more than one year."""
    by_contents = {contents: role for role, contents in measure["contents"].items()}
    kommuner: dict[str, dict[str, float | None]] = {}
    years, ssb_marks, updated = set(), Counter(), set()
    for r in figures:
        if r["table"] != f"ssb:table:{measure['table']}" or r["contents_code"] not in by_contents or r["dimensions"] != measure["dimensions"]:
            continue
        (year, value), = r["years"].items()
        years.add(year)
        updated.add(r["table_updated"])
        role = by_contents[r["contents_code"]]
        kommuner.setdefault(r["region_code"], {})[role] = value
        if role == "figure" and value is None:
            ssb_marks[r["status"].get(year, "no mark")] += 1
    if not kommuner or any(set(cells) != set(measure["contents"]) for cells in kommuner.values()) or len(years) != 1:
        raise ValueError(f"{measure['indicator']}: the figures of table {measure['table']} are not whole")
    counted = Counter(answer(measure["rule"], cells) for cells in kommuner.values())
    return {"year": years.pop(), "table_updated": max(updated), "kommuner": len(kommuner),
            **{a: counted[a] for a in ANSWERS}, "ssb_marks": dict(sorted(ssb_marks.items()))}


def check(nodes: list[dict[str, Any]], edges: list[dict[str, Any]], indicators: Mapping[str, Any], tables: Mapping[str, Any],
          figures: Iterable[Mapping[str, Any]], laws: Mapping[str, str | None] | None = None) -> dict[str, Any]:
    graph, figures = LawGraph(nodes, edges), list(figures)
    marked = {r["section"] for r in [*candidates(nodes)["records"], *regulation_candidates(nodes)["records"]]}
    rows, without_section = [], []
    for row in indicators["indicators"]:
        if not row["refs"]:
            without_section.append(row["id"])
            continue
        sections = []
        for ref in row["refs"]:
            found = check_ref(graph, ref, set(), laws)
            sections.append({"ref": ref, "document": found["document"], "section_number": found["section_number"],
                             "graph_status": found["graph_status"], "section": found["section"],
                             "duty_reader_marks": found["section"] in marked if found["section"] else None})
        measures = [{**m, "count": count(m, figures) if m["rule"] else None} for m in tables["measures"] if m["indicator"] == row["id"]]
        rows.append({"id": row["id"], "requirement": row["requirement"], "as_written": row["as_written"], "where_in_report": row["where_in_report"],
                     "data_source": row["data_source"], "section_from": "report", "review_status": "unreviewed", "sections": sections, "measures": measures})
    refs = [s for r in rows for s in r["sections"] if s["section_number"]]
    distinct = {s["section"]: s["duty_reader_marks"] for s in refs if s["section"]}
    used = [m for r in rows for m in r["measures"]]
    return {
        "type": "duty_indicators", **marks({"menon2022_indicators.json": indicators, "menon2022_kostra.json": tables}),
        "figures": {k: tables[k] for k in ("publisher", "address", "licence")},
        "summary": {
            "indicators": len(indicators["indicators"]), "with_a_section": len(rows), "without_a_section": without_section,
            "with_every_section_in_the_graph": sum(all(s["graph_status"] == "ok" for s in r["sections"]) for r in rows),
            "sections_not_in_the_graph": sorted({f"{s['document']} § {s['section_number']}" for s in refs if s["graph_status"] != "ok"}),
            "sections_in_the_graph": len(distinct), "of_them_marked_by_the_duty_reader": sum(map(bool, distinct.values())),
            "with_a_table": sum(bool(r["measures"]) for r in rows), "with_a_count": sum(any(m["count"] for m in r["measures"]) for r in rows),
            "tables_from": dict(sorted(Counter(m["table_from"] for m in used).items())),
        },
        "rows": rows, "limits": list(LIMITS),
    }


def table(record: Mapping[str, Any]) -> str:
    """The counts as a Markdown table, for the note in docs/lab."""
    lines = ["| Indicator | Section | Question | Table, year | Yes | No | Cannot tell | Does not apply | No figure |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in record["rows"]:
        for m in r["measures"]:
            if m["count"]:
                c = m["count"]
                lines.append(f"| {r['id']} | {r['as_written']} | {m['question']} | {m['table']}, {c['year']} | " + " | ".join(str(c[a]) for a in ANSWERS) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("graph", type=Path)
    parser.add_argument("--figures", type=Path, required=True, help="ssb_duty_indicators.jsonl from python -m ssb_pxweb duty-indicators")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    data = json.loads(args.graph.read_text("utf-8"))
    figures = [json.loads(line) for line in args.figures.read_text("utf-8").splitlines() if line]
    record = check(data["nodes"], data["edges"], load("menon2022_indicators.json"), load("menon2022_kostra.json"), figures)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "duty_indicators.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", "utf-8")
    (args.out / "duty_indicators.md").write_text(table(record), "utf-8")
    print(json.dumps(record["summary"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
