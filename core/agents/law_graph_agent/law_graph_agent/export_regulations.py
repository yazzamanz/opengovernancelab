"""Deterministic regulations export for Lag-1 consumers (issue #23).

Writes three artifacts (never committed; default under ``/tmp/nlod/regulations_export``):

* ``regulations.jsonl`` — forskrift nodes (``forskrift:{id}``, dokid, eli, titles, validity)
* ``based_on.jsonl`` — basedOn → HJEMLER edges with ``target_eli``, raw ``href``,
  ``section``, and ``resolution_status`` (never ``repealed`` unless a source says so)
* ``manifest.json`` — pack sha256s + ``license: NLOD 2.0``
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .packs import pack_date
from .parser import parse_law_html

LAWS_SHA256 = "2668bc57052d0b3a3799a8fa4e3a928b565f2772de777224056882670d5e147c"
FORSKRIFT_SHA256 = "621e94d79b1639212be345a2017e0df49a30473f731754dfc1325d8c277c20af"
LICENSE = "NLOD 2.0"

_HREF_RE = re.compile(
    r"(?:^|/)(lov|forskrift)/(\d{4}-\d{2}-\d{2}(?:-\d+)?)(?:/§([^/\s]+))?",
    re.IGNORECASE,
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _iter_xml(pack: Path) -> Iterable[tuple[str, str]]:
    with tarfile.open(pack, "r:bz2") as archive:
        for member in archive.getmembers():
            if member.isfile() and member.name.lower().endswith(".xml"):
                extracted = archive.extractfile(member)
                if extracted is None:
                    continue
                yield member.name, extracted.read().decode("utf-8", errors="replace")


def _normalize_lov_id(date_nr: str) -> str:
    parts = date_nr.split("-")
    if len(parts) == 3:
        return f"{parts[0]}-{parts[1]}-{parts[2]}-0"
    if len(parts) == 4:
        return f"{parts[0]}-{parts[1]}-{parts[2]}-{int(parts[3])}"
    return date_nr


def _eli_for_href(kind: str, lov_id: str) -> str | None:
    """The document's ELI by rule: ``…/eli/{lov|forskrift}/YYYY/MM/DD/NN``.

    The number is written with at least two digits, as Lovdata writes it (``/03``); a document with no number
    gets ``/0``. A section is never part of the ELI: it stands in ``section``.
    """
    parts = lov_id.split("-")
    if len(parts) < 3:
        return None
    y, m, d = parts[0], parts[1], parts[2]
    n = int(parts[3]) if len(parts) > 3 else 0
    segment = "forskrift" if kind == "forskrift" else "lov"
    return f"https://lovdata.no/eli/{segment}/{y}/{m}/{d}/{str(n).zfill(2) if n else '0'}"


_TRAILING_PUNCTUATION = ".,;:"


def _clean_section(section: str | None) -> str | None:
    """The section number without punctuation that only ends the sentence it stood in: ``4.`` is section 4."""
    if section is None:
        return None
    return section.rstrip(_TRAILING_PUNCTUATION) or None


def _parse_href(href: str) -> tuple[str | None, str | None, str | None]:
    match = _HREF_RE.search(href or "")
    if not match:
        return None, None, None
    kind = match.group(1).lower()
    lov_id = _normalize_lov_id(match.group(2))
    section = _clean_section(match.group(3))
    return kind, lov_id, section


def _build_indexes(laws_pack: Path, forskrift_pack: Path) -> tuple[dict[str, str], set[str], dict[str, str]]:
    """Return (doc_id_by_key, law_lov_ids, eli_by_doc_id) from both packs."""
    doc_id_by_key: dict[str, str] = {}
    law_lov_ids: set[str] = set()
    eli_by_doc_id: dict[str, str] = {}
    for pack, expect_type in ((laws_pack, "law"), (forskrift_pack, "forskrift")):
        for name, html in _iter_xml(pack):
            try:
                graph = parse_law_html(html, source=name, validate=False)
            except Exception:
                continue
            for node in graph["nodes"]:
                if node["type"] not in {"law", "forskrift"}:
                    continue
                lov_id = str(node.get("lov_id") or "")
                node_id = str(node["id"])
                if lov_id:
                    doc_id_by_key[f"{node['type']}:{lov_id}"] = node_id
                    if node["type"] == "law":
                        law_lov_ids.add(lov_id)
                        doc_id_by_key[lov_id] = node_id
                if node.get("eli"):
                    eli_by_doc_id[node_id] = str(node["eli"])
            # Only need document nodes for basedOn target resolution index.
            if expect_type == "law":
                continue
    return doc_id_by_key, law_lov_ids, eli_by_doc_id


SHARED_NUMBER = ""  # in the section index: more than one section of the law carries this number


def _section_index_from_laws(laws_pack: Path) -> dict[tuple[str, str], str]:
    index: dict[tuple[str, str], str] = {}
    for name, html in _iter_xml(laws_pack):
        try:
            graph = parse_law_html(html, source=name, validate=False)
        except Exception:
            continue
        doc = next((n for n in graph["nodes"] if n["type"] == "law"), None)
        if not doc:
            continue
        lov_id = str(doc.get("lov_id") or "")
        for node in graph["nodes"]:
            if node["type"] == "section" and node.get("number") and lov_id:
                key = (lov_id, str(node["number"]).lower())
                # Two sections of one law with the same number: the link cannot say which, so neither is picked.
                # The same section read twice (the Constitution is in the pack in bokmål and nynorsk) has one id.
                index[key] = SHARED_NUMBER if key in index and index[key] != str(node["id"]) else str(node["id"])
    return index


def classify_based_on(
    href: str,
    *,
    law_lov_ids: set[str],
    section_index: dict[tuple[str, str], str],
    doc_id_by_key: dict[str, str],
    eli_by_doc_id: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Structure-only resolution. Never emits ``repealed``.

    ``target_eli`` is the ELI of the document the href names: the one the pack states when the document is in a
    pack (``target_eli_source: pack``), otherwise built by rule (``rule``).
    """
    kind, lov_id, section = _parse_href(href)
    document = doc_id_by_key.get(f"{'forskrift' if kind == 'forskrift' else 'law'}:{lov_id}") if kind and lov_id else None
    stated = (eli_by_doc_id or {}).get(document) if document else None
    record: dict[str, Any] = {
        "href": href,
        "section": section,
        "target_law_id": lov_id,
        "target_kind": kind,
        "target_eli": stated or (_eli_for_href(kind, lov_id) if kind and lov_id else None),
        "target_eli_source": "pack" if stated else ("rule" if kind and lov_id else None),
        "resolved_node_id": None,
        "resolution_status": "unparsable",
    }
    if not kind or not lov_id:
        return record
    if kind == "forskrift":
        record["resolution_status"] = "forskrift_target"
        record["resolved_node_id"] = doc_id_by_key.get(f"forskrift:{lov_id}")
        if record["resolved_node_id"]:
            record["resolution_status"] = "resolved_forskrift"
        return record
    if lov_id not in law_lov_ids:
        record["resolution_status"] = "missing_from_packs"
        return record
    if section:
        resolved = section_index.get((lov_id, section.lower()))
        if resolved:
            record["resolved_node_id"] = resolved
            record["resolution_status"] = "resolved_section"
        elif resolved == SHARED_NUMBER:
            record["resolution_status"] = "section_number_shared"
        else:
            record["resolution_status"] = "missing_section"
        return record
    record["resolved_node_id"] = doc_id_by_key.get(f"law:{lov_id}") or doc_id_by_key.get(lov_id)
    record["resolution_status"] = "resolved_law" if record["resolved_node_id"] else "missing_from_packs"
    return record


def export_regulations(
    *,
    laws_pack: Path,
    forskrift_pack: Path,
    out_dir: Path,
    laws_sha256: str | None = None,
    forskrift_sha256: str | None = None,
) -> dict[str, Any]:
    laws_sha = laws_sha256 or _sha256_file(laws_pack)
    forskrift_sha = forskrift_sha256 or _sha256_file(forskrift_pack)
    doc_id_by_key, law_lov_ids, eli_by_doc_id = _build_indexes(laws_pack, forskrift_pack)
    section_index = _section_index_from_laws(laws_pack)

    out_dir.mkdir(parents=True, exist_ok=True)
    regs_path = out_dir / "regulations.jsonl"
    edges_path = out_dir / "based_on.jsonl"
    manifest_path = out_dir / "manifest.json"

    regulation_count = 0
    edge_count = 0
    with regs_path.open("w", encoding="utf-8") as regs_out, edges_path.open(
        "w", encoding="utf-8"
    ) as edges_out:
        for name, html in _iter_xml(forskrift_pack):
            graph = parse_law_html(html, source=name, validate=False)
            doc = next(n for n in graph["nodes"] if n["type"] == "forskrift")
            record = {
                "id": doc["id"],
                "type": "forskrift",
                "lov_id": doc.get("lov_id"),
                "dokid": doc.get("dokid"),
                "eli": doc.get("eli"),
                "title": doc.get("title"),
                "short_title": doc.get("short_title"),
                "valid_from": doc.get("valid_from"),
                "valid_to": doc.get("valid_to"),
                "date_in_force_raw": doc.get("date_in_force_raw"),
                "source_path": name,
            }
            regs_out.write(json.dumps(record, ensure_ascii=False) + "\n")
            regulation_count += 1

            nodes = {n["id"]: n for n in graph["nodes"]}
            for edge in graph["edges"]:
                if edge["type"] != "HJEMLER" or edge["from"] != doc["id"]:
                    continue
                if edge.get("evidence") != "metadata basedOn":
                    continue
                target = nodes[edge["to"]]
                href = target.get("href")
                if not href and target.get("type") in {"law", "forskrift", "section"}:
                    # Internal resolve — reconstruct a structural href when possible.
                    if target["type"] == "section":
                        parent = nodes.get(target.get("law_id"))
                        parent_lov = (parent or {}).get("lov_id") or ""
                        kind = "forskrift" if (parent or {}).get("type") == "forskrift" else "lov"
                        href = f"{kind}/{parent_lov}/§{target.get('number')}"
                    else:
                        kind = "forskrift" if target["type"] == "forskrift" else "lov"
                        href = f"{kind}/{target.get('lov_id')}"
                href = str(href or "")
                classified = classify_based_on(
                    href,
                    law_lov_ids=law_lov_ids,
                    section_index=section_index,
                    doc_id_by_key=doc_id_by_key,
                    eli_by_doc_id=eli_by_doc_id,
                )
                # Prefer live graph target when the edge already points at a real node.
                if target.get("type") != "reference":
                    classified["resolved_node_id"] = target["id"]
                    if target["type"] == "section":
                        classified["resolution_status"] = "resolved_section"
                    elif target["type"] == "forskrift":
                        classified["resolution_status"] = "resolved_forskrift"
                    else:
                        classified["resolution_status"] = "resolved_law"
                    if target.get("eli"):
                        classified["target_eli"], classified["target_eli_source"] = target["eli"], "pack"
                edge_record = {
                    "from_id": doc["id"],
                    "from_eli": doc.get("eli"),
                    "edge_id": edge["id"],
                    "href": classified["href"],
                    "section": classified["section"] or target.get("target_section") or target.get("number"),
                    "target_eli": classified["target_eli"],
                    "target_eli_source": classified["target_eli_source"],
                    "resolved_node_id": classified["resolved_node_id"],
                    "resolution_status": classified["resolution_status"],
                    "evidence": "metadata basedOn",
                }
                edges_out.write(json.dumps(edge_record, ensure_ascii=False) + "\n")
                edge_count += 1

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "license": LICENSE,
        "schema_version": "1.3.0",
        "laws_pack": str(laws_pack),
        "laws_pack_sha256": laws_sha,
        "regulations_pack": str(forskrift_pack),
        "regulations_pack_sha256": forskrift_sha,
        # When Lovdata last changed each pack: the time of the newest file in it. See packs.py.
        "laws_pack_date": pack_date(laws_pack),
        "regulations_pack_date": pack_date(forskrift_pack),
        "expected_laws_pack_sha256": LAWS_SHA256,
        "expected_regulations_pack_sha256": FORSKRIFT_SHA256,
        "regulation_count": regulation_count,
        "based_on_edge_count": edge_count,
        "artifacts": {
            "regulations": regs_path.name,
            "based_on": edges_path.name,
        },
        "notes": [
            "resolution_status never uses 'repealed' without an explicit source signal",
            "missing_from_packs means the target lov_id is absent from the pinned laws pack",
        ],
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--laws",
        type=Path,
        default=Path("/tmp/nlod/gjeldende-lover.tar.bz2"),
    )
    parser.add_argument(
        "--forskrifter",
        type=Path,
        default=Path("/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2"),
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("/tmp/nlod/regulations_export"),
    )
    args = parser.parse_args(argv)
    manifest = export_regulations(
        laws_pack=args.laws,
        forskrift_pack=args.forskrifter,
        out_dir=args.out_dir,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
