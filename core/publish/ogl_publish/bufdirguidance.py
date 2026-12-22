"""Bufdir's documents as rows of ``rundskriv_comment``: one row per document and section it cites (issue #152).

The connector ``bufdir`` gives each document with its paragraphs; ``guidancecitations`` says which sections they cite.
A row holds the document's own title, kind, date and address, the words of the citations and where they stand. The
paragraphs are not kept: Bufdir states no licence for these pages.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from . import guidancecitations

INPUT = "bufdir_documents"
ADDRESS_START = "https://www.bufdir.no/fagstotte/"


def _places(found: list[dict[str, Any]], page_url: str) -> list[dict[str, Any]]:
    """Each heading the section is cited under, once, with the words of the first citation there and how many there are."""
    places: dict[tuple[Any, Any], dict[str, Any]] = {}
    for p in found:
        at = places.setdefault((p["anchor"], p["heading"]), {
            "heading": p["heading"], "url": f"{page_url}#{p['anchor']}" if p["anchor"] else page_url, "cited_as": p["cited_as"], "times": 0})
        at["times"] += 1
    return list(places.values())


def rows(records: Iterable[Mapping[str, Any]], documents: Iterable[Mapping[str, Any]],
         sections: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The rows, and the counts of what was linked and what was not, for the build's notes."""
    sources = guidancecitations.sources_of(documents, sections)
    out: list[dict[str, Any]] = []
    left: Counter[str] = Counter()
    read = linked = places = notices = 0
    for r in records:
        got = guidancecitations.read(r, sources)
        read, linked, places = read + 1, linked + bool(got.places), places + len(got.places)
        notices += bool(r["notice"])
        left += got.not_linked
        by_section: dict[str, list[dict[str, Any]]] = {}
        for p in got.places:
            by_section.setdefault(p["section_id"], []).append(p)
        for section, found in by_section.items():
            where = _places(found, r["page_url"])
            out.append({
                "id": f"{r['id']}:{section.split(':', 1)[1]}", "issuer": r["issuer"], "rundskriv": r["name"], "rundskriv_title": r["title"],
                "chapter_heading": None, "document_id": found[0]["document_id"], "section_id": section, "heading": where[0]["heading"] or r["title"],
                "comment": None, "comment_characters": 0, "last_changed": r["last_changed"], "page_url": r["page_url"], "section_url": where[0]["url"],
                "document_kind": r["kind"], "published": r["document_date"], "publisher_notice": r["notice"],
                "publisher_notice_read": r["provenance"]["retrieved_at"][:10] if r["notice"] else None,
                "link_basis": "publisher_link" if any(p["link_basis"] == "publisher_link" for p in found) else "cited_in_text",
                "cited_as": found[0]["cited_as"], "cited_places": where})
    return out, {"documents_read": read, "documents_with_a_link": linked, "documents_with_a_notice_of_their_own": notices, "rows": len(out),
                 "places_linked": places, "citations_not_linked": dict(sorted(left.items()))}
