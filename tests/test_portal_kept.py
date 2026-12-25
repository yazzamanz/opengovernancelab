"""The decision kept (issue #470): the figures as they were beside those of today, in this browser alone. The words here are made up for the test."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_portal_decision import SHEET, sheet
from test_rundskriv_comments_portal import needs_node, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
MEASURE = {"table": "service_area_cost_kommune", "column": "tests", "key": {"cost_id": "cost:prove", "region_code": "0301"}, "period": "2025"}
KEPT = {"id": "prove-0301", "question": SHEET["question"], "choice": "Flytt", "why": "Best for oss.", "saved": "2026-12-24", "again": "2027-06-01", "mark": SHEET["mark"],
        "grounds": [{"id": "tall", "statement": "Prøver: 30.", "value": 30, **MEASURE, "title": "Tabell 1", "url": "https://www.ssb.no/x"}, {"id": "to", "statement": "Rom: 2.", "value": 2, **MEASURE, "column": "rooms", "title": "Tabell 2", "url": "https://www.ssb.no/y"}]}


def since(now) -> dict:
    return json.loads(text(render("((k, n) => el('p', {}, JSON.stringify(movedSince(k, n))))", {"__args": [KEPT, now]})))


def ground(of: int, value: float, statement: str) -> dict:
    return {**KEPT["grounds"][of], "value": value, "statement": statement}


@needs_node
def test_a_figure_with_another_value_has_moved_and_one_that_is_not_there_is_lost():
    found = since([ground(0, 28, "Prøver: 28.")])
    assert [(m["then"]["statement"], m["now"]["statement"]) for m in found["moved"]] == [("Prøver: 30.", "Prøver: 28.")] and [g["id"] for g in found["lost"]] == ["to"] and found["same"] == 0


@needs_node
def test_other_words_round_the_same_figure_are_no_change():
    found = since([ground(0, 30, "Det er 30 prøver."), ground(1, 2, "Rom: 2.")])
    assert found["moved"] == [] and found["lost"] == [] and found["same"] == 2


@needs_node
@pytest.mark.parametrize("other", [{"table": "service_area_forecast_kommune"}, {"column": "rooms_free"}, {"key": {"cost_id": "cost:prove", "region_code": "0302"}}, {"key": {**MEASURE["key"], "alternative": "LLML"}}])
def test_another_figure_under_the_same_name_is_not_called_moved(other):
    """A proposal that is written again can use a name for another figure (QA on pull request #664)."""
    found = since([{**ground(0, 28, "Plasser: 28."), **other}, KEPT["grounds"][1]])
    assert found["moved"] == [] and [g["id"] for g in found["lost"]] == ["tall"] and found["same"] == 1
    words = text(render("((k, n) => thenAndNow(movedSince(k, n)))", {"__args": [KEPT, [{**ground(0, 28, "Plasser: 28."), **other}]]}))
    assert "endret" not in words and "2 tall kan vi ikke sammenligne lenger." in words


@needs_node
def test_the_same_figure_under_another_name_is_found_and_a_new_year_is_said():
    now = {**ground(0, 28, "Prøver: 28."), "id": "nytt", "period": "2026", "key": dict(reversed(MEASURE["key"].items()))}
    assert [(m["then"]["id"], m["now"]["id"]) for m in since([now])["moved"]] == [("tall", "nytt")]
    words = text(render("((k, n) => thenAndNow(movedSince(k, n)))", {"__args": [KEPT, [now]]}))
    assert "Prøver: 30. (Tallet er for 2025.)" in words and "Prøver: 28. (Tallet er for 2026.)" in words


@needs_node
@pytest.mark.parametrize("now, says", [
    ([ground(0, 28, "Prøver: 28."), KEPT["grounds"][1]], "Grunnlaget er endret. Ett tall er endret."),
    (KEPT["grounds"], "Ingen av de 2 tallene dere bygget på, har endret seg."),
    (None, "vi kan ikke si om tallene har endret seg"),
])
def test_the_page_says_what_has_moved_and_does_not_guess_when_the_proposal_is_gone(now, says):
    assert says in text(render("((k, n) => thenAndNow(movedSince(k, n)))", {"__args": [KEPT, now]}))


@needs_node
def test_what_is_kept_of_a_sheet_is_its_figures_and_not_its_conclusions():
    kept = json.loads(text(render("(s => el('p', {}, JSON.stringify(groundsOf(s))))", {"__args": [sheet(facts=[{**SHEET["facts"][0], "figure": {"value": 30, **MEASURE}}, SHEET["facts"][1]])]})))
    assert kept == [{"id": "tall", "statement": "Prøver: 30.", "value": 30, **MEASURE, "title": "Tabell 1", "url": "https://www.ssb.no/statbank/table/1"}]


@needs_node
def test_the_file_has_the_choice_the_ground_and_what_changed_and_says_who_wrote_the_sentences():
    words = text(render("((k, n) => el('p', {}, keptText(k, movedSince(k, n))))", {"__args": [KEPT, [ground(0, 28, "Prøver: 28."), KEPT["grounds"][1]]]}))
    for part in ("Vi valgte: Flytt", "Hvorfor: Best for oss.", "- Prøver: 30. Tabell 1. https://www.ssb.no/x", "Da: Prøver: 30. Nå: Prøver: 28.", "Setningene rundt tallene er skrevet av KI."):
        assert part in words, part


@needs_node
def test_the_day_to_look_again_has_come_on_that_day_and_not_before():
    due = lambda today: text(render("((k, t) => el('p', {}, String(isDue(k, t))))", {"__args": [KEPT, today]}))  # noqa: E731
    assert (due("2027-05-31"), due("2027-06-01")) == ("false", "true")


def test_nothing_is_sent_and_the_page_says_where_it_is_kept():
    page = (SRC / "kept.js").read_text("utf-8")
    assert not any(word in page for word in ("fetch(", "api(", "XMLHttpRequest", "sendBeacon")) and "Ingenting blir sendt." in page and "blir borte hvis du sletter nettleserdata" in page
    assert 'class: "group not-in-note"' in page   # what the reader wrote does not go along in the page's own note


@needs_node
@pytest.mark.parametrize("start, months, end", [("2026-12-24", 6, "2027-06-24"), ("2026-12-24", 12, "2027-12-24"), ("2026-08-31", 6, "2027-02-28"), ("2028-02-29", 12, "2029-02-28")])
def test_a_half_year_on_is_a_day_that_exists(start: str, months: int, end: str):
    assert text(render("((d, m) => el('p', {}, monthsAfter(d, m)))", {"__args": [start, months]})) == end


@needs_node
def test_ais_sentence_round_a_figure_has_its_label_here_too():
    words = text(render("((k, n) => thenAndNow(movedSince(k, n)))", {"__args": [KEPT, [ground(0, 28, "Prøver: 28."), KEPT["grounds"][1]]]}))
    assert words.count("Gjengitt av KI") == 2 and "Fakta" not in words


def test_no_two_parts_of_the_page_define_a_function_of_the_same_name():
    """The parts are joined to one script, where the last function of a name wins without a word."""
    import re
    seen: dict[str, str] = {}
    twice = []
    for part in sorted(SRC.glob("*.js")):
        for name in re.findall(r"^(?:async )?function (\w+)", part.read_text("utf-8"), re.M):
            if name in seen:
                twice.append((name, seen[name], part.name))
            seen[name] = part.name
    assert twice == []
