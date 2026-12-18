"""Corpus-level regressions against real NLOD members.

Pack resolution order:
1. ``NLOD_PACK`` env var
2. ``/tmp/nlod/gjeldende-lover.tar.bz2``
3. ``~/.cache/nlod/gjeldende-lover.tar.bz2``

In CI (``CI=true``), the pack is required: missing pack fails (does not skip).
Locally, missing pack skips unless ``NLOD_PACK_DOWNLOAD=1`` downloads it.
"""

from __future__ import annotations

import os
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
    for path in _candidate_pack_paths():
        if path.exists() and path.stat().st_size > 0:
            return path

    in_ci = os.environ.get("CI", "").lower() in {"1", "true", "yes"}
    should_download = in_ci or os.environ.get("NLOD_PACK_DOWNLOAD", "").lower() in {
        "1",
        "true",
        "yes",
    }
    dest = Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")
    if should_download:
        try:
            return _download_pack(dest)
        except Exception as exc:  # pragma: no cover - network/CI failure path
            if in_ci:
                pytest.fail(f"failed to download NLOD pack for CI: {exc}")
            raise

    if in_ci:
        pytest.fail(
            f"NLOD pack required in CI but not found at {dest}; "
            "set NLOD_PACK or allow download from api.lovdata.no"
        )
    pytest.skip(f"NLOD pack not available (set NLOD_PACK or NLOD_PACK_DOWNLOAD=1)")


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


def test_edge_noise_bounds_on_hol(nlod_pack: Path):
    html = _load_member(nlod_pack, "nl/nl-20110624-030.xml")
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
    assert not any(e.get("evidence") == "changesToParent citation" for e in edges)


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
    assert summary["ok"] >= 740
    # Sections should track articles closely (no hundreds of container sections)
    assert summary["sections_extracted"] >= 28000
    assert summary["zero_or_input_fail"] <= 10
