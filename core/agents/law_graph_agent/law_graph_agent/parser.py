"""Parse Lovdata NLOD XML/HTML into a structural law graph."""

from __future__ import annotations

import hashlib
import re
import tarfile
from html import unescape
from pathlib import Path
from typing import Any, Iterable

from bs4 import BeautifulSoup, NavigableString, Tag

from .errors import InputError
from .validate import assert_valid, load_schema

AGENT_NAME = "law_graph_agent"
SCHEMA_VERSION = "1.0.0"

CHAPTER_RE = re.compile(
    r"^\s*Kapittel\s+(\d+[a-zA-Z]?)\.\s*(.+?)\s*$",
    re.UNICODE,
)
# Letter suffix only if attached (3-2a) or a standalone single-letter token (3-2 a).
SECTION_NUM_RE = re.compile(
    r"§\s*(?P<base>\d+(?:-\d+)?)(?P<attached>[A-Za-z])?(?:\s+(?P<token>[A-Za-z])\b)?",
    re.UNICODE,
)
SECTION_HEADER_RE = re.compile(
    r"^\s*§\s*(?P<base>\d+(?:-\d+)?)(?P<attached>[A-Za-z])?"
    r"(?:\s+(?P<token>[A-Za-z])\b)?"
    r"\s*\.?\s*(?P<title>.*)$",
    re.UNICODE,
)
LOV_ID_RE = re.compile(
    r"(?:/eli/lov/|lov/)(\d{4})/(\d{1,2})/(\d{1,2})(?:/(\d+))?",
    re.IGNORECASE,
)
LOV_ID_META_RE = re.compile(
    r"LOV-(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?",
    re.IGNORECASE,
)
LOV_HREF_RE = re.compile(
    r"(?:lov|forskrift)/(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?",
    re.IGNORECASE,
)
ART_NUM_RE = re.compile(
    r"(?:(?:Art\.?|Artikkel)\s*(?P<num>\d+[a-zA-Z]?)"
    r"|(?P<num2>\d+[a-zA-Z]?)\s*Art\.?\b)",
    re.IGNORECASE | re.UNICODE,
)

# Named statutes and generic "loven/forskriften" citations with optional § targets.
NAMED_LAW_RE = re.compile(
    r"(?P<label>"
    r"lov\s+om\s+[^,.;(]+?|"
    r"forskrift\s+om\s+[^,.;(]+?|"
    r"[A-Za-zÆØÅæøå][A-Za-zÆØÅæøå\-]*(?:loven|forskriften)"
    r")"
    r"(?:\s*§+\s*(?P<section>\d+(?:-\d+)?(?:[A-Za-z]|\s+[A-Za-z]\b)?))?",
    re.IGNORECASE | re.UNICODE,
)
BARE_SECTION_RE = re.compile(
    r"(?<![A-Za-zÆØÅæøå/])§{1,2}\s*"
    r"(?P<first>\d+(?:-\d+)?(?:[A-Za-z]|\s+[A-Za-z]\b)?)"
    r"(?:\s*(?:,|og)\s*§?\s*"
    r"(?P<next>\d+(?:-\d+)?(?:[A-Za-z]|\s+[A-Za-z]\b)?))*",
    re.UNICODE,
)
KAPITTEL_REF_RE = re.compile(
    r"\bkapittel\s+(?P<num>\d+[a-zA-Z]?)\b",
    re.IGNORECASE | re.UNICODE,
)
HJEMMEL_RE = re.compile(
    r"\bhjemmel\s+i\b\s*(?P<body>§+|kapittel\s+\d+[a-zA-Z]?|[^\s,.;][^,.;]{0,80})",
    re.IGNORECASE | re.UNICODE,
)
OPPHEVER_RE = re.compile(
    r"\boppheves\b\s+(?P<body>.+?)(?:\.|;|$)",
    re.IGNORECASE | re.UNICODE,
)
OPPHEVET_VED_RE = re.compile(
    r"\bopphevet\s+ved\s+(?P<body>lov\s+[^.(;]+|forskrift\s+[^.(;]+)",
    re.IGNORECASE | re.UNICODE,
)
CONDITION_TRIGGER_RE = re.compile(
    r"(?:^|[;:.]\s*)(?P<trigger>dersom|hvis|med mindre|forutsatt at|i den utstrekning)\b"
    r"|\b(?P<trigger2>vilkår for)\b",
    re.IGNORECASE | re.UNICODE,
)
WHITESPACE_RE = re.compile(r"\s+")

SKIP_CLASSES = {
    "changesToParent",
    "footnotereference",
    "footnote",
    "document-index",
    "document-index-item",
    "toc",
}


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
    # Drop footnotes / amendment notes from visible text when collecting body copy
    clone_parts: list[str] = []
    for descendant in node.descendants:
        if isinstance(descendant, NavigableString):
            parent = descendant.parent
            if isinstance(parent, Tag):
                classes = set(parent.get("class", []))
                if classes & SKIP_CLASSES or parent.name in {"sup"} and "footnotereference" in classes:
                    continue
                if parent.name == "article" and "changesToParent" in classes:
                    continue
            clone_parts.append(str(descendant))
    if clone_parts:
        return _norm_space("".join(clone_parts))
    return _norm_space(node.get_text(" ", strip=True))


def _stable_hash(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _normalize_section_number(base: str, attached: str | None, token: str | None) -> str:
    letter = attached or token or ""
    return f"{base}{letter}"


def _parse_section_number(text: str) -> str | None:
    match = SECTION_NUM_RE.search(text)
    if not match:
        return None
    return _normalize_section_number(
        match.group("base"),
        match.group("attached"),
        match.group("token"),
    )


def _parse_article_number(text: str) -> str | None:
    match = ART_NUM_RE.search(text)
    if not match:
        return None
    num = match.group("num") or match.group("num2")
    return f"art-{num}" if num else None


def _parse_section_header(text: str) -> tuple[str, str] | None:
    match = SECTION_HEADER_RE.match(_norm_space(text))
    if not match:
        return None
    number = _normalize_section_number(
        match.group("base"),
        match.group("attached"),
        match.group("token"),
    )
    title = _norm_space(match.group("title") or "")
    title = title.lstrip(". ").strip()
    return number, title


def _has_class(tag: Tag, name: str) -> bool:
    classes = tag.get("class") or []
    if isinstance(classes, str):
        return name in classes.split()
    return name in classes


def _is_skipped(tag: Tag) -> bool:
    classes = set(tag.get("class") or [])
    if classes & SKIP_CLASSES:
        return True
    if tag.name in {"nav"} and any("index" in c or "toc" in c for c in classes):
        return True
    return False


class GraphBuilder:
    """Accumulate nodes/edges with globally unique IDs."""

    def __init__(self) -> None:
        self.nodes: list[dict[str, Any]] = []
        self.edges: list[dict[str, Any]] = []
        self._node_ids: set[str] = set()
        self._edge_ids: set[str] = set()
        self._ref_keys: dict[str, str] = {}
        self._edge_ordinal = 0

    def add_node(self, node: dict[str, Any]) -> str:
        node_id = str(node["id"])
        if node_id in self._node_ids:
            return node_id
        self._node_ids.add(node_id)
        self.nodes.append(node)
        return node_id

    def add_edge(
        self,
        edge_type: str,
        from_id: str,
        to_id: str,
        *,
        evidence: str | None = None,
    ) -> str | None:
        if from_id not in self._node_ids or to_id not in self._node_ids:
            return None
        self._edge_ordinal += 1
        edge_id = f"edge:{edge_type}:{from_id}:{to_id}:{self._edge_ordinal}"
        if edge_id in self._edge_ids:
            return edge_id
        self._edge_ids.add(edge_id)
        edge: dict[str, Any] = {
            "id": edge_id,
            "type": edge_type,
            "from": from_id,
            "to": to_id,
        }
        if evidence:
            edge["evidence"] = evidence
        self.edges.append(edge)
        return edge_id

    def get_or_create_reference(
        self,
        citation: str,
        *,
        href: str | None = None,
        target_section: str | None = None,
        target_law: str | None = None,
    ) -> str | None:
        citation_norm = _norm_space(citation)
        if not citation_norm:
            return None
        key = citation_norm.lower()
        if key in self._ref_keys:
            ref_id = self._ref_keys[key]
            # Enrich existing node if useful
            for node in self.nodes:
                if node["id"] == ref_id:
                    if href and not node.get("href"):
                        node["href"] = href
                    if target_section and not node.get("target_section"):
                        node["target_section"] = target_section
                    if target_law and not node.get("target_law"):
                        node["target_law"] = target_law
                    break
            return ref_id
        ref_id = f"reference:{_slug(citation_norm)}"
        # Global uniqueness if slug collides on different citations
        if ref_id in self._node_ids:
            ref_id = f"{ref_id}-{len(self._ref_keys)+1}"
        self._ref_keys[key] = ref_id
        self.add_node(
            {
                "id": ref_id,
                "type": "reference",
                "citation": citation_norm,
                "href": href,
                "target_section": target_section,
                "target_law": target_law,
                "resolved": False,
            }
        )
        return ref_id


def _format_lov_id(y: str, m: str, d: str, n: str | None) -> str:
    return f"{int(y):04d}-{int(m):02d}-{int(d):02d}-{int(n or 0)}"


def _detect_lov_id(soup: BeautifulSoup, source_hint: str | None = None) -> str:
    legacy = soup.select_one("dd.legacyID")
    if legacy:
        meta = LOV_ID_META_RE.search(_text_of(legacy))
        if meta:
            return _format_lov_id(*meta.groups())
    refid = soup.select_one("dd.refid")
    if refid:
        match = LOV_ID_RE.search(_text_of(refid)) or LOV_HREF_RE.search(_text_of(refid))
        if match:
            return _format_lov_id(*match.groups())
    for anchor in soup.find_all("a", href=True):
        match = LOV_ID_RE.search(anchor["href"]) or LOV_HREF_RE.search(anchor["href"])
        if match:
            return _format_lov_id(*match.groups())
    blob = soup.get_text(" ", strip=True)
    meta = LOV_ID_META_RE.search(blob)
    if meta:
        return _format_lov_id(*meta.groups())
    if source_hint:
        # nl-20110624-030 → 2011-06-24-30
        nl = re.search(r"nl-(\d{4})(\d{2})(\d{2})-(\d+)", source_hint)
        if nl:
            return _format_lov_id(*nl.groups())
        path_match = re.search(r"(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?", source_hint)
        if path_match:
            return _format_lov_id(*path_match.groups())
    return "unknown-law"


def _detect_title(soup: BeautifulSoup) -> str:
    dd_title = soup.select_one("dd.title")
    if dd_title and _text_of(dd_title):
        return _text_of(dd_title)
    for h1 in soup.find_all("h1"):
        text = _text_of(h1)
        if text and "meny" not in text.lower() and "verktøy" not in text.lower():
            return text
    title = soup.find("title")
    if title:
        text = _text_of(title)
        return text.split(" - Lovdata")[0].strip() or text
    return "Ukjent lov"


def _detect_short_title(soup: BeautifulSoup) -> str | None:
    dd = soup.select_one("dd.titleShort")
    return _text_of(dd) or None


def _chapter_context(article: Tag, lov_id: str) -> tuple[str, str, str]:
    """Return (chapter_id_number, chapter_title, chapter_node_id_suffix)."""
    for parent in article.parents:
        if not isinstance(parent, Tag) or parent.name != "section":
            continue
        heading = parent.find(re.compile(r"^h[1-6]$"))
        if not heading:
            continue
        text = _text_of(heading)
        match = CHAPTER_RE.match(text)
        if match:
            number, title = match.groups()
            return number, _norm_space(title), number
        data_name = parent.get("data-name") or ""
        if data_name.startswith("kap"):
            number = data_name.replace("kap", "")
            return number, text or f"Kapittel {number}", number
    return "0", "Uten kapittel", "0"


def _direct_legal_paragraphs(article: Tag) -> list[tuple[str, str, str | None]]:
    """Return (text, kind, list_label) for ledd and list punkter, excluding notes."""
    blocks: list[tuple[str, str, str | None]] = []
    for child in article.children:
        if not isinstance(child, Tag):
            continue
        if _is_skipped(child):
            continue
        if child.name == "article" and _has_class(child, "legalP"):
            text = _text_of(child)
            if text:
                blocks.append((text, "ledd", None))
            # Include numbered/lettered list items under this ledd
            for li in child.find_all("li", recursive=True):
                label = li.get("data-name") or li.get("value")
                list_article = li.find("article", class_="listArticle")
                target = list_article or li
                # Prefer the listArticle's legalP text
                legal_p = None
                if isinstance(target, Tag):
                    legal_p = target.find("article", class_="legalP")
                text = _text_of(legal_p or target)
                if text:
                    blocks.append((text, "punkt", str(label) if label is not None else None))
        elif child.name == "article" and _has_class(child, "changesToParent"):
            continue
        elif child.name in {"ol", "ul"}:
            for li in child.find_all("li", recursive=False):
                label = li.get("data-name") or li.get("value")
                text = _text_of(li)
                if text:
                    blocks.append((text, "punkt", str(label) if label is not None else None))
    return blocks


def _extract_conditions(builder: GraphBuilder, parent_id: str, texts: Iterable[str]) -> None:
    ordinal = 0
    for text in texts:
        match = CONDITION_TRIGGER_RE.search(text)
        if not match:
            continue
        ordinal += 1
        trigger = (match.group("trigger") or match.group("trigger2") or "").lower()
        condition_id = f"condition:{parent_id}:{ordinal}"
        builder.add_node(
            {
                "id": condition_id,
                "type": "condition",
                "parent_id": parent_id,
                "text": text,
                "trigger": trigger or None,
            }
        )
        builder.add_edge("CONTAINS", parent_id, condition_id, evidence="conditional phrasing")


def _href_law_id(href: str | None) -> str | None:
    if not href:
        return None
    match = LOV_HREF_RE.search(href) or LOV_ID_RE.search(href)
    if not match:
        return None
    return _format_lov_id(*match.groups())


def _extract_structure_refs(
    builder: GraphBuilder,
    source_id: str,
    texts: Iterable[str],
    anchors: Iterable[Tag],
    *,
    law_node_id: str,
) -> None:
    def link_ref(
        citation: str,
        edge_type: str,
        *,
        href: str | None = None,
        target_section: str | None = None,
        evidence: str,
    ) -> None:
        target_law = _href_law_id(href)
        to_id = None
        lov_id = None
        for node in builder.nodes:
            if node["type"] == "law":
                lov_id = node.get("lov_id")
                break
        if target_section and lov_id:
            internal = f"section:{lov_id}:{target_section.replace(' ', '')}"
            if internal in builder._node_ids:
                to_id = internal
        if to_id is None:
            to_id = builder.get_or_create_reference(
                citation,
                href=href,
                target_section=target_section.replace(" ", "") if target_section else None,
                target_law=target_law,
            )
        if to_id:
            builder.add_edge(edge_type, source_id, to_id, evidence=evidence)

    for anchor in anchors:
        if not isinstance(anchor, Tag):
            continue
        # Skip anchors inside skipped regions
        skip = False
        for parent in anchor.parents:
            if isinstance(parent, Tag) and _is_skipped(parent):
                skip = True
                break
        if skip:
            continue
        href = anchor.get("href")
        label = _text_of(anchor)
        if not label and not href:
            continue
        section = _parse_section_number(label) if "§" in label else None
        citation = label or href
        link_ref(
            citation,
            "HENVISER_TIL",
            href=href,
            target_section=section,
            evidence=href or "anchor citation",
        )

    for text in texts:
        # hjemmel i … → HJEMLER
        for match in HJEMMEL_RE.finditer(text):
            body = _norm_space(match.group("body"))
            section = _parse_section_number(body)
            citation = body if body.startswith("§") or body.lower().startswith("kapittel") else f"hjemmel i {body}"
            link_ref(
                citation if not section else f"§ {section}",
                "HJEMLER",
                target_section=section,
                evidence="hjemmel i",
            )

        # oppheves … → OPPHEVER from current law/section to referenced instrument
        for match in OPPHEVER_RE.finditer(text):
            body = _norm_space(match.group("body"))
            if not body:
                continue
            ref_id = builder.get_or_create_reference(body)
            if ref_id:
                builder.add_edge("OPPHEVER", source_id, ref_id, evidence="oppheves")

        for match in OPPHEVET_VED_RE.finditer(text):
            body = _norm_space(match.group("body"))
            ref_id = builder.get_or_create_reference(body)
            # Repealing instrument OPPHEVER this source — edge must start from law/section.
            # Represent as HENVISER_TIL to the repealing act; OPPHEVER only when we speak as repealer.
            if ref_id:
                builder.add_edge("HENVISER_TIL", source_id, ref_id, evidence="opphevet ved")

        # Named laws / forskrifter
        for match in NAMED_LAW_RE.finditer(text):
            label = _norm_space(match.group("label"))
            if label.lower() in {"dersom", "når", "hvis"}:
                continue
            raw_section = match.group("section")
            section = _parse_section_number(f"§ {raw_section}") if raw_section else None
            citation = label if not section else f"{label} § {section}"
            link_ref(citation, "HENVISER_TIL", target_section=section, evidence="named citation")

        # Bare § / §§ lists (including "§§ 3 og 4")
        for match in BARE_SECTION_RE.finditer(text):
            first = _parse_section_number(f"§ {match.group('first')}")
            if first:
                link_ref(f"§ {first}", "HENVISER_TIL", target_section=first, evidence="bare section citation")
            # Additional numbers in the same §§ clause
            for extra in re.finditer(
                r"(?:,|og)\s*§?\s*(\d+(?:-\d+)?(?:[A-Za-z]|\s+[A-Za-z]\b)?)",
                match.group(0),
            ):
                num = _parse_section_number(f"§ {extra.group(1)}")
                if num:
                    link_ref(f"§ {num}", "HENVISER_TIL", target_section=num, evidence="bare section citation")

        for match in KAPITTEL_REF_RE.finditer(text):
            num = match.group("num")
            link_ref(f"kapittel {num}", "HENVISER_TIL", evidence="kapittel citation")


def _ingest_changes_to_parent(builder: GraphBuilder, source_id: str, article: Tag) -> None:
    """Record amending citations from Lovdata notes without treating them as ledd.

    Vedlegg A ENDRER points amending instrument → amended text. These notes say
    'Endret ved lov X' (amended *by* X), so we keep them as HENVISER_TIL only.
    ENDRER is emitted from metadata when *this* law changes other documents.
    """
    for note in article.find_all("article", class_="changesToParent"):
        for anchor in note.find_all("a", href=True):
            href = anchor.get("href")
            label = _text_of(anchor) or href
            ref_id = builder.get_or_create_reference(label, href=href, target_law=_href_law_id(href))
            if ref_id:
                builder.add_edge(
                    "HENVISER_TIL",
                    source_id,
                    ref_id,
                    evidence="changesToParent citation",
                )


def _ingest_metadata_edges(builder: GraphBuilder, soup: BeautifulSoup, law_node_id: str) -> None:
    changes = soup.select_one("dd.changesToDocuments")
    if changes:
        for anchor in changes.find_all("a", href=True):
            href = anchor.get("href")
            label = _text_of(anchor) or href
            ref_id = builder.get_or_create_reference(label, href=href, target_law=_href_law_id(href))
            if ref_id:
                builder.add_edge("ENDRER", law_node_id, ref_id, evidence="metadata changesToDocuments")
    misc = soup.select_one("dd.miscInformation")
    if misc:
        text = _text_of(misc)
        if re.search(r"tidligere\s+lover|opphev", text, re.I):
            for anchor in misc.find_all("a", href=True):
                href = anchor.get("href")
                label = _text_of(anchor) or href
                ref_id = builder.get_or_create_reference(label, href=href, target_law=_href_law_id(href))
                if ref_id:
                    builder.add_edge("OPPHEVER", law_node_id, ref_id, evidence="metadata miscInformation")


def _parse_nlod(soup: BeautifulSoup, *, source: str, builder: GraphBuilder, law_node_id: str, lov_id: str) -> bool:
    main = soup.find("main", class_="documentBody")
    articles = soup.select("main.documentBody article.legalArticle") or soup.select("article.legalArticle")
    if main is None and not articles:
        return False

    chapters_seen: set[str] = set()

    for article in articles:
        if not isinstance(article, Tag):
            continue
        value = article.select_one(".legalArticleValue")
        title_el = article.select_one(".legalArticleTitle")
        data_name = article.get("data-name") or ""
        header_text = _text_of(article.select_one(".legalArticleHeader")) or _text_of(value)
        number = None
        if data_name.startswith("§"):
            number = _parse_section_number(data_name.replace("§", "§ "))
            if number is None:
                number = data_name.lstrip("§").strip()
        elif data_name:
            number = _parse_article_number(data_name)
            if number is None and "/" in data_name:
                # Historical addresses like b1/k21/a15
                number = data_name.replace("/", "-")
            elif number is None and re.fullmatch(r"\d+[a-zA-Z]?", data_name.strip()):
                number = data_name.strip()
        value_text = _text_of(value) if value is not None else ""
        if number is None and value_text:
            number = _parse_section_number(value_text) or _parse_article_number(value_text)
        if number is None and header_text:
            parsed = _parse_section_header(header_text)
            number = parsed[0] if parsed else None
            if number is None:
                number = _parse_article_number(header_text)
        if not number:
            continue

        title = _text_of(title_el) if title_el else ""
        if not title and header_text:
            parsed = _parse_section_header(header_text)
            title = parsed[1] if parsed else ""
        title = title.lstrip(". ").strip()
        # Older NLOD acts often omit legalArticleTitle; keep a non-empty structural label.
        if not title:
            title = f"§ {number}"

        chap_num, chap_title, _ = _chapter_context(article, lov_id)
        chapter_id = f"chapter:{lov_id}:{chap_num}"
        if chapter_id not in chapters_seen:
            chapters_seen.add(chapter_id)
            builder.add_node(
                {
                    "id": chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": chap_num,
                    "title": chap_title,
                }
            )
            builder.add_edge("CONTAINS", law_node_id, chapter_id)

        section_id = f"section:{lov_id}:{number}"
        status = "repealed" if re.search(r"\(Opphevet\)", title, re.I) else "in_force"
        builder.add_node(
            {
                "id": section_id,
                "type": "section",
                "law_id": law_node_id,
                "chapter_id": chapter_id,
                "number": number,
                "title": title,
                "status": status,
                "source_anchor": article.get("id"),
            }
        )
        builder.add_edge("CONTAINS", chapter_id, section_id)

        blocks = _direct_legal_paragraphs(article)
        block_texts = [b[0] for b in blocks]
        for ordinal, (text, kind, label) in enumerate(blocks, start=1):
            paragraph_id = f"paragraph:{section_id}:{ordinal}"
            node = {
                "id": paragraph_id,
                "type": "paragraph",
                "section_id": section_id,
                "ordinal": ordinal,
                "text": text,
                "kind": kind if not label else f"{kind}:{label}",
            }
            builder.add_node(node)
            builder.add_edge("CONTAINS", section_id, paragraph_id)

        _extract_conditions(builder, section_id, block_texts)

        anchors = [
            a
            for a in article.find_all("a", href=True)
            if not any(isinstance(p, Tag) and _is_skipped(p) for p in a.parents)
        ]
        _extract_structure_refs(
            builder,
            section_id,
            block_texts,
            anchors,
            law_node_id=law_node_id,
        )
        _ingest_changes_to_parent(builder, section_id, article)

    # Endringslover often have roman-numeral <section> blocks with legalP but no legalArticle.
    root = main or soup
    for section in root.find_all("section"):
        if not isinstance(section, Tag):
            continue
        if section.find("article", class_="legalArticle"):
            continue
        heading = section.find(re.compile(r"^h[1-6]$"))
        heading_text = _text_of(heading) if heading else (section.get("data-name") or "del")
        if not heading_text:
            continue
        chap_match = CHAPTER_RE.match(heading_text)
        if chap_match:
            chap_num, chap_title = chap_match.groups()
        else:
            chap_num = (section.get("data-name") or heading_text).replace(" ", "-")[:32]
            chap_title = heading_text
        chapter_id = f"chapter:{lov_id}:{chap_num}"
        if chapter_id not in chapters_seen:
            chapters_seen.add(chapter_id)
            builder.add_node(
                {
                    "id": chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": str(chap_num),
                    "title": _norm_space(chap_title),
                }
            )
            builder.add_edge("CONTAINS", law_node_id, chapter_id)

        section_number = str(chap_num)
        section_id = f"section:{lov_id}:{section_number}"
        if section_id in builder._node_ids:
            section_id = f"section:{lov_id}:{section_number}-block"
        builder.add_node(
            {
                "id": section_id,
                "type": "section",
                "law_id": law_node_id,
                "chapter_id": chapter_id,
                "number": section_number,
                "title": _norm_space(heading_text),
                "status": "in_force",
                "source_anchor": section.get("id"),
            }
        )
        builder.add_edge("CONTAINS", chapter_id, section_id)

        blocks: list[str] = []
        for child in section.children:
            if not isinstance(child, Tag):
                continue
            if _is_skipped(child):
                continue
            if child.name == "article" and (
                _has_class(child, "legalP") or _has_class(child, "defaultP")
            ):
                text = _text_of(child)
                if text and text not in {"– – –", "- - -"}:
                    blocks.append(text)
        for ordinal, text in enumerate(blocks, start=1):
            paragraph_id = f"paragraph:{section_id}:{ordinal}"
            builder.add_node(
                {
                    "id": paragraph_id,
                    "type": "paragraph",
                    "section_id": section_id,
                    "ordinal": ordinal,
                    "text": text,
                    "kind": "ledd",
                }
            )
            builder.add_edge("CONTAINS", section_id, paragraph_id)
        anchors = [
            a
            for a in section.find_all("a", href=True)
            if not any(isinstance(p, Tag) and _is_skipped(p) for p in a.parents)
        ]
        _extract_structure_refs(builder, section_id, blocks, anchors, law_node_id=law_node_id)

    return sum(1 for n in builder.nodes if n["type"] == "section") > 0


def _paragraph_blocks_legacy(section_header: Tag) -> list[str]:
    """Legacy synthetic-fixture paragraph collection."""
    blocks: list[str] = []

    def append_unique(text: str) -> None:
        if text and text not in blocks:
            blocks.append(text)

    for sibling in section_header.next_siblings:
        if isinstance(sibling, NavigableString) or not isinstance(sibling, Tag):
            continue
        if sibling.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            break
        if _is_skipped(sibling):
            continue
        nested = sibling.find_all(class_=re.compile(r"\b(avsnitt|ledd)\b"))
        if nested:
            for child in nested:
                if not any(isinstance(p, Tag) and _is_skipped(p) for p in child.parents):
                    append_unique(_text_of(child))
            continue
        classes = " ".join(sibling.get("class", []))
        if "avsnitt" in classes or "ledd" in classes or sibling.name in {"p", "li"}:
            append_unique(_text_of(sibling))
        elif "paragraf" in classes:
            for child in sibling.find_all(["p", "li"]):
                append_unique(_text_of(child))
    return blocks


def _parse_legacy(soup: BeautifulSoup, *, builder: GraphBuilder, law_node_id: str, lov_id: str) -> bool:
    root: Tag = soup.find(class_=re.compile(r"main-content|dokument")) or soup
    current_chapter_id: str | None = None
    found = False

    for header in root.find_all(re.compile(r"^h[1-6]$")):
        if not isinstance(header, Tag):
            continue
        if any(isinstance(p, Tag) and _is_skipped(p) for p in header.parents):
            continue
        text = _text_of(header)
        if not text:
            continue

        chapter_match = CHAPTER_RE.match(text)
        if chapter_match and header.name in {"h2", "h3"}:
            number, chapter_title = chapter_match.groups()
            current_chapter_id = f"chapter:{lov_id}:{number}"
            builder.add_node(
                {
                    "id": current_chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": number,
                    "title": _norm_space(chapter_title),
                    "source_anchor": header.get("id"),
                }
            )
            builder.add_edge("CONTAINS", law_node_id, current_chapter_id)
            continue

        parsed = _parse_section_header(text)
        if not parsed:
            continue
        if "paragrafHeader" not in (header.get("class") or []) and header.name not in {"h3", "h4", "h5"}:
            # Still accept § headers
            if not text.lstrip().startswith("§"):
                continue

        found = True
        number, section_title = parsed
        if current_chapter_id is None:
            current_chapter_id = f"chapter:{lov_id}:0"
            builder.add_node(
                {
                    "id": current_chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": "0",
                    "title": "Uten kapittel",
                }
            )
            builder.add_edge("CONTAINS", law_node_id, current_chapter_id)

        section_id = f"section:{lov_id}:{number}"
        status = "repealed" if re.search(r"\(Opphevet\)", section_title, re.I) else "in_force"
        builder.add_node(
            {
                "id": section_id,
                "type": "section",
                "law_id": law_node_id,
                "chapter_id": current_chapter_id,
                "number": number,
                "title": section_title,
                "status": status,
                "source_anchor": header.get("id"),
            }
        )
        builder.add_edge("CONTAINS", current_chapter_id, section_id)

        blocks = _paragraph_blocks_legacy(header)
        for ordinal, block in enumerate(blocks, start=1):
            paragraph_id = f"paragraph:{section_id}:{ordinal}"
            builder.add_node(
                {
                    "id": paragraph_id,
                    "type": "paragraph",
                    "section_id": section_id,
                    "ordinal": ordinal,
                    "text": block,
                    "kind": "ledd",
                }
            )
            builder.add_edge("CONTAINS", section_id, paragraph_id)

        _extract_conditions(builder, section_id, blocks)
        anchors: list[Tag] = []
        for sibling in header.next_siblings:
            if isinstance(sibling, Tag) and sibling.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                break
            if isinstance(sibling, Tag) and not _is_skipped(sibling):
                anchors.extend(sibling.find_all("a", href=True))
        _extract_structure_refs(builder, section_id, blocks, anchors, law_node_id=law_node_id)

    return found


def parse_law_html(
    html: str,
    *,
    source: str = "inline",
    validate: bool = True,
) -> dict[str, Any]:
    """Parse Lovdata NLOD XML/HTML (or synthetic fixture HTML) into a law graph."""
    if not html or not html.strip():
        raise InputError("empty input: expected Lovdata HTML/XML content")

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception as exc:  # pragma: no cover - lxml rarely raises here
        raise InputError(f"failed to parse HTML/XML: {exc}") from exc

    title = _detect_title(soup)
    lov_id = _detect_lov_id(soup, source_hint=source)
    law_node_id = f"law:{lov_id}"
    builder = GraphBuilder()
    law_node: dict[str, Any] = {
        "id": law_node_id,
        "type": "law",
        "title": title,
        "lov_id": lov_id,
        "source_path": source,
    }
    short = _detect_short_title(soup)
    if short:
        law_node["short_title"] = short
    builder.add_node(law_node)

    parsed = _parse_nlod(soup, source=source, builder=builder, law_node_id=law_node_id, lov_id=lov_id)
    if not parsed:
        parsed = _parse_legacy(soup, builder=builder, law_node_id=law_node_id, lov_id=lov_id)
    # parsed flags whether any sections were added; legacy may still add none.

    _ingest_metadata_edges(builder, soup, law_node_id)

    section_count = sum(1 for n in builder.nodes if n["type"] == "section")
    if section_count == 0:
        raise InputError(
            f"no sections extracted from {source!r}; "
            "expected NLOD article.legalArticle or legacy § headers"
        )

    graph = {
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "source": source,
            "agent": AGENT_NAME,
            "input_sha256": _stable_hash(html),
            "law_id": lov_id,
            "title": title,
        },
        "nodes": builder.nodes,
        "edges": builder.edges,
    }

    if validate:
        assert_valid(graph, load_schema())
    return graph


def _read_tar_member(path: Path, member: str | None, *, allow_first: bool = False) -> tuple[str, str]:
    try:
        archive = tarfile.open(path, "r:bz2")
    except tarfile.TarError as exc:
        raise InputError(f"invalid or unreadable tar.bz2 archive: {path}: {exc}") from exc

    with archive:
        members = [
            m
            for m in archive.getmembers()
            if m.isfile() and m.name.lower().endswith((".html", ".htm", ".xhtml", ".xml"))
        ]
        if not members:
            raise InputError(f"no HTML/XML members in {path}")
        chosen = None
        if member:
            for item in members:
                if item.name == member or item.name.endswith(member):
                    chosen = item
                    break
            if chosen is None:
                raise InputError(f"member not found in archive: {member}")
        else:
            if not allow_first:
                raise InputError(
                    f"{path} is a multi-file archive; pass --member "
                    f"(e.g. nl/nl-20110624-030.xml) or --first for debugging"
                )
            chosen = sorted(members, key=lambda m: m.name)[0]
        extracted = archive.extractfile(chosen)
        if extracted is None:
            raise InputError(f"unable to read member: {chosen.name}")
        raw = extracted.read()
        try:
            data = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise InputError(f"member {chosen.name} is not valid UTF-8: {exc}") from exc
        if not data.strip():
            raise InputError(f"member {chosen.name} is empty")
        return data, f"{path}#{chosen.name}"


def parse_path(
    path: str | Path,
    *,
    member: str | None = None,
    validate: bool = True,
    allow_first: bool = False,
) -> dict[str, Any]:
    """Parse a local HTML/XML file or Lovdata .tar.bz2 pack member."""
    file_path = Path(path)
    if not file_path.exists():
        raise InputError(f"path not found: {file_path}")
    if file_path.is_dir():
        raise InputError(f"expected a file, got directory: {file_path}")

    if file_path.suffixes[-2:] == [".tar", ".bz2"] or file_path.name.endswith(".tar.bz2"):
        html, source = _read_tar_member(file_path, member, allow_first=allow_first)
        return parse_law_html(html, source=source, validate=validate)

    try:
        html = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise InputError(f"file is not valid UTF-8: {file_path}: {exc}") from exc
    except OSError as exc:
        raise InputError(f"unable to read {file_path}: {exc}") from exc
    return parse_law_html(html, source=str(file_path), validate=validate)


def iter_pack_members(path: str | Path) -> Iterable[str]:
    """Yield HTML/XML member names from a Lovdata .tar.bz2 pack."""
    file_path = Path(path)
    try:
        with tarfile.open(file_path, "r:bz2") as archive:
            for member in archive.getmembers():
                if member.isfile() and member.name.lower().endswith((".html", ".htm", ".xhtml", ".xml")):
                    yield member.name
    except tarfile.TarError as exc:
        raise InputError(f"invalid or unreadable tar.bz2 archive: {file_path}: {exc}") from exc
