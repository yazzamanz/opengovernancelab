"""Sections of current law whose words give someone a right (issue #92).

The duty reader beside this one finds "kommunen skal". It cannot find a section that gives a person a right and
never names the kommune: "De som ikke kan sørge for sitt livsopphold …, har krav på økonomisk stønad." This
reader looks for the words of a right: "har rett til", "har krav på", "har rett og plikt til", and "rett til"
standing alone in the text or in the section's heading.

A right can be against anyone: an employer, a court, the state. The words do not say who must give what the
right is to. So each record also says how much the law around the section speaks of the kommune: how many of
the law's sections the duty reader marks, and whether this section names a kommune. A section is a
``candidate`` for the editor of the service list when it has the words of a right, not only in a denial, and
the law has at least three duty sections or the section itself names a kommune. Three, because one stray
"kommunen skal" stands in laws that are not about what a kommune gives: arveloven, tvisteloven and skatteloven
have one each. The number was set from counts per law, before any section was judged.

A candidate is a section for an editor to read. It is not a service, and no record here is a link. How often
a candidate is a right a kommune must meet is counted in ``core/ontology/lab/run_right_pattern_test.py``.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from . import kommune_beside_duty_verb, section_texts, sentence_around, text_of, variety

RECORD_TYPE = "right_section"
METHOD = "words_of_a_right"
METHOD_VERSION = 1
MIN_DUTY_SECTIONS_IN_LAW = 3

# "har rett til", "har også rett til", "har etter søknad krav på", "har rett og plikt til"
_HAS_RE = re.compile(r"\bhar\b(?:\s+(?!ikke\b|ikkje\b)[\wæøåÆØÅ-]+){0,3}?\s+(?:rett\s+og\s+plikt\s+til|(?:rett|krav)\s+(?:til|på))\b", re.IGNORECASE)
_HAS_NOT_RE = re.compile(r"\bhar\s+(?:ikke|ikkje)\s+(?:\w+\s+)?(?:rett|krav)\s+(?:til|på)\b", re.IGNORECASE)
_NAMED_RE = re.compile(r"\b(?:rett(?:en)?\s+til|krav\s+på)\b", re.IGNORECASE)
# The word kommune, not "kommunikasjon".
_KOMMUNE_RE = re.compile(r"\b(?:fylkes)?kommun(?:e|en|ens|er|ene|enes|ar|ane|al|ale|alt)\b", re.IGNORECASE)
FORMS = ("has_a_right", "names_a_right", "in_heading", "denies_a_right")


def _duty_section(entry: Mapping[str, Any]) -> bool:
    """Whether version 1 of the duty reader marks the section. This reader was measured with that version (issue #92),
    and a duty reader that marks more would change which rights are candidates without anyone counting them again."""
    return any(kommune_beside_duty_verb(text) for _, _, text in entry["paragraphs"])


def names_a_kommune(text: str) -> bool:
    return bool(_KOMMUNE_RE.search(text))


def right_statements(text: str) -> list[dict[str, Any]]:
    """Every place in one piece of text with the words of a right. A place is reported once, under its strongest form."""
    found: list[tuple[int, int, str]] = [(m.start(), m.end(), "has_a_right") for m in _HAS_RE.finditer(text)]
    found += [(m.start(), m.end(), "denies_a_right") for m in _HAS_NOT_RE.finditer(text)]
    covered = [(start, end) for start, end, _ in found]
    for match in _NAMED_RE.finditer(text):
        if not any(start <= match.start() < end for start, end in covered):
            found.append((match.start(), match.end(), "names_a_right"))
    return [{"words": text[start:end], "form": form, "sentence": sentence_around(text, start, end)} for start, end, form in sorted(found)]


def right_section(section_id: str, entry: Mapping[str, Any], duty_sections_in_law: int) -> dict[str, Any] | None:
    """The record for one section, or None when neither its text nor its heading has the words of a right."""
    statements = []
    for ordinal, kind, text in entry["paragraphs"]:
        for statement in right_statements(text):
            statements.append({"paragraph": ordinal, "paragraph_kind": kind, **statement})
    section, law, text = entry["section"], entry["law"], text_of(entry)
    heading = str(section.get("title") or "")
    forms = {s["form"] for s in statements}
    if _NAMED_RE.search(heading):
        forms.add("in_heading")
    if not forms:
        return None
    names = names_a_kommune(text) or names_a_kommune(heading)
    gives = bool(forms - {"denies_a_right"})
    return {
        "id": "right:" + section_id.split(":", 1)[1],
        "type": RECORD_TYPE,
        "method": METHOD,
        "method_version": METHOD_VERSION,
        "section": section_id,
        "section_number": section.get("number"),
        "section_title": section.get("title"),
        "chapter_title": entry["chapter_title"] or None,
        "law": law["id"],
        "law_title": law.get("short_title") or law.get("title"),
        "eli": law.get("eli"),
        "forms": [form for form in FORMS if form in forms],
        "statements": statements,
        "names_a_kommune": names,
        "kommune_duty_sections_in_law": duty_sections_in_law,
        "also_marked_by_the_duty_reader": _duty_section(entry),
        "candidate": gives and (duty_sections_in_law >= MIN_DUTY_SECTIONS_IN_LAW or names),
        "variety_from_words": variety(text),
        "review_status": "unreviewed",
    }


def rights(nodes: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Every section with the words of a right in a law graph, and a count of what was read."""
    texts = section_texts(nodes)
    duty = {section_id for section_id, entry in texts["sections"].items() if _duty_section(entry)}
    in_law = Counter(texts["sections"][section_id]["law"]["id"] for section_id in duty)
    records = [record for section_id, entry in sorted(texts["sections"].items())
               if (record := right_section(section_id, entry, in_law[entry["law"]["id"]]))]
    chosen = [r for r in records if r["candidate"]]
    by_law = Counter(r["law"] for r in chosen)
    report = {
        "type": "right_sections_report",
        "method": METHOD,
        "method_version": METHOD_VERSION,
        "laws_read": len(texts["laws"]),
        "sections_read": len(texts["sections"]),
        "sections_with_the_words_of_a_right": len(records),
        "by_form": {form: sum(form in r["forms"] for r in records) for form in FORMS},
        "candidate_sections": len(chosen),
        "candidates_by_form": {form: sum(form in r["forms"] for r in chosen) for form in FORMS},
        "candidates_that_name_a_kommune": sum(r["names_a_kommune"] for r in chosen),
        "candidates_also_marked_by_the_duty_reader": sum(r["also_marked_by_the_duty_reader"] for r in chosen),
        "laws_with_a_candidate": len(by_law),
        "sections_marked_by_the_duty_reader": len(duty),
        "sections_marked_by_either_reader": len(duty | {r["section"] for r in chosen}),
        "laws_with_most_candidates": [
            {"law": law, "title": (texts["laws"][law].get("short_title") or texts["laws"][law].get("title")), "sections": n,
             "kommune_duty_sections_in_law": in_law[law]}
            for law, n in sorted(by_law.items(), key=lambda item: (-item[1], item[0]))[:15]
        ],
        "what_a_candidate_is": "A section with the words of a right, in a law where the duty reader marks at least three sections, or that names a kommune itself. "
                               "An editor's queue, not a list of services and not a link.",
    }
    return {"records": records, "report": report, "texts": texts, "duty_sections": duty, "duty_sections_in_law": in_law}
