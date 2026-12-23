"""Does a text from a pack name private persons, or carry what tells one from another (AGENTS.md, section 4, rule 3)?

Laws and regulations are published whole. The text outside their sections can be a list of private persons with birth dates (the
annex of a sanctions regulation), a picture of a card with a number on it, or the recitals of an EU act that name who applied for
something. Such a text is held back (issue #515). What is found is what is written in these ways; a name alone in other text is not found.
"""

from __future__ import annotations

import re

PRIVATE_PERSONS = "private_persons"  # why a text is not carried: outside_text.withheld
ELEVEN_DIGITS = re.compile(r"(?<![0-9A-Za-z.])\d{6} ?\d{5}(?![0-9A-Za-z])")  # not a run of digits inside a checksum
_DAY = r"(?:den |on |ca\.? |circa |approximately )?(?:\d{1,2}[ ./-]+(?:\d{1,2}|[^\W\d]{3,10})[ ./-]+\d{2,4}|\d{4})(?!\d)"
_IDENTITY_RE = re.compile(
    rf"(?:date of birth|\bd\.\s?o\.\s?b\b\.?|\bfødt|\bfødd|fødselsdato|\bborn)\W{{0,4}}{_DAY}"
    r"|\b(?:passport|pass|passnummer)\W{0,3}(?:no\.?|nr\.?|number)?\W{0,3}[A-Z]{0,3}\d{4,}", re.IGNORECASE)
_LIST_OF_PERSONS_RE = re.compile(
    r"\bliste?\b.{0,30}?(?<!juridiske )\b(?:personer|persons)\b|\blist of natural\b|(?<!juridiske )\bpersoner omtalt i\b", re.IGNORECASE)

# Who an application is from, in the recitals of EU acts on health claims and new foods, and what shows that it is an organisation.
_ORG = re.compile(
    r"\b(?:AB|AS|ASA|ApS|AG|KG|SA|SE|SAS|SAU|SL|SpA|SRL|Srl|Sarl|S\.A|S\.L|S\.p\.A|S\.r\.l|GmbH|Ltd|Limited|LLC|LC|Inc|Incorporated|Corporation|BV|B\.V|NV|N\.V|BVBA|PLC|Oy|d\.o\.o|Unlimited)\b|A/S|"
    r"\b(?:[Gg]roup|Holding|Association|Federa\w+|Institut\w*|Council|Industr\w+|Laborato\w+|Pharma\w*|Nutrition\w*|Products?|Foods?|Healthcare|Health|Solutions|Services|Company|International|Centre|France|Holland|plc|Innovation|Naturals?|Consulting)\b")
_APPLICANT = re.compile(r"\bsøknad(?:en|er|ene)?\s+(?:som\s+(?=[^\n]{0,160}?\bsende\s+inn\b)|fr[aå]\s+)((?:(?:prof|dr|hr|fru|professor)\.?\s+)*[A-ZÆØÅÉÖÄÜ][^\n;]{0,120})")


def _applicant_may_be_a_person(text: str) -> bool:
    """Is an applicant named with two words or more, and nothing in the name that shows an organisation? Then it cannot be told from a person."""
    for found in _APPLICANT.finditer(text):
        who = re.split(r"\s+(?:sende|som|inn\w+|om|i|til|på|send|ble|vart|for|ved|med)\b|, |\(", found[1])[0].strip(" .,")
        if any(len(one.split()) > 1 and not _ORG.search(one) for one in re.split(r"\s+(?:og|and)\s+", who)):
            return True
    return False


def is_national_id(digits: str) -> bool:
    """Whether eleven digits are a Norwegian national id: a day, a month and two check digits (modulus 11).

    A D-number has 40 added to the day. The numbers made for testing have 40 or 80 added to the month; they are found
    too, so that the tests here need no number that could be someone's.
    """
    d = [int(c) for c in digits if c.isdigit()]
    if len(d) != 11:
        return False
    day, month = d[0] * 10 + d[1], d[2] * 10 + d[3]
    if not (1 <= day <= 31 or 41 <= day <= 71) or not (1 <= month <= 12 or 41 <= month <= 52 or 81 <= month <= 92):
        return False
    return (sum(w * n for w, n in zip((3, 7, 6, 1, 8, 9, 4, 5, 2, 1), d)) % 11 == 0
            and sum(w * n for w, n in zip((5, 4, 3, 2, 7, 6, 5, 4, 3, 2, 1), d)) % 11 == 0)


def is_about_private_persons(heading: str, text: str, tables: int) -> bool:
    """Yes when a birth date, a passport number or a national id stands in the text, when it names an applicant that is not shown to be
    an organisation, or when the heading says that it lists persons and it holds more than the few lines that say where a list is found.

    A list of companies alone ("juridiske personer") is no such text. An official who signs an act is named in that role, and is
    not what this looks for.
    """
    return (bool(_IDENTITY_RE.search(text)) or any(is_national_id(m) for m in ELEVEN_DIGITS.findall(text))
            or _applicant_may_be_a_person(text)
            or bool(_LIST_OF_PERSONS_RE.search(heading) and (tables or len(text) > 1000)))
