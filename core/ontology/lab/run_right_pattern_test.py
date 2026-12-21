"""Draw the sample for the test of the rights reader, and count it against the readers' labels (issue #92).

    python core/ontology/lab/run_right_pattern_test.py draw GRAPH.json --out DIR
    python core/ontology/lab/run_right_pattern_test.py count GRAPH.json --out DIR [--record YYYY-MM-DD]

``draw`` writes ``right_pattern_sample.jsonl`` (the text of each drawn section, for the readers) into ``DIR`` and
prints the ids, which are kept in ``right_pattern_test/sample.json`` beside this script. ``count`` checks that the
draw still gives the ids in that file, reads the labels beside it, and writes ``right_pattern_test.json``.
With ``--record`` it also writes the count into ``right_pattern_test/counts.json``, which a test holds to the version of the reader (issue #259).

The draw and the questions are described in ``right_pattern_test/README.md``. Nothing here makes a link.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import record  # noqa: E402
from run_duty_pattern_test import interval, share  # noqa: E402

from ogl_ontology.duties import METHOD as DUTY_METHOD, METHOD_VERSION as DUTY_METHOD_VERSION, text_of  # noqa: E402
from ogl_ontology.duties.rights import METHOD, METHOD_VERSION, MIN_DUTY_SECTIONS_IN_LAW, rights  # noqa: E402

HERE = Path(__file__).with_name("right_pattern_test")
SALT = "right-test-1|"
SIZES = {"candidates": 80, "rights_not_candidates": 50, "neither": 40}
KINDS = ("service", "procedure", "other")
# (law, section number) of the sections the author had seen before writing the reader.
SEEN_BEFORE = (("law:2009-12-18-131", "18"), ("law:2009-12-18-131", "29"), ("law:2009-12-18-131", "35"), ("law:2005-06-17-64", "16"),
               ("law:2023-06-09-30", "2-1"), ("law:2023-06-09-30", "4-5"), ("law:2023-06-09-30", "5-1"), ("law:2011-06-24-30", "3-2"),
               ("law:2021-06-18-97", "1-2"))
LIMITS = (
    "Both readers are AI sessions. No lawyer has judged a section.",
    "Who must give what a right is to is often not in the section. The readers used the rest of the law, and may be wrong.",
    "The counts over all sections are shares of small samples multiplied up. Their ranges are wide.",
    "The group that neither reader marks is drawn only in laws where the duty reader marks at least three sections.",
    "The readers answered one question differently: whether a section that says the kommune must meet a right given elsewhere itself gives a right. Five of their six differences are that question. No answer was changed.",
    "Two faults in the reader are known and left in: 'rett og plikt til' is read only after 'har' (13 sections not marked), and 'har … krav til' is read as a right (4 records, none in the sample).",
    "The order of work: the reader was committed; the draw and the questions were committed; then the sections were judged. The reader was not changed after a section was judged.",
)


def order(section_id: str) -> str:
    return hashlib.sha256((SALT + section_id).encode()).hexdigest()


def draw(found: dict) -> dict:
    texts = found["texts"]["sections"]
    seen = sorted(s for s, entry in texts.items() if (entry["law"]["id"], str(entry["section"].get("number"))) in SEEN_BEFORE)
    records = [r for r in found["records"] if r["section"] not in seen]
    candidates = sorted((r["section"] for r in records if r["candidate"]), key=order)
    others = sorted((r["section"] for r in records if not r["candidate"] and set(r["forms"]) != {"denies_a_right"}), key=order)
    marked = {r["section"] for r in found["records"]} | found["duty_sections"]
    neither = sorted((s for s, entry in texts.items() if s not in marked and s not in seen
                      and found["duty_sections_in_law"][entry["law"]["id"]] >= MIN_DUTY_SECTIONS_IN_LAW), key=order)
    return {"candidates": candidates[: SIZES["candidates"]], "rights_not_candidates": others[: SIZES["rights_not_candidates"]],
            "neither": neither[: SIZES["neither"]], "seen_before": seen,
            "_pool": {"candidates": len(candidates), "rights_not_candidates": len(others), "neither": len(neither)}}


def judged(sections: list[str], labels: dict) -> dict:
    have = [s for s in sections if s in labels]
    right = [s for s in have if labels[s]["right"] == "yes"]
    ours = [s for s in right if labels[s].get("from_kommune") == "yes"]
    kinds = {kind: sum(labels[s].get("kind") == kind for s in ours) for kind in KINDS}
    in_other_words = [s for s in have if labels[s].get("service_in_other_words")]
    return {"sections": len(sections), "labelled": len(have), "not_labelled": [s for s in sections if s not in labels],
            "gives_a_right": share(len(right), len(have)),
            "a_kommune_must_give_it": share(len(ours), len(have)),
            "unclear_who_must_give_it": sum(labels[s].get("from_kommune") == "unclear" for s in right),
            "is_a_service": share(kinds["service"], len(have)), "kinds": kinds,
            "service_in_other_words": share(len(in_other_words), len(have))}


def agreement(sections: list[str], first: dict, second: dict) -> dict | None:
    both = [s for s in sections if s in first and s in second]
    if not both:
        return None
    answer = lambda labels, s: labels[s]["right"] == "yes" and labels[s].get("from_kommune") == "yes"  # noqa: E731
    same = sum(answer(first, s) == answer(second, s) for s in both)
    p_first, p_second = sum(answer(first, s) for s in both) / len(both), sum(answer(second, s) for s in both) / len(both)
    by_chance = p_first * p_second + (1 - p_first) * (1 - p_second)
    return {"sections_both_labelled": len(both), "question": "a right that a kommune must give",
            "same_answer": same, "share": round(same / len(both), 3),
            "kappa": round((same / len(both) - by_chance) / (1 - by_chance), 3) if by_chance < 1 else None,
            "differ": [s for s in both if answer(first, s) != answer(second, s)]}


def count_reader(sample: dict, labels: dict) -> dict:
    out = {group: judged(sample[group], labels) for group in SIZES}
    pool = sample["_pool"]
    hit, miss = out["candidates"]["a_kommune_must_give_it"], out["rights_not_candidates"]["a_kommune_must_give_it"]
    if hit["of"] and miss["of"]:
        found_n, mid = hit["share"] * pool["candidates"], miss["share"] * pool["rights_not_candidates"]
        low, high = miss["range"][0] * pool["rights_not_candidates"], miss["range"][1] * pool["rights_not_candidates"]
        out["rough_count_over_all_sections"] = {
            "candidates_where_a_kommune_must_give_the_right": round(found_n),
            "of_them_a_service": round(out["candidates"]["is_a_service"]["share"] * pool["candidates"]),
            "rights_not_candidates_where_a_kommune_must_give_it": round(mid), "range": [round(low), round(high)],
            "share_of_such_rights_that_are_candidates": round(found_n / (found_n + mid), 3) if found_n + mid else None,
            "share_range": [round(found_n / (found_n + high), 3), round(found_n / (found_n + low), 3)] if found_n else None,
        }
    return out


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
    found = rights(json.loads(args.graph.read_text("utf-8"))["nodes"])
    drawn = draw(found)
    args.out.mkdir(parents=True, exist_ok=True)
    texts = found["texts"]["sections"]
    if args.command == "draw":
        with (args.out / "right_pattern_sample.jsonl").open("w", encoding="utf-8") as handle:
            for group in SIZES:
                for section in drawn[group]:
                    entry = texts[section]
                    handle.write(json.dumps({"group": group, "section": section, "law": entry["law"].get("short_title") or entry["law"].get("title"),
                                             "number": entry["section"].get("number"), "title": entry["section"].get("title"),
                                             "text": text_of(entry)}, ensure_ascii=False) + "\n")
        print(json.dumps(drawn, ensure_ascii=False, indent=1))
        return 0
    sample = json.loads((HERE / "sample.json").read_text("utf-8"))
    if sample != drawn:
        print("The draw on this graph does not give the sections in sample.json. The graph or a reader has changed.", file=sys.stderr)
        return 1
    readers = {name: json.loads(path.read_text("utf-8")) for name, path in (("builder", HERE / "labels_builder.json"), ("qa", HERE / "labels.json")) if path.exists()}
    everything = [s for group in SIZES for s in sample[group]]
    module = sys.modules["ogl_ontology.duties.rights"]
    result = {
        "type": "right_pattern_test", "method": METHOD, "method_version": METHOD_VERSION,
        "reader_sha256": hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(),
        "duty_reader_sha256": hashlib.sha256(Path(sys.modules["ogl_ontology.duties"].__file__).read_bytes()).hexdigest(),
        "sample_sha256": hashlib.sha256((HERE / "sample.json").read_bytes()).hexdigest(),
        "pool": sample["_pool"], "sizes": SIZES, "sections_seen_before_and_left_out": len(sample["seen_before"]),
        "by_reader": {name: count_reader(sample, labels) for name, labels in readers.items()},
        "agreement": agreement(everything, readers["builder"], readers["qa"]) if len(readers) == 2 else None,
        "limits": list(LIMITS) + ([] if len(readers) == 2 else ["Only one reader has labelled the sample, and that reader wrote the method."]),
    }
    (args.out / "right_pattern_test.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.record:
        wrong = record(HERE, METHOD, METHOD_VERSION, {DUTY_METHOD: DUTY_METHOD_VERSION}, args.record)
        print("\n".join(wrong) or f"recorded in {HERE.name}/counts.json", file=sys.stderr)
        return 1 if wrong else 0
    return 0


_ = interval  # the range is worked out in run_duty_pattern_test.share

if __name__ == "__main__":
    raise SystemExit(main())
