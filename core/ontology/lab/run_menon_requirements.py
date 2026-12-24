"""How many of the 40 requirements in KS/Menon report 143/2026 the law graph finds, and why it misses the rest (issue #232).

    python core/ontology/lab/run_menon_requirements.py GRAPH.json --out DIR [--comments helsedirektoratet_commentaries.jsonl]

``report_requirements/menon2026_in_circulars.json`` says which of them rest on a circular that has since been read, and the
script gives the count with those taken in beside the count in laws and regulations, never in its place.

``report_requirements/menon2026_requirements.json`` holds the 40 measures with the legal basis as the report writes it.
Every part of a basis is one of four kinds, set when the words were read and not by this script: a **place** (a section
or chapter of a named law), a **document** (a law is named, the rule is only described), something **outside** laws and
regulations (a circular, a guide, an agreement, a practice), or **unnamed** rules. The script looks each part up and
puts each requirement in one of four groups by rule:

* ``found``: every part is a place, and the graph has each section, ledd, letter and chapter exactly once.
* ``found_in_part``: at least one place is found, and at least one part is not a place the graph has.
* ``document_only``: no place is found, but the graph has a law or regulation the basis names.
* ``not_found``: the graph has nothing the basis names.

It also asks what our own citation reader makes of the same words with no help, whether the report's two tables agree
where both give a place, and what in the graph hangs on the places found. All are counts. Nothing is scored, and
"found" says that the text is in the graph, not that the report is right about it.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping

from ogl_ontology.duties import METHOD_VERSION, candidates
from ogl_ontology.ids import resolve_legal_refs
from ogl_ontology.lawgraph import LawGraph
from ogl_ontology.services import read_drafts

FIXTURE = Path(__file__).with_name("report_requirements") / "menon2026_requirements.json"
IN_CIRCULARS = FIXTURE.with_name("menon2026_in_circulars.json")
OUTCOMES = ("found", "found_in_part", "document_only", "not_found")
KINDS = ("place", "document", "outside", "unnamed")
LIMITS = (
    "The rows were copied from the report and read into places by an AI session; no person has checked them.",
    "Forty requirements are the ones KS's own reports asked to change. They are not a random sample, and the count is no "
    "recall figure for the graph as a whole.",
    "The report says its bases are made by AI and must be checked. A place found is not a statement that it is the right one.",
    "References are those Lovdata's source links. One written in running text without a link may be missing.",
    "The graph holds current laws and central regulations. 'Not found' is about these packs, never that a rule is repealed.",
)


class Places:
    """The parts of a graph file that say whether a section, a ledd, a letter or a chapter is there."""

    def __init__(self, nodes: Iterable[Mapping[str, Any]], edges: Iterable[Mapping[str, Any]]):
        nodes, edges = list(nodes), list(edges)
        self.graph = LawGraph(nodes, edges)
        self.titles = {n["id"]: f"{n.get('title') or ''} {n.get('short_title') or ''}".lower()
                       for n in nodes if n["type"] in ("law", "forskrift")}
        self.status = {n["id"]: n.get("status") for n in nodes if n["type"] == "section"}
        self.parts: dict[str, list[str]] = defaultdict(list)
        self.chapters: dict[tuple[str, str], list[str]] = defaultdict(list)
        parents: dict[str, str | None] = {}
        self.in_chapter: dict[str, list[str]] = defaultdict(list)
        for n in nodes:
            if n["type"] == "paragraph" and n.get("section_id"):
                self.parts[n["section_id"]].append(str(n.get("kind") or ""))
            elif n["type"] == "chapter":
                self.chapters[(n["law_id"], str(n.get("number")).lower())].append(n["id"])
                parents[n["id"]] = n.get("parent_chapter_id")
        for n in nodes:
            chapter = n.get("chapter_id") if n["type"] == "section" else None
            seen: set[str] = set()
            while chapter and chapter not in seen:
                self.in_chapter[chapter].append(n["id"])
                seen.add(chapter)
                chapter = parents.get(chapter)

    def find(self, document: str, place: Mapping[str, Any]) -> dict[str, Any]:
        """One place: its ``status`` and the sections it covers (all sections of a chapter)."""
        out = {**place, "document": document, "sections": []}
        if document not in self.graph.documents:
            return {**out, "status": "document_not_in_graph"}
        if "chapter" in place:
            found = self.chapters.get((document, place["chapter"].lower()), [])
            if len(found) == 1:
                out["sections"] = sorted(self.in_chapter[found[0]])
                out["chapter_id"] = found[0]
            return {**out, "status": "found" if len(found) == 1 else "chapter_ambiguous" if found else "chapter_not_found"}
        found = self.graph.find_sections(document, place["section"])
        if len(found) != 1:
            return {**out, "status": "section_ambiguous" if found else "section_not_found"}
        out["sections"] = found
        if self.status.get(found[0]) != "in_force":
            return {**out, "status": "section_not_in_force"}
        kinds = self.parts[found[0]]
        if any(n > kinds.count("ledd") for n in place.get("ledd", [])):
            return {**out, "status": "ledd_not_found"}
        if place.get("letter") and kinds.count(f"punkt:{place['letter']}.") != 1:
            return {**out, "status": "letter_not_found"}
        return {**out, "status": "found"}

    def titled(self, words: Iterable[str]) -> list[str]:
        """Documents whose title holds one of the words."""
        asked = [w.lower() for w in words]
        return sorted(d for d, title in self.titles.items() if any(w in title for w in asked))

    def hangs_on(self, targets: Iterable[str], own: Iterable[str]) -> dict[str, set[str]]:
        """The other documents that refer to the targets, and those issued under them by their own header."""
        refer: set[str] = set()
        issued: set[str] = set()
        for target in targets:
            for relation, source in self.graph.incoming.get(target, []):
                document = self.graph.document_of(source)
                if document and document not in own:
                    refer.add(document)
                    if relation == "ISSUED_UNDER":
                        issued.add(document)
        return {"refer": refer, "issued": issued}


def check_cite(places: Places, cite: Mapping[str, Any]) -> dict[str, Any]:
    """One part of a basis, looked up. ``reason`` is None when it is a place the graph has."""
    out: dict[str, Any] = {k: cite[k] for k in ("quote", "what", "document", "source_kind") if k in cite}
    if cite["what"] == "place":
        out["places"] = [places.find(cite["document"], p) for p in cite["places"]]
        bad = [p["status"] for p in out["places"] if p["status"] != "found"]
        out["reason"] = bad[0] if bad else None
    elif cite["what"] == "document":
        out["reason"] = "no_place_stated" if cite["document"] in places.graph.documents else "document_not_in_graph"
    elif cite["what"] == "outside":
        out["title_hits"] = places.titled(cite["look_for"])
        out["reason"] = "title_to_read_by_hand" if out["title_hits"] else "not_a_law_or_regulation"
    else:
        out["reason"] = "no_document_named"
    return out


def outcome(cites: list[Mapping[str, Any]]) -> str:
    places = [p for c in cites if c["what"] == "place" for p in c["places"]]
    if any(p["status"] == "found" for p in places):
        return "found" if all(c["reason"] is None for c in cites) else "found_in_part"
    named = any(c["reason"] == "no_place_stated" for c in cites) or any(
        p["status"] != "document_not_in_graph" for p in places)
    return "document_only" if named else "not_found"


def covered(cites: Iterable[Mapping[str, Any]]) -> set[str]:
    return {s for c in cites for p in c.get("places", []) if p["status"] == "found" for s in p["sections"]}


def two_tables(first: list[Mapping[str, Any]], second: list[Mapping[str, Any]]) -> str:
    """Do the sections appendix C and table 3-6 give agree? Compared only when both give a place the graph has."""
    a, b = covered(first), covered(second)
    if not a or not b:
        return "not_comparable"
    if a == b:
        return "same_sections"
    if a <= b or b <= a:
        return "one_inside_the_other"
    return "overlap" if a & b else "no_section_in_common"


def as_read(place: Mapping[str, Any]) -> str:
    """One place as words, ledd and letter included. The graph numbers a point "kap6.3.6"; the reader calls it a point."""
    if "point" in place:
        return f"point {place['point']}"
    if "chapter" in place:
        return f"chapter {place['chapter'].lower()}"
    if place["section"].startswith("kap"):
        return f"point {place['section'].removeprefix('kap')}"
    return (f"§ {place['section'].lower()}" + (f" ledd {', '.join(map(str, place['ledd']))}" if place.get("ledd") else "")
            + (f" letter {place['letter']}" if place.get("letter") else ""))


def reader_alone(as_written: str, cites: Iterable[Mapping[str, Any]], laws: Mapping[str, str | None] | None,
                 names: list | None, regulations: list | None = None) -> dict[str, Any] | None:
    """What ``resolve_legal_refs`` reads from the whole basis, against the places in it. None when no place is stated.

    A place counts as read only with the right document, ledd and letter. ``not_in_the_basis`` is a place read that the
    basis does not have, and ``unread`` the words the reader itself says it did not read."""
    wanted = {(c["document"], as_read(p)) for c in cites if c["what"] == "place" for p in c["places"]}
    if not wanted:
        return None
    read = resolve_legal_refs(as_written, laws, names, regulations)
    got = {(r["law_graph_id"], as_read(p)) for r in read["refs"] if r["law_graph_id"] for p in r["places"]}
    return {"status": [r["status"] for r in read["refs"]] or ["unparsed"], "read": sorted(f"{d} {s}" for d, s in got & wanted),
            "missed": sorted(f"{d} {s}" for d, s in wanted - got), "not_in_the_basis": sorted(f"{d} {s}" for d, s in got - wanted),
            "ambiguous": [{"candidates": r["candidates"], "places": [as_read(p) for p in r["places"]]} for r in read["refs"] if r["candidates"]],
            "unread": read["unread"], "result": "all" if wanted <= got else "some" if wanted & got else "none"}


def check(nodes: list[dict[str, Any]], edges: list[dict[str, Any]], fixture: Mapping[str, Any],
          comments: Iterable[Mapping[str, Any]] | None = None, services: Mapping[str, Any] | None = None,
          laws: Mapping[str, str | None] | None = None, names: list | None = None,
          regulations: list | None = None) -> dict[str, Any]:
    places = Places(nodes, edges)
    duty = {r["section"] for r in candidates(nodes)["records"]}
    commented: Counter[str] | None = None if comments is None else Counter(c["section_id"] for c in comments)
    by_ref: dict[tuple[str, str], set[str]] = defaultdict(set)
    for entry in (services or {"service_types": ()})["service_types"]:
        for basis in entry["legal_basis"]:
            lov_id, _, number = basis["ref"].removeprefix("LOV-").partition(" § ")
            by_ref[(f"law:{lov_id}", number.replace(" ", "").lower())].add(entry["id"])
    rows = []
    for row in fixture["requirements"]:
        cites = [check_cite(places, c) for c in row["cites"]]
        found = [p for c in cites for p in c.get("places", []) if p["status"] == "found"]
        sections = sorted(covered(cites))
        own = {p["document"] for p in found}
        hangs = places.hangs_on([*sections, *(p["chapter_id"] for p in found if "chapter_id" in p)], own)
        numbered = [(s, places.graph.sections[s]) for s in sections]
        out = {k: row[k] for k in ("id", "number", "group", "measure", "as_written", "page")}
        out.update(
            outcome=outcome(cites),
            reasons=sorted({c["reason"] for c in cites if c["reason"]}),
            cites=cites,
            citation_reader_alone=reader_alone(row["as_written"], row["cites"], laws, names, regulations),
            on_the_places_found=None if not sections else {
                "sections": len(sections),
                "other_laws_that_refer": sum(places.graph.documents[d]["type"] == "law" for d in hangs["refer"]),
                "other_regulations_that_refer": sum(places.graph.documents[d]["type"] == "forskrift" for d in hangs["refer"]),
                "issued_under_them": len(hangs["issued"]),
                "health_directorate_comments": None if commented is None else sum(commented[s] for s in sections),
                "proposed_service_types": None if services is None else sorted({t for _, s in numbered for t in by_ref.get((s["document"], str(s["number"]).lower()), ())}),
            })
        if "table_3_6" in row:
            second = [check_cite(places, c) for c in row["table_3_6"]["cites"]]
            out["table_3_6"] = {**{k: row["table_3_6"][k] for k in ("candidate", "as_written", "page")}, "cites": second,
                                "outcome": outcome(second), "against_appendix_c": two_tables(cites, second)}
        rows.append(out)
    return {"type": "menon2026_requirements_check", "source": fixture["source"], "address": fixture["address"],
            "publisher": fixture["publisher"], "licence": fixture["licence"],
            "review_status": fixture["review_status"], "generated_by": fixture["generated_by"], "reviewed_by": fixture["reviewed_by"],
            "summary": summarise(rows, duty, places), "rows": rows, "limits": list(LIMITS)}


def count(values: Iterable[str], order: Iterable[str]) -> dict[str, int]:
    """How many of each, zeros included, in the given order."""
    counted = Counter(values)
    return {k: counted[k] for k in order}


def summarise(rows: list[dict[str, Any]], duty: set[str], places: Places) -> dict[str, Any]:
    cites = [c for r in rows for c in r["cites"]]
    stated = [p for c in cites if c["what"] == "place" for p in c["places"]]
    named = {s for p in stated if p["status"] == "found" and "section" in p and p["document"].startswith("law:") for s in p["sections"]}
    alone = [r["citation_reader_alone"] for r in rows if r["citation_reader_alone"]]
    twice = [r["table_3_6"] for r in rows if "table_3_6" in r]
    hanging = [r["on_the_places_found"] for r in rows if r["on_the_places_found"]]
    return {
        "requirements": len(rows),
        "by_outcome": count((r["outcome"] for r in rows), OUTCOMES),
        "ids_by_outcome": {o: [r["number"] for r in rows if r["outcome"] == o] for o in OUTCOMES},
        "found_in_table_3_6_and_not_in_appendix_c": [r["number"] for r in rows if r["outcome"] != "found"
                                                     and r.get("table_3_6", {}).get("outcome") == "found"],
        "outcome_by_group": {g: count((r["outcome"] for r in rows if r["group"] == g), OUTCOMES)
                             for g in dict.fromkeys(r["group"] for r in rows)},
        "why_not_fully_found": dict(sorted(Counter(x for r in rows for x in r["reasons"]).items())),
        "parts_of_a_basis": count((c["what"] for c in cites), KINDS),
        "outside_by_kind": dict(sorted(Counter(c["source_kind"] for c in cites if c["what"] == "outside").items())),
        "places_stated": len(stated),
        "places_by_status": dict(sorted(Counter(p["status"] for p in stated).items())),
        "citation_reader_alone": {"requirements_with_a_place": len(alone), **count((a["result"] for a in alone), ("all", "some", "none")),
                                  "status": dict(sorted(Counter(s for a in alone for s in a["status"]).items())),
                                  "numbers": {k: [r["number"] for r in rows if (r["citation_reader_alone"] or {}).get("result") == k]
                                              for k in ("all", "some", "none")},
                                  "with_words_unread": [r["number"] for r in rows if (r["citation_reader_alone"] or {}).get("unread")],
                                  "with_a_place_not_in_the_basis": [r["number"] for r in rows if (r["citation_reader_alone"] or {}).get("not_in_the_basis")]},
        "table_3_6_against_appendix_c": dict(sorted(Counter(t["against_appendix_c"] for t in twice).items())),
        "requirements_whose_places_have": {
            "a_referring_document": sum(bool(h["other_laws_that_refer"] + h["other_regulations_that_refer"]) for h in hanging),
            "a_regulation_issued_under_them": sum(bool(h["issued_under_them"]) for h in hanging),
            "a_health_directorate_comment": None if any(h["health_directorate_comments"] is None for h in hanging)
            else sum(bool(h["health_directorate_comments"]) for h in hanging),
            "a_proposed_service_type": None if any(h["proposed_service_types"] is None for h in hanging)
            else sum(bool(h["proposed_service_types"]) for h in hanging),
        },
        "law_sections_named_by_number": len(named),
        "of_them_marked_by_the_duty_reader": len(named & duty),
        "marked": sorted(f"{places.graph.sections[s]['document']} § {places.graph.sections[s]['number']}" for s in named & duty),
        "duty_reader_method_version": METHOD_VERSION,
    }


def with_circulars(rows: Iterable[Mapping[str, Any]], held: Mapping[str, Any]) -> dict[str, Any]:
    """The same count when the circulars that are read are taken in (issue #152): the outcome in laws and regulations is kept as it is.

    A requirement becomes ``found`` when the circular's part is held in full and every place it cites is in the graph, and
    ``found_in_part`` when a part of what it rests on is read. None gets a lower outcome than before."""
    by_number = {h["number"]: h["held"] for h in held["requirements"]}
    after = {}
    for r in rows:
        places = [c for c in r["cites"] if c["what"] == "place"]
        whole = by_number.get(r["number"]) == "in_full" and all(c["reason"] is None for c in places)
        after[r["number"]] = r["outcome"] if r["outcome"] == "found" or r["number"] not in by_number else "found" if whole else "found_in_part"
    return {"by_outcome": count(after.values(), OUTCOMES), "ids_by_outcome": {o: [n for n, x in after.items() if x == o] for o in OUTCOMES},
            "changed": {r["number"]: [r["outcome"], after[r["number"]]] for r in rows if r["outcome"] != after[r["number"]]}}


def table(record: Mapping[str, Any]) -> str:
    """The rows as a Markdown table, for the note in docs/lab."""
    lines = ["| Nr | Basis as the report writes it | Page | Outcome | Why not fully | Refer (laws / regulations) | Issued under |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in record["rows"]:
        h = r["on_the_places_found"]
        lines.append(f"| {r['number']} | {r['as_written']} | {r['page']} | {r['outcome'].replace('_', ' ')} | "
                     f"{', '.join(x.replace('_', ' ') for x in r['reasons']) or '–'} | "
                     + (f"{h['other_laws_that_refer']} / {h['other_regulations_that_refer']} | {h['issued_under_them']} |" if h else "– | – |"))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("graph", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--comments", type=Path, help="helsedirektoratet_commentaries.jsonl, to count comments on the sections found")
    parser.add_argument("--model-drafts", type=Path, help="the file of drafts with the proposed service types, to name those read from the sections found")
    args = parser.parse_args(argv)
    data = json.loads(args.graph.read_text("utf-8"))
    comments = None if args.comments is None else [json.loads(line) for line in args.comments.read_text("utf-8").splitlines() if line]
    record = check(data["nodes"], data["edges"], json.loads(FIXTURE.read_text("utf-8")), comments,
                   None if args.model_drafts is None else read_drafts(args.model_drafts))
    record["with_circulars"] = with_circulars(record["rows"], json.loads(IN_CIRCULARS.read_text("utf-8")))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "menon2026_requirements.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", "utf-8")
    (args.out / "menon2026_requirements.md").write_text(table(record), "utf-8")
    print(json.dumps({**record["summary"], "with_circulars": record["with_circulars"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
