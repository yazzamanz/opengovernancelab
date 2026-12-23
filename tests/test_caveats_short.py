"""Each caveat has a short Norwegian form that the "Les dette først" box can show (issue #415)."""

from __future__ import annotations

import re

import pytest

from ogl_publish import api

LIMIT = 20  # words


def words(sentence: str) -> int:
    return len(sentence.split())


def test_every_caveat_has_a_short_form_and_no_short_form_is_left_over():
    assert set(api.NORWEGIAN_SHORT) == set(api.NORWEGIAN)


@pytest.mark.parametrize("short", [*api.NORWEGIAN_SHORT.values(), api.marking_caveat(None)[2], api.marking_caveat("2024")[2]])
def test_a_short_form_is_at_most_twenty_words(short: str):
    assert 0 < words(short) <= LIMIT, short



@pytest.mark.parametrize("short", [*api.NORWEGIAN_SHORT.values(), api.marking_caveat(None)[2], api.marking_caveat("2024")[2]])
def test_a_short_form_is_one_sentence(short: str):
    assert short.endswith(".") and not re.search(r"[.!?]\s+[A-ZÆØÅ«]", short), short
