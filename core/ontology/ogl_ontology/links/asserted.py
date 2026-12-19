"""Resolve the legal links a catalogue states to law-graph nodes (issue #23).

Input is the ``service_legal_link`` records the public-service connector
writes. Output is one ``HAR_LOVHJEMMEL`` record per input link, with
``link_class: asserted``.

This step resolves and nothing else:

* every input link gives exactly one output link; none is edited or dropped;
* a section id is looked up in the law graph by ``(lov_id, number)`` and is
  never built from the number;
* a target that is not in the current-laws pack is kept and marked
  ``not_in_current_pack``. It is never called repealed: no source here says so;
* nothing is inferred. Suggested links are a different record and a different
  file (issue #8).
"""

from __future__ import annotations

import hashlib
import re
import tarfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Protocol

from ogl_ontology.ids import lov_id_from_any, resolve_legal_ref

LINK_TYPE = "HAR_LOVHJEMMEL"
TARGET_STATUSES = ("current", "not_in_current_pack", "unverified", "unresolved")


class SectionIndex(Protocol):
    """Section ids of the laws in the law graph."""

    def sections(self, lov_id: str) -> Mapping[str, list[str]] | None:
        """``number -> section ids`` for one law, or ``None`` when the law is not in the graph."""


class PackSectionIndex:
    """Section ids read from the law graph that ``law_graph_agent`` builds from the laws pack.

    Each law is parsed on first use. The agent is called, not changed.
    """

    def __init__(self, laws_pack: Path):
        self.laws_pack = Path(laws_pack)
        self._members: dict[str, str] | None = None
        self._cache: dict[str, dict[str, list[str]] | None] = {}
        self._titles: dict[str, str | None] = {}

    def _member_for(self, lov_id: str) -> str | None:
        if self._members is None:
            self._members = {}
            with tarfile.open(self.laws_pack) as archive:
                for member in archive.getmembers():
                    match = re.search(r"nl-(\d{4})(\d{2})(\d{2})-(\d+)\.xml$", member.name)
                    if member.isfile() and match:
                        year, month, day, number = match.groups()
                        key = f"{year}-{month}-{day}" + (f"-{int(number)}" if int(number) else "")
                        self._members[key] = member.name
        return self._members.get(lov_id)

    def member(self, lov_id: str) -> str | None:
        """Name of the law's file in the pack, or None when the pack has no such law."""
        return self._member_for(lov_id)

    def sections(self, lov_id: str) -> Mapping[str, list[str]] | None:
        if lov_id not in self._cache:
            self._cache[lov_id] = self._load(lov_id)
        return self._cache[lov_id]

    def title(self, lov_id: str) -> str | None:
        """The law's title and short title as the pack has them, or None when the law is not in the graph."""
        self.sections(lov_id)
        return self._titles.get(lov_id)

    def _load(self, lov_id: str) -> dict[str, list[str]] | None:
        from law_graph_agent.parser import parse_law_html

        member = self._member_for(lov_id)
        if member is None:
            return None
        with tarfile.open(self.laws_pack) as archive:
            html = archive.extractfile(member).read().decode("utf-8", "replace")
        graph = parse_law_html(html, source=member)
        document = next(n for n in graph["nodes"] if n["type"] in ("law", "forskrift"))
        if lov_id_from_any(str(document["id"])) != lov_id:
            return None  # the filename and the header disagree: do not trust the lookup
        self._titles[lov_id] = " ".join(t for t in (document.get("title"), document.get("short_title")) if t) or None
        by_number: dict[str, list[str]] = {}
        for node in graph["nodes"]:
            if node["type"] == "section" and node.get("number"):
                by_number.setdefault(str(node["number"]).lower(), []).append(node["id"])
        return by_number


_TITLE_WORD_RE = re.compile(r"[a-zæøåéèöäü]{4,}")
# Words nearly every law title has. Two titles that share only these do not name the same law.
_TITLE_COMMON = {"lova", "loven", "forskrift", "forskriften", "endring", "endringer", "endringar", "visse", "andre",
                 "enkelte", "samt", "eller", "under", "etter", "over", "fra", "med", "til", "mellom", "midlertidig"}


def _title_words(title: str | None) -> set[str]:
    return {w[:7] for w in _TITLE_WORD_RE.findall((title or "").lower())} - {w[:7] for w in _TITLE_COMMON}


def title_names_another_document(title_as_written: str | None, title_of_target: str | None) -> bool | None:
    """True when the title the source wrote and the title of the document its code names share no word.

    Words of four letters or more are compared on their first seven letters, so ``matloven`` meets ``matlova``.
    None when either title is missing or has no word to compare. It marks; it decides nothing: the source can
    have written the wrong code or the wrong title, and this does not say which.
    """
    ours, theirs = _title_words(title_as_written), _title_words(title_of_target)
    if not ours or not theirs:
        return None
    return not (ours & theirs)


def link_id(source_link_id: str) -> str:
    """``link:`` plus 20 hex characters of sha256(link type, source link id)."""
    digest = hashlib.sha256(f"{LINK_TYPE}\n{source_link_id}".encode()).hexdigest()
    return f"link:{digest[:20]}"


def resolve_asserted_link(
    source_link: Mapping[str, Any],
    index: SectionIndex,
    laws: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """One ``HAR_LOVHJEMMEL`` record for one link the catalogue states."""
    target_url = source_link.get("target_url")
    ref = resolve_legal_ref(target_url or "", laws)
    record: dict[str, Any] = {
        "id": link_id(source_link["id"]),
        "type": LINK_TYPE,
        "link_class": "asserted",
        "method": "source_asserted",
        "confidence": None,
        "review_status": None,
        "from": source_link["service_id"],
        "service_uri": source_link["service_uri"],
        "to": None,
        "to_document": ref["law_graph_id"],
        "target_url": target_url,
        "target_eli": ref["eli"],
        "target_eli_source": ref["eli_source"],
        "target_granularity": None,
        "target_status": "unresolved",
        "section_number": ref["section_number"],
        "section_raw": ref["section_raw"],
        "resolution_notes": [],
        "source_link_id": source_link["id"],
        "source_pattern": source_link.get("pattern"),
        "source_predicate": source_link.get("predicate"),
        "reference_as_written": source_link.get("reference_as_written"),
        "reference_may_be_a_span": source_link.get("reference_may_be_a_span"),
        "title_as_written": source_link.get("title_as_written"),
        "title_of_target": None,
        "title_as_written_names_another_document": None,
        "provenance": source_link.get("provenance"),
    }
    notes: list[str] = record["resolution_notes"]

    if ref["status"] == "unparsed" or ref["kind"] is None:
        notes.append("target_not_a_lovdata_document")
        return record
    if ref["kind"] == "forskrift":
        # No regulation lookup is wired in yet: the document id is known, its presence is not.
        record.update(to=ref["law_graph_id"], target_granularity="forskrift", target_status="unverified")
        notes.append("regulation_not_checked_against_pack")
        if ref["section_number"]:
            notes.append("regulation_section_not_looked_up")
        return record

    record.update(to=ref["law_graph_id"], target_granularity="law")
    if ref["section_raw"] == "":
        notes.append("bare_section_sign_in_source")
    elif ref["section_raw"] and not ref["section_number"]:
        notes.append("section_text_not_a_number")
    if not ref["in_current_laws"]:
        record["target_status"] = "not_in_current_pack"
        notes.append("law_not_in_current_pack")
        if ref["section_number"]:
            notes.append("section_not_looked_up_law_not_in_pack")
        return record

    record["target_status"] = "current"
    title = getattr(index, "title", None)
    if callable(title) and source_link.get("title_as_written"):
        record["title_of_target"] = title(ref["lov_id"])
        differs = title_names_another_document(source_link["title_as_written"], record["title_of_target"])
        record["title_as_written_names_another_document"] = differs
        if differs:
            # The source's code and the title it wrote point to different laws. The link follows the code, as
            # stated, and is not corrected: nothing here says which of the two the source meant.
            notes.append("title_as_written_names_another_law")
    if ref["section_number"]:
        sections = index.sections(ref["lov_id"])
        found = (sections or {}).get(ref["section_number"].lower(), [])
        if sections is None:
            notes.append("law_graph_missing_for_law")
        elif len(found) == 1:
            record.update(to=found[0], target_granularity="section")
        elif not found:
            notes.append("section_not_found_in_law_graph")
        else:
            notes.append("section_number_ambiguous_in_law_graph")
            record["section_candidates"] = sorted(found)
    return record


def resolve_asserted_links(
    source_links: Iterable[Mapping[str, Any]],
    index: SectionIndex,
    laws: Mapping[str, str | None] | None = None,
) -> list[dict[str, Any]]:
    """Resolve every link, in input order. The output has as many records as the input."""
    return [resolve_asserted_link(link, index, laws) for link in source_links]


def summarise(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts for the pull-request metrics."""

    def count(key: str) -> dict[str, int]:
        out: dict[str, int] = {}
        for record in records:
            value = str(record[key])
            out[value] = out.get(value, 0) + 1
        return dict(sorted(out.items()))

    notes: dict[str, int] = {}
    for record in records:
        for note in record["resolution_notes"]:
            notes[note] = notes.get(note, 0) + 1
    return {
        "links": len(records),
        "services": len({r["from"] for r in records}),
        "with_target_eli": sum(1 for r in records if r["target_eli"]),
        "target_status": count("target_status"),
        "target_granularity": count("target_granularity"),
        "resolved_to_section_node": sum(1 for r in records if r["target_granularity"] == "section"),
        "title_as_written_names_another_law": sum(1 for r in records if r.get("title_as_written_names_another_document")),
        "titles_compared": sum(1 for r in records if r.get("title_as_written_names_another_document") is not None),
        "resolution_notes": dict(sorted(notes.items())),
        "laws_not_in_current_pack": sorted(
            {r["to_document"] for r in records if r["target_status"] == "not_in_current_pack"}
        ),
    }
