"""Filters inside pages (issue #1008): the table of forms reads everyday words too and says when it did, and the page of hearings has a text field
over title and sender whose hits do not hide in a fold. The page's own code is run in node."""

from __future__ import annotations

import shutil

import pytest

from test_hearings import TODAY, consultation, open_hearing
from test_portal_law_changes import SRC
from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

FORMS = [{"title": "Skattemelding for merverdiavgift – alminnelig næring"}, {"title": "Kompensasjon for mva til kommuner"}, {"title": "Aksjonærregisteroppgaven"}]
TABLE = """(a => dataTable("Skjemaer", [{ head: "Skjema", value: r => r.title }], a.rows, { text: a.q, ...(a.words ? { also: formWords, alsoSaid: formWordsSaid } : {}) }))"""
SAID = "Søket leste «{0}» som «merverdiavgift», etter en liste over hverdagsord laget av KI (Claude Fable 5.2, 31.12.2026). Ikke validert."


def table(q: str, words: bool = True, rows=FORMS) -> tuple[list[str], str]:
    node = render(TABLE, {"rows": rows, "q": q, "words": words})
    return [text(th) for tr in find(node, "tbody")[0]["children"] for th in find(tr, "th")], next(text(p) for p in find(node, "p") if "count" in p["attrs"].get("class", ""))


def test_the_table_of_forms_keeps_the_vat_form_for_mva_and_moms_and_says_that_a_list_was_used():
    """bedrift-1: «0 av 908 rader» for mva and for moms, though the VAT return is in the list."""
    assert table("moms") == ([FORMS[0]["title"]], "1 av 3 rader. " + SAID.format("moms"))
    # «mva» stands in one title with its own letters, and the list gives the other: both are kept, and the line says what the list did
    assert table("mva") == ([FORMS[0]["title"], FORMS[1]["title"]], "2 av 3 rader. " + SAID.format("mva"))
    assert table("merverdiavgift") == ([FORMS[0]["title"]], "1 av 3 rader") and table("aksjon") == ([FORMS[2]["title"]], "1 av 3 rader")
    assert table("mva", rows=FORMS[1:]) == ([FORMS[1]["title"]], "1 av 2 rader")   # the list gave no row, so nothing is said of it


def test_the_words_are_given_to_the_forms_only():
    """The shared table is used by many pages. Without the option it reads the letters as before."""
    assert table("moms", words=False) == (["Ingen rader passer."], "0 av 3 rader") or table("moms", words=False)[1] == "0 av 3 rader"
    assert 'id: "skjema", also: formWords, alsoSaid: formWordsSaid' in (SRC / "lists.js").read_text("utf-8")
    assert sum(path.read_text("utf-8").count("also: formWords") for path in SRC.glob("*.js")) == 1


def found(q: str) -> tuple[str, list[str]]:
    groups = [[open_hearing(1, "Endringer i straffeloven", "2027-01-04T23:59:00+01:00"), consultation(2, "Høring – NOU 2026: 16 En mer treffsikker bostøtte", "2027-03-15", ministry="Kommunal- og distriktsdepartementet")],
              [consultation(3, "Høring om bostøtte for studenter", None)], [consultation(4, "Endringer i bostøtteloven", "2026-11-01"), consultation(5, "Endringer i tolloven", "2026-11-01")]]
    node = render("(a => hearingsFound(a.groups, a.q, a.now))", {"groups": groups, "q": q, "now": TODAY})
    return text(find(node, "h2")[0]), [text(h) for h in find(node, "h3")] + [a["attrs"]["href"] for a in find(node, "a") if a["attrs"]["href"].startswith("https://www.regjeringen.no/id") or "stortinget.no/h" in a["attrs"]["href"]]


def test_typing_bostotte_shows_the_open_consultation_and_those_in_the_folds():
    head, rows = found("bostøtte")
    assert head == "3 høringer har ordene i tittelen eller hos avsenderen"
    assert rows == ["Åpen frist, den nærmeste først (1)", "Fra departementene uten oppgitt frist (1)", "Fristen er ute (1)", "https://www.regjeringen.no/id2/", "https://www.regjeringen.no/id3/", "https://www.regjeringen.no/id4/"]


def test_a_hearing_is_found_by_its_sender_and_every_word_must_be_there():
    assert found("utdanningskomiteen")[1] == ["Åpen frist, den nærmeste først (1)", "https://www.stortinget.no/h1"]
    assert found("kommunal bostøtte")[0] == "1 høring har ordene i tittelen eller hos avsenderen" and found("FINANSDEPARTEMENTET tolloven")[1] == ["Fristen er ute (1)", "https://www.regjeringen.no/id5/"]
    head, rows = found("finnes ikke")
    assert head == "Ingen høringer har ordene i tittelen eller hos avsenderen" and rows == []


def test_the_page_of_hearings_has_the_field_and_puts_the_hits_in_place_of_the_folds():
    page = (SRC / "hearings.js").read_text("utf-8")
    assert 'el("label", { for: "horing-sok" }, "Søk i høringene")' in page and "whole.hidden = Boolean(typed)" in page and "hearingsFound([open, newest, lost], typed, now)" in page
