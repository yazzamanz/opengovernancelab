"""The reader that marks sections whose words put a duty on a kommune (issue #90). Invented law text."""

from ogl_ontology.duties import candidates, duty_statements, sentence_around, states_a_right, variety


def words(text):
    return [(s["words"], s["order"], s["levels"], s["followed_by_not"]) for s in duty_statements(text)]


def test_subject_before_the_verb():
    assert words("Kommunen skal sørge for et tilbud.") == [("Kommunen skal", "subject_first", ["kommune"], False)]
    assert words("Fylkeskommunen har ansvaret for skyss.") == [("Fylkeskommunen har ansvaret", "subject_first", ["fylkeskommune"], False)]
    assert words("Kommunane pliktar å gi opplæring.") == [("Kommunane pliktar", "subject_first", ["kommune"], False)]
    assert words("Kommunen må sørgje for det.") == [("Kommunen må sørgje", "subject_first", ["kommune"], False)]


def test_verb_before_the_subject():
    assert words("Dersom det er behov, skal kommunen tilby hjelp.") == [("skal kommunen", "verb_first", ["kommune"], False)]
    assert words("Etter søknad pliktar fylkeskommunen å gi skyss.") == [("pliktar fylkeskommunen", "verb_first", ["fylkeskommune"], False)]


def test_two_levels_named_together():
    assert words("Kommunen og fylkeskommunen skal samarbeide.") == [("Kommunen og fylkeskommunen skal", "subject_first", ["fylkeskommune", "kommune"], False)]


def test_a_not_after_the_verb_is_marked():
    assert words("Kommunen skal ikke kreve betaling.")[0][3] is True
    assert words("Kommunen skal ikkje krevje betaling.")[0][3] is True


def test_what_is_not_read():
    for text in (
        "Kommunen kan gi tilskudd.",                      # may, not must
        "Kommunens ansvar følger av loven.",              # no verb of duty beside the subject
        "Kommunestyret skal vedta planen.",               # the council, not the word kommune
        "Departementet skal varsle kommunen.",            # the kommune is not the subject
        "Skolen skal gi eleven opplæring.",               # a duty, and no kommune named
    ):
        assert duty_statements(text) == [], text


def test_sentence_is_the_one_the_words_stand_in():
    text = "Første setning står her. Kommunen skal tilby plass innen 1. august etter loven. Siste setning."
    start = text.index("Kommunen")
    assert sentence_around(text, start, start + 13) == "Kommunen skal tilby plass innen 1. august etter loven."


def test_right_and_variety():
    assert states_a_right("Barn har rett til plass.") and states_a_right("Eleven har krav på skyss.")
    assert not states_a_right("Kommunen kan gi plass.")
    assert variety("Kommunane skal ikkje krevje betaling frå dei som har eit vedtak.") == "nn"
    assert variety("Kommunene skal ikke kreve betaling fra de som har et vedtak.") == "nb"
    assert variety("Kommunen skal sørge for plass.") == "unclear"


def node(type_, id_, **fields):
    return {"type": type_, "id": id_, **fields}


GRAPH = [
    node("law", "law:2001-01-01-1", title="Lov om oppdiktede tjenester", short_title="Tjenesteloven", dokid="NL/lov/2001-01-01-1", eli="https://lovdata.no/eli/lov/2001/01/01/1"),
    node("law", "law:2002-02-02-2", title="Lov om endringer i lov om oppdiktede tjenester", dokid="NL/lov/2002-02-02-2"),
    node("law", "law:2003-03-03-3", title="Delegering av myndighet", dokid="DEL/lov/2003-03-03-3"),
    node("chapter", "chapter:2001-01-01-1:k1", law_id="law:2001-01-01-1", title="Kapittel 1. Tilbud"),
    node("section", "section:2001-01-01-1:p1", law_id="law:2001-01-01-1", chapter_id="chapter:2001-01-01-1:k1", number="1", title="§ 1. Plikt", status="in_force"),
    node("section", "section:2001-01-01-1:p2", law_id="law:2001-01-01-1", number="2", title="§ 2. Formål", status="in_force"),
    node("section", "section:2001-01-01-1:p3", law_id="law:2001-01-01-1", number="3", title="§ 3. Opphevet", status="repealed"),
    node("section", "section:2002-02-02-2:p1", law_id="law:2002-02-02-2", number="I", title="I", status="in_force"),
    node("section", "section:2003-03-03-3:p1", law_id="law:2003-03-03-3", number="1", title="§ 1", status="in_force"),
    node("paragraph", "p:1:2", section_id="section:2001-01-01-1:p1", ordinal=2, kind="ledd", text="Den som bor i kommunen, har rett til tilbudet."),
    node("paragraph", "p:1:1", section_id="section:2001-01-01-1:p1", ordinal=1, kind="ledd", text="Kommunen skal sørge for et tilbud. Ved behov skal fylkeskommunen bistå."),
    node("paragraph", "p:2:1", section_id="section:2001-01-01-1:p2", ordinal=1, kind="ledd", text="Loven skal fremme gode tjenester i kommunen."),
    node("paragraph", "p:3:1", section_id="section:2001-01-01-1:p3", ordinal=1, kind="ledd", text="Kommunen skal føre register."),
    node("paragraph", "p:4:1", section_id="section:2002-02-02-2:p1", ordinal=1, kind="ledd", text="Kommunen skal sørge for et bedre tilbud."),
    node("paragraph", "p:5:1", section_id="section:2003-03-03-3:p1", ordinal=1, kind="ledd", text="Kommunen skal utøve myndigheten."),
]


def test_candidates_read_laws_in_force_and_nothing_else():
    found = candidates(GRAPH)
    assert [r["section"] for r in found["records"]] == ["section:2001-01-01-1:p1"]
    record = found["records"][0]
    assert record["id"] == "kommune_duty:2001-01-01-1:p1" and record["type"] == "kommune_duty_section"
    assert record["levels"] == ["fylkeskommune", "kommune"]
    assert [(s["paragraph"], s["words"]) for s in record["statements"]] == [(1, "Kommunen skal"), (1, "skal fylkeskommunen")]
    assert record["statements"][1]["sentence"] == "Ved behov skal fylkeskommunen bistå."
    assert record["also_states_a_right"] is True and record["review_status"] == "unreviewed"
    assert record["law_title"] == "Tjenesteloven" and record["chapter_title"] == "Kapittel 1. Tilbud"
    report = found["report"]
    assert report["laws_read"] == 1 and report["laws_left_out"] == {"amendment_act": 1, "law_outside_folder_nl": 1}
    assert report["sections_read"] == 2 and report["sections_not_in_force_left_out"] == 1
    assert report["sections_that_name_a_kommune"] == 2 and report["candidate_sections"] == 1


# --- the test runner: the draw and the count -----------------------------------------------------------------

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("run_duty_pattern_test", Path(__file__).parents[1] / "core/ontology/lab/run_duty_pattern_test.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)


def test_draw_is_by_hash_order_and_the_same_every_time():
    found = candidates(GRAPH)
    first, second = runner.draw(found), runner.draw(found)
    assert first == second
    assert first["marked"] == ["section:2001-01-01-1:p1"] and first["unmarked"] == ["section:2001-01-01-1:p2"]
    assert first["_pool"] == {"marked": 1, "unmarked_naming_a_kommune": 1}


def test_count_of_one_group_and_what_is_not_labelled():
    labels = {"a": {"duty": "yes", "kind": "service"}, "b": {"duty": "yes", "kind": "authority"}, "c": {"duty": "no", "kind": None, "gives_a_right_without_a_duty_in_words": True}}
    counted = runner.judged(["a", "b", "c", "d"], labels)
    assert counted["labelled"] == 3 and counted["not_labelled"] == ["d"]
    assert counted["duty_on_a_kommune"]["hits"] == 2 and counted["duty_on_a_kommune"]["share"] == 0.667
    assert counted["duty_is_a_service"]["hits"] == 1 and counted["kinds_of_duty"]["authority"] == 1
    assert counted["gives_a_right_without_a_duty_in_words"] == 1
    assert runner.interval(0, 0) is None and runner.interval(5, 10) == [0.237, 0.763]


def test_agreement_between_two_readers():
    first = {"a": {"duty": "yes", "kind": "service"}, "b": {"duty": "no", "kind": None}, "c": {"duty": "yes", "kind": "other"}, "d": {"duty": "no", "kind": None}}
    second = {"a": {"duty": "yes", "kind": "authority"}, "b": {"duty": "no", "kind": None}, "c": {"duty": "no", "kind": None}, "d": {"duty": "no", "kind": None}}
    agreed = runner.agreement(["a", "b", "c", "d", "e"], first, second)
    assert agreed["sections_both_labelled"] == 4 and agreed["same_answer_on_duty"] == 3 and agreed["differ"] == ["c"]
    assert agreed["same_answer_on_duty_and_kind"] == 2 and agreed["kappa"] == 0.5
    assert runner.agreement(["x"], first, second) is None


def test_the_committed_sample_and_labels_fit_together():
    here = Path(__file__).parents[1] / "core/ontology/lab/duty_pattern_test"
    import json
    sample = json.loads((here / "sample.json").read_text("utf-8"))
    guide = json.loads((here / "kostra_guide_citations.json").read_text("utf-8"))
    drawn = sample["marked"] + sample["marked_nynorsk"] + sample["unmarked"]
    assert len(drawn) == len(set(drawn)) == 170
    for name in ("labels_builder.json", "labels.json"):  # both readers' files are held to the same rules
        labels = json.loads((here / name).read_text("utf-8"))
        assert set(drawn) | {c["section"] for c in guide["citations"]} == set(labels), name
        for label in labels.values():
            assert label["duty"] in ("yes", "no") and (label["kind"] in runner.KINDS) == (label["duty"] == "yes"), name
            assert not (label.get("gives_a_right_without_a_duty_in_words") and label["duty"] == "yes"), name
