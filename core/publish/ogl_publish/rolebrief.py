"""The gate in front of a role's brief: what a model wrote of what is going on for one kind of reader (issue #159).

The kommune's page opens with a brief (``ogl_publish.kommunebrief``). The other roles the portal is made for get one in the
same shape: what is going on, what changes, patterns across sources, and decisions with alternatives from more than one field.
A brief is one line of kind ``role_brief`` in the files of drafts given with ``--model-drafts``. No model is called here.

It goes through the kommune's gate, with the role in the place of the kommune, and two things are its own:

1. It has no figure of the build. What a source gives in figures is told in words, with the source beside it.
2. A fact may rest on a section of this build. It names the section (``section_id``) and quotes it, and the quote has to stand in the
   section's text, word for word, spaces apart. A fact about a law that has not come into force names that state too
   (``in_force_state``). When the law changes, or comes into force, the brief goes out until it is read and written again.

**What the gate cannot see.** Whether a page on the web says what the fact says it does, whether an analysis follows, and
whether a proposal is wise. The text is unreviewed, and says so.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .kommunebrief import Figures
from .kommunebrief import check as check_brief
from .modeltext import Sources, closed_up

KIND = "role_brief"
ROLES = ("bedrift", "innbygger", "folkevalgt", "departement", "utreder", "horingsinstans", "storting", "naering", "jurist", "skjemaeier")   # the keys of ROLES in site/portal/src/front.js; the kommuneleder has the kommune's own page
NO_FIGURES = Figures((), (), (), ())


def _one_line(text: Any) -> str:
    return " ".join(str(text or "").split())


def _law_source(section: Mapping[str, Any], sources: Sources, read_on: Any) -> dict[str, Any]:
    """The source of a fact that rests on a section, from the build and not from the model's own words."""
    number, document = str(section["number"] or ""), sources.documents[section["document_id"]]
    place = f"punkt {section['title'].split(' ')[0]}" if number.startswith("kap") else f"§ {number}"
    return {"publisher": "Lovdata", "title": f"{sources.titles((section['document_id'],), with_id=True)} {place}",
            "url": section.get("lovdata_url") or document["eli"], "read_on": read_on}


def check(brief: Mapping[str, Any], sources: Sources) -> tuple[dict[str, Any] | None, list[str]]:
    """``(row, [])`` for a brief that may be shown, or ``(None, reasons)``. It is taken whole or not at all."""
    facts, named = brief.get("facts"), brief.get("sources")
    if not isinstance(facts, Mapping) or not isinstance(named, Mapping) or not all(isinstance(f, Mapping) for f in facts.values()):
        return None, ["brief_not_read"]
    if brief.get("role") not in ROLES:
        return None, [f"role_not_known: {brief.get('role')}"]
    reasons, law, quoted = [], {}, {}
    for name, fact in facts.items():
        quotes = fact.get("passages")
        if not isinstance(quotes, list) or not quotes or not all(isinstance(q, str) and _one_line(q) for q in quotes):
            reasons.append(f"fact_without_quote: {name}")
            continue
        if "section_id" not in fact:
            continue
        section = sources.sections.get(fact["section_id"])
        if section is None:
            reasons.append(f"section_not_in_build: {name}")
            continue
        text = closed_up(section["text"])
        reasons += [f"quote_not_in_law: {name}" for q in quotes if closed_up(q) not in text]
        state = sources.documents[section["document_id"]].get("in_force_state")
        if state != fact.get("in_force_state", state) or (state == "not_in_force" and "in_force_state" not in fact) or section.get("status") not in (None, "in_force"):
            reasons.append(f"law_in_another_state: {name}")
        law["law:" + name] = _law_source(section, sources, brief.get("written_on"))
        quoted[name] = [{"section_id": section["id"], "quote": _one_line(q)} for q in quotes]
    if reasons:
        return None, reasons
    whole = {**brief, "facts": {n: {**f, "source": "law:" + n} if n in quoted else f for n, f in facts.items()}, "sources": {**named, **law}}
    row, reasons = check_brief(whole, NO_FIGURES, key="role")
    if row is None:
        return None, reasons
    return {**row, "facts": [{**f, "passages": [_one_line(q) for q in facts[f["id"]]["passages"]], "sections": quoted.get(f["id"], [])} for f in row["facts"]]}, []
