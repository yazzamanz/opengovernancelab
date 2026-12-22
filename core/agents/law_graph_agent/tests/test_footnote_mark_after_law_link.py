"""A footnote mark after a link to a Norwegian law or regulation is not a section (issue #372). The texts are Lovdata's."""

from __future__ import annotations

import pytest

from test_numbers_after_eu_acts import links


def mark(counter: int) -> str:
    return f'<sup class="footnotereference" data-footnotereferencevalue="1" data-unique-footnote-counter="{counter}">1</sup>'


MEDICINES = '<a href="forskrift/2022-06-02-977">forskrift om rekvirering og utlevering av legemidler m.m.</a>'

# The six places in the packs of 22 December 2026, and the addresses their links have.
PLACES = {
    "1953-07-17-2 § 30": (f'som ikke har rett til å drive forsikringsvirksomhet her i riket etter <a href="lov/2005-06-10-44">forsikringsloven</a>,{mark(1)} '
                          'bestemmes i vedtektene.', ["lov/2005-06-10-44"]),
    "1993-06-11-101 § 13a-5": (f'<a href="lov/1993-06-11-101/§8-9">8-9</a>, <a href="lov/1993-06-11-101/§8-10">8-10</a>,{mark(11)} '
                               '<a href="lov/1993-06-11-101/§9-1">9-1</a>',
                               ["lov/1993-06-11-101/§8-9", "lov/1993-06-11-101/§8-10", "lov/1993-06-11-101/§9-1"]),
    "1993-06-11-101 § 14-34": (f'Dersom det foretas undersøkelse etter <a href="lov/1993-06-11-101/§12-12">§ 12-12</a>,{mark(13)} foreldes adgangen til å reise '
                               'straffesak tidligst', ["lov/1993-06-11-101/§12-12"]),
    "2000-03-24-16 § 5-7b": (f'(4) Medlem som mottar uførepensjon etter <a href="lov/2000-03-24-16/§6-1">§ 6-1</a>,{mark(6)} kan ikke samtidig ta ut '
                             'alderspensjon', ["lov/2000-03-24-16/§6-1"]),
    "2001-03-09-439 § 16": (f'Skipsfører, rederi eller den lege som er tilknyttet rederiet, har etter {MEDICINES},{mark(5)} rett til å rekvirere de legemidler',
                            ["forskrift/2022-06-02-977"]),
    "2001-03-09-439 § 17": (f'kan dennes rett til å rekvirere reseptpliktige legemidler, gitt i medhold av {MEDICINES}, {mark(6)} tilbakekalles.',
                            ["forskrift/2022-06-02-977"]),
}


@pytest.mark.parametrize("place", PLACES)
def test_only_the_links_themselves_are_references(place: str):
    text, addresses = PLACES[place]
    assert links({"50": text}, "50")[0] == addresses


def test_a_number_that_is_not_a_footnote_mark_is_still_read():
    """The same words without the mark: a list after the link goes on as before."""
    said, _ = links({"50": 'etter <a href="lov/2000-03-24-16/§6-1">§ 6-1</a>, 6-2 og 6-3 kan ikke'}, "50")
    assert said == ["lov/2000-03-24-16/§6-1", "linked section list", "linked section list"]
