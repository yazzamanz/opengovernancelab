"""Count how well each AI model reads law: which sections put a duty on a kommune, and which section a checklist point rests on.

    python core/ontology/lab/run_model_reading_test.py

The answers were collected once, on 22 Dec 2026, and are kept in ``model_reading_test/``. This script asks no model. It
only counts, so the figures in ``docs/lab/2026-12-22-ai-models-reading-law.md`` can be made again.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

HERE = Path(__file__).with_name("model_reading_test")
WORD_RULES = "word rules, version 2"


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
    return out


def load() -> tuple[dict, dict]:
    return tuple(json.loads((HERE / f).read_text("utf-8")) for f in ("duties.json", "matches.json"))  # type: ignore[return-value]


if __name__ == "__main__":
    print(json.dumps(count(*load()), ensure_ascii=False, indent=1))
