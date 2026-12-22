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
    assert "bare lover og sentrale forskrifter som gjelder nå" in said
    assert "siden kan ikke si hvor bestemmelsen står nå" in said
    assert "Treffene under er fra ordsøket" in said


def test_the_page_does_not_call_the_law_repealed_and_names_no_law_in_its_place():
    said = text(render(BLOCK, cite("barnevernloven")))
    assert "kan være opphevet eller avløst av en ny, eller den kan hete noe annet" in said, "what may be so is said as what may be so"
    import re
    assert not re.search(r"\b(er|ble|blei) (opphevet|avløst|erstattet)\b", said), "the page states it as a fact"
    assert "barnevernsloven" not in said and "gjelder ikke lenger" not in said


def test_the_reader_is_given_a_search_among_the_names_and_nothing_is_chosen_for_them():
    links = find(render(BLOCK, cite("barnevernloven")), "a")
    assert [(a["attrs"]["href"], text(a)) for a in links] == [("#search/document/barnevern*", "Søk etter lignende navn blant lovene og forskriftene")]
    assert find(render(BLOCK, cite("lov om barneverntjenester")), "a")[0]["attrs"]["href"] == "#search/document/barneverntjenester*"


@pytest.mark.parametrize("name", ["barnevernloven", "opplæringslova", "lov om barneverntjenester", "byggesaksforskriften", "forskrift om byggesak", "LOV-1992-07-17-100"])
def test_a_name_that_reads_as_a_laws_or_a_regulations_gets_the_words(name):
    assert "er ikke i datagrunnlaget" in text(render(BLOCK, cite(name)))


@pytest.mark.parametrize("name", ["barnehage", "en setning med", "kommunen skal etter", "", None])
def test_words_before_a_sign_that_are_no_laws_name_get_nothing(name):
    """/cite reads whatever stands before § as a name. Only a name that reads as a law's is answered; the rest is a word search."""
    assert render(BLOCK, cite(name))["tag"] == "nothing"


def test_a_name_without_a_section_or_a_chapter_gets_nothing_and_a_chapter_alone_is_enough():
    assert render(BLOCK, cite("barnevernloven", numbers=()))["tag"] == "nothing"
    assert "er ikke i datagrunnlaget" in text(render(BLOCK, cite("barnevernloven", numbers=(), chapters=("4",))))


def test_a_law_that_is_in_the_build_is_answered_as_before():
    found = {**cite("matloven", ("7",)), "documents": [{"id": "law:2003-12-19-124", "kind": "law", "title": "Lov om matproduksjon", "short_title": "Matloven", "in_force_state": "in_force", "in_force_next": None}],
             "sections": [{"id": "section:2003-12-19-124:p7", "document_id": "law:2003-12-19-124", "number": "7", "title": "Tittel", "status": "in_force",
                           "document_title": "Lov om matproduksjon", "document_short_title": "Matloven", "document_in_force_state": "in_force", "document_in_force_next": None}]}
    assert "er ikke i datagrunnlaget" not in text(render(BLOCK, found))
