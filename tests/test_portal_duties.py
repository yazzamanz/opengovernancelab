"""The overview of duty candidates on the portal (issue #122): what a row and the table beside the outside counts say."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from ogl_publish.api import DUTY_OUTSIDE_COUNTS
from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

ROW = {"document_id": "law:2001-01-01-1", "title": "Lov om prøving", "short_title": "Prøvingsloven", "sections": 9, "candidates": 1, "naming_a_kommune": 1, "naming_a_fylkeskommune": 0,
       "in_force_state": "in_force", "in_force_next": None}


def test_a_law_that_is_passed_and_not_in_force_is_marked_in_the_list():
    assert "ikke i kraft" not in text(render("dutyRow", ROW))
    assert "Vedtatt, ikke i kraft" in text(render("dutyRow", {**ROW, "in_force_state": "not_in_force"}))
    assert "Ikke i kraft" in text(render("dutyRow", {**ROW, "document_id": "forskrift:2001-01-01-1", "in_force_state": "not_in_force"}))


@pytest.mark.parametrize("kind", ["law", "forskrift"])
def test_every_count_beside_the_draft_has_its_unit_and_the_two_units_are_not_called_the_same(kind: str):
    page = {"candidates": 12, "candidates_outside_kommuneloven": 11, "outside_counts": DUTY_OUTSIDE_COUNTS[kind]}
    node = render("dutyCounts", {"__args": [kind, page]})
    rows = [[text(cell) for cell in find(row, "th") + find(row, "td")] for row in find(node, "tr")][1:]
    assert [(count, unit) for _, count, unit in rows] == [("12", "paragrafer"), ("11", "paragrafer")] + [(f"minst {c['value']}", "oppgaver") for c in DUTY_OUTSIDE_COUNTS[kind]]
    assert "ikke validert" in rows[0][0] and "måler ikke det samme" in text(node) and "ikke at listen er fullstendig" in text(node)


def test_a_build_without_the_outside_counts_says_so_and_shows_no_table():
    node = render("dutyCounts", {"__args": ["forskrift", {"candidates": 12, "candidates_outside_kommuneloven": 11, "outside_counts": []}]})
    assert find(node, "table") == [] and "ikke med i dette bygget" in text(node)


def test_the_regulation_on_court_districts_has_a_note_and_no_other_row_does():
    assert "trolig feiltreff" in text(render("dutyRow", {**ROW, "document_id": "forskrift:2020-12-11-2714"}))
    assert "feiltreff" not in text(render("dutyRow", ROW))


def test_the_page_says_the_measured_share_for_regulations_in_one_way():
    from ogl_publish import api
    src = Path(__file__).parents[1] / "site/portal/src"
    said = {name: (src / name).read_text("utf-8") for name in ("lists.js", "front.js")}
    said["api"] = api.NORWEGIAN[api.DUTIES_MEASURED_IN_REGULATIONS]
    for name, words in said.items():
        assert re.findall(r"(\w+) halvparten", words) == ["under"], name
    assert "44 til 47 prosent" in said["lists.js"] and "44 til 47 prosent" in said["api"]
