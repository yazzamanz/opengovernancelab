"""The two blind readings of the kindergarten rules give the figures the lab note states (issue #691)."""

import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parents[1] / "core/ontology/lab/goal_or_way_reading"
MODELS = ("claude-opus-5-6", "claude-sonnet-5-6")
ROWS = {r["n"]: r for r in json.loads((HERE / "rows.json").read_text(encoding="utf-8"))}
READINGS = [json.loads(line) for line in (HERE / "readings.jsonl").read_text(encoding="utf-8").splitlines()]
AGAIN = json.loads((HERE / "way_read_again.json").read_text(encoding="utf-8"))


def answers(model):
    return {r["n"]: r["answer"] for r in READINGS if r["generated_by"] == model}


def pairs():
    first, second = (answers(model) for model in MODELS)
    return {n: (first[n], second[n]) for n in ROWS}


def test_both_models_answered_every_row_and_every_answer_is_marked():
    assert len(READINGS) == 2 * len(ROWS) == 572
    assert all(set(answers(model)) == set(ROWS) for model in MODELS)
    assert {r["answer"] for r in READINGS} == {"result", "way", "both", "other"}
    assert {r["review_status"] for r in READINGS} == {AGAIN["review_status"]} == {"unreviewed"}


def test_the_agreement_is_above_its_limit_and_the_share_of_both_is_not():
    same = Counter(a for a, b in pairs().values() if a == b)
    assert same == {"way": 90, "result": 71, "both": 51, "other": 40}
    assert same.total() / len(ROWS) >= 0.85
    assert same["both"] / same.total() > 0.20


def test_where_the_models_differ():
    differ = Counter(frozenset(p) for p in pairs().values() if p[0] != p[1])
    assert differ == {
        frozenset({"both", "result"}): 11,
        frozenset({"both", "way"}): 11,
        frozenset({"other", "way"}): 11,
        frozenset({"both", "other"}): 1,
    }


def test_the_rows_read_again_are_rows_both_models_called_way():
    assert all(pairs()[r["n"]] == ("way", "way") for r in AGAIN["rows"])
    assert Counter(r["finding"] for r in AGAIN["rows"]) == {"clear": 5, "arguable": 9}
