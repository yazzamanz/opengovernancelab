"""The new surfaces of the portal, "Tvillingen", served at ``/tvilling/`` (issue #1153).

``write`` runs last in ``ogl_publish export``. It reads the ``data/`` folder that the export has just written, never a source, and writes a folder of its own beside it:
the page, joined from ``site/tvilling/src/``, and the JSON files it asks for. The front page and every other file stay as they are.

What the build does not have comes from a pack (``pack.py``). Without it the page is published all the same, and ``om.json`` names what is missing.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from .. import english
from ..address import NAME
from ..portal import served, split
from . import bodies, country, demands, kommuner, lifeevents, lists, maps, marks, money, occupations, rules, simpler, texts, topics
from .common import Files, Source, TvillingError
from .pack import Pack

__all__ = ["FOLDER", "TvillingError", "has_page", "lead_front_here", "write"]
FOLDER = "tvilling"
# The front page is the one at /tvilling/. Only the browser knows what stands after #, so the portal's own page looks: with nothing there it goes on, and with an
# address there it stays, so that every link anyone has kept still opens what it opened before. The folder is found once, before the page puts an address of its own
# in the bar. "Forside" in the menu takes away what stands after # without a new load, and leads there too.
TO_FRONT = """<script>
(() => { const front = new URL("tvilling/", location.href), go = () => { if (location.hash.length < 2) location.replace(front); }; go(); addEventListener("hashchange", go); })();
</script>
"""
HEAD = '<meta charset="utf-8">\n'
# Without one of these the page has nothing to stand on. A small build made for a test has not got them, and gets no /tvilling/.
NEEDED = ("budget_ties.json", "build_basis.json", "coming_changes.json", "coming_words.json", "documents.json", "eu_acts.json", "form_links.json", "forms.json", "kommune_spending.json",
          "kostra_functions.json", "lab_cases.json", "law_stack.json", "ministries.json", "pyramid.json", "rule_faults.json", "section_services.json", "service_appeals.json",
          "service_prototypes.json", "service_types.json", "service_use.json", "simulator.json", "state_budget.json", "topics.json", "twin_time.json")


# The inputs of the build behind what the page shows from each publisher. Lovdata's day is ``law_read_to``.
INPUTS = {
    "ssb": ("kostra_function_totals", "kommune_service_costs", "ssb_state_services"), "stortinget": ("storting_law_cases", "storting_audits", "storting_budget"), "dfo": ("state_budget",),
    "regjeringen": ("published_circulars",), "skjemaer": ("forms", "form_links"), "tjenester": ("catalogue_services", "regelide_kommune"),
}


def read_on(source: Source) -> dict[str, str]:
    """The day each publisher was read, the oldest where there are several inputs. A publisher with an input whose day the build does not know is left out: the page then says so.
    The day a register was last changed (``as_of``) is another day, and is not used."""
    days = source.days_read()
    return {name: min(days[i] for i in inputs) for name, inputs in INPUTS.items() if all(days.get(i) for i in inputs)}  # type: ignore[index]


def has_page(site: Path) -> bool:
    """Whether the page's source is there whole. Its parts come into the repository a few at a time, and ``page.html``, which names them all, comes last:
    until then nothing is written and nothing is served at ``/tvilling/``."""
    return (site / "src" / "page.html").is_file()


def lead_front_here(page: str) -> str:
    """The portal's page (``index.html``), leading on to ``/tvilling/``. Used when that page has been written, and only then."""
    if page.count(HEAD) != 1:
        raise TvillingError("index.html has no single place in its head for the way to the front page")
    return page.replace(HEAD, HEAD + TO_FRONT)


def write(out: Path, site: Path, portal_site: Path, pack_folder: Path | None = None, laws_in_english: dict[str, Any] | None = None) -> dict[str, Any]:
    """``out`` is the exported folder, ``site`` is ``site/tvilling`` and ``portal_site`` is ``site/portal``, for the demos. ``laws_in_english`` is what a build has of drafts of the laws (``english.write_laws``);
    without it the laws stand in Norwegian. Returns what the export reports.

    A build without one of ``NEEDED`` gets no page, and the report says which file it lacks; ``check_export`` stops a real build that has none."""
    if (out / FOLDER).exists():
        shutil.rmtree(out / FOLDER)
    source = Source(out)
    if absent := [name for name in NEEDED if not source.has(name)]:
        return {"left_out": absent}
    files, pack = Files(out / FOLDER), Pack(pack_folder)
    documents = texts.read_documents(source)
    shard = texts.write_texts(files, documents)
    in_english = english.write_laws(files.write, documents.texts, shard, laws_in_english) if english.has_words(site) else None
    drawn, drawn_of = texts.write_form_pictures(files, source)
    texts.write_demos(files, portal_site, source.read("service_prototypes.json"))
    laws = {s["id"]: list(dict.fromkeys(texts.key(b["document_id"]) for b in s["legal_basis"] if b.get("document_id"))) for s in source.service_types}
    roles = bodies.service_roles(source, documents, laws)
    solutions = lists.write_win(files, source, documents, roles, shard, drawn, drawn_of, pack.parts)
    lists.write_six(files, source, roles, solutions)
    files.write("org.json", bodies.org(source, documents, roles, pack.parts.get("kostra_groups") or {}))

    every = kommuner.Kommuner(source)
    bydeler = pack.parts.get("bydeler") or {}
    occ, groups = occupations.rows(pack.parts.get("occupations") or [])
    files.write("data.json", {**rules.parts(source, documents), "money": money.flows(source), **money.ministries(source), "pay": money.paid_by_law(source),
                              "kom": kommuner.kom(every, pack.parts), "geo": kommuner.geo(every, documents, pack.parts), "occ": occ, "spend": {}, "groups": groups,
                              "fdep": bodies.form_ministries(source)})
    money.write_lines(files, source)
    kommuner.write_regulations(files, every)
    folk = kommuner.folk(source, pack.parts)
    if folk:
        files.write("lag-folk.json", folk)
    topics.write_table(files, every, folk)
    topics.write_work_surface(files, every)
    lifeevents.write(files, source)
    demands.write(files, source)
    missing = pack.missing()
    if not simpler.write(files, source):
        missing.append({"file": simpler.FILE, "what": "Forenkling: hvor reglene kan bli enklere", "source": NAME, "why": None})
    if not country.write(files, source):
        missing.append({"file": country.FILE, "what": "Landet: hvordan det går med folk, penger, natur og tjenester, år for år", "source": "SSB", "why": None})
    if not maps.write_map(files, source, bydeler.get("shapes", {})):
        missing.append({"file": "map.json", "what": "Kartet: grensene til kommunene", "source": "Kartverket", "why": None})
    if not source.has("farekart.json"):
        missing.append({"file": "../data/farekart/*.json", "what": "Farekartet: flom, skred, kvikkleire og stormflo", "source": "NVE og Kartverket", "why": None})
    pack.copy(files, source, folk and folk["cuts"])
    files.write("om.json", {"law_read_to": source.last_day.isoformat(), "outside_read_on": pack.read_on, "outside_files": pack.file_days, "outside_editions": pack.editions, "read_on": read_on(source), "missing": missing, "sources": pack.sources, "ai": marks.of(source) + pack.ai + ([occupations.MARK] if occ else []), "read": sorted(source.seen)})

    from .. import plainpages  # here, since privacy.py reads a part of tvilling/, and plainpages reads what reads privacy.py

    page, later = served(site)
    files.put("index.html", plainpages.front_of_twin(page).encode("utf-8"))  # with the plain intro first (issue #1330)
    if english.has_words(site):  # the same page in English (issue #1285)
        page, more = split(site / "src", english.change(site))
        made = english.read(site)
        files.put("en.html", plainpages.front_of_twin(page, "en", (made["generated_by"], made.get("generated_on"))).encode("utf-8"))
        later = {**later, **more}
    for name, text in later.items():  # what the page fetches when it is opened (issue #1072)
        files.put(name, text.encode("utf-8"))
    return {"files": len(files.written), "bytes": sum(files.written.values()), "largest": max(files.written.items(), key=lambda item: item[1]), "missing": len(missing), **({"sections_in_english": in_english} if in_english else {})}
