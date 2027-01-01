"""The read API: a WSGI application over one build's database file.

Every answer has the same envelope: the data, the build it came from, where the data comes from and under
which licence, which class of statement it is, and what the reader should know before using it. A client
cannot ask for any of that to be left out.

The application holds no state between requests and writes nothing, so it can run in as many processes and
on as many machines as the load needs. An answer depends only on the request and the build, and says so with
an ETag, so a cache in front of it can serve it for as long as the build is current.

A route is one entry in ``ROUTES``. A new value case adds its tables in a step and its routes here.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
import threading
import traceback
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date
from typing import Any
from pathlib import Path
from urllib.parse import parse_qs, unquote

from ogl_ontology.duties.kinds import CHAIN_LEVELS, KINDS, UNKNOWN
from ogl_ontology.ids.citation import chapter_key, chapter_number, cite_names, match_cited, match_without_ending, read_citations

from . import VERSION, citedin, country, countrybrief, ssbexact
from . import ministry as ministry_figures
from . import ministrybrief, ministryissue, ministrywork, qualityoflife, referenceseries, serviceuse, simulator, statebudget
from .rulefaults import STATES as RULE_FAULT_STATES, stands_in
from .rulepower import passes_on
from .steps import lawstack, stategrants
from .store import manifest_of, open_readonly

MAX_LIMIT = 200
DEFAULT_LIMIT = 50
REFERENCE_TYPES = ("HENVISER_TIL", "HJEMLER", "HJEMMEL_IN_TEXT", "ENDRER", "OPPHEVER")
NOT_LEGAL_ADVICE = "This is data read from open sources by a program. It is not legal advice, and it is not a statement of what the law is."
OUTSIDE_TEXT_IS = ("This text stands in the document outside its sections, as an annex, an EU act or remarks do. A table is written with one line per row. "
                   "A text where a program finds signs of private persons (a list of persons, a birth date, a national id, a name nobody has read) is not shown. "
                   "Where someone has read the name and it may be a private person's, only the name is taken out, and \"[navn utelatt]\" stands in its place. "
                   "The program can miss a name.")
CURRENT_LAW_ONLY = ("Only Lovdata's packs of current laws and central regulations are covered, as they were on the date in build.law_data_as_of. "
                    "The packs also hold laws that are passed and not yet in force; a document's in_force_state says which (issue #255). "
                    "A document that is not in the packs is not thereby repealed.")
REFERENCES_COVER = ("References are those the documents themselves state: links and header fields in the source, and citations read from its text. "
                    "Circulars, court decisions and preparatory works are not among them.")
SHARED_NUMBER = "A section number is not unique within a document: a part or annex may start again at § 1."
SHARED_CHAPTER = "A chapter number is not unique within a document: a part or annex may have a chapter 1 of its own."
SEARCH_WORDS = ("Word search: a word is found as written, or by its beginning with * at the end. It does not know that two words mean the same. "
                "A hit is a record with words from the source, never a written answer.")
SEARCH_LANGUAGE = ("Bokmål and nynorsk: every law and regulation in the build is searched alike, whether Lovdata marks its file bokmål, nynorsk "
                   "or only Norwegian; the build does not keep which. A word is found in the form the text has it: a nynorsk word does not find "
                   "its bokmål form, or the other way round (\"kommunar\" does not find \"kommuner\"), and æ, ø and å are not matched with ae, oe "
                   "and aa. The Constitution is searched in bokmål only: the pack has it in bokmål and nynorsk under one id, and the build keeps "
                   "the bokmål file.")
SEARCH_OUTSIDE = ("The texts outside the sections are searched by themselves: annexes, EU acts, remarks and what else stands in a document but in no section. "
                  "A text that is held back because it may be about private persons is not searched, neither its words nor its heading.")
SEARCH_SIGN = ("The sign § is not searched for, and a number is found wherever it stands in the text. "
               "To find a section by its number use /v1/lookup of the local API with the document and the number.")
CITE_READS = ("A citation is read as a document's name and the sign § (or \"paragraf\", \"paragrafen\" or \"par.\" before the number) with a section number, or \"kapittel\" with a chapter number. The name is the document's title, the title without the name in "
              "brackets at its end, that name in brackets, its short title or the abbreviation after the dash in it, or its id with LOV- or FOR- before the date and "
              "number. A short code in a regulation's own short title is its name too, with or without a space (\"SAK10\"). A name read from the title or a bracket is used only when no document has it as its short title or id. Capital letters, a full stop at the end and a genitive s are not told apart, and a name no document has as written is tried with -loven for -lova or the reverse, and with the hyphen of \"plan- og\" added, and last with \"m.m.\", \"mm\" or the like left out, against titles that end so; nothing else is guessed, and a name that is "
              "no document's in the build gives no answer. After §§ the citation may list numbers with commas and \"og\" and give a range with \"til\" "
              "or a dash; a range is every section from one end to the other in the document's order. After a single § a further number is read only when it has its own §. "
              "A number with a hyphen right after the name is read as a section without the sign (\"pbl. 18-1\"), and a dot after a single § as a hyphen (\"§ 28.10\"). "
              "Chapters are listed and given as a range the same way (\"kapittel 17 til 20\"); a Roman number is read in capitals, and a range of them gives its two ends only. Only a heading the document itself calls a chapter is one. "
              "Words the reading stops at, such as a second law, are given in unread. "
              "A section that stands for a run of sections is not found by one number in the run.")


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status, self.message = status, message


@dataclass(frozen=True)
class Param:
    name: str
    description: str
    required: bool = False


@dataclass(frozen=True)
class Route:
    path: str  # "/v1/sections/{id}/referred-by"
    summary: str
    handler: Callable[["Request"], "Answer"]
    params: tuple[Param, ...] = ()
    tables: tuple[str, ...] = ()

    @property
    def pattern(self) -> re.Pattern[str]:
        return re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", self.path) + "/?$")


@dataclass
class Answer:
    data: Any
    tables: tuple[str, ...]
    statements: Mapping[str, Any] | None = None
    caveats: tuple[str, ...] = ()
    norwegian: Mapping[str, str] | None = None  # for sentences made for this answer alone
    norwegian_short: Mapping[str, str] | None = None  # and their short forms
    page: Mapping[str, Any] | None = None


class Request:
    def __init__(self, db: sqlite3.Connection, path_args: Mapping[str, str], query: Mapping[str, list[str]], route: Route) -> None:
        self.db, self.path_args, self.query, self.route = db, path_args, query, route
        unknown = set(query) - {p.name for p in route.params}
        if unknown:
            raise ApiError(400, f"unknown parameter: {', '.join(sorted(unknown))}")
        for param in route.params:
            if param.required and not self.get(param.name):
                raise ApiError(400, f"parameter {param.name!r} is required")

    def get(self, name: str) -> str | None:
        values = self.query.get(name)
        return values[0] if values and values[0] != "" else None

    @property
    def limit(self) -> int:
        raw = self.get("limit")
        if raw is None:
            return DEFAULT_LIMIT
        if not raw.isdigit() or not 1 <= int(raw) <= MAX_LIMIT:
            raise ApiError(400, f"limit must be a whole number from 1 to {MAX_LIMIT}")
        return int(raw)

    def rows(self, sql: str, args: Iterable[Any] = ()) -> list[dict[str, Any]]:
        return [dict(row) for row in self.db.execute(sql, tuple(args))]

    def one(self, table: str, key: str) -> dict[str, Any]:
        found = self.rows(f'SELECT * FROM "{table}" WHERE id = ?', (key,))
        if not found:
            raise ApiError(404, f"no {table} has the id {key!r} in this build")
        return found[0]

    def page(self, sql: str, args: list[Any], *, key: str = "id", alias: str | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Rows after the cursor in key order, and where the next page starts. ``sql`` must end in a WHERE clause."""
        after = self.get("after")
        column = f'{alias}."{key}"' if alias else f'"{key}"'
        if after is not None:
            sql += f" AND {column} > ?"
            args = [*args, after]
        found = self.rows(f"{sql} ORDER BY {column} LIMIT ?", [*args, self.limit + 1])
        more = len(found) > self.limit
        found = found[: self.limit]
        return found, {"limit": self.limit, "next_after": found[-1][key] if more and found else None}


PAGING = (Param("limit", f"rows per page, 1 to {MAX_LIMIT}; {DEFAULT_LIMIT} when not given"),
          Param("after", "the page.next_after of the answer before, to get the next page"))
ASSERTED = {"link_class": "asserted", "review_status": None,
            "meaning": "stated by the source itself; evidence on each row says what in the source it was read from"}
SECTION_FIELDS = 'id, document_id, ordinal, chapter_id, number, number_first, number_last, title, status, source_anchor, lovdata_url, lovdata_url_built_by, pictures, referred_by'


def _reference_type(request: Request) -> str | None:
    kind = request.get("type")
    if kind is not None and kind not in REFERENCE_TYPES:
        raise ApiError(400, f"type must be one of {', '.join(REFERENCE_TYPES)}")
    return kind


def build_info(request: Request) -> Answer:
    manifest = manifest_of(request.db)
    return Answer({"build_id": manifest["build_id"], "code_version": manifest["code_version"], "api_version": VERSION,
                   "inputs": manifest["inputs"], "checks": manifest["checks"], "notes": manifest["notes"],
                   "tables": [{k: t[k] for k in ("table", "rows", "sha256", "description", "sources")} for t in manifest["tables"]]},
                  tables=tuple(t["table"] for t in manifest["tables"]))


DOCUMENT_JSON = ("ministries", "will_repeal", "will_be_repealed_by")  # the document table's lists, kept as JSON text in the database (issue #255)


def document_row(row: dict[str, Any]) -> dict[str, Any]:
    """A row of ``document`` with its lists read back from their JSON text."""
    return {**row, **{k: json.loads(row[k]) for k in DOCUMENT_JSON if isinstance(row.get(k), str)}}


DECREES_ARE = ("in_force_decrees is what decrees in Norsk Lovtidend say about when the law takes effect. They are found by their titles, and set beside "
               "Lovdata's field in the pack of current laws, which can lag behind them; in_force_state is the field's word and is not changed. "
               "Which sections a decree sets in force stands in its text and is not read. A law with no decree here is not thereby not in force.")
DECREE_BRIEF = ("state", "date", "in_part")


def decrees_in_force(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """Law id -> what Lovtidend's decrees say of it (issue #283); empty for a build without them."""
    if not _has_table(db, "in_force_decree"):
        return {}
    return {r["document_id"]: {**{k: r[k] for k in DECREE_BRIEF}, "in_part": bool(r["in_part"]), "decrees": json.loads(r["decrees"])}
            for r in db.execute('SELECT * FROM "in_force_decree"')}


def brief_decree(found: Mapping[str, dict[str, Any]], document_id: str) -> dict[str, Any] | None:
    """The same without the decrees themselves, for a row in a list; None when no date is to be shown."""
    entry = found.get(document_id)
    return {k: entry[k] for k in DECREE_BRIEF} if entry and entry["state"] else None


def document_with_decrees(row: dict[str, Any], found: Mapping[str, dict[str, Any]]) -> dict[str, Any]:
    """``document_row`` with the decrees on the law itself, and on each law that will repeal it."""
    out = document_row(row)
    if out.get("will_be_repealed_by"):
        out["will_be_repealed_by"] = [{**r, **({"in_force_decree": brief} if (brief := brief_decree(found, r["id"])) else {})} for r in out["will_be_repealed_by"]]
    return {**out, "in_force_decrees": found.get(out["id"])}


def has_decrees(row: Mapping[str, Any]) -> bool:
    return bool(row["in_force_decrees"] or any(r.get("in_force_decree") for r in row.get("will_be_repealed_by") or ()))


def _decrees_said(any_here: bool) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The table and the caveat an answer names when it holds a decree."""
    return (("in_force_decree",), (DECREES_ARE,)) if any_here else ((), ())


def with_law_decree(rows: Iterable[dict[str, Any]], found: Mapping[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Rows of sections, each with what the decrees say of its law, or None (issue #425).

    An answer of such rows names the decrees after its other caveats, not before as ``duties`` does: the first caveats are
    those a page shows, and they should stay the ones about the rows themselves.
    """
    return [{**r, "in_force_decree": brief_decree(found, r["document_id"])} for r in rows]


def documents(request: Request) -> Answer:
    sql, args = 'SELECT * FROM "document" WHERE 1 = 1', []
    if kind := request.get("kind"):
        if kind not in ("law", "forskrift"):
            raise ApiError(400, "kind must be law or forskrift")
        sql, args = sql + " AND kind = ?", [kind]
    if lov_id := request.get("lov_id"):
        sql, args = sql + " AND lov_id = ?", [*args, lov_id]
    if ministry := request.get("ministry"):
        sql, args = sql + " AND EXISTS (SELECT 1 FROM json_each(ministries) WHERE value = ?)", [*args, ministry]
    rows, page = request.page(sql, args)
    found = decrees_in_force(request.db)
    data = [document_with_decrees(r, found) for r in rows]
    tables, caveats = _decrees_said(any(map(has_decrees, data)))
    return Answer(data, ("document", *tables), caveats=(*caveats, CURRENT_LAW_ONLY), page=page)


MINISTRIES_ARE = ("The ministry is the name Lovdata gives under \"Departement\" in the header of the law or regulation, on the day of the pack: an old act has today's "
                  "ministry, and a few regulations have Stortinget or Statsministerens kontor. It says where the text belongs in the government, not whom it binds. "
                  "A document with more than one name is counted under each, so the rows add up to more than the totals in page.")
MINISTRY_DUTIES_ARE = ("The sections that may put a duty on a kommune are candidates a program found by the words, unreviewed. The program misses duties, more of them in "
                       "regulations than in laws, so a ministry with no candidate may still have duties for kommuner. The counts of a ministry are of the first list of candidates (/v1/duties) only. "
                       "The second list (/v1/more-duties) is kept apart, in more_duties on each document of a ministry.")


def ministries_of(db: sqlite3.Connection) -> dict[str, Any]:
    """Each ministry with its laws and regulations, and how many of them have a section that may put a duty on a kommune.

    ``duty_candidates`` and ``more_duties`` (the second list, never added to the first) are by document. The counts of duties are None
    in a build without that list; none is not zero.
    """
    with_duties = _has_table(db, "duty_candidate")
    duties_on = {r[0]: r[1] for r in db.execute('SELECT document_id, COUNT(*) FROM "duty_candidate" GROUP BY document_id')} if with_duties else {}
    more_on = {r[0]: {"found": r[1], "found_by_words": r[2], "found_by_a_model": r[3]} for r in db.execute(
        'SELECT document_id, COUNT(*), COUNT(method), COUNT(generated_by) FROM "more_duty" GROUP BY document_id')} if _has_table(db, "more_duty") else None
    names = ("laws", "regulations", "laws_with_duty_candidates", "law_duty_candidates", "regulations_with_duty_candidates", "regulation_duty_candidates")

    def empty() -> dict[str, Any]:
        return {n: None if "duty" in n and not with_duties else 0 for n in names}

    total, found, without = empty(), {}, {"laws_without_a_ministry": 0, "regulations_without_a_ministry": 0}
    for key, kind, written in db.execute('SELECT id, kind, ministries FROM "document" ORDER BY id'):
        many, one = ("laws", "law") if kind == "law" else ("regulations", "regulation")
        ministries = json.loads(written) if written else []
        without[f"{many}_without_a_ministry"] += not ministries
        for row in (total, *(found.setdefault(m, empty()) for m in ministries)):
            row[many] += 1
            if key in duties_on:
                row[f"{many}_with_duty_candidates"] += 1
                row[f"{one}_duty_candidates"] += duties_on[key]
    pages = ministry_pages(db)
    rows = [{"ministry": m, "own_page": m in ministry_figures.MINISTRIES, **row, "short": ministry_in_short(pages.get(m))} for m, row in found.items()]
    rows.sort(key=lambda r: (-(r["law_duty_candidates"] or 0), -r["laws"], -r["regulations"], r["ministry"]))
    return {"rows": rows, "page": {"ministries": len(rows), **total, **without, "audits_waiting": audits_waiting(db)}, "duty_candidates": duties_on if with_duties else None, "more_duties": more_on}


MINISTRY_BUDGET_IS = ("The budget is what Stortinget adopted in December before the year (from DFØ, or from Stortinget's own decisions for a year DFØ does not have yet). Changes made during the year are not in it. "
                      "Income, loans and capital, and the transfer to the oil fund are not in a ministry's total; the last two stand apart. The amounts are not adjusted for prices, and tasks can have moved between ministries, "
                      "so a change is not the same as more or less for a service. A chapter that is new this year has the ministry of the chapters beside it.")
MINISTRY_LINES_ARE = ("Which counts speak to a ministry is this project's choice, and they are examples: a ministry does more than they show. People of an age are not the same as people with a right, which can depend on more than age. "
                      "The figures ahead are arithmetic: today's share of each age group times SSB's projected residents. They are no forecast, and take no view on health, rules, prices or habits.")
MINISTRY_STAFF_IS = "Staff is SSB's count of the state's employees in a ministry and everything under it. Hospitals, state-owned companies and kommuner are not in it. Units have moved between ministries over the years."
MINISTRY_AUDITS_ARE = ("The findings are Riksrevisjonen's own words, as the control committee's recommendation to Stortinget gives them, since the session 2023-2024. An audit stands with every ministry its assessment, advice or conclusions name. "
                       "Where the recommendation does not say who is responsible, that one sentence is read from Riksrevisjonen's own report by a program, and the page of the report is given. "
                       "The page does not say what the ministry has done since. The yearly reports (Dokument 1, 3:1 and 3:2) are not read, and an audit the committee has not dealt with is listed without findings.")
MINISTRY_BRIEF_IS = ("The summary and the ideas are written by a language model from these figures and from named public sources, and nobody has reviewed them: each statement says whether it is a fact, an analysis or a "
                     "proposal, and names what it rests on.")
MINISTRY_ISSUES_ARE = ("The issues are chosen by a language model, which also wrote why each matters and the ways to solve it, and tied each to its sources; nobody has reviewed them. The order is a program's count of five signs: "
                       "Riksrevisjonen has found it, Stortinget has asked for something, the parts of the budget it is tied to hold at least 5 per cent of the spending, a count has moved at least 5 per cent, or the ministry's own budget proposal takes it up. "
                       "With as many signs, the one with the largest amount comes first. A sign says who has pointed at an issue, not how much it matters, and a chapter pays for other things too. Where a chapter pays mostly for other things, only the posts the model found for the issue count. What has been done since is not known here.")
MINISTRY_WORK_IS = ("The work automation and AI might ease is picked by a language model, and nobody has reviewed it. How much work there is today is a source's figure. The shares that could be freed are the model's assumption, from trials of ordinary AI tools where most took the word of those who tried them. SSB's share is a calculation of what is possible, not an estimate of what will happen. None of it is measured in Norwegian administration. "
                    "Freed time is no saving in a budget, and the rows cannot be added up: the same work can stand in two of them.")
_MINISTRY_SAID = ((MINISTRY_BUDGET_IS, "ministry_budget"), (MINISTRY_LINES_ARE, "ministry_line"), (MINISTRY_STAFF_IS, "ministry_staff"), (MINISTRY_AUDITS_ARE, "ministry_audit"), (MINISTRY_BRIEF_IS, ministrybrief.KIND), (MINISTRY_ISSUES_ARE, ministryissue.TABLE), (MINISTRY_WORK_IS, ministrywork.TABLE))


def ministry_caveats(db: sqlite3.Connection) -> tuple[str, ...]:
    return (MINISTRIES_ARE, *((MINISTRY_DUTIES_ARE,) if _has_table(db, "duty_candidate") else ()), *(words for words, table in _MINISTRY_SAID if _has_table(db, table)),
            *(words for words, table in ((QUALITY_IS, qualityoflife.TABLE), (QUALITY_TIES_ARE, qualityoflife.TIE)) if _has_table(db, qualityoflife.TABLE) and _has_table(db, table)), CURRENT_LAW_ONLY)


def ministry_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("document", *(t for t in ("duty_candidate", "more_duty", *ministry_figures.TABLES, ministrybrief.KIND, ministryissue.TABLE, ministrywork.TABLE, "service_type_state", "state_service_more", *QUALITY_TABLES) if _has_table(db, t)))


QUALITY_TABLES = (qualityoflife.TABLE, qualityoflife.TIE)
QUALITY_IS = ("How people say they are doing is SSB's survey of the quality of life: people of 18 and over who do not live in an institution, every year since 2020, with no table per kommune. "
              "Each figure is SSB's own, with the number who answered and the table it is from. The margins, and whether a change or a difference is larger than chance, are this project's rough "
              "reckoning, as if the people asked were drawn at random; SSB weights the answers, so the true margins are somewhat wider. A difference between groups does not say what caused it.")
QUALITY_TIES_ARE = ("Which measure of the quality of life lies near a ministry's field, and which groups to look at, is a language model's proposal, marked with its model and day, and nobody has reviewed it. "
                    "The figures beside it are SSB's own.")


QUALITY_STATEMENTS = {"link_class": "asserted", "review_status": None, "meaning": "every share, mean and number who answered is SSB's own; the names of the measures and groups on the page, and the margins, are this project's"}


def quality_of_life_of(db: sqlite3.Connection) -> dict[str, Any] | None:
    """The shared table: one row per measure, group and year, with SSB's figures, the table and its address, and the words a page uses for each measure and group."""
    rows = quality_rows(db)
    if not rows:
        return None
    asked = {r["table"]: {"table": r["table"], "url": r["url"], "data_url": r["data_url"], "read_on": r["read_on"]} for r in rows}   # once for each table: the address SSB was asked is long
    return {"rows": [{k: r[k] for k in ("measure", "division", "group", "year", "low", "mean", "answered", "marks", "table", "url")} for r in rows], "tables": sorted(asked.values(), key=lambda t: t["table"]),
            "measures": [{"id": m, **words} for m, words in qualityoflife.MEASURES.items()],   # ids as values: a group's id can be a word the privacy check reads as a trait in a field's name
            "divisions": [{"id": d, "title": title, "groups": [{"id": g, "title": words, "note": qualityoflife.GROUP_NOTES.get(g)} for g, words in groups.items()]} for d, (title, groups) in qualityoflife.DIVISIONS.items()],
            "marks": [{"id": m, "words": words} for m, words in qualityoflife.MARKS.items()], "about": qualityoflife.ABOUT}


def quality_rows(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """The rows of SSB's survey of the quality of life, or none when the build has not read it."""
    if not _has_table(db, qualityoflife.TABLE):
        return []
    return [{**dict(r), "marks": json.loads(r["marks"])} for r in db.execute(f'SELECT * FROM "{qualityoflife.TABLE}"')]


def quality_ties(db: sqlite3.Connection) -> list[dict[str, Any]]:
    if not _has_table(db, qualityoflife.TIE):
        return []
    return [{**dict(r), "groups": json.loads(r["groups"]), "generated_by": json.loads(r["generated_by"])} for r in db.execute(f'SELECT * FROM "{qualityoflife.TIE}" ORDER BY ministry, id')]


MINISTRY_PARTS = ("budget", "staff", "lines", "audits", "brief", "issues", "work")


def _issues(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """The issues of each ministry in their order, those the page lists and then those it only names."""
    out: dict[str, list[dict[str, Any]]] = {}
    for r in db.execute(f'SELECT * FROM "{ministryissue.TABLE}" ORDER BY ministry, position') if _has_table(db, ministryissue.TABLE) else ():
        out.setdefault(r["ministry"], []).append({k: json.loads(r[k]) if k in ministryissue.LISTS and r[k] is not None else bool(r[k]) if k == "listed" else r[k] for k in r.keys() if k != "ministry"})
    return out


def _work(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """The work in each ministry that automation and AI might ease, in the order it was written."""
    out: dict[str, list[dict[str, Any]]] = {}
    for r in db.execute(f'SELECT * FROM "{ministrywork.TABLE}" ORDER BY ministry, position') if _has_table(db, ministrywork.TABLE) else ():
        out.setdefault(r["ministry"], []).append({k: json.loads(r[k]) if k in ministrywork.LISTS and r[k] is not None else r[k] for k in r.keys() if k != "ministry"})
    return out


def ministry_pages(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """What a ministry's page shows beside its laws (issue #634), by ministry: budget, staff, lines, audits, the brief a model wrote, the issues to look at first, and work that could be eased. A part the build lacks is None."""
    rows = ministry_figures.rows_of(db)
    briefs = {r["ministry"]: {f: r[f] if f in _BRIEF_AS_IT_IS else json.loads(r[f]) for f in (*_BRIEF, *ministrybrief.MORE)}
              for r in db.execute(f'SELECT * FROM "{ministrybrief.KIND}"')} if _has_table(db, ministrybrief.KIND) else {}
    held, issues, work = {name: rows(name) for name in ministry_figures.TABLES}, _issues(db), _work(db)   # read once for all sixteen
    services, quality, ties = ministry_services(db), quality_rows(db), quality_ties(db)
    return {m: {**ministry_figures.landing_of(held.get, m), "brief": briefs.get(m), "issues": issues.get(m), "work": work.get(m), "services": services and services.get(m, []),
                "quality": qualityoflife.ministry(quality, ties, m)} for m in ministry_figures.MINISTRIES}


def ministry_services(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]] | None:
    """The services on the list of the bodies under each ministry (issue #866), by body, those with most services first. None when the build has no services of the state."""
    if not _has_table(db, "service_type_state"):
        return None
    found: dict[str, dict[str, dict[str, Any]]] = {}
    for r in db.execute('SELECT s.ministry, s.body, s.ministry_source, t.id, t.label, t.generated_by, t.drafted FROM "service_type_state" AS s JOIN "service_type" AS t ON t.id = s.service_type_id '
                        'WHERE s.ministry IS NOT NULL ORDER BY t.label, t.id'):
        body = found.setdefault(r["ministry"], {}).setdefault(r["body"], {"body": r["body"], "ministry_source": json.loads(r["ministry_source"]), "services": []})
        body["services"].append({"id": r["id"], "label": r["label"], "generated_by": json.loads(r["generated_by"]), "drafted": r["drafted"]})
    # The others are counted here, not listed: they stand on the list of services, under the body.
    for r in db.execute('SELECT ministry, body, ministry_source, COUNT(*) AS n, SUM(length(legal_basis) > 2) AS with_law, MAX(generated_by) AS generated_by, MAX(written_on) AS written_on FROM "state_service_more" WHERE ministry IS NOT NULL AND service_type_id IS NULL GROUP BY ministry, body, ministry_source') if _has_table(db, "state_service_more") else ():
        found.setdefault(r["ministry"], {}).setdefault(r["body"], {"body": r["body"], "ministry_source": json.loads(r["ministry_source"]), "services": []}).update(
            more=r["n"], more_with_law=r["with_law"], more_by={"generated_by": json.loads(r["generated_by"]), "drafted": r["written_on"]})
    return {m: sorted(({"more": 0, "more_with_law": 0, "more_by": None, **b} for b in bodies.values()), key=lambda b: (-len(b["services"]), -b["more"], b["body"])) for m, bodies in found.items()}


def ministry_in_short(page: Mapping[str, Any] | None) -> dict[str, Any]:
    """What the list of ministries says of one: the budget, the staff, the number of audits, and the headline of the brief. No grade: that is the audit's."""
    if page is None:
        return {"budget": None, "fte": None, "audits": None, "headline": None}
    budget, staff, audits, brief = page["budget"], page["staff"], page["audits"], page["brief"]
    return {"budget": budget and {k: budget[k] for k in ("year_before", "year", "before", "now")}, "fte": staff and staff["fte"][max(staff["fte"])],
            "audits": None if audits is None else {"read": len(audits)},
            "headline": brief and {**brief["headline"], "mark": brief["mark"]}}


def audits_waiting(db: sqlite3.Connection) -> list[dict[str, Any]] | None:
    """The audits the committee has not dealt with: their title and address, and nothing of what they found."""
    if not _has_table(db, "ministry_audit"):
        return None
    return [dict(zip(("number", "session", "title", "document_url", "case_url"), tuple(r))) for r in
            db.execute('SELECT number, session, title, document_url, case_url FROM "ministry_audit" WHERE recommendation_url IS NULL AND NOT yearly ORDER BY session DESC, number DESC')]


def ministries(request: Request) -> Answer:
    """Every ministry, the one with most sections of law that may put a duty on a kommune first."""
    found = ministries_of(request.db)
    return Answer(found["rows"], ministry_tables(request.db), statements=MINISTRY_STATEMENTS, caveats=ministry_caveats(request.db), page=found["page"])


def ministry(request: Request) -> Answer:
    """One ministry with its laws and then its regulations, those with most duty candidates first."""
    name, found = request.path_args["name"], ministries_of(request.db)
    row = next((r for r in found["rows"] if r["ministry"] == name), None)
    if row is None:
        raise ApiError(404, f"no law or regulation in this build names the ministry {name!r}")
    duties_on, more_on, decrees = found["duty_candidates"], found["more_duties"], decrees_in_force(request.db)
    documents = [{**{k: d[k] for k in ("id", "kind", "title", "short_title", "in_force_state", "in_force_next")}, "in_force_decree": brief_decree(decrees, d["id"]),
                  "ministries": json.loads(d["ministries"]), "duty_candidates": None if duties_on is None else duties_on.get(d["id"], 0),
                  "more_duties": None if more_on is None else more_on.get(d["id"], dict.fromkeys(("found", "found_by_words", "found_by_a_model"), 0))}
                 for d in request.rows('SELECT * FROM "document" WHERE EXISTS (SELECT 1 FROM json_each(ministries) WHERE value = ?)', (name,))]
    documents.sort(key=lambda d: (d["kind"] != "law", -(d["duty_candidates"] or 0), d["id"]))
    tables, said = _decrees_said(any(d["in_force_decree"] for d in documents))
    page = ministry_pages(request.db).get(name) or dict.fromkeys((*MINISTRY_PARTS, "services", "quality"))   # own_page says it: Stortinget and Statsministerens kontor stand in the headers of a few regulations and have no page of figures
    return Answer({**row, **page, "documents": documents}, (*ministry_tables(request.db), *tables), statements=MINISTRY_STATEMENTS, caveats=(*said, *ministry_caveats(request.db)))


def document(request: Request) -> Answer:
    data = document_with_decrees(request.one("document", request.path_args["id"]), decrees_in_force(request.db))
    tables, caveats = _decrees_said(has_decrees(data))
    return Answer(data, ("document", *tables), caveats=(*caveats, CURRENT_LAW_ONLY))


def document_sections(request: Request) -> Answer:
    request.one("document", request.path_args["id"])
    # In the order of the document, not of the ids: "paragraf-12" sorts before "paragraf-4" as text.
    sql, args = f'SELECT {SECTION_FIELDS} FROM "section" WHERE document_id = ?', [request.path_args["id"]]
    if (after := request.get("after")) is not None:
        if not after.isdigit():
            raise ApiError(400, "after must be the page.next_after of the answer before")
        sql, args = sql + " AND ordinal > ?", [*args, int(after)]
    rows = request.rows(sql + " ORDER BY ordinal LIMIT ?", [*args, request.limit + 1])
    more = len(rows) > request.limit
    rows = rows[: request.limit]
    return Answer(rows, ("section",), caveats=(SHARED_NUMBER,), page={"limit": request.limit, "next_after": str(rows[-1]["ordinal"]) if more else None})


OUTSIDE_TEXT_FIELDS = ("id, document_id, ordinal, after_sections, title, headings_above, part, characters, eu_markers_removed, only_eu_markers, later_acts, tables, pictures, withheld, names_left_out, source_anchor, "
                       "lovdata_url, lovdata_url_built_by")


def marks_row(row: dict[str, Any]) -> dict[str, Any]:
    """The columns about the marks of an EU act, on a section or a text outside the sections, as the answer has them."""
    return {**row, **{k: bool(row[k]) for k in ("eu_markers_removed", "only_eu_markers")}, "later_acts": json.loads(row["later_acts"]) if row["later_acts"] else None}


def _outside_text_row(row: dict[str, Any]) -> dict[str, Any]:
    return {**marks_row(row), "headings_above": json.loads(row["headings_above"])}


def document_outside_texts(request: Request) -> Answer:
    request.one("document", request.path_args["id"])
    sql, args = f'SELECT {OUTSIDE_TEXT_FIELDS} FROM "outside_text" WHERE document_id = ?', [request.path_args["id"]]
    if (after := request.get("after")) is not None:
        if not after.isdigit():
            raise ApiError(400, "after must be the page.next_after of the answer before")
        sql, args = sql + " AND ordinal > ?", [*args, int(after)]
    rows = request.rows(sql + " ORDER BY ordinal LIMIT ?", [*args, request.limit + 1])
    more = len(rows) > request.limit
    rows = [_outside_text_row(r) for r in rows[: request.limit]]
    return Answer(rows, ("outside_text",), caveats=(OUTSIDE_TEXT_IS, CURRENT_LAW_ONLY),
                  page={"limit": request.limit, "next_after": str(rows[-1]["ordinal"]) if more else None})


def outside_text(request: Request) -> Answer:
    row = _outside_text_row(request.one("outside_text", request.path_args["id"]))
    row["document"] = document_with_decrees(request.one("document", row["document_id"]), decrees_in_force(request.db))
    tables, caveats = _decrees_said(has_decrees(row["document"]))
    return Answer(row, ("outside_text", "document", *tables), caveats=(*caveats, OUTSIDE_TEXT_IS, NOT_LEGAL_ADVICE, CURRENT_LAW_ONLY))


def section(request: Request) -> Answer:
    row = marks_row(request.one("section", request.path_args["id"]))
    row["document"] = document_with_decrees(request.one("document", row["document_id"]), decrees_in_force(request.db))
    chain, chapter_id = [], row["chapter_id"]
    while chapter_id and len(chain) < 12:
        chapter = request.rows('SELECT * FROM "chapter" WHERE id = ?', (chapter_id,))
        if not chapter:
            break
        chain.append(chapter[0])
        chapter_id = chapter[0]["parent_chapter_id"]
    row["chapters"] = chain
    tables, caveats = _decrees_said(has_decrees(row["document"]))
    return Answer(row, ("section", "document", "chapter", *tables), caveats=(*caveats, NOT_LEGAL_ADVICE, CURRENT_LAW_ONLY))


def lookup(request: Request) -> Answer:
    rows = request.rows(f'SELECT {SECTION_FIELDS} FROM "section" WHERE document_id = ? AND number = ? ORDER BY id',
                        (request.get("document"), request.get("number")))
    return Answer(rows, ("section",), caveats=(SHARED_NUMBER,) if len(rows) > 1 else ())


REFERENCE_ROW = (
    'SELECT r.*, fd.title AS from_document_title, fd.short_title AS from_document_short_title, fs.number AS from_section_number, '
    'fs.title AS from_section_title, td.title AS to_document_title, td.short_title AS to_document_short_title, ts.number AS to_section_number, '
    'ts.title AS to_section_title FROM "reference" AS r LEFT JOIN "document" AS fd ON fd.id = r.from_document_id '
    'LEFT JOIN "section" AS fs ON fs.id = r.from_section_id LEFT JOIN "document" AS td ON td.id = r.to_document_id '
    'LEFT JOIN "section" AS ts ON ts.id = r.to_id AND r.to_kind = \'section\'')


def _references(request: Request, where: str, key: str, tables: tuple[str, ...]) -> Answer:
    sql, args = f"{REFERENCE_ROW} WHERE r.{where} = ?", [key]
    if kind := _reference_type(request):
        sql, args = sql + " AND r.type = ?", [*args, kind]
    rows, page = request.page(sql, args, alias="r")
    counts = request.rows(f'SELECT type, COUNT(*) AS n FROM "reference" WHERE {where} = ? GROUP BY type ORDER BY type', (key,))
    page["total_by_type"] = {c["type"]: c["n"] for c in counts}
    return Answer(rows, tables, statements=ASSERTED, caveats=(REFERENCES_COVER, CURRENT_LAW_ONLY), page=page)


def section_referred_by(request: Request) -> Answer:
    request.one("section", request.path_args["id"])
    return _references(request, "to_id", request.path_args["id"], ("reference",))


def section_refers_to(request: Request) -> Answer:
    request.one("section", request.path_args["id"])
    return _references(request, "from_section_id", request.path_args["id"], ("reference",))


def document_referred_by(request: Request) -> Answer:
    """References that land on the document or on any section of it."""
    request.one("document", request.path_args["id"])
    return _references(request, "to_document_id", request.path_args["id"], ("reference",))


# A citation as lawyers write it: "matloven § 7", "matl. § 7", "LOV-2003-12-19-124 § 7 annet ledd", "pbl. §§ 11-9 til 11-11".
# The name rule and the reading of § lists are ogl_ontology.ids.citation's, which resolve_legal_ref uses too (issue #253).
def _in_range(rows: list[dict], first: str, last: str) -> list[dict]:
    """The sections from the one numbered ``first`` to the one numbered ``last``, in the document's order; none unless both are there."""
    numbers = [re.sub(r"\s+", "", r["number"] or "").lower() for r in rows]
    if first not in numbers or last not in numbers[numbers.index(first):]:
        return []
    start = numbers.index(first)
    return rows[start:numbers.index(last, start) + 1]


def _chapters_cited(headings: list[dict], sections: list[dict], numbers: list[str], ranges: list[list[str]]) -> list[dict]:
    """The chapters with one of the numbers or in a range, in the document's order, each with its number as a citation gives
    it, how many sections stand in it or under a heading in it, and the first of them: the place a reader is sent to."""
    parent = {h["id"]: h["parent_chapter_id"] for h in headings}
    inside: dict[str, list[tuple[int, dict]]] = {}
    for place, section in enumerate(sections):
        above, seen = section["chapter_id"], set()
        while above in parent and above not in seen:
            inside.setdefault(above, []).append((place, section))
            seen.add(above)
            above = parent[above]
    wanted, ends = {n.lower() for n in numbers}, [(chapter_key(first), chapter_key(last)) for first, last in ranges]
    found = []
    for heading in headings:
        number = chapter_number(heading["number"], heading["title"])
        if number is None:
            continue
        key = chapter_key(number)
        if number.lower() in wanted or (key and any(first <= key <= last for first, last in ends)):
            held = inside.get(heading["id"], [])
            place, first_section = held[0] if held else (len(sections), {"id": None, "number": None})
            found.append((place, heading["id"], {"id": heading["id"], "number": number, "title": heading["title"], "sections": len(held),
                                                 "first_section_id": first_section["id"], "first_section_number": first_section["number"]}))
    return [row for _, _, row in sorted(found, key=lambda f: f[:2])]


def cite(request: Request) -> Answer:
    query = request.get("q") or ""
    readings = read_citations(query)
    tables = ("document", "section", "chapter")
    if not readings:
        return Answer({"name": None, "number": None, "numbers": [], "range": [], "chapter_numbers": [], "chapter_range": [], "unread": [],
                       "documents": [], "sections": [], "chapters": []}, tables, caveats=(CITE_READS, CURRENT_LAW_ONLY))
    documents = [(d, cite_names(d["kind"], d["lov_id"], d["title"], d["short_title"]))
                 for d in request.rows('SELECT id, kind, lov_id, title, short_title, in_force_state, in_force_next FROM "document"', ())]
    # Laws first, and of two with one name the one in force first: "forvaltningsloven § 28" is the act of 1967 until the
    # one of 2025 is in force (issue #255). A law a decree has set in force is not put last for a field that lags (issue #283).
    # The name with its "mm" left out is asked only when no reading has a document as it was typed (issue #1096).
    read, named = next(((r, found) for match in (match_cited, match_without_ending) for r in readings if (found := match(r["name"], documents))),
                       (readings[0], []))
    numbers = read["numbers"]
    decrees = decrees_in_force(request.db)
    matched = [{**d, "in_force_decree": brief_decree(decrees, d["id"])} for d in named]
    matched.sort(key=lambda d: (d["kind"] != "law", d["in_force_state"] == "not_in_force" and (d["in_force_decree"] or {}).get("state") != "set", d["id"]))
    sections, chapters, shared, shared_chapter = [], [], False, False
    for document in matched:
        rows = request.rows('SELECT id, document_id, chapter_id, number, title, status FROM "section" WHERE document_id = ? ORDER BY ordinal, id', (document["id"],))
        own = [r for r in rows if re.sub(r"\s+", "", r["number"] or "").lower() in numbers]
        shared = shared or len(own) > len({r["number"] for r in own})
        # A range is every section from one end to the other in the document's own order, so 11-9a is there too.
        ids = {r["id"] for r in own} | {r["id"] for first, last in read["range"] for r in _in_range(rows, first, last)}
        about = {"document_title": document["title"], "document_short_title": document["short_title"],
                 "document_in_force_state": document["in_force_state"], "document_in_force_next": document["in_force_next"],
                 "document_in_force_decree": document["in_force_decree"]}
        sections += [{**{k: v for k, v in r.items() if k != "chapter_id"}, **about} for r in rows if r["id"] in ids]
        if read["chapter_numbers"]:
            headings = request.rows('SELECT id, parent_chapter_id, number, title FROM "chapter" WHERE document_id = ? ORDER BY id', (document["id"],))
            cited = _chapters_cited(headings, rows, read["chapter_numbers"], read["chapter_range"])
            shared_chapter = shared_chapter or len(cited) > len({c["number"].lower() for c in cited})
            chapters += [{"id": c["id"], "document_id": document["id"], **{k: v for k, v in c.items() if k != "id"}, **about} for c in cited]
    data = {"name": read["name"], "number": numbers[0] if numbers else None, "numbers": numbers, "range": read["range"],
            "chapter_numbers": read["chapter_numbers"], "chapter_range": read["chapter_range"], "unread": read["unread"],
            "documents": [{k: d[k] for k in ("id", "kind", "title", "short_title", "in_force_state", "in_force_next", "in_force_decree")} for d in matched], "sections": sections, "chapters": chapters}
    decree_table, said = _decrees_said(any(d["in_force_decree"] for d in matched))
    return Answer(data, (*tables, *decree_table), caveats=(*said, *((SHARED_NUMBER,) if shared else ()), *((SHARED_CHAPTER,) if shared_chapter else ()), CITE_READS, CURRENT_LAW_ONLY))


def search(request: Request) -> Answer:
    query = request.get("q") or ""
    # A word is letters and digits, as the index has them. Signs such as § are not words and are not searched for.
    words = re.findall(r"\w+(?:-\w+)*\*?", query, re.UNICODE)
    if not words:
        raise ApiError(400, "q must hold at least one word")
    # Each word is quoted, so nothing the reader types is read as a search operator; a trailing * finds by beginning.
    match = " ".join(f'"{w.rstrip("*")}"*' if w.endswith("*") else f'"{w}"' for w in words[:12])
    notes = [SEARCH_SIGN] if "§" in query else []
    table = request.get("in") or "section"
    if table not in ("section", "document", "outside_text"):
        raise ApiError(400, "in must be section, document or outside_text")
    part = table != "document"   # of a document, so the answer names the document it stands in
    fields = {"section": SECTION_FIELDS, "outside_text": "id, document_id, ordinal, after_sections, title, headings_above, part"}.get(table, "id, kind, lov_id, title, short_title, eli, in_force_state")
    column = 1 if part else 0
    titles = ', d.title AS document_title, d.short_title AS document_short_title, d.in_force_state AS document_in_force_state' if part else ""
    join = ' JOIN "document" AS d ON d.id = t.document_id' if part else ""
    shown = " AND t.withheld IS NULL" if table == "outside_text" else ""   # the heading of a text held back is in the word index, and is no hit
    rows = request.rows(
        f'SELECT {", ".join("t." + f.strip() for f in fields.split(","))}{titles}, '
        f"snippet({table}_fts, {column}, '[', ']', ' … ', 24) AS snippet FROM {table}_fts "
        f'JOIN "{table}" AS t ON t.rowid = {table}_fts.rowid{join} WHERE {table}_fts MATCH ?{shown} ORDER BY bm25({table}_fts), t.id LIMIT ?',
        (match, request.limit))
    decrees = decrees_in_force(request.db)
    prefix, key = ("document_", "document_id") if part else ("", "id")
    if table == "outside_text":
        rows = [{**r, "headings_above": json.loads(r["headings_above"])} for r in rows]
        notes.append(SEARCH_OUTSIDE)
    rows = [{**r, prefix + "in_force_decree": brief_decree(decrees, r[key])} for r in rows]
    tables, said = _decrees_said(any(r[prefix + "in_force_decree"] for r in rows))
    return Answer(rows, (table, *tables), caveats=(*said, SEARCH_WORDS, SEARCH_LANGUAGE, *notes, CURRENT_LAW_ONLY))


EU_MENTION = ("A mention is a link to an EU act in the document, as Lovdata's pack has it. The act's number is taken from the link, as written; "
              "a number ending in * is not merged with the same number without it.")
EU_RELATION = ("carries_out is the document's own statement, in its header's EEA reference or in a clause that says the act \"gjelder som forskrift\" or "
               "\"gjelder som lov\". It is not checked against the EEA Agreement. names is every other mention, including amending acts; it does not say "
               "the document has nothing to do with the act. Some laws write their EEA reference in a footnote and not in the header; a footnote is "
               "not read as a statement, so those are names. Which article of the act a section carries out is not mapped.")
EU_MEASURED = ("How often the rule is right: QA labelled mentions by hand without seeing the program's answer, and scored the version of the rule "
               "in commit b9df1a6 (version 1). Of 100 mentions of all kinds, 100 agreed. Of 60 links that stand before the clause words in an incorporation "
               "clause, 59 agreed; the one that did not is a label QA had marked as unsure. Four forms that this version read as names were mended "
               "afterwards (entries written without a space, entry numbers with dots, acts listed in brackets after a description, and "
               "\"samt tilhørende\"); that is version 2, the one used here, and it has not been measured.")
EU_STATEMENTS = {"link_class": "asserted", "review_status": None,
                 "meaning": "the link is the source's own; carries_out or names is read from where the link stands by the rule in basis"}


def _relation(request: Request) -> str | None:
    relation = request.get("relation")
    if relation is not None and relation not in ("carries_out", "names"):
        raise ApiError(400, "relation must be carries_out or names")
    return relation


def document_eu_acts(request: Request) -> Answer:
    """The EU acts a document links, one row per act."""
    request.one("document", request.path_args["id"])
    sql, args = 'SELECT * FROM "eu_act_document" WHERE document_id = ?', [request.path_args["id"]]
    if relation := _relation(request):
        sql += f" AND {relation} > 0"
    rows, page = request.page(sql, args, key="act")
    return Answer(rows, ("eu_act_document",), statements=EU_STATEMENTS, caveats=(EU_MENTION, EU_RELATION, EU_MEASURED, CURRENT_LAW_ONLY), page=page)


def document_eu_mentions(request: Request) -> Answer:
    request.one("document", request.path_args["id"])
    sql, args = 'SELECT * FROM "eu_act_mention" WHERE document_id = ?', [request.path_args["id"]]
    if relation := _relation(request):
        sql, args = sql + " AND relation = ?", [*args, relation]
    if act := request.get("act"):
        sql, args = sql + " AND act = ?", [*args, act]
    after = request.get("after")
    if after is not None:
        if not after.isdigit():
            raise ApiError(400, "after must be the page.next_after of the answer before")
        sql, args = sql + " AND ordinal > ?", [*args, int(after)]
    rows = request.rows(sql + " ORDER BY ordinal LIMIT ?", [*args, request.limit + 1])
    more = len(rows) > request.limit
    rows = rows[: request.limit]
    return Answer(rows, ("eu_act_mention",), statements=EU_STATEMENTS, caveats=(EU_MENTION, EU_RELATION, EU_MEASURED),
                  page={"limit": request.limit, "next_after": str(rows[-1]["ordinal"]) if more else None})


def section_eu_acts(request: Request) -> Answer:
    """The EU acts linked from inside one section, one row per act.

    ``page.document_carries_out`` is how many acts the whole law or regulation says it carries out (issue #1029): most sections of
    such a document link to none of them, and an empty list alone would hide it. Which of the acts a section carries out is not known.
    """
    document = request.one("section", request.path_args["id"])["document_id"]
    rows = request.rows(
        'SELECT act, COUNT(*) AS mentions, SUM(relation = \'carries_out\') AS carries_out, SUM(relation = \'names\') AS names '
        'FROM "eu_act_mention" WHERE section_id = ? GROUP BY act ORDER BY act', (request.path_args["id"],))
    [carried] = request.rows('SELECT COUNT(*) AS acts FROM "eu_act_document" WHERE document_id = ? AND carries_out > 0', (document,))
    return Answer(rows, ("eu_act_mention",), statements=EU_STATEMENTS, caveats=(EU_MENTION, EU_RELATION, EU_MEASURED), page={"document_carries_out": carried["acts"]})


CHANGES_ARE = ("A change is what Lovdata's pack says of one: the note under a part of a law that names the acts that have changed it, and the "
               "header's word on which act changed a document last. Of the notes under regulations only what they say of the last change is read, and it is no history. What a change said is not here: "
               "the packs hold the law as it stands, not as it stood. Nothing after the date of the packs is here.")
NOTE_NOT_COMPLETE = ("A section's history is the acts the note under it names. It is not complete from any year. Acts announced from 2024 on "
                     "mark the sections they change, and set against those markings the notes leave some of those changes out "
                     "(ogl_ontology.lawchain.notes_against_markings; CONTRACT.md has the counts). Before 2024 only some acts mark their "
                     "changes, and none before 2022, so older years cannot be checked this way. A section with no note is not thereby unchanged.")
CHANGES_REACH = ("What hangs on a changed document is counted from the links in the data: its sections that name the act, and what refers to "
                 "the document from other documents. It says what is connected to it, not what the change meant for any of that. "
                 "A note under a chapter or an annex names no section, so a document with no section counted is not said to have none that changed.")


ORIGIN_IS = ("Where an act came from is the line Lovdata writes in the act's header in Norsk Lovtidend: the proposal, the committee's recommendation "
             "and Stortinget's law decision. It is Lovdata's statement. Stortinget has not been asked, and the text of the documents named is not "
             "here. Lovtidend's open files start in 2001: an act announced before that has no origin here, which does not say that it had no decision. "
             "The address of a law decision is built from its number the way Stortinget numbers them.")
ORIGIN_FIELDS = "act_id, title, short_title, in_build, proposal, recommendation, law_decision, law_decision_id, law_decision_url, named, handling, proposed_by"
ORIGIN_FIRST_YEAR = 2001


def _has_table(db: sqlite3.Connection, table: str) -> bool:
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone())


def _has_origin(request: Request) -> bool:
    return _has_table(request.db, "act_origin")


def origin_select(db: sqlite3.Connection) -> str:
    """The rows of act_origin as answers give them. With law cases in the build, each says whether its law decision has a case here."""
    has_case = (', EXISTS(SELECT 1 FROM "storting_case_decision" AS n WHERE n.law_decision_id = o.law_decision_id) AS has_case'
                if _has_table(db, "storting_case_decision") else "")
    return "SELECT " + ", ".join("o." + f for f in ORIGIN_FIELDS.split(", ")) + has_case + ' FROM "act_origin" AS o'


def _origin(row: dict[str, Any]) -> dict[str, Any]:
    return dict(row, named=json.loads(row["named"]) if isinstance(row["named"], str) else row["named"], in_build=bool(row["in_build"]),
                **({"has_case": bool(row["has_case"])} if "has_case" in row else {}))


def _origin_tables(request: Request) -> tuple[str, ...]:
    return ("act_origin",) + (("storting_case_decision",) if _has_table(request.db, "storting_case_decision") else ())


def _with_origin(request: Request, rows: list[dict[str, Any]]) -> bool:
    """Put on each row the origin of the act it names, or None. False, and nothing is put, when the build has no origins."""
    if not _has_origin(request):
        return False
    acts = sorted({r["act_id"] for r in rows if r.get("act_id")})
    found: dict[str, dict[str, Any]] = {}
    for start in range(0, len(acts), 500):
        part = acts[start:start + 500]
        for row in request.rows(f'{origin_select(request.db)} WHERE o.act_id IN ({", ".join("?" * len(part))})', part):
            found[row["act_id"]] = _origin(row)
    for row in rows:
        row["origin"] = found.get(row.get("act_id"))
    return True


def document_origin(request: Request) -> Answer:
    """Where a document itself came from: the proposal, the recommendation and the law decision (value case 4)."""
    if not _has_origin(request):
        raise ApiError(404, "this build has no origins of acts")
    document = request.one("document", request.path_args["id"])
    found = request.rows(f"{origin_select(request.db)} WHERE o.act_id = ?", (document["id"],))
    return Answer({"document_id": document["id"], "kind": document["kind"], "origin": _origin(found[0]) if found else None, "known_from": ORIGIN_FIRST_YEAR},
                  (*_origin_tables(request), "document"), statements=ASSERTED, caveats=(ORIGIN_IS,))


LAW_CASES_ARE = ("A case is what Stortinget's data service gives for it: its documents, the dated events of its handling and its votes. Lovdata says "
                 "which law decision a law came from, Stortinget says which case a law decision belongs to, and the two are joined on the id of the "
                 "decision; nothing is inferred. Only the sessions named in sessions_read are read: a law decision of another session has no case "
                 "here, which says nothing about that decision. Stortinget does not document the codes of the events; they are given as they "
                 "are, under the name Stortinget gives the step. A vote is counts only: who voted what is not read. Where Stortinget gives no "
                 "count for a vote, none is shown; that is not read as nobody and not as everybody. The consultation before the proposal is "
                 "not here, and neither is the text of any document.")
HEARINGS_ARE = ("Titles, deadlines and short texts are the sources' own: Stortinget's data service for the hearings of its committees, in the sessions named, and the RSS "
                "feed of regjeringen.no for the 100 newest consultations of the ministries. The feed is read only when the site's robots.txt answers and allows it; the feed has no deadline: it is on the consultation's page. In the feed's place a build can hold the site's own list of consultations as a person saved it, with ministry and deadline; "
                "each row then names the day it was saved, and what came later is not here. With neither, the ministries' consultations are not here. Consultations "
                "sent out by directorates and other bodies are not here. Who took part or answered is not read.")
HEARINGS_READING = ("Whether a hearing may concern kommuner is this project's own search for words in the title and the short text: words that name kommuner, words for a "
                    "service in the project's draft list, and names of laws where its readers marked at least ten sections that may put a duty on a kommune. Nobody has "
                    "reviewed it and how often it is right is not measured. A title is short: a hearing without a sign can still concern kommuner. "
                    "The ministries' consultations from a saved list have no short text, so for them only the title was searched. "
                    "A word for a service carries the KOSTRA functions of its service type that are in SSB's own list, with SSB's names; which functions a service type has is the same draft. "
                    "A consultation is also marked when a language model's summary of a kommune takes it up as a change or a decision there; ``cited_by`` names those summaries, and nobody has reviewed them.")
HEARINGS_STATEMENTS = {"link_class": "candidate", "review_status": "unreviewed"}
HEARING_SIGNS = ("kommune_words", "service_words", "laws")
HEARING_JSON = ("cases", *HEARING_SIGNS)


def _hearing(row: Mapping[str, Any]) -> dict[str, Any]:
    return {k: json.loads(v) if k in HEARING_JSON else bool(v) if k in ("written", "cancelled", "may_concern_kommuner") else v for k, v in dict(row).items()}


def hearing_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    # SSB's list of KOSTRA functions is a source of the answer too: a service word carries the functions from it (issue #1164).
    return tuple(t for t in ("storting_hearing", "ministry_consultation", "kommune_brief", "kostra_function", "kostra_function_fylkeskommune") if _has_table(db, t))


_NOU = re.compile(r"\bNOU\s*((?:19|20)\d\d)\s*:\s*(\d+)\b")


def _cited_consultations(db: sqlite3.Connection) -> Callable[[Mapping[str, Any]], list[dict[str, Any]]]:
    """For a consultation, the summaries of kommuner that take it up (issue #775): a change or a decision in the summary rests on a fact whose source is the consultation's own
    page, or an official report (NOU) with the number in the consultation's title. A title of a report says little, and a language model has read the report itself."""
    pages: dict[tuple[str, ...], dict[str, dict[str, Any]]] = {}
    for row in db.execute('SELECT region_code, written_on, edited_on, generated_by, changes, decisions, facts FROM "kommune_brief" ORDER BY region_code') if _has_table(db, "kommune_brief") else ():
        used = {name for c in json.loads(row["changes"]) for part in (c["fact"], c["here"]) for name in part["facts"]}
        used |= {name for d in json.loads(row["decisions"]) for part in (d["why"], *d["options"]) for name in part["facts"]}
        by = {"region_code": row["region_code"], "written_on": row["written_on"], "edited_on": row["edited_on"], "generated_by": json.loads(row["generated_by"])}
        for fact in json.loads(row["facts"]):
            if fact["id"] in used and fact["from"] == "source":
                for key in ((fact["url"],), *_NOU.findall(fact["title"])):
                    pages.setdefault(key, {})[row["region_code"]] = by
    names = {r["region_code"]: r["region_name"] for r in db.execute('SELECT DISTINCT region_code, region_name FROM "kommune_population"')} if pages and _has_table(db, "kommune_population") else {}

    def of(row: Mapping[str, Any]) -> list[dict[str, Any]]:
        found = {code: by for key in ((row["url"],), *_NOU.findall(row["title"])) for code, by in pages.get(key, {}).items()}
        return [{**by, "kommune": names.get(code)} for code, by in sorted(found.items())]
    return of


def hearings_of(db: sqlite3.Connection) -> dict[str, Any]:
    """Both lists whole. ``ministry_consultations`` is null when the feed was not read for this build, which is not the same as none."""
    rows = [_hearing(r) for r in db.execute('SELECT * FROM "storting_hearing" ORDER BY COALESCE(input_deadline, start, \'\'), id')]
    cited = _cited_consultations(db)

    def consultation(row: Mapping[str, Any]) -> dict[str, Any]:
        found, by = _hearing(row), cited(row)
        return {**found, "may_concern_kommuner": found["may_concern_kommuner"] or bool(by), "cited_by": by}
    return {"sessions_read": sorted({r["session"] for r in rows}), "storting_hearings": rows,
            "ministry_consultations": [consultation(r) for r in db.execute('SELECT * FROM "ministry_consultation" ORDER BY published DESC, id DESC')]
            if _has_table(db, "ministry_consultation") else None}


def hearings(request: Request) -> Answer:
    """What is, or was, open for input: the committees' hearings by deadline, the ministries' consultations newest first (issue #162)."""
    if not _has_table(request.db, "storting_hearing"):
        raise ApiError(404, "this build has no hearings")
    return Answer(hearings_of(request.db), hearing_tables(request.db), statements=HEARINGS_STATEMENTS, caveats=(HEARINGS_ARE, HEARINGS_READING))


PENDING_BILLS_ARE = ("A bill here is a case Stortinget calls a law case and does not mark as finished, in the newest session read, or one it has finished with a law decision that "
                     "no act in the files of Norsk Lovtidend names yet. The title, the documents and the dates are Stortinget's own; a date that has not come is one Stortinget has planned and can "
                     "move. A proposal to amend the constitution, and a member's proposal that asks the government to come back with a bill, are not law cases at Stortinget and "
                     "are not here. That a bill is here does not say that it will be passed.")
PENDING_BILLS_READING = ("Whether a bill may concern kommuner is this project's own search for words in its title: words that name kommuner, words for a service in the project's draft list, and "
                         "names of laws where its readers marked at least ten sections that may put a duty on a kommune. The bill itself is not read, and nobody has reviewed the marks. A bill without a mark can "
                         "still concern kommuner.")
PENDING_BILL_TABLES = ("pending_bill", "storting_case")
PAST_YEAR_IS = ("A row is a law or a central regulation that began to apply, or was changed, in the twelve months up to the day of the pack. The day is the one in the header, or the one in the bracket right after the act's "
                "name in a note under a section or on the law's title. An act whose note gives no day is left out. Of a regulation only the last change is known, so earlier changes in the same year are missing.")
PAST_YEAR_FROM = ("came_from says who made the change: storting for an act of Stortinget, ministry for the government or a body under it. eu is said only of a new regulation whose header names the EU acts it carries out. "
                  "Whether a change in an older law or regulation came from the EU is not known here.")
PAST_YEAR_STATEMENTS = {"link_class": "derived", "review_status": None, "statement_status": "asserted", "derivation": "stated_by_the_source", "meaning": "the act and the day are Lovdata's own; the program reads the day out of the note, and says who made the change from the kind of act"}


def past_year_of(db: sqlite3.Connection) -> dict[str, Any]:
    """What changed in the last twelve months, the oldest first, with the two days the months lie between."""
    note = manifest_of(db)["notes"]["past_year"]
    rows = [dict(r, is_new=bool(r["is_new"])) for r in db.execute('SELECT * FROM "past_year_change" ORDER BY date, document_id, act_id')]
    return {"from": note["from"], "to": note["to"], "rows": rows}


def past_year_changes(request: Request) -> Answer:
    """The laws and central regulations that changed or were new in the last twelve months, and where each change came from (issue #945)."""
    if not _has_table(request.db, "past_year_change"):
        raise ApiError(404, "this build has no list of the last twelve months' changes")
    return Answer(past_year_of(request.db), ("past_year_change",), statements=PAST_YEAR_STATEMENTS, caveats=(PAST_YEAR_IS, PAST_YEAR_FROM))


LAW_STACK_IS = ("A law that has applied at some time since 1 January 2001. Acts that only change other laws are not here, nor laws made for a time only, nor laws that have not begun to apply. The day a law went is the day the act that repeals it began to apply, by the act itself or the decree that starts it. Where that is in parts or not known, the day is not sure, and the law says so. "
                "Where no such act was found the law is left out, so there may have been a few more laws in the early years.")
LAW_STACK_LENGTHS = ("The length of a section is counted in characters. It is worked out from today and back: from the law as it was announced, the new wording in each act that changed it, and the notes under it. Where only a part of a section was given a new wording, "
                     "the act does not say how long the old part was, and the section keeps its length. Laws announced before 2001 and repealed since have no text in the open files, and their length is not known.")
LAW_STACK_STATEMENTS = {"link_class": "derived", "review_status": None, "derivation": "worked_out_by_the_program",
                        "meaning": "the acts, the days and the texts are Lovdata's own; which laws are counted and how long a section was before today is this project's own reckoning, not reviewed by anyone"}


def law_stack_of(db: sqlite3.Connection) -> dict[str, Any]:
    """Every law since 2001 with its sections and how long each was after each change (issue #963). Days are counted from 1 January 2001, and each law is a short list, for there are close to thirty thousand sections."""
    note = manifest_of(db)["notes"]["law_stack"]
    first = date.fromisoformat(note["from"])
    days = lambda d: None if d is None else (date.fromisoformat(d) - first).days
    sections = ({**dict(r), "lengths": json.loads(r["lengths"])} for r in db.execute('SELECT * FROM "law_sheet_section" ORDER BY law_id, ordinal'))
    return {"from": note["from"], "to": note["to"], "columns": ["law_id", "title", "from", "to", "sections", "the day the repealing act was adopted, only where the last day is not sure"], "section_columns": ["section", "to", "day", "characters", "and so on, one pair for each change"],
            "laws": lawstack.compact((dict(r) for r in db.execute('SELECT * FROM "law_sheet" ORDER BY law_id')), sections, days), "counts": {k: v for k, v in note.items() if k not in ("from", "to")}}


def law_stack(request: Request) -> Answer:
    """The stack of laws since 2001: when each came and went, and how long its sections were after each change."""
    if not _has_table(request.db, "law_sheet"):
        raise ApiError(404, "this build has no stack of laws")
    return Answer(law_stack_of(request.db), ("law_sheet", "law_sheet_section"), statements=LAW_STACK_STATEMENTS, caveats=(LAW_STACK_IS, LAW_STACK_LENGTHS))


SINCE_2014_IS = ("The same as the list of the last twelve months, back to 1 January 2014. Older years look quieter than they were: of a regulation only the last change is known, and laws and regulations that no longer apply are not "
                 "in the data. Where no day is known for an act, the change stands on the day the act was adopted, and says so. An act whose day is not decided yet is not here.")
BUDGET_YEARS_ARE = ("Each budget is the one Stortinget adopted in December before the year, in kroner of that year and not adjusted for prices. Every year is sorted by the same rules, and a chapter stands with the ministry that has it "
                    "today. Before 2019 the budget does not tell all taxes and housing support apart as it does now, so a few groups cannot be compared with later years. Who gets the money is an AI model's sorting, unreviewed.")
SINCE_ORIGIN, SINCE_READ = ("storting", "ministry", "eu"), ("header", "note", "own_day", "adopted")
TWIN_TIME_STATEMENTS = {"link_class": "derived", "review_status": None, "derivation": "stated_by_the_source",
                        "meaning": "the acts, the days and the amounts are the sources' own; who made a change is read from the kind of act; the groups of the budget are this project's own sorting, and who gets the money is an AI's, unreviewed (receivers_by)"}


def twin_time_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The changes and the budgets since 2014, for the time line of the Twin. Close to ten thousand changes, so each is a short list and the ids stand once."""
    rows = list(db.execute('SELECT * FROM "law_change_since_2014" ORDER BY date, document_id, act_id'))
    documents, acts = sorted({r["document_id"] for r in rows}), sorted({r["act_id"] for r in rows if not r["is_new"]})
    at, by = {d: i for i, d in enumerate(documents)}, {a: i for i, a in enumerate(acts)}
    note = manifest_of(db)["notes"]["law_change_since_2014"]
    changes = [[r["date"], at[r["document_id"]], None if r["is_new"] else by[r["act_id"]], SINCE_ORIGIN.index(r["came_from"]), SINCE_READ.index(r["read_from"])] for r in rows]
    budgets = statebudget.through_time(ministry_figures.rows_of(db)(statebudget.YEARS)) if _has_table(db, statebudget.YEARS) else None
    return {"from": note["from"], "to": note["to"], "documents": documents, "acts": acts, "came_from": list(SINCE_ORIGIN), "read_from": list(SINCE_READ), "columns": ["date", "document", "act", "came_from", "read_from"], "changes": changes, "budgets": budgets}


def twin_time_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("law_change_since_2014", *([statebudget.YEARS] if _has_table(db, statebudget.YEARS) else []))


def twin_time(request: Request) -> Answer:
    """What changed in the laws and the budget since 2014 (issue #946)."""
    if not _has_table(request.db, "law_change_since_2014"):
        raise ApiError(404, "this build has no list of changes since 2014")
    return Answer(twin_time_of(request.db), twin_time_tables(request.db), statements=TWIN_TIME_STATEMENTS, caveats=(SINCE_2014_IS, BUDGET_YEARS_ARE))


EU_CHANGES_ARE = ("An act here was adopted by the EU in the last three years, the EU's own data mark it as relevant for the EEA, and no law or central regulation in this build names it. It is here because "
                  "it was adopted by the European Parliament and the Council, or because it amends or repeals an EU act that a Norwegian document says it carries out. The Commission's detailed rules that do neither are left out.")
EU_CHANGES_STATE = ("Whether an act is part of the EEA Agreement is not said. The EEA Joint Committee's decisions are published months after they are made, so an act without a decision can have one, and a decision that "
                    "names an act does not always take it in. A Norwegian law or regulation can carry an act out without naming it by a link.")
EU_CHANGES_TIE = ("That a Norwegian law or regulation is touched is this project's own joining: the EU says which act is changed, and the Norwegian document says it carries that act out. Nobody has reviewed it, "
                  "and it does not say that the Norwegian document has to be changed.")
EU_TITLE_NO_IS = ("A Norwegian title beside an act is a working title an AI model translated from the EU's English title before the build. It is no official translation, nobody has validated it, "
                  "and the EU's English title applies. An act has none where there is no draft, or where the EU's words have changed since the draft was written.")
EU_CHANGES_STATEMENTS = {"link_class": "derived", "review_status": "unreviewed", "statement_status": "asserted", "derivation": "stated_by_the_source", "meaning": "the act, its day and what it changes are the EU's own data; the tie to a Norwegian document is this project's joining, unreviewed"}


def eu_changes_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The EU's newest acts that no Norwegian document names, the newest first, each with the Norwegian documents behind the acts it changes."""
    rows = [{**{k: r[k] for k in ("celex", "state", "designation", "subject", "title", "kind", "adopted", "end_of_validity", "url", "review_status")},
             **{k: json.loads(r[k]) for k in ("changes", "documents", "decisions")}, **{k: bool(r[k]) for k in ("by_parliament_and_council", "may_concern_kommuner")}}
            for r in db.execute('SELECT * FROM "eu_change" ORDER BY adopted DESC, celex DESC')]
    titles = {t["celex"]: {"text": t["norwegian"], "translates": t["english"], "mark": t["mark"], "written_on": t["written_on"], "generated_by": json.loads(t["generated_by"]), "review_status": t["review_status"]}
              for t in db.execute('SELECT * FROM "eu_title_no"')} if _has_table(db, "eu_title_no") else {}
    for r in rows:
        r["norwegian_title"] = titles.get(r["celex"])  # an AI model's working title beside the official one (issue #1366); null where there is none
    names = {d["id"]: d["short_title"] or d["title"] or d["id"] for d in db.execute('SELECT id, title, short_title FROM "document"')}
    return {"acts": rows, "documents": {d: names[d] for d in sorted({d for r in rows for d in r["documents"]})}}


def eu_changes_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("eu_change", *(["eu_title_no"] if _has_table(db, "eu_title_no") else []))


def eu_changes_caveats(db: sqlite3.Connection) -> tuple[str, ...]:
    return (EU_CHANGES_ARE, EU_CHANGES_STATE, EU_CHANGES_TIE, *([EU_TITLE_NO_IS] if _has_table(db, "eu_title_no") else []))


def eu_changes(request: Request) -> Answer:
    """EU acts on their way to Norway: adopted, marked as relevant for the EEA, and not named by a Norwegian law or regulation yet."""
    if not _has_table(request.db, "eu_change"):
        raise ApiError(404, "this build has no list of new EU acts")
    return Answer(eu_changes_of(request.db), eu_changes_tables(request.db), statements=EU_CHANGES_STATEMENTS, caveats=eu_changes_caveats(request.db))


def pending_bills_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The bills on their way through Stortinget, each with its documents and dated events, planned ones too. Which step a bill is at is for the reader's own clock."""
    rows = []
    for r in db.execute('SELECT b.*, c.title, c.reference, c.url, c.session, c.committee, c.documents, c.events FROM "pending_bill" AS b JOIN "storting_case" AS c ON c.id = b.case_id ORDER BY b.case_id'):
        rows.append({"case_id": r["case_id"], "state": r["state"], **{k: r[k] for k in ("title", "reference", "url", "session", "committee")}, **{k: json.loads(r[k]) for k in ("documents", "events", *HEARING_SIGNS)},
                     "may_concern_kommuner": bool(r["may_concern_kommuner"]), "review_status": r["review_status"]})
    # Without it, an empty committee is not known to be one Stortinget left out (issue #1364).
    committee_read = bool(manifest_of(db)["notes"].get("law_cases", {}).get("committee_read"))
    return {"sessions_read": _sessions_read(db), "committee_read": committee_read, "bills": rows}


def pending_bills(request: Request) -> Answer:
    """The bills Stortinget has not finished, and those it has passed that are not announced yet."""
    if not _has_table(request.db, "pending_bill"):
        raise ApiError(404, "this build has no bills on their way")
    return Answer(pending_bills_of(request.db), PENDING_BILL_TABLES, statements=HEARINGS_STATEMENTS, caveats=(PENDING_BILLS_ARE, PENDING_BILLS_READING))


def case_hearings(db: sqlite3.Connection, case_id: str) -> list[dict[str, Any]] | None:
    """The committee's hearings on one case, or None when the build has read no hearings."""
    if not _has_table(db, "storting_hearing"):
        return None
    return [{k: r[k] for k in ("id", "written", "cancelled", "committee", "input_deadline", "start", "url")} for r in map(_hearing, db.execute(
        'SELECT h.* FROM "storting_hearing" AS h WHERE EXISTS (SELECT 1 FROM json_each(h.cases) AS c WHERE json_extract(c.value, \'$.case_id\') = ?) '
        "ORDER BY COALESCE(h.input_deadline, h.start, ''), h.id", (case_id,)))]


def law_decision_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("storting_case_decision", "storting_case", "storting_vote") + (("storting_hearing",) if _has_table(db, "storting_hearing") else ())


LAW_DECISION_ROW = ('SELECT n.law_decision_id, n.session, n.law_decision_url, n.named_in, n.case_id, c.title AS case_title, c.reference AS case_reference, c.last_event, c.events, c.votes, c.finished, '
                    'n.act_id, o.title AS act_title, o.short_title AS act_short_title, o.in_build AS act_in_build '
                    'FROM "storting_case_decision" AS n JOIN "storting_case" AS c ON c.id = n.case_id LEFT JOIN "act_origin" AS o ON o.act_id = n.act_id')
LAW_DECISION_ORDER = " ORDER BY n.law_decision_id DESC, n.case_id, n.ordinal"


def _sessions_read(db: sqlite3.Connection) -> list[str]:
    if not _has_table(db, "storting_case"):
        raise ApiError(404, "this build has no cases from Stortinget")
    return [r[0] for r in db.execute('SELECT DISTINCT session FROM "storting_case" ORDER BY session')]


def _law_decision_row(row: dict[str, Any]) -> dict[str, Any]:
    return dict(row, events=json.loads(row["events"]),
                finished=None if row["finished"] is None else bool(row["finished"]), act_in_build=None if row["act_in_build"] is None else bool(row["act_in_build"]))


def law_decision_of(db: sqlite3.Connection, key: str) -> dict[str, Any] | None:
    """One law decision whole: the acts Lovtidend names for it and the cases Stortinget names it in, each with documents, events and votes."""
    # a decision that became two laws has a row per act; the cases are taken once each
    rows = [dict(r) for r in db.execute('SELECT * FROM "storting_case_decision" WHERE law_decision_id = ? AND ordinal = 1 ORDER BY case_id', (key,))]
    if not rows:
        return None
    cases = []
    for row in rows:
        case = dict(db.execute('SELECT * FROM "storting_case" WHERE id = ?', (row["case_id"],)).fetchone())
        case.update(documents=json.loads(case["documents"]), events=json.loads(case["events"]), finished=None if case["finished"] is None else bool(case["finished"]),
                    named_in=row["named_in"], hearings=case_hearings(db, row["case_id"]))
        case["vote_list"] = [dict(v, adopted=None if v["adopted"] is None else bool(v["adopted"]))
                             for v in map(dict, db.execute('SELECT id, time, topic, adopted, votes_for, votes_against, absent, alternative_to FROM "storting_vote" '
                                                           "WHERE case_id = ? ORDER BY COALESCE(time, ''), id", (row["case_id"],)))]
        cases.append(case)
    acts = [_origin(dict(r)) for r in db.execute(origin_select(db) + " WHERE o.act_id IN (SELECT act_id FROM \"storting_case_decision\" WHERE law_decision_id = ?) ORDER BY o.act_id", (key,))]
    return {"law_decision_id": key, "session": rows[0]["session"], "law_decision_url": rows[0]["law_decision_url"], "acts": acts, "cases": cases}


def law_decisions(request: Request) -> Answer:
    """The law decisions the cases of the sessions read name, newest first (value case 8)."""
    sessions = _sessions_read(request.db)
    start = _offset(request)
    rows = request.rows(LAW_DECISION_ROW + LAW_DECISION_ORDER + " LIMIT ? OFFSET ?", (request.limit + 1, start))
    more = len(rows) > request.limit
    total = request.rows('SELECT COUNT(DISTINCT law_decision_id) AS n FROM "storting_case_decision"')[0]["n"]
    return Answer([_law_decision_row(r) for r in rows[: request.limit]], ("storting_case_decision", "storting_case"), statements=ASSERTED, caveats=(LAW_CASES_ARE, ORIGIN_IS),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None, "sessions_read": sessions, "law_decisions": total})


def law_decision(request: Request) -> Answer:
    """One law decision from proposal to vote: the acts, and the cases with their documents, events and votes."""
    sessions = _sessions_read(request.db)
    found = law_decision_of(request.db, request.path_args["id"])
    if found is None:
        raise ApiError(404, f"no case in the sessions read ({', '.join(sessions)}) names the law decision {request.path_args['id']!r}")
    return Answer({**found, "sessions_read": sessions}, law_decision_tables(request.db), statements=ASSERTED, caveats=(LAW_CASES_ARE, ORIGIN_IS))


MARKING_ROW = ('SELECT m.section_id, m.act_id, m.change, m.paths, m.in_note, d.title AS act_title, d.short_title AS act_short_title '
               'FROM "section_change_marking" AS m LEFT JOIN "document" AS d ON d.id = m.act_id')
MARKING_ORDER = " ORDER BY m.section_id, m.act_id, m.change"


def has_markings(db: sqlite3.Connection) -> bool:
    return _has_table(db, "section_change_marking")


def every_act_marked_from(db: sqlite3.Connection) -> str | None:
    """The year from which every act that lists the laws it changes also marks the parts, as the build read it from the connector's manifest."""
    return (manifest_of(db)["notes"].get("markings") or {}).get("every_act_marked_from")


def history_with_markings(section_id: str, note_rows: list[dict[str, Any]], marking_rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """A section's history: the acts its note names, and the acts that mark it as one they change and that the note leaves out (issue #206).

    Every row says where it comes from (``source``: ``note`` or ``act_marking``), whether the act marks the section, and the kinds of change
    and the paths it marks. An act the note leaves out has no words of a note, and its row has none. Newest first, as the note's rows are.
    """
    marks: dict[str, dict[str, Any]] = {}
    for mark in marking_rows:
        entry = marks.setdefault(mark["act_id"], {"changes": [], "paths": [], "in_note": bool(mark["in_note"]),
                                                  "act_title": mark["act_title"], "act_short_title": mark["act_short_title"]})
        if mark["change"] not in entry["changes"]:
            entry["changes"].append(mark["change"])
        paths = json.loads(mark["paths"]) if isinstance(mark["paths"], str) else mark["paths"]
        entry["paths"] += [p for p in paths if p not in entry["paths"]]
    rows = [dict(r, source="note", marked_by_act=r["act_id"] in marks, changes=(marks.get(r["act_id"]) or {}).get("changes", []),
                 paths=(marks.get(r["act_id"]) or {}).get("paths", [])) for r in note_rows]
    for act, mark in sorted(marks.items()):
        if not mark["in_note"]:
            rows.append({"id": f"{section_id}#marked:{act}", "act_id": act, "act_href": None, "act_date": act.split(":", 1)[1][:10], "role": None, "note": None,
                         "act_title": mark["act_title"], "act_short_title": mark["act_short_title"], "source": "act_marking", "marked_by_act": True,
                         "changes": mark["changes"], "paths": mark["paths"]})
    rows.sort(key=lambda r: r["id"])
    rows.sort(key=lambda r: r["act_date"] or "", reverse=True)
    return rows


def marking_caveat(year: str | None) -> tuple[str, str, str]:
    """What a section's history is when the build has the acts' markings, in English, Norwegian and short Norwegian. The year is read from the build, never written here."""
    added = ("A section's history is the acts the note under it names, and the acts that mark the section, in their own text in Norsk Lovtidend, "
             "as one they change while the note does not name them; those have source act_marking and no words of a note. ")
    added_nb = ("Historikken til en paragraf er lovene noten under den nevner, og lovene som i sin egen tekst i Norsk Lovtidend merker paragrafen "
                "som en de endrer uten at noten nevner dem. De siste står uten ord fra en note. ")
    limits = ("Not checked this way: a section whose number an act has moved since, a section that is not in today's law, and a change marked on "
              "a chapter or a whole law. A section with no note and no marking is not thereby unchanged.")
    limits_nb = ("Ikke kontrollert slik: en paragraf som en lov har flyttet nummeret til siden, en paragraf som ikke står i loven i dag, og en "
                 "endring som er merket på et kapittel eller en hel lov. En paragraf uten note og uten merking er ikke dermed uendret.")
    if year is None:
        return (added + "Not every act marks its changes, so the history is not checked from any year. " + limits,
                added_nb + "Ikke alle lover merker endringene sine, så historikken er ikke kontrollert fra noe bestemt år. " + limits_nb,
                "Historikken er ikke kontrollert fra noe bestemt år; en paragraf uten note er ikke dermed uendret.")
    return (added + f"Every act announced from {year} on that lists the laws it changes also marks the parts it changes, so from {year} the "
            f"history is checked against the acts themselves; it is not thereby complete. Before {year} only some acts mark their changes. " + limits,
            added_nb + f"Alle lover kunngjort fra {year} som oppgir hvilke lover de endrer, merker også hvilke deler de endrer, så fra {year} er "
            f"historikken kontrollert mot lovene selv; den er ikke dermed fullstendig. Før {year} merker bare noen lover endringene sine. " + limits_nb,
            f"Historikken er kontrollert mot lovene fra {year}, men er ikke dermed fullstendig.")


def section_changes(request: Request) -> Answer:
    """The acts named in the notes under one section, and the acts that mark it and the note leaves out, newest first (value case 4)."""
    request.one("section", request.path_args["id"])
    rows = request.rows(
        'SELECT c.id, c.act_id, c.act_href, c.act_date, c.role, c.note, d.title AS act_title, d.short_title AS act_short_title '
        'FROM "section_change" AS c LEFT JOIN "document" AS d ON d.id = c.act_id WHERE c.section_id = ? '
        "ORDER BY COALESCE(c.act_date, '') DESC, c.id", (request.path_args["id"],))
    marked = has_markings(request.db)
    history, norwegian, short, page = NOTE_NOT_COMPLETE, None, None, None
    if marked:
        rows = history_with_markings(request.path_args["id"], rows, request.rows(MARKING_ROW + " WHERE m.section_id = ?" + MARKING_ORDER, (request.path_args["id"],)))
        year = every_act_marked_from(request.db)
        history, nb, nb_short = marking_caveat(year)
        norwegian, short, page = {history: nb}, {history: nb_short}, {"every_act_marked_from": year}
    has = _with_origin(request, rows)
    return Answer(rows, ("section_change",) + (("section_change_marking",) if marked else ()) + (_origin_tables(request) if has else ()), statements=ASSERTED,
                  caveats=(CHANGES_ARE, history) + ((ORIGIN_IS,) if has else ()) + (CURRENT_LAW_ONLY,), norwegian=norwegian, norwegian_short=short, page=page)


def changes(request: Request) -> Answer:
    """Documents by when their last change took effect, newest first, with what hangs on each (value case 7, first step)."""
    after = request.get("after")
    if after is not None and not after.isdigit():
        raise ApiError(400, "after must be the page.next_after of the answer before")
    start = int(after or 0)
    rows = request.rows(
        'SELECT c.document_id, c.act_id, c.act_href, c.from_date, c.in_force, c.sections_naming_the_act, d.kind, d.title, d.short_title, '
        'd.sections, d.referred_by_others, a.title AS act_title FROM "document_change" AS c JOIN "document" AS d ON d.id = c.document_id '
        'LEFT JOIN "document" AS a ON a.id = c.act_id WHERE c.in_force IS NOT NULL ORDER BY c.in_force DESC, c.document_id, c.ordinal LIMIT ? OFFSET ?',
        (request.limit + 1, start))
    with_forms = bool(request.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'form_link'"))
    if with_forms:
        # How many forms state the changed document, or a section of it, as legal basis: who may need to look at the change.
        # The count is from the register, so the answer names that source.
        for row in rows:
            row["forms"] = request.rows('SELECT COUNT(DISTINCT form_id) AS n FROM "form_link" WHERE to_document_id = ?', (row["document_id"],))[0]["n"]
    more = len(rows) > request.limit
    return Answer(rows[: request.limit], ("document_change", "document") + (("form_link",) if with_forms else ()), statements=ASSERTED,
                  caveats=(CHANGES_ARE, CHANGES_REACH, CURRENT_LAW_ONLY),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None})


def document_changes(request: Request) -> Answer:
    request.one("document", request.path_args["id"])
    rows = request.rows('SELECT document_id, ordinal, act_id, act_href, from_date, in_force, sections_naming_the_act FROM "document_change" '
                        "WHERE document_id = ? ORDER BY ordinal", (request.path_args["id"],))
    has = _with_origin(request, rows)
    return Answer(rows, ("document_change",) + (_origin_tables(request) if has else ()), statements=ASSERTED, caveats=(CHANGES_ARE,) + ((ORIGIN_IS,) if has else ()))


CHANGED_SECTIONS_ARE = ("A changed section is a section of a law or a central regulation whose note names the act that the document's header says changed it last. "
                        "Both are Lovdata's own words in the pack of one day; two days are not held against each other. A section the act repealed "
                        "whole can be gone from the pack and is then not listed. A note under a chapter that holds sections, an annex or a whole document does not say which sections "
                        "the act touched, so none is listed for it. A chapter with no numbered sections is itself the section here, and is listed. A document with no section listed is therefore not said to be unchanged. A note "
                        "names an act because it changed the section, added it, or set when a change applies. What the change said is not here, "
                        "nor any change before the last, nor local regulations.")
CHANGED_SECTIONS_DAY = ("The day is the one Lovdata's note under the section gives for the act, since parts of one act often apply from different days. Where the note gives "
                        "no day, it is the day in the document's header, and the row says so. Where the note says the day is not decided, or the header names several acts and does not say which its day is for, there is none. "
                        "There is none either when a part of the change applies already and nothing gives its day; the days of the other parts are then in other_days. "
                        "For a change without a day, at_once has the act's own sentence in Norsk Lovtidend when it says that it takes effect straks (at once), and announced has the day the act was announced there. "
                        "Neither is a day the change applies from. "
                        "The day the note says the change has effect from is given apart, in effect_from, or in the note's own words in effect_words.")
CHANGED_SECTIONS_REST = ("What rests on a changed section is counted from links in the build: the reporting forms that state the section as legal "
                         "basis, and, where the build has them, this project's own draft service types and candidates for duties on kommuner, which "
                         "no person has validated. A count says that something is tied to the section. It does not say that the change matters "
                         "for it: whoever owns the form or the service must read the change.")
CHANGED_STATEMENTS = {"link_class": "asserted", "review_status": None,
                      "meaning": "the section and the act are named together by Lovdata's own note and header; the counts beside them are of links in "
                                 "this build, and those of service types and duty candidates count the project's unreviewed drafts"}
CHANGED_ON = {"forms": "forms", "service-types": "service_types", "duties": "duty_candidates"}
CHANGED_KINDS = {"law": "laws", "forskrift": "regulations"}
CHANGED_ROW = ('SELECT x.document_id, x.kind, x.act_id, x.section_id, x.in_force, x.applies_from, x.day_from, x.other_days, x.effect_from, x.effect_words, x.announced, x.at_once, x.at_once_names_effect, x.roles, x.forms, x.service_types, x.duty_candidates, s.number, '
               's.title AS section_title, d.title, d.short_title, (SELECT c.act_href FROM "document_change" AS c WHERE c.document_id = x.document_id '
               'AND c.act_id = x.act_id ORDER BY c.ordinal LIMIT 1) AS act_href FROM "changed_section" AS x JOIN "section" AS s ON s.id = x.section_id '
               'JOIN "document" AS d ON d.id = x.document_id')
CHANGED_TABLES = ("changed_section", "section", "document")


def changed_sections_of(db: sqlite3.Connection, where: str = "", args: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """The changed sections, newest day first, then document by document in the document's own order. A change with no day comes last.

    ``resting_forms`` has the forms that state the section as legal basis, by title; null when the build has no forms."""
    on: dict[str, list[dict[str, Any]]] = {}
    with_forms = _has_table(db, "form_link")
    if with_forms:
        for section, *form in db.execute('SELECT DISTINCT l.to_id, f.id, f.title, f.owner_name FROM "form_link" AS l JOIN "form" AS f ON f.id = l.form_id '
                                         'WHERE l.to_id IN (SELECT section_id FROM "changed_section") ORDER BY f.title, f.id'):
            on.setdefault(section, []).append(dict(zip(("form_id", "title", "owner_name"), form, strict=True)))
    return [dict(r, roles=json.loads(r["roles"]), other_days=json.loads(r["other_days"]),
                 effect_from=json.loads(r["effect_from"]), effect_words=json.loads(r["effect_words"]),
                 at_once_names_effect=None if r["at_once_names_effect"] is None else bool(r["at_once_names_effect"]), resting_forms=on.get(r["section_id"], []) if with_forms else None)
            for r in map(dict, db.execute(f"{CHANGED_ROW} {where} ORDER BY x.applies_from IS NULL, x.applies_from DESC, x.document_id, x.act_id, s.ordinal", args))]


def changed_totals(db: sqlite3.Connection) -> dict[str, Any]:
    """The counts of the whole list, for laws and regulations together and apart, with the documents whose last change is in no row."""
    def counts(where: str = "", *args: str) -> dict[str, Any]:
        row = db.execute('SELECT COUNT(*), COUNT(DISTINCT document_id), SUM(forms > 0), SUM(service_types > 0), SUM(duty_candidates > 0) FROM "changed_section"' + where, args).fetchone()
        return dict(zip(("sections", "documents", "with_forms", "with_service_types", "with_duty_candidates"), row, strict=True))

    def apart(kind: str) -> dict[str, Any]:
        without = ('SELECT DISTINCT c.document_id FROM "document_change" AS c JOIN "document" AS d ON d.id = c.document_id WHERE d.kind = ? '
                   'AND c.document_id NOT IN (SELECT document_id FROM "changed_section")')
        notes = "section_change" if kind == "law" else "regulation_change_note"
        forms = db.execute('SELECT COUNT(DISTINCT l.form_id) FROM "form_link" AS l JOIN "changed_section" AS x ON x.section_id = l.to_id WHERE x.kind = ?', (kind,)).fetchone()[0] \
            if _has_table(db, "form_link") else None
        return {**counts(" WHERE kind = ?", kind), "forms": forms, "documents_with_no_section_listed": db.execute(f"SELECT COUNT(*) FROM ({without})", (kind,)).fetchone()[0],
                "of_them_with_a_note_on_a_larger_part": db.execute(
                    f'SELECT COUNT(DISTINCT n.document_id) FROM "{notes}" AS n JOIN "document_change" AS c ON c.document_id = n.document_id AND c.act_id = n.act_id '
                    f"WHERE n.section_id IS NULL AND n.stands_under <> 'title' AND n.document_id IN ({without})", (kind,)).fetchone()[0]}

    return {**counts(), **{name: apart(kind) for kind, name in CHANGED_KINDS.items()}}


def _changed_caveats(db: sqlite3.Connection) -> tuple[str, ...]:
    return (CHANGED_SECTIONS_ARE, CHANGED_SECTIONS_DAY, CHANGED_SECTIONS_REST)


def changed_sections(request: Request) -> Answer:
    """Sections whose note names the act that changed the law or regulation last, with what rests on each (value case 7)."""
    after, on, kind = request.get("after"), request.get("on"), request.get("kind")
    if after is not None and not after.isdigit():
        raise ApiError(400, "after must be the page.next_after of the answer before")
    if on is not None and on not in CHANGED_ON:
        raise ApiError(400, "on must be one of: " + ", ".join(CHANGED_ON))
    if kind is not None and kind not in CHANGED_KINDS:
        raise ApiError(400, "kind must be law or forskrift")
    start = int(after or 0)
    where = ([f"x.{CHANGED_ON[on]} > 0"] if on else []) + (["x.kind = ?"] if kind else [])
    rows = changed_sections_of(request.db, "WHERE " + " AND ".join(where) if where else "", (kind,) if kind else ())
    return Answer(rows[start: start + request.limit], CHANGED_TABLES, statements=CHANGED_STATEMENTS, caveats=_changed_caveats(request.db) + (CURRENT_LAW_ONLY,),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if start + request.limit < len(rows) else None, **changed_totals(request.db)})


def document_changed_sections(request: Request) -> Answer:
    request.one("document", request.path_args["id"])
    return Answer(changed_sections_of(request.db, "WHERE x.document_id = ?", (request.path_args["id"],)), CHANGED_TABLES, statements=CHANGED_STATEMENTS,
                  caveats=_changed_caveats(request.db))


COMING_CHANGES_ARE = ("A coming change is read from Lovdata's own notes and headers in the files of one day: a note that says a part will be changed, or has been "
                      "changed, by an act from a day that has not come, and a header that says when a law or regulation begins or ceases to apply. The words of the note are given. \"In force\" "
                      "and \"with effect\" are kept apart, and a change that someone is still to set in force has no date. A header that gives several days does not "
                      "say which part each is for.")
COMING_CHANGES_MISS = ("Not here: a change Stortinget has passed and Lovdata has not noted yet, a bill or a proposal that is not decided, a local regulation, and a "
                       "circular. A law that is not listed is therefore not said to stay as it is.")
COMING_CHANGES_DUTY = ("A change is said to touch a possible duty when it is to a section, or adds words, where a program or a language model has found words that may put a duty on a kommune or "
                       "fylkeskommune; no person has validated those. When the note is on a chapter or a whole document, it is said that such sections stand there. It is "
                       "never said that the duty itself changes: read the new words.")
COMING_CHANGES_WORDS = ("The new words are the amending act's own. For a law Lovdata marks which part each change is to. For a regulation a program reads the line that "
                        "opens the change, and it does not find them all. A new title is read the same way, from the act's line \"Lovens tittel skal lyde:\" or \"Forskriftens tittel skal lyde:\". When an act changes a section on two days, all its changes to that section are shown at both.")
COMING_CHANGE_TEXTS = ("What a change means for a kommune, for some of the changes, is written by a language model from the old and the new words. No person has reviewed it, and "
                       "it is left out as soon as the words it rests on change. What to find out and the ways to go are proposals: people decide.")
COMING_STATEMENTS = {"link_class": "asserted", "review_status": None,
                     "meaning": "the part, the act and the day are named together by Lovdata's own note or header. That a change touches a possible duty rests on unreviewed "
                                "candidates, and the texts are a language model's and carry their own mark"}
COMING_ON = ("kommune", "fylkeskommune")
_COMING_ROW = ("id", "part", "section_id", "stands_under", "change", "timing", "decided_by", "note", "change_itself", "wording_by", "wording_cut", "duty", "duty_levels", "duty_sections")
_COMING_TEXT = ("id", "title", "what", "clarify", "choice", "written_on", "generated_by", "review_status", "mark")


def coming_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("coming_change", "document") + (("change_text",) if _has_table(db, "change_text") else ())


def coming_caveats(db: sqlite3.Connection) -> tuple[str, ...]:
    return (COMING_CHANGES_ARE, COMING_CHANGES_MISS, COMING_CHANGES_DUTY, COMING_CHANGES_WORDS) + ((COMING_CHANGE_TEXTS,) if _has_table(db, "change_text") else ())


def _change_text(row: Mapping[str, Any]) -> dict[str, Any]:
    return {k: json.loads(row[k]) if k in ("clarify", "choice", "generated_by") and row[k] is not None else row[k] for k in _COMING_TEXT}


def coming_changes_of(db: sqlite3.Connection, document_id: str | None = None) -> list[dict[str, Any]]:
    """What is about to change, one entry for each document, act and day, soonest first; those without a day come last. ``words`` of a part says how many
    changes the act's own words are held for; the words themselves are in ``coming_words_of``."""
    texts = {(r["document_id"], r["act_id"], r["date"]): _change_text(r) for r in db.execute("SELECT * FROM \"change_text\" WHERE kind = 'change_brief'")} if _has_table(db, "change_text") else {}
    where, args = ("WHERE c.document_id = ?", (document_id,)) if document_id else ("", ())
    found: dict[tuple[str, str | None, str | None], dict[str, Any]] = {}
    for r in db.execute('SELECT c.*, d.kind, d.title, d.short_title, d.eli, s.number, s.title AS section_title, s.ordinal FROM "coming_change" AS c JOIN "document" AS d ON d.id = c.document_id '
                        f'LEFT JOIN "section" AS s ON s.id = c.section_id {where} ORDER BY c.date IS NULL, c.date, d.kind = \'forskrift\', c.document_id, c.act_id, s.ordinal IS NOT NULL, s.ordinal, c.id', args):
        key = (r["document_id"], r["act_id"], r["date"])
        entry = found.setdefault(key, {"document_id": r["document_id"], "kind": r["kind"], "title": r["title"], "short_title": r["short_title"], "eli": r["eli"], "date": r["date"],
                                       "act_id": r["act_id"], "act_title": r["act_title"], "act_in_build": bool(r["act_in_build"]), "levels": [], "parts": [], "text": texts.get(key)})
        entry["parts"].append({**{k: r[k] for k in _COMING_ROW}, "wording_cut": bool(r["wording_cut"]), "duty_levels": json.loads(r["duty_levels"]), "duty_sections": json.loads(r["duty_sections"]),
                               "number": r["number"], "section_title": r["section_title"], "words": len(json.loads(r["wording"]))})
    for entry in found.values():
        entry["levels"] = sorted({level for part in entry["parts"] if part["duty"] for level in part["duty_levels"]})
    return list(found.values())


def coming_words_of(db: sqlite3.Connection, document_id: str | None = None) -> dict[str, list[dict[str, Any]]]:
    """The act's own words for each coming change that has them, by the change's id."""
    where, args = ("AND document_id = ?", (document_id,)) if document_id else ("", ())
    return {r["id"]: json.loads(r["wording"]) for r in db.execute(f'SELECT id, wording FROM "coming_change" WHERE wording_by IS NOT NULL {where} ORDER BY id', args)}


def coming_totals(entries: list[dict[str, Any]]) -> dict[str, Any]:
    dated = [e for e in entries if e["date"]]
    return {"changes": len(entries), "documents": len({e["document_id"] for e in entries}), "dated": len(dated), "dates": len({e["date"] for e in dated}),
            **{f"on_{level}": sum(level in e["levels"] for e in entries) for level in COMING_ON}, **{f"dated_on_{level}": sum(level in e["levels"] for e in dated) for level in COMING_ON}}


def coming_patterns_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """What a language model sees across several of the changes it has written about."""
    if not _has_table(db, "change_text"):
        return []
    return [{**_change_text(r), "briefs": json.loads(r["rests_on"])} for r in db.execute("SELECT * FROM \"change_text\" WHERE kind = 'change_pattern' ORDER BY id")]


def coming_changes(request: Request) -> Answer:
    """Laws and central regulations that are about to change, by date (issue #568)."""
    on = request.get("on")
    if on is not None and on not in COMING_ON:
        raise ApiError(400, "on must be one of: " + ", ".join(COMING_ON))
    start, every = _offset(request), coming_changes_of(request.db)
    rows = [e for e in every if on in e["levels"]] if on else every
    return Answer(rows[start: start + request.limit], coming_tables(request.db), statements=COMING_STATEMENTS, caveats=coming_caveats(request.db),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if start + request.limit < len(rows) else None, **coming_totals(every), "patterns": coming_patterns_of(request.db)})


def document_coming_changes(request: Request) -> Answer:
    """What is about to change in one law or regulation, with the acts' own words."""
    document = request.one("document", request.path_args["id"])["id"]
    words = coming_words_of(request.db, document)
    rows = coming_changes_of(request.db, document)
    for entry in rows:
        for part in entry["parts"]:
            part["wording"] = words.get(part["id"], [])
    return Answer(rows, coming_tables(request.db), statements=COMING_STATEMENTS, caveats=coming_caveats(request.db))


SERVICE_AREAS_ARE = ("A service area is a group of services a kommune provides, such as barnehage or barnevern. The link from a section of a law to a "
                     "service area is written by this project: the section that sets up the service, and the age group it is for. No person who "
                     "knows the field has gone through the links; each is a draft for a person to judge. A service area rests on many provisions. "
                     "Those linked are the section of the age group and the sections the project's draft service types in the area are read from, "
                     "each with its role; the figures belong to the area, and so stand beside each of them.")
SERVICE_FIGURES = ("The figures are for the whole service area, not for the section: nothing here says what one provision costs. They are the kommuner's "
                   "accounts for the latest year in SSB's KOSTRA (the kommune with its enterprises), not budgets, and the users SSB counts. A national "
                   "figure is the sum of the kommuner that have a figure; SSB withholds small counts for single kommuner, so the sum can be lower "
                   "than SSB's own figure for the country, and each sum says how many kommuner are in it. Kroner per user is worked out over the "
                   "kommuner that have both. What the state spends, what households pay outside the kommune's accounts, and the fylkeskommuner are "
                   "not here. A kommune's grant from the state and its taxes are not earmarked, so nothing says who in the end pays for a service area.")
CURATED = {"link_class": "curated", "review_status": "unreviewed", "method": "written by the project (ogl_ontology.groups)",
           "meaning": "the link from a section to a service area is this project's own and is not reviewed; the figures are SSB's"}
SERVICE_TABLES = ("service_area_link", "service_area_cost")


def _has_service_areas(db: sqlite3.Connection) -> None:
    if not _has_table(db, "service_area_link"):
        raise ApiError(404, "this build has no service areas")


def _area_sections(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """Every section a service area rests on, from one place (issue #225).

    Two curated sources say how an area meets the law: its link (``service_area_link``, the section the age group is set
    against) and the sections its service types are read from (``service_type_basis``, each with a role). Both are drafts.
    Each section is given once, with the roles the service types give it and whether the link stands on it. The link's
    section comes first, then the types' in the order the project wrote them.
    """
    found: dict[str, dict[str, dict[str, Any]]] = {}

    def slot(area: str, section: str) -> dict[str, Any]:
        return found.setdefault(area, {}).setdefault(section, {"section_id": section, "roles": [], "service_type_ids": [], "area_link": False, "outside_service_types": None})

    for row in db.execute('SELECT service_area_id, section_id, outside_service_types FROM "service_area_link" ORDER BY service_area_id, id'):
        entry = slot(row["service_area_id"], row["section_id"])
        entry["area_link"], entry["outside_service_types"] = True, entry["outside_service_types"] or row["outside_service_types"]
    if _has_table(db, "service_type_basis"):
        for row in db.execute('SELECT t.service_area_id, b.service_type_id, b.role, b.section_id FROM "service_type_basis" AS b JOIN "service_type" AS t ON t.id = b.service_type_id '
                              "WHERE t.service_area_id IS NOT NULL AND b.section_id IS NOT NULL AND b.source = 'own' ORDER BY t.service_area_id, t.id, b.ordinal"):
            entry = slot(row["service_area_id"], row["section_id"])
            if row["role"] not in entry["roles"]:
                entry["roles"].append(row["role"])
            if row["service_type_id"] not in entry["service_type_ids"]:
                entry["service_type_ids"].append(row["service_type_id"])
    named = {r["id"]: dict(r) for r in db.execute(
        'SELECT s.id, s.number AS section_number, s.title AS section_title, s.document_id, d.title AS document_title, d.short_title AS document_short_title '
        'FROM "section" AS s JOIN "document" AS d ON d.id = s.document_id WHERE s.id IN (SELECT section_id FROM "service_area_link"'
        + (' UNION SELECT section_id FROM "service_type_basis"' if _has_table(db, "service_type_basis") else "") + ")")}
    return {area: [dict(entry, **{k: v for k, v in named[key].items() if k != "id"}) for key, entry in sections.items() if key in named]
            for area, sections in found.items()}


def _laws_of_areas(db: sqlite3.Connection, sections: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    """The laws a service area's sections stand in, each with how many of the law's sections the project's readers have marked.

    The counts are of the whole law, the same for every kommune: a law can hold more than the area. ``None`` when the build
    has no such candidates, which is not the same as none found. All are unreviewed.
    """
    marked: dict[str, dict[str, int] | None] = {}
    for name, table, where in (("duties", "duty_candidate", "WHERE levels <> 'fylkeskommune'"), ("reporting", "reporting_duty", ""), ("supervision", "supervision_power", "")):
        marked[name] = {r[0]: r[1] for r in db.execute(f'SELECT document_id, COUNT(DISTINCT section_id) FROM "{table}" {where} GROUP BY document_id')} if _has_table(db, table) else None
    found: dict[str, list[dict[str, Any]]] = {}
    for area, entries in sections.items():
        for entry in entries:
            rows = found.setdefault(area, [])
            if not any(r["document_id"] == entry["document_id"] for r in rows):
                rows.append({"document_id": entry["document_id"], "title": entry["document_title"], "short_title": entry["document_short_title"],
                             **{name: None if counts is None else counts.get(entry["document_id"], 0) for name, counts in marked.items()}})
    return found


def service_areas_of(db: sqlite3.Connection, area_id: str | None = None, section_id: str | None = None) -> list[dict[str, Any]]:
    """Service areas whole: the sections each rests on, its links and age groups, and its lines of cost summed over the kommuner.

    With ``section_id``, the areas that rest on that section: through the link or through a service type read from it (issue #225).
    """
    sections = _area_sections(db)
    links = [dict(r) for r in db.execute(
        'SELECT l.*, s.number AS section_number, s.title AS section_title, d.title AS document_title, d.short_title AS document_short_title '
        'FROM "service_area_link" AS l JOIN "section" AS s ON s.id = l.section_id JOIN "document" AS d ON d.id = l.document_id ORDER BY l.service_area_id, l.id')]
    areas: dict[str, dict[str, Any]] = {}
    for link in links:
        if area_id is not None and link["service_area_id"] != area_id:
            continue
        if section_id is not None and not any(e["section_id"] == section_id for e in sections.get(link["service_area_id"], [])):
            continue
        area = areas.setdefault(link["service_area_id"], {"id": link["service_area_id"], "label": link["label"], "level": link["level"],
                                                          "sections": sections.get(link["service_area_id"], []), "links": [], "cost_lines": []})
        area["links"].append({k: link[k] for k in ("id", "group_id", "basis", "section_id", "section_number", "section_title", "document_id", "document_title",
                                                   "document_short_title", "age_rule_section_id", "age_rule_ref", "evidence", "outside_service_types", "no_cost_line_reason", "link_class", "review_status")})
    for key, area in areas.items():
        area["cost_lines"] = [dict(r, functions=json.loads(r["functions"])) for r in map(dict, db.execute('SELECT * FROM "service_area_cost" WHERE service_area_id = ? ORDER BY id', (key,)))]
    laws = _laws_of_areas(db, sections)
    for key, area in areas.items():
        area["laws"] = laws.get(key, [])
    if _has_table(db, "service_type"):
        # The project's own draft description of the services in the area: what a service is and who receives it. Unreviewed.
        for row in map(dict, db.execute('SELECT id, label, level, recipients, legal_bases, generated_by, drafted, service_area_id FROM "service_type" WHERE service_area_id IS NOT NULL ORDER BY id')):
            if row["service_area_id"] in areas:
                row["generated_by"] = json.loads(row["generated_by"])
                areas[row.pop("service_area_id")].setdefault("service_types", []).append(row)
        for area in areas.values():
            area.setdefault("service_types", [])
    return list(areas.values())


def area_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    """The tables an answer about service areas is made of: with service types in the build, their description is in it too."""
    return SERVICE_TABLES + (("service_type", "service_type_basis") if _has_table(db, "service_type") else ())


def _area_caveats(db: sqlite3.Connection, *more: str) -> tuple[str, ...]:
    return (SERVICE_AREAS_ARE, SERVICE_FIGURES) + ((SERVICE_TYPES_ARE,) if _has_table(db, "service_type") else ()) + more


def service_areas(request: Request) -> Answer:
    """Every service area the project has linked to a section, with its figures (value cases 1 and 6, a draft)."""
    _has_service_areas(request.db)
    return Answer(service_areas_of(request.db), area_tables(request.db), statements=CURATED, caveats=_area_caveats(request.db, CURRENT_LAW_ONLY))


def service_area(request: Request) -> Answer:
    _has_service_areas(request.db)
    found = service_areas_of(request.db, area_id=request.path_args["id"])
    if not found:
        raise ApiError(404, f"no service area has the id {request.path_args['id']!r} in this build")
    return Answer(found[0], area_tables(request.db), statements=CURATED, caveats=_area_caveats(request.db))


def section_service_areas(request: Request) -> Answer:
    """The service areas that rest on this section, through the project's link or a service type read from it: none for nearly every section."""
    _has_service_areas(request.db)
    request.one("section", request.path_args["id"])
    return Answer(service_areas_of(request.db, section_id=request.path_args["id"]), area_tables(request.db), statements=CURATED,
                  caveats=_area_caveats(request.db))


KOMMUNE_COST_FIELDS = ("cost_id, region_code, region_name, gross, net, net_share_of_kommune_net_pct, users, net_kroner_per_user, residents, net_kroner_per_resident, "
                       "own_production, purchased_production, transfers, not_in_the_split, user_fees, operating_income")
COST_ELEMENTS = ("The parts of a line are SSB's own figures for the kommune: the kommune's own production, services bought from others, and transfers. "
                 "They do not always add up to SSB's gross figure; what is left over is shown as not split. What users paid is an income and is not "
                 "a part of the gross figure. Net expenditure is SSB's own figure, not worked out here from the others.")


def service_area_kommuner(request: Request) -> Answer:
    """One line of cost of a service area, kommune by kommune, in the order of the kommune's number."""
    _has_service_areas(request.db)
    lines = [r["id"] for r in request.rows('SELECT id FROM "service_area_cost" WHERE service_area_id = ? ORDER BY id', (request.path_args["id"],))]
    if not lines:
        raise ApiError(404, f"no service area with figures has the id {request.path_args['id']!r} in this build")
    line = request.get("line") or lines[0]
    if line not in lines:
        raise ApiError(400, "line must be one of " + ", ".join(lines))
    start = _offset(request)
    rows = request.rows(f'SELECT {KOMMUNE_COST_FIELDS} FROM "service_area_cost_kommune" WHERE cost_id = ? ORDER BY region_code LIMIT ? OFFSET ?', (line, request.limit + 1, start))
    more = len(rows) > request.limit
    return Answer(rows[: request.limit], ("service_area_cost_kommune",), statements=COUNTED_FROM_SSB, caveats=(SERVICE_FIGURES,),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None, "line": line, "lines": lines})


FORECAST_IS = ("The projected residents are SSB's population projection for the age group in the kommune, in three alternatives: main (MMMM), low "
               "national growth (LLML) and high national growth (HHMH). The projected cost is this project's arithmetic, not SSB's and not a forecast "
               "of any budget: the line's net expenditure in the accounting year times projected residents over residents today, at that year's "
               "prices. Prices, wages, how many in the group use the service, and what the kommune decides are all held still. A lower figure is "
               "fewer residents times the same amount; it is not a saving anyone has found. A small kommune's projection is uncertain, and SSB "
               "says so. Where the law sets no age, the age group is the project's planning choice, not the law's: the care lines are set against residents "
               "aged 80 and over, although younger people receive the services too and the cost is for users of all ages. Lines of cost without an "
               "age group have no projection.")
FORECAST_STATEMENTS = {"link_class": "derived", "review_status": None, "method": "unchanged_net_per_resident_in_group",
                       "meaning": "residents as SSB projects them; the cost beside them is worked out by this project and holds everything but the number of residents still"}
FORECAST_TABLES = ("service_area_cost_kommune", "service_area_forecast_kommune", "service_area_cost")
FORECAST_FIELDS = "alternative, year, residents, net_at_unchanged_cost_per_resident, net_change"


def kommune_forecasts_of(db: sqlite3.Connection, where: str = "", args: tuple[Any, ...] = ()) -> dict[tuple[str, str], list[dict[str, Any]]]:
    """The projections per line of cost and kommune, each list by alternative and year."""
    found: dict[tuple[str, str], list[dict[str, Any]]] = {}
    if _has_table(db, "service_area_forecast_kommune"):
        for row in map(dict, db.execute(f'SELECT cost_id, region_code, {FORECAST_FIELDS} FROM "service_area_forecast_kommune" {where} '
                                        "ORDER BY cost_id, region_code, alternative, year", args)):
            found.setdefault((row.pop("cost_id"), row.pop("region_code")), []).append(row)
    return found


def service_area_kommune(request: Request) -> Answer:
    """One kommune's lines of cost in a service area, each with SSB's projection of its age group and the cost carried forward."""
    _has_service_areas(request.db)
    area, code = request.path_args["id"], request.path_args["code"]
    rows = request.rows(f'SELECT k.{KOMMUNE_COST_FIELDS.replace(", ", ", k.")}, c.label, c.year, c.unit, c.group_id, c.residents_year, c.users_label, c.users_year '
                        'FROM "service_area_cost_kommune" AS k JOIN "service_area_cost" AS c ON c.id = k.cost_id WHERE k.service_area_id = ? AND k.region_code = ? '
                        "ORDER BY k.cost_id", (area, code))
    if not rows:
        raise ApiError(404, f"no kommune {code!r} has figures for the service area {area!r} in this build")
    forecasts = kommune_forecasts_of(request.db, "WHERE service_area_id = ? AND region_code = ?", (area, code))
    lines = [dict({k: v for k, v in r.items() if k not in ("region_code", "region_name")}, forecast=forecasts.get((r["cost_id"], code), [])) for r in rows]
    return Answer({"service_area_id": area, "region_code": code, "region_name": rows[0]["region_name"], "lines": lines}, FORECAST_TABLES,
                  statements=FORECAST_STATEMENTS, caveats=(FORECAST_IS, COST_ELEMENTS, SERVICE_FIGURES))


KOMMUNE_IS = ("The key figures are SSB's own (KOSTRA table 12143, the kommune with its enterprises), in per cent of gross operating income, for up to five "
              "years, each beside SSB's figure for the kommuner of the whole country. A year without a figure is one SSB gives none for. SSB keeps the years before "
              "a kommune got a new number under the old one: they are read there, and number_then names the old number. Where the kommune came of a split or a merger the old "
              "number is another area, and those years are empty; earlier_numbers says which it is. The buildings are those the kommune owns: SSB's figure for maintenance per square metre in the operating "
              "accounts (table 12051), beside the country without Oslo, the area (table 11906) and the spending in all in 1,000 kroner (table 12905). The figure per square metre moves when the area does. It does not say what state the buildings are in. The residents are SSB's: registered today, and projected in three alternatives. The "
              "projection of a small kommune is uncertain. Nothing here says whether the kommune's economy is good or bad, or whether it meets the law. "
              "The brief, for the kommuner that have one, is written by a language model from these figures and from named public sources, and nobody has "
              "reviewed it: each statement says whether it is a fact, an analysis or a proposal, and names what it rests on. The outlook is what named "
              "publishers say of the kommune: basis tells how each figure is known, and self_reported is the kommune's own answer, not a finding from "
              "supervision. A sentence of law beside an answer is this project's tie, not reviewed, and does not say that the law is broken. The kommune's own sources are addresses only, found by a program or tipped by a "
              "reader: a kommune without one is one we have found no address for, not one that publishes nothing.")
ROBEK_IS = ("ROBEK is the state's register of kommuner whose budget and loans it controls (kommuneloven chapter 28). The list is one edition of the ministry's page, with its day beside it, read from a copy that is named. A kommune can "
            "have come in or gone out since. SSB's figure for overspending counts the kommune with its enterprises, and the law counts the kommune's own accounts alone, so the figure does not decide whether a kommune belongs in the register.")
STATE_GRANTS_ARE = ("The amounts are the ministry's own (KDD), in 1,000 kroner, from annex 1 to its circular after Stortinget voted the budget. The general grant is money the kommune decides on itself; tax comes besides and is not here. "
                    "The proposal is the government's of October. The ministry then found an error in it, and the correction is a line of its own. What the state hands out during the year is not in the amounts. "
                    "The grant is not compared with this year's, since tasks and tax may have changed.")
KOMMUNE_TABLES = ("kommune_key_figure", "kommune_population", "kommune_buildings", "kommune_earlier_number", "kommune_brief", "kommune_outlook_measure", "kommune_outlook_figure", "kommune_outlook_tie", "robek_register", "robek_kommune", "state_grant_year", "state_grant_kommune", "kommune_source", "kommune_meeting")
_BRIEF_AS_IT_IS = ("written_on", "edited_on", "review_status", "mark")   # not JSON in the table
_BRIEF = ("written_on", "edited_on", "generated_by", "review_status", "mark", "headline", "summary", "changes", "patterns", "decisions", "unsure", "facts")
KOMMUNE_STATEMENTS = {"link_class": "asserted", "review_status": None, "meaning": "figures as SSB gives them; ages are added together to groups by this project. The brief is a language model's and carries its own mark"}


def kommuner_of(db: sqlite3.Connection, code: str | None = None) -> dict[str, dict[str, Any]]:
    """Each kommune as a whole: SSB's key figures of its economy and its residents, today and projected."""
    where, args = ("WHERE region_code = ?", (code,)) if code is not None else ("", ())
    found: dict[str, dict[str, Any]] = {}
    for table, name, fields in (("kommune_key_figure", "key_figures", ("figure", "year", "value", "country", "number_then")), ("kommune_population", "population", ("group_id", "series", "year", "residents"))):
        if not _has_table(db, table):
            continue
        for row in db.execute(f'SELECT * FROM "{table}" {where} ORDER BY region_code, {", ".join(fields[:-1])}', args):
            kommune = found.setdefault(row["region_code"], {"region_code": row["region_code"], "region_name": row["region_name"], "brief": None, "outlook": [], "robek": None, "state_grants": None, "own_sources": [], "meetings": [], "key_figures": [], "population": [], "buildings": [], "earlier_numbers": []})
            kommune[name].append({f: row[f] for f in fields})
    if _has_table(db, "kommune_buildings"):
        for row in db.execute(f'SELECT * FROM "kommune_buildings" {where} ORDER BY region_code, year', args):
            if row["region_code"] in found:
                exact = {"maintenance_per_m2": ssbexact.maintenance, "owned_m2": ssbexact.owned_area, "maintenance_1000_kr": ssbexact.maintenance_spending}
                found[row["region_code"]]["buildings"].append({
                    **{f: row[f] for f in ("year", "maintenance_per_m2", "maintenance_per_m2_without_oslo", "owned_m2", "maintenance_1000_kr", "number_then")},
                    "exact": {f: of(row["number_then"] or row["region_code"], row["year"], row[f])["url"] if row[f] is not None else None for f, of in exact.items()}})
    if _has_table(db, "kommune_earlier_number"):
        for row in db.execute(f'SELECT * FROM "kommune_earlier_number" {where} ORDER BY region_code, changed_on DESC, old_code', args):
            if row["region_code"] in found:
                found[row["region_code"]]["earlier_numbers"].append({f: row[f] for f in ("old_code", "old_name", "changed_on", "how")})
    if _has_table(db, "kommune_brief"):
        for row in db.execute(f'SELECT * FROM "kommune_brief" {where} ORDER BY region_code', args):
            if row["region_code"] in found:
                found[row["region_code"]]["brief"] = {**{f: row[f] if f in _BRIEF_AS_IT_IS else json.loads(row[f]) for f in _BRIEF},
                                                      "council_unread": json.loads(row["council_unread"]) if row["council_unread"] else None}
    if _has_table(db, "kommune_outlook_figure"):
        ties: dict[str, list[dict[str, Any]]] = {}
        for row in db.execute('SELECT t.*, d.title AS document_title, d.short_title AS document_short_title FROM "kommune_outlook_tie" AS t LEFT JOIN "document" AS d ON d.id = t.document_id ORDER BY t.ordinal'):
            ties.setdefault(row["measure_id"], []).append({**{f: row[f] for f in ("kind", "quote", "document_id", "document_title", "document_short_title", "section_id", "section_number", "url", "review_status")}, "answers": json.loads(row["answers"])})
        measures = {row["id"]: {f: json.loads(row[f]) if f in ("answers", "country") else row[f] for f in ("id", "topic", "label", "asked", "basis", "publisher", "page", "unit", "note", "covers", "country", "attention", "answers")}
                    for row in db.execute('SELECT * FROM "kommune_outlook_measure" ORDER BY ordinal')}
        for row in db.execute(f'SELECT f.* FROM "kommune_outlook_figure" AS f JOIN "kommune_outlook_measure" AS m ON m.id = f.measure_id {where.replace("region_code", "f.region_code")} ORDER BY f.region_code, m.ordinal, f.period', args):
            if row["region_code"] not in found:
                continue
            outlook, measure = found[row["region_code"]]["outlook"], measures[row["measure_id"]]
            if not outlook or outlook[-1]["id"] != measure["id"]:
                outlook.append({**measure, "figures": [], "ties": ties.get(measure["id"], [])})
            outlook[-1]["figures"].append({f: row[f] for f in ("period", "value", "text", "mark", "url")})
    if _has_table(db, "robek_register") and _has_table(db, "robek_kommune"):
        register = {k: v for k, v in dict(db.execute('SELECT * FROM "robek_register"').fetchone()).items() if k != "id"}
        listed = {row["region_code"]: row for row in db.execute('SELECT * FROM "robek_kommune"')}
        for key, kommune in found.items():   # a kommune that is not in the register has listed false, with the same day
            row = listed.get(key)
            notice = {"grounds": json.loads(row["grounds"]), **{f: row[f] for f in ("notice_dated", "notice_publisher", "notice_url")}} if row is not None and row["notice_url"] else None
            kommune["robek"] = {**register, "listed": row is not None, "notice": notice}
    if _has_table(db, "state_grant_year") and _has_table(db, "state_grant_kommune"):
        year = dict(db.execute('SELECT * FROM "state_grant_year"').fetchone())
        whole = {k: year.pop(k) for k in stategrants.AMOUNTS}
        for row in db.execute(f'SELECT * FROM "state_grant_kommune" {where} ORDER BY region_code', args):
            if row["region_code"] in found:
                found[row["region_code"]]["state_grants"] = {**year, **{k: row[k] for k in stategrants.AMOUNTS}, "all_kommuner": whole}
    if _has_table(db, "kommune_source"):
        for row in db.execute(f'SELECT * FROM "kommune_source" {where} ORDER BY region_code, kind', args):
            if row["region_code"] in found:
                found[row["region_code"]]["own_sources"].append({f: row[f] for f in ("kind", "url", "found_on", "read_on", "stopped_by", "review_status")})
    if _has_table(db, "kommune_meeting"):
        for row in db.execute(f'SELECT * FROM "kommune_meeting" {where} ORDER BY region_code, ordinal', args):
            if row["region_code"] in found:
                found[row["region_code"]]["meetings"].append({**{f: row[f] for f in ("kind", "body", "held_on", "starts_at", "url", "matters_listed", "read_on")}, "matters": json.loads(row["matters"])})
    return found


def kommune(request: Request) -> Answer:
    """One kommune as a whole: key figures of its economy and its residents."""
    code = request.path_args["code"]
    found = kommuner_of(request.db, code)
    if code not in found:
        raise ApiError(404, f"no kommune {code!r} has figures of its own in this build")
    caveats = (KOMMUNE_IS, *((ROBEK_IS,) if found[code]["robek"] else ()), *((STATE_GRANTS_ARE,) if found[code]["state_grants"] else ()))
    return Answer(found[code], KOMMUNE_TABLES, statements=KOMMUNE_STATEMENTS, caveats=caveats)


COUNTRY_RULES_ARE = ("The counts are of sections, each counted once however many readers found it: both lists of possible duties (/v1/duties and /v1/more-duties) are added together, so they are higher "
                     "than those of /v1/ministries, which has the first list only. They bind kommuner, fylkeskommuner or both. A program or an AI model found the sections, nobody has reviewed them, and "
                     "duties are missing. Requirements in circulars are counted apart and only for the few circulars that are read. A count says how many there are, not how heavy they are or what they cost. "
                     "The changes per year are read from the notes under the sections that stand today, so a section that is gone is not there: the older the year, the more is missing.")
COUNTRY_ECONOMY_IS = ("The key figures and the figure for the whole country are SSB's own (KOSTRA table 12143). How many kommuner are below zero, the medians, the groups of size and the sums over kommuner are this "
                      "project's arithmetic on SSB's figures, over the kommuner that have a figure; how many they are is beside each. A single year says little about a kommune. Nothing here is a ranking, and no "
                      "limit is set for what is good or bad.")
COUNTRY_SERVICES_ARE = ("What the kommuner spent on the services that a law or regulation says they must have, added from each kommune's accounts (SSB table 12367). It is the cost of the whole service and not what the rules cause: "
                        "the law requires the service and does not set what it is to cost. Each KOSTRA function is counted once, and whole. A model wrote which sections a service rests on and which functions pay for it, and nobody has "
                        "reviewed it. A function that is not tied to a section can be required by law too. Gross amounts can count a service twice when one kommune buys it from another. Fylkeskommuner, interest and the settlement of pension costs between years are not in it.")
COUNTRY_BRIEF_IS = ("The summary is written by a language model from these figures and from named public sources, and nobody has reviewed it: each statement says whether it is a fact, an analysis or a "
                    "proposal, and names what it rests on.")
COUNTRY_STATEMENTS = {"link_class": "derived", "review_status": None,
                      "meaning": "counts and sums this project makes of the build's own rows; the sections counted are unreviewed candidates, and the brief is a language model's and carries its own mark"}


def country_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return tuple(t for t in (*country.TABLES, countrybrief.KIND, qualityoflife.TABLE) if _has_table(db, t))


def country_caveats(db: sqlite3.Connection) -> tuple[str, ...]:
    said = ((COUNTRY_RULES_ARE, "duty_candidate"), (REQUIREMENTS_ARE, "circular_requirement"), (COUNTRY_ECONOMY_IS, "kommune_key_figure"), (ROBEK_IS, "robek_register"), (COUNTRY_SERVICES_ARE, "kommune_function_spending"), (FORECAST_IS, "service_area_forecast_kommune"),
            (COUNTRY_BRIEF_IS, countrybrief.KIND), (QUALITY_IS, qualityoflife.TABLE))
    return tuple(words for words, table in said if _has_table(db, table))


def country_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The whole country: what ``ogl_publish.country`` adds up, and the summary a model wrote of it, or None."""
    row = db.execute(f'SELECT * FROM "{countrybrief.KIND}"').fetchone() if _has_table(db, countrybrief.KIND) else None
    brief = {f: row[f] if f in _BRIEF_AS_IT_IS else json.loads(row[f]) for f in _BRIEF} if row else None
    refused = (manifest_of(db)["notes"].get(countrybrief.KIND) or {}).get("refused")
    return {"brief": brief, "brief_left_out": bool(refused) and brief is None, **country.country_of(country.rows_of(db)), "quality": qualityoflife.country(quality_rows(db))}


def whole_country(request: Request) -> Answer:
    """The rules on kommuner and the economy of all of them, added up."""
    return Answer(country_of(request.db), country_tables(request.db), statements=COUNTRY_STATEMENTS, caveats=country_caveats(request.db))


SIDE_BY_SIDE_IS = ("One row per kommune in the order of its number, never by its figures. The residents are SSB's: registered in the first year, and SSB's main "
                   "alternative in the last. The spending is SSB's net figure (table 12367) for each line of cost, and the amount per resident is that figure divided "
                   "by the residents of the line's age group, by this project. Which kommuner a page calls alike follows from limits the page states and the reader "
                   "can move; it is no classification of SSB's. A difference in spending is not waste and not quality: need, distances, wages and how accounts are "
                   "kept count too. The projection of a small kommune is uncertain.")
SIDE_BY_SIDE_TABLES = ("kommune_population", "service_area_cost", "service_area_cost_kommune", "service_area_link")
SIDE_BY_SIDE_GROUPS, SIDE_BY_SIDE_TO = ("all", "19-66", "80+"), "2040"
_ANY = "0000"  # stands for the kommune in an address until the reader's page puts in the number


def side_by_side_of(db: sqlite3.Connection) -> dict[str, Any]:
    """Every kommune beside the others: residents today and in 2040, and what each line of cost came to (issue #592)."""
    rows: dict[str, dict[str, Any]] = {}
    first = None
    for r in db.execute("SELECT * FROM kommune_population WHERE series = 'registered' OR (series = 'MMMM' AND year = ?) ORDER BY region_code", (SIDE_BY_SIDE_TO,)):
        group = r["group_id"].removeprefix("group:age:")
        if group not in SIDE_BY_SIDE_GROUPS:
            continue
        row = rows.setdefault(r["region_code"], {"region_code": r["region_code"], "region_name": r["region_name"], "residents": {g: [None, None] for g in SIDE_BY_SIDE_GROUPS}, "spending": {}})
        row["residents"][group][r["series"] == "MMMM"] = r["residents"]
        first = r["year"] if r["series"] == "registered" else first
    chosen_by_us = {tuple(r) for r in db.execute("SELECT DISTINCT service_area_id, group_id FROM service_area_link WHERE basis = 'not_age_limited'")}
    lines = []
    for line in db.execute("SELECT * FROM service_area_cost ORDER BY id"):
        functions, group = json.loads(line["functions"]), (line["group_id"] or "").removeprefix("group:age:")
        lines.append({**{f: line[f] for f in ("id", "label", "group_id", "year", "residents_year")}, "planning_group": (line["service_area_id"], line["group_id"]) in chosen_by_us,
                      "exact": {"net": _for_any(ssbexact.spending(_ANY, functions, "net", line["year"], 0)), "residents": _for_any(ssbexact.residents(_ANY, group, line["residents_year"], 0)) if group and line["residents_year"] else None}})
    for r in db.execute("SELECT region_code, cost_id, net, net_kroner_per_resident FROM service_area_cost_kommune ORDER BY region_code, cost_id"):
        if r["region_code"] in rows:
            rows[r["region_code"]]["spending"][r["cost_id"]] = [r["net"], r["net_kroner_per_resident"]]
    exact = {g: [_for_any(ssbexact.residents(_ANY, g, first, 0)), _for_any(ssbexact.residents(_ANY, g, SIDE_BY_SIDE_TO, 0, "MMMM"))] for g in SIDE_BY_SIDE_GROUPS} if first else {}
    return {"kommuner": list(rows.values()), "from": first, "to": SIDE_BY_SIDE_TO, "lines": lines, "exact": exact}


def _for_any(part: Mapping[str, Any] | None) -> str | None:
    """The address of one figure with ``{code}`` where the kommune's number stands."""
    return part["url"].replace("=" + _ANY + "&", "={code}&", 1) if part else None


def kommuner(request: Request) -> Answer:
    """Every kommune beside the others, in the order of its number."""
    whole = side_by_side_of(request.db)
    return Answer(whole.pop("kommuner"), SIDE_BY_SIDE_TABLES, page=whole, statements=COUNTED_FROM_SSB, caveats=(SIDE_BY_SIDE_IS,))


PRODUCTION_IS = ("Running cost is what the kommune spent on producing the service in the accounting year: its own production and what it bought in place of it "
                 "(SSB's KOSTRA, table 12367, the kommune with its enterprises). Those two are never taken to be more than SSB's gross running expenditure less transfers "
                 "(AGD10 less AG34), so that what the kommune and its enterprises sell to each other is not counted twice. Payouts to people stand apart and are not in it. "
                 "Refunds from the state, fylkeskommuner and other kommuner (AG9) are not taken off, and are given beside it: a kommune that runs a service "
                 "for its neighbours and is paid back has the whole service in its running cost. The refunds are not a part of the running cost: they can be refunds of "
                 "what was paid out, and then larger than it. Which KOSTRA functions make "
                 "up a service, what is a payout and what is counted, is this project's own list, and nobody who knows the field has reviewed it. The "
                 "cost of administration is shown by itself and is not spread over the services, so what a service costs in full is higher. The "
                 "national figure is the sum of the kommuner whose payouts are known.")
PRODUCTION_COMPARED = ("Kroner per unit is running cost divided by what SSB counts. It says nothing of whether the service is good, whether people got what "
                       "they have a right to, or how long they waited. It moves with what the users need, with how the kommune books its costs and with how small "
                       "it is. The comparison is the middle half of the kommuner of about the same size (under 5 000, 5 000 to 19 999, and 20 000 residents "
                       "or more) that have at least 20 units; nothing is ranked, and a lower figure is not a saving anyone has found.")
PRODUCTION_TABLES = ("service_production", "service_production_kommune", "service_production_spread")
PRODUCTION_STATEMENTS = {"link_class": "curated", "review_status": "unreviewed", "method": "written by the project (ogl_ontology.groups.production)",
                         "meaning": "the figures are SSB's; what belongs to a service, what is a payout and what is counted is this project's own and is not reviewed"}


def service_production_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Every service in the list's order, with the comparison for each size of kommune beside it."""
    spread: dict[str, dict[str, Any]] = {}
    for row in map(dict, db.execute('SELECT * FROM "service_production_spread" ORDER BY production_id, size')):
        spread.setdefault(row.pop("production_id"), {})[row.pop("size")] = row
    return [dict(r, functions=json.loads(r["functions"]), tables=json.loads(r["tables"]), spread=spread.get(r["id"], {}))
            for r in map(dict, db.execute('SELECT * FROM "service_production" ORDER BY ordinal'))]


def service_production_kommuner_of(db: sqlite3.Connection, code: str | None = None) -> dict[str, dict[str, Any]]:
    where, args = ("WHERE k.region_code = ?", (code,)) if code is not None else ("", ())
    found: dict[str, dict[str, Any]] = {}
    for row in map(dict, db.execute('SELECT k.* FROM "service_production_kommune" AS k JOIN "service_production" AS s ON s.id = k.production_id '
                                    f"{where} ORDER BY k.region_code, s.ordinal", args)):
        code, name, size = row.pop("region_code"), row.pop("region_name"), row.pop("size")
        found.setdefault(code, {"region_code": code, "region_name": name, "size": size, "lines": []})["lines"].append(row)
    return found


def _has_production(db: sqlite3.Connection) -> None:
    if not _has_table(db, "service_production"):
        raise ApiError(404, "this build has no figures for what services cost to run")


def service_production(request: Request) -> Answer:
    """What each service costs the kommuner to run, apart from what they pay out, against how much it delivers."""
    _has_production(request.db)
    return Answer(service_production_of(request.db), PRODUCTION_TABLES, statements=PRODUCTION_STATEMENTS, caveats=(PRODUCTION_IS, PRODUCTION_COMPARED))


def service_production_kommune(request: Request) -> Answer:
    """The same for one kommune."""
    _has_production(request.db)
    code = request.path_args["code"]
    found = service_production_kommuner_of(request.db, code)
    if code not in found:
        raise ApiError(404, f"no kommune {code!r} has figures for what its services cost to run in this build")
    return Answer(found[code], PRODUCTION_TABLES, statements=PRODUCTION_STATEMENTS, caveats=(PRODUCTION_IS, PRODUCTION_COMPARED))


COUNTED_FROM_SSB = {"link_class": "asserted", "review_status": None, "meaning": "figures from SSB's KOSTRA tables, put on the lines of cost the project has defined from KOSTRA functions"}
SERVICE_TYPES_ARE = ("A service type is a kind of service a kommune, fylkeskommune or state body provides, written down by a language model, from the text of the law or in another source: "
                     "who receives it, and the sections it is read from, each with a role (the right, the duty, who is responsible). The list is one, made from several "
                     "sources, and each service names its own: this project's reading of the laws, Regel-IDE's list of kommune services, and the state bodies' and some kommuner's own pages, read by this project's model. AI wrote them all. The state services are those a model "
                     "took to be the most used, with no figures for use behind it. An entry of this project names the model and the day; "
                     "Regel-IDE does not name its model. A language model has read which entries are the same service. No person who knows the field has gone through it, and no lawyer has judged an entry: it is a draft "
                     "for a person to go through, not an overview of what kommuner or the state must provide. It is not complete: only some laws were gone "
                     "through, and not every service of those laws has an entry. Some entries rest on a central regulation, and what kommuner offer of their own accord has no legal basis here. The registered services "
                     "beside an entry are those a kommune has put in Felles datakatalog; that they belong to the entry is this project's reading, "
                     "not reviewed and not stated by the kommune. A basis whose section is not in the data is not thereby repealed. The description of "
                     "a service type is quoted word for word from the law or a central regulation; where the law no more than names the service, from a "
                     "page of a public body, or a language model wrote it, and it says so. Nobody has reviewed which sentences were picked, or what the model wrote.")
CATALOGUE_IS = ("A catalogue service is what a public body itself has registered in Felles datakatalog (data.norge.no): the name of the service and "
                "the body responsible. Nearly none of them state a legal basis, and none is made up here. The few that do are reporting forms; "
                "their bases are shown with the forms from Oppgaveregisteret. The catalogue is not a full list of public services: a body that "
                "has registered nothing is not in it, and most entries are digital services registered through Altinn. For the services kommuner "
                "have registered, this project has written down which of its draft service types each belongs to, or why it has none: that is the "
                "project's reading, not reviewed and not in the catalogue. Few kommuner have registered any. An entry for which the catalogue "
                "names no responsible body is left out and not counted; build.notes.services.catalogue_services_left_out says how many.")
SERVICE_TYPE_TABLES = ("service_type", "service_type_source", "service_type_basis", "service_type_description", "service_type_catalogue_service", "catalogue_service", "section", "chapter", "document")
BASIS_ROW = ('SELECT b.service_type_id, b.ordinal, b.role, b.source, b.ref, b.section_id, b.document_id, b.in_build, s.number AS section_number, s.title AS section_title, s.chapter_id, '
             'd.title AS document_title, d.short_title AS document_short_title FROM "service_type_basis" AS b '
             'LEFT JOIN "section" AS s ON s.id = b.section_id LEFT JOIN "document" AS d ON d.id = b.document_id')


def service_type_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return SERVICE_TYPE_TABLES + tuple(t for t in ("service_type_state", "service_type_kommune", "model_text") if _has_table(db, t))


def _has_services(db: sqlite3.Connection) -> None:
    if not _has_table(db, "service_type"):
        raise ApiError(404, "this build has no service types")


def _chapters_of(bases: list[dict[str, Any]], sections: Mapping[str, list[dict[str, Any]]],
                 chapters: Mapping[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """The chapters a service type's sections stand in, each with every section of the chapter, as Lovdata's pack orders them (issue #157).

    A chapter comes once, in the order of the first basis that stands in it. The sections that stand in no chapter of the law
    come as one group with ``outside_chapters`` true and no number or title. A section of the chapter that the service type is
    read from carries the roles the project gives it; every other section carries none, and no role is guessed for it.
    """
    out: dict[str, dict[str, Any]] = {}
    for basis in bases:
        chapter_id = basis["chapter_id"]
        if not chapter_id or chapter_id not in chapters:
            continue
        if chapter_id not in out:
            chapter = chapters[chapter_id]
            # The law graph puts the sections no heading of the source gathers under a chapter of its own, "chapter:{lov id}:0"
            # titled "Uten kapittel". It is no chapter of the law and is never shown as one.
            outside = chapter_id.endswith(":0") and chapter["number"] == "0"
            out[chapter_id] = {"id": chapter_id, "document_id": chapter["document_id"], "number": None if outside else chapter["number"],
                               "title": None if outside else chapter["title"], "outside_chapters": outside,
                               "sections": [dict(s, basis_roles=[]) for s in sections.get(chapter_id, [])]}
        for section in out[chapter_id]["sections"]:
            if section["id"] == basis["section_id"] and basis["role"] not in section["basis_roles"]:
                section["basis_roles"].append(basis["role"])
    return list(out.values())


def _descriptions_of(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """What each service type is, each passage with the sections it is quoted from or rests on (issue #450)."""
    if not _has_table(db, "service_type_description"):
        return {}
    rows = [dict(r, passages=json.loads(r["passages"]), left_out=json.loads(r["left_out"]), chosen_by=json.loads(r["generated_by"]), chosen_on=r["written_on"], generated_by=None, written_on=None, mark=None)
            for r in map(dict, db.execute('SELECT * FROM "service_type_description"'))]
    # What a model wrote stands in model_text alone, where it has passed the gate; with no such row there is nothing to show.
    written = {r["id"]: r for r in map(dict, db.execute('SELECT * FROM "model_text" WHERE kind = \'description\''))} if _has_table(db, "model_text") else {}
    for r in rows:
        r["below"] = None
        if text := written.get(r["model_text_id"]):
            of_model = {"passages": [{"text": c["text"], "section_ids": list(dict.fromkeys(x["section_id"] for x in c["citations"]))} for c in json.loads(text["claims"])],
                        "generated_by": json.loads(text["generated_by"]), "written_on": text["written_on"], "mark": text["mark"]}
            # Under a public body's words a model's text is a description of its own, with its own mark: the two are never one text (issue #454).
            r |= {"below": {"source_type": "model", **of_model}} if r["source_type"] == "public_body" else of_model
    named = _named_sections(db, {s for r in rows for d in (r, r["below"] or {"passages": []}) for p in d["passages"] for s in p["section_ids"]})

    def with_sections(passages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{"text": p["text"], "sections": [named[s] for s in p["section_ids"]], "source": p.get("source")} for p in passages]

    return {r.pop("service_type_id"): dict(r, passages=with_sections(r["passages"]), below=r["below"] and dict(r["below"], passages=with_sections(r["below"]["passages"]))) for r in rows}


def _named_sections(db: sqlite3.Connection, wanted: set[str]) -> dict[str, dict[str, Any]]:
    """The sections a text names, each with the number, title and document a reader needs to find it."""
    ids, named = sorted(wanted), {}
    for start in range(0, len(ids), 500):
        part = ids[start:start + 500]
        named.update((r["section_id"], r) for r in map(dict, db.execute(
            'SELECT s.id AS section_id, s.number AS section_number, s.title AS section_title, s.document_id, d.title AS document_title, d.short_title AS document_short_title '
            f'FROM "section" AS s LEFT JOIN "document" AS d ON d.id = s.document_id WHERE s.id IN ({", ".join("?" * len(part))})', part)))
    return named


def _reasoning_of(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """Why each service type rests on its sections, by the id of the text (issue #455): the claims that passed the gate, each with its sections."""
    if not _has_table(db, "model_text"):
        return {}
    texts = {r["id"]: r for r in map(dict, db.execute('SELECT m.* FROM "model_text" AS m JOIN "service_type" AS t ON t.reasoning_text_id = m.id'))}
    claims = {k: [(c["text"], list(dict.fromkeys(x["section_id"] for x in c["citations"]))) for c in json.loads(r["claims"])] for k, r in texts.items()}
    named = _named_sections(db, {s for rows in claims.values() for _, ids in rows for s in ids})
    return {k: {"claims": [{"text": text, "question": text.endswith("?"), "sections": [named[s] for s in ids]} for text, ids in claims[k]],
                "generated_by": json.loads(r["generated_by"]), "written_on": r["written_on"], "review_status": r["review_status"], "mark": r["mark"]} for k, r in texts.items()}


_SOURCE_LISTS = ("recipients", "generated_by", "placed_by")
_SOURCE_YES = ("under_law", "basis_unsure")


def _sources_of(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """Where each service comes from: one row for each source of it, this project's own first (issue #866)."""
    found: dict[str, list[dict[str, Any]]] = {}
    for r in map(dict, db.execute('SELECT * FROM "service_type_source" ORDER BY service_type_id, ordinal')):
        found.setdefault(r.pop("service_type_id"), []).append({**{k: v for k, v in r.items() if k != "ordinal"}, **{k: json.loads(r[k]) if r[k] else None for k in _SOURCE_LISTS},
                                                               **{k: None if r[k] is None else bool(r[k]) for k in _SOURCE_YES}})
    return found


def _state_of(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """What only a service of the state has, by service: the body, its ministry, and how well each section fits."""
    if not _has_table(db, "service_type_state"):
        return {}
    return {r.pop("service_type_id"): {**r, **{k: r[k] and json.loads(r[k]) for k in ("ministry_source", "fits", "left_out", "generated_by")}} for r in map(dict, db.execute('SELECT * FROM "service_type_state"'))}


def _kommune_sites_of(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """What a model found on the kommuner's own websites, by service: how many of those it read have a page, and how well each section fits. The pages are an answer of their own."""
    if not _has_table(db, "service_type_kommune"):
        return {}
    return {r.pop("service_type_id"): {**{k: v for k, v in r.items() if k != "pages"}, "pages": len(json.loads(r["pages"])), **{k: json.loads(r[k]) for k in ("fits", "left_out", "generated_by")}}
            for r in map(dict, db.execute('SELECT * FROM "service_type_kommune"'))}


def kommune_pages_of(db: sqlite3.Connection) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    """The pages on the kommuner's own websites a model found a service on: by service, and by kommune."""
    of_service: dict[str, list[dict[str, Any]]] = {}
    of_kommune: dict[str, list[dict[str, Any]]] = {}
    for r in db.execute('SELECT k.service_type_id, k.pages, k.generated_by, k.written_on, k.review_status, t.label, t.field FROM "service_type_kommune" AS k JOIN "service_type" AS t ON t.id = k.service_type_id ORDER BY t.label, t.id'):
        pages, made = json.loads(r["pages"]), {"generated_by": json.loads(r["generated_by"]), "written_on": r["written_on"], "review_status": r["review_status"]}
        if pages:
            of_service[r["service_type_id"]] = [{**p, **made} for p in pages]
        for p in pages:
            services = of_kommune.setdefault(p["kommune_code"], [])
            if not services or services[-1]["id"] != r["service_type_id"]:
                services.append({"id": r["service_type_id"], "label": r["label"], "field": r["field"], "pages": [], **made})
            services[-1]["pages"].append({"title": p["title"], "url": p["url"]})
    return of_service, of_kommune


def service_types_of(db: sqlite3.Connection, where: str = "", args: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Service types whole, each with what it is, the sections it is read from, in the order the project wrote them, and the chapters those
    sections stand in with all their sections (issue #157). A service of the state has ``state`` and no chapters: its chapters are often a hundred sections long."""
    bases: dict[str, list[dict[str, Any]]] = {}
    state, sites = _state_of(db), _kommune_sites_of(db)
    for row in map(dict, db.execute(BASIS_ROW + " ORDER BY b.service_type_id, b.ordinal")):
        bases.setdefault(row.pop("service_type_id"), []).append(dict(row, in_build=bool(row["in_build"])))
    for service, said in (*state.items(), *sites.items()):
        fits = {f["ref"]: {k: f[k] for k in ("fit", "fit_note", "checked_by")} for f in said.pop("fits")}
        bases[service] = [{**b, **fits.get(b["ref"], {})} for b in bases.get(service, [])]
    chapter_ids = sorted({b["chapter_id"] for service, rows in bases.items() if service not in state for b in rows if b["chapter_id"]})
    chapters: dict[str, dict[str, Any]] = {}
    sections: dict[str, list[dict[str, Any]]] = {}
    for start in range(0, len(chapter_ids), 500):
        part = chapter_ids[start:start + 500]
        marks = ", ".join("?" * len(part))
        chapters.update((r["id"], r) for r in map(dict, db.execute(f'SELECT id, document_id, number, title FROM "chapter" WHERE id IN ({marks})', part)))
        for r in map(dict, db.execute(f'SELECT id, chapter_id, number, title FROM "section" WHERE chapter_id IN ({marks}) ORDER BY document_id, ordinal', part)):
            sections.setdefault(r.pop("chapter_id"), []).append(r)
    registered: dict[str, list[dict[str, Any]]] = {}
    for row in map(dict, db.execute('SELECT t.service_type_id, c.id, c.title, c.authority_name, c.catalogue_page, t.generated_by AS read_by, t.written_on AS read_on FROM "service_type_catalogue_service" AS t '
                                    'JOIN "catalogue_service" AS c ON c.id = t.catalogue_service_id ORDER BY t.service_type_id, c.authority_name, c.title, c.id')):
        registered.setdefault(row.pop("service_type_id"), []).append(dict(row, read_by=json.loads(row["read_by"])))
    descriptions, reasoning, sources = _descriptions_of(db), _reasoning_of(db), _sources_of(db)
    named = {r["id"]: r for r in map(dict, db.execute('SELECT id, label, part_of FROM "service_type"'))}
    brief = lambda i: {"id": i, "label": named[i]["label"]}  # noqa: E731
    return [dict(r, part_of=brief(r["part_of"]) if r["part_of"] else None, parts=[brief(i) for i in sorted(named) if named[i]["part_of"] == r["id"]], sources=sources.get(r["id"], []), description=descriptions.get(r["id"]), reasoning=reasoning.get(r["reasoning_text_id"]), generated_by=json.loads(r["generated_by"]), grouping=json.loads(r["grouping"]) if r["grouping"] else None, kostra_functions=json.loads(r["kostra_functions"]), legal_basis=bases.get(r["id"], []), registered_services=registered.get(r["id"], []),
                 chapters=[] if r["id"] in state else _chapters_of(bases.get(r["id"], []), sections, chapters), state=state.get(r["id"]), kommune_sites=sites.get(r["id"]))
            for r in map(dict, db.execute(f'SELECT * FROM "service_type" {where} ORDER BY id', args))]


def service_sources_of(db: sqlite3.Connection) -> dict[str, Any]:
    """What the list is made from: how many entries each source has, and how often Regel-IDE found its own right in the samples it drew."""
    entries = dict(db.execute('SELECT source, COUNT(*) FROM "service_type_source" GROUP BY source ORDER BY source'))
    measured = [dict(r) for r in db.execute('SELECT what, "right", drawn, measured_on FROM "regelide_kommune_measure" ORDER BY ordinal')] if _has_table(db, "regelide_kommune_measure") else []
    more = db.execute('SELECT COUNT(*) FROM "state_service_more" WHERE service_type_id IS NULL').fetchone()[0] if _has_table(db, "state_service_more") else 0
    read = db.execute('SELECT MAX(kommuner_read) FROM "service_type_kommune"').fetchone()[0] if _has_table(db, "service_type_kommune") else 0
    return {"entries": entries, "measured_by_regelide": measured, "more_of_the_state": more, "kommuner_read": read or 0}


def service_types(request: Request) -> Answer:
    """One list of the services of kommuner and fylkeskommuner, each with its legal basis and the sources it comes from (value case 5, a draft)."""
    _has_services(request.db)
    return Answer(service_types_of(request.db), service_type_tables(request.db), statements=CURATED_TYPES, caveats=(SERVICE_TYPES_ARE, CURRENT_LAW_ONLY), page={"sources": service_sources_of(request.db)})


def service_type(request: Request) -> Answer:
    _has_services(request.db)
    found = service_types_of(request.db, "WHERE id = ?", (request.path_args["id"],))
    if not found:
        raise ApiError(404, f"no service type has the id {request.path_args['id']!r} in this build")
    return Answer(found[0], service_type_tables(request.db), statements=CURATED_TYPES, caveats=(SERVICE_TYPES_ARE,))


KOMMUNE_PAGES_TABLES = ("service_type_kommune", "service_type")
KOMMUNE_PAGES_STATEMENTS = {"generated_by": "a language model found the service on these pages", "review_status": "unreviewed: no person has read the pages against the service", "meaning": "a page where a kommune writes of the service, never a full list of what it provides"}
KOMMUNE_PAGES_ARE = ("A language model read pages on the websites of some kommuner and judged which service each is about. No person has checked it. The other kommuner were not read, and of those that were, only some pages. "
                     "That a kommune, or a service, is not here does not say that the kommune lacks it. A page may have been changed or moved since it was read.")


def service_type_kommune_pages(request: Request) -> Answer:
    """The pages on the kommuner's own websites a model found one service on (issue #866)."""
    _needs(request.db, "service_type_kommune", "pages from the kommuner's own websites")
    request.one("service_type", request.path_args["id"])
    return Answer(kommune_pages_of(request.db)[0].get(request.path_args["id"], []), KOMMUNE_PAGES_TABLES, statements=KOMMUNE_PAGES_STATEMENTS, caveats=(KOMMUNE_PAGES_ARE,))


def kommune_service_pages(request: Request) -> Answer:
    """The services a model found on one kommune's own website, each with its pages. An empty list says that it was not read, not that it has none."""
    _needs(request.db, "service_type_kommune", "pages from the kommuner's own websites")
    return Answer(kommune_pages_of(request.db)[1].get(request.path_args["code"], []), KOMMUNE_PAGES_TABLES, statements=KOMMUNE_PAGES_STATEMENTS, caveats=(KOMMUNE_PAGES_ARE,))


APPEAL_TABLES = ("service_type_appeal", "service_type", "section", "document")
APPEALS_ARE = ("Where to complain about a decision on a service, the time limit and who decides. A language model read what the acts the service rests on say about complaints, and wrote each answer in plain words "
               "with the act's own words it rests on. `own` is what the act says itself. `general` means that the model found no rule in the act, so the general rule in forvaltningsloven is given, which holds for an "
               "individual decision. `unread` means that nobody can say: it is not that one cannot complain. Nobody has reviewed the answers. What the letter with the decision says of how to complain comes first.")
APPEAL_LETTER = ("law:1967-02-10-0", "27", "I underretningen skal videre gis opplysning om klageadgang, klagefrist, klageinstans og den nærmere fremgangsmåte ved klage")
COMING_GENERAL_LAW = "law:2025-06-20-81"   # the new forvaltningslov: passed, and named only while it is not in force


def appeals_of(db: sqlite3.Connection, service: str | None = None) -> dict[str, dict[str, Any]]:
    """For each service the rules on complaints, each passage with the section it stands in; and what the page says beside all of them."""
    rows = [dict(r) for r in db.execute('SELECT * FROM "service_type_appeal"' + (" WHERE service_type_id = ?" if service else "") + " ORDER BY service_type_id, ordinal", (service,) if service else ())]
    for r in rows:
        r.update({k: json.loads(r[k]) if r[k] else None for k in ("document_ids", "no_appeal", "instead", "also", "body", "deadline", "send_to", "generated_by")})
    answers = [a for r in rows for a in (r["no_appeal"], r["instead"], r["also"], r["body"], r["deadline"], r["send_to"]) if a]
    sections = _named_sections(db, {p["section_id"] for a in answers for p in a["passages"] if p["section_id"]})
    documents = {r["id"]: dict(r) for r in db.execute('SELECT id, title, short_title, in_force_state FROM "document"')}
    named = lambda d: {"document_id": d, "document_title": documents[d]["title"], "document_short_title": documents[d]["short_title"]}  # noqa: E731
    for a in answers:
        a["passages"] = [{"source": p["source"], "quote": p["quote"]} if "source" in p else {**(sections[p["section_id"]] if p["section_id"] else {"section_id": None, "section_number": None, "section_title": None, **named(p["document_id"])}), "quote": p["quote"]} for p in a["passages"]]
    document, number, quote = APPEAL_LETTER
    letter = next((s["id"] for s in db.execute('SELECT id, text FROM "section" WHERE document_id = ? AND number = ? AND status = \'in_force\'', (document, number)) if stands_in(quote, s["text"])), None)
    usual = [r[0] for r in db.execute("SELECT id FROM \"section\" WHERE document_id = ? AND number IN ('28', '29', '32') AND status = 'in_force' ORDER BY ordinal", (document,))]
    beside = {"general": list(_named_sections(db, set(usual)).values()), "letter": letter and {**_named_sections(db, {letter})[letter], "quote": quote},
              "coming_law": named(COMING_GENERAL_LAW) if documents.get(COMING_GENERAL_LAW, {}).get("in_force_state") == "not_in_force" else None}
    found: dict[str, dict[str, Any]] = {}
    for r in rows:
        r["documents"] = [named(d) for d in r.pop("document_ids")]
        found.setdefault(r.pop("service_type_id"), {"rules": [], **beside})["rules"].append({k: v for k, v in r.items() if k != "ordinal"})
    return found


def service_type_appeal(request: Request) -> Answer:
    """Where to complain about a decision on this service, by when, and who decides."""
    if not _has_table(request.db, "service_type_appeal"):
        raise ApiError(404, "this build has no rules on complaints")
    found = appeals_of(request.db, request.path_args["id"])
    if not found:
        raise ApiError(404, f"no service type has the id {request.path_args['id']!r} in this build")
    return Answer(found[request.path_args["id"]], APPEAL_TABLES, statements=CURATED_TYPES, caveats=(APPEALS_ARE, NOT_LEGAL_ADVICE))


def section_service_types(request: Request) -> Answer:
    """The service types the project reads from this section, each with the role it gives the section."""
    _has_services(request.db)
    request.one("section", request.path_args["id"])
    found = service_types_of(request.db, 'WHERE id IN (SELECT service_type_id FROM "service_type_basis" WHERE section_id = ?)', (request.path_args["id"],))
    return Answer(found, service_type_tables(request.db), statements=CURATED_TYPES, caveats=(SERVICE_TYPES_ARE,))


SECTION_SERVICES_ARE = ("The services beside a section are this project's reading, and no person has reviewed it. Some are read from the section itself. The "
                        "others are there because an AI model read the chapter the section stands in, or the whole law or regulation, as being about the "
                        "service; via says which, and that the section itself mentions the service is not claimed. The model read titles, not the text of "
                        "every section. A section without a service here may still matter to one.")
SECTION_SERVICE_FIGURES = ("Spending and users are SSB's figures for the whole country and for a whole KOSTRA function, service area or service. They are never the cost "
                           "or the users of one section, and spending is not that of one service: a function can hold several. A count may be of the service itself; "
                           "that it belongs to the service is a draft no person has reviewed. Where there is no figure, SSB counts none "
                           "or this project has not read it; it is never zero.")
SECTION_SERVICES_READ = ("The services beside a section are this project's reading, and no person has reviewed it. Only services read from the section itself are "
                         "here: this build has no reading of what each chapter is about. A section without a service here may still matter to one.")
# How a service comes to stand beside a section, the closest first.
SERVICE_VIA = ("section", "named", "chapter", "document")


def _spending(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """SSB's figure for each KOSTRA function, those of the kommuner and those of the fylkeskommuner, each with whose accounts it is from."""
    found: dict[str, dict[str, Any]] = {}
    for table, level, number in (("kostra_function", "kommune", "12367"), ("kostra_function_fylkeskommune", "fylkeskommune", "12368")):
        if _has_table(db, table):
            for r in map(dict, db.execute(f'SELECT code, label, year, net_operating_expenditure AS net, gross_operating_expenditure AS gross FROM "{table}" WHERE kind = \'function\'')):
                if r["net"] is not None:
                    found[r["code"]] = dict(r, level=level, ssb_table=number)
    return found


def section_services_of(db: sqlite3.Connection, section_id: str | None = None) -> dict[str, Any]:
    """Every section with the services it is about, and each of those services once with what the build knows of it.

    ``services``: the service, who gets it, what kommuner have registered of it, what SSB counts of spending on its KOSTRA
    functions, and the users of the lines of cost those functions are in. ``sections``: for each section the ties, closest
    first. The API's answer for one section and the export's file are both made from this.
    """
    where, args = ("", ()) if section_id is None else (" AND section_id = ?", (section_id,))
    direct: dict[tuple[str, str], list[str]] = {}
    reaches = {(service, f["ref"]): f["fit_note"] for service, said in (*_state_of(db).items(), *_kommune_sites_of(db).items()) for f in said["fits"]}   # what a section leaves out of a service
    part: dict[tuple[str, str], str] = {}
    stated: dict[tuple[str, str], str] = {}   # the ties another source makes than the one that wrote the service
    for r in db.execute(f'SELECT section_id, service_type_id, role, source, ref FROM "service_type_basis" WHERE section_id IS NOT NULL{where} ORDER BY section_id, service_type_id, ordinal', args):
        if r["source"] in ("regelide_kommune", "kommune_page"):
            stated[(r["section_id"], r["service_type_id"])] = r["source"]
        if r["source"] in ("state", "kommune_page") and (note := reaches.get((r["service_type_id"], r["ref"]))):
            part[(r["section_id"], r["service_type_id"])] = note
        roles = direct.setdefault((r["section_id"], r["service_type_id"]), [])
        if r["role"] not in roles:
            roles.append(r["role"])
    # The sections of a service type are part of its entry, so the model that wrote the entry made those ties (issue #495).
    wrote = {r["id"]: {"generated_by": json.loads(r["generated_by"]), "drafted": r["drafted"]} for r in db.execute('SELECT id, generated_by, drafted FROM "service_type"')}
    others = {(r["source"], r["service_type_id"]): {"generated_by": json.loads(r["generated_by"]), "drafted": r["written_on"]}
              for r in db.execute('SELECT source, service_type_id, generated_by, written_on FROM "service_type_source" WHERE source IN (\'regelide_kommune\', \'kommune_page\')')}
    ties: dict[str, list[dict[str, Any]]] = {}
    for (section, kind), roles in direct.items():
        ties.setdefault(section, []).append({"service_type_id": kind, "via": "section", "roles": roles, "chapter_id": None, "chapter_title": None, **({"fit_note": part[(section, kind)]} if (section, kind) in part else {}), **(others[stated[section, kind], kind] if (section, kind) in stated else wrote[kind])})
    if _has_table(db, "section_service_tie"):
        for r in map(dict, db.execute(f'SELECT section_id, service_type_id, via, chapter_id, chapter_title, generated_by, drafted FROM "section_service_tie" WHERE 1 = 1{where} ORDER BY section_id, service_type_id', args)):
            ties.setdefault(r.pop("section_id"), []).append(dict(r, generated_by=json.loads(r["generated_by"]), roles=[]))
    for rows in ties.values():
        rows.sort(key=lambda t: (SERVICE_VIA.index(t["via"]), t["service_type_id"]))
    wanted = {t["service_type_id"] for rows in ties.values() for t in rows}
    if section_id is None and _has_table(db, "duty_service"):   # a service tied to a section by the duty in it alone (/v1/consequences)
        wanted |= {s for (services,) in db.execute('SELECT service_types FROM "duty_service"') for s in json.loads(services)}
    registered: dict[str, list[dict[str, Any]]] = {}
    if wanted and _has_table(db, "service_type_catalogue_service"):
        for r in map(dict, db.execute('SELECT t.service_type_id, c.id, c.title, c.authority_name, c.catalogue_page, t.generated_by AS read_by, t.written_on AS read_on FROM "service_type_catalogue_service" AS t '
                                      'JOIN "catalogue_service" AS c ON c.id = t.catalogue_service_id ORDER BY t.service_type_id, c.authority_name, c.title, c.id')):
            registered.setdefault(r.pop("service_type_id"), []).append(dict(r, read_by=json.loads(r["read_by"])))
    spending = _spending(db) if wanted else {}
    lines = []
    if wanted and _has_table(db, "service_area_cost"):
        lines = [dict(r, functions=json.loads(r["functions"])) for r in map(dict, db.execute(
            'SELECT c.id, c.service_area_id, c.label, c.functions, c.users, c.users_label, c.users_year, c.kommuner_with_users, c.users_table '
            'FROM "service_area_cost" AS c WHERE c.users IS NOT NULL ORDER BY c.id'))]
    counted: dict[str, list[dict[str, Any]]] = {}
    if wanted and _has_table(db, "service_count"):
        for r in map(dict, db.execute('SELECT id, count, words, contents_label, part_label, ssb_table, year, generated_by, drafted, service_types FROM "service_count" ORDER BY id')):
            for kind in json.loads(r.pop("service_types")):
                counted.setdefault(kind, []).append(dict(r, generated_by=json.loads(r["generated_by"])))
    services = {}
    for r in map(dict, db.execute('SELECT id, label, level, recipients, kostra_functions, review_status FROM "service_type" ORDER BY id')) if wanted else ():
        if r["id"] in wanted:
            functions = json.loads(r.pop("kostra_functions"))
            services[r["id"]] = dict(r, kostra_functions=functions, registered_services=registered.get(r["id"], []),
                                     spending=[spending[c] for c in functions if c in spending],
                                     counts=counted.get(r["id"], []),
                                     # a count of the service itself says more than the users of the whole line of cost it is part of
                                     users=[] if r["id"] in counted else [line for line in lines if set(line["functions"]) & set(functions)])
    return {"services": services, "sections": ties, "through_chapters": _has_table(db, "section_service_tie")}


def section_services_caveats(db: sqlite3.Connection) -> tuple[str, ...]:
    return (SECTION_SERVICES_ARE if _has_table(db, "section_service_tie") else SECTION_SERVICES_READ, SECTION_SERVICE_FIGURES)


def section_services_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("service_type", "service_type_source", "service_type_basis", *(t for t in ("section_service_tie", "service_type_catalogue_service", "catalogue_service", "kostra_function",
                                                                "kostra_function_fylkeskommune", "service_area_cost", "service_count", "service_type_state", "service_type_kommune") if _has_table(db, t)))


def section_services(request: Request) -> Answer:
    """The services a section is about: those read from it, and those its chapter or the whole document is about, with SSB's figures."""
    _has_services(request.db)
    section = request.path_args["id"]
    request.one("section", section)
    found = section_services_of(request.db, section)
    return Answer([{**tie, "service": found["services"][tie["service_type_id"]]} for tie in found["sections"].get(section, [])],
                  section_services_tables(request.db), statements=CURATED_TYPES, caveats=section_services_caveats(request.db),
                  page={"through_chapters": found["through_chapters"]})


CONSEQUENCES_ARE = ("The answer says what rests on the provisions today. It does not say what a change will do, and nothing in it is a forecast. A service under services is tied to a section by an AI "
                    "model's reading of the section, of its chapter or document, or of the duty in it. A service under further is only reached through one link: a regulation issued under the section, "
                    "the section a regulation is issued under, or a section that refers to it. Such a link says that two provisions hang together, not that the service is touched. No person has "
                    "reviewed the ties, and a service that is not here may still be affected.")
CONSEQUENCE_DUTIES_ARE = ("duties counts the sections with words that may put a duty on kommuner or fylkeskommuner, found by a program or an AI model and not reviewed. Laws apply to every kommune unless they say otherwise, "
                          "and this project has not read which provisions do.")
KOMMUNE_SPENDING_IS = ("Each figure is SSB's: the kommune's net operating expenditure on whole KOSTRA functions in the accounting year (table 12367, the kommune with its own enterprises), in 1000 kroner. Where several "
                       "functions are asked for, the sum is this project's; without counts the functions SSB gives no figure for. A figure is never what one provision or one service costs, a high or low figure is no "
                       "judgement of the kommune, and the rows are in the order of the kommune's number, not ranked.")
KOMMUNE_SPENDING_TABLES = ("kommune_function_spending", "kommune_population")
MOST_SECTIONS = 500


def consequences(request: Request) -> Answer:
    """What rests on some sections, or on a whole law or regulation, if it is changed: services, duties, regulations, forms and references."""
    from . import consequence
    _has_services(request.db)
    asked, document = request.get("sections"), request.get("document")
    if bool(asked) == bool(document):
        raise ApiError(400, "give either sections or document")
    if document:
        request.one("document", document)
        found = [(r["id"], document) for r in request.rows('SELECT id FROM "section" WHERE document_id = ? ORDER BY ordinal', (document,))]
    else:
        ids = list(dict.fromkeys(i for i in asked.split(",") if i))
        if len(ids) > MOST_SECTIONS:
            raise ApiError(400, f"at most {MOST_SECTIONS} sections")
        found = [(i, request.one("section", i)["document_id"]) for i in ids]
    held, parts = consequence.Parts(request.db), {}
    sections, documents = [i for i, _ in found], [document] if document else list(dict.fromkeys(d for _, d in found))
    for of in documents:
        parts.update(held.of(of))
    places = consequence.places_in(request.db, document) if document else consequence.places_of(request.db, sections)
    answer = consequence.answer_of(parts, sections, places, section_services_of(request.db)["services"], documents, whole=bool(document))
    # The page names the regulation or section a further service is reached through (issue #1168).
    through = sorted({row["through_document_id"] for row in answer["further"]})
    titles = {r[0]: (r[1], r[2]) for r in request.db.execute(f'SELECT id, title, short_title FROM "document" WHERE id IN ({", ".join("?" * len(through))})', through)}   # noqa: S608  (question marks alone)
    for row in answer["further"]:
        row["through_title"], row["through_short_title"] = titles.get(row["through_document_id"], (None, None))
    return Answer(answer, consequence.tables(request.db), statements=CURATED_TYPES, caveats=consequence_caveats())


def consequence_caveats() -> tuple[str, ...]:
    return (CONSEQUENCES_ARE, CONSEQUENCE_DUTIES_ARE, SECTION_SERVICE_FIGURES)


def kommune_spending(request: Request) -> Answer:
    """What each kommune spent on some KOSTRA functions together: those a service names, or administration (``consequence.BESIDE``)."""
    from . import consequence
    spending = consequence.spending_of(request.db)
    if spending is None:
        raise ApiError(404, "this build has no spending per function and kommune")
    functions = list(dict.fromkeys(f for f in (request.get("functions") or "").split(",") if f))
    if unknown := [f for f in functions if f not in consequence.held(spending)]:
        raise ApiError(404, f"no figures for the function {', '.join(unknown)} in this build")
    return Answer(consequence.kommuner_of(spending, functions), KOMMUNE_SPENDING_TABLES, statements=ASSERTED, caveats=(KOMMUNE_SPENDING_IS,),
                  page={"functions": functions, **{k: spending[k] for k in ("year", "residents_year", "unit")}})


BUILD_BASIS_IS = ("The build basis says what this build has for building a service, and what is missing: the sections, regulations, rundskriv and figures the "
                  "build holds, and, for the few services that have one, the rules, data, steps and test cases. That part is written by an AI session, "
                  "which the answer names, and no person who knows the field has read it. Quotes from laws and regulations are looked up word for word in this "
                  "build; other sources were read on the day given and are not read again. A part that is missing has not been written; that says nothing about the "
                  "law. The figure for a KOSTRA function is for the whole function and not for the service.")
SOLUTIONS_ARE = ("The systems and catalogues are a list an AI session drafted from the publishers' own pages on the day given. It is not complete, and it does not say that "
                 "a system is good, secure or follows Norwegian rules. A licence is given only where one was read.")
BUILD_BASIS_TABLES = ("service_build_basis", "service_solution", "service_type", "service_type_basis", "section", "document")
BUILD_BASIS_STATEMENTS = {"link_class": "mixed", "review_status": "unreviewed",
                          "meaning": "the law's text is Lovdata's and the figures are SSB's; the basis, the test cases and the list of systems are an AI session's unreviewed draft"}


def build_basis(request: Request) -> Answer:
    """Every service type with what the build has and misses for building it, and the systems and catalogues known (issue #191)."""
    from . import buildbasis
    buildbasis.has(request.db)
    return Answer(buildbasis.overview(request.db), buildbasis.tables(request.db), statements=BUILD_BASIS_STATEMENTS, caveats=(BUILD_BASIS_IS, SOLUTIONS_ARE, SERVICE_TYPES_ARE))


def service_type_build_basis(request: Request) -> Answer:
    """Everything the build has for building one service, and the same as one Markdown text to hand to a team or an AI agent."""
    from . import buildbasis
    buildbasis.has(request.db)
    found = buildbasis.whole(request.db, request.path_args["id"])
    if found is None:
        raise ApiError(404, f"no service type has the id {request.path_args['id']!r} in this build")
    return Answer(found, buildbasis.tables(request.db), statements=BUILD_BASIS_STATEMENTS, caveats=(BUILD_BASIS_IS, SOLUTIONS_ARE, NOT_LEGAL_ADVICE))


EXPLORE_IS = ("The explore graph is a slice of the build drawn as one picture: the project's draft service types, the sections each is read from, "
              "the laws those sections stand in, the regulations whose header names one of those sections as its basis, the references from one of those "
              "laws to another, and the documents whose last change applies from the most recent days, with what each regulation among them is issued "
              "under. Every link is one the build holds; the counts on a document or section are those of the build's own indicators. Nothing is "
              "scored or ranked. The service types are unreviewed drafts.")
EXPLORE_TABLES = SERVICE_TYPE_TABLES + ("section", "document", "reference", "document_change", "document_indicator", "section_indicator")
EXPLORE_STATEMENTS = {"link_class": "mixed", "review_status": "unreviewed",
                      "meaning": "service types and their links to sections are the project's unreviewed drafts; every other link is asserted by Lovdata's "
                                 "own header, note or link"}
EXPLORE_NEWS = 40  # documents of the latest changes shown
EXPLORE_TEXT = 700  # characters of a section's text carried in the slice


# A document with no articles has its sections made from its parts, and such a section's number is Lovdata's own name
# for the part: "kapII", "kap3", "vedlegg3" (issue #224). It is a chapter or an appendix, shown by its own label
# ("Kapittel II", "Vedlegg 3") and never with "§" before the internal name. site/portal/src/core.js keeps the same rule.
# A rule of a convention is named the same way: "regel1", "regel53a" (issue #241).
PART_WORDS = {"kapittel": "Kapittel", "kap": "Kapittel", "vedlegg": "Vedlegg", "del": "Del", "regel": "Regel"}
# The prefix also matches a slug made from a title ("Delegering", "Vedlegg-til-punkt-11"); such a title starts with the
# same word and is then shown alone, so no head is made from the slug.
PART_RE = re.compile(r"(kapittel|kap|vedlegg|del|regel)[-_]?(.*)", re.I)
PART_TITLE_RE = re.compile(r"(kapittel|vedlegg|del)\b", re.I)


def section_part(number: str | None) -> tuple[str, str] | None:
    """The kind of part and its own number, when a section's number is Lovdata's name for a chapter or an appendix."""
    match = PART_RE.fullmatch(str(number or ""))
    return (PART_WORDS[match.group(1).lower()], match.group(2)) if match else None


# Without its title, a part's name says its number only when it is a figure or a roman numeral of two letters or more
# ("kap3", "kapII") or figures joined by dots or hyphens ("kap5.1", "kap3.4.3.3", "kap2-1", issue #248). One letter may be a chapter letter ("kapA") or the first letter of the title ("kapR" for "Råd og
# utvalg"), and the name alone cannot tell which: the word alone is given. A slug made from a title ("Delegering",
# "Vedlegg-til-punkt-11") names no part at all (QA on PR 237).
PART_NUMBER_RE = re.compile(r"\d+[a-z]?(?:[.-]\d+[a-z]?)*|[IVXLCDM]{2,}")
PART_LETTER_RE = re.compile(r"[A-Z]?")
NO_PART_NAMED = "Del av dokumentet"
# "§" is written only before a section number: digits, a letter after them, sub-numbers and a run of sections ("7",
# "120a", "8A-1", "2-1-1", "14–91"). Lovdata names the other parts of a document itself (issue #241): an article inside
# a named part of a convention or an annex ends in "a" and its number ("oas-a1", "lk-p1-aIII", "ctt-a45bis") and is
# shown as that article; any other name is made from the part's title ("Kjøleutstyr", "Barn-og-barndom", "Rule-A") and
# the title alone is shown, or, without the title, "Del av dokumentet".
SECTION_NUMBER_RE = re.compile(r"\d+[A-Za-z]*(?:[-–]\d+[A-Za-z]*)*")
ARTICLE_TAIL_RE = re.compile(r"[a-zæøå0-9]+(?:-[a-zæøå0-9]+)*-a(\d+[a-z]*|[IVXLCDM]+)")


def section_head(number: str | None) -> str:
    """A section's head without its title: "§ 3", "Art. 5", or what the part's name alone can say of it."""
    number = str(number or "")
    part = section_part(number)
    if part:
        word, own = part
        if PART_NUMBER_RE.fullmatch(own):
            return f"{word} {own}"
        return word if PART_LETTER_RE.fullmatch(own) else NO_PART_NAMED
    if number.startswith("art-"):
        return "Art. " + number[4:]
    if SECTION_NUMBER_RE.fullmatch(number):
        return "§ " + number
    if article := ARTICLE_TAIL_RE.fullmatch(number):
        return "Art. " + article.group(1)
    return NO_PART_NAMED


ARTICLE_WORD_RE = re.compile(r"(?:artikkel|art\.?)\s*", re.I)


def _own_number(number: str) -> str | None:
    """The number a section's or an article's head is made from; None for a name made from a title ("Fond")."""
    if number.startswith("art-"):
        return number[4:]
    if article := ARTICLE_TAIL_RE.fullmatch(number):
        return article.group(1)
    return number if SECTION_NUMBER_RE.fullmatch(number) else None


def section_own_title(number: str | None, title: str | None) -> str:
    """A section's own title, or "" when it says nothing the head does not (issue #262).

    Lovdata gives each section of Grunnloven the title "§ 100", and the law graph gives an untitled article "Art 5": the
    head again, which is shown once. A title that starts with "§" is not shown either. core.js sectionOwnTitle keeps the
    same rule."""
    title = (title or "").strip()
    if not title or title.startswith("§"):
        return ""
    bare = title[m.end():] if (m := ARTICLE_WORD_RE.match(title)) else title
    bare = re.sub(r"[.:]$", "", bare).strip()
    own = _own_number(str(number or ""))
    return "" if own is not None and bare.lower() == own.lower() else title


def section_label(number: str | None, title: str | None) -> str:
    number, title = str(number or ""), (title or "").strip()
    part = section_part(number)
    if part:
        word, own = part
        head = section_head(number)
        if title == own and re.fullmatch(r"[A-Z]", own):  # "kapI" titled "I": the title says the letter is the number (issue #1076)
            return f"{word} {own}"
        if not title or title == own or title.lower() == head.lower():
            return head
        if title.lower().startswith(word.lower()):  # "Vedlegg 3 Skjema …"
            return title
        # "I akuttfasen av en hendelse": Lovdata names the part "kapI" after the title's first word, the preposition (issue #1114)
        if own == "I" and re.match(r"I\s+[a-zæøå]", title):
            return title
        if own and title.startswith(own):
            rest = title[len(own):]
            if not rest[:1].isalnum():  # "3. Delegering …"
                return f"{word} {title}"
            if re.match(r"[A-ZÆØÅ][a-zæøå]{2}", rest):  # "3Delegering …": a word glued to the numeral (issue #1116)
                return f"{word} {own} {rest}"
        # The title does not carry the part's number, and the name may not be a number at all: Lovdata makes "kapR"
        # from the title "Råd og utvalg". The title alone is the publisher's own words; no chapter is made up (QA on PR 237).
        return title
    if title and (m := PART_TITLE_RE.match(title)) and re.match(rf"\s+{re.escape(number)}\b", title[m.end():]):
        return title  # a part whose number is a bare figure, titled "Kapittel 3. …": the title says what it is
    head = section_head(number)
    own_title = section_own_title(number, title)
    if head == NO_PART_NAMED:
        return own_title or head
    return head + (" " + own_title if own_title else "")


def explore_graph(db: sqlite3.Connection) -> dict[str, Any]:
    """The slice Utforsk reads its latest changes and the sections of a service from: nodes, edges, and the latest changes (issue #185). Read only from the build's tables."""
    _has_services(db)
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[tuple[str, str, str], dict[str, Any]] = {}
    counted = _has_table(db, "section_indicator")  # the counts of a screening build; without them a count is left out, never made 0
    indicator = {r[0]: r[1:] for r in db.execute('SELECT document_id, referring_documents, regulations_under FROM "document_indicator"')} \
        if _has_table(db, "document_indicator") else {}

    def edge(s: str, o: str, k: str, **more: Any) -> None:
        edges.setdefault((s, o, k), {"s": s, "o": o, "k": k, **more})

    decrees = decrees_in_force(db)
    changes: dict[str, list[dict[str, Any]]] = {}
    for r in map(dict, db.execute('SELECT document_id, act_id, from_date, in_force, sections_naming_the_act FROM "document_change" ORDER BY document_id, ordinal')):
        changes.setdefault(r.pop("document_id"), []).append(r)

    def document(key: str) -> dict[str, Any] | None:
        if key in nodes:
            return nodes[key]
        row = db.execute('SELECT id, kind, title, short_title, valid_from, sections, in_force_state, in_force_next, eli FROM "document" WHERE id = ?', (key,)).fetchone()
        if row is None:
            return None
        counts = indicator.get(key, (None, None))
        nodes[key] = {"id": key, "t": row["kind"], "name": docName(row["title"], row["short_title"]), "full": row["title"], "sections": row["sections"],
                      "referring": counts[0], "regs": counts[1], "from": row["valid_from"], "eli": row["eli"], "changes": changes.get(key, []),
                      "in_force_state": row["in_force_state"], "in_force_next": row["in_force_next"], "in_force_decree": brief_decree(decrees, key)}  # issue #295
        return nodes[key]

    # Service types and the sections each is read from.
    for st in service_types_of(db, "WHERE level <> 'stat'"):   # the view is of what kommuner and fylkeskommuner provide
        nodes[st["id"]] = {"id": st["id"], "t": "service", "name": st["label"], "level": st["level"], "recipients": st["recipients"],
                           "kostra": st["kostra_functions"], "unreviewed": st["review_status"] == "unreviewed", "generated_by": st["generated_by"], "drafted": st["drafted"]}
        for b in st["legal_basis"]:
            if b["in_build"] and b["section_id"]:
                edge(st["id"], b["section_id"], "GRUNNLAG", role=b["role"])
    basis = sorted({e["o"] for e in edges.values()})
    for key in basis:
        row = db.execute('SELECT s.id, s.document_id, s.number, s.title, s.status, s.text, i.referring_documents, i.regulations_under FROM "section" AS s '
                         'LEFT JOIN "section_indicator" AS i ON i.section_id = s.id WHERE s.id = ?' if counted else
                         'SELECT id, document_id, number, title, status, text, NULL AS referring_documents, NULL AS regulations_under FROM "section" WHERE id = ?',
                         (key,)).fetchone()
        if row is None:
            continue
        text = row["text"] or ""
        nodes[key] = {"id": key, "t": "section", "name": section_label(row["number"], row["title"]), "doc": row["document_id"], "status": row["status"],
                      "text": text[:EXPLORE_TEXT], "text_cut": len(text) > EXPLORE_TEXT, "referring": row["referring_documents"], "regs": row["regulations_under"]}
        document(row["document_id"])
        edge(key, row["document_id"], "DEL_AV")
    # Regulations whose header names one of these sections as the basis they are issued under.
    marks = ",".join("?" * len(basis))
    for r in db.execute('SELECT DISTINCT from_document_id, to_id FROM "reference" WHERE type = \'HJEMLER\' '
                        f"AND to_kind = 'section' AND to_id IN ({marks}) ORDER BY from_document_id, to_id", basis):
        if document(r[0]):
            edge(r[0], r[1], "HJEMLER")
    # References from one law in the slice to another, counted.
    laws = sorted(k for k, n in nodes.items() if n["t"] == "law")
    marks = ",".join("?" * len(laws))
    for r in db.execute('SELECT from_document_id, to_document_id, COUNT(*) FROM "reference" WHERE type = \'HENVISER_TIL\' '
                        f"AND from_document_id IN ({marks}) AND to_document_id IN ({marks}) AND from_document_id <> to_document_id "
                        "GROUP BY from_document_id, to_document_id ORDER BY from_document_id, to_document_id", laws + laws):
        edge(r[0], r[1], "HENVISER_TIL", n=r[2])
    # The latest changes, newest first, as /v1/changes orders them; each changed document with what it is issued under.
    news = []
    for r in db.execute('SELECT c.document_id, c.act_id, c.in_force, c.sections_naming_the_act, a.title AS act_title, a.kind AS act_kind FROM "document_change" AS c '
                        'LEFT JOIN "document" AS a ON a.id = c.act_id WHERE c.in_force IS NOT NULL ORDER BY c.in_force DESC, c.document_id, c.ordinal LIMIT ?',
                        (EXPLORE_NEWS,)):
        doc = document(r["document_id"])
        if doc is None:
            continue
        news.append({"doc": r["document_id"], "act": r["act_id"], "in_force": r["in_force"], "sections": r["sections_naming_the_act"]})
        if doc["t"] == "forskrift":
            for t in db.execute('SELECT DISTINCT to_document_id FROM "reference" WHERE type = \'HJEMLER\' '
                                'AND from_document_id = ? AND to_document_id IS NOT NULL ORDER BY to_document_id', (r["document_id"],)):
                if document(t[0]):
                    edge(r["document_id"], t[0], "HJEMLER")
        if r["act_id"] and r["act_id"] in nodes:
            edge(r["act_id"], r["document_id"], "ENDRER")
    return {"nodes": sorted(nodes.values(), key=lambda n: n["id"]), "edges": sorted(edges.values(), key=lambda e: (e["s"], e["o"], e["k"])), "news": news}


def docName(title: str | None, short: str | None) -> str:
    """The name a document goes by: its short title before the dash, else its title."""
    return short.split(" – ")[0] if short else (title or "")


def explore(request: Request) -> Answer:
    """The slice Utforsk reads its latest changes and the sections of a service from (issue #185)."""
    graph = explore_graph(request.db)
    tables, said = _decrees_said(any(n.get("in_force_decree") for n in graph["nodes"]))
    return Answer(graph, (*EXPLORE_TABLES, *tables), statements=EXPLORE_STATEMENTS, caveats=(*said, EXPLORE_IS, SERVICE_TYPES_ARE, CURRENT_LAW_ONLY))


STATE_BUDGET_IS = ("The state budget is as Stortinget adopted it in December before each year: from DFØ, or from Stortinget's own decisions for a year DFØ does not have yet. Changes made during the year are not in it, and the "
                   "amounts are not adjusted for prices. The total that shares are taken of leaves out the transfer to the oil fund and loans and capital (posts 90-99). Petroleum income goes into the oil fund and is shown apart; "
                   "what is taken out of the fund is counted. Which income goes in which group is this project's sorting, by chapter and post. Who gets the money first is sorted by a language model and is not validated; a krone is counted once, with the first who gets it. DFØ's file does not have the state's new debt (chapter 5999), so loans do not balance for a year read from it.")
STATE_BUDGET_STATEMENTS = {"link_class": "mixed", "review_status": "unreviewed",
                           "meaning": "the amounts are Stortinget's and the ministry of a chapter is DFØ's; the groups of income, the sums and the shares are this project's arithmetic; the sorting of spending by receiver is a language model's, unreviewed"}


def state_budget(request: Request) -> Answer:
    """Spending and income of the state by chapter and post, this year and the next, with the sums the portal shows."""
    found = statebudget.of(ministry_figures.rows_of(request.db)(statebudget.TABLE))
    if found is None:
        raise ApiError(404, "this build has no state budget")
    return Answer(found, (statebudget.TABLE,), statements=STATE_BUDGET_STATEMENTS, caveats=(STATE_BUDGET_IS,))


SIMULATOR_TABLES = (simulator.FIGURE, simulator.PEOPLE, simulator.EARLIER_PEOPLE, simulator.FISH, simulator.ASSUMPTION, simulator.PLAN, simulator.EVENT, simulator.FLOOR, statebudget.TABLE)
SIMULATOR_IS = ("SIM Norge is a model for trying choices and not a forecast. Each figure it starts from is read from the source its row links to, or is this project's arithmetic on such figures, and then says how. What no source has a "
                "figure for is an assumption: a guess a language model wrote, with its reason, that nobody has validated. The effects of choices rest mostly on assumptions. Amounts are in 2025 prices unless the row says otherwise.")
SIMULATOR_STATEMENTS = {"link_class": "asserted", "review_status": "unreviewed",
                        "meaning": "figures of kind read are the sources' own, those of kind reckoned are this project's arithmetic, and the assumptions are an AI's, unreviewed"}


SIMULATOR_MAP_IS = ("The challenges, what may happen and what can be done are written by a language model for a game, and nobody has validated them. They are no forecast. What is said to be known has a link to its source and the words that stand there. "
                    "Every effect in shape is the model's guess, with no source. A happening or a measure that has no sources behind it has an empty list of what is known.")


def simulator_map(request: Request) -> Answer:
    """The challenges the country cannot get around, what may happen on the way and what can be done, for the game on the map."""
    found = simulator.map_of(ministry_figures.rows_of(request.db))
    if found is None:
        raise ApiError(404, "this build has no game on the map")
    return Answer(found, (simulator.MAP,), statements=SIMULATOR_STATEMENTS, caveats=(SIMULATOR_MAP_IS,))


def simulated(request: Request) -> Answer:
    """What SIM Norge starts from: the figures with their sources, the people by age, the fish, the weather and every assumption."""
    rows = ministry_figures.rows_of(request.db)
    found = simulator.of(rows, statebudget.of(rows(statebudget.TABLE)))
    if found is None:
        raise ApiError(404, "this build has no simulator")
    return Answer(found, SIMULATOR_TABLES, statements=SIMULATOR_STATEMENTS, caveats=(SIMULATOR_IS, STATE_BUDGET_IS))


REFERENCE_TABLES = (referenceseries.VALUES, referenceseries.SERIES, referenceseries.GAP)
REFERENCE_IS = ("Each figure is the publisher's own, for one year. A year of kind forecast is what the publisher expects, and never this project's or a model's forecast. A series with `summed` holds a sum this project has made of the "
                "publisher's figures. The publishers do not count alike: figures of two of them for the same thing need not agree, and prices of different years are not set side by side.")
REFERENCE_STATEMENTS = {"link_class": "asserted", "review_status": "unreviewed", "meaning": "the figures and the forecasts are the publishers'; the short titles, which series stand together and the sums named in summed are this project's"}


def reference_series(request: Request) -> Answer:
    """Oil and gas, electricity, fish and minerals, year by year: measured, and what the publisher itself expects."""
    found = referenceseries.of(ministry_figures.rows_of(request.db))
    if found is None:
        raise ApiError(404, "this build has no reference series")
    return Answer(found, REFERENCE_TABLES, statements=REFERENCE_STATEMENTS, caveats=(REFERENCE_IS,))


SERVICE_USE_TABLES = (serviceuse.USERS, serviceuse.COST, serviceuse.HOURS)
SERVICE_USE_IS = ("The users of each service by age and the hours worked are SSB's. What one user costs is this project's arithmetic: SSB's sum for the service divided by SSB's number of users in the same year. It is an average, so those with small and with "
                  "great needs are added together, and it is at the prices of that year. The services do not add up to all the public sector does, and one person may use several. The hours are those of SSB's national accounts, foreign-going shipping among them: unpaid work, and work done abroad for what is imported, are not in them.")
SERVICE_USE_STATEMENTS = {"link_class": "asserted", "review_status": "unreviewed", "meaning": "the users, the sums and the hours are SSB's; the cost for one, the hours a week and which industries stand together are this project's arithmetic and choice"}


def service_use(request: Request) -> Answer:
    """The users of each service by age, what one costs, and the hours worked in the country by what the work is for."""
    found = serviceuse.of(ministry_figures.rows_of(request.db))
    if found is None:
        raise ApiError(404, "this build has no users of the services by age")
    return Answer(found, SERVICE_USE_TABLES, statements=SERVICE_USE_STATEMENTS, caveats=(SERVICE_USE_IS,))


PYRAMID_IS = ("The pyramid is every law and central regulation in the build, with the guidance, services and forms tied to them, in four layers with one side per ministry. The ministry of a law or "
              "regulation is the one Lovdata's header names; one that names several stands with the first on the picture and is given all in the data. Services and forms stand with the "
              "ministry of the documents they name most, which this project works out; guidance stands with the ministry that published it or that its publisher belongs to in the state budget for 2026, "
              "and where neither is known, with the ministry of the documents it names most. The links to a regulation's basis are those its header names. The ties of guidance and services are unreviewed, "
              "and an AI model found some of them. Most of the guidance is known by title, day and address only, and tied to a law or regulation only when its title or its description in the list names it, from regjeringen.no's list of circulars and DFØ's list "
              "in Kudos, from 2016 on: the documents are not read, and nobody has checked that they still hold. regjeringen.no turns our program away, so the ministries' circulars could not be read there by the build, and new ones are not fetched. The lists are not complete, so an empty place does not mean that there is none. A form or service that names no document in the build is "
              "counted in left_out and not drawn. budget is what Stortinget granted each ministry for the newest year, and the picture gives each side its share of it. Nothing is scored or ranked.")
PYRAMID_GROUPS_ARE = ("groups says which broad groups of people and organisations a law puts duties on or gives something, and whom a service is for, as a language model read it before the build. Each tie rests on words "
                      "in one section, or in what our list of services says about who gets the service, and the build looks those words up. No tie is reviewed. Laws without a tie may concern a group all the same, and a law may say more "
                      "about a group than the words shown. The number in a group is SSB's count of the people or organisations named beside it, which is not always the whole group.")
PERSPECTIVES_ARE = ("perspectives is three ways to see the country, with themes this project chose. The figures are SSB's for the whole country, with the table named beside each; where summed is true, this project added or divided SSB's figures. "
                    "Projected years are SSB's main alternative. Which laws carry a theme, what stands out and what can be done is a language model's, written before the build and not validated. The build looks up the law's words and puts the figures in; "
                    "it cannot see whether another law matters more or whether the analysis is right. The laws are examples and not a complete list.")
PYRAMID_STATEMENTS = {"link_class": "mixed", "review_status": "unreviewed",
                      "meaning": "the ministry of a law or regulation and its basis are asserted by Lovdata's header, and a form's basis by the register; the place of guidance, services and "
                                 "forms is worked out by this project, and the ties of guidance and services are unreviewed"}


def pyramid(request: Request) -> Answer:
    """Every law and regulation with what stands under it, in layers and by ministry (issue #497)."""
    from . import pyramid as whole
    found = whole.of(request.db, decrees_in_force(request.db))
    tables, said = _decrees_said(any(n.get("in_force_decree") for n in found["nodes"]))
    return Answer(found, (*whole.tables(request.db), *tables), statements=PYRAMID_STATEMENTS, caveats=(*said, PYRAMID_IS, *((MINISTRY_BUDGET_IS,) if found["budget"] else ()), *((STATE_BUDGET_IS,) if found["budget"] and found["budget"]["income"] else ()), *((PYRAMID_GROUPS_ARE,) if found["groups"] else ()), *((PERSPECTIVES_ARE,) if found["perspectives"] else ()), SERVICE_TYPES_ARE, CURRENT_LAW_ONLY))


def pyramid_picture(request: Request) -> Answer:
    """The part of the pyramid that the small picture on the front page draws (issue #1072), with what is said of the whole."""
    from . import pyramid as whole
    answer = pyramid(request)
    return replace(answer, data=whole.picture(answer.data))


CATALOGUE_TABLES = ("catalogue_service", "service_type_catalogue_service", "service_type")
CATALOGUE_STATEMENTS = {"link_class": "asserted", "review_status": None,
                        "meaning": "the service, the body and its organisation form are stated by the catalogue; project_reading, left_out_reason and "
                                   "service_types are this project's draft, with a class and a review status of their own on each service type"}


def catalogue_services_of(db: sqlite3.Connection, where: str = "", args: tuple[Any, ...] = (), tail: str = "") -> list[dict[str, Any]]:
    """The catalogue's services in the order of their ids, each with the draft service types the project ties it to (issue #191)."""
    ties: dict[str, list[dict[str, Any]]] = {}
    for row in map(dict, db.execute('SELECT c.catalogue_service_id, t.id, t.label, t.generated_by, t.drafted, c.link_class, c.review_status FROM "service_type_catalogue_service" AS c '
                                    'JOIN "service_type" AS t ON t.id = c.service_type_id ORDER BY c.catalogue_service_id, t.id')):
        ties.setdefault(row.pop("catalogue_service_id"), []).append(dict(row, generated_by=json.loads(row["generated_by"])))
    return [dict(r, read_by=json.loads(r["read_by"]) if r["read_by"] else None, service_types=ties.get(r["id"], [])) for r in map(dict, db.execute(f'SELECT * FROM "catalogue_service" {where} ORDER BY id {tail}', args))]


def catalogue_services(request: Request) -> Answer:
    """The services public bodies have registered in Felles datakatalog, in the order of their ids."""
    _has_services(request.db)
    where, args = "", []
    if authority := request.get("authority"):
        where, args = "WHERE authority_name = ?", [authority]
    start = _offset(request)
    rows = catalogue_services_of(request.db, where, (*args, request.limit + 1, start), "LIMIT ? OFFSET ?")
    more = len(rows) > request.limit
    total = request.rows('SELECT COUNT(*) AS services, SUM(legal_bases_stated > 0) AS stating_a_legal_basis, COUNT(DISTINCT authority_name) AS bodies, '
                         "SUM(project_reading IS NOT NULL) AS registered_by_kommuner, SUM(COALESCE(project_reading, '') = 'service_type') AS of_them_with_a_service_type FROM \"catalogue_service\"")[0]
    return Answer(rows[: request.limit], CATALOGUE_TABLES, statements=CATALOGUE_STATEMENTS, caveats=(CATALOGUE_IS,),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None, **total})


REGELIDE_IS = ("A Regel-IDE service is an entry in Regel-IDE's open service catalogue: public services for families with a seriously ill "
               "child. The catalogue says it is a machine proposal, checked by an AI and not by a person, and it does not name the model. It is "
               "neither a public body's register nor this project's list. Each legal basis is a Lovdata ELI address the catalogue states; it is set "
               "on a section here only where the address names exactly one section of a document in the data, and build.notes.regelide counts "
               "and lists the addresses that do not. A basis whose section is not in the data is not thereby repealed.")
REGELIDE_TABLES = ("regelide_service", "regelide_service_basis")
REGELIDE_STATEMENTS = {"link_class": "suggested", "review_status": "unreviewed", "method": "machine proposal by Regel-IDE, checked by an AI, as the catalogue states",
                       "meaning": "what Regel-IDE's catalogue says; generated_by on each row says what made it; no person has reviewed it"}
REGELIDE_BASIS_ROW = ('SELECT b.service_id, b.eli, b.ref, b.document_id, b.section_number, b.section_id, b.in_build, b.not_mapped, s.title AS section_title, '
                      'd.title AS document_title, d.short_title AS document_short_title FROM "regelide_service_basis" AS b '
                      'LEFT JOIN "section" AS s ON s.id = b.section_id LEFT JOIN "document" AS d ON d.id = b.document_id')


def regelide_services_of(db: sqlite3.Connection, where: str = "", args: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Regel-IDE's services whole, each with the section addresses it states, in the order of the addresses."""
    bases: dict[str, list[dict[str, Any]]] = {}
    for row in map(dict, db.execute(REGELIDE_BASIS_ROW + " ORDER BY b.service_id, b.eli")):
        bases.setdefault(row.pop("service_id"), []).append(dict(row, in_build=bool(row["in_build"])))
    return [dict(r, authorities=json.loads(r["authorities"]), life_events=json.loads(r["life_events"]), legal_basis=bases.get(r["id"], []))
            for r in map(dict, db.execute(f'SELECT * FROM "regelide_service" {where} ORDER BY id', args))]


def _has_regelide(db: sqlite3.Connection) -> None:
    if not _has_table(db, "regelide_service"):
        raise ApiError(404, "this build has no services from Regel-IDE")


REGELIDE_KOMMUNE_IS = ("A service in Regel-IDE's list of kommune services, and the tie between it and a kommune's form, was made by AI. AI read samples of it; no lawyer has. The list does not "
                       "name the model, and it is not a public body's register. The services are on this project's list of services, which says of each where it comes from.")
FORMS_FOUND_ARE = ("The forms are those Regel-IDE found on the kommune's own site. That none is listed does not say that the kommune has none, and a form may have been moved since. The links are asked once a week, but many kommuner use a form system that lets no program in, and those links are not checked.")
LOCAL_REGULATIONS_ARE = ("A local regulation is listed as Norsk Lovtidend announced it, from 2001 on, with the legal basis its header states. The list does not say whether it applies today: "
                         "a later one may have changed or replaced it. It is tied to a kommune of today only where the name and the county are the same, so what was made by a kommune "
                         "that has since got another name is not there.")
REGELIDE_KOMMUNE_TABLES = ("regelide_kommune_service", "regelide_kommune_form")
LOCAL_REGULATION_TABLES = ("local_regulation", "local_regulation_basis")
LOCAL_SHOWN = 20  # of the local regulations made under one section, the newest


def service_forms_of(db: sqlite3.Connection, code: str | None = None) -> dict[str, list[dict[str, Any]]]:
    """The forms found at each kommune (or one), service by service in the list's order."""
    where, args = ("WHERE f.kommune_code = ?", (code,)) if code else ("", ())
    on_the_list = {r["source_id"]: {"id": r["id"], "label": r["label"]} for r in db.execute(
        'SELECT s.source_id, t.id, t.label FROM "service_type_source" AS s JOIN "service_type" AS t ON t.id = s.service_type_id')} if _has_table(db, "service_type_source") else {}
    found: dict[str, dict[str, dict[str, Any]]] = {}
    for r in db.execute('SELECT f.*, s.title, s.area, s.under_law FROM "regelide_kommune_form" AS f JOIN "regelide_kommune_service" AS s ON s.id = f.service_id '
                        f'{where} ORDER BY f.kommune_code, s.ordinal, f.ordinal', args):
        service = found.setdefault(r["kommune_code"], {}).setdefault(r["service_id"], {"id": r["service_id"], "title": r["title"], "area": r["area"], "under_law": bool(r["under_law"]), "service_type": on_the_list.get(r["service_id"]), "forms": []})
        service["forms"].append({"name": r["name"], "url": r["url"]})
    return {kommune: list(services.values()) for kommune, services in found.items()}


def _local_rows(db: sqlite3.Connection, where: str, args: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Local regulations, newest first, each with the links of its legal basis that name something in the data."""
    rows = [dict(r, changes=len(json.loads(r["changes"])), legal_basis=[]) for r in db.execute(
        f'SELECT id, dokid, title, short_title, date, published, date_in_force_raw, applies_to, issued_by, kommune_name, kommune_code, changes FROM "local_regulation" {where} ORDER BY date DESC, id DESC', args)]
    by_id = {r["id"]: r for r in rows}
    for start in range(0, len(rows), 500):
        some = [r["id"] for r in rows[start:start + 500]]
        for b in db.execute('SELECT b.regulation_id, b.document_id, b.section_number, b.section_id, d.title AS document_title, d.short_title AS document_short_title FROM "local_regulation_basis" AS b '
                            f'JOIN "document" AS d ON d.id = b.document_id WHERE b.regulation_id IN ({", ".join("?" * len(some))}) ORDER BY b.regulation_id, b.ordinal', some):
            by_id[b["regulation_id"]]["legal_basis"].append({k: b[k] for k in b.keys() if k != "regulation_id"})
    return rows


def local_regulations_of(db: sqlite3.Connection, code: str | None = None) -> dict[str, list[dict[str, Any]]]:
    """The local regulations of each kommune of today (or of one)."""
    found: dict[str, list[dict[str, Any]]] = {}
    for row in _local_rows(db, *(("WHERE kommune_code = ?", (code,)) if code else ("WHERE kommune_code IS NOT NULL",))):
        found.setdefault(row["kommune_code"], []).append(row)
    return found


def section_local_regulations_of(db: sqlite3.Connection, section: str | None = None) -> dict[str, dict[str, Any]]:
    """For each section (or one) that local regulations are made under: how many, and the newest of them."""
    where, args = ("AND b.section_id = ?", (section,)) if section else ("", ())
    found: dict[str, dict[str, Any]] = {}
    for r in db.execute('SELECT DISTINCT b.section_id, r.id, r.dokid, r.title, r.date, r.applies_to, r.issued_by, r.kommune_name, r.kommune_code FROM "local_regulation_basis" AS b '
                        f'JOIN "local_regulation" AS r ON r.id = b.regulation_id WHERE b.section_id IS NOT NULL {where} ORDER BY b.section_id, r.date DESC, r.id DESC', args):
        own = found.setdefault(r["section_id"], {"total": 0, "newest": []})
        own["total"] += 1
        if len(own["newest"]) < LOCAL_SHOWN:
            own["newest"].append({k: r[k] for k in r.keys() if k != "section_id"})
    return found


def _needs(db: sqlite3.Connection, table: str, what: str) -> None:
    if not _has_table(db, table):
        raise ApiError(404, f"this build has no {what}")


def kommune_service_forms(request: Request) -> Answer:
    """The forms Regel-IDE found at one kommune. An empty list says that it found none, not that there is none."""
    _needs(request.db, "regelide_kommune_form", "list of kommune services from Regel-IDE")
    code = request.path_args["code"]
    tables = (*REGELIDE_KOMMUNE_TABLES, *(("service_type_source",) if _has_table(request.db, "service_type_source") else ()))
    return Answer(service_forms_of(request.db, code).get(code, []), tables, statements=REGELIDE_STATEMENTS, caveats=(FORMS_FOUND_ARE, REGELIDE_KOMMUNE_IS))


def kommune_local_regulations(request: Request) -> Answer:
    """What Norsk Lovtidend has announced of one kommune's regulations since 2001 (issue #276)."""
    _needs(request.db, "local_regulation", "local regulations")
    code = request.path_args["code"]
    return Answer(local_regulations_of(request.db, code).get(code, []), LOCAL_REGULATION_TABLES, statements=ASSERTED, caveats=(LOCAL_REGULATIONS_ARE,))


def section_local_regulations(request: Request) -> Answer:
    request.one("section", request.path_args["id"])
    _needs(request.db, "local_regulation", "local regulations")
    found = section_local_regulations_of(request.db, request.path_args["id"]).get(request.path_args["id"], {"total": 0, "newest": []})
    return Answer(found["newest"], LOCAL_REGULATION_TABLES, page={"total": found["total"], "shown": len(found["newest"])}, statements=ASSERTED, caveats=(LOCAL_REGULATIONS_ARE,))


def regelide_services(request: Request) -> Answer:
    """Regel-IDE's open service catalogue, each service with the sections it names (issue #209; a machine proposal)."""
    _has_regelide(request.db)
    return Answer(regelide_services_of(request.db), REGELIDE_TABLES, statements=REGELIDE_STATEMENTS, caveats=(REGELIDE_IS, CURRENT_LAW_ONLY))


def section_regelide_services(request: Request) -> Answer:
    """The services in Regel-IDE's catalogue that name this section as legal basis."""
    _has_regelide(request.db)
    request.one("section", request.path_args["id"])
    found = regelide_services_of(request.db, 'WHERE id IN (SELECT service_id FROM "regelide_service_basis" WHERE section_id = ?)', (request.path_args["id"],))
    return Answer(found, REGELIDE_TABLES, statements=REGELIDE_STATEMENTS, caveats=(REGELIDE_IS,))


KOSTRA_FUNCTIONS_ARE = ("The figures are SSB's sum for the whole country of what the kommuner spent on each KOSTRA function in one year (table 12367, "
                        "the kommune with its own enterprises): net and gross operating expenditure in 1000 kroner, as SSB gives them. They are "
                        "accounts, not budgets, and not the cost of a service: a function can hold several services, and a service can be spread "
                        "over several functions. SSB's own groups of functions are SSB's sums and are kept apart; they are never added to the "
                        "functions. A figure SSB does not give is empty with SSB's mark, never zero. The fylkeskommuner's functions are not here.")
KOSTRA_TIES_ARE = ("The service types beside a function are the project's draft: each names the function itself, and none is reviewed. A function "
                   "no service type names is only not described yet; nothing more is said of it. The share of net spending on functions with a "
                   "service type is a count in kroner, not a score.")
KOSTRA_PARTS_ARE = ("The figures are SSB's, for the whole country and one year. What a function is made of is split as far as SSB splits it: into the kinds of expenditure, "
                    "and for buildings and roads into some of the work. Where SSB gives no kroner for the tasks inside a function, there is a count or nothing; a count is never "
                    "turned into kroner. What the function contains is the ministry's own text from its guide to the accounts. Which functions one of SSB's groups has is this "
                    "project's list, shown only while the functions add up to SSB's sum. A part is not a saving and not a judgement of what the service should cost.")
KOSTRA_STATEMENTS = {"link_class": "asserted", "review_status": None,
                     "meaning": "the figures and the names of the functions are SSB's own; the service types beside each function are this project's "
                                "unreviewed draft (review_status on each)"}


def _has_kostra_functions(db: sqlite3.Connection) -> None:
    if not _has_table(db, "kostra_function"):
        raise ApiError(404, "this build has no KOSTRA functions")


def kostra_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("kostra_function",) + (("service_type",) if _has_table(db, "service_type") else ())


def kostra_functions_of(db: sqlite3.Connection) -> dict[str, Any]:
    """SSB's functions by net spending, largest first (a function without a figure last), each with the service types that name it;
    SSB's groups apart, by code; and the build's totals, which are over the functions alone."""
    types = {r["id"]: {"id": r["id"], "label": r["label"], "review_status": r["review_status"], "generated_by": json.loads(r["generated_by"]), "drafted": r["drafted"]}
             for r in map(dict, db.execute('SELECT id, label, review_status, generated_by, drafted FROM "service_type"'))} if _has_table(db, "service_type") else {}
    rows = []
    for r in map(dict, db.execute('SELECT * FROM "kostra_function" ORDER BY code')):
        rows.append(dict(r, ssb_marks=json.loads(r["ssb_marks"]),
                         service_types=[types.get(t, {"id": t, "label": None, "review_status": None, "generated_by": None, "drafted": None}) for t in json.loads(r["service_types"])]))
    functions = sorted((r for r in rows if r["kind"] == "function"),
                       key=lambda r: (r["net_operating_expenditure"] is None, -(r["net_operating_expenditure"] or 0), r["code"]))
    totals = dict(manifest_of(db)["notes"].get("kostra_functions") or {})
    net, described = totals.get("net_operating_expenditure_1000_kr"), totals.get("of_which_on_functions_with_a_service_type")
    totals["share_of_net_on_functions_with_a_service_type_pct"] = round(100 * described / net, 1) if net and described is not None else None
    return {"functions": functions, "groups": [r for r in rows if r["kind"] == "group"], "totals": totals}


def kostra_functions(request: Request) -> Answer:
    """What the kommuner in the whole country spent on each KOSTRA function, and the draft service types that name it (issue #191)."""
    _has_kostra_functions(request.db)
    return Answer(kostra_functions_of(request.db), kostra_tables(request.db), statements=KOSTRA_STATEMENTS, caveats=(KOSTRA_FUNCTIONS_ARE, KOSTRA_TIES_ARE))


KOSTRA_PART_TABLES = ("kostra_function", "kostra_area_function", "kostra_function_part", "kostra_function_count", "kostra_function_content")
_PART_FIELDS = ("split", "part", "inside", "label", "ssb_label", "amount", "year", "ssb_table")
_COUNT_FIELDS = ("part", "label", "ssb_label", "value")


def kostra_parts_all(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """Every function and group of SSB's by its code: the areas it is in, or the functions it has; what the spending is made of; what SSB counts inside; and what the guide says it contains."""
    order = {"kostra_function": "code", "kostra_area_function": "area, function", "kostra_function_part": "function, split DESC, ordinal", "kostra_function_count": "function, count_id DESC, ordinal", "kostra_function_content": "function, ordinal"}
    rows = {name: [dict(r) for r in db.execute(f'SELECT * FROM "{name}" ORDER BY {order[name]}')] for name in KOSTRA_PART_TABLES}
    listed = {r["code"]: {k: r[k] for k in ("code", "label", "kind", "year", "gross_operating_expenditure", "net_operating_expenditure")} for r in rows["kostra_function"]}
    services = {f["code"]: f["service_types"] for f in kostra_functions_of(db)["functions"]}
    members: dict[str, list[str]] = {}
    for r in rows["kostra_area_function"]:
        members.setdefault(r["area"], []).append(r["function"])
    whole = [{**listed[area], "functions": sorted((listed[code] for code in codes), key=lambda f: (-f["gross_operating_expenditure"], f["code"]))} for area, codes in members.items()]
    split = {r["function"] for r in rows["kostra_function_part"]}   # below, SSB's area of all buildings (FGK6a) comes after the service the building is for
    found = {code: {"function": listed[code], "areas": sorted((a for a in whole if code == a["code"] or code in members[a["code"]]), key=lambda a: a["code"] == "FGK6a"), "parts": [], "counts": [], "content": None, "service_types": services.get(code, [])}
             for code in listed if code in split or code in members}
    for r in rows["kostra_function_part"]:
        found[r["function"]]["parts"].append({k: r[k] for k in _PART_FIELDS})
    for r in rows["kostra_function_count"]:
        counts = found[r["function"]]["counts"] if r["function"] in found else []
        group = next((c for c in counts if c["id"] == r["count_id"]), None)
        if group is None:
            group = {"id": r["count_id"], **{k: r[k] for k in ("title", "unit", "note", "year", "ssb_table")}, "of_a_whole": bool(r["of_a_whole"]), "parts": []}
            counts.append(group)
        group["parts"].append({k: r[k] for k in _COUNT_FIELDS})
    for r in rows["kostra_function_content"]:
        if r["function"] in found:
            if found[r["function"]]["content"] is None:
                found[r["function"]]["content"] = {**{k: r[k] for k in ("guide", "edition", "publisher", "guide_url", "read_on")}, "paragraphs": []}
            found[r["function"]]["content"]["paragraphs"].append({k: r[k] for k in ("level", "text")})
    return found


def kostra_function(request: Request) -> Answer:
    """What the spending on one KOSTRA function is made of in the whole country, and what the function contains."""
    code = request.path_args["code"]
    if not _has_table(request.db, "kostra_function_part"):
        raise ApiError(404, "this build has no breakdown of the KOSTRA functions")
    found = kostra_parts_all(request.db).get(code)
    if found is None:
        raise ApiError(404, f"no breakdown of the KOSTRA function {code}")
    return Answer(found, (*KOSTRA_PART_TABLES, "service_type"), statements=KOSTRA_STATEMENTS, caveats=(KOSTRA_PARTS_ARE, KOSTRA_TIES_ARE))


DECISION_SHEETS_ARE = ("A decision sheet is written by a language model before the build and is not reviewed by anyone. It says for each statement whether it is a fact from a "
                       "source, the model's analysis or its proposal, and which facts it rests on. It sets as today and at least two other courses against the same points; "
                       "a point that is null has not been assessed. No option is scored, ranked or called the best, and the sheet does not say that a course is lawful. "
                       "The role of a section (must, may, how) is the model's reading. People decide.")
DECISION_SHEETS_SAY = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "written by a language model from the sections, figures and sources it names; a draft for people to judge"}
DECISION_SHEET_TABLES = ("decision_sheet",)
_SHEET_TEXT = ("id", "region_code", "service_area_id", "written_on", "review_status", "mark", "question", "instead_of")
_SHEET_JSON = ("generated_by", "headline", "who_decides", "decide_by", "why_now", "as_today", "options", "unknowns", "facts")


def decision_sheets_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Every decision sheet of the build, whole, by id."""
    return [{**{f: r[f] for f in _SHEET_TEXT}, **{f: None if r[f] is None else json.loads(r[f]) for f in _SHEET_JSON}}
            for r in db.execute('SELECT * FROM "decision_sheet" ORDER BY id')]


def decision_sheets_left_out(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """The sheets that no longer fit the law or the figures of this build: which decision, why, by code, and the figures it rests on as they are now (issue #470).

    Never what the sheet concluded: that may no longer follow."""
    refused = (manifest_of(db)["notes"].get("decision_sheet") or {}).get("refused") or []
    return [{**{k: r[k] for k in ("id", "region_code", "service_area_id")}, "reasons": list(dict.fromkeys(why.split(":")[0] for why in r["reasons"])),
             "question": r.get("question"), "mark": r.get("mark"), "now": r.get("now") or []} for r in refused]


def decision_sheets(request: Request) -> Answer:
    """The decision sheets of the build: one decision each, as today and other courses set against the same points (issue #464)."""
    if not _has_table(request.db, "decision_sheet"):
        raise ApiError(404, "this build has no decision sheets")
    return Answer(decision_sheets_of(request.db), DECISION_SHEET_TABLES, statements=DECISION_SHEETS_SAY, caveats=(DECISION_SHEETS_ARE,),
                  page={"left_out": decision_sheets_left_out(request.db)})


# What speaks for and against each kind of answer to a problem in the law (issues #161, #202). The words are drafts of kind proposal in model_text, let in by its gate;
# the id says which kind and which side: change-alternative-<kind>-<for|against>.
CHANGE_ALTERNATIVE_ID = "change-alternative-"
CHANGE_ALTERNATIVES = ("same", "change", "guidance", "money", "agreement", "narrower")
CHANGE_ALTERNATIVES_ARE = ("What speaks for and against each kind of alternative to a change in a law or regulation is written by a language model before the build, on the sections "
                           "it cites, and is not reviewed by anyone. It is written for rules that bind kommuner and is the same for every section of the law: it says nothing about the section that is to be changed, and no alternative is "
                           "ranked or called the best. An alternative that lacks one of the two sides is left out. People decide.")
CHANGE_ALTERNATIVES_SAY = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "written by a language model from the sections it cites; a draft for people to judge"}
CHANGE_ALTERNATIVE_TABLES = ("model_text", "section", "document")


def has_change_alternatives(db: sqlite3.Connection) -> bool:
    return _has_table(db, "model_text") and db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ?', (CHANGE_ALTERNATIVE_ID + "%",)).fetchone() is not None


def _drafts_named(db: sqlite3.Connection, start: str, end: str = "") -> dict[str, dict[str, Any]]:
    """The drafts of ``model_text`` whose id begins with ``start`` and ends with ``end``, by what is between: every claim with the sections it cites, and the mark."""
    texts = {r["id"].removeprefix(start).removesuffix(end): r for r in map(dict, db.execute('SELECT * FROM "model_text" WHERE id LIKE ?', (start + "%" + end,)))}
    claims = {k: [(c["text"], list(dict.fromkeys(x["section_id"] for x in c["citations"]))) for c in json.loads(r["claims"])] for k, r in texts.items()}
    named = _named_sections(db, {s for rows in claims.values() for _, ids in rows for s in ids})
    # A point of an instruction has no address of its own at Lovdata: the document's stands in its place.
    for section_id, row in named.items():
        row["url"] = db.execute('SELECT COALESCE(s.lovdata_url, d.eli) FROM "section" AS s JOIN "document" AS d ON d.id = s.document_id WHERE s.id = ?', (section_id,)).fetchone()[0]
    return {k: {"claims": [{"text": text, "sections": [named[s] for s in ids]} for text, ids in claims[k]],
                "marked": {"generated_by": json.loads(r["generated_by"]), "written_on": r["written_on"], "review_status": r["review_status"], "mark": r["mark"]}} for k, r in texts.items()}


def _two_sided(db: sqlite3.Connection, start: str, kinds: tuple[str, ...]) -> list[dict[str, Any]]:
    """Each kind with what speaks for and against it, in the order given, which is no ranking. One that lacks a side is left out."""
    texts = _drafts_named(db, start)
    # both sides have the same mark: steps/modeltext.py holds it
    return [{"id": kind, "for": texts[kind + "-for"]["claims"], "against": texts[kind + "-against"]["claims"], **texts[kind + "-for"]["marked"]}
            for kind in kinds if kind + "-for" in texts and kind + "-against" in texts]


def _questions(db: sqlite3.Connection, start: str, kinds: tuple[str, ...]) -> list[dict[str, Any]]:
    """Each question with the sections it cites, in the order given. A draft of a question has one claim: steps/modeltext.py holds it."""
    texts = _drafts_named(db, start)
    return [{"id": kind, **texts[kind]["claims"][0], **texts[kind]["marked"]} for kind in kinds if kind in texts]


def change_alternatives_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Each kind of alternative with both its sides, in a fixed order that is no ranking; every claim with the sections it cites."""
    return _two_sided(db, CHANGE_ALTERNATIVE_ID, CHANGE_ALTERNATIVES)


# The same, written for one section (issue #202): what the alternative could be there, and what speaks for and against it. The id ends with the section's key.
SECTION_WAY_ID = "section-way-"
SECTION_WAY_SIDES = ("what", "for", "against")
SECTION_WAYS_ARE = ("What an alternative could be for this section, and what speaks for and against it, is written by a language model before the build, on the sections it cites, and is not reviewed "
                    "by anyone. It is written for a few much cited sections only, it is not every alternative there is, and none is ranked or called the best. People decide.")
SECTION_WAYS_SAY = CHANGE_ALTERNATIVES_SAY


def section_way_key(document_id: str, number: str) -> str:
    """The end of a draft's id that names the section: ``law:1967-02-10-0`` and ``13e`` give ``1967-02-10-0-p-13e``."""
    return document_id.split(":")[-1].lower() + "-p-" + number.lower()


def has_section_ways(db: sqlite3.Connection) -> bool:
    return _has_table(db, "model_text") and db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ?', (SECTION_WAY_ID + "%",)).fetchone() is not None


def section_ways_of(db: sqlite3.Connection, key: str) -> list[dict[str, Any]]:
    """The alternatives written for the section with this key, in a fixed order that is no ranking. One that lacks any of its three parts is left out."""
    texts = _drafts_named(db, SECTION_WAY_ID, "-" + key)
    return [{"id": kind, **{side: texts[f"{kind}-{side}"]["claims"] for side in SECTION_WAY_SIDES}, **texts[kind + "-what"]["marked"]}
            for kind in CHANGE_ALTERNATIVES if all(f"{kind}-{side}" in texts for side in SECTION_WAY_SIDES)]


def all_section_ways(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """Every section that has such alternatives, by the section's id: what the static export writes."""
    keys = {r[0].split("-", 4)[4] for r in db.execute('SELECT id FROM "model_text" WHERE id LIKE ?', (SECTION_WAY_ID + "%",))}
    of = {section_way_key(r[1], r[2]): r[0] for r in db.execute('SELECT id, document_id, number FROM "section" WHERE number IS NOT NULL')}
    ways = {of[key]: section_ways_of(db, key) for key in sorted(keys) if key in of}
    return {k: v for k, v in ways.items() if v}


def section_ways(request: Request) -> Answer:
    """What a language model says an alternative could be for this section, with what speaks for and against it (issue #202). None for nearly every section."""
    if not has_section_ways(request.db):
        raise ApiError(404, "this build has no alternatives written for a section")
    row = request.one("section", request.path_args["id"])
    return Answer(section_ways_of(request.db, section_way_key(row["document_id"], row["number"])) if row["number"] else [], CHANGE_ALTERNATIVE_TABLES, statements=SECTION_WAYS_SAY, caveats=(SECTION_WAYS_ARE,))


# A law made to take the place of another often has its name. The name and the dates are the only sign, so the caveat says no more than that.
LATER_LAW_IS = ("A later law with exactly the same short name that is made and not in force in this build. The name is the only sign: nobody has checked that the later law takes the place of the "
                "one asked about, and a later law with another name is not found.")


def later_law_of(db: sqlite3.Connection, document_id: str) -> dict[str, Any] | None:
    """The one later law with the same name that is made and not in force. None when there is none, when there are several, and for an act that only changes others."""
    laws = [dict(r) for r in db.execute('SELECT id, title, short_title, in_force_state, eli FROM "document" WHERE kind = \'law\'')]
    name = next((docName(x["title"], x["short_title"]) for x in laws if x["id"] == document_id), None)
    if name is None or name.lower().startswith("endringslov"):
        return None
    later = [x for x in laws if x["id"] > document_id and x["in_force_state"] == "not_in_force" and docName(x["title"], x["short_title"]) == name]
    return later[0] if len(later) == 1 else None


def later_law(request: Request) -> Answer:
    """The later law with the same name, made and not in force; null for nearly every document (issue #202)."""
    row = request.one("document", request.path_args["id"])
    return Answer(later_law_of(request.db, row["id"]), ("document",), caveats=(LATER_LAW_IS,))


# What a member of a kommunestyre can do with a matter before, in and after the meeting (issue #585). Drafts of kind answer in model_text; the id says when.
MEETING_STEP_ID = "meeting-step-"
MEETING_STEPS = ("before", "during", "after")
MEETING_STEPS_ARE = ("What a member of a kommunestyre can do before, in and after a meeting is written by a language model before the build, from the sections of the Local Government Act "
                     "it quotes, and is not reviewed by anyone. It is not everything the act says, and a kommune can have rules of its own in addition.")
MEETING_STEPS_SAY = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "written by a language model from the sections it quotes; a draft for people to judge"}
MEETING_STEP_TABLES = ("model_text", "section", "document")


def has_meeting_steps(db: sqlite3.Connection) -> bool:
    return _has_table(db, "model_text") and db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ?', (MEETING_STEP_ID + "%",)).fetchone() is not None


def meeting_steps_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """What can be done at each time, in the order of the meeting; every step with the sentences of the law it rests on."""
    texts = {r["id"]: r for r in map(dict, db.execute('SELECT * FROM "model_text" WHERE id LIKE ?', (MEETING_STEP_ID + "%",)))}
    rows = [(when, texts[MEETING_STEP_ID + when]) for when in MEETING_STEPS if MEETING_STEP_ID + when in texts]
    claims = {when: json.loads(r["claims"]) for when, r in rows}
    named = _named_sections(db, {x["section_id"] for steps in claims.values() for c in steps for x in c["citations"]})
    return [{"id": when, "steps": [{"text": c["text"], "sections": [{**named[x["section_id"]], "quote": x["quote"]} for x in c["citations"]]} for c in claims[when]],
             "generated_by": json.loads(r["generated_by"]), "written_on": r["written_on"], "review_status": r["review_status"], "mark": r["mark"]} for when, r in rows]


def meeting_steps(request: Request) -> Answer:
    """What a member of a kommunestyre can do before, in and after the meeting (issue #585)."""
    if not has_meeting_steps(request.db):
        raise ApiError(404, "this build has no text on what can be done around a meeting")
    return Answer(meeting_steps_of(request.db), MEETING_STEP_TABLES, statements=MEETING_STEPS_SAY, caveats=(MEETING_STEPS_ARE,))


def change_alternatives(request: Request) -> Answer:
    """What a language model says for and against each kind of alternative to a change in the law (issues #161, #202)."""
    if not has_change_alternatives(request.db):
        raise ApiError(404, "this build has no text on alternatives")
    return Answer(change_alternatives_of(request.db), CHANGE_ALTERNATIVE_TABLES, statements=CHANGE_ALTERNATIVES_SAY, caveats=(CHANGE_ALTERNATIVES_ARE,))


ROLE_BRIEF_TABLES = ("role_brief", "section", "document")
ROLE_BRIEFS_ARE = ("Each brief is written by a language model before the build, for one kind of reader: what is going on, what changes, and what has to be decided, with alternatives from more than one field. "
                   "It rests on law in this build and on named public sources, and nobody has reviewed it. Each statement says whether it is a fact, an analysis or a proposal, and names what it rests on. "
                   "What the law is quoted as saying was looked up in the build; nobody has checked that the other sources say what is told here. No one in any of the roles was interviewed. People decide.")
ROLE_BRIEFS_SAY = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "written by a language model from the sections and pages it names; a draft for people to judge"}


def role_briefs_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """The brief of each role, by the role's name."""
    return [{"role": r["role"], **{f: r[f] if f in _BRIEF_AS_IT_IS else json.loads(r[f]) for f in _BRIEF}} for r in db.execute('SELECT * FROM "role_brief" ORDER BY role')]


def role_briefs(request: Request) -> Answer:
    """What is going on for each role, by a language model (issue #159)."""
    if not _has_table(request.db, "role_brief"):
        raise ApiError(404, "this build has no briefs for roles")
    return Answer(role_briefs_of(request.db), ROLE_BRIEF_TABLES, statements=ROLE_BRIEFS_SAY, caveats=(ROLE_BRIEFS_ARE,))


SERVICE_IDEA_TABLES = ("service_idea", "section", "document")
SERVICE_IDEAS_ARE = ("Each idea for giving a service to more people is written by a language model before the build, from the law and from named pages about what others have done, and is not reviewed by "
                     "anyone. The model read the pages, and nobody has checked that they say what is told here. What worked in one kommune need not work in another. The ideas are not ranked. "
                     "People decide.")
SERVICE_IDEAS_SAY = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "written by a language model from the sections and pages it names; a draft for people to judge"}


def service_ideas_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """The ideas by kind and title, an order that is no ranking; what each says of the law with the sections it cites."""
    rows = [dict(r, **{k: json.loads(r[k]) for k in ("areas", "law", "examples", "generated_by")}, needs_new_law=bool(r["needs_new_law"]))
            for r in map(dict, db.execute('SELECT * FROM "service_idea" ORDER BY way, title, id'))]
    named = _named_sections(db, {x["section_id"] for r in rows for c in r["law"] for x in c["citations"]})
    for section_id, row in named.items():
        row["url"] = db.execute('SELECT COALESCE(s.lovdata_url, d.eli) FROM "section" AS s JOIN "document" AS d ON d.id = s.document_id WHERE s.id = ?', (section_id,)).fetchone()[0]
    return [dict(r, law=[{"text": c["text"], "sections": [named[s] for s in dict.fromkeys(x["section_id"] for x in c["citations"])]} for c in r["law"]]) for r in rows]


def service_ideas(request: Request) -> Answer:
    """Ways to give a service to more people with the same people at work, by a language model (issue #160)."""
    if not _has_table(request.db, "service_idea"):
        raise ApiError(404, "this build has no ideas for services")
    return Answer(service_ideas_of(request.db), SERVICE_IDEA_TABLES, statements=SERVICE_IDEAS_SAY, caveats=(SERVICE_IDEAS_ARE,))


CHECKLIST_TABLES = ("checklist_point", "checklist_reading", "checklist_doubt")
CHECKLIST_POINTS_ARE = ("A checklist point is DiBK's own: its words, theme, types of application, day and legal basis are copied word for word from the national checklists for building permits, on the day "
                        "the source was read. A few points are a kommune's or KOSTRA's, and the owner stands beside each. The publisher's guidance, outcomes and rules are not here. A slip in the source is shown "
                        "and not mended. A place that is not in the data is not thereby repealed.")
CHECKLIST_READINGS_ARE = ("Which place in the law each point names is read from the publisher's words by a language model, and looked up in the data. Nobody has checked it. That a place is there does not say that it "
                          "is the right basis. Whether a ledd exists is said only where the ledd of the section are counted. Lovdata's notes on changes are read for laws, not for regulations.")
CHECKLIST_DOUBTS_ARE = ("A doubt is a language model's analysis: the cited place seems to be about something else than the point asks. Another model, asked apart, found the same. Neither is a lawyer, and nobody has reviewed "
                        "it. Each rests on a quote from the section as it stands in the data, and one whose quote is gone is left out.")
CHECKLIST_STATEMENTS = {"link_class": "suggested", "review_status": "unreviewed",
                        "meaning": "the points and their legal bases are the publisher's own words; which place each names, and every doubt, is a language model's (generated_by on each)"}


def building_checklists_of(db: sqlite3.Connection, section: str | None = None) -> dict[str, Any]:
    """The points by owner, DiBK first, and then by number, each with the places read from its legal bases and the doubts about them; with ``section``, the points that name it."""
    of = lambda table, order: [dict(r) for r in db.execute(f'SELECT * FROM "{table}" ORDER BY {order}')]  # noqa: E731
    places, doubts = of("checklist_reading", "point_id, basis, place"), of("checklist_doubt", "point_id, id")
    points = sorted(of("checklist_point", "id"), key=lambda p: (p["owner_name"] != "DiBK", p["owner"], [int(n) for n in re.findall(r"\d+", p["number"])], p["id"]))
    if section is not None:
        on = {r["point_id"] for r in places if r["section_id"] == section}
        points = [p for p in points if p["id"] in on]
    named = _named_sections(db, {r[k] for r in places + doubts for k in ("section_id", "should_be_section_id") if r.get(k)})
    titles = {r["id"]: dict(r) for r in db.execute('SELECT id, title AS document_title, short_title AS document_short_title FROM "document" WHERE id IN (SELECT document_id FROM "checklist_reading")')}
    by_point: dict[str, dict[str, list[dict[str, Any]]]] = {p["id"]: {"readings": [], "doubts": []} for p in points}
    for r in places:
        if r["point_id"] in by_point:
            about = titles.get(r["document_id"]) or {}
            by_point[r["point_id"]]["readings"].append({**{k: v for k, v in r.items() if k != "point_id"}, "ledd": json.loads(r["ledd"]) if r["ledd"] else None,
                                                        "changed_after": json.loads(r["changed_after"]) if r["changed_after"] else None, "generated_by": json.loads(r["generated_by"]),
                                                        "document_title": about.get("document_title"), "document_short_title": about.get("document_short_title")})
    for r in doubts:
        if r["point_id"] in by_point:
            by_point[r["point_id"]]["doubts"].append({**{k: v for k, v in r.items() if k != "point_id"}, "generated_by": json.loads(r["generated_by"]), "checked_by": json.loads(r["checked_by"]),
                                                      "section": named.get(r["section_id"]), "should_be_section": named.get(r["should_be_section_id"])})
    return {"about": manifest_of(db)["notes"].get("building_checklists") or {},
            "points": [dict(p, categories=json.loads(p["categories"]), basis=json.loads(p["basis"]), **by_point[p["id"]]) for p in points]}


def checklist_documents_of(db: sqlite3.Connection) -> list[str]:
    """The documents some point names a section of: only their sections can have checklist points."""
    return [r[0] for r in db.execute('SELECT DISTINCT document_id FROM "checklist_reading" WHERE section_id IS NOT NULL ORDER BY document_id')]


def _checklist_answer(data: Any) -> Answer:
    return Answer(data, CHECKLIST_TABLES, statements=CHECKLIST_STATEMENTS, caveats=(CHECKLIST_POINTS_ARE, CHECKLIST_READINGS_ARE, CHECKLIST_DOUBTS_ARE))


def building_checklists(request: Request) -> Answer:
    """DiBK's national checklists for building permits, with the place in the law each point names (issue #637)."""
    if not _has_table(request.db, "checklist_point"):
        raise ApiError(404, "this build has no checklists")
    return _checklist_answer(building_checklists_of(request.db))


def section_checklist_points(request: Request) -> Answer:
    """The checklist points that name this section: none for nearly every section."""
    if not _has_table(request.db, "checklist_point"):
        raise ApiError(404, "this build has no checklists")
    return _checklist_answer(building_checklists_of(request.db, request.one("section", request.path_args["id"])["id"])["points"])


PROTOTYPE_TABLES = ("service_prototype",)
PROTOTYPES_ARE = ("A demo is built by a language model from the build basis of a service or from the law and guides, to show what they are enough for. The cases in it are invented, no professional has checked the rules, "
                  "and it is not a service anyone can use. That it passes its test cases says only that it gives the answers written down for them; a language model wrote most of those too.")
PROTOTYPE_STATEMENTS = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "built and described by a language model; a demo for people to judge, never a service"}


def service_prototypes_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """The demos with the name of the service each is of, in the order of those names."""
    return [dict(r, **{k: json.loads(r[k]) for k in ("first_run", "now", "gaps_nb", "open_nb", "generated_by")})
            for r in map(dict, db.execute('SELECT p.*, t.label AS service_type_label FROM "service_prototype" AS p JOIN "service_type" AS t ON t.id = p.service_type_id ORDER BY t.label, p.id'))]


STATE_DEMAND_TABLES = ("state_demand", "state_grant_change", "state_grant_change_tie", "coming_demand", "coming_alternative")
STATE_DEMANDS_ARE = ("A language model read the acts of 2024, 2025 and 2026 and what the propositions say about the money, and another reading went through every row. No lawyer and no public body has checked it. Regulations are not read, so the "
                     "list is not all that changed. Few and large acts decide each year, so three years are no trend. What the state said about the money is often said of the whole act. The amounts in grant_changes are the government's "
                     "proposal and not what a demand costs, and Stortinget may have changed them. What a grant change is tied to, a section, an act or a law, is a language model's reading of the row's own words, and nobody has checked it.")
COMING_DEMANDS_ARE = ("A language model read consultation papers, bills, the budget proposal and decisions of Stortinget for seven services, on 29 December 2026. The rows in coming are not rules in force: stage says how far each had come that "
                      "day, and it can be changed or dropped. Other services are not read, so the list is not all that is coming. A row with effect not_read says only that a paper is there. The alternatives are the model's proposals.")
STATE_DEMAND_STATEMENTS = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "changes in what a kommune must do, read out of acts and propositions by a language model; the grant changes are the ministry's own words and amounts, and what each is tied to is a language model's"}


def state_demands_of(db: sqlite3.Connection) -> dict[str, Any]:
    """Every change by the act that made it, and the ministry's table of changes in the general grant, in its own order. ``grant_changes`` is null in a build without the table.
    Each grant change has ``tie``, what a model tied it to, or null in a build without the ties. Then what is coming, and what can be answered: ``coming`` and ``coming_alternatives`` are null in a build without their table."""
    rows = [dict(r, words_stand=bool(r["words_stand"]), generated_by=json.loads(r["generated_by"]), checked_by=json.loads(r["checked_by"])) for r in map(dict, db.execute('SELECT * FROM "state_demand" ORDER BY act_id, id'))]
    ties = {(r["year"], r["ordinal"]): {k: v for k, v in r.items() if k not in ("year", "ordinal")} | {"words_stand": bool(r["words_stand"]), "demand_ids": json.loads(r["demand_ids"]), "generated_by": json.loads(r["generated_by"])}
            for r in map(dict, db.execute('SELECT * FROM "state_grant_change_tie"'))} if _has_table(db, "state_grant_change_tie") else {}
    changes = [dict(r, tie=ties.get((r["year"], r["ordinal"]))) for r in map(dict, db.execute('SELECT * FROM "state_grant_change" ORDER BY year, ordinal'))] if _has_table(db, "state_grant_change") else None
    marked = lambda r: {**r, "generated_by": json.loads(r["generated_by"]), "checked_by": r["checked_by"] and json.loads(r["checked_by"])}  # noqa: E731
    coming = [marked(dict(r)) for r in db.execute('SELECT * FROM "coming_demand" ORDER BY id')] if _has_table(db, "coming_demand") else None
    ways = [dict(marked(dict(r)), rests_on=json.loads(r["rests_on"])) for r in db.execute('SELECT * FROM "coming_alternative" ORDER BY area, ordinal')] if _has_table(db, "coming_alternative") else None
    return {"demands": rows, "grant_changes": changes, "coming": coming, "coming_alternatives": ways}


def state_demands(request: Request) -> Answer:
    """What acts of the last years added to or took from what a kommune must do, and what the state said about the money (issue #1356)."""
    if not _has_table(request.db, "state_demand"):
        raise ApiError(404, "this build has no list of changed demands")
    return Answer(state_demands_of(request.db), STATE_DEMAND_TABLES, statements=STATE_DEMAND_STATEMENTS, caveats=(STATE_DEMANDS_ARE, COMING_DEMANDS_ARE))


def service_prototypes(request: Request) -> Answer:
    """Demos of services built by AI agents, with how each did and what was missing (issue #638)."""
    if not _has_table(request.db, "service_prototype"):
        raise ApiError(404, "this build has no demos of services")
    return Answer(service_prototypes_of(request.db), PROTOTYPE_TABLES, statements=PROTOTYPE_STATEMENTS, caveats=(PROTOTYPES_ARE,))


LIFE_EVENT_TABLES = ("life_event", "life_event_service", "simplification_proposal", "life_event_count", "life_event_link", "service_type")
LIFE_EVENTS_ARE = ("A language model chose the life events, wrote what one needs, read what each service asks of a person and proposed how each could be simpler. No professional has checked it, nobody has measured it, and not everyone meets "
                   "every service. How many an event happens to is SSB's figure, and which figure belongs to which event is the model's choice. An event without a figure is one no figure was found for.")
LIFE_EVENT_STATEMENTS = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "life events, what they ask of people and proposals to make them simpler, by a language model; for people to judge"}


def life_events_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Every life event from birth to death, with the services one meets, SSB's count, the proposals with their prototypes, and all it reaches."""
    read = lambda table, order, *columns: [dict(r, **{c: json.loads(r[c]) for c in columns if r[c] is not None}) for r in map(dict, db.execute(f'SELECT * FROM "{table}" ORDER BY {order}'))]  # noqa: E731
    labels = dict(db.execute('SELECT id, label FROM "service_type"'))
    services, proposals, links = defaultdict(list), defaultdict(list), defaultdict(lambda: defaultdict(list))
    for r in read("life_event_service", "id", "information", "generated_by"):
        services[r.pop("life_event_id")].append({**r, "label": labels[r["service_type_id"]], "usual": bool(r["usual"])})
    for r in read("simplification_proposal", "id", "questions", "prototypes", "generated_by"):
        proposals[r.pop("life_event_id")].append(r)
    for r in read("life_event_link", "life_event_id, to_kind, to_id", "through", "by_section"):
        if r["to_kind"] not in ("service_type", "simplification_proposal"):   # both stand in full beside the links
            links[r["life_event_id"]][r["to_kind"]].append({"id": r["to_id"], "through": r["through"], "by_section": r["by_section"]})
    counts = {r.pop("life_event_id"): r for r in read("life_event_count", "life_event_id", "generated_by")} if _has_table(db, "life_event_count") else {}
    return [{**e, "count": counts.get(e["id"]), "services": services[e["id"]], "proposals": proposals[e["id"]], "links": links[e["id"]]}
            for e in read("life_event", "typical_age, id", "needs", "priority_list", "generated_by")]


def life_events(request: Request) -> Answer:
    """What happens to people from the first day to the last, and all that is tied to it (the owner, 29 December 2026)."""
    if not _has_table(request.db, "life_event"):
        raise ApiError(404, "this build has no life events")
    return Answer(life_events_of(request.db), LIFE_EVENT_TABLES, statements=LIFE_EVENT_STATEMENTS, caveats=(LIFE_EVENTS_ARE,))


STATE_MORE_TABLES = ("state_service_more", "section", "document")
STATE_MORE_STATEMENTS = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "a language model found the service on the body's own page or in a public register, and wrote the name, the recipients and the result; it also chose the sections of law, and another model checked them; no person has reviewed it"}
STATE_MORE_ARE = ("A language model wrote these from state bodies' own pages and from public registers; nobody has reviewed them, and the list is not complete. read says whether the model saw the page, only its title or only the "
                  "entry in a register. legal_basis has the sections a model found, each with what it does not cover. An empty legal_basis says that none was found, or, when basis_on is empty, that nobody has looked: never that the service has no legal basis. service_type_id names the service in /v1/service-types that this is, when a kommune provides it.")


def state_services_more_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """The state's services beside those in service_type, by body and name, each with the sections found for it (issue #866)."""
    rows = [{k: v and json.loads(v) if k in ("ministry_source", "sources", "generated_by", "legal_basis", "left_out", "basis_by") else v for k, v in dict(r).items()} for r in db.execute('SELECT * FROM "state_service_more" ORDER BY body, label, id')]
    named = _named_sections(db, {b["section_id"] for r in rows for b in r["legal_basis"] if b["section_id"]})
    unnamed = dict.fromkeys(("section_number", "section_title", "document_title", "document_short_title"))
    for r in rows:
        r["legal_basis"] = [{**b, **unnamed, **{k: v for k, v in named.get(b["section_id"], {}).items() if k in unnamed}} for b in r["legal_basis"]]
    return rows


def section_state_services_of(db: sqlite3.Connection, section: str | None = None) -> dict[str, list[dict[str, Any]]]:
    """For each section (or one) the services of ``state_service_more`` that rest on it, by name."""
    found: dict[str, list[dict[str, Any]]] = {}
    where, args = ("AND json_extract(b.value, '$.section_id') = ?", (section,)) if section else ("", ())
    for r in db.execute("SELECT s.id, s.label, s.body, s.sources, s.basis_by, s.basis_on, s.review_status, b.value AS basis FROM \"state_service_more\" AS s, json_each(s.legal_basis) AS b "
                        f"WHERE json_extract(b.value, '$.section_id') IS NOT NULL {where} ORDER BY s.label, s.id", args):
        basis = json.loads(r["basis"])
        found.setdefault(basis["section_id"], []).append({"id": r["id"], "label": r["label"], "body": r["body"], "url": json.loads(r["sources"])[0]["url"], **{k: basis[k] for k in ("role", "fit", "fit_note", "checked_by")},
                                                          "generated_by": json.loads(r["basis_by"]), "written_on": r["basis_on"], "review_status": r["review_status"]})
    return found


def section_state_services(request: Request) -> Answer:
    """The state's services beside those in /v1/service-types that a model ties to this section."""
    _needs(request.db, "state_service_more", "list of more services of the state")
    section = request.one("section", request.path_args["id"])["id"]
    return Answer(section_state_services_of(request.db, section).get(section, []), STATE_MORE_TABLES, statements=STATE_MORE_STATEMENTS, caveats=(STATE_MORE_ARE,))


def state_services_more(request: Request) -> Answer:
    """The state's services beside those in /v1/service-types, each with the body that has it and where it was found."""
    _needs(request.db, "state_service_more", "list of more services of the state")
    return Answer(state_services_more_of(request.db), STATE_MORE_TABLES, statements=STATE_MORE_STATEMENTS, caveats=(STATE_MORE_ARE,))


FORM_PREVIEW_TABLES = ("form_preview",)
FORM_PREVIEWS_ARE = ("A preview is drawn from the definition the form's owner publishes in Altinn, as it was on the day it was fetched. It is not the form and cannot be sent. A field that shows only after certain answers "
                     "is marked, but the rule for it is not given, and a list the form fetches for the one who is signed in is not there.")


def form_previews_of(db: sqlite3.Connection, key: str | None = None) -> list[dict[str, Any]]:
    """The forms with a preview, without the pages; or one whole, when it is asked for by id."""
    columns = "*" if key else "id, title, web_address, definition_address, services, forms, page_count, field_count, retrieved_at"
    where, args = ("WHERE id = ?", (key,)) if key else ("", ())
    return [{k: json.loads(v) if k in ("services", "forms", "forms_tied_by", "pages") else v for k, v in dict(r).items()} for r in db.execute(f'SELECT {columns} FROM "form_preview" {where} ORDER BY id', args)]


def form_previews(request: Request) -> Answer:
    """The forms the build has a preview of, each with the service and the register's form it is."""
    _needs(request.db, "form_preview", "previews of forms")
    return Answer(form_previews_of(request.db), FORM_PREVIEW_TABLES, statements=ASSERTED, caveats=(FORM_PREVIEWS_ARE,))


def form_preview(request: Request) -> Answer:
    """One form as pages with fields."""
    _needs(request.db, "form_preview", "previews of forms")
    return Answer(form_previews_of(request.db, request.one("form_preview", request.path_args["id"])["id"])[0], FORM_PREVIEW_TABLES, statements=ASSERTED, caveats=(FORM_PREVIEWS_ARE,))


# What an adviser at Stortinget can do about a section, and what they can ask the minister (issue #163). Drafts of kind proposal in model_text, as above:
# background-way-<kind>-<for|against> and background-question-<kind>.
BACKGROUND_WAY_ID, BACKGROUND_QUESTION_ID = "background-way-", "background-question-"
BACKGROUND_WAYS = ("ask", "assess", "propose", "keep")
BACKGROUND_QUESTIONS = ("effect", "cost", "spread", "load", "rules", "guidance")
BACKGROUND_TEXTS_ARE = ("The questions to the minister, and what speaks for and against each way forward, are written by a language model before the build, on the sections they cite, and are not "
                        "reviewed by anyone. They are the same for every section of the law. The page puts a question forward only beside the thing the data does not say about the section. No way is ranked or "
                        "called the best, and no party is advised. People decide.")
BACKGROUND_TEXTS_SAY = CHANGE_ALTERNATIVES_SAY


def has_background_texts(db: sqlite3.Connection) -> bool:
    return _has_table(db, "model_text") and db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ?', ("background-%",)).fetchone() is not None


def background_texts_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The ways forward with both their sides, and the questions, each in a fixed order that is no ranking."""
    return {"ways": _two_sided(db, BACKGROUND_WAY_ID, BACKGROUND_WAYS), "questions": _questions(db, BACKGROUND_QUESTION_ID, BACKGROUND_QUESTIONS)}


def background_texts(request: Request) -> Answer:
    """What a language model says for and against each thing Stortinget can do about a section, and questions to the minister (issue #163)."""
    if not has_background_texts(request.db):
        raise ApiError(404, "this build has no text for a background note")
    return Answer(background_texts_of(request.db), CHANGE_ALTERNATIVE_TABLES, statements=BACKGROUND_TEXTS_SAY, caveats=(BACKGROUND_TEXTS_ARE,))


# What an adviser of businesses can do when a section a reporting form rests on is changed, and what they can ask the agency (issue #163). Drafts of kind
# proposal in model_text, as above: notice-way-<kind>-<for|against> and notice-question-<kind>.
NOTICE_WAY_ID, NOTICE_QUESTION_ID = "notice-way-", "notice-question-"
NOTICE_WAYS = ("warn", "wait", "ask", "simplify")
NOTICE_QUESTIONS = ("form", "who", "first")
NOTICE_TEXTS_ARE = ("What speaks for and against each way to go when a section a reporting form rests on is changed, and the questions to the agency, are written by a language model before the "
                    "build, on the sections they cite, and are not reviewed by anyone. They are the same for every change. None of it stands in the notice to a client, and it does not say what a client "
                    "must do. No way is ranked or called the best. People decide.")
NOTICE_TEXTS_SAY = CHANGE_ALTERNATIVES_SAY


def has_notice_texts(db: sqlite3.Connection) -> bool:
    return _has_table(db, "model_text") and db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ?', ("notice-%",)).fetchone() is not None


def notice_texts_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The ways to go with both their sides, and the questions to the agency, each in a fixed order that is no ranking."""
    return {"ways": _two_sided(db, NOTICE_WAY_ID, NOTICE_WAYS), "questions": _questions(db, NOTICE_QUESTION_ID, NOTICE_QUESTIONS)}


def notice_texts(request: Request) -> Answer:
    """What a language model says for and against each way to go when a section a form rests on is changed, and questions to the agency (issue #163)."""
    if not has_notice_texts(request.db):
        raise ApiError(404, "this build has no text for a notice to clients")
    return Answer(notice_texts_of(request.db), CHANGE_ALTERNATIVE_TABLES, statements=NOTICE_TEXTS_SAY, caveats=(NOTICE_TEXTS_ARE,))


# For the map of flood, landslide and storm surge zones on schools and nursing homes (issue #769): what speaks for and against each thing a kommune can
# do about a building in a zone, and what it can ask itself first. Drafts of kind proposal in model_text, as above: hazard-way-<kind>-<for|against> and hazard-question-<kind>.
HAZARD_WAY_ID, HAZARD_QUESTION_ID = "hazard-way-", "hazard-question-"
HAZARD_WAYS = ("plan", "survey", "protect", "move")
HAZARD_QUESTIONS = ("known", "plan", "measure", "critical", "cutoff")
HAZARD_TEXTS_ARE = ("What speaks for and against each thing a kommune can do about a school, a nursing home or another place in a hazard zone, and the questions to ask first, are written by a language model before the build, "
                    "on the sections they cite, and are not reviewed by anyone. They are the same for every kommune and say nothing about one building. No way is ranked or called the best. People decide.")
HAZARD_TEXTS_SAY = CHANGE_ALTERNATIVES_SAY


def has_hazard_texts(db: sqlite3.Connection) -> bool:
    return _has_table(db, "model_text") and db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ? OR id LIKE ?', (HAZARD_WAY_ID + "%", HAZARD_QUESTION_ID + "%")).fetchone() is not None


def hazard_texts_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The ways to go with both their sides, and the questions, each in a fixed order that is no ranking."""
    return {"ways": _two_sided(db, HAZARD_WAY_ID, HAZARD_WAYS), "questions": _questions(db, HAZARD_QUESTION_ID, HAZARD_QUESTIONS)}


def hazard_texts(request: Request) -> Answer:
    """What a language model says for and against each thing a kommune can do about a building in a hazard zone (issue #769)."""
    if not has_hazard_texts(request.db):
        raise ApiError(404, "this build has no text for the hazard map")
    return Answer(hazard_texts_of(request.db), CHANGE_ALTERNATIVE_TABLES, statements=HAZARD_TEXTS_SAY, caveats=(HAZARD_TEXTS_ARE,))


# A topic a member of a kommunestyre chooses (issue #753): SSB's figures for it, where a kommune stands among those of its size, and what a language model asks and proposes. The texts
# are drafts of kind proposal in model_text, found by their id: topic-ask-<figure>-<high|low> (the question first, then what can lie behind the figure),
# topic-way-<topic>-<kind>-<what|for|against> and topic-decides-<topic>.
TOPIC_ID, TOPIC_ASK_ID, TOPIC_WAY_ID, TOPIC_DECIDES_ID = "topic-", "topic-ask-", "topic-way-", "topic-decides-"
TOPIC_SIDES, TOPIC_WAYS, TOPIC_WAY_PARTS = ("high", "low"), ("anew", "together", "offer", "money"), ("what", "for", "against")
TOPICS_ARE = ("The topics are this project's own division of KOSTRA functions and laws. The figures are SSB's, most of them key figures the kommuner report themselves (KOSTRA); where own_arithmetic is true, this project divided "
              "the figure by the residents, or by another of SSB's figures for a share (divided_by). A kommune is compared with the kommuner in the same of five groups of size, which are this project's and not SSB's. That a figure is lower or higher than in nine of ten of them is no "
              "judgement and no ranking: need, distances, age and how accounts are kept count too, and in a small kommune a few people move a figure much from one year to the next. A figure that cannot be right, "
              "such as a share above 100 per cent, is shown as SSB has it, is marked doubtful and is compared with nothing. Without a figure means that SSB has none, not that it is zero. SSB keeps the years before a kommune got a new number under the old one: they are read there, and numbers_then names the old number. "
              "Where the kommune came of a split the old number is another area, and those years are left out; earlier_numbers says which it is.")
TOPIC_TEXTS_ARE = ("What kommunestyret decides, the questions beside a figure, and the ways to go with what speaks for and against, are written by a language model before the build, on the sections they cite, and are not "
                   "reviewed by anyone. They are written for every kommune and not for one: the model has not read the kommune's own papers. A question is shown where the figure is among the highest or lowest for kommuner of the size. "
                   "No way is ranked or called the best. People decide.")
BUDGET_TIES_ARE = ("An AI model paired laws, chapters of laws and sections with the posts of the state budget that pay for what they are about. The pairs are unreviewed. The money of a post is for the whole post and never the cost of a section. "
                   "Most laws have no pair, which does not mean that they cost nothing. A pair is left out when the newest budget has given the post another title.")
SCENARIO_LAWS_ARE = ("The choices are the simulator's. An AI model read which sections a choice touches, and whether the law must change, may have to, allows it today, leaves it to the Storting each year, or is bound by an international agreement. "
                     "The ties are unreviewed and not complete: a section that is not named can still be touched, in a law or a regulation. No legal advice.")
LAB_CASES_ARE = ("A case in Lovlab is written by an AI model before the build: what the rules protect today, which of them it would change to reach a goal, the new words, and the ways to go. It is unreviewed and no lawyer has read it. "
                 "The words of the sections are looked up in this build; the words of published reports were copied on the day that stands beside them. It is a proposal and no legal advice. People decide.")
SIMPLIFICATION_IS = ("These are possible ways to make the rules simpler. A program found each sign in the text, the header or a register, and nobody has reviewed them. How often each sign is right is measured by two AI models on small samples, "
                     "and no lawyer has read them. How old a rule is, is shown and is no reason. What can be done, and what speaks for and against, is written by an AI model. No finding says that a rule is without use or repealed. People decide.")
SIMPLIFICATION_STATEMENTS = {"link_class": "computed", "review_status": "unreviewed", "meaning": "possible simplifications found by a program; the texts of signs and proposals are an AI model's, and generated_by names it"}
LAB_CASE_STATEMENTS = {"link_class": "curated", "review_status": "unreviewed", "meaning": "a reading and a proposal made by an AI model; generated_by names it"}
SCENARIO_LAW_STATEMENTS = {"link_class": "curated", "review_status": "unreviewed", "meaning": "ties between a choice in the simulator and a section, made by an AI model; generated_by names it"}
BUDGET_TIE_STATEMENTS = {"link_class": "curated", "review_status": "unreviewed", "meaning": "pairs of law and state budget made by an AI model; generated_by names it"}


def budget_ties_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    return [{**row, "posts": json.loads(row["posts"]) if row["posts"] else None, "generated_by": json.loads(row["generated_by"])} for row in map(dict, db.execute('SELECT * FROM "budget_tie" ORDER BY document_id, id'))]


def budget_ties(request: Request) -> Answer:
    """Which posts of the state budget pay for what a law or a section is about, for the money in Lovlab."""
    if not _has_table(request.db, "budget_tie"):
        raise ApiError(404, "this build has no pairs of law and state budget")
    return Answer(budget_ties_of(request.db), ("budget_tie",), statements=BUDGET_TIE_STATEMENTS, caveats=(BUDGET_TIES_ARE,))


def lab_cases_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Each case in Lovlab with its sections, in the order they are written."""
    def opened(row: dict[str, Any], names: Iterable[str]) -> dict[str, Any]:
        return {**row, **{k: json.loads(row[k]) if row[k] else None for k in names}}

    sections: dict[str, list[dict[str, Any]]] = {}
    for row in map(dict, db.execute('SELECT c.*, s.number AS section_number, s.title AS section_title, d.title AS document_title, d.short_title AS document_short_title, d.kind AS document_kind, d.in_force_state '
                                    'FROM "lab_case_section" c JOIN "section" s ON s.id = c.section_id JOIN "document" d ON d.id = c.document_id ORDER BY c.ordinal')):
        sections.setdefault(row["case"], []).append({k: v for k, v in opened(row, ("change", "generated_by")).items() if k not in ("case", "ordinal")})
    return [{**opened(row, ("summary", "decisions", "notice", "weighing", "ways", "path", "missing", "quoted", "generated_by")), "laws": sections.get(row["case"], [])} for row in map(dict, db.execute('SELECT * FROM "lab_case" ORDER BY "case"'))]


def lab_cases(request: Request) -> Answer:
    """The cases in Lovlab: one goal, the sections that decide it today, and what an AI model proposes to change."""
    if not _has_table(request.db, "lab_case"):
        raise ApiError(404, "this build has no cases for Lovlab")
    return Answer(lab_cases_of(request.db), ("lab_case", "lab_case_section", "section", "document"), statements=LAB_CASE_STATEMENTS, caveats=(LAB_CASES_ARE,))


def simplification_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The signs with their counts, the proposals an AI model wrote, and every finding with the numbers of its sections."""
    def opened(row: sqlite3.Row, names: Iterable[str]) -> dict[str, Any]:
        return {**dict(row), **{k: json.loads(row[k]) for k in names}}

    findings = [opened(r, ("section_ids", "quotes", "facts", "guards", "also")) for r in db.execute('SELECT * FROM "simplification_finding" ORDER BY sign, document_id, id')]
    wanted = {i for f in findings for i in (*f["section_ids"], *(a["section_id"] for a in f["also"] if a.get("section_id")))}
    number = {r[0]: r[1] for r in db.execute('SELECT id, number FROM "section"') if r[0] in wanted}
    for f in findings:
        f["section_numbers"] = [number.get(i) for i in f["section_ids"]]
        f["also"] = [{**a, "number": number.get(a["section_id"])} if a.get("section_id") else a for a in f["also"]]
    return {
        "signs": [opened(r, ("sample", "generated_by")) for r in db.execute('SELECT * FROM "simplification_sign" ORDER BY sign')] if _has_table(db, "simplification_sign") else [],
        "proposals": [opened(r, ("quotes", "sources", "findings", "documents", "generated_by")) for r in db.execute('SELECT * FROM "simplification_rule_proposal" ORDER BY place')] if _has_table(db, "simplification_rule_proposal") else [],
        "findings": findings,
    }


def simplification(request: Request) -> Answer:
    """Where the law could be simpler: signs a program found, and what an AI model proposes from them."""
    if not _has_table(request.db, "simplification_finding"):
        raise ApiError(404, "this build has not looked for ways to make the rules simpler")
    return Answer(simplification_of(request.db), tuple(t for t in ("simplification_finding", "simplification_sign", "simplification_rule_proposal") if _has_table(request.db, t)), statements=SIMPLIFICATION_STATEMENTS, caveats=(SIMPLIFICATION_IS,))


def scenario_laws_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Each choice in the simulator with the sections it touches, as the ties stand in the file."""
    ties: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in map(dict, db.execute('SELECT l.*, s.number AS section_number, s.title AS section_title, d.title AS document_title, d.short_title AS document_short_title, d.kind AS document_kind, d.in_force_state '
                                    'FROM "scenario_law" l JOIN "section" s ON s.id = l.section_id JOIN "document" d ON d.id = l.document_id ORDER BY l.ordinal')):
        ties.setdefault((row["world"], row["choice"]), []).append({**{k: v for k, v in row.items() if k not in ("world", "choice", "ordinal")}, "generated_by": json.loads(row["generated_by"])})
    return [{**{k: v for k, v in row.items() if k != "ordinal"}, "course": json.loads(row["course"]) if row["course"] else None, "laws": ties.get((row["world"], row["choice"]), [])} for row in map(dict, db.execute('SELECT * FROM "scenario_choice" ORDER BY ordinal'))]


def scenario_laws(request: Request) -> Answer:
    """What a choice in the simulator touches in the law, for the scenarios in Lovlab."""
    if not _has_table(request.db, "scenario_choice"):
        raise ApiError(404, "this build has no choices from the simulator")
    return Answer(scenario_laws_of(request.db), ("scenario_choice", "scenario_law", "section", "document"), statements=SCENARIO_LAW_STATEMENTS, caveats=(SCENARIO_LAWS_ARE,))


TOPIC_STATEMENTS = {"link_class": "asserted", "review_status": None, "meaning": "figures from SSB's KOSTRA tables on topics this project has defined; the texts are a language model's, carry their own mark and are unreviewed"}
TOPIC_TABLES = ("topic", "topic_figure", "topic_figure_size", "topic_figure_kommune", "kommune_earlier_number", "kommune_population", "model_text", "section", "document", "kommune_grant", "kommune_ahead")


def has_topics(db: sqlite3.Connection) -> bool:
    return _has_table(db, "topic_figure")


def topic_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return tuple(t for t in TOPIC_TABLES if _has_table(db, t))


def topic_caveats(db: sqlite3.Connection) -> tuple[str, ...]:
    with_text = _has_table(db, "model_text") and db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ?', (TOPIC_ID + "%",)).fetchone()
    return (TOPICS_ARE, *((TOPIC_TEXTS_ARE,) if with_text else ()))


def _topic_residents(db: sqlite3.Connection) -> dict[str, tuple[str, int, str]]:
    return {r["region_code"]: (r["region_name"], r["residents"], r["year"]) for r in db.execute("SELECT * FROM \"kommune_population\" WHERE group_id = 'group:age:all' AND series = 'registered'")}


def topics_of(db: sqlite3.Connection) -> dict[str, Any]:
    """Every topic with its figures for the country and per group of size, its laws, and what a language model wrote for it."""
    texts = _drafts_named(db, TOPIC_ID) if _has_table(db, "model_text") else {}
    laws = {r["id"]: dict(r) for r in db.execute('SELECT id, title, short_title FROM "document" WHERE id IN (SELECT value FROM "topic", json_each("topic".laws))')}
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in db.execute('SELECT * FROM "topic_figure_size" ORDER BY figure_id, size'):
        groups.setdefault(r["figure_id"], []).append({k: r[k] for k in r.keys() if k != "figure_id"})
    functions = {t["id"]: json.loads(t["functions"]) for t in db.execute('SELECT id, functions FROM "topic"')}
    had: dict[str, set[str]] = {}   # the years up to the figure's own that SSB has, for the country or a kommune
    for r in db.execute('SELECT DISTINCT f.id, y.key FROM "topic_figure" AS f, json_each(f.country_years) AS y WHERE y.key <= f.year UNION '
                        'SELECT DISTINCT k.figure_id, y.key FROM "topic_figure_kommune" AS k JOIN "topic_figure" AS f ON f.id = k.figure_id, json_each(k.years) AS y WHERE y.key <= f.year'):
        had.setdefault(r[0], set()).add(r[1])

    def text(key: str) -> dict[str, Any] | None:
        return {"claims": texts[key]["claims"], **texts[key]["marked"]} if key in texts else None

    def figure(r: sqlite3.Row) -> dict[str, Any]:
        cell = ssbexact.spending(_ANY, functions[r["topic_id"]], "net", r["year"], 0) if r["contents_code"] == "KOSbelop0000" else ssbexact.topic_figure(_ANY, r["table_number"], r["contents_code"], {name: values.split(",") for name, _, values in (c.partition("=") for c in json.loads(r["choice"]))}, had[r["id"]])
        return {**{k: r[k] for k in ("id", "label", "unit", "decimals", "table_number", "year", "country", "kommuner", "table_updated")}, "country_years": json.loads(r["country_years"]), "own_arithmetic": bool(r["own_arithmetic"]), "divided_by": r["divided_by"], "exact": _for_any(cell),
                "country_code": ssbexact.topic_country(r["contents_code"]) if r["country"] is not None else None,
                "sizes": groups.get(r["id"], []), "ask": {side: found for side in TOPIC_SIDES if (found := text(f"ask-{r['id']}-{side}"))}}

    figures: dict[str, list[dict[str, Any]]] = {}
    for r in db.execute('SELECT * FROM "topic_figure" ORDER BY ordinal'):
        figures.setdefault(r["topic_id"], []).append(figure(r))
    out = []
    for t in db.execute('SELECT * FROM "topic" ORDER BY ordinal'):
        ways = []
        for kind in TOPIC_WAYS:
            parts = {part: text(f"way-{t['id']}-{kind}-{part}") for part in TOPIC_WAY_PARTS}
            if all(parts.values()):   # all three have the same mark: steps/modeltext.py holds it
                ways.append({"id": kind, **{part: parts[part]["claims"] for part in TOPIC_WAY_PARTS}, **texts[f"way-{t['id']}-{kind}-what"]["marked"]})
        out.append({**{k: t[k] for k in ("id", "label", "covers", "service_area_id")}, "functions": functions[t["id"]], "laws": [laws[law] for law in json.loads(t["laws"]) if law in laws],
                    "figures": figures.get(t["id"], []), "decides": text(f"decides-{t['id']}"), "ways": ways})
    if _has_table(db, "kommune_grant"):
        for t in out:
            t["grants"] = [{**{k: r[k] for k in ("id", "title", "publisher", "url", "says", "deadline", "ends_on", "yearly", "read_on", "link_class", "review_status")}, "money": json.loads(r["money"])}
                           for r in db.execute('SELECT * FROM "kommune_grant" WHERE topic_id = ? ORDER BY ordinal', (t["id"],))]
    if _has_table(db, "kommune_ahead"):
        for t in out:
            t["ahead"] = [{**{k: r[k] for k in ("id", "title", "publisher", "url", "said_on", "read_again", "read_on", "link_class", "review_status")}, "says": json.loads(r["says"])}
                          for r in db.execute('SELECT * FROM "kommune_ahead" WHERE topic_id = ? ORDER BY ordinal', (t["id"],))]
    people = _topic_residents(db)
    return {"topics": out, "sizes": [words for _, words in country.SIZES], "residents_year": max((y for _, _, y in people.values()), default=None)}


def topic_kommuner_of(db: sqlite3.Connection, topic: str) -> dict[str, Any] | None:
    """One topic, kommune by kommune, in the order of the number: ``values`` has a figure's value, its place and whether it is doubtful."""
    if not db.execute('SELECT 1 FROM "topic" WHERE id = ?', (topic,)).fetchone():
        return None
    people, rows = _topic_residents(db), {}
    for r in db.execute('SELECT * FROM "topic_figure_kommune" WHERE topic_id = ? ORDER BY region_code, figure_id', (topic,)):
        if r["region_code"] in people:
            residents = people[r["region_code"]][1]
            row = rows.setdefault(r["region_code"], {"region_code": r["region_code"], "region_name": r["region_name"], "residents": residents, "size": country.size_of(residents), "values": {}})
            if r["value"] is not None:
                row["values"][r["figure_id"]] = [r["value"], r["place"], bool(r["doubtful"])]
    return {"topic": topic, "kommuner": list(rows.values())}


def kommune_topics_of(db: sqlite3.Connection, code: str | None = None) -> dict[str, dict[str, Any]]:
    """Every figure of the topics for one kommune (or for all, each by its number), with the years before."""
    where, args = ("WHERE region_code = ?", (code,)) if code is not None else ("", ())
    people, found = _topic_residents(db), {}
    for r in db.execute(f'SELECT * FROM "topic_figure_kommune" {where} ORDER BY region_code, figure_id', args):
        if r["region_code"] in people:
            residents = people[r["region_code"]][1]
            row = found.setdefault(r["region_code"], {"region_code": r["region_code"], "region_name": r["region_name"], "residents": residents, "size": country.size_of(residents), "earlier_numbers": [], "figures": {}})
            row["figures"][r["figure_id"]] = {"value": r["value"], "place": r["place"], "place_before": r["place_before"], "doubtful": bool(r["doubtful"]), "years": json.loads(r["years"]), "numbers_then": json.loads(r["numbers_then"])}
    if _has_table(db, "kommune_earlier_number"):
        for r in db.execute(f'SELECT * FROM "kommune_earlier_number" {where} ORDER BY region_code, changed_on DESC, old_code', args):
            if r["region_code"] in found:
                found[r["region_code"]]["earlier_numbers"].append({f: r[f] for f in ("old_code", "old_name", "changed_on", "how")})
    return found


def topics(request: Request) -> Answer:
    """The topics a member of a kommunestyre can choose, with SSB's figures for them (issue #753)."""
    if not has_topics(request.db):
        raise ApiError(404, "this build has no figures for topics")
    return Answer(topics_of(request.db), topic_tables(request.db), statements=TOPIC_STATEMENTS, caveats=topic_caveats(request.db))


def topic_kommuner(request: Request) -> Answer:
    """One topic, kommune by kommune."""
    found = topic_kommuner_of(request.db, request.path_args["id"]) if has_topics(request.db) else None
    if found is None:
        raise ApiError(404, f"no topic {request.path_args['id']!r} in this build")
    return Answer(found, topic_tables(request.db), statements=TOPIC_STATEMENTS, caveats=(TOPICS_ARE,))


def kommune_topics(request: Request) -> Answer:
    """Every topic's figures for one kommune."""
    code = request.path_args["code"]
    found = kommune_topics_of(request.db, code) if has_topics(request.db) else {}
    if code not in found:
        raise ApiError(404, f"no kommune {code!r} has figures for the topics in this build")
    return Answer(found[code], topic_tables(request.db), statements=TOPIC_STATEMENTS, caveats=(TOPICS_ARE,))


# What one who leads a ministry can do after a finding from Riksrevisjonen, and with what the ministry's laws ask of kommuner (issue #647). Drafts of kind proposal in
# model_text, as above: assignment-way-<kind>-<for|against> and demand-way-<kind>-<for|against>.
ASSIGNMENT_WAY_ID, DEMAND_WAY_ID = "assignment-way-", "demand-way-"
ASSIGNMENT_WAYS = ("keep", "show", "evaluate", "simplify")
DEMAND_WAYS = ("keep", "reporting", "goals", "supervision")
MINISTRY_TEXTS_ARE = ("What speaks for and against each way to follow up a finding from Riksrevisjonen, and each way to make the demands on kommuner fewer or simpler, is written by a language model before the "
                      "build, on the sections they cite, and is not reviewed by anyone. It is the same for every finding, every law and every ministry. No way is ranked or called the best, and none of it says that "
                      "a law is not needed. People decide.")
MINISTRY_TEXTS_SAY = CHANGE_ALTERNATIVES_SAY


def has_ministry_texts(db: sqlite3.Connection) -> bool:
    return _has_table(db, "model_text") and any(db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ?', (start + "%",)).fetchone() for start in (ASSIGNMENT_WAY_ID, DEMAND_WAY_ID))


def ministry_texts_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The ways to follow up a finding, and the ways to ask less of kommuner, with both their sides, each in a fixed order that is no ranking."""
    return {"findings": _two_sided(db, ASSIGNMENT_WAY_ID, ASSIGNMENT_WAYS), "demands": _two_sided(db, DEMAND_WAY_ID, DEMAND_WAYS)}


def ministry_texts(request: Request) -> Answer:
    """What a language model says for and against each way to follow up a finding, and to ask less of kommuner (issue #647)."""
    if not has_ministry_texts(request.db):
        raise ApiError(404, "this build has no text for a ministry's workbench")
    return Answer(ministry_texts_of(request.db), CHANGE_ALTERNATIVE_TABLES, statements=MINISTRY_TEXTS_SAY, caveats=(MINISTRY_TEXTS_ARE,))


# What a business can do about the forms it may have to send, and what a citizen can do about a service or a decision (issue #851). Drafts of kind proposal in
# model_text, as above: firm-way-<kind>-<for|against> and citizen-way-<kind>-<for|against>.
FIRM_WAY_ID, CITIZEN_WAY_ID = "firm-way-", "citizen-way-"
FIRM_WAYS = ("self", "accountant", "system", "ask")
CITIZEN_WAYS = ("ask", "when", "reasons", "access", "complain", "help")
AREA_TEXTS_ARE = ("What speaks for and against each way a business can follow up its reporting, and each way a citizen can go on with a service or a decision, is written by a language model before the build, on the "
                  "sections they cite, and is not reviewed by anyone. It is the same for every business and every citizen. No way is ranked or called the best, and none of it says that anyone has a duty or a right. People decide.")
AREA_TEXTS_SAY = CHANGE_ALTERNATIVES_SAY


def has_area_texts(db: sqlite3.Connection) -> bool:
    return _has_table(db, "model_text") and any(db.execute('SELECT 1 FROM "model_text" WHERE id LIKE ?', (start + "%",)).fetchone() for start in (FIRM_WAY_ID, CITIZEN_WAY_ID))


def area_texts_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The ways of a business and the ways of a citizen, with both their sides, each in a fixed order that is no ranking."""
    return {"firm": _two_sided(db, FIRM_WAY_ID, FIRM_WAYS), "citizen": _two_sided(db, CITIZEN_WAY_ID, CITIZEN_WAYS)}


def area_texts(request: Request) -> Answer:
    """What a language model says for and against each way a business and a citizen can go (issue #851)."""
    if not has_area_texts(request.db):
        raise ApiError(404, "this build has no text for the workbenches of businesses and citizens")
    return Answer(area_texts_of(request.db), CHANGE_ALTERNATIVE_TABLES, statements=AREA_TEXTS_SAY, caveats=(AREA_TEXTS_ARE,))


LINKS_ARE = ("Each row is what one request to an outside address got on the day in checked_on. A link that did not work that day may work today, and "
             "the reverse. That a link is dead does not say that the page, the form or the duty is withdrawn: the address is the one the source gives. "
             "Only an answer of 404 or 410 is called dead. refused means that the site does not let a program look, not that the link is dead. lovdata.no is never asked.")
LINKS_STATEMENTS = {"link_class": "derived", "review_status": None, "meaning": "seen by this project's link checker; the rule for each verdict is in the description of the table"}
LINKS_NOTED = ("dead", "moved_home", "unclear", "error")  # the page says what was seen; only a dead one is no link
LINK_VERDICTS = ("ok", *LINKS_NOTED, "refused", "skipped")


def link_status_of(db: sqlite3.Connection, which: str | None = None, after: str | None = None, limit: int = -1) -> list[dict[str, Any]]:
    """What the outside links answered, by address: all, those with one verdict, or with ``noted`` those the portal says something of."""
    verdicts = LINKS_NOTED if which == "noted" else (which,) if which else LINK_VERDICTS
    return [dict(r, names_the_form=None if r["names_the_form"] is None else bool(r["names_the_form"]), carried_by=json.loads(r["carried_by"]))
            for r in db.execute(f'SELECT * FROM "link_status" WHERE verdict IN ({", ".join("?" * len(verdicts))}) AND url > ? ORDER BY url LIMIT ?',
                                (*verdicts, after or "", limit))]


def link_status(request: Request) -> Answer:
    if not _has_table(request.db, "link_status"):
        raise ApiError(404, "this build has no check of its links")
    which = request.get("verdict")
    if which is not None and which not in (*LINK_VERDICTS, "noted"):
        raise ApiError(400, f"verdict must be one of {', '.join(LINK_VERDICTS)}, noted")
    rows = link_status_of(request.db, which, request.get("after"), request.limit + 1)
    more, rows = len(rows) > request.limit, rows[: request.limit]
    return Answer(rows, ("link_status",), statements=LINKS_STATEMENTS, caveats=(LINKS_ARE,), page={"limit": request.limit, "next_after": rows[-1]["url"] if more else None})


ACCURACY_IS = ("These are counts on a drawn sample, not a score and not an estimate for the whole graph. An AI session read the source and, by its own "
               "account, wrote down what it found before it opened the graph's answer. No person and no lawyer has counted, and every row is unreviewed.")
ACCURACY_LIMITS = ("The sample is small, and references to one section are not independent of each other, so the true uncertainty is wider than the interval says. "
                   "The count was made once, on the packs and the code it names; it is not made again when the graph is built again. What a word search does not "
                   "bring up, the count does not have either. Circulars, judgments and preparatory works are in neither.")
ACCURACY_BASES = ("That a stated legal basis lands on the section the form names does not say that the section is the correct legal basis for the form. "
                  "That is a legal judgement and is not measured.")
ACCURACY_STATEMENTS = {"link_class": "derived", "review_status": "unreviewed", "method": "count by an AI session on a drawn sample",
                       "meaning": "counted shares over rows that are listed; a draft for a person to check"}
ACCURACY_TABLES = ("accuracy_figure", "accuracy_section", "accuracy_reference", "accuracy_link")


def accuracy_of(db: sqlite3.Connection) -> dict[str, Any]:
    """The figures, each section of the sample with its references, and each stated legal basis. ``in_build`` says whether a
    page can link there: the sample is of one day's packs, and a section can have gone since."""
    sections = {r[0]: r[1] for r in db.execute('SELECT id, number FROM "section" WHERE id IN (SELECT section_id FROM "accuracy_reference" UNION SELECT id FROM "accuracy_section" '
                                               "UNION SELECT 'section:' || substr(document_id, instr(document_id, ':') + 1) || ':' || place FROM \"accuracy_reference\")")}
    documents = {r[0] for r in db.execute('SELECT id FROM "document" WHERE id IN (SELECT document_id FROM "accuracy_reference" UNION SELECT stated_document FROM "accuracy_link")')}
    order = {"few": 0, "some": 1, "many": 2}
    references: dict[str, list[dict[str, Any]]] = {}
    for r in map(dict, db.execute('SELECT * FROM "accuracy_reference" ORDER BY id')):
        place = f"section:{r['document_id'].split(':', 1)[1]}:{r['place']}"
        references.setdefault(r["section_id"], []).append(dict(r, generated_by=json.loads(r["generated_by"]), by_range=bool(r["by_range"]), from_section_id=place if place in sections else None,
                                                               from_section_number=sections.get(place), document_in_build=r["document_id"] in documents))
    rows = [dict(r, generated_by=json.loads(r["generated_by"]), in_build=r["id"] in sections, references=references.get(r["id"], [])) for r in map(dict, db.execute('SELECT * FROM "accuracy_section"'))]
    links = [dict(r, generated_by=json.loads(r["generated_by"]), stated_numbers=json.loads(r["stated_numbers"]), not_covered=json.loads(r["not_covered"]) if r["not_covered"] else None)
             for r in map(dict, db.execute('SELECT * FROM "accuracy_link" ORDER BY id'))]
    return {"figures": {r["id"]: r for r in map(dict, db.execute('SELECT * FROM "accuracy_figure" ORDER BY id'))},
            "sections": sorted(rows, key=lambda r: (order.get(r["group"], 9), r["places_read"], r["id"])), "links": links,
            "about": manifest_of(db)["notes"].get("accuracy") or {}}


def accuracy(request: Request) -> Answer:
    """How often the graph is right, counted on a drawn sample (issue #198)."""
    if not _has_table(request.db, "accuracy_figure"):
        raise ApiError(404, "this build has no count of how often the graph is right")
    return Answer(accuracy_of(request.db), ACCURACY_TABLES, statements=ACCURACY_STATEMENTS, caveats=(ACCURACY_IS, ACCURACY_LIMITS, ACCURACY_BASES))


KOSTRA_INDICATORS_ARE = ("Each figure is SSB's, from the KOSTRA table and for the year given beside it. The kommuner report the figures to SSB themselves. A figure "
                         "answers its own label and nothing more: a count above zero does not say that a kommune meets the duty in the section, and zero does not "
                         "say that it breaks it.")
KOSTRA_INDICATOR_TIES_ARE = ("That a figure bears on the section is this project's draft, made by an AI session. No person has checked it. tie_basis says whether SSB's own "
                             "label names the section or the project set the two side by side.")
KOSTRA_INDICATOR_GAPS = ("A kommune without a figure is counted apart and is never read as zero. SSB's own marks stand in its place: '.' that no figure can be given, "
                         "'..' that the data are missing or too uncertain to publish, ':' that the figure is withheld. The sum is this project's, over the "
                         "kommuner that have a figure.")
KOSTRA_INDICATOR_STATEMENTS = {"link_class": "curated", "review_status": "unreviewed",
                               "meaning": "the figures are SSB's own; the tie from a figure to the section is this project's draft for a person to judge, never a "
                                          "statement of whether a kommune does what the law requires"}
KOSTRA_INDICATOR_TABLES = ("section_kostra_indicator", "section_kostra_indicator_kommune")


def section_kostra_indicators_of(db: sqlite3.Connection, where: str = "", args: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """The indicators with the figure of every kommune, in the order of the kommune numbers."""
    kommuner: dict[str, list[dict[str, Any]]] = {}
    for row in map(dict, db.execute('SELECT * FROM "section_kostra_indicator_kommune" ORDER BY indicator_id, region_code')):
        kommuner.setdefault(row.pop("indicator_id"), []).append(row)
    return [dict(row, dimensions=json.loads(row["dimensions"]), ssb_marks=json.loads(row["ssb_marks"]), figures=kommuner.get(row["id"], []))
            for row in map(dict, db.execute(f'SELECT * FROM "section_kostra_indicator" {where} ORDER BY section_id, tie_basis, id', args))]


def section_kostra_indicators(request: Request) -> Answer:
    """What KOSTRA counts for the duty in this section, whole and per kommune: none for nearly every section."""
    if not _has_table(request.db, "section_kostra_indicator"):
        raise ApiError(404, "this build has no KOSTRA indicators")
    section = request.one("section", request.path_args["id"])["id"]
    return Answer(section_kostra_indicators_of(request.db, "WHERE section_id = ?", (section,)), KOSTRA_INDICATOR_TABLES, statements=KOSTRA_INDICATOR_STATEMENTS,
                  caveats=(KOSTRA_INDICATORS_ARE, KOSTRA_INDICATOR_TIES_ARE, KOSTRA_INDICATOR_GAPS))


CURATED_TYPES = {"link_class": "curated", "review_status": "unreviewed", "method": "editor_reading_of_the_law, drafted by an AI session",
                 "meaning": "written by this project from the text of the law; a draft for a person to judge, never a statement of what a kommune must provide"}
FORMS_ARE = ("A form is a reporting form in Brønnøysund's Oppgaveregisteret: a form a state body uses to collect information from businesses. "
             "Its legal basis is what the register itself states, looked up in Lovdata's packs. Nothing is inferred from a form's name or purpose. "
             "Forms and services for citizens, and those of kommuner, are not in the register and are not here.")
FORMS_NOT_IN_PACK = ("A basis that is not in the packs is not thereby repealed: the packs hold current laws and central regulations, a local regulation "
                     "was never in them, and the register may be out of date. It says only that the document named is not in the data.")
FORMS_REPEALS = ("repeal is the act that says in its own words that it repeals the document the form states, with those words: from the section of the act as it stands today, or else "
                 "from Norsk Lovtidend. A program found the sentence and no person has checked it. It does not say which day the repeal took effect, or that the form has no legal basis: a newer "
                 "act may give it one. Null means that no such sentence was found, and never that the document is repealed. Norsk Lovtidend is read from 2001.")
FORMS_CAUSES = ("not_found is null for a basis that lands on a document of this build. Else its cause is the first of a fixed list that the sources show: no_rule_named, citation_not_read, "
                "code_without_number, code_says_law_and_a_regulation_has_this_number, an_act_says_it_repeals_it, amending_act, local_regulation, announced_not_in_the_packs and unknown. "
                "act_id and act_title name the document that shows it. Nothing is guessed: which document the register meant is not chosen, and no cause says the document is repealed. "
                "Norsk Lovtidend is read from 2001.")
FORMS_HOURS = ("Hours per year are worked out: the minutes the register gives for one submission times the submissions it gives for a year. Both are "
               "the owning body's own estimates, not measurements, and some are round guesses. The submissions are read as "
               "figures for the whole country; the register does not say so in words. A form that states several laws counts in full under each, so hours cannot be added across laws.")
FORMS_STATEMENTS = {"link_class": "asserted", "review_status": None,
                    "meaning": "stated by the register itself; target_status says whether the document named is in Lovdata's packs"}
FORM_LINK_ROW = ('SELECT l.*, f.number AS form_number, f.title AS form_title, f.owner_name, f.units_stated, f.hours_per_year, d.title AS to_document_title, '
                 'd.short_title AS to_document_short_title, d.kind AS to_document_kind FROM "form_link" AS l JOIN "form" AS f ON f.id = l.form_id '
                 'LEFT JOIN "document" AS d ON d.id = l.to_document_id')


def form_repeals(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """What repeals each document a form states and the packs do not have (issue #1014); empty for a build without the table."""
    if not _has_table(db, "form_basis_repeal"):
        return {}
    return {r["document_id"]: {**{k: r[k] for k in ("act_id", "act_title", "act_short_title", "section_id", "section_number", "lovdata_url", "words", "act_in_force_on", "review_status")}, "act_in_build": bool(r["act_in_build"])}
            for r in db.execute('SELECT r.*, d.short_title AS act_short_title, s.number AS section_number, s.lovdata_url FROM "form_basis_repeal" AS r '
                                'LEFT JOIN "document" AS d ON d.id = r.act_id LEFT JOIN "section" AS s ON s.id = r.section_id')}


def form_causes(db: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """Why each stated basis that lands on nothing is not found (issue #1273), by link id; empty for a build without the table."""
    if not _has_table(db, "form_link_cause"):
        return {}
    return {r["link_id"]: {"cause": r["cause"], "act_id": r["act_id"], "act_title": r["act_title"], "changes": json.loads(r["changes"]) if r["changes"] else None}
            for r in db.execute('SELECT * FROM "form_link_cause"')}


def with_repeals(db: sqlite3.Connection, rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Rows of ``FORM_LINK_ROW`` as they are answered: each with what repeals its document, or null, and why it is not found, or null."""
    found, causes = form_repeals(db), form_causes(db)
    return [dict(r, repeal=found.get(r["to_document_id"]), not_found=causes.get(r["id"]), **_title_flag(r)) for r in rows]


def _title_flag(row: Mapping[str, Any]) -> dict[str, Any]:
    """``title_names_another_document`` as true, false or null; SQLite keeps it as 1 or 0. A build made before issue #1013 has no such column."""
    keys = row.keys() if hasattr(row, "keys") else ()
    if "title_names_another_document" not in keys:
        return {}
    flag = row["title_names_another_document"]
    return {"title_names_another_document": None if flag is None else bool(flag)}


def form_basis_says(db: sqlite3.Connection) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The tables and the caveats an answer about stated bases has besides its own, when the build knows what repeals them and why they are not found."""
    said = [(t, c) for t, c in (("form_basis_repeal", FORMS_REPEALS), ("form_link_cause", FORMS_CAUSES)) if _has_table(db, t)]
    return tuple(t for t, _ in said), tuple(c for _, c in said)


FORM_JSON = ("purposes", "asks_for", "attachments", "reuses", "occasions", "languages", "industries", "organisation_forms")


def form_of(row: Any) -> dict[str, Any]:
    """A row of ``form`` as it is answered: its lists as lists."""
    return dict(row, only_with_employees=bool(row["only_with_employees"]), **{k: json.loads(row[k]) for k in FORM_JSON})


def _has_forms(request: Request) -> None:
    if not request.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'form'"):
        raise ApiError(404, "this build has no forms")


def forms(request: Request) -> Answer:
    _has_forms(request)
    rows, page = request.page('SELECT * FROM "form" WHERE 1 = 1', [])
    return Answer([form_of(r) for r in rows], ("form",), statements=FORMS_STATEMENTS, caveats=(FORMS_ARE, FORMS_HOURS), page=page)


def form(request: Request) -> Answer:
    _has_forms(request)
    row = form_of(request.one("form", request.path_args["id"]))
    row["legal_basis"] = with_repeals(request.db, request.rows(f"{FORM_LINK_ROW} WHERE l.form_id = ? ORDER BY l.id", (request.path_args["id"],)))
    tables, said = form_basis_says(request.db)
    return Answer(row, ("form", "form_link", *tables), statements=FORMS_STATEMENTS, caveats=(FORMS_ARE, FORMS_NOT_IN_PACK, *said, FORMS_HOURS))


def section_forms(request: Request) -> Answer:
    """The forms that state this section as a legal basis."""
    request.one("section", request.path_args["id"])
    _has_forms(request)
    rows, page = request.page(f"{FORM_LINK_ROW} WHERE l.to_id = ?", [request.path_args["id"]], alias="l")
    return Answer(with_repeals(request.db, rows), ("form_link", "form"), statements=FORMS_STATEMENTS, caveats=(FORMS_ARE, FORMS_HOURS), page=page)


def hours_on(db: Any) -> Any:
    """For a document's id: the hours a year of the forms that state it, each form once; None when none of them has hours."""
    def of(document: str) -> float | None:
        total = db.execute('SELECT SUM(hours_per_year) FROM "form" WHERE id IN (SELECT form_id FROM "form_link" WHERE to_document_id = ?)', (document,)).fetchone()[0]
        return None if total is None else round(total, 1)
    return of


def document_forms(request: Request) -> Answer:
    """The forms that state this document, or a section of it, as a legal basis."""
    request.one("document", request.path_args["id"])
    _has_forms(request)
    rows, page = request.page(f"{FORM_LINK_ROW} WHERE l.to_document_id = ?", [request.path_args["id"]], alias="l")
    total = request.rows('SELECT COUNT(*) AS links, COUNT(DISTINCT form_id) AS forms FROM "form_link" WHERE to_document_id = ?', (request.path_args["id"],))[0]
    page.update(links=total["links"], forms=total["forms"], hours_per_year=hours_on(request.db)(request.path_args["id"]))
    return Answer(with_repeals(request.db, rows), ("form_link", "form"), statements=FORMS_STATEMENTS, caveats=(FORMS_ARE, FORMS_HOURS), page=page)


def form_links(request: Request) -> Answer:
    """Every legal basis a form states, in or out of the packs (issue #302): what a reader filters the forms on."""
    _has_forms(request)
    rows, page = request.page(f"{FORM_LINK_ROW} WHERE 1 = 1", [], alias="l")
    tables, said = form_basis_says(request.db)
    return Answer(with_repeals(request.db, rows), ("form_link", "form", *tables), statements=FORMS_STATEMENTS, caveats=(FORMS_ARE, FORMS_NOT_IN_PACK, *said, FORMS_HOURS), page=page)


def forms_not_in_packs(request: Request) -> Answer:
    """Stated legal bases whose document is not in Lovdata's packs (value case 2, the second list)."""
    _has_forms(request)
    rows, page = request.page(f"{FORM_LINK_ROW} WHERE l.target_status = 'not_in_current_pack'", [], alias="l")
    tables, said = form_basis_says(request.db)
    return Answer(with_repeals(request.db, rows), ("form_link", "form", *tables), statements=FORMS_STATEMENTS, caveats=(FORMS_NOT_IN_PACK, FORMS_ARE, *said, FORMS_HOURS), page=page)


SCREENING_IS = ("These are counts of links that are already in the data: what refers to a provision from other documents, the regulations "
                "that state it as their legal basis, the acts its note names as having changed it, and the reporting forms that state it. "
                "There is no score and no ranking beyond the count asked for, and nothing here is a proposal. A high count says that much "
                "hangs on a provision; whether it can or should be made simpler is for a person who knows the field to judge.")
SCREENING_OVERLAP = ("A regulation that states a provision as its legal basis is also a document that refers to it. regulations_under is therefore "
                     "inside referring_documents, and the two cannot be added.")
SCREENING_LIMITS = ("What the counts do not see: circulars, court decisions and preparatory works; services and forms for citizens and in the "
                    "kommuner; local regulations; references that could not be placed on a document; how long or how hard a text is; what the "
                    "duties in it cost. Acts in notes are counted for laws only: of the notes under regulations only what they say of the last change is read, and a law's note "
                    "names acts back to different years for different sections. A count cannot be compared across laws of different age and size "
                    "without knowing that.")
MINISTRY_STATEMENTS = {"link_class": "asserted", "review_status": None,
                       "meaning": "the ministry is stated by Lovdata; the counts of sections that may put a duty on a kommune are of unreviewed candidates"}
COUNTED = {"link_class": "asserted", "review_status": None,
           "meaning": "counts of links the sources themselves state; no link is made by this project and no row is a proposal"}
SCREENING_BY = ("regulations_under", "referring_documents", "references_from_others", "acts_in_notes", "forms", "duty_candidates")


DUTIES_ARE = ("A candidate is a section of a law or a central regulation where a program found words that may put a duty on a kommune or fylkeskommune (\"Kommunen skal …\"), "
              "on a body or service of one (\"Kommunestyret skal …\", \"Barnevernstjenesten skal …\"), or in a passive that names it. "
              "The program reads the words and nothing else. It does not know what a possible duty is about, or whether the "
              "sentence is an exception or a condition. No row is reviewed, and no lawyer has judged a section: this is a draft for a person "
              "to go through, not an overview of the duties of the kommuner.")
DUTIES_MEASURED = ("Measured on 21 December 2026, for version 2 of the program, by two AI sessions that read apart, one of them the session that wrote it: about 9 in 10 marked "
                   "sections put a duty on a kommune (the range of the estimate is 83 to 95 per cent). That rests on 80 sections drawn from the 416 the first version "
                   "also marks, and on all the 98 that only the second version marks, where 96 and 97 do. The writer had seen most of those 98 before, so that part is "
                   "not a test on unseen sections. Of 60 drawn sections that name a kommune or a body of one and are not marked, 5 and 7 put a duty on one all the "
                   "same, so the list lacks sections: a law may say \"a plan shall be made\" and not by whom, and the program does not know every body of a kommune, "
                   "such as the election board. A section that only gives a person a right is not found. These figures are for laws and say nothing about regulations.")
DUTIES_MEASURED_IN_REGULATIONS = (
    "Measured on 22 December 2026, on central regulations alone, by two AI sessions that read apart, one of them the session that set the program up for regulations: of 80 drawn "
    "marked sections, 72 and 73 put a duty on a kommune (the range of the estimate is 81 to 96 per cent). Of 80 drawn sections that name a kommune and are not marked, 21 and 24 "
    "do so all the same. Multiplied up, the program finds fewer than half of the sections with such a duty, about 44 to 47 per cent (range 37 to 57). So this list lacks about as "
    "many sections as it has. Delegations, instructions and regulations that only change other rules are not read, and neither are local regulations.")
DUTIES_COMPARED = (
    "Outside counts, set beside this list and not equal to it: students working for the ministry (KDD) found at least 420 tasks in laws and 564 in regulations (Menon 46/2022 p. 18), "
    "leaving out duties under kommuneloven and duties every employer or public body has. NOU 2023: 9 found at least 450 in laws and 550 in regulations (cited in NOU 2026: 1 p. 27), "
    "where what it leaves out is not stated. They count tasks and this list counts sections: one section can hold several tasks, and one task can rest on several sections. "
    "A number close to theirs does not show that the list is complete, and none of them is a target.")
# How many of the drawn sentences each of the two readers gave the same kind as the rules, and how many were drawn. Held to counts.json by a test.
DUTY_KINDS_TESTED = {"task": (8, 8, 15), "right": (12, 12, 15), "norm": (5, 13, 15), "competence": (14, 14, 15), "process": (12, 11, 15), "documentation": (13, 13, 15),
                     "organisation": (12, 11, 15), "plan": (15, 15, 15), "supervision": (11, 11, 15), "appeal": (5, 5, 5), "unknown": (8, 8, 15)}
DUTY_KINDS_ARE = (
    "Each marked sentence has a kind of duty and a level in the result chain, given by written rules over its words (kind_of_duty_by_words, version 1), not by a person and not by a model. "
    "To say what kind a duty is, is a legal judgement, and no lawyer has reviewed one. Measured on 22 December 2026 by two AI sessions that read apart, one of them the session that wrote "
    "the rules, on 155 sentences, laws and regulations together, from candidates that session had not read when it wrote the rules, but for a list of the most common words in all of them: about 7 in 10 of the sentences that were given a kind were given the right one. "
    "A third AI session, the project's QA, later read the same sentences without seeing the answers and found 66 per cent. It differs by kind: a plan was right in 15 of 15 and a task to see to in 8 of 15, where the others were mostly rules of procedure. On norm the two readers differ (5 and 13 of 15): one of "
    "them called the smallest size of a kommunestyre a rule of organisation. Of 15 sentences called unknown, 7 state a duty of a known kind. The level was right in 119 and 126 of the 155. Supervision and appeal are the kommune's own duties to supervise others and "
    "to deal with an appeal; the state's supervision of kommuner is another list.")
# The same outside counts as rows, by the kind of document, for a table beside the draft. ``source`` is shown on the portal.
DUTY_OUTSIDE_COUNTS = {kind: [
    {"id": first, "value": students, "qualifier": "at least", "unit": "tasks", "source": "Studenter for departementet (Menon 46/2022 s. 18)", "counter": "students",
     "found_in": "Menon-rapport 46/2022, side 18",
     "url": "https://files.nettsteder.regjeringen.no/wpuploads01/sites/449/2022/05/Menon-rapport-46-2022-Staa-i-norske-kommuner.pdf#page=19"},   # printed page 18
    {"id": second, "value": committee, "qualifier": "at least", "unit": "tasks", "source": "NOU 2023: 9 (gjengitt i NOU 2026: 1 s. 27)", "counter": "committee",
     "found_in": "NOU 2026: 1, side 27",
     "url": "https://www.regjeringen.no/contentassets/edf80b0fe8604da4baf52a06d4093851/no/pdfs/nou202620260001000dddpdfs.pdf#page=29"},   # printed page 27
] for kind, first, students, second, committee in (("law", "C-01", 420, "C-03", 450), ("forskrift", "C-02", 564, "C-04", 550))}
SUGGESTED = {"link_class": "suggested", "review_status": "unreviewed", "method": "subject_beside_duty_verb, version 2",
             "meaning": "found by this project's program from the words of the law; a candidate for a person to judge, never a statement of what the law requires"}
SUGGESTED_IN_REGULATIONS = {**SUGGESTED, "method": "subject_beside_duty_verb_in_regulations, version 1",
                            "meaning": "found by this project's program from the words of the regulation; a candidate for a person to judge, never a statement of what the regulation requires"}
# What an answer about candidates says of itself, by the kind of document they stand in: the two were measured apart.
DUTIES_BY_KIND = {"law": (SUGGESTED, DUTIES_MEASURED), "forskrift": (SUGGESTED_IN_REGULATIONS, DUTIES_MEASURED_IN_REGULATIONS)}
DUTY_ROW = ('SELECT c.*, s.number AS section_number, s.title AS section_title, s.ordinal, d.title AS document_title, d.short_title AS document_short_title '
            'FROM "duty_candidate" AS c JOIN "section" AS s ON s.id = c.section_id JOIN "document" AS d ON d.id = c.document_id')


COMMENTS_ARE = ("A comment is a directorate's own reading of a section, in its own words, from its rundskriv 'med kommentarer'. It is "
               "tied to the section by the Lovdata link the directorate gives. It is not the law and not this project's reading. A section "
               "with no comment here may still be commented on elsewhere: in a veileder, a letter or another directorate's rundskriv. "
               "Where link_basis is names_the_section, the text is a ministry's circular that says itself which section it is issued under.")


# A build whose rows are not all tied by the publisher itself (issue #152).
GUIDANCE_IS = ("A row with no comment is a page of a public body's rundskriv or veileder, or one of its letters of interpretation, that names the section. link_basis says how that is known: "
               "publisher_link is the publisher's own link to the section, cited_in_text is a citation in the page's text that a program found and no "
               "person has reviewed. Only citations that name their law are read, so a document may deal with the section and not be here. A page last "
               "changed before the law took effect, or before the section got its number, is not tied to it; the older changes in the notes under regulations are not read, so "
               "for a regulation a changed number is not seen. In a drawn sample of Udir's documents two AI readers found 40 of 40 ties right; in the sample before, of an earlier version of the program, 38 of 40. What kind of document it is does not say whether it is binding. "
               "quote is a passage of the page that names the section, in the body's own words and whole sentences; an empty quote means that none could be shown so, not that the page says nothing.")
COMMENTS_AND_GUIDANCE = {"link_class": "mixed", "review_status": "unreviewed", "method": f"{citedin.METHOD}, version {citedin.METHOD_VERSION}",
                         "meaning": "the documents and comments are the publishers' own; link_class on each row says whether the publisher (asserted) or this project's program "
                                    "(suggested, unreviewed) tied it to the section"}


def comments_say(db: Any) -> tuple[dict[str, Any], tuple[str, ...]]:
    """The class of statement and the caveats for the table ``rundskriv_comment``, by whether a program tied any of its rows."""
    has_guidance = db.execute("SELECT 1 FROM \"rundskriv_comment\" WHERE link_class = 'suggested' LIMIT 1").fetchone()
    return (COMMENTS_AND_GUIDANCE, (COMMENTS_ARE, GUIDANCE_IS)) if has_guidance else (ASSERTED, (COMMENTS_ARE,))


NOT_READ_NAMED = 10  # titles in the caveat; the build's notes have them all


def _not_read(db: Any) -> list[tuple[str, str, str]]:
    """The caveat in English, Norwegian and short Norwegian for each source with pages on its lists that this build could not read."""
    said: list[tuple[str, str, str]] = []
    for name, notes in (manifest_of(db)["notes"].get("guidance") or {}).items():
        pages = notes.get("pages_not_read") or []
        if not pages:
            continue
        titles = "; ".join(p["title"] or p["document_url"] for p in pages[:NOT_READ_NAMED])
        more = len(pages) - NOT_READ_NAMED
        letters = name.endswith("_statements")
        said.append((f"{len(pages)} of the pages on {notes['issuer']}'s list of {'letters of interpretation' if letters else 'rundskriv and guides'} could not be read when the data was "
             f"fetched, so they are missing here: {titles}{f'; and {more} more' if more > 0 else ''}. That says nothing about the documents themselves.",
            f"{len(pages)} av sidene på listen over {'tolkningsuttalelser' if letters else 'rundskriv og veiledere'} fra {notes['issuer']} kunne ikke leses da dataene ble hentet, "
            f"og mangler derfor her: {titles}{f'; og {more} til' if more > 0 else ''}. Det sier ingenting om dokumentene selv.",
            f"{len(pages)} av {'tolkningsuttalelsene' if letters else 'sidene'} fra {notes['issuer']} kunne ikke leses og mangler her; det sier ingenting om dem."))
    return said


def comments_not_read(db: Any) -> dict[str, str]:
    """A caveat, English to Norwegian, for each source with pages on its lists that this build could not read (issue #152).

    Such a page is missing from every section it cites. The caveat says so and says nothing else of the document.
    """
    return {english: norwegian for english, norwegian, _ in _not_read(db)}


def comments_not_read_short(db: Any) -> dict[str, str]:
    """The same caveats, English to their short Norwegian form (issue #415)."""
    return {english: short for english, _, short in _not_read(db)}


def comment_row(row: Mapping[str, Any]) -> dict[str, Any]:
    """A row of ``rundskriv_comment`` as it is answered and exported: the database keeps true and false as 1 and 0."""
    return dict(row, quote_cut=None if row["quote_cut"] is None else bool(row["quote_cut"]))


def section_comments(request: Request) -> Answer:
    """The directorates' comments to one section, in their own words, and the documents that name it."""
    if not request.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'rundskriv_comment'"):
        raise ApiError(404, "this build has no comments from rundskriv")
    request.one("section", request.path_args["id"])
    rows = request.rows('SELECT * FROM "rundskriv_comment" WHERE section_id = ? ORDER BY issuer, rundskriv, id', (request.path_args["id"],))
    statements, caveats = comments_say(request.db)
    not_read = comments_not_read(request.db)
    return Answer([comment_row(r) for r in rows], ("rundskriv_comment",), statements=statements, caveats=(*caveats, *not_read), norwegian=not_read,
                  norwegian_short=comments_not_read_short(request.db))


# Court decisions and preparatory works under a section (issues #153 and #151).
RULINGS_ARE = ("A row is a decision of Høyesterett from 1 November 2021 or later that names the section. The title and the summary are the court's own words. link_basis says whether the court lists the "
               "section as what the case was about (court_lists_it) or the title or summary names it (named_in_the_summary). A program read the citation, and no person has reviewed it. Decisions from "
               "before that day, the courts of appeal, the district courts, Trygderetten and the boards are not here, and neither is the text of the decision; so no row does not mean that no "
               "court has read the section. Whether a decision still states the law is for a lawyer to say.")
REMARKS_ARE = ("A row is one paragraph, word for word, of the recommendation Stortinget's committee gave on an act that made or changed the section, where that paragraph names it. A paragraph may give "
               "the ministry's proposal, the committee's view or a minority's; the heading over it often says which. The number is the one the recommendation uses, so where the numbering was changed before the act was passed, the paragraph may be about another section. A program tied it to the section, and no person has reviewed it. The remarks to each "
               "section in the government's bill are not here; a build that has read them gives them at /v1/sections/{id}/bill-remarks. Laws from before 2001, and changes the note under the section does not name, "
               "are not here either.")
BILLS_ARE = ("A row is what the ministry wrote of a section in the government's bill, word for word, as read at Kudos, DFØ's open collection of public documents. It is the government's proposal and not the law: "
             "Stortinget may have changed the wording or the numbers before the act was passed, and later acts may have changed the section since. A program tied the remark to the section by the act the bill led to, "
             "the law the headings name and the section's number, and no person has reviewed it. number_in_the_bill is set where the section's title shows that it got another number in the act. Paragraphs that seem to "
             "name a private person are left out and counted. Footnotes and tables in small type are left out too. Bills behind acts from before 2001, bills without a heading for each section, and the general chapters of a bill are not here; so no row does "
             "not mean that the bill says nothing of the section.")
FOUND_BY_CITATION = {"link_class": "suggested", "review_status": "unreviewed", "method": f"{citedin.METHOD}, version {citedin.METHOD_VERSION}",
                     "meaning": "the text is the court's own; this project's program tied it to the section by the citation in it, and no person has reviewed the tie"}
FOUND_BY_ACT = {"link_class": "suggested", "review_status": "unreviewed", "method": "act_that_changed_the_section_and_number_in_the_paragraph, version 1",
                "meaning": "the text is the committee's own; this project's program tied it to the section by the act that changed it and the number in the paragraph, and no person has reviewed the tie"}
FOUND_BY_HEADING = {"link_class": "suggested", "review_status": "unreviewed", "method": "act_of_the_bill_law_named_in_the_headings_and_number, version 1",
                    "meaning": "the text is the ministry's own; this project's program tied it to the section by the act the bill led to, the law the headings name and the number, and no person has reviewed the tie"}
REQUIREMENTS_ARE = ("A row is one requirement a circular or a supervision guide puts on the kommune, in the document's own words. It is not a duty in a law or regulation and is never counted with those. "
                    "Two AI models read each one. asks and difference are the first model's words; stands_in says where both found it: in the law too (law), in the law but with the document going further "
                    "than the law's words (sharper), not in the laws they looked in (circular), in another law the document names (elsewhere), or that they do not agree (models_differ). A few rows were read again later beside more of the law; later_reading says by which model and when, and stands_in follows it. No person has "
                    "reviewed it. It says where the words stand, never whether a requirement is lawful. For the ministries' circulars both models also said whether the law of today still says what the circular presupposes (law_today). Only 22 documents are read: R-35, H-2/14, Helsetilsynet's Internserien 2/2024, three circulars from Helsedirektoratet (of its comments to helse- og omsorgstjenesteloven only chapters 1 to 4) and 16 from the ministries at regjeringen.no. R-35 is given as it was last changed on 8 December 2026. "
                    "Where models_read_edition is set, the models read the requirement in that older edition, and a program found the same words in today's.")
FOUND_BY_TWO_MODELS = {"link_class": "suggested", "review_status": "unreviewed", "method": "read_by_claude_fable_5_2_and_again_by_claude_opus_5_6, version 1",
                       "meaning": "the quotes are the document's and the law's own words; two AI models found them and said how they compare, and no person has reviewed it"}
# What two models did not agree on and what is not in the law comes first, since that is what a person must look at.
REQUIREMENT_ROWS = ('SELECT * FROM "circular_requirement" WHERE {} = ? ORDER BY section_id, CASE stands_in WHEN \'circular\' THEN 0 WHEN \'sharper\' THEN 1 WHEN \'models_differ\' THEN 2 '
                    "WHEN 'elsewhere' THEN 3 ELSE 4 END, raised_by_ks IS NULL, place")
RULING_ROWS = 'SELECT * FROM "court_decision_section" WHERE {} = ? ORDER BY section_id, decided DESC, number DESC'
REMARK_ROWS = 'SELECT * FROM "preparatory_remark" WHERE {} = ? ORDER BY section_id, act_date DESC, act_id DESC, recommendation, place'

BILL_ROWS = 'SELECT * FROM "bill_remark" WHERE {} = ? ORDER BY section_id, act_date DESC, act_id DESC, bill, place'


def section_bill_remarks(request: Request) -> Answer:
    """What the ministry wrote of a section in the bills behind the acts that made or changed it, the newest act first."""
    if not _has_table(request.db, "bill_remark"):
        raise ApiError(404, "this build has no bills")
    request.one("section", request.path_args["id"])
    return Answer(request.rows(BILL_ROWS.format("section_id"), (request.path_args["id"],)), ("bill_remark",), statements=FOUND_BY_HEADING, caveats=(BILLS_ARE,))


def section_court_decisions(request: Request) -> Answer:
    """The decisions of Høyesterett that name a section, newest first."""
    if not _has_table(request.db, "court_decision_section"):
        raise ApiError(404, "this build has no court decisions")
    request.one("section", request.path_args["id"])
    return Answer(request.rows(RULING_ROWS.format("section_id"), (request.path_args["id"],)), ("court_decision_section",), statements=FOUND_BY_CITATION, caveats=(RULINGS_ARE,))


def section_preparatory_works(request: Request) -> Answer:
    """What the committees' recommendations behind the acts that made or changed a section say of it, the newest act first."""
    if not _has_table(request.db, "preparatory_remark"):
        raise ApiError(404, "this build has no preparatory works")
    request.one("section", request.path_args["id"])
    return Answer(request.rows(REMARK_ROWS.format("section_id"), (request.path_args["id"],)), ("preparatory_remark",), statements=FOUND_BY_ACT, caveats=(REMARKS_ARE,))


def requirement_row(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, **{k: json.loads(row[k]) for k in ("raised_by_ks", "later_reading", "generated_by", "checked_by") if isinstance(row[k], str)}}


def section_circular_requirements(request: Request) -> Answer:
    """What the circulars that are read ask of a kommune under a section, and whether the law asks for the same."""
    if not _has_table(request.db, "circular_requirement"):
        raise ApiError(404, "this build has no requirements from circulars")
    request.one("section", request.path_args["id"])
    rows = [requirement_row(r) for r in request.rows(REQUIREMENT_ROWS.format("section_id"), (request.path_args["id"],))]
    return Answer(rows, ("circular_requirement",), statements=FOUND_BY_TWO_MODELS, caveats=(REQUIREMENTS_ARE,))


def requirements_by_section(rows: Iterable[Mapping[str, Any]], sections: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """How many requirements each section of a document has from circulars, by where they stand, in the order of the document. Each
    row also says which circulars they are from, which models read them and the day, so that a page can say so beside the numbers."""
    counts: dict[str, dict[str, Any]] = {}
    circulars: dict[str, dict[str, dict[str, Any]]] = {}
    for r in rows:
        of = counts.setdefault(r["section_id"], {"requirements": 0, "law": 0, "sharper": 0, "circular": 0, "elsewhere": 0, "models_differ": 0, "law_changed": 0, "raised_by_ks": 0,
                                               **{k: r[k] for k in ("generated_by", "checked_by", "read_on")}})
        of["read_on"] = max(of["read_on"], r["read_on"])
        circulars.setdefault(r["section_id"], {})[r["circular_id"]] = {k: r[k] for k in ("circular_id", "circular_number", "publisher_url")}
        of["requirements"] += 1
        of[r["stands_in"]] += 1
        of["law_changed"] += r["law_today"] == "changed"
        of["raised_by_ks"] += r["raised_by_ks"] is not None
    return [{"section_id": s["id"], "section_number": s["number"], "section_title": s["title"], **counts[s["id"]],
             "circulars": [of for _, of in sorted(circulars[s["id"]].items())]} for s in sections if s["id"] in counts]


def document_circular_requirements(request: Request) -> Answer:
    """The sections of a law that circulars ask something under, with how many of the requirements go further than the law."""
    if not _has_table(request.db, "circular_requirement"):
        raise ApiError(404, "this build has no requirements from circulars")
    key = request.path_args["id"]
    request.one("document", key)
    rows = requirements_by_section([requirement_row(r) for r in request.rows(REQUIREMENT_ROWS.format("section_document_id"), (key,))],
                                   request.rows('SELECT id, number, title FROM "section" WHERE document_id = ? ORDER BY ordinal', (key,)))
    return Answer(rows, ("circular_requirement",), statements=FOUND_BY_TWO_MODELS, caveats=(REQUIREMENTS_ARE,))


# The sections of one document that have a comment, in the order of the document: where each comment is, not its words.
DOCUMENT_COMMENT_ROW = ('SELECT c.id, c.input, c.issuer, c.rundskriv, c.rundskriv_title, c.document_url, c.link_basis, c.section_id, s.number AS section_number, s.title AS section_title, c.heading, '
                        'c.comment_characters, c.last_changed, c.page_url, c.section_url FROM "rundskriv_comment" AS c JOIN "section" AS s ON s.id = c.section_id '
                        'WHERE c.document_id = ? ORDER BY s.ordinal, c.issuer, c.rundskriv, c.id')


def document_comments(request: Request) -> Answer:
    """The sections of a document with a directorate's comment, in the order of the document; the comments' words are on each section."""
    if not request.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'rundskriv_comment'"):
        raise ApiError(404, "this build has no comments from rundskriv")
    request.one("document", request.path_args["id"])
    rows = request.rows(DOCUMENT_COMMENT_ROW, (request.path_args["id"],))
    statements, caveats = comments_say(request.db)
    not_read = comments_not_read(request.db)
    return Answer(rows, ("rundskriv_comment",), statements=statements, caveats=(*caveats, *not_read), norwegian=not_read,
                  norwegian_short=comments_not_read_short(request.db), page={"comments": len(rows), "sections": len({r["section_id"] for r in rows})})


def _has_duties(request: Request) -> None:
    if not request.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'duty_candidate'"):
        raise ApiError(404, "this build has no duty candidates")


def _duty(row: dict[str, Any]) -> dict[str, Any]:
    return dict(row, statements=json.loads(row["statements"]) if isinstance(row["statements"], str) else row["statements"],
                kinds=json.loads(row["kinds"]), chain_levels=json.loads(row["chain_levels"]),
                also_states_a_right=bool(row["also_states_a_right"]), every_statement_followed_by_not=bool(row["every_statement_followed_by_not"]),
                under_kommuneloven=bool(row["under_kommuneloven"]))


def duty_kind_counts(db_rows: Callable[..., list[Any]], kind: str) -> dict[str, list[dict[str, Any]]]:
    """Candidates per kind of duty and per level in the result chain. A section with sentences of two kinds is counted under both."""
    out = {}
    for field, name, known in (("kinds", "kind", KINDS), ("chain_levels", "chain_level", CHAIN_LEVELS)):
        found = {r["value"]: r["n"] for r in db_rows(f'SELECT j.value, COUNT(*) AS n FROM "duty_candidate" AS c JOIN "document" AS d ON d.id = c.document_id, json_each(c.{field}) AS j '
                                                     "WHERE d.kind = ? GROUP BY j.value", (kind,))}
        out[field] = [{name: value, "candidates": found.get(value, 0)} for value in (*known, UNKNOWN)]
    for row in out["kinds"]:
        row["right_in_test"], row["read_in_test"] = sorted(DUTY_KINDS_TESTED[row["kind"]][:2]), DUTY_KINDS_TESTED[row["kind"]][2]
    return out


def duties(request: Request) -> Answer:
    """The laws, or the central regulations, that have a candidate, most candidates first (value case 9, a draft)."""
    _has_duties(request)
    kind = request.get("kind") or "law"
    if kind not in DUTIES_BY_KIND:
        raise ApiError(400, "kind must be law or forskrift")
    statements, measured = DUTIES_BY_KIND[kind]
    start = _offset(request)
    rows = request.rows('SELECT c.document_id, d.title, d.short_title, d.sections, d.in_force_state, d.in_force_next, COUNT(*) AS candidates, '
                        "SUM(c.levels != 'fylkeskommune') AS naming_a_kommune, SUM(c.levels != 'kommune') AS naming_a_fylkeskommune, d.ministries "
                        'FROM "duty_candidate" AS c JOIN "document" AS d ON d.id = c.document_id WHERE d.kind = ? GROUP BY c.document_id '
                        "ORDER BY candidates DESC, c.document_id LIMIT ? OFFSET ?", (kind, request.limit + 1, start))
    more = len(rows) > request.limit
    total = request.rows(f'SELECT COUNT(*) AS candidates, COUNT(DISTINCT c.document_id) AS {"laws" if kind == "law" else "regulations"}, '
                         'COALESCE(SUM(NOT c.under_kommuneloven), 0) AS candidates_outside_kommuneloven '
                         'FROM "duty_candidate" AS c JOIN "document" AS d ON d.id = c.document_id WHERE d.kind = ?', (kind,))[0]
    decrees = decrees_in_force(request.db)
    data = [{**document_row(r), "in_force_decree": brief_decree(decrees, r["document_id"])} for r in rows[: request.limit]]
    tables, said = _decrees_said(any(r["in_force_decree"] for r in data))
    return Answer(data, ("duty_candidate", "document", *tables), statements=statements, caveats=(*said, DUTIES_ARE, measured, DUTY_KINDS_ARE, DUTIES_COMPARED, CURRENT_LAW_ONLY),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None, **total, **duty_kind_counts(request.rows, kind), "outside_counts": DUTY_OUTSIDE_COUNTS[kind]})


def duty_candidates(request: Request) -> Answer:
    """The candidates of one kind of document, all or those with one kind of duty or level: the rows behind the counts of ``duties``."""
    _has_duties(request)
    kind = request.get("kind") or "law"
    if kind not in DUTIES_BY_KIND:
        raise ApiError(400, "kind must be law or forskrift")
    where, args = "", [kind]
    for name, field, known in (("kind_of_duty", "kinds", KINDS), ("chain_level", "chain_levels", CHAIN_LEVELS)):
        if (value := request.get(name)) is not None:
            if value not in (*known, UNKNOWN):
                raise ApiError(400, f"{name} must be one of " + ", ".join((*known, UNKNOWN)))
            where, args = where + f" AND EXISTS (SELECT 1 FROM json_each(c.{field}) AS j WHERE j.value = ?)", [*args, value]
    statements, measured = DUTIES_BY_KIND[kind]
    start = _offset(request)
    rows = request.rows(DUTY_ROW + f" WHERE d.kind = ?{where} ORDER BY c.document_id, s.ordinal LIMIT ? OFFSET ?", (*args, request.limit + 1, start))
    total = request.rows(f'SELECT COUNT(*) AS n FROM "duty_candidate" AS c JOIN "document" AS d ON d.id = c.document_id WHERE d.kind = ?{where}', tuple(args))[0]["n"]
    more = len(rows) > request.limit
    return Answer([_duty(r) for r in rows[: request.limit]], ("duty_candidate", "section"), statements=statements, caveats=(DUTIES_ARE, measured, DUTY_KINDS_ARE),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None, "candidates": total})


def document_duties(request: Request) -> Answer:
    """The candidates of one law or regulation, in the order of its text."""
    _has_duties(request)
    statements, measured = DUTIES_BY_KIND[request.one("document", request.path_args["id"])["kind"]]
    start = _offset(request)
    rows = request.rows(DUTY_ROW + " WHERE c.document_id = ? ORDER BY s.ordinal LIMIT ? OFFSET ?", (request.path_args["id"], request.limit + 1, start))
    more = len(rows) > request.limit
    return Answer([_duty(r) for r in rows[: request.limit]], ("duty_candidate", "section"), statements=statements, caveats=(DUTIES_ARE, measured, DUTY_KINDS_ARE),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None})


def section_duties(request: Request) -> Answer:
    """Whether a section is a candidate: one row or none."""
    _has_duties(request)
    section = request.one("section", request.path_args["id"])
    statements, measured = DUTIES_BY_KIND[request.one("document", section["document_id"])["kind"]]
    rows = request.rows(DUTY_ROW + " WHERE c.section_id = ?", (request.path_args["id"],))
    return Answer([_duty(r) for r in rows], ("duty_candidate", "section"), statements=statements, caveats=(DUTIES_ARE, measured, DUTY_KINDS_ARE))


MORE_DUTIES_ARE = (
    "A row is a section of a law or a central regulation that may put a duty on a kommune or fylkeskommune and that is not on the first list of candidates. found_by says who found it: words "
    "is a second set of written rules, for forms the first program does not know (\"Kommunen gir tillatelse\", \"er ansvarlig for\", \"kan ikke\"). "
    "Sections that name a kommune or a body of one were read. Of the sections that do not, only those in the 60 laws and 142 regulations that already had at least three sections on the lists are read, and none in the rest. "
    "There levels is often empty: the words are for instance about the school, or a pupil's right, and that the kommune is the one who must act is the models' reading. No row is reviewed, and no lawyer has judged a section: this is a draft for a person to go through.")
MORE_DUTIES_BY_AI = (
    "Where found_by says model, a language model read the section on the day written_on, and a second model read it again without being told the answer and agreed. The model's answer is stored; no "
    "model is called when the data is made or read. borderline is true when a model says that the duty is only a limit on something the kommune may choose, or holds only when "
    "it has chosen something, or that lawyers could differ; it is also true when the section names an election board that is not the kommune's, listed in other_boards. How often these finds are right is not measured. The project's QA, another AI session, read 15 finds drawn at random "
    "against the text of the law: 10 were clear duties, 2 say who has authority, and 3 were not duties; those 3 were marked as borderline. No person has checked the sample.")
MORE_DUTIES_MEASURED = (
    "Measured on 22 December 2026 on 400 sections drawn from those that name a kommune, none read before. The key was made by four AI models and, where they differed, by one of them; no "
    "lawyer has checked it, and the two models that found the rows are among the four, so the figures are probably too good. Of the sections with a duty, the first list has 52 per cent in laws and "
    "45 per cent in regulations; with the second set of rules 65 and 59. The project's QA, another AI session, read 10 finds by the second set of rules drawn at random, and all 10 were duties. A duty in a section "
    "that never names a kommune is found only in the 60 laws and 142 regulations that are read whole: of 100 such sections in all laws and regulations, 7 had one, and the range is wide. "
    "Checked on 24 December 2026 against the editors' notes in KF Delegeringsreglement, as the public page of Kongsvinger kommune showed them that day. Claude Fable 5.2 read the sections the notes call a duty and our lists lacked, "
    "without seeing the notes, and called some of them a duty. Counting those as missing, the lists had about 79 per cent of the duties in laws, and about 65 per cent in the six regulations the register covers. "
    "After that, 672 sections that name no kommune were added. With the first 105 of them, from four laws, the share in laws became about 89 per cent. That is probably too good, since Claude Fable 5.2 also read those sections. It was not counted again with the other 567.")
MORE_DUTIES_SUGGESTED = {"link_class": "suggested", "review_status": "unreviewed", "method": "kommune_duty_in_other_words, version 1; or a language model, named in generated_by",
                         "meaning": "found by this project's program or by a language model from the words of the section; a candidate for a person to judge, never a statement of what the law requires"}
MORE_DUTY_ROW = ('SELECT m.*, s.number AS section_number, s.title AS section_title, s.ordinal, d.title AS document_title, d.short_title AS document_short_title '
                 'FROM "more_duty" AS m JOIN "section" AS s ON s.id = m.section_id JOIN "document" AS d ON d.id = m.document_id')


def more_duties_say(db: sqlite3.Connection) -> tuple[str, ...]:
    """What is said about the further candidates. The words about a model's finds stand only in a build that has one."""
    by_ai = db.execute('SELECT 1 FROM "more_duty" WHERE generated_by IS NOT NULL LIMIT 1').fetchone()
    return (MORE_DUTIES_ARE, *([MORE_DUTIES_BY_AI] if by_ai else []), MORE_DUTIES_MEASURED)


def _has_more_duties(request: Request) -> None:
    if not _has_table(request.db, "more_duty"):
        raise ApiError(404, "this build has no further duty candidates")


def _more_duty(row: dict[str, Any]) -> dict[str, Any]:
    read = lambda value: json.loads(value) if isinstance(value, str) else value  # noqa: E731
    return dict(row, **{name: read(row[name]) for name in ("found_by", "statements", "other_boards", "generated_by", "confirmed_by")}, only_a_ban=bool(row["only_a_ban"]),
                borderline=None if row["borderline"] is None else bool(row["borderline"]), under_kommuneloven=bool(row["under_kommuneloven"]))


_BY_WORDS, _BY_MODEL = ("SUM(m.method IS NOT NULL)", "SUM(m.generated_by IS NOT NULL)")


def more_duties(request: Request) -> Answer:
    """The laws, or the central regulations, with a section the first list lacks, most sections first."""
    _has_more_duties(request)
    kind = request.get("kind") or "law"
    if kind not in DUTIES_BY_KIND:
        raise ApiError(400, "kind must be law or forskrift")
    start = _offset(request)
    of_kind = 'FROM "more_duty" AS m JOIN "document" AS d ON d.id = m.document_id WHERE d.kind = ?'
    rows = request.rows('SELECT m.document_id, d.title, d.short_title, d.sections, d.in_force_state, d.in_force_next, COUNT(*) AS found, '
                        f"{_BY_WORDS} AS found_by_words, {_BY_MODEL} AS found_by_a_model {of_kind} GROUP BY m.document_id ORDER BY found DESC, m.document_id LIMIT ? OFFSET ?",
                        (kind, request.limit + 1, start))
    total = request.rows(f'SELECT COUNT(*) AS found, COUNT(DISTINCT m.document_id) AS {"laws" if kind == "law" else "regulations"}, COALESCE({_BY_WORDS}, 0) AS found_by_words, '
                         f"COALESCE({_BY_MODEL}, 0) AS found_by_a_model, COALESCE(SUM(m.borderline), 0) AS borderline {of_kind}", (kind,))[0]
    return Answer(rows[: request.limit], ("more_duty", "document"), statements=MORE_DUTIES_SUGGESTED, caveats=(*more_duties_say(request.db), CURRENT_LAW_ONLY),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if len(rows) > request.limit else None, **total})


def document_more_duties(request: Request) -> Answer:
    """The further candidates of one law or regulation, in the order of its text."""
    _has_more_duties(request)
    request.one("document", request.path_args["id"])
    start = _offset(request)
    rows = request.rows(MORE_DUTY_ROW + " WHERE m.document_id = ? ORDER BY s.ordinal LIMIT ? OFFSET ?", (request.path_args["id"], request.limit + 1, start))
    return Answer([_more_duty(r) for r in rows[: request.limit]], ("more_duty", "section"), statements=MORE_DUTIES_SUGGESTED, caveats=more_duties_say(request.db),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if len(rows) > request.limit else None})


def section_more_duties(request: Request) -> Answer:
    """Whether a section is a further candidate: one row or none."""
    _has_more_duties(request)
    request.one("section", request.path_args["id"])
    rows = request.rows(MORE_DUTY_ROW + " WHERE m.section_id = ?", (request.path_args["id"],))
    return Answer([_more_duty(r) for r in rows], ("more_duty", "section"), statements=MORE_DUTIES_SUGGESTED, caveats=more_duties_say(request.db))


DUTY_SERVICES_ARE = (
    "A row is a section of a law that may put a duty on a kommune, and what two language models, reading it apart, say it asks for: a service to a user (service), a rule for how a service or a case "
    "is handled (how), or something the kommune must do for itself (own). not_a_duty means that they found no duty on a kommune in it. No person has checked a row.")
DUTY_SERVICES_NONE = (
    "An empty service_types on a row of sort service means that none of the services on this project's own list covers what the section asks for. The list is a draft and is not complete. It does not "
    "say that kommuner do not give the service, and a row says nothing about any one kommune. The two models read the sections before Regel-IDE's list was taken in; named_as_basis_of holds the services on "
    "the list that Regel-IDE states the section as the legal basis of. That the service covers what the section asks for is not read.")
DUTY_SERVICES_READ = (
    "Claude Opus 5.6 and Claude Fable 5.2 read 1,000 sections of laws on 24 December 2026, without seeing each other's answers. They sorted 914 of them the same way. In 113 they differed on the sort, or on "
    "whether a service on the list covers the duty or which, and a third reading by Claude Opus 5.6 decided. That two models agree does not show that they are right; how often they are right is not measured. Regulations, "
    "laws not in force, duties on the fylkeskommune alone and the sections of laws put on the lists of candidates later are not read.")
DUTY_SERVICES_SUGGESTED = {"link_class": "suggested", "review_status": "unreviewed", "method": "two language models, named in generated_by and also_read_by",
                           "meaning": "what language models read out of the words of the section; a candidate for a person to judge, never a statement of what the law requires"}
DUTY_SERVICE_ROW = ('SELECT m.*, s.number AS section_number, s.title AS section_title, d.title AS document_title, d.short_title AS document_short_title '
                    'FROM "duty_service" AS m JOIN "section" AS s ON s.id = m.section_id JOIN "document" AS d ON d.id = m.document_id')
DUTY_SERVICE_ORDER = " ORDER BY m.document_id, s.ordinal"
DUTY_SERVICE_CAVEATS = (DUTY_SERVICES_ARE, DUTY_SERVICES_NONE, DUTY_SERVICES_READ)
DUTY_SERVICE_SORTS = ("service", "how", "own", "not_a_duty")


def _duty_service(db: sqlite3.Connection, rows: Iterable[Any]) -> list[dict[str, Any]]:
    """The rows with their lists read, and each service by id and name."""
    names = dict(db.execute('SELECT id, label FROM "service_type"'))
    stated: dict[str, list[str]] = {}
    for section, service in db.execute("SELECT section_id, service_type_id FROM \"service_type_basis\" WHERE source = 'regelide_kommune' AND section_id IS NOT NULL ORDER BY section_id, service_type_id"):
        stated.setdefault(section, []).append(service)
    read = lambda value: json.loads(value) if isinstance(value, str) else value  # noqa: E731
    return [{**{k: v for k, v in dict(r).items() if k != "service_types"}, "services": [{"id": i, "label": names[i]} for i in read(r["service_types"])],
             "named_as_basis_of": [{"id": i, "label": names[i]} for i in stated.get(r["section_id"], []) if i not in read(r["service_types"])],
             "generated_by": read(r["generated_by"]), "also_read_by": read(r["also_read_by"]), "agreed": bool(r["agreed"]), "unsure": bool(r["unsure"])} for r in rows]


def _has_duty_services(request: Request) -> None:
    if not _has_table(request.db, "duty_service"):
        raise ApiError(404, "this build has no reading of which service meets a duty")


def duty_services(request: Request) -> Answer:
    """The duties with what they ask for and the services that meet them, in the order of the laws; ``page`` counts all of them, or those of one law."""
    _has_duty_services(request)
    sort, found, document = (request.get(name) for name in ("sort", "found", "document"))
    if sort and sort not in DUTY_SERVICE_SORTS:
        raise ApiError(400, "sort must be service, how, own or not_a_duty")
    if found and found not in ("yes", "no"):
        raise ApiError(400, "found must be yes or no")
    of, args = (" WHERE m.document_id = ?", [document]) if document else (" WHERE 1 = 1", [])
    empty = "m.service_types = '[]'"
    total = request.rows(f'SELECT COUNT(*) AS duties, COUNT(DISTINCT m.document_id) AS laws, {", ".join(f"COALESCE(SUM(m.sort = {chr(39)}{s}{chr(39)}), 0) AS {s}" for s in DUTY_SERVICE_SORTS)}, '
                         f'COALESCE(SUM(m.sort = \'service\' AND {empty}), 0) AS service_not_found, '
                         f'COALESCE(SUM(m.sort = \'service\' AND {empty} AND m.section_id IN (SELECT section_id FROM "service_type_basis" WHERE source = \'regelide_kommune\')), 0) AS of_them_named_by_another_source FROM "duty_service" AS m{of}', tuple(args))[0]
    where = of + (" AND m.sort = ?" if sort else "") + ("" if not found else f" AND {empty}" if found == "no" else f" AND NOT {empty}")
    start = _offset(request)
    rows = request.rows(DUTY_SERVICE_ROW + where + DUTY_SERVICE_ORDER + " LIMIT ? OFFSET ?", (*args, *([sort] if sort else []), request.limit + 1, start))
    return Answer(_duty_service(request.db, rows[: request.limit]), ("duty_service", "section"), statements=DUTY_SERVICES_SUGGESTED, caveats=DUTY_SERVICE_CAVEATS,
                  page={"limit": request.limit, "next_after": str(start + request.limit) if len(rows) > request.limit else None, **total})


def section_duty_service(request: Request) -> Answer:
    """What the models read out of one section: one row or none."""
    _has_duty_services(request)
    request.one("section", request.path_args["id"])
    rows = request.rows(DUTY_SERVICE_ROW + " WHERE m.section_id = ?", (request.path_args["id"],))
    return Answer(_duty_service(request.db, rows), ("duty_service", "section"), statements=DUTY_SERVICES_SUGGESTED, caveats=DUTY_SERVICE_CAVEATS)


def _screening(request: Request) -> tuple[str, bool, bool]:
    if not request.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'document_indicator'"):
        raise ApiError(404, "this build has no counts for screening")
    with_forms = bool(request.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'form_link'"))
    with_duties = bool(request.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'duty_candidate'"))
    known = [b for b in SCREENING_BY if (with_forms or b != "forms") and (with_duties or b != "duty_candidates")]
    by = request.get("by") or "regulations_under"
    if by not in known:
        raise ApiError(400, "by must be one of " + ", ".join(known))
    return by, with_forms, with_duties


SUPERVISION_IS = ("A row is a section of a law where a program found words that may give a state body supervision, or a sanction (an order to put something right, a "
                  "fine or an administrative penalty), that a kommune can meet. The program reads the words and nothing else. When they name a kommune, or say that "
                  "chapter 30 of kommuneloven holds, the row is marked kommuneplikt: a duty only kommuner have. When they only say that the law shall be followed, it is "
                  "marked aktorplikt: a duty a kommune may have like others, if the law holds for it. Many of those laws concern no kommune. Appeals, regulations and "
                  "criminal punishment are not read. No row is reviewed, and no lawyer has judged a section.")
SUPERVISION_MEASURED = ("Measured on 22 December 2026, for version 1 of the program, by two AI sessions that read apart, one of them the session that wrote it. Rows that name a "
                        "kommune: all 26 sections were read, and both found the power and the kind of duty right in all 26. The writer had seen most of them before; for the writer this "
                        "is not a test on unseen sections. Rows with general words: of 25 drawn sections with supervision, 9 and 11 give a power a kommune can meet, and of 25 "
                        "with a sanction only, 13 and 15; the rest mostly concern others. One law, matsvinnloven, is on the list and says that its supervision and coercive "
                        "fine do not hold for kommuner. Folkehelseloven § 32 is marked aktorplikt, and both readers call it a kommuneplikt. The list lacks more than it has: of "
                        "70 drawn sections that have a word of supervision, fine or order and are not marked, both found 7 that give a power a kommune can meet as an actor. "
                        "Scaled up, some 300 such sections are not on the list (the range is about 130 to 720), and the rows with general words hold about 90. The two readers "
                        "found none among the 70 over duties only kommuner have; that does not show that there are none. Of the 23 laws DFØ lists in report 2024:14, the "
                        "program finds the section DFØ names in 21, another section in one, and nothing in helseberedskapsloven.")
SUPERVISION_SUGGESTED = {"link_class": "suggested", "review_status": "unreviewed", "method": "state_body_beside_supervision_or_sanction, version 1",
                         "meaning": "found by this project's program from the words of the law; a candidate for a person to judge, never a statement of what the law allows"}
SUPERVISION_ROW = ('SELECT p.*, s.number AS section_number, s.title AS section_title, s.ordinal, d.title AS document_title, d.short_title AS document_short_title, '
                   'd.in_force_state, d.in_force_next FROM "supervision_power" AS p JOIN "section" AS s ON s.id = p.section_id JOIN "document" AS d ON d.id = p.document_id')
SUPERVISION_ORDER = " ORDER BY p.over, p.document_id, s.ordinal, p.id"  # those over a kommune first


def _has_supervision(request: Request) -> None:
    if not _has_table(request.db, "supervision_power"):
        raise ApiError(404, "this build has no supervision powers")


def _supervision(row: dict[str, Any]) -> dict[str, Any]:
    return dict(row, statements=json.loads(row["statements"]), chapter_30_applies=bool(row["chapter_30_applies"]),
                duty_sections_referred_to=json.loads(row["duty_sections_referred_to"]) if row["duty_sections_referred_to"] else None)


def supervision_powers(request: Request) -> Answer:
    """Every section that may give a state body supervision or a sanction a kommune can meet, those over a kommune first."""
    _has_supervision(request)
    start, where, values = _offset(request), [], []
    for name, known in (("over", ("kommune", "law")), ("power", ("supervision", "sanction"))):
        if value := request.get(name):
            if value not in known:
                raise ApiError(400, f"{name} must be {' or '.join(known)}")
            where.append(f"p.{name} = ?")
            values.append(value)
    only = " WHERE " + " AND ".join(where) if where else ""
    rows = request.rows(SUPERVISION_ROW + only + SUPERVISION_ORDER + " LIMIT ? OFFSET ?", (*values, request.limit + 1, start))
    total = request.rows('SELECT COUNT(*) AS rows, COUNT(DISTINCT p.document_id) AS laws FROM "supervision_power" AS p' + only, tuple(values))[0]
    data = with_law_decree(map(_supervision, rows[: request.limit]), decrees_in_force(request.db))
    tables, said = _decrees_said(any(r["in_force_decree"] for r in data))
    return Answer(data, ("supervision_power", "section", *tables), statements=SUPERVISION_SUGGESTED,
                  caveats=(SUPERVISION_IS, SUPERVISION_MEASURED, CURRENT_LAW_ONLY, *said),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if len(rows) > request.limit else None, **total})


def section_supervision_powers(request: Request) -> Answer:
    """The rows of one section: none, or one per power and per whom it falls on."""
    _has_supervision(request)
    request.one("section", request.path_args["id"])
    rows = request.rows(SUPERVISION_ROW + " WHERE p.section_id = ?" + SUPERVISION_ORDER, (request.path_args["id"],))
    data = with_law_decree(map(_supervision, rows), decrees_in_force(request.db))
    tables, said = _decrees_said(any(r["in_force_decree"] for r in data))
    return Answer(data, ("supervision_power", "section", *tables), statements=SUPERVISION_SUGGESTED,
                  caveats=(SUPERVISION_IS, SUPERVISION_MEASURED, CURRENT_LAW_ONLY, *said))


REPORTING_IS = ("A row is a section of a law or a central regulation where a program found words that may make a kommune or fylkeskommune report (give a report, or give a state "
                "body data or a notice), document what is done, or keep a register. The program reads only the sentences this project's duty reader has marked, and only the words. "
                "recipients says who the words name as the one who gets it, not who uses it. Whether a state body already has the data is not known here. Accounts, budgets, "
                "plans and sending on an application or a complaint are not read. No row is reviewed, and no lawyer has judged a section.")
REPORTING_MEASURED = ("Measured on 22 December 2026, for version 1 of the program, by two AI sessions that read apart, one of them the session that wrote it. The test is on half of all "
                      "sections; the writer says that the rules were written from the other half only, and nothing but its word shows that. All 52 marked sections in the test half were "
                      "read: 51 and 52 ask a kommune for one of the three. The list lacks much: of 40 drawn sections that the duty reader marks and this list does not have, and that "
                      "have a word of reporting, documents, notices or registers, 13 and 17 ask for one of the three. Scaled up, about 56 or 73 sections in that half are not on the "
                      "list (the range is about 35 to 196), against the 52 that are: about as many as it has, or more. Of 40 drawn sections with such a word that the duty reader does "
                      "not mark, neither found any; that does not show that there are none.")
REPORTING_SUGGESTED = {"link_class": "suggested", "review_status": "unreviewed", "method": "reporting_words_in_a_kommune_duty, version 1",
                       "meaning": "found by this project's program from the words of the law; a candidate for a person to judge, never a statement of what the law requires"}
REPORTING_ROW = ('SELECT p.*, s.number AS section_number, s.title AS section_title, s.ordinal, d.title AS document_title, d.short_title AS document_short_title, d.kind AS document_kind '
                 'FROM "reporting_duty" AS p JOIN "section" AS s ON s.id = p.section_id JOIN "document" AS d ON d.id = p.document_id')
REPORTING_ORDER = " ORDER BY d.kind DESC, p.document_id, s.ordinal, p.id"  # those of laws first


def _has_reporting(request: Request) -> None:
    if not _has_table(request.db, "reporting_duty"):
        raise ApiError(404, "this build has no reporting duties")


def _reporting(row: dict[str, Any]) -> dict[str, Any]:
    return dict(row, **{name: json.loads(row[name]) for name in ("asks_for", "recipients", "statements")})


def reporting_duties(request: Request) -> Answer:
    """Every section that may make a kommune report, document or keep a register, those of laws first."""
    _has_reporting(request)
    start, where, values = _offset(request), [], []
    for name, column, known in (("asks_for", "p.asks_for", ("report", "document", "register")), ("recipient", "p.recipients", ("state", "own_council")),
                                ("kind", "d.kind", ("law", "forskrift"))):
        if value := request.get(name):
            if value not in known:
                raise ApiError(400, f"{name} must be {' or '.join(known)}")
            where.append(f"{column} = ?" if name == "kind" else f"EXISTS (SELECT 1 FROM json_each({column}) WHERE value = ?)")
            values.append(value)
    only = " WHERE " + " AND ".join(where) if where else ""
    rows = request.rows(REPORTING_ROW + only + REPORTING_ORDER + " LIMIT ? OFFSET ?", (*values, request.limit + 1, start))
    total = request.rows('SELECT COUNT(*) AS rows, COUNT(DISTINCT p.document_id) AS documents FROM "reporting_duty" AS p JOIN "document" AS d ON d.id = p.document_id' + only,
                         tuple(values))[0]
    data = with_law_decree(map(_reporting, rows[: request.limit]), decrees_in_force(request.db))
    tables, said = _decrees_said(any(r["in_force_decree"] for r in data))
    return Answer(data, ("reporting_duty", "section", *tables), statements=REPORTING_SUGGESTED,
                  caveats=(REPORTING_IS, REPORTING_MEASURED, CURRENT_LAW_ONLY, *said),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if len(rows) > request.limit else None, **total})


def section_reporting_duties(request: Request) -> Answer:
    """The row of one section, or none."""
    _has_reporting(request)
    request.one("section", request.path_args["id"])
    rows = request.rows(REPORTING_ROW + " WHERE p.section_id = ?" + REPORTING_ORDER, (request.path_args["id"],))
    data = with_law_decree(map(_reporting, rows), decrees_in_force(request.db))
    tables, said = _decrees_said(any(r["in_force_decree"] for r in data))
    return Answer(data, ("reporting_duty", "section", *tables), statements=REPORTING_SUGGESTED,
                  caveats=(REPORTING_IS, REPORTING_MEASURED, CURRENT_LAW_ONLY, *said))


WHO_CAN_CHANGE_IS = ("For a law the answer is Stortinget, with the words of the Constitution. For a regulation the answer is what the sections it names as its basis say themselves: a program finds the sentences that let "
                     "a body make regulations, and gives them word for word. It does not know which of the sentences the regulation was made under. The power can have been passed on to another body; where the header names an act whose title says so, that act is shown. Where no "
                     "such sentence is found, none is given. The ministry is the one Lovdata's header names; it is not said to hold the power. Nobody has reviewed this.")
WHO_CAN_CHANGE_SAY = {"link_class": "suggested", "review_status": "unreviewed", "method": "words_that_let_a_body_make_regulations, version 2",
                      "meaning": "the law's own sentences, found by this project's program; a person must judge what they mean for this regulation"}
WHO_CAN_CHANGE_TABLES = ("rule_power", "reference", "section", "document")
CONSTITUTION, LAW_POWER = "law:1814-05-17-0", ("75", "Det tilkommer Stortinget", "å gi og oppheve lover")


def law_power(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """What the Constitution says of who makes laws: the basis of every law but the Constitution itself. Empty when its words are not in the build."""
    found = db.execute('SELECT id, text FROM "section" WHERE document_id = ? AND number = ?', (CONSTITUTION, LAW_POWER[0])).fetchone()
    if not found or not all(words in (found[1] or "") for words in LAW_POWER[1:]):
        return []
    return [{**_named_sections(db, {found[0]})[found[0]], "powers": [{"quote": " … ".join(LAW_POWER[1:]), "bodies": ["Stortinget"]}], "passes_on": False}]


def who_can_change_of(db: sqlite3.Connection, document: Mapping[str, Any]) -> dict[str, Any]:
    """Who can change a law or a regulation, by the words of the law (issue #593). ``basis`` has the sections and whole acts it rests on, in the order of the header."""
    ministries = json.loads(document["ministries"]) if isinstance(document["ministries"], str) else document["ministries"]
    head = {"document_id": document["id"], "kind": document["kind"], "constitution": document["id"] == CONSTITUTION, "ministries": ministries or []}
    if document["kind"] == "law":
        return {**head, "basis": [] if head["constitution"] else law_power(db)}
    targets = [(r[0], r[1]) for r in db.execute('SELECT to_id, to_kind FROM "reference" WHERE type = \'HJEMLER\' AND from_document_id = ? AND to_id IS NOT NULL ORDER BY id', (document["id"],))]
    ids = list(dict.fromkeys(t for t, kind in targets if kind == "section"))
    wholes = list(dict.fromkeys(t for t, kind in targets if kind in ("law", "forskrift")))
    quotes = {i: [{"quote": r[0], "bodies": json.loads(r[1])} for r in db.execute('SELECT quote, bodies FROM "rule_power" WHERE section_id = ? ORDER BY ordinal', (i,))] for i in ids}
    named = _named_sections(db, set(ids))
    acts = {i: dict(db.execute('SELECT id AS document_id, title AS document_title, short_title AS document_short_title FROM "document" WHERE id = ?', (i,)).fetchone() or {"document_id": i, "document_title": None, "document_short_title": None}) for i in wholes}
    return {**head,
            "basis": [{**named[i], "powers": quotes[i], "passes_on": passes_on(named[i]["document_title"])} for i in ids if i in named]
                     + [{"section_id": None, "section_number": None, "section_title": None, **acts[i], "powers": [], "passes_on": passes_on(acts[i]["document_title"])} for i in wholes]}


def who_can_change(request: Request) -> Answer:
    """Which body can change a law or a regulation, with the sentence that says so (issue #593)."""
    if not _has_table(request.db, "rule_power"):
        raise ApiError(404, "this build does not say who can change an act")
    return Answer(who_can_change_of(request.db, request.one("document", request.path_args["id"])), WHO_CAN_CHANGE_TABLES, statements=WHO_CAN_CHANGE_SAY, caveats=(WHO_CAN_CHANGE_IS,))


OUTDATED_IS = ("A row is a section of a current law or central regulation with a link, made by Lovdata, to a provision that a program could not find in current law. It is a possible outdated "
               "reference and not a fault: many cite old law on purpose, some links are wrong where the law is right, and some names fit the law in force today. No row is reviewed, and the number of rows "
               "is not a number of faults. A provision is called repealed only when Lovdata's note or an act in Norsk Lovtidend says so, and the row has the words. Rows whose own words show that "
               "old law is meant (transitional rules, repeals), or that name a law without a number, are left out here and are in the open data.")
OUTDATED_CHECKS = ("A row is checked when somebody has sent a report with a source, and the project has opened the source and found that it says what the report says. The row then shows the answer, the source "
                   "and the report. Two checks that disagree are both shown. It is no lawyer's review. People report the rows that look wrong, so the checks cannot say how often the list is right; "
                   "only the rows of the random sample can, when all of them are read.")
OUTDATED_MISSES = ("The list lacks references Lovdata has not linked, references to a section that exists and now says something else, and section numbers not found where a regulation cites. "
                   "Norsk Lovtidend is read from 2001, so a law or regulation repealed before that is shown as not found and not as repealed.")
OUTDATED_FAULTS = ("faults names the findings in the list of possible faults that are about this very reference: a language model has read it and written what is wrong, why it matters and a proposed correction. They are the "
                   "model's and unreviewed, and no lawyer has checked them. A row without one is either not read yet, or read and not found to be a likely fault; the data does not say which.")
OUTDATED_SUGGESTED = {"link_class": "suggested", "review_status": "unreviewed", "method": "link_to_a_provision_that_is_gone, version 1",
                      "meaning": "found by this project's program from Lovdata's own links; a possible outdated reference for a person to check, never a statement that the law is wrong"}
OUTDATED_TABLES = ("outdated_reference", "section")
OUTDATED_ROW = ('SELECT r.id, r.document_id, r.section_id, r.kind, r.cited_document_id, r.cited_section_id, r.cited_paths, r.citation, r.words, r.links, r.evidence, r.lovdata_footnotes, '
                'r.mentions_kommune, r.in_sample, r.review_status, s.number AS section_number, s.title AS section_title, d.title AS document_title, d.short_title AS document_short_title, '
                'd.kind AS document_kind, c.title AS cited_document_title, c.short_title AS cited_document_short_title '
                'FROM "outdated_reference" AS r JOIN "section" AS s ON s.id = r.section_id JOIN "document" AS d ON d.id = r.document_id LEFT JOIN "document" AS c ON c.id = r.cited_document_id '
                'WHERE r.set_aside IS NULL')
OUTDATED_ORDER = " ORDER BY d.kind DESC, r.document_id, s.ordinal, r.id"  # those in laws first


def outdated_checks(db: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """The checks of each row, oldest first; empty for a build that was given none."""
    found: dict[str, list[dict[str, Any]]] = {}
    if _has_table(db, "outdated_reference_check"):
        for check in db.execute('SELECT reference_id, answer, source, source_says, report, checked_on FROM "outdated_reference_check" ORDER BY checked_on, id'):
            found.setdefault(check["reference_id"], []).append({k: check[k] for k in ("answer", "source", "source_says", "report", "checked_on")})
    return found


def outdated_faults(db: sqlite3.Connection) -> dict[str, list[str]]:
    """The findings about each row that somebody has not closed; empty for a build without the list of possible faults."""
    found: dict[str, list[str]] = {}
    if _has_table(db, "outdated_reference_fault"):
        for tie in db.execute('SELECT t.reference_id, t.fault_id FROM "outdated_reference_fault" AS t JOIN "rule_fault" AS f ON f.id = t.fault_id WHERE f.state IN (\'open\', \'text_changed\') ORDER BY t.fault_id'):
            found.setdefault(tie["reference_id"], []).append(tie["fault_id"])
    return found


def outdated_tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return OUTDATED_TABLES + tuple(name for name in ("outdated_reference_check", "outdated_reference_fault") if _has_table(db, name))


def outdated_caveats(db: sqlite3.Connection) -> tuple[str, ...]:
    return (OUTDATED_IS, OUTDATED_CHECKS, *((OUTDATED_FAULTS,) if _has_table(db, "outdated_reference_fault") else ()), OUTDATED_MISSES, CURRENT_LAW_ONLY)


def outdated_reference(row: dict[str, Any], checks: dict[str, list[dict[str, Any]]], faults: Mapping[str, list[str]]) -> dict[str, Any]:
    return dict(row, cited_paths=json.loads(row["cited_paths"]), lovdata_footnotes=json.loads(row["lovdata_footnotes"]), evidence=json.loads(row["evidence"]) if row["evidence"] else None,
                mentions_kommune=bool(row["mentions_kommune"]), in_sample=bool(row["in_sample"]), checks=checks.get(row["id"], []),
                faults=faults.get(row["id"], []))


def outdated_references(request: Request) -> Answer:
    """Every possible outdated reference the words do not explain, those in laws first, each with what a check of it came to (issue #559)."""
    if not _has_table(request.db, "outdated_reference"):
        raise ApiError(404, "this build has no list of possible outdated references")
    start, where, values = _offset(request), "", []
    if kind := request.get("kind"):
        if kind not in ("law", "forskrift"):
            raise ApiError(400, "kind must be law or forskrift")
        where, values = " AND d.kind = ?", [kind]
    checks, faults = outdated_checks(request.db), outdated_faults(request.db)
    rows = request.rows(OUTDATED_ROW + where + OUTDATED_ORDER + " LIMIT ? OFFSET ?", (*values, request.limit + 1, start))
    ids = [r["id"] for r in request.rows('SELECT r.id FROM "outdated_reference" AS r JOIN "document" AS d ON d.id = r.document_id WHERE r.set_aside IS NULL' + where, tuple(values))]
    return Answer([outdated_reference(r, checks, faults) for r in rows[: request.limit]], outdated_tables(request.db), statements=OUTDATED_SUGGESTED,
                  caveats=outdated_caveats(request.db),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if len(rows) > request.limit else None, "rows": len(ids), "checked": sum(i in checks for i in ids), "with_faults": sum(i in faults for i in ids)})


RULE_FAULT_TABLES = ("rule_fault",)
RULE_FAULTS_ARE = ("A row is a possible fault in a law, a regulation, a circular or another public source: the words, what they do not fit with, why it matters and a proposed correction. A language model found "
                   "and wrote it, and another model went through it. No lawyer and none of the bodies responsible has checked it, so it is a proposal for the body to look at and not a proven fault. "
                   "basis says how sure it is: source_says (the publisher or the body itself says it), text_shows (seen by reading the two texts) or models_agree (a judgement two models share). weight is the "
                   "model's judgement of what matters most and not a measured figure. harm is a model's sorting of what can go wrong, given for the rows of weight 1 only.")
RULE_FAULTS_REACH = ("The list is what was found and not every fault there is, so a law or a body with few rows is not shown to have fewer faults. All laws and central regulations were searched by a program and the hits read by a model; "
                     "of circulars only the ones this project has read are here. A body with many rows also has many rules.")
RULE_FAULTS_STATE = ("For laws and regulations the words are looked up in Lovdata's text each time the portal is built. When they are gone the row says text_changed. It says fixed only when somebody has read the new text, "
                     "with the day and the new words. Circulars and registers were last read on the day in held_on.")
RULE_FAULTS_SAY = {"link_class": "suggested", "review_status": "unreviewed", "meaning": "found and written by a language model and gone through by another; a possible fault for the body responsible to judge, never a statement that a rule is invalid"}
RULE_FAULT_JSON = ("responsible", "against", "fix", "closed", "harm", "generated_by", "checked_by")
RULE_FAULT_CAVEATS = (RULE_FAULTS_ARE, RULE_FAULTS_REACH, RULE_FAULTS_STATE)
RULE_FAULT_ORDER = (" ORDER BY CASE state WHEN 'open' THEN 0 WHEN 'text_changed' THEN 1 WHEN 'fixed' THEN 2 ELSE 3 END, weight, CASE basis WHEN 'source_says' THEN 0 WHEN 'text_shows' THEN 1 ELSE 2 END, "
                    "COALESCE(document_id, ''), title, place, id")


def rule_fault(row: Mapping[str, Any]) -> dict[str, Any]:
    return dict(row, **{k: json.loads(row[k]) if row[k] else None for k in RULE_FAULT_JSON}, mentions_kommune=bool(row["mentions_kommune"]))


def rule_faults(request: Request) -> Answer:
    """Possible faults in the rules, open ones first and what matters most before the rest."""
    if not _has_table(request.db, "rule_fault"):
        raise ApiError(404, "this build has no list of possible faults in the rules")
    start, where, values = _offset(request), [], []
    if body := request.get("responsible"):
        where, values = ["EXISTS (SELECT 1 FROM json_each(responsible) WHERE value = ?)"], [body]
    if state := request.get("state"):
        if state not in RULE_FAULT_STATES:
            raise ApiError(400, "state must be one of " + ", ".join(RULE_FAULT_STATES))
        where, values = [*where, "state = ?"], [*values, state]
    asked = ' FROM "rule_fault"' + (" WHERE " + " AND ".join(where) if where else "")
    rows = request.rows("SELECT *" + asked + RULE_FAULT_ORDER + " LIMIT ? OFFSET ?", (*values, request.limit + 1, start))
    total = request.rows("SELECT COUNT(*) AS n" + asked, tuple(values))[0]["n"]
    return Answer([rule_fault(r) for r in rows[: request.limit]], RULE_FAULT_TABLES, statements=RULE_FAULTS_SAY, caveats=RULE_FAULT_CAVEATS,
                  page={"limit": request.limit, "next_after": str(start + request.limit) if len(rows) > request.limit else None, "rows": total})


KOR_IS = ("A row is a reporting duty the state has put on kommuner or fylkeskommuner, as Kommunalt rapporteringsregister (KOR) states it. Brønnøysundregistrene keeps the register, "
          "and the state bodies report to it. A row is a form or a data delivery, not a section of law. Its legal basis is what the register states, looked up in Lovdata's packs; "
          "nothing is inferred from a name or a purpose. Many rows state only a general duty to give data to Statistisk sentralbyrå, or a law with no section. Whether the register "
          "has every duty is not known here. on_the_duty_list and on_the_reporting_list say whether this project's unreviewed drafts have the section too.")
KOR_FIGURES = ("The minutes are the register's estimate of the time one submission takes. submissions_per_year is as each body wrote it: some give the sum for the country, some what "
               "one kommune sends. The two must not be multiplied, or summed over rows, into the time kommuner use on reporting.")
KOR_STATEMENTS = {"link_class": "asserted", "review_status": None,
                  "meaning": "stated by the register itself; target_status says whether the document named is in Lovdata's packs"}
_KOR_JSON = ("deadlines", "asks_for", "reuses", "areas", "how_it_comes", "organisation_forms", "other_basis")


def kor_duties_of(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Every duty in KOR with the legal bases it states, by name."""
    bases: dict[str, list[dict[str, Any]]] = {}
    for row in db.execute('SELECT l.*, s.title AS to_section_title, d.title AS to_document_title, d.short_title AS to_document_short_title, d.kind AS to_document_kind FROM "kor_link" AS l '
                          'LEFT JOIN "section" AS s ON s.id = l.to_id LEFT JOIN "document" AS d ON d.id = l.to_document_id ORDER BY l.duty_id, l.id'):
        link = dict(row)
        for name in ("title_names_another_document", "on_the_duty_list", "on_the_reporting_list"):
            link[name] = None if link[name] is None else bool(link[name])
        bases.setdefault(link.pop("duty_id"), []).append(link)
    return [dict(row, **{name: json.loads(row[name]) for name in _KOR_JSON}, legal_basis=bases.get(row["id"], [])) for row in map(dict, db.execute('SELECT * FROM "kor_duty" ORDER BY title, id'))]


def _kor(request: Request, on: Callable[[dict[str, Any]], bool] | None = None) -> Answer:
    if not _has_table(request.db, "kor_duty"):
        raise ApiError(404, "this build has no duties from Kommunalt rapporteringsregister")
    start, rows = _offset(request), kor_duties_of(request.db)
    if on:
        rows = [r for r in rows if any(on(basis) for basis in r["legal_basis"])]
    return Answer(rows[start: start + request.limit], ("kor_duty", "kor_link"), statements=KOR_STATEMENTS, caveats=(KOR_IS, KOR_FIGURES, FORMS_NOT_IN_PACK),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if len(rows) > start + request.limit else None, "rows": len(rows)})


def kor_duties(request: Request) -> Answer:
    """The register whole, by name."""
    return _kor(request)


def section_kor_duties(request: Request) -> Answer:
    """The duties in KOR that state this section as a legal basis."""
    section = request.one("section", request.path_args["id"])["id"]
    return _kor(request, lambda basis: basis["to_id"] == section)


def document_kor_duties(request: Request) -> Answer:
    """The duties in KOR that state this document, or a section of it, as a legal basis."""
    document = request.one("document", request.path_args["id"])["id"]
    return _kor(request, lambda basis: basis["to_document_id"] == document)


def _offset(request: Request) -> int:
    after = request.get("after")
    if after is not None and not after.isdigit():
        raise ApiError(400, "after must be the page.next_after of the answer before")
    return int(after or 0)


def screening(request: Request) -> Answer:
    """Documents by one count, largest first (value case 11). The order is the count asked for and nothing else."""
    by, _, with_duties = _screening(request)
    sql, args = ('SELECT i.*, d.title, d.short_title FROM "document_indicator" AS i JOIN "document" AS d ON d.id = i.document_id WHERE i."' + by + '" > 0', [])
    if kind := request.get("kind"):
        if kind not in ("law", "forskrift"):
            raise ApiError(400, "kind must be law or forskrift")
        sql, args = sql + " AND i.kind = ?", [kind]
    start = _offset(request)
    rows = request.rows(f'{sql} ORDER BY i."{by}" DESC, i.document_id LIMIT ? OFFSET ?', [*args, request.limit + 1, start])
    more = len(rows) > request.limit
    return Answer(rows[: request.limit], ("document_indicator", "document"), statements=COUNTED,
                  caveats=(SCREENING_IS, SCREENING_OVERLAP, SCREENING_LIMITS, CURRENT_LAW_ONLY) + ((DUTIES_ARE,) if with_duties else ()),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None, "by": by})


def document_screening(request: Request) -> Answer:
    """The sections of one document that have a count, by one count, largest first."""
    by, _, with_duties = _screening(request)
    request.one("document", request.path_args["id"])
    start = _offset(request)
    rows = request.rows('SELECT i.*, s.number, s.title FROM "section_indicator" AS i JOIN "section" AS s ON s.id = i.section_id '
                        f'WHERE i.document_id = ? ORDER BY i."{by}" DESC, s.ordinal LIMIT ? OFFSET ?', (request.path_args["id"], request.limit + 1, start))
    more = len(rows) > request.limit
    return Answer(rows[: request.limit], ("section_indicator", "section"), statements=COUNTED,
                  caveats=(SCREENING_IS, SCREENING_OVERLAP, SCREENING_LIMITS) + ((DUTIES_ARE,) if with_duties else ()),
                  page={"limit": request.limit, "next_after": str(start + request.limit) if more else None, "by": by})


def eu_act(request: Request) -> Answer:
    """The documents that link one EU act."""
    act = request.path_args["act"]
    sql, args = 'SELECT p.*, d.kind, d.title, d.short_title FROM "eu_act_document" AS p JOIN "document" AS d ON d.id = p.document_id WHERE p.act = ?', [act]
    if relation := _relation(request):
        sql += f" AND p.{relation} > 0"
    rows, page = request.page(sql, args, key="document_id", alias="p")
    if not rows and request.get("after") is None and not request.rows('SELECT 1 FROM "eu_act_document" WHERE act = ? LIMIT 1', (act,)):
        raise ApiError(404, f"no document in this build links the EU act {act!r}")
    # Lovdata writes some links to an act with a * at the end. Nobody here knows what the star says, so the two forms are
    # kept apart; an answer for one says that the other exists.
    other = act[:-1] if act.endswith("*") else act + "*"
    others = request.rows('SELECT COUNT(*) AS n FROM "eu_act_document" WHERE act = ?', (other,))[0]["n"]
    notes = ()
    local: dict[str, str] = {}
    local_short: dict[str, str] = {}
    if others:
        page["other_form"] = {"act": other, "documents": others}
        notes = (f"The same number is also written {other!r} in links, in {others} document(s) that are not in this answer. "
                 "The two forms are not merged, since it is not known what the star says.",)
        local = {notes[0]: f"Samme nummer er også skrevet «{other}» i lenker, i {others} dokument(er) som ikke står i dette svaret. "
                           "De to skrivemåtene er ikke slått sammen, fordi det ikke er kjent hva stjernen betyr."}
        local_short = {notes[0]: f"Lenker som skriver nummeret «{other}», er ikke med i dette svaret."}
    return Answer(rows, ("eu_act_document", "document"), statements=EU_STATEMENTS,
                  caveats=(*notes, EU_MENTION, EU_RELATION, EU_MEASURED, CURRENT_LAW_ONLY), page=page, norwegian=local, norwegian_short=local_short)


def eu_acts(request: Request) -> Answer:
    """Every EU act some document links, with how many documents."""
    sql, args = "SELECT act, COUNT(*) AS documents, SUM(mentions) AS mentions, SUM(carries_out > 0) AS documents_that_carry_it_out FROM eu_act_document", []
    if (after := request.get("after")) is not None:
        sql, args = sql + " WHERE act > ?", [after]
    rows = request.rows(sql + " GROUP BY act ORDER BY act LIMIT ?", [*args, request.limit + 1])
    more = len(rows) > request.limit
    rows = rows[: request.limit]
    return Answer(rows, ("eu_act_document",), statements=EU_STATEMENTS, caveats=(EU_MENTION, EU_RELATION, CURRENT_LAW_ONLY),
                  page={"limit": request.limit, "next_after": rows[-1]["act"] if more else None})


RELATION = Param("relation", "carries_out or names")

# The same sentences in Norwegian, for a page in Norwegian. The English ones stay the API's own words; an answer carries
# both, in the same order. A sentence made for one answer brings its Norwegian with it in ``Answer.norwegian``.
NORWEGIAN: dict[str, str] = {
    OUTSIDE_TEXT_IS: ("Denne teksten står i dokumentet utenfor paragrafene, slik vedlegg, EU-rettsakter og merknader gjør. En tabell er skrevet med én linje per rad. "
                      "Der et program finner tegn på opplysninger om privatpersoner, vises teksten ikke. "
                      "Er navnet lest og kan det være en privatpersons, er bare navnet tatt ut, og «[navn utelatt]» står i stedet. Programmet kan overse et navn."),
    ACCURACY_IS: ("Dette er tellinger i et trukket utvalg, ikke en poengsum og ikke et anslag for hele grafen. En KI-økt leste kilden og skrev, etter eget utsagn, ned hva "
                  "den fant før den åpnet grafens svar. Ingen person og ingen jurist har telt, og ingen rad er validert."),
    ACCURACY_LIMITS: ("Utvalget er lite, og henvisninger til samme paragraf er ikke uavhengige av hverandre. Den virkelige usikkerheten er derfor større enn intervallet "
                      "viser. Tellingen er gjort én gang, på filene og koden den oppgir, og gjøres ikke på nytt når grafen bygges igjen. Det ordsøket ikke fant, "
                      "mangler også i tellingen. Rundskriv, rettsavgjørelser og forarbeider er verken i grafen eller i tellingen."),
    ACCURACY_BASES: ("At en oppgitt hjemmel lander på paragrafen skjemaet nevner, sier ikke at paragrafen er riktig hjemmel for skjemaet. Det er en juridisk "
                     "vurdering og er ikke målt."),
    DECREES_ARE: ("Forskriftene om ikraftsetting er lest fra Norsk Lovtidend. De er funnet på tittelen og satt ved siden av Lovdatas felt i pakken med "
                  "gjeldende lover, som kan ligge etter; feltet er ikke endret. Hvilke paragrafer en forskrift setter i kraft, står i teksten i den og er "
                  "ikke lest. En lov uten en slik forskrift her er ikke dermed uten ikraftsetting."),
    CHECKLIST_POINTS_ARE: ("Et sjekkpunkt er DiBKs eget: ordene, temaet, søknadstypene, datoen og hjemmelen er kopiert ord for ord fra de nasjonale sjekklistene for byggesak den dagen kilden ble lest. "
                           "Noen få punkter tilhører en kommune eller KOSTRA, og eieren står ved hvert punkt. DiBKs veiledning, utfall og regler er ikke med. En skrivefeil i kilden vises og rettes ikke. "
                           "Et sted som ikke er i dataene, er ikke dermed opphevet."),
    CHECKLIST_READINGS_ARE: ("Hvilket sted i loven hvert punkt nevner, har KI lest ut fra ordene i sjekklisten og slått opp i dataene. Ingen har kontrollert det. At stedet finnes, sier ikke at det er riktig hjemmel. "
                             "Vi sier bare at et ledd ikke finnes der leddene i paragrafen er talt. Lovdatas noter om endringer er lest for lover, ikke for forskrifter."),
    CHECKLIST_DOUBTS_ARE: ("Der KI stiller spørsmål ved en hjemmel, er det KIs analyse: Stedet ser ut til å handle om noe annet enn det punktet spør om. En annen KI ble spurt for seg og kom til det samme. "
                           "Ingen av dem er jurist, og ingen person har validert det. Hvert spørsmål bygger på et sitat fra paragrafen slik den står i dataene. Finnes ikke sitatet der lenger, er spørsmålet tatt ut."),
    STATE_MORE_ARE: ("KI har skrevet disse tjenestene ut fra statlige virksomheters egne nettsider og offentlige registre. Ingen har validert dem, og listen er ikke fullstendig. For noen har KI bare sett tittelen på siden eller en "
                     "oppføring i et register, og det står ved tjenesten. KI har også lett etter paragrafene. Der det ikke står noen, fant den ingen. Det betyr ikke at tjenesten mangler hjemmel."),
    FORM_PREVIEWS_ARE: ("En forhåndsvisning er tegnet ut fra definisjonen eieren av skjemaet har publisert i Altinn, slik den var den dagen den ble hentet. Den er ikke skjemaet og kan ikke sendes. Et felt som bare vises etter "
                        "visse svar, er merket, men regelen står ikke her. Lister skjemaet henter for den som er logget inn, er ikke med."),
    LIFE_EVENTS_ARE: ("KI har valgt livshendelsene, skrevet hva man trenger, lest hva hver tjeneste ber om, og foreslått hvordan det kan bli enklere. Ingen fagperson har kontrollert det, ingen har målt det, og ikke alle møter alle tjenestene. "
                      "Hvor mange en hendelse gjelder, er SSBs tall, og KI har valgt hvilket tall som hører til. En hendelse uten tall er en vi ikke har funnet tall for."),
    PROTOTYPES_ARE: ("En demo er bygd av KI fra byggegrunnlaget for en tjeneste, eller fra lov og veiledere, for å vise hva de er nok til. Sakene i den er oppdiktet, ingen fagperson har kontrollert reglene, "
                     "og ingen kan bruke den som en tjeneste. At den består testtilfellene, sier bare at den gir svarene som er skrevet ned for dem. De fleste av svarene har også KI skrevet."),
    WHO_CAN_CHANGE_IS: ("For en lov er svaret Stortinget, med Grunnlovens egne ord. For en forskrift er svaret det paragrafene den bygger på, selv sier: Et program finner setningene som lar noen gi forskrift, og gjengir dem ord for ord. "
                        "Vi vet ikke hvilken av setningene forskriften er gitt etter, og makten kan være gitt videre til et annet organ. Der lovgrunnlaget nevner et vedtak som etter tittelen gir makt videre, vises det. Der vi ikke fant en slik setning, sier vi det. Departementet er det Lovdata oppgir; vi sier ikke at det har makten. Ingen har validert dette."),
    ROLE_BRIEFS_ARE: ("Hver oppsummering er skrevet av KI før siden ble bygd, for én type leser: hva som skjer, hva som endrer seg, og hva som må avgjøres, med alternativer fra flere fag. "
                      "Den bygger på lover i dataene våre og på navngitte offentlige kilder, og ingen har validert den. Hver påstand sier om den er fakta, analyse eller forslag, og hva den bygger på. "
                      "Sitatene fra loven er slått opp i dataene. Ingen har kontrollert at de andre kildene sier det som gjengis her. Ingen i rollene er intervjuet. Det er mennesker som bestemmer."),
    MEETING_STEPS_ARE: ("Hva et medlem av kommunestyret kan gjøre før, i og etter møtet, er skrevet av KI før siden ble bygd, ut fra paragrafene i kommuneloven som er sitert. Ingen har validert det. "
                        "Det er ikke alt loven sier, og kommunen kan ha egne regler i tillegg."),
    SERVICE_IDEAS_ARE: ("Hver idé til å gi en tjeneste til flere er skrevet av KI før siden ble bygd, ut fra loven og navngitte sider om hva andre har gjort. Ingen har validert den. "
                        "KI har lest sidene, og ingen har kontrollert at de sier det som gjengis her. Det som virket i én kommune, trenger ikke å virke i en annen. Ideene er ikke rangert. "
                        "Det er mennesker som bestemmer."),
    CHANGE_ALTERNATIVES_ARE: ("Hva som taler for og mot hver type alternativ til en regelendring, er skrevet av KI før siden ble bygd, ut fra paragrafene det vises til. Ingen har validert det. "
                              "Teksten er skrevet for regler som gjelder kommuner. Den er den samme for alle paragrafer og sier ingenting om paragrafen som skal endres. Rekkefølgen er ikke en rangering, og ingen er pekt ut som best. "
                              "Et alternativ som mangler en av de to sidene, er ikke med. Det er mennesker som bestemmer."),
    LATER_LAW_IS: ("En nyere lov med akkurat samme korte navn, som er vedtatt, men ikke i kraft i dataene våre. Navnet er det eneste tegnet: ingen har kontrollert at den nye loven skal ta over for den "
                   "gamle, og en nyere lov med et annet navn blir ikke funnet."),
    SECTION_WAYS_ARE: ("Hva et alternativ kan være for denne paragrafen, og hva som taler for og mot det, er skrevet av KI før siden ble bygd, ut fra paragrafene det vises til. Ingen har validert det. "
                       "Slike forslag finnes bare for noen få paragrafer som mange viser til. Det kan finnes flere alternativer, og ingen er rangert eller pekt ut som best. Det er mennesker som bestemmer."),
    BACKGROUND_TEXTS_ARE: ("Spørsmålene til statsråden, og hva som taler for og mot hver handlemåte, er skrevet av KI før siden ble bygd, ut fra paragrafene det vises til. Ingen har validert det. "
                           "Teksten er den samme for alle paragrafer. Et spørsmål blir bare foreslått ved siden av det dataene ikke sier om paragrafen. Rekkefølgen er ikke en rangering, og ingen partier får råd. "
                           "Det er mennesker som bestemmer."),
    SCENARIO_LAWS_ARE: ("Valgene er simulatorens. KI har lest hvilke paragrafer et valg berører, og om loven må endres, kanskje må endres, åpner for det i dag, lar Stortinget bestemme det hvert år eller er bundet av en internasjonal avtale. "
                        "Ingen har validert koblingene, og de er ikke komplette: En paragraf som ikke er nevnt, kan likevel bli berørt. Dette er ikke juridisk rådgivning."),
    SIMPLIFICATION_IS: ("Dette er mulige måter å gjøre reglene enklere på. Et program har funnet hvert tegn i teksten, i hodet på regelen eller i et register, og ingen har validert dem. Hvor ofte hvert tegn har rett, er målt av to KI-modeller på små utvalg, "
                        "og ingen jurist har lest dem. Alderen på en regel vises, men er aldri en grunn. Hva som kan gjøres, og hva som taler for og imot, er skrevet av KI. Ingen av funnene sier at en regel er uten bruk eller opphevet. Mennesker bestemmer."),
    BUDGET_TIES_ARE: ("KI har koblet lover, kapitler i lover og paragrafer til de postene i statsbudsjettet som betaler for det de handler om. Ingen har validert koblingene. Beløpet gjelder hele posten og er aldri det en paragraf koster. "
                      "De fleste lovene er ikke koblet, og det betyr ikke at de er gratis. En kobling er utelatt når posten har fått et annet navn i det nyeste budsjettet."),
    TOPICS_ARE: ("Temaene er prosjektets egen inndeling av KOSTRA-funksjoner og lover. Tallene er SSBs. De fleste er nøkkeltall kommunene selv rapporterer (KOSTRA). Der det står at vi har regnet, har vi delt tallet på antall innbyggere eller på et annet av SSBs tall. "
                 "Kommunen er sammenlignet med kommunene i samme av fem størrelsesgrupper. Gruppene er prosjektets, ikke SSBs. At et tall er lavere eller høyere enn i ni av ti av dem, er ingen dom og ingen rangering: "
                 "Behov, avstander, alder og måten regnskapet føres på betyr også noe, og i en liten kommune kan noen få personer flytte tallet mye fra år til år. Et tall som ikke kan stemme, for eksempel over 100 prosent, "
                 "vises slik SSB har det, er merket, og er ikke sammenlignet med noe. At et tall mangler, betyr at SSB ikke har det, ikke at det er null. "
                 "SSB har årene før en kommune fikk nytt nummer, under det gamle nummeret. Der har vi hentet dem, og siden viser hvilket nummer det var. Der kommunen kom av en deling, gjelder det gamle nummeret et annet område, og vi viser ikke de årene."),
    TOPIC_TEXTS_ARE: ("Hva kommunestyret bestemmer, spørsmålene ved siden av et tall og veiene videre med hva som taler for og mot, er skrevet av KI før siden ble bygd, ut fra paragrafene det vises til. Ingen har validert det. "
                      "Teksten er skrevet for alle kommuner og ikke for én: KI har ikke lest kommunens egne saker. Et spørsmål vises der tallet er blant de høyeste eller laveste for kommuner på samme størrelse. "
                      "Rekkefølgen er ikke en rangering, og ingen vei er pekt ut som best. Det er mennesker som bestemmer."),
    NOTICE_TEXTS_ARE: ("Hva som taler for og mot hver handlemåte når en paragraf bak et skjema er endret, og spørsmålene til etaten, er skrevet av KI før siden ble bygd, ut fra paragrafene det vises til. "
                       "Ingen har validert det. Teksten er den samme for alle endringer. Den er ikke med i varselet til kunden og sier ikke hva en kunde må gjøre. Rekkefølgen er ikke en rangering. Det er mennesker som bestemmer."),
    HAZARD_TEXTS_ARE: ("Hva som taler for og mot hvert tiltak når en skole, et sykehjem eller et annet viktig sted ligger i en faresone, og spørsmålene kommunen kan stille først, er skrevet av KI før siden ble bygd, ut fra paragrafene det vises til. "
                       "Ingen har validert det. Teksten er den samme for alle kommuner og sier ikke noe om ett bestemt bygg. Rekkefølgen er ikke en rangering. Det er mennesker som bestemmer."),
    MINISTRY_TEXTS_ARE: ("Hva som taler for og mot hver måte å følge opp et funn fra Riksrevisjonen på, og hver måte å gjøre kravene til kommunene færre eller enklere på, er skrevet av KI før siden ble bygd, "
                         "ut fra paragrafene det vises til. Ingen har validert det. Teksten er den samme for alle funn, lover og departementer. Rekkefølgen er ikke en rangering, og teksten sier ikke at en lov er "
                         "unødvendig. Det er mennesker som bestemmer."),
    AREA_TEXTS_ARE: ("Hva som taler for og mot hver måte en bedrift kan følge opp rapporteringen på, og hver måte en innbygger kan gå videre med en tjeneste eller et vedtak på, er skrevet av KI før siden ble bygd, "
                     "ut fra paragrafene det vises til. Ingen har validert det. Teksten er den samme for alle. Rekkefølgen er ikke en rangering, og teksten sier ikke at noen har en plikt eller en rett. "
                     "Det er mennesker som bestemmer."),
    DECISION_SHEETS_ARE: ("Et beslutningsark er skrevet av en KI før siden ble bygd, og ingen har validert det. For hvert utsagn står det om det er fakta fra en kilde, KI-ens "
                          "analyse eller KI-ens forslag, og hvilke fakta det bygger på. Arket setter «som i dag» og minst to andre valg opp mot de samme punktene. Et tomt "
                          "punkt er ikke vurdert. Ingen valg får poeng, rangeres eller kalles best, og arket sier ikke at et valg er lovlig. Om en paragraf sier skal, kan "
                          "eller hvordan, er KI-ens lesning. Det er mennesker som avgjør."),
    KOSTRA_FUNCTIONS_ARE: ("Tallene er SSBs sum for hele landet av hva kommunene brukte på hver KOSTRA-funksjon i ett år (tabell 12367, kommunen med "
                           "sine egne foretak): netto og brutto driftsutgifter i 1000 kroner, slik SSB oppgir dem. De er regnskap, ikke budsjett, og "
                           "ikke hva en tjeneste koster: en funksjon kan romme flere tjenester, og en tjeneste kan være fordelt på flere funksjoner. "
                           "SSBs egne grupper av funksjoner er SSBs summer og står for seg; de er aldri lagt sammen med funksjonene. Et tall SSB ikke "
                           "oppgir, står tomt med SSBs merke, aldri som null. Fylkeskommunenes funksjoner er ikke med."),
    KOSTRA_INDICATORS_ARE: ("Hvert tall er SSBs, fra KOSTRA-tabellen og for året som står ved det. Kommunene rapporterer tallene til SSB selv. Et tall svarer bare på det "
                            "teksten ved tallet sier: et tall over null sier ikke at en kommune oppfyller plikten i paragrafen, og null sier ikke at den bryter den."),
    KOSTRA_INDICATOR_TIES_ARE: ("At et tall har med paragrafen å gjøre, er prosjektets utkast, laget av en KI-økt. Ikke validert: ingen person har kontrollert koblingen. Ved hvert "
                                "tall står det om SSBs egen tekst nevner paragrafen, eller om prosjektet har satt de to ved siden av hverandre."),
    KOSTRA_INDICATOR_GAPS: ("En kommune uten tall telles for seg og leses aldri som null. SSBs egne tegn står i stedet: «.» at det ikke er mulig å oppgi tall, «..» at "
                            "tallgrunnlaget mangler eller er for usikkert til å publiseres, «:» at tallet er holdt tilbake. Summen er prosjektets egen, over kommunene som har et tall."),
    KOSTRA_PARTS_ARE: ("Tallene er SSBs, for hele landet og ett år. Utgiftene er delt opp så langt SSB deler dem: etter hva pengene er brukt til, og for bygg og veier også etter noen av "
                       "oppgavene. Der SSB ikke oppgir kroner for oppgavene, står det et antall eller ingenting. Et antall er aldri gjort om til kroner. Teksten om hva tjenesten omfatter, er "
                       "departementets egen, fra veilederen til regnskapet. Hvilke tjenester som hører til et område, er vår liste, og den vises bare når tjenestene summerer til SSBs eget tall. "
                       "En del av utgiften er ikke en innsparing, og den sier ikke hva tjenesten burde koste."),
    KOSTRA_TIES_ARE: ("Tjenestetypene ved en funksjon er prosjektets utkast: hver av dem nevner selv funksjonen, og ingen er validert. En funksjon som "
                      "ingen tjenestetype nevner, er bare ikke beskrevet ennå; noe mer sies ikke om den. Andelen av netto driftsutgifter på funksjoner "
                      "med en tjenestetype er en telling i kroner, ikke en poengsum."),
    RULINGS_ARE: ("En rad er en avgjørelse fra Høyesterett fra 1. november 2021 eller senere som nevner paragrafen. Tittelen og sammendraget er domstolens egne ord. Raden sier om domstolen selv "
                  "fører opp paragrafen som det saken gjaldt, eller om tittelen eller sammendraget nevner den. Et program har lest henvisningen, og ingen har kontrollert den. Avgjørelser fra før den "
                  "dagen, lagmannsrettene, tingrettene, Trygderetten og nemndene er ikke med, og heller ikke avgjørelsens fulle tekst. At ingen rad står her, betyr derfor ikke at ingen domstol "
                  "har tolket paragrafen. Om en avgjørelse fortsatt gir uttrykk for gjeldende rett, må en jurist vurdere."),
    REQUIREMENTS_ARE: ("En rad er ett krav et rundskriv eller en tilsynsveileder stiller til kommunen, med dokumentets egne ord. Det er ikke en plikt i lov eller forskrift, og det telles aldri sammen med slike. "
                       "To KI-modeller har lest hvert krav. Setningen om hva kommunen skal gjøre, og setningen om forskjellen, er skrevet av den første. Begge har sagt om kravet også står i loven, om dokumentet går "
                       "lenger enn lovens ord, eller om det ikke står i lovene de lette i. Der de er uenige, står det. Noen få krav er lest på nytt senere mot mer av loven; da gjelder det svaret, og det står ved kravet. Ingen person har kontrollert det. Det sier hvor ordene står, aldri om et krav er lovlig. "
                       "For departementenes rundskriv har begge også svart på om loven i dag sier det rundskrivet bygger på. Svaret er KIs lesning, og det sier ikke når loven ble endret. "
                       "Bare 22 dokumenter er lest: R-35, H-2/14, Helsetilsynets Internserien 2/2024, tre rundskriv fra Helsedirektoratet (av kommentarene til helse- og omsorgstjenesteloven bare kapittel 1 til 4) og 16 fra departementene på regjeringen.no. R-35 gjengis slik det var etter endringen 8. desember 2026. Der det står, leste KI kravet i utgaven fra 2020, og et program fant de samme ordene i dagens tekst."),
    BILLS_ARE: ("En rad er det departementet skrev om en paragraf i regjeringens lovforslag, ord for ord, lest i Kudos, DFØs åpne samling av offentlige dokumenter. Det er regjeringens forslag og ikke loven: "
                "Stortinget kan ha endret ordlyden eller nummeret før loven ble vedtatt, og senere lover kan ha endret paragrafen. Et program har koblet merknaden til paragrafen ut fra hvilken lov forslaget ble til, "
                "hvilken lov overskriftene nevner, og nummeret. Ingen har kontrollert det. Der tittelen viser at paragrafen fikk et annet nummer i loven, står nummeret fra forslaget. Avsnitt som ser ut til å "
                "navngi en privatperson, er utelatt og telt. Fotnoter og tabeller med liten skrift er også utelatt. Lover fra før 2001, forslag uten egen overskrift for hver paragraf og de generelle kapitlene i forslaget er ikke med. At ingen rad står her, betyr "
                "derfor ikke at forslaget ikke sier noe om paragrafen."),
    REMARKS_ARE: ("En rad er ett avsnitt, ord for ord, fra innstillingen Stortingets komité ga om en lov som laget eller endret paragrafen, der avsnittet nevner den. Et avsnitt kan gjengi "
                  "departementets forslag, komiteens syn eller et mindretalls syn; overskriften over det sier ofte hvilket. Nummeret er det innstillingen bruker, så hvis nummereringen ble endret før loven ble vedtatt, kan avsnittet gjelde en annen paragraf. Et program har koblet det til paragrafen, og ingen har kontrollert det. "
                  "Departementets merknader til hver paragraf i regjeringens lovforslag er ikke med her; der de er lest, står de for seg. Lover fra før 2001, og endringer som ikke står i noten under "
                  "paragrafen, er heller ikke med."),
    COMMENTS_ARE: ("En kommentar er et direktorats egen lesning av en paragraf, med direktoratets egne ord, fra et rundskriv «med kommentarer». "
                   "Den er knyttet til paragrafen med Lovdata-lenken direktoratet selv oppgir. Den er ikke loven og ikke dette prosjektets lesning. "
                   "En paragraf uten kommentar her kan likevel være kommentert andre steder: i en veileder, et brev eller et annet direktorats rundskriv. "
                   "En tekst kan i stedet være et rundskriv fra et departement, som selv sier hvilken paragraf det gjelder."),
    GUIDANCE_IS: ("En rad uten kommentar er en side i et rundskriv eller en veileder, eller en tolkningsuttalelse, som nevner paragrafen. Vi vet det enten fra "
                  "utgiverens egen lenke til paragrafen, eller fra en henvisning i teksten som et program har funnet og ingen har kontrollert. Bare "
                  "henvisninger som nevner loven ved navn, er lest, så et dokument kan handle om paragrafen uten å stå her. En side som sist ble endret før loven "
                  "trådte i kraft, eller før paragrafen fikk nummeret sitt, er ikke koblet til den. Av notene under forskrifter er bare den siste endringen lest, og den er ikke brukt her, så for en forskrift er et "
                  "endret nummer ikke fanget opp. I en trukket prøve fra Udirs dokumenter fant to KI-lesere 40 av 40 koblinger riktige. I prøven før, av en eldre utgave av programmet, var det 38 av 40. Hva slags dokument det er, sier ikke om det er bindende. "
                  "Sitatet er et avsnitt på siden som nevner paragrafen, med organets egne ord og i hele setninger. Er det ikke noe sitat, kunne ingen setning vises slik; det betyr ikke at siden ikke sier noe."),
    EXPLORE_IS: ("Tvillingen viser et utsnitt av bygget som ett bilde: prosjektets utkast til tjenestetyper, paragrafene hver av dem bygger på, lovene "
                 "paragrafene står i, forskriftene som sier at de er gitt med hjemmel i en av disse paragrafene, henvisningene fra én av disse lovene til en "
                 "annen, og dokumentene med de siste endringene, med det hver forskrift blant dem er gitt med hjemmel i. Hver kobling er en som bygget har; "
                 "tallene er byggets egne tellinger. Ingenting er vurdert eller rangert. Tjenestetypene er utkast som ingen har validert."),
    STATE_BUDGET_IS: ("Statsbudsjettet er slik Stortinget vedtok det i desember før hvert år: fra DFØ, eller fra Stortingets egne vedtak for et år DFØ ikke har ennå. Endringer gjennom året er ikke med, og beløpene er ikke justert for "
                      "prisstigning. Summen som andelene er regnet av, er uten overføringen til oljefondet og uten lån og kapital (postene 90–99). Inntektene fra olje og gass går inn i oljefondet og står for seg; det staten henter ut av fondet, "
                      "er regnet med. Vi har sortert inntektene i grupper etter kapittel og post. KI har sortert utgiftene etter hvem som får pengene først, og det er ikke validert. Hver krone er talt én gang, hos den som får den først. DFØs fil har ikke statens nye gjeld (kapittel 5999), så lånene går ikke opp for et år som er hentet derfra."),
    PERSPECTIVES_ARE: ("De tre måtene å se landet på har temaer som vi har valgt. Tallene er SSBs for hele landet, og tabellen står ved hvert tall. Der vi har lagt sammen eller delt SSBs tall, står det. Tall for årene som kommer, er SSBs framskriving. "
                       "KI har valgt hvilke lover som hører til et tema, og skrevet hva som skiller seg ut og hva som kan gjøres. Det er skrevet før siden ble bygd, og ingen har validert det. Et program har sjekket at ordene står i loven, og satt inn tallene. "
                       "Det kan ikke se om en annen lov betyr mer, eller om analysen er riktig. Lovene er eksempler, og listen er ikke komplett."),
    QUALITY_IS: ("Tallene om hvordan folk har det, er fra SSBs undersøkelse om livskvalitet: folk som er 18 år eller eldre og ikke bor på institusjon, hvert år siden 2020. SSB har ingen tabell for hver kommune. "
                 "Hvert tall er SSBs eget, med hvor mange som svarte og tabellen det står i. Usikkerheten, og om en endring eller en forskjell er større enn tilfeldig, har vi regnet grovt, som om de som svarte, var trukket helt tilfeldig. "
                 "SSB vekter svarene, så den virkelige usikkerheten er noe større. En forskjell mellom grupper viser ikke hva som er årsaken."),
    QUALITY_TIES_ARE: "Hvilke områder av livskvaliteten som ligger nær et departement, og hvilke grupper det er verdt å se på, er et forslag fra en KI-modell, merket med modell og dato, og ingen har validert det. Tallene ved siden av er SSBs.",
    REFERENCE_IS: ("Hvert tall er utgiverens eget og gjelder ett år. Et anslag er det utgiveren selv venter, aldri vårt eller en KI-modells. Der vi har lagt sammen utgiverens tall, står det ved tallene. "
                   "Utgiverne teller ikke likt, så to av dem kan ha ulike tall for det samme. Beløp i priser fra ulike år kan ikke settes rett ved siden av hverandre."),
    SERVICE_USE_IS: ("Brukerne av hver tjeneste etter alder og timene med arbeid er SSBs tall. Hva én bruker koster, har vi regnet ut: SSBs sum for tjenesten delt på SSBs antall brukere samme år. Det er et gjennomsnitt, så de med små og de med store behov er lagt "
                     "sammen, og det er i prisene for det året. Tjenestene er ikke alt det offentlige gjør, og én person kan bruke flere. Timene er de i SSBs nasjonalregnskap, også utenriks sjøfart: ulønnet arbeid, og arbeid i andre land for det vi importerer, er ikke med."),
    SIMULATOR_IS: ("SIM Norge er en modell for å prøve valg, og ikke en prognose. Hvert tall den starter fra, er lest i kilden det lenker til, eller regnet ut av oss fra slike tall, og da står det hvordan. Der ingen kilde har et tall, "
                   "er det brukt en antakelse: en gjetning KI har skrevet, med en grunn, som ingen har validert. Hva valgene fører til, bygger mest på antakelser. Beløp er i 2025-priser når ikke noe annet står."),
    PYRAMID_GROUPS_ARE: ("Boblene rundt pyramiden viser hvilke grupper av folk og virksomheter en lov gir plikter eller rettigheter, og hvem en tjeneste er for, slik KI har lest det før siden ble bygd. Hver kobling bygger på ord "
                         "i én paragraf, eller i det tjenestelisten vår sier om hvem som får tjenesten, og et program har sjekket at ordene står der. Ingen har validert koblingene. En lov uten kobling kan gjelde en gruppe "
                         "likevel, og en lov kan si mer om gruppen enn ordene som vises. Tallet på en gruppe er SSBs tall for dem som er nevnt ved siden av, og det er ikke alltid hele gruppen."),
    PYRAMID_IS: ("Pyramiden viser alle lover og sentrale forskrifter i bygget, med veiledningen, tjenestene og skjemaene som er knyttet til dem, i lag og med én side per departement. "
                 "Departementet for en lov eller forskrift er det Lovdata oppgir; står det flere der, er dokumentet tegnet hos det første. Tjenester og skjemaer er lagt "
                 "hos departementet for dokumentene de viser mest til. Det har prosjektet regnet ut. Veiledning er lagt hos departementet som har utgitt den, eller som utgiveren hører til i statsbudsjettet for 2026. "
                 "Er ingen av delene kjent, er den lagt hos departementet for dokumentene den viser mest til. Koblingene fra en forskrift til loven den bygger på, er de Lovdata oppgir for forskriften. Koblingene fra "
                 "veiledning og tjenester er ikke validert, og noen av dem er funnet av KI. For det meste av veiledningen har vi bare tittel, dato og lenke, fra "
                 "listen over rundskriv på regjeringen.no og listen i Kudos hos DFØ, fra 2016 og senere. Dokumentene er ikke lest, og ingen har kontrollert at de fortsatt gjelder. "
                 "Regjeringen.no slipper ikke inn programmet vårt, så bygget kan ikke lese departementenes rundskriv der, og nye rundskriv blir ikke hentet. Listene er ikke "
                 "komplette, så et tomt felt betyr ikke at veiledning ikke finnes. Skjemaer "
                 "og tjenester som ikke viser til noe dokument i bygget, er ikke tegnet. Ingenting er vurdert eller rangert."),
    NOT_LEGAL_ADVICE: "Dette er data lest av et program fra åpne kilder. Det er ikke juridisk rådgivning, og det er ikke en uttalelse om hva som er gjeldende rett.",
    CURRENT_LAW_ONLY: ("Bare Lovdatas filer med gjeldende lover og sentrale forskrifter er med, slik de var på datoen som står nederst på siden. "
                       "Filene har også lover som er vedtatt, men ikke trådt i kraft; siden sier det ved hver av dem. "
                       "Et dokument som ikke er i filene, er ikke dermed opphevet."),
    REFERENCES_COVER: ("Henvisningene er de dokumentene selv oppgir: lenker og felt i dokumenthodet i kilden, og henvisninger lest fra teksten. "
                       "Rundskriv, rettsavgjørelser og forarbeider er ikke med blant dem."),
    SHARED_NUMBER: "Et paragrafnummer er ikke entydig i et dokument: en del eller et vedlegg kan begynne på § 1 igjen.",
    SHARED_CHAPTER: "Et kapittelnummer er ikke entydig i et dokument: en del eller et vedlegg kan ha sitt eget kapittel 1.",
    EU_MENTION: ("En omtale er en lenke til en EU-rettsakt i dokumentet, slik den står i Lovdatas fil. Nummeret er hentet fra lenken, slik det er skrevet; "
                 "et nummer som slutter med *, er ikke slått sammen med det samme nummeret uten."),
    EU_RELATION: ("«Sier selv at det gjennomfører» er dokumentets egen opplysning, i EØS-henvisningen i dokumenthodet eller i en bestemmelse som sier at "
                  "rettsakten «gjelder som forskrift» eller «gjelder som lov». Det er ikke kontrollert mot EØS-avtalen. «Nevner» er alle andre omtaler, også "
                  "endringsrettsakter; det betyr ikke at dokumentet ikke har noe med rettsakten å gjøre. Noen lover har EØS-henvisningen i en fotnote og "
                  "ikke øverst i dokumentet; en fotnote leses ikke som en slik opplysning, så de står som «nevner». Hvilken artikkel i rettsakten en paragraf "
                  "gjennomfører, er ikke kartlagt."),
    EU_MEASURED: ("Hvor ofte regelen treffer: QA merket omtaler for hånd uten å se programmets svar, og målte regelen slik den var i commit b9df1a6 (versjon 1). "
                  "Av 100 omtaler av alle slag stemte 100. Av 60 lenker som står før ordene «gjelder som …» i en inkorporasjonsbestemmelse, stemte 59; "
                  "den ene er en merking QA selv var usikker på. Fire skrivemåter som den versjonen leste som «nevner», er rettet etterpå (oppføringer "
                  "skrevet uten mellomrom, oppføringsnummer med punktum, rettsakter listet i parentes etter en beskrivelse, og «samt tilhørende»); "
                  "det er versjon 2, som brukes her, og den er ikke målt."),
    DUTIES_ARE: ("En kandidat er en paragraf i en lov eller sentral forskrift der et program har funnet ord som kan legge en plikt på en kommune eller fylkeskommune («Kommunen skal …»), "
                 "på et organ eller en tjeneste i den («Kommunestyret skal …», «Barnevernstjenesten skal …»), eller i en passiv setning som nevner den. "
                 "Programmet leser ordene og ikke noe annet. Det vet ikke hva en mulig plikt gjelder, eller om setningen er et unntak "
                 "eller et vilkår. Ingen rad er validert, og ingen jurist har sett på en eneste paragraf: dette er et utkast en person må gå gjennom, "
                 "ikke en oversikt over kommunenes plikter."),
    DUTIES_MEASURED: ("Målt 21. desember 2026, for versjon 2 av programmet, av to KI-økter som leste hver for seg, den ene økten som skrev programmet: omtrent 9 av 10 merkede "
                      "paragrafer legger en plikt på en kommune (usikkerheten i anslaget er 83 til 95 prosent). Det bygger på 80 paragrafer trukket blant de 416 som også "
                      "den første versjonen merker, og på alle de 98 som bare den andre versjonen merker, der 96 og 97 gjør det. Økten som skrev programmet, hadde sett de fleste av "
                      "de 98 på forhånd, så den delen er ikke en prøve på ukjente paragrafer. Av 60 trukne paragrafer som nevner en kommune eller et organ i den og ikke "
                      "er merket, la 5 og 7 likevel en plikt på en, så listen mangler paragrafer: en lov kan si «det skal utarbeides en plan» uten å si av hvem, og "
                      "programmet kjenner ikke alle organer i en kommune, for eksempel valgstyret. En paragraf som bare gir en person en rettighet, blir "
                      "ikke funnet. Tallene gjelder lover og sier ingenting om forskrifter."),
    DUTIES_MEASURED_IN_REGULATIONS: (
        "Målt 22. desember 2026, bare på sentrale forskrifter, av to KI-økter som leste hver for seg, den ene økten som satte programmet opp for forskrifter: av 80 trukne merkede "
        "paragrafer la 72 og 73 en plikt på en kommune (usikkerheten i anslaget er 81 til 96 prosent). Av 80 trukne paragrafer som nevner en kommune og ikke er merket, gjorde 21 og 24 "
        "det likevel. Regnet opp finner programmet under halvparten av paragrafene med en slik plikt, omtrent 44 til 47 prosent (usikkerhet 37 til 57). Listen mangler altså omtrent like "
        "mange paragrafer som den har. Delegeringer, instrukser og forskrifter som bare endrer andre regler, er ikke lest, og heller ikke lokale forskrifter."),
    DUTY_SERVICES_ARE: (
        "En rad er en paragraf i en lov som kan legge en plikt på kommunen, og det to språkmodeller, som leste hver for seg, mener at den ber om: en tjeneste til en bruker, en regel for hvordan en tjeneste "
        "eller sak skal behandles, eller noe kommunen må gjøre for sin egen del. Noen paragrafer mener de ikke legger noen plikt på kommunen. Ingen person har kontrollert en eneste rad."),
    DUTY_SERVICES_NONE: (
        "«Vi fant ingen tjeneste» betyr at ingen av tjenestene på vår egen liste dekker det paragrafen ber om. Listen er et utkast og er ikke fullstendig. Det betyr ikke at kommunene lar være å gi tjenesten, "
        "og en rad sier ikke noe om en bestemt kommune."),
    DUTY_SERVICES_READ: (
        "Claude Opus 5.6 og Claude Fable 5.2 leste 1 000 paragrafer i lov 24. desember 2026, uten å se hverandres svar. De sorterte 914 av dem likt. I 113 var de uenige om hva plikten ber om, eller om en tjeneste på listen dekker "
        "den eller hvilken, og en tredje lesning av Claude Opus 5.6 avgjorde. At to modeller er enige, viser ikke at de har rett, og hvor ofte de har rett, er ikke målt. Forskrifter, lover som ikke er i kraft, "
        "plikter som bare gjelder fylkeskommunen, og paragrafer i lov som er kommet på listene over kandidater siden, er ikke lest."),
    MORE_DUTIES_ARE: (
        "En rad er en paragraf i en lov eller en sentral forskrift som kan legge en plikt på en kommune eller fylkeskommune, og som ikke står på den første listen over kandidater. «Funnet av et program som leter etter bestemte ord» "
        "betyr et nytt program, som også kjenner former det første programmet ikke finner («Kommunen gir tillatelse», «er ansvarlig for», «kan ikke»). "
        "Paragrafer som nevner en kommune eller et organ i den, er lest. Av paragrafene som ikke gjør det, er bare de i 60 lover og 142 forskrifter lest, de som alt hadde minst tre paragrafer på listene. "
        "Der handler ordene for eksempel om skolen eller om en rett eleven har, og det er KI som mener at kommunen er den som må gjøre det. Ingen rad er validert, og ingen jurist har vurdert en eneste paragraf: dette er et utkast en person må gå gjennom."),
    MORE_DUTIES_BY_AI: (
        "«Funnet av KI» betyr at en språkmodell leste paragrafen den dagen som står ved funnet, og at en annen modell leste den på nytt uten å få vite svaret, og var enig. Svaret er "
        "lagret; ingen modell blir spurt når dataene lages eller leses. «Grensetilfelle» betyr at en av modellene sier at plikten bare er en grense for noe kommunen kan velge, at den bare gjelder når "
        "kommunen har valgt noe, eller at jurister kan være uenige. Paragrafer som også nevner et valgstyre som ikke hører til kommunen, er merket likt. Hvor ofte KI-funnene er riktige, er ikke målt. Prosjektets QA, som også er KI, leste 15 funn trukket tilfeldig "
        "mot lovteksten: 10 var klare plikter, 2 sier hvem som har myndighet, og 3 var ikke plikter. De 3 var merket som grensetilfeller. Ingen person har kontrollert utvalget."),
    MORE_DUTIES_MEASURED: (
        "Målt 22. desember 2026 på 400 paragrafer trukket blant dem som nevner en kommune, og som ingen hadde lest før. Fasiten er laget av fire KI-modeller, og av én av dem der de var uenige. Ingen "
        "jurist har kontrollert den, og de to modellene som fant radene, er blant de fire, så tallene er trolig for gode. Av paragrafene med en plikt har den første listen 52 prosent i lov og 45 prosent "
        "i forskrift. Med det nye programmet er det 65 og 59. Prosjektets QA, som også er KI, leste 10 trukne funn av det nye programmet, og alle 10 var plikter. En plikt i en paragraf som aldri nevner en "
        "kommune, blir bare funnet i de 60 lovene og 142 forskriftene som er lest helt: Av 100 slike paragrafer i alle lover og forskrifter hadde 7 en plikt, og usikkerheten er stor. "
        "Kontrollert 24. desember 2026 mot merknadene i KF Delegeringsreglement, slik den åpne siden til Kongsvinger kommune viste dem den dagen. Claude Fable 5.2 leste paragrafene som merknadene kaller en plikt, og som manglet i listene våre, "
        "uten å se merknadene, og mente at noen av dem er en plikt. Regnes de som mangler, hadde listene omtrent 79 prosent av pliktene i lov og omtrent 65 prosent i de seks forskriftene registeret dekker. "
        "Etterpå er 672 paragrafer som ikke nevner en kommune, lagt til. Med de første 105, fra fire lover, ble andelen i lov omtrent 89 prosent. Det er trolig for godt, siden Claude Fable 5.2 også leste de paragrafene. Det er ikke regnet på nytt med de andre 567."),
    DUTY_KINDS_ARE: (
        "Hver merket setning har fått en type plikt, og hva plikten styrer, av faste regler over ordene (versjon 1 av reglene), ikke av en person og ikke av en språkmodell. "
        "Hva slags plikt noe er, er en juridisk vurdering, og ingen jurist har sett på en eneste. Målt 22. desember 2026 av to KI-økter som leste hver for seg, den ene økten som skrev reglene, på 155 "
        "setninger, lover og forskrifter sammen, fra kandidater den økten ikke hadde lest da den skrev reglene, bortsett fra en liste over de vanligste ordene i alle: Omtrent 7 av 10 setninger som fikk en type, fikk den riktige. En tredje KI-økt, prosjektets QA, leste siden de samme setningene uten å se svarene og fant 66 prosent. Det varierer: «plan eller budsjett» stemte i 15 av 15 og "
        "«sørge for noe» i 8 av 15, der de andre for det meste var regler om saksgang. Om «antall eller størrelse» er de to uenige (5 og 13 av 15): Den ene kalte minstestørrelsen på et kommunestyre en regel om organisering. "
        "Av 15 setninger som ikke er plassert, sier 7 en plikt av en kjent type. Hva plikten styrer, stemte i 119 og 126 av de 155. «Tilsyn med andre» og «klagebehandling» er kommunens egne plikter til å føre tilsyn med andre og behandle klager; statens tilsyn med kommunene er en annen liste."),
    DUTIES_COMPARED: (
        "Tellinger andre har gjort, satt ved siden av denne listen og ikke lik den: Studenter på oppdrag for departementet (KDD) fant minst 420 oppgaver i lov og 564 i forskrift (Menon 46/2022 s. 18), "
        "uten plikter etter kommuneloven og plikter alle arbeidsgivere eller offentlige organer har. NOU 2023: 9 fant minst 450 i lov og 550 i forskrift (gjengitt i NOU 2026: 1 s. 27), "
        "der det ikke står hva som er utelatt. De teller oppgaver, og denne listen teller paragrafer: Én paragraf kan ha flere oppgaver, og én oppgave kan bygge på flere paragrafer. "
        "At tallene ligner, viser ikke at listen er fullstendig, og ingen av dem er et mål."),
    KOR_IS: ("En rad er en rapporteringsplikt staten har lagt på kommuner eller fylkeskommuner, slik Kommunalt rapporteringsregister (KOR) oppgir den. Brønnøysundregistrene fører "
             "registeret, og de statlige organene melder inn til det. En rad er et skjema eller en dataleveranse, ikke en paragraf. Hjemmelen er den registeret oppgir, slått opp i filene fra "
             "Lovdata; ingenting er utledet av navn eller formål. Mange rader oppgir bare en generell plikt til å gi Statistisk sentralbyrå opplysninger, eller en lov uten paragraf. Om "
             "registeret har alle pliktene, er ikke kjent her. For hver paragraf står det om den også er på prosjektets egne lister, som er utkast og ikke validert."),
    KOR_FIGURES: ("Minuttene er registerets anslag for hvor lang tid én innsending tar. Antall innsendinger per år står slik hvert organ har skrevet det: noen oppgir summen for landet, noen "
                  "det én kommune sender. De to må ikke ganges med hverandre, eller summeres over radene, til et tall for tiden kommunene bruker på rapportering."),
    REPORTING_IS: ("En rad er en paragraf i en lov eller en sentral forskrift der et program har funnet ord som kan pålegge en kommune eller fylkeskommune å rapportere (gi en "
                   "rapport, eller gi et statlig organ data eller en melding), å dokumentere det som gjøres, eller å føre et register. Programmet leser bare setningene som "
                   "prosjektets pliktleser har merket, og bare ordene. Mottakeren er den ordene nevner, ikke den som bruker opplysningene. Om et statlig organ alt har dataene, er ikke "
                   "kjent her. Regnskap, budsjett, planer og videresending av en søknad eller klage er ikke lest. Ingen rad er validert, og ingen jurist har vurdert en eneste paragraf."),
    REPORTING_MEASURED: ("Målt 22. desember 2026, for versjon 1 av programmet, av to KI-økter som leste hver for seg, den ene økten som skrev programmet. Prøven gjelder halvparten av alle "
                         "paragrafene; økten som skrev programmet, sier at reglene bare ble skrevet ut fra den andre halvparten, og ingenting annet enn dens eget ord viser det. Alle de 52 "
                         "merkede paragrafene i prøvehalvparten er lest: 51 og 52 ber en kommune om én av de tre. Listen mangler mye: av 40 trukne paragrafer som pliktleseren merker og "
                         "denne listen ikke har, og som har et ord om rapportering, dokumenter, meldinger eller registre, ber 13 og 17 om én av de tre. Regnet opp er det omtrent 56 eller "
                         "73 paragrafer i den halvparten som ikke står på listen (spennet er omtrent 35 til 196), mot de 52 som gjør det: omtrent like mange som den har, eller flere. Av "
                         "40 trukne paragrafer med et slikt ord som pliktleseren ikke merker, fant ingen av dem noen; det viser ikke at det ikke finnes noen."),
    OUTDATED_IS: ("En rad er en paragraf i en gjeldende lov eller sentral forskrift med en lenke, laget av Lovdata, til en bestemmelse et program ikke fant i gjeldende regler. Det er en mulig utdatert "
                  "henvisning og ikke en påvist feil: mange viser til gammel lov med vilje, noen lenker er feil der loven er riktig, og noen navn passer på loven som gjelder i dag. Ingen rad er validert, og "
                  "antallet rader er ikke et antall feil. En bestemmelse kalles bare opphevet når Lovdatas note eller en lov eller forskrift i Norsk Lovtidend sier det, og da står ordene i raden. Rader der ordene selv viser at "
                  "gammel lov er ment (overgangsregler, opphevelser), eller som nevner en lov uten nummer, er utelatt her og ligger i dataene."),
    OUTDATED_CHECKS: ("En rad er kontrollert når noen har sendt en melding med kilde, og prosjektet har åpnet kilden og sett at den sier det meldingen sier. Raden viser da svaret, kilden og meldingen. To "
                      "kontroller som er uenige, vises begge. Det er ikke en jurists vurdering. Folk melder om radene som ser feil ut, så kontrollene kan ikke si hvor ofte listen har rett. Det kan bare "
                      "radene i det tilfeldige utvalget, når alle er lest."),
    OUTDATED_FAULTS: ("faults viser funnene på listen over mulige feil som gjelder nettopp denne henvisningen: KI har lest den og skrevet hva som er galt, hvorfor det betyr noe, og et forslag til retting. "
                      "Det er KIs egne ord. De er ikke validert, og ingen jurist har kontrollert dem. En rad uten slike funn er enten ikke lest ennå, eller lest uten at KI mente den var en sannsynlig feil. Dataene sier ikke hvilken."),
    OUTDATED_MISSES: ("Listen mangler henvisninger Lovdata ikke har lenket, henvisninger til en paragraf som finnes, men i dag handler om noe annet, og paragrafnumre som ikke ble funnet når det er en forskrift "
                      "som viser til dem. Norsk Lovtidend er lest fra 2001, så en lov eller forskrift som ble opphevet før det, står som ikke funnet og ikke som opphevet."),
    RULE_FAULTS_ARE: ("En rad er en mulig feil i en lov, en forskrift, et rundskriv eller en annen offentlig kilde: ordene som står der, hva de ikke passer med, hvorfor det betyr noe, og et forslag til retting. KI har funnet og "
                      "skrevet den, og en annen KI-modell har gått gjennom den. Ingen jurist og ingen av de ansvarlige har kontrollert den, så den er et forslag til den ansvarlige og ikke en påvist feil. Raden sier hvor "
                      "sikker den er: kilden sier det selv, teksten viser det, eller to KI-modeller mener det. Hva som er viktigst, er også KI sin vurdering og ikke et målt tall."),
    RULE_FAULTS_REACH: ("Listen er det vi har funnet, og ikke alle feil som finnes. Få rader hos en lov eller et departement betyr derfor ikke at det er færre feil der. Et program har søkt gjennom alle lover og sentrale "
                        "forskrifter, og KI har lest treffene. Av rundskriv er bare de vi har lest, med. Den som har mange rader, har også mange regler."),
    RULE_FAULTS_STATE: ("For lover og forskrifter slår vi opp ordene i Lovdatas tekst hver gang portalen bygges. Er ordene borte, sier raden at teksten er endret. Den sier rettet bare når noen har lest den nye teksten, med "
                        "datoen og de nye ordene. Rundskriv og registre er sist lest den dagen som står på raden."),
    MINISTRIES_ARE: ("Departementet er navnet Lovdata oppgir under «Departement» øverst i loven eller forskriften, den dagen filene er fra. En gammel lov står derfor med dagens departement, og "
                     "noen forskrifter står med Stortinget eller Statsministerens kontor. Det sier hvor i staten regelverket hører til, ikke hvem det gjelder for. Et dokument med flere navn er "
                     "talt under hvert av dem, så radene blir til sammen mer enn totalen."),
    MINISTRY_BUDGET_IS: ("Budsjettet er det Stortinget vedtok i desember før året begynte (fra DFØ, eller fra Stortingets egne vedtak for et år DFØ ikke har ennå). Endringer gjennom året er ikke med. Inntekter, lån og kapital "
                         "og overføringen til oljefondet er ikke med i summen for et departement; de to siste står for seg. Beløpene er ikke justert for prisstigning, og oppgaver kan ha flyttet mellom departementer. En endring er derfor "
                         "ikke det samme som mer eller mindre til en tjeneste. Et kapittel som er nytt i år, står med departementet til kapitlene ved siden av."),
    MINISTRY_LINES_ARE: ("Hvilke tall som sier noe om et departement, har vi valgt. De er eksempler, og departementet gjør mer enn de viser. Å være i en alder er ikke det samme som å ha rett til en tjeneste; retten kan avhenge av mer enn alder. "
                         "Tallene framover er et regnestykke: like stor del av hver aldersgruppe som i dag, ganget med SSBs framskriving av folketallet. De er ingen prognose, og sier ingenting om helse, regler, priser eller vaner."),
    MINISTRY_STAFF_IS: "Årsverkene er SSBs telling av ansatte i staten, i departementet og alt som ligger under det. Sykehus, selskaper staten eier, og kommuner er ikke med. Virksomheter har flyttet mellom departementer gjennom årene.",
    MINISTRY_AUDITS_ARE: ("Funnene er hentet ordrett fra kontroll- og konstitusjonskomiteens innstillinger til Stortinget, som gjengir Riksrevisjonens rapporter. Med er rapporter Stortinget har behandlet siden høsten 2023. En revisjon står hos hvert departement som vurderingen, "
                          "anbefalingene eller konklusjonene nevner. Sier innstillingen ikke hvem som har ansvaret, har et program hentet den setningen fra Riksrevisjonens egen rapport, og siden i rapporten er oppgitt. Siden sier ikke hva departementet har gjort siden. De årlige rapportene (Dokument 1, 3:1 og 3:2) er ikke med, og en revisjon komiteen ikke har behandlet, står bare med tittel."),
    MINISTRY_BRIEF_IS: ("Oppsummeringen og ideene er skrevet av KI ut fra disse tallene og navngitte offentlige kilder, og ingen har validert dem. Hver påstand sier om den er et faktum, en analyse eller et forslag, og hva den bygger på."),
    MINISTRY_DUTIES_ARE: ("Paragrafene som kan legge en plikt på kommunen, er kandidater et program har funnet ut fra ordene, og ingen har validert dem. Programmet finner ikke alle pliktene, og det "
                          "mangler flere i forskrifter enn i lover. Et departement uten kandidater kan derfor likevel ha plikter for kommunene. Tallene for departementet gjelder bare den første listen over kandidater. Den andre listen står for seg, dokument for dokument."),
    SUPERVISION_IS: ("En rad er en paragraf i en lov der et program har funnet ord som kan gi et statlig organ tilsyn eller en sanksjon (pålegg om retting, mulkt eller "
                     "overtredelsesgebyr) som en kommune kan møte. Programmet leser ordene og ikke noe annet. Når de nevner en kommune, eller sier at kapittel 30 i "
                     "kommuneloven gjelder, er raden merket som kommuneplikt: en plikt bare kommuner har. Når de bare sier at loven skal følges, er den merket som "
                     "aktørplikt: en plikt en kommune kan ha på linje med andre, om loven gjelder for den. Mange av disse lovene angår ingen kommune. Klage, forskrifter og straff "
                     "er ikke lest. Ingen rad er validert, og ingen jurist har vurdert en eneste paragraf."),
    SUPERVISION_MEASURED: ("Målt 22. desember 2026, for versjon 1 av programmet, av to KI-økter som leste hver for seg, den ene økten som skrev programmet. Rader som nevner en "
                           "kommune: alle 26 paragrafene er lest, og begge fant at både myndigheten og typen plikt stemte i alle 26. Økten som skrev programmet, hadde sett de "
                           "fleste på forhånd; for den er dette ikke en prøve på ukjente paragrafer. Rader med generelle ord: av 25 trukne paragrafer med tilsyn gir 9 og 11 en "
                           "myndighet en kommune kan møte, og av 25 med bare en sanksjon 13 og 15; resten gjelder for det meste andre. Én lov, matsvinnloven, står på listen "
                           "og sier selv at tilsynet og tvangsmulkten ikke gjelder for kommuner. Folkehelseloven § 32 er merket som aktørplikt, og begge leserne kaller den en "
                           "kommuneplikt. Listen mangler flere paragrafer enn den har: av 70 trukne paragrafer som har et ord om tilsyn, mulkt eller pålegg og ikke er merket, "
                           "fant begge 7 som gir en myndighet en kommune kan møte som aktør. Regnet opp er det omtrent 300 slike paragrafer som ikke står på listen "
                           "(usikkerhet omtrent 130 til 720), mens radene med generelle ord har omtrent 90. De to leserne fant ingen blant de 70 om plikter bare kommuner har; "
                           "det viser ikke at det ikke finnes noen. Av de 23 lovene DFØ lister opp i rapport 2024:14, finner programmet paragrafen DFØ nevner i 21, en annen "
                           "paragraf i én og ingenting i helseberedskapsloven."),
    SCREENING_IS: ("Dette er tellinger av lenker som allerede er i dataene: hva som viser til en bestemmelse fra andre dokumenter, forskriftene som "
                   "oppgir den som hjemmel, lovene noten under den nevner som endringer, og rapporteringsskjemaene som oppgir den. Det finnes "
                   "ingen poengsum og ingen rangering ut over tallet du har valgt, og ingenting her er et forslag. Et høyt tall sier at mye henger "
                   "på en bestemmelse. Om den kan eller bør forenkles, må en som kjenner fagfeltet vurdere."),
    SCREENING_OVERLAP: ("En forskrift som oppgir en bestemmelse som hjemmel, er også et dokument som viser til den. Tallet for forskrifter med "
                        "hjemmel er derfor en del av tallet for dokumenter som viser hit, og de to kan ikke legges sammen."),
    SCREENING_LIMITS: ("Dette ser tellingene ikke: rundskriv, rettsavgjørelser og forarbeider; tjenester og skjemaer for innbyggere og i kommunene; "
                       "lokale forskrifter; henvisninger som ikke kunne plasseres på et dokument; hvor lang eller vanskelig en tekst er; hva pliktene "
                       "i den koster. Endringslover i noter telles bare for lover, fordi bare den siste endringen er lest av notene i forskrifter, og notene går ulikt langt "
                       "tilbake for ulike paragrafer. Tallene kan ikke sammenlignes mellom lover av ulik alder og størrelse uten å vite det."),
    ORIGIN_IS: ("Hvor en lov kom fra, er linjen Lovdata skriver i lovens hode i Norsk Lovtidend: forslaget, komiteens innstilling og Stortingets "
                "lovvedtak. Det er Lovdatas opplysning. Stortinget er ikke spurt, og teksten i dokumentene som nevnes, er ikke her. De åpne filene "
                "fra Lovtidend begynner i 2001: en lov kunngjort før det har ingen slik opplysning her, og det betyr ikke at den ikke hadde noe vedtak. "
                "Adressen til et lovvedtak er laget av nummeret slik Stortinget nummererer dem."),
    LAW_CASES_ARE: ("En sak er det Stortingets datatjeneste oppgir om den: dokumentene, de daterte hendelsene i behandlingen og voteringene. Lovdata "
                    "sier hvilket lovvedtak en lov kom fra, Stortinget sier hvilken sak et lovvedtak hører til, og de to er koblet på vedtakets "
                    "nummer; ingenting er utledet. Bare sesjonene som er nevnt som lest, er med: et lovvedtak fra en annen sesjon har ingen sak "
                    "her, og det sier ingenting om vedtaket. Stortinget dokumenterer ikke kodene for hendelsene; de vises som de er, under navnet "
                    "Stortinget gir trinnet. En votering er bare tall: hvem som stemte hva, er ikke lest. Der Stortinget ikke oppgir tall for en "
                    "votering, vises ingen; det leses verken som ingen eller som alle. Høringen før forslaget er ikke med, og heller ikke "
                    "teksten i noe dokument."),
    HEARINGS_ARE: ("Titler, frister og omtaler er kildenes egne: Stortingets datatjeneste for komiteenes høringer i sesjonene som er nevnt, og RSS-strømmen fra regjeringen.no "
                   "for de 100 nyeste høringene fra departementene. Strømmen leses bare når nettstedets robots.txt svarer og tillater det; strømmen har ingen frist: den står på høringens egen side. I stedet for strømmen kan nettstedets egen liste over høringer brukes, slik et menneske har lagret den, med departement og frist; "
                   "da står det på hver rad hvilken dag den ble lagret, og det som kom senere, er ikke med. Uten noen av delene er departementenes høringer ikke med. Høringer fra direktorater og andre organer er "
                   "ikke med. Hvem som har deltatt eller svart, er ikke lest."),
    HEARINGS_READING: ("Om en høring kan angå kommuner, er prosjektets egen leting etter ord i tittelen og omtalen: ord som nevner kommuner, ord for en tjeneste i prosjektets utkast "
                       "til liste, og navn på lover der prosjektets lesere har merket minst ti paragrafer som kan gi kommuner en plikt. Ingen har gått gjennom det, og det er ikke "
                       "målt hvor ofte det stemmer. Titler er korte: en høring uten treff kan likevel angå kommuner. "
                       "Departementenes høringer fra en lagret liste har ingen omtale, så der er bare tittelen lest. "
                       "Et ord for en tjeneste har med seg tjenestens KOSTRA-funksjoner som står i SSBs egen liste, med SSBs navn. Hvilke funksjoner en tjeneste har, er det samme utkastet. "
                       "En høring er også merket når KI har tatt den med i oppsummeringen av en kommune, som en endring eller et valg der. Da står det hvilke kommuner. Heller ikke det er validert."),
    EU_CHANGES_ARE: ("En rettsakt her er vedtatt i EU de siste tre årene, EUs egne data merker den som relevant for EØS, og ingen lov eller sentral forskrift i dataene våre lenker til den. Den står her fordi den er "
                     "vedtatt av Europaparlamentet og Rådet, eller fordi den endrer eller opphever en EU-rettsakt som en norsk lov eller forskrift sier at den gjennomfører. EU-kommisjonens detaljregler som ikke gjør noen av delene, er ikke med."),
    EU_CHANGES_STATE: ("Vi sier ikke om en rettsakt er en del av EØS-avtalen. EØS-komiteens beslutninger blir publisert måneder etter at de er tatt, så en rettsakt uten beslutning kan ha fått en, og en beslutning som "
                       "nevner en rettsakt, tar den ikke alltid inn. En norsk lov eller forskrift kan også gjennomføre en rettsakt uten å lenke til den."),
    SINCE_2014_IS: ("Det samme som listen over de siste tolv månedene, tilbake til 1. januar 2014. Eldre år ser roligere ut enn de var: for en forskrift kjenner vi bare den siste endringen, og lover og forskrifter som ikke gjelder lenger, er ikke med. "
                    "Der vi ikke kjenner dagen en endring begynte å gjelde, står den på dagen den ble vedtatt, og det står ved den. Endringer der det ikke er bestemt når de begynner å gjelde, er ikke med."),
    BUDGET_YEARS_ARE: ("Hvert budsjett er det Stortinget vedtok i desember året før, i kroner for det året og uten justering for prisstigning. Alle årene er sortert etter de samme reglene, og et kapittel står hos departementet som har det i dag. "
                       "Før 2019 skiller ikke budsjettet alle skatter og bostøtten fra hverandre slik det gjør nå, så noen få grupper kan ikke sammenlignes med senere år. KI har sortert hvem som får pengene, og det er ikke validert."),
    LAW_STACK_IS: ("En lov som har vært i kraft en gang siden 1. januar 2001. Lover som bare endrer andre lover, er ikke med, og heller ikke midlertidige lover eller lover som ikke har trådt i kraft. Dagen en lov gikk ut, er dagen loven som opphevet den, begynte å gjelde, slik loven selv eller forskriften om ikraftsetting sier. Begynte den å gjelde i flere omganger, eller kjenner vi ikke dagen, er dagen usikker, og det står ved loven. "
                   "Finner vi ikke en slik lov, er den ikke med. Det kan derfor ha vært noen flere lover i de første årene."),
    LAW_STACK_LENGTHS: ("Lengden på en paragraf er talt i tegn. Den er regnet ut fra i dag og bakover: fra loven slik den ble kunngjort, den nye teksten i hver endringslov og notene under paragrafen. Når bare en del av en paragraf fikk ny tekst, "
                        "står det ikke hvor lang den gamle delen var, og paragrafen beholder lengden sin. Lover fra før 2001 som er opphevet siden, har ikke tekst i de åpne filene, og vi kjenner ikke lengden."),
    PAST_YEAR_IS: ("En rad er en lov eller sentral forskrift som begynte å gjelde eller ble endret de siste tolv månedene. Datoen står i dokumentets topptekst eller i parentesen rett etter endringslovens navn i en note. "
                   "Endringer der noten ikke har noen dato, er ikke med. For forskrifter kjenner vi bare den siste endringen, så tidligere endringer i samme år mangler."),
    PAST_YEAR_FROM: ("Lover og lovendringer er vedtatt av Stortinget. Forskrifter er laget av regjeringen eller et organ under den. EU er bare nevnt for nye forskrifter der toppteksten sier hvilke EU-regler de gjennomfører. "
                     "Vi vet ikke om en endring i en eldre lov eller forskrift kom fra EU."),
    EU_CHANGES_TIE: ("At en norsk lov eller forskrift er berørt, er vår egen kobling: EU sier hvilken rettsakt som endres, og det norske dokumentet sier at det gjennomfører den. Ingen har validert koblingen, "
                     "og den sier ikke at det norske dokumentet må endres."),
    EU_TITLE_NO_IS: ("En norsk tittel ved en EU-regel er en arbeidstittel som en KI-modell har oversatt fra EUs engelske tittel før byggingen. Det er ingen offisiell oversettelse, ingen har validert den, "
                     "og EUs engelske tittel er den som gjelder. En EU-regel har ingen der det ikke er noe utkast, eller der EUs ord er endret siden utkastet ble skrevet."),
    PENDING_BILLS_ARE: ("Et lovforslag her er en sak Stortinget kaller en lovsak og ikke har merket som ferdig, i den nyeste sesjonen som er lest, eller en det har gjort ferdig med et lovvedtak som "
                        "ingen lov i filene fra Norsk Lovtidend nevner ennå. Tittelen, dokumentene og datoene er Stortingets egne; en dato som ikke er kommet, er en Stortinget har planlagt, og den kan "
                        "flyttes. Forslag om å endre Grunnloven, og forslag fra representanter som ber regjeringen komme med et lovforslag, er ikke lovsaker hos Stortinget og er "
                        "ikke med. At et forslag står her, sier ikke at det blir vedtatt."),
    PENDING_BILLS_READING: ("Om et lovforslag kan angå kommuner, er vår egen leting etter ord i tittelen: ord som nevner kommuner, ord for en tjeneste i vårt utkast til liste, og "
                            "navn på lover der vi har merket minst ti paragrafer som kan gi kommuner en plikt. Selve forslaget er ikke lest, og ingen har gått gjennom merkene. Et forslag uten merke kan "
                            "likevel angå kommuner."),
    SERVICE_AREAS_ARE: ("Et tjenesteområde er en gruppe tjenester kommunen yter, som barnehage eller barnevern. Koblingen fra en paragraf til et "
                        "tjenesteområde er skrevet av dette prosjektet: paragrafen som setter opp tjenesten, og aldersgruppen den er for. Ingen som "
                        "kjenner fagfeltet, har gått gjennom koblingene; hver av dem er et utkast en person må vurdere. Et tjenesteområde hviler på "
                        "mange bestemmelser. Koblet er paragrafen aldersgruppen er satt mot, og paragrafene prosjektets utkast til tjenestetyper i "
                        "området bygger på, hver med sin rolle; tallene gjelder området og står derfor ved hver av dem."),
    COUNTRY_RULES_ARE: ("Tallene er paragrafer, og hver paragraf er telt én gang. Begge listene over mulige plikter er lagt sammen. Tallene er derfor høyere enn på siden om departementene, som bare har den første listen. "
                        "Paragrafene gjelder kommuner, fylkeskommuner eller begge. Et program eller KI har funnet dem, ingen har validert dem, og det mangler plikter. Krav i rundskriv er telt for seg, og bare for "
                        "de få rundskrivene vi har med. Et antall sier hvor mange det er, ikke hvor tunge de er eller hva de koster. Endringene per år er hentet fra notene under paragrafene som gjelder i dag. "
                        "Paragrafer som er borte, er ikke med, så det mangler mest for de eldste årene."),
    COUNTRY_SERVICES_ARE: ("Det kommunene brukte på tjenester som lov eller forskrift sier at de må ha, lagt sammen fra regnskapet til hver kommune (SSB, tabell 12367). Det er kostnaden for hele tjenesten, ikke det reglene koster: "
                           "loven krever tjenesten, men fastsetter ikke hva den skal koste. Hvert område i regnskapet er telt én gang, og helt. KI har koblet paragrafene til tjenestene og tjenestene til regnskapet, og ingen har kontrollert det. "
                           "Et område uten kobling kan også være krevd i lov. Kjøper en kommune en tjeneste av en annen, kan bruttoutgiften være med hos begge. Fylkeskommunene, renter og pensjon som bare flytter utgifter mellom år, er ikke med."),
    COUNTRY_ECONOMY_IS: ("Nøkkeltallene og tallet for hele landet er SSBs egne (KOSTRA, tabell 12143). Hvor mange kommuner som er under null, medianene, gruppene etter størrelse og summene over kommunene har vi regnet "
                         "ut av SSBs tall, for de kommunene som har tall. Hvor mange det er, står ved siden av. Ett enkelt år sier lite om en kommune. Ingenting her er en rangering, og vi setter ingen grense for hva som er godt eller dårlig."),
    COUNTRY_BRIEF_IS: ("Oppsummeringen er skrevet av KI ut fra disse tallene og navngitte offentlige kilder, og ingen har validert den. Hver påstand sier om den er et faktum, en analyse eller et forslag, og viser hva den bygger på."),
    SIDE_BY_SIDE_IS: ("Én rad per kommune etter kommunenummer, aldri etter tallene. Innbyggerne er SSBs: registrert det første året, og SSBs hovedalternativ det siste. "
                      "Utgiften er SSBs netto tall (tabell 12367) for hver linje, og beløpet per innbygger er det tallet delt på innbyggerne i aldersgruppen, regnet ut av "
                      "prosjektet. Hvilke kommuner en side sier ligner, følger av grenser som står på siden og som leseren kan flytte. Det er ikke en inndeling fra SSB. "
                      "Ulik utgift er verken sløsing eller kvalitet: behov, avstander, lønn og føring av regnskapet spiller også inn. Framskrivingen for en liten kommune er usikker."),
    ROBEK_IS: ("ROBEK er statens register over kommuner der staten kontrollerer budsjettet og godkjenner lån (kommuneloven kapittel 28). Listen er én utgave av departementets side, med dato, lest fra en kopi som er navngitt. "
               "Kommuner kan ha kommet til eller gått ut siden. SSBs tall for merforbruk teller kommunen med foretakene, og loven teller bare kommunekassen. Tallet avgjør derfor ikke om en kommune skal stå i registeret."),
    STATE_GRANTS_ARE: ("Beløpene er departementets egne, i 1 000 kroner, fra vedlegg 1 til rundskrivet som kom etter at Stortinget vedtok budsjettet. Rammetilskuddet er penger kommunen selv bestemmer over. Skatten kommer i tillegg og er ikke med her. "
                       "Forslaget er regjeringens fra oktober. Departementet fant senere en feil i det, og rettelsen står på en egen linje. Penger staten deler ut i løpet av året, er ikke med. "
                       "Tilskuddet er ikke sammenlignet med årets, fordi oppgaver og skatt kan ha endret seg."),
    PRODUCTION_IS: ("Drift er det kommunen brukte på å lage tjenesten i regnskapsåret: det den gjorde selv, og det den kjøpte i stedet (SSBs KOSTRA, tabell "
                    "12367, kommunen med foretakene sine). Det den gjorde selv og kjøpte, er aldri satt høyere enn SSBs brutto driftsutgifter minus overføringer, så salg mellom "
                    "kommunen og foretakene ikke telles to ganger. Det som er betalt ut til folk, står for seg og er ikke med i driften. Refusjoner fra staten, fylkeskommuner og andre "
                    "kommuner er ikke trukket fra, og vises ved siden av: en kommune som driver en tjeneste for nabokommuner og får betalt, har hele tjenesten i sin drift. Refusjonen er ikke en del av driften: den kan gjelde det som er betalt ut, og være større enn driften. Hvilke regnskapsposter som hører til en "
                    "tjeneste, hva som er utbetaling, og hva som er talt, er vårt eget oppsett. Ingen som kjenner fagfeltet, har gått gjennom det. "
                    "Administrasjonen vises for seg og er ikke fordelt på tjenestene, så den fulle kostnaden for en tjeneste er høyere. Tallet for landet er "
                    "summen av kommunene der utbetalingen er kjent."),
    PRODUCTION_COMPARED: ("Kroner per sak eller bruker er driften delt på det SSB teller. Tallet sier ikke om tjenesten er god, om folk fikk det de har rett på, "
                          "eller hvor lenge de ventet. Det varierer med hva brukerne trenger, hvordan kommunen fører regnskapet, og hvor liten den er. Vi "
                          "sammenligner med den midterste halvdelen av kommunene på omtrent samme størrelse (under 5 000, 5 000 til 19 999, og 20 000 "
                          "innbyggere eller flere) som har minst 20 saker eller brukere. Ingen er rangert, og et lavere tall er ikke en innsparing noen har funnet."),
    KOMMUNE_IS: ("Nøkkeltallene er SSBs egne (KOSTRA, tabell 12143, kommunen med foretakene sine), i prosent av brutto driftsinntekter, for inntil fem år, "
                 "ved siden av SSBs tall for kommunene i hele landet. Et år uten tall er et år SSB ikke oppgir. Når en kommune har fått nytt "
                 "nummer, har SSB årene før under det gamle, og vi henter dem der. Ble den til ved en deling eller sammenslåing, er de ikke med. Innbyggertallene er SSBs: registrert i dag, og framskrevet i tre alternativer. Framskrivingen for en liten "
                 "kommune er usikker. Ingenting her sier om økonomien er god eller dårlig, eller om kommunen oppfyller loven. "
                 "Oppsummeringen, for kommunene som har en, er skrevet av en KI ut fra disse tallene og navngitte offentlige kilder. Ingen har validert den: hvert "
                 "utsagn sier om det er fakta, analyse eller forslag, og hva det bygger på."),
    FORECAST_IS: ("Framskrevne innbyggere er SSBs befolkningsframskriving for aldersgruppen i kommunen, i tre alternativer: hovedalternativet (MMMM), lav "
                  "nasjonal vekst (LLML) og høy nasjonal vekst (HHMH). Den framskrevne kostnaden er prosjektets egen utregning, ikke SSBs og ikke en "
                  "prognose for noe budsjett: linjens netto driftsutgifter i regnskapsåret ganget med framskrevne innbyggere delt på innbyggere i dag, i "
                  "det årets priser. Priser, lønn, hvor mange i gruppen som bruker tjenesten, og hva kommunen bestemmer, er holdt uendret. Et lavere "
                  "tall er færre innbyggere ganget med samme beløp; det er ikke en innsparing noen har funnet. Framskrivingen for en liten kommune er "
                  "usikker, og det sier SSB selv. Der loven ikke setter noen alder, er aldersgruppen prosjektets eget planleggingsvalg, ikke lovens: "
                  "omsorgslinjene er satt mot innbyggere 80 år og eldre, selv om også yngre mottar tjenestene og kostnaden gjelder brukere i alle aldre. "
                  "Kostnadslinjer uten aldersgruppe har ingen framskriving."),
    COST_ELEMENTS: ("Delene av en kostnadslinje er SSBs egne tall for kommunen: kommunens egen produksjon, tjenester kjøpt fra andre, og overføringer. "
                    "De summerer seg ikke alltid til SSBs bruttotall; det som blir til overs, vises som ikke fordelt. Det brukerne betalte, er en inntekt "
                    "og ikke en del av bruttotallet. Netto driftsutgifter er SSBs eget tall og er ikke regnet ut her fra de andre."),
    SERVICE_FIGURES: ("Tallene gjelder hele tjenesteområdet, ikke paragrafen: ingenting her sier hva én bestemmelse koster. De er kommunenes "
                      "regnskap for siste år i SSBs KOSTRA (kommunen med sine foretak), ikke budsjett, og brukerne SSB teller. Et tall for landet "
                      "er summen av kommunene som har et tall; SSB holder tilbake små tall for enkeltkommuner, så summen kan være lavere enn SSBs "
                      "eget tall for landet, og hver sum sier hvor mange kommuner som er med. Kroner per bruker er regnet over kommunene som har "
                      "begge deler. Det staten bruker, det husholdningene betaler utenom kommunens regnskap, og fylkeskommunene er ikke med. "
                      "Kommunens rammetilskudd og skatt er ikke øremerket, så ingenting sier hvem som til slutt betaler for et tjenesteområde."),
    SECTION_SERVICES_ARE: ("KI har foreslått hvilke tjenester som hører til en paragraf, og ingen person har validert det. Noen tjenester er koblet til ut fra teksten i paragrafen. De andre står her "
                           "fordi KI mener at kapitlet, eller hele loven eller forskriften, handler om tjenesten. Det sies ved hver av dem, og "
                           "det betyr ikke at paragrafen selv nevner tjenesten. KI leste overskriftene, ikke teksten i hver paragraf. En paragraf uten tjeneste her kan "
                           "likevel ha noe å si for en."),
    SECTION_SERVICES_READ: ("KI har koblet tjenester til paragrafen ut fra teksten i den, og ingen person har validert det. Hva resten av kapitlet handler om, er ikke vurdert her. "
                            "En paragraf uten tjeneste her kan likevel ha noe å si for en."),
    SECTION_SERVICE_FIGURES: ("Kostnad og brukere er SSBs tall for hele landet og for en hel KOSTRA-funksjon, et tjenesteområde eller en tjeneste. De er aldri kostnaden eller brukerne "
                              "til én paragraf, og kostnaden er ikke for én tjeneste: en funksjon kan romme flere. Et brukertall kan gjelde tjenesten selv; at det hører "
                              "til tjenesten, er et utkast ingen person har validert. Der tallet mangler, teller SSB det ikke, eller vi har "
                              "ikke hentet det ennå; det er aldri null."),
    CONSEQUENCES_ARE: ("Svaret sier hva som bygger på bestemmelsen i dag. Det sier ikke hva en endring vil føre til, og ingenting i det er en prognose. En tjeneste er koblet til fordi KI har lest "
                       "paragrafen, kapitlet eller dokumentet den står i, eller plikten i den. Andre tjenester nås bare gjennom én lenke: en forskrift gitt med hjemmel i paragrafen, paragrafen en forskrift "
                       "er gitt med hjemmel i, eller en paragraf som viser hit. En slik lenke sier at to bestemmelser henger sammen, ikke at tjenesten blir berørt. Ingen person har validert koblingene, og "
                       "en tjeneste som ikke står her, kan likevel bli berørt."),
    CONSEQUENCE_DUTIES_ARE: ("Tallet på plikter er paragrafer med ord som kan legge en plikt på kommuner eller fylkeskommuner, funnet av et program eller KI og ikke validert. Lover gjelder alle kommuner når de ikke sier "
                             "noe annet, og vi har ikke gått gjennom hvilke bestemmelser som gjør det."),
    KOMMUNE_SPENDING_IS: ("Hvert tall er SSBs: kommunens netto driftsutgifter til hele KOSTRA-funksjoner i regnskapsåret (tabell 12367, kommunen med sine foretak), i 1000 kroner. Der flere funksjoner er lagt sammen, er "
                          "summen vår. Et tall er aldri det én bestemmelse eller én tjeneste koster, og et høyt eller lavt tall er ingen dom over kommunen."),
    APPEALS_ARE: ("Her står hvem som avgjør en klage på et vedtak om tjenesten, fristen og hvor klagen skal sendes. En språkmodell har lest hva lovene og forskriftene bak tjenesten sier om klage, og skrevet svarene med vanlige ord, "
                  "med lovens egne ord ved siden av. Der modellen ikke fant en egen regel, står den vanlige regelen i forvaltningsloven, som gjelder for enkeltvedtak. Der ingen kan svare, står det. Det betyr ikke at man ikke kan klage. "
                  "Ingen har kontrollert svarene. Sier brevet med vedtaket noe annet, går brevet foran."),
    BUILD_BASIS_IS: ("Grunnlaget viser hva portalen har for å bygge en tjeneste, og hva som mangler: paragrafer, forskrifter, rundskriv og tall, og for noen få "
                     "tjenester også regler, data, saksgang og testtilfeller. Den delen er skrevet av en KI-økt, som er navngitt, og ingen fagperson har lest den. "
                     "Sitater fra lov og forskrift slås opp ordrett i hvert bygg. Andre kilder ble lest den dagen som står der, og leses ikke på nytt. At en del mangler, betyr "
                     "at den ikke er skrevet; det sier ingenting om loven. Tallet for en KOSTRA-funksjon gjelder hele funksjonen, ikke tjenesten."),
    SOLUTIONS_ARE: ("Løsningene og katalogene er en liste en KI-økt har laget fra utgivernes egne sider den dagen som står der. Den er ikke fullstendig, og den sier ikke at en "
                    "løsning er god, sikker eller følger norske regler. Lisens står bare der en lisens er lest."),
    SERVICE_TYPES_ARE: ("En tjenestetype er en type tjeneste en kommune, en fylkeskommune eller en statlig virksomhet yter, skrevet ned av en språkmodell, ut fra lovteksten eller i en annen kilde: "
                        "hvem som får den, og paragrafene den bygger på, hver med en rolle (rettigheten, plikten, hvem som har ansvaret). Oversikten er "
                        "én, laget av flere kilder, og hver tjeneste sier hvilke: det KI har funnet for oss i lovene, Regel-IDEs liste over kommunetjenester, som også er laget av KI, og nettsidene til statlige virksomheter og noen kommuner, lest av KI for oss. "
                        "De statlige tjenestene er dem KI regnet som mest brukt. Vi har ikke brukstall. Våre oppføringer sier hvilken modell og hvilken dag. "
                        "Regel-IDE oppgir ikke modellen. KI har vurdert hvilke oppføringer som er samme tjeneste. Ingen som kjenner fagfeltet, har gått gjennom den, og ingen jurist har vurdert en oppføring: den "
                        "er et utkast en person må gå gjennom, ikke en oversikt over hva kommunene eller staten må tilby. Den er ikke fullstendig: bare noen "
                        "lover er gjennomgått, og ikke alle tjenester i de lovene har en oppføring. Noen oppføringer hviler på en sentral "
                        "forskrift, og det kommunene tilbyr av seg selv, står uten hjemmel. De registrerte tjenestene ved en oppføring har en kommune lagt inn i Felles datakatalog; at de hører til "
                        "oppføringen, er prosjektets lesning, ikke validert og ikke oppgitt av kommunen. En hjemmel der paragrafen ikke er i dataene, er ikke "
                        "dermed opphevet. Beskrivelsen av en tjenestetype er sitert ord for ord fra loven eller en sentral forskrift. Der loven "
                        "bare nevner tjenesten, er den sitert fra en side hos et offentlig organ, eller en språkmodell har skrevet den, og det står ved teksten. Ingen har kontrollert hvilke setninger "
                        "som er valgt ut, eller det modellen har skrevet."),
    CATALOGUE_IS: ("En tjeneste i katalogen er det et offentlig organ selv har registrert i Felles datakatalog (data.norge.no): navnet på tjenesten og "
                   "organet som har ansvaret. Nesten ingen av dem oppgir lovhjemmel, og ingen er lagt til her. De få som gjør det, er "
                   "rapporteringsskjemaer; hjemlene deres vises sammen med skjemaene fra Oppgaveregisteret. Katalogen er ikke en full liste over "
                   "offentlige tjenester: et organ som ikke har registrert noe, er ikke med, og de fleste oppføringene er digitale tjenester "
                   "registrert gjennom Altinn. For tjenestene kommuner har registrert, har prosjektet skrevet ned hvilke av sine "
                   "tjenestetyper hver hører til, eller hvorfor den ikke har noen: det er prosjektets lesning, ikke validert, og står ikke "
                   "i katalogen. Få kommuner har registrert noe. En oppføring der katalogen ikke navngir "
                   "noe ansvarlig organ, er ikke med og ikke talt."),
    REGELIDE_IS: ("En tjeneste fra Regel-IDE står i Regel-IDEs åpne tjenestekatalog: offentlige tjenester for familier med et alvorlig sykt "
                  "barn. Katalogen sier selv at den er et maskinelt forslag, kontrollert av en KI og ikke av et menneske, og den oppgir ikke hvilken "
                  "modell. Den er verken et offentlig organs register eller prosjektets egen liste. Hver hjemmel er en ELI-adresse hos Lovdata som "
                  "katalogen oppgir. Den er satt på en paragraf her bare der adressen peker på nøyaktig én paragraf i et dokument i dataene, og "
                  "build.notes.regelide teller og lister adressene som ikke gjør det. En hjemmel der paragrafen ikke er i dataene, er ikke dermed opphevet."),
    REGELIDE_KOMMUNE_IS: ("KI har laget Regel-IDEs liste over kommunetjenester og koblet skjemaene til tjenestene. KI har lest stikkprøver av listen. Ingen jurist har lest den, og den oppgir ikke hvilken "
                          "modell. Listen er ikke et offentlig organs register. Tjenestene står i oversikten vår over tjenester, som sier hvor hver av dem kommer fra."),
    KOMMUNE_PAGES_ARE: ("KI har lest sider på nettstedene til noen kommuner, og vurdert hvilken tjeneste hver side handler om. Ingen person har kontrollert det. De andre kommunene er ikke lest, og hos dem som er lest, bare noen sider. "
                        "At en kommune eller en tjeneste ikke står her, betyr ikke at kommunen mangler den. En side kan være endret eller flyttet siden den ble lest."),
    FORMS_FOUND_ARE: ("Skjemaene er de Regel-IDE fant på kommunens egne nettsider. At et skjema ikke står her, betyr ikke at kommunen ikke har det. Et skjema kan også være flyttet siden. Vi sjekker lenkene en gang i uken. Mange kommuner bruker et skjemasystem som ikke slipper programmer inn, så de lenkene er ikke sjekket."),
    LOCAL_REGULATIONS_ARE: ("Forskriftene står slik Norsk Lovtidend kunngjorde dem, fra 2001, med hjemmelen forskriften selv oppgir. Listen sier ikke hva som gjelder i dag: en nyere forskrift kan ha "
                            "endret eller erstattet en eldre. En forskrift er koblet til dagens kommune bare når navnet og fylket er det samme. Forskrifter fra en kommune som siden har fått nytt navn, "
                            "er derfor ikke med."),
    CHANGES_ARE: ("En endring er det Lovdatas filer sier om den: noten under en del av en lov, som nevner lovene som har endret den, og dokumenthodets "
                  "opplysning om hvilken lov eller forskrift som endret dokumentet sist. Av notene i forskrifter er bare det de sier om den siste endringen lest, og det er ingen historikk. Hva en endring gikk ut på, "
                  "står ikke her: filene har loven slik den er nå, ikke slik den var. Ingenting etter datoen for filene er med."),
    NOTE_NOT_COMPLETE: ("Historikken til en paragraf er lovene noten under den nevner. Den er ikke fullstendig fra noe bestemt år. Lover kunngjort "
                        "fra 2024 merker paragrafene de endrer, og holdt mot disse merkene utelater notene noen av endringene "
                        "(tallene står i prosjektets dokumentasjon). Før 2024 merker bare noen lover endringene sine, "
                        "og ingen før 2022, så eldre år kan ikke kontrolleres slik. En paragraf uten note er ikke dermed uendret."),
    CHANGES_REACH: ("Det som henger på et endret dokument, er talt fra lenkene i dataene: paragrafene som nevner endringsloven, og det som viser til "
                    "dokumentet fra andre dokumenter. Tallet sier hva som er knyttet til dokumentet, ikke hva endringen betydde for noe av det. "
                    "En note under et kapittel eller et vedlegg nevner ingen paragraf, så et dokument uten talte paragrafer kan likevel ha paragrafer som ble endret."),
    COMING_CHANGES_ARE: ("En kommende endring er lest fra Lovdatas egne noter og hoder i filene fra én dag: en note som sier at en del blir eller er endret ved "
                         "en lov eller forskrift fra en dag som ikke er kommet, og et hode som sier når en lov eller forskrift begynner eller slutter å gjelde. Notens "
                         "egne ord står der. «I kraft» og «med virkning» holdes fra hverandre, og en endring som noen ennå skal sette i kraft, har ingen dato. Et hode med flere datoer sier "
                         "ikke hvilken del hver dato gjelder."),
    COMING_CHANGES_MISS: ("Ikke med blant de vedtatte endringene: en endring Stortinget har vedtatt og Lovdata ikke har lagt inn note om ennå, et forslag som ikke er vedtatt, lokale forskrifter og "
                          "rundskriv. At en lov ikke står her, betyr altså ikke at den blir som den er."),
    COMING_CHANGES_DUTY: ("Det står at en endring berører en mulig plikt når den gjelder en paragraf, eller legger til ord, der et program eller en språkmodell har funnet ord som kan legge en plikt på en "
                          "kommune eller fylkeskommune. Ingen person har validert disse. Gjelder noten et kapittel eller hele dokumentet, står det at slike paragrafer finnes der. "
                          "Det står aldri at selve plikten endres: les de nye ordene."),
    COMING_CHANGES_WORDS: ("De nye ordene er endringslovens eller endringsforskriftens egne. I lover merker Lovdata hvilken del hver endring gjelder. I forskrifter leser et program linjen som "
                           "innleder endringen, og det finner ikke alle. En ny tittel leses på samme måte, fra linjen «Lovens tittel skal lyde:» eller «Forskriftens tittel skal lyde:». Endres en paragraf på to datoer ved samme lov, vises alle endringene i paragrafen begge steder."),
    COMING_CHANGE_TEXTS: ("Hva en endring betyr for en kommune, er for noen av endringene skrevet av en språkmodell ut fra de gamle og de nye ordene. Ingen person har kontrollert det, og "
                          "teksten tas ut så snart ordene den bygger på, endres. Det som bør avklares, og de ulike veiene, er forslag: mennesker bestemmer."),
    CHANGED_SECTIONS_ARE: ("En endret paragraf er en paragraf i en lov eller en sentral forskrift der noten nevner det samme som dokumentets hode oppgir som siste endring. Begge deler "
                           "er Lovdatas egne ord i filene fra én dag; to dager er ikke sammenlignet. En paragraf som ble opphevet helt, kan "
                           "være borte fra filene og står da ikke i listen. En note under et kapittel med paragrafer i seg, et vedlegg eller hele dokumentet sier ikke hvilke paragrafer "
                           "som ble endret, så da står ingen av dem i listen. Et kapittel uten nummererte paragrafer er selv paragrafen her, og står i listen. En lov eller forskrift uten paragrafer i listen er derfor ikke dermed uendret. En note nevner "
                           "en endring fordi den endret paragrafen, tilføyde den eller fastsatte når noe gjelder fra. Hva endringen gikk ut på, "
                           "står ikke her. Endringer før den siste og lokale forskrifter er heller ikke med."),
    CHANGED_SECTIONS_DAY: ("Datoen er den Lovdatas note under paragrafen oppgir, for deler av samme endring gjelder ofte fra ulike dager. Oppgir noten ingen dato, står datoen fra "
                           "hodet i loven eller forskriften, og det står ved paragrafen. Sier noten at datoen ikke er bestemt, eller nevner hodet flere endringer uten å si hvilken datoen gjelder, står det ingen dato. "
                           "Det står heller ingen dato når en del av endringen er i kraft uten at vi kjenner dagen, selv om andre deler har en dato. "
                           "Sier endringen selv at den gjelder straks, viser vi den setningen og dagen den ble kunngjort i Norsk Lovtidend. Vi regner ikke ut noen dato fra det."),
    CHANGED_SECTIONS_REST: ("Det som hviler på en endret paragraf, er talt fra lenker i bygget: rapporteringsskjemaene som oppgir paragrafen som "
                            "lovhjemmel, og, der bygget har dem, prosjektets egne utkast til tjenestetyper og mulige kommuneplikter, som ingen person "
                            "har validert. Et tall sier at noe er knyttet til paragrafen. Det sier ikke at endringen betyr noe for det: den som "
                            "eier skjemaet eller tjenesten, må selv lese endringen."),
    FORMS_ARE: ("Et skjema er et rapporteringsskjema i Oppgaveregisteret hos Brønnøysundregistrene: et skjema en statlig etat bruker for å hente inn "
                "opplysninger fra næringslivet. Lovhjemmelen er den registeret selv oppgir, slått opp i Lovdatas filer. Ingenting er utledet av skjemaets "
                "navn eller formål. Skjemaer og tjenester for innbyggere, og kommunenes, står ikke i registeret og er ikke med."),
    FORMS_HOURS: ("Timer per år er regnet ut: minuttene registeret oppgir for én innsending, ganget med innsendingene det oppgir for et år. Begge er "
                  "etatens egne anslag, ikke målinger, og noen er runde gjetninger. Innsendingene er lest som tall for "
                  "hele landet; registeret sier det ikke med ord. Et skjema "
                  "som oppgir flere lover, teller fullt under hver av dem, så timene kan ikke legges sammen på tvers av lover."),
    FORMS_NOT_IN_PACK: ("En hjemmel som ikke er i filene, er ikke dermed opphevet: filene har gjeldende lover og sentrale forskrifter, en lokal forskrift "
                        "har aldri vært i dem, og registeret kan være utdatert. Det betyr bare at dokumentet som er oppgitt, ikke er i dataene våre."),
    FORMS_REPEALS: ("Feltet repeal er loven eller forskriften som med egne ord sier at den opphever det skjemaet oppgir, med ordene: fra paragrafen slik den står i dag, eller fra "
                    "Norsk Lovtidend. Et program har funnet setningen, og ingen person har kontrollert den. Den sier ikke hvilken dag opphevingen begynte å gjelde, eller at skjemaet er uten "
                    "hjemmel: en nyere lov eller forskrift kan gi den. Er feltet tomt, er ingen slik setning funnet. Det betyr ikke at noe er opphevet. Norsk Lovtidend er lest fra 2001."),
    FORMS_CAUSES: ("For en hjemmel som ikke er i dataene, står det hvorfor vi ikke fant den: den første grunnen i en fast liste som kildene viser. "
                   "Listen er: registeret oppgir ingen lov eller forskrift, vi klarte ikke å lese henvisningen, koden mangler nummer, koden sier lov men nummeret er en forskrifts, "
                   "en lov eller forskrift sier at den opphever dokumentet, en endringslov, en lokal forskrift, kunngjort i Norsk Lovtidend men ikke blant gjeldende regler, og vi vet ikke hvorfor. "
                   "Ingenting er gjettet: vi velger ikke hvilket dokument registeret mente, og ingen grunn sier at dokumentet er opphevet. Norsk Lovtidend er lest fra 2001."),
    LINKS_ARE: ("Hver rad er hva én forespørsel til en adresse utenfor portalen ga, den dagen som står i raden. En lenke som ikke virket den dagen, "
                "kan virke i dag, og omvendt. At en lenke er død, sier ikke at siden, skjemaet eller plikten er trukket tilbake: adressen er den kilden "
                "selv oppgir. Bare svarene 404 og 410 kalles døde. «refused» betyr at nettstedet ikke slipper et program inn, ikke at lenken er død. lovdata.no blir aldri spurt."),
    SEARCH_WORDS: ("Ordsøk: et ord finnes slik det er skrevet, eller etter begynnelsen med * til slutt. Søket vet ikke at to ord betyr det samme. "
                   "Et treff er en post med ord fra kilden, aldri et skrevet svar."),
    SEARCH_LANGUAGE: ("Bokmål og nynorsk: alle lover og forskrifter i bygget søkes likt, enten Lovdata merker filen bokmål, nynorsk eller bare "
                      "norsk; bygget tar ikke vare på hvilken. Et ord finnes i den formen teksten har det: et nynorskord finner ikke bokmålsformen, "
                      "eller omvendt («kommunar» finner ikke «kommuner»), og æ, ø og å blir ikke likestilt med ae, oe og aa. Grunnloven søkes bare "
                      "på bokmål: filene har den på bokmål og nynorsk under samme id, og bygget beholder bokmålsfilen."),
    SEARCH_OUTSIDE: ("Tekstene utenfor paragrafene søkes for seg: vedlegg, EU-rettsakter, merknader og annet som står i loven eller forskriften, men ikke i en paragraf. "
                     "En tekst vi holder tilbake fordi den kan gjelde privatpersoner, søkes det ikke i, verken i ordene eller i overskriften."),
    SEARCH_SIGN: ("Tegnet § søkes det ikke etter, og et tall finnes hvor som helst i teksten. "
                  "For å finne en paragraf etter nummer, slå opp på dokument og nummer."),
    CITE_READS: ("En henvisning leses som et dokuments navn og tegnet § (eller «paragraf», «paragrafen» eller «par.» foran tallet) med et paragrafnummer, eller «kapittel» med et kapittelnummer. Navnet er dokumentets tittel, tittelen uten navnet i parentes til "
                 "slutt, navnet i parentesen, korttittelen eller forkortelsen etter tankestreken i den, eller id-en med LOV- eller FOR- foran dato og nummer. En kort kode i en forskrifts egen korttittel er også navnet, med eller uten mellomrom («SAK10»). "
                 "Et navn fra tittelen eller en parentes brukes bare når ingen dokumenter har det som korttittel eller id. Store og små bokstaver, punktum til slutt og en genitivs-s skilles ikke, og et navn ingen dokumenter har slik det er skrevet, prøves med -lova for -loven eller omvendt, og med bindestreken i «plan- og», og til sist uten «m.m.», «mm» eller lignende, mot titler som slutter slik; ellers gjettes det ikke, og et navn som ikke er et "
                 "dokuments i bygget, gir ikke noe svar. Etter §§ kan henvisningen liste numre med komma og «og» og gi et spenn med «til» eller tankestrek; "
                 "et spenn er alle paragrafer fra den ene enden til den andre i dokumentets rekkefølge. Etter én § leses et nummer til bare når det har sin egen §. "
                 "Et nummer med bindestrek rett etter navnet leses som en paragraf uten tegnet («pbl. 18-1»), og et punktum etter én § som en bindestrek («§ 28.10»). "
                 "Kapitler listes og gis som spenn på samme måte («kapittel 17 til 20»); romertall leses med store bokstaver, og et spenn av dem gir bare de to endene. Bare en overskrift dokumentet selv kaller et kapittel, regnes som et. "
                 "Ord som lesingen stopper ved, som en lov til, står i unread. "
                 "En paragraf som står for en rekke paragrafer, finnes ikke på ett nummer i rekken."),
    MINISTRY_ISSUES_ARE: ("KI har valgt problemene, skrevet hvorfor hvert av dem betyr noe og hvordan det kan løses, og knyttet dem til kildene. Ingen har validert det. Rekkefølgen er et programs telling av fem tegn: "
                          "Riksrevisjonen har funnet problemet, Stortinget har bedt om noe, delene av budsjettet det er knyttet til, er minst 5 prosent av utgiftene, et tall har endret seg minst 5 prosent, eller "
                          "departementets eget budsjettforslag tar det opp. Har to problemer like mange tegn, kommer det med det største beløpet først. Et tegn sier hvem som har pekt på et problem, ikke hvor viktig "
                          "det er, og et kapittel i budsjettet betaler for andre ting også. Betaler kapittelet mest for andre ting, teller bare postene KI fant for problemet. Hva som er gjort siden, vet vi ikke her."),
    MINISTRY_WORK_IS: ("KI har pekt ut arbeidet som automatisering og KI kan lette, og ingen har validert det. Hvor mye arbeid det er i dag, er et tall fra en kilde. Hvor stor del som kan frigjøres, er noe KI har "
                       "antatt ut fra forsøk med vanlige KI-verktøy, der de fleste bygde på hva deltakerne selv sa. SSBs andel er en beregning av hva som er mulig, ikke et anslag på hva som vil skje. Ingenting av "
                       "dette er målt i norsk forvaltning. Frigjort tid er ikke spart i et budsjett, og radene kan ikke legges sammen, for det samme arbeidet kan stå i to av dem."),
    LAB_CASES_ARE: ("KI har skrevet sakene i Lovlab før siden ble laget: hva reglene beskytter i dag, hvilke av dem den ville endret for å nå et mål, de nye ordene og veiene å velge mellom. Sakene er ikke "
                    "validert, og ingen jurist har lest dem. Ordene i paragrafene er hentet fra lovdataene våre. Ordene fra rapporter ble kopiert den dagen som står ved siden av. Dette er forslag og ikke "
                    "juridiske råd. Mennesker bestemmer."),
    SIMULATOR_MAP_IS: ("KI har skrevet utfordringene, det som kan skje, og det som kan gjøres, til et spill, og ingen har validert dem. De er ingen prognose. Det som står som kjent, har lenke til kilden og ordene "
                       "som står der. Alle virkningene i spillet er KIs gjetning, uten kilde. En hendelse eller et tiltak uten kilder har ingenting under det som er kjent."),
    STATE_DEMANDS_ARE: ("KI har lest lovene fra 2024, 2025 og 2026 og det forslagene til Stortinget sier om pengene, og gått gjennom alle radene en gang til. Ingen jurist og ingen offentlig etat har kontrollert det. "
                        "Forskrifter er ikke lest, så listen er ikke alt som er endret. Få og store lover avgjør hvert år, så tre år er ingen trend. Det staten sa om pengene, gjelder ofte hele loven. Beløpene for "
                        "endringer i rammetilskuddet er regjeringens forslag og ikke hva et krav koster."),
    COMING_DEMANDS_ARE: ("KI har lest høringer, lovforslag, budsjettforslaget og vedtak i Stortinget for sju tjenester, 29. desember 2026. Dette er ikke regler som gjelder. Hver rad sier hvor langt forslaget var kommet den dagen, "
                         "og det kan bli endret eller falle bort. Andre tjenester er ikke lest, så listen er ikke alt som er på vei. Der det står at et forslag ikke er lest, vet vi bare at det finnes. Alternativene er forslag fra KI."),
}

# The point of each caveat in one sentence, for the box that says "read this first" (issue #415): what is left out, or what the figure cannot be
# used for. It says nothing the long form does not say, and the long form is always shown beside it. At most 20 words.
NORWEGIAN_SHORT: dict[str, str] = {
    SINCE_2014_IS: "Eldre år ser roligere ut enn de var, for noen endringer er ikke i dataene.",
    BUDGET_YEARS_ARE: "Budsjettene er ikke justert for prisstigning, og KI har sortert hvem som får pengene.",
    LAW_STACK_IS: "Midlertidige lover og lover som bare endrer andre, er ikke med.",
    LAW_STACK_LENGTHS: "Hvor lange paragrafene var før i tiden, er regnet ut og ikke kontrollert av fagfolk.",
    OUTSIDE_TEXT_IS: "Teksten står utenfor paragrafene, og navn eller tekst som kan gjelde privatpersoner, holdes tilbake når et program finner det.",
    DECREES_ARE: "Forskriftene er funnet på tittelen, uten å lese paragrafene; en lov uten treff kan likevel være satt i kraft.",
    KOSTRA_FUNCTIONS_ARE: "Tallene er regnskap for hele landet per KOSTRA-funksjon, ikke hva en tjeneste koster.",
    KOSTRA_PARTS_ARE: "Tallene er SSBs, delt opp så langt SSB deler dem, og et antall er aldri gjort om til kroner.",
    KOSTRA_TIES_ARE: "Tjenestetypene ved en funksjon er prosjektets utkast, og ingen er validert.",
    RULINGS_ARE: "Bare Høyesterett fra november 2021 er med; ingen har kontrollert koblingen eller om avgjørelsen fortsatt gjelder.",
    REMARKS_ARE: "Avsnittet kan gjengi departementets forslag eller et mindretalls syn, eller gjelde en annen paragraf; regjeringens egne merknader står for seg.",
    BILLS_ARE: "Dette er regjeringens forslag, ikke loven; Stortinget kan ha endret det, og ingen har kontrollert koblingen til paragrafen.",
    REQUIREMENTS_ARE: "Kravene er lest av KI og ikke kontrollert, de er ikke lovplikter, og bare 22 dokumenter er lest.",
    COMMENTS_ARE: "En kommentar er direktoratets egen lesning, ikke loven eller prosjektets; paragrafen kan være kommentert andre steder.",
    GUIDANCE_IS: "Noen koblinger er ukontrollerte, og bare henvisninger med lovens navn er lest, så dokumenter kan mangle.",
    EXPLORE_IS: "Dette er et utsnitt av bygget; ingenting er vurdert eller rangert, og tjenestetypene er uvaliderte utkast.",
    PERSPECTIVES_ARE: "Tallene er SSBs, mens KI har valgt lovene og skrevet analysen og forslagene; det er ikke validert.",
    PYRAMID_GROUPS_ARE: "KI har lest hvilke grupper lovene og tjenestene gjelder; koblingene er ikke validert, og listen er ikke komplett.",
    PYRAMID_IS: "Lovdata oppgir departementet for lover og forskrifter; resten har prosjektet plassert, og ingen har kontrollert om veiledningen fortsatt gjelder.",
    NOT_LEGAL_ADVICE: "Dette er lest av et program, og er ikke juridisk rådgivning eller en uttalelse om gjeldende rett.",
    CURRENT_LAW_ONLY: "Bare gjeldende lover, noen ikke i kraft ennå, og sentrale forskrifter er med; mangler noe, er det ikke dermed opphevet.",
    REFERENCES_COVER: "Bare henvisningene dokumentene selv oppgir er med, ikke rundskriv, rettsavgjørelser eller forarbeider.",
    SHARED_NUMBER: "Et paragrafnummer er ikke entydig: en del eller et vedlegg kan begynne på § 1 igjen.",
    SHARED_CHAPTER: "Et kapittelnummer er ikke entydig: en del eller et vedlegg kan ha eget kapittel 1.",
    EU_MENTION: "En omtale er en lenke til en EU-rettsakt, slik den står i Lovdatas fil.",
    EU_RELATION: "«Sier selv at det gjennomfører» er dokumentets opplysning, ikke kontrollert mot EØS-avtalen; «nevner» utelukker ingen tilknytning.",
    EU_MEASURED: "Treffsikkerheten er målt for versjon 1 av regelen; versjon 2, som brukes her, er ikke målt.",
    DUTIES_ARE: "Uvalidert utkast: et program har funnet ord som kan gi kommuner plikter; det er ingen pliktoversikt.",
    DUTIES_MEASURED: "KI-måling: omtrent 9 av 10 merkede lovparagrafer legger en plikt på en kommune, men paragrafer mangler.",
    DUTIES_MEASURED_IN_REGULATIONS: "KI-måling: programmet finner under halvparten av forskriftsparagrafene som legger en plikt på en kommune.",
    DUTY_KINDS_ARE: "Typen plikt er satt av faste regler og ikke validert; i KI-prøvene var omtrent to av tre riktige.",
    DUTY_SERVICES_ARE: "Lest av KI, ikke validert: hva paragrafen ber kommunen om, og hvilken tjeneste som svarer på det.",
    DUTY_SERVICES_NONE: "«Vi fant ingen tjeneste» gjelder vår egen liste, og betyr ikke at kommunene lar være å gi den.",
    DUTY_SERVICES_READ: "To KI-modeller var enige om det meste, men treffsikkerheten er ikke målt; forskrifter og nye funn er ikke lest.",
    MORE_DUTIES_ARE: "Uvalidert utkast: paragrafene kan legge en plikt på en kommune, men ingen jurist har vurdert dem.",
    MORE_DUTIES_BY_AI: "Hvor ofte KI-funnene er riktige, er ikke målt; i en KI-prøve var 10 av 15 klare plikter.",
    MORE_DUTIES_MEASURED: "KI-måling: listene mangler trolig minst hver tiende plikt i lov og hver tredje i forskrift, særlig der kommunen ikke nevnes.",
    DUTIES_COMPARED: "Andre har talt oppgaver, denne listen teller paragrafer; like tall viser ikke at den er fullstendig.",
    KOR_IS: "Radene er rapporteringsplikter slik registeret KOR oppgir dem; om alle er med, er ukjent.",
    KOR_FIGURES: "Minuttene og antall innsendinger må ikke ganges eller summeres til tidsbruk på rapportering.",
    REPORTING_IS: "Et program har funnet ord som kan pålegge rapportering eller dokumentasjon; ingen rad er validert.",
    REPORTING_MEASURED: "KI-måling: listen mangler mye, omtrent like mange paragrafer som den har, eller flere.",
    OUTDATED_IS: "Dette er mulige utdaterte henvisninger funnet av et program, ikke påviste feil.",
    OUTDATED_CHECKS: "En kontrollert rad viser svaret og kilden, men er ikke vurdert av en jurist.",
    OUTDATED_FAULTS: "KI har skrevet hva som kan være galt med noen av henvisningene, og det er ikke validert.",
    OUTDATED_MISSES: "Listen er ikke fullstendig: henvisninger uten lenke hos Lovdata mangler.",
    MINISTRIES_ARE: "Departementet er det Lovdata oppgir; det sier ikke hvem reglene gjelder for.",
    MINISTRY_BUDGET_IS: "Budsjettet er det Stortinget vedtok i desember, uten inntekter, lån og overføringen til oljefondet.",
    QUALITY_IS: "Tallene er fra en spørreundersøkelse, så de er usikre, og de viser ikke hva som er årsaken.",
    QUALITY_TIES_ARE: "Hvilke områder som hører til departementet, er et forslag fra KI og ikke validert.",
    REFERENCE_IS: "Et anslag er det utgiveren selv venter, og utgiverne teller ikke likt.",
    SERVICE_USE_IS: "Hva én bruker koster, er et gjennomsnitt vi har regnet ut av SSBs tall.",
    SIMULATOR_IS: "En modell for å prøve valg, ikke en prognose, og antakelsene i den er skrevet av KI og ikke validert.",
    STATE_BUDGET_IS: "Budsjettet er det Stortinget vedtok i desember; olje og gass, overføringen til oljefondet og lån står for seg.",
    MINISTRY_LINES_ARE: "Tallene er eksempler vi har valgt, og tallene framover er regnestykker, ikke prognoser.",
    MINISTRY_STAFF_IS: "Årsverkene er SSBs, uten sykehus, statlige selskaper og kommuner.",
    MINISTRY_AUDITS_ARE: "Funnene er komiteens gjengivelse av Riksrevisjonens rapporter; hva departementet har gjort siden, står ikke her.",
    MINISTRY_BRIEF_IS: "Oppsummeringen og ideene er skrevet av KI og ikke validert.",
    MINISTRY_DUTIES_ARE: "Pliktene er kandidater fra et program, ikke validert, og listen er ikke fullstendig.",
    SUPERVISION_IS: "Et program har funnet ord om tilsyn eller sanksjon; ingen rad er validert.",
    SUPERVISION_MEASURED: "KI-måling: listen mangler flere paragrafer enn den har, og mange rader med generelle ord gjelder andre.",
    SCREENING_IS: "Dette er tellinger av lenker; et høyt tall er ikke et forslag om å forenkle noe.",
    SCREENING_OVERLAP: "Forskrifter med hjemmel inngår også i dokumentene som viser hit; tallene kan ikke legges sammen.",
    SCREENING_LIMITS: "Tellingene ser blant annet ikke rundskriv, rettsavgjørelser, lokale forskrifter eller hva pliktene koster.",
    ORIGIN_IS: "Opphavet er Lovdatas opplysning; at den mangler før 2001, betyr ikke at loven manglet vedtak.",
    HEARINGS_ARE: "Høringene er fra Stortinget og, når nettstedet tillater det, regjeringen.no; departementenes frister krever en liste lagret for hånd.",
    HEARINGS_READING: "Merket «kan angå kommuner» bygger på leting etter ord eller KI-oppsummeringer, ikke validert, og høringer uten merket kan også gjelde.",
    LAW_CASES_ARE: "Bare sesjonene som er lest, er med; voteringer er bare tall, uten hvem som stemte hva.",
    EU_CHANGES_ARE: "EU har selv merket EU-reglene som relevante for EØS, og ingen norsk lov eller forskrift lenker til dem.",
    EU_CHANGES_STATE: "Vi sier ikke om en EU-regel er tatt inn i EØS-avtalen; beslutningene om det blir publisert måneder etterpå.",
    PAST_YEAR_IS: "For forskrifter kjenner vi bare den siste endringen, og endringer uten dato i noten er ikke med.",
    PAST_YEAR_FROM: "At en endring kom fra EU, vet vi bare for nye forskrifter.",
    EU_CHANGES_TIE: "Hvilken norsk lov eller forskrift en EU-regel berører, er vår egen kobling, ikke validert.",
    EU_TITLE_NO_IS: "Den norske arbeidstittelen er oversatt av KI og ikke validert, og EUs engelske tittel gjelder.",
    PENDING_BILLS_ARE: "Lovforslagene er Stortingets lovsaker som ikke er ferdige; at et forslag står her, sier ikke at det blir vedtatt.",
    PENDING_BILLS_READING: "Merket «kan angå kommuner» er vår egen leting etter ord i tittelen, ikke validert.",
    SERVICE_AREAS_ARE: "Koblingen fra paragraf til tjenesteområde er prosjektets utkast, som ingen fagkyndig har gått gjennom.",
    FORECAST_IS: "Framskrevet kostnad er prosjektets utregning, ikke en prognose; et lavere tall er ingen innsparing.",
    COST_ELEMENTS: "Delene summerer seg ikke alltid til SSBs bruttotall; resten vises som ikke fordelt.",
    SERVICE_FIGURES: "Tallene er regnskapstall for hele tjenesteområdet og sier ikke hva én bestemmelse koster.",
    SERVICE_TYPES_ARE: "Tjenestetypene er et ufullstendig, uvalidert utkast skrevet av KI, ikke en oversikt over hva kommunene eller staten må tilby.",
    APPEALS_ARE: "Klagereglene er lest av KI, og ingen har kontrollert dem, så brevet med vedtaket går foran.",
    BUILD_BASIS_IS: "Regler, saksgang og testtilfeller i grunnlaget er KI-utkast som ingen fagperson har lest, og mye mangler.",
    SOLUTIONS_ARE: "Listen over løsninger er laget av KI, er ikke fullstendig og sier ikke at en løsning er god.",
    CATALOGUE_IS: "Katalogen har bare det organene selv har registrert; koblingen til tjenestetyper er prosjektets uvaliderte lesning.",
    CHANGES_ARE: "En endring er det Lovdatas filer sier; hva den gikk ut på, står ikke her.",
    NOTE_NOT_COMPLETE: "Historikken er ikke fullstendig; en paragraf uten note er ikke dermed uendret.",
    CHANGES_REACH: "Tallet sier hva som er knyttet til dokumentet, ikke hva endringen betydde for det.",
    COMING_CHANGES_ARE: "Listen bygger på Lovdatas noter og hoder i filene fra én dag.",
    COMING_CHANGES_MISS: "En lov som ikke står her, blir ikke dermed som den er: noen vedtatte endringer mangler ennå note.",
    COMING_CHANGES_DUTY: "At en endring berører en mulig plikt, er ikke validert, og sier ikke at plikten endres.",
    COMING_CHANGES_WORDS: "De nye ordene er endringslovens egne, men et program finner ikke alle i forskrifter.",
    COMING_CHANGE_TEXTS: "Tekstene om hva endringene betyr, er skrevet av KI og ikke kontrollert.",
    CHANGED_SECTIONS_ARE: "En lov eller forskrift uten paragrafer i listen er ikke dermed uendret.",
    CHANGED_SECTIONS_DAY: "Datoen er fra noten under paragrafen, ellers fra hodet, og noen står uten dato.",
    CHANGED_SECTIONS_REST: "Et tall sier at noe er knyttet til paragrafen, ikke at endringen betyr noe; utkast er uvaliderte.",
    FORMS_ARE: "Bare skjemaer til næringslivet i Oppgaveregisteret er med, ikke innbyggernes eller kommunenes.",
    FORMS_NOT_IN_PACK: "En hjemmel som ikke er i filene, er ikke dermed opphevet.",
    FORMS_REPEALS: "Et program har funnet setningene som opphever en hjemmel, og ingen har kontrollert dem.",
    FORMS_CAUSES: "Grunnen er den første i en fast liste som kildene viser, og ingenting er gjettet.",
    FORMS_HOURS: "Timene er regnet ut av etatens egne anslag og kan ikke legges sammen på tvers av lover.",
    SEARCH_WORDS: "Søket finner ord slik de er skrevet og vet ikke at to ord betyr det samme.",
    SEARCH_LANGUAGE: "Et nynorskord finner ikke bokmålsformen eller omvendt, og Grunnloven søkes bare på bokmål.",
    SEARCH_OUTSIDE: "Tekst utenfor paragrafene søkes for seg, og tekst som kan gjelde privatpersoner, er ikke med.",
    SEARCH_SIGN: "Tegnet § søkes det ikke etter; slå opp paragrafen på dokument og nummer.",
    CITE_READS: "Henvisningen leses med faste regler; et ukjent dokumentnavn gir ikke noe svar.",
    KOSTRA_INDICATORS_ARE: "Tallene har kommunene selv rapportert til SSB; et tall viser ikke om en plikt er oppfylt eller brutt.",
    KOSTRA_INDICATOR_TIES_ARE: "Koblingen mellom tall og paragraf er prosjektets KI-utkast, som ingen person har kontrollert.",
    KOSTRA_INDICATOR_GAPS: "En kommune uten tall leses aldri som null, og summen dekker bare kommuner med tall.",
    ACCURACY_IS: "KI har telt i et utvalg; ingen person har validert tallene, og de anslår ikke hele grafen.",
    ACCURACY_LIMITS: "Utvalget er lite og usikkerheten større enn intervallet viser; rundskriv, dommer og forarbeider er ikke talt.",
    ACCURACY_BASES: "At lenken går til paragrafen skjemaet nevner, sier ikke at den er riktig hjemmel.",
    RULE_FAULTS_ARE: "Dette er mulige feil funnet av KI, og verken en jurist eller de ansvarlige har kontrollert dem.",
    RULE_FAULTS_REACH: "Listen er det vi har funnet, ikke alle feil som finnes.",
    RULE_FAULTS_STATE: "En feil står som rettet bare når noen har lest den nye teksten i kilden.",
    CHECKLIST_POINTS_ARE: "Punktene er DiBKs egne ord, og en skrivefeil i kilden vises og rettes ikke.",
    CHECKLIST_READINGS_ARE: "KI har lest hvilket sted i loven hvert punkt nevner, og ingen har kontrollert det.",
    CHECKLIST_DOUBTS_ARE: "Der KI stiller spørsmål ved en hjemmel, er det en analyse fra KI som ingen har validert.",
    STATE_MORE_ARE: "KI har skrevet tjenestene, ingen har validert dem, og en tjeneste uten paragraf hos oss kan likevel ha hjemmel.",
    FORM_PREVIEWS_ARE: "Forhåndsvisningen er tegnet ut fra eierens egen definisjon i Altinn, og er ikke selve skjemaet.",
    LIFE_EVENTS_ARE: "KI har valgt hendelsene og lest hva de krever, tallene er SSBs, og ingen fagperson har validert dem.",
    PROTOTYPES_ARE: "Demoene er bygd av KI, sakene er oppdiktet, og ingen fagperson har kontrollert reglene.",
    WHO_CAN_CHANGE_IS: "Setningene er lovens egne, funnet av et program og ikke validert, og makten kan være gitt videre til andre.",
    ROLE_BRIEFS_ARE: "Oppsummeringen er skrevet av KI og ikke validert, og ingen i rollen er intervjuet.",
    MEETING_STEPS_ARE: "Hva du kan gjøre rundt møtet, er skrevet av KI og ikke validert, og kommunen kan ha egne regler.",
    SERVICE_IDEAS_ARE: "Ideene er skrevet av KI og ikke validert, og det som virket ett sted, trenger ikke å virke et annet.",
    LATER_LAW_IS: "En nyere lov er funnet bare ut fra at navnet er det samme.",
    SECTION_WAYS_ARE: "Alternativene for denne paragrafen er skrevet av KI og ikke validert av noen.",
    CHANGE_ALTERNATIVES_ARE: "Hva som taler for og mot alternativene, er skrevet av KI og ikke validert av noen.",
    BACKGROUND_TEXTS_ARE: "Spørsmålene og hva som taler for og mot, er skrevet av KI og ikke validert av noen.",
    SCENARIO_LAWS_ARE: "Koblingen mellom valg og paragraf er laget av KI, er ikke validert og er ikke komplett.",
    SIMPLIFICATION_IS: "Mulige forenklinger er funnet av et program og skrevet ut av KI, og ingen av dem er validert.",
    BUDGET_TIES_ARE: "Koblingen mellom lov og statsbudsjett er laget av KI og er ikke validert, og beløpet gjelder hele posten.",
    TOPICS_ARE: "Tallene er SSBs, størrelsesgruppene er prosjektets, og høyt eller lavt er ingen dom over kommunen.",
    TOPIC_TEXTS_ARE: "Spørsmålene og hva som taler for og mot, er skrevet av KI for alle kommuner og ikke validert av noen.",
    NOTICE_TEXTS_ARE: "Hva som taler for og mot, og spørsmålene til etaten, er skrevet av KI og ikke validert av noen.",
    HAZARD_TEXTS_ARE: "Hva som taler for og mot tiltakene, og spørsmålene, er skrevet av KI og ikke validert av noen.",
    AREA_TEXTS_ARE: "Hva som taler for og mot hver måte, er skrevet av KI og ikke validert av noen.",
    MINISTRY_TEXTS_ARE: "Hva som taler for og mot hver handlemåte, er skrevet av KI og ikke validert av noen.",
    DECISION_SHEETS_ARE: "Arket er skrevet av KI og ikke validert; det rangerer ingen valg og sier ikke hva som er lovlig.",
    LINKS_ARE: "Lenkene er sjekket én bestemt dag; en død lenke betyr ikke at siden eller plikten er trukket tilbake.",
    SECTION_SERVICES_ARE: "KI har foreslått tjenestene, mange av dem bare ut fra overskriftene, og ingen person har validert det.",
    SECTION_SERVICES_READ: "KI har koblet tjenestene til ut fra teksten i paragrafen, og ingen person har validert det.",
    SECTION_SERVICE_FIGURES: "Tallene gjelder hele landet: kostnad for en hel funksjon, brukere for en tjeneste eller et tjenesteområde, aldri for paragrafen alene.",
    CONSEQUENCES_ARE: "Dette bygger på bestemmelsen i dag; koblingene er laget av KI og ikke validert, og en endring er ikke vurdert.",
    CONSEQUENCE_DUTIES_ARE: "Pliktene er funnet av et program eller KI, og vi har ikke sjekket om bestemmelsen gjelder bare noen kommuner.",
    KOMMUNE_SPENDING_IS: "Tallene er SSBs regnskapstall for hele funksjoner, aldri for én bestemmelse, og er ingen dom over kommunen.",
    COUNTRY_RULES_ARE: "Paragrafene er funnet av program eller KI, ikke validert, og antallet sier ikke hvor tunge kravene er.",
    COUNTRY_SERVICES_ARE: "Tallet viser hva tjenestene loven krever koster, ikke hva reglene koster; KI har laget koblingene, og de er ikke kontrollert.",
    COUNTRY_ECONOMY_IS: "Nøkkeltallene er SSBs; antall, medianer og summer har vi regnet ut, og ingenting her er en rangering.",
    COUNTRY_BRIEF_IS: "Oppsummeringen er skrevet av KI og ikke validert.",
    SIDE_BY_SIDE_IS: "Grensene for hvem som ligner, er prosjektets, ikke SSBs, og ulik utgift er verken sløsing eller kvalitet.",
    ROBEK_IS: "ROBEK-listen er én datert utgave, og kommuner kan ha kommet til eller gått ut siden.",
    PRODUCTION_IS: "Tallene er SSBs, men hva som hører til hver tjeneste, er vårt oppsett, som ingen fagperson har gått gjennom.",
    PRODUCTION_COMPARED: "Et lavt tall betyr ikke at tjenesten er god, og det er ikke en innsparing.",
    KOMMUNE_IS: "Nøkkeltallene er SSBs egne og sier ikke om økonomien er god; oppsummeringen er skrevet av KI og ikke validert.",
    STATE_GRANTS_ARE: "Beløpene er rammetilskuddet etter Stortingets vedtak; skatt og penger som deles ut i løpet av året, er ikke med.",
    REGELIDE_KOMMUNE_IS: "KI har laget listen og kontrollert stikkprøver av den, og ingen jurist har lest den.",
    KOMMUNE_PAGES_ARE: "KI har bare lest noen sider hos noen kommuner, så en kommune som ikke står her, kan likevel ha tjenesten.",
    FORMS_FOUND_ARE: "At et skjema ikke står her, betyr ikke at kommunen ikke har det, og ikke alle lenkene er sjekket.",
    LOCAL_REGULATIONS_ARE: "Listen viser hva som er kunngjort siden 2001, ikke hva som gjelder i dag.",
    REGELIDE_IS: "Ifølge Regel-IDE selv et maskinelt forslag, kontrollert av KI og ikke av mennesker; ikke et offentlig register.",
    MINISTRY_ISSUES_ARE: "KI har valgt problemene og skrevet om dem, og ingen har validert det.",
    MINISTRY_WORK_IS: "KI har pekt ut arbeidet og antatt hvor mye tid som kan frigjøres, og ingenting er validert eller målt.",
    LAB_CASES_ARE: "KI har skrevet sakene som forslag, og ingen jurist har lest dem.",
    SIMULATOR_MAP_IS: "KI har skrevet dette til et spill, og det er ikke validert og ingen prognose.",
    STATE_DEMANDS_ARE: "KI har lest lovene fra 2024 til 2026, og ingen jurist eller offentlig etat har kontrollert det.",
    COMING_DEMANDS_ARE: "KI har lest hva som er foreslått for sju tjenester, og forslagene kan bli endret eller falle bort.",
}

ROUTES: tuple[Route, ...] = (
    Route("/v1/build", "The build this server answers from: inputs, checks and tables", build_info),
    Route("/v1/documents", "Laws and regulations", documents,
          (Param("kind", "law or forskrift"), Param("lov_id", "date and number, YYYY-MM-DD-N"), Param("ministry", "a ministry's name as /v1/ministries gives it"), *PAGING),
          ("document", "in_force_decree")),
    Route("/v1/ministries", "The ministries Lovdata's headers name, each with its laws and regulations, how many have a section that may put a duty on a kommune (unreviewed candidates), and its budget, staff and audits in short",
          ministries, (), ("document", "duty_candidate", *ministry_figures.TABLES, ministrybrief.KIND)),
    Route("/v1/ministries/{name}", "One ministry: its state budget, its staff, the people its services are for and what the ages alone will bring, what Riksrevisjonen found, an AI summary, the issues to look at first, work that automation and AI might ease, and its laws and regulations",
          ministry, (), ("document", "duty_candidate", *ministry_figures.TABLES, ministrybrief.KIND, ministryissue.TABLE, ministrywork.TABLE, "in_force_decree")),
    Route("/v1/reference-series", "Oil and gas, electricity, fish and minerals, year by year: what was measured and what the publisher itself expects, with the source of each series and what was not found", reference_series, (), REFERENCE_TABLES),
    Route("/v1/service-use", "The users of eleven public services by age, what one user costs, and the hours worked since 1970 by what the work is for", service_use, (), SERVICE_USE_TABLES),
    Route("/v1/simulator", "What SIM Norge starts from: figures with their sources, residents by age, fish, weather, the state budget by what drives it, and every assumption an AI wrote", simulated, (), SIMULATOR_TABLES),
    Route("/v1/simulator-map", "The game SIM Norge on the map: the challenges the country cannot get around and what may happen, written by an AI with the sources of what is known", simulator_map, (), (simulator.MAP,)),
    Route("/v1/state-budget", "The state budget by chapter and post, spending and income, for this year and the next, with the sums per ministry and per source of income", state_budget, (), (statebudget.TABLE,)),
    Route("/v1/documents/{id}", "One law or regulation", document,
          (Param("brief", "a reader of plain files may answer from its list of documents; the API answers the same either way"),), ("document", "in_force_decree")),
    Route("/v1/documents/{id}/sections", "The sections of a document", document_sections, PAGING, ("section",)),
    Route("/v1/documents/{id}/outside-texts", "The texts of a document that stand outside its sections, such as annexes, without their words (issue #515)", document_outside_texts,
          PAGING, ("outside_text",)),
    Route("/v1/outside-texts/{id}", "One text that stands outside the sections of its document, whole", outside_text, (), ("outside_text", "document", "in_force_decree")),
    Route("/v1/documents/{id}/referred-by", "References that land on a document or on any of its sections", document_referred_by,
          (Param("type", "one of " + ", ".join(REFERENCE_TYPES)), *PAGING), ("reference",)),
    Route("/v1/sections/{id}", "One section with its text, its document and the headings above it", section, (), ("section", "in_force_decree")),
    Route("/v1/sections/{id}/referred-by", "What refers to a section (value case 1)", section_referred_by,
          (Param("type", "one of " + ", ".join(REFERENCE_TYPES)), *PAGING), ("reference",)),
    Route("/v1/link-status", "What each outside link on the portal answered when it was last asked, and where it stands (issue #424)", link_status,
          (Param("verdict", "one of " + ", ".join(LINK_VERDICTS) + ", or noted for those the portal says something of: dead, moved_home, unclear and error"), *PAGING), ("link_status",)),
    Route("/v1/forms", "Reporting forms in Brønnøysund's Oppgaveregisteret (value case 5, the narrow form)", forms, PAGING, ("form",)),
    Route("/v1/form-links", "Every legal basis a form states, whether or not its document is in Lovdata's packs", form_links, PAGING, ("form_link", "form", "form_basis_repeal", "form_link_cause")),
    Route("/v1/forms-not-in-packs", "Stated legal bases whose document is not in Lovdata's packs", forms_not_in_packs, PAGING, ("form_link", "form", "form_basis_repeal", "form_link_cause")),
    Route("/v1/forms/{id}", "One form with the legal bases it states", form, (), ("form", "form_link", "form_basis_repeal", "form_link_cause")),
    Route("/v1/documents/{id}/forms", "The forms that state a document, or a section of it, as legal basis", document_forms, PAGING, ("form_link", "form")),
    Route("/v1/sections/{id}/forms", "The forms that state a section as legal basis", section_forms, PAGING, ("form_link", "form")),
    Route("/v1/duties", "Laws, or central regulations, with sections that may put a duty on a kommune: unreviewed candidates (value case 9, a draft)", duties,
          (Param("kind", "law or forskrift; law when not given. The two were measured apart and are not added"), *PAGING),
          ("duty_candidate",)),
    Route("/v1/duty-candidates", "The sections behind the counts of /v1/duties: every candidate in laws or in central regulations, or those of one kind of duty or level", duty_candidates,
          (Param("kind", "law or forskrift; law when not given"), Param("kind_of_duty", "one of " + ", ".join((*KINDS, UNKNOWN))), Param("chain_level", "one of " + ", ".join((*CHAIN_LEVELS, UNKNOWN))), *PAGING),
          ("duty_candidate",)),
    Route("/v1/documents/{id}/duties", "The duty candidates of one law or regulation, in the order of its text", document_duties, PAGING, ("duty_candidate",)),
    Route("/v1/sections/{id}/comments", "A directorate's own comments to a section, and the rundskriv, veiledere and letters of interpretation that name it (issues #191 and #152)",
          section_comments, (), ("rundskriv_comment",)),
    Route("/v1/sections/{id}/court-decisions", "The decisions of Høyesterett from 1 November 2021 on that name a section, as the court presents them (issue #153)",
          section_court_decisions, (), ("court_decision_section",)),
    Route("/v1/sections/{id}/bill-remarks", "What the ministry wrote of a section in the government's bills behind the acts that made or changed it, as read at Kudos (issue #574)",
          section_bill_remarks, (), ("bill_remark",)),
    Route("/v1/sections/{id}/preparatory-works", "Paragraphs of the committees' recommendations that name a section, from the acts that made or changed it (issue #151)",
          section_preparatory_works, (), ("preparatory_remark",)),
    Route("/v1/sections/{id}/circular-requirements", "What the circulars that are read ask of a kommune under a section, and whether the law asks for the same (issue #152)",
          section_circular_requirements, (), ("circular_requirement",)),
    Route("/v1/documents/{id}/circular-requirements", "The sections of a law that circulars ask something under, with how many of the requirements go further than the law (issue #152)",
          document_circular_requirements, (), ("circular_requirement",)),
    Route("/v1/documents/{id}/comments", "The sections of a document with a directorate's own comment, in the order of the document (issue #243)",
          document_comments, (), ("rundskriv_comment",)),
    Route("/v1/more-duties", "Laws, or central regulations, with sections that may put a duty on a kommune and are not among the duty candidates: found by further word rules or by a language model, unreviewed (issues #327, #375)",
          more_duties, (Param("kind", "law or forskrift; law when not given"), *PAGING), ("more_duty",)),
    Route("/v1/documents/{id}/more-duties", "The further duty candidates of one law or regulation, in the order of its text", document_more_duties, PAGING, ("more_duty",)),
    Route("/v1/duty-services", "What each duty in a law asks for, and which services meet it or that none was found, as two language models read it, unreviewed (issue #641)", duty_services,
          (Param("sort", "service, how, own or not_a_duty"), Param("found", "yes or no: whether a service on the list meets the duty"), Param("document", "the id of one law"), *PAGING), ("duty_service",)),
    Route("/v1/sections/{id}/duty-service", "What a section asks a kommune for, and the services that meet it: one row or none", section_duty_service, (), ("duty_service",)),
    Route("/v1/sections/{id}/more-duties", "Whether a section is a further duty candidate, and who found it: one row or none", section_more_duties, (), ("more_duty",)),
    Route("/v1/reporting-duties", "Sections that may make a kommune report, document or keep a register: unreviewed candidates (issue #235)",
          reporting_duties, (Param("asks_for", "report, document or register; all when not given"), Param("recipient", "state or own_council: who the words name as the one who gets it"),
                             Param("kind", "law or forskrift; both when not given"), *PAGING), ("reporting_duty", "in_force_decree")),
    Route("/v1/sections/{id}/reporting-duties", "Whether a section may make a kommune report, document or keep a register: one row or none",
          section_reporting_duties, (), ("reporting_duty", "in_force_decree")),
    Route("/v1/kor-duties", "The reporting duties on kommuner in Kommunalt rapporteringsregister (KOR), each with the legal bases it states (issue #235)", kor_duties, PAGING, ("kor_duty", "kor_link")),
    Route("/v1/sections/{id}/kor-duties", "The reporting duties in KOR that state a section as legal basis", section_kor_duties, PAGING, ("kor_duty", "kor_link")),
    Route("/v1/documents/{id}/kor-duties", "The reporting duties in KOR that state a document, or a section of it, as legal basis", document_kor_duties, PAGING, ("kor_duty", "kor_link")),
    Route("/v1/outdated-references", "References in current law to a provision that is gone: possible faults for a person to check, unreviewed, each with the checks made of it (issue #559)",
          outdated_references, (Param("kind", "law or forskrift: the kind of document that cites; both when not given"), *PAGING), ("outdated_reference", "outdated_reference_check", "outdated_reference_fault")),
    Route("/v1/rule-faults", "Possible faults in laws, regulations, circulars and registers, each with the words, what they do not fit with and a proposed correction, by a language model, unreviewed",
          rule_faults, (Param("responsible", "the body that can see to a correction, as the rows name it"), Param("state", "open, text_changed, fixed or not_a_fault; all when not given"), *PAGING), RULE_FAULT_TABLES),
    Route("/v1/supervision-powers", "Sections that may give a state body supervision, or a sanction, a kommune can meet: unreviewed candidates (issue #234)",
          supervision_powers, (Param("over", "kommune (the words name one) or law (general words); both when not given"),
                               Param("power", "supervision or sanction; both when not given"), *PAGING), ("supervision_power", "in_force_decree")),
    Route("/v1/sections/{id}/supervision-powers", "The supervision and sanctions a section may give over a kommune: one row per power, or none",
          section_supervision_powers, (), ("supervision_power", "in_force_decree")),
    Route("/v1/sections/{id}/duties", "Whether a section is a duty candidate: one row or none", section_duties, (), ("duty_candidate",)),
    Route("/v1/screening", "Documents by a count of what hangs on them, for a person to screen (value case 11)", screening,
          (Param("by", "the count to order by: " + ", ".join(SCREENING_BY) + "; regulations_under when not given"), Param("kind", "law or forskrift"), *PAGING),
          ("document_indicator",)),
    Route("/v1/documents/{id}/screening", "The sections of a document by a count of what hangs on them", document_screening,
          (Param("by", "the count to order by: " + ", ".join(SCREENING_BY)), *PAGING), ("section_indicator",)),
    Route("/v1/changes", "Documents by the day their last change applies from, newest first; the day can lie ahead (value case 7, first step)", changes, PAGING,
          ("document_change", "document")),
    Route("/v1/coming-changes", "Laws and central regulations that are about to change, soonest first, with the parts, Lovdata's notes and, for some, what a language model has written about it (issue #568)",
          coming_changes, (Param("on", "only changes that touch a possible duty on this level: " + ", ".join(COMING_ON)), *PAGING), ("coming_change", "document")),
    Route("/v1/documents/{id}/coming-changes", "What is about to change in a law or regulation, with the amending acts' own words", document_coming_changes, (), ("coming_change", "document")),
    Route("/v1/changed-sections", "Sections of laws and central regulations whose note names the act that changed the document last, newest first, with the forms and drafts that rest on each (value case 7)",
          changed_sections, (Param("on", "only sections with at least one of these resting on them: " + ", ".join(CHANGED_ON)), Param("kind", "law or forskrift"), *PAGING), CHANGED_TABLES),
    Route("/v1/documents/{id}/changed-sections", "The sections of a law or central regulation whose note names the act that changed it last", document_changed_sections, (), CHANGED_TABLES),
    Route("/v1/documents/{id}/changes", "The act a document's header names as the one that changed it last", document_changes, (), ("document_change",)),
    Route("/v1/sections/{id}/changes", "The acts named in the notes under a section, and the acts that mark it as one they change while the note leaves them out, newest first, "
          "each with the Storting decision behind it where Lovtidend has it (value case 4)", section_changes, (), ("section_change", "section_change_marking", "act_origin")),
    Route("/v1/service-types", "One list of the services of kommuner and fylkeskommuner, made from several sources, each with its legal basis and the sources it comes from: unreviewed (value case 5, a draft)",
          service_types, (), SERVICE_TYPE_TABLES),
    Route("/v1/service-types/{id}", "One service type with the sections it is read from", service_type, (), SERVICE_TYPE_TABLES),
    Route("/v1/sections/{id}/services", "The services a section is about, read from it or from its chapter or document, with spending and users from SSB", section_services, (),
          ("service_type", "service_type_basis", "section_service_tie")),
    Route("/v1/consequences", "If a provision is changed: the services, duties, regulations, forms and references that rest on some sections, or on a whole law or regulation, today; the ties are unreviewed", consequences,
          (Param("sections", f"section ids with a comma between them, at most {MOST_SECTIONS}"), Param("document", "a law or regulation, for all its sections")),
          SERVICE_TYPE_TABLES + ("reference",)),
    Route("/v1/kommune-spending", "What each kommune spent on some KOSTRA functions together, with its residents (SSB)", kommune_spending,
          (Param("functions", "KOSTRA codes with a comma between them, of the functions a service type names", required=True),), KOMMUNE_SPENDING_TABLES),
    Route("/v1/build-basis", "What the build has and misses for building each service, and the systems and catalogues known: an AI session's unreviewed draft (issue #191)",
          build_basis, (), BUILD_BASIS_TABLES),
    Route("/v1/service-types/{id}/kommune-pages", "The pages on the kommuner's own websites a language model found one service on, unreviewed (issue #866)", service_type_kommune_pages, (), KOMMUNE_PAGES_TABLES),
    Route("/v1/service-types/{id}/appeal", "Where to complain about a decision on a service, the time limit and who decides, as a language model read it in the law: unreviewed (issue #571)",
          service_type_appeal, (), APPEAL_TABLES),
    Route("/v1/service-types/{id}/build-basis", "Everything the build has for building one service: rules, data, steps, test cases, law text, cost and systems, and the same as a "
          "Markdown brief (issue #191)", service_type_build_basis, (), BUILD_BASIS_TABLES),
    Route("/v1/sections/{id}/service-types", "The service types the project reads from a section", section_service_types, (), SERVICE_TYPE_TABLES),
    Route("/v1/decision-sheets", "Decision sheets written by a language model, unreviewed: one decision each, as today and at least two other courses set against the "
          "same points, with no score (issue #464)", decision_sheets, (), DECISION_SHEET_TABLES),
    Route("/v1/role-briefs", "What is going on for each role the portal is made for, what changes and what has to be decided, by a language model, unreviewed (issue #159)", role_briefs, (), ROLE_BRIEF_TABLES),
    Route("/v1/meeting-steps", "What a member of a kommunestyre can do before, in and after the meeting, by a language model, unreviewed, each step with the sentences of the "
          "Local Government Act it rests on (issue #585)", meeting_steps, (), MEETING_STEP_TABLES),
    Route("/v1/service-ideas", "Ways to give a service to more people with the same people at work, by a language model, unreviewed, with the law and what others have done (issue #160)",
          service_ideas, (), SERVICE_IDEA_TABLES),
    Route("/v1/building-checklists", "DiBK's national checklists for building permits, each point with the places in the law it names as a language model read them, and the points where a language model "
          "finds that the place is about something else, unreviewed (issue #637)", building_checklists, (), CHECKLIST_TABLES),
    Route("/v1/sections/{id}/checklist-points", "The checklist points for building permits that name a section, read by a language model, unreviewed", section_checklist_points, (), CHECKLIST_TABLES),
    Route("/v1/life-events", "Life events from birth to death, by a language model, unreviewed: the services one meets and what each asks, SSB's count, proposals to make them simpler with their prototypes, "
          "and the sections, forms, solutions, demos and possible faults each reaches", life_events, (), LIFE_EVENT_TABLES),
    Route("/v1/state-demands", "What acts of 2024 to 2026 added to, sharpened, eased or took away from what a kommune must do, with the act's words and what the state said about the money, read by a language model, unreviewed, "
          "the ministry's table of changes in the general grant, and what is proposed or adopted and not in force, with alternatives (issues #1356 and #1270)", state_demands, (), STATE_DEMAND_TABLES),
    Route("/v1/service-prototypes", "Demos of services built by a language model, with invented cases: how many test cases each passes, what was missing and what a professional must settle (issue #638)",
          service_prototypes, (), PROTOTYPE_TABLES),
    Route("/v1/sections/{id}/change-alternatives", "What a language model says an alternative could be for this section, and what speaks for and against it, unreviewed, each claim with the sections it cites (issue #202)",
          section_ways, (), CHANGE_ALTERNATIVE_TABLES),
    Route("/v1/state-services", "The state's services beside those in /v1/service-types, by body, as a language model found them on the bodies' pages, each with the sections of law found for it (issue #866)", state_services_more, (), STATE_MORE_TABLES),
    Route("/v1/sections/{id}/state-services", "The services in /v1/state-services that a language model ties to a section, unreviewed (issue #866)", section_state_services, (), STATE_MORE_TABLES),
    Route("/v1/form-previews", "Forms in Altinn the build has a preview of, with the service in Felles datakatalog and the form in Oppgaveregisteret each is", form_previews, (), FORM_PREVIEW_TABLES),
    Route("/v1/form-previews/{id}", "One form as pages with fields, from the definition its owner publishes", form_preview, (), FORM_PREVIEW_TABLES),
    Route("/v1/change-alternatives", "What a language model says for and against each kind of alternative to a change in a law or regulation, unreviewed, each claim with the sections it "
          "cites (issues #161, #202)", change_alternatives, (), CHANGE_ALTERNATIVE_TABLES),
    Route("/v1/background-texts", "What a language model says for and against each thing Stortinget can do about a section, and questions to the minister, unreviewed, each with the "
          "sections it cites (issue #163)", background_texts, (), CHANGE_ALTERNATIVE_TABLES),
    Route("/v1/hazard-texts", "What a language model says for and against each thing a kommune can do about a school, a nursing home or another place in a hazard zone, and questions to ask first, "
          "unreviewed, each with the sections it cites (issue #769)", hazard_texts, (), CHANGE_ALTERNATIVE_TABLES),
    Route("/v1/notice-texts", "What a language model says for and against each way to go when a section a reporting form rests on is changed, and questions to the agency, unreviewed, "
          "each with the sections it cites (issue #163)", notice_texts, (), CHANGE_ALTERNATIVE_TABLES),
    Route("/v1/area-texts", "What a language model says for and against each way a business can follow up its reporting, and a citizen can go on with a service or a decision, unreviewed, "
          "each with the sections it cites (issue #851)", area_texts, (), CHANGE_ALTERNATIVE_TABLES),
    Route("/v1/ministry-texts", "What a language model says for and against each way to follow up a finding from Riksrevisjonen, and to ask less of kommuner, unreviewed, "
          "each with the sections it cites (issue #647)", ministry_texts, (), CHANGE_ALTERNATIVE_TABLES),
    Route("/v1/kostra-functions", "What the kommuner in the whole country spent on each KOSTRA function in the latest year, as SSB sums it, with the draft "
          "service types that name each function; SSB's groups apart (issue #191)", kostra_functions, (), ("kostra_function", "service_type")),
    Route("/v1/kostra-functions/{code}", "What the spending on one function, or one of SSB's groups of functions, is made of in the whole country, what SSB counts inside it, and what it contains "
          "in the words of the ministry's guide", kostra_function, (), (*KOSTRA_PART_TABLES, "service_type")),
    Route("/v1/accuracy", "How often the graph is right: shares counted on a drawn sample, with every row they are counted from; an AI session's count, unreviewed "
          "(issue #198)", accuracy, (), ACCURACY_TABLES),
    Route("/v1/sections/{id}/kostra-indicators", "What SSB's KOSTRA counts for the duty in a section, with table number, year and the figure of each kommune; the tie to "
          "the section is an unreviewed draft (issue #233)", section_kostra_indicators, (), KOSTRA_INDICATOR_TABLES),
    Route("/v1/explore", "The slice Utforsk reads its latest changes and the sections of a service from: draft service types, their sections and laws, the regulations issued under "
          "those sections, the references between those laws, and the latest changes (issue #185)", explore, (), EXPLORE_TABLES),
    Route("/v1/pyramid", "Every law and central regulation with the guidance, services and forms tied to it, in layers and by ministry, for the pyramid in Utforsk (issue #497)", pyramid, (),
          ("document", "reference", "document_change", "rundskriv_comment", "circular_requirement", "published_guidance", "service_type", "service_type_basis", "form", "form_link", "in_force_decree", "ministry_budget")),
    Route("/v1/pyramid-picture", "The part of /v1/pyramid that the small pyramid on the front page draws, a tenth of its size (issue #1072)", pyramid_picture, (),
          ("document", "reference", "document_change", "rundskriv_comment", "circular_requirement", "published_guidance", "service_type", "service_type_basis", "form", "form_link", "in_force_decree", "ministry_budget")),
    Route("/v1/catalogue-services", "The services public bodies have registered in Felles datakatalog; nearly none state a legal basis", catalogue_services,
          (Param("authority", "the responsible body, by its name as the catalogue writes it"), *PAGING), CATALOGUE_TABLES),
    Route("/v1/regelide-services", "Regel-IDE's open service catalogue, each service with the sections it names: a machine proposal, unreviewed",
          regelide_services, (), REGELIDE_TABLES),
    Route("/v1/sections/{id}/regelide-services", "The services in Regel-IDE's catalogue that name a section as legal basis", section_regelide_services, (), REGELIDE_TABLES),
    Route("/v1/sections/{id}/local-regulations", "How many local regulations since 2001 name a section as their legal basis, and the newest of them, from Norsk Lovtidend avd. II (issue #276)",
          section_local_regulations, (), LOCAL_REGULATION_TABLES),
    Route("/v1/service-areas", "Service areas the project has linked to a section, with users and cost from SSB's KOSTRA: unreviewed links (value cases 1 and 6, a draft)",
          service_areas, (), SERVICE_TABLES),
    Route("/v1/service-areas/{id}", "One service area: the sections it is linked from and its lines of cost", service_area, (), SERVICE_TABLES),
    Route("/v1/service-areas/{id}/kommuner", "One line of cost of a service area, kommune by kommune", service_area_kommuner,
          (Param("line", "the line of cost, for example cost:barnehage; the first when not given"), *PAGING), ("service_area_cost_kommune",)),
    Route("/v1/service-areas/{id}/kommuner/{code}", "One kommune's lines of cost in a service area, with SSB's projection of the age group and the cost carried forward at "
          "unchanged net expenditure per resident (an arithmetic, not a forecast of a budget)", service_area_kommune, (), FORECAST_TABLES),
    Route("/v1/country", "The whole country: what the rules hold that falls on kommuner, by ministry, and the economy and residents of all kommuner added up",
          whole_country, (), (*country.TABLES, countrybrief.KIND)),
    Route("/v1/kommuner", "Every kommune beside the others: residents today and in 2040 in SSB's main alternative, and what each line of cost came to (issue #592)",
          kommuner, (), SIDE_BY_SIDE_TABLES),
    Route("/v1/kommuner/{code}", "One kommune as a whole: SSB's key figures of its economy beside the country's, and its residents today and projected",
          kommune, (), KOMMUNE_TABLES),
    Route("/v1/kommuner/{code}/service-forms", "The forms Regel-IDE found on one kommune's own site, by service: tied by AI, unreviewed (issue #866)", kommune_service_forms, (), (*REGELIDE_KOMMUNE_TABLES, "service_type_source")),
    Route("/v1/kommuner/{code}/service-pages", "The services a language model found on one kommune's own website, each with its pages, unreviewed (issue #866)", kommune_service_pages, (), KOMMUNE_PAGES_TABLES),
    Route("/v1/kommuner/{code}/local-regulations", "One kommune's regulations as Norsk Lovtidend avd. II announced them since 2001, newest first (issue #276)", kommune_local_regulations, (), LOCAL_REGULATION_TABLES),
    Route("/v1/simplification", "Where the law could be simpler: signs a program found in laws, regulations and forms, and what an AI model proposes, unreviewed", simplification, (), ("simplification_finding", "simplification_sign", "simplification_rule_proposal")),
    Route("/v1/lab-cases", "The cases in Lovlab: one goal, the sections that decide it today, and what an AI model proposes to change, unreviewed", lab_cases, (), ("lab_case", "lab_case_section")),
    Route("/v1/scenario-laws", "The choices in the simulator, each with the sections it touches and how: an AI model's ties, unreviewed", scenario_laws, (), ("scenario_choice", "scenario_law")),
    Route("/v1/budget-ties", "Which posts of the state budget pay for what a law, a chapter of it or a section is about: an AI model's pairs, unreviewed", budget_ties, (), ("budget_tie",)),
    Route("/v1/topics", "The topics a member of a kommunestyre can choose: SSB's key figures for the country and for kommuner of each size, the laws, and what a language model asks and proposes, "
          "unreviewed (issue #753)", topics, (), TOPIC_TABLES),
    Route("/v1/topics/{id}/kommuner", "One topic, kommune by kommune: each figure and where it stands among kommuner of the same size, which is no ranking (issue #753)", topic_kommuner, (), TOPIC_TABLES),
    Route("/v1/kommuner/{code}/topics", "Every topic's figures for one kommune, five years where SSB has them (issue #753)", kommune_topics, (), TOPIC_TABLES),
    Route("/v1/service-production", "What each service costs the kommuner to run, apart from what they pay out, against the cases, applications, children or users SSB "
          "counts: SSB's figures, on the project's unreviewed list of services", service_production, (), PRODUCTION_TABLES),
    Route("/v1/service-production/{code}", "The same for one kommune", service_production_kommune, (), PRODUCTION_TABLES),
    Route("/v1/sections/{id}/service-areas", "The service areas the project has linked from a section", section_service_areas, (), SERVICE_TABLES),
    Route("/v1/law-decisions", "The law decisions named by the cases of the sessions read from Stortinget, newest first (value case 8)", law_decisions, PAGING,
          ("storting_case_decision", "storting_case")),
    Route("/v1/law-decisions/{id}", "One law decision from proposal to vote: the act, the case, its documents, events and votes (value case 8)", law_decision, (),
          ("storting_case_decision", "storting_case", "storting_vote", "storting_hearing")),
    Route("/v1/hearings", "Hearings of Stortinget's committees by deadline and the ministries' newest consultations, with what may concern kommuner (value case 8, issue #162)", hearings, (),
          ("storting_hearing", "ministry_consultation")),
    Route("/v1/past-year-changes", "The laws and central regulations that changed or were new in the last twelve months, with the day and where each change came from", past_year_changes, (),
          ("past_year_change",)),
    Route("/v1/twin-time", "Every change in the laws and central regulations since 2014 the build knows of, and every state budget since 2014 in the same groups, for the time line of the Twin", twin_time, (),
          ("law_change_since_2014",)),
    Route("/v1/law-stack", "Every law since 2001 with the day it came, the day it was repealed, and how long each of its sections was after each change", law_stack, (), ("law_sheet", "law_sheet_section")),
    Route("/v1/documents/{id}/later-law", "A later law with the same name that is made and not in force, or null (issue #202)", later_law, (), ("document",)),
    Route("/v1/eu-changes", "EU acts of the last three years on their way to Norway: marked as relevant for the EEA and not named by a Norwegian document yet, with the laws and regulations they touch", eu_changes, (),
          ("eu_change", "eu_title_no")),
    Route("/v1/pending-bills", "The bills Stortinget has not finished, with their documents and dates, and those it has passed that no announced act names yet, with what may concern kommuner", pending_bills, (),
          PENDING_BILL_TABLES),
    Route("/v1/documents/{id}/who-can-change", "Which body can change a law or a regulation, with the sentences of its legal basis that say so, found by a program and unreviewed (issue #593)",
          who_can_change, (), WHO_CAN_CHANGE_TABLES),
    Route("/v1/documents/{id}/origin", "Where a law came from: the proposal, the recommendation and Stortinget's law decision, for laws announced from 2001 on (value case 4)", document_origin, (), ("act_origin", "document")),
    Route("/v1/sections/{id}/eu-acts", "The EU acts linked from inside a section, one row per act", section_eu_acts, (), ("eu_act_mention",)),
    Route("/v1/sections/{id}/refers-to", "What a section refers to", section_refers_to,
          (Param("type", "one of " + ", ".join(REFERENCE_TYPES)), *PAGING), ("reference",)),
    Route("/v1/documents/{id}/eu-acts", "The EU acts a document links, one row per act (value cases 3 and 10)", document_eu_acts,
          (RELATION, *PAGING), ("eu_act_document",)),
    Route("/v1/documents/{id}/eu-act-mentions", "Each link to an EU act in a document, in the order of the file", document_eu_mentions,
          (RELATION, Param("act", "the act as written in the link"), *PAGING), ("eu_act_mention",)),
    Route("/v1/eu-acts", "Every EU act some document links", eu_acts, PAGING, ("eu_act_document",)),
    Route("/v1/eu-acts/{act}", "The documents that link one EU act", eu_act, (RELATION, *PAGING), ("eu_act_document",)),
    Route("/v1/lookup", "Sections of a document by number; may be more than one", lookup,
          (Param("document", "document id", True), Param("number", "section number as in the field number", True)), ("section",)),
    Route("/v1/cite", "A citation such as \"matloven § 7\" read as the sections and chapters it names; none when it is not read as one (issues #223, #323)", cite,
          (Param("q", "a document's name or id, and the sign § with a section number or \"kapittel\" with a chapter number", True),), ("document", "section", "chapter", "in_force_decree")),
    Route("/v1/search", "Word search in section text, in document titles, or in the texts outside the sections, such as annexes (value case 12, first step; issue #619)", search,
          (Param("q", "words to find", True), Param("in", "section (default), document or outside_text"), Param("limit", f"1 to {MAX_LIMIT}")), ("section", "document", "outside_text", "in_force_decree")),
)


def openapi() -> dict[str, Any]:
    paths: dict[str, Any] = {}
    for route in ROUTES:
        parameters = [{"name": name, "in": "path", "required": True, "schema": {"type": "string"}} for name in re.findall(r"\{(\w+)\}", route.path)]
        parameters += [{"name": p.name, "in": "query", "required": p.required, "description": p.description, "schema": {"type": "string"}}
                       for p in route.params]
        paths[route.path] = {"get": {"summary": route.summary, "parameters": parameters,
                                     "responses": {"200": {"description": "The envelope", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Envelope"}}}},
                                                   "400": {"description": "The request is wrong; error.message says how"},
                                                   "404": {"description": "No such record in this build"}}}}
    envelope = {"type": "object", "required": ["data", "build", "provenance", "statements", "caveats"], "properties": {
        "data": {}, "page": {"type": "object"},
        "build": {"type": "object", "properties": {"id": {"type": "string"}, "law_data_as_of": {"type": "object"}}},
        "provenance": {"type": "array", "items": {"type": "object", "properties": {
            "input": {"type": "string"}, "sha256": {"type": "string"}, "source": {"type": "string"}, "licence": {"type": "string"}, "licence_verified": {"type": "boolean"}, "reuse_basis": {"type": "string", "nullable": True}, "reuse_note": {"type": "string", "nullable": True},
            "attribution": {"type": "string"}, "as_of": {"type": "string"}, "retrieved_at": {"type": "string"}}}},
        "statements": {"type": "object", "properties": {"link_class": {"type": "string"}, "review_status": {"type": "string"}}},
        "caveats": {"type": "array", "items": {"type": "string"}},
        "caveats_nb": {"type": "array", "items": {"type": "string"}, "description": "the same sentences in Norwegian, in the same order"},
        "caveats_nb_short": {"type": "array", "items": {"type": "string"}, "description": "the point of each in one Norwegian sentence of at most 20 words, in the same order"}}}
    return {"openapi": "3.0.3", "info": {"title": "Open Governance Lab read API", "version": VERSION,
                                         "description": "Read-only. Every answer names its build and its sources."},
            "paths": paths, "components": {"schemas": {"Envelope": envelope}}}


class Api:
    """WSGI application over one database file.

    It can be called from many threads and run in many processes. Each thread opens its own read-only connection
    to the file the first time it answers; a connection is never used by two threads.
    """

    def __init__(self, database: Path) -> None:
        self.database = Path(database)
        self._local = threading.local()
        self.manifest = manifest_of(self.db)
        self.inputs = {i["name"]: i for i in self.manifest["inputs"]}
        self.sources = {t["table"]: t["sources"] for t in self.manifest["tables"]}
        self.routes = [(route.pattern, route) for route in ROUTES]

    @property
    def db(self) -> sqlite3.Connection:
        connection = getattr(self._local, "connection", None)
        if connection is None:
            connection = self._local.connection = open_readonly(self.database)
        return connection

    def envelope(self, answer: Answer) -> dict[str, Any]:
        names = sorted({name for table in answer.tables for name in self.sources.get(table, ())})
        body: dict[str, Any] = {
            "data": answer.data,
            "build": {"id": self.manifest["build_id"], "law_data_as_of": (self.manifest["notes"].get("law_graph") or {}).get("pack_dates")},
            "provenance": [{"input": n, **{k: self.inputs[n].get(k) for k in ("source", "licence", "licence_verified", "reuse_basis", "reuse_note", "attribution", "as_of",
                                                                             "retrieved_at", "sha256")}} for n in names],
            "statements": dict(answer.statements) if answer.statements else {"link_class": None, "review_status": None},
            "caveats": list(answer.caveats),
            "caveats_nb": [(answer.norwegian or {}).get(c) or NORWEGIAN.get(c) or c for c in answer.caveats],
            "caveats_nb_short": [(answer.norwegian_short or {}).get(c) or NORWEGIAN_SHORT.get(c) or c for c in answer.caveats],
        }
        if answer.page is not None:
            body["page"] = dict(answer.page)
        return body

    def answer(self, method: str, path: str, query_string: str) -> tuple[int, dict[str, Any]]:
        if method not in ("GET", "HEAD"):
            return 405, {"error": {"status": 405, "message": "this API only answers GET"}}
        if path.rstrip("/") == "/v1/openapi.json":
            return 200, openapi()
        try:
            for pattern, route in self.routes:
                found = pattern.match(path)
                if found:
                    args = {k: unquote(v) for k, v in found.groupdict().items()}
                    return 200, self.envelope(route.handler(Request(self.db, args, parse_qs(query_string, keep_blank_values=True), route)))
            raise ApiError(404, f"no route {path!r}; see /v1/openapi.json")
        except ApiError as error:
            return error.status, {"error": {"status": error.status, "message": error.message}, "build": {"id": self.manifest["build_id"]}}
        except Exception:  # a fault of ours: say so in one sentence, guess nothing, and leave the trace for the operator
            traceback.print_exc(file=sys.stderr)
            return 500, {"error": {"status": 500, "message": "the server failed to answer this request; no answer is given"},
                         "build": {"id": self.manifest["build_id"]}}

    def __call__(self, environ: Mapping[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        status, body = self.answer(environ.get("REQUEST_METHOD", "GET"), environ.get("PATH_INFO", "/"), environ.get("QUERY_STRING", ""))
        payload = json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")
        etag = '"' + hashlib.sha256(payload).hexdigest()[:32] + '"'
        reasons = {200: "OK", 304: "Not Modified", 400: "Bad Request", 404: "Not Found", 405: "Method Not Allowed", 500: "Internal Server Error"}
        headers = [("Content-Type", "application/json; charset=utf-8"), ("ETag", etag), ("X-Build-Id", self.manifest["build_id"]),
                   ("Access-Control-Allow-Origin", "*"),
                   # The answer cannot change while this build is served, so a cache in front may keep it.
                   ("Cache-Control", "public, max-age=300" if status == 200 else "no-store")]
        if status == 200 and environ.get("HTTP_IF_NONE_MATCH") == etag:
            start_response("304 Not Modified", headers)
            return [b""]
        headers.append(("Content-Length", str(len(payload))))
        start_response(f"{status} {reasons.get(status, 'Error')}", headers)
        return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else payload]
