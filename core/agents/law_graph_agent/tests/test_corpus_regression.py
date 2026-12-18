"""Corpus-level regressions against real NLOD members.

Pack resolution:
- ``NLOD_PACK`` env var (if set and missing → fail, never skip)
- else ``/tmp/nlod/gjeldende-lover.tar.bz2``
- else ``~/.cache/nlod/gjeldende-lover.tar.bz2``

In CI (``CI=true``), the pack is required: missing pack fails (does not skip).
Locally, missing pack skips unless ``NLOD_PACK_DOWNLOAD=1`` downloads it.
"""

from __future__ import annotations

import os
import re
import tarfile
import urllib.request
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from law_graph_agent.parser import parse_law_html

NLOD_PACK_URL = "https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2"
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


def _in_ci() -> bool:
    return os.environ.get("CI", "").lower() in {"1", "true", "yes"}


def _candidate_pack_paths() -> list[Path]:
    paths: list[Path] = []
    env = os.environ.get("NLOD_PACK")
    if env:
        paths.append(Path(env))
    paths.append(Path("/tmp/nlod/gjeldende-lover.tar.bz2"))
    paths.append(Path.home() / ".cache" / "nlod" / "gjeldende-lover.tar.bz2")
    return paths


def _download_pack(dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".partial")
    urllib.request.urlretrieve(NLOD_PACK_URL, tmp)  # noqa: S310 — fixed public URL
    tmp.replace(dest)
    return dest


def resolve_nlod_pack() -> Path:
    """Return path to the NLOD pack, downloading when configured."""
    env = os.environ.get("NLOD_PACK")
    if env:
        path = Path(env)
        if path.exists() and path.stat().st_size > 0:
            return path
        # Explicit path must exist — never skip past a broken NLOD_PACK.
        pytest.fail(f"NLOD_PACK={env!r} does not exist or is empty")

    for path in _candidate_pack_paths():
        if path.exists() and path.stat().st_size > 0:
            return path

    should_download = _in_ci() or os.environ.get("NLOD_PACK_DOWNLOAD", "").lower() in {
        "1",
        "true",
        "yes",
    }
    dest = Path("/tmp/nlod/gjeldende-lover.tar.bz2")
    if should_download:
        try:
            return _download_pack(dest)
        except Exception as exc:  # pragma: no cover - network/CI failure path
            if _in_ci():
                pytest.fail(f"failed to download NLOD pack for CI: {exc}")
            raise

    if _in_ci():
        pytest.fail(
            f"NLOD pack required in CI but not found at {dest}; "
            "set NLOD_PACK or allow download from api.lovdata.no"
        )
    pytest.skip("NLOD pack not available (set NLOD_PACK or NLOD_PACK_DOWNLOAD=1)")


@pytest.fixture(scope="module")
def nlod_pack() -> Path:
    return resolve_nlod_pack()


def _load_member(pack: Path, member: str) -> str:
    with tarfile.open(pack, "r:bz2") as tar:
        extracted = tar.extractfile(member)
        assert extracted is not None
        return extracted.read().decode("utf-8")


def _top_level_legal_articles(html: str) -> list:
    soup = BeautifulSoup(html, "lxml")
    return soup.select("main.documentBody article.legalArticle") or soup.select(
        "article.legalArticle"
    )


def _assert_article_section_bijection(html: str, graph: dict) -> None:
    """Every legalArticle id maps to exactly one section via source_anchor."""
    articles = _top_level_legal_articles(html)
    sections = [n for n in graph["nodes"] if n["type"] == "section"]
    article_ids = [a.get("id") for a in articles]
    assert all(article_ids), "legalArticle elements missing id attributes"
    assert len(article_ids) == len(set(article_ids))

    by_anchor = {
        n.get("source_anchor"): n
        for n in sections
        if n.get("source_anchor")
    }
    assert set(article_ids) == set(by_anchor.keys()), (
        f"article/section identity mismatch: "
        f"articles={len(article_ids)} anchors={len(by_anchor)} "
        f"missing={sorted(set(article_ids) - set(by_anchor))} "
        f"extra={sorted(set(by_anchor) - set(article_ids))}"
    )
    assert len(sections) == len(articles)


@pytest.mark.parametrize("member,expected_articles", sorted(KNOWN.items()))
def test_every_legal_article_maps_to_one_section(
    nlod_pack: Path, member: str, expected_articles: int
):
    html = _load_member(nlod_pack, member)
    articles = _top_level_legal_articles(html)
    assert len(articles) == expected_articles
    graph = parse_law_html(html, source=member, validate=True)
    _assert_article_section_bijection(html, graph)


def test_nlod_excerpt_fixture_article_bijection():
    html = NLOD_EXCERPT.read_text(encoding="utf-8")
    graph = parse_law_html(html, source=str(NLOD_EXCERPT), validate=True)
    articles = _top_level_legal_articles(html)
    assert len(articles) == 21
    _assert_article_section_bijection(html, graph)


def test_lettered_chapter_numbers_preserved_in_aml(nlod_pack: Path):
    html = _load_member(nlod_pack, "nl/nl-20050617-062.xml")
    graph = parse_law_html(html, source="aml", validate=True)
    numbers = {n["number"] for n in graph["nodes"] if n["type"] == "section"}
    assert "2A-1" in numbers
    assert "2A-2" in numbers
    assert "4A" not in numbers  # must not collapse 4A-2 → 4A


def test_numbered_legal_p_included_as_ledd(nlod_pack: Path):
    """Direct-child numberedLegalP must become ledd paragraphs (selskapsloven §1-1)."""
    html = _load_member(nlod_pack, "nl/nl-19850621-083.xml")
    soup = BeautifulSoup(html, "lxml")
    article = next(
        a for a in soup.select("article.legalArticle") if a.get("data-name") == "§1-1"
    )
    numbered = [
        c
        for c in article.children
        if getattr(c, "name", None) == "article"
        and c.get("class")
        and "numberedLegalP" in c.get("class")
    ]
    assert len(numbered) >= 6
    graph = parse_law_html(html, source="selskap", validate=True)
    section = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == "1-1")
    ledd = [
        n
        for n in graph["nodes"]
        if n["type"] == "paragraph"
        and n["section_id"] == section["id"]
        and (n.get("kind") or "").startswith("ledd")
    ]
    assert len(ledd) >= len(numbered)
    assert any("Loven gjelder" in (n.get("text") or "") for n in ledd)


def test_edge_noise_bounds_on_hol(nlod_pack: Path):
    html = _load_member(nlod_pack, "nl/nl-20110624-030.xml")
    graph = parse_law_html(html, source="hol", validate=True)
    edges = graph["edges"]
    nodes = {n["id"]: n for n in graph["nodes"]}
    hjemler = [e for e in edges if e["type"] == "HJEMLER"]
    opphever = [e for e in edges if e["type"] == "OPPHEVER"]
    keys = [(e["type"], e["from"], e["to"]) for e in edges]
    assert len(keys) == len(set(keys)), "duplicate (type,from,to) edges"
    # HOL has a small number of concrete hjemmel / oppheves targets
    assert 1 <= len(hjemler) <= 15
    assert 1 <= len(opphever) <= 5
    # OPPHEVER targets must be unique citations (no swallowed next-sentence dupes)
    citations = [nodes[e["to"]].get("citation", "") for e in opphever]
    assert len(citations) == len(set(c.lower() for c in citations))
    assert all("fra samme tid" not in c.lower() for c in citations)
    # Multi-act repeal on HOL must emit one edge per act
    assert len(opphever) >= 2
    assert not any(e.get("evidence") == "changesToParent citation" for e in edges)


def test_hjemler_precision_negatives(nlod_pack: Path):
    """HJEMLER must not fire on 'uten hjemmel' or unrelated nearby anchors."""
    # uten hjemmel i denne lov … § 15 (must NOT HJEMLER to §15)
    html = _load_member(nlod_pack, "nl/nl-19720609-031.xml")
    graph = parse_law_html(html, source="rein", validate=True)
    nodes = {n["id"]: n for n in graph["nodes"]}
    section_18 = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == "18")
    bad = [
        e
        for e in graph["edges"]
        if e["type"] == "HJEMLER" and e["from"] == section_18["id"]
    ]
    assert bad == [], f"unexpected HJEMLER from §18: {[(nodes[e['to']].get('number') or nodes[e['to']].get('citation'), e.get('evidence')) for e in bad]}"

    # Cross-check a few other previously-noisy laws have no anchor-window noise evidence
    for member in (
        "nl/nl-19921204-132.xml",
        "nl/nl-20180601-024.xml",
        "nl/nl-20250610-033.xml",
    ):
        g = parse_law_html(_load_member(nlod_pack, member), source=member, validate=True)
        assert not any(
            e.get("evidence") == "hjemmel i (anchor)" for e in g["edges"] if e["type"] == "HJEMLER"
        )


def test_cross_law_refs_not_resolved_locally(nlod_pack: Path):
    """Other-law hrefs must not resolve to local sections or mark resolved=True."""
    html = _load_member(nlod_pack, "nl/nl-18930720-002.xml")
    graph = parse_law_html(html, source="sjoloven", validate=True)
    lov_id = next(n["lov_id"] for n in graph["nodes"] if n["type"] == "law")
    misresolved = [
        n
        for n in graph["nodes"]
        if n["type"] == "reference"
        and n.get("target_law")
        and n["target_law"] != lov_id
        and n.get("resolved") is True
    ]
    assert misresolved == []
    # HENVISER_TIL to other-law § must land on a reference, not a local section
    nodes = {n["id"]: n for n in graph["nodes"]}
    for e in graph["edges"]:
        if e["type"] != "HENVISER_TIL":
            continue
        dst = nodes[e["to"]]
        if dst["type"] != "section":
            continue
        # Evidence/href on the edge path: if the source citation was other-law, fail.
        # Check that no section edge was created from an other-law reference rewrite.
        assert dst.get("law_id") == f"law:{lov_id}"


def test_resolved_own_law_and_opphever_unique(nlod_pack: Path):
    html = _load_member(nlod_pack, "nl/nl-20110624-030.xml")
    graph = parse_law_html(html, source="hol", validate=True)
    lov_id = next(n["lov_id"] for n in graph["nodes"] if n["type"] == "law")
    for n in graph["nodes"]:
        if n["type"] != "reference":
            continue
        if n.get("target_law") and n["target_law"] != lov_id:
            assert n.get("resolved") is False
        elif n.get("resolved") is True:
            assert n.get("target_section")
            assert len(
                [s for s in graph["nodes"] if s["type"] == "section" and s["number"] == n["target_section"]]
            ) == 1

    opp = [e for e in graph["edges"] if e["type"] == "OPPHEVER"]
    keys = [(e["from"], e["to"]) for e in opp]
    assert len(keys) == len(set(keys))


@pytest.mark.pack_smoke
def test_pack_smoke_counts(nlod_pack: Path):
    import json
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "law_graph_agent",
            str(nlod_pack),
            "--pack-report",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    # Exit 2 is expected when a few empty historical members lack sections;
    # assert on the JSON summary, not process exit code.
    assert result.stdout.strip(), result.stderr[-2000:]
    summary = json.loads(result.stdout)
    assert summary["validation_fail"] == 0
    assert summary["ok"] == 750
    assert summary["total"] == 754
    assert summary["sections_extracted"] == 29008
    assert summary["zero_or_input_fail"] == 4
    assert summary["other_fail"] == 0
