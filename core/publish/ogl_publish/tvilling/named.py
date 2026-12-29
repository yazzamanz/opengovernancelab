"""Whether a layer of the map names somebody (AGENTS.md rule 3). The program that makes the pack leaves such names out, and the privacy check reads the finished layers with the same rule."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

from law_graph_agent.private_persons import NAME_LEFT_OUT

from ..people import without_people

KINDERGARTEN = re.compile(r"\b[\w-]*(?:barneha[gv]e|barnepark|barnestue|barnehus|\bbhg)\w*", re.I)
_STREET = r"(?:gate|gata|gaten|veg|vegen|vei|veien|plass|plassen|allé|torg|torget|torv)"  # not "bakken" or "stien", which end surnames too
# A street called after somebody has a word for a street right after the name: "Ole Bulls gate 25". A house number alone says nothing: "Kari Hansen 12" is where she lives.
A_STREET = re.compile(rf"\s+(?:{_STREET}|gt|vn)\b", re.I)
# Two words with a capital can be a name that ``without_people`` does not know, unless one of them is, or ends in, a word for a street.
TWO_WORDS = re.compile(rf"\b(?!\w*{_STREET}\b)[A-ZÆØÅ][a-zæøå-]+ (?!\w*(?i:{_STREET})\b)[A-ZÆØÅ][a-zæøå-]+\b(?! (?i:{_STREET}|gt|vn)\b)(?=[ ,/]*(?:\d|$|/))")
SHELTER = "Tilfluktsrom"
# The layers whose first column is the official name of a school, a power station, a fishing place or a deposit of minerals. Some are called after a person of history, and the lists say nothing of anybody else.
OFFICIAL_NAMES = ("tvilling/lag-skole.json", "tvilling/lag-hydro.json", "tvilling/lag-fish.json", "tvilling/lag-spawn.json", "tvilling/lag-dep.json")


def names_an_owner(name: str) -> bool:
    """The register writes a sole owner's name after the barnehage's. "Ole Brumm barnehage" is called after somebody and says nothing of who owns it."""
    out = without_people(name) or ""
    return NAME_LEFT_OUT in out and out != name and not KINDERGARTEN.search(out[out.rfind(NAME_LEFT_OUT) + len(NAME_LEFT_OUT):])


def address(text: str) -> str:
    """The address of a shelter, or only that it is one when somebody's name can stand in it. A street that is called after somebody keeps its name."""
    parts = (without_people(text) or "").split(NAME_LEFT_OUT)
    return text if all(A_STREET.match(after) for after in parts[1:]) and not TWO_WORDS.search(text) else SHELTER


def _words(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for inner in value.values() if isinstance(value, dict) else value:
            yield from _words(inner)


def names_somebody(file: str, layer: Any) -> bool:
    """``file`` is the layer's name in the export. Where the first column may hold a name, by a rule of its own, every other column is read like the rest."""
    first = {"tvilling/lag-bhg.json": lambda row: row[7] != "Offentlig" and names_an_owner(row[0]), "tvilling/lag-tilf.json": lambda row: address(row[0]) != row[0],
             **dict.fromkeys(OFFICIAL_NAMES, lambda row: False)}.get(file)
    if first:
        return any(first(row) or any(without_people(text) != text for text in _words(row[1:])) for row in layer)
    return any(without_people(text) != text for text in _words(layer))
