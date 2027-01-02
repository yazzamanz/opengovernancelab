"""The figures SIM Norge starts from, as tables with a source behind each. What they are and how they are reckoned: ``ogl_publish.simulator``.

A figure SSB or the state budget no longer has leaves the simulator out and says so in the build's notes; it never stops the rest of the portal. A fault in this project's own
file or in how an assumption is marked does stop the build.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import mapfigures, simulator, statebudget
from ..build import Build
from ..modeltext import REVIEW_STATUS, mark, marking_faults
from ..rulefaults import place_key, stands_in
from ..tables import Column, Table
from .ministries import BUDGET, SSB
from .modeltext import INPUT as DRAFTS
from .modeltext import MARKS_HELD_BY, drafts_of, sources_of
from .pastyear import CONSTITUTION

INPUT = "simulator_figures"
FILE = Path(__file__).resolve().parents[2] / "sources" / "simulator_figures.json"
SOURCE = "public bodies' own pages, read by hand"
ATTRIBUTION = "Kilde: den som er nevnt ved hvert tall i SIM Norge."

SIMULATOR_FIGURE = Table(
    name=simulator.FIGURE, sources=(INPUT, SSB, BUDGET),
    description="A figure SIM Norge starts from, or one it is held against. Read from a source, or this project's arithmetic on figures that were. Never an assumption.",
    key=("key",),
    columns=(Column("key", nullable=False), Column("title", nullable=False, description="what a reader calls it"), Column("value", "real", description="null for a series"), Column("unit", nullable=False), Column("year", "integer", nullable=False),
             Column("kind", nullable=False, description="read, reckoned, or known: a figure the model is held against and not given"), Column("how", description="how it is reckoned; null for a figure as the source has it"),
             Column("publisher", nullable=False), Column("links", "json", nullable=False, description="words and url, one or more"), Column("note"), Column("series", "json", description="year and figure, where there are several"),
             Column("read_on", description="the day a person or a model read the page; null for SSB, whose day is the input's")))
SIMULATOR_PEOPLE = Table(
    name=simulator.PEOPLE, sources=(SSB,),
    description="The residents of each age in SSB's main projection and in the one with no migration, the share that lives to the next year, and the moves in and out.",
    key=("year", "age"),
    columns=(Column("year", "integer", nullable=False), Column("age", "integer", nullable=False, description="105 is 105 and older"), Column("residents", "integer", nullable=False), Column("without_moves", "integer", nullable=False),
             Column("lives_on", "real", description="null for the last year and the oldest"), Column("moves", "integer")))
SIMULATOR_EARLIER = Table(
    name=simulator.EARLIER_PEOPLE, sources=(SSB,), description="The registered residents by age in earlier years, for holding the model against what happened.", key=("year",),
    columns=(Column("year", "integer", nullable=False), Column("residents", "json", nullable=False, description="one number per age from 0 to 105 and older")))
SIMULATOR_FISH = Table(
    name=simulator.FISH, sources=(INPUT,),
    description="Cod and herring as the model needs them: shape by age fitted to the official stock and landings, and the real year classes the future is drawn from.",
    key=("stock",),
    columns=(Column("stock", nullable=False), Column("title", nullable=False), Column("publisher", nullable=False), Column("url", nullable=False), Column("read_on", nullable=False), Column("safe", "integer", nullable=False), Column("danger", "integer", nullable=False),
             Column("death", "real", nullable=False), *(Column(c, "json", nullable=False) for c in ("weight", "mature", "caught", "start", "young")), Column("usual", "integer", nullable=False), Column("landed_2025", "integer", nullable=False),
             Column("rule", "json", nullable=False, description="the pressure the agreed rule allows for the size of the stock, in numbers and words, with its source"), Column("quotas", "json", nullable=False), Column("young_next", "json", nullable=False), Column("error", "json", nullable=False, description="how far off the model is for 2009 to 2026 when fitted to the years before")))
EDITED_ON = Column("edited_on", description="null, or the day AI changed some of the text after it was written (YYYY-MM-DD); the mark says it too")
SIMULATOR_ASSUMPTION = Table(
    name=simulator.ASSUMPTION, sources=(DRAFTS,),
    description="What SIM Norge takes for granted where no source has a figure, written by a language model with its reason. Not reviewed by anyone.",
    key=("id",),
    columns=(Column("id", nullable=False), Column("title", nullable=False), Column("text", nullable=False, description="what is assumed and why"), Column("values", "json", nullable=False, description="key, value, what it is, and what it rests on: source (set after a page in links), reckoned (from figures in its links, with how, and low and high where the sources give a range), today (no change), choice (a rule of the game) or judgement (no source; how says the nearest thing found)"),
             Column("links", "json", nullable=False, description="what it rests on, where there is something"), Column("written_on", nullable=False), EDITED_ON, Column("generated_by", "json", nullable=False), Column("review_status", nullable=False), Column("mark", nullable=False)))
SIMULATOR_PLAN = Table(
    name=simulator.PLAN, sources=(DRAFTS,),
    description="A set of choices to try in SIM Norge, written by a language model or found by a search program it wrote. What follows from it is worked out by the model, not said here. Not reviewed by anyone.",
    key=("id",),
    columns=(Column("id", nullable=False), Column("about", nullable=False, description="player: a whole plan to play against. way: one way to answer a question"), Column("question", description="the question a way answers"),
             Column("title", nullable=False), Column("text", nullable=False, description="what it does, and for a way what speaks for and against it"), Column("code", nullable=False, description="the choices, as they stand in the address of the page"),
             Column("links", "json", nullable=False), Column("written_on", nullable=False), EDITED_ON, Column("generated_by", "json", nullable=False), Column("review_status", nullable=False), Column("mark", nullable=False)))
SIMULATOR_EVENT = Table(
    name=simulator.EVENT, sources=(DRAFTS,),
    description="Something large that may happen, which the reader of SIM Norge puts in a year: what is known, who gains and loses, what must be decided and which law is touched. Written by a language model, and no forecast. Not reviewed by anyone.",
    key=("id",),
    columns=(Column("id", nullable=False), Column("event", nullable=False, description="its name in the model and in the page's address"), Column("title", nullable=False), Column("question", nullable=False),
             Column("year", "integer", nullable=False, description="the year it comes when the reader has not moved it"), Column("spread", "integer", nullable=False, description="years until it is everywhere; for prices, how long it lasts"),
             Column("assumption", nullable=False, description="the row of simulator_assumption with its numbers"), Column("known", "json", nullable=False, description="what is known, each with its sources in links"),
             Column("gains", nullable=False), Column("loses", nullable=False), Column("decide", "json", nullable=False, description="the questions people must answer"),
             Column("laws", "json", nullable=False, description="document_id, place, the law's own words (quote), title, why it matters, url, and section_id when the build has the section and the words stand there. A law whose words no longer stand there is left out and named in the build's notes"),
             Column("also", "json", nullable=False, description="other choices that matter for it"),
             Column("written_on", nullable=False), EDITED_ON, Column("generated_by", "json", nullable=False), Column("review_status", nullable=False), Column("mark", nullable=False)))
SIMULATOR_FLOOR = Table(
    name=simulator.FLOOR, sources=(DRAFTS,),
    description="SIM Norge in two layers: the thirteen things nobody should lack, what can be done about each, and the economy on top. Written by a language model, and no forecast. Not reviewed by anyone.",
    key=("id",),
    columns=(Column("id", nullable=False), Column("about", nullable=False, description="need, project, assumption (numbers that belong to no single project), law (a section that would have to change for a project) or plan"),
             Column("key", nullable=False, description="its name in the model, and for a project also in the page's address"), Column("title", nullable=False), Column("text", nullable=False, description="what it is; for a need, what everyone should be sure of"),
             Column("gains", description="for a law: what speaks for the change"), Column("against", description="what speaks against it; null for a need and for assumptions"), Column("proposed", description="for a law: the model's proposed wording"),
             Column("shape", "json", nullable=False, description="how it stands in the game. order: its place among those of its kind. need: group (service or market), staff, supply, guarantee, responsible, lacks (what is said of those counted, when it is not that they go without). project: layer (floor or top), sort, after, fills, research, homes, food. law: project. plan: code"),
             Column("values", "json", nullable=False, description="its assumptions, as in simulator_assumption, with unit"), Column("known", "json", nullable=False, description="for a need: what is measured, with its source"),
             Column("laws", "json", nullable=False, description="as in simulator_event. A law whose words no longer stand there is left out and named in the build's notes"), Column("links", "json", nullable=False, description="the background of a project"),
             Column("written_on", nullable=False), EDITED_ON, Column("generated_by", "json", nullable=False), Column("review_status", nullable=False), Column("mark", nullable=False)))
SIMULATOR_MAP = Table(
    name=simulator.MAP, sources=(DRAFTS,),
    description="SIM Norge on the map: the challenges the country cannot get around, what may happen on the way, and what can be done. Written by a language model, and no forecast. What is known has a source and its words; every effect is a guess. Not reviewed by anyone.",
    key=("id",),
    columns=(Column("id", nullable=False), Column("about", nullable=False, description="challenge, happening, measure or choice"), Column("key", nullable=False, description="its name in the game"), Column("title", nullable=False), Column("text", nullable=False),
             Column("gains", description="for a happening: who gains. For a measure or a choice: what speaks for it"), Column("against", description="for a happening: who loses. For a measure or a choice: what speaks against it"),
             Column("shape", "json", nullable=False, description="how it stands in the game: the contract lists what each kind has. numbers says how each number that has no source came about"),
             Column("known", "json", nullable=False, description="what is known, each with links and passages, the source's own words"),
             Column("laws", "json", nullable=False, description="as in simulator_event. A law whose words no longer stand there is left out and named in the build's notes"),
             Column("written_on", nullable=False), EDITED_ON, Column("generated_by", "json", nullable=False), Column("review_status", nullable=False), Column("mark", nullable=False)))
SIMULATOR_MAP_FIGURE = Table(
    name=mapfigures.FIGURE, sources=(INPUT, SSB),
    description="A measured figure the game on the map shows or starts from, beside those in simulator_figure. Read from a source, or this project's arithmetic on figures that were. Never an assumption.",
    key=("key",),
    columns=(Column("key", nullable=False), Column("title", nullable=False), Column("value", "real", description="null when there is only a series"), Column("unit", nullable=False), Column("year", "integer", nullable=False, description="of the value, or the last year of the series"),
             Column("kind", nullable=False, description="read or reckoned"), Column("how", description="how it is reckoned; null for a figure as the source has it"),
             Column("belongs_to", "json", nullable=False, description="keys of the challenges, measures and choices in simulator_map it says something about"),
             Column("publisher", nullable=False), Column("links", "json", nullable=False, description="words and url, one or more"), Column("note"), Column("series", "json", description="year and figure, where there are several"),
             Column("read_on", description="the day a person or a model read the page; null for SSB, whose day is the input's")))
SIMULATOR_MAP_TRADE = Table(
    name=mapfigures.TRADE, sources=(SSB,),
    description="Norway's trade in goods in one year, in billions of kroner, for the lines on the map: with each country, with the rest of each part of the world, and what each county sold. SSB's figures, added up in fifteen groups.",
    key=("id",),
    columns=(Column("id", nullable=False), Column("kind", nullable=False, description="country, rest (a part of the world without the countries shown by themselves) or county (exports from the mainland)"), Column("place", nullable=False, description="SSB's code"), Column("title", nullable=False),
             Column("year", "integer", nullable=False), Column("sold", "json", nullable=False, description="billions for each group of goods; for a county SSB's own groups, by name, and null where SSB gives no figure"), Column("bought", "json", description="null for a county: SSB does not say what each buys"),
             Column("how", description="how it is reckoned; null for a figure as the source has it"), Column("links", "json", nullable=False)))
TABLES = (SIMULATOR_FIGURE, SIMULATOR_PEOPLE, SIMULATOR_EARLIER, SIMULATOR_FISH, SIMULATOR_ASSUMPTION, SIMULATOR_PLAN, SIMULATOR_EVENT, SIMULATOR_FLOOR, SIMULATOR_MAP, SIMULATOR_MAP_FIGURE, SIMULATOR_MAP_TRADE)


def _unknown_acts(build: Build, rows: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """The row and the id of every act a row names that a whole build does not have: a mistyped id, or an act that is gone. A build is whole when it has the Constitution."""
    have = {d["id"] for d in build.rows("document")} if "document" in build.tables else set()
    if CONSTITUTION not in have:
        return []      # a small build cannot tell
    return [(r["id"], law["document_id"]) for r in rows for law in r["laws"] if law["document_id"] not in have]


def _laws(build: Build, events: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    """The laws each event, part of the floor or part of the map touches, with the section they stand in, and those whose words have changed since it was written."""
    asked = {law["document_id"] for e in events for law in e["laws"]}
    documents = {d["id"] for d in build.rows("document") if d["id"] in asked} if "document" in build.tables else set()
    sections: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for s in build.rows("section") if documents else ():
        if s["document_id"] in documents:
            sections.setdefault((s["document_id"], place_key(s["number"] or "")), []).append(s)
    kept: dict[str, list[dict[str, Any]]] = {}
    changed = []
    for e in events:
        kept[e["id"]] = []
        for law in e["laws"]:
            place = law["place"].removeprefix("§").replace(" ", "")
            found = next((s for s in sections.get((law["document_id"], place_key(law["place"])), []) if stands_in(law["quote"], s["text"])), None)
            if found is None and law["document_id"] in documents:
                changed.append(law["title"])
            else:      # in a small build, an act that is not there is named with the address alone; a whole build stops on it (_unknown_acts)
                kept[e["id"]].append({**law, "section_id": found and found["id"], "url": f"https://lovdata.no/{law['document_id'].removesuffix('-0').replace('law:', 'lov/').replace('forskrift:', 'forskrift/')}/§{place}"})
    return kept, changed


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines, plans, events, floor, on_map = (drafts_of(build, kind) for kind in (simulator.ASSUMPTION, simulator.PLAN, simulator.EVENT, simulator.FLOOR, simulator.MAP))
    if not lines:
        return
    build.check_none("simulator: every assumption, plan, event, part of the floor and part of the map names its model and version, its day and review_status unreviewed", [(a.get("id"), wrong) for a in [*lines, *plans, *events, *floor, *on_map] if (wrong := marking_faults(a))])
    held = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    keys = [str(v.get("key")) for a in lines for v in a.get("values", [])]
    wrong = [*simulator.faults(held), *simulator.assumption_faults(lines), *simulator.plan_faults(plans, keys), *simulator.event_faults(events, lines, (k.removeprefix("start_") for k in keys if k.startswith("start_")))]
    build.check_none("simulator: every figure read by hand has a source, every assumption a number and a reason, every plan choices the model has, and every event its sources and its laws", wrong)
    not_whole = simulator.floor_faults(floor)
    build.check_none("simulator: every need has its law, every project what speaks against it, every law its proposed words, and nothing on top is said to meet a need", not_whole)
    not_traced = simulator.map_faults(on_map, {line.get("key") for line in floor if line.get("about") == "project"})
    build.check_none("simulator: every challenge, happening and measure on the map says what is known with the source's words, what speaks for and against each way, and where every number comes from", not_traced)
    not_quoted = mapfigures.held_faults(held, on_map) if on_map else []
    build.check_none("simulator: every figure for the map that was read by hand is quoted among what is known in the game", not_quoted)
    if wrong or not_whole or not_traced or not_quoted or any(marking_faults(a) for a in [*lines, *plans, *events, *floor, *on_map]):
        return
    build.check_none("simulator: every act a row names is a document in the build", _unknown_acts(build, [*events, *floor, *on_map]))
    records = [r for line in Path(build.input(SSB).path).read_text("utf-8").splitlines() if '"simulation_' in line or '"map_' in line for r in (json.loads(line),)]
    try:
        budget = simulator.budget_of(statebudget.of(build.rows(statebudget.TABLE)) if statebudget.TABLE in build.tables else None)
        figures, people, earlier = simulator.figure_rows(records, held, budget), simulator.people_rows(records), simulator.earlier_rows(records)
    except simulator.Missing as missing:
        build.notes["simulator"] = {"made": False, "missing": str(missing)}
        return
    if any(budget["left_over_kroner"]):      # as for the budget itself: in December the committees' decisions come one by one
        build.notes["simulator"] = {"made": False, "missing": "a state budget that balances to the krone", "left_over_kroner": budget["left_over_kroner"]}
        return
    fish = simulator.fish_rows(held)
    build.add(replace(SIMULATOR_FIGURE, sources=(INPUT, SSB, *build.tables[statebudget.TABLE].sources)), figures)
    build.add(SIMULATOR_PEOPLE, people)
    build.add(SIMULATOR_EARLIER, earlier)
    build.add(SIMULATOR_FISH, fish)
    build.add(replace(SIMULATOR_ASSUMPTION, sources=sources_of(build, SIMULATOR_ASSUMPTION, simulator.ASSUMPTION)),
              [{**{k: a[k] for k in ("id", "title", "text", "values", "links", "written_on", "generated_by", "review_status")}, "edited_on": a.get("edited_on"), "mark": simulator.assumed_by(a["generated_by"], a["written_on"], a.get("edited_on"))} for a in lines])
    build.add(replace(SIMULATOR_PLAN, sources=sources_of(build, SIMULATOR_PLAN, simulator.PLAN)),
              [{**{k: a[k] for k in ("id", "about", "question", "title", "text", "code", "links", "written_on", "generated_by", "review_status")}, "edited_on": a.get("edited_on"), "mark": mark("proposal", a["generated_by"], a["written_on"], a.get("edited_on"))} for a in plans])
    laws, changed = _laws(build, events)
    build.add(replace(SIMULATOR_EVENT, sources=sources_of(build, SIMULATOR_EVENT, simulator.EVENT)),
              [{**{k: e[k] for k in ("id", "event", "title", "question", "year", "spread", "assumption", "known", "gains", "loses", "decide", "also", "written_on", "generated_by", "review_status")}, "edited_on": e.get("edited_on"),
                "laws": laws[e["id"]], "mark": mark("proposal", e["generated_by"], e["written_on"], e.get("edited_on"))} for e in events])
    under, moved = _laws(build, floor)
    # A proposal to change words that no longer stand there is out of date, so the whole line goes.
    build.add(replace(SIMULATOR_FLOOR, sources=sources_of(build, SIMULATOR_FLOOR, simulator.FLOOR)),
              [{**{k: r[k] for k in ("id", "about", "key", "title", "text", "gains", "against", "proposed", "shape", "values", "known", "links", "written_on", "generated_by", "review_status")}, "edited_on": r.get("edited_on"),
                "laws": under[r["id"]], "mark": mark("proposal", r["generated_by"], r["written_on"], r.get("edited_on"))} for r in floor if r["about"] != "law" or under[r["id"]]])
    touched, gone = _laws(build, on_map)
    build.add(replace(SIMULATOR_MAP, sources=sources_of(build, SIMULATOR_MAP, simulator.MAP)),
              [{**{k: r[k] for k in ("id", "about", "key", "title", "text", "gains", "against", "shape", "known", "written_on", "generated_by", "review_status")}, "edited_on": r.get("edited_on"),
                "laws": touched[r["id"]], "mark": mark("proposal", r["generated_by"], r["written_on"], r.get("edited_on"))} for r in on_map])
    on_map_figures: list[dict[str, Any]] = []
    lacks: list[str] = []
    if on_map:
        kommuner = [r for r in build.rows("kommune_population") if r["group_id"] == mapfigures.KOMMUNE_WORKING] if "kommune_population" in build.tables else []
        trade, lacks = mapfigures.trade_rows(records)
        on_map_figures, not_there = mapfigures.figure_rows(records, held, people, figures, trade, kommuner)
        lacks += not_there
        build.add(replace(SIMULATOR_MAP_FIGURE, sources=(INPUT, SSB, *(build.tables["kommune_population"].sources if kommuner else ()))), on_map_figures)
        build.add(SIMULATOR_MAP_TRADE, trade)
        parts = {r["key"] for r in on_map}
        build.check_none("simulator: every figure for the map has a publisher and an address, and belongs to a part of the game that is there",
                         [f["key"] for f in on_map_figures if not (f["publisher"] and f["links"] and all(link["words"] and link["url"] for link in f["links"]) and f["belongs_to"] and parts.issuperset(f["belongs_to"]))])
    for table, said in ((simulator.ASSUMPTION, simulator.assumed_by), (simulator.PLAN, lambda *by: mark("proposal", *by)), (simulator.EVENT, lambda *by: mark("proposal", *by)), (simulator.FLOOR, lambda *by: mark("proposal", *by)), (simulator.MAP, lambda *by: mark("proposal", *by))):
        build.check_none(MARKS_HELD_BY[table], [r["id"] for r in build.rows(table) if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                                                           and r["mark"] == said(r["generated_by"], r["written_on"], r["edited_on"]))])
    build.check_none("simulator: every figure has a publisher and an address", [f["key"] for f in figures if not (f["publisher"] and f["links"] and all(link["words"] and link["url"] for link in f["links"]))])
    build.check_none("simulator: no figure is both read and assumed", sorted({f["key"] for f in figures} & {v["key"] for a in lines for v in a["values"]}))
    build.notes["simulator"] = {"made": True, "figures": len(figures), "assumed": sum(len(a["values"]) for a in lines), "fish_error": {r["stock"]: r["error"] for r in fish}, "event_laws_changed": changed, "floor_laws_changed": moved, "map_laws_changed": gone, "map_figures": len(on_map_figures), "map_figures_missing": lacks}
