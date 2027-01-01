"""No person in a build or in an exported file, no small count of readers, no protected trait (issue #258, failure mode F-17).

Three rules, held by hard checks in two places: over every table when a build is written (``Build.write``), and over
every file of the folder when it is exported (``export``). Neither place is asked for by a step, so a new table or a
new file cannot forget them. A finding stops the publication.

1. **No field about a person** unless ``NAMED`` says, for that table or file, what the field names. A field is known by
   the words of its name (``first_name``, ``birth_date``, ``email``, ``message``). The contract holds the same list,
   and a test holds the two together. The values are read too: a Norwegian national id is found by its check digits
   wherever it stands, and an e-mail address stands only in the places ``ADDRESSES`` names. ``OWN_ADDRESS`` is the one
   address a person has chosen to publish about themselves.
2. **No small count of readers.** What comes from telemetry or from readers' reports is written with ``cell`` or
   ``cells``: a count below ``SMALLEST_CELL`` is "under 10". The check finds what comes from readers by the words of the
   table's, input's, file's or field's name, and there takes only counts of at least that size, "under 10", and short
   codes, so that a reader's own words are never published either.
3. **No protected trait** (nationality, ethnicity, health, religion and the others in ``TRAITS``) is a field, or is
   listed under ``features`` as something a model reads. ``INVENTED_TRAITS`` names the only exceptions: four
   fields in the demos' invented test cases, which the owner said yes to on 28 December 2026. What a model reads has none.

What the checks cannot see: a person's name in a field whose name says something else, and a list without field names
(``data/documents.json``), whose values come from tables that are checked by name. A new source is still read by a person.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
from collections.abc import Iterable, Iterator, Mapping
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from law_graph_agent.private_persons import ELEVEN_DIGITS, is_national_id

from .people import without_people
from .tvilling import named

SMALLEST_CELL = 10
FORMS_WORDS = ("table form_preview", "data/form_previews.json", "data/form_preview/*.json", "tvilling/skj-*.json")  # the words of a form, which can say who to ask: read for names too
MANY_FILES = 1000  # a folder with fewer is read by one process
SMALL = f"under {SMALLEST_CELL}"

# Words in a field's name that say it is about a person. A phrase is words next to each other.
PERSON = (
    "firstname", "lastname", "first name", "last name", "fullname", "full name", "surname", "username", "user name", "fornavn", "etternavn",
    "person", "persons", "personal", "people",
    "birth", "birthdate", "birthday", "born", "dob", "fodselsdato", "fodselsar", "fodt", "fodselsnummer", "personnummer", "fnr", "ssn", "national id", "passport",
    "gender", "sex", "kjonn",
    "address", "adresse", "street", "postcode", "email", "mail", "epost", "e post", "phone", "telephone", "mobile", "telefon", "mobil", "contact", "kontakt",
    "ip", "user agent", "useragent", "user id", "userid", "reader id", "visitor id", "device", "cookie", "fingerprint", "latitude", "longitude",
    "sender", "author", "signed by", "signature", "submitted by", "reviewed by", "reviewer", "avsender", "forfatter",
)
# Words that say so only when the field holds text: ``names: 3`` is a count, ``name: "…"`` names someone or something.
WORDS = ("name", "names", "navn", "message", "messages", "comment", "comments", "free text", "freetext", "fritekst", "melding", "kommentar", "tilbakemelding", "innspill")
# A field whose whole name is one of these says who somebody at a public body is. Only the whole: ``barn-per-saksbehandler`` is a figure.
ROLES = ("saksbehandler", "saksbehandlar", "saksansvarlig", "kontaktperson", "behandlet av", "caseworker", "case worker", "case handler")
TRAITS = (
    "nationality", "citizenship", "nasjonalitet", "statsborgerskap", "ethnicity", "ethnic", "etnisitet", "etnisk", "race", "country of birth", "fodeland", "landbakgrunn",
    "immigrant", "innvandrer", "health", "diagnosis", "diagnose", "disability", "disabled", "helse", "helsetilstand", "funksjonsnedsettelse",
    "religion", "religious", "faith", "livssyn", "tro", "sexual", "sexuality", "orientation", "seksuell", "political", "politisk", "trade union", "union member", "union membership", "fagforening",
)
# Words that say a table, an input, a file or a field holds what readers did or wrote.
READERS = (
    "telemetry", "telemetri", "usage", "feedback", "tilbakemelding", "tilbakemeldinger", "reader", "readers", "leser", "lesere", "lesning", "lesninger",
    "visitor", "visitors", "visit", "visits", "besok", "besokende", "view", "views", "pageview", "pageviews", "visning", "visninger", "sidevisning", "sidevisninger",
    "sessions", "okter", "hits", "click", "clicks", "klikk", "downloads", "nedlastinger",
)
FEATURES = {"feature", "features"}  # where a model or a method lists what it reads

# (table or file, field) -> what it names. The contract has the same rows, under "Fields that could be about a person".
_BODY = "the public body that owns the form or is responsible for the service"
_MANAGES = "the public body that manages a reporting duty"
_REPORTS_AT = "the web address where a reporting duty is met"
_KOMMUNE = "a kommune, by SSB's name for it"
_HOW_MANY = "how many people in the whole country, by SSB, or SSB's own names for the kinds of household"
_WEB = "the web address of the form"
_COMMENT = "a directorate's own comment to a section, from its published rundskriv"
_MADE_UP = "a figure for a made-up person, whose id says so"
_ON_MAP = "a kommune, a school, a nursing home or a place on the map, as the public register writes it"
_PROJECT = "the project itself, as the feed's author"
_AUTHORITY = "a public body, or a class of them such as \"Kommune (hver for sitt område)\", that Regel-IDE's catalogue names as competent for a service"
_POINT = "a point of the checklists for building permits, in the publisher's words"
_OWNS_POINT = "the public body that owns a checklist point: DiBK, KOSTRA or a kommune"
_INVENTED = "a figure, a date or a yes or no in an invented test case of a demo, about nobody"
_APP = "where a form in Altinn, or the definition its owner publishes, is opened"
NAMED: dict[tuple[str, str], str] = {
    ("table catalogue_service", "authority_name"): _BODY,
    ("data/catalogue_services.json", "authority_name"): _BODY,
    ("data/service_types.json", "authority_name"): _BODY,
    ("data/service_types/*.json", "authority_name"): _BODY,
    ("data/section_services.json", "authority_name"): _BODY,
    ("table form", "owner_name"): _BODY,
    ("data/forms.json", "owner_name"): _BODY,
    ("data/form_links.json", "owner_name"): _BODY,
    ("data/changed_sections.json", "owner_name"): _BODY,
    ("data/changed_sections/*.json", "owner_name"): _BODY,
    ("table form", "web_address"): _WEB,
    ("data/forms.json", "web_address"): _WEB,
    ("table form_preview", "web_address"): _APP,
    ("table form_preview", "definition_address"): _APP,
    ("data/form_previews.json", "web_address"): _APP,
    ("data/form_previews.json", "definition_address"): _APP,
    ("data/form_preview/*.json", "web_address"): _APP,
    ("data/form_preview/*.json", "definition_address"): _APP,
    ("table kor_duty", "owner_name"): _MANAGES,
    ("data/kor_duties.json", "owner_name"): _MANAGES,
    ("table kor_duty", "web_address"): _REPORTS_AT,
    ("data/kor_duties.json", "web_address"): _REPORTS_AT,
    ("table service_area_cost_kommune", "region_name"): _KOMMUNE,
    ("table kommune_key_figure", "region_name"): _KOMMUNE,
    ("table kommune_population", "region_name"): _KOMMUNE,
    ("table kommune_buildings", "region_name"): _KOMMUNE,
    ("table kommune_earlier_number", "region_name"): _KOMMUNE,
    ("table kommune_earlier_number", "old_name"): _KOMMUNE,
    ("data/kommune/*.json", "old_name"): _KOMMUNE,
    ("table robek_kommune", "region_name"): _KOMMUNE,
    ("table topic_figure_kommune", "region_name"): _KOMMUNE,
    ("data/topics/*.json", "region_name"): _KOMMUNE,
    ("data/kommune_topics/*.json", "region_name"): _KOMMUNE,
    ("data/kommune_topics/*.json", "old_name"): _KOMMUNE,
    ("table state_grant_kommune", "region_name"): _KOMMUNE,
    ("data/kommune/*.json", "region_name"): _KOMMUNE,
    ("data/country.json", "region_name"): _KOMMUNE,
    ("data/farekart.json", "name"): _ON_MAP,
    ("data/farekart/*.json", "name"): _ON_MAP,
    ("data/farekart/*.json", "names"): _ON_MAP,
    ("data/kommuner.json", "region_name"): _KOMMUNE,
    ("data/service_areas.json", "region_name"): _KOMMUNE,
    ("table service_production_kommune", "region_name"): _KOMMUNE,
    ("data/service_production/*.json", "region_name"): _KOMMUNE,
    ("table local_regulation", "kommune_name"): "a kommune, by the name Norsk Lovtidend's header gives it in \"Gjelder for\"",
    ("table section_kostra_indicator_kommune", "region_name"): _KOMMUNE,
    ("data/section_kostra_indicators.json", "region_name"): _KOMMUNE,
    ("table rundskriv_comment", "comment"): _COMMENT,
    ("data/doc/*.json", "comment"): _COMMENT,
    ("data/build.json", "section_comments"): "the caveats and the class of statement for a directorate's comments",
    **{(place, field): what for place in ("table service_build_basis", "data/build_basis/*.json") for field, what in
       {"born": _MADE_UP + ", so that siblings can be put in order", "personal_income": _MADE_UP + ", in a test case"}.items()},
    ("data/explore.json", "name"): "a law, a regulation or a service type",
    ("data/pyramid.json", "name"): "a law, a regulation, a published guidance document, a service type, a form, or a broad group such as pupils or kommuner",
    ("data/pyramid.json", "owner_name"): _BODY,
    ("data/pyramid_picture.json", "names"): "a law or a regulation",
    ("table regelide_kommune_form", "name"): "a form on a kommune's own site, by the name the link to it has",
    ("data/kommune_local/*.json", "name"): "a form on a kommune's own site, by the name the link to it has",
    ("data/kommune_local/*.json", "kommune_name"): "a kommune, by the name Norsk Lovtidend's header gives it in \"Gjelder for\"",
    ("data/section_local/*.json", "kommune_name"): "a kommune, by the name Norsk Lovtidend's header gives it in \"Gjelder for\"",
    ("table regelide_service", "name"): _AUTHORITY,
    ("data/regelide_services.json", "name"): _AUTHORITY,
    ("table checklist_point", "name"): _POINT,
    ("data/building_checklists.json", "name"): _POINT,
    ("table checklist_point", "owner_name"): _OWNS_POINT,
    ("data/building_checklists.json", "owner_name"): _OWNS_POINT,
    ("demo/*/tests.json", "birth"): _INVENTED,
    ("demo/*/tests.json", "personal_income"): _INVENTED,
    ("demo/*/tests.json", "named_by_person"): _INVENTED,
    ("tvilling/data.json", "names"): "groups of services that a kommune spends money on",
    ("tvilling/landet.json", "name"): "a figure about the whole country, a theme, or one of the three ways to see it",
    ("tvilling/lag-kabel.json", "name"): "a power link between Norway and another country",
    ("tvilling/lag-ref.json", "name"): "a series of figures, such as the electricity made each year",
    **{("tvilling/life.json", field): _HOW_MANY for field in ("birth", "born", "fodt")},
    ("feed/changes.xml", "author"): _PROJECT,
    ("feed/changes.xml", "name"): _PROJECT,
    ("feed/changes-with-forms.xml", "author"): _PROJECT,
    ("feed/changes-with-forms.xml", "name"): _PROJECT,
}
# (file, field) that may bear the name of a protected trait: the demos' test cases, which are invented and about nobody. The owner's decision of
# 28 December 2026. The contract has the same rows; a new one needs a new decision.
INVENTED_TRAITS = {("demo/*/tests.json", field): _INVENTED for field in ("health", "healthDoc", "healthEnd", "healthOpen")}
# (file, field) whose value is a map from a value of the data to a count, so that its keys are not names of fields: a
# rundskriv's slug may say "helse". The map's own name is still judged, and so is what stands under each key.
KEYED_BY_DATA = {("data/build.json", field) for field in ("by_basis", "by_chain_level", "by_change", "by_issuer_level", "by_kind_of_duty", "by_level", "by_origin", "by_place_read", "by_reading", "by_relation", "by_role", "by_rundskriv", "by_status", "by_timing")}
# /tvilling/ (issue #1153) has maps from an id to what is said of it: a figure's id (``m``, ``o``), a group of the budget (``ain``, ``g``), a ministry (``depadm``), a service (``cost``) and a demo (``demo``).
TVILLING_MAPS = {("tvilling/data.json", "m"), ("tvilling/data.json", "ain"), ("tvilling/data.json", "depadm"), ("tvilling/km.json", "o"), ("tvilling/budsjett.json", "g"), ("tvilling/kom.json", "cost"), ("tvilling/win.json", "demo")}
KEYED_BY_DATA |= TVILLING_MAPS
# Where an e-mail address may stand: the words of an official text, kept as its publisher writes them. Regulations give the
# mailboxes a report is to be sent to.
_FORM = "the purpose of a form and what it asks for, as Oppgaveregisteret writes it"
_LAW = "the text of a law or a regulation, as Lovdata publishes it"
_LAW_BEFORE = "the text of a law or a regulation, as Lovdata published it before it changed"
ADDRESSES: dict[str, str] = {
    "table section": _LAW,
    "table outside_text": _LAW,
    "table reference": _LAW,
    "table section_change": _LAW,
    "table regulation_change_note": _LAW,
    "data/doc/*.json": _LAW + ", and a directorate's comments to it",
    "data/outside_text/*.json": _LAW,
    "data/explore.json": _LAW,
    "data/build_basis/*.json": _LAW,
    "data/build_basis/*.md": _LAW,
    "data/section_history.json": _LAW_BEFORE,
    "data/section_versions/*.json": _LAW_BEFORE,
    "data/earlier_law/*.json": _LAW_BEFORE,
    "table duty_candidate": _LAW,
    "data/duties.json": _LAW,
    "table duty_service": _LAW,
    "data/duty_services.json": _LAW,
    "table more_duty": _LAW,
    "data/more_duties.json": _LAW,
    "data/more_duties/*.json": _LAW,
    "table kor_duty": "the purpose of a reporting duty, as Kommunalt rapporteringsregister writes it",
    "data/kor_duties.json": "the purpose of a reporting duty, as Kommunalt rapporteringsregister writes it",
    "table reporting_duty": _LAW,
    "data/reporting_duties.json": _LAW,
    "table supervision_power": _LAW,
    "data/supervision_powers.json": _LAW,
    "table rule_power": _LAW,
    "table outdated_reference": _LAW,
    "table form_basis_repeal": _LAW,
    "table form_link_cause": _LAW,
    "data/form_links.json": _LAW,
    "data/outdated_references.json": _LAW,
    "data/outdated_references/*.json": _LAW,
    "table rule_fault": _LAW + " or a circular, and the names of public bodies in it",
    "data/rule_faults.json": _LAW + " or a circular, and the names of public bodies in it",
    "data/rule_faults/*.json": _LAW + " or a circular, and the names of public bodies in it",
    "table state_demand": _LAW + ", and a proposition",
    "table coming_demand": "a consultation paper, a bill, a decision of Stortinget or a budget document",
    "data/state_demands.json": _LAW + ", a proposition, a consultation paper or a decision of Stortinget",
    "table rundskriv_comment": "a directorate's published comments to a law",
    "table form": _FORM,
    "data/forms.json": _FORM,
    "tvilling/t-*.json": _LAW,
    "tvilling/six.json skjema": _FORM,
    # The same official texts on the ordinary pages (plainpages.py), which are made from the files above and hold no other.
    "les/dokument/*.html": _LAW,
    "les/tjeneste/*.html": _LAW,
    "les/skjemaer/*.html": _FORM,
    "les/utdaterte-henvisninger*.html": _LAW,
    "les/mulige-feil*.html": _LAW + " or a circular, and the names of public bodies in it",
    "les/rapportering.html": "the purpose of a reporting duty, as Kommunalt rapporteringsregister writes it",
    # The Markdown twin of each of those pages, made from the page itself (issue #1331): the same words, so the same addresses.
    "les/dokument/*.md": _LAW,
    "les/tjeneste/*.md": _LAW,
    "les/skjemaer/*.md": _FORM,
    "les/utdaterte-henvisninger*.md": _LAW,
    "les/mulige-feil*.md": _LAW + " or a circular, and the names of public bodies in it",
    "les/rapportering.md": "the purpose of a reporting duty, as Kommunalt rapporteringsregister writes it",
}
# One file and the one address that may stand in it. The project's owner chose to give their own, for the contact window of /tvilling/, on
# 28 December 2026: "her er også kontakt info med min mail". Rule 3 of AGENTS.md lets a person choose to be named. Any other address in that
# file, and this one in any other file, still stops the publication. A new row needs the word of the person it belongs to.
# The page in English got the same row on 30 December 2026, the owner's words as QA relayed them from its chat: "add my contact info in the
# English version as well. I want us to go global."
_OWNER = "DanielsenDigital@gmail.com"
OWN_ADDRESS = {"tvilling/index.html": _OWNER, "tvilling/en.html": _OWNER}

SIX_PURPOSE = 7  # the place of the purpose in a row of ``skjema`` in tvilling/six.json

_FOLD = str.maketrans({"ø": "o", "æ": "ae", "å": "a"})
_WORDS = re.compile(r"[a-z]+")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_FIELD = re.compile(r"[A-Za-zÆØÅæøå][\wæøå -]*")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_WORD_FILE = re.compile(r"[wo]-[a-z0-9æøå_]{1,3}\.json")
_NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")
_CODE = re.compile(r"[a-z0-9æøå][a-z0-9æøå_:.-]{0,59}")


def cell(count: int) -> int | str:
    """A count of readers as it may be published: the count, or "under 10". Zero is "under 10" too, since it also tells."""
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError(f"a count is a whole number from zero up, got {count!r}")
    return count if count >= SMALLEST_CELL else SMALL


def cells(counts: Mapping[str, int]) -> dict[str, Any]:
    """A split of a count of readers. The total is given only when no cell is hidden: with it, a hidden cell could be worked out."""
    written = {key: cell(count) for key, count in counts.items()}
    hidden = SMALL in written.values()
    return {"cells": written, "total": None if hidden else cell(sum(counts.values()))}


def _spaced(name: str) -> str:
    return " " + " ".join(_WORDS.findall(_CAMEL.sub(" ", name).lower().translate(_FOLD))) + " "


def _matcher(words: Iterable[str]) -> re.Pattern[str]:
    return re.compile(" (?:" + "|".join(sorted(map(re.escape, words), key=len, reverse=True)) + ") ")


_PERSON, _TRAIT, _READER, _WORD = _matcher(PERSON), _matcher(TRAITS), _matcher(READERS), _matcher(WORDS)


def from_readers(name: str) -> bool:
    return bool(_READER.search(_spaced(name)))


def _name_faults(place: str, field: str, holds_text: bool = True) -> Iterator[str]:
    spaced = _spaced(field)
    if _TRAIT.search(spaced) and (place, field) not in INVENTED_TRAITS:
        yield f"{place}: the field {field!r} is a protected trait"
    if (_PERSON.search(spaced) or spaced.strip() in ROLES or holds_text and _WORD.search(spaced)) and (place, field) not in NAMED:
        yield f"{place}: the field {field!r} can be about a person and the contract does not name it"


def _text_faults(place: str, text: str) -> Iterator[str]:
    # What was found is not repeated in the message: a build's log is read by more people than the file.
    if any(is_national_id(m) for m in ELEVEN_DIGITS.findall(text)):
        yield f"{place}: holds a number with the check digits of a national id"
    plain = text
    for _ in range(3 if "%" in text else 0):   # an e-mail address in a link stands as "name%40kommune.no", and once more encoded where a link is inside a link
        plain = urllib.parse.unquote(plain)
    if place not in ADDRESSES and "@" in plain and any(found != OWN_ADDRESS.get(place) for found in _EMAIL.findall(plain)):
        yield f"{place}: holds an e-mail address"


def _reader_faults(place: str, value: Any) -> Iterator[str]:
    if isinstance(value, bool) or value is None or value == SMALL:
        return
    if isinstance(value, (int, float)):
        small = value < SMALLEST_CELL
    else:
        small = bool(_NUMBER.fullmatch(value)) and float(value.replace(",", ".")) < SMALLEST_CELL
        if not _CODE.fullmatch(value):
            yield f"{place}: text from readers, not a count or a code"
    if small:
        yield f"{place}: a count from readers below {SMALLEST_CELL} that is not written {SMALL!r}"


def value_faults(place: str, value: Any, readers: bool = False, field: str = "") -> Iterator[str]:
    """What is wrong in a value and everything in it: names of fields, features of a model, counts and words from readers."""
    if isinstance(value, Mapping):
        for key, inner in value.items():
            if (place, field) not in KEYED_BY_DATA and _FIELD.fullmatch(key):
                yield from _name_faults(place, key, isinstance(inner, str) or isinstance(inner, (list, tuple)) and any(isinstance(i, str) for i in inner))
            if readers and not _CODE.fullmatch(key):
                yield f"{place}: text from readers as the name of a field, not a code"
            yield from value_faults(place, inner, readers or from_readers(key), key)
    elif isinstance(value, (list, tuple)):
        for inner in value:
            yield from value_faults(place, inner, readers, field)
    else:
        if field in FEATURES and isinstance(value, str) and _TRAIT.search(_spaced(value)):
            yield f"{place}: {value!r} is a protected trait and is listed under {field!r}"
        if place in FORMS_WORDS and isinstance(value, str) and without_people(value) != value:
            yield f"{place}: the text of {field!r} names a person"   # who is not said: a build's log is read by more people than the file
        if readers:
            yield from _reader_faults(f"{place}, {field}" if field else place, value)


def table_faults(table: Any, rows: Iterable[Mapping[str, Any]], sources: Iterable[str] = ()) -> Iterator[str]:
    """What is wrong in one table of a build. ``sources`` are the names of its inputs and of who published them."""
    place = f"table {table.name}"
    readers = any(from_readers(name) for name in (table.name, *sources))
    for column in table.columns:
        yield from _name_faults(place, column.name, column.type in ("text", "json"))
    nested = {c.name for c in table.columns if c.type == "json"}
    of_readers = {c.name for c in table.columns if readers or from_readers(c.name)}
    seen: set[str] = set()
    for row in rows:
        found = list(_text_faults(place, "\n".join(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False) for v in row.values() if v is not None)))
        for name in nested | of_readers | (FEATURES & set(row)):
            found += value_faults(place, row.get(name), name in of_readers, name)
        for fault in found:
            if fault not in seen:  # one line per kind of fault and place, however many rows have it
                seen.add(fault)
                yield fault


def place_of(relative: str) -> str:
    """The name one kind of exported file has here: ``data/doc/law-2005-06-17-64.json`` is ``data/doc/*.json``."""
    for folder, prefix in (("data/doc/", ""), ("data/kommune/", ""), ("data/kommune_local/", ""), ("data/service_pages/", ""), ("data/form_preview/", ""), ("data/section_local/", ""), ("data/section_state/", ""), ("data/service_production/", ""), ("data/kostra_functions/", ""), ("data/kommune_topics/", ""), ("data/farekart/", ""), ("data/outside_text/", ""), ("data/outside_links/", ""), ("data/link_status/", ""), ("data/rule_faults/", ""), ("data/outdated_references/", ""), ("data/changed_sections/", ""), ("data/service_types/", ""), ("data/more_duties/", ""), ("data/section_versions/", ""), ("data/earlier_law/", ""), ("data/search/", "w-"), ("data/search/", "s-"), ("data/search/", "o-"), ("data/search/", "t-"), ("data/topics/", "")):
        if relative.startswith(folder + prefix) and relative.endswith(".json"):
            return f"{folder}{prefix}*.json"
    for suffix in (".html", ".md"):  # a plain page and its Markdown twin (issue #1331)
        for folder in ("les/dokument/", "les/tjeneste/", "les/skjemaer/"):
            if relative.startswith(folder) and relative.endswith(suffix):
                return f"{folder}*{suffix}"
        if relative.startswith("les/utdaterte-henvisninger") and relative.endswith(suffix):
            return f"les/utdaterte-henvisninger*{suffix}"
    if re.fullmatch(r"tvilling/t-\d+\.json", relative):
        return "tvilling/t-*.json"
    if re.fullmatch(r"tvilling/skj-\d+\.json", relative):
        return "tvilling/skj-*.json"
    if relative.startswith("demo/") and relative.endswith("/tests.json"):
        return "demo/*/tests.json"
    if relative.startswith("data/build_basis/"):
        return "data/build_basis/*" + Path(relative).suffix
    return relative


def file_faults(path: Path, relative: str) -> Iterator[str]:
    """What is wrong in one file of the exported folder. A file that cannot be read as text is a fault: nothing is published unread."""
    place = place_of(relative)
    try:
        text = path.read_text("utf-8")
    except UnicodeDecodeError:
        yield f"{place}: is not text, so it cannot be checked"
        return
    if relative == "tvilling/six.json":  # one of its lists has the purpose of a form (issue #1153): that column may give an official mailbox, and nothing else in the file
        whole = json.loads(text)
        purposes, whole["skjema"] = [row[SIX_PURPOSE] for row in whole["skjema"]], [row[:SIX_PURPOSE] + row[SIX_PURPOSE + 1:] for row in whole["skjema"]]
        yield from _text_faults("tvilling/six.json skjema", "\n".join(p for p in purposes if p))
        yield from _text_faults(place, json.dumps(whole, ensure_ascii=False))
    else:
        yield from _text_faults(place, text)
    if path.suffix == ".json":
        value = json.loads(text)
        if re.fullmatch(r"tvilling/lag-[a-z]+\.json", relative) and named.names_somebody(relative, value):
            yield f"{place}: a place on the map has somebody's name"
        # The word index: its names of fields are the words of the law, each with the numbers of the sections it stands in,
        # and in the list of its files the first letters of a word ("ip", "tro"), each with the name of a file or nothing.
        if place in ("data/search/w-*.json", "data/search/o-*.json") and all(isinstance(found, list) and all(isinstance(n, int) for n in found) for found in value.values()):
            return
        if place in ("data/search/index.json", "data/search/outside.json") and all(name is None or _WORD_FILE.fullmatch(name) for name in value["files"].values()):
            value = {**value, "files": None}
        yield from value_faults(place, value, from_readers(relative))
    elif path.suffix == ".xml":
        for element in ElementTree.fromstring(text).iter():
            for name in (element.tag.rpartition("}")[2], *(a.rpartition("}")[2] for a in element.attrib)):
                yield from _name_faults(place, name)


def folder_faults(folder: Path) -> list[str]:
    """What is wrong in the exported folder, every file of it read: each fault once, in order. A large folder is read by one process per processor."""
    files = [(path, path.relative_to(folder).as_posix()) for path in folder.rglob("*") if path.is_file()]
    processors = os.cpu_count() or 1
    if len(files) < MANY_FILES or processors < 2:
        return sorted({fault for file in files for fault in _faults_of(file)})
    with ProcessPoolExecutor(processors) as pool:
        return sorted({fault for faults in pool.map(_faults_of, files, chunksize=32) for fault in faults})


def _faults_of(file: tuple[Path, str]) -> list[str]:
    return list(file_faults(*file))
