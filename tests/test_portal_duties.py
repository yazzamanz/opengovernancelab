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
    rows = [[text(cell) for cell in find(row, "th") + find(row, "td")] for row in find(node, "tr") if row["attrs"].get("class") != "opened"][1:]
    assert [(count, unit) for _, count, unit in rows] == [("12", "paragrafer"), ("11", "paragrafer")] + [(f"minst {c['value']}", "oppgaver") for c in DUTY_OUTSIDE_COUNTS[kind]]
    assert "ikke validert" in rows[0][0] and "måler ikke det samme" in text(node) and "ikke at listen er fullstendig" in text(node)
    assert all(c["url"].startswith("https://") and c["found_in"] and c["counter"] in ("students", "committee") for c in DUTY_OUTSIDE_COUNTS[kind])   # each count can be opened at its source


@pytest.mark.parametrize("by_a_model, marked", [(9, True), (0, False)])
def test_the_count_of_the_second_list_says_that_ai_found_most_of_it_only_when_it_did(by_a_model: int, marked: bool):
    """The line is opened, as when a reader comes back to it: what is inside is made only then (QA on PR 633)."""
    page = {"candidates": 12, "candidates_outside_kommuneloven": 11, "outside_counts": DUTY_OUTSIDE_COUNTS["law"]}
    node = render("((...a) => { openedLines.add('law-telling-vi'); return dutyCounts(...a); })", {"__args": ["law", page, {"found": 10, "found_by_a_model": by_a_model}]})
    said = next(text(p) for p in find(node, "p") if "10 paragrafer på andre måter" in text(p))
    assert "Ingen er validert" in said and ("de fleste funnet av KI" in said) is marked
    assert any("merke-ki" in s["attrs"].get("class", "").split() for s in find(node, "span")) is marked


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


# ------------------------------------------------------------- a sentence with two marked places is listed once (issue #391)

def section(number: str, *places: tuple[str, str, str, str]) -> dict:
    """A row of ``duty_candidate`` as the live build of 22 December 2026 has it: sentence, words, kind and level of each marked place."""
    return {"section_id": "section:x:" + number, "section_number": number, "section_title": "§ " + number, "levels": "kommune", "also_states_a_right": False,
            "every_statement_followed_by_not": False,
            "statements": [{"sentence": s, "words": w, "form": "kommune", "paragraph": 1, "followed_by_not": False, "kind": k, "chain_level": c} for s, w, k, c in places]}


def lines(row: dict) -> list[tuple[str, list[str]]]:
    """Each line under the section: the sentence, and the marks for kind and level."""
    (listed,) = find(render("dutyItem", row), "ul")
    return [(text(li).split("»")[0].lstrip("«"), [text(tag) for tag in find(li, "span")]) for li in find(listed, "li")]


HOL_11_1 = "Kommunen skal sørge for bevilgninger som er nødvendige for å yte tjenester og sette i verk tiltak kommunen har ansvaret for etter loven her."
KOML_13_2 = "Dersom kommunestyret eller fylkestinget vedtar at kommunen eller fylkeskommunen skal ha ombud, skal kommunestyret eller fylkestinget selv ansette ombudet."
BVL_8_3 = ("Dersom hensynet til barnet ikke taler mot det, skal barnevernstjenesten legge til rette for at foreldrene kan få tilbake omsorgen for barnet, jf. § 5-7 . "
           "Barnevernstjenesten skal systematisk og regelmessig vurdere om det er nødvendig å endre tiltaket, herunder om det er grunnlag for å fremme sak om oppheving "
           "av vedtak om omsorgsovertakelse, eller andre tiltak for å gi barnet ro og stabilitet.")
SHOULD_ASSESS = "Kommunene skal vurdere mulighetene for å sette av tilstrekkelig areal til alternative drivstoff og landstrøm til større fartøy."


def test_a_sentence_with_two_duty_verbs_is_listed_once():
    """Helse- og omsorgstjenesteloven § 11-1: both places are a task, and only one has a level."""
    row = section("11-1", (HOL_11_1, "Kommunen skal", "task", "service"), (HOL_11_1, "kommunen har ansvaret", "task", "unknown"))
    assert lines(row) == [(HOL_11_1, ["Type: sørge for noe, styrer: tjeneste"])]


def test_unknown_is_not_said_beside_a_known_kind():
    """Kommuneloven § 13-2. The row's own kinds, and the counts, leave out unknown in the same way."""
    row = section("13-2", (KOML_13_2, "kommunen eller fylkeskommunen skal", "unknown", "unknown"), (KOML_13_2, "skal kommunestyret eller fylkestinget", "organisation", "activity"))
    assert lines(row) == [(KOML_13_2, ["Type: organisering og samarbeid, styrer: gjennomføring"])]
    alone = section("13-2", (KOML_13_2, "kommunen eller fylkeskommunen skal", "unknown", "unknown"))
    assert lines(alone) == [(KOML_13_2, ["Type: ikke plassert"])]


def test_two_known_kinds_of_one_sentence_are_both_shown():
    """Barnevernsloven § 8-3. Lovdata's "§ 5-7 ." with a space keeps the reader from ending the sentence there, so it holds two duties."""
    row = section("8-3", (BVL_8_3, "skal barnevernstjenesten", "task", "service"), (BVL_8_3, "Barnevernstjenesten skal", "process", "activity"))
    assert lines(row) == [(BVL_8_3, ["Type: sørge for noe, styrer: tjeneste", "Type: saksgang og arbeidsmåte, styrer: gjennomføring"])]


def test_different_sentences_keep_their_order_and_their_own_lines():
    row = section("4", (SHOULD_ASSESS, "Kommunene skal", "process", "activity"), (HOL_11_1, "Kommunen skal", "task", "service"), (SHOULD_ASSESS, "Kommunene skal", "process", "activity"))
    assert [sentence for sentence, _ in lines(row)] == [SHOULD_ASSESS, HOL_11_1]
