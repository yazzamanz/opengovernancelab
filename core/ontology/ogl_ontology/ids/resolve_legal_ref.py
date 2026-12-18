"""Resolve a legal reference from any source to law-graph ids (issue #4).

    python -m ogl_ontology.ids "https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4"

Input is a Lovdata URL, an ELI, a Lovdata document id or a written citation.
Output says which document it names, the canonical ELI, the section number
when one is given, and how far the resolution got.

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

from .legal import canonical_eli, law_graph_id, parse_document_ref, section_number

STATUSES = ("resolved", "not_in_current_laws", "regulation_unverified", "unparsed")


@lru_cache(maxsize=1)
def current_laws() -> Mapping[str, str | None]:
    """``lov_id -> ELI`` as Lovdata states it, from the pinned "gjeldende lover" pack.

    The file ships with the public-service connector, which built it. It holds
    ids and ELIs only, no law text.
    """
    text = resources.files("public_services").joinpath("reference/no_current_laws.json").read_text("utf-8")
    return json.loads(text)["laws"]


def resolve_legal_ref(ref: str, laws: Mapping[str, str | None] | None = None) -> dict[str, Any]:
    """Resolve ``ref`` to ``{eli, lov_id, section_number, granularity, …}``.

    * ``kind``: ``lov`` or ``forskrift``. A bare date-number id is read as a
      law only when the current-laws pack has it.
    * ``eli``: the ELI Lovdata states for the law (``eli_source: "pack"``),
      otherwise the ELI computed by the checked padding rule
      (``eli_source: "rule"``).
    * ``granularity``: ``section``, ``law``, ``regulation`` or ``unparsed``.
      A reference with a bare ``§`` stays at document level; ``section_raw`` is
      then ``""``.
    * ``status``: ``resolved`` (a law in the pack), ``not_in_current_laws`` (a
      law the pack does not have: repealed, not yet in force, or mistyped),
      ``regulation_unverified`` (no regulation pack to check against), or
      ``unparsed``.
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
        "granularity": "unparsed",
        "status": "unparsed",
    }
    parsed = parse_document_ref(ref)
    if parsed is None:
        return result
    lov_id, kind = parsed["lov_id"], parsed["kind"]
    if kind is None:
        kind = "lov" if lov_id in laws else None
    result.update(form=parsed["form"], kind=kind, lov_id=lov_id)
    if kind:
        result["law_graph_id"] = law_graph_id(lov_id, kind)

    number, raw = section_number(parsed["rest"] or "")
    result.update(section_number=number, section_raw=raw)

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
