"""Sections of current law whose words put a duty on a kommune or fylkeskommune (issues #90 and #254).

The reader knows five forms. Each statement says in ``form`` which one it is.

- ``kommune``: a kommune or fylkeskommune as the subject, right beside a verb of duty. "Kommunen skal sørge
  for …", "… skal kommunen tilby …", "Fylkeskommunen har ansvaret for …". This is all version 1 read.
- ``body``: a body or service of the kommune in the same place. "Kommunestyret skal selv vedta …",
  "… skal barnevernstjenesten utarbeide …". The bodies are a fixed list, ``_BODIES``.
- ``shared``: a kommune named first in a list of subjects. "Kommunen og staten skal …".
- ``passive``: a passive that names the kommune or body as the one who acts. "… skal besørges av kommunen".
- ``present``: a sentence that opens with the kommune and a verb of giving, paying or carrying out.
  "Kommunen sørger for …". Verbs of deciding ("avgjør", "fastsetter") are not read.

It reads the words and nothing else. It does not know what the duty is about, and it does not know whether the
sentence is an exception, a condition or a prohibition, except that it marks a "not" right after the verb.
"Kan" is a power and is never read.

What comes out is a list of candidate sections for an editor. It is not a list of services, and no record
here is a link. A section that is not marked may still put a duty on a kommune: a passive that names nobody
("Det skal utarbeides en plan") leaves it to the rest of the law who must act, and a law may say "the owner of
the school". How often the reader is right, and how much it misses, is counted in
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
METHOD_VERSION = 2
FORMS = ("kommune", "body", "shared", "passive", "present")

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

# Bodies and services that are the kommune's or the fylkeskommune's wherever current law names them, but for the
# laws in _BODY_NOT_IN. Left out on purpose: skoleeier (may be private), helse- og omsorgstjenesten alone (may be
# the state's), valgstyret, kommunelegen and oppfølgingstenesta (nobody has read the sections that name them).
_KOMMUNE_BODY = (r"kommunestyre(?:t|ne|r)?|formannskapet|kommunedirektøren|kommunerådet|kontrollutvalget|planmyndigheten|"
                 r"planstyresmakta|barnevernstjenesten|barneverntjenesten|barnevernstenesta|sosialtjenesten")
_FYLKE_BODY = r"fylkesting(?:et|ene|a)?|fylkesutvalget|fylkesrådet"
_BODY = rf"(?:{_KOMMUNE_BODY}|{_FYLKE_BODY})"
_KOMMUNELOVEN = "law:2018-06-22-83"
# Other laws use the same word for a body of the state or of the Nordic Council of Ministers.
_BODY_ONLY_IN = {"kontrollutvalget": frozenset({_KOMMUNELOVEN})}
_BODY_NOT_IN = {"formannskapet": frozenset({"law:1962-03-23-2"})}
_BODY_LEVEL_RE = re.compile(rf"\b(?:(?P<fylke>{_FYLKE_BODY})|(?P<kommune>{_KOMMUNE_BODY}))\b", re.IGNORECASE)

_BODY_FIRST_RE = re.compile(rf"\b{_BODY}(?:\s+(?:og|eller)\s+{_BODY})?(?:\s+(?:selv|sjølv))?\s+{_DUTY}\b", re.IGNORECASE)
_VERB_BODY_RE = re.compile(rf"\b(?:skal|pliktar|plikter|må)\s+{_BODY}(?:\s+(?:og|eller)\s+{_BODY})?\b", re.IGNORECASE)
_SHARED_RE = re.compile(rf"\b{_SUBJECT}(?:,\s+[\wæøåÆØÅ-]+)*\s+og\s+[\wæøåÆØÅ-]+\s+{_DUTY}\b", re.IGNORECASE)
_BEARER = rf"(?:{_SUBJECT}|{_BODY})"
_PASSIVE_RE = re.compile(rf"\bskal\s+(?:[\wæøåÆØÅ-]+\s+){{0,5}}?[\wæøåÆØÅ-]+(?:es|as|ast)\s+av\s+{_BEARER}\b", re.IGNORECASE)
_PRESENT_RE = re.compile(
    r"(?:^|(?<=[.;:)]\s))(?:Fylkesk|K)ommun(?:en|ane|ene)\s+"
    r"(?:sørger|sørgjer|syter|dekker|dekkjer|betaler|betalar|bærer|ber|finansierer|tilbyr|skaffer|organiserer|gjennomfører|"
    r"rapporterer|fører\s+(?:\w+\s+)?tilsyn|(?:gir|gjev)(?!\s+(?:\w+\s+)?(?:løyve|tillatelse)))\b")

# The word before a body that shows it is not the subject of a main clause: "med bistand fra barnevernstjenesten
# skal …", "i kommunestyret skal …", "for at barnevernstjenesten skal kunne …", "dersom kommunerådet skal …".
_NOT_A_SUBJECT_RE = re.compile(r"\b(?:av|etter|for|fra|frå|hos|hjå|i|med|mellom|mot|om|overfor|på|til|under|ved|"
                               r"at|dersom|hvis|når|som)\s+(?:den\s+|det\s+|de\s+)?$", re.IGNORECASE)
_SUBORDINATE_RE = re.compile(r"\b(?:at|dersom|hvis|når|om|som)\b", re.IGNORECASE)
# What follows when the body is the one something is done to or given ("skal kommunedirektøren varsles").
_DONE_TO_RE = re.compile(r"^\s+(?:(?:også|selv|sjølv|alltid|straks)\s+)?(?:få|kunne|[\wæøåÆØÅ-]+(?:es|as|ast)|gis|gjevast|bli|verte?)\b", re.IGNORECASE)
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
    found |= {"fylkeskommune" if match.group("fylke") else "kommune" for match in _BODY_LEVEL_RE.finditer(words)}
    return sorted(found)


# Election boards for a district of a Storting or a Sameting election. They are not a kommune's, and neither is riksvalgstyret.
_OTHER_BOARD_RE = re.compile(r"\b(distrikts|opptellings)valgstyre", re.IGNORECASE)


def other_boards_named(words: str) -> list[str]:
    """The election boards the words name that are not a kommune's or a fylkeskommune's (issue #632)."""
    return sorted({match.group(1).lower() + "valgstyret" for match in _OTHER_BOARD_RE.finditer(words)})


def levels_named(words: str) -> list[str]:
    """The levels any words name, by the letters or by a body this reader knows. Wider than what the reader marks with: "kommunale organer" names a kommune. The boards of ``other_boards_named`` and riksvalgstyret name neither."""
    found = set(_levels(words))
    found |= {"fylkeskommune" if match.group(1) else "kommune" for match in re.finditer(r"(fylkes)?(?:kommun(?!i[ks])|(?<!distrikts)(?<!opptellings)(?<!riks)valgstyre|stemmestyre)", words, re.IGNORECASE)}
    return sorted(found)


def _is_the_kommunes(words: str, law_id: str | None) -> bool:
    """False when the law read uses the body's name for somebody else's body. Without a law, only the plain words count."""
    for match in _BODY_LEVEL_RE.finditer(words):
        name = match.group(0).lower()
        if name in _BODY_ONLY_IN and law_id not in _BODY_ONLY_IN[name] or law_id in _BODY_NOT_IN.get(name, ()):
            return False
    return True


def _clause_before(text: str, start: int) -> str:
    """What stands between the last full stop, comma or colon and the match."""
    return re.split(r"[.,;:]", text[:start])[-1]


def _kommune_matches(text: str) -> list[tuple[re.Match[str], str, str]]:
    return [(match, order, "kommune") for order, pattern in (("subject_first", _SUBJECT_FIRST_RE), ("verb_first", _VERB_FIRST_RE))
            for match in pattern.finditer(text)]


def _other_matches(text: str, law_id: str | None) -> Iterable[tuple[re.Match[str], str, str]]:
    for match in _BODY_FIRST_RE.finditer(text):
        if not _NOT_A_SUBJECT_RE.search(text[:match.start()]) and not _DONE_TO_RE.match(text[match.end():]):
            yield match, "subject_first", "body"
    for match in _VERB_BODY_RE.finditer(text):
        if not _DONE_TO_RE.match(text[match.end():]):
            yield match, "verb_first", "body"
    for match in _SHARED_RE.finditer(text):
        if not _NOT_A_SUBJECT_RE.search(text[:match.start()]) and not _DONE_TO_RE.match(text[match.end():]):
            yield match, "subject_first", "shared"
    for match in _PASSIVE_RE.finditer(text):
        if not _SUBORDINATE_RE.search(_clause_before(text, match.start())) and not _SUBORDINATE_RE.search(match.group(0)):
            yield match, "agent", "passive"
    for match in _PRESENT_RE.finditer(text):
        yield match, "subject_first", "present"


def duty_statements(text: str, law_id: str | None = None) -> list[dict[str, Any]]:
    """Every place in one piece of text that puts a duty on a kommune in one of the forms the reader knows.

    ``law_id`` is the law the text stands in. A few names of bodies mean the kommune's body in one law and another
    body elsewhere, and are read only where the law is known.
    """
    taken = _kommune_matches(text)
    for match, order, form in _other_matches(text, law_id):
        overlaps = any(match.start() < other.end() and other.start() < match.end() for other, _, _ in taken)
        if not overlaps and _is_the_kommunes(match.group(0), law_id):
            taken.append((match, order, form))
    taken.sort(key=lambda t: t[0].start())
    return [{
        "words": match.group(0),
        "order": order,
        "form": form,
        "levels": _levels(match.group(0)),
        "followed_by_not": bool(_NOT_RE.match(text[match.end():])),
        "sentence": sentence_around(text, match.start(), match.end()),
    } for match, order, form in taken]


def kommune_beside_duty_verb(text: str) -> bool:
    """What version 1 of this reader marked: the word kommune or fylkeskommune right beside a verb of duty.

    The rights reader was measured with this rule (``rights.py``) and keeps it until it is measured again.
    """
    return bool(_kommune_matches(text))


def states_a_right(text: str) -> bool:
    """True when the text says someone "har rett til" or "har krav på" something."""
    return bool(_RIGHT_RE.search(text))


def names_a_kommune(text: str) -> bool:
    return bool(re.search(r"kommun", text, re.IGNORECASE))


def names_a_kommune_or_its_body(text: str) -> bool:
    return names_a_kommune(text) or bool(_BODY_LEVEL_RE.search(text))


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
        for statement in duty_statements(text, entry["law"]["id"]):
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
        "by_form": {form: sum(any(s["form"] == form for s in r["statements"]) for r in records) for form in FORMS},
        "by_order": dict(Counter(order for r in records for order in sorted({s["order"] for s in r["statements"]}))),
        "also_states_a_right": sum(r["also_states_a_right"] for r in records),
        "every_statement_followed_by_not": sum(r["every_statement_followed_by_not"] for r in records),
        "laws_with_most_candidates": [
            {"law": law, "title": (texts["laws"][law].get("short_title") or texts["laws"][law].get("title")), "sections": n}
            for law, n in sorted(by_law.items(), key=lambda item: (-item[1], item[0]))[:15]
        ],
        "what_a_candidate_is": "A section whose words put a duty on a kommune or fylkeskommune, or on a body of one, in a form the reader knows. An editor's queue, not a list of services and not a link.",
    }
    return {"records": records, "report": report, "texts": texts}
