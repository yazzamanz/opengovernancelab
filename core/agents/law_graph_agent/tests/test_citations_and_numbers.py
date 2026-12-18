"""Regression tests for section numbering and citation parsing."""

from __future__ import annotations

import pytest

from law_graph_agent.parser import (
    _is_junk_named_law,
    _normalize_section_body,
    _parse_article_number,
    _parse_section_number,
    parse_law_html,
)
from test_corpus_regression import resolve_nlod_pack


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
        ("§ 216 i", "216"),  # spaced i is a preposition unless href/known section confirms
        ("§ 216 i.", "216"),
        ("§ 15 i loven", "15"),
        ("§ 28 i lov om syketrygd", "28"),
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
    assert _parse_section_number("§ 216 i", href="lov/2005-05-20-28/§216i") == "216i"
    assert _parse_section_number("§ 2-9 e-pengeforetak", href="lov/x/§2-9") == "2-9"


def test_spaced_i_suffix_only_when_section_exists():
    assert _parse_section_number("§ 216 i", known_sections={"216i"}) == "216i"
    assert _parse_section_number("§ 15 i loven", known_sections={"15i", "15"}) == "15"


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


@pytest.mark.parametrize(
    "label,junk",
    [
        ("forskrift om a", True),
        ("forskrift om k", True),
        ("forskrift om at lova", True),
        ("forskrift om innsyn", False),
        ("lov om a", True),
        ("lov om vern av skog", False),
    ],
)
def test_junk_named_law_filter(label: str, junk: bool):
    assert _is_junk_named_law(label) is junk


def _load_pack_member(member: str) -> str:
    pack = resolve_nlod_pack()
    import tarfile

    with tarfile.open(pack, "r:bz2") as tar:
        extracted = tar.extractfile(member)
        assert extracted is not None
        return extracted.read().decode("utf-8")


def _henviser_from_section(graph: dict, number: str) -> list[tuple[str, dict]]:
    nodes = {n["id"]: n for n in graph["nodes"]}
    section = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == number)
    out: list[tuple[str, dict]] = []
    for edge in graph["edges"]:
        if edge["type"] != "HENVISER_TIL" or edge["from"] != section["id"]:
            continue
        out.append((edge.get("evidence") or "", nodes[edge["to"]]))
    return out


def test_valgloven_15_2_not_duplicated_without_target_law():
    """nl-20180622-083 §7-1: linked valgloven §15-2 must not be re-added bare/named."""
    html = _load_pack_member("nl/nl-20180622-083.xml")
    graph = parse_law_html(html, source="kommune", validate=True)
    hits = _henviser_from_section(graph, "7-1")
    fifteen_two = [
        (ev, dst)
        for ev, dst in hits
        if (dst.get("target_section") or dst.get("number")) == "15-2"
        or "15-2" in (dst.get("citation") or "")
    ]
    assert fifteen_two, "expected linked valgloven §15-2"
    assert all(
        (dst.get("target_law") == "2023-06-16-62")
        or (ev not in {"bare section citation", "named citation"})
        for ev, dst in fifteen_two
    )
    # No second law-unknown citation of 15-2
    assert not any(
        ev in {"bare section citation", "named citation"} and not dst.get("target_law")
        for ev, dst in fifteen_two
    )


def test_granneloven_range_and_no_self_link_on_para_10():
    """nl-19810313-006 §10: grannelovens §§6-8 expand; §10 must not self-resolve."""
    html = _load_pack_member("nl/nl-19810313-006.xml")
    graph = parse_law_html(html, source="forurensning", validate=True)
    hits = _henviser_from_section(graph, "10")
    grannelov = "1961-06-16-15"
    range_secs = {
        dst.get("target_section") or dst.get("number")
        for ev, dst in hits
        if ev == "linked section range" and dst.get("target_law") == grannelov
    }
    assert range_secs >= {"6", "7", "8"}
    # No edge to this law's own section 10 from a bare/named text scan
    own_section_10 = next(
        n["id"] for n in graph["nodes"] if n["type"] == "section" and n["number"] == "10"
    )
    assert not any(
        dst.get("id") == own_section_10 and ev in {"bare section citation", "named citation"}
        for ev, dst in hits
    )
    # Linked grannelovens §10 stays other-law
    assert any(
        dst.get("target_law") == grannelov
        and (dst.get("target_section") == "10" or "§ 10" in (dst.get("citation") or ""))
        for ev, dst in hits
    )


def test_linked_section_list_og_4():
    """nl-19940624-039 §13: '§§ 1</a> og 4' must emit §4 under the same law."""
    html = _load_pack_member("nl/nl-19940624-039.xml")
    graph = parse_law_html(html, source="nis", validate=True)
    hits = _henviser_from_section(graph, "13")
    fours = [
        (ev, dst)
        for ev, dst in hits
        if (dst.get("target_section") or dst.get("number")) == "4"
    ]
    assert fours
    assert any(ev == "linked section list" for ev, _ in fours)


def test_linked_section_list_comma_til_style():
    """nl-20150507-025 §2: '§§ 5</a>, 6, 7, 10…' keeps the full list; no 'forskrift om a'."""
    html = _load_pack_member("nl/nl-20150507-025.xml")
    graph = parse_law_html(html, source="organ", validate=True)
    hits = _henviser_from_section(graph, "2")
    nums = {
        dst.get("target_section") or dst.get("number")
        for ev, dst in hits
        if ev in {"linked section list", "anchor citation"}
        or (isinstance(ev, str) and ev.startswith("lov/"))
    }
    assert nums >= {"5", "6", "7", "10", "12", "13", "16", "20"}
    citations = [
        dst.get("citation", "").lower()
        for n in graph["nodes"]
        if n["type"] == "reference"
        for dst in [n]
    ]
    assert not any(c in {"forskrift om a", "forskrift om k"} for c in citations)
    assert not any(
        (n.get("citation") or "").lower().startswith("forskrift om a")
        for n in graph["nodes"]
        if n["type"] == "reference"
    )
