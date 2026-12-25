"""Who a section of law lets make regulations, read from the section's own words (issue #593).

A regulation's header names the sections it is made under. Such a section nearly always says who may make it, in one of a
few fixed forms: "Departementet kan gi forskrift om …", "Kongen gir nærmere forskrifter …", "Nærmere regler gis av
departementet". ``powers`` finds those sentences and the body each one names. It adds nothing: the sentence is the law's, word
for word, and the body is the word that stands in it.

**The body must be the one that makes the rules.** It is the subject of a verb that makes them, or the one they are made by,
"fastsettes av departementet i forskrift". A sentence that only mentions a regulation ("Tilsynet kan gi gebyr ved brudd på krav i
forskrift", "med mindre annet følger av forskrift gitt av departementet") gives no body. To miss one is the smaller fault:
the page then says that it does not know.

**What it does not see.** That the body named has passed the power on to another; which of several sentences the regulation
was made under; and forms it does not know. It is never guessed from the ministry in the header.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

# A body as the law names it: the general words, and the names built on an ending ("Mattilsynet", "Domstoladministrasjonen").
_GENERAL = r"Kongen|Kongen i [Ss]tatsråd|Stortinget|Stortingets presidentskap|(?:[Vv]edkommende )?[Dd]epartement(?:et)?|[Mm]inisteriet|[Kk]ommunen|[Kk]ommunestyret(?: selv)?|[Ff]ylkeskommunen|[Ff]ylkestinget(?: selv)?|[Ss]tatsforvalteren|[Dd]irektoratet|[Tt]ilsynet|[Mm]yndighet(?:a|en|ene)|Norges Bank|Statens [a-zæøå]+(?:tilsyn|verk|vesen)?|Høyesterett|[Ss]tyret(?: selv)?|(?:[Uu]tdannings)?[Ii]nstitusjonene?|Universiteter og høyskoler|[Rr]iksadvokaten"
_NAMED = r"NOKUT|Direktoratet for (?:medisinske produkter|samfunnssikkerhet og beredskap|strålevern og atomsikkerhet|byggkvalitet)|[A-ZÆØÅ][a-zæøå]+(?:-(?:,| og) [a-zæøå-]+)*departementet|Norges vassdrags- og energidirektorat|[A-ZÆØÅ][\wæøåÆØÅ-]*(?:tilsynet|direktoratet|verket|administrasjonen|etaten|myndighet(?:a|en|ene)|instituttet|vesenet|utvalget|nemnda|kommisjonen|styret|rådet|universitetet|banken)|[Tt]ilsynsmyndighet(?:a|en|ene)"
BODY = rf"(?:Kongen i [Ss]tatsråd|{_NAMED}|{_GENERAL})"
_WHO = rf"({BODY})(?:(?:,| og| eller) ({BODY}))?(?: eller den (?:han|det|[Kk]ongen|departementet) (?:gir fullmakt(?: til)?|gir myndighet(?: til)?|bemyndiger|bestemmer|utpeker))?"
_MODAL = r"(?:kan|skal|må)"
_MAKES = r"(?:gir|gjev|gjer|fastsetter|fastset|utferdiger|utferder)"
_MAKE = r"(?:gi|gje|gjeve|fastsette|fastsetje|fastsetja|fastsetta|utferdige|utstede)"
_MADE = r"(?:gis|gjevast|fastsettes|fastsetjast|fastsettast|bestemmes|reguleres|utferdiges|utferdes|(?:blir|vert) (?:gitt|gjeve|fastsatt|fastsett))"
# The rules that are made: "forskrift", "nærmere regler". Not "forskriften", which is one that is there already.
_RULES = r"(?:(?:overgangs|unntaks|sær)?(?:forskrift(?:er)?|føresegn(?:er)?|regler|reglar|bestemmelser|føresegner)|retningslinjer og forskrifter)(?! (?:for|om) (?:sitt|sin|sine) |\w| til sonen)"
_BY = r"(?:(?:(?:i|ved) (?:enkeltvedtak|vedtak|avtale|instruks) eller )?(?:(?:i|ved|gjennom) )(?:enkeltvedtak eller )?(?:forskrift(?:er)?|føresegn(?:er)?))"
# What may stand between the verb and the rules: words that describe them, from a closed list.
_KIND = r"(?:(?:nærmere|nærare|nærmare|utfyllende|utfyllande|midlertidige?|mellombels|generelle|særlige?|særlege?|særskilte|særskilde|særskilt|ytterligere|slike?|de|dei|nødvendige?|andre|egne|supplerende|alminnelige|ålmenne|enkelte|felles|forskjellige|ulike|avvikende|øvrige|regulerende|detaljerte|bindende|lokale?|sentrale|administrative|tekniske|og|eller|samt|en|ei|ein),? ){0,5}"
# What may stand between "kan" and what the body does.
_ADV = r"(?:(?:også|òg|og|selv|sjølv|likevel|dessuten|videre|vidare|herunder|deretter|bare|berre|til enhver tid|likeledes|ellers|tilsvarende|i tillegg|om nødvendig|ved behov|når som helst|blant annet|blant anna|mellom anna|i særlige tilfeller|i særskilte tilfeller|i særlege tilfelle|for øvrig|for særlige tilfeller|etter søknad|når særlige grunner foreligger|med Stortingets samtykke),? ){0,3}"
# "fastsette gebyr i forskrift" makes one. "gi pålegg etter krav i forskrift" and "fristen som er fastsatt i forskrift" do not.
_SETS = r"(?:fastsette|fastsetje|fastsetja|fastsetta|bestemme|bestemma|regulere)"
_NOT_THERE = r"(?:(?!\b(?:fastsatt|fastsett|satt|gitt|gjeve|gjevne|bestemt|som|etter|fra|frå|hvis|dersom|når|med mindre)\b)[^.;])*?"
# "kan innenfor formålene etter § 1 gi forskrift": a phrase that holds no verb and no clause of its own.
_FOR = r"(?:(?:av hensyn til|av omsyn til|for|i|innen|innenfor|innanfor|på grunnlag av|på|under|ved|etter|med|til) (?:(?!\b(?:å|at|som|kan|skal|må|når|dersom|hvis|der|instruks)\b)[^.;]){1,120}? )?"
_MAKING = rf"(?:{_BY}\b(?! (?:gitt|fastsatt|etter|i medhold))|{_FOR}{_MAKE} {_KIND}{_RULES}\b|{_SETS} {_NOT_THERE}\b{_BY}\b(?! (?:gitt|fastsatt|etter|i medhold)))"
# "Departementet kan bestemme …, og gi nærmere regler om": a second verb of the same body, with no other clause between.
_ALSO = rf"(?:(?!\b(?:at|som|kan|skal|må|har|er)\b)[^.;])+?\b(?:og|eller|samt) (?:kan )?(?:herunder )?{_MAKE} {_KIND}{_RULES}\b"
# "Departementet skal føre register, og kan gi forskrift om": the same with its own "kan", where no other body stands between.
_THEN = rf"(?:(?!\b{BODY}\b)[^.;])+? og kan (?:også |òg )?{_MAKE} {_KIND}{_RULES}\b"
_LEAD = r"(?:\([0-9]+\) |[a-zæøå]\) |[0-9]+\. |§ [0-9-]+ ?[a-z]?\. )?"
_START = rf"(?:^{_LEAD}|, (?:og|men) )"
_ACTIVE = re.compile(rf"{_START}{_WHO} (?:{_MODAL} {_ADV}(?:{_MAKING}|{_ALSO}|{_THEN})|{_MAKES} {_ADV}(?:{_BY} )?{_KIND}{_RULES}\b|(?:fastsetter|fastset) {_NOT_THERE}\b{_BY}\b)")
# The same after something else in the main clause: "Når …, kan departementet i forskrift", "For alle varer kan Kongen gi forskrift"
_TURNED = re.compile(rf"\b(?:{_MODAL} {_WHO} {_ADV}(?:{_MAKING}|{_ALSO}|{_THEN})|{_MAKES} {_WHO} {_ADV}(?:{_KIND}{_RULES}|{_BY})\b)")
# "Nærmere forskrifter om … gis av departementet", "… fastsettes av Kongen i forskrift"
_UNLESS = r"\b(?:med mindre|dersom|hvis|viss)\b"
_PASSIVE = re.compile(rf"^{_LEAD}{_KIND}{_RULES}\b(?:(?!\b(?:som|kan ikke)\b)[^.;])*?\b{_MADE} av {_WHO}(?=[ .,;]|$)|^(?:(?!{_UNLESS})[^.;])*?\b{_MADE} (?:av {_WHO} {_BY}\b|{_BY} av {_WHO}(?=[ .,;]|$))", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.;:])\s+(?=[A-ZÆØÅ(§])|\n+")


# An act that passes power on says so in its title: "Delegering av myndighet til Luftfartstilsynet etter luftfartsloven".
_PASSES_ON = re.compile(r"\bdeleg(?:ering|asjon)|\b(?:myndighets|ansvars|funksjons)fordeling|\b(?:tildeling|overføring) av (?:\w+ )?(?:myndighet|fullmakt|kompetanse|ansvar)", re.IGNORECASE)


def passes_on(title: str | None) -> bool:
    """Whether an act named as basis is one that passes power on, by the words of its title. To whom, the title or the act says."""
    return bool(_PASSES_ON.search(title or ""))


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
