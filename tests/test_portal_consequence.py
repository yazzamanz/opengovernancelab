"""What the portal says when a reader asks what changing a provision touches: kommuner, residents, cost and services.

Every page that asks uses one answer (site/portal/src/consequence.js). What is held here is what it may never say: that a change
will have an effect, that figures for a whole service are the provision's own, or nothing at all where a tie or a figure is missing.
"""

from __future__ import annotations

import json
import shutil

import pytest

from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

BY = {"generated_by": {"model": "Prøvemodell", "version": "1"}, "written_on": "2026-12-24"}
SERVICE = {"id": "service_type:proving", "label": "Prøving", "level": "kommune", "recipients": "den som skal prøves", "registered_services": [], "sections": [{"section_id": "section:a", "by": "section", **BY}],
           "spending": [{"code": "201", "label": "Prøving og testing", "level": "kommune", "net": 3000000, "year": "2025"}], "counts": [], "users": []}
KOMMUNER = [{"region_code": "0301", "region_name": "Oslo", "residents": 700000, "net": 2000000}, {"region_code": "4032", "region_name": "Færder", "residents": 27000, "net": 1000000},
            {"region_code": "9999", "region_name": "Uten", "residents": 200, "net": None}]


def answers(services: list[dict], figures: dict | None, **more) -> dict[str, dict]:
    facts = {"target": {"sections": ["section:a"], "name": "§ 1"}, "sections": 1, "services": services, "further": [], "duties": {"kommune": 0, "fylkeskommune": 0}, "regulations": [], "forms": [], "places": 0, **more}
    node = render("((f, g) => el('p', {}, JSON.stringify(consequence.statements(f, g))))", {"__args": [facts, figures]})
    return {row["id"]: row for row in json.loads(text(node))}


def figures(**more) -> dict:
    return {"own": SERVICE["spending"], "county": [], "kommuner": KOMMUNER, "year": "2025", "residentsYear": "2026", "people": [], **more}


def test_the_four_questions_are_answered_in_the_owners_order_with_the_source_of_each_figure():
    found = answers([SERVICE], figures(people=[{"id": "n", "n": 1234, "words": "personer prøvd", "year": "2024", "table": "12345", "label": "Prøvde"}]))
    assert list(found) == ["kommuner", "people", "cost", "services"]
    assert [row["question"] for row in found.values()] == ["Hvilke kommuner kan bli påvirket?", "Hvor mange innbyggere kan bli berørt?", "Hva koster det?", "Hvilke tjenester må oppdateres?"]
    assert found["kommuner"]["answer"] == "2 av 3 kommuner" and found["kommuner"]["refs"][0]["url"].endswith("/12367")
    assert found["people"]["answer"].endswith("234 personer prøvd") and found["people"]["refs"][0]["url"].endswith("/12345") and "hele tjenesten, ikke § 1" in found["people"]["text"]
    assert found["cost"]["answer"] == "3 mrd. kr i året i dag" and "ikke § 1 alene" in found["cost"]["text"] and "Hva en endring vil koste, finnes det ikke tall for" in found["cost"]["text"]
    assert found["services"]["answer"] == "1 tjeneste må sjekkes" and "avhenger av hva endringen går ut på" in found["services"]["text"]


def test_without_a_tie_the_answer_says_that_it_cannot_be_given_and_that_this_is_no_no():
    found = answers([], None)
    assert found["kommuner"]["answer"] == found["people"]["answer"] == found["cost"]["answer"] == "Det kan vi ikke svare på"
    assert "Det betyr ikke at ingen kommuner påvirkes" in found["kommuner"]["text"] and "Listen over tjenester er ikke fullstendig" in found["services"]["text"]
    duty = answers([], None, duties={"kommune": 1, "fylkeskommune": 0})["kommuner"]
    assert duty["answer"] == "Kan gjelde kommunene" and "Ingen har validert det" in duty["text"]


def test_a_service_without_figures_says_that_the_figure_is_missing():
    found = answers([{**SERVICE, "spending": []}], figures(own=[], kommuner=None, year=None))
    assert found["cost"]["answer"] == found["people"]["answer"] == "Vi har ikke tallet"
    assert found["kommuner"]["answer"] == "Kommunene" and "den som skal prøves" in found["people"]["text"]


def test_the_cost_alone_is_the_one_of_the_four_answers():
    """The utreder's workbench shows it in its list too (issue #1028)."""
    facts = {"target": {"sections": ["section:a"], "name": "§ 1"}, "further": [], "duties": {"kommune": 0, "fylkeskommune": 0}, "regulations": [], "forms": [], "places": 0}
    alone = lambda services: json.loads(text(render("(f => el('p', {}, JSON.stringify(consequence.costOf(f))))", {**facts, "services": services})))  # noqa: E731
    cost, whole = alone([SERVICE]), answers([SERVICE], figures())["cost"]
    assert {key: cost[key] for key in whole} == whole and (cost["amount"], cost["functions"], cost["own"]) == ("3 mrd. kr", 1, True)
    assert alone([]) is None and alone([{**SERVICE, "spending": []}]) is None


def test_a_sum_of_several_functions_names_each_with_its_amount_the_largest_first():
    own = [*SERVICE["spending"], {"code": "202", "label": "Grunnskole", "level": "kommune", "net": 9000000, "year": "2025"}]
    said = answers([{**SERVICE, "spending": own}], figures(own=own))["cost"]
    assert said["answer"].startswith("12 mrd. kr") and "«Grunnskole» 9 mrd. kr og «Prøving og testing» 3 mrd. kr" in said["text"]


def test_figures_that_can_count_one_person_twice_are_never_added():
    people = [{"id": str(n), "n": n, "words": "brukere", "year": "2024", "table": None, "label": "x"} for n in (1000, 2000)]
    said = answers([SERVICE], figures(people=people))["people"]
    assert "kan ikke legges sammen" in said["text"] and "3" + "\u00a0" + "000" not in said["text"] and said["answer"].startswith("2 tall")


def test_a_service_that_hangs_on_by_another_provision_is_kept_apart():
    further = [{**SERVICE, "links": 1, "how": "under", "through_document_id": "forskrift:x", "through_section_id": None, **BY}]
    found = answers([], None, further=further, regulations=["forskrift:x"])["services"]
    assert found["answer"] == "Ingen direkte, men 1 tjeneste kan være berørt" and "gjennom en annen bestemmelse" in found["text"] and "1 forskrift gitt med hjemmel her" in found["text"]



def test_what_names_the_whole_law_is_said_beside_the_count_of_a_section():
    named = {"documents": ["law:2001-01-01-1"], "regulations": ["forskrift:x"], "forms": ["a", "b"]}
    said = answers([], None, forms=["c"], naming_the_whole=named)["services"]["text"]
    assert said.endswith("Sjekk også 1 skjema med hjemmel her. I tillegg oppgir 1 forskrift og 2 skjemaer hele loven som hjemmel, uten å nevne § 1.")
    alone = answers([], None, naming_the_whole={**named, "documents": ["forskrift:2001-01-01-2"], "regulations": []})["services"]["text"]
    assert "Sjekk også" not in alone and alone.endswith("I tillegg oppgir 2 skjemaer hele forskriften som hjemmel, uten å nevne § 1.")
    assert "I tillegg" not in answers([], None, naming_the_whole={"documents": ["law:2001-01-01-1"], "regulations": [], "forms": []})["services"]["text"]

def test_a_list_has_one_line_to_the_answer_and_a_change_of_several_sections_one_fold():
    (a,) = find(render("consequence.way", "section:a"), "a")
    assert a["attrs"]["href"] == "#konsekvens/section%3Aa"
    assert "Hvem påvirkes av at paragrafene endres" in text(render("consequence.ofChange", {"__args": [["a", "b", "a"]]}))
    assert render("consequence.ofChange", {"__args": [[]]}) is None
