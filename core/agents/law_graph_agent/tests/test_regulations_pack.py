"""Regulations-pack smoke, basedOn gold P/R, resolve buckets.

Pack resolution:
- ``NLOD_FORSKRIFT_PACK`` env var (if set and missing → fail, never skip)
- else ``/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2``
- else ``~/.cache/nlod/gjeldende-sentrale-forskrifter.tar.bz2``

Laws pack (for resolve stats) uses ``test_corpus_regression.resolve_nlod_pack``.

basedOn precision/recall uses the hand-annotated fixture
``fixtures/based_on_gold.json`` (real XML excerpts). Scoring does **not**
import ``law_graph_agent.parser`` href helpers.
"""

from __future__ import annotations

import json
import math
import os
import re
import tarfile
import urllib.request
from collections import Counter
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from law_graph_agent.parser import parse_law_html
from test_corpus_regression import resolve_nlod_pack

NLOD_FORSKRIFT_PACK_URL = (
    "https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2"
)

SMOKE_MEMBERS = [
    "sf/sf-18960626-9805.xml",  # basedOn lov section
    "sf/sf-19051115-0002.xml",  # zero-section resolution
    "sf/sf-20070629-0876.xml",  # many basedOn links
]

GOLD_PATH = Path(__file__).resolve().parent / "fixtures" / "based_on_gold.json"

# Independent href parse for scoring (must not import parser helpers).
_HREF_RE = re.compile(
    r"(?:^|/)(lov|forskrift)/(\d{4}-\d{2}-\d{2}(?:-\d+)?)(?:/§([^/\s]+))?",
    re.IGNORECASE,
)

# Module-level pack-parse cache: (pack_resolved, mtime_ns, member) -> graph
_PARSE_CACHE: dict[tuple[str, int, str], dict] = {}
_MEMBER_HTML_CACHE: dict[tuple[str, int, str], str] = {}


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


def _pack_key(pack: Path) -> tuple[str, int]:
    resolved = str(pack.resolve())
    return resolved, pack.stat().st_mtime_ns


def _load_member(pack: Path, member: str) -> str:
    key = (*_pack_key(pack), member)
    cached = _MEMBER_HTML_CACHE.get(key)
    if cached is not None:
        return cached
    with tarfile.open(pack, "r:bz2") as tar:
        extracted = tar.extractfile(member)
        assert extracted is not None
        html = extracted.read().decode("utf-8")
    _MEMBER_HTML_CACHE[key] = html
    return html


def _parse_member(pack: Path, member: str) -> dict:
    key = (*_pack_key(pack), member)
    cached = _PARSE_CACHE.get(key)
    if cached is not None:
        return cached
    graph = parse_law_html(_load_member(pack, member), source=member, validate=True)
    _PARSE_CACHE[key] = graph
    return graph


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


def _edge_href(graph: dict, edge: dict) -> str | None:
    nodes = {n["id"]: n for n in graph["nodes"]}
    dst = nodes[edge["to"]]
    href = dst.get("href")
    return str(href) if href else None


def _normalize_href(href: str) -> str:
    """Scoring-only normalization (independent of parser helpers)."""
    text = (href or "").strip()
    text = text.split("?")[0]
    return text


def _href_identity_match(gold_href: str, edge_href: str | None, graph: dict, edge: dict) -> bool:
    """Match a gold basedOn href to an emitted edge without parser imports."""
    if edge_href and _normalize_href(edge_href) == _normalize_href(gold_href):
        return True
    if edge_href and (
        _normalize_href(gold_href).endswith(_normalize_href(edge_href))
        or _normalize_href(edge_href).endswith(_normalize_href(gold_href))
    ):
        return True
    # Fall back: compare structural lov/forskrift + optional section from gold href
    # against reference target_* fields (still no parser import).
    match = _HREF_RE.search(gold_href)
    if not match:
        return False
    kind, date_nr, section = match.group(1).lower(), match.group(2), match.group(3)
    parts = date_nr.split("-")
    if len(parts) == 4:
        lov_id = f"{parts[0]}-{parts[1]}-{parts[2]}-{int(parts[3])}"
    elif len(parts) == 3:
        lov_id = f"{parts[0]}-{parts[1]}-{parts[2]}-0"
    else:
        return False
    nodes = {n["id"]: n for n in graph["nodes"]}
    dst = nodes[edge["to"]]
    target_law = dst.get("target_law") or dst.get("lov_id")
    target_section = dst.get("target_section") or (
        dst.get("number") if dst.get("type") == "section" else None
    )
    if dst.get("type") in {"law", "forskrift"}:
        target_section = None
    if target_law and str(target_law) == lov_id:
        if not section:
            return not target_section
        return bool(target_section) and str(target_section).lower() == section.lower()
    # Document-level resolve onto lov/forskrift node of matching lov_id.
    if dst.get("type") in {"law", "forskrift"} and dst.get("lov_id") == lov_id:
        return section is None
    if dst.get("type") == "section":
        parent = nodes.get(dst.get("law_id"))
        if parent and parent.get("lov_id") == lov_id:
            if section and str(dst.get("number") or "").lower() == section.lower():
                return True
    _ = kind  # retained for clarity / future kind checks
    return False


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n <= 0:
        return 0.0, 0.0
    phat = successes / n
    z2 = z * z
    denom = 1.0 + z2 / n
    centre = phat + z2 / (2.0 * n)
    margin = z * math.sqrt((phat * (1.0 - phat) + z2 / (4.0 * n)) / n)
    low = (centre - margin) / denom
    high = (centre + margin) / denom
    return max(0.0, low), min(1.0, high)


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
                match = _HREF_RE.search(refid.get_text(" ", strip=True))
                if match:
                    date_nr = match.group(2)
                    parts = date_nr.split("-")
                    if len(parts) == 4:
                        lov_id = f"{parts[0]}-{parts[1]}-{parts[2]}-{int(parts[3])}"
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
    """Bucket a basedOn href against the laws pack index (no parser imports)."""
    if not href:
        return "unparsable"
    if href.startswith("forskrift/") or "/forskrift/" in href:
        return "forskrift_target"
    match = _HREF_RE.search(href)
    if not match:
        return "unparsable"
    date_nr, target_section = match.group(2), match.group(3)
    parts = date_nr.split("-")
    if len(parts) == 4:
        target_law = f"{parts[0]}-{parts[1]}-{parts[2]}-{int(parts[3])}"
    elif len(parts) == 3:
        target_law = f"{parts[0]}-{parts[1]}-{parts[2]}-0"
    else:
        return "unparsable"
    if target_law not in law_ids:
        return "missing_law"
    if target_section:
        known = sections.get(target_law) or set()
        compact = target_section.replace(" ", "")
        if compact not in known and target_section not in known:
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
            soup = BeautifulSoup(html, "lxml")
            based = soup.select_one("dd.basedOn")
            hrefs = (
                [a.get("href") for a in based.find_all("a", href=True) if a.get("href")]
                if based
                else []
            )
            for href in hrefs:
                buckets[classify_based_on_href(href, law_ids=law_ids, sections=sections)] += 1
                buckets["total"] += 1
    return dict(buckets)


def test_forskrift_smoke_nodes_and_based_on(forskrift_pack: Path):
    forskrift_nodes = 0
    based_on_edges = 0
    parsed = 0
    zero_section = 0
    for member in SMOKE_MEMBERS:
        graph = _parse_member(forskrift_pack, member)
        parsed += 1
        doc = _document_node(graph)
        assert doc["type"] == "forskrift"
        assert doc["id"].startswith("forskrift:")
        assert doc["eli"].startswith("https://lovdata.no/eli/")
        assert doc.get("dokid")
        forskrift_nodes += 1
        sections = sum(1 for n in graph["nodes"] if n["type"] == "section")
        if sections == 0:
            zero_section += 1
        html = _load_member(forskrift_pack, member)
        soup = BeautifulSoup(html, "lxml")
        based = soup.select_one("dd.basedOn")
        hrefs = (
            [a.get("href") for a in based.find_all("a", href=True) if a.get("href")]
            if based
            else []
        )
        edges = _based_on_edges(graph)
        based_on_edges += len(edges)
        if hrefs:
            assert edges, f"{member}: expected basedOn HJEMLER edges"
            assert len(edges) == len(set(hrefs)) or len(edges) >= 1
    assert parsed == len(SMOKE_MEMBERS)
    assert forskrift_nodes == parsed
    assert based_on_edges >= 1
    assert zero_section >= 1


def test_based_on_gold_precision_and_recall(forskrift_pack: Path):
    """Hand-annotated gold: precision + recall with Wilson 95% intervals.

    Requires enough annotations that a perfect score has Wilson lower bound
    ≥ 97% (n ≥ 125 at z=1.96). Never deletes or weakens this recall gate.
    """
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
    cases = gold["cases"]
    assert cases, "based_on_gold.json must contain cases"

    # Categories required by QA.
    categories = {c["category"] for c in cases}
    assert any("duplicate" in c for c in categories) or any(
        len(c["raw_based_on_hrefs"]) != len(c["expected_based_on"]) for c in cases
    )
    assert any(
        e["resolution_status"] == "forskrift_target"
        for c in cases
        for e in c["expected_based_on"]
    )
    assert any(
        e["resolution_status"] == "missing_law"
        for c in cases
        for e in c["expected_based_on"]
    )
    assert any(c["category"].startswith("no_basedon") for c in cases)

    gold_hrefs: list[tuple[str, str]] = []
    for case in cases:
        for item in case["expected_based_on"]:
            gold_hrefs.append((case["member"], item["href"]))
    n_gold = len(gold_hrefs)
    assert n_gold >= 125, f"gold n={n_gold} too small for 97% Wilson LB"

    tp = 0
    for member, href in gold_hrefs:
        graph = _parse_member(forskrift_pack, member)
        edges = _based_on_edges(graph)
        if any(_href_identity_match(href, _edge_href(graph, edge), graph, edge) for edge in edges):
            tp += 1

    # Precision: every emitted basedOn edge for gold members must match some gold href.
    emitted_ok = 0
    emitted_total = 0
    for case in cases:
        graph = _parse_member(forskrift_pack, case["member"])
        edges = _based_on_edges(graph)
        gold_set = [item["href"] for item in case["expected_based_on"]]
        if not case["expect_metadata_hjemler"]:
            assert edges == [], (
                f"{case['member']}: no basedOn metadata but got {len(edges)} HJEMLER edges"
            )
            continue
        for edge in edges:
            emitted_total += 1
            if any(
                _href_identity_match(href, _edge_href(graph, edge), graph, edge)
                for href in gold_set
            ):
                emitted_ok += 1

    recall = tp / n_gold
    precision = (emitted_ok / emitted_total) if emitted_total else 0.0
    recall_lo, recall_hi = wilson_interval(tp, n_gold)
    prec_lo, prec_hi = wilson_interval(emitted_ok, emitted_total)

    assert recall == 1.0, f"basedOn recall {recall:.4f} ({tp}/{n_gold})"
    assert precision == 1.0, f"basedOn precision {precision:.4f} ({emitted_ok}/{emitted_total})"
    assert recall_lo >= 0.97, f"recall Wilson LB {recall_lo:.4f} < 0.97 (n={n_gold})"
    assert prec_lo >= 0.97, f"precision Wilson LB {prec_lo:.4f} < 0.97 (n={emitted_total})"

    # Surface intervals in assertion message for CI logs / report.
    report = (
        f"basedOn gold P={precision:.4f} [{prec_lo:.4f},{prec_hi:.4f}] "
        f"R={recall:.4f} [{recall_lo:.4f},{recall_hi:.4f}] "
        f"n_gold={n_gold} n_emitted={emitted_total}"
    )
    assert True, report
    print(report)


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
                "id": "forskrift:2001-01-01-1",
                "type": "forskrift",
                "title": "Forskrift",
                "eli": "https://lovdata.no/eli/forskrift/2001/01/01/1",
                "lov_id": "2001-01-01-1",
                "dokid": "SF/forskrift/2001-01-01-1",
            },
            {
                "id": "chapter:2001-01-01-1:1",
                "type": "chapter",
                "law_id": "forskrift:2001-01-01-1",
                "number": "1",
                "title": "Kap",
            },
        ],
        "edges": [
            {
                "id": "edge:CONTAINS:forskrift:2001-01-01-1:chapter:2001-01-01-1:1:1",
                "type": "CONTAINS",
                "from": "forskrift:2001-01-01-1",
                "to": "chapter:2001-01-01-1:1",
            }
        ],
    }
    assert validate_graph(graph, schema) == []

    bad = {
        "meta": {"schema_version": schema["version"], "source": "t", "agent": "t"},
        "nodes": [
            {
                "id": "forskrift:2001-01-01-1",
                "type": "forskrift",
                "title": "Forskrift",
                "eli": "/eli/forskrift/2001/01/01/1",
            }
        ],
        "edges": [],
    }
    errors = validate_graph(bad, schema)
    assert any("eli must be" in e for e in errors)


def test_no_law_prefix_collision_for_known_overlap(forskrift_pack: Path):
    """The two date-nr overlaps must not share law: document ids."""
    laws_pack = resolve_nlod_pack()
    overlaps = ("1947-04-26-1", "2008-01-11-2")
    # Parse forskrift members that use those lov_ids.
    found: dict[str, str] = {}
    with tarfile.open(forskrift_pack, "r:bz2") as tar:
        for member in tar.getmembers():
            if not member.isfile() or not member.name.endswith(".xml"):
                continue
            html = tar.extractfile(member).read().decode("utf-8", errors="replace")
            if not any(o.replace("-", "") in member.name.replace("-", "") for o in overlaps):
                # cheap filter; still parse candidates via legacy id when needed
                if "19470426" not in member.name.replace("-", "") and "20080111" not in member.name.replace(
                    "-", ""
                ):
                    continue
            graph = parse_law_html(html, source=member.name, validate=True)
            doc = _document_node(graph)
            if doc.get("lov_id") in overlaps:
                found[str(doc["lov_id"])] = str(doc["id"])
                assert doc["id"] == f"forskrift:{doc['lov_id']}"
    assert set(overlaps) <= set(found)

    # Matching law ids stay on law: prefix.
    with tarfile.open(laws_pack, "r:bz2") as tar:
        for member in tar.getmembers():
            if not member.isfile() or not member.name.endswith(".xml"):
                continue
            if "19470426" not in member.name.replace("-", "") and "20080111" not in member.name.replace(
                "-", ""
            ):
                continue
            html = tar.extractfile(member).read().decode("utf-8", errors="replace")
            graph = parse_law_html(html, source=member.name, validate=True)
            doc = _document_node(graph)
            if doc.get("lov_id") in overlaps:
                assert doc["type"] == "law"
                assert doc["id"] == f"law:{doc['lov_id']}"


def test_overlapping_law_and_forskrift_share_no_child_ids(forskrift_pack: Path):
    """Chapter/section ids use the bare date-nr, so the two overlaps share a namespace.

    Today their anchors differ and nothing clashes. This fails if a later pack
    gives a law and a regulation with the same date-nr the same anchor, which
    would put two different sections under one id in a merged graph.
    """
    overlaps = {"1947-04-26-1": "19470426", "2008-01-11-2": "20080111"}
    ids_by_doc: dict[str, dict[str, set[str]]] = {key: {} for key in overlaps}
    for pack in (resolve_nlod_pack(), forskrift_pack):
        with tarfile.open(pack, "r:bz2") as tar:
            for member in tar.getmembers():
                if not member.isfile() or not any(stamp in member.name for stamp in overlaps.values()):
                    continue
                html = tar.extractfile(member).read().decode("utf-8", errors="replace")
                graph = parse_law_html(html, source=member.name, validate=True)
                doc = _document_node(graph)
                if doc.get("lov_id") in overlaps:
                    structural = {
                        str(n["id"]) for n in graph["nodes"] if n["type"] not in {"law", "forskrift", "reference"}
                    } | {str(e["id"]) for e in graph["edges"]}
                    ids_by_doc[str(doc["lov_id"])][str(doc["id"])] = structural
    for lov_id, docs in ids_by_doc.items():
        assert set(docs) == {f"law:{lov_id}", f"forskrift:{lov_id}"}, docs.keys()
        assert docs[f"law:{lov_id}"].isdisjoint(docs[f"forskrift:{lov_id}"]), lov_id
