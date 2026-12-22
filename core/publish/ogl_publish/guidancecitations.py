"""Which sections a rundskriv or a guide cites in its own running text (issue #152).

A publisher's document is given as paragraphs, each with the heading it stands under. ``Sources.mentions`` in
``modeltext`` reads the citations of one paragraph; this module says which of them may be a link to a section of the
build, and counts the rest by reason. It is not tied to one publisher.

**A name means the act that had it when the document was written.** Two acts may share a name: the forvaltningslov of
1967 and the one of 2025 that is not in force, or a regulation and the one that replaced it ("rettighetsforskriften" of
2011 and of 2022). The packs hold current law only, so an older act is often not there, and its section numbers mean
something else in the new one. A citation is therefore linked only to an act that Lovdata's field "I kraft fra" says had
begun to apply on the document's own date (the later of its date and its last change). What was cited from an act that is
not in the data is counted as not linked, never as repealed.

**What else is not linked:** a "§" with no act named before it in the same paragraph; a short name the document does not
explain and no title has; a citation the reader does not read whole; a number the act does not have, or has twice.

A short name counts when the document explains it itself: by a link to the act at Lovdata ("fosterhjemsforskriften"), or
in brackets after the act's title ("Forskrift om barns rettigheter i barnevernsinstitusjon (rettighetsforskriften)").
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from ogl_ontology.ids.citation import _other_spellings, match_names

from .inforce import read as in_force
from .modeltext import Mention, Sources

METHOD = "section_cited_in_guidance"
METHOD_VERSION = 1

BEGUN = ("in_force", "in_force_in_part", "in_force_open")
REASONS = {
    "no_act_named": "a § with no act named before it in the paragraph",
    "not_read": "a citation the reader does not read whole",
    "name_not_in_the_data": "an act by a name that no act in the data has, or that the document does not explain",
    "act_not_begun_on_the_date": "an act whose name is in the data, but that did not apply yet on the document's date",
    "document_without_a_date": "a citation in a document that gives no date",
    "name_shared": "a name more than one act had on the document's date",
    "number_not_in_the_act": "a number the act in the data does not have",
    "number_twice_in_the_act": "a number that stands more than once in the act",
}
_HREF = re.compile(r"/(?P<kind>lov|forskrift)/(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<number>\d+))?(?![\d-])")
_SECTION_IN_HREF = re.compile(r"(?:§|%C2%A7)(?P<number>\d+(?:-\d+)*(?:[a-zæøå](?![\w]))?)(?:$|[/?&])", re.IGNORECASE)
_DATE_AFTER_TITLE = re.compile(r"\s*,?\s*(?:av\s+)?\d{1,2}\.?\s+[a-zæøå]+\s+\d{4}(?:\s+nr\.?\s*\d+)?$", re.IGNORECASE)


class Names(Sources):
    """The build's acts by name, also in the other written standard ("barneloven" is "barnelova"), and by the short names of one document."""

    own: Mapping[str, str] = {}

    def named(self, name: str) -> tuple[str, ...]:
        for asked in (name, name.removesuffix("s")):
            if asked in self.own:
                return (self.own[asked],)
        spelled = {n for asked in (name, name.removesuffix("s")) for n in (asked, *_other_spellings(asked))}
        near = {d for n in spelled for d in self.by_name.get(n, ())}
        return tuple(sorted(match_names(name, [(d, self.names[d]) for d in near])))


@dataclass
class Read:
    """What one document cites: the places that are linked, in order, and the citations that are not, each with its reason."""

    places: list[dict[str, Any]] = field(default_factory=list)
    left: list[dict[str, Any]] = field(default_factory=list)

    @property
    def not_linked(self) -> Counter[str]:
        return Counter(c["reason"] for c in self.left)


def act_of(href: str, sources: Sources) -> str | None:
    """The act of the build that an address at Lovdata names."""
    if not (m := _HREF.search(href)):
        return None
    key = f"{'law' if m['kind'] == 'lov' else 'forskrift'}:{m['date']}-{m['number'] or 0}"
    return key if key in sources.documents else None


def _own_names(names: Iterable[Mapping[str, str]], sources: Names) -> dict[str, str]:
    """The short names a document explains, each with its act. One it gives to two acts is left out."""
    acts: dict[str, set[str | None]] = {}
    for n in names:
        if "href" in n:
            acts.setdefault(n["name"], set()).add(act_of(n["href"], sources))
        else:
            before = _DATE_AFTER_TITLE.sub("", n["before"])
            found = sources._ending_at(before, len(before))
            acts.setdefault(n["name"], set()).add(found[2][0] if found and len(found[2]) == 1 else None)
    return {name: next(iter(to)) for name, to in acts.items() if len(to) == 1 and None not in to}  # type: ignore[misc]


def _begun(sources: Sources, document: str, day: str) -> bool:
    row = sources.documents[document]
    return in_force(row.get("date_in_force_raw"), day)["state"] in BEGUN


def _reason(m: Mention, sources: Sources, day: str | None) -> tuple[list[str], str | None]:
    if not m.readable or not m.numbers:
        return [], "not_read"
    if not m.documents:
        return [], "name_not_in_the_data" if m.named else "no_act_named"
    if day is None:
        return [], "document_without_a_date"
    acts = [d for d in m.documents if _begun(sources, d, day)]
    if len(acts) != 1:
        return [], "name_shared" if acts else "act_not_begun_on_the_date"
    at = [sources.at(acts[0], n) for n in m.numbers]
    if not all(at):
        return [], "number_not_in_the_act"
    if any(len(keys) > 1 for keys in at):
        return [], "number_twice_in_the_act"
    return [keys[0] for keys in at], None


def read(document: Mapping[str, Any], sources: Names) -> Read:
    """The sections one document cites. ``document`` has ``document_date``, ``last_changed``, ``names`` and ``passages``.

    Each place is ``{"section_id", "document_id", "cited_as", "passage", "heading", "anchor", "link_basis"}``: ``passage`` is the
    place of the paragraph among the document's passages, and ``link_basis`` is ``publisher_link`` when the document links the
    section at Lovdata, else ``cited_in_text``. A citation left out is ``{"cited_as", "passage", "reason"}``.
    """
    out = Read()
    sources.own = {}
    sources.own = _own_names(document.get("names", ()), sources)
    day = max((d for d in (document.get("document_date"), document.get("last_changed")) if d), default=None)
    for i, p in enumerate(document["passages"]):
        where = {"passage": i, "heading": p["heading"], "anchor": p["anchor"]}
        by_link: dict[str, str] = {}  # section -> the words of the document's own link to it at Lovdata
        for link in p["links"]:
            act, number = act_of(link["href"], sources), _SECTION_IN_HREF.search(link["href"])
            keys = sources.at(act, number["number"]) if act and number else []
            if len(keys) == 1 and re.search(rf"(?<![\d-]){re.escape(number['number'])}(?![\d-])", link["text"]):  # type: ignore[index]
                by_link.setdefault(keys[0], link["text"])
        read_here: set[str] = set()
        for m in sources.mentions(p["text"]):
            if "§" not in m.text:
                continue
            keys, reason = _reason(m, sources, day)
            if reason:
                out.left.append({"cited_as": m.text, "passage": i, "reason": reason})
            read_here.update(keys)
            out.places += [{"section_id": k, "document_id": sources.sections[k]["document_id"], "cited_as": m.text, **where,
                            "link_basis": "publisher_link" if k in by_link else "cited_in_text"} for k in keys]
        out.places += [{"section_id": k, "document_id": sources.sections[k]["document_id"], "cited_as": words, **where, "link_basis": "publisher_link"}
                       for k, words in by_link.items() if k not in read_here]
    return out


def sources_of(documents: Iterable[Mapping[str, Any]], sections: Iterable[Mapping[str, Any]]) -> Names:
    return Names.of(documents, sections)  # type: ignore[return-value]


__all__ = ["METHOD", "METHOD_VERSION", "REASONS", "Names", "Read", "act_of", "read", "sources_of"]
