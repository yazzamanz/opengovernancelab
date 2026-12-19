"""The reader that marks sections whose words give someone a right (issue #92). Invented law text."""

from ogl_ontology.duties.rights import names_a_kommune, right_statements, rights


def forms(text):
    return [(s["words"], s["form"]) for s in right_statements(text)]


def test_the_words_of_a_right():
    assert forms("Barnet har rett til plass.") == [("har rett til", "has_a_right")]
    assert forms("Den som trenger det, har krav på stønad.") == [("har krav på", "has_a_right")]
    assert forms("Eleven har også rett til skyss.") == [("har også rett til", "has_a_right")]
    assert forms("Deltakaren har rett og plikt til opplæring.") == [("har rett og plikt til", "has_a_right")]
    assert forms("Rett til program forutsetter en vurdering.") == [("Rett til", "names_a_right")]
    assert forms("Retten til plass gjelder fra august.") == [("Retten til", "names_a_right")]


def test_a_denial_is_its_own_form():
    assert forms("Den som avbryter, har ikke rett til stønad.") == [("har ikke rett til", "denies_a_right")]
    assert forms("Eleven har ikkje krav på skyss.") == [("har ikkje krav på", "denies_a_right")]


def test_no_words_of_a_right():
    for text in ("Kommunen skal sørge for et tilbud.", "Retten kan oppnevne en sakkyndig.", "Kravet må settes fram skriftlig."):
        assert right_statements(text) == [], text


def test_kommune_is_the_word_and_not_kommunikasjon():
    assert names_a_kommune("bosatt i kommunen") and names_a_kommune("kommunale tjenester") and names_a_kommune("Fylkeskommunar")
    assert not names_a_kommune("elektronisk kommunikasjon") and not names_a_kommune("kommunestyret")


def node(type_, id_, **fields):
    return {"type": type_, "id": id_, **fields}


def law(number, title):
    return node("law", f"law:{number}", title=title, dokid=f"NL/lov/{number}")


def section(number, key, title, text):
    return [node("section", f"section:{number}:{key}", law_id=f"law:{number}", number=key, title=title, status="in_force"),
            node("paragraph", f"p:{number}:{key}", section_id=f"section:{number}:{key}", ordinal=1, kind="ledd", text=text)]


GRAPH = [
    law("2001-01-01-1", "Lov om oppdiktede kommunale tjenester"), law("2002-02-02-2", "Lov om oppdiktet arbeidsliv"), law("2003-03-03-3", "Lov om oppdiktet arv"),
    *section("2001-01-01-1", "1", "§ 1. Ansvar", "Kommunen skal sørge for tjenester etter loven."),
    *section("2001-01-01-1", "1a", "§ 1a. Plan", "Kommunen skal ha en plan."),
    *section("2001-01-01-1", "1b", "§ 1b. Tilsyn", "Kommunen skal føre tilsyn."),
    *section("2003-03-03-3", "1", "§ 1. Varsel", "Kommunen skal varsles. Ved tvil skal kommunen avgjøre."),
    *section("2003-03-03-3", "2", "§ 2. Arv", "Ektefellen har rett til arv."),
    *section("2001-01-01-1", "2", "§ 2. Stønad", "Den som ikke kan sørge for seg selv, har krav på stønad."),
    *section("2001-01-01-1", "3", "§ 3. Rett til program", "Programmet gjelder for personer mellom 18 og 67 år."),
    *section("2001-01-01-1", "4", "§ 4. Bortfall", "Den som avbryter programmet, har ikke rett til stønad."),
    *section("2002-02-02-2", "1", "§ 1. Ferie", "Arbeidstakeren har rett til ferie."),
    *section("2002-02-02-2", "2", "§ 2. Bolig", "Den som bor i kommunen, har rett til å stå på liste."),
]


def test_candidates_are_rights_in_a_law_that_speaks_of_the_kommune():
    found = rights(GRAPH)
    by_section = {r["section_number"] + "/" + r["law"][-1]: r for r in found["records"]}
    assert set(by_section) == {"2/1", "3/1", "4/1", "1/2", "2/2", "2/3"}
    assert by_section["2/1"]["candidate"] and by_section["2/1"]["names_a_kommune"] is False and by_section["2/1"]["kommune_duty_sections_in_law"] == 3
    assert by_section["3/1"]["candidate"] and by_section["3/1"]["forms"] == ["in_heading"] and by_section["3/1"]["statements"] == []
    assert by_section["4/1"]["candidate"] is False and by_section["4/1"]["forms"] == ["denies_a_right"]
    assert by_section["1/2"]["candidate"] is False                   # a right against an employer, in a law with no duty on a kommune
    assert by_section["2/3"]["candidate"] is False and by_section["2/3"]["kommune_duty_sections_in_law"] == 1  # one stray duty section in the law
    assert by_section["2/2"]["candidate"] and by_section["2/2"]["names_a_kommune"]
    assert by_section["2/1"]["id"] == "right:2001-01-01-1:2" and by_section["2/1"]["review_status"] == "unreviewed"
    report = found["report"]
    assert report["sections_with_the_words_of_a_right"] == 6 and report["candidate_sections"] == 3
    assert report["sections_marked_by_the_duty_reader"] == 4 and report["sections_marked_by_either_reader"] == 7


# --- the test runner ---------------------------------------------------------------------------------------

import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("run_right_pattern_test", Path(__file__).parents[1] / "core/ontology/lab/run_right_pattern_test.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)


def test_draw_groups_and_what_is_left_out():
    drawn = runner.draw(rights(GRAPH))
    assert drawn == runner.draw(rights(GRAPH))
    assert set(drawn["candidates"]) == {"section:2001-01-01-1:2", "section:2001-01-01-1:3", "section:2002-02-02-2:2"}
    assert set(drawn["rights_not_candidates"]) == {"section:2002-02-02-2:1", "section:2003-03-03-3:2"}   # the denial is not drawn
    assert drawn["neither"] == [] and drawn["seen_before"] == []
    assert drawn["_pool"] == {"candidates": 3, "rights_not_candidates": 2, "neither": 0}


def test_count_of_one_group():
    labels = {"a": {"right": "yes", "from_kommune": "yes", "kind": "service"}, "b": {"right": "yes", "from_kommune": "no", "kind": None},
              "c": {"right": "yes", "from_kommune": "unclear", "kind": None}, "d": {"right": "no", "from_kommune": None, "kind": None, "service_in_other_words": True}}
    counted = runner.judged(["a", "b", "c", "d", "e"], labels)
    assert counted["labelled"] == 4 and counted["not_labelled"] == ["e"]
    assert counted["gives_a_right"]["hits"] == 3 and counted["a_kommune_must_give_it"]["hits"] == 1
    assert counted["unclear_who_must_give_it"] == 1 and counted["is_a_service"]["hits"] == 1 and counted["service_in_other_words"]["hits"] == 1
    other = {**labels, "b": {"right": "yes", "from_kommune": "yes", "kind": "procedure"}}
    agreed = runner.agreement(["a", "b", "c", "d"], labels, other)
    assert agreed["same_answer"] == 3 and agreed["differ"] == ["b"]


def test_the_committed_sample_and_labels_fit_together():
    here = Path(__file__).parents[1] / "core/ontology/lab/right_pattern_test"
    sample = json.loads((here / "sample.json").read_text("utf-8"))
    drawn = [s for group in runner.SIZES for s in sample[group]]
    assert len(drawn) == len(set(drawn)) == 170 and not set(drawn) & set(sample["seen_before"])
    assert len(sample["seen_before"]) == 9
    for name in ("labels_builder.json", "labels.json"):  # both readers' files are held to the same rules
        labels = json.loads((here / name).read_text("utf-8"))
        assert set(drawn) == set(labels), name
        for label in labels.values():
            assert label["right"] in ("yes", "no") and (label.get("from_kommune") in ("yes", "no", "unclear")) == (label["right"] == "yes"), name
            assert (label.get("kind") in runner.KINDS) == (label.get("from_kommune") == "yes"), name
