"""Links whose words can as well mean a section of the document they stand in (issue #313).

Lovdata links "§ 3-2" in § 3-5 of Stortinget's tax resolution to skatteloven § 3-2. The words name no law, and the
resolution has a § 3-2 of its own. The graph follows the link and does not correct it. This module says which links are
like that, so that the edge can carry a mark.

``names_no_other_document`` reads the words on both sides of the link. A link is left unmarked as soon as they name
another document: right before the list the link stands in ("skatteloven § 2-3 og § 3-2"), right after it ("§ 2-2 i lov
om ..."), in the words that open the list ("følgende bestemmelser i aksjeloven: ..."), or earlier in the sentence with no
section number since. The mark says what the words say. It does not say that the link is wrong: the law can be named in
the sentence before, or in the heading.
"""

from __future__ import annotations

import re

# One word that names a kind of document, alone or at the end of a name: "loven", "skattelovens", "forskrift", "vedtaket".
_DOCUMENT = (r"(?:\w*(?:lov|lovs|lova|loven|lovens|lovas|lovene|forskrift|forskrifts|forskriften|forskriftens|forskrifta|forskrifter|"
             r"forskriftene|konvensjonen?|direktivet?|forordning(?:en|a)?|reglementet?|instruksen?|vedtak|vedtaket|vedtekter|vedtektene|avtalen?|resolusjon|resolusjonen))")
_THIS = rf"\b(?:denne|dette)\s+(?:\w+\s+)?{_DOCUMENT}"  # "denne forskriften", "dette vedtaket"
_OWN_AT_END = re.compile(rf"(?:{_THIS}|\b{_DOCUMENT}\s+her)$", re.IGNORECASE)
_OWN_ANYWHERE = re.compile(rf"(?:{_THIS}|{_DOCUMENT}\s+her)\b", re.IGNORECASE)
_DOCUMENT_AT_END = re.compile(rf"{_DOCUMENT}$", re.IGNORECASE)
_DOCUMENT_WORD = re.compile(rf"\b{_DOCUMENT}\b", re.IGNORECASE)
_DOCUMENT_AND_NO_SECTION = re.compile(rf"\b{_DOCUMENT}\b[^§]*$", re.IGNORECASE)
_OWN_AND_NO_SECTION = re.compile(rf"(?:{_THIS}|{_DOCUMENT}\s+her)\b[^§]*$", re.IGNORECASE)
# "lov 24. juni 2011 nr. 30 om helse- og omsorgstjenester m.m.", "lov om ...": a full title, which may hold full stops.
_TITLE_AT_END = re.compile(rf"\b{_DOCUMENT}\s+(?:av\s+)?(?:\d{{1,2}}\.?\s*\w+\s+\d{{4}}|om|nr|til|for|\d{{4}})\b[^§]{{0,250}}$", re.IGNORECASE)
# Other names a section number can follow: "uhl.", "TEK17", "artikkel", "tolloverenskomstboken".
_SHORT_NAME_AT_END = re.compile(r"(?:\b\w+l\.|\b[A-ZÆØÅ]{2,}\d*|\b[Aa]rt(?:ikkel)?\.?|\w(?:boken|koden|traktaten|protokollen|statuttene))$")
_AFTER = re.compile(r"(?:i|av|til|under|etter)\s+(.{0,70})", re.IGNORECASE | re.DOTALL)
# An amending act: "I lov ... gjøres følgende endringer: § 8-5 oppheves". The sections are the other law's.
_AMENDS = re.compile(r"\b(?:følgende|følgjande)\s+endring\w*|\bendres\s+slik|\bendrast\s+slik", re.IGNORECASE)
_QUOTED = re.compile(r"«[^»]*»")
_WORD = re.compile(r"[^\s,;()–—]+")
# Words that belong to a list of sections: "§ 11-4 første, annet eller fjerde ledd, § 12-1 eller".
_IN_LIST = re.compile(
    r"(?:§+|§*\d+[a-zæøå]?(?:-\d+[a-zæøå]?)*|[a-zæøå]|[ivxlc]+|og/eller|og|eller|samt|til|med|unntak|unntatt|jfr?|både|av|kapittel|kap|kapitlene|"
    r"kapitler|del|avsnitt|ledd|leddet|punktum|setning|bokstav|bokstavene|litra|nr|nummer|første|fyrste|annet|andre|anna|tredje|fjerde|femte|sjette|"
    r"sjuende|syvende|åttende|niende|tiende|siste|strekpunkt|stykket)", re.IGNORECASE)
_LAST_IN_SENTENCE = ("ledd.", "punktum.", "stykket.")
# Where a sentence starts: after a full stop before a capital, or on a new line when the line before does not open a list.
_SENTENCE = re.compile(r"(?<=[a-zæøå0-9)])\.\s+(?=[A-ZÆØÅ(])|(?<![:,;])\n(?=\s*[A-ZÆØÅ§(])")


def _head(before: str) -> str:
    """``before`` without the list of sections at its end."""
    words = list(_WORD.finditer(before))
    at = len(words)
    while at and _IN_LIST.fullmatch(words[at - 1].group().rstrip(".:")) and words[at - 1].group().lower() not in _LAST_IN_SENTENCE:
        at -= 1
    return before[:words[at].start()] if at < len(words) else before


def _tail(after: str) -> str:
    """``after`` without the list of sections it starts with."""
    for word in _WORD.finditer(after):
        if word.group().lower() in ("i", "av", "til") or not _IN_LIST.fullmatch(word.group().rstrip(".:")):
            return after[word.start():]
    return ""


def names_no_other_document(before: str, after: str) -> bool:
    """True when the words beside a link to a section name no other document than the one they stand in.

    ``before`` and ``after`` are the section's text on each side of the link, with a line break between its blocks.
    """
    before, after = _QUOTED.sub(" ", before), _QUOTED.sub(" ", after)
    if _AMENDS.search(before):
        return False
    listed_from = _head(before)
    head = listed_from.rstrip(" ,;(\n")
    if _OWN_AT_END.search(head):
        return True
    if _DOCUMENT_AT_END.search(head) or _SHORT_NAME_AT_END.search(head):
        return False
    sentence = _SENTENCE.split(before)[-1]
    if ":" in sentence:
        opening = sentence[:sentence.rindex(":")]
        if _OWN_ANYWHERE.search(opening):
            return True
        if _DOCUMENT_WORD.search(opening):
            return False
    to_the_list = sentence[:max(0, len(sentence) - (len(before) - len(listed_from)))]
    if _DOCUMENT_AND_NO_SECTION.search(to_the_list) and not _OWN_AND_NO_SECTION.search(to_the_list):
        return False
    if _TITLE_AT_END.search(head):
        return False
    following = _AFTER.match(_tail(_SENTENCE.split(after)[0]))
    if following and (named := _DOCUMENT_WORD.search(following[1])) and "§" not in following[1][:named.start()]:
        return bool(_OWN_ANYWHERE.search(following[1][:named.end() + 4]))
    return True
