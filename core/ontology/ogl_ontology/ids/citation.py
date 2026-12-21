"""One reader for a citation written by a law's name: "plan- og bygningsloven §§ 11-9 til 11-11" (issues #223 and #253).

Two places read such citations: ``resolve_legal_ref``, against the titles in the pinned list of current laws, and the
API's route ``/v1/cite``, against the titles in a build. Both use the rules here, so a name and a list of sections are
read the same way in both. The portal's static reader (site/portal/reader.js: CITATION, citeNames, citeSections) holds
the same rules in JavaScript, and a test runs both on the same citations.

Nothing is guessed: a name is compared whole, after lower case, one space between words and no full stop at the end.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

# A name, the sign § (or §§ before a list), and what follows. The number is digits with hyphens and at most one letter
# after it ("7 a", "1-1a"); words after the number, such as "annet ledd", are left alone.
NUMBER = r"\d+(?:-\d+)*(?:\s?[a-zæøå](?![\w]))?"
CITATION = re.compile(rf"^\s*(?P<name>[^§]+?)[\s,]*(?P<signs>§§?)\s*(?P<number>{NUMBER})(?P<rest>(?:[\s,.;].*)?)$",
                      re.IGNORECASE | re.DOTALL)
_FIRST = re.compile(rf"(?P<signs>§§?)\s*(?P<number>{NUMBER})(?=$|[\s,.;])", re.IGNORECASE)
# After "§§": more numbers joined by a comma or "og", or a range with "til" or a dash between spaces.
_MORE = re.compile(rf"^\s*(?P<joint>,|og\b|til\b|[–—]|-(?=\s))\s*(?:§\s*)?(?P<number>{NUMBER})", re.IGNORECASE)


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


def read_sections(text: str) -> dict[str, Any] | None:
    """The section numbers named from the first § in ``text``: ``{"numbers", "range"}``, or None without a number there.

    ``numbers`` holds the numbers compact and in lower case. After a single § there is one number ("§ 4 og 5" is § 4:
    the second number may be a ledd). After §§ the list goes on over commas, "og" and ranges: "§§ 11-10 og 11-11" is two
    numbers. A range ("§§ 11-9 til 11-11") gives its two ends in ``range``, and every number between them in
    ``numbers`` when ``expand_range`` can count them; otherwise only the two ends.
    """
    found = _FIRST.search(text)
    if not found:
        return None
    numbers, ranges = [_compact(found.group("number"))], []
    rest = text[found.end():]
    while found.group("signs") == "§§" and (more := _MORE.match(rest)):
        number = _compact(more.group("number"))
        if more.group("joint").lower() in ("til", "–", "—", "-"):
            ranges.append([numbers[-1], number])
            numbers += (expand_range(numbers[-1], number) or [numbers[-1], number])[1:]
        else:
            numbers.append(number)
        rest = rest[more.end():]
    return {"numbers": list(dict.fromkeys(numbers)), "range": ranges}


def read_citation(query: str) -> dict[str, Any] | None:
    """The name and the sections a query cites (``{"name", "numbers", "range"}``), or None when it is not read as a
    citation: a name, the sign § or §§, and a number. ``read_sections`` says how the numbers are read."""
    found = CITATION.match(query)
    name = name_key(found.group("name")) if found else ""
    sections = read_sections(query[found.start("signs"):]) if name else None  # a name holds no §, so this is the first §
    return {"name": name, **sections} if sections else None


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
