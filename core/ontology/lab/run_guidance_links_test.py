"""Draw the sample for the test of the links from rundskriv and veiledere to sections, and count it (issue #152).

    python core/ontology/lab/run_guidance_links_test.py draw GRAPH.json LAWS.tar.bz2 REGULATIONS.tar.bz2 udir_guidance.jsonl --out DIR
    python core/ontology/lab/run_guidance_links_test.py count [--record YYYY-MM-DD]

``draw`` ties the pages to the sections of the build made from the graph and the packs (about a minute and a half), writes the ids
to ``guidance_links_test/sample.json`` when that file is not there, else checks that the draw is the same, and writes
``guidance_links_sample.jsonl`` for the readers into ``DIR``: the passage around each place and the text of the section, in an
order that does not show the group. ``count`` prints the figures from the labels. The draw and the question are described in
``guidance_links_test/README.md``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import QUESTIONS, READERS, files_of, record  # noqa: E402

from run_duty_pattern_test import interval  # noqa: E402

from ogl_publish.citedin import METHOD, METHOD_VERSION, Linker, note_dates  # noqa: E402

HERE = Path(__file__).with_name("guidance_links_test")
SALT = f"guidance-links-test-{METHOD_VERSION}|"
SIZES = {1: {"tied": 60, "too_old": 20}, 2: {"tied": 40, "newly_tied": 20, "too_old": 20}}[METHOD_VERSION]


def order(key: str) -> str:
    return hashlib.sha256((SALT + key).encode()).hexdigest()


def places(linker: Linker, pages: list[Mapping[str, Any]], names: Mapping[str, str]) -> dict[str, dict[str, Any]]:
    """Every section a page is tied to, and every one it is not tied to for its age: ``{page id | section id: place}``."""
    found: dict[str, dict[str, Any]] = {}
    for page in pages:
        linker.too_old.clear()
        rows = [(r["section_id"], r["cited_as"], r["heading"], "tied") for r in linker.tie(page["passages"], page["last_changed"], names)]
        rows += [(section, words, heading, "too_old") for _, section, words, heading in linker.too_old]
        for section, words, heading, group in rows:
            around = next(p["text"] for p in page["passages"] if words in p["text"] and p["heading"] == heading)
            found.setdefault(f"{page['id']}|{section}", {"group": group, "section": section, "words": words, "passage": around, "page": page["page_url"],
                                                         "document": page["document_title"], "page_last_changed": page["last_changed"]})
    return found


def regroup(linker: Linker, found: dict[str, dict[str, Any]]) -> None:
    """Version 1 refused a section changed on any day when another section of the law was moved. Those now tied are a group of their own."""
    for place in found.values():
        moved = linker.moved.get(linker.sources.sections[place["section"]]["document_id"], {})
        days = {day for note in linker.notes.get(place["section"], ()) for day in note_dates(note)[0]}
        if place["group"] == "tied" and any(place["page_last_changed"] < day <= linker.sources.documents[linker.sources.sections[place["section"]]["document_id"]]["in_force_as_of"]
                                            for day in days.intersection(moved)):
            place["group"] = "newly_tied"


def draw(found: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    pools = {group: [key for key, place in found.items() if place["group"] == group] for group in SIZES}
    return {**{group: sorted(pool, key=order)[: SIZES[group]] for group, pool in pools.items()}, "_pool": {group: len(pool) for group, pool in pools.items()}}


def _linker(graph: Path, laws: Path, regulations: Path) -> Linker:
    from ogl_publish.build import Build, Input
    from ogl_publish.steps import changes, lawgraph

    build = Build([Input(name=name, path=str(path), source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata")
                   for name, path in ((lawgraph.INPUT, graph), ("laws_pack", laws), ("regulations_pack", regulations))])
    lawgraph.run(build, {})
    changes.run(build, {})
    return Linker(build.rows("document"), build.rows("section"), build.rows("section_change"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    drawing = commands.add_parser("draw")
    for name in ("graph", "laws", "regulations", "pages"):
        drawing.add_argument(name, type=Path)
    drawing.add_argument("--out", type=Path, required=True)
    commands.add_parser("count").add_argument("--record", metavar="YYYY-MM-DD")
    args = parser.parse_args(argv)
    path = HERE / files_of(METHOD_VERSION).sample
    if args.command == "draw":
        from ogl_publish.steps.rundskrivcomments import UDIR

        linker = _linker(args.graph, args.laws, args.regulations)
        found = places(linker, [json.loads(line) for line in args.pages.read_text("utf-8").splitlines()], UDIR.names)
        regroup(linker, found)
        sample = draw(found)
        if not path.exists():
            path.write_text(json.dumps(sample, ensure_ascii=False, indent=1) + "\n", "utf-8")
        elif sample != json.loads(path.read_text("utf-8")):
            print(f"the draw on these files is not the one in {path.name}", file=sys.stderr)
            return 1
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / "guidance_links_sample.jsonl").open("w", encoding="utf-8") as out:
            for key in sorted((k for group in SIZES for k in sample[group]), key=order):
                section = linker.sources.sections[found[key]["section"]]
                law = linker.sources.documents[section["document_id"]]
                out.write(json.dumps({"id": key, **{k: v for k, v in found[key].items() if k not in ("group", "section")}, "law": law["short_title"] or law["title"],
                                      "law_in_force_from": law["valid_from"], "section_number": section["number"], "section_title": section["title"], "section_text": section["text"]},
                                     ensure_ascii=False) + "\n")
        print(json.dumps(sample["_pool"]))
        return 0
    sample, files, yes = json.loads(path.read_text("utf-8")), files_of(METHOD_VERSION), QUESTIONS[METHOD].yes
    labels = {reader: json.loads((HERE / files.labels[reader]).read_text("utf-8")) for reader in READERS}
    for reader in READERS:
        for group in SIZES:
            right = sum(yes(labels[reader][key]) for key in sample[group])
            print(reader, group, f"{right} of {len(sample[group])}", "95 % range", [round(x, 2) for x in interval(right, len(sample[group]))])
    print("differ on", [key for group in SIZES for key in sample[group] if labels["builder"][key]["same_section"] != labels["second_reader"][key]["same_section"]])
    if args.record and (wrong := record(HERE, METHOD, METHOD_VERSION, {}, args.record)):
        print("\n".join(wrong), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
