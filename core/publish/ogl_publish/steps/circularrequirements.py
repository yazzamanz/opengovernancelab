"""What a few circulars ask of a kommune, set under the sections they are about, and whether the law asks for the same (issue #152).

A rundskriv says how a ministry or a directorate reads a law. Some of what it asks of a kommune stands in the law too,
some goes further than the law's words, and some stands nowhere else. Riksrevisjonen's finding is that nobody has an
overview of the whole, and KS has asked for such requirements to be taken away or made advice. This step keeps
requirements that stand in a circular apart from duties in laws and regulations (``duty_candidate``): they are in a table
of their own and never counted with them.

The readings are drafts in ``core/publish/drafts/circular_requirements.jsonl``, given to the build with ``--model-drafts`` as a
file of its own: one requirement a line, of kind ``circular_requirement``, each with its models, its day and ``review_status``. No model is
called here. Two models of Claude read every one:

- the first read the document whole beside the law, copied each requirement word for word (``quote``), wrote in one
  sentence what it asks (``asks``) and said where it stands (``stands_in``), with the law's own words (``law_quote``);
- the second got the quote and the law, not the first one's answer, and said where it stands (``second_reading``).

Where the two do not say the same, the row says so and the portal shows it as open. Three rows were settled afterwards
by looking in the laws the two had not been given, and four were put right after the second reader said that the quote
or the sentence was not faithful; ``settled_by`` names the model.

What a program can check, this step checks: that the law's words still stand in the section, that every section is in the
build, and that each line says who read it and that nobody has reviewed it; a line that does not say so stops the build. That the quote stands in the document was
checked against the document's text when the file was made; the documents are not in the build. Whether a requirement is
lawful is never said here. "The law does not say it" is about the laws the readers held it against, listed in ``DOCUMENTS``.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table

KIND = "circular_requirement"
INPUT = "circular_requirements"
COVERS = "the file, as it is"
READ_ON = "2026-12-22"
STANDS_IN = ("law", "sharper", "circular", "elsewhere")
STRENGTHS = ("skal", "må", "bør", "kan ikke", "kan bare", "måles")
ATTRIBUTION = "Kilde: Arbeids- og velferdsdirektoratet, Kommunal- og moderniseringsdepartementet, Statens helsetilsyn og Helsedirektoratet; lest av KI"
SOCIAL_LAWS = "sosialtjenesteloven, forskrift om kvalifiseringsprogram og kvalifiseringsstønad, forskrift om sosiale tjenester for personer uten fast bopel og forvaltningsloven av 1967"
HEALTH_LAWS = ("helse- og omsorgstjenesteloven, pasient- og brukerrettighetsloven, forvaltningsloven av 1967, deler av kommuneloven og helsepersonelloven, kvalitetsforskriften, verdighetsgarantien, "
               "forskrift om ledelse og kvalitetsforbedring, akuttmedisinforskriften, fastlegeforskriften, forskrift om habilitering og rehabilitering og LAR-forskriften")
KS_REPORT = "https://www.ks.no/contentassets/23d0f3a54a6a43cb86249c8640f71143/fra-tvangstroye-til-handlingsrom---endelig-rapport.pdf"

# ``publisher_url`` is where the publisher has the document, ``read_from`` the copy that was read. A page number is the copy's;
# a document that is web pages has the address of the section's place on them in each line instead (``page_url``).
DOCUMENTS: Mapping[str, Mapping[str, Any]] = {
    "r35-2026": {  # the publisher's page, which a person saved on 23 December 2026: its robots.txt lets no program but search engines ask for it
        "title": "Rundskriv til Lov om sosiale tjenester i arbeids- og velferdsforvaltningen", "number": "R35-00", "kind": "Rundskriv", "issuer": "Arbeids- og velferdsdirektoratet",
        "edition": "2026-12-08", "edition_is": "saved_by_a_person", "publisher_url": "https://lovdata.no/nav/rundskriv/r35-00", "read_from": "https://lovdata.no/nav/rundskriv/r35-00",
        # What the models read before that day they read in the edition of 2020; a program found the same words in the saved page.
        "saved_on": "2026-12-23", "read_before_in": {"edition": "2020-07-01", "url": "https://pvi.no/onewebmedia/LOVER%20OG%20FORSKRIFTER/Rundskriv%20til%20Lov%20om%20sosiale%20tjenester%20i%20NAV%20-%20Lovdata.pdf"},
        "held_against": SOCIAL_LAWS + ". Krav som er nye eller endret siden 2020, er også sammenlignet med deler av kommuneloven, helse- og omsorgstjenesteloven, plan- og bygningsloven, tolkeloven, "
                                      "arbeids- og velferdsforvaltningsloven og lov om kommunenes ansvar på det boligsosiale feltet"},
    "h-2-14": {
        "title": "Retningslinjer for innsigelse i plansaker etter plan- og bygningsloven", "number": "H-2/14", "kind": "Rundskriv", "issuer": "Kommunal- og moderniseringsdepartementet",
        "edition": "2014-02-17", "edition_is": "only_one_known", "publisher_url": "https://www.regjeringen.no/id751295/",
        "read_from": "https://rodoy.kommune.no/_f/p2/i62ca6540-82d7-439b-aa0c-c8b8bbd4058d/tu-2022_024-h-2_14-retningslinjer-for-innsigelse-i-plansaker-etter-plan-og-bygningsloven.pdf",
        "held_against": "plan- og bygningsloven kapittel 1 til 12"},
    "internserien-2-2024": {
        "title": "Nav-kontorenes ansvar for tjenesten økonomisk rådgivning til personer i en vanskelig økonomisk situasjon", "number": "Internserien 2/2024", "kind": "Veileder for tilsyn",
        "issuer": "Statens helsetilsyn", "edition": "2025-01-02", "edition_is": "publishers_own",
        "publisher_url": "https://www.helsetilsynet.no/globalassets/opplastinger/publikasjoner/internserien/2024/internserien_2_2024.pdf",
        "read_from": "https://www.helsetilsynet.no/globalassets/opplastinger/publikasjoner/internserien/2024/internserien_2_2024.pdf",
        "held_against": SOCIAL_LAWS + ", kommuneloven § 25-1 og gjeldsordningsloven § 1-5"},
    "hol-kommentarer-2026": {  # chapters 1 to 4; the directorate has not written the rest yet. The edition is the latest change among the sections that were read.
        "title": "Helse- og omsorgstjenesteloven med kommentarer", "number": "Helsedirektoratets rundskriv", "kind": "Rundskriv", "issuer": "Helsedirektoratet", "edition": "2026-07-02",
        "edition_is": "publishers_own", "publisher_url": "https://www.helsedirektoratet.no/rundskriv/helse-og-omsorgstjenesteloven-med-kommentarer",
        "read_from": "https://www.helsedirektoratet.no/rundskriv/helse-og-omsorgstjenesteloven-med-kommentarer",
        "held_against": HEALTH_LAWS},
}
FEWEST = 940  # the file has 1,005 requirements

CIRCULAR_REQUIREMENT = Table(
    name="circular_requirement", sources=(INPUT, "law_graph"),
    description="A requirement a circular or a guide puts on the kommune, word for word, with what two AI models say about where it stands in the law. Not reviewed; not a duty in law.",
    key=("id",), indexes=(("section_id",), ("section_document_id",)),
    columns=(
        Column("id", nullable=False, description="{document}:{place in the document}:{number at that place}"),
        Column("place", "integer", nullable=False, description="the requirement's place in the file, which follows the documents"),
        Column("circular_id", nullable=False, description="the document, one of DOCUMENTS"), Column("circular_title", nullable=False),
        Column("circular_number", nullable=False, description="the publisher's number, or what the document is called where it has none"), Column("circular_kind", nullable=False), Column("issuer", nullable=False),
        Column("edition", nullable=False, description="the day of the edition that was read"),
        Column("edition_is", nullable=False, description="older: a newer edition is in force and was not read; publishers_own: read at the publisher; saved_by_a_person: the publisher's own page, saved by a person since the site lets no program read it; only_one_known: no later edition was found"),
        Column("saved_on", description="the day a person saved the page, for saved_by_a_person"),
        Column("publisher_url", nullable=False, description="the document at its publisher"), Column("read_from", nullable=False, description="where the quote stands: the copy, at the page of the PDF or the section's place on the web page"),
        Column("models_read_edition", description="set when the models read the requirement in an older edition than edition, before the page was saved; a program then found the same words in the saved page"),
        Column("models_read_url", description="the copy of that older edition"),
        Column("held_against", nullable=False, description="the laws the readers looked in; what stands in another law may have been missed"),
        Column("section_id", nullable=False, description="the section the circular's passage is about"), Column("section_document_id", nullable=False),
        Column("under", description="the heading in the document"), Column("quote", nullable=False, description="the document's own words"),
        Column("strength", nullable=False, description="the document's own word: skal, må, bør, kan ikke, kan bare; måles: what a supervision measures"),
        Column("asks", nullable=False, description="what it asks of the kommune, in one sentence an AI model wrote"),
        Column("stands_in", nullable=False, description="law: the law says the same; sharper: the law has a duty or a power on the matter and the document goes further than its words; "
                                                         "circular: not found in the laws it was held against; elsewhere: the document names another law; models_differ: the two models do not agree"),
        Column("first_reading", nullable=False), Column("second_reading", nullable=False),
        Column("law_section_id", description="the section the duty or the power stands in"), Column("law_section_number"), Column("law_document_id"), Column("law_document_title"),
        Column("law_quote", description="the law's own words"),
        Column("elsewhere", description="the law the document names, in the AI model's words"), Column("difference", description="what the document adds, in one sentence an AI model wrote"),
        Column("raised_by_ks", "json", description="set when the report Fra tvangstrøye til handlingsrom (KS, 2026) asks for a change of this requirement: code, page address, proposes"),
        Column("generated_by", "json", nullable=False, description="the model that read the document and wrote asks and difference"),
        Column("checked_by", "json", nullable=False), Column("settled_by"), Column("read_on", nullable=False), Column("review_status", nullable=False),
    ))

TABLES = (CIRCULAR_REQUIREMENT,)

MARKING = "circular requirements: every row has the document's own words and its place, both models' names, and is unreviewed"  # steps/modeltext.py asks for this check by name


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _says(law: str, quote: str) -> bool:
    """Whether the section has these words, with or without the numbers and letters its lists have at the start of a line."""
    return any(_plain(quote) in _plain(text) for text in (law, re.sub(r"(?m)^\s*(?:\d{1,2}|[a-zæøå])[.)]\s+", "", law or "")))


def holds(path: str | Path) -> bool:
    """Whether a file of drafts holds readings of circulars. The file can hold texts of other kinds too."""
    return bool(readings(path))


def badly_marked(record: Mapping[str, Any]) -> bool:
    """Whether a line lacks a mark every text by a model needs (``modeltext.marking_faults``), or the second model."""
    second = record.get("checked_by") or {}
    return bool(set(marking_faults(record)) - {"id"}) or record.get("kind") != KIND or not (second.get("model") and second.get("version")) or second == record["generated_by"]


def says_who_read_it(row: Mapping[str, Any]) -> bool:
    """Whether a row has the document's own words and their place, two models' names, and is unreviewed."""
    return bool(row["quote"] and "#" in row["read_from"] and all(row[k].get("model") and row[k].get("version") for k in ("generated_by", "checked_by"))
                and row["generated_by"] != row["checked_by"] and row["review_status"] == "unreviewed")


def readings(path: str | Path) -> list[dict[str, Any]]:
    """The lines of this kind; the other lines of the file are left to the steps that read them."""
    lines = [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]
    return [line for line in lines if isinstance(line, dict) and line.get("kind") == KIND]


def _place(of: Mapping[str, Any], record: Mapping[str, Any]) -> str:
    """Where in the copy the quote stands: a page of the PDF, or the section's own place on a web page."""
    return f"{of['read_from']}#page={record['pdf_page']}" if record["pdf_page"] else record["page_url"]


def _earlier(of: Mapping[str, Any], read_on: str) -> Mapping[str, Any]:
    """The edition the models read, when they read the requirement before the page was saved; else nothing."""
    return of["read_before_in"] if of.get("saved_on") and read_on < of["saved_on"] else {}


def run(build: Build, options: Mapping[str, Any]) -> None:
    sections = {s["id"]: s for s in build.rows("section")}
    titles = {d["id"]: d["short_title"] or d["title"] for d in build.rows("document")}
    records = readings(build.input(INPUT).path)
    build.check_none("circular requirements: every reading names both models and its day, and is unreviewed", [r.get("id") for r in records if badly_marked(r)])
    records = [r for r in records if not badly_marked(r)]
    rows, no_section, changed = [], [], []
    for place, r in enumerate(records, start=1):
        about, law = sections.get(r["section_id"]), sections.get(r["law_section_id"]) if r["law_section_id"] else None
        if about is None or about.get("status") == "repealed":
            no_section.append(r["id"])
            continue
        if r["law_section_id"] and (law is None or not _says(law["text"], r["law_quote"])):
            changed.append(r["id"])  # the law has got other words since the readings: what they say of it no longer holds
            continue
        of, ks = DOCUMENTS[r["document"]], r["raised_by_ks"]
        rows.append({
            "id": r["id"], "place": place, "circular_id": r["document"], "circular_title": of["title"], "circular_number": of["number"], "circular_kind": of["kind"], "issuer": of["issuer"],
            "edition": of["edition"], "edition_is": of["edition_is"], "saved_on": of.get("saved_on"), "publisher_url": of["publisher_url"], "read_from": _place(of, r), "held_against": of["held_against"],
            "models_read_edition": _earlier(of, r["written_on"]).get("edition"), "models_read_url": _earlier(of, r["written_on"]).get("url"),
            "section_id": r["section_id"], "section_document_id": about["document_id"], "under": r["under"], "quote": r["quote"], "strength": r["strength"], "asks": r["asks"],
            "stands_in": r["stands_in"] if r["stands_in"] == r["second_reading"] else "models_differ", "first_reading": r["stands_in"], "second_reading": r["second_reading"],
            "law_section_id": r["law_section_id"], "law_section_number": law and law["number"], "law_document_id": law and law["document_id"], "law_document_title": law and titles.get(law["document_id"]),
            "law_quote": r["law_quote"], "elsewhere": r["elsewhere"], "difference": r["difference"],
            "raised_by_ks": {"code": ks["code"], "proposes": ks["proposes"], "url": f"{KS_REPORT}#page={ks['pdf_page']}"} if ks else None,
            "generated_by": r["generated_by"], "checked_by": r["checked_by"], "settled_by": r["settled_by"], "read_on": r["written_on"], "review_status": r["review_status"],
        })
    build.add(CIRCULAR_REQUIREMENT, rows)
    build.check_none(MARKING, [r["id"] for r in build.rows(CIRCULAR_REQUIREMENT.name) if not says_who_read_it(r)])
    build.check("circular requirements: the readings are there", len(records) >= FEWEST, f"{len(records)} requirements; at least {FEWEST}")
    build.check_none("circular requirements: no requirement is there twice", [k for k, n in Counter(r["id"] for r in records).items() if n > 1])
    build.check_none("circular requirements: every quote has its place in the document that was read",
                     [r["id"] for r in rows if not (r["read_from"].startswith(DOCUMENTS[r["circular_id"]]["read_from"]) and "#" in r["read_from"])])
    build.check_none("circular requirements: every reading and strength is one of those the contract names",
                     [r["id"] for r in records if r["stands_in"] not in STANDS_IN or r["second_reading"] not in STANDS_IN or r["strength"] not in STRENGTHS])
    build.check_none("circular requirements: what is said to stand in the law comes with the law's own words, and what is not found there has none",
                     [r["id"] for r in records if (r["stands_in"] in ("law", "sharper")) != bool(r["law_section_id"] and r["law_quote"])])
    build.notes["circular_requirements"] = {
        "documents": sorted(DOCUMENTS), "read": len(records), "shown": len(rows), "sections": len({r["section_id"] for r in rows}),
        "by_document": {d: dict(sorted(Counter(r["stands_in"] for r in rows if r["circular_id"] == d).items())) for d in sorted({r["circular_id"] for r in rows})},
        "the_two_models_agree": sum(r["stands_in"] == r["second_reading"] for r in records), "raised_by_ks": sum(bool(r["raised_by_ks"]) for r in rows),
        "left_out_since_the_section_is_gone": no_section, "left_out_since_the_law_has_other_words": changed, "reviewed": 0,
        "what_is_not_here": "all other circulars; whether a requirement is lawful",
    }
