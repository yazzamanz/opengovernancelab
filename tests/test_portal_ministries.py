"""What the portal says of the ministries: the line on a law, and what the counts mean for a kommune."""

from __future__ import annotations

import shutil

import pytest

from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
OWN = "Kommunal- og distriktsdepartementet"


def row(name: str, laws: int, with_duties: int, sections: int) -> dict:
    return {"ministry": name, "laws": laws, "laws_with_duty_candidates": with_duties, "law_duty_candidates": sections}


ROWS = [row(OWN, 10, 5, 20), row("Kunnskapsdepartementet", 10, 2, 50), row("Finansdepartementet", 30, 1, 10), row("Forsvarsdepartementet", 5, 0, 0)]
PAGE = {"laws": 55, "laws_with_duty_candidates": 8, "law_duty_candidates": 80}   # each law once


def finding(rows: list[dict], page: dict):
    return render("ministryFinding", {"__args": [rows, page]})


def test_the_line_on_a_law_names_every_ministry_with_a_link_and_says_who_says_so():
    node = render("ministryLine", {"ministries": [OWN, "Kunnskapsdepartementet"]})
    assert text(node).startswith("Departementer: ") and "oppgitt av Lovdata" in text(node)
    assert [a["attrs"]["href"] for a in find(node, "a")] == ["#departementer/Kommunal-%20og%20distriktsdepartementet", "#departementer/Kunnskapsdepartementet"]
    assert text(render("ministryLine", {"ministries": ["Kunnskapsdepartementet"]})).startswith("Departement: ")


@pytest.mark.parametrize("document", [{}, {"ministries": None}, {"ministries": []}])
def test_a_law_without_a_ministry_has_no_line_and_no_guess(document):
    assert not render("ministryLine", document)


def test_the_finding_says_both_that_the_ministry_is_a_sign_and_what_it_leaves_out():
    said = text(finding(ROWS, PAGE))
    assert "60 av 80 paragrafer" in said and "(75 %)" in said and "Ikke validert" in said
    assert "5 av de 10 lovene der har minst én slik paragraf (50 %)" in said and "mot 3 av 45 lover ellers (7 %)" in said
    assert "Kunnskapsdepartementet (50) og Finansdepartementet (10)" in said and "Forsvarsdepartementet" not in said


def test_nothing_is_said_without_candidates_or_when_the_ministry_has_another_name():
    assert not finding(ROWS, {**PAGE, "law_duty_candidates": None}) and not finding(ROWS, {**PAGE, "law_duty_candidates": 0})
    assert not finding(ROWS[1:], PAGE)
