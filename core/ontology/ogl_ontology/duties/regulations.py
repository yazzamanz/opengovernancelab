"""Sections of central regulations whose words put a duty on a kommune or fylkeskommune (issue #122).

The words are those of the duty reader beside this one (``duty_statements``), and none is added for regulations. What
is new is the text they are looked for in: regulations in Lovdata's folder ``sf``. Left out are delegations of
authority (``del``), instructions (``ins``), resolutions of Stortinget (``stv``), sections the pack marks as repealed, and
regulations that only change, repeal or put into force other rules: their words stand in the rule they change.

It has a method name and a version of its own, because how often a reader is right in laws says nothing about
how often it is right in regulations. That is counted apart, in ``core/ontology/lab/run_duty_regulation_test.py``.

A name of a body that the duty reader reads in one law only ("kontrollutvalget" in kommuneloven) is not read here.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from ..lawgraph import collection_of
from . import FORMS, candidate, names_a_kommune_or_its_body, text_of

METHOD = "subject_beside_duty_verb_in_regulations"
METHOD_VERSION = 1

# "Forskrift om endring av …" can be a rule in its own right ("endring av juridisk kjønn"); a change of a rule names the rule.
_CHANGES_OTHER_RULES = (
    ("amendment_regulation", re.compile(r"^(?:Midlertidig )?Forskrift om endring(?:er|ar)? (?:i\b|av forskrift)", re.IGNORECASE)),
    ("repeal_regulation", re.compile(r"^(?:Forskrift|Vedtak) om opphev(?:ing|else) av\b", re.IGNORECASE)),
    ("entry_into_force_regulation", re.compile(r"^(?:Forskrift om )?ikraft(?:tredelse|treden|tredjing|setting|setjing)\b", re.IGNORECASE)),
)


def changes_other_rules(title: str) -> str | None:
    """``amendment_regulation``, ``repeal_regulation`` or ``entry_into_force_regulation`` for a regulation titled as one, else None."""
    return next((kind for kind, pattern in _CHANGES_OTHER_RULES if pattern.match(title)), None)


def regulation_texts(nodes: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The regulations that are read, their sections, and each section's paragraphs in order. A section is told by its id, not by its number."""
    regulations: dict[str, Mapping[str, Any]] = {}
    sections: dict[str, Mapping[str, Any]] = {}
    chapters: dict[str, str] = {}
    paragraphs: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    left_out: Counter[str] = Counter()
    for node in nodes:
        kind = node["type"]
        if kind == "forskrift":
            other = changes_other_rules(str(node.get("title") or ""))
            if collection_of(node) != "sf":
                left_out[f"folder_{collection_of(node)}"] += 1
            elif other:
                left_out[other] += 1
            else:
                regulations[node["id"]] = node
        elif kind == "section":
            sections[node["id"]] = node
        elif kind == "chapter":
            chapters[node["id"]] = node.get("title") or ""
        elif kind == "paragraph" and node.get("text"):
            paragraphs[node["section_id"]].append((int(node.get("ordinal") or 0), node.get("kind") or "", node["text"]))
    of_these = {section_id: section for section_id, section in sections.items() if section.get("law_id") in regulations}
    read = {
        section_id: {"section": section, "law": regulations[section["law_id"]], "chapter_title": chapters.get(section.get("chapter_id") or "", ""),
                     "paragraphs": sorted(paragraphs.get(section_id, []))}
        for section_id, section in of_these.items() if section.get("status") == "in_force"
    }
    return {"sections": read, "regulations": regulations, "regulations_left_out": dict(left_out), "sections_not_in_force": len(of_these) - len(read)}


def regulation_candidates(nodes: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Every candidate section in the regulations of a law graph, and a count of what was read.

    A record has the fields of a record from a law. ``law`` and ``law_title`` are then the regulation's.
    """
    texts = regulation_texts(nodes)
    records = [{**record, "method": METHOD, "method_version": METHOD_VERSION}
               for section_id, entry in sorted(texts["sections"].items()) if (record := candidate(section_id, entry))]
    by_regulation = Counter(r["law"] for r in records)
    report = {
        "type": "kommune_duty_regulation_sections_report",
        "method": METHOD,
        "method_version": METHOD_VERSION,
        "regulations_read": len(texts["regulations"]),
        "regulations_left_out": texts["regulations_left_out"],
        "sections_read": len(texts["sections"]),
        "sections_not_in_force_left_out": texts["sections_not_in_force"],
        "sections_that_name_a_kommune": sum(names_a_kommune_or_its_body(text_of(e)) for e in texts["sections"].values()),
        "candidate_sections": len(records),
        "regulations_with_a_candidate": len(by_regulation),
        "by_level": dict(Counter("+".join(r["levels"]) for r in records)),
        "by_form": {form: sum(any(s["form"] == form for s in r["statements"]) for r in records) for form in FORMS},
        "every_statement_followed_by_not": sum(r["every_statement_followed_by_not"] for r in records),
        "regulations_with_most_candidates": [
            {"regulation": id_, "title": texts["regulations"][id_].get("short_title") or texts["regulations"][id_].get("title"), "sections": n}
            for id_, n in sorted(by_regulation.items(), key=lambda item: (-item[1], item[0]))[:15]
        ],
        "what_a_candidate_is": "A section of a central regulation whose words put a duty on a kommune or fylkeskommune, or on a body of one, in a form the reader knows. An editor's queue, not a list of tasks and not a link.",
    }
    return {"records": records, "report": report, "texts": texts}
