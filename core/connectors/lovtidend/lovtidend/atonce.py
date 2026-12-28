"""What an act in Norsk Lovtidend says takes effect at once: "trer i kraft straks" (issue #1089).

Lovdata's note under a section gives no day for a change when the act says "straks". The act's own sentence is then what there is, with the
day the act was announced (the header's "Kunngjort"). This module reads the sentence, word for word. **It works out no day**: an act can be
announced weeks after it was adopted, and the sentence does not say which of the two days it means.

One record for each act in the packs, so that an act that says nothing of this kind can be told from one the packs do not have:

- ``announced``: the date in "Kunngjort";
- ``at_once``: ``[{"words": …, "sections": null}]`` when the act says it of the whole of itself ("Loven trer i kraft straks."), or
  ``{"words": …, "law": "barnevernsloven", "sections": ["1-2", "5-1", …]}`` for each sentence that names sections. ``law`` is the name the
  sentence gives the law, or null.

**Where in doubt, nothing.** A sentence counts only when the whole of it has one of the shapes below. One with an exception ("med unntak av
§ 3"), a part ("Endringene under I"), a range ("§§ 3 til 7") or two laws is not read. Neither is a sentence about the whole act when the act
says anything else of when something takes effect ("Endringen av § 4 gjelder likevel fra 1. januar 2010"), a section that another such sentence in the act names too ("§ 2-8 sjunde ledd trer i kraft
1. juli"), or a sentence that names no law when the act's header lists more than one document it changes. An empty list therefore says only
that no such sentence was read. It is often empty for an act that does take effect at once, since the reader leaves an act when it meets words it does not know.
"""

from __future__ import annotations

import re
from typing import Any

from .changes import _CHANGED_RE, _LISTED_RE
from .repeals import blocks

_SENTENCE = re.compile(r"(?<=[a-zæøå0-9)])\.\s+(?=[A-ZÆØÅ§])")
_WHEN = r"(?:(?:trer|trår|settes|blir satt|vert sett)\s+(?:i\s?kraft\s+straks|straks\s+i\s?kraft)|(?:tek|tar)\s+til\s+å\s+gjelde\s+straks|(?:blir|vert)\s+sette?\s+i\s+verk\s+straks|gjelder\s+straks|gjeld\s+straks)"
# What may follow: what the change has effect for, or until when it applies. It says nothing against "straks".
_REST = r"(?P<rest>(?:,?\s*(?:og\s+)?(?:med\s+(?:virkning|verknad)|(?:gis|får)\s+virkning|gjelder|varer|opphører|oppheves)\b.*)?)"
_EXCEPT = re.compile(r"\bunn?a?tak|\bunntatt|\bunnateke|\bbortsett\b|\butanom\b|\bikk(?:e|je)\b|\bmen\b|\bmens\b", re.IGNORECASE)   # anywhere in the sentence
_LEFT_OUT = re.compile(r"\bunn?a?tak|\bunntatt|\bunnateke", re.IGNORECASE)
_AGAINST = re.compile(r"§|\bkap(?:ittel|itlet|\.)?\s*\d|\bdel(?:en)?\s+[IVX\d]|kraft|\bverk\b|bestemmer|fastset", re.IGNORECASE)   # in what follows "straks"
_LAW = r"(?:[a-zæøå]+-,?\s+(?:og\s+)?)*[a-zæøå]*lov(?:en|a)"   # one law's name: "barnevernsloven", "plan- og bygningsloven"
_WHOLE = re.compile(rf"^(?:Denne\s+|Dette\s+|Disse\s+)?(?:lov(?:en|a)?|forskrift(?:en|a)?|vedtaket|instruks(?:en)?|delegeringen|endring(?:en|ene|a|ane)|(?:endrings(?:lov|forskrift)|forskrifts?endring)(?:en|a|ene|ane))"
                    rf"(?:\s+her)?\s+{_WHEN}{_REST}\.?$", re.IGNORECASE)
_NAMED = re.compile(rf"^(?P<change>Endring(?:en|ene|a|ane)\s+i\s+)?(?:(?P<law>{_LAW}|forskriften|forskrifta)\s+)?(?P<list>§.*?)\s+{_WHEN}{_REST}\.?$", re.IGNORECASE)
_MANY = re.compile(r"^§§\s*(\d[\w-]*(?:\s[a-z])?(?:\s*(?:,|og|samt)\s*\d[\w-]*(?:\s[a-z])?)*)$")
_ONE = re.compile(r"(?<!§)§\s*(\d+[A-Za-z]?(?:-\d+[A-Za-z]?)*(?:\s[a-z](?=\s*(?:,|$|og\b|samt\b|første|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende|nytt?\b|nye\b|nr\b|bokstav|overskrift)))?)")
_WITHIN = re.compile(r"^(?:\s|,|\b(?:og|samt|første|andre|annet|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende|siste|nytt?|nye|ledd|punktum|setning|bokstav|nr\.?|nummer|overskriften?|[a-zæøå]|\d+)(?![\wæøå]))*$", re.IGNORECASE)
# Any word on when something takes effect. "Gjelder" counts with a day to begin from anywhere after it: "gjelder likevel fra 1. januar 2010", "gjelder denne
# forskriften fra 1. oktober 2009". "I kraft av" is not about a day.
_DAY = r"(?:og\s+med\s+)?(?:\w+dag\s+)?(?:den\s+)?(?:\d|ti(?:d|da|den)?\b|dag\w*|dato\w*|nevnte\s+dato|(?:det\s+)?tidspunkt\w*|(?:same|samme)\s+(?:ti|da)\w*|kunngj\w+|inntekts\w+|regnskaps\w+|rekneskaps\w+)"
_WHEN_AT_ALL = re.compile(rf"\bi\s?kraft\b(?!\s+av\b)|\bikraft|\bi\s+verk\b|\btil\s+å\s+gjelde\b"
                          rf"|\b(?:gjelder|gjeld|gjelde|gjeldende|anvendes|iverksettes|virkning|verknad)\b[^;:]{{0,400}}?\b(?:straks\b|(?:fra|frå)\s+(?:det\s+)?{_DAY})"
                          r"|\b(?:gjelder|gjeld|gjelde)\s+(?:(?:likevel|bare|berre)\s+)*(?:fra|frå)\b"
                          r"|\b(?:gjelder|gjeld|gjelde|virkning|verknad)\s+(?:likevel\s+)?(?:ikk(?:e|je)\s+)?(?:først|fyrst|tidligst|tidlegast|før)\b"
                          r"|\b(?:settes|sett|sette|trer)\s+i\s?kraft\b"
                          r"|\b(?:gjelder|gjeld|gjelde|anvendelse|virkning|verknad)\b[^;:]{0,300}?\b(?:19|20)\d\d\s+(?:og|eller)\s+(?:senere|seinare)\b"
                          r"|\blikevel\b[^;:]{0,100}?\b(?:virkning|verknad|gjelde|gjeld|gjelder|anvendes)\b"
                          r"|\bbind(?:ende|ande)\b[^.;:]{0,40}?\bfr[aå]\b|\b(?:virkning|verknad)\s+fr[aå]\s+og\s+med\b"
                          r"|\b(?:først|fyrst)\s+(?:\w+\s+){0,3}?fr[aå]\s+(?:og\s+med\s+)?(?:\d|januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember)", re.IGNORECASE)
# "Samtidig oppheves …", "Fra samme tid …" and "Når loven trer i kraft, …" hang on the day of the act itself, and say no other day.
_HANGS_ON = re.compile(r"^(?:Samtidig\b|Fr[aå]\s+(?:den\s+)?(?:samme|same)\s+ti|Når\s+(?:denne\s+)?(?:lov|forskrift|endring|vedtak)\w*(?:\s+her)?\s+(?:trer|tar|tek)\b)(?!.*\b(?:bestemmer|fastset\w*|avgjer|senere|seinare|gjeld(?:er)?|skal\s+gjelde|ikk(?:e|je)|unn?a?t\w+)\b|.*\bfr[aå]\s+(?:og\s+med\s+)?\d)", re.IGNORECASE)
# Beside the sentence on the whole act, in the same paragraph, only what is known to say nothing against it may stand: what is repealed at the same time, how long
# the act applies, and who may give transitional rules. An unknown sentence there leaves the act unread: phrases that set a day are too many to list.
_ACT = r"(?:(?:denne|dette|disse)\s+)?(?:lov(?:en|a)|forskrift(?:en|a)?|vedtaket|instruksen|endring(?:en|ene|a|ane)|bestemmelsen)(?:\s+her)?"
_BESIDE = re.compile(r"^(?:(?:Samtidig|Fr[aå]\s+(?:samme|same|sammen)\s+(?:tid\w*|dag|dato))\s+(?:oppheves|vert|blir)\b"
                     rf"|{_ACT}\s+(?:gjelder\s+(?:frem\s+|fram\s+)?(?:til|inntil)|opphører|oppheves)\b"
                     r"|(?:Departementet|Kongen)\s+kan\s+(?:gi|fastsette|gje)\s+(?:nærmere\s+|nærare\s+)?overgangs\w+\.?$)(?!.*\b(?:gjelder\s+fra|gjeld\s+frå|likevel|først|virkning|verknad|kraft)\b)", re.IGNORECASE)
# A sentence about the changes themselves, or about the act with a date, wherever it stands: "Endringene gjelder likevel bare ved inndriving av krav som forfaller 1. mars 2002 eller senere".
_OF_THE_ACT = re.compile(r"^\W*(?:\(?(?:\d{1,2}|[a-zæøå])[.)]\s*)?(?:(?:(?:De\s+)?øvrige\s+|Resten\s+av\s+)?endring(?:en|ene|a|ane|er|ar)\b.*\b(?:gjeld\w*|virkning\w*|verknad\w*|anvend\w*|i\s?kraft)\b"
                         r"|(?:(?:Denne|Dette)\s+)?(?:lov(?:en|a)?|forskrift(?:en|a)?|vedtaket)(?:\s+her)?\s+(?:gjeld\w*|(?:får|gis|har|skal\s+ha)\s+(?:virkning|verknad))\b.*(?:\b(?:19|20)\d\d\b|bestemmer|fastset))", re.IGNORECASE)
# After that paragraph, any of these words is enough to leave the act unread.
_AFTER = re.compile(r"\b(?:gjeld\w*|virkning\w*|verknad\w*|anvend\w*|i?kraft\w*|unn?a?tak\w*|unntatt|unnateke|likevel|først|fyrst|sen(?:ere|est)|seina(?:re|st)|bare|berre|tidligst|tidlegast)\b", re.IGNORECASE)
_TITLE = re.compile(r"^(?:(?:delt|delvis|vedtak\s+om|forskrift\s+om)\s+)*ikraft\w+\s+av\b(?!.*\b(?:trer|gjelder|gjeld|tek|settes|skjer|bestem\w*|senere|seinare)\b)", re.IGNORECASE)


def _key(number: str) -> str:
    return re.sub(r"\s+", "", number).lower()


def _sections(listed: str) -> list[str] | None:
    """The numbers of the sections in a list, or None when a word in it is not known."""
    if many := _MANY.match(listed):
        return [_key(n) for n in re.split(r"\s*(?:,|\bog\b|\bsamt\b)\s*", many[1])]
    found = [_key(m[1]) for m in _ONE.finditer(listed)]
    return list(dict.fromkeys(found)) if found and _WITHIN.match(_ONE.sub(" ", listed)) else None


def said_in(texts: list[str]) -> list[dict[str, Any]]:
    """What the blocks of an act say takes effect at once: the sentences that name sections, or else the one on the whole act when nothing in the act speaks against it."""
    whole, named, others = [], [], []
    at = None   # where the sentence on the whole act stands
    for place, text in enumerate(texts):
        for sentence in _SENTENCE.split(text):
            if not _WHEN_AT_ALL.search(sentence):
                if _OF_THE_ACT.match(sentence) and not _BESIDE.match(sentence.strip()):
                    others.append(sentence)
                if _LEFT_OUT.search(sentence) and "straks" in text and not _BESIDE.match(sentence.strip()):   # "Loven trer i kraft straks. Kapittel 3 er unntatt."
                    others.append(sentence)
                continue
            words = sentence.strip().rstrip(".") + "."
            if re.search(r"\bstraks\b", sentence, re.IGNORECASE) and _EXCEPT.search(sentence):
                others.append(sentence)
            elif (found := _WHOLE.match(sentence)) and not _AGAINST.search(found["rest"]):
                whole.append({"words": words, "law": None, "sections": None})
                at = place
            elif (found := _NAMED.match(sentence)) and not _AGAINST.search(found["rest"]) and (sections := _sections(found["list"])):
                law = (found["law"] or "").lower()
                law = None if law in ("", "loven", "lova", "forskriften", "forskrifta") else law
                if law or found["change"]:  # "§ 2 trer i kraft straks" can be the act's own § 2
                    named.append({"words": words, "law": law, "sections": sections})
            elif not _HANGS_ON.match(sentence):
                others.append(sentence)
    for said in named:
        said["sections"] = [n for n in said["sections"] if not any(n in {_key(m[1]) for m in _ONE.finditer(other)} for other in others if not _TITLE.match(other))]
    named = [said for said in named if said["sections"]]
    if named or len(whole) != 1 or others:
        return named
    beside = [s.strip() for s in _SENTENCE.split(texts[at]) if s.strip().rstrip(".") + "." != whole[0]["words"]]
    return whole if all(_BESIDE.match(s) or _HANGS_ON.match(s) for s in beside) and not any(_AFTER.search(t) for t in texts[at + 1:] if not (_BESIDE.match(t) or _HANGS_ON.match(t))) else []


def read_act(act: str, announced: str | None, markup: str) -> dict[str, Any]:
    day = re.match(r"\d{4}-\d{2}-\d{2}", announced or "")
    said = said_in(blocks(markup)) if "straks" in markup else []
    listed = _CHANGED_RE.search(markup)
    if len(set(_LISTED_RE.findall(listed[1])) if listed else ()) != 1:  # which of the documents an unnamed law is cannot be told
        said = [s for s in said if s["sections"] is None or s["law"]]
    return {"type": "announcement", "act": act, "announced": day[0] if day else None, "at_once": said}
