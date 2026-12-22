"""Draw the sample for the test of the reporting reader, and count it against the readers' labels (issue #235).

    python core/ontology/lab/run_reporting_test.py draw GRAPH.json --out DIR
    python core/ontology/lab/run_reporting_test.py count GRAPH.json [--record YYYY-MM-DD]

``draw`` writes ``reporting_sample.jsonl`` (the text of each drawn section, in an order that does not show the group) into
``DIR``, and the ids by group into ``sample.json`` beside it, which is kept in ``reporting_test/``. It prints only how large the
groups are, so that whoever runs it can still label without seeing which group a section is in. ``count`` checks that the draw still gives those
ids, reads the labels beside them and prints the figures. With ``--record`` it writes ``reporting_test/counts.json``. The draw
and the question are described in ``reporting_test/README.md``.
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

from ogl_ontology.duties import METHOD as DUTY_METHOD, METHOD_VERSION as DUTY_VERSION, names_a_kommune_or_its_body, text_of  # noqa: E402
from ogl_ontology.duties.regulations import METHOD as REGULATION_METHOD, METHOD_VERSION as REGULATION_VERSION  # noqa: E402
from ogl_ontology.reporting import ASKS_FOR, METHOD, METHOD_VERSION, reporting_duties  # noqa: E402

HERE = Path(__file__).with_name("reporting_test")
RESTS_ON = {DUTY_METHOD: DUTY_VERSION, REGULATION_METHOD: REGULATION_VERSION}
SALT, HALF_SALT = "reporting-test-1|", "reporting-half-1|"
SIZES = {"report": 40, "document_or_register": 30, "duty_not_marked": 40, "no_duty_marked": 40}
MARKED, UNMARKED = ("report", "document_or_register"), ("duty_not_marked", "no_duty_marked")
_WORDS = re.compile(r"rapport|dokumenter|dokumentasjon|regist|journal|protokoll|arkiv|melding|\bmelde|statistikk|opplysning|opplysing|matrikkel|årsberetning", re.IGNORECASE)


def _hash(salt: str, section_id: str) -> str:
    return hashlib.sha256((salt + section_id).encode()).hexdigest()


def kept_for_the_test(section_id: str) -> bool:
    """Half of all sections. The rules were written from the other half, and this one was not read while they were written."""
    return int(_hash(HALF_SALT, section_id), 16) % 2 == 1


def order(section_id: str) -> str:
    return _hash(SALT, section_id)


def draw(found: Mapping[str, Any]) -> dict[str, Any]:
    """A draw from each of four groups, all from the half kept for the test."""
    marked = {r["section"]: r["asks_for"] for r in found["records"]}
    duties = {r["section"] for r in found["duties"]}
    rest = {s: text for s, entry in found["sections"].items() if s not in marked and _WORDS.search(text := text_of(entry))}
    pools = {"report": [s for s, kinds in marked.items() if "report" in kinds],
             "document_or_register": [s for s, kinds in marked.items() if "report" not in kinds],
             "duty_not_marked": [s for s in rest if s in duties],
             "no_duty_marked": [s for s, text in rest.items() if s not in duties and names_a_kommune_or_its_body(text)]}
    pools = {group: [s for s in pool if kept_for_the_test(s)] for group, pool in pools.items()}
    return {**{group: sorted(pool, key=order)[: SIZES[group]] for group, pool in pools.items()}, "_pool": {group: len(pool) for group, pool in pools.items()}}


def figures(sample: Mapping[str, Any], labels: Mapping[str, Any], marked: Mapping[str, Any]) -> dict[str, Any]:
    """Per group, how many sections ask a kommune for any of the three; and per kind, how often a mark of that kind is right."""
    groups = {g: {"read": len(ids), "yes": sum(bool(labels[s]["asks_for"]) for s in ids)} for g, ids in sample.items() if not g.startswith("_")}
    drawn = [s for g in MARKED for s in sample[g]]
    kinds = {k: {"marked": sum(k in marked[s]["asks_for"] for s in drawn),
                 "right": sum(k in marked[s]["asks_for"] and k in labels[s]["asks_for"] for s in drawn)} for k in ASKS_FOR}
    state = [s for s in drawn if "state" in marked[s]["recipients"]]
    kinds["recipient_state"] = {"marked": len(state), "right": sum("state" in labels[s]["recipients"] for s in state)}
    return {"groups": groups, "kinds": kinds}


def scaled_up(sample: Mapping[str, Any], labels: Mapping[str, Any], groups: tuple[str, ...]) -> dict[str, float]:
    """How many sections in the pools of these groups ask for one of the three: the estimate, and the sum of the groups' Wilson ranges."""
    parts = []
    for group in groups:
        yes, read, pool = sum(bool(labels[s]["asks_for"]) for s in sample[group]), len(sample[group]), sample["_pool"][group]
        parts.append([share * pool for share in (yes / read, *interval(yes, read))])
    return dict(zip(("estimate", "low", "high"), (round(sum(column), 1) for column in zip(*parts))))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=("draw", "count"))
    parser.add_argument("graph", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--record", metavar="YYYY-MM-DD")
    args = parser.parse_args(argv)
    found = reporting_duties(json.loads(args.graph.read_text("utf-8"))["nodes"])
    sample = draw(found)
    drawn = sorted((s for group, ids in sample.items() if not group.startswith("_") for s in ids), key=order)
    if args.command == "draw":
        if not args.out:
            parser.error("draw needs --out")
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / "reporting_sample.jsonl").open("w", encoding="utf-8") as out:
            for s in drawn:
                entry = found["sections"][s]
                out.write(json.dumps({"section": s, "law": entry["law"].get("short_title") or entry["law"].get("title"), "number": entry["section"].get("number"),
                                      "title": entry["section"].get("title"), "text": text_of(entry)}, ensure_ascii=False) + "\n")
        (args.out / "sample.json").write_text(json.dumps(sample, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print(json.dumps({"drawn": {g: len(ids) for g, ids in sample.items() if not g.startswith("_")}, "pool": sample["_pool"]}, indent=1))
        return 0
    files = files_of(METHOD_VERSION)
    if sample != json.loads((HERE / files.sample).read_text("utf-8")):
        print(f"the draw on this graph is not the one in {files.sample}", file=sys.stderr)
        return 1
    labels = {reader: json.loads((HERE / files.labels[reader]).read_text("utf-8")) for reader in READERS}
    marked = {r["section"]: r for r in found["records"]}
    print(json.dumps({"sections_marked": len(marked), "pool": sample["_pool"], "figures": {reader: figures(sample, labels[reader], marked) for reader in READERS},
                      "scaled_up_in_the_half_drawn_from": {reader: {"marked": scaled_up(sample, labels[reader], MARKED), "not_marked": scaled_up(sample, labels[reader], UNMARKED)}
                                                           for reader in READERS},
                      "readers_differ_on": [s for s in drawn if sorted(labels["builder"][s]["asks_for"]) != sorted(labels["second_reader"][s]["asks_for"])]},
                     ensure_ascii=False, indent=1))
    if args.record:
        if wrong := record(HERE, METHOD, METHOD_VERSION, RESTS_ON, args.record):
            print("\n".join(wrong), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
