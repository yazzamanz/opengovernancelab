"""One reader for a citation written by a law's name: "plan- og bygningsloven §§ 11-9 til 11-11" (issues #223 and #253).

Two places read such citations: ``resolve_legal_ref``, against the titles in the pinned list of current laws, and the
API's route ``/v1/cite``, against the titles in a build. Both use the rules here, so a name and a list of sections are
read the same way in both. The portal's static reader (site/portal/reader.js: citeReadings, citeNames, citePlaces,
citeChapterNumber) holds the rules for sections and chapters in JavaScript, and a test runs both on the same citations. Words that are not read are always
given back as ``unread``; none is dropped without a word (issue #319).

Nothing is guessed: a name is compared whole, after lower case, one space between words and no full stop at the end.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

# A name, the sign § (or §§ before a list), and what follows. The number is digits with hyphens and at most one letter
# after it ("7 a", "1-1a"); "i" or "å" before a word is that word ("§ 4 i loven"), and words after the number are left alone.
# "L.2" after a space names a point in the section, and is no part of its number. For "7 a)" see section_end.
NUMBER = r"\d+(?:-\d+)*(?:[a-zæøå](?!\w)|\s(?![iå]\s+[^\W\d])[a-zæøå](?!\w|\.\d))?"

# What a place starts with: § or §§, "kapittel" ("kapitlene", "kap."), or "punkt" ("pkt.").
MARK = re.compile(r"(?P<sign>§§?)|(?<!\w)(?:(?P<chapter>(?:kapit(?:tel(?:et)?|let|lene|ler|la)|kap)(?!\w)\.?)"
                  r"|(?P<point>punkt(?:et|ene)?(?!\w)|pkt(?!\w)\.?))", re.IGNORECASE)
_NUMBERS = {
    "section": re.compile(NUMBER, re.IGNORECASE),
    # "12 A" and "5 a" are chapters with their letter, "4 i kommuneloven" is not; a chapter may have a Roman number, in capitals ("II A").
    "chapter": re.compile(r"(?:\d+(?:-\d+)*|[IVXLC]+)(?:[A-Za-zÆØÅæøå]|\s[A-HJ-Za-hj-zÆØæø](?!\.\w))?(?!\w)(?!\.\d)"),
    "point": re.compile(r"\d+(?:\.\d+)*(?!\w)(?!\.\d)"),
}
_JOINT = re.compile(r"\s*(?P<joint>,\s*(?:og|samt|eller)(?!\w)|,|og(?!\w)|samt(?!\w)|eller(?!\w)|til(?!\w)|[–—]|-(?=\s))\s*", re.IGNORECASE)
_TO = ("til", "–", "—", "-")
_ORDINALS = {"første": 1, "fyrste": 1, "andre": 2, "annet": 2, "annen": 2, "anna": 2, "tredje": 3, "fjerde": 4, "femte": 5,
             "sjette": 6, "sjuende": 7, "syvende": 7, "åttende": 8, "niende": 9, "tiende": 10}
_ORDINAL = rf"(?:{'|'.join(_ORDINALS)}|\d+\.)"
_LEDD_NEXT = rf"(?:{'|'.join(_ORDINALS)})\s+ledd"
CITATION = re.compile(rf"^\s*(?P<name>[^§]+?)[\s,]*(?P<signs>§§?)\s*(?P<number>{NUMBER})(?P<rest>(?:(?:[\s,.;]|(?={_LEDD_NEXT})).*)?)$",
                      re.IGNORECASE | re.DOTALL)
# Two slips after a single §: a dot for the hyphen ("§ 28.10"), and no space before the ledd ("§ 21-4femte ledd").
_SLIP = re.compile(rf"§\s*(?:(?P<dotted>\d+\.\d+(?:[a-zæøå](?!\w))?)(?![\w-])(?!\.\d|\.?\s*ledd)|(?P<glued>\d+(?:-\d+)*)(?={_LEDD_NEXT}))", re.IGNORECASE)
# A section with no § before it ("pbl. 18-1 tredje ledd"). It is read only right after a document's name, with a hyphen in
# it, and when what follows can follow a section, so "2-3 ganger" is no section.
BARE = re.compile(rf"(?<=\s)(?P<number>\d{{1,3}}(?:-\d+)+(?:[a-zæøå]|\s(?![iå]\s)[a-zæøå](?!\w))?)(?![\w-])"
                  rf"(?=\s*(?:$|[,;:)]|\.(?!\d)|(?:{_ORDINAL}(?:(?:\s*,\s*|\s+og\s+|\s+til\s+){_ORDINAL})*\s+(?:ledd|punktum)|siste\s+ledd"
                  rf"|bokstav|litra|nr|jfr?|og|samt|eller|til)(?!\w)))", re.IGNORECASE)
# "andre ledd", "første og andre ledd", "første til tredje ledd"; then "bokstav k".
_LEDD = re.compile(rf"\s*(?:,\s*|og\s+)?(?P<first>{_ORDINAL})(?P<more>(?:(?:\s*,\s*|\s+og\s+|\s+til\s+){_ORDINAL})*)\s+ledd(?:et)?(?!\w)", re.IGNORECASE)
_LEDD_MORE = re.compile(rf"(?P<joint>,|og|til)\s*(?P<n>{_ORDINAL})", re.IGNORECASE)
# "bokstav k", or a list point as the law writes it: "a)".
_LETTER = re.compile(r"\s*,?\s*(?:(?:bokstav|litra)\s+(?P<named>[a-zæøå])(?!\w)\)?|(?<=[\s,])(?P<point>[a-zæøå])\))", re.IGNORECASE)
_LIST_POINT = re.compile(r"\s+[a-zæøå]$", re.IGNORECASE)

# Words that only join: they say nothing by themselves, so they are cut from the ends of what is reported as unread.
_LEADING = re.compile(r"^(?:og|samt|eller|med|etter|jfr?)(?!\w)\.?\s*")
_TRAILING = re.compile(r"(?<=\S)\s+(?:og|samt|eller|med|etter|jfr?|i)$")
_EDGE = " \t\r\n,.;:"


def section_end(text: str, start: int, end: int) -> int:
    """Where a section number ends that was read from ``start`` to ``end``: before a letter after a space that is a list point.

    "§ 5-4 a)" is point a in § 5-4 (issue #350). In "(jf. § 18 c)" the bracket closes one that was opened before the
    number, and says nothing of the letter, which is then read as in "§ 18 c".
    """
    letter = _LIST_POINT.search(text, start, end)
    if not letter or text[end:end + 1] != ")":
        return end
    still_open = 0
    for sign in re.findall(r"[()]", text[:start]):
        still_open = still_open + 1 if sign == "(" else max(0, still_open - 1)  # the bracket of "1)" closes nothing
    return end if still_open else letter.start()


def name_key(text: str | None) -> str:
    """A name as compared: lower case, one space between words, no full stop at the end."""
    return re.sub(r"\s+", " ", (text or "").lower()).strip().rstrip(".").strip()


# A short code in brackets after a regulation's own short title: "Byggesaksforskriften (SAK 10)", "Byggteknisk forskrift (TEK17)".
_CODE = re.compile(r"\((?P<letters>[A-ZÆØÅ]{2,})\s?(?P<digits>\d+)\)\s*$")
# A short title that starts so is of an act about another one, whose code it carries: "Endr. i Byggteknisk forskrift (TEK17)".
_ABOUT_ANOTHER = re.compile(r"(?:endr|ikrafttr|delegering|opphev)", re.IGNORECASE)


def _compact(number: str) -> str:
    return re.sub(r"\s+", "", number).lower()


def citation_names(kind: str, lov_id: str | None, title: str | None, short_title: str | None) -> tuple[set[str], set[str]]:
    """The names a citation may give one document by, in two ranks.

    The first is the document's own short name: its short title, each side of the dash in it, each of those without a
    bracket at the end ("Grunnloven (bokmål) – Grl."), the two sides written as one ("Naturmangfoldloven-nml"), the code in
    that bracket with and without a space ("SAK 10", "SAK10"), and its id with LOV- or FOR-. The second is read from longer
    text: the title, the title without the name in brackets at its end ("Lov om barnehager"), and that name in
    brackets ("(barnehageloven)", "(TEK17)"). An amending act often carries the same bracket, so the second rank is
    asked only when no document has the name in the first. ``kind`` is ``law`` for a law.
    """
    own: set[str] = set()
    if short_title:
        for part in [short_title, *re.split(r"\s[–-]\s", short_title)]:
            own.add(name_key(part))
            own.add(name_key(re.sub(r"\s*\([^()]*\)\s*$", "", part)))
        own.add(name_key(re.sub(r"\s[–-]\s", "-", short_title)))
        if (code := _CODE.search(short_title)) and not _ABOUT_ANOTHER.match(short_title):
            own |= {name_key(code["letters"] + space + code["digits"]) for space in ("", " ")}
    if lov_id:
        prefix = "lov-" if kind == "law" else "for-"
        own.add(prefix + lov_id.lower())
        if lov_id.endswith("-0"):  # a statute Lovdata writes without a number has number 0 in the build (LOV-1967-02-10)
            own.add(prefix + lov_id[:-2].lower())
    read = {name_key(title), name_key(re.sub(r"\s*\([^()]*\)\s*$", "", title or ""))}
    for text in (title, short_title):
        bracket = re.search(r"\(([^()]+)\)\s*$", text or "")
        if bracket:
            read.add(name_key(bracket.group(1)))
    own.discard("")
    read.discard("")
    return own, read


def expand_range(first: str, last: str) -> list[str] | None:
    """Every number from ``first`` to ``last`` when both are plain numbers in the same chapter ("11-9", "11-11"), else None.

    A section with a letter between them (11-9a) is not known without the law's own list of sections, so it is not here.
    """
    a, b = re.fullmatch(r"(?P<head>(?:\d+-)*)(?P<n>\d+)", first), re.fullmatch(r"(?P<head>(?:\d+-)*)(?P<n>\d+)", last)
    if not a or not b or a["head"] != b["head"] or int(a["n"]) >= int(b["n"]) or int(b["n"]) - int(a["n"]) > 200:
        return None
    return [f"{a['head']}{n}" for n in range(int(a["n"]), int(b["n"]) + 1)]


def unread_words(text: str) -> list[str]:
    """What is left of ``text`` when signs and joining words at its ends are cut: one string, or none when nothing is."""
    left = text.strip(_EDGE)
    while (cut := _TRAILING.sub("", _LEADING.sub("", left)).strip(_EDGE)) != left:
        left = cut
    return [left] if re.search(r"[\w§]", left) else []


def _ordinal(word: str) -> int:
    return _ORDINALS.get(word.lower()) or int(word.rstrip("."))


def _read_ledd(text: str, at: int) -> tuple[list[int], int]:
    """The ledd named from ``at`` ("første og andre ledd" is 1 and 2), and where the reading ended."""
    ledd: list[int] = []
    while found := _LEDD.match(text, at):
        ledd.append(_ordinal(found["first"]))
        for more in _LEDD_MORE.finditer(found["more"]):
            n = _ordinal(more["n"])
            ledd += range(ledd[-1] + 1, n + 1) if more["joint"].lower() == "til" and n > ledd[-1] else [n]
        at = found.end()
    return ledd, at


def read_places(text: str, at: int = 0, kinds: tuple[str, ...] = ("section", "chapter", "point"),
                first_section: Callable[[str, int], tuple[str, int] | None] | None = None) -> dict[str, Any] | None:
    """The places named from ``at``, where a mark (§, "kapittel", "punkt") stands. None when no number follows the mark.

    ``places`` holds them in order: ``{"section": "19-1", "ledd": [2]}``, ``{"section": "11-3", "letter": "k"}``
    (also for ``§ 11-3 k)``),
    ``{"chapter": "20"}``, ``{"point": "6.3.6"}``. ``range`` holds the two ends of each range of sections, ``chapter_range``
    the same for chapters, and ``end`` says where the reading stopped: what stands after it is not read. ``unread`` has the words of a range of chapters or
    points that cannot be counted from end to end, since only its ends are in ``places``.

    The list goes on over commas, "og", "samt", "eller", "til" and a dash, also after a ledd or a letter: "§§ 19-1 andre
    ledd og 19-4 og kapittel 20" is three places. After a single § a further number needs its own mark ("§ 12-1 og
    § 12-3"), since "§ 4 og 5" may name a ledd. ``kinds`` limits what is read, and ``first_section`` may read the number
    right after a § by another rule (``legal.section_at``). ``at`` may also be where a section stands without a § (``BARE``);
    it is read as after a single §.
    """
    places: list[dict[str, Any]] = []
    ranges: list[list[str]] = []
    chapter_ranges: list[list[str]] = []
    unread: list[str] = []
    kind, listed, last_start = "", False, at
    while True:
        joint = _JOINT.match(text, at) if places else None
        if places and not joint:
            break
        start = joint.end() if joint else at
        mark = MARK.match(text, start)
        if mark:
            new = "section" if mark["sign"] else "chapter" if mark["chapter"] else "point"
            start = re.compile(r"\s*").match(text, mark.end()).end()
        elif listed:
            new = kind
        elif not places and BARE.match(text, at):
            new = "section"
        else:
            break
        if new not in kinds:
            break
        if not places and not mark:
            read = (found := BARE.match(text, at))["number"], found.end()
            read = text[at:(end := section_end(text, at, read[1]))], end
        elif mark and mark["sign"] and (slip := _SLIP.match(text, mark.start())):
            read = (slip["dotted"] or slip["glued"]).replace(".", "-"), slip.end()
        elif mark and mark["sign"] and first_section:
            read = first_section(text, mark.start())
        else:
            read = (found[0], found.end()) if (found := _NUMBERS[new].match(text, start)) else None
            if read and new == "section":
                read = text[start:(end := section_end(text, start, read[1]))], end
        to = bool(joint) and joint["joint"].lower() in _TO
        if read is None or (to and new != kind):
            break
        if mark:
            listed = new != "section" or mark["sign"] == "§§" or (listed and kind == "section")
        number = re.sub(r"\s+", "", read[0])
        number = number if new == "chapter" or (mark and first_section) else number.lower()
        between: list[str] = []
        if to:
            before = places[-1][new]
            counted = expand_range(before, number)
            between = (counted or [])[1:-1]
            if new == "section":
                ranges.append([before.lower(), number.lower()])
            else:
                if new == "chapter":
                    chapter_ranges.append([before, number])
                if counted is None:
                    unread.append(text[last_start:read[1]].strip())
        places += [{new: n} for n in between]
        kind, last_start, at = new, start, read[1]
        place: dict[str, Any] = {new: number}
        if new == "section":
            ledd, at = _read_ledd(text, at)
            if ledd:
                place["ledd"] = ledd
            if letter := _LETTER.match(text, at):
                place["letter"], at = (letter["named"] or letter["point"]).lower(), letter.end()
        places.append(place)
    if not places:
        return None
    return {"places": [p for i, p in enumerate(places) if p not in places[:i]], "range": ranges, "chapter_range": chapter_ranges, "end": at, "unread": unread}


def section_numbers(places: Iterable[Mapping[str, Any]]) -> list[str]:
    """The section numbers among ``places``, each once, in order."""
    return list(dict.fromkeys(p["section"] for p in places if "section" in p))


def chapter_key(number: str) -> tuple[int, str] | None:
    """Where a chapter with a plain number stands among the others: 12, 12A, 13. None for a Roman number."""
    found = re.fullmatch(r"(\d+)([a-zæøå]?)", _compact(number))
    return (int(found[1]), found[2]) if found else None


def chapter_number(number: str | None, title: str | None) -> str | None:
    """The number a citation may give a heading of the law graph by, or None when the document does not call it a chapter.

    The heading must say so itself: "Kapittel V. Om vedtaket", "Kap. II A.", "4. kapitlet.", "2det kapitel.". The parser cuts "Kapittel 20."
    from such a title and keeps the number, so a figure beside a title with no number of its own is a chapter too. Lovdata
    names many other headings "kap" in its anchors: a part inside a chapter ("II. Tilleggspensjon"), a part of an amending
    act ("II"), a point ("3. Betinget dømte."). They are not chapters, and neither is "Avsnitt II" or "Part III".
    """
    found = re.fullmatch(r"(?:kap)?(\d+(?:-\d+)*|[IVXLC]+)([A-Za-zÆØÅæøå]?)", re.sub(r"\s+", "", number or ""))
    if not found or found[1] + found[2] == "0":  # "0" is the graph's own mark for sections outside any chapter
        return None
    own, title = found[1] + found[2], (title or "").strip()
    written = rf"{found[1]}\s*{found[2]}" if found[2] else own  # "28A" is "Kapittel 28 A" in the title
    if re.match(rf"(?:kap|chap)\w*\.?\s*{written}|{written}[a-zæøå]{{0,4}}\.?\s*kap(?:it(?!al)|(?!\w))", title, re.IGNORECASE):
        return own
    if not own[0].isdigit() or re.match(rf"\d|[^\W\d_]+\.?\s+{written}(?!\w)", title):
        return None
    return own


def _reading(query: str, name: str, at: int) -> dict[str, Any] | None:
    read = read_places(query, at, ("section", "chapter")) if name_key(name) else None
    if not read:
        return None
    # The words of a range of chapters that cannot be counted ("12 A til 14") are read all the same when both ends have a
    # place among the chapters of the document. One with a Roman number has not, and its words stay unread.
    uncounted = [r for r in read["chapter_range"] if expand_range(*r) is None]
    ranges = [r for r in read["chapter_range"] if (first := chapter_key(r[0])) and (last := chapter_key(r[1])) and first < last]
    words = [w for r, w in zip(uncounted, read["unread"], strict=True) if r not in ranges]
    return {"name": name_key(name), "numbers": section_numbers(read["places"]), "range": read["range"],
            "chapter_numbers": list(dict.fromkeys(p["chapter"] for p in read["places"] if "chapter" in p)), "chapter_range": ranges,
            "unread": [*words, *unread_words(query[read["end"]:])]}


# "paragraf", "paragrafen" and "par." right before a number, as a reader types them for § (issue #1096), and a name that ends
# in one of them.
_SIGN_IN_WORDS = re.compile(r"(?<!\w)(?:paragraf(?:en)?(?![^\W\d])|par\.)\s*(?=\d)", re.IGNORECASE)
_ENDS_IN_SIGN_WORD = re.compile(r"(?<!\w)(?:paragraf(?:en)?|par)$")


def read_citations(query: str) -> list[dict[str, Any]]:
    """How a query may be read as a citation: a name, then § or §§ or "kapittel", and a number. Empty when it is not one.

    Each reading is ``{"name", "numbers", "range", "chapter_numbers", "chapter_range", "unread"}``. ``read_places`` says how
    the numbers are read; a ledd or a letter is read and not given, since the answer is the whole section. ``unread``
    holds the words after the last place read, such as a second law.

    A section right after the name needs no § ("pbl. 18-1"; ``BARE``), and a joining word before the name is cut ("jf. SAK10
    § 6-2") in a reading of its own after the others. There are two readings of "forskrift om x etter y-loven kapittel 3 § 2": the title may hold the words "kapittel 3", as
    some do, or be cited by its chapter. The first is the one with the longest name; the caller takes the first whose name a
    document has.

    "paragraf", "paragrafen" and "par." before a number are read as § in readings of their own, after the others and only
    when the query has no §. A reading of the query as written whose name ends in the word is then left out: the word is no
    part of a name, and the page would say that "… paragraf" is not in the data (issue #1096).
    """
    readings = _readings(query)
    if "§" not in query and (signed := _SIGN_IN_WORDS.sub("§ ", query)) != query:
        readings = [r for r in readings if not _ENDS_IN_SIGN_WORD.search(r["name"])] + _readings(signed)
    return readings


def _readings(query: str) -> list[dict[str, Any]]:
    """``read_citations`` for the query as it stands."""
    readings = []
    if found := CITATION.match(query):
        readings.append(_reading(query, found["name"], found.start("signs")))
    for mark in MARK.finditer(query.partition("§")[0]):
        if mark["chapter"] and (read := _reading(query, query[:mark.start()].rstrip(" \t\r\n,"), mark.start())):
            readings.append(read)
            break
    if bare := BARE.search(query.partition("§")[0]):
        readings.append(_reading(query, query[:bare.start()], bare.start()))
    found = [r for r in readings if r]
    return found + [{**r, "name": name} for r in found if (name := name_key(_LEADING.sub("", r["name"]))) and name != r["name"]]


# A name inside running text is read only where it stands by itself: first, after a sign, or after a joining word that is
# not the middle of a longer name ("pasient- og ..."). "Forskrift til opplæringslova og privatskolelova § 3" is the
# regulation's § 3, so a name is not taken from words that began as another document's title.
_BY_ITSELF = re.compile(r"(?:^\s*|[;:(]\s*|(?<!-),\s*|(?<![-\s])\s+(?:og|samt|eller|med|etter|jfr?\.?|ifølge)\s+|^\s*(?:og|samt|eller|med|etter|jfr?\.?)\s+)$",
                        re.IGNORECASE)
_OTHER_TITLE = re.compile(r"(?<!\w)(?:(?:lov|vedtak|instruks|reglement|endring\w*)\s+(?:om|til|for|i|av)|(?:forskrift|delegering)\w*\s+(?:om|til|for|i|av|etter))(?!\w)",
                          re.IGNORECASE)
# "Kommuneloven 2018, samarbeidsmodellene i kapitlene 17 til 20": words between a comma and "i" say what the place is about.
_ASIDE = re.compile(r"^(?P<head>.*\w)\s*,(?P<about>[^,]*\w)\s+i\s*$", re.DOTALL)
_DOCUMENT_WORD = re.compile(r"(?:lov|lova|lovens?|lovas|lovene|forskrift\w*|rundskriv\w*|avtale\w*|veileder\w*|instruks\w*|reglement\w*"
                            r"|bestemmelser|retningslinje\w*|vedtak\w*|traktat\w*|konvensjon\w*|direktiv\w*)(?!\w)", re.IGNORECASE)
_YEAR = re.compile(r"^(?P<name>.*\S)\s+(?P<year>1[6-9]\d\d|20\d\d)$", re.DOTALL)


def name_before(lead: str, lookup: Callable[[str], list[tuple[str, str]]]) -> tuple[int, int, list[tuple[str, str]]] | None:
    """The document named last in ``lead``, the words before a place: where its name starts and ends, and the documents
    that have it. ``lookup`` gives ``(kind, lov_id)`` for a name. The longest name is taken, and it must run up to the
    place, except for an aside after a comma ("..., samarbeidsmodellene i"). A year after a name must be the document's."""
    def named(text: str) -> list[tuple[str, str]]:
        matched = lookup(name_key(text))
        if not matched and (dated := _YEAR.match(text.strip())):
            matched = [d for d in lookup(name_key(dated["name"])) if d[1].startswith(dated["year"])]
        return matched

    def last(text: str) -> tuple[int, int, list[tuple[str, str]]] | None:
        body = text.rstrip(" \t\r\n,")
        for word in re.finditer(r"(?<!\S)\(?(?=\w)", body):
            before = body[:word.end()]
            if _BY_ITSELF.search(before) and not _OTHER_TITLE.search(before) and (matched := named(body[word.end():])):
                return word.end(), len(body), matched
        return None

    if found := last(lead):
        return found
    aside = _ASIDE.match(lead)
    return last(aside["head"]) if aside and not _DOCUMENT_WORD.search(aside["about"]) else None


def other_spellings(name: str) -> list[str]:
    """A name in the other written standard ("vegloven" is "veglova"), and with the hyphen left out of it
    ("plan og bygningsloven" is "plan- og bygningsloven")."""
    names = [name]
    for ending, other in (("loven", "lova"), ("lova", "loven"), ("forskriften", "forskrifta"), ("forskrifta", "forskriften")):
        if name.endswith(ending) and name != ending:
            names.append(name.removesuffix(ending) + other)
            break
    return [*names[1:], *(re.sub(r"(?<=\w) og ", "- og ", n, count=1) for n in names if re.search(r"\w og ", n))]


# The words for "and more" that end a title before its brackets: "m.m.", "m.v.", "mv.", "m. m.", "m.fl.".
_AND_MORE = re.compile(r"[\s,]+m\.?\s?(?:m|v|fl)\.?\s*$", re.IGNORECASE)

# The title of an act about another one. Many share it, also acts that are not in the build, so what is left out of it is never guessed.
_CHANGES_ANOTHER = re.compile(r"\b(?:om endring|(?:om )?(?:delegering|ikraft|opphev|overgangs))|^endr", re.IGNORECASE)


def cite_names(kind: str, lov_id: str | None, title: str | None, short_title: str | None) -> tuple[set[str], set[str], set[str]]:
    """``citation_names`` for the lookup a reader types (``/v1/cite``), which also sees past a second short name in square
    brackets at the end of a title: "Lov om arbeids- og velferdsforvaltningen (arbeids- og velferdsforvaltningsloven)
    [Nav-loven]" is read by the name in brackets and by the title without either bracket (QA on PR 408).

    It gives a third rank as well: the title without its brackets and without "m.m.", "mv." or the like at the end, since
    a reader leaves that out ("lov om kommunale helse- og omsorgstjenester", issue #1004). It is a rank of its own, asked
    last, so that a name that is some document's whole title never gives another document too. An act that changes another
    one gets none: "Lov om endringer i skatte- og avgiftslovgivningen" is an act of 2001 that is not in the build, and not
    the one of 2004 whose title adds "mv." (QA on PR 1038).

    It stands beside ``citation_names`` and not in it, because the readers that tie text to sections rest on that
    function, and their rules are held to a version (``core/ontology/lab/reader_rules.py``).
    """
    own, read = citation_names(kind, lov_id, title, short_title)
    for text in (title, short_title):
        bare = re.sub(r"\s*\[[^\]]*\]\s*$", "", text or "")
        if bare != (text or ""):
            bracket = re.search(r"\(([^()]+)\)\s*$", bare)
            if bracket:
                read.add(name_key(bracket.group(1)))
            if text is title:
                read.add(name_key(re.sub(r"\s*\([^()]*\)\s*$", "", bare)))
    read.discard("")
    whole = re.sub(r"\s*\([^()]*\)\s*$", "", re.sub(r"\s*\[[^\]]*\]\s*$", "", title or ""))
    short = _AND_MORE.sub("", whole)
    return own, read, {name_key(short)} - {""} if short != whole and not _CHANGES_ANOTHER.search(whole) else set()


def match_names(name: str, documents: Iterable[tuple[Any, tuple[set[str], set[str]]]]) -> list[Any]:
    """The documents a name gives, by ``citation_names``: the first rank before the second, and a genitive s dropped
    ("matlovens") only when nothing has the name with it. Last, when still nothing has it, the same name in the other
    written standard or without its hyphen (``other_spellings``). ``documents`` is ``(document, names)`` pairs."""
    pairs = list(documents)
    written = (name, name[:-1]) if name.endswith("s") else (name,)
    for asked in dict.fromkeys([*written, *(other for n in written for other in other_spellings(n))]):
        for rank in (0, 1):
            matched = [d for d, names in pairs if asked in names[rank]]
            if matched:
                return matched
    return []


def match_cited(name: str, documents: Iterable[tuple[Any, tuple[set[str], set[str], set[str]]]]) -> list[Any]:
    """The documents a name gives, by ``cite_names``: as ``match_names`` finds them, and the third rank when that finds none.
    ``match_names`` itself is left as it is, since the rules of the readers that use it are held to a version."""
    pairs = list(documents)
    return match_names(name, [(d, names[:2]) for d, names in pairs]) or match_names(name, [(d, (set(), names[2])) for d, names in pairs])


def match_without_ending(name: str, documents: Iterable[tuple[Any, tuple[set[str], set[str], set[str]]]]) -> list[Any]:
    """The documents a name with "m.m.", "mm" or the like at its end gives without it, asked when ``match_cited`` finds none
    for any reading (issue #1096). Only the third rank of ``cite_names`` is asked: a title that ends the same way, written
    otherwise ("mm" for "mv."). So it never gives an act that changes another one, nor a title that has no such ending."""
    short = _AND_MORE.sub("", name)
    return match_names(short, [(d, (set(), names[2])) for d, names in documents]) if short != name else []


def law_names(names: Mapping[str, Mapping[str, str | None]]) -> list[tuple[str, tuple[set[str], set[str]]]]:
    """``citation_names`` for every law in ``names`` (``lov_id -> {title, short_title}``, as the pinned list has them)."""
    return [(lov_id, citation_names("law", lov_id, n.get("title"), n.get("short_title"))) for lov_id, n in sorted(names.items())]


def regulation_names(names: Mapping[str, Iterable[str | None]]) -> list[tuple[str, tuple[set[str], set[str]]]]:
    """``citation_names`` for every regulation in ``names`` (``lov_id -> [title, short_title]``, as the pinned list has them)."""
    return [(lov_id, citation_names("forskrift", lov_id, *n)) for lov_id, n in sorted(names.items())]
