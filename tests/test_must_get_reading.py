"""The four blind readings of the nursing home rules give the figures the lab note states (issue #691)."""

import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parents[1] / "core/ontology/lab/must_get_reading"
ROWS = {r["n"]: r for r in json.loads((HERE / "rows.json").read_text(encoding="utf-8"))}
READINGS = [json.loads(line) for line in (HERE / "readings.jsonl").read_text(encoding="utf-8").splitlines()]
WORDS = re.compile("har rett|rett til|krav på|kan klage", re.IGNORECASE)


def answers(question):
    """Per row, the answers of the two models to one question."""
    found = {n: {} for n in ROWS}
    for r in READINGS:
        if r["question"] == question:
            found[r["n"]][r["generated_by"]] = r["answer"]
    return found


GET, LOSE = answers("get"), answers("lose")
LISTED = {n for n, said in GET.items() if "get" in said.values()}


def test_every_row_has_four_answers_and_every_answer_is_unreviewed():
    assert len(READINGS) == 4 * len(ROWS) == 1000
    assert all(len(GET[n]) == len(LOSE[n]) == 2 for n in ROWS)
    assert {r["review_status"] for r in READINGS} == {"unreviewed"}


def test_the_agreement_and_the_length_of_the_list():
    assert Counter(len(set(said.values())) for said in GET.values()) == {1: 233, 2: 17}
    assert len(LISTED) == 213


def test_no_row_left_off_is_one_a_reader_says_a_resident_would_lose_by():
    assert not [n for n in set(ROWS) - LISTED if "loses" in LOSE[n].values()]


def test_four_rows_with_the_laws_own_word_for_a_right_are_left_off():
    with_words = {n for n, r in ROWS.items() if WORDS.search(r["text"])}
    assert len(with_words) == 36
    assert with_words - LISTED == {5, 10, 246, 248}


def test_the_rows_listed_though_both_say_nothing_is_lost():
    assert len([n for n in LISTED if set(LOSE[n].values()) == {"nothing"}]) == 19
