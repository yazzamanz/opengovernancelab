"""A build written out as plain files that any static host can serve (ADR 0003).

Cloudflare Pages, Netlify and the like serve files and run no program of ours. So the same build that the
API answers from is also written as a folder of JSON files, shaped by what the portal page asks for:

    data/build.json            the build, its sources and licences, and the caveats every view shows
    data/documents.json        every law and regulation: id, kind, titles, counts
    data/country.json         the whole country: rules on kommuner by ministry, the economy of all of them, and an AI summary
    data/ministries.json       each ministry Lovdata's headers name, with counts, and the duty candidates by document
    data/ministry/*.json       one file per ministry: budget, staff, whom the services are for, Riksrevisjonen's findings, and an AI summary
    data/doc/<id>.json         one document whole: its sections with text, the headings, what refers to it,
                               what it refers to, the EU acts it links, where it and the acts it names came from,
                               and a directorate's own comments to its sections, in the directorate's words
    data/outside_text/<id>.json  the words that stand outside the sections of one document, such as its annexes; only for documents that have some (issue #515)
    data/section_history.json  every earlier wording kept, and a checksum of each document: what the next build reads (issue #466)
    data/earlier_law/<document>.json  what the sections of some laws said before that, from Lexifina's history of Norsk Lovtidend, when the export is given it
    data/section_versions.json  which sections changed in our copy, day by day; data/section_versions/<document>.json has their earlier wordings
    data/eu_acts.json          every EU act linked, with the documents that link it
    data/coming_changes.json  the laws and regulations that are about to change, by document, act and day, and what a language model has written about some of them
    data/coming_words.json     the new words of each coming change, by the change's id
    data/changed_sections.json  the sections of laws and central regulations whose note names the act that changed the document last, with what rests on each
    data/service_area_forecasts.json  SSB's projection of each line's age group per kommune, with the cost carried forward
    data/section_services.json  for each section the services it is about, by itself or by its chapter or document (unreviewed), with SSB's spending and users
    data/farekart.json         the schools and nursing homes in flood, landslide and storm surge zones, counted for each kommune, when the export is given the hazard map;
                               data/farekart/<code>.json has the map of one kommune
    data/kommunegrenser.json   the outline of each kommune from Kartverket, when the export is given it
    data/service_production.json  what each service costs the kommuner to run, apart from payouts, against how much it delivers
    data/service_production/<fylke>.json  the same for each kommune whose number starts with these two digits, by its number
    data/kommuner.json         every kommune beside the others: residents today and in 2040, and what each line of cost came to
    data/kommune/<code>.json   one kommune as a whole: SSB's key figures of its economy, its residents today and projected, and what other publishers say it should see coming
    data/service_appeals.json  where to complain about a decision on each service, the time limit and who decides (read by a language model, unreviewed)
    data/build_basis.json      what the build has and misses for building each service, and known systems (an unreviewed AI draft)
    data/build_basis/{service}.json and .md   everything for building one service, and the same as a Markdown brief
    data/service_types.json    one draft list of the services of kommuner, each with its legal basis and the sources it comes from (unreviewed)
    data/explore.json          the slice Utforsk reads its latest changes and services' sections from: service types, their sections and laws, regulations, references, latest changes
    data/simplification.json   where the law could be simpler: signs a program found, and an AI model's proposals, unreviewed
    data/lab_cases.json        the cases in Lovlab: one goal, the sections that decide it and an AI model's proposal, unreviewed
    data/scenario_laws.json    the choices in the simulator with the sections each touches, an AI model's ties, for the scenarios in Lovlab
    data/budget_ties.json      which posts of the state budget pay for what a law or a section is about, an AI model's pairs, for the money in Lovlab
    data/pyramid.json          every law and regulation with what stands under it, by layer and ministry, for the pyramid in Utforsk
    data/pyramid_picture.json  the part of it the small pyramid on the front page draws
    data/state_budget.json     the state budget by chapter and post, spending and income, this year and the next; only when the build has it
    data/reference_series.json  oil and gas, electricity, fish and minerals, year by year, with the publishers' own forecasts; only when the build has them
    data/service_use.json      the users of eleven public services by age, what one costs, and the hours worked since 1970; only when the build has them
    data/quality_of_life.json  how people say they are doing: SSB's figure for every measure, group and year, with the number who answered; only when the build has them
    data/simulator.json        what SIM Norge starts from: figures with their sources, and every assumption an AI wrote; only when the build has it
    data/simulator_map.json    the challenges and the happenings in SIM Norge on the map, an AI model's, with the sources of what is known; only when the build has them
    data/catalogue_services.json  the services registered in Felles datakatalog
    data/kommune_local/<code>.json  one kommune's forms by service, as Regel-IDE found them, its regulations as Norsk Lovtidend announced them, and the pages where a model found a service
    data/service_pages/<slug>.json  the pages on the kommuner's own websites a model found one service on; only for those that have any
    data/section_local/<year>.json  for each section of the documents of a year: how many local regulations are made under it, and the newest
    data/regelide_services.json   Regel-IDE's open service catalogue, each service with the sections it names (a machine proposal)
    data/decision_sheets.json  decision sheets a language model wrote, whole and unreviewed; only when the build was given drafts (issue #464)
    data/meeting_steps.json    what a member of a kommunestyre can do before, in and after the meeting, by a language model (unreviewed)
    data/role_briefs.json        what is going on for each role and what it has to decide, by a language model (unreviewed)
    data/topics.json            the topics a member of a kommunestyre can choose, with SSB's figures for the country and per group of size, and what a language model asks and proposes (unreviewed)
    data/topics/<id>.json       one topic, kommune by kommune; data/kommune_topics/<code>.json is one kommune, topic by topic
    data/service_ideas.json      ways to give a service to more people, by a language model (unreviewed)
    data/building_checklists.json  DiBK's checklists for building permits, with the places in the law each point names (read by a language model, unreviewed)
    data/state_services.json   the state's services beside those in service_types.json, by body, each with the sections found for it; only when the build has them
    data/section_state/<year>.json  for each section of the documents of a year: which of those services rest on it
    data/form_previews.json    forms in Altinn with a preview, and the service and the register's form each is; data/form_preview/<app>.json is one as pages with fields
    data/life_events.json      life events with their services, SSB's count, proposals and prototypes, and the sections, forms, solutions, demos and possible faults each reaches (unreviewed)
    data/service_prototypes.json  demos of services built by a language model; each is a folder under demo/, copied from the site's own files
    data/rule_faults.json      possible faults in laws, regulations, circulars and registers, each with its proof and a proposed correction (unreviewed)
    data/rule_faults/<body>.json  the same rows, by the first body that can see to a correction; data/rule_faults/index.json names the parts (issue #1332)
    data/outdated_references/<kind>[-<n>].json  the rows of data/outdated_references.json, those in lover and those in forskrifter, in parts with an index.json (issue #1332)
    data/changed_sections/, data/service_types/, data/more_duties/  the rows of the whole files of those names in the same way: by lover and forskrifter, by level, and by lover and forskrifter (issue #1332)
    data/state_demands.json    what acts of the last years added to or took from what a kommune must do, what the state said about the money, and the ministry's table of changes in the general grant (unreviewed)
    data/change_alternatives.json  what a language model says for and against each kind of alternative to a change in the law (unreviewed)
    data/section_alternatives.json  by section: what a language model says an alternative could be there, with what speaks for and against it (unreviewed)
    data/background_texts.json  what a language model says for and against each thing Stortinget can do about a section, and questions to the minister (unreviewed)
    data/hazard_texts.json     what a language model says for and against each thing a kommune can do about a building in a hazard zone (unreviewed)
    data/notice_texts.json     what a language model says for and against each way to warn clients of a change, and questions to the agency (unreviewed)
    data/area_texts.json       what a language model says for and against each way a business and a citizen can go (unreviewed)
    data/ministry_texts.json   what a language model says for and against each way to follow up a finding, and to ask less of kommuner (unreviewed)
    data/accuracy.json          how often the graph is right, counted on a drawn sample, with every row the figures are counted from
    data/kostra_functions.json  SSB's whole-country spending per KOSTRA function, each with the draft service types that name it; SSB's groups apart
    data/kostra_functions/<code>.json  what the spending on one of them is made of, what SSB counts inside it, and what it contains in the words of the ministry's guide
    data/link_status/<n>.json  what each outside link answered when it was last asked, with the day and where the portal carries it
    data/link_status.json      the parts of that list, each with its number of links, size and checksum (issue #1056)
    data/links_noted.json      those of them the portal says something of, dead or without a clear answer; the page reads this one
    data/section_kostra_indicators.json  figures from SSB's KOSTRA beside the section each bears on (unreviewed ties), whole and per kommune
    data/kommune_spending.json  what each kommune spent on each KOSTRA function a service names (SSB), and its residents; administration stands beside them
    data/service_areas.json    service areas linked to sections (unreviewed), with users and cost per area and per kommune
    data/hearings.json         the hearings of Stortinget's committees and the ministries' newest consultations
    data/past_year_changes.json  what changed in the last twelve months, rule by rule, and where each change came from
    data/twin_time.json       the changes and the state budgets since 2014, for the time line of the Twin
    data/law_stack.json       every law since 2001, when it came and went, and how long its sections were after each change
    data/eu_changes.json       EU acts on their way to Norway, with the Norwegian laws and regulations they touch (unreviewed ties)
    data/pending_bills.json    the bills Stortinget has not finished, and those it has passed that no announced act names yet
    data/law_decisions.json    the law decisions of the sessions read from Stortinget, each with its acts, cases, events and votes
    data/outside_links/<n>.json  every outside address in the files but those the project made at Lovdata, with where it stands: what the link check asks for
    data/lovdata_addresses.json  what the addresses at Lovdata in that list were held against, without asking lovdata.no, and those that do not fit (issue #505)
    data/outside_links.json    the parts of that list, each with its number of links, size and checksum (issue #1049)
    data/search/index.json     which file holds the words that begin with a given two or three letters
    data/search/w-*.json       word -> the sections it stands in
    data/search/s-*.json       the sections by number: id, document, number, title
    data/search/outside.json, o-*.json, t-*.json  the same for the texts outside the sections, by the first letter (issue #619); none that is held back
    les/                       the main content as ordinary pages, for a reader that runs no script (plainpages.py)
    robots.txt, sitemap.xml    where those pages are; the map needs ``site_url``
    tvilling/                  the new surfaces (issue #1153): a page and the files it asks for, made by ``tvilling`` from the files above
    velkommen/index.html       the countdown and the code before the portal opens, when ``site/velkommen/settings.json`` has them on; else it only leads on (testgate.py)
    404.html                   what a host shows for an address the folder does not have (issue #761)
    _redirects                 the earlier address forwards to the portal's own; only when ``site_url`` is that one

Nothing in the files is computed differently from the API: each is read from the build's database file, and
the folder carries the build's id. The folder is made anew for each build; nothing in it is changed by hand.

Limits the hosts set, and how the folder keeps them: Netlify, where the portal is, takes about 54,000 files in one
folder and names no limit for the whole site; Cloudflare Pages takes 20,000 files on its free plan and 100,000 on a
paid one, of at most 25 MB each. The export stops with an error if a file would be larger than ``MAX_FILE_BYTES`` or the folder
would hold more than ``MAX_FILES`` files.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import shutil
import sqlite3
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import (  # one to a line, in alphabetical order (issue #620)
    address,
    api,
    buildbasis,
    consequence,
    earlierlaw,
    english,
    ministry,
    outsidelinks,
    plainpages,
    privacy,
    pyramid,
    qualityoflife,
    referenceseries,
    sectionhistory,
    serviceuse,
    simulator,
    splits,
    statebudget,
    testgate,
    tvilling,
)
from .store import manifest_of, open_readonly

MAX_FILE_BYTES = 15 * 1024 * 1024  # for every file of the folder; the largest today is about 3 MB
# Said in data/lovdata_addresses.json (issue #505, AGENTS.md rules 2 and 5).
LOVDATA_ADDRESSES_ARE = ("Ingen adresse hos lovdata.no er spurt. Adressene er bare holdt mot det vi har: om de har en form Lovdata bruker, og om loven eller "
                         "forskriften de nevner, er i dataene våre. Dataene har loven som gjelder, fra Lovdatas pakker. En adresse som nevner et dokument "
                         "vi ikke har, er ikke dermed feil, og dokumentet er ikke dermed opphevet. Paragrafenes egne adresser, som prosjektet lager, er ikke med.")
MAX_FILES = 30_000  # about 17,800 on 26 Dec 2026, and some 360 more for each kind of file per kommune; past 20,000 Cloudflare Pages' free plan is no longer a way out
SECTIONS_PER_FILE = 2_000
SPLIT_WORD_FILE_AT = 1_500_000  # bytes; a two-letter file larger than this is split by the third letter
WORD = re.compile(r"\w+", re.UNICODE)
# A word that stands in more sections than this is not in the index: it tells almost nothing apart and its list
# would be most of the index. The page says so when such a word is searched for.
TOO_COMMON = 12_000

# What a page may load and where it may send (Content-Security-Policy). The pages are single files with their scripts and styles inside, so those must be
# allowed; what is refused is a script from another site and a request to one. RUM is where Netlify's own speed measurement, which the owner has on, sends.
RUM = "https://ingesteer.services-prod.nsvcs.net"
POLICY = "; ".join((
    "default-src 'self'", "script-src 'self' 'unsafe-inline'", "style-src 'self' 'unsafe-inline'", "img-src 'self' data: blob:", "font-src 'self' data:",
    f"connect-src 'self' {RUM}", "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'self'"))
HEADERS = f"""/*
  Content-Security-Policy: {POLICY}
  Permissions-Policy: camera=(), microphone=(), geolocation=(self), payment=()
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  X-Frame-Options: SAMEORIGIN
/data/*
  Cache-Control: public, max-age=300
  Access-Control-Allow-Origin: *
/parts/*
  Cache-Control: public, max-age=31536000, immutable
/tvilling/parts/*
  Cache-Control: public, max-age=31536000, immutable
/feed/*
  Content-Type: application/atom+xml; charset=utf-8
  Cache-Control: public, max-age=300
  Access-Control-Allow-Origin: *
"""


class ExportError(RuntimeError):
    """The folder would not fit a static host, or the build is not one to publish."""


def _by_section(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        out.setdefault(row["section_id"], []).append(row)
    return out


_PASSAGE = ("place", "heading", "passage")
_OF_THE_ROW = ("id", "section_id", "document_id")


_OF_THE_CIRCULAR = ("circular_title", "circular_number", "circular_kind", "issuer", "edition", "edition_is", "saved_on", "publisher_url", "held_against", "generated_by", "checked_by", "review_status")


def _circulars_once(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Requirements of circulars by section, with what is the same for every row of a circular said once in ``circulars``."""
    circulars = {row["circular_id"]: {k: row[k] for k in _OF_THE_CIRCULAR} for row in rows}
    return {"circulars": circulars, "sections": _by_section([{k: v for k, v in row.items() if k not in _OF_THE_CIRCULAR} for row in rows])}


def _remarks_once(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Preparatory works of one document with each act and each paragraph once: ``sections`` has [row id, act, paragraph] by section."""
    acts: dict[str, int] = {}
    passages: dict[str, int] = {}
    sections: dict[str, list[list[Any]]] = {}
    for row in rows:
        said = json.dumps({k: row[k] for k in _PASSAGE}, ensure_ascii=False)
        act = json.dumps({k: v for k, v in row.items() if k not in _PASSAGE and k not in _OF_THE_ROW}, ensure_ascii=False)
        sections.setdefault(row["section_id"], []).append([row["id"], acts.setdefault(act, len(acts)), passages.setdefault(said, len(passages))])
    return {"acts": [json.loads(a) for a in acts], "passages": [json.loads(p) for p in passages], "sections": sections}


_OF_THE_REMARK = ("page", "place", "heading", "under", "remark", "paragraphs_left_out")
_OF_THE_TIE = ("law_named", "number_in_the_bill", "section_changed_since")


def _bill_remarks_once(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The ministry's remarks of one document with each bill and each remark once: ``sections`` has [row id, bill, remark, and the tie's own fields] by section."""
    bills: dict[str, int] = {}
    remarks: dict[str, int] = {}
    sections: dict[str, list[list[Any]]] = {}
    for row in rows:
        said = json.dumps({k: row[k] for k in ("url", *_OF_THE_REMARK)}, ensure_ascii=False)
        bill = json.dumps({k: v for k, v in row.items() if k not in _OF_THE_REMARK + _OF_THE_TIE + _OF_THE_ROW}, ensure_ascii=False)
        sections.setdefault(row["section_id"], []).append([row["id"], bills.setdefault(bill, len(bills)), remarks.setdefault(said, len(remarks)), *(row[k] for k in _OF_THE_TIE)])
    return {"bills": [json.loads(b) for b in bills], "remarks": [{k: v for k, v in json.loads(r).items() if k != "url"} for r in remarks], "sections": sections}


def _law_power_once(answer: dict[str, Any], law_power: list[dict[str, Any]]) -> dict[str, Any]:
    """Who can change a document, without the words that are the same for every law: those stand once, in ``build.json``."""
    return {k: v for k, v in answer.items() if k != "basis"} if law_power and answer["basis"] == law_power else answer


def file_name(document_id: str) -> str:
    """``law:2005-06-17-64`` -> ``law-2005-06-17-64``. Document ids hold only letters, digits, ``:`` and ``-``."""
    name = document_id.replace(":", "-")
    if not re.fullmatch(r"[A-Za-z0-9-]+", name):
        raise ExportError(f"document id {document_id!r} cannot be a file name")
    return name


def word_key(word: str, length: int) -> str:
    key = word[:length]
    return key if re.fullmatch(r"[a-z0-9æøå]+", key) else "_"


def packed(found: list[int]) -> list[int]:
    """Each number as the step from the one before; the list is in rising order."""
    return [n - (found[i - 1] if i else 0) for i, n in enumerate(found)]


class _Writer:
    def __init__(self, root: Path) -> None:
        self.root, self.files, self.bytes = root, 0, 0

    def write(self, relative: str, value: Any) -> int:
        return self.write_text(relative, json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")))

    def write_text(self, relative: str, text: str) -> int:
        data = text.encode("utf-8")
        if len(data) > MAX_FILE_BYTES:
            raise ExportError(f"{relative} would be {len(data)} bytes; the limit is {MAX_FILE_BYTES}")
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        self.files += 1
        self.bytes += len(data)
        if self.files > MAX_FILES:
            raise ExportError(f"the folder would hold more than {MAX_FILES} files")
        return len(data)


def _in_parts(writer: _Writer, whole: str, rows: Any, sources: list[dict[str, Any]]) -> None:
    """The rows of a large file once more, in smaller parts with an index beside them (issue #1332). The whole file is written as before."""
    index, texts = splits.in_parts(whole, rows, sources)
    for name, text in texts.items():
        writer.write_text(name, text)
    writer.write(splits.SPLIT[whole].folder + splits.INDEX, index)


def _marks(row: Any) -> list[Any]:
    """The last places of a reference row in a document's file: the own section number of a marked link (issue #313), and
    where a link outside the sections stands (issue #312). Most rows have neither, and end before them."""
    if row["place"] is not None:
        return [row["own_section_number"], row["place"]]
    return [row["own_section_number"]] if row["own_section_number"] is not None else []


def _rows(db: sqlite3.Connection, sql: str, args: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    return db.execute(sql, args).fetchall()


def _outside_index(writer: _Writer, db: sqlite3.Connection, position: Mapping[str, int]) -> None:
    """The texts outside the sections and the words in them, by themselves (issue #619): the index for the sections is then no slower to fetch.

    It is small enough for one file per first letter, and no word is left out. A text that is held back is not here at all, not even by its heading.
    """
    texts: list[list[Any]] = []
    found: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for number, row in enumerate(db.execute('SELECT id, document_id, title, part, headings_above, text FROM "outside_text" WHERE withheld IS NULL ORDER BY document_id, ordinal')):
        texts.append([row["id"], position[row["document_id"]], row["title"], row["part"], json.loads(row["headings_above"])])
        for word in {w.lower() for w in WORD.findall(f"{row['title'] or ''} {row['text'] or ''}")}:
            found[word_key(word, 1)][word].append(number)
    for start in range(0, len(texts), SECTIONS_PER_FILE):
        writer.write(f"data/search/t-{start // SECTIONS_PER_FILE}.json", texts[start:start + SECTIONS_PER_FILE])
    for key, words in sorted(found.items()):
        writer.write(f"data/search/o-{key}.json", {word: packed(numbers) for word, numbers in words.items()})
    writer.write("data/search/outside.json", {"files": {key: f"o-{key}.json" for key in sorted(found)}, "texts": len(texts), "texts_per_file": SECTIONS_PER_FILE})


def _hazard_files(packed: Path, writer: Any) -> None:
    """``hazard_map.jsonl.gz`` from the connector ``hazard_map``, one file for the country and one for each kommune. The last line is the connector's own notes for its next run."""
    lines = [json.loads(line) for line in gzip.decompress(packed.read_bytes()).decode("utf-8").splitlines()]
    country, kommuner = lines[0], lines[1:-1]
    if [k["code"] for k in country["kommuner"]] != [k["code"] for k in kommuner] or not all(re.fullmatch(r"\d{4}", k["code"]) for k in kommuner):
        raise ExportError(f"{packed.name} does not have one line for each kommune it names")
    writer.write("data/farekart.json", country)
    for k in kommuner:
        writer.write(f"data/farekart/{k['code']}.json", {**k, **{name: country[name] for name in ("read_on", "sources", "near_metres")}})


def export(database: Path, out: Path, site: Path | None = None, site_url: str | None = None, section_history: Path | None = None, kommune_borders: Path | None = None, hazard_map: Path | None = None, earlier_law_versions: Path | None = None, tvilling_pack: Path | None = None) -> dict[str, Any]:
    """Write the folder for one build. ``site`` is the portal's own files, copied to the top of the folder.

    ``kommune_borders`` is ``kommunegrenser.json`` from the connector ``kartverket``, copied as it is. It is no part of the build:
    it is a map the page finds a kommune with, and holds its own source and licence.

    ``site_url`` is the address the folder will be served at. With it the feeds of last changes are written
    (``feed/``); a feed needs whole addresses, so without it there is none.

    ``section_history`` is the file ``sectionhistory.advance`` made: the earlier wordings of sections. It is no part of the
    build, whose id rests on tonight's sources alone; it is carried from the site that is live.
    """
    db = open_readonly(database)
    manifest = manifest_of(db)
    if not manifest["passed"]:
        raise ExportError(f"build {manifest['build_id']} did not pass its checks")
    if out.exists() and any(out.iterdir()):
        raise ExportError(f"{out} is not empty; a build is exported into a new folder")
    out.mkdir(parents=True, exist_ok=True)
    writer = _Writer(out)
    inputs = {i["name"]: i for i in manifest["inputs"]}
    sources = {t["table"]: t["sources"] for t in manifest["tables"]}

    def provenance(*tables: str) -> list[dict[str, Any]]:
        names = sorted({name for table in tables for name in sources.get(table, ())})
        return [{"input": n, **{k: inputs[n].get(k) for k in ("source", "licence", "licence_verified", "reuse_basis", "reuse_note", "attribution", "as_of", "retrieved_at", "sha256")}}
                for n in names]

    # --- documents -----------------------------------------------------------------------------------------
    documents = _rows(db, 'SELECT * FROM "document" ORDER BY id')
    titles = {d["id"]: (d["title"], d["short_title"]) for d in documents}
    decrees = api.decrees_in_force(db)  # what Lovtidend's decrees say of a law the field does not call wholly in force (issue #283)
    writer.write("data/documents.json", [[d["id"], d["kind"], d["lov_id"], d["title"], d["short_title"], d["sections"], d["referred_by"],
                                           d["referred_by_all"], d["referred_by_others"], d["in_force_state"], d["in_force_next"],
                                           api.brief_decree(decrees, d["id"]), json.loads(d["ministries"]) if d["ministries"] else None] for d in documents])
    # Each ministry with its counts, and the duty candidates by document; the reader joins the titles from documents.json.
    # What stands on a ministry's own page beside its laws is in a file for each (issue #634).
    pages = {m: page for m, page in api.ministry_pages(db).items() if any(page[part] is not None for part in (*api.MINISTRY_PARTS, "services"))}
    files = {m: "ministry/" + re.sub(r"[^a-z]+", "-", m.lower().translate(str.maketrans({"æ": "ae", "ø": "o", "å": "a"}))) + ".json" for m in pages}
    for m, page in pages.items():
        writer.write(f"data/{files[m]}", page)
    writer.write("data/ministries.json", {**api.ministries_of(db), "files": [{"ministry": m, "file": f} for m, f in files.items()]})   # not by name: the privacy check reads "helse" in a field as a trait
    writer.write("data/country.json", api.country_of(db))

    # --- sections by number, for search results --------------------------------------------------------------
    order: dict[str, int] = {}
    position = {d["id"]: n for n, d in enumerate(documents)}
    catalogue: list[list[Any]] = []
    postings: dict[str, list[int]] = defaultdict(list)
    for number, row in enumerate(db.execute('SELECT id, document_id, number, title, text FROM "section" ORDER BY id')):
        order[row["id"]] = number
        catalogue.append([row["id"], position[row["document_id"]], row["number"], row["title"]])
        for word in sorted({w.lower() for w in WORD.findall(f"{row['title'] or ''} {row['text'] or ''}")}):
            postings[word].append(number)
    # Every section id, one per line: what the next build is compared with before it replaces this one
    # (scripts/check_against_live.py).
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "data" / "section_ids.txt").write_text("".join(row[0] + "\n" for row in catalogue), "utf-8")
    for start in range(0, len(catalogue), SECTIONS_PER_FILE):
        writer.write(f"data/search/s-{start // SECTIONS_PER_FILE}.json", catalogue[start:start + SECTIONS_PER_FILE])

    # --- words -----------------------------------------------------------------------------------------------
    too_common = sorted(word for word, found in postings.items() if len(found) > TOO_COMMON)
    for word in too_common:
        del postings[word]

    by_two: dict[str, dict[str, list[int]]] = defaultdict(dict)
    for word, found in postings.items():
        by_two[word_key(word, 2)][word] = packed(found)
    word_files: dict[str, str] = {}
    for key, words in sorted(by_two.items()):
        size = sum(len(w) + 4 + 3 * len(p) for w, p in words.items())  # a rough size; the real one is checked on writing
        if size <= SPLIT_WORD_FILE_AT or key == "_":
            word_files[key] = f"w-{key}.json"
            writer.write(f"data/search/w-{key}.json", words)
            continue
        by_three: dict[str, dict[str, list[int]]] = defaultdict(dict)
        for word, found in words.items():
            third = word_key(word, 3)
            by_three[third if third != "_" and len(word) >= 3 else key + "_"][word] = found
        for third, part in sorted(by_three.items()):
            word_files[third] = f"w-{third}.json"
            writer.write(f"data/search/w-{third}.json", part)
        word_files[key] = None  # split: look under three letters
    writer.write("data/search/index.json", {"files": word_files, "sections": len(catalogue), "sections_per_file": SECTIONS_PER_FILE,
                                            "too_common": too_common, "too_common_above": TOO_COMMON, "words": len(postings)})

    _outside_index(writer, db, position)

    has_screening = bool(_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'document_indicator'"))
    has_origin = bool(_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'act_origin'"))
    has_markings = api.has_markings(db)
    has_power = api._has_table(db, "rule_power")
    law_power = api.law_power(db) if has_power else []
    marked_from = api.every_act_marked_from(db) if has_markings else None
    # Where an act came from, by act: a document's file carries those of the acts it names and its own.
    origins = {r["act_id"]: api._origin(dict(r)) for r in db.execute(api.origin_select(db))} if has_origin else {}
    has_cases = api._has_table(db, "storting_case")
    origin_tables = ("act_origin",) + (("storting_case_decision",) if has_cases else ())
    has_comments = api._has_table(db, "rundskriv_comment")
    legal_sources = {name: rows for name, table, rows in (("court_decisions", "court_decision_section", api.RULING_ROWS), ("preparatory_works", "preparatory_remark", api.REMARK_ROWS),
                                                           ("circular_requirements", "circular_requirement", api.REQUIREMENT_ROWS), ("bill_remarks", "bill_remark", api.BILL_ROWS))
                     if api._has_table(db, table)}
    rests = consequence.Parts(db) if api._has_table(db, "service_type") else None   # what rests on each section, for /v1/consequences
    # --- one file per document -------------------------------------------------------------------------------
    largest = ("", 0)
    for document in documents:
        key = document["id"]
        chapters = _rows(db, 'SELECT id, parent_chapter_id, number, title FROM "chapter" WHERE document_id = ? ORDER BY id', (key,))
        sections = _rows(db, 'SELECT id, ordinal, chapter_id, number, number_first, number_last, title, status, source_anchor, lovdata_url, lovdata_url_built_by, text, eu_markers_removed, only_eu_markers, later_acts, ledd, pictures, referred_by '
                             'FROM "section" WHERE document_id = ? ORDER BY ordinal', (key,))  # the order of the source
        incoming = _rows(db, 'SELECT r.id, r.type, r.from_document_id, r.from_section_id, s.number AS from_section_number, r.to_id, r.evidence, r.own_section_number, r.place '
                             'FROM "reference" AS r LEFT JOIN "section" AS s ON s.id = r.from_section_id WHERE r.to_document_id = ? ORDER BY r.id', (key,))
        outgoing = _rows(db, 'SELECT r.id, r.type, r.from_section_id, r.to_id, r.to_kind, r.to_document_id, s.number AS to_section_number, '
                             "r.citation, r.href, r.evidence, r.own_section_number, r.place FROM \"reference\" AS r LEFT JOIN \"section\" AS s ON s.id = r.to_id AND r.to_kind = 'section' "
                             'WHERE r.from_document_id = ? ORDER BY r.id', (key,))
        acts = _rows(db, 'SELECT act, mentions, carries_out, names FROM "eu_act_document" WHERE document_id = ? ORDER BY act', (key,))
        in_sections: dict[str, list[list[Any]]] = defaultdict(list)
        for row in db.execute('SELECT section_id, act, COUNT(*) AS mentions, SUM(relation = \'carries_out\') AS carries_out, '
                              'SUM(relation = \'names\') AS names FROM "eu_act_mention" WHERE document_id = ? AND section_id IS NOT NULL '
                              'GROUP BY section_id, act ORDER BY section_id, act', (key,)):
            in_sections[row["section_id"]].append([row["act"], row["mentions"], row["carries_out"], row["names"]])
        # A section's history: the acts its note names, newest first. The note's own words are long and the same for every
        # act it names, so each note is written once per section and the rows point at it by place.
        # With the acts' own markings in the build, each section's rows are those of the API: the note's acts, and the acts that mark the
        # section while the note leaves them out (issue #206). A row of the second kind has no note, and its place is null.
        noted: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in db.execute('SELECT c.section_id, c.id, c.act_id, c.act_href, c.act_date, c.role, c.note, d.title AS act_title, d.short_title AS act_short_title '
                              'FROM "section_change" AS c LEFT JOIN "document" AS d ON d.id = c.act_id WHERE c.document_id = ? AND c.section_id IS NOT NULL '
                              "ORDER BY c.section_id, COALESCE(c.act_date, '') DESC, c.id", (key,)):
            entry = dict(row)
            noted[entry.pop("section_id")].append(entry)
        marks: dict[str, list[dict[str, Any]]] = defaultdict(list)
        if has_markings:
            for row in db.execute(api.MARKING_ROW + " WHERE m.document_id = ?" + api.MARKING_ORDER, (key,)):
                marks[row["section_id"]].append(dict(row))
        history: dict[str, dict[str, list[Any]]] = {}
        for section_id in sorted(set(noted) | set(marks)):
            rows = api.history_with_markings(section_id, noted[section_id], marks[section_id]) if has_markings else noted[section_id]
            of_section = history.setdefault(section_id, {"notes": [], "rows": []})
            for entry in rows:
                note = entry["note"]
                if note is not None and note not in of_section["notes"]:
                    of_section["notes"].append(note)
                of_section["rows"].append({**entry, "note": None if note is None else of_section["notes"].index(note)})
        indicators = [dict(r) for r in db.execute('SELECT i.*, s.number, s.title FROM "section_indicator" AS i JOIN "section" AS s ON s.id = i.section_id '
                                                  'WHERE i.document_id = ? ORDER BY s.ordinal', (key,))] if has_screening else None
        last_change = [dict(r) for r in _rows(db, 'SELECT document_id, ordinal, act_id, act_href, from_date, in_force, sections_naming_the_act '
                                                  'FROM "document_change" WHERE document_id = ? ORDER BY ordinal', (key,))]
        # A directorate's comments to the sections, whole and in its own words, in the order of the document (issue #243).
        comments: dict[str, list[dict[str, Any]]] = defaultdict(list)
        if has_comments:
            for row in db.execute('SELECT c.* FROM "rundskriv_comment" AS c JOIN "section" AS s ON s.id = c.section_id WHERE c.document_id = ? '
                                  'ORDER BY s.ordinal, c.issuer, c.rundskriv, c.id', (key,)):
                comments[row["section_id"]].append(api.comment_row(dict(row)))
        # Court decisions and preparatory works have a file of their own, which only a section's page fetches (issues #153 and #151).
        legal: dict[str, Any] = {}
        for name, query in legal_sources.items():
            of_document = "section_document_id" if name == "circular_requirements" else "document_id"
            if rows := [dict(row) for row in db.execute(query.format(of_document), (key,))]:
                if name == "circular_requirements":
                    rows = [api.requirement_row(r) for r in rows]
                    legal["circular_requirements_by_section"] = api.requirements_by_section(rows, sections)
                legal[name] = {"preparatory_works": _remarks_once, "circular_requirements": _circulars_once, "bill_remarks": _bill_remarks_once}.get(name, _by_section)(rows)
        # The ministry's remarks are whole pages of text, so they stand apart and the rest does not wait for them (issue #574).
        for folder, held in (("legal_sources", {k: v for k, v in legal.items() if k != "bill_remarks"}), ("bill_remarks", {k: v for k, v in legal.items() if k == "bill_remarks"})):
            if held:
                writer.write(f"data/{folder}/{file_name(key)}.json", {"build": manifest["build_id"], **held})
        # Text outside the sections: what there is stands in the document's file, the words in a file of their own. Annexes can be a
        # hundred times as long as the sections, and most pages that read the document's file do not show them.
        outside = [api._outside_text_row(dict(r)) for r in _rows(db, f'SELECT {api.OUTSIDE_TEXT_FIELDS} FROM "outside_text" WHERE document_id = ? ORDER BY ordinal', (key,))]
        if outside:
            writer.write(f"data/outside_text/{file_name(key)}.json", {"build": manifest["build_id"], "texts": {
                r["id"]: r["text"] for r in _rows(db, 'SELECT id, text FROM "outside_text" WHERE document_id = ? AND text IS NOT NULL', (key,))}})
        named_here = {key, *(r["act_id"] for r in last_change), *(r["act_id"] for of_section in history.values() for r in of_section["rows"])}
        size = writer.write(f"data/doc/{file_name(key)}.json", {
            "build": manifest["build_id"],  # every document file names its build, so one kept by a cache from an older build is seen
            "document": api.document_with_decrees(dict(document), decrees),
            "chapters": [list(c) for c in chapters],
            "sections": [api.marks_row(dict(s)) for s in sections],
            **({"outside_texts": outside} if outside else {}),  # annexes and other text outside the sections, without the words, in the order of the source
            "referred_by": [[r["type"], r["from_document_id"], r["from_section_id"], r["from_section_number"], r["to_id"], r["evidence"], *_marks(r)] for r in incoming],
            "refers_to": [[r["type"], r["from_section_id"], r["to_id"], r["to_kind"], r["to_document_id"], r["to_section_number"], r["citation"],
                           r["href"], r["evidence"], *_marks(r)] for r in outgoing],
            "eu_acts": [list(a) for a in acts],
            "section_eu_acts": in_sections,  # section id -> the EU acts linked from inside it
            "section_changes": history,       # section id -> {notes: the notes' words, rows: the acts named, newest first, each with the place of its note}
            **({"section_indicators": indicators} if has_screening else {}),  # the sections with a count, in the order of the source
            "last_change": last_change,
            **({"section_comments": comments} if has_comments else {}),  # section id -> the directorates' comments to it; only sections that have one
            **({"who_can_change": _law_power_once(api.who_can_change_of(db, dict(document)), law_power)} if has_power else {}),  # the body that can change it, with the law's sentence (issue #593)
            **({"affected": rests.of(key)} if rests else {}),  # section id -> the services, duties, regulations and forms that rest on it, and the document's id -> those that name it as a whole (ogl_publish.consequence)
            **({"legal_sources": sorted(legal)} if legal_sources else {}),  # what data/legal_sources has for this document
            **({"origins": {act: origins[act] for act in sorted(a for a in named_here if a in origins)}} if has_origin else {}),  # act id -> where it came from
        })
        if size > largest[1]:
            largest = (key, size)

    # --- EU acts ---------------------------------------------------------------------------------------------
    acts: dict[str, list[list[Any]]] = defaultdict(list)
    for row in db.execute('SELECT act, document_id, mentions, carries_out FROM "eu_act_document" ORDER BY act, document_id'):
        acts[row["act"]].append([position[row["document_id"]], row["mentions"], row["carries_out"]])
    writer.write("data/eu_acts.json", acts)

    # --- reporting forms and the legal basis each states (only when the build has them) ---------------------------
    repeal_tables, repeals_say = api.form_basis_says(db)
    has_forms = bool(_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'form'"))
    forms_on: dict[str, int] = {}
    if has_forms:
        writer.write("data/forms.json", [api.form_of(r) for r in db.execute('SELECT * FROM "form" ORDER BY id')])
        writer.write("data/form_links.json", api.with_repeals(db, db.execute(api.FORM_LINK_ROW + " ORDER BY l.id")))
        forms_on = {r[0]: r[1] for r in db.execute('SELECT to_document_id, COUNT(DISTINCT form_id) FROM "form_link" WHERE to_document_id IS NOT NULL GROUP BY to_document_id')}

    # --- law decisions from proposal to vote: each whole, newest first (only when the build has cases from Stortinget) ----
    if has_cases:
        keys = [r[0] for r in db.execute('SELECT DISTINCT law_decision_id FROM "storting_case_decision" ORDER BY law_decision_id DESC')]
        writer.write("data/law_decisions.json", {"sessions_read": api._sessions_read(db), "decisions": [api.law_decision_of(db, key) for key in keys]})

    has_pending = api._has_table(db, "pending_bill")
    if has_pending:
        writer.write("data/pending_bills.json", api.pending_bills_of(db))
    has_stack = api._has_table(db, "law_sheet")
    if has_stack:
        writer.write("data/law_stack.json", api.law_stack_of(db))
    has_past_year = api._has_table(db, "past_year_change")
    if has_past_year:
        writer.write("data/past_year_changes.json", api.past_year_of(db))
        writer.write("data/twin_time.json", api.twin_time_of(db))
    has_eu_changes = api._has_table(db, "eu_change")
    if has_eu_changes:
        writer.write("data/eu_changes.json", api.eu_changes_of(db))

    # --- hearings and consultations, whole (only when the build has them) ---
    has_hearings = api._has_table(db, "storting_hearing")
    if has_hearings:
        writer.write("data/hearings.json", api.hearings_of(db))

    # --- service areas with users and cost: the areas whole, and each line of cost kommune by kommune (only when the build has them) ---
    has_service_areas = api._has_table(db, "service_area_link")
    if has_service_areas:
        by_line: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in db.execute(f'SELECT {api.KOMMUNE_COST_FIELDS} FROM "service_area_cost_kommune" ORDER BY cost_id, region_code'):
            by_line[row["cost_id"]].append(dict(row))
        writer.write("data/service_areas.json", {"areas": api.service_areas_of(db), "kommuner": by_line})
        # SSB's projection of each line's age group per kommune, with the cost carried forward: line -> kommune -> rows of
        # [alternative, year, residents, net at unchanged cost per resident, change].
        forecasts: dict[str, dict[str, list[list[Any]]]] = defaultdict(dict)
        for (cost_id, code), rows in api.kommune_forecasts_of(db).items():
            forecasts[cost_id][code] = [[r["alternative"], r["year"], r["residents"], r["net_at_unchanged_cost_per_resident"], r["net_change"]] for r in rows]
        writer.write("data/service_area_forecasts.json", forecasts)
    # One small file per kommune, so that a kommune's page fetches its own and no other.
    has_side_by_side = has_service_areas and api._has_table(db, "kommune_population")
    if has_side_by_side:  # every kommune beside the others, in one file
        writer.write("data/kommuner.json", api.side_by_side_of(db))
    has_topics = api.has_topics(db)   # what a member of a kommunestyre can choose, with SSB's figures: the topics, each kommune by kommune, and each kommune topic by topic
    if has_topics:
        found = api.topics_of(db)
        writer.write("data/topics.json", found)
        for topic in found["topics"]:
            writer.write(f"data/topics/{topic['id']}.json", api.topic_kommuner_of(db, topic["id"]))
        for code, row in api.kommune_topics_of(db).items():
            writer.write(f"data/kommune_topics/{code}.json", row)
    kommuner = api.kommuner_of(db)
    for code, whole in kommuner.items():
        writer.write(f"data/kommune/{code}.json", whole)
    has_production = api._has_table(db, "service_production")
    if has_production:
        writer.write("data/service_production.json", api.service_production_of(db))
        of_fylke: dict[str, dict[str, Any]] = defaultdict(dict)   # one file per fylke: a file per kommune would take the folder over MAX_FILES
        for code, own in api.service_production_kommuner_of(db).items():
            of_fylke[code[:2]][code] = own
        for fylke, those in of_fylke.items():
            writer.write(f"data/service_production/{fylke}.json", those)

    # --- service types (the project's draft) and the catalogue's services (only when the build has them) -------------------
    has_services, spending = api._has_table(db, "service_type"), None
    if has_services:
        listed = api.service_types_of(db)
        writer.write("data/service_types.json", listed)
        _in_parts(writer, "data/service_types.json", listed, provenance(*api.service_type_tables(db)))
        # Each section's services: the services once, the ties once, and per section the places of its ties in that list.
        around = api.section_services_of(db)
        ties: dict[str, int] = {}
        places = {section: [ties.setdefault(json.dumps(t, sort_keys=True, ensure_ascii=False), len(ties)) for t in rows] for section, rows in sorted(around["sections"].items())}
        writer.write("data/section_services.json", {"through_chapters": around["through_chapters"], "services": around["services"], "ties": [json.loads(t) for t in ties], "sections": places})
        if spending := consequence.spending_of(db):
            writer.write("data/kommune_spending.json", spending)
        writer.write("data/catalogue_services.json", api.catalogue_services_of(db))
        # The slice Utforsk reads its latest changes from (issue #185): the same function the API's /v1/explore answers with.
        writer.write("data/explore.json", {"build": manifest["build_id"], **api.explore_graph(db)})

    if api._has_table(db, "simplification_finding"):  # where the law could be simpler
        writer.write("data/simplification.json", api.simplification_of(db))
    if api._has_table(db, "lab_case"):  # the cases in Lovlab
        writer.write("data/lab_cases.json", api.lab_cases_of(db))
    if api._has_table(db, "scenario_choice"):  # the scenarios in Lovlab
        writer.write("data/scenario_laws.json", api.scenario_laws_of(db))
    if api._has_table(db, "budget_tie"):  # the money in Lovlab: law and state budget, an AI model's pairs
        writer.write("data/budget_ties.json", api.budget_ties_of(db))
    # What the pyramid in Utforsk draws (issue #497): a file of its own, asked for only when a reader opens it.
    whole = pyramid.of(db, api.decrees_in_force(db))
    writer.write("data/pyramid.json", {"build": manifest["build_id"], **whole})
    # The small one on the front page (issue #1072): fetched on every first visit, so it holds only what that picture draws.
    writer.write("data/pyramid_picture.json", {"build": manifest["build_id"], **pyramid.picture(whole)})
    # The shared figures of the state budget: asked for by the budget view in Utforsk, Lovlab and the simulators.
    budget = statebudget.of(ministry.rows_of(db)(statebudget.TABLE))
    if budget:
        writer.write("data/state_budget.json", budget)
    simulated = simulator.of(ministry.rows_of(db), budget)
    if simulated:
        writer.write("data/simulator.json", simulated)
    on_map = simulator.map_of(ministry.rows_of(db))
    if on_map:
        writer.write("data/simulator_map.json", on_map)
    used = serviceuse.of(ministry.rows_of(db))
    if used:
        writer.write("data/service_use.json", used)
    reference = referenceseries.of(ministry.rows_of(db))
    if reference:
        writer.write("data/reference_series.json", reference)
    quality = api.quality_of_life_of(db)
    if quality:   # one shared table, for the pages that show it and for Borgerreisen (issue #1276)
        writer.write("data/quality_of_life.json", quality)

    # --- where to complain about a decision on each service (only when the build has the rules) ---
    has_appeals = api._has_table(db, "service_type_appeal")
    if has_appeals:
        writer.write("data/service_appeals.json", api.appeals_of(db))
    # --- what the build has for building each service, and the brief for a team or an AI agent (only when the build has them) ---
    has_build_basis = api._has_table(db, "service_build_basis")
    if has_build_basis:
        found = buildbasis.overview(db)
        writer.write("data/build_basis.json", found)
        for service in found["services"]:
            whole = buildbasis.whole(db, service["id"])
            writer.write(f"data/build_basis/{buildbasis.slug(service['id'])}.json", whole)
            writer.write_text(f"data/build_basis/{buildbasis.slug(service['id'])}.md", whole["brief"])
    # --- Regel-IDE's open service catalogue: a machine proposal, each service with the sections it names (only when the build has it) ---
    has_regelide = api._has_table(db, "regelide_service")
    if has_regelide:
        writer.write("data/regelide_services.json", api.regelide_services_of(db))
    # --- the kommuner's forms and local regulations: one file per kommune for the two ---
    has_regelide_kommune, has_local = api._has_table(db, "regelide_kommune_service"), api._has_table(db, "local_regulation")
    found_forms, local = api.service_forms_of(db) if has_regelide_kommune else {}, api.local_regulations_of(db) if has_local else {}
    has_kommune_pages = api._has_table(db, "service_type_kommune")
    of_service, shown = api.kommune_pages_of(db) if has_kommune_pages else ({}, {})
    for code in sorted({*found_forms, *local, *shown}):
        writer.write(f"data/kommune_local/{code}.json", {"service_forms": found_forms.get(code, []), "local_regulations": local.get(code, []), "service_pages": shown.get(code, [])})
    for service, kommune_pages in of_service.items():
        writer.write(f"data/service_pages/{service.removeprefix('service_type:')}.json", kommune_pages)
    if has_local:
        by_year: dict[str, dict[str, Any]] = defaultdict(dict)
        for section, own in api.section_local_regulations_of(db).items():
            by_year[section.split(":")[1][:4]][section] = own
        for year, sections in by_year.items():
            writer.write(f"data/section_local/{year}.json", sections)

    # --- SSB's spending per KOSTRA function, with the service types that name each (only when the build has it) ------------
    has_kostra = api._has_table(db, "kostra_function")
    if has_kostra:
        writer.write("data/kostra_functions.json", api.kostra_functions_of(db))
    has_parts = api._has_table(db, "kostra_function_part")
    if has_parts:   # what each function is made of, one file each
        for code, own in api.kostra_parts_all(db).items():
            writer.write(f"data/kostra_functions/{code}.json", own)

    # --- decision sheets a language model wrote, whole (only when the build was given drafts) --------------------------------
    has_sheets = api._has_table(db, "decision_sheet")
    if has_sheets:
        writer.write("data/decision_sheets.json", {"sheets": api.decision_sheets_of(db), "left_out": api.decision_sheets_left_out(db)})

    # --- what a language model says for and against each kind of alternative to a change in the law (only when the build was given it) ---
    has_meeting = api.has_meeting_steps(db)   # what can be done around a meeting, by a language model (issue #585)
    if has_meeting:
        writer.write("data/meeting_steps.json", api.meeting_steps_of(db))
    has_alternatives = api.has_change_alternatives(db)
    if has_alternatives:
        writer.write("data/change_alternatives.json", api.change_alternatives_of(db))
    has_section_ways = api.has_section_ways(db)   # the alternatives written for one section (issue #202)
    if has_section_ways:
        writer.write("data/section_alternatives.json", api.all_section_ways(db))
    has_background = api.has_background_texts(db)
    if has_background:
        writer.write("data/background_texts.json", api.background_texts_of(db))
    has_hazard_texts = api.has_hazard_texts(db)
    if has_hazard_texts:
        writer.write("data/hazard_texts.json", api.hazard_texts_of(db))
    has_notice = api.has_notice_texts(db)
    if has_notice:
        writer.write("data/notice_texts.json", api.notice_texts_of(db))
    has_area_texts = api.has_area_texts(db)
    if has_area_texts:
        writer.write("data/area_texts.json", api.area_texts_of(db))
    has_ministry_texts = api.has_ministry_texts(db)
    if has_ministry_texts:
        writer.write("data/ministry_texts.json", api.ministry_texts_of(db))

    # --- what is going on for each role, by a language model (only when the build was given it) ---
    has_role_briefs = api._has_table(db, "role_brief")
    if has_role_briefs:
        writer.write("data/role_briefs.json", api.role_briefs_of(db))

    # --- ideas for giving a service in another way, by a language model (only when the build was given them) ---
    has_ideas = api._has_table(db, "service_idea")
    if has_ideas:
        writer.write("data/service_ideas.json", api.service_ideas_of(db))

    # --- DiBK's checklists for building permits, and the demos of services (only when the build was given the drafts for them) ---
    has_checklists = api._has_table(db, "checklist_point")
    if has_checklists:
        writer.write("data/building_checklists.json", api.building_checklists_of(db))
    has_life_events = api._has_table(db, "life_event")
    if has_life_events:
        writer.write("data/life_events.json", api.life_events_of(db))
    has_demands = api._has_table(db, "state_demand")
    if has_demands:
        writer.write("data/state_demands.json", api.state_demands_of(db))
    has_prototypes = api._has_table(db, "service_prototype")
    if has_prototypes:
        prototypes = api.service_prototypes_of(db)
        writer.write("data/service_prototypes.json", prototypes)
        if site is not None and (without := [p["path"] for p in prototypes if not (site / p["path"] / "index.html").is_file()]):
            raise ExportError(f"the build names {len(without)} demo(s) the site's folder does not have: " + ", ".join(without))

    # --- the state's services beside those in service_types.json (only when the build has them) ---
    has_state_more = api._has_table(db, "state_service_more")
    if has_state_more:
        writer.write("data/state_services.json", api.state_services_more_of(db))
        resting: dict[str, dict[str, Any]] = defaultdict(dict)
        for section, services in api.section_state_services_of(db).items():
            resting[section.split(":")[1][:4]][section] = services
        for year, sections in sorted(resting.items()):
            writer.write(f"data/section_state/{year}.json", sections)

    # --- forms as their owners define them in Altinn: a list, and one file per form with its pages (only when the build has them) ---
    has_previews = api._has_table(db, "form_preview")
    if has_previews:
        listed = api.form_previews_of(db)
        writer.write("data/form_previews.json", listed)
        for one in listed:
            writer.write(f"data/form_preview/{one['id'].replace(':', '-')}.json", api.form_previews_of(db, one["id"])[0])

    # --- what the outside links answered when they were last asked (only when the build has the check) ----------------------
    has_links = api._has_table(db, "link_status")
    if has_links:
        parts, texts = outsidelinks.in_parts(api.link_status_of(db), outsidelinks.STATUS_PARTS)
        for name, text in texts.items():
            writer.write_text(name, text)
        writer.write(outsidelinks.STATUS_FILE, parts)
        writer.write("data/links_noted.json", api.link_status_of(db, "noted"))

    # --- how often the graph is right, counted on a drawn sample (only when the build has it) ----------------------------
    has_accuracy = api._has_table(db, "accuracy_figure")
    if has_accuracy:
        writer.write("data/accuracy.json", api.accuracy_of(db))

    # --- what KOSTRA counts for the duty in a section, with the figure of each kommune (only when the build has it) -----------
    has_indicators = api._has_table(db, "section_kostra_indicator")
    if has_indicators:
        writer.write("data/section_kostra_indicators.json", api.section_kostra_indicators_of(db))

    # --- duty candidates: every row, in the order of each law (only when the build has them) --------------------------
    has_duties = bool(_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'duty_candidate'"))
    if has_duties:
        writer.write("data/duties.json", [api._duty(dict(r)) for r in db.execute(api.DUTY_ROW + " ORDER BY c.document_id, s.ordinal")])

    # --- sections that ask a kommune to report, document or keep a register: every row, those of laws first (only when the build has them) ---
    has_more_duties = api._has_table(db, "more_duty")
    if has_more_duties:
        listed = [api._more_duty(dict(r)) for r in db.execute(api.MORE_DUTY_ROW + " ORDER BY m.document_id, s.ordinal")]
        writer.write("data/more_duties.json", listed)
        _in_parts(writer, "data/more_duties.json", listed, provenance("more_duty", "document"))
    has_duty_services = api._has_table(db, "duty_service")
    if has_duty_services:
        writer.write("data/duty_services.json", api._duty_service(db, db.execute(api.DUTY_SERVICE_ROW + api.DUTY_SERVICE_ORDER)))
    has_reporting = api._has_table(db, "reporting_duty")
    if has_reporting:
        writer.write("data/reporting_duties.json", api.with_law_decree((api._reporting(dict(r)) for r in db.execute(api.REPORTING_ROW + api.REPORTING_ORDER)), decrees))

    # --- the reporting duties KOR states, each with its legal bases (only when the build has them) ---
    has_kor = api._has_table(db, "kor_duty")
    if has_kor:
        writer.write("data/kor_duties.json", api.kor_duties_of(db))

    # --- supervision and sanctions a kommune can meet: every row, those over a kommune first (only when the build has them) ---
    has_supervision = api._has_table(db, "supervision_power")
    if has_supervision:
        writer.write("data/supervision_powers.json", api.with_law_decree((api._supervision(dict(r)) for r in db.execute(api.SUPERVISION_ROW + api.SUPERVISION_ORDER)), decrees))

    # --- possible outdated references, each with the checks made of it: every row the words do not explain (only when the build has them) ---
    has_outdated = api._has_table(db, "outdated_reference")
    if has_outdated:
        checks, named = api.outdated_checks(db), api.outdated_faults(db)
        listed = [api.outdated_reference(dict(r), checks, named) for r in db.execute(api.OUTDATED_ROW + api.OUTDATED_ORDER)]
        writer.write("data/outdated_references.json", listed)
        _in_parts(writer, "data/outdated_references.json", listed, provenance(*api.outdated_tables(db)))

    # --- possible faults in the rules, each with its proof and a proposed correction, by a language model (only when the build was given them) ---
    has_rule_faults = api._has_table(db, "rule_fault")
    if has_rule_faults:
        listed = [api.rule_fault(dict(r)) for r in db.execute('SELECT * FROM "rule_fault"' + api.RULE_FAULT_ORDER)]
        writer.write("data/rule_faults.json", listed)
        _in_parts(writer, "data/rule_faults.json", listed, provenance(*api.RULE_FAULT_TABLES))

    # --- counts for screening: one row per document that has at least one count (only when the build has them) ------
    if has_screening:
        writer.write("data/screening.json", [dict(r) for r in db.execute(
            'SELECT i.*, d.title, d.short_title FROM "document_indicator" AS i JOIN "document" AS d ON d.id = i.document_id '
            'WHERE i.references_from_others > 0 OR i.acts_in_notes > 0 OR COALESCE(i.forms, 0) > 0 OR COALESCE(i.duty_candidates, 0) > 0 ORDER BY i.document_id')])

    # --- what changed last -----------------------------------------------------------------------------------
    writer.write("data/changes.json", [dict(r, **({"forms": forms_on.get(r["document_id"], 0)} if has_forms else {})) for r in db.execute(
        'SELECT c.document_id, c.act_id, c.act_href, c.from_date, c.in_force, c.sections_naming_the_act, d.kind, d.title, d.short_title, '
        'd.sections, d.referred_by_others, a.title AS act_title FROM "document_change" AS c JOIN "document" AS d ON d.id = c.document_id '
        'LEFT JOIN "document" AS a ON a.id = c.act_id WHERE c.in_force IS NOT NULL ORDER BY c.in_force DESC, c.document_id, c.ordinal')])

    # Which sections the last change touched, with what rests on each. Every build has the table; a build made before it has not.
    has_changed = api._has_table(db, "changed_section")
    if has_changed:
        changed = {"totals": api.changed_totals(db), "rows": api.changed_sections_of(db)}
        writer.write("data/changed_sections.json", changed)
        _in_parts(writer, "data/changed_sections.json", changed, provenance(*api.CHANGED_TABLES))

    # What is about to change, and the acts' own words in a file of their own, since most readers never open them (issue #568).
    has_coming = api._has_table(db, "coming_change")
    if has_coming:
        coming = api.coming_changes_of(db)
        writer.write("data/coming_changes.json", {"totals": api.coming_totals(coming), "patterns": api.coming_patterns_of(db), "rows": coming})
        writer.write("data/coming_words.json", api.coming_words_of(db))

    # --- what sections said before they changed (only when the export is given it) --------------------------------------------
    if section_history is not None:
        for name, value in sectionhistory.files(json.loads(section_history.read_text("utf-8"))).items():
            writer.write(name, value)
    earlier_law = None
    if earlier_law_versions is not None:
        kept = json.loads(section_history.read_text("utf-8")) if section_history is not None else None
        earlier_files, earlier_law = earlierlaw.files(json.loads(earlier_law_versions.read_text("utf-8")), db, kept)
        for name, value in earlier_files.items():
            writer.write(name, value)
    history_sha256 = hashlib.sha256((out / sectionhistory.FILE).read_bytes()).hexdigest() if section_history is not None else None

    # --- the build, its sources, and what every view must say ------------------------------------------------
    # The words left out are named, so a reader knows before searching which words the files cannot find. A search
    # with one of them and other words is answered by the other words.
    too_common_en = f"A word that stands in more than {TOO_COMMON} sections is not searched for" + (
        f": {', '.join(too_common)}. In a search with other words, the other words decide." if too_common else "; no word in this build does.")
    local = {too_common_en: f"Et ord som står i mer enn {TOO_COMMON} paragrafer, søkes det ikke etter" + (
        f": {', '.join(too_common)}. I et søk med andre ord er det de andre ordene som avgjør." if too_common else "; ingen ord i dette bygget gjør det.")}
    local_short = {too_common_en: f"Ord som står i mer enn {TOO_COMMON} paragrafer, søkes det ikke etter."}
    comments_not_read = api.comments_not_read(db)  # pages on a publisher's lists that this build could not read (issue #152)
    local.update(comments_not_read)
    local_short.update(api.comments_not_read_short(db))
    history_is = api.marking_caveat(marked_from)[0] if has_markings else api.NOTE_NOT_COMPLETE
    if has_markings:
        local[history_is], local_short[history_is] = api.marking_caveat(marked_from)[1:]
    duty_marks = (("law", ""), ("forskrift", "_in_regulations"))  # reader.js names what it asks for with these
    caveats = {
        "section": [api.NOT_LEGAL_ADVICE, api.CURRENT_LAW_ONLY],
        "outside_texts": [api.OUTSIDE_TEXT_IS, api.CURRENT_LAW_ONLY],
        "outside_text": [api.OUTSIDE_TEXT_IS, api.NOT_LEGAL_ADVICE, api.CURRENT_LAW_ONLY],
        "references": [api.REFERENCES_COVER, api.CURRENT_LAW_ONLY],
        "eu_acts": [api.EU_MENTION, api.EU_RELATION, api.EU_MEASURED, api.CURRENT_LAW_ONLY],
        "search": [api.SEARCH_WORDS, api.SEARCH_LANGUAGE, too_common_en, api.CURRENT_LAW_ONLY],
        "search_outside": [api.SEARCH_WORDS, api.SEARCH_LANGUAGE, api.SEARCH_OUTSIDE, api.CURRENT_LAW_ONLY],
        "search_titles": [api.SEARCH_WORDS, api.SEARCH_LANGUAGE, api.CURRENT_LAW_ONLY],  # titles are read from documents.json, not the word index
        "cite": [api.CITE_READS, api.CURRENT_LAW_ONLY],  # a citation read against documents.json and the document's own file (issue #223)
        "changes": [api.CHANGES_ARE, api.CHANGES_REACH, api.CURRENT_LAW_ONLY],
        "section_changes": [api.CHANGES_ARE, history_is] + ([api.ORIGIN_IS] if has_origin else []) + [api.CURRENT_LAW_ONLY],
        "document_changes": [api.CHANGES_ARE] + ([api.ORIGIN_IS] if has_origin else []),
        "document_later_law": [api.LATER_LAW_IS],
        "document_origin": [api.ORIGIN_IS],
        "changed_sections": ([*api._changed_caveats(db), api.CURRENT_LAW_ONLY] if has_changed else []),
        "document_changed_sections": (list(api._changed_caveats(db)) if has_changed else []),
        **({name: list(api.coming_caveats(db)) for name in ("coming_changes", "document_coming_changes")} if has_coming else {}),
        "law_decisions": [api.LAW_CASES_ARE, api.ORIGIN_IS], "law_decision": [api.LAW_CASES_ARE, api.ORIGIN_IS],
        "hearings": ([api.HEARINGS_ARE, api.HEARINGS_READING] if has_hearings else []),
        **({"past_year_changes": [api.PAST_YEAR_IS, api.PAST_YEAR_FROM], "twin_time": [api.SINCE_2014_IS, api.BUDGET_YEARS_ARE]} if has_past_year else {}),
        **({"law_stack": [api.LAW_STACK_IS, api.LAW_STACK_LENGTHS]} if has_stack else {}),
        **({"eu_changes": list(api.eu_changes_caveats(db))} if has_eu_changes else {}),
        **({"pending_bills": [api.PENDING_BILLS_ARE, api.PENDING_BILLS_READING]} if has_pending else {}),
        "service_types": [api.SERVICE_TYPES_ARE, api.CURRENT_LAW_ONLY], "service_type": [api.SERVICE_TYPES_ARE], "section_services": list(api.section_services_caveats(db)),
        "consequences": list(api.consequence_caveats()), "kommune_spending": [api.KOMMUNE_SPENDING_IS],
        **({"service_appeal": [api.APPEALS_ARE, api.NOT_LEGAL_ADVICE]} if has_appeals else {}),
        "build_basis": [api.BUILD_BASIS_IS, api.SOLUTIONS_ARE, api.SERVICE_TYPES_ARE], "service_build_basis": [api.BUILD_BASIS_IS, api.SOLUTIONS_ARE, api.NOT_LEGAL_ADVICE], "catalogue_services": [api.CATALOGUE_IS],
        "kommune_service_forms": [api.FORMS_FOUND_ARE, api.REGELIDE_KOMMUNE_IS], "local_regulations": [api.LOCAL_REGULATIONS_ARE], "kommune_pages": [api.KOMMUNE_PAGES_ARE],
        "regelide_services": [api.REGELIDE_IS, api.CURRENT_LAW_ONLY], "regelide_section": [api.REGELIDE_IS],
        "decision_sheets": ([api.DECISION_SHEETS_ARE] if has_sheets else []),
        "document_who_can_change": ([api.WHO_CAN_CHANGE_IS] if has_power else []),
        "meeting_steps": ([api.MEETING_STEPS_ARE] if has_meeting else []),
        "role_briefs": ([api.ROLE_BRIEFS_ARE] if has_role_briefs else []),
        "service_ideas": ([api.SERVICE_IDEAS_ARE] if has_ideas else []),
        **({name: [api.CHECKLIST_POINTS_ARE, api.CHECKLIST_READINGS_ARE, api.CHECKLIST_DOUBTS_ARE] for name in ("building_checklists", "section_checklist_points")} if has_checklists else {}),
        **({"life_events": [api.LIFE_EVENTS_ARE]} if has_life_events else {}),
        **({"state_demands": [api.STATE_DEMANDS_ARE]} if has_demands else {}),
        **({"service_prototypes": [api.PROTOTYPES_ARE]} if has_prototypes else {}),
        **({"form_previews": [api.FORM_PREVIEWS_ARE]} if has_previews else {}),
        **({"state_services": [api.STATE_MORE_ARE]} if has_state_more else {}),
        "change_alternatives": ([api.CHANGE_ALTERNATIVES_ARE] if has_alternatives else []),
        "section_alternatives": ([api.SECTION_WAYS_ARE] if has_section_ways else []),
        "background_texts": ([api.BACKGROUND_TEXTS_ARE] if has_background else []),
        "hazard_texts": ([api.HAZARD_TEXTS_ARE] if has_hazard_texts else []),
        **({"topics": list(api.topic_caveats(db)), "topic_kommuner": [api.TOPICS_ARE], "kommune_topics": [api.TOPICS_ARE]} if has_topics else {}),
        "notice_texts": ([api.NOTICE_TEXTS_ARE] if has_notice else []),
        "area_texts": ([api.AREA_TEXTS_ARE] if has_area_texts else []),
        "ministry_texts": ([api.MINISTRY_TEXTS_ARE] if has_ministry_texts else []),
        "kostra_functions": ([api.KOSTRA_FUNCTIONS_ARE, api.KOSTRA_TIES_ARE] if has_kostra else []),
        **({"kostra_function": [api.KOSTRA_PARTS_ARE, api.KOSTRA_TIES_ARE]} if has_parts else {}),
        "accuracy": ([api.ACCURACY_IS, api.ACCURACY_LIMITS, api.ACCURACY_BASES] if has_accuracy else []),
        "section_kostra_indicators": ([api.KOSTRA_INDICATORS_ARE, api.KOSTRA_INDICATOR_TIES_ARE, api.KOSTRA_INDICATOR_GAPS] if has_indicators else []),
        "service_areas": list(api._area_caveats(db, api.CURRENT_LAW_ONLY)), "service_area": list(api._area_caveats(db)),
        "service_area_kommuner": [api.SERVICE_FIGURES], "service_area_kommune": [api.FORECAST_IS, api.COST_ELEMENTS, api.SERVICE_FIGURES],
        "kommune": [api.KOMMUNE_IS, *([api.ROBEK_IS] if api._has_table(db, "robek_register") else []), *([api.STATE_GRANTS_ARE] if api._has_table(db, "state_grant_year") else [])] if kommuner else [], "kommuner": [api.SIDE_BY_SIDE_IS] if has_side_by_side else [],
        "screening": [api.SCREENING_IS, api.SCREENING_OVERLAP, api.SCREENING_LIMITS, api.CURRENT_LAW_ONLY] + ([api.DUTIES_ARE] if has_duties else []),
        "document_screening": [api.SCREENING_IS, api.SCREENING_OVERLAP, api.SCREENING_LIMITS] + ([api.DUTIES_ARE] if has_duties else []),
        **({name: [api.PRODUCTION_IS, api.PRODUCTION_COMPARED] for name in ("service_production", "service_production_kommune")} if has_production else {}),
        **{"duties" + mark: [api.DUTIES_ARE, api.DUTIES_BY_KIND[kind][1], api.DUTY_KINDS_ARE, api.DUTIES_COMPARED, api.CURRENT_LAW_ONLY] for kind, mark in duty_marks},
        **{"document_duties" + mark: [api.DUTIES_ARE, api.DUTIES_BY_KIND[kind][1], api.DUTY_KINDS_ARE] for kind, mark in duty_marks},
        "ministries": list(api.ministry_caveats(db)),
        "country": list(api.country_caveats(db)),
        "more_duties": ([*api.more_duties_say(db), api.CURRENT_LAW_ONLY] if has_more_duties else []),
        "document_more_duties": ([*api.more_duties_say(db)] if has_more_duties else []),
        "duty_services": list(api.DUTY_SERVICE_CAVEATS) if has_duty_services else [],
        "reporting_duties": ([api.REPORTING_IS, api.REPORTING_MEASURED, api.CURRENT_LAW_ONLY] if has_reporting else []),
        "kor_duties": ([api.KOR_IS, api.KOR_FIGURES, api.FORMS_NOT_IN_PACK] if has_kor else []),
        "outdated_references": (list(api.outdated_caveats(db)) if has_outdated else []),
        "rule_faults": (list(api.RULE_FAULT_CAVEATS) if has_rule_faults else []),
        "supervision_powers": ([api.SUPERVISION_IS, api.SUPERVISION_MEASURED, api.CURRENT_LAW_ONLY] if has_supervision else []),
        "link_status": ([api.LINKS_ARE] if has_links else []),
        "forms": [api.FORMS_ARE, api.FORMS_HOURS],
        "forms_list": [api.FORMS_ARE, api.FORMS_HOURS],
        "form": [api.FORMS_ARE, api.FORMS_NOT_IN_PACK, *repeals_say, api.FORMS_HOURS],
        "forms_outside": [api.FORMS_NOT_IN_PACK, api.FORMS_ARE, *repeals_say, api.FORMS_HOURS],
        "form_links": [api.FORMS_ARE, api.FORMS_NOT_IN_PACK, *repeals_say, api.FORMS_HOURS],
        "explore": [api.EXPLORE_IS, api.SERVICE_TYPES_ARE, api.CURRENT_LAW_ONLY],
        **({"simplification": [api.SIMPLIFICATION_IS]} if api._has_table(db, "simplification_finding") else {}),
        **({"lab_cases": [api.LAB_CASES_ARE]} if api._has_table(db, "lab_case") else {}),
        **({"scenario_laws": [api.SCENARIO_LAWS_ARE]} if api._has_table(db, "scenario_choice") else {}),
        **({"budget_ties": [api.BUDGET_TIES_ARE]} if api._has_table(db, "budget_tie") else {}),
        **({"state_budget": [api.STATE_BUDGET_IS]} if budget else {}),
        **({"service_use": [api.SERVICE_USE_IS]} if used else {}),
        **({"reference_series": [api.REFERENCE_IS]} if reference else {}),
        **({"quality_of_life": [api.QUALITY_IS]} if quality else {}),
        **({"simulator": [api.SIMULATOR_IS, api.STATE_BUDGET_IS]} if simulated else {}),
        **({"simulator_map": [api.SIMULATOR_MAP_IS]} if on_map else {}),
        "pyramid": [api.PYRAMID_IS, *([api.MINISTRY_BUDGET_IS] if "ministry_budget" in pyramid.tables(db) else []), *([api.STATE_BUDGET_IS] if budget else []), *([api.PYRAMID_GROUPS_ARE] if "group_tie" in pyramid.tables(db) else []), *([api.PERSPECTIVES_ARE] if "perspective_figure" in pyramid.tables(db) else []), api.SERVICE_TYPES_ARE, api.CURRENT_LAW_ONLY],
        "section_comments": ([*api.comments_say(db)[1], *comments_not_read] if has_comments else []),
        **({"section_court_decisions": [api.RULINGS_ARE]} if "court_decisions" in legal_sources else {}),
        **({"section_preparatory_works": [api.REMARKS_ARE]} if "preparatory_works" in legal_sources else {}),
        **({"section_bill_remarks": [api.BILLS_ARE]} if "bill_remarks" in legal_sources else {}),
        **({"circular_requirements": [api.REQUIREMENTS_ARE]} if "circular_requirements" in legal_sources else {}),
        "in_force_decrees": [api.DECREES_ARE],  # said beside an answer that holds a decree
    }
    writer.write("data/build.json", {
        "build": {"id": manifest["build_id"], "law_data_as_of": (manifest["notes"].get("law_graph") or {}).get("pack_dates")},
        "provenance": {"law_graph": provenance("document", "section", "reference"), "eu_acts": provenance("eu_act_mention"),
                       "changes": provenance("document_change", "document", *(("form_link",) if has_forms else ())), "section_changes": provenance("section_change", *(("section_change_marking",) if has_markings else ()), *(origin_tables if has_origin else ())),
                       "document_changes": provenance("document_change", *(origin_tables if has_origin else ())),
                       "document_origin": provenance(*origin_tables, "document"),
                       **({"changed_sections": provenance(*api.CHANGED_TABLES), "document_changed_sections": provenance(*api.CHANGED_TABLES)} if has_changed else {}),
                       **({name: provenance(*api.coming_tables(db)) for name in ("coming_changes", "document_coming_changes")} if has_coming else {}),
                       "service_types": provenance(*api.service_type_tables(db)), "service_type": provenance(*api.service_type_tables(db)),
                       **({"section_services": provenance(*api.section_services_tables(db)), "consequences": provenance(*consequence.tables(db))} if has_services else {}),
                       **({"kommune_spending": provenance(*api.KOMMUNE_SPENDING_TABLES)} if spending else {}),
                       "catalogue_services": provenance(*api.CATALOGUE_TABLES),
                       **({"service_appeal": provenance(*api.APPEAL_TABLES)} if has_appeals else {}),
                       **({name: provenance(*buildbasis.tables(db)) for name in ("build_basis", "service_build_basis")} if has_build_basis else {}),
                       **({"kommune_service_forms": provenance(*api.REGELIDE_KOMMUNE_TABLES, *(("service_type_source",) if has_services else ()))} if has_regelide_kommune else {}),
                       **({"local_regulations": provenance(*api.LOCAL_REGULATION_TABLES)} if has_local else {}),
                       **({"kommune_pages": provenance(*api.KOMMUNE_PAGES_TABLES)} if has_kommune_pages else {}),
                       **({"regelide_services": provenance(*api.REGELIDE_TABLES), "regelide_section": provenance(*api.REGELIDE_TABLES)} if has_regelide else {}),
                       **({"decision_sheets": provenance(*api.DECISION_SHEET_TABLES)} if has_sheets else {}),
                       **({"document_who_can_change": provenance(*api.WHO_CAN_CHANGE_TABLES)} if has_power else {}),
                       **({"meeting_steps": provenance(*api.MEETING_STEP_TABLES)} if has_meeting else {}),
                       **({"role_briefs": provenance(*api.ROLE_BRIEF_TABLES)} if has_role_briefs else {}),
                       **({"service_ideas": provenance(*api.SERVICE_IDEA_TABLES)} if has_ideas else {}),
                       **({"rule_faults": provenance(*api.RULE_FAULT_TABLES)} if has_rule_faults else {}),
                       **({name: provenance(*api.CHECKLIST_TABLES) for name in ("building_checklists", "section_checklist_points")} if has_checklists else {}),
                       **({"life_events": provenance(*[t for t in api.LIFE_EVENT_TABLES if api._has_table(db, t)])} if has_life_events else {}),
                       **({"state_demands": provenance(*[t for t in api.STATE_DEMAND_TABLES if api._has_table(db, t)])} if has_demands else {}),
                       **({"service_prototypes": provenance(*api.PROTOTYPE_TABLES)} if has_prototypes else {}),
                       **({"form_previews": provenance(*api.FORM_PREVIEW_TABLES)} if has_previews else {}),
                       **({"state_services": provenance(*api.STATE_MORE_TABLES)} if has_state_more else {}),
                       **({"change_alternatives": provenance(*api.CHANGE_ALTERNATIVE_TABLES)} if has_alternatives else {}),
                       **({"section_alternatives": provenance(*api.CHANGE_ALTERNATIVE_TABLES)} if has_section_ways else {}),
                       **({"background_texts": provenance(*api.CHANGE_ALTERNATIVE_TABLES)} if has_background else {}),
                       **({"hazard_texts": provenance(*api.CHANGE_ALTERNATIVE_TABLES)} if has_hazard_texts else {}),
                       **({key: provenance(*api.topic_tables(db)) for key in ("topics", "topic_kommuner", "kommune_topics")} if has_topics else {}),
                       **({"notice_texts": provenance(*api.CHANGE_ALTERNATIVE_TABLES)} if has_notice else {}),
                       **({"area_texts": provenance(*api.CHANGE_ALTERNATIVE_TABLES)} if has_area_texts else {}),
                       **({"ministry_texts": provenance(*api.CHANGE_ALTERNATIVE_TABLES)} if has_ministry_texts else {}),
                       **({"kostra_functions": provenance(*api.kostra_tables(db))} if has_kostra else {}),
                       **({"kostra_function": provenance(*api.KOSTRA_PART_TABLES, "service_type")} if has_parts else {}),
                       **({"link_status": provenance("link_status")} if has_links else {}),
                       **({"accuracy": provenance(*api.ACCURACY_TABLES)} if has_accuracy else {}),
                       **({"section_kostra_indicators": provenance(*api.KOSTRA_INDICATOR_TABLES)} if has_indicators else {}),
                       "service_areas": provenance(*api.area_tables(db)), "service_area": provenance(*api.area_tables(db)),
                       "service_area_kommuner": provenance("service_area_cost_kommune"),
                       **({"service_area_kommune": provenance(*api.FORECAST_TABLES)} if has_service_areas and api._has_table(db, "service_area_forecast_kommune") else {}),
                       **({"kommune": provenance(*api.KOMMUNE_TABLES)} if kommuner else {}),
                       **({"kommuner": provenance(*api.SIDE_BY_SIDE_TABLES)} if has_side_by_side else {}),
                       **({name: provenance(*api.PRODUCTION_TABLES) for name in ("service_production", "service_production_kommune")} if has_production else {}),
                       "law_decisions": provenance("storting_case_decision", "storting_case"), "law_decision": provenance(*api.law_decision_tables(db)),
                       "ministries": provenance(*api.ministry_tables(db)),
                       "country": provenance(*api.country_tables(db)),
                       **({"hearings": provenance(*api.hearing_tables(db))} if has_hearings else {}),
                       **({"past_year_changes": provenance("past_year_change"), "twin_time": provenance(*api.twin_time_tables(db))} if has_past_year else {}),
                       **({"law_stack": provenance("law_sheet", "law_sheet_section")} if has_stack else {}),
                       **({"eu_changes": provenance(*api.eu_changes_tables(db))} if has_eu_changes else {}),
                       **({"pending_bills": provenance(*api.PENDING_BILL_TABLES)} if has_pending else {}),
                       **{"duties" + mark: provenance("duty_candidate", "document") for _, mark in duty_marks},
                       **{"document_duties" + mark: provenance("duty_candidate", "section") for _, mark in duty_marks},
                       **({"more_duties": provenance("more_duty", "document"), "document_more_duties": provenance("more_duty", "section")} if has_more_duties else {}),
                       **({"duty_services": provenance("duty_service", "section")} if has_duty_services else {}),
                       **({"reporting_duties": provenance("reporting_duty", "section")} if has_reporting else {}),
                       **({"kor_duties": provenance("kor_duty", "kor_link")} if has_kor else {}),
                       **({"outdated_references": provenance(*api.outdated_tables(db))} if has_outdated else {}),
                       **({"supervision_powers": provenance("supervision_power", "section")} if has_supervision else {}),
                       "screening": provenance("document_indicator", "document"), "document_screening": provenance("section_indicator", "section"), "forms_list": provenance("form"),
                       "forms": provenance("form_link", "form"), "form": provenance("form", "form_link", *repeal_tables), "forms_outside": provenance("form_link", "form", *repeal_tables), "form_links": provenance("form_link", "form", *repeal_tables),
                       "explore": provenance(*api.EXPLORE_TABLES),
                       "pyramid": provenance(*pyramid.tables(db)),
                       **({"state_budget": provenance(statebudget.TABLE)} if budget else {}),
                       **({"service_use": provenance(*api.SERVICE_USE_TABLES)} if used else {}),
                       **({"reference_series": provenance(*api.REFERENCE_TABLES)} if reference else {}),
                       **({"quality_of_life": provenance(qualityoflife.TABLE)} if quality else {}),
                       **({"simulator": provenance(*api.SIMULATOR_TABLES)} if simulated else {}),
                       **({"simulator_map": provenance(simulator.MAP)} if on_map else {}),
                       **({"simplification": provenance(*(t for t in ("simplification_finding", "simplification_sign", "simplification_rule_proposal") if api._has_table(db, t)))} if api._has_table(db, "simplification_finding") else {}),
                       **({"lab_cases": provenance("lab_case", "lab_case_section", "section", "document")} if api._has_table(db, "lab_case") else {}),
                       **({"scenario_laws": provenance("scenario_choice", "scenario_law", "section", "document")} if api._has_table(db, "scenario_choice") else {}),
                       **({"budget_ties": provenance("budget_tie")} if api._has_table(db, "budget_tie") else {}),
                       **({"section_comments": provenance("rundskriv_comment")} if has_comments else {}),
                       **({"section_court_decisions": provenance("court_decision_section")} if "court_decisions" in legal_sources else {}),
                       **({"section_preparatory_works": provenance("preparatory_remark")} if "preparatory_works" in legal_sources else {}),
                       **({"section_bill_remarks": provenance("bill_remark")} if "bill_remarks" in legal_sources else {}),
                       **({"circular_requirements": provenance("circular_requirement")} if "circular_requirements" in legal_sources else {}),
                       **({"in_force_decrees": provenance("in_force_decree")} if api._has_table(db, "in_force_decree") else {})},
        "has_forms": has_forms,
        "feeds": (["feed/changes.xml"] + (["feed/changes-with-forms.xml"] if has_forms else [])) if site_url else [],
        sectionhistory.FLAG: section_history is not None,
        "earlier_law": earlier_law,
        sectionhistory.CHECKSUM: history_sha256,
        "has_screening": has_screening,
        "has_duties": has_duties,
        "duty_kinds_tested": {k: {"right_in_test": sorted(v[:2]), "read_in_test": v[2]} for k, v in api.DUTY_KINDS_TESTED.items()} if has_duties else None,
        "duty_outside_counts": api.DUTY_OUTSIDE_COUNTS if has_duties else None,
        "has_more_duties": has_more_duties,
        "has_duty_services": has_duty_services,
        "has_reporting_duties": has_reporting,
        "has_kor_duties": has_kor,
        "has_supervision_powers": has_supervision,
        "has_outdated_references": has_outdated,
        "has_rule_faults": has_rule_faults,
        "has_origin": has_origin,
        "has_law_cases": has_cases,
        "has_hearings": has_hearings,
        "has_pending_bills": has_pending,
        "has_eu_changes": has_eu_changes,
        "has_past_year_changes": has_past_year,
        "has_service_areas": has_service_areas,
        "has_services": has_services,
        "service_sources": api.service_sources_of(db) if has_services else None,  # how many entries each source of the one list has (issue #866)
        "has_build_basis": has_build_basis, "has_service_appeals": has_appeals,
        "has_regelide": has_regelide, "has_regelide_kommune": has_regelide_kommune, "has_local_regulations": has_local,
        "has_decision_sheets": has_sheets,
        "has_who_can_change": has_power,
        **({"who_can_change_a_law": law_power} if has_power else {}),  # the same for every law, so it stands here once
        "has_meeting_steps": has_meeting,
        "has_role_briefs": has_role_briefs,
        "has_service_ideas": has_ideas,
        "checklist_documents": api.checklist_documents_of(db) if has_checklists else None,  # only sections of these can have checklist points, so the page asks for the file only there
        "has_service_prototypes": has_prototypes,
        "has_form_previews": has_previews,
        "has_change_alternatives": has_alternatives,
        "has_section_alternatives": has_section_ways,
        "has_background_texts": has_background,
        "has_hazard_texts": has_hazard_texts,
        "has_notice_texts": has_notice,
        "has_topics": has_topics,
        "has_area_texts": has_area_texts,
        "has_ministry_texts": has_ministry_texts,
        "has_kostra_functions": has_kostra,
        "has_link_status": has_links,
        "has_accuracy": has_accuracy,
        "has_section_kostra_indicators": has_indicators,
        "has_changed_sections": has_changed,
        "has_coming_changes": has_coming,
        "has_rundskriv_comments": has_comments,
        "legal_sources": sorted(legal_sources),
        "origin_known_from": api.ORIGIN_FIRST_YEAR if has_origin else None,
        "has_markings": has_markings,
        "every_act_marked_from": marked_from,  # read by the build from the connector's manifest; null without markings
        "caveats": caveats,
        "caveats_nb": {kind: [api.NORWEGIAN.get(c) or local.get(c) or c for c in lines] for kind, lines in caveats.items()},
        "caveats_nb_short": {kind: [api.NORWEGIAN_SHORT.get(c) or local_short.get(c) or c for c in lines] for kind, lines in caveats.items()},
        "statements": {  # one to a line, in alphabetical order (issue #620); those that depend on the build come last
            "accuracy": api.ACCURACY_STATEMENTS,
            "area_texts": api.AREA_TEXTS_SAY,
            "background_texts": api.BACKGROUND_TEXTS_SAY,
            "budget_ties": api.BUDGET_TIE_STATEMENTS,
            "build_basis": api.BUILD_BASIS_STATEMENTS,
            "building_checklists": api.CHECKLIST_STATEMENTS,
            "catalogue_services": api.CATALOGUE_STATEMENTS,
            "change_alternatives": api.CHANGE_ALTERNATIVES_SAY,
            "changed_sections": api.CHANGED_STATEMENTS,
            "changes": api.ASSERTED,
            "circular_requirements": api.FOUND_BY_TWO_MODELS,
            "coming_changes": api.COMING_STATEMENTS,
            "consequences": api.CURATED_TYPES,
            "country": api.COUNTRY_STATEMENTS,
            "decision_sheets": api.DECISION_SHEETS_SAY,
            "document_changed_sections": api.CHANGED_STATEMENTS,
            "document_changes": api.ASSERTED,
            "document_coming_changes": api.COMING_STATEMENTS,
            "document_more_duties": api.MORE_DUTIES_SUGGESTED,
            "document_origin": api.ASSERTED,
            "document_screening": api.COUNTED,
            "document_who_can_change": api.WHO_CAN_CHANGE_SAY,
            "duty_services": api.DUTY_SERVICES_SUGGESTED,
            "eu_acts": api.EU_STATEMENTS,
            "explore": api.EXPLORE_STATEMENTS,
            "form": api.FORMS_STATEMENTS,
            "form_links": api.FORMS_STATEMENTS,
            "form_previews": api.ASSERTED,
            "forms": api.FORMS_STATEMENTS,
            "forms_list": api.FORMS_STATEMENTS,
            "forms_outside": api.FORMS_STATEMENTS,
            "hazard_texts": api.HAZARD_TEXTS_SAY,
            "hearings": api.HEARINGS_STATEMENTS,
            "kommune": api.KOMMUNE_STATEMENTS,
            "kommune_pages": api.KOMMUNE_PAGES_STATEMENTS,
            "kommune_service_forms": api.REGELIDE_STATEMENTS,
            "kommune_spending": api.ASSERTED,
            "kommune_topics": api.TOPIC_STATEMENTS,
            "kommuner": api.COUNTED_FROM_SSB,
            "kor_duties": api.KOR_STATEMENTS,
            "kostra_function": api.KOSTRA_STATEMENTS,
            "kostra_functions": api.KOSTRA_STATEMENTS,
            "lab_cases": api.LAB_CASE_STATEMENTS,
            "law_decision": api.ASSERTED,
            "law_decisions": api.ASSERTED,
            "life_events": api.LIFE_EVENT_STATEMENTS,
            "link_status": api.LINKS_STATEMENTS,
            "local_regulations": api.ASSERTED,
            "meeting_steps": api.MEETING_STEPS_SAY,
            "ministries": api.MINISTRY_STATEMENTS,
            "ministry_texts": api.MINISTRY_TEXTS_SAY,
            "more_duties": api.MORE_DUTIES_SUGGESTED,
            "notice_texts": api.NOTICE_TEXTS_SAY,
            "outdated_references": api.OUTDATED_SUGGESTED,
            "pyramid": api.PYRAMID_STATEMENTS,
            "quality_of_life": api.QUALITY_STATEMENTS,
            "reference_series": api.REFERENCE_STATEMENTS,
            "references": api.ASSERTED,
            "regelide_section": api.REGELIDE_STATEMENTS,
            "regelide_services": api.REGELIDE_STATEMENTS,
            "reporting_duties": api.REPORTING_SUGGESTED,
            "role_briefs": api.ROLE_BRIEFS_SAY,
            "rule_faults": api.RULE_FAULTS_SAY,
            "scenario_laws": api.SCENARIO_LAW_STATEMENTS,
            "screening": api.COUNTED,
            "section_alternatives": api.SECTION_WAYS_SAY,
            "section_bill_remarks": api.FOUND_BY_HEADING,
            "section_changes": api.ASSERTED,
            "section_checklist_points": api.CHECKLIST_STATEMENTS,
            "section_comments": api.comments_say(db)[0] if has_comments else api.ASSERTED,
            "section_court_decisions": api.FOUND_BY_CITATION,
            "section_kostra_indicators": api.KOSTRA_INDICATOR_STATEMENTS,
            "section_preparatory_works": api.FOUND_BY_ACT,
            "section_services": api.CURATED_TYPES,
            "service_appeal": api.CURATED_TYPES,
            "service_area": api.CURATED,
            "service_area_kommune": api.FORECAST_STATEMENTS,
            "service_area_kommuner": api.COUNTED_FROM_SSB,
            "service_areas": api.CURATED,
            "service_build_basis": api.BUILD_BASIS_STATEMENTS,
            "service_ideas": api.SERVICE_IDEAS_SAY,
            "service_production": api.PRODUCTION_STATEMENTS,
            "service_production_kommune": api.PRODUCTION_STATEMENTS,
            "service_prototypes": api.PROTOTYPE_STATEMENTS,
            "service_type": api.CURATED_TYPES,
            "service_types": api.CURATED_TYPES,
            "service_use": api.SERVICE_USE_STATEMENTS,
            "simplification": api.SIMPLIFICATION_STATEMENTS,
            "simulator": api.SIMULATOR_STATEMENTS,
            "simulator_map": api.SIMULATOR_STATEMENTS,
            "state_budget": api.STATE_BUDGET_STATEMENTS,
            "state_demands": api.STATE_DEMAND_STATEMENTS,
            "state_services": api.STATE_MORE_STATEMENTS,
            "supervision_powers": api.SUPERVISION_SUGGESTED,
            "topic_kommuner": api.TOPIC_STATEMENTS,
            "topics": api.TOPIC_STATEMENTS,
            **({"pending_bills": api.HEARINGS_STATEMENTS} if has_pending else {}),
            **({"eu_changes": api.EU_CHANGES_STATEMENTS} if has_eu_changes else {}),
            **({"past_year_changes": api.PAST_YEAR_STATEMENTS, "twin_time": api.TWIN_TIME_STATEMENTS} if has_past_year else {}),
            **({"law_stack": api.LAW_STACK_STATEMENTS} if has_stack else {}),
            **{name + mark: api.DUTIES_BY_KIND[kind][0] for name in ("duties", "document_duties") for kind, mark in duty_marks},
        },
        "notes": manifest["notes"],
        "tables": [{k: t[k] for k in ("table", "rows", "sha256")} for t in manifest["tables"]],
    })

    feeds: list[str] = []
    if site_url:
        from . import feed
        (out / "feed").mkdir(exist_ok=True)
        for name, only in (("changes.xml", False), *((("changes-with-forms.xml", True),) if has_forms else ())):
            (out / "feed" / name).write_text(feed.atom(db, site_url, only_with_forms=only), "utf-8")
            feeds.append(f"feed/{name}")
    if kommune_borders is not None:
        shutil.copyfile(kommune_borders, out / "data" / "kommunegrenser.json")
    if hazard_map is not None:
        _hazard_files(hazard_map, writer)
    # The main content as ordinary pages, for a reader that runs no script. They are made from the files above.
    plain = plainpages.write(out, site_url)
    if writer.files + plain > MAX_FILES:
        raise ExportError(f"the folder would hold more than {MAX_FILES} files")
    (out / "_headers").write_text(HEADERS, "utf-8")
    if forward := address.redirects(site_url):
        (out / "_redirects").write_text(forward, "utf-8")
    if site is not None:
        from .portal import served
        for path in sorted(site.iterdir()):
            if path.is_file():
                shutil.copy2(path, out / path.name)
        for path in sorted((site / "demo").glob("*/*")):  # the demos of services (issue #638): each a folder of its own, and nothing but pages, scripts, styles and data
            if path.is_file() and path.suffix in (".html", ".js", ".css", ".json"):
                (out / "demo" / path.parent.name).mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, out / "demo" / path.parent.name / path.name)
        front, later = served(site)  # joined from site/src when the parts are there (issue #179); the large ones as files of their own (issue #1072)
        (out / "index.html").write_text(plainpages.front(front), "utf-8")
        for name, text in later.items():
            (out / name).parent.mkdir(exist_ok=True)
            (out / name).write_text(text, "utf-8")
    laws_in_english = english.laws_of(db)  # shown on /tvilling/en.html only, so they are not a file of data/
    db.close()
    new_surfaces: dict[str, Any] = {}
    if site is not None and tvilling.has_page(site.parent / tvilling.FOLDER):  # the new surfaces at /tvilling/ (issue #1153), made from the files above
        new_surfaces = {tvilling.FOLDER: tvilling.write(out, site.parent / tvilling.FOLDER, site, tvilling_pack, laws_in_english)}
        if "files" in new_surfaces[tvilling.FOLDER]:
            (out / "index.html").write_text(tvilling.lead_front_here((out / "index.html").read_text("utf-8")), "utf-8")
        if writer.files + plain + new_surfaces[tvilling.FOLDER].get("files", 0) > MAX_FILES:
            raise ExportError(f"the folder would hold more than {MAX_FILES} files")
    if site is not None and (site.parent / testgate.FOLDER / "settings.json").is_file():  # the countdown and the code before the portal opens, when they are switched on
        testgate.write(out, site.parent / testgate.FOLDER)
    if site is not None:  # what a tool looks for first, in the sitemap too (issue #1330)
        plainpages.add_to_sitemap(out, [name for name, there in (("llms.txt", (out / "llms.txt").is_file()), (f"{tvilling.FOLDER}/", "files" in new_surfaces.get(tvilling.FOLDER, {}))) if there])
    collected = outsidelinks.collect(out)  # after the site's own files, whose links count too
    links = outsidelinks.rows(collected)
    parts, texts = outsidelinks.in_parts(links)
    for name, text in texts.items():
        writer.write_text(name, text)
    writer.write(outsidelinks.FILE, parts)
    at_lovdata, misfits = outsidelinks.lovdata_check(collected)
    writer.write(outsidelinks.LOVDATA_FILE, {"counts": at_lovdata, "do_not_fit": misfits, "about": LOVDATA_ADDRESSES_ARE})
    about = json.loads((out / "data" / "build.json").read_text("utf-8"))  # written before the folder was whole: the counts go in its notes now
    about["notes"] = {**about["notes"], "lovdata_addresses": at_lovdata}
    (out / "data" / "build.json").write_text(json.dumps(about, ensure_ascii=False, sort_keys=True, separators=(",", ":")), "utf-8")
    large = [f"{p.relative_to(out).as_posix()} is {p.stat().st_size} bytes" for p in sorted(out.rglob("*")) if p.is_file() and p.stat().st_size > MAX_FILE_BYTES]
    if large:  # the site's own files and the feeds too, which the writer has not seen
        raise ExportError(f"the limit is {MAX_FILE_BYTES} bytes for a file: " + "; ".join(large))
    found = privacy.folder_faults(out)  # every file of the folder, the site's own too (issue #258)
    if found:
        raise ExportError(f"{len(found)} privacy fault(s) in the folder, which is not to be published: " + "; ".join(found[:20]))
    return {"build": manifest["build_id"], "folder": str(out), "files": writer.files, "bytes": writer.bytes, "documents": len(documents),
            "sections": len(catalogue), "feeds": feeds, "plain_pages": plain, "outside_links": len(links), "words": len(postings), "words_too_common": len(too_common), "word_files": sum(1 for v in word_files.values() if v),
            "largest_document_file": {"document": largest[0], "bytes": largest[1]}, **new_surfaces}
