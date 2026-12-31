"""Consultations and committee hearings: what is open for input, and which of it may concern a kommune (issues #121, #162).

Two sources, each its own table. Stortinget's data service lists the hearings of its committees, with the cases and the
deadline. The RSS feed of regjeringen.no gives the 100 newest consultations of the ministries, with a short text and **no
deadline**. In its place the build can be given the site's own list of consultations as a person saved it in a browser, with
the ministry, the deadline and the status (issue #576). Neither is asked who took part or answered, so no person and no organisation is in the tables.

**Open or closed is not in the build.** A build is read for days after it was made, so the page compares the deadline with
the reader's own clock. Stortinget's word for the state is kept as written; it is not always kept up to date. The day Stortinget's lists were
read is ``retrieved_at`` of the input, and every page that lists the hearings says it (issue #881).

**What may concern a kommune is this project's own reading, and unreviewed.** Three signs are looked for in the title and
the short text, and each is given with the words it rests on:

* the words name kommuner or fylkeskommuner,
* they name a law of the build with at least ``DUTY_SECTIONS`` sections the duty readers marked for a kommune (issue #776:
  a section marked for the fylkeskommune alone is not counted); a law with fewer is given too, but says little: the penal
  code has a section that names kommuner,
* they hold a word for something the project's draft list has as a service of kommuner (``SUBJECTS``).

A title is short, so a row without a sign can still concern kommuner. The page says so, and shows every row.

**The acts the words name** (``laws``) are laws and, since issue #1272, central regulations: by a short name
("kringkastingsforskriften"), by a whole title that ends where the words do, or by day and number ("forskrift 16. desember
2021 nr. 3738"). A name more than one act has ties none. A row with no act says why in ``untied_because``, read from the
words alone (``UNTIED``); that reading ties nothing.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ogl_ontology.ids.citation import _CHANGES_ANOTHER, cite_names, other_spellings

from ..build import Build
from ..tables import Column, Table

HEARINGS, CONSULTATIONS = "storting_hearings", "ministry_consultations"
COVERS = "the records, in the file's order, without the time of each fetch"
HEARING_URL = "https://www.stortinget.no/no/Hva-skjer-pa-Stortinget/Horing/horing/?h={}"
DUTY_SECTIONS = 10
FEWEST_HEARINGS = 50   # a session has some hundred; the build reads the one before the current whole

# Names of a ministry and of a committee that hold "kommunal" and say nothing of what the matter is about.
_BODIES = re.compile(r"\bkommunal- og [a-zæøå]+(?:departement|komit[eé])\w*", re.IGNORECASE)
_KOMMUNE = re.compile(r"(?<!\w)(?:(?:fylkes)?kommun\w*|fylkesting\w*)", re.IGNORECASE)
# Upper secondary school is the fylkeskommune's (issue #1188), so «skole» and «elever» said of it are not words for grunnskole.
_UPPER = r"(?:videregående|vidaregåande)"
_NOT_UPPER_PUPILS = rf"(?!(?: (?:i|på|ved))?(?: den)? {_UPPER} )"
# A word for a service -> the service type of the project's draft list it belongs to. A word is matched from its start.
SUBJECTS: tuple[tuple[str, str], ...] = (
    (r"(?:privat)?barnehage\w*", "service_type:barnehageplass"),
    (rf"(?<!videregående )(?<!vidaregåande )(?:grunn)?skole(?:n|ne|r|ene|miljø\w*|dag\w*)?|grunn- og(?= {_UPPER} )|grunnskule\w*|leksehjelp\w*|smågruppe\w*"
     rf"|(?:skoleelev\w*|elev(?:er|ene|ane|ar)?){_NOT_UPPER_PUPILS}", "service_type:grunnskoleopplaering"),
    (r"skolefritidsordning\w*|sfo", "service_type:skolefritidsordning"),
    (rf"{_UPPER} (?:opplæring(?:a|en)?|skole(?:n|ne|r|ene)?|skul(?:e|en|er|ar|ane))", "service_type:videregaaende-opplaering"),
    (r"eldreomsorg\w*|hjemmetjeneste\w*|omsorgstjeneste\w*", "service_type:helse-og-omsorgstjenester-i-hjemmet"),
    (r"sykehjem\w*|sjukeheim\w*", "service_type:plass-i-sykehjem"),
    (r"pårørende\w*|pårørande\w*", "service_type:stoette-til-paaroerende"),
    (r"fastlege\w*", "service_type:fastlege"),
    (r"legevakt\w*", "service_type:legevakt-og-oyeblikkelig-hjelp"),
    (r"helsestasjon\w*|skolehelsetjeneste\w*|barsel\w*", "service_type:helsestasjon-og-skolehelsetjeneste"),
    (r"tannhelse\w*", "service_type:tannhelsetjeneste"),
    # Not «barnebolig» (issue #1259): it is a health and care service, not a barnevern one (Dokument 8:68 S (2026–2027) sets
    # «barne- og avlastningsboliger» against «barnevernsinstitusjoner»), and no service type of the draft list is it.
    (r"barnevern\w*", "service_type:barnevernstiltak"),
    (r"krisesenter\w*|krisesentre\w*", "service_type:krisesenter"),
    (r"rusmiddel\w*|rusmidler", "service_type:tjenester-til-personer-med-rusmiddelproblemer"),
    (r"bostøtte\w*", "service_type:bistand-til-bolig"),
    (r"sosialhjelp\w*", "service_type:oekonomisk-stoenad"),
    (r"introduksjonsprogram\w*|integrering\w*", "service_type:introduksjonsprogram"),
    (r"(?:folke)?bibliotek\w*", "service_type:folkebibliotek"),
    (r"renseanlegg\w*|avløp\w*|nitrogenrensing\w*|drikkevann\w*", "service_type:vann-og-avloep"),
    (r"husholdningsavfall\w*", "service_type:husholdningsavfall-og-slam"),
    (r"brannvesen\w*|feiing", "service_type:brannvesen-og-feiing"),
    (r"byggesak\w*|plan- og bygningslovgivning\w*", "service_type:byggesaksbehandling"),
    (r"skjenkebevilling\w*|skjenking\w*", "service_type:skjenkebevilling"),
)
_SUBJECTS = [(re.compile(rf"(?<![\w-])(?:{words})(?![\w-])", re.IGNORECASE), service) for words, service in SUBJECTS]
SIGNS = ("kommune_words", "service_words", "laws")

# The acts a text is read for, and the word a name of each must hold: the laws, and the central regulations (issue #1272).
_ACT_WORD = {"law": r"lov(?:en|a)?\b", "forskrift": r"forskrift(?:en|a)?\b"}
# A whole title, "forskrift om utdanningsstøtte", is the start of other titles too ("... for undervisningsåret 2026–2027"), and the
# rest may be an act the build does not have. So it names its act only where the words end with it: at the end, at a sign, before
# "og" and the next act, or with the s of the genitive ("lov om militær politimyndighets anvendelse"). A short name, "kringkastingsforskriften", is whole by itself.
_TITLE_START = re.compile(r"(?:lov|forskrift(?:er)?) (?:om|til|for)\b", re.IGNORECASE)
_TITLE_END = r"(?=s(?![\w-])|\s*(?:$|[·–—,.;:()\[\]-]|og (?:lov|forskrift)\w*\b|mv\b|m\.m\b))"


def _names(names: Iterable[str]) -> re.Pattern[str] | None:
    """One pattern for the names, the longest first, each a whole word; a whole title also ends where the words do (``_TITLE_END``)."""
    longest_first = sorted(set(names), key=lambda n: (-len(n), n))
    parts = [re.escape(n) + (_TITLE_END if _TITLE_START.match(n) else "") for n in longest_first]
    return re.compile(rf"(?<![\w-])({'|'.join(parts)})s?(?![\w-])", re.IGNORECASE) if parts else None


_MONTHS = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
# An act cited by its day and number: "forskrift 16. desember 2021 nr. 3738".
_DATED = re.compile(rf"(?<![\w-])(lov|forskrift)(?:en|a)? (\d{{1,2}})\. ({'|'.join(_MONTHS)}) (\d{{4}}) nr\. ?(\d+)", re.IGNORECASE)

# Why a row names no act of the build (issue #1272), the first that fits. The words are read, and nothing is tied by them.
_UNTIED: tuple[tuple[str, re.Pattern[str] | None], ...] = (
    # a new act: "ny lov om", "forslag til forskrift om", "ny postlov", "forslag til ny psykisk helsevernforskrift"
    ("new_act", re.compile(r"(?<![\w-])(?:(?:forslag|framlegg|utkast) til (?:ny |nye |nytt )?|ny |nye |nytt )(?:[\w-]+ )?\w*(?:lov|lova|loven|forskrift|forskrifta|forskriften|forskrifter)(?![\w-])", re.IGNORECASE)),
    # an act of the EU or the EEA
    ("eu_act", re.compile(r"(?<![\w-])(?:[\w-]*forordning\w*|[\w-]*direktiv\w*|EU|EUs|EU-[\w-]+|EØS\w*|Europakommisjonen\w*)(?![\w-])", re.IGNORECASE)),
    # the name of one act, which no act of the build has in this form
    ("act_not_found", re.compile(r"(?<![\w-])(?:\w+(?:loven|lova|forskriften|forskrifta)|(?:lov|forskrift)(?: \d{1,2}\. \w+ \d{4}(?: nr\. ?\d+)?)? (?:om|til|for|angående))(?![\w-])", re.IGNORECASE)),
    # a field of law or a set of rules, not one act: "plan- og bygningslovgivningen", "regelverket", "lov- og forskriftsendringer"
    ("body_of_law", re.compile(r"(?<![\w-])(?:\w*lovgiving\w*|\w*lovgivning\w*|[\w-]*regelverk\w*|regler|reglene|reglane|reglar|\w*forskriftene|\w*forskrifter|lov-|\w*lovendring\w*|lovverk\w*|\w*lovforslag\w*|forskrifts\w+)(?![\w-])", re.IGNORECASE)),
    # a report, a strategy or a plan sent on consultation
    ("report", re.compile(r"(?<![\w-])(?:NOU|\w*rapport\w*|\w*utredning\w*|\w*strategi\w*|\w*plan|\w*planen|ekspertutval\w*|arbeidsgruppe\w*)(?![\w-])", re.IGNORECASE)),
    ("no_act_named", None),
)
UNTIED = ("name_fits_several", *(cause for cause, _ in _UNTIED))

READING = (
    Column("kommune_words", "json", nullable=False, description="the words in the title and the short text that name kommuner or fylkeskommuner, as written"),
    Column("service_words", "json", nullable=False, description="words for a service of kommuner: word, service_type_id, label, service_area_id (the service area with figures the type belongs to; null where it has none), "
           "kostra_functions (those of the functions the service type names that are in SSB's own list of KOSTRA functions, each with code and SSB's label; empty when none is, "
           "null when the build has no list from SSB), and the model that wrote the service type (generated_by) and the day (drafted)"),
    Column("laws", "json", nullable=False, description="the laws of the build the words name: document_id, as_written, duty_sections (sections the duty readers marked for a kommune, alone or with the fylkeskommune; null without them)"),
    Column("may_concern_kommuner", "boolean", nullable=False, description=f"whether there is a sign: a word of either kind, or a law with at least {DUTY_SECTIONS} sections marked for a kommune"),
    Column("untied_because", description="why laws is empty, read from the words alone and never a tie: name_fits_several (a name there fits more than one act of the build), "
           "new_act (a new law or regulation is proposed), eu_act (an act of the EU or the EEA), act_not_found (an act is named, by a name no act of the build has in that form), "
           "body_of_law (a field of law or a set of rules, not one act), report (a report, a strategy or a plan), no_act_named; null when laws is not empty"),
    Column("review_status", nullable=False, description="unreviewed on every row: the five columns before this are the project's own reading"),
)
STORTING_HEARING = Table(
    name="storting_hearing", sources=(HEARINGS,),
    description="A hearing of a committee in Stortinget, in one of the sessions this build read. Who took part is not read.",
    key=("id",), indexes=(("input_deadline", "id"),),
    columns=(
        Column("id", nullable=False), Column("session", nullable=False), Column("written", "boolean", nullable=False, description="whether input is given in writing only; Stortinget lists an oral hearing on the same case apart"),
        Column("committee"), Column("cancelled", "boolean", nullable=False), Column("state_as_written", description="Stortinget's own word for the state; the deadline says more"),
        Column("input_deadline", description="when input must be in, with the hour"), Column("request_deadline", description="when a request to appear at an oral hearing must be in"),
        Column("start", description="the day of an oral hearing"), Column("cases", "json", nullable=False, description="the cases the hearing is on: case_id, title, reference, url"),
        Column("url", nullable=False, description="the hearing's page at stortinget.no"), *READING))
MINISTRY_CONSULTATION = Table(
    name="ministry_consultation", sources=(CONSULTATIONS,),
    description="A consultation a ministry has sent out, from the feed of regjeringen.no (the 100 newest, without a deadline) or from the site's own list as a person saved it.",
    key=("id",), indexes=(("published", "id"),),
    columns=(Column("id", nullable=False), Column("title", nullable=False), Column("summary", description="the ministry's own short text"),
             Column("published", nullable=False), Column("url", nullable=False, description="the consultation's page at regjeringen.no"),
             Column("ministry", description="the ministry, by the name the source gives today; null from the feed"),
             Column("deadline", description="the last day to answer, as the source gives it; null from the feed"),
             Column("status_as_written", description="the source's own word for the state, kept by hand there; the deadline says more. Null from the feed"),
             Column("list_saved", description="the day the list was saved; a later consultation, or a deadline moved since, is not in it. Null from the feed"), *READING))
TABLES = (STORTING_HEARING, MINISTRY_CONSULTATION)


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    for record in _lines(path):
        digest.update(json.dumps({k: v for k, v in record.items() if k != "provenance"}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


class Reader:
    """The three signs, read from words against the laws and the service types of one build."""

    def __init__(self, documents: Iterable[Mapping[str, Any]], service_types: Iterable[Mapping[str, Any]], duty_sections: Mapping[str, int] | None,
                 functions: Mapping[str, str] | None = None, kinds: Iterable[str] = ("law", "forskrift")) -> None:
        # kinds: the kinds of act read; a step that reads regulations its own way asks for laws alone.
        # functions: SSB's own list of KOSTRA functions, code -> SSB's label (issue #1164); None when the build has none, which is not "none fits".
        # A code the draft service type names and SSB does not list is left out: the key is SSB's list, not the draft.
        self.services = {s["id"]: {"label": s["label"], "service_area_id": s.get("service_area_id"),
                                   "kostra_functions": None if functions is None else [{"code": c, "label": functions[c]} for c in _codes(s) if c in functions],
                                   "generated_by": s["generated_by"], "drafted": s["drafted"]} for s in service_types}
        self.duty_sections = duty_sections
        named: tuple[dict[str, set[str]], dict[str, set[str]]] = (defaultdict(set), defaultdict(set))
        for d in documents:
            word = _ACT_WORD.get(d["kind"]) if d["kind"] in kinds else None
            # A regulation that changes another, delegates under it or brings it into force has that act's name in its own title (issue #1272):
            # "Forskrift om endring i forskrift om kringkasting ... (kringkastingsforskriften)". Read, it would make the name fit two.
            if word is None or (d["kind"] != "law" and _CHANGES_ANOTHER.search(d["title"] or "")):
                continue
            # A title read by the name in round brackets also past a second name in square ones: Lovdata titles Nav-loven "Lov om
            # arbeids- og velferdsforvaltningen (arbeids- og velferdsforvaltningsloven) [Nav-loven]", and Prop. 32 L names the first (issue #1313).
            for rank, names in enumerate(cite_names(d["kind"], d["lov_id"], d["title"], d["short_title"])[:2]):
                for name in names:
                    if re.search(word, name) and len(name) > 6:
                        for spelling in (name, *other_spellings(name)):
                            named[rank][spelling].add(d["id"])
        # A name two acts have says nothing of which is meant, so it names neither. It is kept, so that the row can say why it has no tie.
        found = {**{n: ids for n, ids in named[1].items() if n not in named[0]}, **named[0]}
        self.laws = {n: next(iter(ids)) for n, ids in found.items() if len(ids) == 1}
        self._law = _names(self.laws)
        self._shared = _names(n for n, ids in found.items() if len(ids) > 1)
        self._ids = {i for ids in found.values() for i in ids}

    def _dated(self, text: str) -> dict[str, str]:
        """The acts the text cites by day and number, "forskrift 16. desember 2021 nr. 3738": the number is the act's own, so it is read as
        it stands. A day without a number is not read: more than one act can have it, and the build does not hold every act."""
        found: dict[str, str] = {}
        for m in _DATED.finditer(text):
            kind = "law" if m[1].lower() == "lov" else "forskrift"
            act = f"{kind}:{m[4]}-{_MONTHS.index(m[3].lower()) + 1:02d}-{int(m[2]):02d}-{m[5]}"
            if act in self._ids:
                found.setdefault(act, m[0])
        return found

    def untied_because(self, text: str) -> str:
        """Why the words name no act of the build: the first of ``UNTIED`` that fits. It is read from the words alone and never ties anything."""
        if self._shared and self._shared.search(text):
            return "name_fits_several"
        return next(cause for cause, words in _UNTIED if words is None or words.search(text))

    def read(self, *texts: str | None) -> dict[str, Any]:
        whole = re.sub(r"\s+", " ", " · ".join(t for t in texts if t))
        text = _BODIES.sub(" ", whole)
        named = self._dated(text)
        for match in self._law.finditer(text) if self._law else ():
            named.setdefault(self.laws[match[1].lower()], match[1])
            # A whole title may hold the name of another act: "forskrift om lov om militær politimyndighets anvendelse for Jan Mayen".
            for inner in self._law.finditer(match[1], 1) if _TITLE_START.match(match[1]) else ():
                named.setdefault(self.laws[inner[1].lower()], inner[1])
        kommune_words = sorted({m[0].lower() for m in _KOMMUNE.finditer(text)})
        if self._law:   # "barnehageloven" is the name of a law, and is not read once more as a word for a service
            text = self._law.sub(" ", text)
        services: dict[str, str] = {}
        for pattern, service in _SUBJECTS:
            if service in self.services and (match := pattern.search(text)):
                services[service] = match[0]
        laws = [{"document_id": law, "as_written": name, "duty_sections": None if self.duty_sections is None else self.duty_sections.get(law, 0)} for law, name in named.items()]
        return {
            "kommune_words": kommune_words,
            "service_words": [{"word": word, "service_type_id": service, **self.services[service]} for service, word in services.items()],
            "laws": laws,
            "may_concern_kommuner": bool(kommune_words or services or any((law["duty_sections"] or 0) >= DUTY_SECTIONS for law in laws)),
            "untied_because": None if laws else self.untied_because(whole),
            "review_status": "unreviewed",
        }


def _codes(service_type: Mapping[str, Any]) -> list[str]:
    codes = service_type.get("kostra_functions") or []
    return list(dict.fromkeys(json.loads(codes) if isinstance(codes, str) else codes))


def ssb_functions(build: Build) -> dict[str, str] | None:
    """SSB's own list of KOSTRA functions in this build, code -> SSB's label: the kommuner's (table 12367) and the fylkeskommuner's (12368),
    the kommuner's label first where a code is in both. SSB's groups of functions are left out. None when the build read neither table."""
    tables = [t for t in ("kostra_function", "kostra_function_fylkeskommune") if t in build.tables]
    if not tables:
        return None
    found: dict[str, str] = {}
    for table in tables:
        for row in build.rows(table):
            if row["kind"] == "function":
                found.setdefault(row["code"], row["label"])
    return found


def kommune_duty_sections(build: Build) -> Counter[str] | None:
    """How many sections of each law may put a duty on a kommune: those marked for the fylkeskommune alone are left out, as in the
    table of service areas (``_laws_of_areas`` in api.py). None when the build has no such candidates, which is not none found."""
    if "duty_candidate" not in build.tables:
        return None
    return Counter(r["document_id"] for r in build.rows("duty_candidate") if r["levels"] != "fylkeskommune")


def read_on(path: str | Path) -> str | None:
    """The day Stortinget's lists of hearings were read, in UTC: the earliest among the records. The pages show it, so it is a part of the build."""
    return min((record["provenance"]["retrieved_at"][:10] for record in _lines(path)), default=None)


def run(build: Build, options: Mapping[str, Any]) -> None:
    given = {i.name for i in build.inputs}
    reader = Reader(build.rows("document"), build.rows("service_type") if "service_type" in build.tables else (), kommune_duty_sections(build), ssb_functions(build))
    laws = {d["id"] for d in build.rows("document")}
    tables: dict[str, list[dict[str, Any]]] = {}

    if HEARINGS in given:
        newest: dict[str, dict[str, Any]] = {}
        records = _lines(build.input(HEARINGS).path)
        for record in sorted(records, key=lambda r: r["session"]):
            newest[record["id"]] = record
        tables["storting_hearing"] = [{
            "id": r["id"], "session": r["session"], "written": r["written"], "committee": r["committee"]["name"],
            "cancelled": r["status"] == "avlyst" or r["state_as_written"] == "Avlyst", "state_as_written": r["state_as_written"],
            "input_deadline": r["input_deadline"], "request_deadline": None if r["written"] else r["request_deadline"], "start": None if r["written"] else r["start"],
            "cases": [{"case_id": c["case_id"], "title": c["title"], "reference": c["reference"], "url": c["publication_url"]} for c in r["cases"]],
            "url": HEARING_URL.format(r["source_id"]), **reader.read(*(c["title"] for c in r["cases"])),
        } for r in newest.values()]
        build.add(STORTING_HEARING, tables["storting_hearing"])
        build.check("hearings: Stortinget's lists were read whole", len(newest) >= FEWEST_HEARINGS, f"{len(newest)} hearings; at least {FEWEST_HEARINGS}")
        build.check_none("hearings: every hearing is on a case with a title", [r["id"] for r in tables["storting_hearing"] if not r["cases"] or not all(c["title"] for c in r["cases"])])
    if CONSULTATIONS in given:
        tables["ministry_consultation"] = [{**{k: r[k] for k in ("id", "title", "summary", "published", "url")},
                                            **{k: r.get(k) for k in ("ministry", "deadline", "status_as_written", "list_saved")}, **reader.read(r["title"], r["summary"])}
                                           for r in _lines(build.input(CONSULTATIONS).path)]
        build.add(MINISTRY_CONSULTATION, tables["ministry_consultation"])
        build.check_none("consultations: every address is a page at regjeringen.no without a parameter",
                         [r["id"] for r in tables["ministry_consultation"] if not r["url"].startswith("https://www.regjeringen.no/") or "?" in r["url"]])
    for name, rows in tables.items():
        build.check_none(f"{name}: every reading is unreviewed and names only laws of this build",
                         [r["id"] for r in rows if r["review_status"] != "unreviewed" or any(law["document_id"] not in laws for law in r["laws"])])
        build.check_none(f"{name}: a row without a law or regulation says why, and a row with one does not",
                         [r["id"] for r in rows if (r["untied_because"] is None) == (not r["laws"]) or (r["untied_because"] or UNTIED[0]) not in UNTIED])
        build.notes[name] = {"rows": len(rows), **{f"with_{sign}": sum(bool(r[sign]) for r in rows) for sign in SIGNS},
                             "with_a_sign": sum(r["may_concern_kommuner"] for r in rows), "reviewed": 0,
                             "untied_because": {cause: sum(r["untied_because"] == cause for r in rows) for cause in UNTIED}}
