"""Regression tests for section numbering and citation parsing."""

from __future__ import annotations

import pytest

from law_graph_agent.parser import (
    _normalize_section_body,
    _parse_article_number,
    _parse_section_number,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("§ 4A-2", "4A-2"),
        ("§4A-2", "4A-2"),
        ("§ 2 A-1", "2A-1"),
        ("§ 2A-1", "2A-1"),
        ("§ 3-2a", "3-2a"),
        ("§ 3-2 a.", "3-2a"),
        ("§ 3-2 a", "3-2a"),
        ("§ 55 f", "55f"),
        ("§ 2-11 a", "2-11a"),
        ("§ 216 i", "216i"),
        ("§ 216 i.", "216i"),
        ("§ 2-9 e-pengeforetak", "2-9"),
        ("§ 12 a-c", "12"),
        ("§ 3a", "3a"),
        ("§ 19 og", "19"),
        ("§ 33 første", "33"),
        ("§ 31 annet", "31"),
        ("§ 5-6lov", "5-6"),
        ("§§ 14 og 15 i", "14"),
        ("jf. § 9-5 første ledd", "9-5"),
    ],
)
def test_section_number_samples(raw: str, expected: str):
    assert _parse_section_number(raw) == expected


def test_section_number_prefers_href_letter_suffix():
    assert _parse_section_number("§ 216", href="lov/2005-05-20-28/§216i") == "216i"
    assert _parse_section_number("§ 2-9 e-pengeforetak", href="lov/x/§2-9") == "2-9"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Art I", "art-I"),
        ("Art II", "art-II"),
        ("Art IV", "art-IV"),
        ("15 Art", "art-15"),
        ("Art. 3", "art-3"),
    ],
)
def test_article_number_samples(raw: str, expected: str):
    assert _parse_article_number(raw) == expected


def test_normalize_spaced_letter_chapter():
    assert _normalize_section_body("2 A-1") == "2A-1"
    assert _normalize_section_body("3-2 a") == "3-2a"
