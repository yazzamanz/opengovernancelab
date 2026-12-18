"""Corpus-level regressions against real NLOD members (requires local pack or embedded fixtures)."""

from __future__ import annotations

import tarfile
from collections import Counter
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from law_graph_agent.parser import parse_law_html

PACK = Path("/tmp/nlod/gjeldende-lover.tar.bz2")
NLOD_EXCERPT = Path(__file__).resolve().parents[1] / "fixtures" / "nlod_hol_excerpt.xml"

KNOWN = {
    "nl/nl-20110624-030.xml": 90,  # HOL
    "nl/nl-20050520-028.xml": 400,  # straffeloven
    "nl/nl-20050617-062.xml": 197,  # aml (lettered chapters)
    "nl/nl-19990702-063.xml": 80,  # pasientrettighetsloven
    "nl/nl-19970228-019.xml": 544,  # folketrygdloven
    "nl/nl-20101112-058.xml": 203,  # duplicate data-names across parts
    "nl/nl-19610612-000.xml": 11,  # Art I..IV
}


def _load_member(member: str) -> str:
    if not PACK.exists():
        pytest.skip(f"NLOD pack not available at {PACK}")
    with tarfile.open(PACK, "r:bz2") as tar:
        extracted = tar.extractfile(member)
        assert extracted is not None
        return extracted.read().decode("utf-8")


def _top_level_legal_articles(html: str) -> list:
    soup = BeautifulSoup(html, "lxml")
    return soup.select("main.documentBody article.legalArticle") or soup.select(
        "article.legalArticle"
    )


@pytest.mark.parametrize("member,expected_articles", sorted(KNOWN.items()))
def test_every_legal_article_maps_to_one_section(member: str, expected_articles: int):
    html = _load_member(member)
    articles = _top_level_legal_articles(html)
    assert len(articles) == expected_articles
    graph = parse_law_html(html, source=member, validate=True)
    sections = [n for n in graph["nodes"] if n["type"] == "section"]
    # Exactly one section node per top-level legalArticle (no container inflation).
    assert len(sections) == len(articles)
    ids = [n["id"] for n in sections]
    assert len(ids) == len(set(ids))


def test_nlod_excerpt_fixture_article_bijection():
    html = NLOD_EXCERPT.read_text(encoding="utf-8")
    articles = _top_level_legal_articles(html)
    graph = parse_law_html(html, source=str(NLOD_EXCERPT), validate=True)
    sections = [n for n in graph["nodes"] if n["type"] == "section"]
    assert len(articles) == 21
    assert len(sections) == 21


def test_lettered_chapter_numbers_preserved_in_aml():
    html = _load_member("nl/nl-20050617-062.xml")
    graph = parse_law_html(html, source="aml", validate=True)
    numbers = {n["number"] for n in graph["nodes"] if n["type"] == "section"}
    assert "2A-1" in numbers
    assert "2A-2" in numbers
    assert "4A" not in numbers  # must not collapse 4A-2 → 4A


def test_edge_noise_bounds_on_hol():
    html = _load_member("nl/nl-20110624-030.xml")
    graph = parse_law_html(html, source="hol", validate=True)
    edges = graph["edges"]
    hjemler = [e for e in edges if e["type"] == "HJEMLER"]
    opphever = [e for e in edges if e["type"] == "OPPHEVER"]
    keys = [(e["type"], e["from"], e["to"]) for e in edges]
    assert len(keys) == len(set(keys)), "duplicate (type,from,to) edges"
    # HJEMLER only for concrete targets — should be far below previous 604-noise regime
    assert len(hjemler) < 40
    # No OPPHEVER from "Jf. tidligere" misc notes
    assert len(opphever) < 20
    assert not any(
        e.get("evidence") == "changesToParent citation" for e in edges
    )


def test_pack_smoke_counts_if_available():
    if not PACK.exists():
        pytest.skip("pack missing")
    import json
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "law_graph_agent",
            str(PACK),
            "--pack-report",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    summary = json.loads(result.stdout)
    assert summary["validation_fail"] == 0
    assert summary["ok"] >= 740
    # Sections should track articles closely (no hundreds of container sections)
    assert summary["sections_extracted"] >= 28000
    assert summary["zero_or_input_fail"] <= 10
