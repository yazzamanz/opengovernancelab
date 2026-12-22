"""Draw the sample for the test of the supervision reader, and count it against the readers' labels (issue #234).

    python core/ontology/lab/run_supervision_test.py draw GRAPH.json --out DIR
    python core/ontology/lab/run_supervision_test.py count GRAPH.json [--record YYYY-MM-DD]

``draw`` writes ``supervision_sample.jsonl`` (the text of each drawn section, in an order that does not show the group) into
``DIR`` and prints the ids, which are kept in ``supervision_test/sample.json``. ``count`` checks that the draw still gives those
ids, reads the labels beside them, sets the reader against DFØ's list of 23 laws, and prints the figures. With ``--record`` it
writes ``supervision_test/counts.json``. The draw and the question are described in ``supervision_test/README.md``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import READERS, files_of, record  # noqa: E402

from run_duty_pattern_test import interval  # noqa: E402

from ogl_ontology.duties import text_of  # noqa: E402
from ogl_ontology.supervision import METHOD, METHOD_VERSION, supervision_powers  # noqa: E402

HERE = Path(__file__).with_name("supervision_test")
SALT = "supervision-test-1|"
SIZES = {"law_supervision": 25, "law_sanction": 25, "unmarked_kommune": 40, "unmarked_other": 30}
GENERAL, UNMARKED = ("law_supervision", "law_sanction"), ("unmarked_kommune", "unmarked_other")
_WORDS = re.compile(r"\btilsyn|mulkt|\bpålegg|(?:overtredelses|brots|lovbrudds)gebyr", re.IGNORECASE)
_KOMMUNE = re.compile(r"\b(?:fylkes)?kommun(?!ik)\w*", re.IGNORECASE)


def order(section_id: str) -> str:
    return hashlib.sha256((SALT + section_id).encode()).hexdigest()


def draw(found: Mapping[str, Any]) -> dict[str, Any]:
    """Every section marked as over a kommune, and a draw from each of the other four groups."""
    marked: dict[str, set[str]] = {}
    for r in found["records"]:
        marked.setdefault(r["section"], set()).add(f"{r['over']}_{r['power']}")
    kommune = {s for s, kinds in marked.items() if any(kind.startswith("kommune") for kind in kinds)}
    pools = {"law_supervision": [s for s, kinds in marked.items() if s not in kommune and "law_supervision" in kinds],
             "law_sanction": [s for s, kinds in marked.items() if s not in kommune and "law_supervision" not in kinds]}
    unmarked = {s: text_of(entry) for s, entry in found["texts"]["sections"].items() if s not in marked}
    unmarked = {s: text for s, text in unmarked.items() if _WORDS.search(text)}
    pools["unmarked_kommune"] = [s for s, text in unmarked.items() if _KOMMUNE.search(text)]
    pools["unmarked_other"] = [s for s in unmarked if s not in set(pools["unmarked_kommune"])]
    return {"over_a_kommune": sorted(kommune), **{group: sorted(pool, key=order)[: SIZES[group]] for group, pool in pools.items()},
            "_pool": {"over_a_kommune": len(kommune), **{group: len(pool) for group, pool in pools.items()}}}


def figures(sample: Mapping[str, Any], labels: Mapping[str, Any]) -> dict[str, dict[str, int]]:
    """Per group: how many sections were read, and how many the reader of the text found to be of each kind."""
    return {group: {"read": len(ids), "kommuneplikt": sum("kommuneplikt" in labels[s]["kinds"] for s in ids),
                    "aktorplikt": sum("aktorplikt" in labels[s]["kinds"] for s in ids), "neither": sum(not labels[s]["kinds"] for s in ids),
                    "a_power_no_kommune_can_meet": sum(labels[s].get("why_not") == "not_a_kommune" for s in ids)}
            for group, ids in sample.items() if not group.startswith("_")}


def scaled_up(sample: Mapping[str, Any], labels: Mapping[str, Any], groups: tuple[str, ...]) -> tuple[float, float, float]:
    """How many sections in the pools of these groups give a power a kommune can meet: the estimate, and the sum of the groups' Wilson ranges."""
    parts = []
    for group in groups:
        yes, read, pool = sum(bool(labels[s]["kinds"]) for s in sample[group]), len(sample[group]), sample["_pool"][group]
        parts.append([share * pool for share in (yes / read, *interval(yes, read))])
    return tuple(sum(column) for column in zip(*parts))


def against_dfo(found: Mapping[str, Any]) -> dict[str, Any]:
    """DFØ's 23 laws: is the section it names marked, or another section of the same law, or none? And as which kind?"""
    records = [r for r in found["records"] if r["power"] == "supervision"]
    rows = []
    for law in json.loads((HERE / "dfo_2024_14_table_3.json").read_text("utf-8"))["laws"]:
        same_law = [r for r in records if r["law"] == law["law"]]
        same_section = [r for r in same_law if r["section_number"].replace(" ", "") == law["section_today"].replace(" ", "")]
        rows.append({"law": law["law"], "name": law["name"], "section": law["section_today"], "found": "section" if same_section else "law" if same_law else "no",
                     "duty_kinds": sorted({r["duty_kind"] for r in same_section or same_law}), "sections_found": sorted({r["section_number"] for r in same_law})})
    return {"laws": rows, "section_found": sum(r["found"] == "section" for r in rows), "only_the_law_found": sum(r["found"] == "law" for r in rows),
            "not_found": sum(r["found"] == "no" for r in rows)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=("draw", "count"))
    parser.add_argument("graph", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--record", metavar="YYYY-MM-DD")
    args = parser.parse_args(argv)
    found = supervision_powers(json.loads(args.graph.read_text("utf-8"))["nodes"])
    sample = draw(found)
    if args.command == "draw":
        if not args.out:
            parser.error("draw needs --out")
        args.out.mkdir(parents=True, exist_ok=True)
        drawn = sorted({s for group, ids in sample.items() if not group.startswith("_") for s in ids}, key=order)
        with (args.out / "supervision_sample.jsonl").open("w", encoding="utf-8") as out:
            for s in drawn:
                entry = found["texts"]["sections"][s]
                out.write(json.dumps({"section": s, "law": entry["law"].get("short_title") or entry["law"].get("title"), "number": entry["section"].get("number"),
                                      "title": entry["section"].get("title"), "text": text_of(entry)}, ensure_ascii=False) + "\n")
        print(json.dumps(sample, ensure_ascii=False, indent=1))
        return 0
    files = files_of(METHOD_VERSION)
    if sample != json.loads((HERE / files.sample).read_text("utf-8")):
        print(f"the draw on this graph is not the one in {files.sample}", file=sys.stderr)
        return 1
    labels = {reader: json.loads((HERE / files.labels[reader]).read_text("utf-8")) for reader in READERS}
    both = [s for group, ids in sample.items() if not group.startswith("_") for s in ids]
    print(json.dumps({"counts": found["counts"], "pool": sample["_pool"], "figures": {reader: figures(sample, labels[reader]) for reader in READERS},
                      "scaled_up": {reader: {"marked_by_general_words": scaled_up(sample, labels[reader], GENERAL), "not_marked": scaled_up(sample, labels[reader], UNMARKED)}
                                    for reader in READERS},
                      "readers_differ_on": [s for s in both if sorted(labels["builder"][s]["kinds"]) != sorted(labels["second_reader"][s]["kinds"])],
                      "dfo_2024_14_table_3": against_dfo(found)}, ensure_ascii=False, indent=1))
    if args.record:
        if wrong := record(HERE, METHOD, METHOD_VERSION, {}, args.record):
            print("\n".join(wrong), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
