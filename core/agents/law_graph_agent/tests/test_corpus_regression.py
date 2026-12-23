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
    law = next(n for n in graph["nodes"] if n["type"] == "law")
    assert law.get("eli", "").startswith("https://lovdata.no/eli/")
    assert "valid_from" in law and "valid_to" in law


def test_pack_eli_and_validity_coverage(nlod_pack: Path):
    """Canonical ELI; law-only valid_from; date_in_force_raw preserved."""
    from bs4 import BeautifulSoup

    with_eli = 0
    laws_with_valid_from = 0
    sample = sorted(KNOWN.keys()) + ["nl/nl-19850621-083.xml", "nl/nl-18930720-002.xml"]
    for member in sample:
        html = _load_member(nlod_pack, member)
        soup = BeautifulSoup(html, "lxml")
        date_in_force = soup.select_one("dd.dateInForce")
        graph = parse_law_html(html, source=member, validate=True)
        law = next(n for n in graph["nodes"] if n["type"] == "law")
        assert law["eli"].startswith("https://lovdata.no/eli/")
        with_eli += 1
        if date_in_force:
            raw = date_in_force.get_text(" ", strip=True)
            assert law.get("date_in_force_raw") == raw or raw in (
                law.get("date_in_force_raw") or ""
            )
        if law["valid_from"]:
            laws_with_valid_from += 1
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", law["valid_from"])
        # Sections/edges must not inherit the law-level dateInForce.
        for node in graph["nodes"]:
            if node["type"] == "law":
                continue
            assert node.get("valid_from") in (None,) or "valid_from" not in node
        for edge in graph["edges"]:
            assert edge.get("valid_from") in (None,) or "valid_from" not in edge
        assert law["valid_to"] is None  # gjeldende-lover: no header end date
    assert with_eli == len(sample)
    assert laws_with_valid_from >= 1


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
    hjemler = [e for e in edges if e["type"] == "HJEMMEL_IN_TEXT"]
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
    """HJEMMEL_IN_TEXT must not fire on 'uten hjemmel' and must not invent §28i from '§ 28 i lov'."""
    from law_graph_agent.parser import _href_law_id

    # uten hjemmel i denne lov … § 15 (must NOT HJEMMEL_IN_TEXT to §15)
    html = _load_member(nlod_pack, "nl/nl-19720609-031.xml")
    graph = parse_law_html(html, source="rein", validate=True)
    nodes = {n["id"]: n for n in graph["nodes"]}
    section_18 = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == "18")
    bad = [
        e
        for e in graph["edges"]
        if e["type"] == "HJEMMEL_IN_TEXT" and e["from"] == section_18["id"]
    ]
    assert bad == [], (
        f"unexpected HJEMMEL_IN_TEXT from §18: "
        f"{[(nodes[e['to']].get('number') or nodes[e['to']].get('citation'), e.get('evidence')) for e in bad]}"
    )

    # Precision: "hjemmel i § 28 i lov om syketrygd" must not become local §28i
    html = _load_member(nlod_pack, "nl/nl-19581212-010.xml")
    graph = parse_law_html(html, source="syke", validate=True)
    section_25 = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == "25")
    nodes = {n["id"]: n for n in graph["nodes"]}
    for edge in graph["edges"]:
        if edge["type"] != "HJEMMEL_IN_TEXT" or edge["from"] != section_25["id"]:
            continue
        dst = nodes[edge["to"]]
        assert (dst.get("number") or dst.get("target_section")) != "28i"
        assert dst.get("type") != "section" or dst.get("number") != "28"


def test_cross_law_refs_not_resolved_locally(nlod_pack: Path):
    """Other-law citations must not become section-to-section edges on this law."""
    from law_graph_agent.parser import _href_law_id

    cases = (
        ("nl/nl-18930720-002.xml", "sjoloven"),
        ("nl/nl-19810522-025.xml", "veg"),
        ("nl/nl-19970613-045.xml", "aksje"),
        ("nl/nl-20111125-044.xml", "selskap"),
        ("nl/nl-19821217-086.xml", "konkurs"),
        ("nl/nl-20180622-083.xml", "kommune"),
        ("nl/nl-19810313-006.xml", "forurensning"),
    )
    for member, label in cases:
        html = _load_member(nlod_pack, member)
        graph = parse_law_html(html, source=label, validate=True)
        lov_id = next(n["lov_id"] for n in graph["nodes"] if n["type"] == "law")
        nodes = {n["id"]: n for n in graph["nodes"]}
        # No reference with foreign target_law may be resolved
        misresolved = [
            n
            for n in graph["nodes"]
            if n["type"] == "reference"
            and n.get("target_law")
            and n["target_law"] != lov_id
            and not str(n["target_law"]).startswith("other:")
            and n.get("resolved") is True
        ]
        assert misresolved == [], f"{member}: {misresolved[:3]}"
        # No HENVISER_TIL edge whose evidence href names another law may land on a local section
        for edge in graph["edges"]:
            if edge["type"] != "HENVISER_TIL":
                continue
            dst = nodes[edge["to"]]
            if dst["type"] != "section":
                continue
            ev = edge.get("evidence") or ""
            other = _href_law_id(ev) if ("lov/" in ev or "forskrift/" in ev) else None
            assert not (other and other != lov_id), (
                f"{member}: other-law href {ev!r} resolved to local §{dst.get('number')}"
            )


def test_zero_other_law_href_section_to_section(nlod_pack: Path):
    """Pack-wide: 0 s2s HENVISER edges whose evidence href names another law."""
    from law_graph_agent.parser import _href_law_id

    bad = 0
    with tarfile.open(nlod_pack, "r:bz2") as tar:
        members = [
            m for m in tar.getmembers() if m.isfile() and m.name.endswith(".xml")
        ]
        for member in members:
            html = tar.extractfile(member).read().decode("utf-8", errors="replace")
            try:
                graph = parse_law_html(html, source=member.name, validate=True)
            except Exception:
                continue
            lov_id = next(n["lov_id"] for n in graph["nodes"] if n["type"] == "law")
            nodes = {n["id"]: n for n in graph["nodes"]}
            for edge in graph["edges"]:
                if edge["type"] != "HENVISER_TIL":
                    continue
                dst = nodes[edge["to"]]
                if dst["type"] != "section":
                    continue
                ev = edge.get("evidence") or ""
                other = _href_law_id(ev) if ("lov/" in ev or "forskrift/" in ev) else None
                if other and other != lov_id:
                    bad += 1
    assert bad == 0


def test_named_law_without_href_not_resolved(nlod_pack: Path):
    """Named-law references without href must stay resolved=False (e.g. straffeloven §67)."""
    html = _load_member(nlod_pack, "nl/nl-19020522-013.xml")
    graph = parse_law_html(html, source="straffe", validate=True)
    named = [
        n
        for n in graph["nodes"]
        if n["type"] == "reference"
        and not n.get("href")
        and re.search(r"loven|forskriften|lov om", n.get("citation") or "", re.I)
    ]
    assert named, "expected at least one named-law reference without href"
    assert all(n.get("resolved") is False for n in named)


def test_hjemler_recall_floor_and_cases(nlod_pack: Path):
    """HJEMMEL_IN_TEXT recall floor plus concrete clause/list/dated-lov cases.

    Structure-only: 'overtrer forskrift/enkeltvedtak gitt med hjemmel i §…'
    is a real structural reference and must stay in the recall set.
    """
    cases: list[tuple[str, str, set[str] | str | None]] = [
        ("nl/nl-19581212-010.xml", "25", {"28"}),  # not 28i
        ("nl/nl-20010615-075.xml", "39", None),  # lov 10. desember 1948 nr. 3
        ("nl/nl-20170522-030.xml", "23p", {"2-9"}),
        # 5-11 sits after "jf." — clause stop excludes it (precision > recall here)
        ("nl/nl-20120622-043.xml", "3", {"7-2", "8-6", "25-1"}),
        ("nl/nl-20010615-079.xml", "96a", {"22", "26", "27", "30"}),
        ("nl/nl-20250620-102.xml", "58", {"9", "10", "11", "45", "46", "48"}),
        ("nl/nl-20250610-033.xml", "29", {"7", "15", "18"}),
        ("nl/nl-20241213-076.xml", "14-2", {"12-7", "14-3", "16-2", "16-3"}),
        ("nl/nl-20241213-076.xml", "16-7", {"3-1", "3-14"}),  # §§ 3-1 til 3-14
        ("nl/nl-20241213-077.xml", "7-5", "arkivlova"),  # arkivlova kapittel 2
        ("nl/nl-19761217-091.xml", "3", {"4", "6"}),  # paragrafene 4 eller 6
        ("nl/nl-19930611-101.xml", "17-15", {"17-1", "17-13"}),  # en-dash range
        ("nl/nl-19710521-047.xml", "47", "1871"),  # lov 3 mai 1871 (no nr.)
    ]
    total = 0
    laws_with = 0
    for member, sec, expect_nums in cases:
        html = _load_member(nlod_pack, member)
        graph = parse_law_html(html, source=member, validate=True)
        section = next(
            n for n in graph["nodes"] if n["type"] == "section" and n["number"] == sec
        )
        nodes = {n["id"]: n for n in graph["nodes"]}
        hits = [
            e
            for e in graph["edges"]
            if e["type"] == "HJEMMEL_IN_TEXT" and e["from"] == section["id"]
        ]
        assert hits, f"{member} §{sec} expected HJEMMEL_IN_TEXT"
        citations = {
            (nodes[e["to"]].get("citation") or nodes[e["to"]].get("label") or "").lower()
            for e in hits
        }
        if expect_nums is None:
            assert any("1948" in c for c in citations)
        elif isinstance(expect_nums, str):
            assert any(expect_nums in c for c in citations), (
                f"{member} §{sec} missing {expect_nums}: {citations}"
            )
        else:
            for num in expect_nums:
                assert any(
                    nodes[e["to"]].get("number") == num
                    or nodes[e["to"]].get("target_section") == num
                    or num in (nodes[e["to"]].get("citation") or "")
                    or num in (nodes[e["to"]].get("label") or "")
                    for e in hits
                ), f"{member} §{sec} missing {num}"

    basket = [m for m, _, _ in cases] + [
        "nl/nl-20110624-030.xml",
        "nl/nl-20050520-028.xml",
        "nl/nl-20050617-062.xml",
    ]
    for member in basket:
        graph = parse_law_html(
            _load_member(nlod_pack, member), source=member, validate=True
        )
        n = sum(1 for e in graph["edges"] if e["type"] == "HJEMMEL_IN_TEXT")
        total += n
        if n:
            laws_with += 1
    assert total >= 40, f"HJEMMEL_IN_TEXT recall floor in basket too low: {total}"
    assert laws_with >= 8


def test_hjemler_precision_fp_patterns(nlod_pack: Path):
    """Negative precision: clause must not overrun into jf./etter/EU/neighbouring §§."""
    cases = [
        # forvaltningsloven after stop word
        ("nl/nl-20170616-069.xml", "18", "forvaltningsloven"),
        # neighbouring same-law list overrun 14-15..17
        ("nl/nl-20180622-083.xml", "14-14", "14-15"),
        # EU artikkel range
        ("nl/nl-19921204-132.xml", "28", "119"),
        # neighbouring 11-3 from 11-2
        ("nl/nl-19900629-050.xml", "11-2", "11-3"),
        # pbl 6-4 overrun
        ("nl/nl-20090605-035.xml", "4", "6-4"),
        # "dette kapittelet" must not emit named-law sideshows
        ("nl/nl-20100625-045.xml", "28f", "personopplysningsloven"),
        # ownership "skaffe seg hjemmel"
        ("nl/nl-19930611-101.xml", "3-36", "3-24"),
        # "uten at dette har hjemmel i"
        ("nl/nl-19810522-025.xml", "438", "69"),
        ("nl/nl-19810522-025.xml", "438", "70"),
        # "blir opphevet" stop — §§ 31/32 are repeal targets, not hjemmel objects
        ("nl/nl-20030704-074.xml", "33", "31"),
        ("nl/nl-20030704-074.xml", "33", "32"),
    ]
    for member, sec, forbidden in cases:
        html = _load_member(nlod_pack, member)
        graph = parse_law_html(html, source=member, validate=True)
        section = next(
            (n for n in graph["nodes"] if n["type"] == "section" and n["number"] == sec),
            None,
        )
        if section is None:
            continue
        nodes = {n["id"]: n for n in graph["nodes"]}
        for edge in graph["edges"]:
            if edge["type"] != "HJEMMEL_IN_TEXT" or edge["from"] != section["id"]:
                continue
            dst = nodes[edge["to"]]
            blob = " ".join(
                str(x)
                for x in (
                    dst.get("number"),
                    dst.get("target_section"),
                    dst.get("citation"),
                )
                if x
            ).lower()
            assert forbidden.lower() not in blob, (
                f"{member} §{sec} unexpected HJEMMEL_IN_TEXT to {blob!r}"
            )


def test_hjemler_mutant_m3_dette_kapittelet(nlod_pack: Path, monkeypatch):
    """Mutant M3: reverting 'dette kapittelet' from generics would emit personopplysningsloven."""
    import law_graph_agent.parser as parser_mod

    html = _load_member(nlod_pack, "nl/nl-20100625-045.xml")
    graph = parse_law_html(html, source="28f", validate=True)
    section = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == "28f")
    nodes = {n["id"]: n for n in graph["nodes"]}
    live = [
        (nodes[e["to"]].get("citation") or nodes[e["to"]].get("label") or "").lower()
        for e in graph["edges"]
        if e["type"] == "HJEMMEL_IN_TEXT" and e["from"] == section["id"]
    ]
    assert not any("personopplysningsloven" in c for c in live), live
    assert "dette" in parser_mod._GENERIC_HJEMMEL_OBJECT_RE.pattern
    assert "kapitt" in parser_mod._GENERIC_HJEMMEL_OBJECT_RE.pattern

    # Mutant without dette kapittel must emit the named-law sideshow.
    mutant = re.compile(
        r"^(?:denne\s+lov(?:en)?|loven|en\s+bevilgning|lov\s+eller\s+forskrift)\b",
        re.IGNORECASE | re.UNICODE,
    )
    monkeypatch.setattr(parser_mod, "_GENERIC_HJEMMEL_OBJECT_RE", mutant)
    mutant_graph = parse_law_html(html, source="28f-mutant", validate=True)
    mutant_section = next(
        n for n in mutant_graph["nodes"] if n["type"] == "section" and n["number"] == "28f"
    )
    mutant_nodes = {n["id"]: n for n in mutant_graph["nodes"]}
    mutant_hits = [
        (mutant_nodes[e["to"]].get("citation") or mutant_nodes[e["to"]].get("label") or "").lower()
        for e in mutant_graph["edges"]
        if e["type"] == "HJEMMEL_IN_TEXT" and e["from"] == mutant_section["id"]
    ]
    assert any("personopplysningsloven" in c for c in mutant_hits), mutant_hits


def test_hjemler_en_dash_range_and_dated_lov(nlod_pack: Path):
    """En-dash § ranges expand; dated lov without nr. is recalled."""
    html = _load_member(nlod_pack, "nl/nl-19930611-101.xml")
    graph = parse_law_html(html, source="sjofart", validate=True)
    section = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == "17-15")
    nodes = {n["id"]: n for n in graph["nodes"]}
    nums = {
        nodes[e["to"]].get("number") or nodes[e["to"]].get("target_section")
        for e in graph["edges"]
        if e["type"] == "HJEMMEL_IN_TEXT" and e["from"] == section["id"]
    }
    for expected in ("17-1", "17-7", "17-13"):
        assert expected in nums, f"§17-15 missing range member {expected}: {nums}"

    html = _load_member(nlod_pack, "nl/nl-19710521-047.xml")
    graph = parse_law_html(html, source="brannfarlig", validate=True)
    section = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == "47")
    nodes = {n["id"]: n for n in graph["nodes"]}
    citations = [
        (nodes[e["to"]].get("citation") or nodes[e["to"]].get("label") or "").lower()
        for e in graph["edges"]
        if e["type"] == "HJEMMEL_IN_TEXT" and e["from"] == section["id"]
    ]
    assert any("1871" in c for c in citations), citations


def test_hjemler_dedupe_same_href(nlod_pack: Path):
    """No duplicate HJEMMEL_IN_TEXT edges sharing the same (from, href) target."""
    html = _load_member(nlod_pack, "nl/nl-20120622-043.xml")
    graph = parse_law_html(html, source="opplysning", validate=True)
    nodes = {n["id"]: n for n in graph["nodes"]}
    keys: list[tuple[str, str]] = []
    for edge in graph["edges"]:
        if edge["type"] != "HJEMMEL_IN_TEXT":
            continue
        dst = nodes[edge["to"]]
        href = dst.get("href") or edge.get("evidence") or dst.get("citation") or ""
        keys.append((edge["from"], href))
    assert len(keys) == len(set(keys))


def test_sections_do_not_inherit_law_valid_from(nlod_pack: Path):
    """Later-added sections must not inherit the law header dateInForce."""
    # Historic laws with later Tilføyd sections (QA examples).
    for member in ("nl/nl-19171214-017.xml", "nl/nl-19250717-011.xml"):
        graph = parse_law_html(_load_member(nlod_pack, member), source=member, validate=True)
        law = next(n for n in graph["nodes"] if n["type"] == "law")
        for node in graph["nodes"]:
            if node["type"] in {"section", "paragraph", "chapter"}:
                assert node.get("valid_from") in (None,) or "valid_from" not in node
                if law.get("valid_from"):
                    assert node.get("valid_from") != law["valid_from"]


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
    # The four old laws written as running text are bare law nodes since issue #113, so every member reads.
    assert result.stdout.strip(), result.stderr[-2000:]
    summary = json.loads(result.stdout)
    assert summary["validation_fail"] == 0
    # The packs of 22 Dec 2026 against those of 19 Dec (issue #392): 15 new acts, all of 21 Dec 2026, and none gone, so
    # 767 files became 782. The 58 new sections are the 43 in those acts and 15 that they put into older laws:
    # 8 in LOV-2024-01-12-1 (chapter 8), 4 in LOV-2026-06-19-41, 2 in LOV-2020-04-17-29 and 1 in LOV-2020-04-24-31.
    assert summary["ok"] == 782
    assert summary["total"] == 782
    # One more since issue #488: part 4 of LOV-2026-12-18-81 has only blocks that were skipped before.
    assert summary["sections_extracted"] == 29159
    assert summary["zero_or_input_fail"] == 0
    assert summary["other_fail"] == 0


def _opphever_citations(graph: dict) -> list[str]:
    nodes = {n["id"]: n for n in graph["nodes"]}
    return [
        nodes[e["to"]].get("citation") or ""
        for e in graph["edges"]
        if e["type"] == "OPPHEVER"
    ]


def test_opphever_list_form_following_lover(nlod_pack: Path):
    """nl-19990326-015: 'oppheves følgende lover:' lists four dated acts."""
    graph = parse_law_html(
        _load_member(nlod_pack, "nl/nl-19990326-015.xml"),
        source="nl-19990326-015",
        validate=True,
    )
    citations = " | ".join(_opphever_citations(graph)).lower()
    for needle in ("1939", "1951", "1972"):
        assert needle in citations, citations
    assert sum(1 for c in _opphever_citations(graph) if "hval" in c.lower() or "trål" in c.lower() or "sel" in c.lower() or "deltagelsen" in c.lower()) >= 4


def test_opphever_colon_list(nlod_pack: Path):
    """nl-20160812-077: 'oppheves:' then four dated lov targets."""
    graph = parse_law_html(
        _load_member(nlod_pack, "nl/nl-20160812-077.xml"),
        source="nl-20160812-077",
        validate=True,
    )
    citations = [c.lower() for c in _opphever_citations(graph)]
    blob = " | ".join(citations)
    for needle in ("heimevernet", "verneplikt", "overbevisningsgrunner", "forsvarspersonell"):
        assert needle in blob, blob
    assert len(citations) >= 4


def test_opphever_mv_does_not_truncate_second_act(nlod_pack: Path):
    """nl-20050617-079: 'm.v. og lov …' must keep the second repealed act."""
    graph = parse_law_html(
        _load_member(nlod_pack, "nl/nl-20050617-079.xml"),
        source="nl-20050617-079",
        validate=True,
    )
    citations = [c.lower() for c in _opphever_citations(graph)]
    blob = " | ".join(citations)
    assert "1985" in blob and "68" in blob, blob
    assert "2000" in blob and "118" in blob and "havbeite" in blob, blob


def test_opphever_instruks_trimmed(nlod_pack: Path):
    """nl-20210618-121: repealed lov citation must not swallow following Instruks."""
    graph = parse_law_html(
        _load_member(nlod_pack, "nl/nl-20210618-121.xml"),
        source="nl-20210618-121",
        validate=True,
    )
    citations = _opphever_citations(graph)
    assert citations, "expected OPPHEVER citation"
    assert all("instruks" not in c.lower() for c in citations), citations
    assert any("1962" in c and "sivilombudsmann" in c.lower() for c in citations)


def test_opphever_forskrifter_gitt_med_hjemmel_not_second_repeal(nlod_pack: Path):
    """nl-20150213-009: following hjemmel sentence is not a second OPPHEVER."""
    graph = parse_law_html(
        _load_member(nlod_pack, "nl/nl-20150213-009.xml"),
        source="nl-20150213-009",
        validate=True,
    )
    citations = [c.lower() for c in _opphever_citations(graph)]
    assert any("2002" in c and "utenrikstjenesten" in c for c in citations), citations
    assert not any("1958" in c for c in citations), citations
    assert not any("forskrifter gitt med hjemmel" in c for c in citations), citations


def test_opphever_following_lov_oppheves_midlertidig(nlod_pack: Path):
    """nl-20260619-048: 'Følgende lov oppheves: Midlertidig lov …' is a repeal target."""
    graph = parse_law_html(
        _load_member(nlod_pack, "nl/nl-20260619-048.xml"),
        source="nl-20260619-048",
        validate=True,
    )
    citations = [c.lower() for c in _opphever_citations(graph)]
    blob = " | ".join(citations)
    assert citations, blob
    assert any("2020" in c and "rekonstruksjon" in c for c in citations), blob
    # Following amendment acts are not repeal targets.
    assert not any("domstol" in c for c in citations), blob


def test_opphever_midlertidig_lov_in_bestemmelser_list(nlod_pack: Path):
    """nl-19570628-016: list includes 'Midlertidig lov av 4. juni 1954 …'."""
    graph = parse_law_html(
        _load_member(nlod_pack, "nl/nl-19570628-016.xml"),
        source="nl-19570628-016",
        validate=True,
    )
    citations = [c.lower() for c in _opphever_citations(graph)]
    blob = " | ".join(citations)
    assert any("1860" in c for c in citations), blob
    assert any("1937" in c for c in citations), blob
    assert any("1954" in c and "byggeforbud" in c for c in citations), blob


def test_letter_range_12_a_c_expands(nlod_pack: Path):
    """nl-19780609-050 §13: '§ 12 a-c' emits 12a, 12b, 12c."""
    graph = parse_law_html(
        _load_member(nlod_pack, "nl/nl-19780609-050.xml"),
        source="nl-19780609-050",
        validate=True,
    )
    section = next(n for n in graph["nodes"] if n["type"] == "section" and n["number"] == "13")
    nodes = {n["id"]: n for n in graph["nodes"]}
    nums = {
        nodes[e["to"]].get("number") or nodes[e["to"]].get("target_section")
        for e in graph["edges"]
        if e["from"] == section["id"] and e["type"] == "HENVISER_TIL"
    }
    assert {"12a", "12b", "12c"} <= nums, nums
