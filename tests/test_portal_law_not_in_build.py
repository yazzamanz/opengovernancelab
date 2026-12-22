"""A citation to a law the build does not have (issue #405, persona task P-3). The page says that the law is not in the
data and that it cannot say where the provision stands now. It never calls the law repealed and names no successor
(AGENTS.md rule 5): nothing in the data says either."""

from __future__ import annotations

import shutil

import pytest

from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
BLOCK = '(c => citationBlock(c) || document.createElement("nothing"))'   # the harness prints a node, so "nothing" gets one


def cite(name, numbers=("4-5",), chapters=()):
    """The shape /v1/cite answers with when no document has the name."""
    return {"name": name, "number": numbers[0] if numbers else None, "numbers": list(numbers), "range": [], "chapter_numbers": list(chapters), "chapter_range": [],
            "unread": [], "documents": [], "sections": [], "chapters": []}


def test_a_law_that_is_not_in_the_build_is_said_so_in_plain_words():
    block = render(BLOCK, cite("barnevernloven"))
    said = text(block)
    assert said.startswith("«barnevernloven» er ikke i datagrunnlaget.")
    assert "fra Lovdatas samling av gjeldende regelverk" in said
    assert "som gjelder nå" not in said and "i gjeldende lover" not in said, "the data also holds laws that are passed and not in force (QA on PR 408)"
    assert "siden kan ikke si hvor bestemmelsen står nå" in said
    assert "Treffene under er fra ordsøket" in said


def test_the_page_does_not_call_the_law_repealed_and_names_no_law_in_its_place():
    said = text(render(BLOCK, cite("barnevernloven")))
    assert "Loven kan hete noe annet enn det du skrev, eller den kan være opphevet eller avløst av en ny." in said, "what may be so is said as what may be so, the other name first"
    import re
    assert not re.search(r"\b(er|ble|blei) (opphevet|avløst|erstattet)\b", said), "the page states it as a fact"
    assert "barnevernsloven" not in said and "gjelder ikke lenger" not in said


def test_the_reader_is_given_a_search_among_the_names_and_nothing_is_chosen_for_them():
    links = find(render(BLOCK, cite("barnevernloven")), "a")
    assert [(a["attrs"]["href"], text(a)) for a in links] == [("#search/document/barnevern*", "Søk etter lignende navn blant lovene og forskriftene")]
    assert find(render(BLOCK, cite("lov om barneverntjenester")), "a")[0]["attrs"]["href"] == "#search/document/barneverntjenester*"


@pytest.mark.parametrize("name", ["barnevernloven", "opplæringslova", "lov om barneverntjenester", "byggesaksforskriften", "forskrift om byggesak", "LOV-1992-07-17-100",
                                  "plan- og bygningsloven", "helse- og omsorgstjenesteloven", "arbeids- og velferdsforvaltningsloven", "lov om sosiale tjenester"])
def test_a_name_that_reads_as_a_laws_or_a_regulations_gets_the_words(name):
    assert "er ikke i datagrunnlaget" in text(render(BLOCK, cite(name)))


@pytest.mark.parametrize("name", ["barnehage", "en setning med", "kommunen skal etter", "", None,
                                  "loven", "forskriften", "etter denne lov", "samme lov", "lova", "i forskrift", "lov om",   # the bare words: QA on PR 408
                                  # words in front of a name, also of a law that is in the data and in force: QA on PR 408, round 2
                                  "i barnevernsloven", "kommunen skal etter barnevernsloven", "etter barnevernloven", "se også barnehageloven", "og barnevernloven",
                                  # a word, "og" and a name are two things; only a hyphen before "og" makes one name: QA on PR 408, round 3
                                  "kommunen og barnevernsloven", "barn og barnevernloven", "plan og bygningsloven"])
def test_words_before_a_sign_that_are_no_laws_name_get_nothing(name):
    """/cite reads whatever stands before § as a name. Only a name that reads as a law's is answered; the rest is a word search."""
    assert render(BLOCK, cite(name))["tag"] == "nothing"


def test_a_regulation_is_called_a_regulation():
    for name in ("byggesaksforskriften", "forskrift om barnehagers"):
        said = text(render(BLOCK, cite(name)))
        assert "Forskriften kan hete noe annet" in said and "Loven kan" not in said, name
    assert "Loven kan hete noe annet" in text(render(BLOCK, cite("opplæringslova")))


def test_an_id_is_answered_as_an_id_with_no_search_for_a_name():
    block = render(BLOCK, cite("lov-1992-07-17-100"))
    said = text(block)
    assert said.startswith("«LOV-1992-07-17-100» er ikke i datagrunnlaget.") and "Ingen lov eller forskrift med denne id-en er i samlingen." in said
    assert "kan hete noe annet" not in said and find(block, "a") == []


def test_the_search_among_names_is_never_a_search_for_everything():
    for name in ("barnevernloven", "lov om barneverntjenester", "byggesaksforskriften", "forskrift om byggesak"):
        for a in find(render(BLOCK, cite(name)), "a"):
            assert len(a["attrs"]["href"].split("/")[-1].rstrip("*")) >= 3, (name, a["attrs"]["href"])


def test_a_name_without_a_section_or_a_chapter_gets_nothing_and_a_chapter_alone_is_enough():
    assert render(BLOCK, cite("barnevernloven", numbers=()))["tag"] == "nothing"
    assert "er ikke i datagrunnlaget" in text(render(BLOCK, cite("barnevernloven", numbers=(), chapters=("4",))))


def test_a_law_that_is_in_the_build_is_answered_as_before():
    found = {**cite("matloven", ("7",)), "documents": [{"id": "law:2003-12-19-124", "kind": "law", "title": "Lov om matproduksjon", "short_title": "Matloven", "in_force_state": "in_force", "in_force_next": None}],
             "sections": [{"id": "section:2003-12-19-124:p7", "document_id": "law:2003-12-19-124", "number": "7", "title": "Tittel", "status": "in_force",
                           "document_title": "Lov om matproduksjon", "document_short_title": "Matloven", "document_in_force_state": "in_force", "document_in_force_next": None}]}
    assert "er ikke i datagrunnlaget" not in text(render(BLOCK, found))
