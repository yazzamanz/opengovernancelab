"""Who can change a rule (issue #593): the law's own sentence and the body it names, and nothing where the law does not say. The words here are made up for the test."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.export import export
from ogl_publish.rulepower import powers
from ogl_publish.store import load
from test_portal_reader import NODE, run_reader
from test_publish import LAW, get, make_build
from test_rundskriv_comments_portal import needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
REGULATION = "forskrift:2002-02-02-2"


@pytest.mark.parametrize("sentence, bodies", [
    ("Departementet kan gi forskrift om prøving.", ["departementet"]),
    ("(2) Kongen gir nærmere regler om prøving.", ["Kongen"]),
    ("Når det trengs, kan Mattilsynet i forskrift fastsette krav.", ["Mattilsynet"]),
    ("Kongen kan fastsetje nærare føresegner i forskrift.", ["Kongen"]),
    ("Nærmere regler fastsettes av departementet.", ["departementet"]),
    ("Fristen er fastsatt i forskrift gitt av Kongen.", ["Kongen"]),
    ("Kommunestyret kan selv gi forskrift om gebyr.", ["kommunestyret"]),
    ("Statens jernbanetilsyn kan gi utfyllende bestemmelser.", ["Statens jernbanetilsyn"]),
])
def test_the_body_the_sentence_lets_make_rules(sentence: str, bodies: list[str]):
    assert powers("Loven gjelder her.\n" + sentence) == [{"quote": sentence, "bodies": bodies}]


@pytest.mark.parametrize("sentence", [
    "Departementet kan i særlige tilfeller gjøre unntak fra forskriften.",
    "Kommunen kan gi dispensasjon fra forskrift gitt i medhold av loven.",
    "Departementet kan kalle tilbake konsesjonen ved brudd på forskrift.",
    "Departementet fører tilsyn med at loven og forskriften følges.",
    "",
])
def test_a_sentence_that_lets_nobody_make_rules_gives_no_body(sentence: str):
    assert powers(sentence) == []


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("power")
    build = make_build(tmp)
    assert not [c["check"] for c in build.checks if c["check"].startswith("rule power") and not c["passed"]]
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return Api(database), tmp / "dist"


def test_the_route_and_the_static_answer_are_the_same(built):
    api, dist = built
    body = get(api, f"/v1/documents/{REGULATION}/who-can-change")
    assert body["data"]["kind"] == "forskrift" and [b["section_number"] for b in body["data"]["basis"]] == ["2"] and body["statements"]["review_status"] == "unreviewed"
    assert body["caveats"] and all(c in NORWEGIAN for c in body["caveats"])
    law = get(api, f"/v1/documents/{LAW}/who-can-change")["data"]
    assert law["kind"] == "law" and law["basis"] == [] and law["constitution"] is False   # the small build does not have the Constitution
    assert json.loads((dist / "data/build.json").read_text("utf-8"))["has_who_can_change"] is True
    if NODE is not None:
        (answer,), _ = run_reader(dist, [(f"/documents/{REGULATION}/who-can-change", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "caveats", "caveats_nb", "provenance", "statements"))


# --- the section page -------------------------------------------------------------------------------------------------------

SECTION = {"number": "3", "title": "Prøving", "text": "Man skal prøve.", "lovdata_url": "https://lovdata.no/x", "document": {"title": "Forskrift om prøving", "short_title": None}}


def basis(number: str, *said: tuple[str, list[str]]) -> dict:
    return {"section_id": "section:x" + number, "section_number": number, "section_title": None, "document_id": "law:x", "document_title": "Lov om prøving", "document_short_title": "Prøveloven", "powers": [{"quote": q, "bodies": b} for q, b in said]}


def answer(kind: str = "forskrift", *rows: dict, constitution: bool = False) -> dict:
    return {"data": {"document_id": "x", "kind": kind, "constitution": constitution, "ministries": ["Prøvedepartementet"], "basis": list(rows)}}


def drawn(power: dict) -> str:
    return text(render("whoCanChange", {"__args": [SECTION, power]}))


@needs_node
def test_the_law_answers_in_its_own_words_and_two_bodies_are_two():
    words = drawn(answer("forskrift", basis("1", ("Kongen kan gi forskrift.", ["Kongen"])), basis("2", ("Departementet kan gi forskrift.", ["departementet"])), basis("9")))
    assert "Loven gir denne makten til Kongen og departementet." in words and "Vi vet ikke hvem av dem" in words and "Den kan ha gitt makten videre" in words
    assert "«Kongen kan gi forskrift.»" in words and "Prøveloven § 9" in words and "Vi fant ingen slik setning der." in words and "Ikke validert" in words


@needs_node
def test_where_the_law_does_not_say_the_page_does_not_name_the_ministry_as_the_answer():
    for power in (answer("forskrift", basis("1")), answer("forskrift")):
        words = drawn(power)
        assert "Vi vet ikke." in words and "makten til" not in words and "Ansvarlig departement, slik Lovdata oppgir det: Prøvedepartementet." in words


@needs_node
def test_a_law_is_stortingets_and_the_constitution_is_said_to_be_that():
    assert "Stortinget. Dette er en lov" in drawn(answer("law", basis("75", ("Det tilkommer Stortinget … å gi og oppheve lover", ["Stortinget"]))))
    assert "Dette er Grunnloven." in drawn(answer("law", constitution=True))
    assert render("(s => el('p', {}, whoCanChange(s, null)))", {"__args": [SECTION]})["children"] == []


@needs_node
def test_the_text_to_copy_has_the_rule_the_answer_and_what_the_reader_wrote():
    d = answer("forskrift", basis("1", ("Kongen kan gi forskrift.", ["Kongen"])))["data"]
    words = text(render("((s, d) => el('p', {}, powerText(s, d, powerAnswer(d), 'Vi venter lenge.')))", {"__args": [SECTION, d]}))
    for part in ("Regelen: Forskrift om prøving § 3", "Man skal prøve.", "Hvem kan endre den: Loven gir denne makten til Kongen.", "Prøveloven § 1: «Kongen kan gi forskrift.»", "Vi venter lenge.", "Ingen fagperson har validert det."):
        assert part in words, part


def test_the_figures_on_the_page_are_those_of_the_note():
    page, note = (ROOT / "site/portal/src/power.js").read_text("utf-8"), (ROOT / "docs/research/2026-12-24-who-can-change-a-rule.md").read_text("utf-8")
    assert "sections: 100, same: 91, missed: 9" in page and "| 91 |" in note and "fewer than the reader | 9 |" in note and "did not | 0 |" in note
