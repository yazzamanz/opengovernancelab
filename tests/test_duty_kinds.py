"""The kind of a duty and its level in the result chain, read from the words of a marked sentence (issue #271)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from ogl_ontology.duties import duty_statements, kinds
from ogl_ontology.duties.kinds import CHAIN_LEVELS, KINDS, UNKNOWN, of_section, with_kinds

VOCABULARY = Path(kinds.__file__).parent / "data/duty_kinds.json"


def read(sentence: str) -> tuple[str, str]:
    """The sentence through the duty reader and then the kinds, as in the build."""
    found = with_kinds(duty_statements(sentence))
    return found[0]["kind"], found[0]["chain_level"]


@pytest.mark.parametrize("sentence, kind, level", [
    ("Kommunen skal sørge for tolketjenester.", "task", "service"),
    ("Kommunen skal tilby forhåndskonferanse.", "task", "service"),
    ("Kommunen skal gi opplysning, råd og veiledning.", "task", "service"),
    ("Kommunen skal arbeide for å fremme formålet med loven.", "task", "unknown"),
    ("Kommunen skal oppfylle retten til grunnskoleopplæring.", "right", "service"),
    ("Kommunen skal gi tilskudd til private barnehager som har rett til tilskudd.", "right", "service"),
    ("Kommunen skal sørge for at et tilstrekkelig antall leger deltar i ordningen.", "norm", "input"),
    ("Kommunen skal sørgje for at dei som er tilsette i lærarstilling, har relevant kompetanse.", "competence", "input"),
    ("Fylkeskommunen skal innhente politiattest fra personellet.", "competence", "input"),
    ("Kommunen skal vurdere om vilkårene er oppfylt.", "process", "activity"),
    ("Søknaden skal avgjøres av kommunen innen tre uker.", "process", "activity"),
    ("Kommunen plikter årlig innen 15. februar å rapportere opplysninger til staten.", "documentation", "activity"),
    ("Kommunen skal ha oversikt over vannforsyningen.", "documentation", "activity"),
    ("Kommunen skal ha en koordinerende enhet.", "organisation", "activity"),
    ("Kommunen skal samarbeide med fylkeskommunen.", "organisation", "activity"),
    ("Kommunestyret skal sørge for at det blir utarbeidet reguleringsplan.", "plan", "activity"),
    ("Kommunen skal føre tilsyn med at loven blir fulgt.", "supervision", "activity"),
    ("Kommunen fører tilsyn med at loven blir fulgt.", "supervision", "activity"),
    ("Fylkeskommunen skal sende klaga til direktoratet.", "appeal", "activity"),
])
def test_the_kind_and_the_level_follow_from_the_words(sentence: str, kind: str, level: str):
    assert read(sentence) == (kind, level)


@pytest.mark.parametrize("sentence", [
    "Søkeren skal gi det som er nødvendig for at kommunen skal kunne gi tillatelse.",   # the duty is another's
    "Alle barnehager i kommunen skal samarbeide om opptak.",
    "Før utskriving skal kommunen varsles.",                                            # done to the kommune
    "Følgjande kommunar skal sokne til Agder jordskifterett: Lund og Sirdal.",
    "Kommunen skal blant annet:",                                                       # cut off
])
def test_a_sentence_no_rule_reads_is_unknown_and_not_a_guess(sentence: str):
    assert read(sentence) == (UNKNOWN, UNKNOWN)


def test_the_narrow_kind_goes_before_the_wide_and_the_verb_after_a_says_what_the_duty_is():
    assert read("Kommunen har ansvar for å føre tilsyn med ordningen.")[0] == "supervision"
    assert read("Kommunen skal sørge for å rapportere utslipp.")[0] == "documentation"


def test_two_marks_with_the_same_words_in_one_sentence_are_read_apart():
    text = "Hvis kommunen skal ha valg, og kommunen skal vurdere stedet, gjelder loven."
    first, second = with_kinds([{"sentence": text, "words": "kommunen skal", "form": "kommune", "paragraph": 1}] * 2)
    assert first["kind"] == UNKNOWN and second["kind"] == "process"


def test_a_section_has_every_known_kind_and_unknown_only_alone():
    assert of_section(["plan", UNKNOWN, "task", "plan"], KINDS) == ["task", "plan"]
    assert of_section([UNKNOWN], KINDS) == of_section([], KINDS) == [UNKNOWN]


def test_the_skos_list_has_the_kinds_and_the_levels_and_the_page_uses_its_words():
    graph = json.loads(VOCABULARY.read_text("utf-8"))["@graph"]
    schemes = {s["@id"].rsplit("/", 1)[1]: [c for c in graph if c.get("skos:inScheme") == {"@id": s["@id"]}] for s in graph if s["@type"] == "skos:ConceptScheme"}
    assert [c["skos:notation"] for c in schemes["duty-kind"]] == list(KINDS) and [c["skos:notation"] for c in schemes["duty-chain-level"]] == list(CHAIN_LEVELS)
    assert all(c["skos:definition"]["nb"] and c["skos:definition"]["en"] for concepts in schemes.values() for c in concepts)
    page = (Path(__file__).parents[1] / "site/portal/src/lists.js").read_text("utf-8")
    for concepts, name in ((schemes["duty-kind"], "DUTY_KINDS"), (schemes["duty-chain-level"], "CHAIN_LEVELS")):
        line = next(x for x in page.splitlines() if x.startswith(f"const {name} = "))
        assert all(f'{c["skos:notation"]}: "{c["skos:prefLabel"]["nb"]}"' in line for c in concepts) and 'unknown: "ikke plassert"' in line


def test_the_test_is_drawn_from_candidates_the_rules_were_not_written_from():
    import sys
    lab = Path(__file__).parents[1] / "core/ontology/lab"
    sys.path.insert(0, str(lab))
    import run_duty_kind_test as runner
    sample = json.loads((lab / "duty_kind_test/sample.json").read_text("utf-8"))
    ids = [i for group in runner.GROUPS for i in sample[group]]
    assert len(ids) == len(set(ids)) == 155 and not any(runner.for_writing_rules(i.split("#")[0]) for i in ids)


# --- the page ---------------------------------------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_the_page_shows_the_kinds_beside_the_total_with_the_unit_and_the_test():
    from test_rundskriv_comments_portal import find, render, text
    page = {"candidates": 12, "kinds": [{"kind": "norm", "candidates": 3, "right_in_test": [5, 13], "read_in_test": 15}, {"kind": "unknown", "candidates": 9, "right_in_test": [8, 8], "read_in_test": 15}],
            "chain_levels": [{"chain_level": "input", "candidates": 3}, {"chain_level": "unknown", "candidates": 9}]}
    node = render("dutyKinds", page)
    rows = [[text(c) for c in find(r, "th") + find(r, "td")][:3] for r in find(node, "tr")]
    assert rows[0] == ["Type", "Paragrafer", "Riktig type i stikkprøve"]
    assert ["Antall eller størrelse loven setter et tall, for eksempel på bemanning", "3", "5–13 av 15"] in rows and ["Ikke plassert programmet klarte ikke å velge en type", "9", "8 av 15"] in rows
    assert "to KI-lesere" in text(node) and "Ingen jurist har kontrollert" in text(node)   # the figure is what two AI readers said, and the page says so where it stands
    shown = text(render("dutyKinds", {**page, "kinds": [*page["kinds"], {"kind": "supervision", "candidates": 1}]}))
    assert "ikke statens tilsyn med kommunen" in shown   # the word is read as the state's supervision otherwise (QA on PR 369)
    assert "mest" not in text(node) and "minst" not in text(node)   # no order between the levels: nothing in the data shows one (QA on PR 369)
    assert "Ikke validert" in text(node) and "sortert de 12 paragrafene" in text(node) and "kan ikke legges sammen" in text(node)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_each_sentence_says_its_kind_and_a_row_without_one_says_nothing():
    from test_rundskriv_comments_portal import render, text
    row = {"section_id": "section:2001-01-01-1:p1", "section_number": "1", "section_title": "§ 1", "levels": "kommune", "also_states_a_right": False, "every_statement_followed_by_not": False}
    said = {"sentence": "Kommunen skal lage en plan.", "followed_by_not": False}
    # the candidates stand in the shared table (issue #302): the kind is a column of its own, and is left out when no row has one
    with_kind = text(render("dutyTable", {"__args": [[{**row, "statements": [{**said, "kind": "plan", "chain_level": "activity"}]}], "en lov"]}))
    assert "Type" in with_kind and "plan eller budsjett (styrer: gjennomføring)" in with_kind
    assert "Type" not in text(render("dutyTable", {"__args": [[{**row, "statements": [said]}], "en lov"]}))


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_a_line_opens_with_a_button_that_says_if_it_is_open_and_is_closed_at_first():
    from test_rundskriv_comments_portal import find, render
    node = render("dutyKinds", {"candidates": 1, "kinds": [{"kind": "plan", "candidates": 1, "right_in_test": [15, 15], "read_in_test": 15}], "chain_levels": [{"chain_level": "activity", "candidates": 1}]})
    buttons, inside = find(node, "button"), [r for r in find(node, "tr") if r["attrs"].get("class") == "opened"]
    assert len(buttons) == len(inside) == 2 and all("hidden" in r["attrs"] for r in inside)
    assert [(b["attrs"]["aria-expanded"], b["attrs"]["aria-controls"]) for b in buttons] == [("false", r["attrs"]["id"]) for r in inside]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
@pytest.mark.parametrize("row, words", [
    ({"kind": "plan", "right_in_test": [15, 15], "read_in_test": 15}, "Hver av dem mente at typen var riktig i 15 av 15."),
    ({"kind": "norm", "right_in_test": [5, 13], "read_in_test": 15}, "Den ene mente at typen var riktig i 5, den andre i 13."),
    ({"kind": "unknown", "right_in_test": [8, 8], "read_in_test": 15}, "Hver av dem mente at ingen av typene passet i 8 av 15."),
    ({"kind": "plan"}, "Denne typen er ikke prøvd.")])
def test_the_test_is_said_in_words_for_each_type(row, words):
    from test_rundskriv_comments_portal import render, text
    assert words in text(render('(r => el("p", {}, testedWords(r)))', row))
