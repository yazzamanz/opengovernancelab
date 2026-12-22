"""Sections whose words make a kommune report, document or keep a register: a draft list (issue #235).

The duty readers (``ogl_ontology.duties``, laws and central regulations) mark the sentences whose words may put a duty on a
kommune or fylkeskommune. This reader goes through those sentences and keeps the ones where the duty is one of three:

- ``report``: to give a report ("skal rapportere", "skal utarbeide en rapport"), or to give a named state body data,
  information or a notice ("skal melde vedtaket til departementet").
- ``document``: to write down what is done or decided, or be able to show it ("skal dokumentere", "skal journalføre").
- ``register``: to enter something in a register, or keep one ("skal registrere", "skal føre … inn i matrikkelen").

``recipient`` says who gets it, when the words after the verb name one: ``state`` (a ministry, a directorate, the
statsforvalter, a register the state keeps …) or ``own_council`` (kommunestyret, fylkestinget).

It reads the words and nothing else. Accounts and budgets, plans, and sending on an application or a complaint are not read.
A duty the duty readers do not mark is not here either: "Det skal føres journal" names nobody, and much of the documentation
law asks for is written that way. How often the reader is right, and what it misses, is counted in
``core/ontology/lab/run_reporting_test.py``. No lawyer has judged a section.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from ..duties import candidates
from ..duties.regulations import regulation_candidates

METHOD = "reporting_words_in_a_kommune_duty"
METHOD_VERSION = 1
RECORD_TYPE = "reporting_duty"
ASKS_FOR = ("report", "document", "register")
RECIPIENTS = ("state", "own_council")


def _re(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


# A full stop ends the clause only before a capital letter: "innen 15. februar" goes on.
_CLAUSE_END = re.compile(r"[;:]|\.(?=\s*(?:$|[A-ZÆØÅ(]))")
# The marked words are not a main clause: "for at kommunen skal kunne …", "når kommunen skal overføre data".
_NOT_A_MAIN_CLAUSE = _re(r"\b(?:at|om|dersom|hvis|når|som|enn|før|i|for|av|fra|frå|med|til|hos|ved|på)\s+(?:den\s+|alle\s+)?$")
# Between the marked words and the verb: signs that the verb belongs to somebody else or to another clause.
_OTHER_CLAUSE = _re(r"\b(?:at|som|hvilke[nt]?|kva|hvordan|korleis|kan|skal|må|for å|med å|til å|etter å ha)\b")

_REPORT_VERB = _re(r"\b(?:inn)?rapporter(?:e|a|er)\b")
_REPORTING = _re(r"\b(?:inn)?rapportering(?:en|a)?\b")
_DOCUMENT_VERB = _re(r"\b(?:dokumentere|dokumentera|journalføre|protokollere|protokollføre|arkivere|nedtegne|skriftfeste)\b")
_REGISTER_VERB = _re(r"\b(?:registrere|registrera|matrikkelføre|innregistrere)\b")
# "Sørge for" and "ha ansvar for" take a noun where another duty has a verb.
_SEE_TO = _re(r"\b(?:sørge|sørgje|syte|sikre|ansvar|ansvaret)\s+(?:for\s+)?(?:at\s+)?(?:\w+\s+){0,2}?$")
_MAKE = _re(r"\b(?:utarbeide|utarbeida|lage|skrive|sende|sende inn|oversende|levere|avgi|legge fram|leggje fram|fremlegge|framlegge|legge frem|gi|gje)\b")
_A_REPORT = _re(r"\b(?:\w*rapport(?:en|er|ar)?|\w*årsmelding(?:en|er|ar)?|\w*årsberetning(?:en|er)?|statistikk(?:en|ar|er)?)\b")
_GIVE = _re(r"\b(?:gi|gje|sende|oversende|levere|overføre|melde|innmelde|underrette|orientere|informere|varsle|stille til rådighet|fremlegge|framlegge|legge fram|leggje fram|legge frem)\b")
_WHAT_IS_TOLD = _re(r"\b(?:\w*opplysning(?:en|er|ar|ene|ane)?|opplysing(?:ar|ane)|informasjon(?:en)?|data|\w*dokumentasjon(?:en)?|melding(?:en|a)?|beskjed|kopi)\b")
_TELLS_BY_ITSELF = _re(r"^(?:melde|innmelde|underrette|orientere|informere|varsle)$")
_SHOWS = _re(r"^\s*(?:\w+\s+)?(?:ha|oppbevare|ta vare på|utarbeide|lage)\s+(?:\w+\s+){0,2}?(?:\w*dokumentasjon|journal\w*|protokoll\w*)\b")
_KEEP = _re(r"\b(?:føre|ha|opprette|halde|holde)\b")
_A_REGISTER = _re(r"\b(?:\w*regist(?:er|eret|re|ra)|matrikkelen|\w*journal(?:en|er|ar)?|\w*protokoll(?:en|er|ar)?|møtebok|møteboka|fortegnelse|liste over)\b")
_ENTER = _re(r"\bføre inn (?:\w+ )?(?:opplysning|opplysing)\w*")
_COMPLETE_ENTRY = _re(r"\bfullføre matrikkelføring(?:en|a)\b")
# Where the words stop saying who is told and start saying what: "orientere avtaleparten om at … departementet".
_WHAT_FOLLOWS = _re(r"\b(?:om at|etter at|når|dersom|hvis)\b")
# What is sent on for somebody else to decide is a step in a case, not a report.
_A_CASE = _re(r"\b(?:\w*søknad\w*|klage[nr]?|klaga|klagesaken|saken|saka|tilsynssaken|begjæring\w*)\b")

_STATE = _re(r"\b(?:(?:\w+- og )?\w*departementet|\w*direktorat(?:et|ets)?|statsforvalter(?:en|ens)?|statsforvaltar(?:en|ens)?|husbanken|statistisk sentralbyrå|statens \w+|kartverket|"
             r"NVE|bufdir|kostra|matrikkelen|nasjonalarkivet|riksarkivet|sysselmesteren|\w*forskningsråd|(?:sentral )?tilsynsmyndighet(?:en)?|mattilsynet|arbeidstilsynet|datatilsynet|"
             r"helsetilsyn(?:et)?|statlige myndigheter|statlege styresmakter|nasjonale? (?:database|register)\w*|IPLOS\w*|akvakulturregisteret|anleggsregisteret|folkeregisteret)\b")
_OWN_COUNCIL = _re(r"\b(?:kommunestyre(?:t|ne)?|fylkesting(?:et|ene|a)?|bystyret|kontrollutvalget)\b")


def _clause(after: str) -> str:
    after = re.sub(r"^\s*(?:til\s+)?å\s", " ", after, flags=re.IGNORECASE)          # "har plikt til å registrere", "plikter å melde"
    end = _CLAUSE_END.search(after)
    return after[: end.start()] if end else after


def _own_verbs(pattern: re.Pattern[str], clause: str) -> Iterable[re.Match[str]]:
    """The matches that are a verb of the duty itself, not of a clause inside it.

    A comma, "og", "samt" or "eller" ends an inner clause that stands before the verb: "skal, dersom det trengs, dokumentere …".
    """
    for match in pattern.finditer(clause):
        since = re.split(r",|\bog\b|\bsamt\b|\beller\b", clause[: match.start()])[-1]
        if not _OTHER_CLAUSE.search(since) or re.search(r"\b(?:sørgj?e|syte|ansvar(?:et)?) for å\s*$", since, re.IGNORECASE):
            yield match


def _first_words(text: str, number: int) -> str:
    return " ".join(text.split()[:number])


def _recipient(text: str) -> tuple[str, str] | tuple[None, None]:
    """Who gets it: the first body the words name."""
    found = [(match.start(), kind, match.group(0)) for kind, pattern in (("state", _STATE), ("own_council", _OWN_COUNCIL)) if (match := pattern.search(text))]
    return min(found)[1:] if found else (None, None)


def asked_for(sentence: str, words: str, form: str = "kommune", occurrence: int = 0) -> list[dict[str, Any]]:
    """What one marked sentence asks a kommune to report, document or register: at most one entry of each kind.

    ``words`` are those the duty reader marked. ``occurrence`` tells them from the same words earlier in the sentence.
    """
    start = -1
    for _ in range(occurrence + 1):
        start = sentence.find(words, start + 1)
    if start < 0:
        return []
    before, clause = sentence[:start], _clause(sentence[start + len(words):])
    if form in ("kommune", "body", "shared") and _NOT_A_MAIN_CLAUSE.search(before) or re.match(r"\s+ikk?j?e\b", clause, re.IGNORECASE):
        return []
    found: dict[str, tuple[str, str]] = {}          # kind: the word that says so, and the text its recipient is looked for in

    if form == "passive":
        for kind, stem in (("report", r"rapporteres|rapporterast"), ("document", r"dokumenteres|dokumenterast|journalføres|arkiveres"), ("register", r"registreres|registrerast|matrikkelføres")):
            if match := re.search(rf"\b(?:{stem})\b", words, re.IGNORECASE):
                found[kind] = match.group(0), clause
    elif form == "present":
        if match := _REPORT_VERB.search(words):
            found["report"] = match.group(0), clause
    else:
        for kind, pattern in (("report", _REPORT_VERB), ("document", _DOCUMENT_VERB), ("register", _REGISTER_VERB)):
            if match := next(iter(_own_verbs(pattern, clause)), None):
                found[kind] = match.group(0), clause
        if "report" not in found and (match := _REPORTING.search(clause)) and _SEE_TO.search(words + clause[: match.start()]):
            found["report"] = match.group(0), clause
        for match in _own_verbs(_MAKE, clause):
            if "report" not in found and (what := _A_REPORT.search(_first_words(clause[match.end():], 8))):
                found["report"] = f"{match.group(0)} … {what.group(0)}", clause[match.end():]
        for match in _own_verbs(_GIVE, clause):
            rest = _WHAT_FOLLOWS.split(clause[match.end():])[0]
            told = _WHAT_IS_TOLD.search(rest)
            if "report" in found or not (told or _TELLS_BY_ITSELF.match(match.group(0))) or _A_CASE.search(_first_words(rest, 4)):
                continue
            if _recipient(rest)[0] == "state" or _recipient(clause)[0] == "state" and re.search(r"\b(?:anmodning|førespurnad|forespørsel) (?:fra|frå)\b", clause, re.IGNORECASE):
                found["report"] = f"{match.group(0)} … {told.group(0)}" if told else match.group(0), rest if _recipient(rest)[0] else clause
        if "document" not in found and (match := _SHOWS.match(clause)):
            found["document"] = match.group(0).strip(), clause
        if "register" not in found:
            entry = _COMPLETE_ENTRY.search(clause) or _ENTER.search(clause)
            keep = next((m for m in _own_verbs(_KEEP, clause) if _A_REGISTER.search(_first_words(clause[m.end():], 14)) and not re.match(r"\s*(?:tilgang|tilsyn)\b", clause[m.end():])), None)
            if entry or keep and keep.group(0).lower() == "føre" or keep and _A_REGISTER.search(_first_words(clause[keep.end():], 3)):
                what = entry or keep
                found["register"] = (entry.group(0) if entry else f"{keep.group(0)} … {_A_REGISTER.search(clause[keep.end():]).group(0)}"), clause[what.start():]
    out = []
    for kind in ASKS_FOR:
        if kind in found:
            said, where = found[kind]
            recipient, name = _recipient(where) if kind != "document" else (None, None)
            out.append({"asks_for": kind, "asked_with": said, "recipient": recipient, "recipient_as_written": name})
    return out


def of_duty(record: Mapping[str, Any]) -> dict[str, Any] | None:
    """The record for one section the duty readers mark, or None when none of its marked sentences asks for any of the three."""
    seen: Counter[tuple[Any, str, str]] = Counter()
    statements = []
    for statement in record["statements"]:
        key = (statement["paragraph"], statement["sentence"], statement["words"])
        for asked in asked_for(statement["sentence"], statement["words"], statement["form"], seen[key]):
            statements.append({"paragraph": statement["paragraph"], "sentence": statement["sentence"], "duty_words": statement["words"], **asked})
        seen[key] += 1
    if not statements:
        return None
    return {
        "id": "reporting_duty:" + record["section"].split(":", 1)[1],
        "type": RECORD_TYPE,
        "method": METHOD,
        "method_version": METHOD_VERSION,
        "section": record["section"],
        "section_number": record["section_number"],
        "section_title": record["section_title"],
        "law": record["law"],
        "law_title": record["law_title"],
        "levels": record["levels"],
        "asks_for": [kind for kind in ASKS_FOR if any(s["asks_for"] == kind for s in statements)],
        "recipients": [kind for kind in RECIPIENTS if any(s["recipient"] == kind for s in statements)],
        "statements": statements,
        "review_status": "unreviewed",
    }


def reporting_duties(nodes: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Every such section of a law graph, and the duty records and texts they were read from."""
    nodes = list(nodes)
    laws, regulations = candidates(nodes), regulation_candidates(nodes)
    duties = laws["records"] + regulations["records"]
    return {"records": [r for duty in duties if (r := of_duty(duty))], "duties": duties,
            "sections": {**laws["texts"]["sections"], **regulations["texts"]["sections"]}}
