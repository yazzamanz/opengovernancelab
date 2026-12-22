"""Draw the sample for the test of the duty reader on regulations, and count it against the readers' labels (issue #122).

    python core/ontology/lab/run_duty_regulation_test.py draw GRAPH.json --out DIR
    python core/ontology/lab/run_duty_regulation_test.py count GRAPH.json --out DIR [--record YYYY-MM-DD]

``draw`` writes ``duty_regulation_sample.jsonl`` into ``DIR``: the text of each drawn section in an order that does not
say whether the reader marked it, for the readers. It prints the ids by group, which are kept in ``duty_regulation_test/sample.json``.
``count`` checks that the draw on this graph gives the same ids, reads the labels beside it, and writes ``duty_regulation_test.json``.
With ``--record`` it also writes the count into ``duty_regulation_test/counts.json``.

The figures are for regulations only. Those for laws are counted in ``run_duty_pattern_test.py``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import record  # noqa: E402
from run_duty_pattern_test import agreement, judged, order  # noqa: E402

from ogl_ontology.duties import METHOD as RULES  # noqa: E402
from ogl_ontology.duties import METHOD_VERSION as RULES_VERSION  # noqa: E402
from ogl_ontology.duties import names_a_kommune_or_its_body, text_of  # noqa: E402
from ogl_ontology.duties.regulations import METHOD, METHOD_VERSION, regulation_candidates  # noqa: E402

HERE = Path(__file__).with_name("duty_regulation_test")
SALT, SHOWN = "duty-regulation-test-1|", "duty-regulation-shown-1|"
SIZES = {"marked": 80, "unmarked": 80}
_KOMMUNIKASJON = re.compile(r"kommuni[ks]", re.IGNORECASE)
LIMITS = (
    "All readers are AI sessions. No lawyer has judged a section.",
    "The unmarked group is drawn from sections that have the letters 'kommun', not counting 'kommunikasjon', or name a body the reader knows. A duty on a kommune in any other section is not counted as missed.",
    "The count of missed sections is a share of a sample of 80 multiplied up. Its range is wide, and the marked sample's own range is not carried into it.",
    "Delegations, instructions, resolutions of Stortinget and regulations that only change other rules are not read and not counted as missed.",
)


def names_one(text: str) -> bool:
    return names_a_kommune_or_its_body(_KOMMUNIKASJON.sub("", text))


def draw(found: dict) -> dict:
    marked = {r["section"] for r in found["records"]}
    by_hash = lambda sections: sorted(sections, key=lambda s: order(s, SALT))  # noqa: E731
    unmarked = [s for s, entry in found["texts"]["sections"].items() if s not in marked and names_one(text_of(entry))]
    return {"marked": by_hash(marked)[: SIZES["marked"]], "unmarked": by_hash(unmarked)[: SIZES["unmarked"]],
            "_pool": {"marked": len(marked), "unmarked_naming_a_kommune_or_its_body": len(unmarked)}}


def over_all(marked: dict, unmarked: dict, pool: dict) -> dict | None:
    """The two shares multiplied up to every section, under one reader's labels."""
    if not marked["of"] or not unmarked["of"]:
        return None
    right = marked["share"] * pool["marked"]
    missed, low, high = (x * pool["unmarked_naming_a_kommune_or_its_body"] for x in (unmarked["share"], *unmarked["range"]))
    if not right + missed:
        return None
    return {"marked_with_a_duty": round(right), "unmarked_with_a_duty": round(missed), "unmarked_range": [round(low), round(high)],
            "share_of_duty_sections_the_reader_marks": round(right / (right + missed), 3),
            "share_range": [round(right / (right + high), 3), round(right / (right + low), 3)] if right else None}


def count(sample: dict, labels: dict) -> dict:
    out = {group: judged(sample[group], labels) for group in SIZES}
    return {**out, "over_all_sections": over_all(*(out[group]["duty_on_a_kommune"] for group in SIZES), sample["_pool"])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=("draw", "count"))
    parser.add_argument("graph", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--record", metavar="YYYY-MM-DD", type=lambda day: date.fromisoformat(day).isoformat(),
                        help="with count: also write the count into counts.json, with the day the labels were read")
    args = parser.parse_args(argv)
    if args.record and args.command != "count":
        parser.error("--record goes with count")
    found = regulation_candidates(json.loads(args.graph.read_text("utf-8"))["nodes"])
    drawn, texts = draw(found), found["texts"]["sections"]
    args.out.mkdir(parents=True, exist_ok=True)
    if args.command == "draw":
        with (args.out / "duty_regulation_sample.jsonl").open("w", encoding="utf-8") as handle:
            for section in sorted((s for group in SIZES for s in drawn[group]), key=lambda s: order(s, SHOWN)):
                entry = texts[section]
                handle.write(json.dumps({"section": section, "regulation": entry["law"].get("title"), "chapter": entry["chapter_title"],
                                         "title": entry["section"].get("title"), "text": text_of(entry)}, ensure_ascii=False) + "\n")
        print(json.dumps(drawn, ensure_ascii=False, indent=1))
        return 0
    sample = json.loads((HERE / "sample.json").read_text("utf-8"))
    if sample != drawn:
        print("The draw on this graph does not give the sections in sample.json. The graph or the reader has changed.", file=sys.stderr)
        return 1
    labels = {name: json.loads((HERE / file).read_text("utf-8")) for name, file in (("builder", "labels_builder.json"), ("second", "labels.json"))}
    everything = sample["marked"] + sample["unmarked"]
    result = {"type": "duty_regulation_test", "method": METHOD, "method_version": METHOD_VERSION, "rests_on": {RULES: RULES_VERSION}, "pool": sample["_pool"],
              "by_reader": {name: count(sample, answers) for name, answers in labels.items()},
              "agreement": agreement(everything, labels["builder"], labels["second"]), "limits": list(LIMITS)}
    (args.out / "duty_regulation_test.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    if args.record and (wrong := record(HERE, METHOD, METHOD_VERSION, {RULES: RULES_VERSION}, args.record)):
        print("\n".join(wrong), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
