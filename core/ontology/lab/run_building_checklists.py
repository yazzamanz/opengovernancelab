"""An answer key from DiBK's national checklists for building permits, and what the law graph has of it (issues #215, #198).

    python core/ontology/lab/run_building_checklists.py copy DIR          the publisher's JSON files -> ogl_ontology/checklists/data/building_permits.json
    python core/ontology/lab/run_building_checklists.py check GRAPH.json --model-drafts FILE --out DIR

``copy`` reads ``ES.json`` … ``TA.json``, one file for each process category, as ``API/{category}`` gave them. It fetches
nothing. It keeps each point's id, owner, name, theme and legal basis word for word, and leaves the guidance texts out.

``check`` looks up what the readings say each wording names. An AI session made them. They are lines of kind
``checklist_reading`` in a file of drafts, which has to be named, as in a build. Nothing here
scores: every figure is k of n, and "in the graph" says that the section is there, not that it is the right basis.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping

from ogl_ontology.checklists import POINTS_FILE, key, readings_by_key, readings_of
from ogl_ontology.duties import METHOD_VERSION, candidates
from ogl_ontology.ids import resolve_legal_ref
from ogl_ontology.lawgraph import LawGraph

HOME = Path(__file__).with_name("building_checklists")
API = "https://sjekkliste-bygg-api.ft.dibk.no/api/sjekkliste/"
CATEGORIES = ("ES", "ET", "FA", "IG", "MB", "NV", "RS", "TA")
PBL = "law:2008-06-27-71"
SAK10, TEK17 = "forskrift:2010-03-26-488", "forskrift:2017-06-19-840"
KINDS = ("place", "document", "local", "outside")
DRAW = "building-checklists-1|"


def wilson(k: int, n: int) -> list[float] | None:
    if not n:
        return None
    z, p = 1.959964, k / n
    mid, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((mid - half) / (1 + z * z / n), 3), round((mid + half) / (1 + z * z / n), 3)]


def share(k: int, n: int) -> dict[str, Any]:
    return {"k": k, "n": n, "interval_95": wilson(k, n)}


# --- the copy -------------------------------------------------------------------------------------------------

def walk(points: Iterable[Mapping[str, Any]]) -> Iterable[Mapping[str, Any]]:
    """Every point, with the points under it (``Undersjekkpunkter``)."""
    for point in points:
        yield point
        yield from walk(point.get("Undersjekkpunkter") or [])


def points_of(files: Mapping[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """One row for each owner, id and legal basis. A point whose basis differs between categories gets a row for each."""
    rows: dict[tuple[str, str, str], dict[str, Any]] = {}
    for category in sorted(files):
        for point in walk(files[category]):
            basis = [{"as_written": b["Lovhjemmel"], "link": b.get("LovhjemmelUrl")} for b in point.get("Lovhjemmel") or []]
            row = rows.setdefault((point["Kommunenummer"], point["Id"], json.dumps(basis)), {
                "owner": point["Kommunenummer"], "id": point["Id"], "name": point["Navn"], "theme": point.get("Tema"),
                "categories": [], "updated": "", "basis": basis})
            if category not in row["categories"]:
                row["categories"].append(category)
            row["updated"] = max(row["updated"], (point.get("Oppdatert") or "")[:10])
    order = {row_key: [int(x) for x in re.findall(r"\d+", row_key[1])] for row_key in rows}
    return [rows[k] for k in sorted(rows, key=lambda k: (k[0] != "974760223", k[0], order[k], rows[k]["categories"]))]


# --- the check ------------------------------------------------------------------------------------------------

def readings(drafts: Path) -> dict[str, Any]:
    """What each wording names, put together from the file of drafts."""
    return readings_of(json.loads(line) for line in drafts.read_text("utf-8").splitlines() if line.strip())


def drawn(points: Iterable[Mapping[str, Any]], n: int = 60) -> list[Mapping[str, Any]]:
    """The control's sample: points with a basis, in the order of a hash of the id."""
    with_basis = {}
    for p in points:
        if p["basis"]:
            with_basis.setdefault(f"{p['owner']}/{p['id']}", p)
    return [with_basis[i] for i in sorted(with_basis, key=lambda i: hashlib.sha256((DRAW + i).encode()).hexdigest())][:n]


def places(reading: Mapping[str, Any]) -> list[tuple[str, str]]:
    return [(c["document"], c["section"]) for c in reading["cites"] if c["what"] == "place" and "section" in c]


def check(graph: LawGraph, nodes: list[dict[str, Any]], points: list[dict[str, Any]], readings: Mapping[str, Any]) -> dict[str, Any]:
    by_key = readings_by_key(readings)
    ledd = Counter(n["section_id"] for n in nodes if n["type"] == "paragraph" and n.get("kind") == "ledd")
    status = {n["id"]: n.get("status") for n in nodes if n["type"] == "section"}
    chapters = {(n["law_id"], str(n.get("number"))) for n in nodes if n["type"] == "chapter"}
    marked = {r["section"] for r in candidates(nodes)["records"]}

    cited: dict[tuple[str, str], dict[str, Any]] = {}
    slips = []
    for reading in readings["readings"]:
        for cite in reading["cites"]:
            if cite["what"] != "place":
                continue
            if "chapter" in cite:
                if (cite["document"], cite["chapter"]) not in chapters:
                    slips.append({"as_written": reading["as_written"], "what": "chapter_not_in_graph"})
                continue
            place = (cite["document"], cite["section"])
            found = graph.find_sections(*place)
            state = "not_in_graph" if not found else "shared_number" if len(found) > 1 else status[found[0]]
            cited.setdefault(place, {"document": place[0], "section": place[1], "status": state, "id": found[0] if len(found) == 1 else None})
            if state != "in_force":
                slips.append({"as_written": reading["as_written"], "what": state})
            elif any(x > ledd[found[0]] for x in cite.get("ledd", [])):
                slips.append({"as_written": reading["as_written"], "what": "ledd_not_in_graph"})
        if reading["link_names"] and reading["link_names"].get("section") and places(reading) and not any(
                (reading["link_names"]["document"], reading["link_names"]["section"]) == p for p in places(reading)):
            slips.append({"as_written": reading["as_written"], "what": "words_and_link_differ", "link_names": reading["link_names"]})

    # our own citation reader, given nothing but the words
    alone = {}
    for reading in readings["readings"]:
        want = set(places(reading))
        if want:
            read = resolve_legal_ref(reading["as_written"])
            got = {(read["law_graph_id"], s) for s in read["sections"]} if read["law_graph_id"] else set()
            for link in reading["links"]:
                alone[(reading["as_written"], link)] = (want, got, read["status"])
    wordings: dict[str, tuple[set, set, str]] = {}
    for (words, _), value in alone.items():
        wordings.setdefault(words, value)

    def group(want: set, got: set) -> str:
        return "all" if want <= got else "some" if want & got else "none"

    by_point = Counter()
    for p in points:
        parts = [alone[key(b)] for b in p["basis"] if key(b) in alone]
        if parts:
            want = {(i, w) for i, x in enumerate(parts) for w in x[0]}
            by_point[group(want, {(i, g) for i, x in enumerate(parts) for g in x[1]})] += 1
    by_kind: dict[str, Counter] = defaultdict(Counter)
    for want, got, _ in wordings.values():
        kinds = {d.split(":")[0] for d, _ in want}
        by_kind["both" if len(kinds) > 1 else kinds.pop()][group(want, got)] += 1

    # what hangs together with plan- og bygningsloven
    linked: set[str] = set()
    documents: set[str] = set()
    for target, sources in graph.incoming.items():
        for _, source in sources:
            a, b = graph.document_of(target), graph.document_of(source)
            if PBL in (a, b) and a != b:
                documents.update((a, b))
                linked.update((graph.section_of(target) or target, graph.section_of(source) or source))
    here = [c for c in cited.values() if c["status"] == "in_force"]
    outside = [c for c in here if c["document"] != PBL]
    laws = [c for c in here if c["document"].startswith("law:")]
    kinds = Counter(c["what"] for p in points for b in p["basis"] for c in by_key[key(b)]["cites"])
    ids = {(p["owner"], p["id"]) for p in points}
    with_section = {(p["owner"], p["id"]) for p in points if any(places(by_key[key(b)]) for b in p["basis"])}
    return {
        "type": "building_checklists_check", "review_status": "unreviewed", "duty_reader_method_version": METHOD_VERSION,
        "summary": {
            "points": len(ids),
            "points_with_a_basis": len({(p["owner"], p["id"]) for p in points if p["basis"]}),
            "points_with_a_section": len(with_section),
            "by_owner": {o: {"points": sum(x[0] == o for x in ids), "with_a_section": sum(x[0] == o for x in with_section)} for o in sorted({x[0] for x in ids})},
            "parts_of_the_bases": {k: kinds[k] for k in KINDS},
            "sections_cited": len(cited),
            "sections_cited_by_document": dict(Counter(c["document"] for c in cited.values()).most_common()),
            "sections_in_the_graph": share(len(here), len(cited)),
            "citation_reader_points": {k: by_point[k] for k in ("all", "some", "none")},
            "citation_reader_wordings": {k: dict(v) for k, v in sorted(by_kind.items())},
            "outside_pbl_in_a_document_linked_to_pbl": share(sum(c["document"] in documents for c in outside), len(outside)),
            "outside_pbl_with_an_own_link_to_pbl": share(sum(c["id"] in linked for c in outside), len(outside)),
            "law_sections_marked_by_the_duty_reader": share(sum(c["id"] in marked for c in laws), len(laws)),
        },
        "slips": sorted(slips, key=lambda s: (s["what"], s["as_written"])),
        "sections": [{**c, "duty_reader": c["id"] in marked} for _, c in sorted(cited.items())],
        "citation_reader_misses": sorted(w for w, (want, got, _) in wordings.items() if not want <= got),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    copy = sub.add_parser("copy")
    copy.add_argument("folder", type=Path)
    copy.add_argument("--read", required=True, help="the day the files were read, YYYY-MM-DD")
    look = sub.add_parser("check")
    look.add_argument("graph", type=Path)
    look.add_argument("--model-drafts", type=Path, required=True, metavar="FILE", help="the file of drafts with the readings")
    look.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "copy":
        raw = {c: (args.folder / f"{c}.json").read_bytes() for c in CATEGORIES}
        files = {c: json.loads(b) for c, b in raw.items()}
        record = {
            "source": "Nasjonale sjekklister for byggesak", "publisher": "Direktoratet for byggkvalitet (DiBK)",
            "address": API, "about": "https://dibk.atlassian.net/wiki/spaces/FB/pages/52136666/Nasjonale+sjekklister+for+byggesak",
            "read": args.read,
            "files": {c: {"sha256": hashlib.sha256(raw[c]).hexdigest(), "points": sum(1 for _ in walk(files[c]))} for c in CATEGORIES},
            "licence": {"claimed": None, "verified": False, "note": "No licence was found on the publisher's pages. Only id, name, theme and "
                        "legal basis are kept, with the source; the guidance texts are left out. The owner decided on 21 Dec 2026 that the lists can be reused and published."},
            "owners": {"974760223": "DiBK", "971526920": "KOSTRA (Statistisk sentralbyrå)", "3205": "Lillestrøm kommune", "3212": "Nesodden kommune"},
            "points": points_of(files),
        }
        POINTS_FILE.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", "utf-8")
        return 0
    data = json.loads(args.graph.read_text("utf-8"))
    record = check(LawGraph(data["nodes"], data["edges"]), data["nodes"], json.loads(POINTS_FILE.read_text("utf-8"))["points"], readings(args.model_drafts))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "building_checklists.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(record["summary"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
