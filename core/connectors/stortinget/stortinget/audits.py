"""What Riksrevisjonen found, as the control committee's recommendation to Stortinget gives it (issue #634).

Riksrevisjonen sends its audits to Stortinget as ``Dokument 3:N``. The control committee then writes a recommendation (Innst. … S) that
opens with Riksrevisjonen's own conclusions, its overall assessment and its recommendations, before the committee's remarks. Stortinget's
open data gives that text as XML. riksrevisjonen.no answers programs with 403, and is not asked.

**Kept, word for word:** the conclusions, the sentences of the overall assessment that hold one of Riksrevisjonen's grades, and what it
recommends. The committee's remarks, the minister's answer and the background are left out. Nothing is summed up or put in other words.

**The ministries** are the ones the assessment or the advice names, else the ones the conclusions name, and otherwise the ones named under "Mål og problemstillinger" or in the
introduction as the ones the audit is of. ``ministries_from`` says which. A ministry that has changed its name is given today's, by the
table ``SUCCESSORS``; one that was split has no row there and is kept as it is written.

**A grade is one ministry's only when the graded sentence names it** (``grades_of``), or when the audit is of that ministry alone. In an audit of
several, a sentence that names none of them gives none of them the grade; the sentence itself is kept.

An audit the committee has not finished has no such text. It is listed with its title and its address, and nothing is said of what it found.
The yearly collections (Dokument 1, 3:1 and 3:2) hold many cases for many ministries in one text, and are listed only.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from typing import Any

from lxml import etree

from .recommendations import NotRead

REFERENCE = re.compile(r"Dokument (?P<series>3):(?P<number>\d+) \((?P<first>\d{4})\s*[-–−]\s*(?P<second>\d{4})\)")
RECOMMENDATION = re.compile(r"Innst\.\s*(?P<number>\d+)\s*S\s*\((?P<first>\d{4})\s*[-–−]\s*(?P<second>\d{4})\)")
YEARLY = (1, 2)   # Dokument 3:1 follows up earlier audits and 3:2 is on the companies the state owns; each is many cases
# Strongest first. Riksrevisjonen has three grades of criticism; nynorsk texts have their own form of the mildest.
GRADES = (("sterkt kritikkverdig", re.compile(r"\bsterkt kritikkverdig", re.I)), ("kritikkverdig", re.compile(r"(?<!sterkt )\bkritikkverdig", re.I)),
          ("ikke tilfredsstillende", re.compile(r"\bikk?j?e (?:er )?tilfredss?till(?:ende|ande)", re.I)))
MINISTRIES = ("Arbeids- og inkluderingsdepartementet", "Barne- og familiedepartementet", "Digitaliserings- og forvaltningsdepartementet", "Energidepartementet", "Finansdepartementet",
              "Forsvarsdepartementet", "Helse- og omsorgsdepartementet", "Justis- og beredskapsdepartementet", "Klima- og miljødepartementet", "Kommunal- og distriktsdepartementet",
              "Kultur- og likestillingsdepartementet", "Kunnskapsdepartementet", "Landbruks- og matdepartementet", "Nærings- og fiskeridepartementet", "Samferdselsdepartementet", "Utenriksdepartementet")
SUCCESSORS = {"Olje- og energidepartementet": "Energidepartementet", "Arbeids- og sosialdepartementet": "Arbeids- og inkluderingsdepartementet"}
_NAMES = re.compile("|".join(sorted((re.escape(n) for n in (*MINISTRIES, *SUCCESSORS)), key=len, reverse=True)))
_HEADING = {"conclusions": re.compile(r"^(?:Riksrevisjonens? |Hoved)?konklusjon(?:er|ar|en)?\b", re.I), "assessment": re.compile(r"^(?:Riksrevisjonens? )?(?:felles )?overordn(?:et|a|ede)\s+vurdering", re.I),
            "advice": re.compile(r"^(?:Riksrevisjonens? )?(?:anbefaling|tilråding)(?:er|ar)?\b", re.I), "scope": re.compile(r"^(?:Mål og problemstilling|Bakgrunn|Innleiing|Innledning|Aktør|Avgrens)", re.I)}
_COMMITTEE = re.compile(r"komit[eé]|merknad", re.I)
_PART = re.compile(r"Dokument 3:(\d+) \((\d{4})")   # one recommendation can treat two audits, each under its own heading
_SUBJECT = re.compile(r"revisjonsobjekt|ansvarlig departement|forelagt|lagt fram for|presentert for|forelagd", re.I)
_OF_THE_CASE = re.compile(r"^(?:Dokumenta?(?:ene)? i saka|Sakens dokumenter)\b.*stortinget\.no", re.I)   # Stortinget's own line on where the papers are
_SENTENCE = re.compile(r"(?<=[.!?»])\s+(?=[A-ZÆØÅ«])")


def listed(case: Mapping[str, Any]) -> dict[str, Any] | None:
    """An audit in the session's list of cases, by its reference; None for any other case."""
    text = " ".join((case.get("henvisning") or "").split())
    found, answer = REFERENCE.search(text), RECOMMENDATION.search(text)
    if not found:
        return None
    return {"case_id": case["id"], "number": int(found["number"]), "session": f"{found['first']}-{found['second']}", "title": " ".join((case.get("korttittel") or case.get("tittel") or "").split()),
            "recommendation": f"inns-{answer['first']}{answer['second'][2:]}-{int(answer['number']):03d}s" if answer else None,
            "recommendation_session": f"{answer['first']}-{answer['second']}" if answer else None}


def document_address(session: str, number: int) -> str:
    """Stortinget's page for the audit, with the whole document. Its PDF has no address that can be worked out for every session, so the page is linked."""
    first, second = session.split("-")
    of = f"dok3-{first}{second[2:]}"
    return f"https://www.stortinget.no/no/Saker-og-publikasjoner/Publikasjoner/Dokumentserien/{session}/{of}/{of}-{number:03d}/"


def _words(element: Any) -> str:
    return " ".join("".join(element.itertext()).replace("\u00ad", "").split())


def _walk(element: Any, headings: tuple[str, ...]) -> Iterator[tuple[tuple[str, ...], str, str]]:
    """(headings, "item" or "paragraph", text), in the order of the document."""
    own = headings
    for child in element:
        if not isinstance(child.tag, str):
            continue
        if child.tag == "Tittel":
            own = (*headings, _words(child))
        elif child.tag in ("Startseksjon", "Sluttseksjon", "Fotnote", "Note"):
            continue
        elif child.tag in ("A", "Pkt"):
            if text := _words(child):
                yield own, "paragraph", text
        elif child.tag == "Liste":
            for item in child:
                if isinstance(item.tag, str) and (text := _words(item)):
                    yield own, "item", text
        else:
            yield from _walk(child, own)


def _place(headings: tuple[str, ...]) -> str | None:
    """Which part of Riksrevisjonen's own text a passage stands in, by the innermost heading that says so."""
    if any(_COMMITTEE.search(h) for h in headings) or any(re.match(r"(?:Utdyping|Forslag)", h) for h in headings):
        return None
    for heading in reversed(headings):
        for place, pattern in _HEADING.items():
            if pattern.search(heading):
                return place
    return None


def _ministries(texts: list[str]) -> list[str]:
    return list(dict.fromkeys(SUCCESSORS.get(n, n) for text in texts for n in _NAMES.findall(text)))


def grades_of(ministries: list[str], grades: list[str], graded: list[str]) -> list[dict[str, Any]]:
    """For each ministry the audit is of, the grades that are given to it: all of them when it stands alone, else those of the sentences that name it."""
    if len(ministries) == 1:
        return [{"ministry": ministries[0], "grades": list(grades)}]
    own = {m: [s for s in graded if m in _ministries([s])] for m in ministries}
    return [{"ministry": m, "grades": [name for name, pattern in GRADES if any(pattern.search(s) for s in own[m])]} for m in ministries]


def read(body: bytes, number: int, session: str) -> dict[str, Any]:
    """Riksrevisjonen's conclusions, graded sentences and advice on one audit, word for word."""
    try:
        root = etree.fromstring(body, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False))
    except etree.XMLSyntaxError as error:
        raise NotRead(str(error)) from error
    if root.tag != "Innstilling":
        raise NotRead(f"the answer is a {root.tag}")
    kept: dict[str, list[tuple[str, str]]] = {place: [] for place in _HEADING}
    grade_headings: list[str] = []
    whole = list(_walk(root, ()))
    parts = {(int(m[1]), m[2]) for headings, _, _ in whole for h in headings[:2] if (m := _PART.search(h)) and not _COMMITTEE.search(h)}
    for headings, kind, text in whole:
        of = next(((int(m[1]), m[2]) for h in headings if (m := _PART.search(h))), None)
        if len(parts) > 1 and of != (number, session[:4]):
            continue   # the other audit in the same recommendation, or what the committee says of both
        place = _place(headings)
        if place and not _OF_THE_CASE.search(text):
            kept[place].append((kind, text))
            if place == "assessment":
                grade_headings += [h for h in headings if any(p.search(h) for _, p in GRADES) and h not in grade_headings]
    points = [text for kind, text in kept["conclusions"] if kind == "item"] or [text for _, text in kept["conclusions"]]
    graded = [s for _, text in kept["assessment"] for s in _SENTENCE.split(text) if any(p.search(s) for _, p in GRADES)]
    found = {name for name, pattern in GRADES for text in (*graded, *grade_headings) if pattern.search(text)}
    grades = [name for name, _ in GRADES if name in found]
    advice = [{"kind": kind, "text": text} for kind, text in kept["advice"]]
    named = _ministries([*(t for _, t in kept["assessment"]), *(a["text"] for a in advice)]) or _ministries(points)
    source = "findings" if named else None
    if not named and (named := _ministries([t for _, t in kept["scope"] if _SUBJECT.search(t)])):
        source = "scope"
    graded = list(dict.fromkeys(graded))
    return {"conclusions": points, "grades": grades, "grades_of": grades_of(named, grades, graded), "graded_sentences": graded, "advice": advice, "ministries": named, "ministries_from": source}
