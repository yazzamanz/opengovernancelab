"""``krav.json``: what the state asks of a kommune, for the surface «Krav fra staten» (issue #1356).

Four lists that the build has already, put side by side as short rows. None is added to another: one duty can stand in a law, be repeated in a circular and be asked about in a report.

- ``d``: what acts of 2024 to 2026 added to, sharpened, eased or took away, with what the state said about the money (``data/state_demands.json``).
- ``p``: today's sections with a possible duty for the kommune, from both lists of them. Those that are only for the fylkeskommune are left out.
- ``c``: what circulars and guides ask, and whether the law says the same. ``cs`` has the circulars, and ``cm`` the models that read them and the last day one did.
- ``r``: the reports the kommune has to send in, by the state's own register.
- ``n``: what is proposed or adopted and not in force, with how far it had come, and ``v``: what can be answered, by area (issue #1270). Null in a build without them.

``g`` is the ministry's table of what the general grant gets more and less of. Each row is [words, amount for the kommuner, tie]: the tie is what a model tied the row to (issue #1269),
[kind, number of the law, its name, section, its place in the law, act, why], or null where the build has no ties.
"""

from __future__ import annotations

from typing import Any

from .common import Files, Source, tail

FILE = "krav.json"
CUT = 260   # letters of a duty's own words; the whole text is one press away
STANDS = {"law": 0, "elsewhere": 0, "sharper": 1, "circular": 2, "models_differ": 3}
ONLY_FYLKE = "fylkeskommune"


def _cut(words: str) -> str:
    words = " ".join(words.split())
    return words if len(words) <= CUT else words[: CUT - 1].rsplit(" ", 1)[0] + " …"


def _duties(source: Source) -> list[list[Any]]:
    """[number of the law or regulation, section, its place in the document, words, 1 when AI found it, 1 when the section does not say that the kommune is meant]"""
    rows = []
    for name in ("duties.json", "more_duties.json"):
        if not source.has(name):
            continue
        for r in source.read(name):
            at = source.number.get(r["document_id"])
            if at is None or r["levels"] == ONLY_FYLKE:
                continue
            words = r.get("quote") or next((s["sentence"] for s in r["statements"] if s.get("sentence")), "")
            rows.append([at, r["section_number"], tail(r["section_id"]), _cut(words), int(bool(r.get("generated_by"))), int(not r["levels"])])
    return sorted(rows, key=lambda r: (r[0], r[2] or "", r[3]))


def _circulars(source: Source) -> tuple[list[list[Any]], list[list[Any]], list[Any] | None]:
    """The circulars [title, issuer, edition, address], and what each asks [circular, number of the law, section, what, words, strength, where it stands, how it differs, address]. The page of each law has those about it, so an id comes once.
    Last the two models that read them, and the last day one did."""
    circulars: dict[str, Any] = {}
    rows: dict[str, list[Any]] = {}
    models: set[str] = set()
    days: set[str] = set()
    for _, page in source.each("legal_sources"):
        found = page.get("circular_requirements")
        if not found:
            continue
        circulars.update(found["circulars"])
        models.update(" ".join((c[by]["model"], c[by]["version"])) for c in found["circulars"].values() for by in ("generated_by", "checked_by"))
        for asked in found["sections"].values():
            for r in asked:
                days.update(d for d in (r["read_on"], (r["later_reading"] or {}).get("read_on")) if d)
                rows[r["id"]] = [r["circular_id"], source.number.get(r["section_document_id"]), r.get("law_section_number"), r["asks"], _cut(r["quote"]), r["strength"], STANDS[r["stands_in"]], r["difference"], r["read_from"]]
    order = {name: i for i, name in enumerate(sorted(circulars))}
    return ([[c["circular_title"], c["issuer"], c["edition"], c["publisher_url"]] for _, c in sorted(circulars.items())],
            [[order[r[0]], *r[1:]] for _, r in sorted(rows.items())], [" og ".join(sorted(models)), max(days)] if days else None)


def _reports(source: Source) -> list[list[Any]]:
    """[name, who asks, how often a year, minutes for one sent electronically, how many are sent in a year, how many legal bases the register names, what for, address, day it was approved,
    minutes for one done by hand]. The register gives 0 electronic minutes for a report that goes on paper alone; the page then takes the minutes by hand (issue #1556)."""
    rows = source.read("kor_duties.json") if source.has("kor_duties.json") else []
    return [[r["title"], r["owner_name"], r["times_per_year"], r["minutes_electronic"], r["submissions_per_year"], r["legal_bases"], r["purpose"], r["register_page"], r["approved_on"], r["minutes_paper"]]
            for r in rows]


def _tie(source: Source, tie: dict[str, Any] | None) -> list[Any] | None:
    if tie is None:
        return None
    return [tie["tie"], source.number.get(tie["document_id"]), tie["law"], tie["section_number"], tail(tie["section_id"]), tie["act_id"], tie["why_nb"]]


def write(files: Files, source: Source) -> None:
    """Without the list of changes there is no file, and the page has no such surface."""
    if not source.has("state_demands.json"):
        return
    changed = source.read("state_demands.json")
    circulars, asked, read = _circulars(source)
    grants = changed["grant_changes"] or []
    coming = changed.get("coming") or []
    at = {r["id"]: i for i, r in enumerate(coming)}
    files.write(FILE, {
        "d": [{"n": r["label_nb"], "a": [r["act_id"], r["act_title"], r["act_url"]], "l": source.number.get(r["document_id"]), "ln": r["law"], "s": r["section_number"], "p": tail(r["section_id"]), "w": int(r["words_stand"]),
               "e": r["effect"], "k": r["work"], "z": r["size"], "h": r["reach"], "f": [r["force"], r["force_from"]], "o": r["area"], "y": r["why_nb"], "q": r["quote"],
               "m": [r["money_says"], r["money_quote"], r["money_source"], r["money_url"]], "x": r["objection_nb"]} for r in changed["demands"]],
        "g": {"y": grants[0]["year"], "t": grants[0]["source_title"], "s": grants[0]["pages"], "u": grants[0]["url"], "r": [[r["words"], r["kommuner"], _tie(source, r.get("tie"))] for r in grants if r["kommuner"] is not None]} if grants else None,
        "p": _duties(source), "c": asked, "cs": circulars, "cm": read, "r": _reports(source),
        "n": [{"n": r["label_nb"], "o": r["area"], "b": int(r["falls_on"] == "both"), "e": r["effect"], "t": [r["stage"], r["stage_nb"]], "d": r["deadline"], "f": r["force_from"], "ln": r["law"], "y": r["today_nb"], "q": r["quote"],
               "u": [r["source_title"], r["url"]]} for r in coming] or None,
        "v": [[r["area"], r["title_nb"], r["for_nb"], r["against_nb"], [at[i] for i in r["rests_on"]]] for r in changed.get("coming_alternatives") or []] or None})
