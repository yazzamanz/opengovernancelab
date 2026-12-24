"""Count the further word rules and the reading by two AI models against each other, and against the shared answer key (issues #327, #375).

    python core/ontology/lab/run_duty_other_words_test.py GRAPH.json [--record YYYY-MM-DD]

It checks that the rules mark the sections in ``duty_other_words_test/sample.json`` on this graph, and prints:

- ``rules``: of the sections the rules mark, how many each of the two AI readers calls a duty (every one was read, none is drawn);
- ``found``: the share of all sections with a duty that each way of looking finds, and the share of what it marks that is right,
  weighted to every section that names a kommune, by the key of ``model_reading_test/duties.json`` (PR #476; left out when it is not there).

No model is called: the answers were given on 22 December 2026 and are kept in ``duty_other_words_test``. With ``--record`` the count
of the rules is written into ``counts.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import record  # noqa: E402

from ogl_ontology.duties import METHOD as LAWS  # noqa: E402
from ogl_ontology.duties import METHOD_VERSION as LAWS_VERSION  # noqa: E402
from ogl_ontology.duties import candidates  # noqa: E402
from ogl_ontology.duties.otherwords import METHOD, METHOD_VERSION, in_other_words  # noqa: E402
from ogl_ontology.duties.regulations import METHOD as REGULATIONS  # noqa: E402
from ogl_ontology.duties.regulations import METHOD_VERSION as REGULATIONS_VERSION  # noqa: E402
from ogl_ontology.duties.regulations import regulation_candidates  # noqa: E402

HERE = Path(__file__).with_name("duty_other_words_test")
KEY = Path(__file__).with_name("model_reading_test") / "duties.json"
READERS = {"opus": "labels_builder.json", "fable": "labels.json"}
WAYS = ("first_rules", "first_and_further_rules", "first_rules_and_ai", "all_three")


def read(name: str) -> Any:
    return json.loads((HERE / name).read_text("utf-8"))


def found_by_ai(answers: dict[str, list]) -> set[str]:
    """The sections both models call a duty, but for those Fable read only to check Opus' no."""
    return {s for s, row in answers.items() if len(row) == 4 and row[0] == "yes" and row[2] == "yes"}


def weighted(key: dict, rules: set[str], ai: set[str], prefix: str, with_borderline: bool) -> dict[str, dict[str, float]]:
    """Per way of looking: the share of the duty sections it finds, and the share of its marks that are right, each group scaled to its pool."""
    groups = {g: [r for r in key["sections"] if r["group"] == g] for g in (f"{prefix}_marked", f"{prefix}_unmarked")}
    sums = {way: [0.0, 0.0] for way in WAYS}
    duties = 0.0
    for group, rows in groups.items():
        weight = key["pools"][group] / len(rows)
        for row in rows:
            if row["borderline"] and not with_borderline:
                continue
            first, further, model = group.endswith("_marked"), row["section"] in rules, row["section"] in ai
            duties += weight * (row["key"] == "yes")
            for way, hit in zip(WAYS, (first, first or further, first or model, first or further or model)):
                sums[way][0] += weight * hit * (row["key"] == "yes")
                sums[way][1] += weight * hit
    return {way: {"found": round(right / duties, 3), "right": round(right / marked, 3)} for way, (right, marked) in sums.items()}


def count(sample: dict, labels: dict[str, dict], key: dict | None, answers: dict[str, list]) -> dict[str, Any]:
    marked = sample["marked"]
    yes = {name: {s for s in marked if given[s]["duty"] == "yes"} for name, given in labels.items()}
    out: dict[str, Any] = {"rules": {"marked": len(marked), **{f"duty_by_{n}": len(s) for n, s in yes.items()}, "duty_by_both": len(set.intersection(*yes.values()))}}
    if key:
        ai = found_by_ai(answers)
        out["found"] = {kind: {name: weighted(key, set(marked), ai, prefix, with_borderline) for name, with_borderline in (("all", True), ("without_borderline", False))}
                        for kind, prefix in (("laws", "law"), ("regulations", "reg"))}
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("graph", type=Path)
    parser.add_argument("--record", metavar="YYYY-MM-DD", type=lambda day: date.fromisoformat(day).isoformat(), help="write the count into counts.json, with the day the labels were read")
    args = parser.parse_args(argv)
    nodes = json.loads(args.graph.read_text("utf-8"))["nodes"]
    sample = read("sample.json")
    now = sorted(r["section"] for found in (candidates(nodes), regulation_candidates(nodes)) for r in in_other_words(found)["records"])
    if now != sample["marked"]:
        print("The rules do not mark the sections in sample.json on this graph. The graph or a reader has changed.", file=sys.stderr)
        return 1
    key = json.loads(KEY.read_text("utf-8")) if KEY.exists() else None
    print(json.dumps(count(sample, {n: read(f) for n, f in READERS.items()}, key, read("ai_reading.json")["sections"]), indent=1))
    if args.record and (wrong := record(HERE, METHOD, METHOD_VERSION, {LAWS: LAWS_VERSION, REGULATIONS: REGULATIONS_VERSION}, args.record)):
        print("\n".join(wrong), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
