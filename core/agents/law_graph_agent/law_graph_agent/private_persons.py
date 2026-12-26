"""Does a text from a pack name private persons, or carry what tells one from another (AGENTS.md, section 4, rule 3)?

Laws and regulations are published whole. The text outside their sections can be a list of private persons with birth dates (the
annex of a sanctions regulation), a picture of a card with a number on it, or the recitals of an EU act that name who applied for
something. Such a text is held back (issue #515). So is one with anything
that looks like a name, until someone has read it: one that may be shown is in ``NAMES_READ``; one that may not is in ``NAMES_HELD``,
and is taken out of the text (issue #546). A name of a kind the rule does not know is not found.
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


def _applicants_that_may_be_persons(text: str) -> set[str]:
    """The applicants named with two words or more, and nothing in the name that shows an organisation: they cannot be told from a person."""
    out: set[str] = set()
    for found in _APPLICANT.finditer(text):
        who = re.split(r"\s+(?:sende|som|inn\w+|om|i|til|på|send|ble|vart|for|ved|med)\b|, |\(", found[1])[0].strip(" .,")
        out |= _not_shown_to_be_organisations(who)
    return out


def _not_shown_to_be_organisations(who: str) -> set[str]:
    return {one for one in re.split(r"\s+(?:og|and)\s+", who) if len(one.split()) > 1 and one != NAME_LEFT_OUT and not _ORG.search(one)}


_APPLICANT_COLUMN = re.compile(r"(?:Søker|Søkjar|Søkar|Applicant)\b(?!.{60})", re.IGNORECASE)


def _applicants_in_tables_that_may_be_persons(text: str) -> set[str]:
    """The same, for the applicants a table lists in a column headed "Søker" or "Søker – adresse" (issue #843).

    The name is what stands before the first comma, and again after each "og", since a cell can have more than one with an address. What
    comes after is the address, and a word in it such as "France" says nothing of who the applicant is.
    """
    out: set[str] = set()
    column = None
    for line in text.split("\n"):
        cells = [cell.strip() for cell in re.split(r"(?:^| )\|(?: |$)", line)]
        heading = next((n for n, cell in enumerate(cells) if _APPLICANT_COLUMN.match(cell)), None) if len(cells) > 1 else None
        if heading is not None or len(cells) == 1:
            column = heading   # a line that is no row ends the table
        elif column is not None and column < len(cells):
            for part in re.split(r",?\s+og\s+", cells[column]):
                out |= _not_shown_to_be_organisations(part.split(",")[0].strip(" ."))
    return out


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
# What looks like a person's name: a given name with a name after it, a title with one, a name turned round ("Etternavn, Kari") and a
# name with a year of birth. Not an initial with a name ("K. Koch"): in annexes that is mostly the letter of a point, or who first
# described a plant.
_GIVEN = """
Aage Abdul Adam Adrian Agnes Agnès Ahmed Aksel Alain Albert Aleksander Aleksandr Aleksey Alessandro Alexander Alexandra Alexis Alf Alfred Ali Alice
Amalie Amir Anatoly Anders Andrea Andreas Andrei Andrew Andrey Andrzej André Angela Angelo Anita Anja Ann Anna Anne Annette Anthony Antoine Anton
Antonio Arild Arnaud Arne Arno Arnold Arthur Arvid Asbjørn Astrid Attila Audun Barbara Benjamin Benoît Bent Bente Berit Bernadette Bernard Bernt
Bertrand Birger Birgit Birthe Bjarne Bjørg Bjørn Bjørnar Boris Brian Britt Bruno Brynjolf Camilla Carl Carlo Carlos Carolina Cecilie Charles Charlotte
Christen Christian Christina Christine Christoph Christophe Christopher Claude Claus Cédric Dag Dagfinn Damien Daniel David Davide Denis Didier Dieter
Dietmar Dimitri Dmitry Domenico Dominique Ebba Eberhard Edmund Edvard Edward Egil Einar Eirik Elena Eli Elin Elisabeth Elizabeth Ella Ellen Else
Emanuele Emil Emilie Emma Emmanuel Enrico Eric Erik Erling Ernst Espen Eva Eystein Fabien Fabio Fabrice Federico Ferenc Fernando Filippo Finn Flemming
Florence Francesco Francisco Franck Frank Franz François Fred Fredrik Friedrich Frode Frédéric Gabriel Gaston Geir Georg George Georges Georgy Gerard
Gerd Gerhard Gianni Gilbert Gilles Giorgio Giovanni Gisle Giuseppe Gjermund Gorm Grete Gro Gudrun Guido Guillaume Gunhild Gunn Gunnar Guri Gustav Guy
Gábor Gérard Günter Günther Hallgeir Hallvard Halvor Hanna Hanne Hans Harald Harry Hassan Hege Heidi Heinrich Helen Helena Helene Helga Helge Helmer
Helmut Henning Henri Henriette Henrik Henry Herbert Herman Hermann Hervé Hilde Horst Hubert Hugo Håkon Hélène Ibrahim Ida Igor Inge Ingeborg Inger
Ingrid Ingvald Ingvild Irene Isabel István Ivan Ivar Jacob Jacques Jaime Jakob Jakub James Jan Jan-Erik Janne Jaroslav Javier Jean Jean-Claude Jens
Jeppe Jerzy Jesper Jiří Joachim Joanna Joaquim Johan Johanna Johanne Johannes John Jon Jonas Jorge Jorunn Josef Joseph Josephine José João Juan Julia
Julie Julien Jörg Jørgen Jørn Jürgen Kaj Karel Karen Kari Karin Karl Karsten Katarina Katrine Keld Kenneth Kevin Kim Kirill Kirsten Kjell Kjersti
Kjetil Klaus Knut Konrad Kristian Kristin Kristina Kristine Kristoffer Krzysztof Kurt Kåre Ladislav Lars Lasse Laura Laurent Leif Lena Lene Linda Lise
Liv Lorenzo Lothar Louis Louise Luc Luca Lucia Luigi Luis László Mads Magne Magnus Manfred Manuel Marc Marcel Marco Marek Margaret Margrethe Maria
Marianne Marie Marina Mario Marit Mark Markus Martha Martin Martina Mary Massimo Mathias Mathieu Matteo Matthias Maurice Mauro Maxime Mette Michael
Michel Miguel Mikael Mikhail Miroslav Mogens Mohamed Mohammad Mohammed Mona Monica Monika Moritz Morten Muhammad Nicola Nicolas Niels Nikolai Nikolay
Nils Nina Odd Oddbjørn Oddmund Oddvar Ola Olaf Olaus Olav Ole Oleg Olga Olivier Oskar Otto Paal Pablo Paolo Pascal Patrick Patrik Paul Pavel Peder
Pedro Per Peter Petra Petter Philip Philippe Pierre Pietro Piotr Poul Preben Pål Rafael Ragnar Ragnhild Rainer Ralf Ramón Randi Rasmus Raymond Reidar
Reidun Reinhard Renato René Riccardo Richard Robert Roberto Roger Roland Rolf Roy Rudolf Rui Rune Ruth Salvatore Samuel Sara Sebastian Serge Sergei
Sergey Sergio Siegfried Sigmund Sigrid Sigrun Sigurd Silje Silvio Simon Siri Sissel Snorre Sofie Solveig Stanislav Stanisław Steen Stefan Stefano
Stein Steinar Sten Stephan Stephen Steven Stian Stéphane Susan Susanne Svein Sven Svend Svenn Sverre Sylvain Synnøve Sándor Søren Tadeusz Tage Terje
Thea Theodor Therese Thierry Thomas Thor Timofey Tom Tomasz Tommaso Tone Tor Torben Torbjørn Tore Torgeir Torstein Torunn Tove Trond Trygve Turid Uffe
Ulf Ulrik Umberto Unni Ursula Uwe Valentin Valerie Valérie Vasily Vegard Verner Vibeke Victor Vidar Viktor Villy Vincent Vincenzo Vittorio Vladimir
Volker Václav Waldemar Walter Werner Wilhelm William Willy Witold Wojciech Wolfgang Xavier Yannick Yngve Yuri Yves Yvon Yvonne Zbigniew Zdeněk Zoltán
Åge Åse Øystein Øyvind
""".split()
_UP, _LOW = "A-ZÆØÅÉÖÄÜÁÍÓÚŠŽ", "a-zæøåéèêëíóúöäüçñßšžčřýěłńś"
_WORD = rf"[{_UP}][{_UP}{_LOW}\-]+(?!\w)"
_NAME_RE = re.compile(
    rf"(?<![\w-])(?:{'|'.join(_GIVEN)})(?:-[{_UP}][{_LOW}]+)?(?: (?:[{_UP}]\.|(?:(?:de|du|van|von|der|la|af|den) )*{_WORD})){{1,4}}"
    rf"|(?<![\w-])(?:{'|'.join(name.upper() for name in _GIVEN)}) [{_UP}]{{3,}}(?:SEN|SON|STAD|VIK|BERG|DAL|RUD|AAS)\b"
    rf"|\b(?:(?:[Pp]rof(?:essor)?|[Dd]r|[Hh]r|Mr|Mrs|Ms)\b\.?|(?:[Hh]err|[Ff]ru|[Ss]tatsråd|[Bb]onde)\b) (?:dr\. )?(?:[{_UP}]\. ?)*{_WORD}(?: {_WORD}){{0,3}}"
    rf"|(?<![\w-])[{_UP}][{_LOW}]{{2,}}, (?:{'|'.join(_GIVEN)})(?![\w-])(?! Mayen)"
    rf"|(?<![\w-])[{_UP}][{_LOW}]{{2,}},? \(?(?:f\.|født|fødd) ?\d{{4}}")
# Words that look like a name and are none: a place, a street named after an emperor, a method, a grape, a trap, a kind of engine, a
# unit of measure, a subject at a school.
_NO_NAME_RE = re.compile(r"Jan Mayen|Bouvetøya, Peter|Peter Is?\b|Joseph II\b|Otto DF|Karl Fischer|Pedro Xim|Henri Bouschet|Victor (?:Conibear|Rat)|Per Second|Edward Island|Lise Diplomasi|Louis Joseph")
# Texts where an AI session read each of the names the rule finds (23 December 2026), by the ruling on what may be shown in
# #535: the reason, and a mark of each name (``mark_of``), so that no name stands here. A name that is not marked holds the
# text back, and so does a name in a text that has no line here. This is the one list of names that may be shown; the lines
# for bills and recommendations are read by ``kudos.people``.
NAMES_READ: dict[str, tuple[str, str]] = {
    # (a) long dead, named in the regulation's own history
    "forskrift:2005-11-22-1468:kapittel-1": ("a: the history of a protected designation", "217ea1fd 319507f6"),
    "forskrift:2006-05-26-554:kapittel-1": ("a: the history of a protected designation", "846c54b6"),
    "forskrift:2006-08-25-1006:kapittel-1": ("a: the history of a protected designation", "7e094554"),
    "forskrift:2007-06-25-695:kapittel-1": ("a: the history of a protected designation", "0dab3074"),
    "forskrift:2009-04-17-420:kapittel-1": ("a: the history of a protected designation, with an author and a poet of the past", "217ea1fd 319507f6 aeb04b38 36e9b169"),
    "forskrift:2012-10-03-936:kapittel-1": ("a: a poet who died in 1707", "c808bb31"),
    "forskrift:2015-12-14-1863:kapittel-1": ("a: a grower of the 1890s", "428d3792"),
    "forskrift:2018-01-12-42:kapittel-1": ("a: a grower of the 1800s", "19311f88"),
    "forskrift:2025-11-17-2283:kapittel-1": ("a: men of the saga of 1201, a producer of the early 1900s and the author of a cookery book", "318c653c 59818587 c2acef83 f953a80f 53dbeb61 a6b27e5b 9bf974a3"),
    "forskrift:2007-01-01-1:kapittel-5": ("a: kings", "40b6016b 424afa62"),
    "forskrift:2012-10-03-935:kapittel-1": ("a: a writer of 1555", "4e4085b2"),
    "forskrift:2016-01-19-39:kapittel-1": ("a: the author of a dictionary of 1646", "d7341c73"),
    # (b) authors of published works cited as the source
    "forskrift:2004-06-01-931:kapittel-7-kapittel-1-kapittel-1": ("b: an author of a cited work", "cfe689f9"),
    "forskrift:2012-10-17-976:kapittel-1": ("b: an author of a cited work", "34f34510 70eb8113 268b2720"),
    "forskrift:2013-04-08-391:kapittel-7-kapittel-4-kapittel-1-kapittel-1": ("b: the publisher and an author of cited works", "8d1c1981 61bf8ed9"),
    "forskrift:2017-12-22-2384:kapittel-15-kapittel-2": ("b: the authors of a textbook", "f19870c0 661529ff f6733e1a 7d165412"),
    # Surnames cited with a year or a work in a government's bill or a Storting recommendation (issue #656): the marks are of the surname.
    # The key is the document (``kudos.people.document_of``), and a line opens for that document only.
    "prop:107 L (2017-2018)": ("b: author of a published work cited in Prop. 107 L (2017–2018)", "1e6cf748 8034659e 08d4d60b"),
    "ot_prp:44 (2001-2002)": ("b: author of a published work cited in Ot.prp. nr. 44 (2001–2002)", "09d89058 a3a190b0 5290f81c"),
    "ot_prp:58 (2001-2002)": ("b: author of a published work cited in Ot.prp. nr. 58 (2001–2002)", "bd84c662"),
    "ot_prp:52 (2002-2003)": ("b: author of a published work cited in Ot.prp. nr. 52 (2002–2003)", "f496956c 80be11ea"),
    "ot_prp:27 (2003-2004)": ("b: author of a published work cited in Ot.prp. nr. 27 (2003–2004)", "a18a36d2"),
    "ot_prp:90 (2003-2004)": ("b: author of a published work cited in Ot.prp. nr. 90 (2003–2004)", "4b044bab"),
    "ot_prp:55 (2005-2006)": ("b: author of a published work cited in Ot.prp. nr. 55 (2005–2006)", "c3762dfa"),
    "ot_prp:74 (2005-2006)": ("b: author of a published work cited in Ot.prp. nr. 74 (2005–2006)", "cd710727 16c183a3"),
    "ot_prp:55 (2006-2007)": ("b: author of a published work cited in Ot.prp. nr. 55 (2006–2007)", "53138cab 3d0f7786"),
    "ot_prp:8 (2007-2008)": ("b: author of a published work cited in Ot.prp. nr. 8 (2007–2008)", "e0f41fac ad4a2db0"),
    "ot_prp:110 (2008-2009)": ("b: author of a published work cited in Ot.prp. nr. 110 (2008–2009)", "e91fa1ac 1e6cf748"),
    "prop:65 L (2009-2010)": ("o: members of a government-appointed law committee, whose proposal Prop. 65 L (2009–2010) cites", "0e4cc8e4 32d28579 946418c4 e19cd51d"),
    "prop:102 LS (2014-2015)": ("b: author of a published work cited in Prop. 102 LS (2014–2015)", "bf3a2e25"),
    "prop:88 L (2015-2016)": ("b: author of a published work cited in Prop. 88 L (2015–2016)", "a6200945 7dafd7bc 4f3f581c 4b044bab"),
    "prop:6 L (2016-2017)": ("b: author of a published work cited in Prop. 6 L (2016–2017)", "664a238f"),
    "prop:88 L (2016-2017)": ("b: author of a published work cited in Prop. 88 L (2016–2017)", "a3193679 f75685fe"),
    "prop:44 L (2018-2019)": ("b: author of a published work cited in Prop. 44 L (2018–2019)", "5d9f7063 0152bf97 af738b19 f273c1b5"),
    "prop:142 L (2018-2019)": ("b: author of a published work cited in Prop. 142 L (2018–2019)", "30dd5ff3 f496956c 80be11ea"),
    "prop:75 L (2019-2020)": ("b: author of a published work cited in Prop. 75 L (2019–2020)", "0df386de 14cb78d8"),
    "prop:234 L (2020-2021)": ("b: author of a published work cited in Prop. 234 L (2020–2021)", "9ae3a6d9"),
    "prop:66 LS (2021-2022)": ("b: author of a published work cited in Prop. 66 LS (2021–2022)", "1207bbe0"),
    "prop:117 L (2024-2025)": ("b: author of a published work cited in Prop. 117 L (2024–2025)", "c8ed08ef"),
    "prop:3 L (2025-2026)": ("b: author of a published work cited in Prop. 3 L (2025–2026)", "fb68dd9d"),
    "prop:56 L (2025-2026)": ("b: author of a published work cited in Prop. 56 L (2025–2026)", "37380791 0df386de 14cb78d8"),
    "innst:92 (2016-2017)": ("b: professors cited in Innst. 92 L (2016–2017): for newspaper statements, and for a page of a work", "6b1ac832 df0d4363 9f542590 4b044bab"),
    "innst:270 (2018-2019)": ("b: author of a published work cited in Innst. 270 L (2018–2019)", "3da80cb3 af738b19"),
    "innst:461 (2012-2013)": ("b: author of a published work cited in Innst. 461 L (2012–2013)", "c8ed08ef"),
    "innst:347 (2015-2016)": ("b: author of a published work cited in Innst. 347 L (2015–2016)", "4b044bab"),
    "ot_prp:22 (2008-2009)": ("b: author of a published work cited in Ot.prp. nr. 22 (2008–2009)", "e0f41fac ad4a2db0"),
    "ot_prp:46 (2008-2009)": ("b: author of a published work cited in Ot.prp. nr. 46 (2008–2009)", "c3762dfa"),
    "prop:82 L (2017-2018)": ("b: author of a published work cited in Prop. 82 L (2017–2018)", "bf3a2e25"),
    "prop:135 L (2018-2019)": ("b: author of a published work cited in Prop. 135 L (2018–2019)", "c3762dfa"),
    "prop:146 L (2020-2021)": ("b: author of a published work cited in Prop. 146 L (2020–2021)", "80be11ea"),
    "prop:61 L (2025-2026)": ("b: author of a published work cited in Prop. 61 L (2025–2026)", "bf3a2e25"),
    # (c) a plainly invented name
    "forskrift:2009-12-21-1743:kapittel-12": ("c: the master in a sample message, by the names lawyers use in examples", "d3a6ee79 2023bb90"),
    # (o) named in an official role in an official text (contract, rule 7 on names)
    "forskrift:2013-12-13-1455:dokument": ("o: ministers", "3fdc8862 fd556198 b49b98ab"),
    "forskrift:2021-10-22-3073:dokument": ("o: ministers and state secretaries", "39b4404e 524c9ba7 0d318d15 5400f08c 24ccb38d abb24413 4ed42094 40e77559 f078ea17 f08f26a6 b3d9864e a538b405 373d52c7 158b1ae1 24ec79a9 cb73a4a6 75ae393c b46e1015 e9a38177"),
    "forskrift:2000-12-21-1363:dokument": ("o: a minister", "e0e31cac"),
    "forskrift:2018-04-27-638:dokument": ("o: ministers", "002b4343 d024b18b a5bc2d01 e2d6324e 6e059387 74bf3295 7a0a564f 06d4fd3e"),
    "forskrift:2019-05-03-560:dokument": ("o: ministers", "002b4343 1bb43a08 b49b98ab 3e34b1b6 ac766579 7aee2888 4091932f 79e70e5a"),
    # (n) no person
    "forskrift:1981-11-04-3793:kapittel-7": ("n: a place", "683ca0de"),
    "forskrift:2009-01-19-77:kapittel-8": ("n: a university", "c663a782"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-12-kapittel-1-kapittel-1": ("n: a street", "8e82ce44"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-14-kapittel-1": ("n: a company", "66728a76"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-18-kapittel-1-kapittel-1": ("n: a street", "b568ad8a"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-52-kapittel-1": ("n: a company", "9a76bd84"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-55-kapittel-1-kapittel-1": ("n: a street", "960a387d"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-66-kapittel-1": ("n: a company", "d1ced339"),
    "forskrift:2013-03-21-370:kapittel-1-kapittel-7-kapittel-1-kapittel-1": ("n: places in France", "64f3c9f1 fd5fb439 30435e3f"),
    "forskrift:2014-08-15-1076:kapittel-55": ("n: ships", "175a76c6 550060e8 257f64e9 aee0cf6b a7dc0df8 8927817a b6747ac8 48320ce7 0a720f49 de42d084 7d8b6876 254bd4c6 16d1a9e8 efde16be 1e232f1a 1a2d90d3 6ce6b226 f9a4ae55 f78016a9 f6d6517e d270db2a 83949c2a e9869aa0 6b183ff6 74d8bc02 6370e35d 6e09946a 1d0e8683 62091975 dca17339 c6c802f3 c9719cad eb50a4e8"),
    "forskrift:2017-01-30-104:dokument": ("n: companies", "54269f20 57025b98 7087aa03"),
    "forskrift:2022-04-06-632:kapittel-7-kapittel-4-kapittel-1-kapittel-9": ("n: a place", "822c1000 77a6abe3"),
    "forskrift:1990-01-25-91:dokument": ("n: a street", "64b3d870"),
    "forskrift:2015-10-09-1166:kapittel-1": ("n: a hospital", "ddcdf992"),
    "forskrift:2026-03-23-454:kapittel-8": ("n: a hospital", "ddcdf992"),
    "forskrift:2015-11-04-1264:dokument": ("n: a ship", "775bfc6d"),
    "forskrift:2013-03-21-370:kapittel-1-kapittel-4-kapittel-1-kapittel-6-kapittel-3-kapittel-1-kapittel-3": ("n: a grape", "f50642fa"),
    "forskrift:2016-06-07-585:kapittel-1": ("n: a place in Italy", "cf9c3a1e"),
    "forskrift:2017-07-25-1215:kapittel-1-kapittel-3-kapittel-1-kapittel-1-kapittel-1": ("n: a street", "f1e2d552"),
    "forskrift:2017-07-25-1215:kapittel-1-kapittel-3-kapittel-1-kapittel-1-kapittel-2": ("n: a place in the USA", "c9b5857e"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-4-kapittel-1": ("n: a company", "ffed2004"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-5-kapittel-1": ("n: a word in the names of two companies that are shown", "b83382a9"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-5-kapittel-1-kapittel-1": ("n: a word in the names of two companies that are shown", "b83382a9"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-7-kapittel-1": ("n: a company", "0a23590c"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-23-kapittel-1": ("n: a company", "4d3accee"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-29-kapittel-1": ("n: the name of a product, which is a word of a name that is taken out", "a75224dc"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-33-kapittel-1": ("n: a company", "d3ae8efc"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-46-kapittel-1": ("n: a company", "05b0e29f"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-61-kapittel-1": ("n: a company", "28042154"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-62-kapittel-1": ("n: a company", "daab6c60"),
    "forskrift:2022-04-06-632:kapittel-7-kapittel-5-kapittel-1-kapittel-1": ("n: the end of a farm's name, with the country code of the next entry", "fefb6b32"),
}
# Texts where a name was read and must not be shown: the reason, and a mark of each such name. ``without_held_names`` puts NAME_LEFT_OUT
# in its place, and the rest of the text is shown (issue #546; QA's ruling of 23 December 2026).
NAMES_HELD: dict[str, tuple[str, str]] = {
    "forskrift:2022-04-06-632:kapittel-7-kapittel-5-kapittel-1-kapittel-1": ("a fish farm in an EU list goes by a person's name with no form of company, so it may be the person", "1e14eaa2"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-22-kapittel-1": ("two living persons who applied for a health claim", "a4e1cacd d1b0c0be"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-3-kapittel-1": ("an applicant under a name that no public register has for a company", "f995dd2a"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-5-kapittel-1": ("an applicant under a name that no public register has for a company", "be8dd808"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-5-kapittel-1-kapittel-1": ("the same applicant, in the table of the annex", "be8dd808"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-29-kapittel-1": ("an applicant under a name that no public register has for a company", "e93beca3"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-37-kapittel-1": ("an applicant under a name that no public register has for a company", "da622e75"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-37-kapittel-1-kapittel-1": ("the same applicant, in the table of the annex", "da622e75"),
    "forskrift:2010-02-17-187:kapittel-1-kapittel-64-kapittel-1": ("an applicant under a name that no public register has for a company", "c00a0ff4"),
}
NAME_LEFT_OUT = "[navn utelatt]"


def names_in(text: str) -> set[str]:
    """What in the text looks like a person's name."""
    return {name for name in _NAME_RE.findall(text) if not _NO_NAME_RE.match(name)}


def mark_of(name: str) -> str:
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]


def names_to_read(text: str) -> set[str]:
    """Every name in the text that someone must read before the text is shown."""
    return names_in(text) | _applicants_that_may_be_persons(text) | _applicants_in_tables_that_may_be_persons(text)


def _marks(names: dict[str, tuple[str, str]], text_id: str) -> set[str]:
    return set(names.get(text_id.removeprefix("outside_text:"), ("", ""))[1].split())


def _has_a_name_nobody_read(text: str, text_id: str) -> bool:
    return not {mark_of(name) for name in names_to_read(text)} <= _marks(NAMES_READ, text_id)


def names_held_in(text: str, text_id: str) -> set[str]:
    """The names in the text that are in ``NAMES_HELD``."""
    held = _marks(NAMES_HELD, text_id)
    return {name for name in names_to_read(text) if mark_of(name) in held} if held else set()


def without_held_names(text: str, text_id: str) -> tuple[str, int]:
    """The text with NAME_LEFT_OUT in the place of each name in ``NAMES_HELD``, and in how many places.

    The text comes back as it was, and is then held back whole by ``is_about_private_persons``, when it also has a name nobody has
    read, or when a word of a name that was taken out still stands in what is left, unless that word is read too. The last word (a
    surname) is looked for in small and capital letters alike; the others as written, since "Hans" is also a word.
    """
    taken = sorted(names_held_in(text, text_id), key=len, reverse=True)
    if not taken or not {mark_of(name) for name in names_to_read(text)} <= _marks(NAMES_HELD, text_id) | _marks(NAMES_READ, text_id):
        return text, 0
    out, places = text, 0
    for name in taken:
        out, times = re.subn(rf"(?<![\w-]){re.escape(name)}(?![\w-])", NAME_LEFT_OUT, out)
        places += times
    for name in taken:
        *first, last = name.split()
        words = [(word, 0) for word in first if len(word) > 2 and word[0].isupper()] + [(last, re.IGNORECASE)]
        if any(mark_of(word) not in _marks(NAMES_READ, text_id) and re.search(rf"(?<!\w){re.escape(word)}(?!\w)", out, how) for word, how in words):
            return text, 0
    return out, places


def is_about_private_persons(heading: str, text: str, tables: int, text_id: str = "") -> bool:
    """Yes when a birth date, a passport number or a national id stands in the text, when it names an applicant that is not shown to be
    an organisation and nobody has read, or when the heading says that it lists persons and it holds more than the few lines that say where a list is found.

    Yes too when something in it looks like a person's name, unless the text (``text_id``) is in ``NAMES_READ``.

    A list of companies alone ("juridiske personer") is no such text. An official who signs an act is named in that role, and is
    not what this looks for.
    """
    return (bool(_IDENTITY_RE.search(text)) or any(is_national_id(m) for m in ELEVEN_DIGITS.findall(text))
            or _has_a_name_nobody_read(text, text_id)
            or bool(_LIST_OF_PERSONS_RE.search(heading) and (tables or len(text) > 1000)))
