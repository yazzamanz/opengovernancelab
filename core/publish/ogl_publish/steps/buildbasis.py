"""What we have, and what is missing, for building each service (issue #191).

One row per service type. For most services it holds counts of what the build already has: the sections, the regulations
issued under them, the rundskriv and veiledere that name them, what the kommuner spend on the KOSTRA functions, and known
systems. For a service that has been taken all the way it also holds the **build basis**: the rules, the data, the steps and
the test cases of ``ogl_ontology.services.build_basis``.

- **The basis is an AI draft**, and so is the list of systems. Both are lines of the files given with ``--model-drafts`` and
  are read from nowhere else. It says which model wrote it and when, and is ``unreviewed``; hard checks hold both.
- **Every quote from a law or a regulation is looked up in this build**, word for word, in the section it names. A quote
  that is not there does not stop the build: the law has changed, or the draft was wrong. ``quotes_not_found`` lists it and
  the page says that the rule must be read again.
- **Every sentence with a duty word in a section the basis quotes is looked for among its requirements.** One that is not
  there is new or was missed; ``requirements_not_placed`` lists it, so that someone reads it and the rules are changed.
- **A part that is missing is said to be missing.** Nothing is guessed to fill a gap, and the parts are not weighed or
  added to a score. A cost is the whole KOSTRA function's, never the service's own.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from ogl_ontology.services.build_basis import BASIS, PLACES, SOLUTION, bases_of, check_basis, check_solutions, duty_sentences, quotes, solutions_of

from ..build import Build
from ..modeltext import closed_up, says_model_and_day
from ..tables import Column, Table
from .modeltext import INPUT as DRAFTS, MARKS_HELD_BY, drafts_of, sources_of

# The parts a team needs, in the order the page shows them.
PARTS = ("definition", "sections", "regulations", "guidance", "rules", "data_needed", "process", "costs", "solutions", "tests")
STATES = ("have", "partly", "none_found", "missing")

SERVICE_BUILD_BASIS = Table(
    name=BASIS, sources=("service_types", DRAFTS),
    description="What the build has, and what is missing, for building one kind of service. The basis is an AI draft; not reviewed by anyone.",
    key=("service_type_id",),
    columns=(
        Column("service_type_id", nullable=False),
        Column("parts", "json", nullable=False, description="for each part a team needs: have, partly, none_found (looked for in the build and not there) or missing (nobody has written it), and how many"),
        Column("section_ids", "json", nullable=False, description="the sections the service is read from, then those the basis quotes"),
        Column("regulation_ids", "json", nullable=False, description="regulations the service is read from, and those whose header names one of its sections as their basis"),
        Column("functions", "json", nullable=False, description="KOSTRA functions of the service with SSB's figure for the whole function, in 1000 kr"),
        Column("basis", "json", description="the build basis; null when nobody has written one. With generated_by and written_on, and unreviewed"),
        Column("generated_by", "json", description="the model that wrote the basis, and its version; null when nobody has written one"),
        Column("written_on", description="the day the model wrote the basis (YYYY-MM-DD); null when nobody has written one"),
        Column("quotes", "integer", nullable=False, description="quotes from laws and regulations in the basis"),
        Column("quotes_not_found", "json", nullable=False, description="those that do not stand word for word in the section they name in this build"),
        Column("requirements_not_placed", "json", nullable=False, description="sentences with a duty word, in the sections the basis quotes, that none of its requirements holds"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

SERVICE_SOLUTION = Table(
    name=SOLUTION, sources=(DRAFTS,),
    description="A system that already does a service, a part any service can use, or a catalogue where more can be found. An AI draft; not reviewed by anyone.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("place", nullable=False, description="solution, shared_part or catalogue"), Column("ordinal", "integer", nullable=False),
        Column("title", nullable=False), Column("owner", nullable=False, description="the organisation behind it"),
        Column("kind", nullable=False, description="open_source, source_available (the code is public and no licence was recognised), shared_public or commercial; for a catalogue open or planned"),
        Column("country"), Column("url", nullable=False), Column("does", nullable=False, description="what it does, or what the catalogue holds"),
        Column("licence", description="as it was read; null when none was recognised"), Column("licence_basis", description="where the licence was read"),
        Column("note"), Column("checked_on", nullable=False, description="the day the page was looked at"),
        Column("service_types", "json", nullable=False, description="the service types the draft says it belongs to"),
        Column("generated_by", "json", nullable=False, description="the model that wrote the row, and its version; a hard check holds both there"),
        Column("written_on", nullable=False, description="the day the model wrote the row (YYYY-MM-DD); a hard check holds it there"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
TABLES = (SERVICE_BUILD_BASIS, SERVICE_SOLUTION)


def _part(count: int, otherwise: str, have: str = "have") -> dict[str, Any]:
    return {"state": have if count else otherwise, "count": count}


def _solution_rows(found: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for place, part in PLACES.items():
        for ordinal, e in enumerate(found[part], 1):
            rows.append({"id": e["id"], "place": place, "ordinal": ordinal, "title": e["title"], "owner": e["owner"], "kind": e.get("kind") or e["state"], "country": e.get("country"),
                         "url": e["url"], "does": e.get("does") or e["holds"], "licence": e.get("licence"), "licence_basis": e.get("licence_basis"), "note": e.get("note"),
                         "checked_on": e["checked_on"], "service_types": list(e.get("service_types") or []), "generated_by": e["generated_by"], "written_on": e["written_on"], "review_status": e["review_status"]})
    return rows


def run(build: Build, options: Mapping[str, Any]) -> None:
    if "service_type" not in build.tables:
        return
    types = {r["id"]: r for r in build.rows("service_type") if r["level"] != "stat"}   # what a kommune or fylkeskommune needs to build one
    bases = {k: v for k, v in bases_of(drafts_of(build, BASIS)).items() if k in types}
    found = solutions_of(drafts_of(build, SOLUTION))
    listed = any(found.values())   # with no list at all, nobody has looked for a system
    # A draft that breaks a rule stops the build here. The list of solutions may name a service that this build does not have.
    for basis in bases.values():
        check_basis(basis, types)
    check_solutions(found, {*types, *(t for s in found["solutions"] for t in s["service_types"])})

    texts, by_number, stands_in = {}, {}, {}
    for r in build.rows("section"):
        texts[r["id"]], stands_in[r["id"]] = r["text"] or "", r["document_id"]
        by_number.setdefault((r["document_id"], str(r["number"]).replace(" ", "").lower()), []).append(r["id"])
    issued: dict[str, set[str]] = {}
    for r in build.rows("reference"):
        if r["type"] == "HJEMLER" and r["to_id"]:
            issued.setdefault(r["to_id"], set()).add(r["from_document_id"])
    named: Counter[str] = Counter(r["section_id"] for r in build.rows("rundskriv_comment")) if "rundskriv_comment" in build.tables else Counter()
    figures = {r["code"]: r for r in build.rows("kostra_function")} if "kostra_function" in build.tables else {}
    read_from: dict[str, list[str]] = {}
    for b in build.rows("service_type_basis"):
        if b["section_id"]:
            read_from.setdefault(b["service_type_id"], []).append(b["section_id"])

    rows = []
    for id_, service in types.items():
        basis, own = bases.get(id_), list(dict.fromkeys(read_from.get(id_, [])))
        sections, lost, quoted, cited = list(own), [], {}, quotes(basis) if basis else []
        for q in cited:
            places = by_number.get((q["document_id"], q["section"].replace(" ", "").lower()), [])
            # The number may stand more than once in a document (an annex starts again); the quote says which one is meant.
            at = next((p for p in places if closed_up(q["quote"]) in closed_up(texts[p])), None)
            if at is None:
                lost.append(q)
                continue
            quoted.setdefault(at, []).append(closed_up(q["quote"]))
            if at not in sections:
                sections.append(at)
        not_placed = [{"section_id": at, "sentence": s} for at, held in quoted.items() for s in duty_sentences(texts[at]) if not any(h in closed_up(s) or closed_up(s) in h for h in held)]
        regulations = sorted({d for s in own for d in issued.get(s, ())} | {stands_in[s] for s in own if stands_in[s].startswith("forskrift:")})
        functions = [{"code": c, "label": figures[c]["label"], "year": figures[c]["year"], "net_operating_expenditure": figures[c]["net_operating_expenditure"], "source_url": figures[c]["source_url"]}
                     for c in service["kostra_functions"] if c in figures and figures[c]["net_operating_expenditure"] is not None]
        written = {k: len(basis[k]) if basis else 0 for k in ("rules", "data_needed", "process", "tests")}
        guidance = sum(named[s] for s in sections) + (sum(s["kind"] in ("guidance", "interpretation", "regulation_notes") for s in basis["sources"]) if basis else 0)
        parts = {"definition": {"state": "have" if basis else "partly", "count": 1}, "sections": _part(len(sections), "missing"),
                 "regulations": _part(len(regulations), "none_found"),
                 "guidance": _part(guidance, "none_found"), **{k: _part(n, "missing") for k, n in written.items()},
                 "costs": _part(len(functions), "missing", "partly"),
                 "solutions": _part(sum(id_ in s["service_types"] for s in found["solutions"]), "none_found" if listed else "missing")}
        rows.append({"service_type_id": id_, "parts": [{"part": p, **parts[p]} for p in PARTS], "section_ids": sections, "regulation_ids": regulations, "functions": functions,
                     "basis": basis, "generated_by": basis and basis["generated_by"], "written_on": basis and basis["written_on"], "quotes": len(cited), "quotes_not_found": lost, "requirements_not_placed": not_placed, "review_status": "unreviewed"})
    build.add(replace(SERVICE_BUILD_BASIS, sources=sources_of(build, SERVICE_BUILD_BASIS, BASIS)), rows)
    solutions = _solution_rows(found)
    build.add(replace(SERVICE_SOLUTION, sources=sources_of(build, SERVICE_SOLUTION, SOLUTION)), solutions)

    build.check_none(MARKS_HELD_BY[BASIS],
                     [r["service_type_id"] for r in rows if r["review_status"] != "unreviewed" or bool(r["basis"]) != bool(r["generated_by"]) or r["basis"] and (
                         r["basis"]["review_status"] != "unreviewed" or any(r[k] != r["basis"][k] for k in ("generated_by", "written_on")) or not says_model_and_day(r["generated_by"], r["written_on"]))])
    build.check_none(MARKS_HELD_BY[SOLUTION],
                     [r["id"] for r in solutions if r["review_status"] != "unreviewed" or not says_model_and_day(r["generated_by"], r["written_on"])])
    build.check_none("build basis: every part is one the page knows", [r["service_type_id"] for r in rows if [p["part"] for p in r["parts"]] != list(PARTS) or any(p["state"] not in STATES for p in r["parts"])])
    build.notes["build_basis"] = {
        "service_types": len(rows), "with_a_build_basis": len(bases), "quotes": sum(r["quotes"] for r in rows), "quotes_not_found": sum(len(r["quotes_not_found"]) for r in rows),
        "requirements": sum(len(r["basis"]["requirements"]) for r in rows if r["basis"]), "requirements_not_placed": sum(len(r["requirements_not_placed"]) for r in rows),
        "solutions": sum(r["place"] == "solution" for r in solutions), "service_types_with_a_solution": sum(any(p["part"] == "solutions" and p["count"] for p in r["parts"]) for r in rows),
        "with_guidance": sum(any(p["part"] == "guidance" and p["count"] for p in r["parts"]) for r in rows), "with_a_cost_figure": sum(bool(r["functions"]) for r in rows),
        "what_is_not_here": "a review by a person who knows the field; whether a solution is good or follows Norwegian rules; a cost for one service alone",
    }
