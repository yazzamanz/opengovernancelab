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
* a regulation is looked up in the pack of central regulations when one is
  given (issue #89). A regulation that is not there is marked
  ``not_in_current_pack`` and never called repealed: local regulations and
  many others were never in that pack;
* a letter after a space ("§ 6 b") can be a part of the number or a point in
  section 6. The link goes to section 6b when the pack has it, and else to
  section 6, as the connector wrote it (issue #341);
* a code the source writes is never corrected. Where a code that says "law"
  carries a number a regulation in the pack has, the link is marked, and still
  points where the source's code points;
* nothing is inferred. Suggested links are a different record and a different
  file (issue #8).
"""

from __future__ import annotations

import hashlib
import re
import tarfile
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any, Protocol

from ogl_ontology.ids import lov_id_from_any, resolve_legal_ref
from ogl_ontology.ids.citation import law_names
from ogl_ontology.ids.pack import laws_of_pack
from ogl_ontology.ids.resolve_legal_ref import Names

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

    FILE_RE = re.compile(r"(?:^|/)(\w+)/nl-(\d{4})(\d{2})(\d{2})-(\d+)\.xml$")

    def __init__(self, laws_pack: Path):
        self.laws_pack = Path(laws_pack)
        self._folders: dict[str, str] = {}
        self._groups: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self._members: dict[str, str] | None = None
        self._names: Names | None = None
        self._cache: dict[str, dict[str, list[str]] | None] = {}
        self._titles: dict[str, str | None] = {}

    def _member_for(self, lov_id: str) -> str | None:
        if self._members is None:
            self._members = {}
            with tarfile.open(self.laws_pack) as archive:
                for member in archive.getmembers():
                    match = self.FILE_RE.search(member.name)
                    if member.isfile() and match:
                        folder, year, month, day, number = match.groups()
                        key = f"{year}-{month}-{day}" + (f"-{int(number)}" if int(number) else "")
                        self._members[key] = member.name
                        self._folders[key] = folder
        return self._members.get(lov_id)

    def member(self, lov_id: str) -> str | None:
        """Name of the law's file in the pack, or None when the pack has no such law."""
        return self._member_for(lov_id)

    def laws(self) -> dict[str, str | None]:
        """The laws of this pack, with the ELI Lovdata states in the header of each (issue #1589)."""
        self._member_for("")
        return {**{lov_id: None for lov_id in self._members or ()}, **laws_of_pack(self.laws_pack)[0]}

    def names(self) -> Names:
        """The names each law of this pack may be cited by, for ``resolve_legal_ref``."""
        if self._names is None:
            self._names = law_names(laws_of_pack(self.laws_pack)[1])
        return self._names

    def preload(self, lov_ids: Iterable[str]) -> None:
        """Read the files of these documents in one pass over the pack. Opening the pack once per document is slow."""
        wanted = {member: lov_id for lov_id in set(lov_ids) if lov_id not in self._cache and (member := self._member_for(lov_id))}
        if not wanted:
            return
        from law_graph_agent.kept import Kept

        def files() -> Iterator[tuple[str, str]]:
            with tarfile.open(self.laws_pack) as archive:
                for member in archive:
                    if member.name in wanted:
                        yield member.name, archive.extractfile(member).read().decode("utf-8", "replace")

        # What was read from a file is kept for the next build where OGL_KEPT_DIR says so. Several steps ask for different
        # documents of one pack, so none of them drops what it did not ask for itself.
        kept = Kept.from_environment("sections-" + type(self).__name__.lower(), [Path(__file__)])
        for member_name, *found in kept.each(files(), _sections_of_file, forget=False):
            self._cache[wanted[member_name]] = self._take(wanted[member_name], *found)

    def folder(self, lov_id: str) -> str | None:
        """The folder Lovdata files the document under in the pack (``nl``, ``sf``, ``del``, ``ins``, ``stv``), or None."""
        return self._folders.get(lov_id) if self._member_for(lov_id) else None

    def sections(self, lov_id: str) -> Mapping[str, list[str]] | None:
        if lov_id not in self._cache:
            self._cache[lov_id] = self._load(lov_id)
        return self._cache[lov_id]

    def groups(self, lov_id: str) -> Mapping[str, list[dict[str, Any]]]:
        """``number -> headings`` that carry a section sign and stand over a group of sections.

        Skatteforvaltningsforskriften has "§ 7-6. Oppdragstakere og arbeidstakere" as a heading over §§ 7-6-1 to
        7-6-7. There is no section 7-6, and the heading is not one. The headings are read from the pack's own
        ``data-name`` on the element that holds the group. Each has the pack's anchor, and the law graph's node for
        it where the graph has one; a graph built before issue #108 leaves out a heading that holds only further headings.
        """
        self.sections(lov_id)
        return self._groups.get(lov_id, {})

    def title(self, lov_id: str) -> str | None:
        """The law's title and short title as the pack has them, or None when the law is not in the graph."""
        self.sections(lov_id)
        return self._titles.get(lov_id)

    def _load(self, lov_id: str) -> dict[str, list[str]] | None:
        member = self._member_for(lov_id)
        if member is None:
            return None
        with tarfile.open(self.laws_pack) as archive:
            raw = archive.extractfile(member).read()
        _, *found = _sections_of_file((member, raw.decode("utf-8", "replace")))
        return self._take(lov_id, *found)

    def _take(self, lov_id: str, document_id: str, title: str | None, by_number: dict[str, list[str]],
              groups: dict[str, list[dict[str, Any]]]) -> dict[str, list[str]] | None:
        if lov_id_from_any(document_id) != lov_id:
            return None  # the filename and the header disagree: do not trust the lookup
        self._titles[lov_id] = title
        self._groups[lov_id] = groups
        return by_number


def _sections_of_file(item: tuple[str, str]) -> tuple[str, str, str | None, dict[str, list[str]], dict[str, list[dict[str, Any]]]]:
    """The file's name, and of the document in it: its id, its titles, its section ids by number, and its headings with a section sign."""
    from law_graph_agent.parser import parse_law_html

    member, text = item
    graph = parse_law_html(text, source=member)
    document = next(n for n in graph["nodes"] if n["type"] in ("law", "forskrift"))
    title = " ".join(t for t in (document.get("title"), document.get("short_title")) if t) or None
    by_number: dict[str, list[str]] = {}
    chapters: dict[str, str] = {}
    for node in graph["nodes"]:
        if node["type"] == "section" and node.get("number"):
            by_number.setdefault(str(node["number"]).lower(), []).append(node["id"])
        elif node["type"] == "chapter":
            chapters[str(node["id"]).rsplit(":", 1)[-1]] = node["id"]
    groups: dict[str, list[dict[str, Any]]] = {}
    for element in _GROUP_ELEMENT_RE.finditer(text):
        attributes = element.group(0)
        name, anchor = _ATTRIBUTE_RE["data-name"].search(attributes), _ATTRIBUTE_RE["id"].search(attributes)
        if name and anchor:
            number = re.sub(r"\s+", "", name.group(1).lstrip("§")).lower()
            groups.setdefault(number, []).append({"anchor": anchor.group(1), "chapter": chapters.get(anchor.group(1))})
    return member, str(document["id"]), title, by_number, groups


# An element that holds a group of sections and is itself named with a section sign:
# <section class="section" data-name="§7-6" id="kapittel-6-kapittel-4" …>
_GROUP_ELEMENT_RE = re.compile(r"<section\b[^>]*\bdata-name=\"§[^\"]+\"[^>]*>")
_ATTRIBUTE_RE = {name: re.compile(rf"\b{name}=\"([^\"]+)\"") for name in ("data-name", "id")}


class PackRegulationIndex(PackSectionIndex):
    """The same for the pack of central regulations, whose files are ``sf-YYYYMMDD-NNNN.xml`` in four folders."""

    FILE_RE = re.compile(r"(?:^|/)(\w+)/sf-(\d{4})(\d{2})(\d{2})-(\d+)\.xml$")


_TITLE_WORD_RE = re.compile(r"[a-zæøå]{4,}")
# Words nearly every law title has. Two titles that share only these do not name the same law.
_TITLE_COMMON = {"lova", "loven", "forskrift", "forskriften", "endring", "endringer", "endringar", "visse", "andre",
                 "enkelte", "samt", "eller", "under", "etter", "over", "fra", "med", "til", "mellom", "midlertidig"}


# A letter with an accent is read as the letter without it, so the register's «Fôrvareforskriften» meets the pack's
# «Forvareforskriften» (issue #1013). Æ, ø and å are letters of their own and stay.
_ACCENTS = str.maketrans("ôòóâàáêèéëîìíïûùúüöä", "oooaaaeeeeiiiiuuuuoa")


def _title_words(title: str | None) -> set[str]:
    return {w[:7] for w in _TITLE_WORD_RE.findall((title or "").lower().translate(_ACCENTS))} - {w[:7] for w in _TITLE_COMMON}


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


# An address in Lovdata Pro names the document as the open address does: https://lovdata.no/pro/NL/lov/1999-01-15-2/§2-2 is
# https://lovdata.no/dokument/NL/lov/1999-01-15-2/§2-2 (issue #1273). It is read so; target_url keeps what the source wrote.
_PRO_RE = re.compile(r"^(https?://(?:www\.)?lovdata\.no/)pro/(?=[A-Z]{2,5}/(?:lov|forskrift)/)")


def _readable(target_url: str | None) -> str:
    return _PRO_RE.sub(r"\1dokument/", target_url or "")


def resolve_asserted_link(
    source_link: Mapping[str, Any],
    index: SectionIndex,
    laws: Mapping[str, str | None] | None = None,
    regulations: SectionIndex | None = None,
) -> dict[str, Any]:
    """One ``HAR_LOVHJEMMEL`` record for one link the catalogue states.

    ``regulations`` is the index of the pack of central regulations. Without it a regulation is ``unverified``,
    as before.
    """
    target_url = source_link.get("target_url")
    ref = resolve_legal_ref(_readable(target_url), laws)
    lettered, letter_note = source_link.get("section_with_the_letter_after_a_space"), None
    if lettered:
        pack = regulations if ref["kind"] == "forskrift" else index if ref["in_current_laws"] else None
        in_pack = pack.sections(ref["lov_id"]) if pack is not None else None
        if in_pack is None:
            letter_note = "letter_after_a_space_not_looked_up"
        elif lettered in in_pack:
            letter_note = "letter_after_a_space_read_as_a_part_of_the_number"
            target_url = f"{target_url.rpartition('/§')[0]}/§{lettered}"
            ref = resolve_legal_ref(_readable(target_url), laws)
        else:
            letter_note = "letter_after_a_space_is_no_section_in_the_pack"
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
        "resolution_notes": [letter_note] if letter_note else [],
        "source_link_id": source_link["id"],
        "source_pattern": source_link.get("pattern"),
        "source_predicate": source_link.get("predicate"),
        "reference_as_written": source_link.get("reference_as_written"),
        "reference_may_be_a_span": source_link.get("reference_may_be_a_span"),
        "title_as_written": source_link.get("title_as_written"),
        "date_code_as_written": source_link.get("date_code_as_written"),
        "title_of_target": None,
        "title_as_written_names_another_document": None,
        "target_collection": None,
        "regulation_with_the_same_number": None,
        "section_group": None,
        "provenance": source_link.get("provenance"),
    }
    notes: list[str] = record["resolution_notes"]

    if ref["status"] == "unparsed" or ref["kind"] is None:
        notes.append("target_not_a_lovdata_document")
        return record
    if ref["kind"] == "forskrift":
        record.update(to=ref["law_graph_id"], target_granularity="forskrift")
        if regulations is None:
            record["target_status"] = "unverified"
            notes.append("regulation_not_checked_against_pack")
            if ref["section_number"]:
                notes.append("regulation_section_not_looked_up")
            return record
        if ref["section_raw"] == "":
            notes.append("bare_section_sign_in_source")
        elif ref["section_raw"] and not ref["section_number"]:
            notes.append("section_text_not_a_number")
        folder = regulations.folder(ref["lov_id"])
        if folder is None:
            # Not in the pack of central regulations. Local regulations and many others never were, so this
            # says nothing about whether the regulation is in force.
            record["target_status"] = "not_in_current_pack"
            notes.append("regulation_not_in_central_pack")
            if ref["section_number"]:
                notes.append("section_not_looked_up_regulation_not_in_pack")
            return record
        record.update(target_status="current", target_collection=folder)
        _compare_title(record, source_link, regulations.title(ref["lov_id"]), "title_as_written_names_another_regulation")
        if ref["section_number"]:
            _look_up_section(record, regulations.sections(ref["lov_id"]), ref["section_number"],
                             missing="regulation_could_not_be_read_from_pack", not_found="section_not_found_in_regulation",
                             ambiguous="section_number_ambiguous_in_regulation", groups=_groups_of(regulations, ref["lov_id"]))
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
        if regulations is not None and regulations.folder(ref["lov_id"]):
            # The source's code says "law", and no current law has this number, but a regulation in the pack has.
            # The link still points where the code points. Which of the two the source meant is not known.
            record["regulation_with_the_same_number"] = {
                "id": f"forskrift:{ref['lov_id']}", "collection": regulations.folder(ref["lov_id"]), "title": regulations.title(ref["lov_id"])}
            notes.append("code_says_law_and_a_regulation_has_this_number")
        return record

    record["target_status"] = "current"
    title = getattr(index, "title", None)
    if callable(title):
        _compare_title(record, source_link, title(ref["lov_id"]), "title_as_written_names_another_law")
    if ref["section_number"]:
        _look_up_section(record, index.sections(ref["lov_id"]), ref["section_number"], missing="law_graph_missing_for_law",
                         not_found="section_not_found_in_law_graph", ambiguous="section_number_ambiguous_in_law_graph",
                         groups=_groups_of(index, ref["lov_id"]))
    return record


def _groups_of(index: Any, lov_id: str) -> Mapping[str, list[Mapping[str, Any]]]:
    groups = getattr(index, "groups", None)
    return groups(lov_id) if callable(groups) else {}


def _compare_title(record: dict[str, Any], source_link: Mapping[str, Any], title_of_target: str | None, note: str) -> None:
    """Set the title fields. The source's code and the title it wrote can point to different documents; the link
    follows the code, as stated, and is not corrected: nothing here says which of the two the source meant."""
    if not source_link.get("title_as_written"):
        return
    record["title_of_target"] = title_of_target
    differs = title_names_another_document(source_link["title_as_written"], title_of_target)
    record["title_as_written_names_another_document"] = differs
    if differs:
        record["resolution_notes"].append(note)


_TWO_NUMBERS_RE = re.compile(r"^\d+-\d+$")


def number_may_be_a_span(record: Mapping[str, Any], number: str) -> bool:
    """True when the source wrote the number alone after a double section sign, as in "§§ 15-19".

    That can be section 15-19 or sections 15 to 19, and the text does not say which. Such a number is not looked
    up: where a section 15-19 exists, the link would land on it and could be wrong. When more follows the number
    ("§§ 12-1 flg", "§§ 11-2 til 11-5", "§§ 3-1, 3-2"), the number is the first of several sections and is
    looked up.
    """
    written = str(record.get("reference_as_written") or "")
    if not record.get("reference_may_be_a_span") or not _TWO_NUMBERS_RE.match(number):
        return False
    first, second = number.split("-")
    return bool(re.search(rf"§§\s*{first}\s*-\s*{second}(?!\d)(?!\s*(?:-|–|—|,|til\b|t\.o\.m|og\b|flg|ff\b))", written, re.IGNORECASE))


def _look_up_section(record: dict[str, Any], sections: Mapping[str, list[str]] | None, number: str, *, missing: str, not_found: str, ambiguous: str,
                     groups: Mapping[str, list[Mapping[str, Any]]] | None = None) -> None:
    if number_may_be_a_span(record, number):
        record["resolution_notes"].append("section_not_looked_up_number_may_be_a_span")
        return
    found = (sections or {}).get(number.lower(), [])
    if sections is None:
        record["resolution_notes"].append(missing)
    elif len(found) == 1:
        record.update(to=found[0], target_granularity="section")
    elif not found and (groups or {}).get(number.lower()):
        # The number is a heading over several sections. The link stays on the document: it lands on no single
        # section, and the group is named so that a reader can show its sections.
        record["resolution_notes"].append("number_names_a_group_of_sections")
        record["section_group"] = list(groups[number.lower()])
    elif not found:
        record["resolution_notes"].append(not_found)
    else:
        record["resolution_notes"].append(ambiguous)
        record["section_candidates"] = sorted(found)


def resolve_asserted_links(
    source_links: Iterable[Mapping[str, Any]],
    index: SectionIndex,
    laws: Mapping[str, str | None] | None = None,
    regulations: SectionIndex | None = None,
) -> list[dict[str, Any]]:
    """Resolve every link, in input order. The output has as many records as the input."""
    source_links = list(source_links)
    refs = [resolve_legal_ref(_readable(link.get("target_url")), laws) for link in source_links]
    for pack, kind in ((index, "lov"), (regulations, "forskrift")):
        if pack is not None and callable(getattr(pack, "preload", None)):
            pack.preload(ref["lov_id"] for ref in refs if ref["kind"] == kind and ref["lov_id"])
    return [resolve_asserted_link(link, index, laws, regulations) for link in source_links]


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
        "title_as_written_names_another_law": sum(1 for r in records if "title_as_written_names_another_law" in r["resolution_notes"]),
        "title_as_written_names_another_regulation": sum(1 for r in records if "title_as_written_names_another_regulation" in r["resolution_notes"]),
        "regulation_links": _regulation_counts(records),
        "code_says_law_and_a_regulation_has_this_number": sorted(
            {r["to_document"] for r in records if r.get("regulation_with_the_same_number")}),
        "titles_compared": sum(1 for r in records if r.get("title_as_written_names_another_document") is not None),
        "resolution_notes": dict(sorted(notes.items())),
        "laws_not_in_current_pack": sorted(
            {r["to_document"] for r in records if r["target_status"] == "not_in_current_pack"}
        ),
    }


def _regulation_counts(records: list[dict[str, Any]]) -> dict[str, Any]:
    ours = [r for r in records if str(r["to_document"] or "").startswith("forskrift:")]
    collections: dict[str, int] = {}
    for record in ours:
        if record.get("target_collection"):
            collections[record["target_collection"]] = collections.get(record["target_collection"], 0) + 1
    with_section = [r for r in ours if r["section_number"]]
    return {
        "links": len(ours), "regulations": len({r["to_document"] for r in ours}),
        "in_the_central_pack": sum(r["target_status"] == "current" for r in ours),
        "not_in_the_central_pack": sum(r["target_status"] == "not_in_current_pack" for r in ours),
        "not_checked": sum(r["target_status"] == "unverified" for r in ours),
        "by_collection": dict(sorted(collections.items())),
        "with_a_stated_section": len(with_section),
        "resolved_to_section_node": sum(r["target_granularity"] == "section" for r in with_section),
        "regulations_not_in_the_central_pack": sorted({r["to_document"] for r in ours if r["target_status"] == "not_in_current_pack"}),
    }
