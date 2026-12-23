"""Does a text from a pack name private persons, or carry what tells one from another (AGENTS.md, section 4, rule 3)?

Laws and regulations are published whole. The text outside their sections can be a list of private persons with birth dates (the
annex of a sanctions regulation), a picture of a card with a number on it, or the recitals of an EU act that name who applied for
something. Such a text is held back (issue #515). So is one with anything
that looks like a name, until someone has read it (``NAMES_READ``). A name of a kind the rule does not know is not found.
"""

from __future__ import annotations

import hashlib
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

# --- a name alone -----------------------------------------------------------------------------------------------------
# A given name with a name after it, or a title with one. It finds what looks like a person's name, and no more than that.
_GIVEN = """
Abdul Adam Adrian Agnes Ahmed Aksel Alain Albert Aleksander Aleksandr Alexander Alexandra Alf Alfred Ali Alice Amalie Amir Anders Andrea Andreas
Andrei Andrew Andrey André Angela Anita Anja Ann Anna Anne Annette Anthony Anton Antonio Arild Arne Arnold Arthur Arvid Asbjørn Astrid Audun Barbara
Benjamin Bent Bente Berit Bernard Bernt Birger Birgit Bjarne Bjørg Bjørn Bjørnar Boris Brian Britt Bruno Camilla Carl Carlos Carolina Cecilie Charles
Charlotte Christian Christina Christine Christoph Christopher Claude Claus Dag Dagfinn Daniel David Dieter Dimitri Dmitry Ebba Edvard Edward Egil
Einar Eirik Elena Eli Elin Elisabeth Elizabeth Ella Ellen Else Emil Emilie Emma Eric Erik Erling Ernst Espen Eva Eystein Fernando Finn Francesco
Francisco Frank Franz François Fred Fredrik Friedrich Frode Geir Georg George Gerd Gerhard Giovanni Gisle Giuseppe Gjermund Grete Gro Gudrun Gunhild
Gunn Gunnar Guri Gustav Halvor Hanna Hanne Hans Harald Hassan Hege Heidi Heinrich Helen Helena Helene Helga Helge Helmut Henning Henri Henriette
Henrik Herman Hermann Hilde Hugo Ibrahim Ida Igor Inge Ingeborg Inger Ingrid Ingvild Irene Isabel Ivan Ivar Jacob Jacques Jakob James Jan Janne Jean
Jens Joachim Johan Johanna Johanne Johannes John Jon Jonas Jorunn Josef Joseph José Juan Julia Julie Jørgen Jørn Jürgen Karel Karen Kari Karin Karl
Katarina Katrine Kenneth Kevin Kim Kirsten Kjell Kjersti Kjetil Klaus Knut Konrad Kristian Kristin Kristina Kristine Kristoffer Kåre Lars Laura Leif
Lena Lene Linda Lise Liv Louis Louise Lucia Luigi Magne Magnus Manuel Marco Margaret Margrethe Maria Marianne Marie Marina Mario Marit Mark Markus
Martha Martin Mary Mathias Matthias Mette Michael Michel Mikael Mikhail Mohamed Mohammad Mohammed Mona Monica Monika Moritz Morten Muhammad Nicolas
Nikolai Nils Nina Odd Oddbjørn Oddmund Oddvar Ola Olaf Olav Ole Oleg Olga Oskar Otto Paal Pascal Patrick Patrik Paul Peder Pedro Per Peter Petra
Petter Philip Philippe Pierre Pål Ragnar Ragnhild Randi Rasmus Reidar Reidun Richard Robert Roger Roland Rolf Roy Rudolf Rune Ruth Samuel Sara
Sebastian Sergei Sergey Sigmund Sigrid Sigrun Sigurd Silje Simon Siri Sissel Sofie Solveig Stefan Stein Steinar Sten Stephan Stephen Steven Stian
Susan Susanne Svein Sven Svenn Sverre Synnøve Terje Thea Therese Thomas Thor Tom Tone Tor Torbjørn Tore Torgeir Torstein Torunn Tove Trond Trygve
Turid Ulf Unni Ursula Valentin Vegard Vibeke Victor Vidar Viktor Vladimir Walter Werner William Willy Wolfgang Yngve Yuri Yves Åge Åse Øystein Øyvind
""".split()
_UP, _LOW = "A-ZÆØÅÉÖÄÜÁÍÓÚŠŽ", "a-zæøåéèêëíóúöäüçñßšž"
_NAME_RE = re.compile(
    rf"(?<![\w-])(?:{'|'.join(_GIVEN)})(?:-[{_UP}][{_LOW}]+)?(?: [{_UP}]\.| [{_UP}][{_LOW}]+)*? (?:(?:de|van|von|der|la|af) )?[{_UP}][{_UP}{_LOW}\-]{{2,}}\b"
    rf"|(?<![\w-])(?:{'|'.join(name.upper() for name in _GIVEN)}) [{_UP}]{{3,}}(?:SEN|SON|SSON|STAD|VIK|BERG|DAL|RUD|AAS)\b"
    rf"|\b(?:[Pp]rof(?:essor)?|[Dd]r|[Hh]r|[Hh]err|[Ff]ru|Mr|Mrs|Ms)\b\.? (?:dr\. )?(?:[{_UP}]\. ?)*[{_UP}][{_LOW}]{{2,}}")
# Words that look like a name and are none: a place, a method, a grape, a trap, a unit of measure, a subject at a school.
_NO_NAME_RE = re.compile(r"Jan Mayen|Karl Fischer|Pedro Xim|Henri Bouschet|Victor (?:Conibear|Rat)|Per Second|Edward Island|Lise Diplomasi|Louis Joseph")
# Texts where an AI session read each of the names the rule finds (23 December 2026), by the ruling on what may be shown in
# #535: the reason, and a mark of each name (``mark_of``), so that no name stands here. A name that is not marked holds the
# text back, and so does a name in a text that has no line here.
NAMES_READ: dict[str, tuple[str, str]] = {
    # (a) long dead, named in the regulation's own history
    "forskrift:2005-11-22-1468:kapittel-1": ("a: the history of a protected designation", "217ea"),
    "forskrift:2006-05-26-554:kapittel-1": ("a: the history of a protected designation", "59077"),
    "forskrift:2006-08-25-1006:kapittel-1": ("a: the history of a protected designation", "a978d"),
    "forskrift:2007-06-25-695:kapittel-1": ("a: the history of a protected designation", "f3718"),
    "forskrift:2009-04-17-420:kapittel-1": ("a: the history of a protected designation, with an author and a poet of the past", "217ea aeb04 6d769"),
    "forskrift:2012-10-03-936:kapittel-1": ("a: a poet who died in 1707", "c808b"),
    "forskrift:2015-12-14-1863:kapittel-1": ("a: a grower of the 1890s", "428d3"),
    "forskrift:2018-01-12-42:kapittel-1": ("a: a grower of the 1800s", "05800"),
    "forskrift:2025-11-17-2283:kapittel-1": ("a: a man of the year 1201, and the author of a cookery book", "53dbe a6b27"),
    "forskrift:2007-01-01-1:kapittel-5": ("a: a king", "40b60"),
    # (b) authors of published works cited as the source
    "forskrift:2004-06-01-931:kapittel-7-kapittel-1-kapittel-1": ("b: an author of a cited work", "cfe68"),
    "forskrift:2012-10-17-976:kapittel-1": ("b: an author of a cited work", "34f34"),
    "forskrift:2013-04-08-391:kapittel-7-kapittel-4-kapittel-1-kapittel-1": ("b: the publisher of a cited work", "61bf8"),
    "forskrift:2017-12-22-2384:kapittel-15-kapittel-2": ("b: the authors of a textbook", "f1987 66152 f6733 7d165"),
    # (c) a plainly invented name
    "forskrift:2009-12-21-1743:kapittel-12": ("c: the master in a sample message, by the names lawyers use in examples", "d3a6e 2023b"),
    # (o) named in an official role in an official text (contract, rule 7 on names)
    "forskrift:2013-12-13-1455:dokument": ("o: ministers", "82298 69231"),
    "forskrift:2021-10-22-3073:dokument": ("o: ministers and state secretaries", "84395 524c9 4fbd9 3c6b4 be12b b7a17 69afa e4197 24ccb d2eed 4bde8 4ed42 d404a b03f3 5060a 8e9b9 56631"),
    # (n) no person
    "forskrift:1981-11-04-3793:kapittel-7": ("n: a place", "683ca"),
    "forskrift:2009-01-19-77:kapittel-8": ("n: a university", "c663a"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-12-kapittel-1-kapittel-1": ("n: a street", "8e82c"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-14-kapittel-1": ("n: a company", "d888f"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-18-kapittel-1-kapittel-1": ("n: a street", "b568a"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-52-kapittel-1": ("n: a company", "a632b"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-55-kapittel-1-kapittel-1": ("n: a street", "960a3"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-66-kapittel-1": ("n: a company", "43ea8"),
    "forskrift:2013-03-21-370:kapittel-1-kapittel-7-kapittel-1-kapittel-1": ("n: places in France", "fd5fb 30435"),
    "forskrift:2014-08-15-1076:kapittel-55": ("n: ships", "257f6 a7dc0 0a720 7d8b6 254bd efde1 1e232 1a2d9 f6d65 e9869 6e099 1d0e8 62091 dca17 c6c80 c9719 eb50a"),
    "forskrift:2017-01-30-104:dokument": ("n: companies", "e36da a48ef"),
    "forskrift:2022-04-06-632:kapittel-7-kapittel-4-kapittel-1-kapittel-9": ("n: a place", "bf818"),
}


def names_in(text: str) -> set[str]:
    """What in the text looks like a person's name."""
    return {name for name in _NAME_RE.findall(text) if not _NO_NAME_RE.match(name)}


def mark_of(name: str) -> str:
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:5]


def _has_a_name_nobody_read(text: str, text_id: str) -> bool:
    return not {mark_of(name) for name in names_in(text)} <= set(NAMES_READ.get(text_id.removeprefix("outside_text:"), ("", ""))[1].split())


def is_about_private_persons(heading: str, text: str, tables: int, text_id: str = "") -> bool:
    """Yes when a birth date, a passport number or a national id stands in the text, when it names an applicant that is not shown to be
    an organisation, or when the heading says that it lists persons and it holds more than the few lines that say where a list is found.

    Yes too when something in it looks like a person's name, unless the text (``text_id``) is in ``NAMES_READ``.

    A list of companies alone ("juridiske personer") is no such text. An official who signs an act is named in that role, and is
    not what this looks for.
    """
    return (bool(_IDENTITY_RE.search(text)) or any(is_national_id(m) for m in ELEVEN_DIGITS.findall(text))
            or _applicant_may_be_a_person(text) or _has_a_name_nobody_read(text, text_id)
            or bool(_LIST_OF_PERSONS_RE.search(heading) and (tables or len(text) > 1000)))
