"""Which sections a public body's document names, read from the document's own words and links (issue #152).

A document (a rundskriv, a veileder) comes as pages of passages. Two things in a passage can tie the page to a section:

- **a link to the section at Lovdata** (``publisher_link``): the publisher's own, with the law's date and number in it;
- **a citation in the text** (``cited_in_text``), "opplæringsloven § 4-1", read by this repository's citation reader
  (``modeltext.Sources.mentions``). A program found it, so it is a suggestion and not reviewed.

**Only a citation that names its law is read**, with the sections joined straight to it: "opplæringsloven § 4-1 andre ledd og
§ 9-1" is two sections of one law. Any other bare "§ 8" is counted and not tied, also when a law was named earlier.

**A number is read as it was when the page was last changed.** Laws are replaced and renumbered: a page from 2015 that
says "barnehagelova § 19" means the section that is § 30 today, and "opplæringsloven § 2-1" from 2018 is in an act that
is no longer in the data. So a page is not tied to a section when, after the page was last changed,

- the law or regulation took effect (``document_newer_than_page``), or
- the section was added or got its number, as Lovdata's note under it says; or another section says that it had this number
  until then; or the section was changed on a day when ``WIDE_RENUMBERING`` or more sections of the law got new numbers
  (``section_moved_since``). In barnehageloven 29 did on 1 January 2021. § 10 got other content that day, and its note says
  only that it was changed.

Notes under regulations are not read by the build, so for a regulation only the first is known. A section that was
changed later but kept its number is tied, and the row carries the date of the latest change (``section_changed_since``).

**Two more places are not tied.** "Økonomiforskriften til barnehageloven § 7" is § 7 of the regulation, not of the act, and
"forskrift til opplæringsloven § 3-2" can be either (``regulation_under_the_law``). A repealed section inside a range
("§§ 7-35 til 7-46") has no rule to explain (``section_repealed``).

Whatever is not tied is counted by reason. Nothing is guessed.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from ogl_ontology.ids.citation import name_key

from .inforce import read as read_in_force
from .modeltext import Sources

METHOD = "section_named_in_a_public_bodys_document"
METHOD_VERSION = 3  # the count of how often it is right is in core/ontology/lab/guidance_links_test

MONTHS = {m: n for n, months in enumerate(("jan januar", "feb februar", "mars mar", "apr april", "mai", "juni", "juli", "aug august", "sep sept september",
                                           "okt oktober", "nov november", "des desember"), start=1) for m in months.split()}
_DATE = r"(\d{1,2})\.?\s+([a-zæøå]+)\.?\s+(\d{4})"
# An act in a note: "19 juni 2020 nr. 91". A resolution's date ("iflg. res. 11 des 2020 nr. 2710") is not one.
_ACT = re.compile(rf"(?<!res\. )(?<!res\.)\b{_DATE}\s+nr\.?\s*\d+", re.IGNORECASE)
_COMMENCES = re.compile(rf"(?:ikr\.|i\s+kraft)\s+(?:fra\s+)?{_DATE}", re.IGNORECASE)
_ADDED = re.compile(r"(?:tilføy[ed]\w*|føy[ed]\w*\s+til|satt\s+inn)\b[^\d(]*$", re.IGNORECASE)
_MOVED = re.compile(r"tidl(?:igere|egare)\s+(?:§|kap)|svarer\s+til\s+tidl|flytt[ea]\w*|(?:endret|endra|nytt)\s+paragrafnummer|nummer\s+fr[aå]", re.IGNORECASE)
_FORMER = re.compile(r"tidl(?:igere|egare)\s+§§?\s*(\d+(?:-\d+)*\s?[a-zæøå]?(?!\w)(?:\s*(?:,|og)\s*\d+(?:-\d+)*\s?[a-zæøå]?(?!\w))*)", re.IGNORECASE)
WIDE_RENUMBERING = 10  # sections of one law that got new numbers on one day
_LOVDATA = re.compile(r"^https?://(?:www\.)?lovdata\.no/(?:dokument/)?(?:[A-Z]{2,4}/)?(?P<kind>lov|forskrift)/(?P<id>\d{4}-\d{2}-\d{2}(?:-\d+)?)(?P<rest>[/?#].*)?$", re.IGNORECASE)
_LINKED_SECTION = re.compile(r"^(?:/[^#§%]*#|/)(?:§|%C2%A7)\s*(?P<number>\d+(?:-\d+)*\s?[a-zæøå]?)$", re.IGNORECASE)
# What may stand between a section and the next one of the same law: joining words, and the part of the section before them.
_JOINED = re.compile(r"(?:\s|,|(?:og|eller|samt|til|jfr?)(?!\w)\.?|(?:første|fyrste|andre|annet|tredje|fjerde|femte|sjette|sjuende|siste|\d+\.)\s+(?:ledd|punktum)(?!\w)"
                     r"|(?:bokstav|litra)\s+[a-zæøå](?!\w)|nr\.?\s*\d+)*", re.IGNORECASE)
_REGULATION_UNDER = re.compile(r"\w*forskrift\w*\s+(?:til|etter|under)\s+$", re.IGNORECASE)  # before the name of an act
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÆØÅ«])")
_BINDING = re.compile(r"\b(?:bindende|bindande)\b", re.IGNORECASE)
_DOCUMENT_ITSELF = re.compile(r"\b(?:rundskriv|veileder|veiledning|rettleiar|rettleiing|retningslinj)\w*", re.IGNORECASE)


def _iso(day: str, month: str, year: str) -> str | None:
    number = MONTHS.get(month.lower())
    return f"{year}-{number:02d}-{int(day):02d}" if number else None


def note_dates(note: str) -> tuple[list[str], list[str], dict[str, set[str]]]:
    """The days a note under a section names: when the section was changed, when it was added or got its number, and of
    those the days when it was moved, with the numbers the note says it had before.

    A change counts from the day it took effect when the note gives one, else from the act's own date.
    """
    acts = list(_ACT.finditer(note))
    changed, placed, moved = [], [], {}
    for n, act in enumerate(acts):
        after = note[act.end():acts[n + 1].start() if n + 1 < len(acts) else len(note)]
        # "Endres ved lov ..." after this act is of the next one, and says nothing of this.
        own = re.split(r"\.\s+(?=[A-ZÆØÅ])(?!Nr)", after, maxsplit=1)[0] if ")" not in after else after[:after.rindex(")") + 1]
        commences = _COMMENCES.search(own)
        day = (_iso(*commences.groups()) if commences else None) or _iso(*act.groups())
        if day is None:
            continue
        changed.append(day)
        if _MOVED.search(own):
            numbers = {re.sub(r"\s+", "", n).lower() for found in _FORMER.finditer(own) for n in re.split(r",|og", found[1])}
            moved.setdefault(day, set()).update(numbers)
        elif _ADDED.search(note[acts[n - 1].end() if n else 0:act.start()]):
            placed.append(day)
    return changed, placed + list(moved), moved


def binding_words(passages: Iterable[Mapping[str, Any]]) -> str | None:
    """The first sentence in which a document itself says whether it is binding, word for word. None when no sentence does."""
    for passage in passages:
        for sentence in _SENTENCE.split(passage["text"]):
            if _BINDING.search(sentence) and _DOCUMENT_ITSELF.search(sentence):
                return sentence
    return None


def _with_letter(words: str, text: str, end: int, number: str) -> str:
    """The citation with the letter of its last section, when the page writes it after a space: "§ 14 a"."""
    letter = re.match(r"\s([a-zæøå])(?!\w)", text[end:], re.IGNORECASE)
    return words + letter[0] if letter and number.endswith(letter[1].lower()) and not words.lower().endswith((letter[1].lower(), " " + letter[1].lower())) else words


class Linker:
    """Ties pages to sections of one build. ``not_tied`` counts what was not, by reason; ``refused`` lists the places where
    the number was found in the build and the page is still not tied to it, as (reason, section, words, heading)."""

    def __init__(self, documents: Iterable[Mapping[str, Any]], sections: Iterable[Mapping[str, Any]], changes: Iterable[Mapping[str, Any]]):
        self.sources = Sources.of(documents, sections)
        self.moved: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))   # law -> day -> the sections that got new numbers
        self.former: dict[tuple[str, str], set[str]] = defaultdict(set)  # (law, number) -> the days on which another section gave it up
        self.notes: dict[str, set[str]] = defaultdict(set)
        for change in changes:
            if change["section_id"] and change["note"]:
                if change["note"] not in self.notes[change["section_id"]]:
                    self.notes[change["section_id"]].add(change["note"])
                    for day, numbers in note_dates(change["note"])[2].items():
                        self.moved[change["document_id"]][day].add(change["section_id"])
                        for number in numbers:
                            self.former[change["document_id"], number].add(day)
        self.not_tied: Counter[str] = Counter()
        self.refused: list[tuple[str, str, str, str | None]] = []
        self.places: dict[str, list[tuple[str, Mapping[str, Any]]]] = defaultdict(list)  # section -> where the last page read names it

    def _moment(self, section: str, page_day: str) -> tuple[str | None, str | None]:
        """Why a page last changed on ``page_day`` cannot be tied to the section, or the day the section was last changed after it."""
        document = self.sources.documents[self.sources.sections[section]["document_id"]]
        # valid_from is empty for an act with several dates ("2023-01-01, 2023-07-01, Kongen bestemmer"); the earliest counts.
        if (document.get("valid_from") or "") > page_day or read_in_force(document.get("date_in_force_raw"), page_day)["state"] == "not_in_force":
            return "document_newer_than_page", None
        today = document.get("in_force_as_of") or "9999"
        number = re.sub(r"\s+", "", self.sources.sections[section]["number"]).lower()
        if any(page_day < day <= today for day in self.former.get((document["id"], number), ())):
            return "section_moved_since", None
        wide = {day for day, moved in self.moved.get(document["id"], {}).items() if len(moved) >= WIDE_RENUMBERING}
        later: list[str] = []
        for note in self.notes.get(section, ()):
            changed, placed, _ = note_dates(note)
            if any(page_day < day <= today for day in (*placed, *wide.intersection(changed))):
                return "section_moved_since", None
            later += [day for day in changed if page_day < day <= today]
        return None, max(later, default=None)

    def _document(self, documents: tuple[str, ...], name: str, names: Mapping[str, str]) -> str | None:
        """The one document a name gives. An act that is not in force yet does not share a name with the one that is."""
        if own := names.get(name_key(name)):
            return own if own in self.sources.documents else None
        if len(documents) > 1:
            documents = tuple(d for d in documents if self.sources.documents[d].get("in_force_state") != "not_in_force")
        return documents[0] if len(documents) == 1 else None

    def _named(self, passage: Mapping[str, Any], names: Mapping[str, str]) -> Iterable[tuple[str, str | None, tuple[str, ...], str]]:
        """(basis, document, numbers, words) for each place the passage names; the document is None with the reason counted."""
        other_law = []
        for link in passage.get("links", ()):
            if not (target := _LOVDATA.match(link["href"])):
                continue
            document = ("law:" if target["kind"].lower() == "lov" else "forskrift:") + target["id"]
            if document.count("-") == 2:  # an act Lovdata writes without a number has number 0 in the build (LOV-1967-02-10)
                document += "-0"
            if number := _LINKED_SECTION.match(target["rest"] or ""):
                if document in self.sources.documents:
                    yield "publisher_link", document, (number["number"],), link["text"]
                else:
                    self.not_tied["document_not_in_build"] += 1
            other_law.append((link["text"], document))
        text, start, end, document, basis = passage["text"], 0, -1, None, ""  # of the last citation, and what it was tied to
        for mention in self.sources.mentions(text):
            if not mention.numbers:
                continue
            if not mention.named and mention.readable and document and end <= mention.start and _JOINED.fullmatch(text, end, mention.start):
                end = mention.end
                yield basis, document, mention.numbers, _with_letter(text[start:end], text, end, mention.numbers[-1])
                continue
            start, end, document = mention.start, mention.end, None
            if not mention.named:
                self.not_tied["no_law_named_beside_it"] += 1
            elif not mention.readable:
                self.not_tied["citation_not_read"] += 1
            elif not mention.documents and name_key(mention.law) not in names:
                self.not_tied["document_not_in_build"] += 1
            elif (document := self._document(mention.documents, mention.law, names)) is None:
                self.not_tied["name_shared_by_documents"] += 1
            elif any(mention.text in words and linked != document for words, linked in other_law):
                self.not_tied["its_link_goes_to_another_law"] += 1
                document = None
            else:
                basis = "regulation_under_the_law" if document.startswith("law:") and _REGULATION_UNDER.search(text, 0, start) else "cited_in_text"
                yield basis, document, mention.numbers, _with_letter(mention.text, text, end, mention.numbers[-1])

    def tie(self, passages: Iterable[Mapping[str, Any]], page_day: str | None, names: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
        """One row for each section the page names: the first place it does, and the publisher's own link before a citation.

        ``names`` holds what the publisher means by a name that another document of the build carries. After it,
        ``self.places`` has every place the page names each of them, as (the words of the citation, the passage), in the page's order.
        """
        found: dict[str, dict[str, Any]] = {}
        self.places.clear()
        for passage in passages:
            for basis, document, numbers, words in self._named(passage, names or {}):
                for number in numbers:
                    at = self.sources.at(document, number) if document else []
                    if len(at) != 1:
                        self.not_tied["number_shared_by_sections" if at else "section_not_in_build"] += 1
                        continue
                    if page_day is None:
                        self.not_tied["page_without_a_date"] += 1
                        continue
                    reason, changed = self._moment(at[0], page_day)
                    if basis == "regulation_under_the_law":
                        reason = basis
                    elif self.sources.sections[at[0]].get("status") == "repealed":
                        reason = reason or "section_repealed"
                    if reason:
                        self.not_tied[reason] += 1
                        self.refused.append((reason, at[0], words, passage["heading"]))
                        continue
                    if at[0] not in found or (basis == "publisher_link" and found[at[0]]["link_basis"] != basis):
                        found[at[0]] = {"section_id": at[0], "document_id": document, "link_basis": basis, "cited_as": words, "section_changed_since": changed,
                                        "heading": passage["heading"], "anchor": passage["anchor"]}
                    self.places[at[0]].append((words, passage))
        return list(found.values())
