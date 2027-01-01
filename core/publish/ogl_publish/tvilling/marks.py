"""Who wrote what AI wrote (AGENTS.md rule 4). The rows of ``data/`` carry their marks themselves; the short rows of /tvilling/ do not, so ``om.json`` says it for each part.

``PLACES`` has every place in ``data/`` where a row this package reads carries one of ``MARKS``, and where its words go in /tvilling/. ``Source`` notes every file that is read, ``om.json``
names them, and ``check_export`` looks for marks in all of them: it stops at a place that is not here, in a file that is here or in one that is not.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

from .common import Source, last_written, models_of

MARKS = ("generated_by", "review_status", "checked_by")
NOT_COPIED: tuple[str, ...] = ()
# In no file of /tvilling/. The page reads the row itself from ``data/`` for the file a reader takes to their own AI (``nedlasting.js``), and writes its mark beside its words.
WITH_ITS_MARK: tuple[str, ...] = ()
# (file or folder of data/, place in it): the parts of /tvilling/ its words go into. ``[]`` is a list, ``*`` a map by an id.
PLACES: dict[tuple[str, str], tuple[str, ...]] = {
    ("budget_ties.json", "[]"): ("budsjett.json g", "data.json pay"),
    ("build_basis.json", "/solutions[]"): ("win.json sys", "six.json sol"),
    ("build_basis.json", "/catalogues[]"): NOT_COPIED,
    ("build_basis.json", "/services[]"): ("win.json tj.bb",),  # which services have a basis to build from (issue #1421)
    ("build_basis.json", "/shared_parts[]"): NOT_COPIED,
    ("coming_changes.json", "/patterns[]"): NOT_COPIED,
    ("coming_changes.json", "/rows[]/text"): NOT_COPIED,
    ("doc/", "/section_comments/*[]"): WITH_ITS_MARK,
    # the first list of possible duties: a program's candidates, read by fixed word rules and not reviewed (steps/duties.py); krav.json p has them (issue #1359)
    ("duties.json", "[]"): ("krav.json p",),
    ("eu_changes.json", "/acts[]"): ("data.json eu",),
    ("eu_changes.json", "/acts[]/norwegian_title"): ("data.json eu",),  # the Norwegian working title, AI's (issue #1366)
    ("form_links.json", "[]/repeal"): ("win.json forms.law",),  # what an act says of a stated basis it repeals, found by a program (issue #1306)
    ("kommune/", "/brief"): NOT_COPIED,
    ("kommune/", "/outlook[]/ties[]"): ("km.json o",),
    ("kommune/", "/own_sources[]"): NOT_COPIED,
    ("kommune_local/", "/service_pages[]"): ("kom.json page", "kom-lenker.json"),
    ("kostra_functions.json", "/functions[]/service_types[]"): NOT_COPIED,
    ("lab_cases.json", "[]"): ("six.json lab",),
    ("lab_cases.json", "[]/laws[]"): ("six.json lab.laws",),
    ("legal_sources/", "/circular_requirements/circulars/*"): ("krav.json cs",),
    ("legal_sources/", "/circular_requirements/sections/*[]/later_reading"): WITH_ITS_MARK,
    ("legal_sources/", "/circular_requirements_by_section[]"): NOT_COPIED,
    ("legal_sources/", "/court_decisions/*[]"): NOT_COPIED,
    ("legal_sources/", "/preparatory_works/acts[]"): ("t-*.json p",),
    ("life_events.json", "[]"): ("liv.json e",),
    ("life_events.json", "[]/count"): ("liv.json e.n",),
    ("life_events.json", "[]/proposals[]"): ("liv.json e.p",),
    ("life_events.json", "[]/services[]"): ("liv.json e.s",),
    ("ministry/", "/brief"): ("six.json dept.h", "six.json dept.k"),
    # the second list of possible duties, most of it found by AI: its counts are in kom.json (issue #1264)
    ("more_duties.json", "[]"): ("kom.json duty", "kom.json dl", "krav.json p"),
    ("ministry/", "/issues[]"): NOT_COPIED,
    ("ministry/", "/issues[]/topics[]/points[]/facts[]/retold"): NOT_COPIED,
    ("ministry/", "/services[]/more_by"): NOT_COPIED,
    ("ministry/", "/services[]/services[]"): NOT_COPIED,
    ("ministry/", "/work[]"): NOT_COPIED,
    ("ministry/", "/quality/ties[]"): NOT_COPIED,  # which measure of the quality of life lies near a ministry, AI's proposal (issue #1276)
    ("pending_bills.json", "/bills[]"): ("six.json bills", "win.json bills", "data.json bills"),
    ("pending_bills.json", "/bills[]/service_words[]"): ("win.json bills",),
    ("pyramid.json", "/budget/income[]/note"): NOT_COPIED,
    ("pyramid.json", "/budget/receivers[]"): NOT_COPIED,
    ("pyramid.json", "/budget/receivers_by"): NOT_COPIED,
    ("pyramid.json", "/groups"): NOT_COPIED,
    ("pyramid.json", "/nodes[]"): ("data.json docs",),
    ("pyramid.json", "/perspectives"): ("landet.json laws",),  # which laws carry a theme
    ("pyramid.json", "/perspectives/list[]/brief"): ("landet.json p.brief",),
    ("rule_faults.json", "[]"): ("six.json feil", "win.json feil"),
    ("rule_faults.json", "[]/harm"): ("win.json feil",),
    ("section_services.json", "/services/*"): ("kom.json cost",),
    ("section_services.json", "/services/*/counts[]"): NOT_COPIED,
    ("section_services.json", "/ties[]"): NOT_COPIED,
    ("service_appeals.json", "/*/rules[]"): ("win.json tj.app", "win.json tj.ro.k", "six.json ro"),
    ("service_pages/", "[]"): ("win.json tj.pg",),
    ("service_prototypes.json", "[]"): ("win.json demo", "six.json sol", "demo-*.json"),
    ("service_types.json", "[]"): ("data.json services", "win.json tj"),
    ("service_types.json", "[]/description"): ("win.json tj.txt",),
    ("service_types.json", "[]/description/below"): NOT_COPIED,
    ("service_types.json", "[]/grouping"): ("data.json services",),
    ("service_types.json", "[]/kommune_sites"): NOT_COPIED,
    ("service_types.json", "[]/legal_basis[]"): ("win.json tj.law",),
    ("service_types.json", "[]/reasoning"): NOT_COPIED,
    ("service_types.json", "[]/sources[]"): ("win.json tj.src",),
    ("service_types.json", "[]/state"): ("win.json tj.st", "win.json tj.ro.u"),
    ("simplification.json", "/findings[]"): ("forenkling.json rows",),
    ("simplification.json", "/proposals[]"): ("forenkling.json proposals",),
    ("simplification.json", "/signs[]"): ("forenkling.json signs",),
    ("simulator.json", "/assumptions[]"): ("six.json sim.assumptions",),
    ("simulator.json", "/events[]"): ("six.json sim.events",),
    ("simulator.json", "/floor[]"): NOT_COPIED,
    ("simulator.json", "/plans[]"): ("six.json sim.plans",),
    ("state_demands.json", "/coming[]"): ("krav.json n",),
    ("state_demands.json", "/coming_alternatives[]"): ("krav.json v",),
    ("state_demands.json", "/demands[]"): ("krav.json d",),
    ("state_demands.json", "/grant_changes[]/tie"): ("krav.json g.r",),   # what a model tied each change in the general grant to (issue #1269)
    ("state_budget.json", "/income[]/note"): ("data.json money.in",),  # why a group of income moves, AI's words (issue #1309)
    ("state_budget.json", "/receivers[]"): ("data.json money.out",),
    ("state_budget.json", "/receivers_by"): ("data.json money.aout",),
    ("state_budget.json", "/spending_lines[]/receiver_by"): ("budsjett.json g",),
    ("topics.json", "/topics[]/ahead[]"): ("km.json t.ah",),   # which changes on their way stand under a topic; the words are the publisher's (issue #636)
    ("topics.json", "/topics[]/decides"): ("km.json t.dec",),
    ("topics.json", "/topics[]/figures[]/ask/high"): ("km.json f.h",),
    ("topics.json", "/topics[]/figures[]/ask/low"): ("km.json f.l",),
    ("topics.json", "/topics[]/grants[]"): ("km.json t.gr",),   # which schemes stand under a topic; the words are the publisher's (issue #636)
    ("topics.json", "/topics[]/ways[]"): ("km.json t.ways",),
    ("twin_time.json", "/budgets/receivers_by"): ("data.json money.aout",),
}
# What this package itself reads out of the words of the sources, with word lists that AI wrote.
READ_HERE = ("win.json sup", "win.json tj.ro.t", "win.json tj.ro.kn", "six.json ro", "org.json d", "org.json s", "org.json a", "data.json geo.named")
PROGRAM = {"model": "program", "version": "ogl_publish"}
_NAME = re.compile(r"[a-z][a-z_]*")


def marked(value: Any, place: str = "") -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Every row in a file of ``data/`` that says who wrote it or that nobody has reviewed it, with its place."""
    if isinstance(value, Mapping):
        if any(value.get(mark) for mark in MARKS):
            yield place, value
        for key, inner in value.items():
            if key not in MARKS:
                yield from marked(inner, f"{place}/{key if _NAME.fullmatch(key) else '*'}")
    elif isinstance(value, list):
        for inner in value:
            yield from marked(inner, f"{place}[]")


def _files(data: Path, names: Iterable[str] = ()) -> Iterator[tuple[str, str]]:
    """The files that ``PLACES`` or ``names`` names and are there: the name of the file or its folder, and the file."""
    for name in dict.fromkeys([*(name for name, _ in PLACES), *names]):
        paths = sorted((data / name).glob("*.json")) if name.endswith("/") else [data / name]
        yield from ((name, path.relative_to(data).as_posix()) for path in paths if path.is_file())


def _from(name: str, place: str) -> str:
    return f"data/{name}*.json{place}" if name.endswith("/") else f"data/{name}{place}"


def of(source: Source) -> list[dict[str, Any]]:
    """``ai`` in ``om.json``: for each part of /tvilling/ and each place its words come from, who wrote them, and when last."""
    rows: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for name, file in _files(source.data):
        if not any(parts for (named, _), parts in PLACES.items() if named == name):
            continue
        for place, row in marked(json.loads((source.data / file).read_text("utf-8"))):  # not through ``source.read``: this is no reading of what the page shows
            if PLACES.get((name, place)):
                own = {key: value for key, value in row.items() if key in ("generated_by", "checked_by", "written_on", "drafted", "edited_on")}
                rows.setdefault((name, place), []).append(own)
    out = []
    for (name, place), found in rows.items():
        for part in PLACES[name, place]:
            file, _, within = part.partition(" ")
            out.append({"file": file, "part": within or None, "from": _from(name, place), "generated_by": models_of(found) or [PROGRAM], "written_on": last_written(found), "review_status": "unreviewed"})
    for part in READ_HERE:
        file, _, within = part.partition(" ")
        out.append({"file": file, "part": within, "from": "data/", "generated_by": [{**PROGRAM, "version": "ogl_publish.tvilling"}], "written_on": None, "review_status": "unreviewed"})
    return sorted(out, key=lambda row: (row["file"], row["part"] or "", row["from"]))


def faults(data: Path, read: Mapping[str, Any]) -> list[str]:
    """Marked rows whose place nobody has thought of, and parts ``om.json`` does not name. ``read`` is ``om.json``."""
    if "read" not in read:
        return ["tvilling/om.json does not say which files of data/ were read, so nobody can look for marks in them"]
    said = {(row["from"], row["file"], row["part"]) for row in read["ai"] if row["generated_by"] and row["review_status"] == "unreviewed"}
    out: dict[str, None] = {f"tvilling/om.json does not say who wrote {part}, which tvilling reads out of the sources": None for part in READ_HERE if ("data/", *part.split(" ", 1)) not in said}
    for name, file in _files(data, read["read"]):
        for place, _ in marked(json.loads((data / file).read_text("utf-8"))):
            if (name, place) not in PLACES:
                out[f"{_from(name, place)} is marked as written by AI or not reviewed, and tvilling/marks.py does not say where it goes"] = None
                continue
            for part in PLACES[name, place]:
                where, _, within = part.partition(" ")
                if (_from(name, place), where, within or None) not in said:
                    out[f"tvilling/om.json does not say who wrote {part}, which is from {_from(name, place)}"] = None
    return list(out)
