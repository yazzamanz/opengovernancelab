"""What the page says of a coming change: Lovdata's words, a possible duty and a model's text are told apart (issue #568)."""

from __future__ import annotations

import shutil

import pytest

from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

TEXT = {"id": "change-brief-a", "title": "Prøving hvert år", "what": "Kommunen må prøve hvert år.", "clarify": ["Hvem prøver?"],
        "choice": {"question": "Hvordan prøver kommunen?", "ways": [{"way": "Selv", "for": "Nær.", "against": "Dyrt."}, {"way": "Sammen", "for": "Billig.", "against": "Avtale trengs."}]},
        "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed", "mark": "Oppsummert av KI (Prøvemodell 1, 24.12.2026). Ikke validert."}


def part(**more) -> dict:
    return {"id": "p", "part": "§ 1", "section_id": "section:2001-01-01-1:paragraf-1", "number": "1", "section_title": "Formål", "stands_under": "section", "change": "change", "timing": "in_force", "decided_by": None,
            "note": "Endres ved lov 19 juni 2026 nr. 35", "change_itself": None, "wording_by": "mark", "wording_cut": False, "duty": "section", "duty_levels": ["kommune"], "duty_sections": [], "words": 1, **more}


def entry(**more) -> dict:
    return {"document_id": "law:2001-01-01-1", "kind": "law", "title": "Lov om prøving", "short_title": "Prøveloven", "eli": "https://lovdata.no/eli/lov/2001/01/01/1", "date": "2999-01-01",
            "act_id": "law:2026-06-19-35", "act_title": None, "act_in_build": False, "levels": ["kommune"], "parts": [part()], "text": TEXT, **more}


def card(e: dict, scope: str = "kommune"):
    return render("coming.card", {"__args": [e, scope, []]})


def test_a_change_names_the_section_the_act_and_lovdata_and_marks_the_duty_and_the_text():
    node = card(entry())
    hrefs = [a["attrs"]["href"] for a in find(node, "a")]
    assert "#section/section%3A2001-01-01-1%3Aparagraf-1" in hrefs and "https://lovdata.no/eli/lov/2001/01/01/1" in hrefs
    assert "Endres ved lov 19.6.2026 nr. 35" in text(node) and "Berører paragrafer som kan gi kommunen en plikt" in text(node)
    (box,) = [s for s in find(node, "section") if s["attrs"].get("class") == "ki"]
    assert "Oppsummert av KI" in text(box) and "Prøvemodell 1" in text(box) and "Analyse fra KI" in text(box) and "Forslag fra KI" in text(box) and text(box).endswith("Ikke validert.")
    # nothing the model wrote stands outside its frame
    assert text(node).count("Kommunen må prøve hvert år") == text(box).count("Kommunen må prøve hvert år") == 1


def test_a_text_without_its_mark_is_not_drawn():
    assert "Kommunen må prøve" not in text(card(entry(text={**TEXT, "review_status": "reviewed"})))


def test_with_effect_is_not_called_in_force_and_an_unknown_part_is_said():
    assert "har virkning fra denne datoen, ikke at den er i kraft" in text(card(entry(parts=[part(timing="effect")])))
    header = entry(act_id=None, text=None, parts=[part(section_id=None, part=None, number=None, section_title=None, stands_under="header", change="starts_in_part", duty="within", duty_sections=["a", "b"])])
    said = text(card(header))
    assert "hodet sier ikke hvilke" in said and "Her står 2 paragrafer som kan gi en plikt" in said and "Endres ved" not in said


def test_a_day_that_has_passed_since_the_build_is_said():
    assert "Datoen er passert" in text(card(entry(date="2020-01-01"))) and "Datoen er passert" not in text(card(entry()))


def test_the_choices_stand_first_with_for_and_against_and_the_way_to_what_they_rest_on():
    node = render("(a => coming.overview(a.rows, a.patterns).node)", {"rows": [entry()], "patterns": []})
    said = text(node)
    assert "Hvordan prøver kommunen?" in said and said.count("For: ") == said.count("Mot: ") == 2
    assert any(a["attrs"]["href"].startswith("#kommende-endringer/kommune/") for a in find(node, "a"))
    assert render("(a => coming.overview(a.rows, a.patterns).node)", {"rows": [entry(text=None)], "patterns": []}) is None


def test_a_kommunes_page_lists_the_next_days_and_leaves_out_one_that_has_passed():
    said = text(render("coming.onKommune", {"data": [entry(date="2020-01-01", title="Gammel lov", short_title=None), entry(), entry(date=None)]}))
    assert "2 vedtatte endringer" in said and "1. januar 2999: Prøveloven" in said and "1 er vedtatt uten dato" in said and "Gammel lov" not in said and "Ikke validert" in said
    assert render("coming.onKommune", {"data": []}) is None


def test_the_lines_on_a_kommunes_page_add_up_to_the_total():
    """Issue #1030: two acts changed barnevernsloven on one day, it was named once, and 52 changes had lines for 51."""
    laws = [entry(document_id=f"law:2001-01-0{n}-1", title=f"Lov {n}", short_title=None) for n in range(1, 9)]
    said = text(render("coming.onKommune", {"data": [*laws, {**laws[0], "act_id": "law:2026-06-19-36"}]}))
    assert "9 vedtatte endringer" in said and "Lov 1 (2 endringer), Lov 2" in said and "Lov 6 og 2 til." in said, said   # 2 + 5 + 2
    two = text(render("coming.onKommune", {"data": [laws[0], {**laws[0], "act_id": "law:2026-06-19-36"}]}))
    assert "Lov 1 (2 endringer)." in two and " til." not in two


def test_a_day_the_header_does_not_explain_is_said_so_on_a_kommunes_page():
    unsaid = "(Lovdata sier ikke hvilke deler det gjelder)"
    several = entry(act_id=None, parts=[part(section_id=None, number=None, stands_under="header", change="starts_in_part", duty="within")])
    assert "Prøveloven " + unsaid in text(render("coming.onKommune", {"data": [several]}))
    assert unsaid not in text(render("coming.onKommune", {"data": [entry()]}))


def test_the_question_and_the_title_of_a_choice_stand_apart_in_copied_text():
    said = text(render("(a => coming.overview(a.rows, a.patterns).node)", {"rows": [entry()], "patterns": []}))
    assert "Hvordan prøver kommunen? Prøving hvert år." in said


def test_what_a_text_rests_on_is_linked_beside_it():
    """A text that leads to no source is not drawn at all (issue #472), so the section and the act stand in the frame itself."""
    (box,) = [s for s in find(card(entry()), "section") if s["attrs"].get("class") == "ki"]
    hrefs = [a["attrs"]["href"] for a in find(box, "a")]
    assert "Bygger på: " in text(box) and "#section/section%3A2001-01-01-1%3Aparagraf-1" in hrefs and any(h.startswith("https://lovdata.no/") for h in hrefs)
    own = entry(act_id=None, parts=[part(section_id=None, number=None, stands_under="header", change="starts", duty="within")])
    (box,) = [s for s in find(card(own), "section") if s["attrs"].get("class") == "ki"]
    assert [a["attrs"]["href"] for a in find(box, "a")] == ["https://lovdata.no/eli/lov/2001/01/01/1"]
