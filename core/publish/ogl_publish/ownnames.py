"""The short names a document explains itself, each with the act it means (issue #152).

Rundskriv say "rettighetsforskriften" and "fosterhjemsforskriften", names no title in Lovdata's packs has. A document
often explains such a name where it first uses it: by a link to the act at Lovdata, or in brackets after the act's title.
The connector gives those places as they stand; here each is set to the act of the build. A name that is explained as two
acts, or as one the build does not have, is left out.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

from .modeltext import Sources

_ACT = re.compile(r"lovdata\.no/.*?(?P<kind>lov|forskrift)/(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<number>\d+))?(?![\d-])", re.IGNORECASE)
_DATE_AFTER_TITLE = re.compile(r"\s*,?\s*(?:av\s+)?\d{1,2}\.?\s+[a-zæøå]+\s+\d{4}(?:\s+nr\.?\s*\d+)?$", re.IGNORECASE)


def _act(place: Mapping[str, str], sources: Sources) -> str | None:
    if "href" in place:
        if not (m := _ACT.search(place["href"])):
            return None
        key = f"{'law' if m['kind'].lower() == 'lov' else 'forskrift'}:{m['date']}-{m['number'] or 0}"
        return key if key in sources.documents else None
    before = _DATE_AFTER_TITLE.sub("", place["before"])
    found = sources._ending_at(before, len(before))
    return found[2][0] if found and len(found[2]) == 1 else None


def own_names(places: Iterable[Mapping[str, str]], sources: Sources) -> dict[str, str]:
    """``{"name": …, "href": …}`` or ``{"name": …, "before": the words before the bracket}`` for each place, as name -> act."""
    acts: dict[str, set[str | None]] = {}
    for place in places:
        acts.setdefault(place["name"], set()).add(_act(place, sources))
    return {name: act for name, to in acts.items() if len(to) == 1 and (act := next(iter(to))) is not None}
