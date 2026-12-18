"""Parse Lovdata NLOD XML-compatible HTML into a structural law graph."""

from __future__ import annotations

import hashlib
import re
import tarfile
from html import unescape
from pathlib import Path
from typing import Any, Iterable

from bs4 import BeautifulSoup, NavigableString, Tag

from .validate import assert_valid, load_schema

AGENT_NAME = "law_graph_agent"
SCHEMA_VERSION = "1.0.0"

CHAPTER_RE = re.compile(
    r"^\s*Kapittel\s+(\d+[a-zA-Z]?)\.\s*(.+?)\s*$",
    re.UNICODE,
)
SECTION_RE = re.compile(
    r"^\s*§\s*([0-9]+(?:-[0-9]+)?(?:\s*[a-zA-Z])?)\.\s*(.+?)\s*$",
    re.UNICODE,
)
LOV_ID_RE = re.compile(
    r"/eli/lov/(\d{4})/(\d{1,2})/(\d{1,2})/(\d+)",
    re.IGNORECASE,
)
LOV_ID_META_RE = re.compile(
    r"LOV-(\d{4})-(\d{2})-(\d{2})-(\d+)",
    re.IGNORECASE,
)
CITATION_RE = re.compile(
    r"(?P<label>(?:lov\s+om\s+[^,.;(]+|"
    r"helsepersonelloven|forvaltningsloven|pasient-?\s*og\s*brukerrettighetsloven|"
    r"spesialisthelsetjenesteloven|barnevernsloven|straffeprosessloven|"
    r"[A-Za-zÆØÅæøå\-]+loven))"
    r"(?:\s*§+\s*(?P<section>[0-9]+(?:-[0-9]+)?(?:\s*[a-zA-Z])?))?",
    re.IGNORECASE | re.UNICODE,
)
CONDITION_TRIGGER_RE = re.compile(
    r"\b(dersom|hvis|når|med mindre|vilkår|forutsatt at|i den utstrekning)\b",
    re.IGNORECASE | re.UNICODE,
)
WHITESPACE_RE = re.compile(r"\s+")


def _slug(text: str) -> str:
    cleaned = text.strip().lower()
    cleaned = cleaned.replace("§", "s")
    cleaned = re.sub(r"[^\w\-]+", "-", cleaned, flags=re.UNICODE)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-")
    return cleaned or "ref"


def _norm_space(text: str) -> str:
    return WHITESPACE_RE.sub(" ", unescape(text)).strip()


def _text_of(node: Tag | NavigableString | None) -> str:
    if node is None:
        return ""
    if isinstance(node, NavigableString):
        return _norm_space(str(node))
    return _norm_space(node.get_text(" ", strip=True))


def _stable_hash(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _detect_lov_id(soup: BeautifulSoup, source_hint: str | None = None) -> str:
    for anchor in soup.find_all("a", href=True):
        match = LOV_ID_RE.search(anchor["href"])
        if match:
            y, m, d, n = match.groups()
            return f"{y}-{int(m):02d}-{int(d):02d}-{n}"
    blob = soup.get_text(" ", strip=True)
    meta = LOV_ID_META_RE.search(blob)
    if meta:
        y, m, d, n = meta.groups()
        return f"{y}-{m}-{d}-{n}"
    if source_hint:
        path_match = re.search(r"(\d{4}-\d{2}-\d{2}-\d+)", source_hint)
        if path_match:
            return path_match.group(1)
    return "unknown-law"


def _detect_title(soup: BeautifulSoup) -> str:
    h1 = soup.find("h1")
    if h1 and _text_of(h1) and "meny" not in _text_of(h1).lower():
        return _text_of(h1)
    title = soup.find("title")
    if title:
        text = _text_of(title)
        return text.split(" - Lovdata")[0].strip() or text
    return "Ukjent lov"


def _paragraph_blocks(section_header: Tag) -> list[str]:
    """Collect ledd/avsnitt text following a paragraf header until the next header."""
    blocks: list[str] = []

    def append_unique(text: str) -> None:
        if text and text not in blocks:
            blocks.append(text)

    for sibling in section_header.next_siblings:
        if isinstance(sibling, NavigableString):
            continue
        if not isinstance(sibling, Tag):
            continue
        if sibling.name in {"h1", "h2", "h3"}:
            break

        # Prefer explicit nested ledd/avsnitt nodes over the parent container text.
        nested = sibling.find_all(class_=re.compile(r"\b(avsnitt|ledd)\b"))
        if nested:
            for child in nested:
                append_unique(_text_of(child))
            continue

        classes = " ".join(sibling.get("class", []))
        if "avsnitt" in classes or "ledd" in classes:
            append_unique(_text_of(sibling))
            continue
        if sibling.name in {"p", "li"}:
            append_unique(_text_of(sibling))
            continue
        if "paragraf" in classes:
            for child in sibling.find_all(["p", "li"]):
                append_unique(_text_of(child))
            if not any(True for _ in sibling.find_all(["p", "li"])):
                append_unique(_text_of(sibling))

    if not blocks:
        parent = section_header.parent
        if parent:
            capturing = False
            for child in parent.children:
                if child is section_header:
                    capturing = True
                    continue
                if not capturing or not isinstance(child, Tag):
                    continue
                if child.name in {"h2", "h3"}:
                    break
                nested = child.find_all(class_=re.compile(r"\b(avsnitt|ledd)\b"))
                if nested:
                    for item in nested:
                        append_unique(_text_of(item))
                else:
                    text = _text_of(child)
                    if text and text != _text_of(section_header):
                        append_unique(text)
    return blocks


def _extract_conditions(parent_id: str, texts: Iterable[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    ordinal = 0
    for text in texts:
        if not CONDITION_TRIGGER_RE.search(text):
            continue
        ordinal += 1
        trigger_match = CONDITION_TRIGGER_RE.search(text)
        condition_id = f"condition:{parent_id}:{ordinal}"
        nodes.append(
            {
                "id": condition_id,
                "type": "condition",
                "parent_id": parent_id,
                "text": text,
                "trigger": trigger_match.group(1).lower() if trigger_match else None,
            }
        )
        edges.append(
            {
                "id": f"edge:CONTAINS:{parent_id}:{condition_id}:{ordinal}",
                "type": "CONTAINS",
                "from": parent_id,
                "to": condition_id,
                "evidence": "conditional phrasing",
            }
        )
    return nodes, edges


def _extract_references(
    source_id: str,
    texts: Iterable[str],
    anchors: Iterable[Tag],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen: set[str] = set()
    ordinal = 0

    def add_reference(citation: str, href: str | None = None, target_section: str | None = None) -> None:
        nonlocal ordinal
        citation_norm = _norm_space(citation)
        if not citation_norm:
            return
        key = citation_norm.lower()
        if key in seen:
            return
        seen.add(key)
        ordinal += 1
        ref_id = f"reference:{_slug(citation_norm)}"
        # Keep IDs unique if slug collides
        if any(node["id"] == ref_id for node in nodes):
            ref_id = f"{ref_id}-{ordinal}"
        node = {
            "id": ref_id,
            "type": "reference",
            "citation": citation_norm,
            "href": href,
            "target_section": target_section,
            "resolved": False,
        }
        nodes.append(node)
        edges.append(
            {
                "id": f"edge:HENVISER_TIL:{source_id}:{ref_id}:{ordinal}",
                "type": "HENVISER_TIL",
                "from": source_id,
                "to": ref_id,
                "evidence": href or "textual citation",
            }
        )

    for anchor in anchors:
        href = anchor.get("href")
        label = _text_of(anchor)
        if not label and not href:
            continue
        section = None
        section_match = re.search(r"§\s*([0-9]+(?:-[0-9]+)?(?:\s*[a-zA-Z])?)", label)
        if section_match:
            section = section_match.group(1).replace(" ", "")
        add_reference(label or href, href=href, target_section=section)

    for text in texts:
        for match in CITATION_RE.finditer(text):
            label = _norm_space(match.group("label"))
            # Skip self-evident generic words without "lov"
            if label.lower() in {"dersom", "når", "hvis"}:
                continue
            section = match.group("section")
            citation = label if not section else f"{label} § {section.replace(' ', '')}"
            add_reference(citation, target_section=section.replace(" ", "") if section else None)

    return nodes, edges


def parse_law_html(
    html: str,
    *,
    source: str = "inline",
    validate: bool = True,
) -> dict[str, Any]:
    """Parse Lovdata-like HTML into a law graph document."""
    soup = BeautifulSoup(html, "lxml")
    title = _detect_title(soup)
    lov_id = _detect_lov_id(soup, source_hint=source)
    law_node_id = f"law:{lov_id}"

    nodes: list[dict[str, Any]] = [
        {
            "id": law_node_id,
            "type": "law",
            "title": title,
            "lov_id": lov_id,
            "source_path": source,
        }
    ]
    edges: list[dict[str, Any]] = []

    current_chapter_id: str | None = None
    chapter_count = 0
    section_count = 0

    # Prefer document content region when present
    root: Tag = soup.find(class_=re.compile(r"main-content|dokument")) or soup

    for header in root.find_all(["h2", "h3"]):
        text = _text_of(header)
        if not text:
            continue

        if header.name == "h2":
            chapter_match = CHAPTER_RE.match(text)
            if not chapter_match:
                continue
            chapter_count += 1
            number, chapter_title = chapter_match.groups()
            current_chapter_id = f"chapter:{lov_id}:{number}"
            nodes.append(
                {
                    "id": current_chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": number,
                    "title": _norm_space(chapter_title),
                    "source_anchor": header.get("id"),
                }
            )
            edges.append(
                {
                    "id": f"edge:CONTAINS:{law_node_id}:{current_chapter_id}:{chapter_count}",
                    "type": "CONTAINS",
                    "from": law_node_id,
                    "to": current_chapter_id,
                }
            )
            continue

        # h3 section
        section_match = SECTION_RE.match(text.replace("§ ", "§ "))
        if not section_match:
            # Lovdata sometimes omits space after the period in titles already normalized
            section_match = SECTION_RE.match(text)
        if not section_match:
            # Tolerate missing space after § number period already handled; try looser
            loose = re.match(r"^\s*§\s*([0-9]+(?:-[0-9]+)?(?:\s*[a-zA-Z])?)\.?\s*(.+?)\s*$", text)
            if not loose:
                continue
            number, section_title = loose.groups()
        else:
            number, section_title = section_match.groups()

        number = number.replace(" ", "")
        section_count += 1
        if current_chapter_id is None:
            # Synthetic chapter if document has sections without chapter headers
            current_chapter_id = f"chapter:{lov_id}:0"
            nodes.append(
                {
                    "id": current_chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": "0",
                    "title": "Uten kapittel",
                }
            )
            edges.append(
                {
                    "id": f"edge:CONTAINS:{law_node_id}:{current_chapter_id}:0",
                    "type": "CONTAINS",
                    "from": law_node_id,
                    "to": current_chapter_id,
                }
            )

        section_id = f"section:{lov_id}:{number}"
        status = "repealed" if re.search(r"\(Opphevet\)", section_title, re.I) else "in_force"
        nodes.append(
            {
                "id": section_id,
                "type": "section",
                "law_id": law_node_id,
                "chapter_id": current_chapter_id,
                "number": number,
                "title": _norm_space(section_title),
                "status": status,
                "source_anchor": header.get("id"),
            }
        )
        edges.append(
            {
                "id": f"edge:CONTAINS:{current_chapter_id}:{section_id}:{section_count}",
                "type": "CONTAINS",
                "from": current_chapter_id,
                "to": section_id,
            }
        )

        if status == "repealed":
            edges.append(
                {
                    "id": f"edge:OPPHEVER:{law_node_id}:{section_id}:1",
                    "type": "OPPHEVER",
                    "from": law_node_id,
                    "to": section_id,
                    "evidence": "marked (Opphevet)",
                }
            )

        blocks = _paragraph_blocks(header)
        for ordinal, block in enumerate(blocks, start=1):
            paragraph_id = f"paragraph:{section_id}:{ordinal}"
            nodes.append(
                {
                    "id": paragraph_id,
                    "type": "paragraph",
                    "section_id": section_id,
                    "ordinal": ordinal,
                    "text": block,
                    "kind": "ledd",
                }
            )
            edges.append(
                {
                    "id": f"edge:CONTAINS:{section_id}:{paragraph_id}:{ordinal}",
                    "type": "CONTAINS",
                    "from": section_id,
                    "to": paragraph_id,
                }
            )

        condition_nodes, condition_edges = _extract_conditions(section_id, blocks)
        nodes.extend(condition_nodes)
        edges.extend(condition_edges)

        # Anchors inside the section body (until next header)
        section_anchors: list[Tag] = []
        for sibling in header.next_siblings:
            if isinstance(sibling, Tag) and sibling.name in {"h2", "h3"}:
                break
            if isinstance(sibling, Tag):
                section_anchors.extend(sibling.find_all("a", href=True))

        ref_nodes, ref_edges = _extract_references(section_id, blocks, section_anchors)
        nodes.extend(ref_nodes)
        edges.extend(ref_edges)

    graph = {
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "source": source,
            "agent": AGENT_NAME,
            "input_sha256": _stable_hash(html),
            "law_id": lov_id,
            "title": title,
        },
        "nodes": nodes,
        "edges": edges,
    }

    if validate:
        assert_valid(graph, load_schema())
    return graph


def _read_tar_member(path: Path, member: str | None) -> tuple[str, str]:
    with tarfile.open(path, "r:bz2") as archive:
        members = [m for m in archive.getmembers() if m.isfile() and m.name.lower().endswith((".html", ".htm", ".xhtml", ".xml"))]
        if not members:
            raise FileNotFoundError(f"no HTML/XML members in {path}")
        chosen = None
        if member:
            for item in members:
                if item.name == member or item.name.endswith(member):
                    chosen = item
                    break
            if chosen is None:
                raise FileNotFoundError(f"member not found in archive: {member}")
        else:
            chosen = sorted(members, key=lambda m: m.name)[0]
        extracted = archive.extractfile(chosen)
        if extracted is None:
            raise FileNotFoundError(f"unable to read member: {chosen.name}")
        data = extracted.read().decode("utf-8")
        return data, f"{path}#{chosen.name}"


def parse_path(path: str | Path, *, member: str | None = None, validate: bool = True) -> dict[str, Any]:
    """Parse a local HTML file or Lovdata .tar.bz2 pack member."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(file_path)
    if file_path.suffixes[-2:] == [".tar", ".bz2"] or file_path.name.endswith(".tar.bz2"):
        html, source = _read_tar_member(file_path, member)
        return parse_law_html(html, source=source, validate=validate)
    html = file_path.read_text(encoding="utf-8")
    return parse_law_html(html, source=str(file_path), validate=validate)
