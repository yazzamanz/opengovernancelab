"""Services for citizens, and those of the kommuner, set next to their legal basis (issue #23, value case 5).

Two different things, kept apart:

- **Service types of kommuner and fylkeskommuner** (``service_type``). A list written by this project
  (``ogl_ontology.services``): a service a kommune provides, who receives it, and the sections of law it is read from, each
  with its role (the right, the duty, who is responsible). Language models wrote it and **no person who knows the field has gone
  through it**. The entries are lines of kind ``service_type`` in the file of drafts (``--model-drafts``, issue #495).
  ``--service-types`` brings the same entries with each section looked up in the law graph, and an entry that is not a line of
  the drafts, word for word, stops the build. Each row says which model wrote it and when. Every row is ``curated`` and
  ``unreviewed``, a hard check holds it there, and the page marks it "Ikke validert". The list is not complete: the
  input says which laws were gone through and which were not.
- **Services in Felles datakatalog** (``catalogue_service``). What public bodies themselves have registered at
  data.norge.no, read by the connector ``public_services``: the name of the service and the body that offers it.
  Nearly none of them state a legal basis, and this step makes none up. The few that do are reporting forms that
  the build already has from Oppgaveregisteret itself (``form``), so their bases are not listed a second time.

**Services kommuner have registered** (issue #191). The catalogue states the organisation form of each responsible body, and
``KOMM`` is a kommune. For each of those services the project has written down which of its service types it belongs to
(``service_type_catalogue_service``), or why it has none (``left_out_reason``). That is the project's draft, ``curated`` and
``unreviewed`` like the list itself: the kommune states no legal basis, and the sections come from the service type. One
registered after the project read the catalogue is ``not_read``, and nothing is guessed for it.

**One list, several sources** (issue #866). When the build is given Regel-IDE's list of kommune services, its entries are on this same list:
each is the same service as one of these, a part of one, or a service these did not have. ``steps/servicesources.py`` does it, and
``service_type_source`` names every source of every service. The services of state bodies are on it too, with the level ``stat``; ``steps/stateservices.py``
reads them. What follows here is about this project's own entries for kommuner and fylkeskommuner.

**What each service type is** (``service_type_description``, issue #450). Sentences of the law or a central regulation, word for
word, each with its section; or, where the law no more than names the service, the id of a text a language model wrote. That text
comes only through ``--model-drafts`` and its gate and stands in ``model_text`` with its marks; no word of it is here. SSB publishes no description of a
KOSTRA function. A quote that is not in tonight's law is left out and counted, never shown as if it still stood.

**A public body's own words** (issue #454). Where the law only names the service and Helsedirektoratet says on a page of its own what
it is, those sentences stand first: from the guides (``--service-guides``) or the comments to a section (``--rundskriv-comments``). They
are looked up in the page as it was last read. When one is not there, or the page was not read, the whole passage set is left out and
counted, and the service type has the text it would have had without it.

**A section that is not found is never called repealed.** The list was written against the laws of one day. When a
later pack does not have a section under the same number, the row says ``in_build: false`` and nothing more.

**No person is named.** The catalogue's contact points and the name of whoever reviewed an entry are not read.

**Licence.** The list of service types is this project's own, on Lovdata's text. For the catalogue the dataset's own
page states CC0; this project's contract does not mark it verified, so the input has ``licence_verified: false``.
The owner decided on 20 December 2026 that the source is used and named.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ogl_ontology.services import LEFT_OUT_REASONS, REASONING_ID, basis_document, described, entry_of, linked

from .. import privacy
from ..build import Build, BuildFailed
from ..modeltext import REVIEW_STATUS, Sources, closed_up, marking_faults
from ..quoting import may_be_quoted
from ..tables import Column, Table
from . import kommunepages, servicesources, stateservices
from .modeltext import INPUT as DRAFTS, MARKS_HELD_BY, drafts_of
from .servicesources import NAMED, OWN

TYPES, CATALOGUE = "service_types", "catalogue_services"
INPUTS = (TYPES, CATALOGUE)
GUIDES, COMMENTS = "helsedirektoratet_guides", "helsedirektoratet_commentaries"   # a public body's own words on what a service is (issue #454)
BODY_ADDRESS = {GUIDES: "https://www.helsedirektoratet.no/veiledere/", COMMENTS: "https://www.helsedirektoratet.no/rundskriv/"}
ISSUER = "Helsedirektoratet"
# The catalogue has held about 1,600 services. Far fewer means it was not read whole.
FEWEST_SERVICES = 500
FEWEST_TYPES = 20
# Of the 84 descriptions quoted from the law. A law that is changed takes its quote off the page; this many gone is not changed laws but a pack read wrongly.
FEWEST_DESCRIPTIONS = 50
COVERS = "the records, in the file's order, without the time and the query of each fetch"
KOMMUNE_FORM = "KOMM"   # the organisation form of a kommune, as the catalogue writes it
# Why an entry of the catalogue is left out (issue #972). The catalogue names no body for it, so it can be neither shown as a body's service nor counted.
NO_BODY_NAME = "no_body_name"
ROLES = ("right", "duty", "responsibility", "procedure", "may", "purpose")

SERVICE_TYPE = Table(
    name="service_type", sources=(TYPES, DRAFTS),
    description="A kind of service a kommune, fylkeskommune or state body provides, once, whichever sources it comes from (service_type_source names them). Written down by AI. A draft; not reviewed by anyone.",
    key=("id",), indexes=(("level", "id"),),
    columns=(
        Column("id", nullable=False), Column("label", nullable=False), Column("level", nullable=False, description="kommune, fylkeskommune, or both; stat for a service of a state body"),
        Column("field", description="the field a reader looks for the service in, chosen by a language model; it only orders the list. Empty when the drafts have none"),
        Column("part_of", description="the broader service on this list that this one is a part of; the reading of a language model"),
        Column("recipients", description="who receives the service, in the project's words, or the source's where only another source has the service"),
        Column("purpose", description="what the service is for, as the source that has it says, written by its AI; empty on this project's own entries"),
        Column("result", description="what the user gets, in the same way"),
        Column("kostra_functions", "json", nullable=False, description="the KOSTRA functions the project reads the service into; not checked against the KOSTRA guide"),
        Column("service_area_id", description="the service area with figures the type belongs to, where the project has one"),
        Column("reasoning_text_id", description="the row of model_text that says why the service rests on its sections (issue #455); not there when the gate refused the text, and empty where only another source has the service"),
        Column("grouping", "json", description="why several rules stand as one service, where it was said: text_nb, with generated_by, written_on and review_status of its own; about this project and not about the law"),
        Column("drafted", nullable=False, description="the day the model wrote the entry (YYYY-MM-DD)"), Column("proposed_by", description="who drafted it: an AI session"),
        Column("generated_by", "json", nullable=False, description="the model that wrote the entry: model and version, or that the source does not name it"),
        Column("kommuner_with_a_form", "integer", description="kommuner Regel-IDE found a form for the service at; the others are not said to lack one. Empty when its list does not have the service"),
        Column("legal_bases", "integer", nullable=False), Column("legal_bases_in_build", "integer", nullable=False),
        Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

SERVICE_TYPE_BASIS = Table(
    name="service_type_basis", sources=(TYPES, DRAFTS),
    description="One section of law a service type is read from, with the role the project gives it. A draft; not reviewed by anyone.",
    key=("service_type_id", "ordinal"), indexes=(("section_id", "service_type_id"), ("document_id", "service_type_id")),
    columns=(
        Column("service_type_id", nullable=False), Column("ordinal", "integer", nullable=False),
        Column("role", nullable=False, description="right, duty, responsibility, procedure, may or purpose: what the project reads the section as; named: another source states the section as the legal basis, and not what it does"),
        Column("ref", nullable=False, description="the provision as the project wrote it"),
        Column("section_id", description="the section in this build; empty when the build has no section under that number"),
        Column("document_id", description="the law named"), Column("in_build", "boolean", nullable=False),
        Column("source", nullable=False, description="who ties the section to the service: own (this project), regelide_kommune, or state (this project, for a service of a state body). A section both name stands once, as this project's"),
    ))

SERVICE_TYPE_DESCRIPTION = Table(
    name="service_type_description", sources=(DRAFTS,),
    description="What a service type is, in a few sentences: quoted from the law, a central regulation or a public body's page, or the id of a text a language model wrote.",
    key=("service_type_id",),
    columns=(
        Column("service_type_id", nullable=False),
        Column("source_type", nullable=False, description="law or public_body (quoted word for word) or model (a language model wrote it, because the law no more than names the service)"),
        Column("passages", "json", nullable=False, description="the text of the law or the public body: each passage with text and section_ids, the section it is quoted from; one from a public body has "
                                                                "source as well (input, issuer, document_title, page_title, url, last_changed), and its section_ids are the section the page comments on, if any. \" […] \" stands where words of the "
                                                                "section are left out. Empty when nothing of it stands in this build, and when a model wrote the description"),
        Column("model_text_id", description="the row of model_text with the description, when a model wrote it, or wrote what stands under a public body's words; that table is there only with --model-drafts, and only with what passed the gate"),
        Column("review_status", nullable=False, description="unreviewed on every row: nobody has reviewed which sentences were picked, or a model's text"),
        Column("generated_by", "json", nullable=False, description="the model that picked the sentences, or that said the law has none to quote: model and version. It did not write what is quoted (issue #527)"),
        Column("written_on", nullable=False, description="the day the model did (YYYY-MM-DD)"),
        Column("left_out", "json", nullable=False, description="what is not shown and why: ref and reason, for a quote this build does not have (ref is the provision, or the address of a public body's page)"),
    ))

CATALOGUE_SERVICE = Table(
    name="catalogue_service", sources=(CATALOGUE, DRAFTS),
    description="A public service as a public body has registered it in Felles datakatalog (data.norge.no). No legal basis is made up for it.",
    key=("id",), indexes=(("authority_name", "id"),),
    columns=(
        Column("id", nullable=False), Column("title", nullable=False, description="the name in bokmål, or the first name given"),
        Column("description", description="what the service is, in the responsible body's own words: in bokmål, or the first language given; empty when it only repeats the name, or holds an e-mail address or a national id"),
        Column("authority_name", description="the body the catalogue names as responsible"), Column("authority_organisation_number"),
        Column("catalogue_page", description="the service's page at data.norge.no"),
        Column("legal_bases_stated", "integer", nullable=False, description="how many legal bases the catalogue states for the service; 0 for nearly all"),
        Column("form_id", description="the same record in this build's table of reporting forms, where there is one"),
        Column("authority_form", description="the organisation form of the responsible body as the catalogue states it; KOMM is a kommune. Null when it states none"),
        Column("project_reading", description="only for a service a kommune has registered: service_type, left_out or not_read. The project's draft, not reviewed"),
        Column("left_out_reason", description="why the project ties the service to no service type: internal, technical or no_section_found"),
        Column("read_by", "json", description="the model that read the service and wrote project_reading: model and version. Null when none did; the rest of the row is the catalogue's (issue #527)"),
        Column("read_on", description="the day it did (YYYY-MM-DD)"),
    ))

SERVICE_TYPE_CATALOGUE = Table(
    name="service_type_catalogue_service", sources=(DRAFTS, CATALOGUE),
    description="A service a kommune has registered in Felles datakatalog, and a service type this project reads it as. A draft; not reviewed by anyone.",
    key=("service_type_id", "catalogue_service_id"), indexes=(("catalogue_service_id", "service_type_id"),),
    columns=(
        Column("service_type_id", nullable=False), Column("catalogue_service_id", nullable=False),
        Column("generated_by", "json", nullable=False, description="the model that wrote the tie: model and version"), Column("written_on", nullable=False, description="the day it did (YYYY-MM-DD)"),
        Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

SECTION_SERVICE_TIE = Table(
    name="section_service_tie", sources=(TYPES, DRAFTS),
    description="A section whose chapter, or whole document, a language model proposed is about a service type that is not read from the section itself. Made only when the build was given the drafts. Not reviewed by anyone.",
    key=("section_id", "service_type_id"), indexes=(("service_type_id", "section_id"),),
    columns=(
        Column("section_id", nullable=False), Column("service_type_id", nullable=False), Column("document_id", nullable=False),
        Column("via", nullable=False, description="what the project tied: named (the section by its number), chapter (a chapter the section stands in) or document (the whole law or regulation)"),
        Column("chapter_id", description="the chapter that was tied; empty when it was the whole document"), Column("chapter_title"),
        Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("generated_by", "json", nullable=False, description="the model and version that proposed the tie"), Column("drafted", nullable=False, description="the day it did (YYYY-MM-DD)"),
    ))

TABLES = (SERVICE_TYPE, servicesources.SERVICE_TYPE_SOURCE, SERVICE_TYPE_BASIS, SERVICE_TYPE_DESCRIPTION, CATALOGUE_SERVICE, SERVICE_TYPE_CATALOGUE, SECTION_SERVICE_TIE)
VIA = ("named", "chapter", "document")
TIE_LINE = "section_service_tie"   # a line of this kind in the file of drafts (--model-drafts) is one place a model tied to services
TIE_FIELDS = {"id", "kind", "document_id", "document_title", "chapter_id", "chapter_title", "service_types", "written_on", "generated_by", "review_status"}
TIES_MARKED = "services: every tie from a section through its chapter or document is a draft, and says which model wrote it"


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    """A checksum of what the records say, not of when the catalogue was asked."""
    digest = hashlib.sha256()
    for record in _lines(path):
        digest.update(json.dumps({k: v for k, v in record.items() if k != "provenance"}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def as_drafted(entry: Mapping[str, Any]) -> tuple[Any, ...]:
    """What a model wrote of a service type, from a line of the drafts or from the record made of it: the two must say the same."""
    return (entry["id"], entry.get("label_nb"), entry.get("level"), entry.get("recipients_nb"), [(b.get("ref"), b.get("role")) for b in entry.get("legal_basis") or ()],
            list(entry.get("kostra_functions") or ()), entry.get("service_area"), entry.get("grouping"), entry.get("generated_by"),
            entry.get("written_on") or entry.get("drafted"))


def not_from_the_drafts(build: Build, types: list[dict[str, Any]]) -> list[str]:
    """The service types that are not a line of the file of drafts, word for word, and the lines that are not marked, stand twice or have no service type."""
    lines = drafts_of(build, SERVICE_TYPE.name)
    drafted = {entry["id"]: as_drafted(entry) for entry in map(entry_of, lines)}
    given = {record["id"]: as_drafted(record) for record in types}
    return sorted({k for k in drafted.keys() | given.keys() if drafted.get(k) != given.get(k)} | {str(line.get("id")) for line in lines if marking_faults(line) or (line.get("grouping") is not None and marking_faults({"id": "x", **line["grouping"]}))}
                  | {str(k) for k, n in Counter(line.get("id") for line in lines).items() if n > 1})


def _made(line: Mapping[str, Any]) -> dict[str, Any]:
    return {"generated_by": line.get("generated_by"), "written_on": line.get("written_on")}


def badly_marked(lines: list[dict[str, Any]], of: Any) -> list[str]:
    """The lines that do not say which model made them, when, and that nobody has reviewed them, and what stands there twice."""
    named = Counter(of(line)[0] for line in lines)
    return sorted({str(line.get("id")) for line in lines if marking_faults(line)} | {name for name, n in named.items() if n > 1})


def _text(value: Any) -> str | None:
    """A name the catalogue gives in several languages: bokmål first, then nynorsk, then whatever is there."""
    if isinstance(value, Mapping):
        return next((value[k] for k in ("nb", "nn", "no", "en") if value.get(k)), None) or next(iter(value.values()), None)
    return value or None


def _number(value: Any) -> str:
    return str(value or "").replace(" ", "").lower()


def tie_faults(lines: list[Any], known: set[str]) -> list[tuple[str, list[str]]]:
    """What is wrong with the lines a model wrote: how each is marked (AGENTS.md, rule 4), a service type that is not known, a place tied twice."""
    found: list[tuple[str, list[str]]] = []
    ids: set[str] = set()
    places: set[tuple[str, str | None, str | None]] = set()
    for line in lines:
        faults = list(marking_faults(line))
        if set(line) - {"sections"} != TIE_FIELDS:
            faults.append("fields: " + ", ".join(sorted((set(line) - {"sections"}) ^ TIE_FIELDS)))
        else:
            chapter, types, numbers = line["chapter_id"], line["service_types"], line.get("sections", [None])
            if (chapter is None) != (line["chapter_title"] is None) or (chapter and chapter.split(":")[1] != line["document_id"].split(":")[1]):
                faults.append("chapter")
            if not types or len(set(types)) != len(types) or not set(types) <= known:
                faults.append("service_types")
            here = [(line["document_id"], chapter, n and _number(n)) for n in numbers]
            if not here or len(set(here)) != len(here) or places & set(here) or line["id"] in ids:
                faults.append("tied twice, or to nothing")
            places |= set(here)
            ids.add(line["id"])
        if faults:
            found.append((str(line.get("id")), faults))
    return found


def section_ties(lines: list[Mapping[str, Any]], sections: list[Mapping[str, Any]], chapters: list[Mapping[str, Any]], known: set[str],
                 read_from: set[tuple[str, str]]) -> tuple[list[dict[str, Any]], list[str]]:
    """One row per section and service type it inherits, from the nearest place that is tied, and the places this build does not have.

    Nearest first: a tie that names the section, then the section's own chapter, then the chapters around it, then the document.
    A chapter is known by its id and its title. When a later pack has another title there, the law has been changed and the tie
    is left out until someone has read it again; nothing is carried over to a chapter that may be about something else.
    """
    titles, parent = {c["id"]: c["title"] for c in chapters}, {c["id"]: c["parent_chapter_id"] for c in chapters}
    ties_in: dict[str, list[Mapping[str, Any]]] = {}
    for line in lines:
        ties_in.setdefault(line["document_id"], []).append(line)
    of_document: dict[str, list[Mapping[str, Any]]] = {}
    for section in sections:
        if section["document_id"] in ties_in:
            of_document.setdefault(section["document_id"], []).append(section)
    rows, gone = [], []
    for document, ties in ties_in.items():
        if document not in of_document:
            gone.append(document)
            continue
        named: dict[tuple[str | None, str], Mapping[str, Any]] = {}
        whole: dict[str | None, Mapping[str, Any]] = {}
        for tie in ties:
            chapter = tie["chapter_id"]
            if chapter is not None and titles.get(chapter) != tie["chapter_title"]:
                gone.append(chapter)
                continue
            for number in tie.get("sections", []):
                named[(chapter, _number(number))] = tie
            if "sections" not in tie:
                whole[chapter] = tie
        for section in of_document[document]:
            around, chapter = [], section["chapter_id"]
            while chapter:
                around.append(chapter)
                chapter = parent.get(chapter)
            around.append(None)
            number = _number(section["number"])
            tie, via = next(((named[(c, number)], "named") for c in around if (c, number) in named), (None, None))
            if tie is None:
                tie, via = next(((whole[c], "chapter" if c else "document") for c in around if c in whole), (None, None))
            if tie is None:
                continue
            rows += [{"section_id": section["id"], "service_type_id": t, "document_id": document, "via": via, "chapter_id": tie["chapter_id"],
                      "chapter_title": tie["chapter_title"], "link_class": "curated", "review_status": tie["review_status"],
                      "generated_by": tie["generated_by"], "drafted": tie["written_on"]}
                     for t in tie["service_types"] if t in known and (section["id"], t) not in read_from]
    return rows, gone


def _words(text: str) -> str:
    return closed_up(text)


def quoted(text: str | None, quotes: list[str]) -> str | None:
    """The quotes as one text, when each stands in ``text`` as whole sentences or lines, in this order; otherwise None.

    Only the white space, and a space before a mark, may differ. " […] " stands where words of the section are left out between two quotes, and "[…]" before the first or
    after the last one when that breaks into a list or a sentence, so that a part of a rule is never read as the whole.
    """
    lines = [_words(line) for line in (text or "").splitlines()]
    whole, out, at = "\n".join(lines), "", 0
    for quote in map(_words, quotes):
        start = whole.find(quote, at)
        while start > 0 and not (whole[start - 1] == "\n" or whole[start - 2:start] in (". ", ": ")):
            start = whole.find(quote, start + 1)
        end = start + len(quote)
        if start < 0 or not (end == len(whole) or whole[end] == "\n" or quote[-1] in ".:"):
            return None
        between = whole[at:start]
        if out:
            out += between if not between.strip() else " […] "
        else:
            out = "[…] " if quote[:1].islower() else ""   # an item of a list, without the words that open it
        out, at = out + quote, end
    follows = whole[at:].lstrip()
    return out + (" […]" if follows and (out[-1:] != "." or follows[0].islower()) else "")


def pages_of(build: Build) -> dict[str, dict[str, Any]]:
    """The pages of a public body this build was given, by address: what each one says and what it is called."""
    pages, given = {}, {i.name for i in build.inputs}
    for record in _lines(build.input(GUIDES).path) if GUIDES in given else ():
        pages[record["page_url"]] = {"text": record["text"], "section_id": None, "source": {
            "input": GUIDES, "issuer": ISSUER, "document_title": record["guide_title"], "page_title": record["page_title"], "url": record["page_url"], "last_changed": record["last_changed"]}}
    for record in _lines(build.input(COMMENTS).path) if COMMENTS in given else ():
        if record["comment"]:
            pages[record["section_url"]] = {"text": record["comment"], "section_id": record["section_id"], "source": {
                "input": COMMENTS, "issuer": ISSUER, "document_title": record["rundskriv_title"] or record["rundskriv"], "page_title": record["heading"], "url": record["section_url"],
                "last_changed": record["last_changed"]}}
    return pages


def from_public_body(entry: Mapping[str, Any], sources: Sources, pages: Mapping[str, Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """The passages, all of them or none, and what was not found. Half of what was picked could say something else than the whole."""
    passages, missing = [], []
    for passage in entry["passages"]:
        page = pages.get(passage["page"])
        text = quoted(page["text"], passage["quotes"]) if page else None
        if not text or not all(map(may_be_quoted, passage["quotes"])):
            missing.append({"ref": passage["page"], "reason": "page_not_read" if not page else "quote_not_on_page" if not text else "not_to_be_quoted"})
        else:
            passages.append({"text": text, "section_ids": [page["section_id"]] if page["section_id"] in sources.sections else [], "source": page["source"]})
    return ([] if missing else passages), missing


def describe(record: Mapping[str, Any], sources: Sources, pages: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any] | None:
    """The row that says what a service type is, or None when the record brings no description."""
    entry = record.get("description")
    if not entry:
        return None
    if entry.get("source_type") == "public_body":
        passages, missing = from_public_body(entry, sources, pages or {})
        if not passages:
            row = describe({**record, "description": entry["otherwise"]}, sources)
            return row and {**row, "left_out": missing + row["left_out"]}
        return {"service_type_id": record["id"], "source_type": "public_body", "passages": passages, "model_text_id": entry["otherwise"]["draft"] if entry.get("below") else None,
                "review_status": REVIEW_STATUS, "left_out": []}
    row = {"service_type_id": record["id"], "source_type": entry.get("source_type"), "passages": [], "model_text_id": entry.get("draft"),
           "review_status": REVIEW_STATUS, "left_out": []}
    for passage in entry.get("passages") or ():
        keys = sources.at(*basis_document(passage["ref"]))
        section, reason = (sources.sections[keys[0]], "quote_not_in_section") if len(keys) == 1 else (None, "section_not_in_build")
        if section and (section["status"] == "repealed" or sources.documents[section["document_id"]].get("in_force_state") == "not_in_force"):
            section, reason = None, "not_in_force"
        text = quoted(section["text"], passage["quotes"]) if section else None
        if text:
            row["passages"].append({"text": text, "section_ids": keys})
        else:
            row["left_out"].append({"ref": passage["ref"], "reason": reason})
    return row


def run(build: Build, options: Mapping[str, Any]) -> None:
    if DRAFTS not in {i.name for i in build.inputs}:
        raise BuildFailed("services: models wrote the service types, and the build takes them only from a file given with --model-drafts")
    types, catalogue = _lines(build.input(TYPES).path), _lines(build.input(CATALOGUE).path)
    sections = {r["id"]: r["document_id"] for r in build.rows("section")}
    forms = {r["id"] for r in build.rows("form")} if "form" in build.tables else set()
    areas = {r["service_area_id"] for r in build.rows("service_area_link")} if "service_area_link" in build.tables else set()

    type_rows, basis_rows = [], []
    for record in types:
        bases = []
        for ordinal, basis in enumerate(record["legal_basis"], start=1):
            found = basis.get("section") if basis.get("section") in sections else None
            bases.append({"service_type_id": record["id"], "ordinal": ordinal, "role": basis["role"], "ref": basis["ref"], "section_id": found,
                          "document_id": basis.get("law"), "in_build": found is not None, "source": OWN})
        basis_rows += bases
        type_rows.append({
            "id": record["id"], "label": record["label_nb"], "level": record["level"], "recipients": record.get("recipients_nb"),
            "kostra_functions": list(record.get("kostra_functions") or []),
            "service_area_id": record.get("service_area") if record.get("service_area") in areas else None,
            "reasoning_text_id": REASONING_ID + record["id"].removeprefix("service_type:"), "grouping": record.get("grouping"), "drafted": record.get("drafted"), "proposed_by": record.get("proposed_by"), "generated_by": record["generated_by"],
            "legal_bases": len(bases), "legal_bases_in_build": sum(1 for b in bases if b["in_build"]),
            "link_class": record["link_class"], "review_status": record["review_status"],
        })
    own_types, own_bases = list(type_rows), list(basis_rows)
    sources = Sources.of(build.rows("document"), build.rows("section"))
    state = stateservices.read(build, {r["id"] for r in type_rows}, ROLES, sources)
    came_from = servicesources.merge(build, type_rows, basis_rows)
    kommune = kommunepages.read(build, type_rows, ROLES, sources, servicesources.given(build))
    of_type = {r["id"]: r for r in type_rows}
    for b in kommune.bases:   # a service that had no section may get one here
        if row := of_type.get(b["service_type_id"]):
            row.update(legal_bases=row["legal_bases"] + 1, legal_bases_in_build=row["legal_bases_in_build"] + b["in_build"])
    servicesources.add(build, [*came_from, *state.sources, *kommune.sources])
    type_rows += [*kommune.types, *state.types]
    basis_rows += [*kommune.bases, *state.bases]
    more = (servicesources.REGELIDE,) if servicesources.given(build) else ()
    build.add(replace(SERVICE_TYPE, sources=SERVICE_TYPE.sources + more), type_rows)
    build.add(replace(SERVICE_TYPE_BASIS, sources=SERVICE_TYPE_BASIS.sources + more), basis_rows)
    quotes = drafts_of(build, SERVICE_TYPE_DESCRIPTION.name)
    said, pages = {name: (entry, line) for name, entry, line in map(described, quotes)}, pages_of(build)
    descriptions = [{**row, **_made(said[row["service_type_id"]][1])} for row in
                    (describe({"id": record["id"], "description": said.get(record["id"], (None,))[0]}, sources, pages) for record in types) if row]
    used = sorted({p["source"]["input"] for r in descriptions for p in r["passages"] if "source" in p})
    build.add(replace(SERVICE_TYPE_DESCRIPTION, sources=(DRAFTS, *used)), descriptions)   # the answers name a public body only where its words are used

    links = drafts_of(build, SERVICE_TYPE_CATALOGUE.name)
    read, made = {name: entry for name, entry, _ in map(linked, links)}, {name: _made(line) for name, _, line in map(linked, links)}
    known = {r["id"] for r in type_rows}
    service_rows, tie_rows, unnamed = [], [], []
    for record in catalogue:
        if not any(_text(a.get("name")) for a in record.get("competent_authority") or []):
            unnamed.append(record)
            continue
        authority = (record.get("competent_authority") or [{}])[0]
        form = authority.get("organisation_form")
        # The links are for services of kommuner. A service that has since passed to another body is not a kommune's any more.
        entry = read.get(record["id"], {}) if form == KOMMUNE_FORM else {}
        tie_rows += [{"service_type_id": t, "catalogue_service_id": record["id"], "link_class": "curated", "review_status": "unreviewed", **made[record["id"]]} for t in entry.get("service_types", [])]
        title, words = _text(record.get("title")) or record["id"], _text(record.get("description"))
        service_rows.append({
            "id": record["id"], "title": title, "description": words if words and words.strip().lower() != title.strip().lower() and not list(privacy._text_faults("table catalogue_service", words)) else None, "authority_name": _text(authority.get("name")),
            "authority_organisation_number": authority.get("id") if authority.get("id_scheme") == "no-orgnr" else None,
            "catalogue_page": record.get("catalogue_page"), "legal_bases_stated": record.get("legal_link_count") or 0,
            "form_id": record["id"] if record["id"] in forms else None, "authority_form": form,
            "project_reading": None if form != KOMMUNE_FORM else "service_type" if entry.get("service_types") else "left_out" if entry.get("left_out") else "not_read",
            "left_out_reason": entry.get("left_out"), "read_by": made[record["id"]]["generated_by"] if entry else None, "read_on": made[record["id"]]["written_on"] if entry else None,
        })
    # What a model proposed comes only with the drafts. Without them there is no table, and nothing says that a chapter was looked at.
    tie_lines = drafts_of(build, TIE_LINE)
    broken = tie_faults(tie_lines, known)
    build.check_none("services: every tie a model proposed names its model and version, its day, known services and one place", broken)
    section_tie_rows, ties_gone = section_ties([] if broken else tie_lines, build.rows("section"), build.rows("chapter"), known,
                                              {(b["section_id"], b["service_type_id"]) for b in basis_rows if b["section_id"]})
    if tie_lines:
        build.add(SECTION_SERVICE_TIE, section_tie_rows)
        build.check_none(TIES_MARKED, [f"{r['section_id']} {r['service_type_id']}" for r in section_tie_rows
                                       if (r["link_class"], r["review_status"]) != ("curated", "unreviewed") or r["via"] not in VIA or not r["drafted"]
                                       or not all(r["generated_by"].get(k) for k in ("model", "version"))])
    build.add(CATALOGUE_SERVICE, service_rows)
    build.add(SERVICE_TYPE_CATALOGUE, tie_rows)

    build.check("services: the list of service types was read whole", len(own_types) >= FEWEST_TYPES, f"{len(own_types)} service types; at least {FEWEST_TYPES}")
    build.check_none(MARKS_HELD_BY[SERVICE_TYPE.name], not_from_the_drafts(build, types))
    build.check_none(MARKS_HELD_BY[SERVICE_TYPE_DESCRIPTION.name], badly_marked(quotes, described) + sorted(said.keys() - {r["id"] for r in type_rows}))
    build.check_none(MARKS_HELD_BY[SERVICE_TYPE_CATALOGUE.name], badly_marked(links, linked))
    build.check_none("services: every service type is curated and unreviewed", [r["id"] for r in type_rows if (r["link_class"], r["review_status"]) != ("curated", "unreviewed")])
    build.check_none("services: every service type has a legal basis", sorted({r["id"] for r in own_types} - {b["service_type_id"] for b in basis_rows if b["source"] == OWN}))
    build.check_none("services: every legal basis has a role the page knows", [f"{b['service_type_id']} {b['ref']}" for b in basis_rows if b["role"] not in ((NAMED,) if b["source"] == servicesources.REGELIDE else ROLES)])
    build.check_none("services: a legal basis that is in the build stands in the law it names",
                     [f"{b['service_type_id']} {b['ref']}" for b in basis_rows if b["in_build"] and sections[b["section_id"]] != b["document_id"]])
    # Issue #225: the lab and the kommune page must agree on which sections a service area rests on. A service area's linked
    # section is one its service types are read from, or the link says why not; a reason on a section that is among them is stale.
    if "service_area_link" in build.tables:
        read_from: dict[str, set[str]] = {}
        for row in own_types:
            if row["service_area_id"]:
                read_from.setdefault(row["service_area_id"], set()).update(b["section_id"] for b in own_bases if b["service_type_id"] == row["id"] and b["section_id"])
        build.check_none("services: a service area's linked section is one its service types are read from, or the link says why not",
                         sorted(f"{r['service_area_id']} {r['section_id']}" for r in build.rows("service_area_link") if r["service_area_id"] in read_from
                                and (r["section_id"] in read_from[r["service_area_id"]]) == bool(r["outside_service_types"])))
    build.check_none("services: every service type has a description row", sorted({r["id"] for r in own_types} - {r["service_type_id"] for r in descriptions}))
    build.check_none("services: every description names its source: a section of this build for each passage, or a page of a public body",
                     [r["service_type_id"] for r in descriptions if r["source_type"] not in ("law", "public_body", "model")
                      or any(not p["text"] or not (p["section_ids"] or "source" in p) or not set(p["section_ids"]) <= set(sections) for p in r["passages"])])
    build.check_none("services: a public body's words stand with its name, the document and an address of its own, and nothing else does",
                     [r["service_type_id"] for r in descriptions for p in r["passages"] if ("source" in p) != (r["source_type"] == "public_body")
                      or ("source" in p and not (p["source"]["issuer"] and p["source"]["document_title"] and p["source"]["url"].startswith(BODY_ADDRESS[p["source"]["input"]])))])
    build.check_none("services: every description is unreviewed, and names a model's text only when a model wrote it, with no words of it here",
                     [r["service_type_id"] for r in descriptions if r["review_status"] != REVIEW_STATUS
                      or (r["source_type"] != "public_body" and ((r["source_type"] == "model") != bool(r["model_text_id"]) or (r["model_text_id"] and r["passages"])))])
    shown = [r for r in descriptions if r["source_type"] == "law" and r["passages"]]
    from_law = sum(r["source_type"] == "law" for r in descriptions)
    build.check("services: the descriptions stand in this build's law", len(shown) >= FEWEST_DESCRIPTIONS, f"{len(shown)} of {from_law} from the law have text; at least {FEWEST_DESCRIPTIONS}")
    build.check_none("services: no service type is there twice", [k for k, n in Counter(r["id"] for r in type_rows).items() if n > 1])
    build.check("services: the catalogue was read whole", len(service_rows) >= FEWEST_SERVICES, f"{len(service_rows)} services; at least {FEWEST_SERVICES}")
    build.check_none("services: no catalogue service is there twice", [k for k, n in Counter(r["id"] for r in service_rows).items() if n > 1])
    build.check_none("services: a registered service is tied to a service type of this build",
                     [f"{r['catalogue_service_id']} {r['service_type_id']}" for r in tie_rows if r["service_type_id"] not in known])
    build.check_none("services: every tie from a registered service to a service type is curated and unreviewed",
                     [f"{r['catalogue_service_id']} {r['service_type_id']}" for r in tie_rows if (r["link_class"], r["review_status"]) != ("curated", "unreviewed")])
    build.check_none("services: a registered service without a service type has a known reason, or is not read",
                     [r["id"] for r in service_rows if r["project_reading"] == "left_out" and r["left_out_reason"] not in LEFT_OUT_REASONS])
    # The catalogue's own legal bases are shown only through the forms the build already has; one that states a basis and is no form would be lost.
    build.check_none("services: every catalogue service that states a legal basis is a form of this build, when the build has forms",
                     [r["id"] for r in service_rows if forms and r["legal_bases_stated"] and not r["form_id"]])
    of_kommuner = [r for r in service_rows if r["authority_form"] == KOMMUNE_FORM]
    has_section = {b["service_type_id"] for b in basis_rows if b["section_id"]}
    build.notes["services"] = {
        "registered_by_kommuner": {
            "services": len(of_kommuner), "kommuner": len({r["authority_organisation_number"] or r["authority_name"] for r in of_kommuner}),
            "with_a_service_type": sum(r["project_reading"] == "service_type" for r in of_kommuner), "left_out": sum(r["project_reading"] == "left_out" for r in of_kommuner),
            "not_read": sum(r["project_reading"] == "not_read" for r in of_kommuner),
            "left_out_by_reason": dict(Counter(r["left_out_reason"] for r in of_kommuner if r["left_out_reason"])),
            "that_reach_a_section": len({r["catalogue_service_id"] for r in tie_rows if r["service_type_id"] in has_section}),
            "service_types_with_one": len({r["service_type_id"] for r in tie_rows}),
        },
        "descriptions": {"from_the_law": len(shown), "from_a_public_body": sorted(r["service_type_id"] for r in descriptions if r["source_type"] == "public_body"),
                         "left_to_a_model": sum(r["source_type"] == "model" for r in descriptions),
                         "without_text": sorted(r["service_type_id"] for r in descriptions if r["source_type"] == "law" and not r["passages"]),
                         "left_out": sorted(([r["service_type_id"], x["ref"], x["reason"]] for r in descriptions for x in r["left_out"]), key=str), "reviewed": 0},
        "service_types": len(type_rows), "by_level": dict(Counter(r["level"] for r in type_rows)), "reviewed": 0,
        "written_by": dict(sorted(Counter(f"{r['generated_by']['model']} {r['generated_by']['version']}, {r['drafted']}" for r in type_rows).items())),
        "legal_bases": len(basis_rows), "legal_bases_not_in_build": sum(1 for b in basis_rows if not b["in_build"]),
        "sections_with_a_service_type": len({b["section_id"] for b in basis_rows if b["section_id"]}),
        "laws_with_a_service_type": len({b["document_id"] for b in basis_rows if b["in_build"] and b["document_id"].startswith("law:")}),
        "regulations_with_a_service_type": len({b["document_id"] for b in basis_rows if b["in_build"] and b["document_id"].startswith("forskrift:")}),
        "by_role": dict(Counter(b["role"] for b in basis_rows)),
        "sections_tied_through_chapter_or_document": {
            "sections": len({r["section_id"] for r in section_tie_rows}), "documents": len({r["document_id"] for r in section_tie_rows}),
            "sections_with_any_service": len({r["section_id"] for r in section_tie_rows} | {b["section_id"] for b in basis_rows if b["section_id"]}),
            "places_not_in_this_build": sorted(ties_gone)},
        "catalogue_services": len(service_rows), "catalogue_services_that_state_a_legal_basis": sum(1 for r in service_rows if r["legal_bases_stated"]),
        "catalogue_bodies": len({r["authority_name"] for r in service_rows if r["authority_name"]}),
        "catalogue_services_left_out": {"services": len(unnamed), "reason": NO_BODY_NAME,
                                        "ids": sorted(r["id"] for r in unnamed),
                                        "organisation_numbers": sorted({a["id"] for r in unnamed for a in r.get("competent_authority") or [] if a.get("id_scheme") == "no-orgnr" and a.get("id")})},
        "what_is_not_here": "a full list of the services of kommuner; review by a person who knows the field; a legal basis for a catalogue service that states none; "
                            "contact points; who reviewed an entry",
    }
