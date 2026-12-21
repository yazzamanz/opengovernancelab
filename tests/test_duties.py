"""The reader that marks sections whose words put a duty on a kommune (issues #90 and #254).

Invented law text, but for ``READ`` and ``NOT_THE_KOMMUNES``: those are sentences from sections of current law, some cut short (Lovdata, NLOD 2.0).
"""

import pytest

from ogl_ontology.duties import candidates, duty_statements, kommune_beside_duty_verb, sentence_around, states_a_right, variety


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
        "Det skal utarbeides en plan.",                   # a passive that names nobody
        "Departementet skal varsle kommunen.",            # the kommune is not the subject
        "Skolen skal gi eleven opplæring.",               # a duty, and no kommune named
    ):
        assert duty_statements(text) == [], text


KOMMUNELOVEN = "law:2018-06-22-83"
# (section, law, sentence, words, form, levels)
READ = [
    ("pbl § 3-3", "law:2008-06-27-71", "Kommunestyret skal vedta kommunal planstrategi, kommuneplan og reguleringsplan.", "Kommunestyret skal", "body", ["kommune"]),
    ("hol § 6-1", "law:2011-06-24-30", "Kommunestyret selv skal inngå samarbeidsavtale med det regionale helseforetaket i helseregionen.", "Kommunestyret selv skal", "body", ["kommune"]),
    ("kommuneloven § 14-2", KOMMUNELOVEN, "Kommunestyret og fylkestinget skal selv vedta økonomiplanen og årsbudsjettet.", "Kommunestyret og fylkestinget skal", "body", ["fylkeskommune", "kommune"]),
    ("kommuneloven § 14-5", KOMMUNELOVEN, "Hvis utviklingen tilsier vesentlige avvik, skal kommunedirektøren foreslå endringer i årsbudsjettet.", "skal kommunedirektøren", "body", ["kommune"]),
    ("kommuneloven § 23-5", KOMMUNELOVEN, "Kontrollutvalget skal rapportere resultatene av sitt arbeid til kommunestyret eller fylkestinget.", "Kontrollutvalget skal", "body", ["kommune"]),
    ("bvl § 3-1", "law:2021-06-18-97", "Barnevernstjenesten skal tilby og iverksette hjelpetiltak for barnet og foreldrene.", "Barnevernstjenesten skal", "body", ["kommune"]),
    ("bvl § 8-1", "law:2021-06-18-97", "Etter at et vedtak om hjelpetiltak er iverksatt, skal barnevernstjenesten følge med på hvordan det går med barnet.", "skal barnevernstjenesten", "body", ["kommune"]),
    ("barnelova § 13-2", "law:2025-06-20-40", "Barnevernstenesta skal ta avgjerd om kor barnet skal bu.", "Barnevernstenesta skal", "body", ["kommune"]),
    ("pbl § 4-3", "law:2008-06-27-71", "Ved utarbeidelse av planer for utbygging skal planmyndigheten påse at risiko- og sårbarhetsanalyse gjennomføres for planområdet.", "skal planmyndigheten", "body", ["kommune"]),
    ("nav-loven § 8", "law:2006-06-16-20", "Sosialtjenesten plikter å gi opplysninger og bistand og avgi uttalelser til etaten.", "Sosialtjenesten plikter", "body", ["kommune"]),
    ("friluftsloven § 22", "law:1957-06-28-16", "Kommunen, fylkeskommunen og statsforvalteren skal arbeide for å fremme friluftsformål innen sitt område.",
     "Kommunen, fylkeskommunen og statsforvalteren skal", "shared", ["fylkeskommune", "kommune"]),
    ("gravplassloven § 9", "law:1996-06-07-32", "Dersom ingen sørger for gravferd, skal denne besørges av kommunen hvor avdøde hadde bopel ved dødsfallet.", "skal denne besørges av kommunen", "passive", ["kommune"]),
    ("kommuneloven § 23-3", KOMMUNELOVEN, "Planen skal vedtas av kommunestyret og fylkestinget selv.", "skal vedtas av kommunestyret", "passive", ["kommune"]),
    ("friluftsloven", "law:1957-06-28-16", "Kommunen sørger for at vedtak straks blir kunngjort i en eller flere aviser.", "Kommunen sørger", "present", ["kommune"]),
    ("eigedomsskattelova § 8 A-3", "law:1975-06-06-29", "Kommunen dekkjer kostnadene ved taksering.", "Kommunen dekkjer", "present", ["kommune"]),
    ("tobakksskadeloven § 35", "law:1973-03-09-14", "Kommunen fører tilsyn med at registrerte salgssteder overholder loven.", "Kommunen fører tilsyn", "present", ["kommune"]),
]


@pytest.mark.parametrize(("section", "law", "sentence", "words_", "form", "levels"), READ, ids=[r[0] + " " + r[4] for r in READ])
def test_bodies_services_passives_and_the_present_tense_are_read(section, law, sentence, words_, form, levels):
    assert [(s["words"], s["form"], s["levels"]) for s in duty_statements(sentence, law)] == [(words_, form, levels)]
    assert not kommune_beside_duty_verb(sentence)  # version 1 did not see it


NOT_THE_KOMMUNES = [
    ("straffeprosessloven § 216h: a committee of the state", "law:1981-05-22-25", "Kontrollutvalget skal føre kontroll med politiets og påtalemyndighetens behandling av saker etter dette kapittel."),
    ("Helsingforsavtalen art. 61: the presidency of the Nordic Council of Ministers", "law:1962-03-23-2", "Formannskapet har ansvaret for å samordne det nordiske regjeringssamarbeidet."),
    ("kommuneloven § 9-16: the body is given something", KOMMUNELOVEN, "Kommunedirektøren skal gis anledning til å uttale seg før styret treffer vedtak."),
    ("kommuneloven § 9-9: the body is told", KOMMUNELOVEN, "Før styret behandler saken, skal kommunedirektøren varsles."),
    ("bvl § 3-7: the child is examined", "law:2021-06-18-97", "Nemnda kan vedta at barnet med bistand fra barnevernstjenesten skal undersøkes av lege."),
    ("bvl § 2-7: a purpose, not a duty", "law:2021-06-18-97", "Det er nødvendig for at barnevernstjenesten skal kunne gjennomføre sine oppgaver."),
    ("partiloven § 10: the support is paid", "law:2005-06-17-102", "Støtten til de folkevalgte gruppene i fylkestinget og kommunestyret skal ytes forholdsmessig."),
    ("barnehageloven § 55: the kommune gets a say", "law:2005-06-17-64", "Kommunen og foreldrerådet skal få mulighet til å uttale seg."),
    ("akvakulturloven § 6: the ministry may decide which", "law:2005-06-17-79", "Departementet kan gi bestemmelser om hvilke søknader som skal behandles av fylkeskommunene."),
    ("motorferdselloven § 41: a condition", "law:2026-06-19-53", "Når kommunen gir tillatelse til kjøring, skal den kartfeste traseen."),
    ("yrkestransportlova § 13: who decides", "law:2002-06-21-45", "Kommunen gjev likevel løyve innanfor kommunegrensa."),
    ("pbl § 11-9: a power", "law:2008-06-27-71", "Kommunen kan uavhengig av arealformål vedta bestemmelser til kommuneplanens arealdel."),
    ("pbl § 12-14: a power", "law:2008-06-27-71", "Kommunestyret kan delegere myndigheten til å treffe vedtak om endringer i reguleringsplan."),
]


@pytest.mark.parametrize(("why", "law", "sentence"), NOT_THE_KOMMUNES, ids=[r[0].split(":")[0] for r in NOT_THE_KOMMUNES])
def test_what_looks_like_a_duty_on_the_kommune_and_is_not(why, law, sentence):
    assert duty_statements(sentence, law) == [], why


def test_a_place_in_the_text_is_one_statement_in_its_first_form():
    assert [(s["words"], s["form"]) for s in duty_statements("Kommunen og fylkeskommunen skal samarbeide.")] == [("Kommunen og fylkeskommunen skal", "kommune")]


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


def test_version_2_adds_what_only_it_marks_to_version_1s_sample():
    extra = [node("section", "section:2001-01-01-1:p4", law_id="law:2001-01-01-1", number="4", title="§ 4", status="in_force"),
             node("paragraph", "p:6:1", section_id="section:2001-01-01-1:p4", ordinal=1, kind="ledd", text="Kommunestyret skal vedta planen.")]
    found = candidates(GRAPH + extra)
    assert runner.draw(found)["marked"] == ["section:2001-01-01-1:p1"] and runner.draw(found)["_pool"]["marked"] == 1  # version 1's draw stands
    second = runner.draw_2(found)
    assert second["newly_marked"] == ["section:2001-01-01-1:p4"] and second["unmarked_2"] == ["section:2001-01-01-1:p2"]
    counted = runner.count_version_2({"marked": ["section:2001-01-01-1:p1"]}, second, {"section:2001-01-01-1:p1": {"duty": "yes", "kind": "service"}},
                                     {"section:2001-01-01-1:p4": {"duty": "yes", "kind": "organisation"}, "section:2001-01-01-1:p2": {"duty": "no", "kind": None}}, found, None)
    assert counted["over_all_sections"]["marked_with_a_duty"] == 2 and counted["over_all_sections"]["unmarked_with_a_duty"] == 0


def test_the_rights_reader_keeps_the_rule_it_was_measured_with():
    from ogl_ontology.duties.rights import rights
    graph = [node("law", "law:2001-01-01-1", title="Lov om oppdiktede tjenester", dokid="NL/lov/2001-01-01-1")]
    for n, text in enumerate(["Kommunestyret skal vedta planen.", "Barnevernstjenesten skal gi hjelp.", "Kommunestyret skal føre register.", "Den som er syk, har rett til hjelp."], 1):
        graph += [node("section", f"section:2001-01-01-1:p{n}", law_id="law:2001-01-01-1", number=str(n), title=f"§ {n}", status="in_force"),
                  node("paragraph", f"p:{n}", section_id=f"section:2001-01-01-1:p{n}", ordinal=1, kind="ledd", text=text)]
    assert candidates(graph)["report"]["candidate_sections"] == 3
    (right,) = rights(graph)["records"]
    assert right["kommune_duty_sections_in_law"] == 0 and right["candidate"] is False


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
    # version 2 (issue #254): every section only it marks, and a new draw; and the answers of version 1 the wider definition changed
    second = json.loads((here / "sample_2.json").read_text("utf-8"))
    drawn_2 = second["newly_marked"] + second["unmarked_2"]
    assert len(drawn_2) == len(set(drawn_2)) == second["_pool"]["newly_marked"] + 60
    for name in ("labels_2_builder.json", "labels_2.json"):
        if (here / name).exists():
            labels = json.loads((here / name).read_text("utf-8"))
            assert set(drawn_2) <= set(labels) <= set(drawn_2) | set(sample["marked"]), name
            assert all(label["duty"] in ("yes", "no") and (label["kind"] in runner.KINDS) == (label["duty"] == "yes") for label in labels.values()), name
    for name in ("labels_builder.json", "labels.json"):  # both readers' files are held to the same rules
        labels = json.loads((here / name).read_text("utf-8"))
        assert set(drawn) | {c["section"] for c in guide["citations"]} == set(labels), name
        for label in labels.values():
            assert label["duty"] in ("yes", "no") and (label["kind"] in runner.KINDS) == (label["duty"] == "yes"), name
            assert not (label.get("gives_a_right_without_a_duty_in_words") and label["duty"] == "yes"), name
