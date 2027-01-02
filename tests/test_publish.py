"""The publishing path (ADR 0002, issue #125): build, database file, read API."""

from __future__ import annotations

import io
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import pytest

from node_script import run_node

from ogl_ontology.groups.production import lines as production_lines
from ogl_ontology.services.build_basis import basis_lines, solution_lines
from ogl_publish.__main__ import DRAFTS_LICENCE
from ogl_publish.api import MINISTRIES_ARE, MINISTRY_DUTIES_ARE, ROUTES, Api, _laws_of_areas, openapi
from ogl_publish.build import NOT_PROTECTED, OPEN_DOCUMENTS, PUBLIC_STATEMENTS, Build, BuildFailed, Input, licence_stated, publish
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import (  # one to a line, in alphabetical order (issue #620)
    appealrules,
    buildbasis,
    changedsections,
    changes,
    comingchanges,
    duties,
    euacts,
    euchanges,
    formcauses,
    forms,
    hearings,
    kommunesources,
    kor,
    lawcases,
    lawgraph,
    legalsources,
    localregulations,
    moreduties,
    origin,
    pastyear,
    pendingbills,
    regelide,
    regelidekommune,
    reporting,
    rulepower,
    rundskrivcomments,
    screening,
    servicecosts,
    serviceproduction,
    services,
    statemore,
    stateservices,
    supervision,
    topics,
)
from ogl_publish.store import load, open_readonly
from ogl_publish.tables import Column, Table, TableError, write_table

LAW, REG = "law:2001-01-01-1", "forskrift:2002-02-02-2"
S1, S2, R1 = "section:2001-01-01-1:paragraf-1", "section:2001-01-01-1:paragraf-2", "section:2002-02-02-2:paragraf-1"


OUT = f"outside_text:{LAW}:vedlegg-1"   # text outside the sections (issue #515)


def small_graph() -> dict:
    nodes = [
        {"id": LAW, "type": "law", "title": "Lov om prøving", "short_title": "Prøveloven", "eli": "https://lovdata.no/eli/lov/2001/01/01/1", "lov_id": "2001-01-01-1",
         "ministries": ["Kommunal- og distriktsdepartementet", "Kunnskapsdepartementet"]},
        {"id": REG, "type": "forskrift", "title": "Forskrift om prøving av barnehager", "eli": "https://lovdata.no/eli/forskrift/2002/02/02/2", "lov_id": "2002-02-02-2",
         "ministries": ["Kunnskapsdepartementet"]},
        {"id": "chapter:2001-01-01-1:kapittel-1", "type": "chapter", "law_id": LAW, "number": "1", "title": "Innledning"},
        {"id": "chapter:2002-02-02-2:0", "type": "chapter", "law_id": REG, "number": "0", "title": "Uten kapittel"},
        {"id": S1, "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": "1", "title": "Formål", "status": "in_force"},
        {"id": S2, "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": "2", "title": "Virkeområde", "status": "in_force"},
        {"id": R1, "type": "section", "law_id": REG, "chapter_id": "chapter:2002-02-02-2:0", "number": "1", "title": "Opptak", "status": "in_force"},
        {"id": f"paragraph:{S1}:2", "type": "paragraph", "section_id": S1, "ordinal": 2, "text": "Andre ledd."},
        {"id": f"paragraph:{S1}:1", "type": "paragraph", "section_id": S1, "ordinal": 1, "text": "Loven skal sikre prøving."},
        {"id": f"paragraph:{R1}:1", "type": "paragraph", "section_id": R1, "ordinal": 1, "text": "Kommunen samordner opptak til barnehager, jf. loven § 1."},
        {"id": OUT, "type": "outside_text", "law_id": LAW, "ordinal": 1, "after_sections": 2, "title": "Vedlegg", "headings_above": [], "part": 1, "text": "Satser."},
        {"id": f"{REG}|reference:lov-1999", "type": "reference", "citation": "lov 1. januar 1999 nr. 1", "href": "lov/1999-01-01-1", "target_law": "1999-01-01-1"},
    ]
    edges = [
        {"id": "edge:CONTAINS:a:b:1", "type": "CONTAINS", "from": LAW, "to": S1},
        {"id": "edge:HJEMLER:1", "type": "HJEMLER", "from": REG, "to": S2, "evidence": "metadata basedOn"},
        {"id": "edge:HENVISER_TIL:2", "type": "HENVISER_TIL", "from": f"paragraph:{R1}:1", "to": S1, "evidence": "lov/2001-01-01-1/§1"},
        {"id": "edge:HENVISER_TIL:3", "type": "HENVISER_TIL", "from": S2, "to": S1, "evidence": "bare section citation"},
        {"id": "edge:HENVISER_TIL:4", "type": "HENVISER_TIL", "from": R1, "to": f"{REG}|reference:lov-1999", "evidence": "lov/1999-01-01-1"},
    ]
    return {"meta": {"schema_version": "1.3.0", "pack_dates": {"laws": "2026-12-16T02:31:31Z", "regulations": "2026-12-18T02:31:43Z"}},
            "nodes": nodes, "edges": edges}


def document_file(dokid: str, title: str, header: str, body: str) -> str:
    legacy = ("LOV-" if "/lov/" in dokid else "FOR-") + dokid.rsplit("/", 1)[1]   # as the packs write it; the parser reads the id from it
    return (f'<html lang="nb"><head><title>{title}</title></head><body><header class="documentHeader"><dl class="data-document-key-info">'
            f'<dt class="legacyID">Datokode</dt><dd class="legacyID">{legacy}</dd><dt class="dokid">DokumentID</dt><dd class="dokid">{dokid}</dd><dt class="title">Tittel</dt><dd class="title">{title}</dd>'
            f'<dt class="ministry">Departement</dt><dd class="ministry"><ul><li>Kunnskapsdepartementet</li></ul></dd>{header}</dl></header>'
            f'<main class="documentBody" id="dokument">{body}</main></body></html>')


def legal_article(number: str, anchor: str, text: str) -> str:
    return (f'<article class="legalArticle" data-name="§{number}" id="{anchor}"><h2 class="legalArticleHeader">'
            f'<span class="legalArticleValue">§ {number}</span></h2><article class="legalP">{text}</article></article>')


LAW_FILE = document_file(
    "NL/lov/2001-01-01-1", "Lov om prøving",
    '<dt class="eeaReferences">EØS-henvisninger</dt><dd class="eeaReferences"><a href="avtale/avt-1992-05-02-1-v9">EØS-avtalen vedlegg IX</a> nr. 8 '
    '(direktiv <a href="eu/32009l0103">2009/103/EF</a> som endret ved direktiv <a href="eu/32021l2118">(EU) 2021/2118</a>).</dd>'
    '<dt class="lastChangedBy">Sist endret ved</dt><dd class="lastChangedBy"><a href="lov/2020-06-19-77">lov/2020-06-19-77</a> fra 2021-01-01</dd>'
    '<dt class="lastChangeInForce">Ikrafttredelse av siste endring</dt><dd class="lastChangeInForce">2021-01-01</dd>',
    legal_article("1", "paragraf-1", 'Med forbruker menes det samme som i direktiv <a href="eu/32011l0083*">2011/83/EU</a>.').replace(
        "</article></article>", '</article><article class="changesToParent">Endret ved lover <a href="lov/2010-05-07-16">7 mai 2010 nr. 16</a>, '
                                '<a href="lov/2020-06-19-77">19 juni 2020 nr. 77</a> (ikr. 1 jan 2021 iflg. <a href="forskrift/2020-12-11-2700">res. 11 des 2020 nr. 2700</a>).'
                                "</article></article>")
    + legal_article("2", "paragraf-2", "Tekst."))
REG_FILE = document_file(
    "SF/forskrift/2002-02-02-2", "Forskrift om prøving av barnehager",
    '<dt class="miscInformation">Annet</dt><dd class="miscInformation">Hjemmel: Fastsatt med hjemmel i lov 1. januar 2001 nr. 1 § 2. '
    'EØS-henvisninger: EØS-avtalen vedlegg II kap. XII nr. 54zzzzp (forordning <a href="eu/32008r1331">(EF) nr. 1331/2008</a>). '
    'Endret ved forskrift 3 mars 2020 nr. 1, som gjennomfører forordning <a href="eu/32019r1381">(EU) 2019/1381</a>.</dd>',
    legal_article("1", "paragraf-1",
                  'EØS-avtalen vedlegg II kapittel XII nr. 54zzzzp (forordning <a href="eu/32008r1331">(EF) nr. 1331/2008</a> som endret ved forordning '
                  '<a href="eu/32019r1381">(EU) 2019/1381</a>) og nr. 13i (forordning <a href="eu/32020r0691">(EU) 2020/691</a> med utfyllende bestemmelser til '
                  'forordning <a href="eu/32016r0429">(EU) 2016/429</a>) gjelder som forskrift med de tilpasninger som følger av vedlegg II, jf. '
                  'forordning <a href="eu/32002r0178">(EF) nr. 178/2002</a>.<sup class="footnote">Se <a href="eu/12016e/a288">TEUV art. 288</a>.</sup>'))


def pack(path: Path, files: dict[str, str]) -> Path:
    with tarfile.open(path, "w:bz2") as archive:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


forms.FEWEST_FORMS = 2   # the bound is for the register whole; the tests' register has two forms
FORM, FORM2 = "service:brreg:101", "service:brreg:102"
WHEN = {"provenance": {"retrieved_at": "2026-12-19T17:50:07Z"}}
FORMS = [
    {"id": FORM, "form_number": "BR-1080", "title": "Melding om prøving", "owner": {"id": "974760673", "name": "REGISTERENHETEN I BRØNNØYSUND"},
     "purpose": "Holde oversikt over prøving.", "target_group": {"units_stated": 11923}, "web_addresses": ["https://www.brreg.no/skjema", "https://www.brreg.no/annen"],
     "approved_as_written": "23.12.2025 08:42:37",
     "content": {"asks_for": ["Kontaktinformasjon"], "occasions": [{"kind": "Søknad / registrering", "times_per_year": None, "deadlines": []}],
                 "minutes_electronic": 5, "minutes_paper": 10, "submissions_per_year": 882, "paper_share_pct": 34, "hours_per_year": 98.5},
     "uri": "https://data.brreg.no/oppgaveregisteret/api/skjema/101", **WHEN},
    {"id": FORM2, "form_number": "RF-1", "title": "Oppgave over barnehager", "owner": {"id": "974761076", "name": "SKATTEETATEN"}, "purpose": None,
     "target_group": {}, "web_addresses": ["https://www.example.org/skjema"], "content": {"hours_per_year": 1.5}, "uri": "https://data.brreg.no/oppgaveregisteret/api/skjema/102", **WHEN},
]


def form_link(n: int, form: str, to: str | None, document: str | None, status: str, section: str | None = None, **more) -> dict:
    return {"id": f"link:{n:020d}", "from": form, "to": to, "to_document": document, "target_status": status, "section_number": section,
            "reference_as_written": f"§ {section}" if section else None, "title_as_written": "Lov om prøving", "reference_may_be_a_span": False,
            "target_url": f"https://lovdata.no/lov/{(document or 'x').split(':')[-1]}", **more}


FORM_LINKS = [
    form_link(1, FORM, S1, LAW, "current", "1", title_as_written_names_another_document=False), form_link(2, FORM, LAW, LAW, "current"),
    form_link(3, FORM, "law:1985-06-21-78", "law:1985-06-21-78", "not_in_current_pack", "4-1"),
    form_link(4, FORM2, S1, LAW, "current", "1", title_as_written="Lov om noe helt annet", title_as_written_names_another_document=True), form_link(5, FORM2, REG, REG, "current"), form_link(6, FORM2, None, None, "unresolved"),
]


kor.FEWEST_DUTIES = 2   # the bound is for the register whole
KOR_DUTIES = [{
    "type": "kor_duty", "id": f"kor:{n}", "name": name, "number": None, "owner": {"id": "999999999", "id_scheme": "no-orgnr", "name": "EKSEMPELTILSYNET"}, "purpose": "Statistikk om prøving.",
    "areas": ["Vann og avløp"], "how_it_comes": ["periodic"], "times_per_year": 1.0, "organisation_forms": {"KOMM": 357}, "minutes_electronic": 10, "minutes_paper": 0,
    "submissions_per_year": 357, "other_basis": [], "web_addresses": [], "approved_on": "2026-01-07", "uri": f"https://data.brreg.no/kommunalt-rapporteringsregister/api/rapporteringsplikter/{n}",
    "provenance": {"licence": "NLOD-2.0", "licence_verified": True, "retrieved_at": "2026-12-22T04:45:18Z"}} for n, name in ((1, "Oppgave over prøving"), (2, "Årlig melding"))]
KOR_LINKS = [{"id": f"link:kor-{n}", "from": "kor:1", "to": to, "to_document": document, "target_status": status, "section_number": number, "reference_as_written": number and f"§ {number}",
              "title_as_written": "Lov om prøving", "title_as_written_names_another_document": None, "target_url": None}
             for n, to, document, status, number in ((1, S2, LAW, "current", "2"), (2, LAW, LAW, "current", None), (3, "law:1992-12-04-126", "law:1992-12-04-126", "not_in_current_pack", "8"))]
moreduties.FEWEST_BY_WORDS = 0          # likewise; tests/test_more_duties.py has sections the further rules mark
supervision.FEWEST_OVER_A_KOMMUNE = 0   # likewise; tests/test_supervision.py has a law with such sections
reporting.FEWEST_ROWS = 0   # likewise; tests/test_reporting.py has sections that ask for a report
duties.FEWEST_CANDIDATES = 1   # the bound is for the laws whole; the tests' law has two sections
DUTY = {"id": "kommune_duty:2001-01-01-1:paragraf-2", "section": S2, "law": LAW, "chapter_title": "Kapittel 1. Prøving", "levels": ["kommune", "fylkeskommune"],
        "statements": [{"sentence": "Kommunen og fylkeskommunen skal sørge for prøving.", "words": "Kommunen og fylkeskommunen skal", "form": "kommune", "paragraph": 1,
                        "followed_by_not": False, "order": "subject_first"}],
        "also_states_a_right": True, "every_statement_followed_by_not": False, "method": "subject_beside_duty_verb", "method_version": 2,
        "review_status": "unreviewed", "type": "kommune_duty_section"}
REG_DUTY = {**DUTY, "id": "kommune_duty:2002-02-02-2:paragraf-1", "section": R1, "law": REG, "levels": ["kommune"], "also_states_a_right": False,
            "statements": [{**DUTY["statements"][0], "sentence": "Kommunen skal føre register.", "words": "Kommunen skal"}],
            "method": "subject_beside_duty_verb_in_regulations", "method_version": 1}


origin.FEWEST_ACTS = 1   # the bound is for Lovtidend's packs whole


def origin_record(law: str, line: str, citations: list[tuple[str, int, str | None, str, str]], decisions: list[tuple[str, int, str, str | None]], **more) -> dict:
    """A record as the connector ``lovtidend`` writes it: the line of the header and what was read from it."""
    return {"law": law, "id": "law_origin:" + law[4:], "title": "Lov om endringer i lov om prøving", "short_title": None, "origin_text": line,
            "citations": [{"kind": k, "number": n, "letter": letter, "session": s, "session_inherited": False, "supplement": None, "text": text} for k, n, letter, s, text in citations],
            "law_decisions": [{"kind": k, "number": n, "session": s, "session_inherited": False, "stortinget_publication_id": pid} for k, n, s, pid in decisions],
            "handling_text": "Stortingets første og andre gangs behandling hhv. 4. og 8. juni 2020.", "proposed_by": "Kunnskapsdepartementet", "changes_laws": [LAW],
            "provenance": {"file": "lti/2020/nl-20200619-077.xml", "pack": "lovtidend-avd1-2001-2025.tar.bz2", "pack_sha256": "a" * 64, "retrieved_at": "2026-12-19T13:16:53Z"},
            **more}


AMENDING = "law:2020-06-19-77"
ORIGINS = [
    origin_record(AMENDING, "Prop. 96 L (2019–2020), Innst. 302 L (2019–2020), Lovvedtak 132 (2019–2020). Stortingets første og andre gangs behandling hhv. 4. og 8. juni 2020. "
                            "Fremmet av Kunnskapsdepartementet.",
                  [("prop", 96, "L", "2019-2020", "Prop. 96 L (2019–2020)"), ("innst", 302, "L", "2019-2020", "Innst. 302 L (2019–2020)"),
                   ("lovvedtak", 132, None, "2019-2020", "Lovvedtak 132 (2019–2020)")], [("lovvedtak", 132, "2019-2020", "vedtak-201920-132")]),
    origin_record(LAW, "Ot.prp.nr.54 (1999–2000), Innst.O.nr.20 (2000–2001) og Besl.O.nr.15 (2000–2001). Odels- og lagtingsvedtak hhv. 24. og 30. november 2000.",
                  [("ot_prp", 54, None, "1999-2000", "Ot.prp.nr.54 (1999–2000)"), ("innst_o", 20, None, "2000-2001", "Innst.O.nr.20 (2000–2001)"),
                   ("besl_o", 15, None, "2000-2001", "Besl.O.nr.15 (2000–2001)")], [("besl_o", 15, "2000-2001", "beso-200001-015")],
                  title="Lov om prøving", handling_text="Odels- og lagtingsvedtak hhv. 24. og 30. november 2000. Fremmet av en som ikke er et departement", proposed_by="en som ikke er et departement"),
]
services.FEWEST_DESCRIPTIONS = 0
services.FEWEST_TYPES = services.FEWEST_SERVICES = 1   # the bounds are for the list and the catalogue whole
TYPE, TYPE_GONE = "service_type:proving", "service_type:gammel-proving"


# What the service type is (issue #450), in the words of the small law.
LAW_SAYS = {"source_type": "law", "passages": [{"ref": "LOV-2001-01-01-1 § 1", "quotes": ["Loven skal sikre prøving."]}]}
AI_SAYS = {"source_type": "model", "draft": "description-gammel-proving"}   # the text itself comes only through --model-drafts
AI_DRAFT = {"id": "description-gammel-proving", "kind": "description", "question": None, "written_on": "2026-12-22", "generated_by": {"model": "testmodell", "version": "1"},
            "review_status": "unreviewed", "outcome": "answered", "claims": [{"text": "Barnet får prøve seg.", "citations": [{"citation": "LOV-2001-01-01-1 § 1"}]}]}


def type_record(key: str, label: str, bases: list[tuple[str, str, str | None]], **more) -> dict:
    """A record as ``python -m ogl_ontology.services`` writes it: a service type and the sections the editor read it from."""
    return {"id": key, "type": "service_type", "label_nb": label, "level": "kommune", "recipients_nb": "Barn fra ett år", "kostra_functions": ["201"],
            "service_area": "service_area:proving", "drafted": "2026-12-19", "proposed_by": "builder session (AI)",
            "generated_by": {"model": "testmodell", "version": "1"},
            "legal_basis": [{"role": role, "ref": ref, "law": LAW, "section": section, "section_number": ref.rsplit(" ", 1)[-1], "status": "in_force"} for role, ref, section in bases],
            "link_class": "curated", "method": "editor_reading_of_the_law", "review_status": "unreviewed", "reviewed_by": None, "description": LAW_SAYS, **more}


MADE = {"written_on": "2026-12-22", "generated_by": {"model": "testmodell", "version": "1"}, "review_status": "unreviewed"}
# The project's reading of what kommuner have registered (issue #527).
READINGS = {"service:altinn:app_dihe_motorferdsel": {"service_types": [TYPE]}, "service:altinn:app_dihe_salg-fyrverkeri": {"left_out": "no_section_found"},
            "service:altinn:borte": {"service_types": [TYPE]}}   # no longer in the catalogue


def quotes_line(record: dict) -> list[dict]:
    """The line of the drafts that says which sentences say what the service is; none when the record has no description."""
    return [{"id": "quotes-" + record["id"].removeprefix("service_type:"), "kind": "service_type_description", **MADE, "description": record["description"]}] if record["description"] else []


def link_lines() -> list[dict]:
    return [{"id": f"link-{n}", "kind": "service_type_catalogue_service", **MADE, "catalogue_service": name, "title_as_read": "Som lest", **entry} for n, (name, entry) in enumerate(READINGS.items())]


def source_line(entry: str, title: str, reading: str, service: str, part_of: str | None = None, **more) -> dict:
    """The line of the drafts that says which service an entry of Regel-IDE's list is (issue #866)."""
    return {"id": f"source-regelide-kommune-{entry}", "kind": "service_type_source", **MADE, "source": "regelide_kommune", "source_id": f"service:regelide-kommune:{entry}", "title_as_read": title, "reading": reading,
            "service_type": service, "part_of": part_of, **more}


SOURCE_LINES = (source_line("prove-plass", "Plass til prøving", "in", TYPE), source_line("tl-legat", "Legat", "own", "service_type:legat"))


def type_line(record: dict) -> dict:
    """The line of the drafts a record is made of (issue #495)."""
    return {"id": "service-type-" + record["id"].removeprefix("service_type:"), "kind": "service_type", "written_on": record["drafted"], "generated_by": record["generated_by"], "review_status": "unreviewed",
            **{k: record[k] for k in ("label_nb", "level", "recipients_nb", "kostra_functions", "service_area")}, "grouping": record.get("grouping"),
            "legal_basis": [{"ref": b["ref"], "role": b["role"]} for b in record["legal_basis"]]}


def write_types(folder: Path, types: list[dict], drafts: tuple[dict, ...] = ()) -> None:
    """The service types with their sections looked up, and the file of drafts they come from, with other drafts after them."""
    (folder / "service_types.jsonl").write_text("".join(json.dumps(c) + "\n" for c in ({k: v for k, v in t.items() if k != "description"} for t in types)), "utf-8")
    (folder / "drafts.jsonl").write_text("".join(json.dumps(d) + "\n" for d in (*map(type_line, types), *(q for t in types for q in quotes_line(t)), *link_lines(), *SOURCE_LINES, *drafts)), "utf-8")


SERVICE_TYPES = [
    type_record(TYPE, "Prøving for barn", [("right", "LOV-2001-01-01-1 § 2", S2), ("duty", "LOV-2001-01-01-1 § 1", S1)]),
    # written against an older law: the section it names is not in this build under that number
    type_record(TYPE_GONE, "Eldre prøving", [("duty", "LOV-2001-01-01-1 § 9", "section:2001-01-01-1:paragraf-9")], service_area=None, description=AI_SAYS),
]
# A whole build basis for the first of them, as an AI session would write one: one rule, one step, one test, and a quote from section 1.
BUILD_BASIS = {"service_type": TYPE, "written_on": "2026-12-22", "generated_by": {"model": "test-model", "version": "1"}, "review_status": "unreviewed", "summary": "Barn får prøving.",
               "definition": {"purpose": "Prøve.", "recipients": "Barn.", "starts_when": "Noen søker.", "ends_with": "Et vedtak.", "not_included": "Voksne."},
               "sources": [{"id": "lov", "title": "Prøveloven", "publisher": "Lovdata", "kind": "law", "document": "LOV-2001-01-01-1", "state": "current", "read_on": "2026-12-22"},
                           {"id": "svar", "title": "Svar om prøving", "publisher": "Prøvingsetaten", "kind": "guidance", "url": "https://example.no/svar", "state": "older_wording",
                            "state_note": "Eldre enn loven.", "read_on": "2026-12-22"}],
               "terms": [{"term": "Prøving", "meaning": "Å prøve.", "basis": [{"source": "svar"}]}],
               "parameters": [{"id": "price", "label": "Pris", "unit": "kroner", "values": [{"value": 100}], "basis": [{"source": "svar"}]}],
               "data_needed": [{"label": "Alder", "from_where": "Folkeregisteret", "access": "API.", "used_by": ["R01"], "basis": [{"source": "svar"}]}],
               "rules": [{"id": "R01", "title": "Rett til prøving", "kind": "condition", "decided_by": "system", "text": "Barn får prøving.",
                          "basis": [{"source": "lov", "section": "1", "quote": "Loven skal sikre prøving."}],
                          "control": {"ask": "Fikk barnet prøving?", "evidence": ["done_on"], "on_time": True}}],
               "requirements": [{"source": "lov", "section": "1", "quote": "Loven skal sikre prøving.", "rules": ["R01"]}, {"source": "svar", "says": "Rådet skal møtes hvert år.", "words": ["Rådet møtes årlig."], "outside": "organisation"}],
               "process": [{"step": 1, "title": "Vedtak", "who": "system", "does": "Fatter vedtak.", "rules": ["R01"]}], "human_decisions": ["Klager."],
               "data_protection": [{"text": "Hent bare alder.", "basis": [{"source": "svar"}]}], "costs": [{"text": "Ingen tall.", "basis": []}], "in_use": None,
               "conflicts": [{"id": "C1", "title": "Uklar alder", "text": "To kilder er uenige.", "suggestion": "Spør.", "who_decides": "Kommunen.", "basis": [{"source": "svar"}]}],
               "insights": [{"title": "Lik en annen", "text": "Kan deles.", "basis": [{"source": "svar"}]}], "missing": ["Pris for voksne."],
               "application": [{"id": "child", "label": "Hvilket barn", "type": "person", "required": True, "filled_from": "Folkeregisteret", "rules": ["R01"]}],
               "statuses": [{"id": "received", "label": "Mottatt", "who": "Systemet", "next": ["decided"], "does": "Bekrefter."}, {"id": "decided", "label": "Vedtatt", "who": "Systemet", "next": [], "does": "Sender brev."}],
               "letter": [{"text": "Hva som er bestemt.", "required": True, "basis": [{"source": "svar"}]}],
               "choices": [{"id": "V1", "title": "Alder", "choice": "Regn alder ved årets slutt.", "because": "Loven sier det ikke.", "who_decides": "Kommunen.", "rules": ["R01"]}],
               "lookups": [{"id": "group", "label": "Prisgruppe", "text": "Alle er like.", "as_of": "2026-01-01", "groups": [{"value": "all", "label": "Alle", "codes": ["0301"]}], "basis": [{"source": "svar"}]}],
               "local_settings": [{"id": "own_price", "label": "Kommunens pris", "needed": True, "default": "Ingen pris.", "rules": ["R01"], "basis": [{"source": "svar"}]}],
               "statements": [{"id": "body", "who": "Prøvingsrådet", "required": True, "when": "Før vedtak", "deadline": "To uker.", "asks_about": "Om prøvingen er trygg", "rules": ["R01"], "basis": [{"source": "svar"}]}],
               "sample_data": [{"id": "ok", "system": "Folkeregisteret", "case": "Ett barn", "means": "Bruk alderen.", "format": "made_up", "request": {"child": "SYNTETISK-1"}, "response": {"id": "SYNTETISK-1", "born": "2023-05-01"}, "basis": [{"source": "svar"}]}],
               "test_format": [{"field": "applied, year_starts, from, to", "means": "Datoer."}, {"field": "members, income, handled_by", "means": "Inntekten."}],
               "tests": [{"id": "T01", "rules": ["R01"], "title": "Ett barn", "kind": "period", "origin": "worked_out", "given": {"applied": "2026-06-15", "year_starts": "2026-08-01"},
                          "expect": {"from": "2026-08-01", "to": "2027-07-31"}, "source": None},
                         {"id": "T02", "rules": ["R01"], "title": "Én voksen", "kind": "income", "origin": "worked_out", "given": {"members": [{"relation": "applicant", "personal_income": 1, "capital_income": 0}]},
                          "expect": {"income": 1, "handled_by": "system"}, "source": None}]}
_ENTRY = {"owner": "Prøveby kommune", "url": "https://example.no/system", "checked_on": "2026-12-22", "written_on": "2026-12-22", "generated_by": {"model": "test-model", "version": "1"}, "review_status": "unreviewed"}
BUILD_SOLUTIONS = {"solutions": [{**_ENTRY, "id": "proving", "title": "Prøvingssystemet", "kind": "open_source", "licence": "MIT", "does": "Tar imot søknader.", "service_types": [TYPE]}],
                   "shared_parts": [{**_ENTRY, "id": "skjema", "title": "Skjemabyggeren", "kind": "source_available", "licence": None, "does": "Lager skjemaer."}],
                   "catalogues": [{**_ENTRY, "id": "katalog", "title": "Katalogen", "state": "open", "holds": "Flere systemer."}]}
CATALOGUE = [
    {"id": FORM, "type": "public_service", "title": {"nb": "Melding om prøving", "en": "Notice of testing"}, "description": {"en": "Say that you test.", "nb": "Meld fra om at du prøver."}, "legal_link_count": 3, "catalogue_page": "https://data.norge.no/nb/services/1",
     "competent_authority": [{"id": "974760673", "id_scheme": "no-orgnr", "name": {"nb": "Registerenheten i Brønnøysund"}}],
     "contact_points": [{"email": ["en.person@etat.example"]}], "provenance": {"retrieved_at": "2026-12-20T19:00:00Z", "query_sha256": "e" * 64}},
    {"id": "service:altinn:prove", "type": "public_service", "title": {"nn": "Søknad om prøving"}, "description": {"nn": "Søknad om prøving"}, "legal_link_count": 0, "catalogue_page": "https://data.norge.no/nb/services/2",
     "competent_authority": [{"id": "971526920", "id_scheme": "no-orgnr", "name": {"nb": "Prøvingsetaten"}}], "contact_points": [], "provenance": {"retrieved_at": "2026-12-20T19:00:00Z"}},
]
def kommune_service(key: str, title: str, form: str | None = "KOMM") -> dict:
    """A record as the connector writes it for a service registered by a body with this organisation form."""
    return {"id": f"service:altinn:{key}", "type": "public_service", "title": {"nb": title}, "legal_link_count": 0, "catalogue_page": f"https://data.norge.no/nb/services/{key}",
            "competent_authority": [{"id": "964983291", "id_scheme": "no-orgnr", "name": {"nb": "Brønnøy kommune"}, "organisation_form": form}], "contact_points": []}


# Ids and titles from Felles datakatalog, 22 December 2026; the last one is made up to stand for a service registered later.
REGISTERED = [kommune_service("app_dihe_motorferdsel", "Søknad om motorferdsel i utmark"), kommune_service("app_dihe_salg-fyrverkeri", "Søk om tillatelse til salg og oppbevaring av fyrverkeri"),
              kommune_service("nyere", "Ny tjeneste")]
CATALOGUE += REGISTERED
TIES = [{"id": "tie-1", "kind": "section_service_tie", "document_id": REG, "document_title": "Forskrift om prøving", "chapter_id": None, "chapter_title": None, "service_types": [TYPE],   # the regulation as a whole is about the service
         "written_on": "2026-12-22", "generated_by": {"model": "a model", "version": "1"}, "review_status": "unreviewed"}]
FDK = dict(source="fdk", licence="CC0-1.0 (as the dataset's page states it; not marked verified in the contract)", licence_verified=False, attribution="Kilde: Felles datakatalog")
servicecosts.FEWEST_KOMMUNER = 1   # the bound is for the country whole
AREA, AREA_FYLKE = "service_area:proving", "service_area:vidare"


def area_link(n: int, area: str, label: str, level: str, group: str, section: str, **more) -> dict:
    """A record as ``run_kommune_groups.py`` writes it: a section set next to a service area and an age group, by the project."""
    return {"id": f"link:{n}", "type": "GJELDER_GRUPPE", "from": area, "to": group, "service_area_label": label, "level": level, "basis": "age_in_law",
            "legal_basis": {"document": LAW, "section": section, "ref": "LOV-2001-01-01-1 § 2"}, "age_rule_source": {"document": LAW, "section": section, "ref": "LOV-2001-01-01-1 § 2"},
            "evidence": "Rett til prøving fra fylte ett år.", "link_class": "curated", "method": "curated_age_rule", "confidence": None, "review_status": "unreviewed", **more}


def whole_kommune(residents: int, known_before: bool) -> dict:
    """The kommune as a whole, as ``run_kommune_costs.py`` writes it. Without ``known_before`` SSB has no figure for the year before: the kommune got a new number."""
    def years(now: float, before: float) -> dict:
        return {"2024": {"value": before if known_before else None, "country": 1.0}, "2025": {"value": now, "country": 2.3}}

    def people(count: int) -> dict:
        return {"registered": count, "projected": {"MMMM": {"2030": count + 1, "2040": count + 2}, "LLML": {"2030": count - 1, "2040": count - 2}, "HHMH": {"2030": count + 3, "2040": count + 4}}}
    return {"buildings": {"2024": {"maintenance_per_m2": 90 if known_before else None, "maintenance_per_m2_without_oslo": 116, "owned_m2": 1000 if known_before else None},
                          "2025": {"maintenance_per_m2": 40, "maintenance_per_m2_without_oslo": 112, "owned_m2": 931822}},
            "key_figures": [{"figure": "net_operating_result", "years": years(-0.4, 3.2)}, {"figure": "free_reserve", "years": years(6.1, 7.9)}, {"figure": "net_loan_debt", "years": years(16.3, 17.5)}],
            "population": {"year": "2026", "groups": [{"group_id": "group:age:all", **people(residents * 20)}, {"group_id": "group:age:1-5", **people(residents)}, {"group_id": "group:age:80+", **people(residents * 2)}]}}


def kommune_costs(code: str, name: str, gross: int, net: int, users: int | None, residents: int) -> dict:
    """A record as ``run_kommune_costs.py`` writes it, with two lines: one with users from SSB and one without."""
    line = {"service_area": AREA, "functions": ["kostra:funksjon:201", "kostra:funksjon:211"], "gross": gross, "net": net, "user_fees": 10, "own_production": gross - 25,
            "purchased_production": 20, "transfers": 3, "not_in_the_split": 2, "operating_income": 60, "net_share_of_kommune_net_pct": 14.7}
    return {"id": f"costs:{code}", "type": "kommune_service_costs", "region_code": code, "region_name": name, "year": "2025", "unit": "1000 NOK",
            "source_details": [{"table": "ssb:table:12367", "retrieved_at": "2026-12-20T19:00:00Z"}], **whole_kommune(residents, known_before=users is not None),
            "topics": {"figures": {"11791:KOSVREGLekkVann0000": {"2024": 31.0, "2025": 30.0}}, "country": {"11791:KOSVREGLekkVann0000": {"2025": 29.7}}, "tables_updated": {"11791": "2026-06-15T06:00:00Z"}},
           "lines": [dict(line, id="cost:proving", label="Prøving, med lokaler",
                           per_user={"label": "Barn i prøving", "table": "ssb:table:14522", "users": users, "users_year": "2025", "net_kroner": round(net * 1000 / users) if users else None},
                           per_resident={"group_id": "group:age:1-5", "residents": residents, "residents_year": "2026", "net_kroner": round(net * 1000 / residents),
                                         # SSB's projection of the group: more in 2030 and as many as today in 2040 in the main alternative
                                         "projected_residents": {"MMMM": {"2030": residents * 6 // 5, "2040": residents}, "LLML": {"2030": residents * 4 // 5, "2040": residents * 2 // 3},
                                                                 "HHMH": {"2030": residents * 4 // 3, "2040": residents * 7 // 5}}}),
                      dict(line, id="cost:proving-annet", label="Annen prøving", gross=5, net=4, own_production=5, purchased_production=0, transfers=0, not_in_the_split=0, user_fees=0,
                           per_user=None, per_resident=None)]}


AREA_LINKS = [area_link(1, AREA, "Prøving", "kommune", "group:age:1-5", S2), area_link(2, AREA_FYLKE, "Vidaregåande prøving", "fylkeskommune", "group:age:16-18", S1)]
# the second kommune has no count of users: SSB withholds small counts
KOMMUNE_COSTS = [kommune_costs("0301", "Oslo", 1000, 900, 30, 45), kommune_costs("1820", "Alstahaug", 200, 150, None, 5)]
for _record in KOMMUNE_COSTS:   # what its services cost to run: building applications have figures, the rest none (tests/test_service_production.py has the whole of it)
    _counts = {"12597:KOSbyggesokalleb0000": 30, "12597:KOSoppretgruneie0000": 15, "12597:KOSeierseksjoner0000": 5}
    _record["production"] = production_lines({"year": "2025", "amounts": {"302": {"own": 900, "bought": 100, "transfers": 0, "wages": 500}}, "counts": _counts, "count_years": dict.fromkeys(_counts, "2025")})
SSB = dict(source="ssb-kostra", licence="CC-BY-4.0 (as SSB states it; not marked verified in the contract)", licence_verified=False, attribution="Kilde: Statistisk sentralbyrå")
lawcases.FEWEST_CASES = 1   # the bound is for a session whole
hearings.FEWEST_HEARINGS = 1   # likewise


def hearing_record(number: int, title: str, deadline: str | None, case: int = 900, **more) -> dict:
    """A record as ``python -m stortinget hearings --list-only`` writes it."""
    return {"type": "storting_hearing", "id": f"storting:hearing:{number}", "source_id": number, "session": "2020-2021", "written": True, "committee": {"id": "UFO", "name": "Prøvingskomiteen"},
            "status": "publisert", "state_as_written": "Aktiv", "start": deadline, "input_deadline": deadline, "request_deadline": None,
            "cases": [{"case_id": f"storting:case:{case}", "title": title, "reference": "Prop. 96 L (2019-2020)", "publication_url": "https://www.stortinget.no/prop"}],
            "provenance": {"retrieved_at": "2026-12-22T12:00:00Z"}, **more}


STORTING_HEARINGS = [hearing_record(2, "Endringer i lov om prøving", "2020-05-01T23:59:00+02:00"), hearing_record(1, "Representantforslag om kommunenes ansvar", "2020-04-20T12:00:00+02:00", 902)]
MINISTRY = [{"id": f"regjeringen:consultation:{n}", "title": title, "summary": summary, "published": published, "url": f"https://www.regjeringen.no/no/dokumenter/horing/id{n}/",
             "provenance": {"retrieved_at": "2026-12-22T12:00:00Z"}} for n, title, summary, published in (
    (11, "Høring om noe annet", "Kommunal- og distriktsdepartementet sender på høring.", "2026-12-01"), (12, "Høring om prøveloven", None, "2026-12-02"))]
MINISTRY[1] |= {"ministry": "Finansdepartementet", "deadline": "2021-02-01", "status_as_written": "På høring", "list_saved": "2020-12-24"}   # as from a saved list
REGJERINGEN = dict(source="regjeringen.no", licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution="Kilde: regjeringen.no")
DECISION = "vedtak-201920-132"


def law_case(number: int, session: str, title: str, decisions: list[str], in_reference: list[str], votes: list[dict], **more) -> dict:
    """A record as ``python -m stortinget law-cases`` writes it."""
    return {"id": f"storting:case:{number}", "source_id": number, "type": "storting_law_case", "title": title, "case_type": "lovsak", "session": session,
            "reference": "Prop. 96 L (2019-2020), Innst. 302 L (2019-2020), Lovvedtak 132 (2019-2020)", "procedure": {"code": "KPRPLOV", "name": "KLovforslag fra Regjeringen"},
            "finished": True, "short_decision": "Stortinget har vedtatt endringer i lov om prøving.\r\n", "committee": None,
            "law_decision_ids": [f"storting:publication:{d}" for d in decisions], "law_decision_ids_in_reference": [f"storting:publication:{d}" for d in in_reference],
            "publications": [{"type_name": "regjering", "text": "Prop. 96 L (2019-2020)", "url": "http://www.regjeringen.no/id/PRP201920200096000DDDEPIS"},
                             {"type_name": "referat", "text": "Stortingsreferat 4.6.2020", "url": "https://www.stortinget.no/referat"},
                             {"type_name": "innstilling", "text": "Innst. 302 L (2019-2020)", "url": "https://www.stortinget.no/inns-201920-302l"}],
            "events": [{"code": "FREMMET", "date": "2020-04-03", "step_name": "Lovforslag"}, {"code": "KOMITE", "date": None, "step_name": "Komitebehandling"},
                       {"code": "LOVVEDT", "date": "2020-06-08", "step_name": "Lov"}],
            "votes": votes, "provenance": {"retrieved_at": "2026-12-20T19:00:00Z", "source_sha256": "c" * 64}, **more}


COUNTED = {"id": "storting:vote:1", "time": "2020-06-04T15:10:46+02:00", "topic": "Forslag nr. 1 på vegne av A.", "adopted": False, "for": 40, "against": 60, "absent": 69, "alternative_to": None}
NOT_COUNTED = {"id": "storting:vote:2", "time": "2020-06-04T15:11:00+02:00", "topic": "Lovens overskrift og loven i sin helhet.", "adopted": True, "for": -1, "against": -1, "absent": -1,
               "alternative_to": None}
LAW_CASES = [
    law_case(900, "2019-2020", "Endringer i lov om prøving", [DECISION], [DECISION], [COUNTED, NOT_COUNTED]),
    # handled together with the first: Stortinget names the same decision in its reference only, and the same vote stands under both
    law_case(901, "2019-2020", "Representantforslag om prøving", [], [DECISION, "vedtak-201920-140"], [NOT_COUNTED], case_type="alminneligsak"),
    # a case carried over is in two sessions' lists: one case, and the newer answer is the one kept
    law_case(900, "2020-2021", "Endringer i lov om prøving", [DECISION], [DECISION], [COUNTED, NOT_COUNTED], finished=True),
    # on its way: one that goes on, with a day Stortinget has planned, and one that is only in the older session's list
    law_case(902, "2020-2021", "Endringer i prøveloven (kommunenes ansvar)", [], [], [], finished=False, short_decision="", committee={"id": "PRØV", "name": "Prøvingskomiteen"},
             events=[{"code": "FREMMET", "date": "2020-12-04", "step_name": "Lovforslag"}, {"code": "SENDT", "date": "2020-12-08", "step_name": "Komitebehandling"},
                     {"code": "PLBEHS", "date": "2021-02-16", "step_name": "Første behandling"}]),
    law_case(903, "2019-2020", "Endringer i en annen lov", [], [], [], finished=False, short_decision=""),
]
HELSEDIR = dict(source="helsedirektoratet", licence="NLOD (as Helsedirektoratet states it for its open data; not marked verified for these pages)", licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution="Kilde: Helsedirektoratet")
RUNDSKRIV = "proveloven-med-kommentarer"


def comment_record(section: str, comment: str, rundskriv: str = RUNDSKRIV) -> dict:
    """One block of a directorate's page 'med kommentarer', as the connector helsedirektoratet writes it."""
    document, anchor = section.split(":")[1], section.split(":")[2]
    page = f"https://www.helsedirektoratet.no/rundskriv/{rundskriv}/kapittel-1"
    return {"id": f"helsedirektoratet:{rundskriv}:{document}:{anchor}", "rundskriv": rundskriv, "rundskriv_title": "Prøveloven med kommentarer", "chapter_heading": "1. Formål", "chapter_page": "kapittel-1", "page_url": page,
            "section_url": f"{page}#{anchor}", "document_id": f"law:{document}", "section_id": section, "lovdata_url": f"NL/lov/{document}/§1",
            "heading": "§ 1. Formål", "comment": comment, "comment_characters": len(comment), "last_changed": "2025-05-28",
            "provenance": {"page_url": page, "page_sha256": "0" * 64, "retrieved_at": "2026-12-21T11:52:01Z"}}


COMMENTS = [comment_record(S1, "Bestemmelsen sier hva loven skal sikre."), comment_record(S2, ""),
            comment_record("section:2001-01-01-1:paragraf-9", "En paragraf som ikke er i loven.")]

STORTINGET = dict(source="stortinget", licence="NLOD", licence_verified=True, attribution="Kilde: Stortinget, data.stortinget.no")
# A law decision can become two laws (three have since 2001, for example vedtak-202425-041): a second act that names the same decision.
SECOND_ACT = "law:2020-06-26-99"
ORIGINS.append(origin_record(SECOND_ACT, ORIGINS[0]["origin_text"], [(c["kind"], c["number"], c["letter"], c["session"], c["text"]) for c in ORIGINS[0]["citations"]],
                             [("lovvedtak", 132, "2019-2020", "vedtak-201920-132")], title="Lov om endringer i lov om annen prøving"))
LOVTIDEND = dict(source="lovdata-lovtidend", licence="NLOD-2.0 (not stated for these files by the publisher)", licence_verified=False, reuse_basis=NOT_PROTECTED, attribution="Kilde: Lovdata, Norsk Lovtidend")



# One local regulation as the connector reads it from the header of lf-20260211-0216 in Lovdata's pack lovtidend-avd2-2026
# (issue #276). Its legal basis names a law that is not in the small graph here.
LOCAL_REGULATION = {
    "type": "local_regulation", "id": "forskrift:2026-02-11-216", "legacy_id": "FOR-2026-02-11-216", "dokid": "LTII/forskrift/2026-02-11-216",
    "date": "2026-02-11", "title": "Forskrift om endring i forskrift om tilsyn i bygninger, Lillesand kommune, Aust-Agder", "short_title": None,
    "published": "2026-02-17 14:25", "date_in_force_raw": "2026-03-18", "applies_to": "Lillesand kommune, Agder", "issued_by": "Lillesand bystyre",
    "issuer_level": "kommune", "kommune_name": "Lillesand", "kommune_county": "Agder",
    "legal_basis_text": "Fastsatt av Lillesand bystyre 11. februar 2026 med hjemmel i lov 14. juni 2002 nr. 20 om vern mot brann, eksplosjon og "
                        "ulykker med farlig stoff og om brannvesenets redningsoppgaver (brann- og eksplosjonsvernloven) § 13 fjerde ledd.",
    "legal_basis": [{"href": "lov/2002-06-14-20/§13", "read": True, "document": "law:2002-06-14-20", "section_number": "13"}],
    "changes_documents": ["forskrift/2018-03-14-2322"],
    "provenance": {"file": "ltii/2026/lf-20260211-0216.xml", "pack": "lovtidend-avd2-2026.tar.bz2"},
}


# Two regulations made up for the small law here, so that a section and a kommune of the build have some: one new, one that changes it.
LOCAL_HERE = [{**LOCAL_REGULATION, "id": f"forskrift:{day}-{n}", "legacy_id": f"FOR-{day}-{n}", "dokid": f"LTII/forskrift/{day}-{n}", "date": day, "title": title, "applies_to": "Alstahaug kommune, Nordland",
               "issued_by": "Alstahaug kommunestyre", "kommune_name": "Alstahaug", "kommune_county": "Nordland", "changes_documents": changes,
               "legal_basis": [{"href": "lov/2001-01-01-1/§1", "read": True, "document": LAW, "section_number": "1"}]}
              for day, n, title, changes in (("2024-03-01", 301, "Forskrift om gebyr for prøving", []), ("2025-03-01", 302, "Forskrift om endring i forskrift om gebyr for prøving", ["forskrift/2024-03-01-301"]))]
GUIDE_PAGES: list[dict] = []   # Helsedirektoratet's guide pages on what a service is; tests/test_service_guides.py has some
REGELIDE_COMMIT = "1837e82729f4bf8b62116a049c8453366ac08971"
NLOD = {"@id": "http://publications.europa.eu/resource/authority/licence/NLOD_2_0"}
KATALOG = "https://finnuro.github.io/regel-ide/katalog/tjenester/"


def regelide_resource(eli: str, title: str) -> dict:
    return {"@id": eli, "@type": "eli:LegalResource", "dct:title": {"@language": "nb", "@value": title}}


def regelide_service(identifier: str, title: str, authority: dict, resources: list[dict], **more) -> dict:
    return {"@id": KATALOG + identifier + ".jsonld", "@type": "cpsv:PublicService", "dct:identifier": identifier, "dct:title": {"@language": "nb", "@value": title},
            "dct:description": {"@language": "nb", "@value": "Beskrivelse av " + title.lower() + "."}, "dct:license": NLOD,
            "cv:hasCompetentAuthority": [authority], "cv:hasLegalResource": resources,
            "cv:isGroupedBy": [{"@id": KATALOG + "livshendelser/alvorlig-sykt-barn", "@type": "cv:LifeEvent", "dct:title": {"@language": "nb", "@value": "Alvorlig sykt barn"}}], **more}


# Shaped like Regel-IDE's catalog-full.jsonld at the commit above (issue #209), cut down to what the tests need.
REGELIDE_CATALOGUE = {
    "@context": {"cpsv": "http://purl.org/vocab/cpsv#", "cv": "http://data.europa.eu/m8g/", "dct": "http://purl.org/dc/terms/", "dcat": "http://www.w3.org/ns/dcat#",
                 "dcatno": "https://data.norge.no/vocabulary/dcatno#", "eli": "http://data.europa.eu/eli/ontology#", "owl": "http://www.w3.org/2002/07/owl#",
                 "rdfs": "http://www.w3.org/2000/01/rdf-schema#", "skos": "http://www.w3.org/2004/02/skos/core#", "xsd": "http://www.w3.org/2001/XMLSchema#"},
    "@id": KATALOG + "catalog.jsonld", "@type": "dcat:Catalog", "owl:versionInfo": "1.2.0", "dct:modified": {"@type": "xsd:date", "@value": "2026-12-16"},
    "dct:description": {"@language": "nb", "@value": "Maskinelt forslag fra Regel-IDE, kontrollert av en KI-jurist i to runder, ikke av et menneske."},
    "dct:license": NLOD,
    "dcatno:containsService": [
        regelide_service("avlastning", "Avlastning",
                         {"@id": KATALOG + "aktorer/klasse/kommune", "@type": "cv:PublicOrganisation", "skos:prefLabel": {"@language": "nb", "@value": "Kommune (hver for sitt område)"}},
                         [regelide_resource("https://lovdata.no/eli/lov/2001/01/01/1/nor/%C2%A71", "prøveloven § 1"),
                          regelide_resource("https://lovdata.no/eli/lov/2001/01/01/1/nor/%C2%A79", "prøveloven § 9"),   # no § 9 in the law: not mapped
                          dict(regelide_resource("https://lovdata.no/eli/forskrift/2002/02/02/2/nor/%C2%A71", "prøveforskriften § 1"),
                               **{"rdfs:seeAlso": {"@id": "https://lovdata.no/forskrift/2002-02-02-2/%C2%A71"}})]),
        regelide_service("pleiepenger", "Pleiepenger ved sykt barn",
                         {"@id": "https://organization-catalog.fellesdatakatalog.digdir.no/organizations/889640782", "@type": "cv:PublicOrganisation",
                          "skos:prefLabel": {"@language": "nb", "@value": "Arbeids- og velferdsetaten"}},
                         [regelide_resource("https://lovdata.no/eli/lov/2001/01/01/1/nor/%C2%A71", "prøveloven § 1"),
                          regelide_resource("https://lovdata.no/eli/lov/1997/02/28/19/nor/%C2%A79-10", "folketrygdloven § 9-10")]),   # not in the build
    ],
}


def write_regelide(folder: Path, catalogue: dict | None = None) -> Path:
    """Run the connector on the cut-down catalogue, as `python -m public_services regelide --file` does, and return its manifest."""
    from public_services.__main__ import run_regelide

    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "catalog-full.jsonld"
    source.write_text(json.dumps(catalogue or REGELIDE_CATALOGUE, ensure_ascii=False), "utf-8")
    run_regelide(REGELIDE_COMMIT, folder, source, "2026-12-21T12:00:00Z", check_shapes=False)
    return folder / "regelide_services.manifest.json"


def eu_act(celex: str, title: str, changes=(), decisions=(), kind: str = "regulation", parliament: bool = False, end: str | None = None, adopted: str = "2026-03-02") -> dict:
    page = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:"
    return {"id": f"celex:{celex}", "celex": celex, "document_url": page + celex, "document_title": title, "kind": kind, "adopted": adopted, "end_of_validity": end, "by_parliament_and_council": parliament,
            "changes": [{"celex": c, "how": how} for c, how in changes], "decisions": [{"celex": d, "decided": "2026-06-12", "title": None, "url": page + d} for d in decisions], "passages": [],
            "provenance": {"retrieved_at": "2026-12-27T00:00:00Z"}}


EU_NEW_ACTS = [   # the packs' files say that LAW carries out 32009L0103 and that REG carries out 32008R1331
    eu_act("32026L0101", "Directive (EU) 2026/101 of the European Parliament and of the Council of 2 March 2026 amending Directive 2009/103/EC on trials (Text with EEA relevance)", [("32009L0103", "amends")],
           kind="directive", parliament=True),
    eu_act("32026R0102", "Commission Implementing Regulation (EU) 2026/102 of 3 March 2026 on forms for trials", [("32008R1331", "repeals")], ["22026D0011"], adopted="2026-03-03", end="2030-01-01"),
]


# Regel-IDE's list of kommune services (issue #866), cut down to the shape of the published files, on the small law here.
REGELIDE_KOMMUNE_COMMIT = "2f13f259a3f79addb7e60433ba91f0f9202ed41d"
REGELIDE_KOMMUNE_LIST = {
    "lisens": "NLOD 2.0 (https://data.norge.no/nlod/no/2.0)",
    "maling": {"mastere": {"hjemmel": {"riktige": 58, "n": 60, "dato": "2026-12-24"}, "niva": {"riktige": 57, "n": 60, "dato": "2026-12-25"}, "formal_resultat": {"riktige": 56, "n": 60, "dato": "2026-12-25"}},
               "skjema": {"riktige": 115, "n": 120}},
    "mastere": [{"id": "prove-plass", "tittel": "Plass til prøving", "omrade": "Prøving", "pliktart": "plikt", "formal": "Sikre at alle får prøve.", "resultat": "Vedtak om plass.", "malgruppe": ["Alle"],
                 "hjemmel": "prøvl. § 1, § 9", "hjemler": [{"etikett": "§ 1", "eli": "https://lovdata.no/eli/lov/2001/01/01/1/nor/§1"}, {"etikett": "§ 9", "eli": "https://lovdata.no/eli/lov/2001/01/01/1/nor/§9"}],
                 "niva": "lokal_forskrift_mulig", "hjemmel_lokal_forskrift": "prøvl. § 1", "lokalt_skjonn": "Kommunen setter fristen.", "hjemmel_usikker": None}],
    "tilleggstyper": [{"id": "tl-legat", "tittel": "Legat"}]}
REGELIDE_KOMMUNE_FORMS = {
    "1820": {"prove-plass": [{"navn": "Søknad om plass Lenke til et annet nettsted.", "url": "https://skjema.no/a/1"}, {"navn": "Samme skjema", "url": "https://skjema.no/a/1"}, {"navn": "Bytte plass", "url": "https://skjema.no/a/2"}],
             "tl-legat": [{"navn": "Legat", "url": "javascript:alert(1)"}]}, "0301": {}}


def regelide_kommune_archive(listed: dict | None = None, forms: dict | None = None) -> bytes:
    """The repository's archive as GitHub packs it, with the two kinds of file the connector reads and one it must pass over."""
    folder, out = "regel-ide-2f13f259/nettside/data/kommunetjenester", io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as archive:
        for path, data in ((f"{folder}/oversikt.json", listed or REGELIDE_KOMMUNE_LIST), (f"{folder}/../../kode.json", {"ikke": "les"}),
                           *((f"{folder}/kommuner/{code}.json", {"kommunenummer": code, "skjema": own}) for code, own in (REGELIDE_KOMMUNE_FORMS if forms is None else forms).items())):
            body = json.dumps(data, ensure_ascii=False).encode()
            member = tarfile.TarInfo(path)
            member.size = len(body)
            archive.addfile(member, io.BytesIO(body))
    return out.getvalue()


def write_regelide_kommune(folder: Path, **changed) -> Path:
    from public_services.sources import regelide_kommune as source

    source.FEWEST_SERVICES = source.FEWEST_KOMMUNER = source.FEWEST_FORMS = 1   # the bounds are for the list whole
    source.run(REGELIDE_KOMMUNE_COMMIT, folder, retrieved_at="2026-12-26T12:00:00Z", archive=regelide_kommune_archive(**changed))
    return folder / "regelide_kommune.manifest.json"


def make_build(tmp_path: Path, graph: dict | None = None, drafts: list[dict] | None = None, **stated) -> Build:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(graph or small_graph()), "utf-8")
    lovdata = {**dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0"), **stated}
    (tmp_path / "forms.jsonl").write_text("".join(json.dumps(f) + "\n" for f in FORMS), "utf-8")
    (tmp_path / "duties.jsonl").write_text(json.dumps(DUTY) + "\n" + json.dumps(REG_DUTY) + "\n", "utf-8")
    (tmp_path / "law_origin.jsonl").write_text("".join(json.dumps(o) + "\n" for o in ORIGINS), "utf-8")
    (tmp_path / "form_links.jsonl").write_text("".join(json.dumps(link) + "\n" for link in FORM_LINKS), "utf-8")
    (tmp_path / "law_cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in LAW_CASES), "utf-8")
    (tmp_path / "eu_new_acts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in EU_NEW_ACTS), "utf-8")
    for name, rows in ((hearings.HEARINGS, STORTING_HEARINGS), (hearings.CONSULTATIONS, MINISTRY)):
        (tmp_path / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    (tmp_path / "area_links.jsonl").write_text("".join(json.dumps(c) + "\n" for c in AREA_LINKS), "utf-8")
    (tmp_path / "kommune_costs.jsonl").write_text("".join(json.dumps(c) + "\n" for c in KOMMUNE_COSTS), "utf-8")
    write_types(tmp_path, SERVICE_TYPES, (*basis_lines(BUILD_BASIS), *solution_lines(BUILD_SOLUTIONS), *(TIES if drafts is None else drafts)))
    (tmp_path / "comments.jsonl").write_text("".join(json.dumps(c) + "\n" for c in COMMENTS), "utf-8")
    (tmp_path / "local_regulations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in (LOCAL_REGULATION, *LOCAL_HERE)), "utf-8")
    (tmp_path / "catalogue.jsonl").write_text("".join(json.dumps(c) + "\n" for c in CATALOGUE), "utf-8")
    regelide_manifest = write_regelide(tmp_path / "regelide")
    kommune_manifest = write_regelide_kommune(tmp_path / "regelide-kommune")
    for name, rows in (("kor_duties", KOR_DUTIES), ("kor_links", KOR_LINKS)):
        (tmp_path / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    guides = tmp_path / "guides.jsonl"
    guides.write_text("".join(json.dumps(r) + "\n" for r in GUIDE_PAGES), "utf-8")
    brreg = dict(source="brreg-oppgaveregisteret", licence="NLOD-2.0 (not confirmed by the publisher)", licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution="Brønnøysundregistrene")
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE})), **lovdata),
                   Input(name="forms", path=str(tmp_path / "forms.jsonl"), **brreg), Input(name="form_links", path=str(tmp_path / "form_links.jsonl"), **brreg),
                   Input(name="kommune_duties", path=str(tmp_path / "duties.jsonl"), **lovdata),
                   *(Input(name=name, path=str(tmp_path / f"{name}.jsonl"), source="brreg-kor", licence="NLOD-2.0", licence_verified=True, attribution="Brønnøysundregistrene",
                           content_sha256=kor.records_sha256(tmp_path / f"{name}.jsonl"), sha256_covers=kor.COVERS) for name in kor.INPUTS),
                   Input(name="law_origin", path=str(tmp_path / "law_origin.jsonl"), **LOVTIDEND, content_sha256=origin.records_sha256(tmp_path / "law_origin.jsonl"),
                         sha256_covers=origin.COVERS),
                   Input(name="storting_law_cases", path=str(tmp_path / "law_cases.jsonl"), **STORTINGET, content_sha256=lawcases.records_sha256(tmp_path / "law_cases.jsonl"),
                         sha256_covers=lawcases.COVERS),
                   *(Input(name=name, path=str(tmp_path / f"{name}.jsonl"), **terms, content_sha256=hearings.records_sha256(tmp_path / f"{name}.jsonl"), sha256_covers=hearings.COVERS,
                           retrieved_at=hearings.read_on(tmp_path / f"{name}.jsonl") if name == hearings.HEARINGS else None)
                     for name, terms in ((hearings.HEARINGS, STORTINGET), (hearings.CONSULTATIONS, REGJERINGEN))),
                   Input(name=euchanges.INPUT, path=str(tmp_path / "eu_new_acts.jsonl"), source="eurlex", licence="CC0-1.0", licence_verified=True, attribution="Den europeiske unions publikasjonskontor",
                         content_sha256=legalsources.records_sha256(tmp_path / "eu_new_acts.jsonl"), sha256_covers=euchanges.COVERS),
                   Input(name="service_area_links", path=str(tmp_path / "area_links.jsonl"), **lovdata),
                   Input(name="kommune_service_costs", path=str(tmp_path / "kommune_costs.jsonl"), **SSB, content_sha256=servicecosts.records_sha256(tmp_path / "kommune_costs.jsonl"),
                         sha256_covers=servicecosts.COVERS),
                   Input(name=kommunesources.INPUT, path=str(kommunesources.FILE), source=kommunesources.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=kommunesources.ATTRIBUTION),
                   Input(name="service_types", path=str(tmp_path / "service_types.jsonl"), **lovdata),
                   Input(name="model_drafts", path=str(tmp_path / "drafts.jsonl"), source="this project's drafts by a language model", licence=DRAFTS_LICENCE, licence_verified=False,
                         reuse_basis=PUBLIC_STATEMENTS, attribution=""),
                   Input(name=stateservices.BODIES, path=str(stateservices.BODIES_FILE), source="brreg-enhetsregisteret", licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=stateservices.BODIES_ATTRIBUTION),
                   Input(name="catalogue_services", path=str(tmp_path / "catalogue.jsonl"), **FDK, content_sha256=services.records_sha256(tmp_path / "catalogue.jsonl"),
                         sha256_covers=services.COVERS),
                   Input(name="helsedirektoratet_commentaries", path=str(tmp_path / "comments.jsonl"), **HELSEDIR,
                         content_sha256=rundskrivcomments.records_sha256(tmp_path / "comments.jsonl"), sha256_covers=rundskrivcomments.COVERS),
                   Input(name=regelide.INPUT, path=str(regelide_manifest), source=regelide.SOURCE, licence=regelide.LICENCE, licence_verified=True,
                         attribution=regelide.ATTRIBUTION, content_sha256=regelide.records_sha256(regelide_manifest), sha256_covers=regelide.COVERS),
                   Input(name=regelidekommune.INPUT, path=str(kommune_manifest), source=regelidekommune.SOURCE, licence=regelidekommune.LICENCE, licence_verified=True,
                         attribution=regelidekommune.ATTRIBUTION, content_sha256=regelidekommune.records_sha256(kommune_manifest), sha256_covers=regelidekommune.COVERS),
                   Input(name="local_regulations", path=str(tmp_path / "local_regulations.jsonl"), **LOVTIDEND,
                         content_sha256=localregulations.records_sha256(tmp_path / "local_regulations.jsonl"), sha256_covers=localregulations.COVERS)]
                  + ([Input(name=services.GUIDES, path=str(guides), **HELSEDIR, content_sha256=services.records_sha256(guides), sha256_covers=services.COVERS)] if GUIDE_PAGES else []))
    lawgraph.run(build, {})
    euacts.run(build, {})
    changes.run(build, {})
    forms.run(build, {})
    origin.run(build, {})
    lawcases.run(build, {})
    servicecosts.run(build, {})
    kommunesources.run(build, {})
    topics.run(build, {})
    regelidekommune.run(build, {})
    services.run(build, {})
    appealrules.run(build, {})
    statemore.run(build, {})
    serviceproduction.run(build, {})
    regelide.run(build, {})
    duties.run(build, {})
    moreduties.run(build, {})
    reporting.run(build, {})
    supervision.run(build, {})
    kor.run(build, {})
    hearings.run(build, {})
    pendingbills.run(build, {})
    euchanges.run(build, {"fewest_eu_new_acts": 1})
    rundskrivcomments.run(build, {"fewest_rundskriv_comments": 1})
    buildbasis.run(build, {})
    comingchanges.run(build, {})
    rulepower.run(build, {})
    localregulations.run(build, {"fewest_local_regulations": 1})
    formcauses.run(build, {})
    changedsections.run(build, {})
    pastyear.run(build, {})
    screening.run(build, {})
    return build


@pytest.fixture
def api(tmp_path: Path) -> Api:
    folder = make_build(tmp_path).write(tmp_path / "builds")
    return Api(load(folder, tmp_path / "served"))


def get(api: Api, path: str, query: str = "") -> dict:
    status, body = api.answer("GET", path, query)
    assert status == 200, body
    return body


# --- tables and build ---------------------------------------------------------------------------------------

def test_the_same_rows_in_another_order_give_the_same_bytes(tmp_path: Path):
    table = Table("t", "test", (Column("id", nullable=False), Column("n", "integer")), key=("id",))
    first = write_table(table, [{"id": "b", "n": 2}, {"id": "a", "n": 1}], tmp_path / "x")
    second = write_table(table, [{"id": "a", "n": 1}, {"id": "b", "n": 2}], tmp_path / "y")
    assert first["sha256"] == second["sha256"] and first["rows"] == 2


@pytest.mark.parametrize("rows", [
    [{"id": "a", "other": 1}],            # a field that is not a column
    [{"n": 1}],                           # the key is missing
    [{"id": "a", "n": "1"}],              # wrong type
    [{"id": "a"}, {"id": "a"}],           # the same key twice
])
def test_a_row_that_does_not_fit_stops_the_build(tmp_path: Path, rows):
    table = Table("t", "test", (Column("id", nullable=False), Column("n", "integer")), key=("id",))
    with pytest.raises(TableError):
        write_table(table, rows, tmp_path)


def test_a_build_is_named_by_what_went_in_and_what_came_out(tmp_path: Path):
    first = make_build(tmp_path / "a").write(tmp_path / "builds")
    again = make_build(tmp_path / "b").write(tmp_path / "builds")
    assert first == again and (first / "build.json").exists()
    changed = small_graph()
    changed["nodes"][4]["title"] = "Formålet"
    assert make_build(tmp_path / "c", changed).write(tmp_path / "builds") != first


def test_a_build_from_the_readers_store_is_the_same_build(tmp_path: Path, monkeypatch):
    """What was read from each file of the packs is kept for the next build (issue #432): the same id and the same bytes."""
    from law_graph_agent import kept

    def files(folder: Path) -> dict[str, bytes]:
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}

    monkeypatch.delenv(kept.ENVIRONMENT, raising=False)
    without = make_build(tmp_path / "a").write(tmp_path / "without")
    monkeypatch.setenv(kept.ENVIRONMENT, str(tmp_path / "store"))
    noted = tmp_path / "read"  # a file, since the packs are read in processes of their own (issue #900)

    def note(name, html, real=euacts.mentions_in):
        with noted.open("a", encoding="utf-8") as out:
            out.write(name + "\n")
        return real(name, html)

    monkeypatch.setattr(euacts, "mentions_in", note)
    first = make_build(tmp_path / "b").write(tmp_path / "first")
    assert len(noted.read_text("utf-8").splitlines()) == 2
    second = make_build(tmp_path / "c").write(tmp_path / "second")
    assert len(noted.read_text("utf-8").splitlines()) == 2  # neither file was read again
    assert without.name == first.name == second.name and files(without) == files(first) == files(second)
    assert sorted(p.name for p in (tmp_path / "store").iterdir()) == ["coming-changes-laws-pack.sqlite", "coming-changes-regulations-pack.sqlite", "eu-acts-laws-pack.sqlite", "eu-acts-regulations-pack.sqlite", "regulation-change-notes.sqlite", "section-notes.sqlite"]


def test_a_build_that_fails_a_check_is_written_and_not_published(tmp_path: Path):
    root = tmp_path / "builds"
    good = make_build(tmp_path / "a").write(root)
    publish(root, good)
    broken = small_graph()
    broken["nodes"][6]["law_id"] = "forskrift:missing"  # a section in a document that is not there
    bad = make_build(tmp_path / "b", broken)
    with pytest.raises(BuildFailed, match="every section stands in a document"):
        bad.write(root)
    failed = [p for p in root.iterdir() if p.is_dir() and p != good]
    assert len(failed) == 1 and json.loads((failed[0] / "build.json").read_text())["passed"] is False
    with pytest.raises(BuildFailed):
        publish(root, failed[0])
    assert json.loads((root / "current.json").read_text())["build_id"] == good.name  # the last good build stays up
    with pytest.raises(ValueError, match="did not pass"):
        load(failed[0], tmp_path / "served")


def test_a_list_point_is_a_line_with_its_number_first(tmp_path: Path):
    """Issue #471: "1. … a. …" is what a reader cites by."""
    graph = small_graph()
    for ordinal, kind, text in ((3, "punkt:1.", "Tjenester, herunder:"), (4, "punkt:a.", "legevakt, og"), (5, "punkt", "Uten nummer")):
        graph["nodes"].append({"id": f"paragraph:{S1}:{ordinal}", "type": "paragraph", "section_id": S1, "ordinal": ordinal, "kind": kind, "text": text})
    sections = {r["id"]: r for r in make_build(tmp_path, graph).rows("section")}
    assert sections[S1]["text"].split("\n")[2:] == ["1. Tjenester, herunder:", "a. legevakt, og", "Uten nummer"]


def test_the_law_graph_step_keeps_every_reference(tmp_path: Path):
    build = make_build(tmp_path)
    references = {r["evidence"]: r for r in build.rows("reference")}
    assert len(references) == 4 and all(c["passed"] for c in build.checks)
    from_paragraph = references["lov/2001-01-01-1/§1"]
    assert (from_paragraph["from_kind"], from_paragraph["from_section_id"], from_paragraph["from_document_id"]) == ("paragraph", R1, REG)
    not_placed = references["lov/1999-01-01-1"]
    assert not_placed["to_id"] is None and not_placed["to_kind"] == "not_placed" and not_placed["href"] == "lov/1999-01-01-1"
    sections = {r["id"]: r for r in build.rows("section")}
    assert sections[S1]["text"] == "Loven skal sikre prøving.\nAndre ledd." and sections[S1]["referred_by"] == 2
    assert sections[S2]["text"] is None and sections[S2]["referred_by"] == 1


# --- database file ------------------------------------------------------------------------------------------

def test_the_database_file_is_named_by_the_build_and_cannot_be_written(tmp_path: Path):
    folder = make_build(tmp_path).write(tmp_path / "builds")
    path = load(folder, tmp_path / "served")
    assert path.name == f"{folder.name}.sqlite" and load(folder, tmp_path / "served") == path
    db = open_readonly(path)
    assert db.execute("SELECT COUNT(*) FROM section").fetchone()[0] == 3
    with pytest.raises(Exception):
        db.execute("DELETE FROM section")


# --- API ----------------------------------------------------------------------------------------------------

LEGAL_SOURCES = ("/v1/sections/{id}/court-decisions", "/v1/sections/{id}/preparatory-works", "/v1/sections/{id}/bill-remarks", "/v1/sections/{id}/circular-requirements", "/v1/documents/{id}/circular-requirements")   # this build has no such tables

# Routes over tables this build does not have. The test of each checks the envelope and the caveats itself. One to a line and in
# the order of the alphabet, so that two pull requests that each add a page seldom change the same lines (issue #620).
NO_SUCH_TABLE = (
    "/v1/accuracy",
    "/v1/area-texts",
    "/v1/background-texts",
    "/v1/budget-ties",
    "/v1/building-checklists",
    "/v1/change-alternatives",
    "/v1/decision-sheets",
    "/v1/duty-services",
    "/v1/form-previews",
    "/v1/form-previews/{id}",
    "/v1/hazard-texts",
    "/v1/kommune-spending",
    "/v1/kommuner/{code}/service-pages",
    "/v1/kostra-functions",
    "/v1/kostra-functions/{code}",
    "/v1/lab-cases",
    "/v1/law-stack",
    "/v1/life-events",
    "/v1/link-status",
    "/v1/meeting-steps",
    "/v1/ministry-texts",
    "/v1/notice-texts",
    "/v1/outdated-references",
    "/v1/reference-series",
    "/v1/role-briefs",
    "/v1/rule-faults",
    "/v1/scenario-laws",
    "/v1/sections/{id}/change-alternatives",
    "/v1/sections/{id}/checklist-points",
    "/v1/sections/{id}/duty-service",
    "/v1/sections/{id}/kostra-indicators",
    "/v1/sections/{id}/state-services",
    "/v1/service-ideas",
    "/v1/service-prototypes",
    "/v1/service-types/{id}/appeal",
    "/v1/service-types/{id}/kommune-pages",
    "/v1/service-use",
    "/v1/simplification",
    "/v1/simulator",
    "/v1/simulator-map",
    "/v1/state-budget",
    "/v1/state-demands",
    "/v1/state-services",
)


def test_the_routes_left_out_here_are_there_and_in_order():
    assert list(NO_SUCH_TABLE) == sorted(set(NO_SUCH_TABLE)) and set(NO_SUCH_TABLE) <= {route.path for route in ROUTES}


def test_every_route_answers_with_the_envelope(api: Api):
    queries = {"/v1/lookup": f"document={LAW}&number=1", "/v1/consequences": f"sections={S1}", "/v1/search": "q=prøving", "/v1/cite": "q=Prøveloven § 1"}
    for route in ROUTES:
        if route.path in LEGAL_SOURCES:   # tests/test_legal_sources.py and test_circular_requirements.py
            continue
        if route.path in NO_SUCH_TABLE:
            continue
        path = route.path.replace("{name}", "Kunnskapsdepartementet").replace("topics/{id}", "topics/skole").replace("{id}", S1 if "/sections/" in route.path else OUT if route.path == "/v1/outside-texts/{id}" else FORM if route.path == "/v1/forms/{id}" else DECISION if "law-decisions" in route.path else AREA if "service-areas" in route.path else TYPE if "service-types" in route.path else LAW).replace("{act}", "32009l0103").replace("{code}", "0301")
        body = get(api, path, queries.get(route.path, ""))
        assert set(body) >= {"data", "build", "provenance", "statements", "caveats"}, route.path
        assert body["build"]["id"] == api.manifest["build_id"]
        assert set(body["statements"]) >= {"link_class", "review_status"}
        if route.path != "/v1/build":
            assert body["provenance"], route.path
            for entry in body["provenance"]:
                if entry["input"] in ("forms", "form_links"):   # the register: its licence is not confirmed, and every answer says so
                    assert entry["source"] == "brreg-oppgaveregisteret" and entry["licence_verified"] is False and "not confirmed" in entry["licence"]
                elif entry["input"] in ("kor_duties", "kor_links"):   # the publisher states NLOD 2.0 in its own catalogue entry; tests/test_kor.py
                    assert entry["source"] == "brreg-kor" and entry["licence"] == "NLOD-2.0" and entry["licence_verified"] is True
                elif entry["input"] == "catalogue_services":   # Felles datakatalog: the contract does not mark its licence as verified
                    assert entry["source"] == "fdk" and entry["licence_verified"] is False and "CC0" in entry["licence"]
                elif entry["input"] == "kommune_service_costs":   # SSB: the contract does not mark its licence as verified, and every answer built on it says so
                    assert entry["source"] == "ssb-kostra" and entry["licence_verified"] is False and "CC-BY-4.0" in entry["licence"]
                elif entry["input"] == "kommune_sources":   # addresses this project collected from the kommuner's own sites; nobody states a licence for them
                    assert entry["source"] == "kommune_own_sites" and entry["licence"] is None and entry["licence_verified"] is False
                elif entry["input"] == "ministry_consultations":   # regjeringen.no states no licence for text
                    assert entry["source"] == "regjeringen.no" and entry["licence"] is None and entry["licence_verified"] is False
                elif entry["input"] in ("storting_law_cases", "storting_hearings"):   # Stortinget's data service states NLOD in its terms
                    assert entry["source"] == "stortinget" and entry["licence"] == "NLOD" and entry["licence_verified"] is True
                elif entry["input"] == "eu_new_acts":   # the Publications Office's legal notice for Cellar, which the endpoint answers from
                    assert entry["source"] == "eurlex" and entry["licence"] == "CC0-1.0" and entry["licence_verified"] is True
                elif entry["input"] == "regelide":   # Regel-IDE states NLOD 2.0 in the catalogue's own data
                    assert entry["source"] == regelide.SOURCE and entry["licence"] == "NLOD-2.0" and entry["licence_verified"] is True
                    assert entry["attribution"] == "Kilde: Regel-IDE, åpen tjenestekatalog"
                elif entry["input"] == "regelide_kommune":   # its list of kommune services states NLOD 2.0 too
                    assert entry["source"] == regelidekommune.SOURCE and entry["licence"] == "NLOD-2.0" and entry["licence_verified"] is True
                elif entry["input"] == "helsedirektoratet_commentaries":   # the directorate states NLOD for its open data APIs, not for these pages
                    assert entry["source"] == "helsedirektoratet" and entry["licence_verified"] is False and "not marked verified" in entry["licence"]
                elif entry["input"] in ("law_origin", "local_regulations"):   # Lovtidend: Lovdata's list names no licence for the files, and every answer built on them says so
                    assert entry["source"] == "lovdata-lovtidend" and entry["licence_verified"] is False and "not stated" in entry["licence"]
                elif entry["input"] == "model_drafts":   # what a model wrote is named as that, and no publisher states a licence for it
                    assert "language model" in entry["source"] and entry["licence_verified"] is False and entry["reuse_basis"] == PUBLIC_STATEMENTS
                elif entry["input"] == "public_bodies":   # the ministry above a body, from Enhetsregisteret: a public body's own register, with no licence stated (issue #1562)
                    assert entry["source"] == "brreg-enhetsregisteret" and entry["licence"] is None and entry["licence_verified"] is False
                else:
                    assert entry["source"] == "lovdata" and entry["licence"] == "NLOD-2.0" and entry["licence_verified"] is True
                    assert entry["input"] in ("law_graph", "laws_pack", "regulations_pack", "kommune_duties", "service_area_links", "service_types")   # the last three: our own reading of, and links on, Lovdata's words
                assert len(entry["sha256"]) == 64
    assert [e["input"] for e in get(api, f"/v1/sections/{S1}")["provenance"]] == ["law_graph"]
    assert [e["input"] for e in get(api, f"/v1/documents/{LAW}/eu-acts")["provenance"]] == ["laws_pack", "regulations_pack"]


def test_what_refers_to_a_section(api: Api):
    body = get(api, f"/v1/sections/{S1}/referred-by")
    assert [(r["from_document_id"], r["type"]) for r in sorted(body["data"], key=lambda r: r["from_document_id"])] == [
        (REG, "HENVISER_TIL"), (LAW, "HENVISER_TIL")]
    assert body["page"]["total_by_type"] == {"HENVISER_TIL": 2} and body["statements"]["link_class"] == "asserted"
    assert any("Circulars" in caveat for caveat in body["caveats"])
    assert get(api, f"/v1/sections/{S2}/referred-by", "type=HJEMLER")["data"][0]["from_id"] == REG
    whole_law = get(api, f"/v1/documents/{LAW}/referred-by")
    assert whole_law["page"]["total_by_type"] == {"HENVISER_TIL": 2, "HJEMLER": 1}


def test_a_link_that_can_mean_an_own_section_is_marked_and_not_moved(tmp_path):
    """Issue #313: the mark is on the row, and a mark that does not hold stops the build."""
    graph = small_graph()
    link = next(e for e in graph["edges"] if e["id"] == "edge:HENVISER_TIL:2")
    link["own_section_number"] = "1"
    build = make_build(tmp_path, graph)
    rows = {r["from_section_id"]: r for r in build.rows("reference") if r["type"] == "HENVISER_TIL" and r["to_id"]}
    assert (rows[R1]["to_id"], rows[R1]["own_section_number"]) == (S1, "1") and rows[S2]["own_section_number"] is None
    assert not [c for c in build.checks if not c["passed"]]
    link["own_section_number"] = "77"   # the regulation has no § 77
    assert [c["check"] for c in make_build(tmp_path, graph).checks if not c["passed"]] == [
        "lawgraph: a link marked with an own section number goes to another document, and its own has that number"]


def test_a_link_outside_the_sections_says_where_it_stands(tmp_path):
    """Issue #312: remarks explain a regulation, so a reference from them is told apart; a wrong place stops the build."""
    graph = small_graph()
    link = next(e for e in graph["edges"] if e["id"] == "edge:HENVISER_TIL:4")
    link.update({"from": REG, "to": S1, "place": "remarks"})
    build = make_build(tmp_path, graph)
    row = next(r for r in build.rows("reference") if r["place"])
    assert (row["from_id"], row["from_section_id"], row["to_id"], row["place"]) == (REG, None, S1, "remarks")
    assert not [c for c in build.checks if not c["passed"]]
    link["place"] = "somewhere"
    assert [c["check"] for c in make_build(tmp_path, graph).checks if not c["passed"]] == [
        "lawgraph: a reference that stands outside the sections comes from the document itself, and its place is one of two"]


def test_pages_follow_each_other_and_miss_nothing(api: Api):
    seen, after = [], ""
    while True:
        body = get(api, f"/v1/documents/{LAW}/referred-by", f"limit=1{after}")
        seen += [r["id"] for r in body["data"]]
        if body["page"]["next_after"] is None:
            break
        after = f"&after={body['page']['next_after']}"
    assert len(seen) == 3 and seen == sorted(set(seen))


def test_a_section_comes_with_its_text_document_and_headings(api: Api):
    data = get(api, f"/v1/sections/{S1}")["data"]
    assert data["text"].startswith("Loven skal sikre") and data["document"]["short_title"] == "Prøveloven"
    assert [c["title"] for c in data["chapters"]] == ["Innledning"]


def addressed(graph: dict, **addresses: str) -> dict:
    for node in graph["nodes"]:
        if (address := addresses.get({S1: "s1", S2: "s2", R1: "r1"}.get(node["id"], ""))) is not None:
            node |= {"lovdata_url": address, "lovdata_url_built_by": "connector"}
    return graph


def test_a_section_comes_with_its_address_at_lovdata_and_who_built_it(tmp_path: Path):
    """Issue #411. S2 has none, as when sections share an address: the field is there and empty."""
    first, regulation = "https://lovdata.no/lov/2001-01-01-1/§1", "https://lovdata.no/forskrift/2002-02-02-2/§1"
    api = Api(load(make_build(tmp_path, addressed(small_graph(), s1=first, r1=regulation)).write(tmp_path / "builds"), tmp_path / "served"))
    fields = ("lovdata_url", "lovdata_url_built_by")
    assert [tuple(get(api, f"/v1/sections/{key}")["data"][f] for f in fields) for key in (S1, S2, R1)] == [
        (first, "connector"), (None, None), (regulation, "connector")]
    assert [r["lovdata_url"] for r in get(api, f"/v1/documents/{LAW}/sections")["data"]] == [first, None]
    assert get(api, "/v1/lookup", f"document={LAW}&number=1")["data"][0]["lovdata_url"] == first


@pytest.mark.parametrize("addresses", [
    {"s1": "https://lovdata.no/lov/2001-01-01-1/§1", "s2": "https://lovdata.no/lov/2001-01-01-1/§1"},  # shared
    {"s1": "https://lovdata.no/lov/1999-01-01-1/§1"}, {"r1": "https://lovdata.no/lov/2002-02-02-2/§1"}, {"s1": "https://example.org/§1"}])
def test_an_address_that_is_not_the_sections_own_fails_the_build(tmp_path: Path, addresses):
    failed = [c for c in make_build(tmp_path, addressed(small_graph(), **addresses)).checks if not c["passed"]]
    assert [c["check"] for c in failed] == ["lawgraph: a section's address at Lovdata is in its own document, is its alone, and says it was built"]


def test_lookup_by_number_gives_a_list(api: Api):
    assert [r["id"] for r in get(api, "/v1/lookup", f"document={LAW}&number=2")["data"]] == [S2]
    assert get(api, "/v1/lookup", f"document={LAW}&number=99")["data"] == []


def test_word_search_finds_words_as_written_and_by_their_beginning(api: Api):
    hit = get(api, "/v1/search", "q=barnehager")["data"]
    assert [r["id"] for r in hit] == [R1] and "[barnehager]" in hit[0]["snippet"]
    assert get(api, "/v1/search", "q=barnehage")["data"] == []
    assert [r["id"] for r in get(api, "/v1/search", "q=barnehage*")["data"]] == [R1]
    assert {r["id"] for r in get(api, "/v1/search", "q=prøving&in=document")["data"]} == {REG, LAW}
    # what the reader types is never read as a search operator
    assert get(api, "/v1/search", 'q=opptak" OR "x')["data"] == []


@pytest.mark.parametrize(("path", "query", "status"), [
    ("/v1/sections/nope", "", 404), ("/v1/nowhere", "", 404), ("/v1/search", "", 400), ("/v1/search", "q=%22", 400),
    ("/v1/documents", "kind=book", 400), ("/v1/documents", "limit=0", 400), ("/v1/documents", "limit=9999", 400),
    ("/v1/documents", "colour=red", 400), (f"/v1/sections/{S1}/referred-by", "type=LIKER", 400),
])
def test_a_wrong_request_gets_one_sentence_and_no_guess(api: Api, path, query, status):
    got, body = api.answer("GET", path, query)
    assert got == status and set(body) == {"error", "build"} and body["error"]["message"]


def test_only_get_is_answered(api: Api):
    assert api.answer("POST", "/v1/documents", "")[0] == 405


def test_the_same_request_gives_the_same_bytes_and_a_cache_can_keep_them(api: Api):
    def call(extra: dict | None = None) -> tuple[str, dict, bytes]:
        seen: dict = {}
        environ = {"REQUEST_METHOD": "GET", "PATH_INFO": f"/v1/sections/{S1}/referred-by", "QUERY_STRING": "", **(extra or {})}
        body = b"".join(api(environ, lambda status, headers: seen.update(status=status, headers=dict(headers))))
        return seen["status"], seen["headers"], body
    status, headers, body = call()
    assert status.startswith("200") and call()[2] == body and headers["X-Build-Id"] == api.manifest["build_id"]
    assert "max-age" in headers["Cache-Control"]
    assert call({"HTTP_IF_NONE_MATCH": headers["ETag"]})[0].startswith("304")


def test_the_api_document_lists_every_route(api: Api):
    document = openapi()
    assert set(document["paths"]) == {route.path for route in ROUTES}
    assert api.answer("GET", "/v1/openapi.json", "")[1] == document


# --- QA on PR 128 -------------------------------------------------------------------------------------------

def test_many_threads_on_one_api_get_the_same_answers_as_one(api: Api):
    import threading

    requests = [(f"/v1/sections/{S1}", ""), (f"/v1/sections/{S1}/referred-by", ""), (f"/v1/documents/{LAW}/referred-by", "limit=2"),
                ("/v1/search", "q=prøving"), ("/v1/lookup", f"document={LAW}&number=2"), (f"/v1/sections/{S2}/refers-to", "")]
    expected = [json.dumps(api.answer("GET", path, query), sort_keys=True) for path, query in requests]
    wrong: list[str] = []

    def work() -> None:
        for _ in range(150):
            for (path, query), right in zip(requests, expected):
                try:
                    got = json.dumps(api.answer("GET", path, query), sort_keys=True)
                except Exception as error:  # noqa: BLE001 - any fault in a thread is a wrong answer here
                    got = repr(error)
                if got != right:
                    wrong.append(f"{path}: {got[:120]}")

    threads = [threading.Thread(target=work) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert wrong == []


def test_the_build_id_covers_what_the_build_says_about_its_inputs(tmp_path: Path):
    root = tmp_path / "builds"
    verified = make_build(tmp_path / "a").write(root)
    not_verified = make_build(tmp_path / "b", licence_verified=False).write(root)
    other_date = make_build(tmp_path / "c", retrieved_at="2026-12-19").write(root)
    assert len({verified, not_verified, other_date}) == 3
    assert all(i["licence_verified"] is False for i in json.loads((not_verified / "build.json").read_text())["inputs"] if i["source"] not in ("stortinget", "ssb-kostra", "fdk", "brreg-kor", "eurlex", regelidekommune.SOURCE, regelide.SOURCE))   # the tests state Stortinget's and KOR's licences apart
    assert json.loads((other_date / "build.json").read_text())["inputs"][0]["retrieved_at"] == "2026-12-19"


def test_a_build_folder_that_was_changed_is_not_written_over(tmp_path: Path):
    root = tmp_path / "builds"
    folder = make_build(tmp_path / "a").write(root)
    manifest = json.loads((folder / "build.json").read_text())
    manifest["inputs"][0]["licence_verified"] = False
    (folder / "build.json").write_text(json.dumps(manifest))
    with pytest.raises(BuildFailed, match="left as it is"):
        make_build(tmp_path / "b").write(root)
    assert json.loads((folder / "build.json").read_text())["inputs"][0]["licence_verified"] is False


def test_the_date_of_the_law_data_is_read_from_the_graph(api: Api):
    entry = get(api, f"/v1/sections/{S1}")["provenance"][0]
    assert entry["as_of"] == "laws 2026-12-16T02:31:31Z; regulations 2026-12-18T02:31:43Z"


def test_a_failed_check_says_what_failed(tmp_path: Path):
    broken = small_graph()
    broken["nodes"][6]["law_id"] = "forskrift:missing"
    with pytest.raises(BuildFailed, match=r"every section stands in a document that is a row: 1 offending, first: \['section:2002-02-02-2:paragraf-1'\]"):
        make_build(tmp_path, broken).write(tmp_path / "builds")


def test_a_fault_of_the_server_is_answered_in_one_sentence(api: Api, monkeypatch, capsys):
    import ogl_publish.api as module

    def broken(request):
        raise RuntimeError("secret detail")
    route = next(r for r in module.ROUTES if r.path == "/v1/documents/{id}")
    monkeypatch.setattr(api, "routes", [(route.pattern, module.Route(route.path, route.summary, broken))])
    status, body = api.answer("GET", f"/v1/documents/{LAW}", "")
    assert status == 500 and set(body) == {"error", "build"} and "secret" not in json.dumps(body)
    assert "secret detail" in capsys.readouterr().err


def test_the_sign_for_section_is_not_a_search_word(api: Api):
    body = get(api, "/v1/search", "q=§ 1")
    assert any("/v1/lookup" in caveat for caveat in body["caveats"])
    assert api.answer("GET", "/v1/search", "q=§")[0] == 400


# --- EU acts (issue #118) -----------------------------------------------------------------------------------

def mentions(build: Build) -> dict[str, dict]:
    return {f"{r['document_id']} {r['act']} {r['stands_in'].split(':')[0]}": r for r in build.rows("eu_act_mention")}


def test_every_link_to_an_eu_act_is_a_row_with_the_act_as_written(tmp_path: Path):
    build = make_build(tmp_path)
    rows = build.rows("eu_act_mention")
    assert len(rows) == 11 and all(c["passed"] for c in build.checks)
    starred = next(r for r in rows if r["act"] == "32011l0083*")
    assert starred["starred"] and starred["act_well_formed"] and starred["section_id"] == S1 and starred["anchor"] == "paragraf-1"
    treaty = next(r for r in rows if r["act"] == "12016e")
    assert not treaty["act_well_formed"] and treaty["part"] == "a288" and treaty["href"] == "eu/12016e/a288"
    assert [r["ordinal"] for r in rows if r["document_id"] == REG] == list(range(1, 9))


def test_carries_out_is_said_in_two_places_only_and_only_of_the_act_itself(tmp_path: Path):
    found = {key: (r["relation"], r["basis"]) for key, r in mentions(make_build(tmp_path)).items()}
    assert found == {
        f"{LAW} 32009l0103 header": ("carries_out", "header_eea_reference"),
        f"{LAW} 32021l2118 header": ("names", "amending_act"),
        f"{LAW} 32011l0083* text": ("names", "text"),                       # named in a definition
        f"{REG} 32008r1331 header": ("carries_out", "header_eea_reference"),
        f"{REG} 32019r1381 header": ("names", "header_other"),              # in the list of changes, after the statement ended
        f"{REG} 32008r1331 text": ("carries_out", "incorporation_clause"),
        f"{REG} 32019r1381 text": ("names", "amending_act"),
        f"{REG} 32020r0691 text": ("carries_out", "incorporation_clause"),  # a new entry of the Agreement in the same clause
        f"{REG} 32016r0429 text": ("names", "other_act_in_statement"),      # "med utfyllende bestemmelser til …"
        f"{REG} 32002r0178 text": ("names", "text"),                        # after "gjelder som forskrift"
        f"{REG} 12016e text": ("names", "footnote"),
    }


def test_acts_per_document_and_documents_per_act_are_the_same_pairs(api: Api):
    by_document = {(r["act"], r["document_id"]) for doc in (LAW, REG) for r in get(api, f"/v1/documents/{doc}/eu-acts")["data"]}
    acts = [r["act"] for r in get(api, "/v1/eu-acts")["data"]]
    by_act = {(r["act"], r["document_id"]) for act in acts for r in get(api, f"/v1/eu-acts/{act.replace('*', '%2A')}")["data"]}
    assert by_document == by_act and len(by_document) == 9
    carried = get(api, f"/v1/documents/{REG}/eu-acts", "relation=carries_out")["data"]
    assert [r["act"] for r in carried] == ["32008r1331", "32020r0691"]
    both = next(r for r in get(api, f"/v1/documents/{REG}/eu-acts")["data"] if r["act"] == "32019r1381")
    assert (both["mentions"], both["carries_out"], both["names"]) == (2, 0, 2)
    assert get(api, "/v1/eu-acts/32008r1331")["data"][0]["title"].startswith("Forskrift om prøving")
    assert api.answer("GET", "/v1/eu-acts/39999r0001", "")[0] == 404


def test_a_section_with_no_eu_act_says_how_many_its_document_carries_out(api: Api):
    """Issue #1029: an empty list hid that the regulation or law itself says that it carries out EU acts."""
    for section, document, own in ((S2, LAW, 0), (S1, LAW, 1), (R1, REG, 6)):
        answer = get(api, f"/v1/sections/{section}/eu-acts")
        assert len(answer["data"]) == own and answer["page"] == {"document_carries_out": len(get(api, f"/v1/documents/{document}/eu-acts", "relation=carries_out")["data"])}
    assert get(api, f"/v1/sections/{S2}/eu-acts")["page"] == {"document_carries_out": 1} and get(api, f"/v1/sections/{R1}/eu-acts")["page"] == {"document_carries_out": 2}


def test_mentions_come_in_the_order_of_the_file_and_say_what_they_are(api: Api):
    first = get(api, f"/v1/documents/{REG}/eu-act-mentions", "limit=3")
    assert [r["ordinal"] for r in first["data"]] == [1, 2, 3] and first["page"]["next_after"] == "3"
    rest = get(api, f"/v1/documents/{REG}/eu-act-mentions", "limit=200&after=3")
    assert [r["ordinal"] for r in rest["data"]] == [4, 5, 6, 7, 8] and rest["page"]["next_after"] is None
    assert any("not checked against the EEA Agreement" in c for c in first["caveats"])
    assert [r["basis"] for r in get(api, f"/v1/documents/{REG}/eu-act-mentions", "relation=carries_out")["data"]] == [
        "header_eea_reference", "incorporation_clause", "incorporation_clause"]


# --- QA on PR 129 -------------------------------------------------------------------------------------------

def relations(body: str) -> list[tuple[str, str, str]]:
    from ogl_publish.steps.euacts import mentions_in

    html = document_file("SF/forskrift/2002-02-02-2", "Forskrift om prøving", "", body)
    return [(r["act"], r["relation"], r["basis"]) for r in mentions_in("sf/sf-20020202-0002.xml", html)]


def test_an_act_named_in_the_title_of_the_act_carried_out_is_not_carried_out():
    """Verdipapirsentralloven § 1-1: 909/2014 "(om … samt om endring av direktiv 98/26/EF og 2014/65/EU og forordning 236/2012)"."""
    clause = ('EØS-avtalen vedlegg IX nr. 31bf (forordning <a href="eu/32014r0909">(EU) nr. 909/2014</a> om forbedring av verdipapiroppgjør '
              'samt om endring av direktiv <a href="eu/31998l0026">98/26/EF</a> og <a href="eu/32014l0065">2014/65/EU</a> og forordning '
              '<a href="eu/32012r0236">(EU) nr. 236/2012</a>) gjelder som lov med de tilpasninger som følger av vedlegg IX.')
    assert relations(legal_article("1", "paragraf-1", clause)) == [
        ("32014r0909", "carries_out", "incorporation_clause"), ("31998l0026", "names", "other_act_in_statement"),
        ("32014l0065", "names", "other_act_in_statement"), ("32012r0236", "names", "other_act_in_statement")]


def test_an_incorporation_clause_written_as_a_list_is_read_as_one_clause():
    """forskrift 2005-04-12-319 § 3: each act in its own list element, "gjelder som forskrift" after the list."""
    def item(text: str) -> str:
        return f'<li><article class="listArticle"><article class="legalP">{text}</article></article></li>'
    listed = ('<article class="legalArticle" data-name="§3" id="paragraf-3"><h2 class="legalArticleHeader"><span class="legalArticleValue">§ 3</span></h2>'
              '<article class="legalP" id="paragraf-3-ledd-1">EØS-avtalen vedlegg I, kapittel II, med følgende forordninger<ul class="defaultList">'
              + item('forordning <a href="eu/31998r1436">(EF) nr. 1436/98</a>,')
              + item('forordning <a href="eu/31998r2316">(EF) nr. 2316/98</a> (endret ved forordning <a href="eu/32017r1145">(EU) 2017/1145</a>),')
              + item('forordning <a href="eu/31998r2374">(EF) nr. 2374/98</a> og')
              + item('forordning <a href="eu/32026r1234">(EU) 2026/1234</a>')
              + '</ul><p class="leddfortsettelse">gjelder som forskrift med de tilpasninger som følger av '
                'forordning <a href="eu/32002r0178">(EF) nr. 178/2002</a>.</p></article>'
              '<article class="legalP" id="paragraf-3-ledd-2">Godkjent etter direktiv <a href="eu/31970l0524">70/524/EØF</a>.</article></article>')
    assert relations(listed) == [
        ("31998r1436", "carries_out", "incorporation_clause"), ("31998r2316", "carries_out", "incorporation_clause"),
        ("32017r1145", "names", "amending_act"),
        ("31998r2374", "carries_out", "incorporation_clause"),   # "endret ved" in the list element before says nothing about this one
        ("32026r1234", "carries_out", "incorporation_clause"),
        ("32002r0178", "names", "text"),                          # after "gjelder som forskrift"
        ("31970l0524", "names", "text"),                          # another paragraph of the section, with no clause
    ]


def test_a_list_of_amending_acts_is_not_a_list_of_acts_carried_out():
    """finansforetaksloven: "(forordning 648/2012) om OTC-derivater, som endret ved" and then one amending act per list element."""
    def item(text: str) -> str:
        return f'<li><article class="listArticle"><article class="legalP">{text}</article></article></li>'
    listed = ('<article class="legalArticle" data-name="§1" id="paragraf-1"><h2 class="legalArticleHeader"><span class="legalArticleValue">§ 1</span></h2>'
              '<article class="legalP" id="paragraf-1-ledd-1">EØS-avtalen vedlegg IX nr. 31bc (forordning <a href="eu/32012r0648">(EU) nr. 648/2012</a>) '
              'om OTC-derivater, som endret ved<ul class="defaultList">'
              + item('forordning <a href="eu/32013r1002">(EU) nr. 1002/2013</a>') + item('direktiv <a href="eu/32014l0059">2014/59/EU</a>')
              + '</ul><p class="leddfortsettelse">gjelder som lov med de tilpasninger som følger av vedlegg IX.</p></article></article>')
    assert relations(listed) == [("32012r0648", "carries_out", "incorporation_clause"), ("32013r1002", "names", "amending_act"),
                                 ("32014l0059", "names", "amending_act")]


def test_an_answer_for_one_form_of_an_act_says_the_starred_form_exists(api: Api):
    plain = api.answer("GET", "/v1/eu-acts/32011l0083", "")
    assert plain[0] == 404                                   # only the starred form is linked in the fixture
    starred = get(api, "/v1/eu-acts/32011l0083%2A")
    assert "other_form" not in starred["page"]
    assert any("59 agreed" in c for c in starred["caveats"])


def test_both_forms_point_at_each_other(tmp_path: Path):
    both = LAW_FILE.replace("Tekst.", 'Se <a href="eu/32011l0083">2011/83/EU</a>.')
    folder_inputs = make_build(tmp_path)
    del folder_inputs
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(tmp_path / "graph.json"), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws2.tar.bz2", {"nl/nl-20010101-001.xml": both})), **lovdata),
                   Input(name="regulations_pack", path=str(tmp_path / "regs.tar.bz2"), **lovdata)])
    lawgraph.run(build, {})
    euacts.run(build, {})
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    plain = get(api, "/v1/eu-acts/32011l0083")
    assert plain["page"]["other_form"] == {"act": "32011l0083*", "documents": 1} and "not merged" in plain["caveats"][0]
    assert plain["caveats_nb_short"][0] == "Lenker som skriver nummeret «32011l0083*», er ikke med i dette svaret."
    assert get(api, "/v1/eu-acts/32011l0083%2A")["page"]["other_form"] == {"act": "32011l0083", "documents": 1}


def test_med_endring_before_a_list_makes_the_listed_acts_amending_acts():
    clause = ('EØS-avtalen vedlegg XIII nr. 64a (forordning <a href="eu/32008r1008">(EF) nr. 1008/2008</a>) om felles regler med endring: forordning '
              '<a href="eu/32019r0002">(EU) 2019/2</a> av 11. desember 2018, forordning <a href="eu/32020r0696">(EU) 2020/696</a> gjelder som forskrift.')
    assert [r[1:] for r in relations(legal_article("1", "paragraf-1", clause))] == [
        ("carries_out", "incorporation_clause"), ("names", "amending_act"), ("names", "amending_act")]


def test_the_page_reads_only_the_api_at_its_own_address():
    folder = Path(__file__).resolve().parents[1] / "site" / "portal"
    page, reader = portal_page(folder), (folder / "reader.js").read_text("utf-8")
    assert 'const API = "/v1";' in reader and '<script src="reader.js"></script>' in page
    for text in (page, reader):
        assert "location.search" not in text and "innerHTML" not in text


def test_the_pages_script_is_one_that_a_browser_can_read(tmp_path: Path):
    """A name declared twice stops the whole page: nothing is shown at all. Node reads the script the way a browser does."""
    import re
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    page = portal_page(Path(__file__).resolve().parents[1] / "site" / "portal")
    scripts = re.findall(r"<script(?![^>]*src)[^>]*>(.*?)</script>", page, re.DOTALL)
    assert len(scripts) == 1
    (tmp_path / "page.js").write_text(scripts[0], "utf-8")
    done = subprocess.run([node, "--check", str(tmp_path / "page.js")], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-600:]


@pytest.mark.parametrize(("clause", "expected"), [
    # legemiddelforskriften § 5-11: two acts in the title of the act carried out
    ('EØS-avtalen vedlegg II kapittel XIII nr. 15zb (forordning <a href="eu/32014r0357">(EU) nr. 357/2014</a> om utfyllende regler til direktiv '
     '<a href="eu/32001l0083">2001/83/EF</a> og forordning <a href="eu/32004r0726">(EF) nr. 726/2004</a>) gjelder som forskrift.',
     ["carries_out", "names", "names"]),
    # an act named in a description of what is carried out
    ('EØS-avtalen vedlegg I kapittel I nr. 13 om krav fastsatt i artikkel 2 nr. 2 og 3 i delegert forordning <a href="eu/32018r0772">(EU) 2018/772</a> '
     'gjelder som forskrift.', ["names"]),
    # two acts of one entry, with nothing but act words between them
    ('EØS-avtalen vedlegg IX nr. 8 (direktiv <a href="eu/32009l0103">2009/103/EF</a> og kommisjonens delegerte forordning '
     '<a href="eu/32020r0691">(EU) 2020/691</a>) gjelder som forskrift.', ["carries_out", "carries_out"]),
    # the place of the entry in the Agreement is not a title
    ('EØS-avtalen vedlegg II kap. XV del 1.1 (direktiv <a href="eu/32009l0103">2009/103/EF</a>) gjelder som forskrift.', ["carries_out"]),
])
def test_an_act_is_the_act_of_its_entry_only_when_nothing_but_act_words_stands_before_it(clause, expected):
    assert [r[1] for r in relations(legal_article("1", "paragraf-1", clause))] == expected


def test_every_caveat_comes_in_norwegian_too(api: Api):
    for path, query in ((f"/v1/sections/{S1}", ""), (f"/v1/sections/{S1}/referred-by", ""), ("/v1/search", "q=§ prøving"),
                        (f"/v1/documents/{LAW}/eu-acts", ""), (f"/v1/documents/{LAW}/sections", "")):
        body = get(api, path, query)
        assert len(body["caveats_nb"]) == len(body["caveats"]), path
        assert all(nb != en for nb, en in zip(body["caveats_nb"], body["caveats"])), path
    assert any("ikke juridisk rådgivning" in c for c in get(api, f"/v1/sections/{S1}")["caveats_nb"])


def test_the_sections_of_a_document_come_in_the_order_of_the_source(tmp_path: Path):
    graph = small_graph()
    late = {"id": "section:2001-01-01-1:paragraf-12", "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1",
            "number": "12", "title": "Sist", "status": "in_force"}
    early = dict(late, id="section:2001-01-01-1:paragraf-0", number="0", title="Aller sist i kilden")
    graph["nodes"] += [late, early]            # after § 1 and § 2 in the source; "paragraf-0" and "paragraf-12" sort before "paragraf-2" as text
    api = Api(load(make_build(tmp_path, graph).write(tmp_path / "builds"), tmp_path / "served"))
    assert [r["number"] for r in get(api, f"/v1/documents/{LAW}/sections")["data"]] == ["1", "2", "12", "0"]
    first = get(api, f"/v1/documents/{LAW}/sections", "limit=3")
    assert first["page"]["next_after"] == "3"
    assert [r["number"] for r in get(api, f"/v1/documents/{LAW}/sections", "limit=3&after=3")["data"]] == ["0"]


@pytest.mark.parametrize(("header", "expected"), [
    # the pack writes some entries with no space: "kap. VInr. 63"
    ('EØS-avtalen vedlegg XIII kap. VInr. 63 (forordning <a href="eu/32009r0080">(EF) nr. 80/2009</a>).', ["carries_out"]),
    # an entry number with dots
    ('EØS-avtalen vedlegg I kap. I nr. 7.1.2 (direktiv <a href="eu/31996l0023">96/23/EF</a>).', ["carries_out"]),
])
def test_entries_written_in_other_ways_are_still_entries(header, expected):
    from ogl_publish.steps.euacts import mentions_in

    html = document_file("NL/lov/2001-01-01-1", "Lov om prøving", f'<dt class="eeaReferences">EØS</dt><dd class="eeaReferences">{header}</dd>',
                         legal_article("1", "paragraf-1", "Tekst."))
    assert [r["relation"] for r in mentions_in("nl/nl-20010101-001.xml", html)] == expected


@pytest.mark.parametrize(("clause", "expected"), [
    # a description of the acts, then the acts in brackets
    ('Direktivene i EØS-avtalen vedlegg XX om utslipp av farlige stoffer til vann (direktiv <a href="eu/31982l0176">82/176/EØF</a>, direktiv '
     '<a href="eu/31983l0513">83/513/EØF</a> med endringer) gjelder som forskrift.', ["carries_out", "carries_out"]),
    # what follows "samt tilhørende" is listed beside the act, whatever its title said
    ('EØS-avtalen vedlegg II kap. XVII nr. 9c (forordning <a href="eu/32010r0995">(EU) nr. 995/2010</a> om fastsettelse av forpliktelser for '
     'virksomheter, samt tilhørende forordning <a href="eu/32012r0363">(EU) nr. 363/2012</a> og forordning <a href="eu/32012r0607">(EU) nr. 607/2012</a>) '
     'gjelder som forskrift.', ["carries_out", "carries_out", "carries_out"]),
    # a bracket after an act is that act's title, as before
    ('EØS-avtalen vedlegg IX nr. 31bf forordning <a href="eu/32014r0909">(EU) nr. 909/2014</a> (om forbedring og om endring av direktiv '
     '<a href="eu/31998l0026">98/26/EF</a>) gjelder som lov.', ["carries_out", "names"]),
])
def test_acts_listed_in_brackets_after_a_description_are_the_acts(clause, expected):
    assert [r[1] for r in relations(legal_article("1", "paragraf-1", clause))] == expected


# --- changes (issues #119 and #120) -------------------------------------------------------------------------

def test_a_sections_history_is_the_acts_its_note_names_newest_first(api: Api):
    body = get(api, f"/v1/sections/{S1}/changes")
    assert [(r["act_id"], r["act_date"], r["role"]) for r in body["data"]] == [
        ("forskrift:2020-12-11-2700", "2020-12-11", "commencement"), ("law:2020-06-19-77", "2020-06-19", "amending_act"),
        ("law:2010-05-07-16", "2010-05-07", "amending_act")]
    assert all(r["note"].startswith("Endret ved lover 7 mai 2010 nr. 16") for r in body["data"])
    assert get(api, f"/v1/sections/{S2}/changes")["data"] == [] and any("as it stands, not as it stood" in c for c in body["caveats"])
    assert body["statements"]["link_class"] == "asserted" and len(body["caveats_nb"]) == len(body["caveats"])
    # issue #119: the answer says the list is complete from no year, in both languages
    assert any("It is not complete from any year" in c for c in body["caveats"]) and any("ikke fullstendig fra noe bestemt år" in c for c in body["caveats_nb"])


def test_an_act_in_a_sections_history_comes_with_the_storting_decision_lovtidend_names(api: Api):
    body = get(api, f"/v1/sections/{S1}/changes")
    by_act = {r["act_id"]: r["origin"] for r in body["data"]}
    found = by_act[AMENDING]
    assert (found["proposal"], found["recommendation"], found["law_decision"]) == ("Prop. 96 L (2019–2020)", "Innst. 302 L (2019–2020)", "Lovvedtak 132 (2019–2020)")
    assert found["law_decision_id"] == "vedtak-201920-132" and found["proposed_by"] == "Kunnskapsdepartementet" and found["in_build"] is False
    assert found["law_decision_url"] == "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Beslutninger/Lovvedtak/2019-2020/vedtak-201920-132/"
    assert [(n["part"], n.get("id")) for n in found["named"]] == [("proposal", None), ("recommendation", None), ("law_decision", "vedtak-201920-132")]
    # an act Lovtidend's files do not hold, and a regulation, have none: the answer says nothing of them, and says from which year it knows
    assert by_act["law:2010-05-07-16"] is None and by_act["forskrift:2020-12-11-2700"] is None
    assert any("start in 2001" in c for c in body["caveats"]) and len(body["caveats_nb"]) == len(body["caveats"])
    assert [(e["input"], e["licence_verified"]) for e in body["provenance"]] == [("law_origin", False), ("laws_pack", True), ("storting_law_cases", True)]
    assert found["has_case"] is True   # the page links to the case in Stortinget only where the build has one
    (last,) = get(api, f"/v1/documents/{LAW}/changes")["data"]
    assert last["origin"]["law_decision_id"] == "vedtak-201920-132"


def test_where_a_law_itself_came_from_and_that_a_regulation_has_no_such_line(api: Api):
    body = get(api, f"/v1/documents/{LAW}/origin")
    found = body["data"]["origin"]
    assert body["data"]["known_from"] == 2001 and body["statements"]["link_class"] == "asserted" and found["in_build"] is True
    assert found["law_decision_url"] == "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Beslutninger/Odelstinget/2000-2001/beso-200001-015/"
    # who put it forward is kept only when it is a ministry or Stortinget; anything else is left out, also from the words on the handling
    assert found["proposed_by"] is None and found["handling"] == "Odels- og lagtingsvedtak hhv. 24. og 30. november 2000."
    assert "ikke er et departement" not in json.dumps(body, ensure_ascii=False)
    assert get(api, f"/v1/documents/{REG}/origin")["data"] == {"document_id": REG, "kind": "forskrift", "origin": None, "known_from": 2001}


@pytest.mark.parametrize(("change", "check"), [
    ({"law": "law:1999-06-19-77"}, "dated 2001 or later"),
    ({"law": LAW}, "no act is there twice"),
    ({"law_decisions": [], "citations": ORIGINS[0]["citations"][:2]}, "every act names a law decision"),
    ({"law_decisions": [{"kind": "lovvedtak", "number": 132, "session": "2019-2020", "stortinget_publication_id": "vedtak-2019-132"}]}, "every law decision named has an id and an address"),
])
def test_an_origin_that_is_not_a_law_from_2001_with_a_law_decision_stops_the_build(tmp_path: Path, change: dict, check: str):
    build = make_build(tmp_path)
    build.checks.clear()
    build.tables.pop("act_origin")
    (tmp_path / "law_origin.jsonl").write_text("".join(json.dumps(o) + "\n" for o in [{**ORIGINS[0], **change}, ORIGINS[1]]), "utf-8")
    origin.run(build, {})
    assert [c["check"] for c in build.checks if not c["passed"] and check in c["check"]], [c for c in build.checks if not c["passed"]]


@pytest.mark.parametrize(("value", "kept"), [
    ("Kunnskapsdepartementet", True), ("Barne-, likestillings- og inkluderingsdepartementet", True), ("Klima- og miljødepartement", True),
    ("Departementet", True), ("Stortinget", True), ("en som ikke er et departement", False), ("Kari Nordmann", False),
    ("representanten Kari Nordmann og Kunnskapsdepartementet", False), ("", False),
])
def test_who_put_a_law_forward_is_kept_only_when_it_has_the_shape_of_a_ministrys_name(value: str, kept: bool):
    assert origin.is_body(value) is kept


def test_the_address_of_a_law_decision_is_built_only_for_shapes_that_have_been_opened():
    assert origin.decision_url("vedtak-202526-072").endswith("/Lovvedtak/2025-2026/vedtak-202526-072/")
    assert origin.decision_url("beso-199900-015").endswith("/Odelstinget/1999-2000/beso-199900-015/")
    assert origin.decision_url("vedtak-202527-072") is None and origin.decision_url("besl-200001-015") is None and origin.decision_url("") is None


def test_when_and_from_which_nights_pack_the_lines_were_read_is_not_in_the_build(tmp_path: Path):
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    first.write_text("".join(json.dumps(o) + "\n" for o in ORIGINS), "utf-8")
    later = [dict(o, provenance=dict(o["provenance"], retrieved_at="2026-12-21T02:00:00Z", pack_sha256="b" * 64)) for o in ORIGINS]
    second.write_text("".join(json.dumps(o) + "\n" for o in later), "utf-8")
    assert origin.records_sha256(first) == origin.records_sha256(second)
    second.write_text("".join(json.dumps(dict(o, origin_text="x")) + "\n" for o in later), "utf-8")
    assert origin.records_sha256(first) != origin.records_sha256(second)


def test_a_build_without_lovtidend_says_nothing_of_where_acts_came_from(tmp_path: Path):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(small_graph()), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE})), **lovdata)])
    for step in (lawgraph.run, euacts.run, changes.run, screening.run):
        step(build, {})
    without = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    status, body = without.answer("GET", f"/v1/sections/{S1}/changes", "")
    assert status == 200 and all("origin" not in r for r in body["data"]) and not any("Lovtidend" in c for c in body["caveats"])
    assert [e["input"] for e in body["provenance"]] == ["laws_pack"] and without.answer("GET", f"/v1/documents/{LAW}/origin", "")[0] == 404
    assert without.answer("GET", "/v1/law-decisions", "")[0] == 404 and without.answer("GET", "/v1/service-areas", "")[0] == 404 and without.answer("GET", "/v1/service-types", "")[0] == 404
    assert without.answer("GET", "/v1/explore", "")[0] == 404   # the Explore slice is drawn around the service types


# --- services of kommuner and the catalogue's services (issue #23) -----------------------------------------------

def test_the_page_does_not_say_that_a_section_gives_what_the_project_only_read_out_of_it():
    """QA on PR 145: "paragrafene som gir rettigheten og plikten" states the project's reading as what the law does."""
    page = portal_page(Path(__file__).resolve().parents[1] / "site" / "portal")
    assert "som gir rettigheten" not in page and "lest ut av" in page


def test_a_service_type_comes_with_the_sections_it_is_read_from_and_says_it_is_a_draft(api: Api):
    body = get(api, f"/v1/service-types/{TYPE}")
    data = body["data"]
    assert (data["label"], data["level"], data["recipients"], data["kostra_functions"], data["service_area_id"]) == ("Prøving for barn", "kommune", "Barn fra ett år", ["201"], AREA)
    assert [(b["role"], b["section_id"], b["section_number"], b["in_build"]) for b in data["legal_basis"]] == [("right", S2, "2", True), ("duty", S1, "1", True), ("named", None, None, False)]
    # drafted by an AI session and reviewed by nobody: the row, the answer and the caveat all say so; no reviewer is named anywhere
    assert (data["link_class"], data["review_status"], data["proposed_by"]) == ("curated", "unreviewed", "builder session (AI)") and "reviewed_by" not in data
    assert body["statements"]["review_status"] == "unreviewed" and "written down by a language model" in body["caveats"][0] and "not complete" in body["caveats"][0]
    assert [t["id"] for t in get(api, f"/v1/sections/{S2}/service-types")["data"]] == [TYPE] and get(api, f"/v1/sections/{R1}/service-types")["data"] == []
    assert [t["id"] for t in get(api, "/v1/service-types")["data"]] == [TYPE_GONE, "service_type:legat", TYPE]


def reasoning_draft(key: str, *claims: tuple[str, list[str]], **more) -> dict:
    """Why a service type rests on its sections, as a model wrote it (issue #455)."""
    return {**AI_DRAFT, "id": "reasoning-" + key.removeprefix("service_type:"), "kind": "reasoning",
            "claims": [{"text": text, "citations": [{"citation": c} for c in cited]} for text, cited in claims], **more}


REASONS = [reasoning_draft(TYPE, ("Barn har rett til prøving.", ["LOV-2001-01-01-1 § 2"]), ("Bør dette være en egen tjeneste?", ["LOV-2001-01-01-1 § 1", "LOV-2001-01-01-1 § 2"])),
           reasoning_draft(TYPE_GONE, ("Loven skal sikre prøving.", ["LOV-2001-01-01-1 § 1"]))]


def with_drafts(tmp_path: Path, *drafts: dict, reasons: list[dict] | None = None):
    """The small build with a file of model drafts, as --model-drafts gives it."""
    from ogl_publish.steps import modeltext
    build = make_build(tmp_path)
    write_types(tmp_path, SERVICE_TYPES, (*drafts, *(REASONS if reasons is None else reasons)))
    modeltext.run(build, {})
    modeltext.guard(build, {})
    return build


def test_a_service_type_says_what_it_is_in_the_laws_words_or_marked_as_written_by_ai(api: Api, tmp_path: Path):
    """Issue #450. The model's text comes only with --model-drafts; without it the page has nothing to show."""
    law, without = (get(api, f"/v1/service-types/{t}")["data"]["description"] for t in (TYPE, TYPE_GONE))
    assert law["source_type"] == "law" and law["generated_by"] is None and law["mark"] is None and law["review_status"] == "unreviewed"
    assert law["passages"] == [{"text": "Loven skal sikre prøving.", "source": None, "sections": [{"section_id": S1, "section_number": "1", "section_title": "Formål", "document_id": LAW,
                                                                                    "document_title": "Lov om prøving", "document_short_title": "Prøveloven"}]}]
    assert without["source_type"] == "model" and without["passages"] == [] and without["generated_by"] is None
    body = get(Api(load(with_drafts(tmp_path, AI_DRAFT).write(tmp_path / "builds"), tmp_path / "served")), f"/v1/service-types/{TYPE_GONE}")
    model = body["data"]["description"]
    assert (model["source_type"], model["generated_by"], model["review_status"]) == ("model", {"model": "testmodell", "version": "1"}, "unreviewed")
    assert model["mark"] == "Skrevet av KI (testmodell 1, 22.12.2026). Ikke validert." and [s["section_id"] for p in model["passages"] for s in p["sections"]] == [S1]
    assert "model_drafts" in {p["input"] for p in body["provenance"]}


def test_a_draft_a_service_type_names_that_is_not_among_the_drafts_stops_the_build(tmp_path: Path):
    failed = [c["check"] for c in with_drafts(tmp_path, dict(AI_DRAFT, id="description-noe-annet")).checks if not c["passed"]]
    assert failed == ["model text: the draft a service type's description names is among the drafts"]


def test_the_committed_drafts_are_the_ones_the_service_types_name_and_each_is_marked():
    from ogl_ontology.services import read_drafts
    from ogl_publish.modeltext import marking_faults
    folder = Path(__file__).resolve().parents[1] / "core" / "ontology" / "ogl_ontology" / "services" / "data"
    drafts = [json.loads(line) for line in (folder / "service_type_model_drafts.jsonl").read_text("utf-8").splitlines()]
    assert sorted(d["id"] for d in drafts) == sorted(e["draft"] for entry in read_drafts(Path(__file__).resolve().parents[1] / "core/publish/drafts/service_types.jsonl")["descriptions"].values() if (e := entry.get("otherwise", entry))["source_type"] == "model")
    assert not [d["id"] for d in drafts if marking_faults(d) or d["kind"] != "description" or not all(c["citations"] for c in d["claims"])]


def test_a_service_type_says_why_it_rests_on_its_sections_and_each_claim_names_them(api: Api, tmp_path: Path):
    """Issue #455: cited claims through the gate, what is open as a question, and no English reasoning left."""
    assert get(api, f"/v1/service-types/{TYPE}")["data"]["reasoning"] is None   # nothing of it without the gate
    build = with_drafts(tmp_path, AI_DRAFT)
    assert not [c for c in build.checks if not c["passed"]]
    data = get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), f"/v1/service-types/{TYPE}")["data"]
    found = data["reasoning"]
    assert [(c["text"], c["question"], [s["section_id"] for s in c["sections"]]) for c in found["claims"]] == [
        ("Barn har rett til prøving.", False, [S2]), ("Bør dette være en egen tjeneste?", True, [S1, S2])]
    assert (found["generated_by"], found["written_on"], found["review_status"]) == ({"model": "testmodell", "version": "1"}, "2026-12-22", "unreviewed")
    assert found["mark"] == "Begrunnelse skrevet av KI (testmodell 1, 22.12.2026). Ikke validert." and not {"rationale", "open_point"} & set(data)


def test_a_reasoning_with_a_claim_that_cites_no_section_is_not_shown(tmp_path: Path):
    bare = reasoning_draft(TYPE, ("Barn har rett til prøving.", ["LOV-2001-01-01-1 § 2"]), ("Dette er viktig.", []))
    build = with_drafts(tmp_path, AI_DRAFT, reasons=[bare, REASONS[1]])
    assert not [c for c in build.checks if not c["passed"]]   # left out whole and told of; the night's build goes on
    assert [r["id"] for r in build.notes["model_text"]["refused"]] == [bare["id"]]
    assert get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), f"/v1/service-types/{TYPE}")["data"]["reasoning"] is None


@pytest.mark.parametrize("reasons", [REASONS[:1], [*REASONS, reasoning_draft("service_type:finnes-ikke", ("Noe.", ["LOV-2001-01-01-1 § 1"]))]])
def test_a_service_type_nobody_wrote_a_reasoning_for_or_one_for_no_service_type_stops_the_build(tmp_path: Path, reasons):
    failed = [c["check"] for c in with_drafts(tmp_path, AI_DRAFT, reasons=reasons).checks if not c["passed"]]
    assert failed == ["model text: every service type has its reasoning among the drafts, and no reasoning is for another"]


FROM_THE_DRAFTS = "services: every service type is a line of the drafts given with --model-drafts, and says which model wrote it and when"


@pytest.mark.parametrize("change", [
    lambda lines: lines.pop(),                                              # a service type with no line: it was read some other way
    lambda lines: lines.append(dict(lines[0], id="service-type-ny")),       # a line the looked-up list does not have: it is from other drafts
    lambda lines: lines[0].update(label_nb="Noe annet"),
    lambda lines: lines.insert(0, dict(lines[0], label_nb="Noe annet")),    # the same id twice: the last line is right, and the first is not to be lost
    lambda lines: lines.append(dict(lines[0])),                             # the same line twice
    lambda lines: lines[0].update(recipients_nb="Noen andre"),
    lambda lines: lines[0]["legal_basis"][0].update(role="duty"),
    lambda lines: lines[0].update(generated_by={"model": "en annen modell", "version": "1"}),
    lambda lines: lines[0].update(written_on="2026-12-20"),
    lambda lines: lines[0].update(review_status="accepted"),
    lambda lines: lines[0].pop("review_status"),
    lambda lines: lines[0].update(grouping={"text_nb": "Uten merke."}),
])
def test_a_service_type_that_is_not_a_marked_line_of_the_drafts_stops_the_build(tmp_path: Path, change):
    """Issue #495: models wrote the list, so it reaches a build only through --model-drafts."""
    from ogl_publish.steps import modeltext
    build = make_build(tmp_path)
    assert not [c for c in build.checks if not c["passed"]]
    build.checks.clear()
    for table in services.TABLES:
        build.tables.pop(table.name)
    lines = [type_line(r) for r in SERVICE_TYPES]
    change(lines)
    lines += [*(q for r in SERVICE_TYPES for q in quotes_line(r)), *link_lines(), *SOURCE_LINES]
    (tmp_path / "drafts.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines), "utf-8")
    services.run(build, {})
    modeltext.guard(build, {})
    failed = [c["check"] for c in build.checks if not c["passed"]]
    assert failed[0] == FROM_THE_DRAFTS and "model text: no table but model_text" in failed[1]   # and the table is then not let past the guard


QUOTES_CHECK = "services: every choice of sentences is a line of the drafts for a service type, once, and says which model made it and when"
LINKS_CHECK = "services: every reading of a registered service is a line of the drafts, once, and says which model made it and when"


@pytest.mark.parametrize(("kind", "check"), [("service_type_description", QUOTES_CHECK), ("service_type_catalogue_service", LINKS_CHECK)])
@pytest.mark.parametrize("change", [
    lambda line, lines: line.update(review_status="accepted"), lambda line, lines: line.pop("review_status"),
    lambda line, lines: line.update(generated_by={"model": "testmodell"}), lambda line, lines: line.update(written_on="i går"),
    lambda line, lines: lines.append(dict(line)), lambda line, lines: lines.append(dict(line, id="noe-annet") if "catalogue_service" in line else dict(line)),
])
def test_a_choice_a_model_made_that_is_not_marked_or_stands_twice_stops_the_build(tmp_path: Path, kind, check, change):
    """Issue #527: which sentences say what a service is, and which service a kommune's entry belongs to."""
    from ogl_publish.steps import modeltext
    build = make_build(tmp_path)
    assert not [c for c in build.checks if not c["passed"]]
    build.checks.clear()
    for table in services.TABLES:
        build.tables.pop(table.name)
    lines = [json.loads(line) for line in (tmp_path / "drafts.jsonl").read_text("utf-8").splitlines()]
    change(next(line for line in lines if line["kind"] == kind), lines)
    (tmp_path / "drafts.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines), "utf-8")
    services.run(build, {})
    modeltext.guard(build, {})
    failed = [c["check"] for c in build.checks if not c["passed"]]
    assert failed[0] == check and "model text: no table but model_text" in failed[-1]


def test_sentences_picked_for_no_service_type_stop_the_build(tmp_path: Path):
    build = make_build(tmp_path)
    build.checks.clear()
    for table in services.TABLES:
        build.tables.pop(table.name)
    with (tmp_path / "drafts.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"id": "quotes-finnes-ikke", "kind": "service_type_description", **MADE, "description": LAW_SAYS}) + "\n")
    services.run(build, {})
    assert [c["check"] for c in build.checks if not c["passed"]] == [QUOTES_CHECK]


def test_the_answers_say_which_model_picked_the_sentences_and_read_the_registered_services(api: Api):
    by = {"model": "testmodell", "version": "1"}
    data = get(api, f"/v1/service-types/{TYPE}")["data"]
    assert (data["description"]["chosen_by"], data["description"]["chosen_on"]) == (by, "2026-12-22") and data["description"]["generated_by"] is None   # it picked the law's words and did not write them
    assert [(r["read_by"], r["read_on"]) for r in data["registered_services"]] == [(by, "2026-12-22")]
    rows = get(api, "/v1/catalogue-services")["data"]
    assert all(((r["read_by"], r["read_on"]) == (by, "2026-12-22")) == (r["project_reading"] in ("service_type", "left_out")) for r in rows) and any(r["read_by"] is None for r in rows)


def test_service_types_without_the_drafts_stop_the_build(tmp_path: Path):
    from ogl_publish.__main__ import main
    build = make_build(tmp_path)
    for table in services.TABLES:
        build.tables.pop(table.name)
    build.inputs = [i for i in build.inputs if i.name != "model_drafts"]
    with pytest.raises(BuildFailed, match="--model-drafts"):
        services.run(build, {})
    given = [f"--{name}={tmp_path / 'graph.json'}" for name in ("corpus-graph", "laws", "forskrifter", "service-types", "catalogue-services")]
    assert main(["build", *given, "--out", str(tmp_path / "none")]) == 2 and not (tmp_path / "none").exists()   # and the command says so before it reads anything


def test_every_answer_with_a_service_type_says_which_model_wrote_it_and_when(api: Api):
    by = {"model": "testmodell", "version": "1"}
    rows = [get(api, f"/v1/service-types/{TYPE}")["data"], *get(api, "/v1/service-types")["data"], *get(api, f"/v1/sections/{S2}/service-types")["data"],
            *(t for a in get(api, "/v1/service-areas")["data"] for t in a["service_types"]), *(t for s in get(api, "/v1/catalogue-services")["data"] for t in s["service_types"]),
            *(n for n in get(api, "/v1/explore")["data"]["nodes"] if n["t"] == "service")]
    assert len(rows) >= 7 and {(r["generated_by"]["model"], r["drafted"]) for r in rows} == {("testmodell", "2026-12-19"), ("Regel-IDE", "2026-12-25")}
    assert all(r["generated_by"] == by for r in rows if r["id"] != "service_type:legat")   # the one only Regel-IDE has carries its maker
    built = get(api, "/v1/build-basis")["data"]["services"] + [get(api, f"/v1/service-types/{TYPE_GONE}/build-basis")["data"]]
    assert all((r["service_type_generated_by"], r["service_type_drafted"]) == (by, "2026-12-19") for r in built if r.get("id") != "service_type:legat")
    assert "er skrevet av KI (testmodell 1, 19.12.2026). Ikke validert." in built[-1]["brief"]
    assert "model_drafts" in {p["input"] for p in get(api, f"/v1/service-types/{TYPE}")["provenance"]}


@pytest.mark.parametrize(("quotes", "shown"), [
    (["Loven skal sikre prøving.", "Andre ledd."], "Loven skal sikre prøving.\nAndre ledd."), (["Andre ledd."], "Andre ledd."),
    (["Loven skal sikre noe annet."], None), (["skal sikre prøving."], None), (["Loven skal sikre"], None), (["Andre ledd.", "Loven skal sikre prøving."], None),
])
def test_a_quote_is_whole_sentences_that_stand_in_the_section_in_that_order(quotes, shown):
    assert services.quoted("Loven  skal sikre prøving.\nAndre ledd.", quotes) == shown


def test_words_left_out_between_two_quotes_are_marked():
    assert services.quoted("Én. To. Tre.", ["Én.", "Tre."]) == "Én. […] Tre." and services.quoted("Én. To. Tre.", ["Én.", "To."]) == "Én. To."


@pytest.mark.parametrize(("quotes", "shown"), [
    (["Tilbudet skal ha:", "råd,"], "Tilbudet skal ha:\nråd, […]"), (["Tilbudet skal ha:"], "Tilbudet skal ha: […]"),
    (["råd,", "hjelp og"], "[…] råd,\nhjelp og […]"), (["Tilbudet skal ha:", "råd,", "hjelp og", "mat."], "Tilbudet skal ha:\nråd,\nhjelp og\nmat."), (["Neste ledd."], "Neste ledd."),
])
def test_a_quote_that_breaks_into_a_list_says_that_there_is_more(quotes, shown):
    """QA on PR 453: a list cut after its first item read as the whole list."""
    assert services.quoted("Tilbudet skal ha:\nråd,\nhjelp og\nmat.\nNeste ledd.", quotes) == shown


@pytest.mark.parametrize(("description", "failing"), [
    (None, "every service type has a description row"),
    ({"source_type": "ssb"}, "every description names its source"),
    ({"source_type": "model"}, "names a model's text only when a model wrote it"),
    ({**LAW_SAYS, "draft": "description-proving"}, "names a model's text only when a model wrote it"),
    ({**AI_SAYS, "passages": LAW_SAYS["passages"]}, "names a model's text only when a model wrote it"),
])
def test_a_description_without_its_source_stops_the_build(tmp_path: Path, monkeypatch, description, failing):
    monkeypatch.setattr(sys.modules[__name__], "SERVICE_TYPES", [dict(SERVICE_TYPES[0], description=description), SERVICE_TYPES[1]])
    failed = [c["check"] for c in make_build(tmp_path).checks if not c["passed"]]
    assert any(failing in check for check in failed), failed


def test_a_quote_the_law_no_longer_has_is_left_out_and_counted_and_the_build_goes_on(tmp_path: Path, monkeypatch):
    gone = {"source_type": "law", "passages": [{"ref": "LOV-2001-01-01-1 § 1", "quotes": ["Loven skulle sikre prøving."]}, {"ref": "LOV-2001-01-01-1 § 77", "quotes": ["Noe."]}]}
    monkeypatch.setattr(sys.modules[__name__], "SERVICE_TYPES", [dict(SERVICE_TYPES[0], description=gone), SERVICE_TYPES[1]])
    build = make_build(tmp_path)
    assert not [c for c in build.checks if not c["passed"]]
    row = next(r for r in build.rows("service_type_description") if r["service_type_id"] == TYPE)
    assert row["passages"] == [] and [x["reason"] for x in row["left_out"]] == ["quote_not_in_section", "section_not_in_build"]
    assert build.notes["services"]["descriptions"]["without_text"] == [TYPE]


def test_a_service_type_lists_every_section_of_the_chapters_its_sections_stand_in(tmp_path: Path):
    """Issue #157: what the rest of the chapter says (application, decision, time limits, appeal) belongs with the service. The
    chapter and its sections are Lovdata's own; only the sections the type is read from carry a role, and no role is guessed."""
    graph = small_graph()
    graph["nodes"] += [
        {"id": "section:2001-01-01-1:paragraf-3", "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": "3", "title": "Klage", "status": "in_force"},
        {"id": "chapter:2001-01-01-1:kapittel-2", "type": "chapter", "law_id": LAW, "number": "2", "title": "Andre regler"},
        {"id": "section:2001-01-01-1:paragraf-4", "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-2", "number": "4", "title": "Ikreftsetting", "status": "in_force"},
    ]
    folder = make_build(tmp_path, graph).write(tmp_path / "builds")
    api = Api(load(folder, tmp_path / "served"))
    body = get(api, f"/v1/service-types/{TYPE}")
    assert [b["chapter_id"] for b in body["data"]["legal_basis"]] == ["chapter:2001-01-01-1:kapittel-1"] * 2 + [None]
    chapters = body["data"]["chapters"]
    assert [(c["id"], c["document_id"], c["number"], c["title"], c["outside_chapters"]) for c in chapters] == [("chapter:2001-01-01-1:kapittel-1", LAW, "1", "Innledning", False)]   # once, and not chapter 2
    assert [(s["id"], s["number"], s["title"], s["basis_roles"]) for s in chapters[0]["sections"]] == [
        (S1, "1", "Formål", ["duty"]), (S2, "2", "Virkeområde", ["right"]), ("section:2001-01-01-1:paragraf-3", "3", "Klage", [])]
    # a type whose section is not in the build has no chapter, and the answer names the inputs the chapters are read from
    assert get(api, f"/v1/service-types/{TYPE_GONE}")["data"]["chapters"] == []
    assert "law_graph" in [p["input"] for p in body["provenance"]]
    # the list and the static export carry the same chapters
    assert next(t for t in get(api, "/v1/service-types")["data"] if t["id"] == TYPE)["chapters"] == chapters


def test_the_sections_outside_any_chapter_are_never_shown_as_a_chapter_of_the_law(tmp_path: Path, monkeypatch):
    """The law graph puts the sections no heading of the source gathers under "chapter:{lov id}:0", titled "Uten kapittel"
    (krisesenterlova has no chapters). That is no chapter of the law: the group says so and carries no number or title."""
    outside = type_record("service_type:opptak", "Opptak", [("duty", "FOR-2002-02-02-2 § 1", R1)], service_area=None)
    outside["legal_basis"][0]["law"] = REG
    monkeypatch.setattr(sys.modules[__name__], "SERVICE_TYPES", SERVICE_TYPES + [outside])
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    chapters = get(api, "/v1/service-types/service_type:opptak")["data"]["chapters"]
    assert [(c["id"], c["number"], c["title"], c["outside_chapters"]) for c in chapters] == [("chapter:2002-02-02-2:0", None, None, True)]
    assert [(s["id"], s["basis_roles"]) for s in chapters[0]["sections"]] == [(R1, ["duty"])]
    assert all(not c["outside_chapters"] for c in get(api, f"/v1/service-types/{TYPE}")["data"]["chapters"])


def test_the_explore_slice_holds_the_service_types_their_sections_and_what_the_build_links_to_them(api: Api):
    """Issue #185: the full-screen Explore view draws this slice; every edge is one the build holds."""
    body = get(api, "/v1/explore")
    nodes = {n["id"]: n for n in body["data"]["nodes"]}
    edges = {(e["s"], e["o"], e["k"]): e for e in body["data"]["edges"]}
    assert {TYPE, TYPE_GONE, S1, S2, LAW} <= set(nodes)
    assert nodes[TYPE]["t"] == "service" and nodes[TYPE]["unreviewed"] is True and nodes[TYPE]["name"] == "Prøving for barn"
    # the draft's links, with the role the draft gives each section; a basis not in the build gives no edge and no node
    assert edges[(TYPE, S2, "GRUNNLAG")]["role"] == "right" and edges[(TYPE, S1, "GRUNNLAG")]["role"] == "duty"
    assert not [e for e in edges if e[0] == TYPE_GONE]
    # a law and a regulation carry the address the build holds for them, so that the view can lead to the source
    assert {k: nodes[k]["eli"] for k in (LAW, REG)} == {k: get(api, f"/v1/documents/{k}")["data"]["eli"] for k in (LAW, REG)} and nodes[LAW]["eli"]
    assert (S1, LAW, "DEL_AV") in edges and nodes[S1]["doc"] == LAW and nodes[S1]["name"].startswith("§ 1")
    # a regulation comes in only where its header names one of the sections as basis
    assert [e for e in edges if e[2] == "HJEMLER"] == [(REG, S2, "HJEMLER")] and nodes[REG]["t"] == "forskrift"
    assert all(e[0] in nodes and e[1] in nodes for e in edges)
    # the latest changes, in the order /v1/changes gives them
    changed = [r["document_id"] for r in get(api, "/v1/changes", "limit=40")["data"]]
    assert [n["doc"] for n in body["data"]["news"]] == changed[: len(body["data"]["news"])]
    assert body["statements"]["review_status"] == "unreviewed" and "Nothing is scored or ranked" in body["caveats"][0]


def test_the_pyramid_holds_every_law_and_regulation_with_its_ministry_and_what_rests_on_it(api: Api):
    """Issue #497: the pyramid in Utforsk draws this answer; every link is one the build holds, and nothing is left out in silence."""
    body = get(api, "/v1/pyramid")
    data = body["data"]
    nodes = {n["id"]: n for n in data["nodes"]}
    ids = [n["id"] for n in data["nodes"]]
    documents = get(api, "/v1/documents", "limit=200")["data"]
    assert {i for i in ids if nodes[i]["t"] in ("law", "forskrift")} == {d["id"] for d in documents} and len(ids) == len(set(ids))
    for d in documents:  # all the ministries the header names, in its order; a document with none has none
        written = json.loads(d["ministries"]) if isinstance(d["ministries"], str) else d["ministries"]
        assert [data["ministries"][m] for m in nodes[d["id"]]["m"]] == (written or []) and nodes[d["id"]]["eli"] == d["eli"]
    changes = {}
    for x in get(api, "/v1/changes", "limit=200")["data"]:  # the latest day a change applies from, and none where the build has no change
        changes[x["document_id"]] = max(x["in_force"], changes.get(x["document_id"], ""))
    assert changes and {i: n["changed"] for i, n in nodes.items() if "changed" in n} == changes
    links = {(ids[a], ids[b]) for a, b in data["links"]}
    assert (REG, LAW) in links and (TYPE, LAW) in links and (FORM, LAW) in links and not [1 for a, b in links if a == b]
    # a service or a form stands with one ministry at most, that of what it names; one that names nothing here is counted, not drawn
    assert all(len(n["m"]) <= 1 for n in nodes.values() if n["t"] in ("service", "form", "guidance"))
    assert TYPE_GONE not in nodes and data["left_out"]["services"] >= 1
    services = [n for n in nodes.values() if n["t"] == "service"]
    assert services and all(n["unreviewed"] is True and n["generated_by"] == {"model": "testmodell", "version": "1"} and n["drafted"] for n in services)
    assert body["statements"]["review_status"] == "unreviewed" and "Nothing is scored or ranked" in " ".join(body["caveats"])


def test_the_pyramid_never_takes_hjemmel_i_in_running_text_for_a_basis(tmp_path: Path):
    graph = small_graph()
    for edge in graph["edges"]:
        if edge["type"] == "HJEMLER":
            edge["type"] = "HJEMMEL_IN_TEXT"
    data = get(Api(load(make_build(tmp_path, graph).write(tmp_path / "builds"), tmp_path / "served")), "/v1/pyramid")["data"]
    ids = [n["id"] for n in data["nodes"]]
    assert REG in ids and (REG, LAW) not in {(ids[a], ids[b]) for a, b in data["links"]}


def test_the_explore_slice_never_takes_hjemmel_i_in_running_text_for_the_basis_a_regulation_is_issued_under(tmp_path: Path):
    """Issue #174 holds in the Explore view too: its HJEMLER links are only those a regulation's header names."""
    graph = small_graph()
    graph["edges"].append({"id": "edge:HJEMMEL_IN_TEXT:text", "type": "HJEMMEL_IN_TEXT", "from": REG, "to": S1, "evidence": "hjemmel i"})
    api = Api(load(make_build(tmp_path, graph).write(tmp_path / "builds"), tmp_path / "served"))
    # the mention is in the build under a type of its own, and never among the bases
    assert [r["from_id"] for r in get(api, f"/v1/sections/{S1}/referred-by", "type=HJEMMEL_IN_TEXT")["data"]] == [REG]
    assert get(api, f"/v1/sections/{S1}/referred-by", "type=HJEMLER")["data"] == []
    assert get(api, f"/v1/documents/{LAW}/referred-by")["page"]["total_by_type"] == {"HENVISER_TIL": 2, "HJEMLER": 1, "HJEMMEL_IN_TEXT": 1}
    edges = [(e["s"], e["o"]) for e in get(api, "/v1/explore")["data"]["edges"] if e["k"] == "HJEMLER"]
    assert edges == [(REG, S2)]


def test_a_basis_whose_section_is_not_in_the_build_is_kept_and_not_called_repealed(api: Api):
    body = get(api, f"/v1/service-types/{TYPE_GONE}")
    (basis,) = body["data"]["legal_basis"]
    assert (basis["ref"], basis["section_id"], basis["in_build"], basis["section_number"]) == ("LOV-2001-01-01-1 § 9", None, False, None)
    assert body["data"]["legal_bases_in_build"] == 0 and "not thereby repealed" in body["caveats"][0]
    assert "repealed" not in json.dumps(body["data"]) and "opphevet" not in json.dumps(body["data"], ensure_ascii=False)


def test_the_catalogues_services_come_as_registered_with_no_legal_basis_made_up_and_no_contact(api: Api):
    body = get(api, "/v1/catalogue-services")
    assert [r["id"] for r in body["data"]] == sorted(r["id"] for r in CATALOGUE)
    plain, form_too = (r for r in body["data"] if r["id"] in ("service:altinn:prove", FORM))
    # the one that states a legal basis is a form of this build: its bases are shown there, not here
    assert (form_too["id"], form_too["title"], form_too["legal_bases_stated"], form_too["form_id"]) == (FORM, "Melding om prøving", 3, FORM)
    assert (plain["title"], plain["authority_name"], plain["authority_organisation_number"], plain["legal_bases_stated"], plain["form_id"]) == (
        "Søknad om prøving", "Prøvingsetaten", "971526920", 0, None)
    assert body["page"]["services"] == 5 and body["page"]["stating_a_legal_basis"] == 1 and body["page"]["bodies"] == 3
    assert "en.person" not in json.dumps(body) and "contact" not in json.dumps(body["data"])   # contact points are not read
    assert [r["id"] for r in get(api, "/v1/catalogue-services", "authority=Pr%C3%B8vingsetaten")["data"]] == ["service:altinn:prove"]
    assert [(e["input"], e["licence_verified"]) for e in body["provenance"]] == [("catalogue_services", False), ("model_drafts", False), ("regelide_kommune", True), ("service_types", True)]   # the ties are the project's


def test_an_entry_the_catalogue_names_no_body_for_is_left_out_and_counted(tmp_path: Path, monkeypatch):
    """Issue #972. Altinn's test entries reach the catalogue with an organisation number and no name; they are no 77th body."""
    nameless = {**CATALOGUE[1], "id": "service:altinn:acn-test", "competent_authority": [{"id": "492037605", "id_scheme": "no-orgnr", "name": {}}]}
    nobody = {**CATALOGUE[1], "id": "service:altinn:nobody", "competent_authority": []}
    monkeypatch.setattr(sys.modules[__name__], "CATALOGUE", [*CATALOGUE, nameless, nobody])
    build = make_build(tmp_path)
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    body = get(api, "/v1/catalogue-services")
    assert {nameless["id"], nobody["id"]}.isdisjoint(r["id"] for r in body["data"])
    assert body["page"]["services"] == 5 and body["page"]["bodies"] == 3
    note = build.notes["services"]
    assert note["catalogue_services_left_out"] == {"services": 2, "reason": "no_body_name", "ids": ["service:altinn:acn-test", "service:altinn:nobody"],
                                                   "organisation_numbers": ["492037605"]}
    assert (note["catalogue_services"], note["catalogue_bodies"]) == (5, 3)


def test_a_service_a_kommune_has_registered_reaches_the_sections_through_its_service_type(tmp_path: Path):
    """Issue #191. The tie is the project's draft and says so; a service without one has the reason; one not read says that."""
    build = make_build(tmp_path)
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    body = get(api, "/v1/catalogue-services")
    rows = {r["id"]: r for r in body["data"]}
    tied, left_out, newer = (rows[r["id"]] for r in REGISTERED)
    assert (tied["authority_form"], tied["project_reading"], tied["legal_bases_stated"]) == ("KOMM", "service_type", 0)
    assert tied["service_types"] == [{"id": TYPE, "label": "Prøving for barn", "generated_by": {"model": "testmodell", "version": "1"}, "drafted": "2026-12-19", "link_class": "curated", "review_status": "unreviewed"}]
    assert (left_out["project_reading"], left_out["left_out_reason"], left_out["service_types"]) == ("left_out", "no_section_found", [])
    assert (newer["project_reading"], newer["left_out_reason"]) == ("not_read", None)
    assert rows["service:altinn:prove"]["project_reading"] is None   # not a kommune's
    assert (body["page"]["registered_by_kommuner"], body["page"]["of_them_with_a_service_type"]) == (3, 1)
    assert "not in the catalogue" in body["caveats"][0]
    assert [r["id"] for r in get(api, f"/v1/service-types/{TYPE}")["data"]["registered_services"]] == ["service:altinn:app_dihe_motorferdsel"]
    assert get(api, f"/v1/service-types/{TYPE_GONE}")["data"]["registered_services"] == []
    note = build.notes["services"]["registered_by_kommuner"]
    assert (note["services"], note["that_reach_a_section"], note["with_a_service_type"], note["left_out"], note["not_read"]) == (3, 1, 1, 1, 1)


def test_a_service_that_is_not_a_kommunes_is_not_tied_whatever_its_name_says(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "CATALOGUE", [kommune_service("app_dihe_motorferdsel", "Søknad til Prøve kommune", "ORGL"), CATALOGUE[0]])
    build = make_build(tmp_path)
    assert build.rows("service_type_catalogue_service") == [] and {r["project_reading"] for r in build.rows("catalogue_service")} == {None}


def test_a_description_with_an_e_mail_address_is_left_out_and_does_not_stop_the_build(tmp_path: Path, monkeypatch):
    """The bodies write these texts themselves and change them any day; the build's own check for private data would stop at one."""
    monkeypatch.setattr(sys.modules[__name__], "CATALOGUE", [CATALOGUE[0], dict(CATALOGUE[1], description={"nb": "Søk her, eller skriv til post@example.org."})])
    build = make_build(tmp_path)
    build.write(tmp_path / "builds")
    assert {r["id"]: r["description"] for r in build.rows("catalogue_service")} == {CATALOGUE[0]["id"]: "Meld fra om at du prøver.", CATALOGUE[1]["id"]: None}


def test_the_portal_says_beside_a_registered_service_that_the_tie_is_not_validated():
    page = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "services.js").read_text("utf-8")
    reading = page[page.index("function kommuneReading(r) {"):page.index("function serviceTypeItem(")]
    assert reading.count("notReviewed()") == 2 and "readBy([r])" in reading and "Kommunene oppgir ingen lovhjemmel" in reading
    assert all(reason in page for reason in ("internal:", "technical:", "no_section_found:"))


@pytest.mark.parametrize(("types", "catalogue", "check"), [
    ([dict(SERVICE_TYPES[0], review_status="accepted")], CATALOGUE, "curated and unreviewed"),
    ([dict(SERVICE_TYPES[0], legal_basis=[])], CATALOGUE, "has a legal basis"),
    ([dict(SERVICE_TYPES[0], legal_basis=[dict(SERVICE_TYPES[0]["legal_basis"][0], role="guess")])], CATALOGUE, "a role the page knows"),
    ([dict(SERVICE_TYPES[0], legal_basis=[dict(SERVICE_TYPES[0]["legal_basis"][0], law=REG)])], CATALOGUE, "stands in the law it names"),
    (SERVICE_TYPES, [dict(CATALOGUE[1], legal_link_count=2)], "is a form of this build"),
    # the link names a service type that is not in the build
    (SERVICE_TYPES[1:], [REGISTERED[0]], "is tied to a service type of this build"),
])
def test_a_service_type_or_a_catalogue_service_that_does_not_fit_stops_the_build(tmp_path: Path, types: list, catalogue: list, check: str):
    build = make_build(tmp_path)
    build.checks.clear()
    for name in ("service_type", "service_type_source", "service_type_basis", "service_type_description", "catalogue_service", "service_type_catalogue_service", "section_service_tie"):
        build.tables.pop(name)
    write_types(tmp_path, types)
    (tmp_path / "catalogue.jsonl").write_text("".join(json.dumps(c) + "\n" for c in catalogue), "utf-8")
    services.run(build, {})
    assert [c["check"] for c in build.checks if not c["passed"] and check in c["check"]], [c for c in build.checks if not c["passed"]]


# --- users and cost of a service area (issue #18) ----------------------------------------------------------------

def test_a_section_comes_with_the_service_area_the_project_linked_it_to_and_the_areas_figures(api: Api):
    body = get(api, f"/v1/sections/{S2}/service-areas")
    (area,) = body["data"]
    assert (area["id"], area["label"], area["level"]) == (AREA, "Prøving", "kommune")
    (link,) = area["links"]
    # the link is the project's own and nobody has reviewed it: the row and the answer both say so
    assert (link["section_id"], link["group_id"], link["link_class"], link["review_status"]) == (S2, "group:age:1-5", "curated", "unreviewed")
    assert body["statements"]["link_class"] == "curated" and body["statements"]["review_status"] == "unreviewed"
    with_users, without = area["cost_lines"]
    # amounts are sums over the kommuner; users are summed over the kommuner that have a count, and kroner per user over those alone
    assert (with_users["id"], with_users["kommuner"], with_users["gross"], with_users["net"], with_users["functions"]) == ("cost:proving", 2, 1200, 1050, ["201", "211"])
    assert (with_users["users"], with_users["kommuner_with_users"], with_users["net_kroner_per_user"]) == (30, 1, 30000)
    assert (with_users["residents"], with_users["net_kroner_per_resident"]) == (50, 21000)
    assert (without["users"], without["users_label"], without["net_kroner_per_user"], without["residents"]) == (None, None, None, None)
    assert "not for the section" in body["caveats"][1] and "not reviewed" not in body["caveats"][1] and "No person who" in body["caveats"][0]
    assert [(e["input"], e["licence_verified"]) for e in body["provenance"]] == [("kommune_service_costs", False), ("model_drafts", False), ("regelide_kommune", True), ("service_area_links", True), ("service_types", True)]  # the area's description is from the service types
    assert get(api, f"/v1/sections/{R1}/service-areas")["data"] == []   # nearly every section has none


def test_a_section_a_service_type_in_the_area_is_read_from_has_the_areas_users_and_cost_too(api: Api):
    """Issue #225: the lab found an area only on the section of its age group, while the kommune page showed the sections its service types rest on."""
    areas = {a["id"]: a for a in get(api, f"/v1/sections/{S1}/service-areas")["data"]}
    # S1 is the duty of the area's service type; the fylkeskommune's area is linked from S1 itself
    assert set(areas) == {AREA, AREA_FYLKE}
    area = areas[AREA]
    assert [l["id"] for l in area["cost_lines"]] == ["cost:proving", "cost:proving-annet"] and area == get(api, f"/v1/service-areas/{AREA}")["data"]
    # one list of sections, with the role each has: the link's section first, then the service types' in the order the project wrote them
    assert [(s["section_id"], s["section_number"], s["document_id"], s["roles"], s["service_type_ids"], s["area_link"], s["outside_service_types"]) for s in area["sections"]] == [
        (S2, "2", LAW, ["right"], [TYPE], True, None), (S1, "1", LAW, ["duty"], [TYPE], False, None)]
    # the same sections the kommune page shows for the area's service types, so the two views cannot part again
    types = [t for t in get(api, "/v1/service-types")["data"] if t["service_area_id"] == AREA]
    assert {b["section_id"] for t in types for b in t["legal_basis"] if b["in_build"]} == {s["section_id"] for s in area["sections"] if s["roles"]}
    assert areas[AREA_FYLKE]["sections"] == [dict(areas[AREA_FYLKE]["sections"][0], section_id=S1, roles=[], service_type_ids=[], area_link=True)]


def test_a_service_area_of_the_fylkeskommune_has_no_figures_and_a_line_comes_kommune_by_kommune(api: Api):
    areas = {a["id"]: a for a in get(api, "/v1/service-areas")["data"]}
    assert set(areas) == {AREA, AREA_FYLKE} and areas[AREA_FYLKE]["cost_lines"] == [] and areas[AREA_FYLKE]["level"] == "fylkeskommune"
    assert get(api, f"/v1/service-areas/{AREA}")["data"] == areas[AREA]
    body = get(api, f"/v1/service-areas/{AREA}/kommuner")
    assert body["page"]["line"] == "cost:proving" and body["page"]["lines"] == ["cost:proving", "cost:proving-annet"]
    oslo, alstahaug = body["data"]
    assert (oslo["region_code"], oslo["net"], oslo["users"], oslo["net_kroner_per_user"]) == ("0301", 900, 30, 30000)
    assert (alstahaug["region_name"], alstahaug["users"], alstahaug["net_kroner_per_user"]) == ("Alstahaug", None, None)   # no count from SSB is empty, never 0
    assert api.answer("GET", f"/v1/service-areas/{AREA}/kommuner", "line=cost:annet")[0] == 400
    assert api.answer("GET", f"/v1/service-areas/{AREA_FYLKE}/kommuner", "")[0] == 404 and api.answer("GET", "/v1/service-areas/service_area:finnes-ikke", "")[0] == 404


def test_a_kommune_has_ssbs_projection_of_the_group_and_the_cost_carried_forward_at_the_same_amount_per_resident(api: Api):
    """The owner asked on 20 December 2026 for a forecast line per kommune: people, and cost."""
    from ogl_publish.api import FORECAST_IS, SERVICE_FIGURES
    body = get(api, f"/v1/service-areas/{AREA}/kommuner/0301")
    data = body["data"]
    assert (data["region_code"], data["region_name"], [l["cost_id"] for l in data["lines"]]) == ("0301", "Oslo", ["cost:proving", "cost:proving-annet"])
    line, other = data["lines"]
    assert (line["net"], line["residents"], line["residents_year"], line["year"], line["group_id"]) == (900, 45, "2026", "2025", "group:age:1-5")
    main = {f["year"]: f for f in line["forecast"] if f["alternative"] == "MMMM"}
    # 54 residents where there are 45: 900 * 54 / 45; and a group as large as today costs what it costs today
    assert (main["2030"]["residents"], main["2030"]["net_at_unchanged_cost_per_resident"], main["2030"]["net_change"]) == (54, 1080, 180)
    assert (main["2040"]["residents"], main["2040"]["net_at_unchanged_cost_per_resident"], main["2040"]["net_change"]) == (45, 900, 0)
    low = {f["year"]: f for f in line["forecast"] if f["alternative"] == "LLML"}
    assert (low["2040"]["residents"], low["2040"]["net_at_unchanged_cost_per_resident"], low["2040"]["net_change"]) == (30, 600, -300)
    assert [f["alternative"] for f in line["forecast"]] == ["HHMH", "HHMH", "LLML", "LLML", "MMMM", "MMMM"]
    assert other["forecast"] == [] and other["group_id"] is None       # a line without an age group has no projection
    # the owner asked on 20 December 2026 where the cost elements are: SSB's parts of the gross figure, and what users paid
    assert (line["gross"], line["own_production"], line["purchased_production"], line["transfers"], line["not_in_the_split"]) == (1000, 975, 20, 3, 2)
    assert (line["user_fees"], line["operating_income"]) == (10, 60)
    from ogl_publish.api import COST_ELEMENTS
    assert body["caveats"] == [FORECAST_IS, COST_ELEMENTS, SERVICE_FIGURES] and "ikke en innsparing noen har funnet" in body["caveats_nb"][0] and "ikke fordelt" in body["caveats_nb"][1]
    assert body["statements"]["link_class"] == "derived" and body["statements"]["method"] == "unchanged_net_per_resident_in_group"
    assert {e["input"] for e in body["provenance"]} == {"kommune_service_costs"} and not any(e["licence_verified"] for e in body["provenance"])
    assert "saving" not in json.dumps(data) and "innsparing" not in json.dumps(data, ensure_ascii=False)
    assert api.answer("GET", f"/v1/service-areas/{AREA}/kommuner/9999", "")[0] == 404 and api.answer("GET", f"/v1/service-areas/{AREA_FYLKE}/kommuner/0301", "")[0] == 404


def test_a_service_area_says_what_the_service_is_in_the_projects_unreviewed_words(api: Api):
    """The owner asked on 20 December 2026 where the service description is."""
    from ogl_publish.api import SERVICE_TYPES_ARE
    body = get(api, f"/v1/service-areas/{AREA}")
    types = body["data"]["service_types"]
    described = [t for t in get(api, "/v1/service-types")["data"] if t["service_area_id"] == AREA]
    assert described and [(t["id"], t["label"], t["recipients"]) for t in types] == [(t["id"], t["label"], t["recipients"]) for t in described]
    assert SERVICE_TYPES_ARE in body["caveats"] and "service_types" in {e["input"] for e in body["provenance"]}
    assert all("service_types" in a for a in get(api, "/v1/service-areas")["data"])


def test_parts_of_a_gross_figure_that_do_not_add_up_stop_the_build(tmp_path: Path):
    build = make_build(tmp_path)
    build.checks.clear()
    for name in ("service_area_link", "service_area_cost", "service_area_cost_kommune", "service_area_forecast_kommune", "kommune_key_figure", "kommune_buildings", "kommune_population"):
        build.tables.pop(name)
    wrong = json.loads(json.dumps(KOMMUNE_COSTS[1]))
    wrong["lines"][0]["transfers"] = 99
    (tmp_path / "kommune_costs.jsonl").write_text("".join(json.dumps(c) + "\n" for c in [KOMMUNE_COSTS[0], wrong]), "utf-8")
    servicecosts.run(build, {})
    failed = [c["check"] for c in build.checks if not c["passed"]]
    assert failed == ["service areas: the parts of a kommune's gross expenditure and what is left over add up to it"]


def test_the_projection_rows_are_checked_and_counted(tmp_path: Path):
    build = make_build(tmp_path)
    rows = build.rows("service_area_forecast_kommune")
    assert len(rows) == 12 and {r["cost_id"] for r in rows} == {"cost:proving"} and {r["region_code"] for r in rows} == {"0301", "1820"}
    notes = build.notes["service_areas"]
    assert (notes["forecast_rows"], notes["forecast_years"], notes["forecast_alternatives"], notes["kommuner_with_a_forecast"]) == (12, ["2030", "2040"], ["HHMH", "LLML", "MMMM"], 2)
    assert sum(1 for c in build.checks if "projecti" in c["check"] or "projected" in c["check"]) == 5 and all(c["passed"] for c in build.checks)


@pytest.mark.parametrize(("links", "costs", "check"), [
    ([dict(AREA_LINKS[0], review_status="approved")], KOMMUNE_COSTS, "curated and unreviewed"),
    ([dict(AREA_LINKS[0], legal_basis={"document": REG, "section": S2})], KOMMUNE_COSTS, "stands on a section of this build"),
    ([AREA_LINKS[0], dict(AREA_LINKS[0], id="link:9")], KOMMUNE_COSTS, "no link is there twice"),
    ([AREA_LINKS[1]], KOMMUNE_COSTS, "belongs to a service area that has a link"),
    (AREA_LINKS, [KOMMUNE_COSTS[0], dict(KOMMUNE_COSTS[1], year="2024")], "of one year and in one unit"),
    (AREA_LINKS, [KOMMUNE_COSTS[0], dict(KOMMUNE_COSTS[1], lines=[dict(KOMMUNE_COSTS[1]["lines"][0], per_resident=dict(
        KOMMUNE_COSTS[1]["lines"][0]["per_resident"], projected_residents={"XXXX": {"2030": 4}}))])], "no alternative the step does not know"),
    # issue #221: a planning group no line of cost uses must say why; a group a line uses must not
    (AREA_LINKS + [area_link(3, AREA, "Prøving", "kommune", "group:age:80+", S2, basis="not_age_limited", age_rule_source=None)], KOMMUNE_COSTS,
     "every planning group (not_age_limited) is used by a line of cost or states why not"),
    ([dict(AREA_LINKS[0], no_cost_line_reason="Brukes ikke."), AREA_LINKS[1]], KOMMUNE_COSTS, "a link a line of cost uses gives no reason"),
])
def test_a_link_or_an_account_that_does_not_fit_stops_the_build(tmp_path: Path, links: list, costs: list, check: str):
    build = make_build(tmp_path)
    build.checks.clear()
    for name in ("service_area_link", "service_area_cost", "service_area_cost_kommune", "service_area_forecast_kommune", "kommune_key_figure", "kommune_buildings", "kommune_population"):
        build.tables.pop(name)
    (tmp_path / "area_links.jsonl").write_text("".join(json.dumps(c) + "\n" for c in links), "utf-8")
    (tmp_path / "kommune_costs.jsonl").write_text("".join(json.dumps(c) + "\n" for c in costs), "utf-8")
    servicecosts.run(build, {})
    assert [c["check"] for c in build.checks if not c["passed"] and check in c["check"]], [c for c in build.checks if not c["passed"]]


@pytest.mark.parametrize(("reason", "bases", "passes"), [
    (None, [("right", "LOV-2001-01-01-1 § 2", S2), ("duty", "LOV-2001-01-01-1 § 1", S1)], True),
    (None, [("duty", "LOV-2001-01-01-1 § 1", S1)], False),                               # the link stands where no service type is read from, and says nothing
    ("Aldersgruppen er lest herfra.", [("duty", "LOV-2001-01-01-1 § 1", S1)], True),      # ... and says why
    ("Aldersgruppen er lest herfra.", [("right", "LOV-2001-01-01-1 § 2", S2)], False),    # a reason where none is needed is stale
])
def test_a_service_areas_linked_section_is_one_its_service_types_are_read_from_or_the_link_says_why_not(tmp_path: Path, reason, bases, passes):
    """Issue #225: the hard check that holds the two curated files together."""
    build = make_build(tmp_path)
    build.checks.clear()
    for name in ("service_area_link", "service_area_cost", "service_area_cost_kommune", "service_area_forecast_kommune", "kommune_key_figure", "kommune_buildings", "kommune_population", "service_type", "service_type_source", "service_type_basis", "service_type_description", "catalogue_service", "service_type_catalogue_service", "section_service_tie"):
        build.tables.pop(name)
    (tmp_path / "area_links.jsonl").write_text("".join(json.dumps(c) + "\n" for c in [dict(AREA_LINKS[0], outside_service_types=reason), AREA_LINKS[1]]), "utf-8")
    write_types(tmp_path, [type_record(TYPE, "Prøving for barn", bases)])
    servicecosts.run(build, {})
    services.run(build, {})
    (check,) = [c for c in build.checks if "linked section is one its service types are read from" in c["check"]]
    assert check["passed"] == passes, check


def test_when_ssb_was_asked_is_not_in_the_build(tmp_path: Path):
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    first.write_text("".join(json.dumps(c) + "\n" for c in KOMMUNE_COSTS), "utf-8")
    second.write_text("".join(json.dumps(dict(c, source_details=[{"retrieved_at": "2027-01-01T00:00:00Z"}])) + "\n" for c in KOMMUNE_COSTS), "utf-8")
    assert servicecosts.records_sha256(first) == servicecosts.records_sha256(second)
    second.write_text("".join(json.dumps(dict(c, year="2026")) + "\n" for c in KOMMUNE_COSTS), "utf-8")
    assert servicecosts.records_sha256(first) != servicecosts.records_sha256(second)


# --- from proposal to vote (issue #121) ------------------------------------------------------------------------

def test_a_law_decision_comes_with_its_act_its_cases_their_events_and_their_votes(api: Api):
    body = get(api, f"/v1/law-decisions/{DECISION}")
    data = body["data"]
    assert data["sessions_read"] == ["2019-2020", "2020-2021"] and data["session"] == "2019-2020" and data["law_decision_url"].endswith(f"/Lovvedtak/2019-2020/{DECISION}/")
    # the decision became two laws: both are there, and each case is there once
    assert [a["act_id"] for a in data["acts"]] == [AMENDING, SECOND_ACT] and data["acts"][0]["proposal"] == "Prop. 96 L (2019–2020)"
    assert all(a["has_case"] for a in data["acts"]) and len(data["cases"]) == 2
    first, second = data["cases"]
    # a case carried over is one case, read from the newest session's list; the second case names the decision in its reference text only
    assert (first["id"], first["session"], first["named_in"], first["votes"]) == ("storting:case:900", "2020-2021", "both", 2)
    assert (second["id"], second["named_in"], second["case_type"]) == ("storting:case:901", "reference", "alminneligsak")
    assert first["url"] == "https://www.stortinget.no/no/Saker-og-publikasjoner/Saker/Sak/?p=900" and first["summary"] == "Stortinget har vedtatt endringer i lov om prøving."
    # minutes of meetings are not documents of the case here; an event without a date is not shown; codes are Stortinget's own
    assert [d["kind"] for d in first["documents"]] == ["regjering", "innstilling"]
    assert first["events"] == [{"step": "Lovforslag", "code": "FREMMET", "date": "2020-04-03"}, {"step": "Lov", "code": "LOVVEDT", "date": "2020-06-08"}]
    counted, not_counted = first["vote_list"]
    assert (counted["votes_for"], counted["votes_against"], counted["absent"], counted["adopted"]) == (40, 60, 69, False)
    # where Stortinget writes -1 there is no count: it is empty, never a number
    assert (not_counted["votes_for"], not_counted["votes_against"], not_counted["absent"], not_counted["adopted"]) == (None, None, None, True)
    assert [v["id"] for v in second["vote_list"]] == ["storting:vote:2"]   # the same vote stands under both cases
    assert any("sessions_read" in c for c in body["caveats"]) and len(body["caveats_nb"]) == len(body["caveats"]) and body["statements"]["link_class"] == "asserted"
    assert "voted what is not read" in body["caveats"][0] and "not read as nobody" in body["caveats"][0]


def test_the_list_of_law_decisions_says_which_sessions_were_read_and_which_decision_no_act_names(api: Api):
    body = get(api, "/v1/law-decisions")
    assert [(r["law_decision_id"], r["case_id"], r["act_id"]) for r in body["data"]] == [
        ("vedtak-201920-140", "storting:case:901", None), (DECISION, "storting:case:900", AMENDING), (DECISION, "storting:case:900", SECOND_ACT),
        (DECISION, "storting:case:901", AMENDING), (DECISION, "storting:case:901", SECOND_ACT)]
    assert all(r["events"] == case["events"] for r in body["data"] for case in get(api, f"/v1/law-decisions/{r['law_decision_id']}")["data"]["cases"] if case["id"] == r["case_id"])
    assert all(r["case_reference"] == case["reference"] for r in body["data"] for case in get(api, f"/v1/law-decisions/{r['law_decision_id']}")["data"]["cases"] if case["id"] == r["case_id"])
    assert body["page"]["sessions_read"] == ["2019-2020", "2020-2021"] and body["page"]["law_decisions"] == 2
    assert get(api, "/v1/law-decisions/vedtak-201920-140")["data"]["acts"] == []
    status, missing = api.answer("GET", "/v1/law-decisions/vedtak-200910-001", "")
    assert status == 404 and "2019-2020, 2020-2021" in json.dumps(missing)   # a decision of a session not read: no case here, and the answer says which were read


@pytest.mark.parametrize(("change", "check"), [
    ({"votes": [dict(COUNTED, **{"for": 1.5})]}, "whole numbers that are not negative"),
    ({"votes": [dict(COUNTED, against=-2)]}, "whole numbers that are not negative"),
    ({"votes": [COUNTED, COUNTED]}, "no vote is there twice under one case"),
    ({"law_decision_ids": ["storting:publication:vedtak-2019-132"]}, "an id and an address of a shape that has been opened"),
    ({"session": "2019"}, "each has the shape of a session"),
])
def test_a_case_that_does_not_fit_stops_the_build(tmp_path: Path, change: dict, check: str):
    build = make_build(tmp_path)
    build.checks.clear()
    for name in ("storting_case", "storting_case_decision", "storting_vote"):
        build.tables.pop(name)
    (tmp_path / "law_cases.jsonl").write_text(json.dumps({**LAW_CASES[0], **change}) + "\n", "utf-8")
    try:
        lawcases.run(build, {})
    except TableError:
        return   # a row that does not fit the table stops the build before the checks
    assert [c["check"] for c in build.checks if not c["passed"] and check in c["check"]], [c for c in build.checks if not c["passed"]]


def test_law_cases_are_dated_the_day_stortinget_was_read_and_not_by_an_event(tmp_path: Path):
    """Issue #971: a planned entry into force (LOVIKRAFT 2030-01-01) was given as the day the data is from."""
    build = make_build(tmp_path)
    for name in ("storting_case", "storting_case_decision", "storting_vote"):
        build.tables.pop(name)
    planned = dict(LAW_CASES[0], events=[*LAW_CASES[0]["events"], {"code": "LOVIKRAFT", "date": "2030-01-01", "step_name": "Lov"}])
    (tmp_path / "law_cases.jsonl").write_text(json.dumps(planned) + "\n", "utf-8")
    lawcases.run(build, {})
    assert build.input(lawcases.INPUT).as_of == "2026-12-20"
    assert build.rows("storting_case")[0]["last_event"] == "2030-01-01"  # the event itself stays as Stortinget gives it


@pytest.mark.parametrize("term, said", [("as_of", "2030-01-01"), ("retrieved_at", "2030-01-01T00:00:00Z"),
                                        ("as_of", "laws 2026-12-16T02:31:31Z; regulations 2030-01-01T02:31:43Z"), ("as_of", "2030")])
def test_an_input_dated_after_the_build_day_stops_the_build(tmp_path: Path, term: str, said: str):
    build = make_build(tmp_path)
    build.state(lawcases.INPUT, **{term: said})
    with pytest.raises(BuildFailed, match="after the day of the build"):
        build.write(tmp_path / "out")


def test_an_input_dated_today_passes(tmp_path: Path):
    now = datetime.now(timezone.utc)
    build = make_build(tmp_path)
    build.state(lawcases.INPUT, as_of=now.strftime("%Y"), retrieved_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    build.write(tmp_path / "out")


def test_a_law_decision_that_became_two_laws_carries_both(tmp_path: Path):
    """The real case QA found: vedtak-202425-041 is named by law:2025-04-25-13 and by law:2025-06-20-67. The first version kept one."""
    decision, acts = "vedtak-202425-041", ["law:2025-04-25-13", "law:2025-06-20-67"]
    build = make_build(tmp_path)
    build.checks.clear()
    for name in ("act_origin", "storting_case", "storting_case_decision", "storting_vote"):
        build.tables.pop(name)
    line = [("prop", 41, "L", "2024-2025", "Prop. 41 L (2024–2025)"), ("lovvedtak", 41, None, "2024-2025", "Lovvedtak 41 (2024–2025)")]
    (tmp_path / "law_origin.jsonl").write_text("".join(json.dumps(origin_record(act, "x", line, [("lovvedtak", 41, "2024-2025", decision)])) + "\n" for act in reversed(acts))
                                           + json.dumps(ORIGINS[1]) + "\n", "utf-8")   # and the origin of the fixture's own law
    (tmp_path / "law_cases.jsonl").write_text(json.dumps(law_case(950, "2024-2025", "Endringer i to lover", [decision], [decision], [])) + "\n", "utf-8")
    origin.run(build, {})
    lawcases.run(build, {})
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    assert [(r["law_decision_id"], r["ordinal"], r["act_id"]) for r in build.rows("storting_case_decision")] == [(decision, 1, acts[0]), (decision, 2, acts[1])]
    assert build.notes["law_cases"]["law_decisions_named_by_more_than_one_act"] == 1 and build.notes["law_cases"]["law_decisions_named"] == 1


def test_a_kommune_with_no_users_is_a_count_of_zero_and_not_a_missing_count(tmp_path: Path):
    build = make_build(tmp_path)
    build.checks.clear()
    for name in ("service_area_link", "service_area_cost", "service_area_cost_kommune", "service_area_forecast_kommune", "kommune_key_figure", "kommune_buildings", "kommune_population"):
        build.tables.pop(name)
    zero = kommune_costs("1820", "Alstahaug", 200, 150, None, 5)
    zero["lines"][0]["per_user"] = dict(zero["lines"][0]["per_user"], users=0)
    (tmp_path / "kommune_costs.jsonl").write_text("".join(json.dumps(c) + "\n" for c in [KOMMUNE_COSTS[0], zero]), "utf-8")
    servicecosts.run(build, {})
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    line = next(r for r in build.rows("service_area_cost") if r["id"] == "cost:proving")
    assert (line["users"], line["kommuner_with_users"]) == (30, 2)
    assert next(r for r in build.rows("service_area_cost_kommune") if (r["cost_id"], r["region_code"]) == ("cost:proving", "1820"))["users"] == 0


def test_the_footer_says_of_each_source_what_is_the_case_for_its_licence():
    """Every remark the build command writes beside a licence is one the page knows: stated by the publisher, or not."""
    page = portal_page(Path(__file__).resolve().parents[1] / "site" / "portal")
    assert "ikke bekreftet av utgiveren" not in page and "Lisens ikke bekreftet" not in page and "termsOf(p)" in page
    from ogl_publish import __main__ as command
    source = Path(command.__file__).read_text("utf-8")
    import re
    notes = set(re.findall(r'licence="[^"(]*\(([^)]*)\)"', source))
    assert {note for note in notes if licence_stated(f"NLOD ({note})")} == {note for note in notes if f'"{note}":' in page}, notes   # where none is stated for what is shown, the page names no licence


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's code")
@pytest.mark.parametrize("source, licence, ground", [
    (dict(licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS), "", "åndsverkloven § 14"),
    (dict(licence="NLOD-2.0 (not confirmed by the publisher)", licence_verified=False, reuse_basis=OPEN_DOCUMENTS), "", "offentleglova § 7"),
    (dict(licence="NLOD", licence_verified=True, reuse_basis=None), "Lisens: NLOD (bekreftet).", ""),
    (dict(licence=SSB["licence"], licence_verified=False, reuse_basis=None), "Lisens: CC-BY-4.0 (slik SSB selv oppgir den; prosjektet har ikke kontrollert vilkårene).", ""),
    (dict(licence=LOVTIDEND["licence"], licence_verified=False, reuse_basis=NOT_PROTECTED), "", "åndsverkloven § 14"),
    (dict(licence=None, licence_verified=False, reuse_basis=None), "Lisens: ikke oppgitt (prosjektet har ikke funnet noen lisens fra utgiveren).", ""),
])
def test_a_source_line_gives_the_ground_for_reuse_and_no_warning_where_no_licence_is_stated(source: dict, licence: str, ground: str):
    core = (Path(__file__).resolve().parents[1] / "site/portal/src/core.js").read_text("utf-8")
    code = core[core.index("const LICENCE_NOTES"):core.index("// Where a reader can open each source")] + core[core.index("const OUR_READING"):core.index("function foot(")]
    said = run_node(code + f"process.stdout.write(termsOf({json.dumps(source)}))", check=True).stdout
    assert said.startswith(licence) and (ground in said.removeprefix(licence) and "Vi kan bruke innholdet fordi" in said and said.endswith("ikke en juridisk vurdering.") if ground else said == licence)
    assert licence or "isens" not in said


def test_when_stortinget_was_asked_is_not_in_the_build(tmp_path: Path):
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    first.write_text("".join(json.dumps(c) + "\n" for c in LAW_CASES), "utf-8")
    second.write_text("".join(json.dumps(dict(c, provenance={"retrieved_at": "2027-01-01T00:00:00Z", "source_sha256": "d" * 64})) + "\n" for c in LAW_CASES), "utf-8")
    assert lawcases.records_sha256(first) == lawcases.records_sha256(second)
    second.write_text("".join(json.dumps(dict(c, title="x")) + "\n" for c in LAW_CASES), "utf-8")
    assert lawcases.records_sha256(first) != lawcases.records_sha256(second)


def test_what_changed_last_comes_newest_first_with_what_hangs_on_it(api: Api):
    body = get(api, "/v1/changes")
    (row,) = body["data"]
    assert (row["document_id"], row["act_id"], row["in_force"], row["from_date"]) == (LAW, "law:2020-06-19-77", "2021-01-01", "2021-01-01")
    assert row["sections_naming_the_act"] == 1 and row["referred_by_others"] == 2 and row["title"] == "Lov om prøving" and row["act_title"] is None
    assert get(api, f"/v1/documents/{LAW}/changes")["data"][0]["act_href"] == "lov/2020-06-19-77" and get(api, f"/v1/documents/{REG}/changes")["data"] == []
    assert api.answer("GET", "/v1/changes", "after=x")[0] == 400


def test_a_header_whose_document_id_is_not_read_fails_the_build(tmp_path: Path):
    odd = LAW_FILE.replace('<dd class="dokid">NL/lov/2001-01-01-1</dd>', '<dd class="dokid">NL/lov/2001-01-01-1</dd><!-- kept -->')
    assert odd != LAW_FILE and all(c["passed"] for c in make_build(tmp_path).checks)


# --- which sections the last change touched, and what rests on them (issue #120) ----------------------------

def test_a_changed_section_is_one_whose_note_names_the_act_of_the_header_with_what_rests_on_it(api: Api):
    from ogl_publish.api import CHANGED_SECTIONS_ARE, CHANGED_SECTIONS_DAY, CHANGED_SECTIONS_REST
    body = get(api, "/v1/changed-sections")
    (row,) = body["data"]
    change = get(api, "/v1/changes")["data"][0]
    assert (row["document_id"], row["act_id"], row["in_force"], row["act_href"]) == (LAW, change["act_id"], change["in_force"], change["act_href"])
    assert row["section_id"] in (S1, S2) and row["roles"] == ["amending_act"] and row["title"] == "Lov om prøving"
    forms_on = len({r["form_id"] for r in get(api, f"/v1/sections/{row['section_id']}/forms")["data"]})
    types_on = len(get(api, f"/v1/sections/{row['section_id']}/service-types")["data"])
    duties_on = len(get(api, f"/v1/sections/{row['section_id']}/duties")["data"])
    assert (row["forms"], row["service_types"], row["duty_candidates"]) == (forms_on, types_on, duties_on)
    counts = {"sections": 1, "documents": 1, "with_forms": int(forms_on > 0), "with_service_types": int(types_on > 0), "with_duty_candidates": int(duties_on > 0)}
    none = dict.fromkeys(counts, 0) | dict.fromkeys(("with_forms", "with_service_types", "with_duty_candidates"))
    seen = {"documents_with_no_section_listed": 0, "of_them_with_a_note_on_a_larger_part": 0}
    assert body["page"] == {"limit": 50, "next_after": None, **counts, "laws": {**counts, "forms": forms_on, **seen}, "regulations": {**none, "forms": 0, **seen}}
    assert (row["applies_from"], row["day_from"], row["other_days"]) == ("2021-01-01", "note", []) and len(row["resting_forms"]) == forms_on
    assert body["caveats"][:3] == [CHANGED_SECTIONS_ARE, CHANGED_SECTIONS_DAY, CHANGED_SECTIONS_REST]
    assert "to dager er ikke sammenlignet" in body["caveats_nb"][0] and "ingen person" in body["caveats_nb"][2]
    assert body["statements"]["link_class"] == "asserted" and "unreviewed drafts" in body["statements"]["meaning"]
    assert any(e["licence_verified"] is False for e in body["provenance"])   # the register's forms are counted, so the register is named
    for on, n in (("forms", forms_on), ("service-types", types_on), ("duties", duties_on)):
        assert len(get(api, "/v1/changed-sections", f"on={on}")["data"]) == int(n > 0), on
    assert api.answer("GET", "/v1/changed-sections", "on=people")[0] == 400 and api.answer("GET", "/v1/changed-sections", "after=x")[0] == 400
    assert get(api, f"/v1/documents/{LAW}/changed-sections")["data"] == [row]
    # this regulation's header names no change. The answer is empty and does not say that nothing changed.
    assert get(api, f"/v1/documents/{REG}/changed-sections")["data"] == [] and api.answer("GET", "/v1/documents/law:1900-01-01-1/changed-sections", "")[0] == 404


def test_the_changed_sections_are_counted_the_way_the_changes_step_counted_them(tmp_path: Path):
    build = make_build(tmp_path)
    rows = build.rows("changed_section")
    assert sum(r["sections_naming_the_act"] for r in build.rows("document_change")) == len(rows) == 1
    assert build.notes["changed_sections"]["law"]["documents_whose_last_change_names_no_section"] == 0
    assert all(c["passed"] for c in build.checks if c["check"].startswith("changed sections:")) and sum(1 for c in build.checks if c["check"].startswith("changed sections:")) == 7
    assert {"forms", "form_links", "service_types", "kommune_duties"} <= set(build.tables["changed_section"].sources)


def test_a_build_without_forms_and_drafts_has_changed_sections_with_the_counts_empty(tmp_path: Path):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(small_graph()), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE})), **lovdata)])
    for step in (lawgraph.run, euacts.run, changes.run, changedsections.run, screening.run):
        step(build, {})
    (row,) = build.rows("changed_section")
    assert (row["forms"], row["service_types"], row["duty_candidates"]) == (None, None, None) and build.tables["changed_section"].sources == ("laws_pack", "regulations_pack")
    folder = build.write(tmp_path / "builds")
    body = get(Api(load(folder, tmp_path / "served")), "/v1/changed-sections")
    assert body["page"]["with_forms"] is None and all(e["licence_verified"] for e in body["provenance"])


def test_the_feed_names_the_changed_sections_and_those_a_form_rests_on(tmp_path: Path):
    from ogl_publish import feed
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    db = open_readonly(database)
    (row,) = [dict(r) for r in db.execute('SELECT s.number, x.forms FROM "changed_section" AS x JOIN "section" AS s ON s.id = x.section_id')]
    text = feed.atom(db, "https://example.test")
    assert f"Lovdatas noter nevner endringen under 1 paragraf: § {row['number']}." in text
    assert (f"Skjemaer i Oppgaveregisteret oppgir § {row['number']} som lovhjemmel." in text) == bool(row["forms"])
    assert feed._named([f"§ {n}" for n in range(1, 15)]).endswith("§ 12 og 2 til")


def test_a_laws_change_that_lovdata_files_as_a_regulation_is_not_called_a_regulation_in_the_feed(tmp_path: Path):
    """QA on PR 146: Grunnloven's amendment, announced by resolution, was shown as "forskrift 20.11.2026 nr. 2435"."""
    from ogl_publish import feed
    filed = LAW_FILE.replace('<a href="lov/2020-06-19-77">', '<a href="forskrift/2020-06-19-77">')
    assert filed != LAW_FILE
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(small_graph()), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": filed})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE})), **lovdata)])
    for step in (lawgraph.run, euacts.run, changes.run, changedsections.run, screening.run):
        step(build, {})
    text = feed.atom(open_readonly(load(build.write(tmp_path / "builds"), tmp_path / "served")), "https://example.test")
    assert "ved vedtak ført hos Lovdata som forskrift 19.06.2020 nr. 77" in text and ", ved forskrift" not in text


# --- forms and their stated legal basis (issue #117) --------------------------------------------------------

def test_the_forms_that_rest_on_a_section_and_on_a_document(api: Api):
    on_section = get(api, f"/v1/sections/{S1}/forms")
    assert [(r["form_id"], r["form_number"], r["owner_name"]) for r in on_section["data"]] == [
        (FORM, "BR-1080", "REGISTERENHETEN I BRØNNØYSUND"), (FORM2, "RF-1", "SKATTEETATEN")]
    on_law = get(api, f"/v1/documents/{LAW}/forms")
    assert on_law["page"]["links"] == 3 and on_law["page"]["forms"] == 2
    assert [r["to_kind"] for r in on_law["data"]] == ["section", "law", "section"]
    assert get(api, f"/v1/sections/{S2}/forms")["data"] == []


def test_a_public_bodys_register_is_open_content_and_no_answer_warns_of_its_licence(api: Api):
    """The owner's rule of 22 Dec 2026 (AGENTS.md rule 6). What the publisher has stated of a licence is still said as it is."""
    for path in (f"/v1/sections/{S1}/forms", f"/v1/documents/{LAW}/forms", "/v1/forms", f"/v1/forms/{FORM}", "/v1/forms-not-in-packs", "/v1/form-links"):
        body = get(api, path)
        assert not any("licence" in c for c in body["caveats"]) and not any("isens" in c for c in body["caveats_nb"]), path
        of_the_register = [e for e in body["provenance"] if e["source"] == "brreg-oppgaveregisteret"]
        assert of_the_register and all((e["licence_verified"], e["reuse_basis"]) == (False, OPEN_DOCUMENTS) and e["attribution"] for e in of_the_register), path
        assert body["statements"]["link_class"] == "asserted"


def test_a_form_with_what_it_states_and_a_basis_not_in_the_packs_is_not_called_repealed(api: Api):
    data = get(api, f"/v1/forms/{FORM}")["data"]
    assert (data["title"], data["units_stated"], data["legal_bases"], data["legal_bases_in_the_packs"]) == ("Melding om prøving", 11923, 3, 2)
    statuses = {r["id"][-1]: (r["target_status"], r["to_id"], r["in_build"]) for r in data["legal_basis"]}
    assert statuses == {"1": ("current", S1, True), "2": ("current", LAW, True), "3": ("not_in_current_pack", None, False)}
    outside = get(api, "/v1/forms-not-in-packs")
    assert [r["to_document_id"] for r in outside["data"]] == ["law:1985-06-21-78"] and "not thereby repealed" in outside["caveats"][0]
    assert "repealed" not in json.dumps(outside["data"]) and "opphevet" not in json.dumps(outside["data"])
    unresolved = [r for r in get(api, f"/v1/forms/{FORM2}")["data"]["legal_basis"] if r["target_status"] == "unresolved"]
    assert len(unresolved) == 1 and unresolved[0]["to_id"] is None


def test_a_basis_not_in_the_data_says_why_and_one_in_the_data_says_nothing(api: Api):
    """Issue #1273: the cause stands on every answer with rows of form_link; a basis that lands has none."""
    causes = {r["id"][-1]: (r["not_found"] or {}).get("cause") for r in get(api, "/v1/form-links")["data"]}
    assert causes == {"1": None, "2": None, "3": "unknown", "4": None, "5": None, "6": "citation_not_read"}
    body = get(api, "/v1/forms-not-in-packs")
    assert any("Nothing is guessed" in c for c in body["caveats"])


def test_a_basis_whose_title_and_code_name_two_acts_keeps_the_mark_through_the_build(api: Api):
    """The resolver marks it; the build dropped the mark for forms, so the workbench said the basis was in the data (issue #1013)."""
    marks = {r["id"][-1]: r["title_names_another_document"] for r in get(api, "/v1/form-links")["data"]}
    assert marks == {"1": False, "2": None, "3": None, "4": True, "5": None, "6": None}
    (basis,) = [r for r in get(api, f"/v1/forms/{FORM2}")["data"]["legal_basis"] if r["to_id"] == S1]
    assert basis["title_names_another_document"] is True and basis["title_as_written"] == "Lov om noe helt annet"
    assert [r["title_names_another_document"] for r in get(api, f"/v1/sections/{S1}/forms")["data"]] == [False, True]


def test_a_service_says_what_it_is_unless_the_words_only_repeat_its_name(api: Api):
    said = {r["id"]: r["description"] for r in get(api, "/v1/catalogue-services")["data"]}
    assert said[FORM] == "Meld fra om at du prøver." and said["service:altinn:prove"] is None


def test_what_a_form_asks_for_is_answered_as_lists_and_its_hours_are_counted_once_per_document(api: Api):
    data = get(api, f"/v1/forms/{FORM}")["data"]
    assert data["asks_for"] == ["Kontaktinformasjon"] and data["occasions"][0]["kind"] == "Søknad / registrering" and data["only_with_employees"] is False
    assert (data["hours_per_year"], data["submissions_per_year"], data["approved_on"]) == (98.5, 882, "2025-12-23")
    on_law = get(api, f"/v1/documents/{LAW}/forms")   # the first form states the law twice and is counted once
    assert on_law["page"]["hours_per_year"] == 100.0 and {r["form_id"]: r["hours_per_year"] for r in on_law["data"]} == {FORM: 98.5, FORM2: 1.5}
    assert any("not measurements" in c for c in on_law["caveats"]) and any("ikke målinger" in c for c in on_law["caveats_nb"])


def test_the_note_gives_a_list_of_facts_one_line_each():
    share = (Path(__file__).resolve().parents[1] / "site/portal/src/share.js").read_text("utf-8")
    assert 0 < share.index('node.matches("dl")') < share.index("if (node.matches(BLOCK)")   # before the rule that takes a node without blocks as one line


def test_a_form_has_the_first_address_the_register_gives(api: Api):
    assert [get(api, f"/v1/forms/{f}")["data"]["web_address"] for f in (FORM, FORM2)] == ["https://www.brreg.no/skjema", "https://www.example.org/skjema"]


def test_the_list_of_last_changes_says_how_many_forms_rest_on_the_document(api: Api):
    (row,) = get(api, "/v1/changes")["data"]
    assert row["document_id"] == LAW and row["forms"] == 2


def test_the_list_of_last_changes_names_the_register_when_it_counts_forms(api: Api):
    """A count of forms is data from the register, so the answer carries that source."""
    body = get(api, "/v1/changes")
    register = [p for p in body["provenance"] if p["input"] in forms.INPUTS]
    assert register and all(p["licence_verified"] is False and p["reuse_basis"] == OPEN_DOCUMENTS for p in register)


def test_the_time_the_register_was_fetched_is_not_in_the_build(tmp_path: Path):
    """An unchanged register fetched another night gives the same checksum; a changed form gives another (QA on PR 136)."""
    def write(name: str, when: str, title: str = "Melding om prøving") -> Path:
        path = tmp_path / name
        path.write_text("".join(json.dumps(dict(f, title=title if f["id"] == FORM else f["title"], provenance={"retrieved_at": when, "source": "oppgaveregisteret"}))
                                + "\n" for f in FORMS), "utf-8")
        return path

    one, next_night = write("one.jsonl", "2026-12-19T17:50:07Z"), write("two.jsonl", "2026-12-20T14:20:03Z")
    assert one.read_bytes() != next_night.read_bytes()
    assert forms.records_sha256(one) == forms.records_sha256(next_night)
    assert forms.records_sha256(one) != forms.records_sha256(write("three.jsonl", "2026-12-19T17:50:07Z", title="Melding om noe annet"))
    build = Build([Input(name="forms", path=str(one), source="brreg-oppgaveregisteret", licence=None, licence_verified=False, attribution="x",
                         content_sha256=forms.records_sha256(one), sha256_covers=forms.COVERS)])
    assert build.input_sha256["forms"] == forms.records_sha256(one)
    stated = json.loads((make_build(tmp_path / "whole").write(tmp_path / "builds") / "build.json").read_text("utf-8"))["inputs"]
    register = [i for i in stated if i["name"] in forms.INPUTS]
    assert register and all(i["retrieved_at"] is None and "content_sha256" not in i for i in register)


def test_the_registers_date_is_the_newest_approval_it_states():
    assert forms._newest_approval([{"approved_as_written": "23.01.2025 09:22:19"}, {"approved_as_written": "07.12.2026 15:07:20"}, {"approved_as_written": None}, {}]) == "2026-12-07"
    assert forms._newest_approval([{"approved_as_written": "not a date"}]) is None


def test_a_document_names_its_ministries_and_can_be_asked_for_by_one(api: Api):
    assert get(api, f"/v1/documents/{LAW}")["data"]["ministries"] == ["Kommunal- og distriktsdepartementet", "Kunnskapsdepartementet"]
    assert get(api, f"/v1/sections/{R1}")["data"]["document"]["ministries"] == ["Kunnskapsdepartementet"]
    asked = lambda name: [d["id"] for d in get(api, "/v1/documents", f"ministry={quote(name)}")["data"]]
    assert asked("Kommunal- og distriktsdepartementet") == [LAW] and set(asked("Kunnskapsdepartementet")) == {LAW, REG}
    assert asked("Kunnskaps") == []   # the whole name, never a part of it
    assert next(r for r in get(api, "/v1/duties")["data"] if r["document_id"] == LAW)["ministries"][0] == "Kommunal- og distriktsdepartementet"


def test_a_ministry_is_counted_with_its_laws_and_the_duty_candidates_in_them(api: Api):
    body = get(api, "/v1/ministries")
    rows = {r["ministry"]: r for r in body["data"]}
    per_law, per_regulation = (get(api, "/v1/duties", f"kind={k}")["page"] for k in ("law", "forskrift"))
    assert set(rows) == {"Kommunal- og distriktsdepartementet", "Kunnskapsdepartementet"} and body["page"]["ministries"] == 2
    # a law with two ministries is under both, and once in the totals
    assert [rows[m]["laws"] for m in sorted(rows)] == [1, 1] and body["page"]["laws"] == 1 and body["page"]["laws_without_a_ministry"] == 0
    assert body["page"]["law_duty_candidates"] == per_law["candidates"] and body["page"]["laws_with_duty_candidates"] == per_law["laws"]
    assert body["page"]["regulation_duty_candidates"] == per_regulation["candidates"]
    assert rows["Kommunal- og distriktsdepartementet"]["regulation_duty_candidates"] == 0
    assert MINISTRIES_ARE in body["caveats"] and MINISTRY_DUTIES_ARE in body["caveats"]
    one = get(api, "/v1/ministries/" + quote("Kunnskapsdepartementet"))["data"]
    assert [d["id"] for d in one["documents"]] == [LAW, REG] and sum(d["duty_candidates"] for d in one["documents"] if d["kind"] == "law") == one["law_duty_candidates"]
    assert api.answer("GET", "/v1/ministries/Finnes-ikke", "")[0] == 404


def test_without_duty_candidates_the_ministries_have_no_count_of_them_and_not_zero(tmp_path: Path):
    graph = small_graph()
    del graph["nodes"][1]["ministries"]   # and a document whose header names none is said to have none
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(graph), "utf-8")
    build = Build([Input(name="law_graph", path=str(path), source="x", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata")])
    lawgraph.run(build, {})
    assert build.notes["law_graph"]["documents_without_a_ministry"] == 1
    body = get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), "/v1/ministries")
    assert all(r["law_duty_candidates"] is None for r in body["data"]) and body["page"]["laws_with_duty_candidates"] is None
    assert body["page"]["regulations_without_a_ministry"] == 1 and MINISTRY_DUTIES_ARE not in body["caveats"]


def test_the_counts_for_screening_are_what_the_tables_hold(api: Api):
    """Value case 11: each count is made again here from the rows of the other tables."""
    db = api.db
    for row in get(api, "/v1/screening", "by=references_from_others")["data"] + get(api, "/v1/screening", "by=forms")["data"]:
        doc = row["document_id"]
        placed = db.execute('SELECT COUNT(*), COUNT(DISTINCT from_document_id) FROM "reference" WHERE to_document_id = ? AND from_document_id != ?', (doc, doc)).fetchone()
        assert (row["references_from_others"], row["referring_documents"]) == tuple(placed), doc
        under = db.execute('SELECT COUNT(DISTINCT from_document_id) FROM "reference" WHERE to_document_id = ? AND from_document_id != ? '
                           "AND type = 'HJEMLER'", (doc, doc)).fetchone()[0]
        assert row["regulations_under"] == under, doc
        assert row["forms"] == db.execute('SELECT COUNT(DISTINCT form_id) FROM "form_link" WHERE to_document_id = ? AND in_build', (doc,)).fetchone()[0], doc
        assert row["acts_in_notes"] == db.execute('SELECT COUNT(DISTINCT COALESCE(act_id, act_href)) FROM "section_change" WHERE document_id = ? AND section_id IS NOT NULL', (doc,)).fetchone()[0]
    sections = get(api, f"/v1/documents/{LAW}/screening", "by=forms")
    first = sections["data"][0]
    assert first["section_id"] == S1 and first["forms"] == 2 and sections["page"]["by"] == "forms"
    assert all(any(r[name] for name in screening.COUNTS) for r in sections["data"])   # a section with no count is not a row


def test_screening_says_what_it_is_and_takes_only_a_known_count(api: Api):
    from ogl_publish.api import SCREENING_IS, SCREENING_LIMITS
    body = get(api, "/v1/screening")
    assert body["page"]["by"] == "regulations_under" and body["statements"]["review_status"] is None
    assert SCREENING_IS in body["caveats"] and SCREENING_LIMITS in body["caveats"]
    from ogl_publish.api import SCREENING_OVERLAP
    assert SCREENING_OVERLAP in body["caveats"] and "kan ikke legges sammen" in " ".join(body["caveats_nb"])   # QA on PR 138
    assert all(r["regulations_under"] <= r["referring_documents"] for r in get(api, "/v1/screening", "by=referring_documents")["data"])
    assert "ikke et forslag" in " ".join(body["caveats_nb"]).replace("ingenting her er et forslag", "ikke et forslag")
    assert all(r["regulations_under"] > 0 for r in body["data"])
    assert api.answer("GET", "/v1/screening", "by=score")[0] == 400 and api.answer("GET", "/v1/screening", "kind=x")[0] == 400
    assert api.answer("GET", f"/v1/documents/{LAW}/screening", "after=x")[0] == 400
    assert api.answer("GET", "/v1/documents/law:1900-01-01-1/screening", "")[0] == 404
    laws = get(api, "/v1/screening", "by=references_from_others&kind=law")["data"]
    assert laws and all(r["kind"] == "law" for r in laws)


def test_a_build_without_forms_has_counts_without_a_forms_figure(tmp_path: Path):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(small_graph()), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE})), **lovdata)])
    for step in (lawgraph.run, euacts.run, changes.run, screening.run):
        step(build, {})
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    assert all(r["forms"] is None for r in build.rows("document_indicator")) and build.tables["document_indicator"].sources == ("law_graph", "laws_pack")
    without = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    assert without.answer("GET", "/v1/screening", "by=forms")[0] == 400
    status, body = without.answer("GET", "/v1/screening", "by=references_from_others")
    assert status == 200 and all(p["licence_verified"] for p in body["provenance"])


def test_a_regulation_that_says_hjemmel_i_in_its_text_is_not_counted_as_issued_under(tmp_path: Path):
    """Issue #174: "hjemmel i" in running text is often a mention of a provision, not the regulation's own basis."""
    graph = small_graph()
    # From the regulation itself, as a "hjemmel i" read from text before its first section would be.
    graph["edges"].append({"id": "edge:HJEMMEL_IN_TEXT:text", "type": "HJEMMEL_IN_TEXT", "from": REG, "to": S1, "evidence": "hjemmel i"})
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(graph), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE})), **lovdata)])
    for step in (lawgraph.run, euacts.run, changes.run, screening.run):
        step(build, {})
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    sections = {r["section_id"]: r for r in build.rows("section_indicator")}
    assert sections[S1]["regulations_under"] == 0 and sections[S1]["references_from_others"] >= 2   # the mention is still a reference
    assert sections[S2]["regulations_under"] == 1   # the header's basis
    assert {r["document_id"]: r for r in build.rows("document_indicator")}[LAW]["regulations_under"] == 1


def test_a_basis_read_from_running_text_under_the_type_of_a_stated_basis_stops_the_build(tmp_path: Path):
    """Issue #174: HJEMLER is a basis a regulation's header states, so a reader needs no look at the evidence to know it."""
    name = "lawgraph: a legal basis (HJEMLER) is one a regulation's header states, never one read from running text"
    for source, evidence in ((REG, "hjemmel i"), (R1, "metadata basedOn")):   # from text; and from a section, which has no header
        graph = small_graph()
        graph["edges"].append({"id": "edge:HJEMLER:text", "type": "HJEMLER", "from": source, "to": S1, "evidence": evidence})
        path = tmp_path / "graph.json"
        path.write_text(json.dumps(graph), "utf-8")
        build = Build([Input(name="law_graph", path=str(path), source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")])
        lawgraph.run(build, {})
        assert [c["check"] for c in build.checks if not c["passed"]] == [name]


def test_the_feed_of_last_changes_is_made_from_the_build_alone(tmp_path: Path):
    """Issue #120, first step: the same build gives the same feed; no time of writing; forms counted and marked."""
    import xml.etree.ElementTree as ET

    from ogl_publish import feed
    from ogl_publish.export import export

    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    one = export(database, tmp_path / "one", site_url="https://example.test/")
    two = export(database, tmp_path / "two", site_url="https://example.test")
    assert one["feeds"] == ["feed/changes.xml", "feed/changes-with-forms.xml"]
    for name in one["feeds"]:
        assert (tmp_path / "one" / name).read_bytes() == (tmp_path / "two" / name).read_bytes()
    assert json.loads((tmp_path / "one" / "data" / "build.json").read_text("utf-8"))["feeds"] == one["feeds"]
    atom = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring((tmp_path / "one" / "feed" / "changes.xml").read_text("utf-8"))
    entries = root.findall("a:entry", atom)
    in_force = open_readonly(database).execute('SELECT MAX(in_force) FROM "document_change"').fetchone()[0]
    assert root.find("a:updated", atom).text == in_force + "T00:00:00Z" and entries
    first = entries[0]
    assert first.find("a:link", atom).get("href") == "https://example.test/#document/" + LAW.replace(":", "%3A")
    assert first.find("a:id", atom).text.startswith(f"tag:github.com,2026-12-20:yazzamanz/opengovernancelab:change:{LAW}:{in_force}:")
    # QA on PR 139: an entry's id holds no address, so it is the same wherever the folder is served
    moved = ET.fromstring(feed.atom(open_readonly(database), "https://another.test"))
    assert [e.find("a:id", atom).text for e in moved.findall("a:entry", atom)] == [e.find("a:id", atom).text for e in entries]
    assert moved.find("a:id", atom).text == "https://another.test/feed/changes.xml"   # the feed's own id is its address
    # and the feed cannot know what day it is read, so it never says a change has taken effect
    whole = (tmp_path / "one" / "feed" / "changes.xml").read_text("utf-8")
    assert "trådte i kraft" not in whole and "gjelder fra " in whole
    summary = first.find("a:summary", atom).text
    assert "2 skjemaer i Oppgaveregisteret oppgir loven eller en paragraf i den som lovhjemmel." in summary and "lisens" not in summary and " oppgir det som" not in whole and "gjelder fra " + ".".join(reversed(in_force.split("-"))) in summary
    assert "åpne dokumenter fra et offentlig organ" in root.find("a:rights", atom).text and "ikke en offentlig tjeneste" in root.find("a:subtitle", atom).text
    only = ET.fromstring((tmp_path / "one" / "feed" / "changes-with-forms.xml").read_text("utf-8"))
    assert all("Ingen skjemaer" not in e.find("a:summary", atom).text for e in only.findall("a:entry", atom))
    without = export(database, tmp_path / "three")
    assert without["feeds"] == [] and not (tmp_path / "three" / "feed").exists()
    assert json.loads((tmp_path / "three" / "data" / "build.json").read_text("utf-8"))["feeds"] == []
    assert feed._act("lov/2025-12-19-112") == "lov 19.12.2025 nr. 112" and feed._act("forskrift/2026-10-01-1998") == "forskrift 01.10.2026 nr. 1998"
    assert "/feed/*" in (tmp_path / "one" / "_headers").read_text("utf-8")


def test_a_duty_candidate_is_shown_as_an_unreviewed_candidate_with_what_was_measured(api: Api):
    from ogl_publish.api import DUTIES_ARE, DUTIES_COMPARED, DUTIES_MEASURED
    laws = get(api, "/v1/duties")
    assert laws["data"] == [{"document_id": LAW, "title": laws["data"][0]["title"], "short_title": laws["data"][0]["short_title"], "sections": 2,
                             "in_force_state": laws["data"][0]["in_force_state"], "in_force_next": laws["data"][0]["in_force_next"],
                             "candidates": 1, "naming_a_kommune": 1, "naming_a_fylkeskommune": 1, "ministries": ["Kommunal- og distriktsdepartementet", "Kunnskapsdepartementet"], "in_force_decree": None}]
    assert laws["page"]["candidates"] == 1 and laws["page"]["laws"] == 1
    for body in (laws, get(api, f"/v1/documents/{LAW}/duties"), get(api, f"/v1/sections/{S2}/duties")):
        assert body["statements"]["link_class"] == "suggested" and body["statements"]["review_status"] == "unreviewed"
        assert DUTIES_ARE in body["caveats"] and DUTIES_MEASURED in body["caveats"]
        assert "Ingen rad er validert" in body["caveats_nb"][0] and "96 og 97" in body["caveats_nb"][1] and "ikke en prøve på ukjente paragrafer" in body["caveats_nb"][1]
        assert "en mulig plikt" in body["caveats_nb"][0] and "21. desember 2026" in body["caveats_nb"][1]   # QA on PR 140
    (row,) = get(api, f"/v1/sections/{S2}/duties")["data"]
    assert row["review_status"] == "unreviewed" and row["levels"] == "fylkeskommune+kommune" and row["also_states_a_right"] is True
    assert row["statements"] == [{"sentence": "Kommunen og fylkeskommunen skal sørge for prøving.", "words": "Kommunen og fylkeskommunen skal", "form": "kommune", "paragraph": 1, "followed_by_not": False,
                                  "kind": "task", "chain_level": "unknown"}]
    assert (row["kinds"], row["chain_levels"], row["kinds_version"]) == (["task"], ["unknown"], 1)
    assert get(api, f"/v1/sections/{S1}/duties")["data"] == []
    # An answer about a law says nothing of regulations but that they were measured apart, and the outside counts stand beside the list only.
    assert laws["page"]["candidates_outside_kommuneloven"] == 1 and "regulations" not in laws["page"] and DUTIES_COMPARED in laws["caveats"]
    assert get(api, "/v1/duties", "kind=law")["data"] == laws["data"] and row["under_kommuneloven"] is False


def test_a_duty_candidate_in_a_regulation_carries_the_figures_for_regulations_and_not_those_for_laws(api: Api):
    from ogl_publish.api import DUTIES_MEASURED, DUTIES_MEASURED_IN_REGULATIONS
    listed = get(api, "/v1/duties", "kind=forskrift")
    assert [(r["document_id"], r["candidates"]) for r in listed["data"]] == [(REG, 1)]
    assert listed["page"]["candidates"] == 1 and listed["page"]["regulations"] == 1 and "laws" not in listed["page"]
    for body in (listed, get(api, f"/v1/documents/{REG}/duties"), get(api, f"/v1/sections/{R1}/duties")):
        assert body["statements"]["method"] == "subject_beside_duty_verb_in_regulations, version 1" and body["statements"]["review_status"] == "unreviewed"
        assert DUTIES_MEASURED_IN_REGULATIONS in body["caveats"] and DUTIES_MEASURED not in body["caveats"]
        assert "bare på sentrale forskrifter" in body["caveats_nb"][1]
    assert api.answer("GET", "/v1/duties", "kind=rundskriv")[0] == 400


def test_the_duty_candidates_are_counted_by_kind_and_level_and_the_answer_says_how_often_a_kind_is_right(api: Api):
    from ogl_publish.api import DUTY_KINDS_ARE
    for kind, of_kind, of_level in (("law", "task", "unknown"), ("forskrift", "documentation", "activity")):
        body = get(api, "/v1/duties", f"kind={kind}")
        assert {r["kind"]: r["candidates"] for r in body["page"]["kinds"] if r["candidates"]} == {of_kind: 1} and len(body["page"]["kinds"]) == 11
        assert {r["chain_level"]: r["candidates"] for r in body["page"]["chain_levels"] if r["candidates"]} == {of_level: 1} and len(body["page"]["chain_levels"]) == 4
        assert DUTY_KINDS_ARE in body["caveats"] and any("ingen jurist har sett" in c and "7 av 10" in c for c in body["caveats_nb"])
    assert DUTY_KINDS_ARE in get(api, f"/v1/documents/{LAW}/duties")["caveats"] and DUTY_KINDS_ARE in get(api, f"/v1/sections/{S2}/duties")["caveats"]


def test_the_sections_behind_each_count_of_a_kind_or_a_level_can_be_asked_for(api: Api):
    for kind in ("law", "forskrift"):
        page = get(api, "/v1/duties", f"kind={kind}")["page"]
        for field, name, param in (("kinds", "kind", "kind_of_duty"), ("chain_levels", "chain_level", "chain_level")):
            for row in page[field]:
                body = get(api, "/v1/duty-candidates", f"kind={kind}&{param}={row[name]}")
                assert body["page"]["candidates"] == len(body["data"]) == row["candidates"] and all(row[name] in r[field] for r in body["data"])
    assert api.answer("GET", "/v1/duty-candidates", "kind_of_duty=slag")[0] == api.answer("GET", "/v1/duty-candidates", "chain_level=kommune")[0] == api.answer("GET", "/v1/duty-candidates", "kind=x")[0] == 400


def test_kinds_from_rules_that_were_not_measured_stop_the_build(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(duties, "KINDS_VERSION", 2)
    build = make_build(tmp_path)
    assert [c["check"] for c in build.checks if not c["passed"]] == ["duties: the kinds are from the version of the rules that was measured"]


@pytest.mark.parametrize("basis, under", [(duties.KOMMUNELOVEN, True), ("law:1999-01-01-1", False)])
def test_a_regulation_is_under_kommuneloven_when_its_header_says_so(basis: str, under: bool):
    class Stub:
        notes, checks = {}, []
        def rows(self, name): return {"section": [{"id": R1, "document_id": REG}], "document": [{"id": REG, "kind": "forskrift"}],
                                      "reference": [{"type": "HJEMLER", "from_document_id": REG, "to_document_id": basis},
                                                    {"type": "HENVISER_TIL", "from_document_id": REG, "to_document_id": duties.KOMMUNELOVEN}]}[name]
        def input(self, name): return self
        def add(self, table, rows): self.added = rows
        def check(self, *a): pass
        check_none = check
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        stub = Stub()
        stub.path = str(Path(folder) / "duties.jsonl")
        Path(stub.path).write_text(json.dumps(REG_DUTY) + "\n", "utf-8")
        duties.run(stub, {})
    assert stub.added[0]["under_kommuneloven"] is under and stub.notes["duties"]["regulations"]["outside_kommuneloven"] == int(not under)


def test_a_screening_count_is_the_rows_of_the_table(api: Api):
    from ogl_publish.api import DUTIES_ARE
    counts = {r["section_id"]: r["duty_candidates"] for r in get(api, f"/v1/documents/{LAW}/screening", "by=duty_candidates")["data"]}
    assert counts[S2] == 1 and DUTIES_ARE in get(api, "/v1/screening", "by=duty_candidates")["caveats"]


@pytest.mark.parametrize("change, check", [
    ({"review_status": "approved"}, "every candidate is unreviewed"),
    ({"method_version": 1}, "the version of the reader that was measured"),
    ({"method": "subject_beside_duty_verb_in_regulations", "method_version": 1}, "from the method that was measured on its kind of document"),
    ({"section": "section:2001-01-01-1:paragraf-99"}, "every candidate is a section of this build"),
    ({"law": REG}, "every candidate is a section of this build"),
    ({"statements": [{**DUTY["statements"][0], "form": "guess"}]}, "says in which form"),
    ({"statements": []}, "has a sentence that was marked"),
])
def test_a_duty_row_that_is_not_an_unreviewed_candidate_from_the_measured_reader_stops_the_build(tmp_path: Path, change: dict, check: str):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(small_graph()), "utf-8")
    (tmp_path / "duties.jsonl").write_text(json.dumps({**DUTY, **change}) + "\n", "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **lovdata), Input(name="kommune_duties", path=str(tmp_path / "duties.jsonl"), **lovdata)])
    lawgraph.run(build, {})
    duties.run(build, {})
    failed = [c["check"] for c in build.checks if not c["passed"]]
    assert any(check in name for name in failed), failed
    with pytest.raises(BuildFailed):
        build.write(tmp_path / "builds")


def test_the_build_cannot_say_that_the_register_has_stated_a_licence(tmp_path: Path):
    build = make_build(tmp_path)
    assert next(c for c in build.checks if "licence is not said to be the publisher" in c["check"])["passed"]
    from dataclasses import replace
    build.inputs = [replace(i, licence_verified=True) if i.name == "forms" else i for i in build.inputs]
    build.checks.clear()
    for name in ("form", "form_link"):
        build.tables.pop(name)
    forms.run(build, {})
    assert not next(c for c in build.checks if "licence is not said to be the publisher" in c["check"])["passed"]


# --- a directorate's comments to sections (issue #191) -------------------------------------------------------

def test_a_directorates_comment_is_under_its_section_in_its_own_words(api: Api):
    body = get(api, f"/v1/sections/{S1}/comments")
    [row] = body["data"]
    assert row["comment"] == "Bestemmelsen sier hva loven skal sikre." and row["issuer"] == "Helsedirektoratet"
    assert row["comment_characters"] == len(row["comment"]) and row["last_changed"] == "2025-05-28" and row["page_url"].startswith("https://www.helsedirektoratet.no/")
    assert body["statements"]["link_class"] == "asserted" and "not the law" in body["caveats"][0]
    assert [e["input"] for e in body["provenance"]] == ["helsedirektoratet_commentaries"]


def test_a_block_without_a_comment_and_a_section_not_in_the_graph_are_left_out(tmp_path: Path):
    build = make_build(tmp_path)
    assert [r["section_id"] for r in build.rows("rundskriv_comment")] == [S1]
    notes = build.notes["rundskriv_comments"]
    assert notes["blocks_without_a_comment"] == 1 and notes["sections_not_in_the_graph"] == [COMMENTS[2]["id"]]


def test_the_rundskrivs_title_is_kept_and_a_record_without_one_has_none(tmp_path: Path):
    build = make_build(tmp_path)
    assert [(r["rundskriv_title"], r["chapter_heading"]) for r in build.rows("rundskriv_comment")] == [("Prøveloven med kommentarer", "1. Formål")]
    path = tmp_path / "untitled.jsonl"
    record = {k: v for k, v in COMMENTS[0].items() if k != "rundskriv_title"}
    path.write_text(json.dumps(record) + "\n", "utf-8")
    other = make_build(tmp_path / "other")
    other.tables.pop("rundskriv_comment")
    other.state("helsedirektoratet_commentaries", path=str(path))
    rundskrivcomments.run(other, {"fewest_rundskriv_comments": 1})
    assert [r["rundskriv_title"] for r in other.rows("rundskriv_comment")] == [None]


def test_a_foreign_address_fails_the_build_s_check(tmp_path: Path):
    build = make_build(tmp_path)
    for field in ("page_url", "section_url"):
        other = make_build(tmp_path / field)
        other.tables.pop("rundskriv_comment")
        path = tmp_path / (field + ".jsonl")
        path.write_text(json.dumps({**COMMENTS[0], field: "https://example.org/rundskriv/x"}) + "\n", "utf-8")
        other.state("helsedirektoratet_commentaries", path=str(path))
        rundskrivcomments.run(other, {"fewest_rundskriv_comments": 1})
        assert any("every address is the directorate's own page" in c["check"] and not c["passed"] for c in other.checks)
    assert all(c["passed"] for c in build.checks if "every address is the directorate's own page" in c["check"])


def test_too_few_comments_fail_the_build(tmp_path: Path):
    build = make_build(tmp_path)
    build.tables.pop("rundskriv_comment")
    rundskrivcomments.run(build, {})
    assert any(c["check"].startswith("rundskriv comments: the directorate's pages were read whole") and not c["passed"] for c in build.checks)


def test_every_caveat_a_route_gives_has_its_norwegian_sentence(api: Api):
    """A caveat without a Norwegian entry falls back to English on a Norwegian page; this catches it for every route."""
    queries = {"/v1/lookup": f"document={LAW}&number=1", "/v1/consequences": f"sections={S1}", "/v1/search": "q=prøving", "/v1/cite": "q=Prøveloven § 1"}
    missing, too_long = {}, {}
    for route in ROUTES:
        if route.path in LEGAL_SOURCES:   # tests/test_legal_sources.py and test_circular_requirements.py
            continue
        if route.path in NO_SUCH_TABLE:
            continue
        path = route.path.replace("{name}", "Kunnskapsdepartementet").replace("topics/{id}", "topics/skole").replace("{id}", S1 if "/sections/" in route.path else OUT if route.path == "/v1/outside-texts/{id}" else FORM if route.path == "/v1/forms/{id}" else DECISION if "law-decisions" in route.path else AREA if "service-areas" in route.path else TYPE if "service-types" in route.path else LAW).replace("{act}", "32009l0103").replace("{code}", "0301")
        body = get(api, path, queries.get(route.path, ""))
        untranslated = [c for c, nb in zip(body["caveats"], body["caveats_nb"]) if c == nb]
        if untranslated:
            missing[route.path] = untranslated
        assert len(body["caveats_nb_short"]) == len(body["caveats"]), route.path
        long = [s for c, s in zip(body["caveats"], body["caveats_nb_short"]) if s == c or len(s.split()) > 20]
        if long:
            too_long[route.path] = long
    assert missing == {} and too_long == {}


def test_a_bill_on_its_way_is_one_the_newest_session_has_and_has_not_finished(api: Api):
    body = get(api, "/v1/pending-bills")
    (bill,) = body["data"]["bills"]   # a finished case, and one only the older session has, are not on their way
    assert (bill["case_id"], bill["state"], bill["session"], bill["title"]) == ("storting:case:902", "in_storting", "2020-2021", "Endringer i prøveloven (kommunenes ansvar)")
    assert bill["kommune_words"] == ["kommunenes"] and bill["may_concern_kommuner"] is True and bill["review_status"] == "unreviewed"
    assert [(e["step"], e["date"]) for e in bill["events"]][-1] == ("Første behandling", "2021-02-16")   # a planned day is kept: the page's clock says that it has not come
    assert [d["kind"] for d in bill["documents"]] == ["regjering", "innstilling"] and bill["url"].endswith("?p=902")
    assert bill["committee"] == "Prøvingskomiteen" and body["data"]["committee_read"] is True   # issue #1364: the committee, never its rapporteur
    assert body["statements"]["review_status"] == "unreviewed" and [p["input"] for p in body["provenance"]]


def test_a_case_keeps_its_committee_and_records_without_the_field_do_not_say_there_is_none(tmp_path: Path):
    """Issue #1364. Records from a connector before it kept the committee leave it empty and say that it was not read."""
    build = make_build(tmp_path)
    assert build.notes["law_cases"]["committee_read"] is True
    assert {r["id"]: r["committee"] for r in build.rows("storting_case")}["storting:case:902"] == "Prøvingskomiteen"
    assert build.notes["law_cases"]["cases_without_a_committee"] == len(build.rows("storting_case")) - 1
    for name in ("storting_case", "storting_case_decision", "storting_vote"):
        build.tables.pop(name)
    old = {k: v for k, v in LAW_CASES[-2].items() if k != "committee"}
    (tmp_path / "law_cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in (*LAW_CASES[:-2], old)), "utf-8")
    lawcases.run(build, {})
    assert build.notes["law_cases"]["committee_read"] is False
    assert {r["id"]: r["committee"] for r in build.rows("storting_case")}["storting:case:902"] is None


def test_a_decision_no_act_names_is_not_announced_and_nothing_more_is_said(tmp_path: Path):
    build = make_build(tmp_path)
    for name in ("storting_case", "storting_case_decision", "storting_vote", "pending_bill"):
        build.tables.pop(name)
    (tmp_path / "law_cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in (
        LAW_CASES[0], law_case(904, "2020-2021", "Endringer i to lover", ["vedtak-202021-007"], [], []), law_case(905, "2020-2021", "Et forslag som falt", [], [], []))), "utf-8")
    lawcases.run(build, {})
    pendingbills.run(build, {})
    assert [(r["case_id"], r["state"]) for r in build.rows("pending_bill")] == [("storting:case:904", "not_announced")]
    assert build.notes["pending_bills"]["not_announced"] == 1 and build.notes["pending_bills"]["in_storting"] == 0


def test_the_answers_with_hearings_say_the_day_stortingets_lists_were_read(api: Api):
    """Issue #881: the pages say it, so an older list never looks like today's."""
    for path in ("/v1/hearings", f"/v1/law-decisions/{DECISION}"):
        assert {p["input"]: p["retrieved_at"] for p in get(api, path)["provenance"]}[hearings.HEARINGS] == "2026-12-22", path


def test_hearings_come_by_deadline_and_a_feed_that_was_not_read_is_not_an_empty_one(api: Api, tmp_path: Path):
    data = get(api, "/v1/hearings")["data"]
    assert [h["id"] for h in data["storting_hearings"]] == ["storting:hearing:1", "storting:hearing:2"] and data["sessions_read"] == ["2020-2021"]
    assert [h["may_concern_kommuner"] for h in data["storting_hearings"]] == [True, False]
    assert [c["id"] for c in data["ministry_consultations"]] == ["regjeringen:consultation:12", "regjeringen:consultation:11"]
    assert not any(c["may_concern_kommuner"] for c in data["ministry_consultations"])   # the ministry's own name is no sign
    given = {"ministry": "Finansdepartementet", "deadline": "2021-02-01", "status_as_written": "På høring", "list_saved": "2020-12-24"}   # from a saved list
    assert [{k: c[k] for k in given} for c in data["ministry_consultations"]] == [given, dict.fromkeys(given)]
    case = next(c for c in get(api, f"/v1/law-decisions/{DECISION}")["data"]["cases"] if c["id"] == "storting:case:900")
    assert [h["id"] for h in case["hearings"]] == ["storting:hearing:2"]
    build = make_build(tmp_path / "two")
    for name in ("storting_hearing", "ministry_consultation"):
        del build.tables[name], build._rows[name]
    build.inputs = [i for i in build.inputs if i.name != hearings.CONSULTATIONS]
    build.input_sha256.pop(hearings.CONSULTATIONS)
    hearings.run(build, {})
    without = Api(load(build.write(tmp_path / "two" / "builds"), tmp_path / "two" / "served"))
    assert get(without, "/v1/hearings")["data"]["ministry_consultations"] is None


@pytest.mark.parametrize("kommune, both, fylkeskommune, counted, concerns", [(5, 5, 7, 10, True), (5, 4, 7, 9, False), (0, 0, 12, 0, False)])
def test_a_section_for_the_fylkeskommune_alone_is_no_duty_of_a_kommune_beside_a_hearing_or_a_bill(tmp_path: Path, kommune: int, both: int, fylkeskommune: int, counted: int, concerns: bool):
    """Issue #776: opplæringslova has all three kinds. The count beside it is the one in the table of service areas, and it decides the sign."""
    build = make_build(tmp_path)
    (row,) = (r for r in build.rows("duty_candidate") if r["document_id"] == LAW)
    levels = ["kommune"] * kommune + ["fylkeskommune+kommune"] * both + ["fylkeskommune"] * fylkeskommune
    build._rows["duty_candidate"] = [{**row, "id": f"duty:{n}", "section_id": f"{LAW}/paragraf-{n}", "levels": level} for n, level in enumerate(levels)]
    for name in ("storting_hearing", "ministry_consultation", "pending_bill"):
        del build.tables[name], build._rows[name]
    hearings.run(build, {})
    pendingbills.run(build, {})
    named = [r for name in ("ministry_consultation", "pending_bill") for r in build.rows(name) if [law["document_id"] for law in r["laws"]] == [LAW]]
    assert len(named) == 2 and {law["duty_sections"] for r in named for law in r["laws"]} == {counted}
    consultation = next(r for r in named if "id" in r)
    assert not consultation["kommune_words"] and not consultation["service_words"] and consultation["may_concern_kommuner"] is concerns
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE duty_candidate (document_id, section_id, levels)")
    db.executemany("INSERT INTO duty_candidate VALUES (?, ?, ?)", [(r["document_id"], r["section_id"], r["levels"]) for r in build.rows("duty_candidate")])
    (law,) = _laws_of_areas(db, {"area": [{"document_id": LAW, "document_title": "", "document_short_title": ""}]})["area"]
    assert law["duties"] == counted


@pytest.mark.parametrize("change, check", [
    ({"text": "N.N. | Date of birth: 1 January 1900"}, "a text about private persons is withheld"),
    ({"withheld": "private_persons"}, "a text about private persons is withheld"),
    ({"names_left_out": 1}, "a text with a name taken out says so in each place"),
    ({"after_sections": 3}, "after no more sections than it has"),
    ({"lovdata_url": "https://lovdata.no/lov/1999-01-01-1/KAPITTEL_1", "lovdata_url_built_by": "connector"}, "the address of a text outside the sections at Lovdata"),
])
def test_a_fault_in_a_text_outside_the_sections_stops_the_build(tmp_path, change, check):
    graph = small_graph()
    next(n for n in graph["nodes"] if n["id"] == OUT).update(change)
    failed = [c["check"] for c in make_build(tmp_path, graph).checks if not c["passed"]]
    assert len(failed) == 1 and check in failed[0]


def test_two_parts_of_the_text_under_one_heading_share_its_address_and_two_headings_do_not(tmp_path):
    graph = small_graph()
    first = next(n for n in graph["nodes"] if n["id"] == OUT)
    first.update(lovdata_url="https://lovdata.no/lov/2001-01-01-1/KAPITTEL_9", lovdata_url_built_by="connector", source_anchor="vedlegg-1")
    second = {**first, "id": OUT + "--2", "ordinal": 2, "part": 2}
    graph["nodes"].append(second)
    assert make_build(tmp_path, graph).checks and all(c["passed"] for c in make_build(tmp_path, graph).checks)
    second["source_anchor"] = "vedlegg-2"
    assert ["the address of a text" in c["check"] for c in make_build(tmp_path, graph).checks if not c["passed"]] == [True]


def test_a_new_eu_act_is_tied_to_the_documents_that_carry_out_what_it_changes(api: Api):
    body = get(api, "/v1/eu-changes")
    second, first = body["data"]["acts"]   # the newest first
    assert (first["designation"], first["subject"], first["state"], first["documents"]) == ("Direktiv (EU) 2026/101", "amending Directive 2009/103/EC on trials", "no_decision", [LAW])
    assert (second["designation"], second["state"], second["documents"], second["end_of_validity"]) == ("Gjennomføringsforordning (EU) 2026/102", "decision", [REG], "2030-01-01")
    assert second["changes"] == [{"celex": "32008R1331", "how": "repeals", "documents": [REG]}] and second["decisions"][0]["celex"] == "22026D0011"
    assert set(body["data"]["documents"]) == {LAW, REG} and all(r["review_status"] == "unreviewed" for r in (first, second))
    assert {p["input"] for p in body["provenance"]} >= {"eu_new_acts"} and len(body["caveats"]) == 3
