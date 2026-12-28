"""Schools, barnehager, fire stations and public shelters, from the open files their owners keep at Geonorge."""

from __future__ import annotations

import re
from typing import Any

from .shape import word
from .web import SourceError, Web, blocks

AT = "https://nedlasting.geonorge.no/geonorge/{theme}/{name}/GML/{theme}_0000_Norge_25833_{name}_GML.zip"
LEAST = {"skole": 2800, "bhg": 4500, "brann": 550, "tilf": 400}
# A family barnehage is somebody's home, and the name of a small one can be a person's.
SOMEBODYS_NAME = re.compile(r"\bv/(?!.*kommune)|\bENK\b|familieb", re.I)
SORTS = {"OrdinærBarnehage": "Barnehage", "ÅpenBarnehage": "Åpen barnehage"}


def _each(web: Web, theme: str, name: str, feature: str) -> list[tuple[str, int, int]]:
    out = []
    for data in web.gml(AT.format(theme=theme, name=name)).values():
        for text in blocks(data, feature):
            if (at := re.search(r"<gml:pos>\s*([\d.\-]+)\s+([\d.\-]+)", text)) and word(text, "iDrift") != "false":
                out.append((text, round(float(at[1])), round(float(at[2]))))
    return out


def _number(text: str | None) -> int | None:
    return int(text) if text and text.isdigit() else None


def _school(text: str, x: int, y: int, upper: int) -> list[Any]:
    grades = "Videregående" if upper else f"{word(text, 'lavesteTrinn') or '?'}–{word(text, 'høyesteTrinn') or '?'}"
    return [word(text, "skolenavn"), x, y, word(text, "kommunenummer"), _number(word(text, "antallElever")), _number(word(text, "antallAnsatte")), grades, word(text, "eierforhold"), upper]


def _kindergarten(text: str, x: int, y: int) -> list[Any]:
    kind, name = word(text, "barnehagetype"), word(text, "barnehagenavn") or ""
    if kind == "Familiebarnehage" or SOMEBODYS_NAME.search(name):  # to the nearest 100 metres, with no name and no count
        return ["Familiebarnehage", round(x, -2), round(y, -2), word(text, "kommunenummer"), None, None, "Familiebarnehage", word(text, "eierforhold")]
    return [name, x, y, word(text, "kommunenummer"), _number(word(text, "antallBarn")), _number(word(text, "antallAnsatte")), SORTS.get(kind or "", "Barnehage"), word(text, "eierforhold")]


def layers(web: Web) -> dict[str, list[list[Any]]]:
    out = {
        "skole": [_school(*row, 0) for row in _each(web, "Befolkning", "Grunnskoler", "Grunnskole")] + [_school(*row, 1) for row in _each(web, "Befolkning", "Videregaendeskoler", "VideregåendeSkole")],
        "bhg": [_kindergarten(*row) for row in _each(web, "Befolkning", "Barnehager", "Barnehage")],
        "brann": [[word(t, "brannstasjon"), x, y, word(t, "brannvesen"), word(t, "stasjonstype")] for t, x, y in _each(web, "Samfunnssikkerhet", "Brannstasjoner", "Brannstasjon")],
        "tilf": [[word(t, "adresse") or "Tilfluktsrom", x, y, _number(word(t, "plasser"))] for t, x, y in _each(web, "Samfunnssikkerhet", "TilfluktsromOffentlige", "Tilfluktsrom")],
    }
    for name, least in LEAST.items():
        if len(out[name]) < least:
            raise SourceError(f"{name}: {len(out[name])} places came, and there should be {least} at least")
    return out
