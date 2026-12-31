"""Words written when a section had a space before a mark are still the section's words, and it is no change of the law (issue #1530)."""

from __future__ import annotations

import pytest
from ogl_publish import groups, perspectives, sectionhistory
from ogl_publish.modeltext import _stands_in, closed_up
from ogl_publish.steps.circularrequirements import _says
from ogl_publish.steps.services import quoted

SPACED = "Kommunen skal følge loven , jf. § 5 : den skal varsle ."
CLOSED = "Kommunen skal følge loven, jf. § 5: den skal varsle."


@pytest.mark.parametrize("quote,text", [(SPACED, CLOSED), (CLOSED, SPACED), (CLOSED, CLOSED)])
def test_a_quote_stands_whether_it_or_the_section_has_the_space(quote, text):
    assert _stands_in(quote, [{"text": text}])
    assert _says(text, quote)
    assert quoted(text, [quote]) == CLOSED


def test_other_words_still_do_not_stand():
    other = CLOSED.replace("skal varsle", "kan varsle")
    assert not _stands_in(other, [{"text": SPACED}]) and not _says(SPACED, other) and quoted(SPACED, [other]) is None
    assert closed_up("§ 5 a og § 5a") == "§ 5 a og § 5a"   # no other space is touched


@pytest.mark.parametrize("words,wrong", [(SPACED, False), (CLOSED.replace("skal", "kan"), True)])
def test_a_tie_finds_its_words(words, wrong):
    sections = {"s": {"document_id": "law:1", "status": "in_force", "text": CLOSED}}
    own = {"about": "law:1", "section_id": "s", "quote": words}
    tie = dict.fromkeys(groups.FIELDS) | own
    assert ("words_not_there" in groups.check(tie, {"law:1": {}}, sections, {})) is wrong
    tie = dict.fromkeys(perspectives.TIE_FIELDS) | own
    assert ("words_not_there" in perspectives.check_tie(tie, {"law:1": {}}, sections)) is wrong


def test_the_history_sees_no_change():
    held = [{"id": "s", "title": "§ 1", "text": SPACED}]
    now = [{"id": "s", "title": "§ 1", "text": CLOSED}]
    assert sectionhistory.text_checksum(held) == sectionhistory.text_checksum(now)
    assert sectionhistory.text_checksum(now) != sectionhistory.text_checksum([{**now[0], "text": CLOSED.replace("skal", "kan")}])
