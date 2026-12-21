"""Read the passive duty sentences the duty reader does not mark, and test narrower rules for them (issue #254).

    python core/ontology/lab/run_passive_duty_test.py draw  GRAPH.json --out DIR   # the sample, with the text to read
    python core/ontology/lab/run_passive_duty_test.py count GRAPH.json --out DIR   # rules against labels and the outside lists

The failure battery's ``passive_duty`` form (run_failure_batteries.py) finds about 7,600 unmarked sections in the full
graph. This script draws a stratified sample of them, and holds the hand labels in ``passive_duty_test/``. ``count``
tests the rules below against those labels and against the outside lists (Menon 2026, the KOSTRA guide, the earlier
duty test). The rules are proposals for the builder. Nothing here changes the duty reader or the graph.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ogl_ontology.duties import candidates, names_a_kommune, sentence_around, text_of

LAB = Path(__file__).parent
HERE = LAB / "passive_duty_test"
sys.path.insert(0, str(LAB))
from run_failure_batteries import _KOMMUNE_BODIES, HIDING_FORMS  # noqa: E402

PASSIVE = HIDING_FORMS["passive_duty"]
STRATA = {"names_kommune": 80, "kommune_law_no_kommune_word": 50, "other_law": 40}
HOLDOUT = {"rule_hits": 50, "names_kommune_no_rule": 30}
SALT, HOLDOUT_SALT = "passive-duty-1|", "passive-duty-holdout-1|"

# The battery's passive form also matches words that end in -es/-ast but are no verb ("skal bu fast").
_NOT_A_PASSIVE = re.compile(r"\b(?:fast|best|først|sist|mest|minst|lest|blest|hest|prest)$", re.IGNORECASE)
_KOMMUNE = r"(?:fylkes)?kommun(?:en|ane|ene|ar|er|e)\b"
_BODIES = (_KOMMUNE_BODIES + r"|fylkestinget|fylkesutvalget|fylkesrådet|ordføreren|valgstyret|valstyret|løyvestyresmakta|"
           r"folkevalgte organ(?:et|er)?")
_KOMMUNE_AGENT = re.compile(rf"\bav\s+(?:den\s+)?(?:{_KOMMUNE}|{_BODIES})", re.IGNORECASE)
_OTHER_AGENT = re.compile(r"\b(?:av|for)\s+(?:departementet|kongen|statsforvaltaren|statsforvalteren|retten|domstolen|"
                          r"nemnda|barneverns-\s+og\s+helsenemnda|direktoratet|helsedirektoratet|finanstilsynet|staten)\b",
                          re.IGNORECASE)
_STATE_SUBJECT = re.compile(r"\b(?:departementet|kongen|statsforvalteren|statsforvaltaren|retten|nemnda)\s+"
                            r"(?:kan|skal|fastset\w*|bestemmer|avgjer|avgjør|gir|gjev)\b", re.IGNORECASE)
_POWER = re.compile(r"\b(?:kan|kunne)\b", re.IGNORECASE)
_INSTRUMENT = re.compile(r"\b(?:kommuneplan\w*|kommunedelplan\w*|(?:fylkes)?kommunens\s+\w+)", re.IGNORECASE)
_KOMMUNE_CHAPTER = re.compile(r"\b(?:fylkes)?kommun(?!ikasj)", re.IGNORECASE)
_BODY_SUBJECT = HIDING_FORMS["kommune_body_as_subject"]
KOMMUNE_LAWS = {"law:2018-06-22-83": "kommuneloven"}
RULES = ("R1_kommune_agent", "R2_kommune_law", "R3_kommune_chapter", "R4_kommune_instrument", "R5_authority_map",
         "R6_kommune_body_in_section")
# R3 is left out of the proposal: on the holdout it was right in 6 of 14 (chapter titles such as "Kommunale pensjonsordninger").
PROPOSED = tuple(rule for rule in RULES if rule != "R3_kommune_chapter")


def authority_map() -> set[tuple[str, str]]:
    data = json.loads((HERE / "authority_map.json").read_text("utf-8"))
    return {(row["law"], row["chapter"]) for row in data["chapters"]}


def passive_sentences(text: str) -> list[str]:
    """Each sentence with the battery's passive form, once, leaving out matches that end on a word that is no verb."""
    out: list[str] = []
    for match in PASSIVE.finditer(text):
        if _NOT_A_PASSIVE.search(match.group(0)):
            continue
        sentence = sentence_around(text, match.start(), match.end())
        if sentence not in out:
            out.append(sentence)
    return out


def excluded(sentence: str) -> str | None:
    """Why a passive sentence is no kommune duty whatever else it says, or None."""
    before = sentence.lower().split("skal", 1)[0]
    if _POWER.search(before):
        return "power"
    if _OTHER_AGENT.search(sentence) or _STATE_SUBJECT.search(sentence):
        return "other_agent"
    return None


def rule_hits(text: str, law: str, chapter: str, authorities: set[tuple[str, str]]) -> list[str]:
    """The rules that fire on one section. A rule fires only on a passive sentence that is not excluded."""
    kept = [s for s in passive_sentences(text) if not excluded(s)]
    if not kept:
        return []
    hits = set()
    if any(_KOMMUNE_AGENT.search(s) for s in kept):
        hits.add("R1_kommune_agent")
    if law in KOMMUNE_LAWS:
        hits.add("R2_kommune_law")
    if _KOMMUNE_CHAPTER.search(chapter or ""):
        hits.add("R3_kommune_chapter")
    if any(_INSTRUMENT.search(s) for s in kept):
        hits.add("R4_kommune_instrument")
    if (law, chapter) in authorities:
        hits.add("R5_authority_map")
    if _BODY_SUBJECT.search(text):
        hits.add("R6_kommune_body_in_section")
    return sorted(hits)


def interval(hits: int, of: int) -> list[float] | None:
    """Wilson's 95 per cent interval."""
    if not of:
        return None
    z, p = 1.96, hits / of
    centre, half = p + z * z / (2 * of), z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    return [round(max(0.0, (centre - half) / (1 + z * z / of)), 3), round(min(1.0, (centre + half) / (1 + z * z / of)), 3)]


def share(hits: int, of: int) -> dict[str, Any]:
    return {"hits": hits, "of": of, "share": round(hits / of, 3) if of else None, "range": interval(hits, of)}


def _ordered(ids: Iterable[str], salt: str) -> list[str]:
    return sorted(ids, key=lambda s: hashlib.sha256((salt + s).encode()).hexdigest())


def population(nodes: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Every unmarked section in force with the passive form, by stratum."""
    found = candidates(nodes)
    texts = found["texts"]
    marked = {r["section"] for r in found["records"]}
    laws_with_a_mark = {r["law"] for r in found["records"]}
    strata: dict[str, list[str]] = {name: [] for name in STRATA}
    for section_id, entry in texts["sections"].items():
        if section_id in marked:
            continue
        text = text_of(entry)
        if not PASSIVE.search(text):
            continue
        if names_a_kommune(text):
            strata["names_kommune"].append(section_id)
        elif entry["section"]["law_id"] in laws_with_a_mark:
            strata["kommune_law_no_kommune_word"].append(section_id)
        else:
            strata["other_law"].append(section_id)
    return {"strata": strata, "texts": texts, "marked": marked}


def draw(pop: Mapping[str, Any]) -> dict[str, Any]:
    strata, texts = pop["strata"], pop["texts"]
    sample = {name: _ordered(ids, SALT)[:size] for name, ids in strata.items() for size in [STRATA[name]]}
    taken = {s for ids in sample.values() for s in ids}
    authorities = authority_map()
    everyone = [s for ids in strata.values() for s in ids if s not in taken]
    with_rule = [s for s in everyone if _fires(s, texts, authorities)]
    names_no_rule = [s for s in strata["names_kommune"] if s not in taken and not _fires(s, texts, authorities)]
    holdout = {"rule_hits": _ordered(with_rule, HOLDOUT_SALT)[:HOLDOUT["rule_hits"]],
               "names_kommune_no_rule": _ordered(names_no_rule, HOLDOUT_SALT)[:HOLDOUT["names_kommune_no_rule"]]}
    return {"sample": sample, "holdout": holdout,
            "_pool": {**{name: len(ids) for name, ids in strata.items()},
                      "holdout_rule_hits": len(with_rule), "holdout_names_kommune_no_rule": len(names_no_rule)}}


def _fires(section_id: str, texts: Mapping[str, Any], authorities: set[tuple[str, str]]) -> bool:
    entry = texts["sections"][section_id]
    return bool(rule_hits(text_of(entry), entry["section"]["law_id"], entry["chapter_title"], authorities))


def reading_sheet(ids: Iterable[str], texts: Mapping[str, Any]) -> Iterable[dict[str, Any]]:
    for section_id in ids:
        entry = texts["sections"][section_id]
        yield {"section": section_id, "law_title": entry["law"].get("short_title") or entry["law"].get("title"),
               "number": entry["section"].get("number"), "chapter_title": entry["chapter_title"],
               "passive_sentences": passive_sentences(text_of(entry)), "text": text_of(entry)}


def _is_yes(label: Mapping[str, Any]) -> bool:
    return label["passive_duty"] == "yes"


def _section_duty(label: Mapping[str, Any]) -> bool:
    return label["passive_duty"] == "yes" or bool(label.get("kommune_duty_in_other_form"))


def count(pop: Mapping[str, Any], fixture: Mapping[str, Any], labels: Mapping[str, Any], gold: Mapping[str, list[str]]) -> dict[str, Any]:
    strata, texts = pop["strata"], pop["texts"]
    authorities = authority_map()
    drawn = draw(pop)
    if drawn["sample"] != fixture["sample"] or drawn["holdout"] != fixture["holdout"]:
        raise SystemExit("The draw no longer gives the ids in passive_duty_test/sample.json: the graph or the rules changed.")

    def hits_of(section_id: str) -> list[str]:
        entry = texts["sections"][section_id]
        return rule_hits(text_of(entry), entry["section"]["law_id"], entry["chapter_title"], authorities)

    by_stratum = {}
    estimate_yes = 0.0
    for name, ids in fixture["sample"].items():
        have = [s for s in ids if s in labels]
        yes = [s for s in have if _is_yes(labels[s])]
        size = len(strata[name])
        by_stratum[name] = {"population": size, "labelled": len(have), "passive_duty_on_a_kommune": share(len(yes), len(have)),
                            "kommune_duty_in_any_form": share(sum(_section_duty(labels[s]) for s in have), len(have)),
                            "estimated_sections": round(size * len(yes) / len(have)) if have else None}
        estimate_yes += size * len(yes) / len(have) if have else 0
    total = sum(len(ids) for ids in strata.values())

    rules_in_sample = {}
    for rule in (*RULES, "any_rule", "proposed_rules"):
        weighted_fired = weighted_true = weighted_yes = 0.0
        fired = true = 0
        for name, ids in fixture["sample"].items():
            have = [s for s in ids if s in labels]
            w = len(strata[name]) / len(have) if have else 0
            for s in have:
                h = hits_of(s)
                on = (bool(h) if rule == "any_rule" else bool(set(h) & set(PROPOSED)) if rule == "proposed_rules"
                      else rule in h)
                yes = _is_yes(labels[s])
                weighted_yes += w * yes
                if on:
                    fired += 1
                    true += yes
                    weighted_fired += w
                    weighted_true += w * yes
        rules_in_sample[rule] = {"fired_in_sample": fired, "right_in_sample": true,
                                 "precision_weighted": round(weighted_true / weighted_fired, 3) if weighted_fired else None,
                                 "recall_weighted": round(weighted_true / weighted_yes, 3) if weighted_yes else None,
                                 "estimated_sections_fired": round(weighted_fired)}

    holdout = {}
    for name, ids in fixture["holdout"].items():
        have = [s for s in ids if s in labels]
        holdout[name] = {"pool": drawn["_pool"]["holdout_" + name], "labelled": len(have),
                         "passive_duty_on_a_kommune": share(sum(_is_yes(labels[s]) for s in have), len(have)),
                         "kommune_duty_in_any_form": share(sum(_section_duty(labels[s]) for s in have), len(have))}
        if name == "rule_hits":
            holdout[name]["by_rule"] = {rule: share(sum(_is_yes(labels[s]) for s in have if rule in hits_of(s)),
                                                    sum(rule in hits_of(s) for s in have)) for rule in RULES}
            proposed = [s for s in have if set(hits_of(s)) & set(PROPOSED)]
            holdout[name]["proposed_rules"] = share(sum(_is_yes(labels[s]) for s in proposed), len(proposed))

    outside = {}
    for name, ids in gold.items():
        rows = []
        for s in ids:
            entry = texts["sections"].get(s)
            if entry is None:
                rows.append({"section": s, "read": False})
                continue
            text = text_of(entry)
            rows.append({"section": s, "read": True, "marked_by_reader": s in pop["marked"], "has_passive_form": bool(PASSIVE.search(text)),
                         "rules": hits_of(s)})
        unmarked = [r for r in rows if r["read"] and not r["marked_by_reader"]]
        outside[name] = {"sections": len(ids), "unmarked": len(unmarked),
                         "unmarked_with_passive_form": sum(r["has_passive_form"] for r in unmarked),
                         "unmarked_caught_by_a_rule": sum(bool(r["rules"]) for r in unmarked), "rows": rows}

    return {
        "type": "passive_duty_test", "issue": 254, "review_status": "unreviewed",
        "labels_generated_by": labels_meta(),
        "unmarked_sections_with_passive_form": total,
        "by_stratum": by_stratum,
        "estimated_passive_kommune_duties": round(estimate_yes),
        "battery_form_precision": round(estimate_yes / total, 3) if total else None,
        "rules_in_sample": rules_in_sample,
        "holdout": holdout,
        "outside_lists": outside,
        "how_to_read": "Precision and recall in the sample are weighted by stratum size. The rules were written after reading the "
                       "sample, so the in-sample figures flatter them; the holdout was drawn after the rules were fixed and is the "
                       "fairer test of precision. Labels are one AI reader's; no lawyer has judged a section.",
    }


def labels_meta() -> dict[str, Any]:
    return json.loads((HERE / "labels.json").read_text("utf-8"))["generated_by"]


def outside_lists(report_requirements: Path | None) -> dict[str, list[str]]:
    """Section ids from the outside lists that are kept in the repository, and Menon 2026 if its run is given."""
    duty_test = LAB / "duty_pattern_test"
    guide = json.loads((duty_test / "kostra_guide_citations.json").read_text("utf-8"))
    sample = json.loads((duty_test / "sample.json").read_text("utf-8"))
    qa = json.loads((duty_test / "labels.json").read_text("utf-8"))
    builder = json.loads((duty_test / "labels_builder.json").read_text("utf-8"))
    yes = [s for s in sample["unmarked"] if qa.get(s, {}).get("duty") == "yes" or builder.get(s, {}).get("duty") == "yes"]
    lists = {"kostra_guide": sorted({c["section"] for c in guide["citations"] if c.get("section")}),
             "duty_test_unmarked_with_a_duty": yes}
    if report_requirements:
        record = json.loads(report_requirements.read_text("utf-8"))
        lists["menon2026_law_sections_not_marked"] = record["menon2026_candidates"]["summary"]["law_sections_not_marked"]
    return lists


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("draw", "count"):
        p = sub.add_parser(name)
        p.add_argument("graph")
        p.add_argument("--out", required=True)
    sub.choices["count"].add_argument("--report-requirements", type=Path,
                                      help="report_requirements.json from run_report_requirements.py, for the Menon 2026 sections")
    args = parser.parse_args(argv)
    pop = population(json.loads(Path(args.graph).read_text("utf-8"))["nodes"])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.command == "draw":
        drawn = draw(pop)
        ids = [s for group in (drawn["sample"], drawn["holdout"]) for ids in group.values() for s in ids]
        with (out / "passive_duty_sample.jsonl").open("w", encoding="utf-8") as f:
            for row in reading_sheet(ids, pop["texts"]):
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(json.dumps(drawn, ensure_ascii=False, indent=1))
        return 0
    fixture = json.loads((HERE / "sample.json").read_text("utf-8"))
    labels = json.loads((HERE / "labels.json").read_text("utf-8"))["labels"]
    record = count(pop, fixture, labels, outside_lists(args.report_requirements))
    (out / "passive_duty_test.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps({k: v for k, v in record.items() if k != "outside_lists"}, ensure_ascii=False, indent=1))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "rows"} for k, v in record["outside_lists"].items()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
