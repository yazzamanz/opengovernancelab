"""The origin line of a law: which proposition, recommendation and law decision it came from.

Lovdata writes the line in the header of every law in Norsk Lovtidend (the field ``miscInformation``):

    Prop. 42 L (2025–2026), Innst. 372 L (2025–2026), Lovvedtak 72 (2025–2026). Stortingets første og
    andre gangs behandling hhv. 4. og 8. juni 2026. Fremmet av Kunnskapsdepartementet.

Before October 2009 Stortinget sat in two chambers and the documents had other names:

    Ot.prp.nr.54 (1999–2000), Innst.O.nr.20 (2000–2001) og Besl.O.nr.15 (2000–2001). Odels- og
    lagtingsvedtak hhv. 24. og 30. november 2000. Fremmet av Justis- og politidepartementet.

Only the list of documents before the first full stop is read into citations. What the reader does not
recognise there is kept as text in ``not_read``; nothing is guessed from it.
"""

from __future__ import annotations

import re
from typing import Any

_SESSION = r"\((\d{4})\s*[–−-]\s*(\d{2,4})\)"
_NR = r"(?:nr\.?\s*)?"
# One pattern per kind of document, in the order they are tried at a position in the text.
_KINDS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("lovvedtak", re.compile(rf"Lovvedtak\s*{_NR}(?P<number>\d+)")),
    ("lovanmerkning", re.compile(rf"Lovanmerkning\s*{_NR}(?P<number>\d+)")),
    ("besl_o", re.compile(rf"Besl\.\s*O\.\s*{_NR}(?P<number>\d+)")),
    ("besl_l", re.compile(rf"Besl\.\s*L\.\s*{_NR}(?P<number>\d+)")),
    ("stortingsvedtak", re.compile(rf"Stortingsvedtak\s*{_NR}(?P<number>\d+)")),
    ("prop", re.compile(r"Prop\.\s*(?P<number>\d+)(?:\s*(?P<letter>[A-Z]{1,2})\b)?(?:\s*Tillegg\s*(?P<supplement>\d+))?")),
    ("ot_prp", re.compile(rf"Ot\.\s*prp\.\s*{_NR}(?P<number>\d+)")),
    ("ot_meld", re.compile(rf"Ot\.\s*meld\.\s*{_NR}(?P<number>\d+)")),
    ("innst_o", re.compile(rf"Innst\.\s*O\.?\s*{_NR}(?P<number>\d+)")),
    ("innst", re.compile(r"Innst\.\s*(?P<number>\d+)(?:\s*(?P<letter>[A-Z]{1,2})\b)?")),
    ("dokument_8", re.compile(rf"Dok(?:ument|\.)?\s*{_NR}8\s*:\s*(?P<number>\d+)(?:\s*(?P<letter>[A-Z]{{1,2}})\b)?")),
    ("representantforslag", re.compile(r"Representantforslag\s*(?P<number>\d+)(?:\s*(?P<letter>[A-Z]{1,2})\b)?")),
    ("dokument", re.compile(rf"Dok(?:ument|\.)?\s*{_NR}(?P<number>\d+)")),
)
_SESSION_AFTER = re.compile(rf"\s*{_SESSION}")
_HEAD_END = re.compile(r"\.\s+(?=Stortingets|Stortinget si|Odels|Fremmet|Fremja|Jf\b|Se\b|[A-ZÆØÅ][a-zæøå]+ (?:og|gangs))")
_PROPOSED_BY = re.compile(r"Frem(?:met|ja) av (?P<who>[^.]+)(?:\.|$)")  # two lines end without a full stop
_FILLER = re.compile(r"^(?:[\s,;]|og\b|jf\.?|samt\b)*$")
# The numbering Stortinget's data service uses for these publications, e.g. vedtak-202526-072 and beso-200001-015.
LAW_DECISIONS = {"lovvedtak": "vedtak", "besl_o": "beso"}


def session_of(first: str, second: str) -> str | None:
    """``2025-2026`` from the two years as written (the second may have two digits). None when they are not one session."""
    start = int(first)
    end = int(second) if len(second) == 4 else int(first[:2] + second)
    if end == start - 99:  # 1999–00
        end += 100
    return f"{start}-{end}" if end == start + 1 else None


def publication_id(kind: str, number: int, session: str) -> str | None:
    """The id Stortinget's data service gives a law decision, built the way it builds it.

    ``vedtak-202526-072`` for Lovvedtak 72 (2025–2026); ``beso-200001-015`` for Besl. O. nr. 15 (2000–2001).
    The connector does not ask Stortinget whether the publication exists.
    """
    prefix = LAW_DECISIONS.get(kind)
    if prefix is None:
        return None
    return f"{prefix}-{session[:4]}{session[7:9]}-{number:03d}"


def split(text: str) -> tuple[str, str]:
    """The list of documents, and the rest of the line."""
    found = _HEAD_END.search(text)
    if not found:
        return text.rstrip(". "), ""
    return text[: found.start()], text[found.end():]


def citations(head: str) -> tuple[list[dict[str, Any]], list[str]]:
    """The documents named in the list, in order, and the stretches of text the reader does not recognise.

    A document written without a session takes the session of the next document that has one, which is how
    Lovdata writes a list with one session at the end. ``session_inherited`` marks those.
    """
    found: list[dict[str, Any]] = []
    not_read: list[str] = []
    position = 0
    while position < len(head):
        best = None
        for kind, pattern in _KINDS:
            match = pattern.search(head, position)
            if match and (best is None or match.start() < best[1].start()):
                best = (kind, match)
        if best is None:
            gap = head[position:]
        else:
            gap = head[position: best[1].start()]
        if not _FILLER.match(gap):
            not_read.append(gap.strip(" ,;"))
        if best is None:
            break
        kind, match = best
        end = match.end()
        session = None
        after = _SESSION_AFTER.match(head, end)
        if after:
            session, end = session_of(after.group(1), after.group(2)), after.end()
            if session is None:
                not_read.append(head[match.start(): end].strip())
        groups = match.groupdict()
        found.append({"kind": kind, "number": int(groups["number"]), "letter": groups.get("letter"),
                      "supplement": int(groups["supplement"]) if groups.get("supplement") else None,
                      "session": session, "session_inherited": False, "text": head[match.start(): end].strip()})
        position = end
    following = None
    for citation in reversed(found):
        if citation["session"]:
            following = citation["session"]
        elif following:
            citation["session"], citation["session_inherited"] = following, True
    return found, [text for text in not_read if text]


def read(text: str) -> dict[str, Any]:
    """Everything read from one origin line."""
    head, rest = split(text)
    found, not_read = citations(head)
    decisions = [{"kind": c["kind"], "number": c["number"], "session": c["session"],
                  "session_inherited": c["session_inherited"],
                  "stortinget_publication_id": publication_id(c["kind"], c["number"], c["session"]) if c["session"] else None}
                 for c in found if c["kind"] in LAW_DECISIONS]
    proposed = _PROPOSED_BY.search(rest)
    return {"citations": found, "law_decisions": decisions, "not_read": not_read,
            "handling_text": _PROPOSED_BY.sub("", rest).strip() or None,
            "proposed_by": proposed.group("who").strip() if proposed else None}
