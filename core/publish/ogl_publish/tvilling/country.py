"""``landet.json``: how it goes with the country, for the surface «Landet» (the owner, 31 December 2026). The figures, the laws and AI's reading of them are those of ``perspectives``.
A build without them has no such file, and ``om.json`` says so."""

from __future__ import annotations

from .common import Files, Source, tail

FILE = "landet.json"


def write(files: Files, source: Source) -> bool:
    """``p``: the three ways to see the country. ``t``: the themes. ``f``: the figures, with each year as it is shown and the years SSB projects in ``ahead``.
    ``laws``: theme, the number of the law, the section's own id, its number and its words."""
    ways = source.pyramid.get("perspectives")
    if not ways:
        return False
    themes = [(p["id"], t) for p in ways["list"] for t in p["themes"]]
    place = {t["at"]: i for i, (_, t) in enumerate(themes)}
    files.write(FILE, {
        "p": [{"id": p["id"], "name": p["name"], "short": p["short"], "asks": p["asks"], "brief": p["brief"] and {k: p["brief"][k] for k in ("headline", "notice", "ways", "mark")}} for p in ways["list"]],
        "t": [{"p": owner, "name": t["name"], "gap": t["gap"]} for owner, t in themes],
        "f": [{"id": f["id"], "t": i, "name": f["title"], "unit": f["unit"], "d": f["decimals"], "note": f["note"], "y": f["years"], "ahead": f["projected"], "sum": int(f["summed"]), "table": f["table"], "url": f["url"]}
              for i, (_, t) in enumerate(themes) for f in t["figures"]],
        "laws": [[place[at], law, tail(section), number, words] for at, law, section, number, words in ways["ties"] if at in place],
    })
    return True
