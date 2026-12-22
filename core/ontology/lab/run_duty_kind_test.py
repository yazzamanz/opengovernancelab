"""Draw the sample for the test of the duty kinds, and count the kinds against the readers' labels (issue #271).

    python core/ontology/lab/run_duty_kind_test.py draw GRAPH.json --out DIR
    python core/ontology/lab/run_duty_kind_test.py count GRAPH.json [--record YYYY-MM-DD]

``draw`` writes ``duty_kind_sample.jsonl`` (each drawn sentence, in an order that does not show the kind the rules gave)
into ``DIR`` and prints the ids, which are kept in ``duty_kind_test/sample.json``. ``count`` checks that the draw on this
graph still gives those ids, reads the labels beside them and prints the figures. With ``--record`` it writes
``duty_kind_test/counts.json``. The draw and the question are described in ``duty_kind_test/README.md``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import READERS, files_of, record  # noqa: E402
from run_duty_pattern_test import interval  # noqa: E402

from ogl_ontology.duties import METHOD as LAWS, METHOD_VERSION as LAWS_VERSION, candidates  # noqa: E402
from ogl_ontology.duties.kinds import CHAIN_LEVELS, KINDS, METHOD, METHOD_VERSION, UNKNOWN, with_kinds  # noqa: E402
from ogl_ontology.duties.regulations import METHOD as REGULATIONS, METHOD_VERSION as REGULATIONS_VERSION, regulation_candidates  # noqa: E402

HERE = Path(__file__).with_name("duty_kind_test")
SALT, SHOWN, PART = "duty-kind-test-1|", "duty-kind-shown-1|", "look|"
SIZE = 15
GROUPS = (*KINDS, UNKNOWN)
RESTS_ON = {LAWS: LAWS_VERSION, REGULATIONS: REGULATIONS_VERSION}


def order(id_: str, salt: str) -> str:
    return hashlib.sha256((salt + id_).encode()).hexdigest()


def for_writing_rules(candidate_id: str) -> bool:
    """The part of the candidates the rules were written from, about 5 in 16. The test is drawn from the rest. The README says what was seen of it."""
    return order(candidate_id, PART)[0] in "01234"


def sentences(records: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Every marked sentence with its kind, by the candidate's id and the sentence's number in it."""
    return {f"{r['id']}#{number}": {**statement, "candidate": r["id"], "document": r["law_title"], "section_title": r["section_title"]}
            for r in records for number, statement in enumerate(with_kinds(r["statements"]))}


def draw(found: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Up to ``SIZE`` sentences of each kind the rules gave. The same words in two places are drawn once."""
    drawn: dict[str, Any] = {}
    pool: Counter[str] = Counter()
    taken: set[str] = set()
    for group in GROUPS:
        ids = [id_ for id_, s in found.items() if s["kind"] == group and not for_writing_rules(s["candidate"])]
        pool[group] = len(ids)
        drawn[group] = []
        for id_ in sorted(ids, key=lambda i: order(i, SALT)):
            if len(drawn[group]) < SIZE and found[id_]["sentence"] not in taken:
                taken.add(found[id_]["sentence"])
                drawn[group].append(id_)
    return {**drawn, "_pool": dict(pool)}


def figures(sample: Mapping[str, Any], labels: Mapping[str, Any], found: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Per kind the rules gave: how many the reader calls the same, and what the others are called instead. The level likewise."""
    out: dict[str, Any] = {}
    for group in GROUPS:
        ids = sample[group]
        right = sum(labels[i]["kind"] == group for i in ids)
        out[group] = {"right": right, "read": len(ids), "range": [round(x, 2) for x in interval(right, len(ids))] if ids else None,
                      "called_instead": dict(Counter(labels[i]["kind"] for i in ids if labels[i]["kind"] != group))}
    levels = {}
    for level in (*CHAIN_LEVELS, UNKNOWN):
        ids = [i for group in GROUPS for i in sample[group] if found[i]["chain_level"] == level]
        levels[level] = {"right": sum(labels[i]["level"] == level for i in ids), "read": len(ids)}
    # Each kind counts by how many sentences the rules gave it, since every kind was drawn to the same size.
    known = [g for g in KINDS if sample[g]]
    pool = sum(sample["_pool"][g] for g in known)
    return {"by_kind": out, "by_level": levels,
            "right_among_sentences_given_a_kind": round(sum(sample["_pool"][g] * out[g]["right"] / out[g]["read"] for g in known) / pool, 3)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=("draw", "count"))
    parser.add_argument("graph", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--record", metavar="YYYY-MM-DD", type=lambda day: date.fromisoformat(day).isoformat())
    args = parser.parse_args(argv)
    if args.command == "draw" and not args.out:
        parser.error("draw needs --out")
    nodes = json.loads(args.graph.read_text("utf-8"))["nodes"]
    found = sentences([*candidates(nodes)["records"], *regulation_candidates(nodes)["records"]])
    sample = draw(found)
    drawn = [i for group in GROUPS for i in sample[group]]
    if args.command == "draw":
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / "duty_kind_sample.jsonl").open("w", encoding="utf-8") as out:
            for i in sorted(drawn, key=lambda i: order(i, SHOWN)):
                s = found[i]
                out.write(json.dumps({"id": i, "document": s["document"], "section_title": s["section_title"], "marked_words": s["words"], "sentence": s["sentence"]}, ensure_ascii=False) + "\n")
        print(json.dumps(sample, ensure_ascii=False, indent=1))
        return 0
    files = files_of(METHOD_VERSION)
    if sample != json.loads((HERE / files.sample).read_text("utf-8")):
        print(f"the draw on this graph is not the one in {files.sample}", file=sys.stderr)
        return 1
    labels = {reader: json.loads((HERE / files.labels[reader]).read_text("utf-8")) for reader in READERS}
    print(json.dumps({"sentences": len(found), "by_kind": dict(Counter(s["kind"] for s in found.values())), "by_level": dict(Counter(s["chain_level"] for s in found.values())),
                      "pool": sample["_pool"], "figures": {reader: figures(sample, labels[reader], found) for reader in READERS},
                      "readers_agree_on_kind": sum(labels["builder"][i]["kind"] == labels["second_reader"][i]["kind"] for i in drawn),
                      "readers_agree_on_level": sum(labels["builder"][i]["level"] == labels["second_reader"][i]["level"] for i in drawn), "read": len(drawn)}, ensure_ascii=False, indent=1))
    if args.record and (wrong := record(HERE, METHOD, METHOD_VERSION, RESTS_ON, args.record)):
        print("\n".join(wrong), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
