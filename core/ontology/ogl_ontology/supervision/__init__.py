"""Sections of current law whose words give a state body supervision, or a sanction, that a kommune can meet (issue #234).

Kommuneloven § 30-1 parts the state's supervision of a kommune in two. Chapter 30 as a whole holds for duties "som bare er
pålagt kommunene eller fylkeskommunene", called *kommuneplikter*. For other duties, which the kommune has as an employer, an
owner or a keeper of records like anyone else (*aktørplikter*), only §§ 30-6 and 30-7 hold. The power itself stands in each
law (§ 30-2). This reader goes through the laws and lists the sections where such a power stands.

**Two powers**, in ``power``:

- ``supervision``: a state body "fører tilsyn med …", "har det overordnede tilsynet med …" or "er tilsynsmyndighet", or the
  law says who decides which body it is ("Kongen bestemmer hvem som skal føre tilsyn med …").
- ``sanction``: an order to put something right (``order``), a coercive or other fine (``fine``), or an administrative
  penalty (``penalty``), when a state body gives it or the words name nobody who gives it.

**Whom it falls on**, in ``over``:

- ``kommune``: the sentence names a kommune or fylkeskommune as the one it falls on, or the section says that chapter 30 of
  kommuneloven holds for the supervision.
- ``law``: the sentence is about whether the law is followed and names nobody. A kommune is met by it only when it does what
  the law is about. A sanction of this kind is read only in a law where the reader finds a supervision. General
  words with Finanstilsynet or Forbrukertilsynet in them are left out: their field is firms and traders.

``duty_kind`` follows from that and from nothing else: ``kommuneplikt`` for the first, ``aktorplikt`` for the second. It is
a guess from the words. A law may put a duty on kommuner alone and let the general words of its supervision cover it, and
many laws with general words bind no kommune at all (a law on banks). The reader does not know which.

A kommune that supervises others is not read: that is the kommune's own task. Nor is supervision of a named other party
("private skoler", "foretak"), an appeal, or a passive that names nobody ("det skal føres tilsyn").

What comes out is a list of candidates for an editor. How often it is right, and what it misses, is counted in
``core/ontology/lab/run_supervision_test.py``. Only laws are read, as the duty reader beside this one reads them.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from ..duties import section_texts, text_of

RECORD_TYPE = "supervision_power"
METHOD = "state_body_beside_supervision_or_sanction"
METHOD_VERSION = 1
POWERS = ("supervision", "sanction")
OVER = ("kommune", "law")
DUTY_KIND = {"kommune": "kommuneplikt", "law": "aktorplikt"}
FORMS = ("supervises", "is_authority", "appoints", "chapter_30", "order", "fine", "penalty")

_W = r"[\wæøåÆØÅ-]+"
_SENTENCE_END_RE = re.compile(r"(?<=[a-zæøå0-9)»][.;])\s+(?=[A-ZÆØÅ«(])|(?<=[a-zæøå0-9)»]\s[.;])\s+(?=[A-ZÆØÅ«(])")
# The word kommune, not "kommunikasjon".
_KOMMUNE = r"(?:fylkes)?kommun(?:e|en|ens|er|ers|ene|enes|ar|ane|anes|al|ale|alt)"
_KOMMUNE_RE = re.compile(rf"\b{_KOMMUNE}\b", re.IGNORECASE)

# A body of the state. "Tilsynsmyndigheten" and other words for an authority are taken as one: in some laws it is a kommune.
_STATE = (r"(?:statsforvalt(?:er|ar)en|statens\s+helsetilsyn|nasjonalarkivet|kongen|[\wæøå-]*(?:departementet|direktoratet)|"
          r"(?!tilsynet)[\wæøå-]+(?:tilsynet|vesenet|verket|myndighet(?:en|ene)|styresmakt(?:a|ene))|tilsynsorganet)")
_HOLD = r"(?:fører|føre|føra|har|ha|utøver|utøve|utfører|utføre)"
_FILL = rf"(?:,?\s+(?!(?:som|at|hvis|dersom|når|{_HOLD}|{_KOMMUNE})\b){_W}){{0,8}}?"
_SUPERVISES_RE = re.compile(rf"\b{_STATE}\b{_FILL}\s+{_HOLD}{_FILL}\s+tilsyn(?:et)?\b", re.IGNORECASE)
_AUTHORITY_RE = re.compile(rf"\b{_STATE}\s+er{_FILL}\s+tilsyns(?:myndighet|styresmakt|organ)\b", re.IGNORECASE)
_APPOINTS_RE = re.compile(
    r"\b(?:kongen|departementet)\b[^.;]{0,40}?\b(?:bestemm|fastset|avgj|utpek|pei?k)\w*\b[^.;]{0,40}?\b(?:hvem|kven|hvilke[nt]?|kva)\b[^.;]{0,50}?"
    r"\b(?:er|være|vere|føre|ha|utføre)\s+(?:tilsyn|tilsyns(?:myndighet|styresmakt|organ))\b", re.IGNORECASE)
_TILSYN_RE = re.compile(r"\btilsyn", re.IGNORECASE)
_AN_AUTHORITY_RE = re.compile(r"\btilsyns(?:myndighet|styresmakt|organ)$", re.IGNORECASE)
_CHAPTER_30_RE = re.compile(r"\bkommunelov(?:en|a)\s+(?:kapittel|kap\.?)\s+30\b|\bkapittel\s+30\s+i\s+kommunelov(?:en|a)\b", re.IGNORECASE)
# General words: the supervision is over whether the law, its rules or its sections are followed. Between "tilsyn" and that word only
# words that say so may stand, so that "tilsyn med at barnehagene drives i samsvar med loven" is not read.
_BETWEEN = (r"(?:med|og|at|de|dei|denne|i|av|for|å|lov(?:en)?s|lovligheten|(?:over|etter)?(?:holdelse|levelse)n?|etterlevelse|gjennomføring(?:en|a)?|oppfyllelsen?|"
            r"kontroll|miljøtilstanden|kan|fatte|gjere|nødvendige|(?:enkelt)?vedtak|oppnå)")
_OVER_THE_LAW_RE = re.compile(rf"^\s*(?=(?:med|og)\b)(?:{_BETWEEN}\s+){{1,9}}?(?:lov(?:en|a|ens)?|bestemmels(?:er|ene)|føresegn(?:er|ene)|regl(?:er|ene|ane|ar)|"
                              r"krav(?:ene|a)?|plikt(?:er|ene|ar|ane)|§§?)(?=\W)", re.IGNORECASE)
# Two state bodies whose field is firms in the finance market and traders who sell to consumers. General words of theirs are left out.
_FIRMS_ONLY_RE = re.compile(r"\b(?:finans|forbruker|forbrukar)tilsynet\b", re.IGNORECASE)

_ORDER_RE = re.compile(r"\bpålegg\w*\b[^.;]{0,60}?\b(?:rett(?:e|ing)|bringe\s+\w+\s+(?:i\s+samsvar|til\s+opphør))\b|\bpålegg\b[^.;]{0,90}?\bfor\s+(?:å\s+)?(?:gjennomføring|sikr)\w*", re.IGNORECASE)
_FINE_RE = re.compile(r"\b(?:tvangs|dag|engangs)?mulkt(?:a|en)?\b", re.IGNORECASE)
_PENALTY_RE = re.compile(r"\b(?:overtredelses|(?:lov)?brots|lovbrudds)gebyr(?:et)?\b", re.IGNORECASE)
_SANCTIONS = (("order", _ORDER_RE), ("fine", _FINE_RE), ("penalty", _PENALTY_RE))
# "kan ilegge", "kan det fastsettes", "gir de pålegg": the sentence gives the power, it does not only speak of it.
_POWER_RE = re.compile(r"\b(?:kan|skal|gir|gjev|fastsetter|ilegger)\b", re.IGNORECASE)
# Sentences that tell more about a sanction someone else has the power to give: its size, its end, its effects, the court's part.
_DETAIL_RE = re.compile(r"\b(?:nærmere|nærare|utmåling\w*|virkninger|verknader|grunnlag|tvangsgrunnlag|foreldes|forelda|tilfaller|tilfell|frafalle|fråfalle|bortfaller|"
                        r"fristen\s+avbrytes|vurderingen|avgjørelsen\s+av\s+om|innkrev\w*|kreve\s+inn|retten|begjæring\w*)\b|\bstørrelse|\bstorleik", re.IGNORECASE)
_ON_A_KOMMUNE_RE = re.compile(rf"\b(?:til|overfor|for|mot|ilegg\w*|pålegg\w*)\s+(?:ein|en|den\s+enkelte|dei|de)?\s*{_KOMMUNE}\b", re.IGNORECASE)
_BY_A_KOMMUNE_RE = re.compile(rf"\b(?:kan|skal)\s+{_KOMMUNE}\b(?!\s+(?:\w+\s+)?(?:ilegges|påleggast|pålegges))|\b{_KOMMUNE}\s+(?:kan|skal)\s+(?:ilegge|påleggje|pålegge|gi|gje|fastsette|fastsetje|fatte|treffe|gjere)\b", re.IGNORECASE)


def sentences(text: str) -> list[str]:
    return [s for s in (part.strip() for part in _SENTENCE_END_RE.split(text)) if s]


def _supervision(sentence: str) -> dict[str, Any] | None:
    """The first words of supervision in the sentence that are over a kommune or over the law, or None."""
    if _TILSYN_RE.search(sentence) and (match := _CHAPTER_30_RE.search(sentence)):
        return {"form": "chapter_30", "over": "kommune", "words": match.group(0)}
    for form, pattern in (("supervises", _SUPERVISES_RE), ("is_authority", _AUTHORITY_RE), ("appoints", _APPOINTS_RE)):
        for match in pattern.finditer(sentence):
            after = sentence[match.end():]
            if _KOMMUNE_RE.search(after):
                return {"form": form, "over": "kommune", "words": match.group(0)}
            names_nobody = _OVER_THE_LAW_RE.match(after) or _AN_AUTHORITY_RE.search(match.group(0))
            if names_nobody and not _FIRMS_ONLY_RE.search(match.group(0)):
                return {"form": form, "over": "law", "words": match.group(0)}
    return None


def _sanctions(sentence: str) -> Iterable[dict[str, Any]]:
    """The sanctions the sentence gives the power to use, on a kommune or on whoever breaks the law. None that a kommune gives."""
    if not _POWER_RE.search(sentence) or _DETAIL_RE.search(sentence) or _BY_A_KOMMUNE_RE.search(sentence):
        return
    on_a_kommune = bool(_ON_A_KOMMUNE_RE.search(sentence))
    if not on_a_kommune and (_KOMMUNE_RE.search(sentence) or _FIRMS_ONLY_RE.search(sentence)):
        return
    for form, pattern in _SANCTIONS:
        if match := pattern.search(sentence):
            yield {"form": form, "over": "kommune" if on_a_kommune else "law", "words": match.group(0)}


def statements(text: str) -> list[dict[str, Any]]:
    """Every sentence of the text that gives a power the reader knows, with the power, its form and whom it falls on."""
    found = []
    for sentence in sentences(text):
        if supervision := _supervision(sentence):
            found.append({"power": "supervision", **supervision, "sentence": sentence})
        found += [{"power": "sanction", **sanction, "sentence": sentence} for sanction in _sanctions(sentence)]
    return found


def _records(section_id: str, entry: Mapping[str, Any]) -> list[dict[str, Any]]:
    """One record per power and per whom it falls on: a section may give one supervision of kommuner and one of everybody."""
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for ordinal, _, text in entry["paragraphs"]:
        for statement in statements(text):
            shown = {key: statement[key] for key in ("form", "words", "sentence")}
            grouped.setdefault((statement["power"], statement["over"]), []).append({"paragraph": ordinal, **shown})
    section, law = entry["section"], entry["law"]
    return [{
        "id": f"supervision_power:{section_id.split(':', 1)[1]}:{power}:{over}",
        "type": RECORD_TYPE,
        "method": METHOD,
        "method_version": METHOD_VERSION,
        "section": section_id,
        "section_number": section.get("number"),
        "section_title": section.get("title"),
        "law": law["id"],
        "law_title": law.get("short_title") or law.get("title"),
        "power": power,
        "over": over,
        "duty_kind": DUTY_KIND[over],
        "chapter_30_applies": bool(_CHAPTER_30_RE.search(text_of(entry))),
        "statements": said,
        "review_status": "unreviewed",
    } for (power, over), said in sorted(grouped.items())]


def supervision_powers(nodes: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Every candidate in a law graph, and the sections that were read."""
    texts = section_texts(nodes)
    found = [record for section_id, entry in sorted(texts["sections"].items()) for record in _records(section_id, entry)]
    supervised = {r["law"] for r in found if r["power"] == "supervision"}
    records = [r for r in found if r["power"] == "supervision" or r["over"] == "kommune" or r["law"] in supervised]
    return {"records": records, "texts": texts, "counts": dict(Counter(f"{r['power']}:{r['over']}" for r in records))}
