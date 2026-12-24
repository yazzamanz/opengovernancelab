"""Who a section of law lets make regulations, read from the section's own words (issue #593).

A regulation's header names the sections it is made under. Such a section nearly always says who may make it, in one of a
few fixed forms: "Departementet kan gi forskrift om …", "Kongen gir nærmere forskrifter …", "… fastsettes av departementet i
forskrift". ``powers`` finds those sentences and the body each one names. It adds nothing: the sentence is the law's, word
for word, and the body is the word that stands in it.

**What it does not see.** That the body named has passed the power on to another, which the packs do not state in a form that
can be read; which of several sentences the regulation was made under; and forms it does not know. A sentence it cannot read
gives no body. It is never guessed from the ministry in the header.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

# A body as the law names it: the general words, and the names built on an ending ("Mattilsynet", "Domstoladministrasjonen").
_GENERAL = r"Kongen|Kongen i statsråd|Stortinget|Stortingets presidentskap|(?:[Vv]edkommende )?[Dd]epartement(?:et)?|[Mm]inisteriet|[Kk]ommunen|[Kk]ommunestyret|[Ff]ylkeskommunen|[Ff]ylkestinget|[Ss]tatsforvalteren|[Dd]irektoratet|[Tt]ilsynet|[Mm]yndighet(?:a|en|ene)|Norges Bank|Statens [a-zæøå]+(?:tilsyn|verk|vesen)?|Høyesterett|[Ss]tyret|(?:[Uu]tdannings)?[Ii]nstitusjonene?|Universiteter og høyskoler|[Rr]iksadvokaten"
_NAMED = r"[A-ZÆØÅ][\wæøåÆØÅ-]*(?:tilsynet|direktoratet|verket|administrasjonen|etaten|myndighet(?:a|en|ene)|instituttet|vesenet|utvalget|nemnda|kommisjonen|styret|rådet|universitetet|banken)|[Tt]ilsynsmyndighet(?:a|en|ene)|[A-ZÆØÅ][a-zæøå]+ment(?:et)?"
BODY = rf"(?:Kongen i statsråd|{_NAMED}|{_GENERAL})"
_MODAL = r"(?:kan|skal|må)"
_MAKES = r"(?:gir|gjev|gjer|fastsetter|fastset|utferdiger|utferder)"
_MAKE = r"(?:gi|gje|gjeve|fastsette|fastsetje|fastsetja|utferdige|utstede)"
# The rules that are made: "forskrift", "nærmere regler". Not "forskriften", which is one that is there already.
_RULES = r"(?:forskrift(?:er)?|føresegn(?:er)?|regler|reglar|bestemmelser)"
_BY_RULES = r"(?:i|ved|gjennom) (?:forskrift(?:er)?|føresegn(?:er)?)"
# Between the verb and the rules only what describes them: "gi unntak fra forskrift" is not to make one.
_WORDS = r"(?:(?!fra\b|frå\b|etter\b|av\b|med\b|mot\b|for\b|unntak\b|dispensasjon\b)[\wæøå]+,? ){0,5}"
_LEAD = r"(?:\([0-9]+\) |[a-z]\) |[0-9]+\. )?"
_WHO = rf"({BODY})(?:(?:,| og| eller) ({BODY}))?"
_ACT = rf"(?:[^.;]*?\b{_BY_RULES}\b|(?:[^.;]*?\b)?{_MAKE} {_WORDS}{_RULES}\b)"
# "Departementet kan gi forskrift om", "Departementet kan ved forskrift", "Kongen gir nærmere regler om"
_ACTIVE = re.compile(rf"^{_LEAD}{_WHO} (?:{_MODAL} {_ACT}|{_MAKES} {_WORDS}{_RULES}\b)")
# The same after a clause: "Når …, kan departementet i forskrift", "For alle varer kan Kongen gi forskrift"
_TURNED = re.compile(rf"\b(?:{_MODAL} {_WHO} {_ACT}|{_MAKES} {_WHO} {_WORDS}{_RULES}\b)")
# "Nærmere forskrifter gis av departementet", "fastsettes av Kongen i forskrift", "i forskrift gitt av Kongen"
_PASSIVE = re.compile(rf"\b{_RULES}\b[^.;]*?\b(?:gis|gjevast|fastsettes|fastsetjast|utferdiges|gitt|gjeve|fastsatt|fastsett) av {_WHO}\b|\b(?:fastsettes|fastsetjast|bestemmes|reguleres) av {_WHO} {_BY_RULES}\b", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.;:])\s+(?=[A-ZÆØÅ(§])|\n+")


def sentences(text: str) -> Iterator[str]:
    for part in _SENTENCE.split(text or ""):
        if part := " ".join(part.split()):
            yield part


def name_of(body: str) -> str:
    """The body as a reader meets it alone: a general word in lower case but for Kongen and Stortinget, a name as it stands."""
    general = re.fullmatch(_GENERAL, body) and not body.startswith(("Kongen", "Stortinget", "Norges", "Høyesterett", "Statens"))
    return body[0].lower() + body[1:] if general or body.startswith("Tilsynsmyndighet") else body


def powers(text: str) -> list[dict[str, object]]:
    """Each sentence that lets someone make regulations, with the bodies it names, in the order of the text."""
    found = []
    for sentence in sentences(text):
        if hit := _ACTIVE.search(sentence) or _TURNED.search(sentence) or _PASSIVE.search(sentence):
            found.append({"quote": sentence, "bodies": list(dict.fromkeys(name_of(b) for b in hit.groups() if b))})
    return found
