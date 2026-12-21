"""One reader for a citation written by a law's name: "plan- og bygningsloven §§ 11-9 til 11-11" (issues #223 and #253).

Two places read such citations: ``resolve_legal_ref``, against the titles in the pinned list of current laws, and the
API's route ``/v1/cite``, against the titles in a build. Both use the rules here, so a name and a list of sections are
read the same way in both. The portal's static reader (site/portal/reader.js: CITATION, citeNames, citePlaces) holds
the rules for sections in JavaScript, and a test runs both on the same citations. Words that are not read are always
given back as ``unread``; none is dropped without a word (issue #319).

Nothing is guessed: a name is compared whole, after lower case, one space between words and no full stop at the end.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

# A name, the sign § (or §§ before a list), and what follows. The number is digits with hyphens and at most one letter
# after it ("7 a", "1-1a"); "i" or "å" before a word is that word ("§ 4 i loven"), and words after the number are left alone.
NUMBER = r"\d+(?:-\d+)*(?:[a-zæøå](?!\w)|\s(?![iå]\s+[^\W\d])[a-zæøå](?!\w))?"
CITATION = re.compile(rf"^\s*(?P<name>[^§]+?)[\s,]*(?P<signs>§§?)\s*(?P<number>{NUMBER})(?P<rest>(?:[\s,.;].*)?)$",
                      re.IGNORECASE | re.DOTALL)

# What a place starts with: § or §§, "kapittel" ("kapitlene", "kap."), or "punkt" ("pkt.").
MARK = re.compile(r"(?P<sign>§§?)|(?<!\w)(?:(?P<chapter>kapit(?:tel(?:et)?|let|lene|ler|la)(?!\w)|kap(?!\w)\.?)"
                  r"|(?P<point>punkt(?:et|ene)?(?!\w)|pkt(?!\w)\.?))", re.IGNORECASE)
_NUMBERS = {
    "section": re.compile(NUMBER, re.IGNORECASE),
    # "12 A" is a chapter with its letter, "4 i kommuneloven" is not; a chapter may have a Roman number, in capitals.
    "chapter": re.compile(r"(?:\d+(?:-\d+)*(?:[A-Za-zÆØÅæøå]|\s[A-HJ-ZÆØ])?|[IVXLC]+)(?!\w)(?!\.\d)"),
    "point": re.compile(r"\d+(?:\.\d+)*(?!\w)(?!\.\d)"),
}
_JOINT = re.compile(r"\s*(?P<joint>,\s*(?:og|samt|eller)(?!\w)|,|og(?!\w)|samt(?!\w)|eller(?!\w)|til(?!\w)|[–—]|-(?=\s))\s*", re.IGNORECASE)
_TO = ("til", "–", "—", "-")
_ORDINALS = {"første": 1, "fyrste": 1, "andre": 2, "annet": 2, "annen": 2, "anna": 2, "tredje": 3, "fjerde": 4, "femte": 5,
             "sjette": 6, "sjuende": 7, "syvende": 7, "åttende": 8, "niende": 9, "tiende": 10}
_ORDINAL = rf"(?:{'|'.join(_ORDINALS)}|\d+\.)"
# "andre ledd", "første og andre ledd", "første til tredje ledd"; then "bokstav k".
_LEDD = re.compile(rf"\s*(?:,\s*|og\s+)?(?P<first>{_ORDINAL})(?P<more>(?:(?:\s*,\s*|\s+og\s+|\s+til\s+){_ORDINAL})*)\s+ledd(?:et)?(?!\w)", re.IGNORECASE)
_LEDD_MORE = re.compile(rf"(?P<joint>,|og|til)\s*(?P<n>{_ORDINAL})", re.IGNORECASE)
_LETTER = re.compile(r"\s*,?\s*(?:bokstav|litra)\s+(?P<letter>[a-zæøå])(?!\w)\)?", re.IGNORECASE)

# Words that only join: they say nothing by themselves, so they are cut from the ends of what is reported as unread.
_LEADING = re.compile(r"^(?:og|samt|eller|med|etter|jfr?)(?!\w)\.?\s*")
_TRAILING = re.compile(r"(?<=\S)\s+(?:og|samt|eller|med|etter|jfr?|i)$")
_EDGE = " \t\r\n,.;:"


def name_key(text: str | None) -> str:
    """A name as compared: lower case, one space between words, no full stop at the end."""
    return re.sub(r"\s+", " ", (text or "").lower()).strip().rstrip(".").strip()


def _compact(number: str) -> str:
    return re.sub(r"\s+", "", number).lower()


def citation_names(kind: str, lov_id: str | None, title: str | None, short_title: str | None) -> tuple[set[str], set[str]]:
    """The names a citation may give one document by, in two ranks.

    The first is the document's own short name: its short title, each side of the dash in it, each of those without a
    bracket at the end ("Grunnloven (bokmål) – Grl."), and its id with LOV- or FOR-. The second is read from longer
    text: the title, the title without the name in brackets at its end ("Lov om barnehager"), and that name in
    brackets ("(barnehageloven)", "(TEK17)"). An amending act often carries the same bracket, so the second rank is
    asked only when no document has the name in the first. ``kind`` is ``law`` for a law.
    """
    own: set[str] = set()
    if short_title:
        for part in [short_title, *re.split(r"\s[–-]\s", short_title)]:
            own.add(name_key(part))
            own.add(name_key(re.sub(r"\s*\([^()]*\)\s*$", "", part)))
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

    ``places`` holds them in order: ``{"section": "19-1", "ledd": [2]}``, ``{"section": "11-3", "letter": "k"}``,
    ``{"chapter": "20"}``, ``{"point": "6.3.6"}``. ``range`` holds the two ends of each range of sections, and ``end``
    says where the reading stopped: what stands after it is not read. ``unread`` has the words of a range of chapters or
    points that cannot be counted from end to end, since only its ends are in ``places``.

    The list goes on over commas, "og", "samt", "eller", "til" and a dash, also after a ledd or a letter: "§§ 19-1 andre
    ledd og 19-4 og kapittel 20" is three places. After a single § a further number needs its own mark ("§ 12-1 og
    § 12-3"), since "§ 4 og 5" may name a ledd. ``kinds`` limits what is read, and ``first_section`` may read the number
    right after a § by another rule (``legal.section_at``).
    """
    places: list[dict[str, Any]] = []
    ranges: list[list[str]] = []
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
        else:
            break
        if new not in kinds:
            break
        if mark and mark["sign"] and first_section:
            read = first_section(text, mark.start())
        else:
            read = (found[0], found.end()) if (found := _NUMBERS[new].match(text, start)) else None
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
            elif counted is None:
                unread.append(text[last_start:read[1]].strip())
        places += [{new: n} for n in between]
        kind, last_start, at = new, start, read[1]
        place: dict[str, Any] = {new: number}
        if new == "section":
            ledd, at = _read_ledd(text, at)
            if ledd:
                place["ledd"] = ledd
            if letter := _LETTER.match(text, at):
                place["letter"], at = letter["letter"].lower(), letter.end()
        places.append(place)
    if not places:
        return None
    return {"places": [p for i, p in enumerate(places) if p not in places[:i]], "range": ranges, "end": at, "unread": unread}


def section_numbers(places: Iterable[Mapping[str, Any]]) -> list[str]:
    """The section numbers among ``places``, each once, in order."""
    return list(dict.fromkeys(p["section"] for p in places if "section" in p))


def read_citation(query: str) -> dict[str, Any] | None:
    """The name and the sections a query cites (``{"name", "numbers", "range", "unread"}``), or None when it is not read
    as a citation: a name, the sign § or §§, and a number. ``read_places`` says how the numbers are read; a ledd or a
    letter is read and not given, since the answer is the whole section. ``unread`` holds the words after the last
    section read, such as a chapter or a second law."""
    found = CITATION.match(query)
    name = name_key(found.group("name")) if found else ""
    read = read_places(query, found.start("signs"), ("section",)) if name else None  # a name holds no §, so this is the first §
    if not read:
        return None
    return {"name": name, "numbers": section_numbers(read["places"]), "range": read["range"], "unread": unread_words(query[read["end"]:])}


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


def match_names(name: str, documents: Iterable[tuple[Any, tuple[set[str], set[str]]]]) -> list[Any]:
    """The documents a name gives, by ``citation_names``: the first rank before the second, and a genitive s dropped
    ("matlovens") only when nothing has the name with it. ``documents`` is ``(document, names)`` pairs."""
    pairs = list(documents)
    for asked in (name, name[:-1]) if name.endswith("s") else (name,):
        for rank in (0, 1):
            matched = [d for d, names in pairs if asked in names[rank]]
            if matched:
                return matched
    return []


def law_names(names: Mapping[str, Mapping[str, str | None]]) -> list[tuple[str, tuple[set[str], set[str]]]]:
    """``citation_names`` for every law in ``names`` (``lov_id -> {title, short_title}``, as the pinned list has them)."""
    return [(lov_id, citation_names("law", lov_id, n.get("title"), n.get("short_title"))) for lov_id, n in sorted(names.items())]


def regulation_names(names: Mapping[str, Iterable[str | None]]) -> list[tuple[str, tuple[set[str], set[str]]]]:
    """``citation_names`` for every regulation in ``names`` (``lov_id -> [title, short_title]``, as the pinned list has them)."""
    return [(lov_id, citation_names("forskrift", lov_id, *n)) for lov_id, n in sorted(names.items())]
