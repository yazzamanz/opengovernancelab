"""Sections of current law whose words put a duty on a kommune or fylkeskommune (issue #90).

The reader looks for one thing: a kommune or fylkeskommune as the subject, right beside a verb of duty.
"Kommunen skal sørge for …", "… skal kommunen tilby …", "Fylkeskommunen har ansvaret for …". It reads the
words and nothing else. It does not know what the duty is about, and it does not know whether the sentence is
an exception, a condition or a prohibition, except that it marks a "not" right after the verb.

What comes out is a list of candidate sections for an editor. It is not a list of services, and no record
here is a link. A section that is not marked may still put a duty on a kommune: the law may say "the owner of
the school", "the child welfare service" or "the one who runs the kindergarten", and this reader does not know
that those are a kommune. How often it is right, and how much it misses, is counted in
``core/ontology/lab/run_duty_pattern_test.py``.

Only laws are read (Lovdata's folder ``nl``), and not acts that only change, repeal or put into force other
laws. A section the pack marks as repealed is not read.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from ..lawgraph import act_kind_of, collection_of

RECORD_TYPE = "kommune_duty_section"
METHOD = "subject_beside_duty_verb"
METHOD_VERSION = 1

_KOMMUNE = r"kommun(?:en|ane|ene|ar|er)"
_SUBJECT = rf"(?:fylkes)?{_KOMMUNE}"
# "kommunen og fylkeskommunen", "kommunar og fylkeskommunar", "kommunen eller fylkeskommunen"
_SUBJECTS = rf"\b{_SUBJECT}(?:\s+(?:og|eller)\s+{_SUBJECT})?"
_DUTY = r"(?:skal|pliktar|plikter|har\s+(?:ansvar|ansvaret|plikt)|må\s+(?:sørge|sørgje))"
_SUBJECT_FIRST_RE = re.compile(rf"{_SUBJECTS}\s+{_DUTY}\b", re.IGNORECASE)
# Norwegian puts the verb second: "Dersom …, skal kommunen …", "Etter søknad pliktar fylkeskommunen …".
_VERB_FIRST_RE = re.compile(rf"\b(?:skal|pliktar|plikter|må)\s+{_SUBJECTS}\b", re.IGNORECASE)
_NOT_RE = re.compile(r"^\s+(?:ikke|ikkje)\b", re.IGNORECASE)
_RIGHT_RE = re.compile(r"\bhar\s+(?:rett|krav)\s+(?:til|på)\b|\bhar\s+rett\s+og\s+plikt\b", re.IGNORECASE)
_LEVEL_RE = re.compile(rf"(fylkes)?{_KOMMUNE}", re.IGNORECASE)
_SENTENCE_END_RE = re.compile(r"(?<=[a-zæøå)»]{2}[.;])\s+(?=[A-ZÆØÅ«])")

# Words that tell Nynorsk from Bokmål. Used to report the two apart, never to decide a match.
_NYNORSK = frozenset("ikkje frå eit dei kva berre kommunane fylkeskommunane kommunar tenester tenesta nokon noko ein "
                     "høve eigen eige eigne heile meir sjølv vere vert verte gjev òg".split())
_BOKMAL = frozenset("ikke fra et de hva bare kommunene fylkeskommunene tjenester tjenesten noen noe en egen eget egne hele mer selv "
                    "være blir bli gir også".split())
_WORD_RE = re.compile(r"[a-zæøåò]+", re.IGNORECASE)


def variety(text: str) -> str:
    """``nn``, ``nb`` or ``unclear``, from marker words. A count of words, good enough to report two groups apart."""
    words = Counter(w.lower() for w in _WORD_RE.findall(text))
    nynorsk = sum(words[w] for w in _NYNORSK - _BOKMAL)
    bokmal = sum(words[w] for w in _BOKMAL - _NYNORSK)
    if nynorsk >= 2 and nynorsk > 2 * bokmal:
        return "nn"
    if bokmal >= 2 and bokmal > 2 * nynorsk:
        return "nb"
    return "unclear"


def sentence_around(text: str, start: int, end: int) -> str:
    """The sentence the match stands in, as written."""
    begin = 0
    for boundary in _SENTENCE_END_RE.finditer(text):
        if boundary.end() <= start:
            begin = boundary.end()
        elif boundary.start() >= end:
            return text[begin:boundary.start()].strip()
    return text[begin:].strip()


def _levels(words: str) -> list[str]:
    found = {"fylkeskommune" if match.group(1) else "kommune" for match in _LEVEL_RE.finditer(words)}
    return sorted(found)


def duty_statements(text: str) -> list[dict[str, Any]]:
    """Every place in one piece of text where a kommune stands beside a verb of duty."""
    found: list[dict[str, Any]] = []
    for order, pattern in (("subject_first", _SUBJECT_FIRST_RE), ("verb_first", _VERB_FIRST_RE)):
        for match in pattern.finditer(text):
            found.append({
                "words": match.group(0),
                "order": order,
                "levels": _levels(match.group(0)),
                "followed_by_not": bool(_NOT_RE.match(text[match.end():])),
                "sentence": sentence_around(text, match.start(), match.end()),
                "_start": match.start(),
            })
    found.sort(key=lambda s: s["_start"])
    return [{k: v for k, v in s.items() if k != "_start"} for s in found]


def states_a_right(text: str) -> bool:
    """True when the text says someone "har rett til" or "har krav på" something."""
    return bool(_RIGHT_RE.search(text))


def names_a_kommune(text: str) -> bool:
    return bool(re.search(r"kommun", text, re.IGNORECASE))


def section_texts(nodes: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The laws that are read, their sections, and each section's paragraphs in order."""
    laws: dict[str, Mapping[str, Any]] = {}
    sections: dict[str, Mapping[str, Any]] = {}
    chapters: dict[str, str] = {}
    paragraphs: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    left_out: Counter[str] = Counter()
    for node in nodes:
        kind = node["type"]
        if kind == "law":
            if collection_of(node) != "nl":
                left_out["law_outside_folder_nl"] += 1
            elif act_kind_of(node):
                left_out[act_kind_of(node)] += 1
            else:
                laws[node["id"]] = node
        elif kind == "section":
            sections[node["id"]] = node
        elif kind == "chapter":
            chapters[node["id"]] = node.get("title") or ""
        elif kind == "paragraph" and node.get("text"):
            paragraphs[node["section_id"]].append((int(node.get("ordinal") or 0), node.get("kind") or "", node["text"]))
    read: dict[str, dict[str, Any]] = {}
    repealed = 0
    for section_id, section in sections.items():
        if section.get("law_id") not in laws:
            continue
        if section.get("status") != "in_force":
            repealed += 1
            continue
        read[section_id] = {
            "section": section, "law": laws[section["law_id"]], "chapter_title": chapters.get(section.get("chapter_id") or "", ""),
            "paragraphs": sorted(paragraphs.get(section_id, [])),
        }
    return {"sections": read, "laws": laws, "laws_left_out": dict(left_out), "sections_not_in_force": repealed}


def text_of(entry: Mapping[str, Any]) -> str:
    return " ".join(text for _, _, text in entry["paragraphs"])


def candidate(section_id: str, entry: Mapping[str, Any]) -> dict[str, Any] | None:
    """The record for one section, or None when no paragraph of it has the words."""
    statements = []
    for ordinal, kind, text in entry["paragraphs"]:
        for statement in duty_statements(text):
            statements.append({"paragraph": ordinal, "paragraph_kind": kind, **statement})
    if not statements:
        return None
    section, law, text = entry["section"], entry["law"], text_of(entry)
    return {
        "id": "kommune_duty:" + section_id.split(":", 1)[1],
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
        "levels": sorted({level for s in statements for level in s["levels"]}),
        "statements": statements,
        "every_statement_followed_by_not": all(s["followed_by_not"] for s in statements),
        "also_states_a_right": states_a_right(text),
        "variety_from_words": variety(text),
        "review_status": "unreviewed",
    }


def candidates(nodes: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Every candidate section in a law graph, and a count of what was read."""
    texts = section_texts(nodes)
    records = [record for section_id, entry in sorted(texts["sections"].items()) if (record := candidate(section_id, entry))]
    by_law = Counter(r["law"] for r in records)
    report = {
        "type": "kommune_duty_sections_report",
        "method": METHOD,
        "method_version": METHOD_VERSION,
        "laws_read": len(texts["laws"]),
        "laws_left_out": texts["laws_left_out"],
        "sections_read": len(texts["sections"]),
        "sections_not_in_force_left_out": texts["sections_not_in_force"],
        "sections_that_name_a_kommune": sum(names_a_kommune(text_of(e)) for e in texts["sections"].values()),
        "candidate_sections": len(records),
        "laws_with_a_candidate": len(by_law),
        "by_level": dict(Counter("+".join(r["levels"]) for r in records)),
        "by_variety": dict(Counter(r["variety_from_words"] for r in records)),
        "by_order": dict(Counter(order for r in records for order in sorted({s["order"] for s in r["statements"]}))),
        "also_states_a_right": sum(r["also_states_a_right"] for r in records),
        "every_statement_followed_by_not": sum(r["every_statement_followed_by_not"] for r in records),
        "laws_with_most_candidates": [
            {"law": law, "title": (texts["laws"][law].get("short_title") or texts["laws"][law].get("title")), "sections": n}
            for law, n in sorted(by_law.items(), key=lambda item: (-item[1], item[0]))[:15]
        ],
        "what_a_candidate_is": "A section whose text has a kommune or fylkeskommune beside a verb of duty. An editor's queue, not a list of services and not a link.",
    }
    return {"records": records, "report": report, "texts": texts}
