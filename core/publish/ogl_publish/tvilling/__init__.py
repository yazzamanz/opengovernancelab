"""The new surfaces of the portal, "Tvillingen", served at ``/tvilling/`` (issue #1153).

``write`` runs last in ``ogl_publish export``. It reads the ``data/`` folder that the export has just written, never a source, and writes a folder of its own beside it:
the page, joined from ``site/tvilling/src/``, and the JSON files it asks for. The front page and every other file stay as they are.

What the build does not have comes from a pack (``pack.py``). Without it the page is published all the same, and ``om.json`` names what is missing.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ..portal import served
from . import bodies, kommuner, lists, maps, money, rules, texts, topics
from .common import Files, Source, TvillingError, last_written, models_of
from .pack import Pack

__all__ = ["FOLDER", "TvillingError", "write"]
FOLDER = "tvilling"
# Files of data/ whose rows AI wrote or tied, the file of /tvilling/ and the part of it they go into. The marks of the rows are said once for each in om.json (AGENTS.md rule 4).
BY_AI = (("rule_faults.json", "six.json", "feil"), ("lab_cases.json", "six.json", "lab"), ("simulator.json", "six.json", "sim"), ("service_types.json", "data.json", "services"),
         ("service_appeals.json", "win.json", "tj.app"), ("build_basis.json", "win.json", "sys"), ("service_prototypes.json", "win.json", "demo"), ("budget_ties.json", "budsjett.json", "g"),
         ("budget_ties.json", "data.json", "pay"), ("topics.json", "km.json", "t"), ("state_budget.json", "data.json", "money.out"))
# Read out of the words of the sources by a program with word lists that AI wrote.
BY_PROGRAM = (("win.json", "sup"), ("win.json", "tj.ro"), ("six.json", "ro"), ("org.json", "d"), ("org.json", "s"), ("org.json", "a"))


# Without one of these the page has nothing to stand on. A small build made for a test has not got them, and gets no /tvilling/.
NEEDED = ("budget_ties.json", "build_basis.json", "coming_changes.json", "coming_words.json", "documents.json", "eu_acts.json", "form_links.json", "forms.json", "kommune_spending.json",
          "kostra_functions.json", "lab_cases.json", "law_stack.json", "ministries.json", "pyramid.json", "rule_faults.json", "section_services.json", "service_appeals.json",
          "service_prototypes.json", "service_types.json", "service_use.json", "simulator.json", "state_budget.json", "topics.json", "twin_time.json")


def _marks(source: Source, pack: Pack) -> list[dict[str, Any]]:
    out = []
    for origin, file, part in BY_AI:
        rows = source.read(origin)
        out.append({"file": file, "part": part, "from": f"data/{origin}", "generated_by": models_of(rows), "written_on": last_written(rows), "review_status": "unreviewed"})
    briefs = [m["brief"] for _, m in source.each("ministry") if m.get("brief")]
    out.append({"file": "six.json", "part": "dept.h, dept.k", "from": "data/ministry/", "generated_by": models_of(briefs), "written_on": last_written(briefs), "review_status": "unreviewed"})
    out += [{"file": file, "part": part, "from": "data/doc/", "generated_by": [{"model": "program", "version": "ogl_publish.tvilling"}], "written_on": None, "review_status": "unreviewed"} for file, part in BY_PROGRAM]
    return out + pack.ai


def write(out: Path, site: Path, portal_site: Path, pack_folder: Path | None = None) -> dict[str, Any]:
    """``out`` is the exported folder, ``site`` is ``site/tvilling`` and ``portal_site`` is ``site/portal``, for the demos. Returns what the export reports.

    A build without one of ``NEEDED`` gets no page, and the report says which file it lacks; ``check_export`` stops a real build that has none."""
    if (out / FOLDER).exists():
        shutil.rmtree(out / FOLDER)
    source = Source(out)
    if absent := [name for name in NEEDED if not source.has(name)]:
        return {"left_out": absent}
    files, pack = Files(out / FOLDER), Pack(pack_folder)
    documents = texts.read_documents(source)
    shard = texts.write_texts(files, documents)
    drawn, drawn_of = texts.write_form_pictures(files, source)
    texts.write_demos(files, portal_site, source.read("service_prototypes.json"))
    laws = {s["id"]: list(dict.fromkeys(texts.key(b["document_id"]) for b in s["legal_basis"] if b.get("document_id"))) for s in source.service_types}
    roles = bodies.service_roles(source, documents, laws)
    solutions = lists.write_win(files, source, documents, roles, shard, drawn, drawn_of, pack.parts)
    lists.write_six(files, source, roles, solutions)
    files.write("org.json", bodies.org(source, documents, roles, pack.parts.get("kostra_groups") or {}))

    every = kommuner.Kommuner(source)
    bydeler = pack.parts.get("bydeler") or {}
    files.write("data.json", {**rules.parts(source, documents), "money": money.flows(source), **money.ministries(source), "pay": money.paid_by_law(source),
                              "kom": kommuner.kom(every, pack.parts), "geo": kommuner.geo(every, documents, pack.parts), "occ": [], "spend": {}, "groups": {}})
    money.write_lines(files, source)
    kommuner.write_regulations(files, every)
    folk = kommuner.folk(source, pack.parts)
    if folk:
        files.write("lag-folk.json", folk)
    topics.write_table(files, every, folk)
    topics.write_work_surface(files, every)
    missing = pack.missing()
    if not maps.write_map(files, source, bydeler.get("shapes", {})):
        missing.append({"file": "map.json", "what": "Kartet: grensene til kommunene", "source": "Kartverket"})
    if not source.has("farekart.json"):
        missing.append({"file": "../data/farekart/*.json", "what": "Farekartet: flom, skred, kvikkleire og stormflo", "source": "NVE og Kartverket"})
    pack.copy(files, source)
    files.write("om.json", {"law_read_to": source.last_day.isoformat(), "outside_read_on": pack.read_on, "missing": missing, "sources": pack.sources, "ai": _marks(source, pack)})

    page, later = served(site)
    files.put("index.html", page.encode("utf-8"))
    if later:
        raise TvillingError("site/tvilling names parts that come later, and /tvilling/ has no place for them yet")
    return {"files": len(files.written), "bytes": sum(files.written.values()), "largest": max(files.written.items(), key=lambda item: item[1]), "missing": len(missing)}
