"""Check the law graph and the duty reader against the requirements outside reports name (issues #232, #214, #216).

    python core/ontology/lab/run_report_requirements.py GRAPH.json --out DIR

The fixtures are in ``report_requirements/`` beside this script: the 40 indicators of Menon 46/2022 table 7.1,
the 13 candidate changes of Menon 143/2026, and the counts of kommune duties other reports give. For each section
an indicator or candidate cites, the runner asks the graph whether it is there as exactly one section, whether the
duty reader marks it, and how many other laws and regulations refer to it. It writes ``report_requirements.json``
into ``DIR``.

What the record says is what the graph and the reader do with these sections. It does not say a requirement is met,
and it does not say the reports are right. ``requirements.json`` in the same folder lists which need each number
speaks to.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping

from ogl_ontology.duties import METHOD_VERSION, candidates
from ogl_ontology.ids import resolve_legal_ref
from ogl_ontology.lawgraph import LawGraph, referring_to

HERE = Path(__file__).with_name("report_requirements")
LIMITS = (
    "The fixtures were typed from the reports by an AI session and carry review_status 'unreviewed' until a person "
    "named in reviewed_by has checked them. A person should check a row before it is cited.",
    "Menon 2022 names some duties by law and chapter, not by section. Those rows are reported as having no section.",
    "Some indicators cite acts that have since been replaced: barnevernloven 1992 (now 2021) and the 2006 regulation to "
    "opplæringslova (the new opplæringslova of 2023 has its own). They show where the law has moved on, not a fault in the graph.",
    "The duty reader reads laws only. A cited section of a regulation can be found in the graph but never marked, so the "
    "share marked is counted over sections of laws.",
    "A section the duty reader does not mark may still hold a duty: a passive that names nobody ('skal saken forelegges') is not read.",
    "Menon 2026's candidates are proposals to change the law, not a list of duties. Of the 9 sections of law they cite, plan- og bygningsloven "
    "§§ 11-9, 11-10, 11-11 and 12-7 give a power ('kan') and forvaltningsloven § 28 says who hears an appeal. A duty reader should not mark those.",
    "Forty indicators are not a random sample of kommune duties. They are those Menon could measure.",
)


def load(name: str) -> dict[str, Any]:
    return json.loads((HERE / name).read_text("utf-8"))


def interval(hits: int, of: int) -> list[float] | None:
    """Wilson's 95 per cent interval for a share."""
    if not of:
        return None
    z, p = 1.96, hits / of
    centre, half = p + z * z / (2 * of), z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    return [round(max(0.0, (centre - half) / (1 + z * z / of)), 3), round(min(1.0, (centre + half) / (1 + z * z / of)), 3)]


def check_ref(graph: LawGraph, ref: str, duty_sections: set[str], laws: Mapping[str, str | None] | None) -> dict[str, Any]:
    """What the graph and the duty reader do with one cited section or law."""
    resolved = resolve_legal_ref(ref, laws)
    record = referring_to(graph, ref, laws)
    query = record["query"]
    section = query.get("section")
    return {
        "ref": ref,
        "resolves_as": resolved["status"],
        "document": query["document"],
        "section_number": query["section_number"],
        "graph_status": query["status"],
        "section": section,
        "duty_candidate": (section in duty_sections) if section and str(query["document"]).startswith("law:") else None,
        "referring_laws": record["totals"].get("referring_laws"),
        "referring_regulations": record["totals"].get("referring_regulations"),
    }


def check_rows(graph: LawGraph, rows: Iterable[Mapping[str, Any]], duty_sections: set[str],
               laws: Mapping[str, str | None] | None) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        refs = [check_ref(graph, ref, duty_sections, laws) for ref in row.get("refs") or []]
        out.append({"id": row["id"], "as_written": row.get("as_written"), "ref_kind": row.get("ref_kind", "section"),
                    "refs": refs, "status": "no_section_stated" if not refs else
                    ("all_found" if all(r["graph_status"] == "ok" for r in refs) else "not_all_found")})
    return out


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    refs = [r for row in rows for r in row["refs"]]
    found = sorted({r["section"] for r in refs if r["section"]})
    sections = sorted({r["section"] for r in refs if r["section"] and str(r["document"]).startswith("law:")})
    marked = sorted({r["section"] for r in refs if r["duty_candidate"]})
    return {
        "rows": len(rows),
        "rows_by_status": dict(sorted(Counter(row["status"] for row in rows).items())),
        "refs": len(refs),
        "refs_by_graph_status": dict(sorted(Counter(r["graph_status"] for r in refs).items())),
        "sections_found": len(found),
        "sections_found_in_laws": len(sections),
        "sections_the_duty_reader_marks": len(marked),
        "share_marked": round(len(marked) / len(sections), 3) if sections else None,
        "share_marked_interval_95": interval(len(marked), len(sections)),
        "law_sections_not_marked": sorted(set(sections) - set(marked)),
    }


FIXTURES = ("menon2022_indicators.json", "menon2026_candidates.json", "external_counts.json", "requirements.json")
MARK = ("generated_by", "review_status", "reviewed_by")


def marks(fixtures: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Who made each fixture and whether a person has checked it (AGENTS.md rule 4), copied into the record.

    The record is ``unreviewed`` while any fixture is.
    """
    by_file = {name: {key: data.get(key) for key in MARK} for name, data in fixtures.items()}
    reviewed = bool(by_file) and all(m["review_status"] == "reviewed" and m["reviewed_by"] for m in by_file.values())
    return {"review_status": "reviewed" if reviewed else "unreviewed", "fixtures": by_file}


def check(nodes: list[dict[str, Any]], edges: list[dict[str, Any]], indicators: Mapping[str, Any], menon2026: Mapping[str, Any],
          counts: Mapping[str, Any], laws: Mapping[str, str | None] | None = None,
          requirements: Mapping[str, Any] | None = None) -> dict[str, Any]:
    graph = LawGraph(nodes, edges)
    found = candidates(nodes)
    duty_sections = {r["section"] for r in found["records"]}
    m22 = check_rows(graph, indicators["indicators"], duty_sections, laws)
    m26 = check_rows(graph, menon2026["candidates"], duty_sections, laws)
    return {
        "type": "report_requirements_check",
        **marks({name: data for name, data in zip(FIXTURES, (indicators, menon2026, counts, requirements)) if data is not None}),
        "duty_reader_method_version": METHOD_VERSION,
        "menon2022_indicators": {"summary": summarise(m22), "rows": m22},
        "menon2026_candidates": {"summary": summarise(m26), "rows": m26},
        "counts_side_by_side": {
            "ours": {"candidate_sections": found["report"]["candidate_sections"], "laws_with_a_candidate": found["report"]["laws_with_a_candidate"],
                     "what_it_is": "sections whose words put a duty on a kommune, current laws only, no regulations"},
            "others": [{k: c[k] for k in ("id", "what", "value", "qualifier", "source", "left_out")} for c in counts["counts"]],
            "note": "The counts measure different things. None is the right one; the difference is what #214 asks to explain.",
        },
        "limits": list(LIMITS),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("graph", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    data = json.loads(args.graph.read_text("utf-8"))
    result = check(data["nodes"], data["edges"], load("menon2022_indicators.json"), load("menon2026_candidates.json"),
                   load("external_counts.json"), requirements=load("requirements.json"))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report_requirements.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps({k: result[k]["summary"] for k in ("menon2022_indicators", "menon2026_candidates")}
                     | {"ours": result["counts_side_by_side"]["ours"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
