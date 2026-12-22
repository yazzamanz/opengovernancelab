"""The duty candidates of one document stand in the shared table (issue #302, part 2): a row per section, the sentence in
a column, and "Ikke validert" on every row. The table orders nothing on its own."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

ROOT = Path(__file__).resolve().parents[1]
LISTS = (ROOT / "site" / "portal" / "src" / "lists.js").read_text("utf-8")

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

# Made for the test: the shapes are those of /documents/{id}/duties; no law is quoted.
ROWS = [
    {"section_id": "section:2001-01-01-1:p3", "section_number": "3", "section_title": "Planen", "chapter_title": "Kapittel 2. Planer", "levels": "kommune",
     "also_states_a_right": False, "every_statement_followed_by_not": False,
     "statements": [{"sentence": "Kommunen skal lage en plan.", "followed_by_not": False, "kind": "plan", "chain_level": "activity"},
                    {"sentence": "Kommunestyret skal vedta planen.", "followed_by_not": False, "kind": "plan", "chain_level": "activity"}]},
    {"section_id": "section:2001-01-01-1:p1", "section_number": "1", "section_title": "Unntak", "chapter_title": None, "levels": "fylkeskommune+kommune",
     "also_states_a_right": True, "every_statement_followed_by_not": True,
     "statements": [{"sentence": "Kommunen skal ikke kreve betaling.", "followed_by_not": True, "kind": "unknown", "chain_level": "unknown"}]},
]


def table(rows=ROWS):
    return render("dutyTable", {"__args": [rows, "en lov"]})


def cells(node):
    return [[text(c) for c in find(r, "th") + find(r, "td")] for r in find(find(node, "tbody")[0], "tr")]


def test_the_table_has_a_caption_and_a_head_per_column_that_sorts():
    node = table()
    assert "Ingen rad er validert av en person" in text(find(node, "caption")[0])
    heads = find(find(node, "thead")[0], "th")
    assert [text(h) for h in heads] == ["Paragraf", "Kapittel", "Gjelder", "Setningen programmet reagerte på", "Slag", "Merk", "Status"]
    assert all(h["attrs"]["scope"] == "col" and find(h, "button") for h in heads)
    assert all(h["attrs"]["aria-sort"] == "none" for h in heads), "the table orders the rows before the reader has asked"


def test_every_row_says_it_is_not_validated_and_the_rows_come_in_the_documents_order():
    rows = cells(table())
    assert [r[0] for r in rows] == ["§ 3 Planen", "§ 1 Unntak"]   # as given, not sorted
    assert all(r[-1] == "Ikke validert" for r in rows) and len(rows) == len(ROWS)


def test_the_sentences_stand_whole_in_their_column_each_on_its_own_line():
    node = table()
    first, second = cells(node)
    assert first[3] == "«Kommunen skal lage en plan.»«Kommunestyret skal vedta planen.»"
    assert second[3] == "«Kommunen skal ikke kreve betaling.» (med «ikke» rett etter verbet)"
    sentence_cell = find(find(node, "tbody")[0], "tr")[0]["children"][3]
    assert len(find(sentence_cell, "div")) == 2


def test_the_other_columns_say_the_level_the_kind_and_what_to_note_in_words():
    first, second = cells(table())
    assert first[1] == "Kapittel 2. Planer" and first[2] == "kommune" and first[4] == "plan (nivå: aktivitet)" and first[5] == "–"
    assert second[1] == "–" and second[2] == "kommune og fylkeskommune" and second[4] == "ukjent"
    assert second[5] == "har også ord om en rettighet; «ikke» rett etter verbet i hver setning"


def test_the_section_is_a_link_and_the_row_head():
    row = find(find(table(), "tbody")[0], "tr")[0]
    head = row["children"][0]
    assert head["tag"] == "th" and head["attrs"]["scope"] == "row"
    assert find(head, "a")[0]["attrs"]["href"] == "#section/section%3A2001-01-01-1%3Ap3"


def test_the_documents_page_is_that_table_and_says_the_order_is_the_readers():
    view = LISTS[LISTS.index("async function dutiesDocument("):LISTS.index("// ---- the state's supervision")]
    assert "dutyTable(body.data, docName(d.title, d.short_title))" in view and "notReviewed()" in view
    assert "Rekkefølgen er din egen" in view and "vurderer ingenting" in view
    assert "function dutyItem(" not in LISTS
