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


def test_every_caveat_in_the_code_is_in_norwegian_whatever_tables_a_build_has():
    """Issue #1030: five stood in English on the live pages. The build in the tests lacks their tables, so no page of it showed them."""
    named = {name: said for name, said in vars(api).items() if name.isupper() and name.endswith(("_ARE", "_IS")) and isinstance(said, str)}
    assert len(named) > 50 and [name for name, said in named.items() if said not in api.NORWEGIAN] == []


@pytest.mark.parametrize("short", [*api.NORWEGIAN_SHORT.values(), api.marking_caveat(None)[2], api.marking_caveat("2024")[2]])
def test_a_short_form_is_at_most_twenty_words(short: str):
    assert 0 < words(short) <= LIMIT, short



@pytest.mark.parametrize("short", [*api.NORWEGIAN_SHORT.values(), api.marking_caveat(None)[2], api.marking_caveat("2024")[2]])
def test_a_short_form_is_one_sentence(short: str):
    assert short.endswith(".") and not re.search(r"[.!?]\s+[A-ZÆØÅ«]", short), short


@pytest.mark.parametrize("said", [*api.NORWEGIAN.values(), *api.NORWEGIAN_SHORT.values(), *api.marking_caveat(None)[1:], *api.marking_caveat("2024")[1:]])
def test_a_note_to_the_reader_names_no_column_or_module(said: str):
    """Issue #763: the reader sees no columns, so "link_basis er names_the_section" tells them nothing."""
    assert re.findall(r"\w+_\w+|\bquote\b", said) == []
