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

Nothing is guessed. A reference that names no document is ``unparsed``. A
section number is read from the reference; it is not looked up in the law
graph, so ``section_number`` says what the source wrote, not that the section
exists.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from functools import lru_cache
from importlib import resources
from typing import Any

from .citation import law_names, match_names, read_citation, read_sections
from .legal import canonical_eli, law_graph_id, parse_document_ref, section_number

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


def resolve_legal_ref(ref: str, laws: Mapping[str, str | None] | None = None,
                      names: list[tuple[str, tuple[set[str], set[str]]]] | None = None) -> dict[str, Any]:
    """Resolve ``ref`` to ``{eli, lov_id, section_number, granularity, …}``.

    * ``kind``: ``lov`` or ``forskrift``. A bare date-number id is read as a
      law only when the current-laws pack has it.
    * ``eli``: the ELI Lovdata states for the law (``eli_source: "pack"``),
      otherwise the ELI computed by the checked padding rule
      (``eli_source: "rule"``).
    * ``form``: which spelling matched; ``name`` for a citation by a law's name.
    * ``sections``: every section the reference names, in order. ``§§ 11-10 og
      11-11`` gives both; a range ``§§ 11-9 til 11-11`` gives every plain number
      from one end to the other (``section_range`` holds the ends), but not a
      lettered section between them such as 11-9a, which only the law's own list
      of sections could show. After a single ``§`` there is one number.
      ``section_number`` is the first of them.
    * ``candidates``: the laws a shared name fits, when the status is
      ``ambiguous_name``; ``lov_id`` is then None.
    * ``granularity``: ``section``, ``law``, ``regulation`` or ``unparsed``.
      A reference with a bare ``§`` stays at document level; ``section_raw`` is
      then ``""``.
    * ``status``: ``resolved`` (a law in the pack), ``not_in_current_laws`` (a
      law the pack does not have: repealed, not yet in force, or mistyped),
      ``regulation_unverified`` (no regulation pack to check against),
      ``ambiguous_name``, or ``unparsed``.

    ``names`` is ``citation.law_names`` of the laws a name may give; by default
    the current laws in the pinned pack.
    """
    laws = current_laws() if laws is None else laws
    result: dict[str, Any] = {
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
        "candidates": [],
        "granularity": "unparsed",
        "status": "unparsed",
    }
    parsed = parse_document_ref(ref)
    if parsed is None:
        return _by_name(ref, current_law_names() if names is None else names, laws, result)
    lov_id, kind = parsed["lov_id"], parsed["kind"]
    if kind is None:
        kind = "lov" if lov_id in laws else None
    result.update(form=parsed["form"], kind=kind, lov_id=lov_id)
    if kind:
        result["law_graph_id"] = law_graph_id(lov_id, kind)

    number, raw = section_number(parsed["rest"] or "")
    result.update(section_number=number, section_raw=raw, **_sections(number, parsed["rest"] or ""))

    if kind == "lov":
        in_pack = lov_id in laws
        stated = laws.get(lov_id)
        result["in_current_laws"] = in_pack
        result["eli"] = stated or canonical_eli(lov_id, "lov")
        result["eli_source"] = "pack" if stated else "rule"
        result["status"] = "resolved" if in_pack else "not_in_current_laws"
        result["granularity"] = "section" if number else "law"
    elif kind == "forskrift":
        result["eli"] = canonical_eli(lov_id, "forskrift")
        result["eli_source"] = "rule"
        result["status"] = "regulation_unverified"
        result["granularity"] = "section" if number else "regulation"
    else:
        # A bare date-number that is not a current law: it may be a repealed law or
        # a regulation. The id is kept; the kind, node id and ELI are left unknown.
        result["status"] = "not_in_current_laws"
        result["granularity"] = "section" if number else "unparsed"
    return result


def _sections(number: str | None, text: str) -> dict[str, list]:
    """``sections`` and ``section_range``: ``number`` first, then the rest of a list after §§ (``citation.read_sections``)."""
    if not number:
        return {"sections": [], "section_range": []}
    listed = read_sections(text)
    if not listed or "§§" not in text:
        return {"sections": [number], "section_range": []}
    return {"sections": list(dict.fromkeys([number, *listed["numbers"][1:]])), "section_range": listed["range"]}


def _by_name(ref: str, names: list, laws: Mapping[str, str | None], result: dict[str, Any]) -> dict[str, Any]:
    """A citation by a law's name and a section; ``unparsed`` when the name is no current law's."""
    read = read_citation(ref)
    matched = match_names(read["name"], names) if read else []
    if not matched:
        return result
    number, raw = section_number(ref[ref.index("§"):])
    result.update(form="name", section_number=number, section_raw=raw, **_sections(number, ref[ref.index("§"):]))
    if len(matched) > 1:
        result.update(status="ambiguous_name", candidates=sorted(matched), granularity="section" if number else "law")
        return result
    lov_id = matched[0]
    stated = laws.get(lov_id)
    result.update(kind="lov", lov_id=lov_id, law_graph_id=law_graph_id(lov_id, "lov"), in_current_laws=lov_id in laws,
                  eli=stated or canonical_eli(lov_id, "lov"), eli_source="pack" if stated else "rule",
                  status="resolved" if lov_id in laws else "not_in_current_laws", granularity="section" if number else "law")
    return result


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
