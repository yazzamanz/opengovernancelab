"""What of a public body's document can be quoted under a section: whole sentences, as the body wrote them (issue #456).

A public body's text may be quoted with its source, also where it states no licence (the owner's rule of 22 Dec 2026; ``build``
has the grounds). ``quotable`` gives what of a passage can be shown: a short paragraph whole, a longer one as its sentences that
cite. Nothing is shortened, joined or put right; what cannot be shown so is left out. Left out too are

- a third party's work: what the page sets out as a quotation, and a passage with a photo credit or a copyright mark;
- what may be about a private person: an address, a number of the form of a national id, two names in a row;
- in a letter, every sentence that is not plainly about the law in general (``_OF_A_CASE``, and every unknown capital word).

The rules are made to leave out too much rather than too little. No program sees every name: a letter's sentence that starts with
a first name and has none of the words above would pass. The publishers take names out of their letters before they publish them.

Which section a passage names is ``citedin``'s to say, and is not decided here.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

LONGEST_PARAGRAPH = 600  # characters: a paragraph up to this is quoted whole
LONGEST_SENTENCE = 700
SHORTEST_QUOTE = 50  # shorter than this it says no more than the citation
# "Dette følger av barnevernsloven § 10-3 første og annet ledd." alone does not say what follows from it.
_ONLY_POINTS = re.compile(r"(?:Dette|Det|Slikt?|Tilsvarende)\s(?:følger|følgjer|står|fremgår|framgår|går\s(?:fram|frem)|kommer\s(?:fram|frem))\s(?:også\s)?(?:av|i|fram\sav)\s(?:(?!\s(?:at|hva|når|om)\s)[^:,]){,140}\.")
_BOUNDARY = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][»”\")]))\s+(?=[A-ZÆØÅ«“\"(]|\d+(?:\.\d+)*\.?\s+[A-ZÆØÅ§])")
# A full stop that ends no sentence: an abbreviation, or a number that is not a section's ("nr. 5. A", "1. Der utgiften ...").
_NOT_THE_END = re.compile(r"\b(?:jf|nr|kap|pkt|bl\.\s?a|mv|ca|f\.\s?eks|o\.\s?l|prp|prop|meld|st|innst|dvs|evt|sml|art)\.$|(?<![§\d-])(?<!§\s)(?<![\d-])\d+\.$", re.IGNORECASE)
_ENDS = re.compile(r"[.!?][»”\")]*$")
_PAIRS = (("«", "»"), ("“", "”"), ("(", ")"))
# A private person, or how to reach one: a name of two words is found by its two capitals inside a sentence.
_TWO_NAMES = re.compile(r"(?<=[a-zæøå,] )[A-ZÆØÅ][a-zæøå]+(?:-[A-ZÆØÅ][a-zæøå]+)? (?:[A-ZÆØÅ]\.? )?[A-ZÆØÅ][a-zæøå]{2,}")
_REACHED_AT = re.compile(r"@|\b\d{6}\s?\d{5}\b|\b(?:tlf|telefon|mobil)\b\.?:?\s*\+?\d|\b(?:herr|fru)\s+[A-ZÆØÅ]|\bhilsen\b", re.IGNORECASE)
# The work of a third party: the ground for reuse does not cover it (offentleglova § 7, åndsverkloven § 14 second paragraph).
_OTHERS_WORK = re.compile(r"©|\b(?:foto|illustrasjon|copyright)\b\s*:", re.IGNORECASE)
_NOTE_NUMBER = re.compile(r"[a-zæøå]{4}\.?\d+(?![\w.-])|&#?\w+;")  # "kompetansekrava1": a note's mark that has run into the word; "vg2" is a word. Or markup shown as text ("12&nbsp;kan")
# In a letter: what the asker wrote, and what is said of someone's case. Only sentences that speak of the law in general are quoted.
_OF_A_CASE = re.compile(
    r"\b(?:han|hun|ho|ham|henne|hans|hennes|hennar|jeg|eg|mor|moren|mora|far|faren|foreldrene|gutten|jenta|mannen|kvinnen|klager|klageren|klagers|sønn\w*|datter\w*|søster\w*|bror\w*|tante\w*|onkel\w*"
    r"|besteforeldrene|besteforeldre\w*|samboer\w*|ektefelle[nr]?|partene|familien|søskenparet|advokat\w*|kommuneadvokat\w*"
    r"|dere|dykk|deres|spørsmålet|spørsmål|henvendelse\w*|førespurnad\w*|anfører|anført|opplyser|opplyst|oppgir|oppgitt|skriver|brev|brevet|e-post\w*|saken|saka|sakens|tilfellet|beskrevet|beskriver|ønskes|ønsker|ber\som|nevner|reises|lurer|avdød\w*"
    r"|dødsfall\w*|drap\w*|kr|kroner)\b|\b\d{1,2}\.\s?(?:\d{1,2}\.\s?\d{2,4}|(?:januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember)\b)|\bNN\b|\bkommune (?-i:[A-ZÆØÅ])\b"
    r"|\b(?:statsforvalter|fylkesmann|kommune|nav-kontor|departement)\w*\s+(?:mener|meiner|viser|ønsker|ber|legger|spør|stiller|vurderer|oppfatter|hevder|antar)\b|\bregion (?:nord|sør|øst|vest|midt)\w*", re.IGNORECASE)
# Text read from a PDF page: a heading, a footnote's number or a list's sign has run into the sentence.
_RUN_TOGETHER = re.compile(r"\s;\s|^;|\d\w?\.\s+§|[a-zæøå.?!:]\s+\d+(?:\.\d+)*\.?\s+[A-ZÆØÅ§]|[a-zæøå)][.,]?\d(?!\w*-)|§\s*\d+(?:-\d+)*(?:\s?[a-z])?\s+[A-ZÆØÅ]|^\d+(?:\.\d+)*\.?\s+[A-ZÆØÅ]")
# A capital inside a sentence is a name, or the start of a line that has run into it. In a letter it could be someone's name, so
# a letter's sentence is quoted only when every such word is a public body, an act, a place in the law or a plain title on this list.
_CAPITAL = re.compile(r"(?<=[a-zæøå0-9,)–-] )[A-ZÆØÅ][a-zæøå][\w-]*")
_KNOWN = re.compile(r"(?:Nav|Bufdir|Bufetat|Udir|Norge|Noreg|Norden|Stortinget|Kongen|Grunnlov\w*|Statsforvalter\w*|Fylkesmann\w*|Fylkesnemnd\w*|Barneverns-?\w*|Barne-?\w*|Arbeids-?\w*"
                    r"|Helse\w*-?|Utdanningsdirektorat\w*|Kunnskapsdepartement\w*|Justis-?\w*|Husbanken|Høyesterett\w*|Lov|Lova|Loven|Forskrift|Rundskriv\w*|Prop|Innst|Meld|Ot|Hovednr|Europa\w*"
                    r"|Haag\w*|Direktorat\w*|Departement\w*|Integrerings-?\w*|Utlendingsdirektorat\w*|Statens|Digitaliseringsdirektorat\w*|Datatilsynet|Sivilombud\w*)(?:-\w+)*")


def _sentences(text: str) -> list[str]:
    out, start = [], 0
    for at in _BOUNDARY.finditer(text):
        if not _NOT_THE_END.search(text, max(start, at.start() - 12), at.start()):
            out.append(text[start:at.start()])
            start = at.end()
    return [*out, text[start:]]


def _whole(text: str) -> bool:
    """Whether the words are whole sentences: they start as one, end as one, and close what they open."""
    return (len(text) >= SHORTEST_QUOTE and bool(re.match(r"[«“\"(]?[A-ZÆØÅ§\d]", text)) and bool(_ENDS.search(text))
            and all(text.count(a) == text.count(b) for a, b in _PAIRS) and text.count('"') % 2 == 0)


def _may_be_shown(text: str, letters: bool, from_pdf: bool) -> bool:
    if (letters or from_pdf) and any(not _KNOWN.fullmatch(word) for word in _CAPITAL.findall(text)):
        return False
    return not (_ONLY_POINTS.fullmatch(text) or _TWO_NAMES.search(text) or _REACHED_AT.search(text) or _OTHERS_WORK.search(text) or _NOTE_NUMBER.search(text)
                or letters and (_OF_A_CASE.search(text) or text.endswith("?") or text.startswith("Og ")) or from_pdf and _RUN_TOGETHER.search(text)
                or text[0] in "«“" and text.rstrip(".")[-1] in "»”")  # someone else's words, all of it


def quotable(passage: Mapping[str, Any], letters: bool = False, from_pdf: bool = False) -> list[str]:
    """What of a passage can be quoted: each piece whole, with a "§" or a link's words in it, exactly as it stands in the passage."""
    text = passage["text"]
    if passage.get("quotes_others"):
        return []
    cites = ["§", *(link["text"] for link in passage.get("links", ()) if link["text"])]
    # A page of a PDF may start in the middle of a sentence, so its first piece is not taken for one.
    pieces = [text] if len(text) <= LONGEST_PARAGRAPH and not letters and not from_pdf else _sentences(text)[1 if from_pdf else 0:]
    return [p for p in dict.fromkeys(pieces) if any(c in p for c in cites) and may_be_quoted(p, letters, from_pdf)]


def is_whole(passage: Mapping[str, Any], quotes: list[str], paragraphs: bool) -> bool:
    """Whether the quote is all of the passage. ``paragraphs`` is false for a source whose passages are themselves sentences or
    pages cut out by its connector: there it cannot be known, and the quote counts as a part."""
    return paragraphs and quotes == [passage["text"]]


def may_be_quoted(piece: str, letters: bool = False, from_pdf: bool = False) -> bool:
    """The rule for one piece. The build asks it again of what the stored copy holds, which an earlier version of it let in."""
    return len(piece) <= LONGEST_SENTENCE and _whole(piece) and _may_be_shown(piece, letters, from_pdf)


def quote_with(words: str, quotes: Iterable[str]) -> str | None:
    """The first quote that has the words of the citation in it, as they stand: "§ 3" is not found in "§ 3-1"."""
    found = re.compile(re.escape(words) + r"(?!\w|-\d)") if words else None
    return next((q for q in quotes if found.search(q)), None) if found else None


def first_quote(places: Iterable[tuple[str, Mapping[str, Any]]]) -> tuple[str, str | None, bool] | None:
    """The first of the places a page names a section that can be quoted, from each passage's ``quotes``, the anchor of the
    heading it stands under, and whether it is a part of a longer passage (it is, unless ``quotes_whole`` says that it is all of it). It can be another place than the first, which may be a heading or a list."""
    return next(((quote, passage["anchor"], not passage.get("quotes_whole")) for words, passage in places if (quote := quote_with(words, passage.get("quotes", ())))), None)
