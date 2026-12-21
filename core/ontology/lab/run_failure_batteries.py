"""Run the parts of the failure-mode batteries that a program can run (failure_batteries/catalogue.json).

    python core/ontology/lab/run_failure_batteries.py citations            --out DIR   # B-3, no graph
    python core/ontology/lab/run_failure_batteries.py constructions        --out DIR   # B-4, no graph
    python core/ontology/lab/run_failure_batteries.py not-in-force GRAPH.json --as-of 2026-12-21 --out DIR   # B-2
    python core/ontology/lab/run_failure_batteries.py duty-misses  GRAPH.json --out DIR   # B-4
    python core/ontology/lab/run_failure_batteries.py eea-refs     GRAPH.json --out DIR   # B-2

Each command writes one JSON file into DIR and prints its summary. The three graph commands read a full law graph
(core/agents/law_graph_agent/benchmarks/build_corpus_graph.py). Nothing here changes the graph, makes a link or
calls the network. The commands are independent, so QA can give each to its own subagent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ogl_ontology.duties import candidates, duty_statements, names_a_kommune, section_texts, text_of
from ogl_ontology.ids.resolve_legal_ref import resolve_legal_ref

HERE = Path(__file__).with_name("failure_batteries")
SAMPLE_SALT = "failure-battery-1|"
SAMPLE_SIZE = 15

# Forms that hide a kommune duty from the duty reader (F-08). Each is a pattern on the words only.
_KOMMUNE_BODIES = (r"kommunestyret|kommunestyra?|formannskapet|kommunedirektøren|kommunedirektør|kommunerådet|"
                   r"planmyndigheten|planstyresmakta|bygningsmyndigheten|bygningsstyresmakta|"
                   r"barnevernstjenesten|barneverntjenesten|barnevernstenesta|skoleeier|skoleeigar|"
                   r"kontrollutvalget|sosialtjenesten|helse- og omsorgstjenesten|"
                   r"kommunens? \w+tjeneste|den kommunale \w+tjenesten")
HIDING_FORMS: dict[str, re.Pattern[str]] = {
    "kommune_body_as_subject": re.compile(rf"\b(?:{_KOMMUNE_BODIES})\s+(?:skal|plikter|pliktar|har\s+ansvar)", re.IGNORECASE),
    "verb_before_kommune_body": re.compile(rf"\b(?:skal|plikter|pliktar)\s+(?:{_KOMMUNE_BODIES})\b", re.IGNORECASE),
    "passive_duty": re.compile(r"\bskal\s+(?:det\s+)?(?:\w+\s+)?\w+(?:es|ast)\b", re.IGNORECASE),
    "present_tense_duty": re.compile(r"\bkommunen\s+(?:sørger|syter|dekker|ber|betaler|gir|tilbyr)\b", re.IGNORECASE),
    "shared_subject": re.compile(r"\b(?:fylkes)?kommun\w*\s+og\s+(?:staten|helseforetak\w*|\w+)\s+skal\b", re.IGNORECASE),
    "power_kan": re.compile(r"\b(?:fylkes)?kommun(?:en|ane|ene)\s+kan\b", re.IGNORECASE),
}

_EEA = re.compile(r"EØS-avtalen|forordning\s*\((?:EF|EU|EØF)\)|direktiv\s*(?:\d{2,4}/\d+|\((?:EF|EU|EØF)\))|EØS-regler", re.IGNORECASE)


def _load(name: str) -> dict[str, Any]:
    return json.loads((HERE / name).read_text("utf-8"))


def _sections_named(result: Mapping[str, Any]) -> list[str]:
    """The sections the resolver gives: every one of a list or range (issue #253)."""
    return list(result.get("sections") or [])


def citation_outcome(case: Mapping[str, Any]) -> dict[str, Any]:
    result = resolve_legal_ref(case["citation"])
    expect = case["expect"]
    got = {"document": result.get("lov_id"), "sections": _sections_named(result), "status": result.get("status"),
           "candidates": result.get("candidates") or []}
    # candidates is checked where a case expects a shared name (issue #253).
    wrong = [key for key in ("document", "sections", "status", "candidates") if key in expect and got[key] != expect[key]]
    return {"id": case["id"], "group": case["group"], "citation": case["citation"], "passes": not wrong,
            "wrong": wrong, "got": got, "expect": expect, "section_raw": result.get("section_raw")}


def run_citations() -> dict[str, Any]:
    fixture = _load("citation_cases.json")
    outcomes = [citation_outcome(case) for case in fixture["cases"]]
    by_group: dict[str, Counter[str]] = {}
    for o in outcomes:
        by_group.setdefault(o["group"], Counter())["pass" if o["passes"] else "fail"] += 1
    return {
        "type": "failure_battery_citations", "battery": "B-3", "failure_modes": ["F-05", "F-06", "F-07"],
        "review_status": "unreviewed", "fixture_generated_by": fixture["generated_by"],
        "cases": len(outcomes), "pass": sum(o["passes"] for o in outcomes),
        "by_group": {g: dict(c) for g, c in sorted(by_group.items())},
        "failing": [o for o in outcomes if not o["passes"]],
    }


def reader_marks(sentence: str) -> bool:
    """True when the duty reader marks the sentence as a kommune duty, not counting a "not" right after the verb as a no."""
    return bool(duty_statements(sentence))


def construction_outcome(case: Mapping[str, Any]) -> dict[str, Any]:
    marked = reader_marks(case["sentence"])
    right = marked == (case["kommune_duty"] == "yes")
    return {"id": case["id"], "form": case["form"], "kommune_duty": case["kommune_duty"], "reader_marks": marked,
            "right": right, "error": None if right else ("missed" if not marked else "false_mark")}


def run_constructions() -> dict[str, Any]:
    fixture = _load("duty_constructions.json")
    outcomes = [construction_outcome(case) for case in fixture["cases"]]
    return {
        "type": "failure_battery_constructions", "battery": "B-4", "failure_modes": ["F-08", "F-09"],
        "review_status": "unreviewed", "fixture_generated_by": fixture["generated_by"],
        "cases": len(outcomes), "right": sum(o["right"] for o in outcomes),
        "missed": [o["form"] for o in outcomes if o["error"] == "missed"],
        "false_marks": [o["form"] for o in outcomes if o["error"] == "false_mark"],
        "outcomes": outcomes,
    }


def _ordered(ids: Iterable[str]) -> list[str]:
    return sorted(ids, key=lambda s: hashlib.sha256((SAMPLE_SALT + s).encode()).hexdigest())


def run_not_in_force(nodes: list[Mapping[str, Any]], as_of: str) -> dict[str, Any]:
    """Laws the duty reader reads whose own in-force date is missing or after ``as_of`` (F-04)."""
    found = candidates(nodes)
    texts = found["texts"]
    marked = Counter(r["law"] for r in found["records"])
    sections_per_law = Counter(e["section"]["law_id"] for e in texts["sections"].values())
    rows = []
    for law_id, law in sorted(texts["laws"].items()):
        valid_from = law.get("valid_from")
        if valid_from and valid_from <= as_of:
            continue
        rows.append({"law": law_id, "title": law.get("short_title") or law.get("title"), "valid_from": valid_from,
                     "date_in_force_raw": law.get("date_in_force_raw"), "sections_read_as_in_force": sections_per_law[law_id],
                     "duty_candidates": marked[law_id],
                     "why": "in force later" if valid_from else "no single in-force date; read the raw text"})
    rows.sort(key=lambda r: (-r["duty_candidates"], -r["sections_read_as_in_force"], r["law"]))
    return {
        "type": "failure_battery_not_in_force", "battery": "B-2", "failure_modes": ["F-04"], "as_of": as_of,
        "review_status": "unreviewed",
        "laws_read": len(texts["laws"]), "laws_without_a_past_in_force_date": len(rows),
        "of_them_with_duty_candidates": sum(1 for r in rows if r["duty_candidates"]),
        "duty_candidates_in_them": sum(r["duty_candidates"] for r in rows),
        "laws": rows,
        "how_to_read": "A row is not a fault by itself: old laws often have prose in-force text. Check the rows with duty "
                       "candidates against Lovdata's dateInForce by hand. law:2025-06-20-81 (new forvaltningslov, in force 2027) "
                       "must not be read as current on 2026-12-21.",
    }


def hiding_forms(text: str) -> list[str]:
    return [name for name, pattern in HIDING_FORMS.items() if pattern.search(text)]


def run_duty_misses(nodes: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Sections in force that the reader does not mark, by the form that may hide a kommune duty (F-08)."""
    found = candidates(nodes)
    texts = found["texts"]
    marked = {r["section"] for r in found["records"]}
    by_form: dict[str, list[str]] = {name: [] for name in HIDING_FORMS}
    none_found = 0
    for section_id, entry in texts["sections"].items():
        if section_id in marked:
            continue
        text = text_of(entry)
        forms = hiding_forms(text)
        if not forms and not names_a_kommune(text):
            continue
        if not forms:
            none_found += 1
        for form in forms:
            by_form[form].append(section_id)
    by_law: dict[str, Counter[str]] = {}
    for form, ids in by_form.items():
        for section_id in ids:
            by_law.setdefault(texts["sections"][section_id]["section"]["law_id"], Counter())[form] += 1
    top_laws = sorted(by_law.items(), key=lambda item: -sum(item[1].values()))[:15]
    return {
        "type": "failure_battery_duty_misses", "battery": "B-4", "failure_modes": ["F-08", "F-09"],
        "review_status": "unreviewed",
        "sections_read": len(texts["sections"]), "sections_marked": len(marked),
        "unmarked_by_form": {form: len(ids) for form, ids in by_form.items()},
        "unmarked_naming_a_kommune_with_no_form": none_found,
        "laws_with_most_unmarked_forms": [{"law": law, "forms": dict(c)} for law, c in top_laws],
        "sample_to_read_by_hand": {form: _ordered(ids)[:SAMPLE_SIZE] for form, ids in by_form.items()},
        "how_to_read": "Counts are of sections, a section can show several forms. power_kan is listed so the reader is not "
                       "widened to powers by mistake (F-09). The body forms left after version 2 of the "
                       "reader were read by hand and are not the kommune's duty. Read the samples; the counts alone say nothing about precision.",
    }


def run_eea_refs(nodes: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Sections in force whose words name the EEA Agreement or an EU act (F-19)."""
    texts = section_texts(nodes)
    hits = [section_id for section_id, entry in texts["sections"].items() if _EEA.search(text_of(entry))]
    per_law = Counter(texts["sections"][s]["section"]["law_id"] for s in hits)
    return {
        "type": "failure_battery_eea_refs", "battery": "B-2", "failure_modes": ["F-19"], "review_status": "unreviewed",
        "sections_read": len(texts["sections"]), "sections_naming_eea_law": len(hits),
        "laws_with_most": [{"law": law, "sections": n} for law, n in per_law.most_common(15)],
        "sample_to_open_on_the_portal": _ordered(hits)[:SAMPLE_SIZE],
        "how_to_read": "This counts words only; ogl_ontology.lawgraph.eu_acts counts the EU acts Lovdata links. Open three sampled sections on the portal. Pass: the page says EEA law also governs the section and "
                       "that the graph does not hold that text.",
    }


def _nodes(path: str) -> list[Mapping[str, Any]]:
    return json.loads(Path(path).read_text("utf-8"))["nodes"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("citations", "constructions"):
        sub.add_parser(name).add_argument("--out", required=True)
    for name in ("not-in-force", "duty-misses", "eea-refs"):
        p = sub.add_parser(name)
        p.add_argument("graph")
        p.add_argument("--out", required=True)
        if name == "not-in-force":
            p.add_argument("--as-of", required=True)
    args = parser.parse_args(argv)
    if args.command == "citations":
        record = run_citations()
    elif args.command == "constructions":
        record = run_constructions()
    elif args.command == "not-in-force":
        record = run_not_in_force(_nodes(args.graph), args.as_of)
    elif args.command == "duty-misses":
        record = run_duty_misses(_nodes(args.graph))
    else:
        record = run_eea_refs(_nodes(args.graph))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{record['type']}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", "utf-8")
    summary = {k: v for k, v in record.items() if not isinstance(v, (list, dict)) or k in ("by_group", "unmarked_by_form", "missed", "false_marks")}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
