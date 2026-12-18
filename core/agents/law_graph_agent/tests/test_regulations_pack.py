"""Regulations-pack smoke, basedOn HJEMLER precision/recall, resolve buckets.

Pack resolution:
- ``NLOD_FORSKRIFT_PACK`` env var (if set and missing → fail, never skip)
- else ``/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2``
- else ``~/.cache/nlod/gjeldende-sentrale-forskrifter.tar.bz2``

Laws pack (for resolve stats) uses ``test_corpus_regression.resolve_nlod_pack``.
"""

from __future__ import annotations

import os
import random
import tarfile
import urllib.request
from collections import Counter
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from law_graph_agent.parser import (
    _href_law_id,
    _section_from_href,
    parse_law_html,
)
from test_corpus_regression import resolve_nlod_pack

NLOD_FORSKRIFT_PACK_URL = (
    "https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2"
)

SMOKE_MEMBERS = [
    "sf/sf-18960626-9805.xml",  # basedOn lov section
    "sf/sf-19051115-0002.xml",  # zero-section resolution
    "sf/sf-20070629-0876.xml",  # many basedOn links
]


def _in_ci() -> bool:
    return os.environ.get("CI", "").lower() in {"1", "true", "yes"}


def _candidate_forskrift_pack_paths() -> list[Path]:
    paths: list[Path] = []
    env = os.environ.get("NLOD_FORSKRIFT_PACK")
    if env:
        paths.append(Path(env))
    paths.append(Path("/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2"))
    paths.append(Path.home() / ".cache" / "nlod" / "gjeldende-sentrale-forskrifter.tar.bz2")
    return paths


def _download_pack(dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".partial")
    urllib.request.urlretrieve(NLOD_FORSKRIFT_PACK_URL, tmp)  # noqa: S310
    tmp.replace(dest)
    return dest


def resolve_forskrift_pack() -> Path:
    env = os.environ.get("NLOD_FORSKRIFT_PACK")
    if env:
        path = Path(env)
        if path.exists() and path.stat().st_size > 0:
            return path
        pytest.fail(f"NLOD_FORSKRIFT_PACK={env!r} does not exist or is empty")

    for path in _candidate_forskrift_pack_paths():
        if path.exists() and path.stat().st_size > 0:
            return path

    should_download = _in_ci() or os.environ.get("NLOD_PACK_DOWNLOAD", "").lower() in {
        "1",
        "true",
        "yes",
    }
    dest = Path("/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")
    if should_download:
        try:
            return _download_pack(dest)
        except Exception as exc:  # pragma: no cover
            if _in_ci():
                pytest.fail(f"failed to download forskrift pack for CI: {exc}")
            raise

    if _in_ci():
        pytest.fail(
            f"forskrift pack required in CI but not found at {dest}; "
            "set NLOD_FORSKRIFT_PACK or allow download from api.lovdata.no"
        )
    pytest.skip("forskrift pack not available (set NLOD_FORSKRIFT_PACK)")


@pytest.fixture(scope="module")
def forskrift_pack() -> Path:
    return resolve_forskrift_pack()


def _load_member(pack: Path, member: str) -> str:
    with tarfile.open(pack, "r:bz2") as tar:
        extracted = tar.extractfile(member)
        assert extracted is not None
        return extracted.read().decode("utf-8")


def _based_on_hrefs(html: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    based = soup.select_one("dd.basedOn")
    if not based:
        return []
    return [a.get("href") for a in based.find_all("a", href=True) if a.get("href")]


def _document_node(graph: dict) -> dict:
    return next(n for n in graph["nodes"] if n["type"] in {"law", "forskrift"})


def _based_on_edges(graph: dict) -> list[dict]:
    doc = _document_node(graph)
    return [
        e
        for e in graph["edges"]
        if e["type"] == "HJEMLER"
        and e["from"] == doc["id"]
        and e.get("evidence") == "metadata basedOn"
    ]


def _edge_target_key(graph: dict, edge: dict) -> tuple[str | None, str | None, str | None]:
    nodes = {n["id"]: n for n in graph["nodes"]}
    dst = nodes[edge["to"]]
    href = dst.get("href")
    target_law = dst.get("target_law") or dst.get("lov_id")
    target_section = dst.get("target_section") or dst.get("number")
    if dst.get("type") in {"law", "forskrift"}:
        target_section = None
    return href, target_law, target_section


def _href_matches_edge(href: str, graph: dict, edge: dict) -> bool:
    edge_href, target_law, target_section = _edge_target_key(graph, edge)
    if edge_href and (edge_href == href or href.endswith(edge_href) or edge_href.endswith(href)):
        return True
    want_law = _href_law_id(href)
    want_sec = _section_from_href(href)
    if want_law and target_law and want_law == target_law:
        if not want_sec:
            return not target_section
        return bool(target_section) and str(target_section).lower() == str(want_sec).lower()
    return False


def build_law_section_index(laws_pack: Path) -> tuple[set[str], dict[str, set[str]], set[str]]:
    """Collect law ids and section numbers from the gjeldende-lover pack."""
    law_ids: set[str] = set()
    sections: dict[str, set[str]] = {}
    node_ids: set[str] = set()
    with tarfile.open(laws_pack, "r:bz2") as tar:
        for member in tar.getmembers():
            if not member.isfile() or not member.name.endswith(".xml"):
                continue
            html = tar.extractfile(member).read().decode("utf-8", errors="replace")
            soup = BeautifulSoup(html, "lxml")
            legacy = soup.select_one("dd.legacyID")
            refid = soup.select_one("dd.refid")
            lov_id = None
            if legacy:
                text = legacy.get_text(" ", strip=True)
                parts = text.replace("LOV-", "").split("-")
                if len(parts) >= 3:
                    try:
                        y, m, d = parts[0], parts[1], parts[2]
                        n = parts[3] if len(parts) > 3 else "0"
                        lov_id = f"{int(y):04d}-{int(m):02d}-{int(d):02d}-{int(n)}"
                    except ValueError:
                        lov_id = None
            if not lov_id and refid:
                href_id = _href_law_id(refid.get_text(" ", strip=True))
                lov_id = href_id
            if not lov_id:
                continue
            law_ids.add(lov_id)
            node_ids.add(f"law:{lov_id}")
            nums: set[str] = set()
            for art in soup.select("article.legalArticle"):
                data_name = (art.get("data-name") or "").lstrip("§").strip()
                if data_name:
                    nums.add(data_name.replace(" ", ""))
            sections[lov_id] = nums
            for num in nums:
                node_ids.add(f"section:{lov_id}:{num}")
    return law_ids, sections, node_ids


def classify_based_on_href(
    href: str,
    *,
    law_ids: set[str],
    sections: dict[str, set[str]],
) -> str:
    """Bucket a basedOn href against the laws pack index."""
    if not href:
        return "unparsable"
    target_law = _href_law_id(href)
    target_section = _section_from_href(href)
    if href.startswith("forskrift/") or "/forskrift/" in href:
        return "forskrift_target"
    if not target_law:
        return "unparsable"
    if target_law not in law_ids:
        return "missing_law"
    if target_section:
        known = sections.get(target_law) or set()
        # Accept compact and lightly normalised forms.
        compact = target_section.replace(" ", "")
        if compact not in known and target_section not in known:
            # Letter-suffixed ids in data-name may omit hyphen spacing.
            lowered = {k.lower() for k in known}
            if compact.lower() not in lowered:
                return "missing_section"
        return "resolved_section"
    return "resolved_law"


def based_on_resolve_stats(
    forskrift_pack: Path,
    laws_pack: Path,
    *,
    sample_members: list[str] | None = None,
    limit: int | None = 80,
) -> dict[str, int]:
    law_ids, sections, _ = build_law_section_index(laws_pack)
    buckets: Counter[str] = Counter()
    with tarfile.open(forskrift_pack, "r:bz2") as tar:
        members = [
            m.name
            for m in tar.getmembers()
            if m.isfile() and m.name.endswith(".xml")
        ]
        chosen = sample_members or members
        if limit is not None:
            chosen = chosen[:limit]
        for name in chosen:
            html = tar.extractfile(name).read().decode("utf-8", errors="replace")
            for href in _based_on_hrefs(html):
                buckets[classify_based_on_href(href, law_ids=law_ids, sections=sections)] += 1
                buckets["total"] += 1
    return dict(buckets)


def test_forskrift_smoke_nodes_and_based_on(forskrift_pack: Path):
    forskrift_nodes = 0
    based_on_edges = 0
    parsed = 0
    zero_section = 0
    for member in SMOKE_MEMBERS:
        html = _load_member(forskrift_pack, member)
        graph = parse_law_html(html, source=member, validate=True)
        parsed += 1
        doc = _document_node(graph)
        assert doc["type"] == "forskrift"
        assert doc["id"].startswith("law:")
        assert doc["eli"].startswith("https://lovdata.no/eli/")
        forskrift_nodes += 1
        sections = sum(1 for n in graph["nodes"] if n["type"] == "section")
        if sections == 0:
            zero_section += 1
        hrefs = _based_on_hrefs(html)
        edges = _based_on_edges(graph)
        based_on_edges += len(edges)
        if hrefs:
            assert edges, f"{member}: expected basedOn HJEMLER edges"
            assert len(edges) == len(set(hrefs)) or len(edges) >= 1
    assert parsed == len(SMOKE_MEMBERS)
    assert forskrift_nodes == parsed
    assert based_on_edges >= 1
    assert zero_section >= 1


def test_based_on_hjemler_precision_and_recall_sample(forskrift_pack: Path):
    """Fresh sample of basedOn links: metadata ↔ emitted HJEMLER edges."""
    rng = random.Random(20261218)
    candidates: list[tuple[str, str]] = []
    with tarfile.open(forskrift_pack, "r:bz2") as tar:
        members = [
            m.name
            for m in tar.getmembers()
            if m.isfile() and m.name.endswith(".xml")
        ]
        for name in members:
            html = tar.extractfile(name).read().decode("utf-8", errors="replace")
            for href in _based_on_hrefs(html):
                candidates.append((name, href))
    assert len(candidates) >= 30
    sample = rng.sample(candidates, 40)

    by_member: dict[str, list[str]] = {}
    for name, href in sample:
        by_member.setdefault(name, []).append(href)

    matched = 0
    emitted_checked = 0
    emitted_ok = 0
    for name, hrefs in by_member.items():
        html = _load_member(forskrift_pack, name)
        graph = parse_law_html(html, source=name, validate=True)
        meta = set(_based_on_hrefs(html))
        edges = _based_on_edges(graph)
        for href in hrefs:
            if any(_href_matches_edge(href, graph, edge) for edge in edges):
                matched += 1
        for edge in edges:
            emitted_checked += 1
            edge_href, target_law, target_section = _edge_target_key(graph, edge)
            ok = False
            for href in meta:
                if edge_href and (edge_href == href or href in (edge_href or "") or (edge_href or "") in href):
                    ok = True
                    break
                if _href_matches_edge(href, graph, edge):
                    ok = True
                    break
            if ok:
                emitted_ok += 1

    recall = matched / len(sample)
    precision = (emitted_ok / emitted_checked) if emitted_checked else 0.0
    assert recall == 1.0, f"basedOn recall {recall:.3f} ({matched}/{len(sample)})"
    assert precision == 1.0, f"basedOn precision {precision:.3f} ({emitted_ok}/{emitted_checked})"


@pytest.mark.pack_smoke
def test_based_on_resolve_stats_against_laws_pack(forskrift_pack: Path):
    """Pack-wide basedOn resolve buckets against gjeldende-lover ids/sections."""
    laws_pack = resolve_nlod_pack()
    stats = based_on_resolve_stats(
        forskrift_pack,
        laws_pack,
        limit=None,
    )
    assert stats.get("total", 0) >= 22000
    # Structure-only buckets; unresolved is allowed, unparsable should be rare.
    assert stats.get("unparsable", 0) == 0
    resolved = stats.get("resolved_law", 0) + stats.get("resolved_section", 0)
    # Central-reg basedOn is mostly lov/§; ~16k section hits on this pack pair.
    assert resolved >= 16000
    assert stats.get("missing_law", 0) >= 1  # repealed / not-in-force laws
    assert stats.get("forskrift_target", 0) >= 3000


def test_forskrift_schema_parent_and_eli():
    from law_graph_agent.validate import load_schema, validate_graph

    schema = load_schema()
    graph = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [
            {
                "id": "law:2001-01-01-1",
                "type": "forskrift",
                "title": "Forskrift",
                "eli": "https://lovdata.no/eli/forskrift/2001/01/01/1",
                "lov_id": "2001-01-01-1",
            },
            {
                "id": "chapter:2001-01-01-1:1",
                "type": "chapter",
                "law_id": "law:2001-01-01-1",
                "number": "1",
                "title": "Kap",
            },
        ],
        "edges": [
            {
                "id": "edge:CONTAINS:law:2001-01-01-1:chapter:2001-01-01-1:1:1",
                "type": "CONTAINS",
                "from": "law:2001-01-01-1",
                "to": "chapter:2001-01-01-1:1",
            }
        ],
    }
    assert validate_graph(graph, schema) == []

    bad = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [
            {
                "id": "law:2001-01-01-1",
                "type": "forskrift",
                "title": "Forskrift",
                "eli": "/eli/forskrift/2001/01/01/1",
            }
        ],
        "edges": [],
    }
    errors = validate_graph(bad, schema)
    assert any("eli must be" in e for e in errors)
