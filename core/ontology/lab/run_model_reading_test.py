"""Count how well each AI model reads law: which sections put a duty on a kommune, and which section a checklist point rests on.

    python core/ontology/lab/run_model_reading_test.py
    python core/ontology/lab/run_model_reading_test.py draw GRAPH.json

The answers were collected once, on 22 Dec 2026, and are kept in ``model_reading_test/``. This script asks no model. It
only counts, so the figures in ``docs/lab/2026-12-22-ai-models-reading-law.md`` can be made again.
``draw`` draws the 500 sections again from a law graph and says for each group whether they are those in ``duties.json``.
It needs the graph of the packs of 22 Dec 2026 (sha256 2668bc57… and 621e94d7…).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

HERE = Path(__file__).with_name("model_reading_test")
WORD_RULES = "word rules, version 2"
LAB = Path(__file__).parent
# Sections labelled in these earlier tests were left out of the draw.
LABELLED_BEFORE = (*(LAB / d for d in ("duty_pattern_test", "duty_regulation_test", "duty_kind_test", "passive_duty_test")),
                   LAB.parents[1] / "agents/legal_check_agent/runs/2026-12-21")
SALT, SALT_UNNAMED = "duty-shared-3|", "duty-context-1|"
SIZES = {"marked": 50, "unmarked": 150, "unnamed": 50}
_KOMMUNIKASJON = re.compile(r"kommuni[ks]", re.IGNORECASE)


def share(right: int, of: int) -> dict[str, Any]:
    """A share with its Wilson 95 per cent range."""
    if not of:
        return {"n": right, "of": of, "share": None, "range": None}
    z, p = 1.96, right / of
    middle, half = p + z * z / (2 * of), z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    return {"n": right, "of": of, "share": round(p, 3), "range": [abs(round((middle + s * half) / (1 + z * z / of), 3)) for s in (-1, 1)]}


def answers_of(row: dict, reader: str) -> str:
    if reader == WORD_RULES:
        return "yes" if row["group"].endswith("_marked") else "no"
    return row["answers"][reader]


def reading(rows: list[dict], reader: str) -> dict[str, Any]:
    said = [r for r in rows if answers_of(r, reader) == "yes"]
    duties = [r for r in rows if r["key"] == "yes"]
    both = sum(r["key"] == "yes" for r in said)
    return {"duties_found": share(both, len(duties)), "yes_answers_right": share(both, len(said)),
            "wrong": sum(answers_of(r, reader) != r["key"] for r in rows)}


def count(duties: dict, matches: dict) -> dict[str, Any]:
    models, rows, points = duties["generated_by"]["models"], duties["sections"], matches["points"]
    named = [r for r in rows if not r["group"].endswith("_unnamed")]
    groups = {"all": named, "laws": [r for r in named if r["group"].startswith("law")], "regulations": [r for r in named if r["group"].startswith("reg")],
              "without_borderline": [r for r in named if not r["borderline"]]}
    out: dict[str, Any] = {name: {reader: reading(part, reader) for reader in (*models, WORD_RULES)} for name, part in groups.items()}
    out["no_kommune_word"] = {m: reading([r for r in rows if r["group"].endswith("_unnamed")], m) for m in models}
    out["duties_by_group"] = {g: {**share(sum(r["key"] == "yes" for r in rows if r["group"] == g), sum(r["group"] == g for r in rows)), "pool": pool}
                              for g, pool in duties["pools"].items()}
    again = [r for r in rows if "second_run" in r]
    out["changed_on_second_run"] = {m: share(sum(r["second_run"][m] != r["answers"][m] for r in again), len(again)) for m in models}
    out["matching_first_answer"] = {m: share(sum(p["answers"][m][0] in p["key"] for p in points), len(points)) for m in models}
    out["matching_one_of_two"] = {m: share(sum(bool(set(p["answers"][m]) & set(p["key"])) for p in points), len(points)) for m in models}
    out["all_models_agree_against_the_checklist"] = sum(len({p["answers"][m][0] for m in models}) == 1 and p["answers"][models[0]][0] not in p["key"] for p in points)
    out["settled_after_disagreement"] = {"named": sum(r["settled_by"] != "all_agree" for r in named), "all": sum(r["settled_by"] != "all_agree" for r in rows)}
    out["spot_check"] = dict(Counter(r["spot_check"] for r in rows if "spot_check" in r))
    return out


def load() -> tuple[dict, dict]:
    return tuple(json.loads((HERE / f).read_text("utf-8")) for f in ("duties.json", "matches.json"))  # type: ignore[return-value]


def labelled_before() -> set[str]:
    files = [f for folder in LABELLED_BEFORE for pattern in ("labels*.json", "key.json") for f in folder.glob(pattern)]
    return {s for f in files for s in re.findall(r'section:[^"#]+', f.read_text("utf-8"))}


def first(sections: Iterable[str], salt: str, number: int) -> list[str]:
    return sorted(sections, key=lambda s: hashlib.sha256((salt + s).encode()).hexdigest())[:number]


def draw(nodes: list[dict]) -> dict[str, list[str]]:
    from ogl_ontology.duties import candidates, names_a_kommune_or_its_body, section_texts, text_of
    from ogl_ontology.duties.regulations import regulation_candidates

    regulations, before, out = regulation_candidates(nodes), labelled_before(), {}
    for name, records, texts in (("law", candidates(nodes)["records"], section_texts(nodes)["sections"]),
                                 ("reg", regulations["records"], regulations["texts"]["sections"])):
        marked = {r["section"] for r in records}
        documents = Counter(texts[s]["section"]["law_id"] for s in marked)
        named = {s for s, entry in texts.items() if names_a_kommune_or_its_body(_KOMMUNIKASJON.sub("", text_of(entry)))}
        unnamed = [s for s, e in texts.items() if s not in marked | named and e["section"]["law_id"] in documents and len(text_of(e)) > 30]
        out[f"{name}_marked"] = first(marked - before, SALT, SIZES["marked"])
        out[f"{name}_unmarked"] = first(named - marked - before, SALT, SIZES["unmarked"])
        out[f"{name}_unnamed"] = first(unnamed, SALT_UNNAMED, SIZES["unnamed"])
    return out


def check_draw(graph: Path) -> int:
    rows, same = load()[0]["sections"], True
    for group, sections in draw(json.loads(graph.read_text("utf-8"))["nodes"]).items():
        kept = {r["section"] for r in rows if r["group"] == group}
        same &= kept == set(sections)
        print(f"{group}: {len(kept & set(sections))} of {len(kept)} drawn again")
    return 0 if same else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["draw"] and len(sys.argv) == 3:
        raise SystemExit(check_draw(Path(sys.argv[2])))
    print(json.dumps(count(*load()), ensure_ascii=False, indent=1))
