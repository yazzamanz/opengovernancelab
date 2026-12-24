"""Duties on a kommune in words the first duty reader does not know (issues #327 and #375).

The reader in this package (``duties``, version 2) knows the kommune right beside "skal". This one is run on the sections it
does **not** mark, in laws and in central regulations, and looks for the forms that hand readings found missing. Each
statement says in ``form`` which one it is:

- ``other_subject``: the kommune under another name, or with words between. "Hver kommune skal …", "Bostedskommunen skal …",
  "Kommunen som barnehagemyndighet skal …", "Den kommunen der et barn oppholder seg, har ansvaret …", "Valgstyret skal …",
  "Kommunen må …".
- ``present``: the present tense for a task that is given. "Kommunen avgjør søknader …", "…, dekker kommunen reiseutgiftene".
  Not where the words leave the choice to the kommune: "avgjør selv om …", "fastsetter hvordan …", "gir forskrift …".
- ``passive``: a passive in the present with the kommune as the one who acts. "Utgifter … utredes av kommunen."
- ``responsible``: "Kommunen er ansvarlig for …", "Ansvaret … ligger til kommunestyrene".
- ``authority``: "Kommunen er forurensningsmyndighet …".
- ``ban``: "Kommunen kan ikke …", "Kommunen kan bare …". A ban is a duty by the question the readers are judged with
  (``core/ontology/lab/duty_pattern_test/README.md``). Whether a limit on something the kommune may choose to do should
  count, is for a lawyer to say, so these stand under a form of their own and can be left out.

It is a method with a name and a count of its own, and the first reader is left as it was, because the readers of kinds and of
reporting duties were counted on the first reader's sections. What comes out is a list of candidates for a person to judge.
How often it is right is counted in ``core/ontology/lab/run_duty_other_words_test.py``.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from typing import Any

from . import _NOT_RE, sentence_around, states_a_right, text_of, variety

METHOD = "kommune_duty_in_other_words"
METHOD_VERSION = 1
FORMS = ("other_subject", "present", "passive", "responsible", "authority", "ban")

_W = r"[\wæøåÆØÅ-]+"
# --- who must act ---------------------------------------------------------------------------------------------------
_WHICH = (r"(?:alle|kvar|hver|vedkommande|vedkommende|den\s+enkelte|den\s+einskilde|hver\s+enkelt|kvar\s+enkelt|kvar\s+einskild|ein|en|den\s+aktuelle|den|en\s+annen|"
          r"berørte|aktuelle|andre|de\s+enkelte|dei\s+enkelte|dei\s+einskilde|de|dei)")
_NAMED = (rf"(?:(?:{_W})?kommun(?:en|ane|ene|ar|er)|{_WHICH}\s+(?:fylkes)?kommune[nr]?|"
          r"kommunale\s+(?:og\s+(?:fylkeskommunale|statlige)\s+)?(?:myndigheter|institusjoner|instanser|organer|organ|verksemder|virksomheter)|"
          r"(?:statlige|private|offentlige)\s+og\s+kommunale\s+(?:myndigheter|instanser|institusjoner|organer|organ))")
_KOMMUNE_BODY = (r"(?:kommunestyre(?:t|ne|r)?|formannskapet|kommunedirektøren|kommunerådet|planmyndigheten|planstyresmakta|"
                 r"(?:kommunale?\s+)?barneverns?t(?:jeneste|eneste)n?a?|sosialtjenesten|valgstyret|stemmestyret|kommunelegen|kommunelegane|"
                 r"bygningsmynd(?:ighet|igheit)(?:en|ene|a)|ordføreren|ordføraren|kommuneoverlegen|helsestasjonen)")
_FYLKE_BODY = r"(?:fylkesting(?:et|ene|a)?|fylkesutvalget|fylkesrådet|fylkesvalgstyret|fylkesordføreren|fylkesordføraren)"
_ONE = rf"(?:{_NAMED}|{_KOMMUNE_BODY}|{_FYLKE_BODY})"
_WHO = rf"\b{_ONE}(?:\s*,\s*{_ONE})*(?:\s+(?:og|eller|og/eller|/)\s+{_ONE})?"
_FYLKE_RE = re.compile(rf"\bfylkeskommun|{_FYLKE_BODY}", re.IGNORECASE)
_KOMMUNE_RE = re.compile(rf"(?<!fylkes)kommun|{_KOMMUNE_BODY}", re.IGNORECASE)
# An election board is the kommune's in the rules on public elections. Elsewhere it is one for the staff's own representatives.
_ELECTIONS = frozenset({"law:2023-06-16-62", "law:1987-06-12-56", "forskrift:2024-11-05-2662", "forskrift:2008-12-19-1480"})
_ELECTION_BOARD_RE = re.compile(r"valgstyre|stemmestyre", re.IGNORECASE)

# --- what they must do ----------------------------------------------------------------------------------------------
_SELF = r"(?:\s+(?:selv|sjølv))?"
_BETWEEN = (rf"(?:\s+(?:også|òg|likevel|allikevel|i\s+tillegg|deretter|alltid|dermed|derfor|difor|straks|etter\s+søknad|"
            rf"som\s+{_W}(?:myndighet|myndigheit|eier|eigar|styresmakt)))?")
_DUTY = (r"(?:skal|pliktar|plikter|må|har\s+(?:(?:også|òg|likevel|framleis|fortsatt|et|eit|en|ei|et\s+særlig|et\s+særskilt|det\s+overordnede|det\s+overordna)\s+)?"
         r"(?:(?:hoved|hovud)?ansvar(?:et)?|plikt(?:en)?))")
_ACTS = "(?:" + "|".join(sorted((
    "avgjør avgjer fatter fattar treffer treff behandler behandlar handsamar fastsetter fastset fastsett vedtar vedtek vedtok velger vel tildeler beslutter oppnevner oppnemner "
    "utpeker utnemner peiker fører godkjenner godkjenn utarbeider utarbeidar dekker dekkjer betaler betalar bærer ber sørger sørgjer syter finansierer tilbyr tilbyd skaffer skaffar "
    "organiserer gjennomfører rapporterer gir gjev utsteder skriv sender oversender yter yt innkrever kontrollerer kontrollerar registrerer registrerar kunngjør kunngjer varsler "
    "varslar oppretter opprettar utfører ansetter tilsetter vurderer vurderar forvalter forvaltar fordeler fordelar følger følgjer legger legg beregner bereknar refunderer utbetaler "
    "utbetalar innhenter hentar utreder underretter informerer veileder rettleier prioriterer tar tek gjør gjer deler overtar inngår avgir avgjev uttaler skriver tildelar holder held "
    "innstiller").split(), key=len, reverse=True)) + ")"
_SUBJECT_FIRST_RE = re.compile(rf"{_WHO}{_SELF}{_BETWEEN}\s+{_DUTY}\b", re.IGNORECASE)
_VERB_FIRST_RE = re.compile(rf"\b(?:skal|pliktar|plikter|må)(?:\s+(?:også|òg|likevel|allikevel|derfor|difor|i\s+tillegg))?\s+{_WHO}\b", re.IGNORECASE)
_WITH_A_CLAUSE_RE = re.compile(r"(?:^|(?<=[.;:]\s))(?:(?:En|Ein|Den|De|Dei|Hver|Kvar|Alle)\s+(?:fylkes)?k|K|Fylkesk)ommun(?:e|en|er|ar|ene|ane)\s+(?:som|der)\s+[^.;:]{3,160}?,?\s+"
                               r"(?:skal|pliktar|plikter|må|har\s+(?:ansvar|ansvaret|plikt))\b")
_RESPONSIBLE_RE = re.compile(rf"{_WHO}{_SELF}{_BETWEEN}\s+er\s+(?:{_W}\s+)?(?:ansvarl[ei]ge?|ansvarlig|ansvarleg|forpliktet|pliktig|pliktige|forplikta)\b", re.IGNORECASE)
_LIES_WITH_RE = re.compile(rf"\b(?:påligger|påhviler|påkviler|ligger\s+(?:på|til)|ligg\s+(?:på|til))\s+{_WHO}\b|"
                           r"\ber\s+(?:kommunens|kommunenes|kommunen\s+sitt|fylkeskommunens|kommunestyrets)\s+(?:ansvar|plikt|oppgave|oppgåve)\b", re.IGNORECASE)
_AUTHORITY_RE = re.compile(rf"{_WHO}{_SELF}{_BETWEEN}\s+er\s+(?:{_W}\s+)?(?:{_W})?(?:myndighet|myndigheit|styresmakt|styresmakta|myndigheten)\b", re.IGNORECASE)
_BAN_RE = re.compile(rf"{_WHO}{_SELF}\s+kan\s+(?:ikke|ikkje|bare|berre|kun)\b", re.IGNORECASE)
_PRESENT_RE = re.compile(rf"{_WHO}{_SELF}{_BETWEEN}\s+{_ACTS}\b", re.IGNORECASE)
_PRESENT_VERB_FIRST_RE = re.compile(rf"\b{_ACTS}\s+{_WHO}\b", re.IGNORECASE)
_PASSIVE_RE = re.compile(rf"\b{_W}(?:es|ast|as)\s+(?:{_W}\s+){{0,2}}?av\s+(?:den\s+)?{_WHO}\b", re.IGNORECASE)

# --- where the words are not a duty ---------------------------------------------------------------------------------
_SUBORDINATE_RE = re.compile(r"\b(?:at|dersom|hvis|viss|når|om|som|der|hvor|kor|før|etter\s+at|fordi|da|mens|inntil|til|hva|kva|hvordan|korleis|enn|unntatt|med\s+mindre)\b[^,.;:]*$", re.IGNORECASE)
_NOT_THE_SUBJECT_RE = re.compile(r"\b(?:av|etter|for|fra|frå|hos|hjå|i|med|mellom|mot|om|overfor|på|til|under|ved|at|dersom|hvis|viss|når|som|enn|før|utenfor|innenfor|innen|gjennom|mens|"
                                 rf"inntil|der|hvor|da|og|eller|samt|via|uten|utan)\s+(?:{_W}\s+){{0,2}}$", re.IGNORECASE)
# "skal kommunen varsles", "skal vedkommende kommune ha hatt anledning", "skal den kommunen som …, orienteres"
_DONE_TO_RE = re.compile(rf"^\s+(?:(?:(?:også|selv|sjølv|alltid|straks|omgående|snarest)\s+)?(?:få|kunne|{_W}(?:es|as|ast)|gis|gjevast|bli|verte?|ha|ha\s+hatt)\b|"
                         rf"som\b[^,.]*,?\s+{_W}(?:es|ast)\b|i\s+saker\b[^.]*?,?\s(?:underrettes|varsles|varslast)\b)", re.IGNORECASE)
# The kommune may choose: "avgjør selv om …", "fastsetter hvordan …", "vedtar å …".
_A_CHOICE_RE = re.compile(r"^(?:\s+(?:selv|sjølv|og|likevel|da|nærmere))*\s+(?:om|å|hvor(?!\s+mange)|kor|hvordan|korleis|hva|kva|hvilke[nt]?|i\s+hvilke[nt]?|hvem|kven|når)\b", re.IGNORECASE)
_GIVES_RULES_RE = re.compile(r"^(?:\s+(?:selv|sjølv|nærmere|nærare|eventuelt))*\s+(?:forskrift|bestemmelser|føresegner|regler)", re.IGNORECASE)
# "gir kommunen fullmakt": somebody gives the kommune something.
_IS_GIVEN_RE = re.compile(r"^\s+(?:fullmakt|myndighet|rett|anledning|adgang|høve|et\s+grunnlag|grunnlag)\b", re.IGNORECASE)
# Norwegian puts the verb second, so a verb before its subject needs something else first.
_OPENS_WITH_ANOTHER_PART_RE = re.compile(r"^(?:Dersom|Hvis|Viss|Når|Ved|Etter|På|I|For|Så|Da|Med|Før|Fra|Frå|Som|Der|Utover|Til|Er|Har|Blir|Under|Deretter|Innen|Innan|Hvor|Mot|Uten|Ut|Finner|Finn)\b")
_NOT_AN_ACT_RE = re.compile(r"^(?:brukes|brukast|eies|eigast|drives|drivast|benyttes|omfattes|omfattast|ønskes|forutsettes|disponeres|nyttast|tas\s+i)\b", re.IGNORECASE)
_MAY_RE = re.compile(r"\b(?:kan|kunne|bør|skulle)\b", re.IGNORECASE)
_NOT_INSIDE_RE = re.compile(r"\b(?:ikke|ikkje)\b", re.IGNORECASE)

_PATTERNS = (
    ("other_subject", "subject_first", _SUBJECT_FIRST_RE), ("other_subject", "verb_first", _VERB_FIRST_RE), ("other_subject", "clause", _WITH_A_CLAUSE_RE),
    ("responsible", "subject_first", _RESPONSIBLE_RE), ("responsible", "lies_with", _LIES_WITH_RE), ("authority", "subject_first", _AUTHORITY_RE), ("ban", "subject_first", _BAN_RE),
    ("present", "subject_first", _PRESENT_RE), ("present", "verb_first", _PRESENT_VERB_FIRST_RE), ("passive", "agent", _PASSIVE_RE),
)


def _states_a_duty(text: str, match: re.Match[str], form: str, order: str, document_id: str | None) -> bool:
    """False when what stands around the words shows that they put no duty on the kommune."""
    words, before, after = match.group(0), text[:match.start()], text[match.end():]
    clause = re.split(r"[.;:]\s", before)[-1]
    part = re.split(r",\s*", clause)[-1]
    if "kommunikas" in words.lower() or _ELECTION_BOARD_RE.search(words) and document_id not in _ELECTIONS:
        return False
    if order == "subject_first" and (_NOT_THE_SUBJECT_RE.search(before) or _SUBORDINATE_RE.search(part)):
        return False
    if order in ("verb_first", "agent") and _SUBORDINATE_RE.search(part):
        return False
    if form == "other_subject" and order != "clause" and _DONE_TO_RE.match(after):
        return False
    if form in ("present", "passive") and words[0].islower() and not before.strip():  # a line of a list: who it is about stands above it
        return False
    if form == "present":
        if order == "subject_first" and part.strip() or order == "verb_first" and (not _OPENS_WITH_ANOTHER_PART_RE.match(clause.strip()) or _IS_GIVEN_RE.match(after)):
            return False
        if re.match(r"\s*(?:kan|skal|må)\b", after) or _A_CHOICE_RE.match(after) or re.search(r"\b(?:gir|gjev)\b", words, re.IGNORECASE) and _GIVES_RULES_RE.match(after):
            return False
    if form == "passive" and (_MAY_RE.search(part) or _SUBORDINATE_RE.search(words) or _NOT_AN_ACT_RE.match(words)):
        return False
    return not (form in ("responsible", "authority") and _NOT_INSIDE_RE.search(words))


def _levels(words: str) -> list[str]:
    return [level for level, pattern in (("fylkeskommune", _FYLKE_RE), ("kommune", _KOMMUNE_RE)) if pattern.search(words)]


def other_statements(text: str, document_id: str | None = None) -> list[dict[str, Any]]:
    """Every place in one piece of text that puts a duty on a kommune in one of the forms above. A place is reported once, under the first form that reads it."""
    taken: list[tuple[re.Match[str], str, str]] = []
    for form, order, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            if any(match.start() < other.end() and other.start() < match.end() for other, _, _ in taken) or not _states_a_duty(text, match, form, order, document_id):
                continue
            taken.append((match, order, form))
    taken.sort(key=lambda t: t[0].start())
    return [{"words": match.group(0), "order": order, "form": form, "levels": _levels(match.group(0)), "followed_by_not": bool(_NOT_RE.match(text[match.end():])),
             "sentence": sentence_around(text, match.start(), match.end())} for match, order, form in taken]


# Every pattern asks for one of these. Text without them is passed over at once: a build reads some 90,000 sections.
_WORTH_READING_RE = re.compile(r"kommun|fylkes|formannsk|valgstyre|stemmestyre|planstyresmakt|planmyndighet|bygningsmynd|ordfør|barnevern|sosialtj|helsestasj", re.IGNORECASE)


def other_candidate(section_id: str, entry: Mapping[str, Any]) -> dict[str, Any] | None:
    """The record for one section, with the fields of a record of the first reader, or None."""
    text = text_of(entry)
    if not _WORTH_READING_RE.search(text):
        return None
    statements = [{"paragraph": ordinal, "paragraph_kind": kind, **statement} for ordinal, kind, part in entry["paragraphs"] if _WORTH_READING_RE.search(part)
                  for statement in other_statements(part, entry["law"]["id"])]
    if not statements:
        return None
    section, document = entry["section"], entry["law"]
    return {
        "id": "kommune_duty:" + section_id.split(":", 1)[1], "type": "kommune_duty_section", "method": METHOD, "method_version": METHOD_VERSION,
        "section": section_id, "section_number": section.get("number"), "section_title": section.get("title"), "chapter_title": entry["chapter_title"] or None,
        "law": document["id"], "law_title": document.get("short_title") or document.get("title"), "eli": document.get("eli"),
        "levels": sorted({level for s in statements for level in s["levels"]}), "statements": statements,
        "every_statement_followed_by_not": all(s["followed_by_not"] for s in statements), "also_states_a_right": states_a_right(text),
        "variety_from_words": variety(text), "review_status": "unreviewed",
    }


def in_other_words(found: Mapping[str, Any]) -> dict[str, Any]:
    """The candidates among the sections the first reader did not mark. ``found`` is what ``candidates`` or ``regulation_candidates`` gave."""
    marked = {r["section"] for r in found["records"]}
    records = [record for section_id, entry in sorted(found["texts"]["sections"].items()) if section_id not in marked and (record := other_candidate(section_id, entry))]
    report = {
        "type": "kommune_duty_other_words_report", "method": METHOD, "method_version": METHOD_VERSION, "marked_by_the_first_reader": len(marked), "candidate_sections": len(records),
        "documents_with_a_candidate": len({r["law"] for r in records}), "by_level": dict(Counter("+".join(r["levels"]) for r in records)),
        "by_form": {form: sum(any(s["form"] == form for s in r["statements"]) for r in records) for form in FORMS},
        "only_a_ban": sum(all(s["form"] == "ban" for s in r["statements"]) for r in records),
    }
    return {"records": records, "report": report}


