"""Resolve a legal reference from any source to law-graph ids (issue #4).

    python -m ogl_ontology.ids "https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4"

Input is a Lovdata URL, an ELI, a Lovdata document id or a written citation.
Output says which document it names, the canonical ELI, the section number
when one is given, and how far the resolution got.

A citation by a law's name ("plan- og bygningsloven § 11-10", "pbl. § 12-1",
"opplæringslova § 13-1", "lov om barnehager § 10") is read against the titles
and short titles of the current laws in the same pinned pack, by the rule the
API's ``/v1/cite`` uses (``citation.py``; issue #253). A name two current laws
share is not resolved to either: the status is ``ambiguous_name`` and
``candidates`` lists both.

A regulation named by its title ("integreringsforskriften § 3") is read the same way, against the titles in the pinned
pack of current central regulations, when no law has the name (issue #319).

``resolve_legal_refs`` reads a whole text, such as the legal basis in a report: every document it names with a place, and
the words it could not read.

Nothing is guessed, and nothing is dropped without a word: what is not read is in ``unread``. A reference that names no document is ``unparsed``. A
section number is read from the reference; it is not looked up in the law
graph, so ``section_number`` says what the source wrote, not that the section
exists.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable, Mapping
from functools import lru_cache
from importlib import resources
from typing import Any

from .citation import BARE, MARK, law_names, match_names, name_before, name_key, read_places, regulation_names, section_numbers, unread_words
from .legal import canonical_eli, law_graph_id, parse_document_ref, section_at, section_number

STATUSES = ("resolved", "ambiguous_name", "not_in_current_laws", "regulation_unverified", "unparsed")


@lru_cache(maxsize=1)
def current_laws() -> Mapping[str, str | None]:
    """``lov_id -> ELI`` as Lovdata states it, from the pinned "gjeldende lover" pack.

    The file ships with the public-service connector, which built it. It holds
    ids and ELIs only, no law text.
    """
    text = resources.files("public_services").joinpath("reference/no_current_laws.json").read_text("utf-8")
    return json.loads(text)["laws"]


@lru_cache(maxsize=1)
def current_law_names() -> list[tuple[str, tuple[set[str], set[str]]]]:
    """The names each current law may be cited by, from the titles and short titles in the same pinned pack."""
    text = resources.files("public_services").joinpath("reference/no_current_laws.json").read_text("utf-8")
    return law_names(json.loads(text).get("names", {}))


@lru_cache(maxsize=1)
def current_regulation_names() -> list[tuple[str, tuple[set[str], set[str]]]]:
    """The names each current central regulation may be cited by, from the pinned "gjeldende sentrale forskrifter" pack."""
    text = resources.files("public_services").joinpath("reference/no_current_regulations.json").read_text("utf-8")
    return regulation_names(json.loads(text)["names"])


Names = list[tuple[str, tuple[set[str], set[str]]]]


def _empty(ref: str) -> dict[str, Any]:
    return {
        "input": ref,
        "form": None,
        "kind": None,
        "lov_id": None,
        "eli": None,
        "eli_source": None,
        "in_current_laws": None,
        "law_graph_id": None,
        "section_number": None,
        "section_raw": None,
        "sections": [],
        "section_range": [],
        "places": [],
        "unread": [],
        "candidates": [],
        "granularity": "unparsed",
        "status": "unparsed",
    }


def _lookup(names: Names | None, regulations: Names | None):
    """A name -> the documents that have it, as ``(kind, lov_id)``: laws, and regulations only when no law has it."""
    laws = current_law_names() if names is None else names
    regs = current_regulation_names() if regulations is None else regulations
    return lambda name: ([("lov", d) for d in match_names(name, laws)] or [("forskrift", d) for d in match_names(name, regs)]) if name else []


def resolve_legal_ref(ref: str, laws: Mapping[str, str | None] | None = None, names: Names | None = None,
                      regulations: Names | None = None) -> dict[str, Any]:
    """Resolve ``ref`` to ``{eli, lov_id, section_number, granularity, …}``: the one document it starts with.

    * ``kind``: ``lov`` or ``forskrift``. A bare date-number id is read as a
      law only when the current-laws pack has it.
    * ``eli``: the ELI Lovdata states for the law (``eli_source: "pack"``),
      otherwise the ELI computed by the checked padding rule
      (``eli_source: "rule"``).
    * ``form``: which spelling matched; ``name`` for a citation by a document's name.
    * ``places``: every place the reference names, in order, as
      ``citation.read_places`` gives them: ``{"section": "19-1", "ledd": [2]}``,
      ``{"chapter": "20"}``, ``{"point": "6.3.6"}``.
    * ``sections``: the sections among them. ``§§ 11-10 og
      11-11`` gives both; a range ``§§ 11-9 til 11-11`` gives every plain number
      from one end to the other (``section_range`` holds the ends), but not a
      lettered section between them such as 11-9a, which only the law's own list
      of sections could show. After a single ``§`` a further number needs its own ``§``.
      ``section_number`` is the first of them.
    * ``unread``: the words of a written reference that are in none of the
      fields above, such as a second law, or the "5" in "§ 4 og 5". Not given
      for a URL. For any other ``unparsed`` reference it is the whole reference.
    * ``candidates``: the documents a shared name fits, when the status is
      ``ambiguous_name``; ``lov_id`` is then None.
    * ``granularity``: ``section``, ``law``, ``regulation`` or ``unparsed``.
      A reference with a bare ``§`` or only a chapter stays at document level; for a bare ``§``
      ``section_raw`` is then ``""``.
    * ``status``: ``resolved`` (a law in the pack, or a regulation named by a title in the pack of
      regulations), ``not_in_current_laws`` (a
      law the pack does not have: repealed, not yet in force, or mistyped),
      ``regulation_unverified`` (a regulation given by id, not checked against a pack),
      ``ambiguous_name``, or ``unparsed``.

    ``names`` is ``citation.law_names`` of the laws a name may give, and ``regulations`` is
    ``citation.regulation_names``; by default the current ones in the pinned packs.
    """
    laws = current_laws() if laws is None else laws
    parsed = parse_document_ref(ref)
    if parsed is None:
        first = next(iter(_read_text(ref, laws, _lookup(names, regulations))[0]), None)
        if first is None or unread_words(ref[:first["start"]]):
            return {**_empty(ref), "unread": [] if "://" in ref else unread_words(ref)}
        number, raw = section_number(ref[first["at"]:])
        return {**first["result"], "input": ref, "section_raw": raw, "unread": [*first["result"]["unread"], *unread_words(ref[first["end"]:])]}
    result = _document(_empty(ref), parsed["kind"], parsed["lov_id"], parsed["form"], laws)
    rest = parsed["rest"] or ""
    read = _places_after(rest, lambda words: _own_title(parsed, words, _lookup(names, regulations)))
    _place(result, read["places"], read["range"], rest)
    if parsed["form"] in ("dokid", "citation"):
        result["unread"] = read["unread"]
    return result


def resolve_legal_refs(text: str, laws: Mapping[str, str | None] | None = None, names: Names | None = None,
                       regulations: Names | None = None) -> dict[str, Any]:
    """Every document ``text`` names with a place: ``{"input", "refs", "unread"}``.

    ``refs`` holds one result per document, in order, with the fields of ``resolve_legal_ref`` and ``input`` the words it
    was read from. ``unread`` holds all the other words, so a place without a name the packs have, a circular, or a law
    named without a place is there and never dropped. A name inside the text is read only where it stands by itself
    (``citation.name_before``).
    """
    laws = current_laws() if laws is None else laws
    parsed = parse_document_ref(text)
    if parsed and parsed["form"] not in ("dokid", "citation"):
        return {"input": text, "refs": [resolve_legal_ref(text, laws, names, regulations)], "unread": []}
    found, unread = _read_text(text, laws, _lookup(names, regulations))
    return {"input": text, "refs": [f["result"] for f in found], "unread": unread}


def _document(result: dict[str, Any], kind: str | None, lov_id: str, form: str, laws: Mapping[str, str | None]) -> dict[str, Any]:
    """The fields that say which document it is."""
    if kind is None and lov_id in laws:
        kind = "lov"
    result.update(form=form, kind=kind, lov_id=lov_id)
    if kind == "lov":
        stated = laws.get(lov_id)
        result.update(law_graph_id=law_graph_id(lov_id, kind), in_current_laws=lov_id in laws, eli=stated or canonical_eli(lov_id, "lov"),
                      eli_source="pack" if stated else "rule", status="resolved" if lov_id in laws else "not_in_current_laws", granularity="law")
    elif kind == "forskrift":
        # A name is looked up in the pinned pack of regulations; an id is not.
        result.update(law_graph_id=law_graph_id(lov_id, kind), eli=canonical_eli(lov_id, "forskrift"), eli_source="rule",
                      status="resolved" if form == "name" else "regulation_unverified", granularity="regulation")
    else:
        # A bare date-number that is not a current law: it may be a repealed law or
        # a regulation. The id is kept; the kind, node id and ELI are left unknown.
        result["status"] = "not_in_current_laws"
    return result


def _place(result: dict[str, Any], places: list[dict[str, Any]], ranges: list[list[str]], text: str) -> None:
    """The fields that say which places in the document; ``text`` is what follows its name."""
    sections = section_numbers(places)
    result.update(places=places, sections=sections, section_range=ranges, section_number=sections[0] if sections else None,
                  section_raw=section_number(text)[1])
    if sections:
        result["granularity"] = "section"


def _own_title(parsed: Mapping[str, Any], words: str, lookup) -> bool:
    """``words`` are the document's own title or name: "om barnehager (barnehageloven)" after "lov 17. juni 2005 nr. 64"."""
    named = lookup(name_key(f"{parsed['kind']} {words}")) + lookup(name_key(words.strip().strip("()")))
    return (parsed["kind"], parsed["lov_id"]) in named


def _places_after(rest: str, own_title: Callable[[str], bool]) -> dict[str, Any]:
    """The places after a document given by id or date. The first group of them, and the first § when that group has none."""
    places, ranges, unread, at, scan = [], [], [], 0, 0
    while mark := MARK.search(rest, scan):
        scan = mark.end()
        if (places and not mark["sign"]) or not (read := read_places(rest, mark.start(), first_section=section_at)):
            continue
        places, ranges = places + read["places"], ranges + read["range"]
        words = unread_words(rest[at:mark.start()])
        unread += [*(words if not words or at or not own_title(words[0]) else []), *read["unread"]]
        at = scan = read["end"]
        if section_numbers(places):
            break
    return {"places": places, "range": ranges, "unread": [*unread, *unread_words(rest[at:])]}


_BY_ID = re.compile(r"(?:(?<!\S)(?:LOV|FOR)-\d{4}-\d{2}-\d{2}(?:-\d+)?|\b(?:lov|forskrift)\s+(?:av\s+)?\d{1,2}\.?\s+[a-zæøå]+\s+\d{4}(?:\s+nr\.?\s*\d+)?)",
                    re.IGNORECASE)


def _by_id(lead: str, lookup) -> tuple[int, int, dict[str, Any]] | None:
    """A document id or dated citation that runs up to the place, or is followed only by its own title or name."""
    found = list(_BY_ID.finditer(lead))
    parsed = parse_document_ref(found[-1][0]) if found else None
    if parsed is None:
        return None
    start, end = found[-1].span()
    if after := lead[end:].strip(" \t\r\n,"):
        if not _own_title(parsed, after, lookup):
            return None
        end = len(lead)
    return start, end, parsed


def _next_place(text: str, at: int) -> re.Match[str] | None:
    """The next mark (§, "kapittel", "punkt") or section without a §, whichever stands first."""
    return min((m for m in (MARK.search(text, at), BARE.search(text, at)) if m), key=lambda m: m.start(), default=None)


def _read_text(text: str, laws: Mapping[str, str | None], lookup) -> tuple[list[dict[str, Any]], list[str]]:
    """Every document in ``text`` that is followed by a place, with where it ``start``s, where its places are ``at`` and
    ``end``, and the words in none of them."""
    found: list[dict[str, Any]] = []
    unread: list[str] = []
    done = scan = left = 0       # read up to ``done``; ``left`` is where the words not read begin
    while mark := _next_place(text, scan):
        bare = mark.re is BARE
        read = read_places(text, mark.start(), first_section=section_at)
        if read is None:
            scan = mark.end()
            continue
        lead = text[done:mark.start()]
        by_id = None if bare else _by_id(lead, lookup)
        named = None if by_id else name_before(lead, lookup)
        if bare and (not named or lead[named[1]:].strip()):
            scan = mark.end()    # a number with no § is a section only right after a document's name
            continue
        scan, before = read["end"], done
        done = read["end"]
        if not by_id and not named:
            continue             # a place with no document the packs have: its words stay among those not read
        start, end = (before + n for n in (by_id or named)[:2])
        result = _empty(text[start:read["end"]])
        if by_id:
            _document(result, by_id[2]["kind"], by_id[2]["lov_id"], by_id[2]["form"], laws)
        elif len(named[2]) == 1:
            _document(result, *named[2][0], "name", laws)
        else:
            result.update(form="name", status="ambiguous_name", candidates=sorted(d for _, d in named[2]),
                          granularity="law" if named[2][0][0] == "lov" else "regulation")
        _place(result, read["places"], read["range"], text[mark.start():read["end"]])
        result["unread"] = [*unread_words(text[end:mark.start()]), *read["unread"]]
        unread += [*unread_words(text[left:start]), *result["unread"]]
        found.append({"start": start, "at": mark.start(), "end": read["end"], "result": result})
        left = read["end"]
    return found, [*unread, *unread_words(text[left:])]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    for ref in args:
        print(json.dumps(resolve_legal_ref(ref), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
