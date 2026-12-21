"""Draw the sample for the test of the duty reader, and count it against the readers' labels (issue #90).

    python core/ontology/lab/run_duty_pattern_test.py draw GRAPH.json --out DIR
    python core/ontology/lab/run_duty_pattern_test.py count GRAPH.json --out DIR [--record YYYY-MM-DD]

``draw`` writes ``duty_pattern_sample.jsonl`` (the text of each drawn section, for the readers) into ``DIR`` and
prints the ids, which are kept in ``duty_pattern_test/sample.json`` beside this script. ``count`` checks that the
draw still gives the ids in that file, reads the labels beside it, and writes ``duty_pattern_test.json``.
With ``--record`` it also writes the count into ``duty_pattern_test/counts.json``, which a test holds to the version of the reader (issue #259).

The draw and the questions are described in ``duty_pattern_test/README.md``. Nothing here makes a link.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from labelled_counts import record  # noqa: E402

from ogl_ontology.duties import METHOD, METHOD_VERSION, candidates, names_a_kommune, text_of, variety  # noqa: E402

HERE = Path(__file__).with_name("duty_pattern_test")
SALT = "duty-test-1|"
SIZES = {"marked": 80, "marked_nynorsk": 30, "unmarked": 60}
KINDS = ("service", "authority", "organisation", "other")
LIMITS = (
    "Both readers are AI sessions. No lawyer has judged a section.",
    "A section that gives a person a right and never names a kommune is in no drawn group. The sections the KOSTRA guide cites are the only check on those.",
    "The count of missed sections is a share of a sample of 60 multiplied up. Its range is wide.",
    "The unmarked group is drawn from sections whose text has the letters 'kommun'. That takes in 'kommunikasjon' and the like, so many drawn sections have nothing to do with a kommune.",
    "The share of duty sections the reader marks has a range that moves only with the unmarked sample of 60. The marked sample's own range is not carried into it.",
    "The order of work: the reader was committed; the draw of the three groups and the two questions were committed; then the builder judged the sections. The citations from the KOSTRA guide and the mark "
    "'gives_a_right_without_a_duty_in_words' were added in the same commit as the builder's answers, not before the judging. The reader was not changed after a section was judged.",
    "The words that tell Nynorsk from Bokmål are a count of marker words. A section with few such words is in neither group.",
)


def interval(hits: int, of: int) -> list[float] | None:
    """Wilson's 95 per cent interval for a share: the range the true share plausibly lies in, given so few cases."""
    if not of:
        return None
    z, p = 1.96, hits / of
    centre, half = p + z * z / (2 * of), z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    return [round(max(0.0, (centre - half) / (1 + z * z / of)), 3), round(min(1.0, (centre + half) / (1 + z * z / of)), 3)]


def order(section_id: str) -> str:
    return hashlib.sha256((SALT + section_id).encode()).hexdigest()


def draw(found: dict) -> dict[str, list[str]]:
    marked = sorted((r["section"] for r in found["records"]), key=order)
    first = marked[: SIZES["marked"]]
    nynorsk = {r["section"] for r in found["records"] if r["variety_from_words"] == "nn"}
    second = [s for s in marked[SIZES["marked"]:] if s in nynorsk][: SIZES["marked_nynorsk"]]
    is_marked = set(marked)
    unmarked = sorted((s for s, entry in found["texts"]["sections"].items() if s not in is_marked and names_a_kommune(text_of(entry))), key=order)
    return {"marked": first, "marked_nynorsk": second, "unmarked": unmarked[: SIZES["unmarked"]],
            "_pool": {"marked": len(marked), "unmarked_naming_a_kommune": len(unmarked)}}


def share(hits: int, of: int) -> dict:
    return {"hits": hits, "of": of, "share": round(hits / of, 3) if of else None, "range": interval(hits, of)}


def judged(sections: list[str], labels: dict) -> dict:
    """Counts for one group under one reader's labels. Sections the reader has not labelled are named, not guessed."""
    have = [s for s in sections if s in labels]
    yes = [s for s in have if labels[s]["duty"] == "yes"]
    kinds = {kind: sum(labels[s].get("kind") == kind for s in yes) for kind in KINDS}
    return {"sections": len(sections), "labelled": len(have), "not_labelled": [s for s in sections if s not in labels],
            "duty_on_a_kommune": share(len(yes), len(have)), "duty_is_a_service": share(kinds["service"], len(have)), "kinds_of_duty": kinds,
            "gives_a_right_without_a_duty_in_words": sum(bool(labels[s].get("gives_a_right_without_a_duty_in_words")) for s in have)}


def agreement(sections: list[str], first: dict, second: dict) -> dict | None:
    both = [s for s in sections if s in first and s in second]
    if not both:
        return None
    same = sum(first[s]["duty"] == second[s]["duty"] for s in both)
    p_first = sum(first[s]["duty"] == "yes" for s in both) / len(both)
    p_second = sum(second[s]["duty"] == "yes" for s in both) / len(both)
    by_chance = p_first * p_second + (1 - p_first) * (1 - p_second)
    same_kind = sum(first[s]["duty"] == second[s]["duty"] and first[s].get("kind") == second[s].get("kind") for s in both)
    return {"sections_both_labelled": len(both), "same_answer_on_duty": same, "share": round(same / len(both), 3),
            "kappa": round((same / len(both) - by_chance) / (1 - by_chance), 3) if by_chance < 1 else None,
            "same_answer_on_duty_and_kind": same_kind,
            "differ": [s for s in both if first[s]["duty"] != second[s]["duty"]]}


def count_reader(sample: dict, found: dict, labels: dict, guide: dict | None) -> dict:
    texts = found["texts"]["sections"]
    marked_all = sample["marked"] + sample["marked_nynorsk"]
    by_variety = lambda sections, v: [s for s in sections if s in texts and variety(text_of(texts[s])) == v]  # noqa: E731
    out = {
        "marked": judged(sample["marked"], labels),
        "marked_nynorsk": judged(by_variety(marked_all, "nn"), labels),
        "marked_bokmal": judged(by_variety(sample["marked"], "nb"), labels),
        "unmarked": judged(sample["unmarked"], labels),
        "unmarked_nynorsk": judged(by_variety(sample["unmarked"], "nn"), labels),
        "unmarked_bokmal": judged(by_variety(sample["unmarked"], "nb"), labels),
    }
    pool = sample["_pool"]
    right, missed = out["marked"]["duty_on_a_kommune"], out["unmarked"]["duty_on_a_kommune"]
    if right["of"] and missed["of"]:
        found_n = right["share"] * pool["marked"]
        low, high = (missed["range"][0] * pool["unmarked_naming_a_kommune"], missed["range"][1] * pool["unmarked_naming_a_kommune"])
        mid = missed["share"] * pool["unmarked_naming_a_kommune"]
        out["rough_count_over_all_sections"] = {
            "marked_sections_with_a_duty": round(found_n),
            "unmarked_sections_with_a_duty": round(mid), "unmarked_range": [round(low), round(high)],
            "share_of_duty_sections_the_reader_marks": round(found_n / (found_n + mid), 3) if found_n + mid else None,
            "share_range": [round(found_n / (found_n + high), 3), round(found_n / (found_n + low), 3)] if found_n else None,
            "only_among_sections_that_name_a_kommune": True,
        }
    if guide:
        is_marked = {r["section"] for r in found["records"]}
        cited = [c["section"] for c in guide["citations"] if c.get("section")]
        cited = sorted(set(cited))
        with_duty = [s for s in cited if labels.get(s, {}).get("duty") == "yes"]
        service = [s for s in with_duty if labels[s].get("kind") == "service"]
        out["kostra_guide"] = {
            "citations": len(guide["citations"]),
            "citations_not_found_as_a_section_in_the_graph": sum(not c.get("section") for c in guide["citations"]),
            "sections_cited": len(cited), "of_them_marked": sum(s in is_marked for s in cited),
            "labelled": sum(s in labels for s in cited),
            "judged_to_put_a_duty_on_a_kommune": len(with_duty),
            "of_those_marked": share(sum(s in is_marked for s in with_duty), len(with_duty)),
            "judged_to_be_a_service": len(service),
            "of_services_marked": share(sum(s in is_marked for s in service), len(service)),
            "missed": [s for s in with_duty if s not in is_marked],
            "gives_a_right_without_a_duty_in_words": [s for s in cited if labels.get(s, {}).get("gives_a_right_without_a_duty_in_words")],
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
    found = candidates(json.loads(args.graph.read_text("utf-8"))["nodes"])
    drawn = draw(found)
    guide_path = HERE / "kostra_guide_citations.json"
    guide = json.loads(guide_path.read_text("utf-8")) if guide_path.exists() else None
    args.out.mkdir(parents=True, exist_ok=True)
    texts = found["texts"]["sections"]
    if args.command == "draw":
        groups = dict(drawn, kostra_guide=sorted({c["section"] for c in (guide or {"citations": []})["citations"] if c.get("section")}))
        with (args.out / "duty_pattern_sample.jsonl").open("w", encoding="utf-8") as handle:
            for group, sections in groups.items():
                if group.startswith("_"):
                    continue
                for section in sections:
                    entry = texts.get(section)
                    if entry is None:
                        continue
                    handle.write(json.dumps({"group": group, "section": section, "law": entry["law"].get("short_title") or entry["law"].get("title"),
                                             "number": entry["section"].get("number"), "title": entry["section"].get("title"),
                                             "text": text_of(entry)}, ensure_ascii=False) + "\n")
        print(json.dumps(drawn, ensure_ascii=False, indent=1))
        return 0
    sample = json.loads((HERE / "sample.json").read_text("utf-8"))
    if any(sample[group] != drawn[group] for group in SIZES) or sample["_pool"] != drawn["_pool"]:
        print("The draw on this graph does not give the sections in sample.json. The graph or the reader has changed.", file=sys.stderr)
        return 1
    readers = {name: json.loads(path.read_text("utf-8")) for name, path in (("builder", HERE / "labels_builder.json"), ("qa", HERE / "labels.json")) if path.exists()}
    everything = sample["marked"] + sample["marked_nynorsk"] + sample["unmarked"]
    result = {
        "type": "duty_pattern_test", "method": METHOD, "method_version": METHOD_VERSION,
        "reader_sha256": hashlib.sha256(Path(sys.modules["ogl_ontology.duties"].__file__).read_bytes()).hexdigest(),
        "sample_sha256": hashlib.sha256((HERE / "sample.json").read_bytes()).hexdigest(),
        "pool": sample["_pool"], "sizes": SIZES,
        "by_reader": {name: count_reader(sample, found, labels, guide) for name, labels in readers.items()},
        "agreement": agreement(everything, readers["builder"], readers["qa"]) if len(readers) == 2 else None,
        "agreement_on_the_kostra_guide_sections": agreement(sorted({c["section"] for c in guide["citations"] if c.get("section")}), readers["builder"], readers["qa"])
        if guide and len(readers) == 2 else None,
        "limits": list(LIMITS) + ([] if len(readers) == 2 else ["Only one reader has labelled the sample, and that reader wrote the method."]),
    }
    (args.out / "duty_pattern_test.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.record:
        wrong = record(HERE, METHOD, METHOD_VERSION, {}, args.record)
        print("\n".join(wrong) or f"recorded in {HERE.name}/counts.json", file=sys.stderr)
        return 1 if wrong else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
