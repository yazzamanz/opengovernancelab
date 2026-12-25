"""Who can change a rule (issue #593): the law's own sentence and the body it names, and nothing where the law does not say. The words here are made up for the test."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.export import export
from ogl_publish.rulepower import passes_on, powers
from ogl_publish.steps.rulepower import METHOD_VERSION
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
    ("Gebyret fastsettes av departementet i forskrift.", ["departementet"]),
    ("Kongen gir i forskrift nærmere regler om prøving.", ["Kongen"]),
    ("Departementet fastsetter satsen i forskrift.", ["departementet"]),
    ("Kongen kan for særskilte saksområder gi bestemmelser om prøving.", ["Kongen"]),
    ("Departementet eller kommunestyret selv kan gi forskrift om gebyr.", ["departementet", "kommunestyret selv"]),
    ("NOKUT kan gi forskrift om krav til vitnemålet.", ["NOKUT"]),
    ("Kultur- og vitskapsdepartementet kan fastsetje nærmare reglar.", ["Kultur- og vitskapsdepartementet"]),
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
    # Sentences of the law that the first version read wrongly (QA on pull request #661). Shortened where … stands.
    "Dokumentet kan sendes elektronisk i den form og med den fremgangsmåte som er bestemt av departementet i forskrift.",
    "Skipets eier skal gi melding til registeret, med mindre annet følger av forskrift gitt av departementet.",
    "Konkurransetilsynet kan pålegge foretak eller sammenslutninger av foretak som overtrer forbudene i § 10, § 11 eller i forskrift i medhold av § 14 , å bringe overtredelsen til opphør.",
    "Når en søknad er innlevert til Patentstyret, skal Patentstyret oversende søknaden til Det internasjonale byrået innen fristen som er fastsatt ved forskrift.",
    "Sjømatrådet skal utføre de oppgaver som er fastsatt i denne lov eller i forskrifter gitt med hjemmel i loven.",
    "Viltmyndighetene kan beslutte å gjennomføre ettersøk uten hensyn til bestemmelser gitt i forskrift i medhold av § 24 tredje ledd.",
    "Finanstilsynet skal innen én måned etter at meldingen er mottatt, gi foretaket en oversikt over hvilke regler som vil gjelde for virksomheten.",
    "Den som overtrer et pålegg gitt av tilsynsmyndigheten i medhold av bestemmelser i forskrift, straffes med bot.",
    "Departementet kan tilbakekalle godkjenning når virksomheten som er tildelt godkjenningen ikke fyller kravene som er satt i forskrift.",
    "Kongen kan ilegge overtredelsesgebyr til den som forsettlig eller uaktsomt overtrer bestemmelser i forskrift gitt med hjemmel i § 9.",
    "Kommunen kan godkjenne plassering av byggverk nærmere nabogrense enn det som følger av forskrift.",
    "Kommunen kan tildeles oppgaver i forskrift etter første ledd.",
    "Styret fastsetter regler for sitt arbeid.",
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
    assert "Loven gir denne makten til Kongen og departementet." in words and "Vi vet ikke hvem av dem" in words and "altså regjeringen" in words and "Makten kan være gitt videre" in words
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
    for part in ("Regelen: Forskrift om prøving § 3", "Man skal prøve.", "Hvem kan endre den: Loven gir denne makten til Kongen.", "Prøveloven § 1: «Kongen kan gi forskrift.»", "Vi venter lenge.", "Ikke validert: Et program"):
        assert part in words, part


@needs_node
def test_an_act_that_passes_power_on_is_shown_as_that_and_not_as_silent():
    act = {**basis("1"), "section_id": None, "section_number": None, "document_id": "forskrift:y", "document_title": "Delegering av myndighet til Prøvetilsynet", "document_short_title": None, "passes_on": True}
    words = drawn(answer("forskrift", basis("1", ("Departementet kan gi forskrift.", ["departementet"])), act))
    assert "Makten, eller en del av den, er gitt videre i: Delegering av myndighet til Prøvetilsynet." in words and "ingen slik setning" not in words


@needs_node
def test_the_text_to_copy_for_a_law_does_not_say_a_program_found_it():
    d = answer("law", basis("75", ("å gi og oppheve lover", ["Stortinget"])))["data"]
    assert "program" not in text(render("((s, d) => el('p', {}, powerText(s, d, powerAnswer(d), '')))", {"__args": [SECTION, d]}))


@needs_node
def test_where_nothing_was_found_the_page_and_the_text_do_not_say_that_a_program_found_it():
    none, silent = answer("forskrift"), answer("forskrift", basis("1"))
    assert "Et program" not in drawn(none) and "Et program har lett etter setningene." in drawn(silent) and "Et program har funnet" not in drawn(silent)
    for d in (none["data"], silent["data"]):
        assert "program" not in text(render("((s, d) => el('p', {}, powerText(s, d, powerAnswer(d), '')))", {"__args": [SECTION, d]}))


@pytest.mark.parametrize("title, passes", [
    ("Delegering av myndighet til Luftfartstilsynet etter luftfartsloven.", True), ("Myndighetsfordeling etter lov om matproduksjon.", True),
    ("Forskrift om opprettelse av fiskerisone ved Jan Mayen. Delegering av fullmakt.", True), ("Tildeling av myndighet etter tollavgiftsloven", True),
    ("Delegasjon av myndighet etter veglova", True), ("Overføring av ansvaret for losvesenet", True), ("Endringer i departementsstrukturen og i ansvarsfordelingen mellom departementene", True),
    ("Funksjonsfordeling innen myndigheten", True), ("Forskrift om opptak til høgare utdanning", False), (None, False)])
def test_the_title_says_whether_an_act_passes_power_on(title, passes: bool):
    assert passes_on(title) is passes


def test_the_figures_are_counted_from_the_reading_that_is_kept():
    """Every figure on the page and in the note is a count of the committed rows, so none can stand without them."""
    rows = [json.loads(line) for line in (ROOT / "core/publish/checks/rule_power_reading.jsonl").read_text("utf-8").splitlines()]
    assert all(r["review_status"] == "unreviewed" and r["generated_by"] and r["program_version"] == METHOD_VERSION for r in rows) and len({r["section_id"] for r in rows}) == len(rows)
    pairs = [({b.lower() for b in r["reader"]}, {b.lower() for b in r["program"]}) for r in rows]
    same, none = sum(a == b for a, b in pairs), sum(not a and not b for a, b in pairs)
    fewer, more, named = sum(b < a for a, b in pairs), sum(bool(b - a) for a, b in pairs), sum(bool(b) for _, b in pairs)
    page, note = (ROOT / "site/portal/src/power.js").read_text("utf-8"), (ROOT / "docs/research/2026-12-24-who-can-change-a-rule.md").read_text("utf-8")
    assert f"sections: {len(rows)}, same: {same}, none: {none}, missed: {fewer}," in page and same + fewer == len(rows) and more == 0   # the page says that it named none the reader did not
    for line in (f"| Same bodies, or both found none | {same} |", f"| of these, both found none | {none} |", f"| The program found fewer than the reader | {fewer} |", f"| The program named a body the reader did not | {more} |", f"named a body in {named} "):
        assert line in note, line
