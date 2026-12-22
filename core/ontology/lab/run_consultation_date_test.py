"""Count the date method against labels read by people. It writes a count, and no link.

    python core/ontology/lab/run_consultation_date_test.py --statements DIR/proposition_consultation_statements.jsonl \\
        --index DIR/consultations.jsonl --out DIR

``--statements`` is the file ``python -m regjeringen proposition-statements`` wrote and ``--index`` the one
``python -m regjeringen consultations`` wrote. The labels are in ``consultation_date_test/labels.json`` beside
this script. Writes ``consultation_date_test.json``.

A page the method points to is right when the label holds it. Three groups are counted apart: propositions two
readers agreed on, propositions one reader labelled, and propositions with many unrelated subjects.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from ogl_ontology.lawchain.consultation_dates import METHOD, METHOD_VERSION, match_proposition

LIMIT_SAME_SAMPLE = ("The method was written by a reader who had already read the sampled propositions. The count is on that same sample and"
                     " is not an estimate for propositions the method has not seen. A decision to publish suggested links needs a count on a fresh sample, drawn and labelled before the method is touched again.")
LIMIT_ONE_READER = ("In the one-reader group the reader is also the author of the method. Recall there (0.97, against 0"
                    ".82 where two readers agreed) is the figure most likely to be too high.")
LIMIT_ORDER = ("The order of work: the method was committed; a first run found 4 pages right and missed 72, because "
               "the reader of propositions read one chapter of each; the reader was fixed and the method left as it was; the second run gave the count; no variant was tried after a score.")
LABELS = Path(__file__).with_name("consultation_date_test") / "labels.json"


def interval(hits: int, of: int) -> list[float] | None:
    """Wilson's 95 per cent interval for a share: the range the true share plausibly lies in, given so few cases."""
    if not of:
        return None
    z, p = 1.96, hits / of
    centre, half = p + z * z / (2 * of), z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    return [round(max(0.0, (centre - half) / (1 + z * z / of)), 3), round(min(1.0, (centre + half) / (1 + z * z / of)), 3)]


def count(rows: list[dict]) -> dict:
    right = sum(len(r["right"]) for r in rows)
    wrong = sum(len(r["wrong"]) for r in rows)
    missed = sum(len(r["missed"]) for r in rows)
    referred = sum(len(r["wrong_but_referred_to_in_the_text"]) for r in rows)
    without = [r for r in rows if not r["label_pages"]]
    return {
        "propositions": len(rows), "pages_in_labels": right + missed, "pages_pointed_to": right + wrong,
        "right": right, "wrong": wrong, "missed": missed,
        "wrong_but_referred_to_in_the_text": referred,
        "precision": round(right / (right + wrong), 3) if right + wrong else None, "precision_range": interval(right, right + wrong),
        "recall": round(right / (right + missed), 3) if right + missed else None, "recall_range": interval(right, right + missed),
        "propositions_with_exactly_the_label": sum(not r["wrong"] and not r["missed"] for r in rows),
        "propositions_without_a_page_in_the_label": len(without),
        "of_those_pointed_to_a_page_anyway": sum(bool(r["wrong"]) for r in without),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--statements", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--labels", type=Path, default=LABELS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    for file in (args.statements, args.index):
        manifest = file.with_name(file.name.replace(".jsonl", ".manifest.json"))
        if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8")).get("ok") is False:
            print(f"error: {manifest} says the run failed its checks (ok: false). Its records are not used.", file=sys.stderr)
            return 1
    index = [json.loads(line) for line in args.index.open(encoding="utf-8") if line.strip()]
    by_case: dict[str, dict] = {}
    for line in args.statements.open(encoding="utf-8"):
        record = json.loads(line) if line.strip() else None
        for case in (record or {}).get("cases", []):
            by_case[case.rsplit(":", 1)[-1]] = record
    labels = json.loads(args.labels.read_text(encoding="utf-8"))["labels"]
    rows, not_read = [], []
    for label in labels:
        record = by_case.get(str(label["case_id"]))
        if record is None:
            not_read.append(label["n"])
            continue
        want = {p["page_id"] for p in label["consultation_pages"]}
        referred = {p["page_id"] for p in label["mentioned_but_not_the_basis"] if "page_id" in p}
        matches = match_proposition(record, index, label.get("title"))
        got = {m["page_id"] for m in matches}
        rows.append({
            "n": label["n"], "case_id": label["case_id"], "proposition": label["proposition"], "label": label["label"],
            "group": "many_subjects" if label["report_apart"] else "two_readers" if label["readers"] == 2 else "one_reader",
            "session": label["proposition"].split("(")[-1].rstrip(")").replace("–", "-"),
            "statements_read": len(record["statements"]), "label_pages": sorted(want),
            "right": sorted(got & want), "wrong": sorted(got - want), "missed": sorted(want - got),
            "wrong_but_referred_to_in_the_text": sorted((got - want) & referred), "matches": matches,
        })
    groups = {name: count([r for r in rows if r["group"] == name]) for name in ("two_readers", "one_reader", "many_subjects")}
    main_rows = [r for r in rows if r["group"] != "many_subjects"]
    rules: dict[str, dict[str, int]] = {}
    for row in main_rows:
        for match in row["matches"]:
            rule = rules.setdefault(match["rule"], {"right": 0, "wrong": 0})
            rule["right" if match["page_id"] in row["right"] else "wrong"] += 1
    report = {
        "what": "A count of the date method against labels. No link is made or published from this.",
        "method": METHOD, "method_version": METHOD_VERSION,
        "labels": {"file": args.labels.name, "propositions": len(labels), "not_read": not_read},
        "by_group": groups,
        "two_readers_and_one_reader_together": count(main_rows),
        "by_session": {s: count([r for r in main_rows if r["session"] == s]) for s in sorted({r["session"] for r in main_rows})},
        "by_rule": rules,
        "limits": [LIMIT_SAME_SAMPLE, LIMIT_ONE_READER, LIMIT_ORDER,
                   "70 propositions from two sessions; the ranges are wide.",
                   "The one_reader group has one reader. Where two readers compared, one had missed 5 of 38 pages and the other 1.",
                   "A consultation stated with a year only, or sent by a body that is not a ministry, cannot be found by this method."],
        "propositions": rows,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "consultation_date_test.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "propositions"}, ensure_ascii=False, indent=2))
    return 1 if not_read else 0


if __name__ == "__main__":
    raise SystemExit(main())
