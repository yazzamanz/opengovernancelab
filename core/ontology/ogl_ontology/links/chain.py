"""Join laws, regulations and services on their shared legal basis (issue #23).

Two source-stated facts are joined here:

* a service rests on a law or a section of it (an asserted ``HAR_LOVHJEMMEL``
  link, from the service catalogue);
* a regulation is issued under a law or a section of it (a ``basedOn`` edge,
  from the regulation's own Lovdata header).

Where both name the same law, the service and the regulation share a legal
basis. That is all a record here says. It is context for a reader: which
regulations sit under the provision a service rests on. It is **not** a claim
that the regulation governs the service, so these records are a separate
type (``DELER_LOVHJEMMEL``, ``link_class: context``) and are never mixed with
asserted or suggested ``HAR_LOVHJEMMEL`` links.

The join key is the law id and section number that each source wrote, read
with ``ogl_ontology.ids``. Nothing is matched on titles or text.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from typing import Any

from ogl_ontology.ids import resolve_legal_ref

CONTEXT_TYPE = "DELER_LOVHJEMMEL"
MATCHES = ("section", "law")


def _key(ref: Mapping[str, Any]) -> tuple[str, str | None] | None:
    """``(lov_id, section number)`` for a reference to a law, else ``None``."""
    if ref["kind"] != "lov" or not ref["lov_id"]:
        return None
    number = ref["section_number"]
    return ref["lov_id"], number.lower() if number else None


class BasedOnIndex:
    """Regulations by the law, and the section, their ``basedOn`` edges name."""

    def __init__(self, based_on: Iterable[Mapping[str, Any]], laws: Mapping[str, str | None] | None = None):
        self.by_law: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self.edges = 0
        self.edges_to_laws = 0
        self.edges_unparsed = 0
        for edge in based_on:
            self.edges += 1
            ref = resolve_legal_ref(str(edge.get("href") or ""), laws)
            key = _key(ref)
            if key is None:
                if ref["status"] == "unparsed":
                    self.edges_unparsed += 1
                continue  # a regulation based on another regulation: not a link to a law
            self.edges_to_laws += 1
            lov_id, number = key
            self.by_law.setdefault(lov_id, {}).setdefault(str(edge["from_id"]), []).append(
                {
                    "edge_id": edge.get("edge_id"),
                    "href": edge.get("href"),
                    "section_number": number,
                    "resolved_node_id": edge.get("resolved_node_id"),
                    "resolution_status": edge.get("resolution_status"),
                }
            )

    def regulations_under(self, lov_id: str) -> Mapping[str, list[dict[str, Any]]]:
        """``regulation id -> its basedOn edges into this law``."""
        return self.by_law.get(lov_id, {})


def context_id(service_link_id: str, regulation_id: str) -> str:
    digest = hashlib.sha256(f"{CONTEXT_TYPE}\n{service_link_id}\n{regulation_id}".encode()).hexdigest()
    return f"link:{digest[:20]}"


def shared_basis(
    service_links: Iterable[Mapping[str, Any]],
    index: BasedOnIndex,
    regulations: Mapping[str, Mapping[str, Any]],
    laws: Mapping[str, str | None] | None = None,
) -> list[dict[str, Any]]:
    """One record per (service link, regulation) that name the same law.

    ``match`` is ``section`` when the regulation is based on the very section
    the service link names, otherwise ``law``. A service link that names only
    the law can only give ``law`` matches.
    """
    records: list[dict[str, Any]] = []
    for link in service_links:
        key = _key(resolve_legal_ref(str(link.get("target_url") or ""), laws))
        if key is None:
            continue
        lov_id, number = key
        for regulation_id, edges in sorted(index.regulations_under(lov_id).items()):
            same_section = [e for e in edges if number and e["section_number"] == number]
            regulation = regulations.get(regulation_id, {})
            records.append(
                {
                    "id": context_id(str(link["id"]), regulation_id),
                    "type": CONTEXT_TYPE,
                    "link_class": "context",
                    "method": "shared_legal_basis",
                    "confidence": None,
                    "review_status": None,
                    "match": "section" if same_section else "law",
                    "service_id": link["from"],
                    "service_uri": link.get("service_uri"),
                    "service_link_id": link["id"],
                    "service_target": link.get("to"),
                    "service_target_status": link.get("target_status"),
                    "law": link.get("to_document"),
                    "lov_id": lov_id,
                    "section_number": number,
                    "regulation_id": regulation_id,
                    "regulation_eli": regulation.get("eli"),
                    "regulation_title": regulation.get("short_title") or regulation.get("title"),
                    "regulation_in_pack": regulation_id in regulations,
                    "based_on_edges": same_section or edges,
                }
            )
    return records


def summarise(
    service_links: list[Mapping[str, Any]], records: list[dict[str, Any]], index: BasedOnIndex
) -> dict[str, Any]:
    """Counts for the pull-request metrics, including a per-law overview."""
    per_law: dict[str, dict[str, Any]] = {}
    for link in service_links:
        law = link.get("to_document")
        if law:
            entry = per_law.setdefault(law, {"services": set(), "service_links": 0, "status": link.get("target_status")})
            entry["services"].add(link["from"])
            entry["service_links"] += 1
    for record in records:
        entry = per_law[record["law"]]
        entry.setdefault("regulations", set()).add(record["regulation_id"])
        if record["match"] == "section":
            entry.setdefault("regulations_on_same_section", set()).add(record["regulation_id"])
    overview = {
        law: {
            "target_status": entry["status"],
            "services": len(entry["services"]),
            "service_links": entry["service_links"],
            "regulations_under_law": len(entry.get("regulations", ())),
            "regulations_on_same_section": len(entry.get("regulations_on_same_section", ())),
        }
        for law, entry in sorted(per_law.items())
    }
    linked = {r["service_link_id"] for r in records}
    return {
        "based_on_edges": index.edges,
        "based_on_edges_to_laws": index.edges_to_laws,
        "based_on_edges_unparsed": index.edges_unparsed,
        "laws_with_regulations": len(index.by_law),
        "service_links": len(service_links),
        "service_links_with_regulations": len(linked),
        "services": len({link["from"] for link in service_links}),
        "services_with_regulations": len({r["service_id"] for r in records}),
        "context_records": len(records),
        "context_records_by_match": {m: sum(1 for r in records if r["match"] == m) for m in MATCHES},
        "distinct_regulations": len({r["regulation_id"] for r in records}),
        "distinct_regulations_on_same_section": len({r["regulation_id"] for r in records if r["match"] == "section"}),
        "laws": overview,
    }
