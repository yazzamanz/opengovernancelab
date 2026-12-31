"""A citation such as "matloven § 8-1" goes to the section (issue #223), and "kommuneloven kapittel 20" to the chapter (issue #323).

The route /v1/cite reads a query as a document's name or id, the sign § and a section number, against the titles, short
titles and ids already in the build. The page's static reader gives the same answer from the exported files, and the
search view puts the section above the word hits.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlencode

import pytest

from ogl_ontology.ids.citation import chapter_number, read_citations
from ogl_publish.api import SHARED_CHAPTER, SHARED_NUMBER, Api
from ogl_publish.export import export
from ogl_publish.store import load

import test_publish
from test_publish import make_build, small_graph
from test_portal_reader import run_reader
from test_ontology_ids import DIBK_WORDINGS

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")

# Titles, short titles and ids as Lovdata's pack gives them (gjeldende-lover, 21 Dec 2026). Folketrygdloven stands in for the issue's
# matloven: the same shapes ("Matloven – matl", "Lov om ... (matloven)"), and a law from before 2001 needs no row from Lovtidend in the test build.
FTRL, FVL, FVL_REG = "law:1997-02-28-19", "law:1967-02-10-0", "forskrift:2006-12-15-1456"
S81, S81A, S82 = "section:1997-02-28-19:kapittel-8-paragraf-8-1", "section:1997-02-28-19:kapittel-8-paragraf-8-1a", "section:1997-02-28-19:kapittel-8-paragraf-8-2"
TEK, TEK_CHANGE, GRL, FTRL_DELEG = "forskrift:2017-06-19-840", "forskrift:2026-12-15-2880", "law:1814-05-17-0", "forskrift:1997-03-14-220"
F28, R1A, R1B = "section:1967-02-10-0:paragraf-28", "section:2006-12-15-1456:del-1-paragraf-1", "section:2006-12-15-1456:del-2-paragraf-1"
KAP8, KAP11, KAP11A, KAP12, KAP12_I = ("chapter:1997-02-28-19:" + key for key in ("kapittel-8", "kapittel-4-kapittel-7", "kapittel-4-kapittel-8", "kapittel-4-kapittel-9",
                                                                                 "kapittel-4-kapittel-9-kapittel-1"))
S111, S11A1, S121 = "section:1997-02-28-19:kapittel-11-paragraf-1", "section:1997-02-28-19:kapittel-11a-paragraf-1", "section:1997-02-28-19:kapittel-12-paragraf-1"
SAK, SAK_CHANGE, VEGL, PBRL = "forskrift:2010-03-26-488", "forskrift:2026-12-15-2879", "law:1963-06-21-23", "law:1999-07-02-63"
BOAT, BOAT1, BOAT_KAP = "forskrift:1997-12-12-1295", "section:1997-12-12-1295:paragraf-1", "chapter:1997-12-12-1295:kapittel-1"


def citation_graph() -> dict:
    graph = small_graph()
    nodes = graph["nodes"]
    nodes += [
        {"id": FTRL, "type": "law", "title": "Lov om folketrygd (folketrygdloven)", "short_title": "Folketrygdloven – ftrl",
         "eli": "https://lovdata.no/eli/lov/1997/02/28/19", "lov_id": "1997-02-28-19"},
        {"id": FVL, "type": "law", "title": "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "short_title": "Forvaltningsloven – fvl",
         "eli": "https://lovdata.no/eli/lov/1967/02/10", "lov_id": "1967-02-10-0"},
        {"id": FVL_REG, "type": "forskrift", "title": "Forskrift til forvaltningsloven (forvaltningslovforskriften)", "short_title": "Forvaltningslovforskriften",
         "eli": "https://lovdata.no/eli/forskrift/2006/12/15/1456", "lov_id": "2006-12-15-1456"},
        {"id": "chapter:1997-02-28-19:kapittel-8", "type": "chapter", "law_id": FTRL, "number": "8", "title": "Sykepenger"},
        {"id": "chapter:1967-02-10-0:kapVI", "type": "chapter", "law_id": FVL, "number": "VI", "title": "Kapittel VI. Om klage og omgjøring"},
        {"id": "chapter:2006-12-15-1456:del-1", "type": "chapter", "law_id": FVL_REG, "number": "1", "title": "Del 1"},
        {"id": "chapter:2006-12-15-1456:del-2", "type": "chapter", "law_id": FVL_REG, "number": "2", "title": "Del 2"},
        {"id": S81, "type": "section", "law_id": FTRL, "chapter_id": "chapter:1997-02-28-19:kapittel-8", "number": "8-1", "title": "Formål",
         "status": "in_force"},
        {"id": S81A, "type": "section", "law_id": FTRL, "chapter_id": "chapter:1997-02-28-19:kapittel-8", "number": "8-1a", "title": "Særlige regler", "status": "in_force"},
        {"id": S82, "type": "section", "law_id": FTRL, "chapter_id": "chapter:1997-02-28-19:kapittel-8", "number": "8-2", "title": "Opptjeningstid", "status": "in_force"},
        {"id": F28, "type": "section", "law_id": FVL, "chapter_id": "chapter:1967-02-10-0:kapVI", "number": "28", "title": "Vedtak som kan påklages",
         "status": "in_force"},
        {"id": R1A, "type": "section", "law_id": FVL_REG, "chapter_id": "chapter:2006-12-15-1456:del-1", "number": "1", "title": "Virkeområde", "status": "in_force"},
        {"id": R1B, "type": "section", "law_id": FVL_REG, "chapter_id": "chapter:2006-12-15-1456:del-2", "number": "1", "title": "Formål", "status": "in_force"},
        # A short title with a bracket, and an amending regulation that carries the same bracket (both as in the pack of 21 Dec 2026).
        {"id": TEK, "type": "forskrift", "title": "Forskrift om tekniske krav til byggverk (Byggteknisk forskrift)", "short_title": "Byggteknisk forskrift (TEK17)",
         "eli": "https://lovdata.no/eli/forskrift/2017/06/19/840", "lov_id": "2017-06-19-840"},
        {"id": TEK_CHANGE, "type": "forskrift", "title": "Forskrift om endring i forskrift om tekniske krav til byggverk (Byggteknisk forskrift)",
         "short_title": "Endr. i Byggteknisk forskrift (TEK17)", "eli": "https://lovdata.no/eli/forskrift/2026/12/15/2880", "lov_id": "2026-12-15-2880"},
        {"id": GRL, "type": "law", "title": "Kongeriket Norges Grunnlov", "short_title": "Grunnloven (bokmål) – Grl.", "eli": "https://lovdata.no/eli/lov/1814/05/17",
         "lov_id": "1814-05-17-0"},
        # A regulation whose title ends with a law's name in brackets: a citation of the law does not land here.
        {"id": FTRL_DELEG, "type": "forskrift", "title": "Delegering av myndighet etter lov om folketrygd (folketrygdloven)", "short_title": "Delegering etter folketrygdloven",
         "eli": "https://lovdata.no/eli/forskrift/1997/03/14/220", "lov_id": "1997-03-14-220"},
        {"id": "chapter:2017-06-19-840:kapittel-12", "type": "chapter", "law_id": TEK, "number": "12", "title": "Planløsning"},
        {"id": "chapter:2026-12-15-2880:0", "type": "chapter", "law_id": TEK_CHANGE, "number": "0", "title": "Uten kapittel"},
        {"id": "chapter:1814-05-17-0:kapittel-5", "type": "chapter", "law_id": GRL, "number": "E", "title": "Almindelige Bestemmelser"},
        {"id": "chapter:1997-03-14-220:0", "type": "chapter", "law_id": FTRL_DELEG, "number": "0", "title": "Uten kapittel"},
        {"id": "section:2017-06-19-840:kapittel-12-paragraf-2", "type": "section", "law_id": TEK, "chapter_id": "chapter:2017-06-19-840:kapittel-12",
         "number": "12-2", "title": "Krav om tilgjengelig boenhet", "status": "in_force"},
        {"id": "section:2026-12-15-2880:i", "type": "section", "law_id": TEK_CHANGE, "chapter_id": "chapter:2026-12-15-2880:0", "number": "I", "title": None,
         "status": "in_force"},
        {"id": "section:1814-05-17-0:kapittel-5-paragraf-9", "type": "section", "law_id": GRL, "chapter_id": "chapter:1814-05-17-0:kapittel-5", "number": "100",
         "title": "§ 100", "status": "in_force"},
        {"id": "section:1997-03-14-220:paragraf-1", "type": "section", "law_id": FTRL_DELEG, "chapter_id": "chapter:1997-03-14-220:0", "number": "8-1",
         "title": "Delegering", "status": "in_force"},
    ]
    # Chapters as the graph has them: a letter in the number, a heading with a Roman number inside a chapter, and a part
    # Lovdata names "kapII" that is no chapter. A regulation whose own title holds "kapittel II" (issue #323).
    nodes += [
        {"id": KAP11, "type": "chapter", "law_id": FTRL, "number": "11", "title": "Arbeidsavklaringspenger"},
        {"id": KAP11A, "type": "chapter", "law_id": FTRL, "number": "11A", "title": "Kapittel 11 A. Tilleggsstønader"},
        {"id": KAP12, "type": "chapter", "law_id": FTRL, "number": "12", "title": "Uføretrygd"},
        {"id": KAP12_I, "type": "chapter", "law_id": FTRL, "number": "I", "title": "I. Generelle bestemmelser", "parent_chapter_id": KAP12},
        {"id": S111, "type": "section", "law_id": FTRL, "chapter_id": KAP11, "number": "11-1", "title": "Formål", "status": "in_force"},
        {"id": S11A1, "type": "section", "law_id": FTRL, "chapter_id": KAP11A, "number": "11A-1", "title": "Formål", "status": "in_force"},
        {"id": S121, "type": "section", "law_id": FTRL, "chapter_id": KAP12_I, "number": "12-1", "title": "Formål", "status": "in_force"},
        {"id": BOAT, "type": "forskrift", "title": "Ikrafttredelse av kapittel II i lov 19. august 1994 nr. 57 om registrering av fritids- og småbåter. Delegering av myndighet.",
         "short_title": "Ikrafttr. av småbåtregisterloven kapittel II", "eli": "https://lovdata.no/eli/forskrift/1997/12/12/1295", "lov_id": "1997-12-12-1295"},
        {"id": BOAT_KAP, "type": "chapter", "law_id": BOAT, "number": "kapII", "title": "II"},
        {"id": BOAT1, "type": "section", "law_id": BOAT, "chapter_id": BOAT_KAP, "number": "1", "title": "Ikrafttredelse", "status": "in_force"},
    ]
    # SAK10 with the act that amends it, and two laws whose names are written in more than one way (issue #339).
    for doc, kind, title, short, chapter, name, number in (
        (SAK, "forskrift", "Forskrift om byggesak (byggesaksforskriften)", "Byggesaksforskriften (SAK 10)", "6", "Søknad om tillatelse", "6-2"),
        (SAK_CHANGE, "forskrift", "Forskrift om endring i forskrift om byggesak (byggesaksforskriften)", "Endr. i byggesaksforskriften (SAK 10)", "6", "Endringer", "6-2"),
        (VEGL, "law", "Lov om vegar (veglova)", "Veglova – vegl", "5", "Byggegrenser", "29"),
        (PBRL, "law", "Lov om pasient- og brukerrettigheter (pasient- og brukerrettighetsloven)", "Pasient- og brukerrettighetsloven – pbrl", "2", "Rett til helsehjelp", "2-1"),
    ):
        lov_id = doc.partition(":")[2]
        path, eli = "lov" if kind == "law" else "forskrift", lov_id.split("-")
        nodes += [{"id": doc, "type": kind, "title": title, "short_title": short, "eli": f"https://lovdata.no/eli/{path}/{'/'.join(eli)}", "lov_id": lov_id},
                  {"id": f"chapter:{lov_id}:kapittel-{chapter}", "type": "chapter", "law_id": doc, "number": chapter, "title": name},
                  {"id": f"section:{lov_id}:paragraf-{number}", "type": "section", "law_id": doc, "chapter_id": f"chapter:{lov_id}:kapittel-{chapter}",
                   "number": number, "title": name, "status": "in_force"}]
    for sid in (S81, S81A, S82, F28, R1A, R1B):  # word search finds "folketrygdloven" and "§ 8-1" in other sections, as in the report on the live site
        nodes.append({"id": f"paragraph:{sid}:1", "type": "paragraph", "section_id": sid, "ordinal": 1, "text": "Se folketrygdloven § 8-1 og forvaltningsloven § 28."})
    return graph


@pytest.fixture(scope="module")
def both(tmp_path_factory) -> tuple[Path, Api]:
    tmp = tmp_path_factory.mktemp("cite")
    database = load(make_build(tmp, citation_graph()).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


def cite(api: Api, q: str) -> dict:
    status, body = api.answer("GET", "/v1/cite", urlencode({"q": q}))
    assert status == 200, body
    return body


def ids(body: dict) -> list[str]:
    return [s["id"] for s in body["data"]["sections"]]


@pytest.mark.parametrize("q", ["folketrygdloven § 8-1", "ftrl. § 8-1", "LOV-1997-02-28-19 § 8-1", "Folketrygdloven §8-1", "folketrygdlovens § 8-1", "FTRL § 8-1 annet ledd",
                               "Lov om folketrygd (folketrygdloven) § 8-1", "  folketrygdloven ,  §  8-1. "])
def test_the_issues_citations_each_name_the_section(both, q):
    body = cite(both[1], q)
    assert ids(body) == [S81], q
    assert [d["id"] for d in body["data"]["documents"]] == [FTRL]
    section = body["data"]["sections"][0]
    assert (section["document_title"], section["document_short_title"], section["number"], section["title"], section["status"]) == \
        ("Lov om folketrygd (folketrygdloven)", "Folketrygdloven – ftrl", "8-1", "Formål", "in_force")


def test_a_letter_after_the_number_is_part_of_it_and_a_word_is_not(both):
    api = both[1]
    assert ids(cite(api, "ftrl. § 8-1 a")) == [S81A] and ids(cite(api, "ftrl. § 8-1a")) == [S81A]
    assert ids(cite(api, "ftrl. § 8-1 annet ledd")) == [S81]


def test_a_list_point_gives_the_section_it_stands_in(both):
    """"§ 8-1 a)" is point a in § 8-1, also where the law has a § 8-1a (issue #350)."""
    api = both[1]
    for q in ("ftrl. § 8-1 a)", "ftrl. 8-1 a)", "ftrl. § 8.1 a)", "ftrl. § 8-1, a)", "ftrl. § 8-1 første ledd a)", "ftrl. § 8-1 bokstav a)"):
        assert only(api, q) == ([FTRL], ["8-1"], []) and ids(cite(api, q)) == [S81], q
    assert only(api, "ftrl. § 8-1 L.2") == ([FTRL], ["8-1"], ["L.2"])
    assert only(api, "ftrl. §§ 8-1 a) og 8-2") == ([FTRL], ["8-1", "8-2"], [])


def test_a_statute_without_a_number_is_found_by_the_id_lovdata_writes(both):
    api = both[1]
    assert ids(cite(api, "LOV-1967-02-10 § 28")) == [F28]
    assert ids(cite(api, "LOV-1967-02-10-0 § 28")) == [F28]
    assert ids(cite(api, "fvl. § 28")) == [F28] and ids(cite(api, "forvaltningsloven § 28")) == [F28]
    assert ids(cite(api, "FOR-1967-02-10 § 28")) == []  # the prefix says which kind; a law is not a regulation


def test_the_documents_own_short_name_comes_before_a_name_read_from_a_title(both):
    api = both[1]
    # The delegating regulation's title ends "(folketrygdloven)" and it has a § 8-1, but the law's own short title wins.
    assert [d["id"] for d in cite(api, "folketrygdloven § 8-1")["data"]["documents"]] == [FTRL]
    # The code in the bracket is the regulation's own name, and not the name of the act that amends it (issue #339).
    tek = cite(api, "TEK17 § 12-2")["data"]
    assert [d["id"] for d in tek["documents"]] == [TEK] and ids({"data": tek}) == ["section:2017-06-19-840:kapittel-12-paragraf-2"]
    assert [d["id"] for d in cite(api, "Byggteknisk forskrift § 12-2")["data"]["documents"]] == [TEK]   # the short title without its bracket
    # "Grunnloven (bokmål) – Grl.": the name without its bracket, and the abbreviation with its full stop.
    assert ids(cite(api, "Grunnloven § 100")) == ids(cite(api, "Grl. § 100")) == ["section:1814-05-17-0:kapittel-5-paragraf-9"]
    assert ids(cite(api, "LOV-1814-05-17 § 100")) == ["section:1814-05-17-0:kapittel-5-paragraf-9"]


def test_a_number_two_sections_share_gives_both_and_says_so(both):
    body = cite(both[1], "forvaltningslovforskriften § 1")
    assert ids(body) == [R1A, R1B]
    assert body["caveats"][0] == SHARED_NUMBER and body["caveats_nb"][0].startswith("Et paragrafnummer er ikke entydig")
    assert SHARED_NUMBER not in cite(both[1], "folketrygdloven § 8-1")["caveats"]


def test_nothing_is_guessed(both):
    api = both[1]
    for q in ("folketrygdlov § 8-1", "trygd § 8-1", "trygd 8-1", "folketrygdloven 8", "folketrygdloven", "§ 8-1", "folketrygdloven § ", "folketrygdloven § åtte", "loven § 1"):
        assert cite(api, q)["data"]["documents"] == [], q
    missing = cite(api, "folketrygdloven § 99")["data"]
    assert [d["id"] for d in missing["documents"]] == [FTRL] and missing["sections"] == []   # the law is named; it has no such section
    assert read_citations("folketrygdloven 8") == [] and read_citations("ftrl. § 8-1 b") == [
        {"name": "ftrl", "numbers": ["8-1b"], "range": [], "chapter_numbers": [], "chapter_range": [], "unread": []}]


def only(api: Api, q: str) -> tuple[list[str], list[str], list[str]]:
    data = cite(api, q)["data"]
    return [d["id"] for d in data["documents"]], data["numbers"], data["unread"]


def test_a_regulation_is_found_by_its_short_code_with_or_without_a_space(both):
    api = both[1]
    for q in ("SAK10 § 6-2", "SAK 10 § 6-2", "Sak 10 § 6-2", "jf. SAK10 § 6-2", "og SAK10 § 6-2", "SAK10 6-2"):
        assert only(api, q) == ([SAK], ["6-2"], []) and ids(cite(api, q)) == ["section:2010-03-26-488:paragraf-6-2"], q
    assert only(api, "TEK 17 §12-2") == ([TEK], ["12-2"], [])
    assert chapter_ids(cite(api, "jf. SAK10 kapittel. 6")) == ["chapter:2010-03-26-488:kapittel-6"]
    assert only(api, "SAK11 § 6-2")[0] == [] and only(api, "SAK § 6-2")[0] == []


def test_a_section_needs_no_sign_right_after_a_name(both):
    api = both[1]
    for q in ("ftrl. 8-1 tredje ledd", "folketrygdloven 8-1", "ftrl 8-1.", "ftrl. 8-1 første og andre ledd", "Folketrygdloven-ftrl § 8-1", "jf. ftrl. 8-1"):
        assert only(api, q) == ([FTRL], ["8-1"], []), q
    assert only(api, "ftrl. 8-1 tredje ledd andre punktum") == ([FTRL], ["8-1"], ["andre punktum"])
    assert only(api, "ftrl. 8-1 og 8-2") == ([FTRL], ["8-1"], ["8-2"])   # as after a single §
    for q in ("ftrl 2-3 ganger i året", "ftrl. 2018-2019", "ftrl. 8-1.5", "ftrl. 8-1 i loven", "ftrl. 8"):
        assert only(api, q)[0] == [], q


def test_a_dot_for_the_hyphen_and_a_missing_space_are_read(both):
    api = both[1]
    assert only(api, "ftrl. § 8.1") == ([FTRL], ["8-1"], []) and only(api, "ftrl. § 8-1femte ledd") == ([FTRL], ["8-1"], [])
    assert only(api, "ftrl. § 8.1.2")[1:] == (["8"], ["1.2"])
    assert only(api, "ftrl. § 8.1 ledd")[1:] == (["8"], ["1 ledd"]) and only(api, "ftrl. § 8.1. ledd")[1] == ["8"]   # "first ledd" of § 8


def test_a_name_in_the_other_written_standard_or_without_its_hyphen_is_found_when_nothing_has_it_as_written(both):
    api = both[1]
    assert only(api, "Vegloven § 29") == only(api, "veglovens § 29") == only(api, "veglova § 29") == ([VEGL], ["29"], [])
    assert only(api, "Pasient og brukerrettighetsloven § 2-1") == ([PBRL], ["2-1"], [])
    assert only(api, "loven § 29")[0] == only(api, "veglov § 29")[0] == []


def test_a_bokmaal_name_cited_in_nynorsk_is_found(both):
    """Issue #325, point 3, as "barnehagelova" is read: folketrygdloven stands in for barnehageloven, as above for matloven."""
    api = both[1]
    assert only(api, "folketrygdlova § 8-1") == only(api, "folketrygdlovas § 8-1") == only(api, "folketrygdloven § 8-1") == ([FTRL], ["8-1"], [])


def test_every_answer_says_how_a_citation_is_read(both):
    body = cite(both[1], "folketrygdloven § 8-1")
    assert any("A citation is read as" in c for c in body["caveats"]) and any("En henvisning leses som" in c for c in body["caveats_nb"])
    assert any(p["source"] == "lovdata" for p in body["provenance"])
    status, error = both[1].answer("GET", "/v1/cite", "")
    assert status == 400 and "q" in error["error"]["message"]


def test_every_section_of_a_list_or_range_is_found(both):
    api = both[1]
    listed = cite(api, "ftrl. §§ 8-1 og 8-2")
    assert ids(listed) == [S81, S82] and (listed["data"]["number"], listed["data"]["numbers"], listed["data"]["range"]) == ("8-1", ["8-1", "8-2"], [])
    assert SHARED_NUMBER not in listed["caveats"]   # two numbers are not one number twice
    # A range is every section from one end to the other in the document's order, so the lettered 8-1a is there too.
    ranged = cite(api, "folketrygdloven §§ 8-1 til 8-2")
    assert ids(ranged) == [S81, S81A, S82] and ranged["data"]["range"] == [["8-1", "8-2"]]
    assert ids(cite(api, "ftrl. §§ 8-1 – 8-2")) == [S81, S81A, S82]
    # One end missing: the range gives nothing from the document's order, and the numbers counted from end to end still find theirs.
    assert ids(cite(api, "ftrl. §§ 8-1 til 8-9")) == [S81, S82]
    # After one § only the first number is read: "§ 8-1 og 2" may be § 8-1 second ledd.
    assert ids(cite(api, "ftrl. § 8-1 og 8-2")) == [S81]


def test_a_list_keeps_its_tail_after_a_ledd_and_words_not_read_are_given(both):
    api = both[1]
    listed = cite(api, "ftrl. §§ 8-1 andre ledd og 8-2")["data"]
    assert ids({"data": listed}) == [S81, S82] and listed["unread"] == []
    assert ids(cite(api, "ftrl. § 8-1 og § 8-2")) == [S81, S82]
    for q, unread in (("ftrl. § 8-1 og 8-2", ["8-2"]), ("ftrl. §§ 8-1 og 8-2 og kapittel 9", []), ("ftrl. §§ 8-1 og 8-2, nr. 9", ["nr. 9"]),
                      ("ftrl. § 8-1 første ledd bokstav a", []), ("ftrl. § 8-1 og fvl. § 28", ["fvl. § 28"])):
        assert cite(api, q)["data"]["unread"] == unread, q
    assert cite(api, "ftrl")["data"]["unread"] == []


def test_a_title_without_its_bracket_names_the_document(both):
    assert ids(cite(both[1], "Lov om folketrygd § 8-1")) == [S81]
    assert ids(cite(both[1], "lov om behandlingsmåten i forvaltningssaker § 28")) == [F28]


@needs_node
def test_the_static_reader_reads_a_citation_as_the_api_does(both):
    folder, api = both
    queries = ["TEK17 § 12-2", "Byggteknisk forskrift § 12-2", "Grunnloven § 100", "Grl. § 100", "folketrygdloven § 8-1", "ftrl. § 8-1", "LOV-1997-02-28-19 § 8-1", "folketrygdlovens § 8-1", "ftrl. § 8-1 a", "ftrl. § 8-1 annet ledd", "LOV-1967-02-10 § 28",
               "fvl. § 28", "FOR-1967-02-10 § 28", "forvaltningslovforskriften § 1", "folketrygdloven § 99", "folketrygdlov § 8-1", "folketrygdloven 8-1", "§ 8-1",
               "ftrl. §§ 8-1 og 8-2", "folketrygdloven §§ 8-1 til 8-2", "ftrl. §§ 8-1 – 8-2", "ftrl. §§ 8-1 til 8-9", "ftrl. § 8-1 og 8-2",
               "Lov om folketrygd § 8-1", "lov om behandlingsmåten i forvaltningssaker § 28", "  ftrl ,  §§  8-1 ,  8-2. ",
               "ftrl. §§ 8-1 andre ledd og 8-2", "ftrl. §§ 8-1 første, andre og 3. ledd, 8-1 a og § 8-2 bokstav b)", "ftrl. § 8-1 og § 8-2", "ftrl. §§ 8-1 og 8-2 og kapittel 9",
               "ftrl kapittel 8", "folketrygdlovens kap. 8", "ftrl kapittel 11 til 12", "ftrl kapitlene 8, 11 og 12", "ftrl kap. 11 A", "ftrl kap. 11 a", "ftrl kapittel 11 i loven", "ftrl kapittel 11 o.l.", "fvl. kapittel VI a", "fvl. kapittel VI A og I", "ftrl kap. 11a til 12", "ftrl kapittel 12 til 11",
               "ftrl § 8-1 og kapittel 11", "ftrl kapittel 11 og § 8-1", "ftrl kapittel 11 og § 8-1 og 8-2", "ftrl kapittel 8 § 8-1", "ftrl kapittel 99", "ftrl kapittel 0", "ftrl kapittel I",
               "fvl. kapittel VI", "fvl. kapittel vi", "fvl. kapittel 6", "fvl. kapittel IV til VI", "forvaltningslovforskriften kapittel 1", "ftrl kapittel 4.2", "ftrl kapittel", "kapittel 8",
               "folketrygd kapittel 8", "Ikrafttr. av småbåtregisterloven kapittel II § 1", "Ikrafttr. av småbåtregisterloven kapittel II kapittel II", "LOV-1997-02-28-19, kapittel 8",
               "ftrl kapittel 8 til § 11-1", "ftrl § 8-1 til kapittel 11", "ftrl kapittel 11–12", "ftrl kapittel 8 og fvl. kapittel VI", "ftrl kapital 8", "ftrl kapittel 1 til 300", "ftrl kapittel 11 i",
               "ftrl. § 8-1 siste ledd", "ftrl. § 8-1 i kapittel 8", "ftrl. § 8-1 i", "ftrl. § 8-1 og fvl. § 28", "ftrl. §§ 8-1, og 8-2, jf.", "ftrl. §§ 8-1 eller 8-2 med mer",
               "SAK10 § 6-2", "SAK 10 § 6-2", "Sak 10 6-2", "jf. SAK10 § 6-2", "og etter SAK10 § 6-2", "jf. SAK10 kapittel. 6", "SAK11 § 6-2", "TEK 17 §12-2", "Endr. i Byggteknisk forskrift (TEK17) § I",
               "Vegloven § 29", "veglovens § 29", "veglovas § 29", "loven § 29", "folketrygdlova § 8-1", "folketrygdlovas § 8-1", "Pasient og brukerrettighetsloven § 2-1", "Folketrygdloven-ftrl § 8-1", "Lov om veger § 29",
               "ftrl. 8-1 tredje ledd andre punktum", "ftrl. 8-1 første og andre ledd", "ftrl. 8-1 a", "ftrl. 8-1 i loven", "ftrl. 8-1,bokstav a", "ftrl. 8-1 2. ledd", "ftrl. 8-1 og 8-2", "ftrl. 8-1 og § 8-2",
               "ftrl. 8-1.", "ftrl. 8-1.5", "ftrl 2-3 ganger", "ftrl. 2018-2019", "ftrl. 8-1 siste ledd", "trygd 8-1", "ftrl. 8", "ftrl.8-1", "ftrl. 8-1a", "ftrl. 8-1-2", "ftrl. 8-1 til 8-2",
               "ftrl. § 8.1", "ftrl. § 8.1a", "ftrl. § 8.1.2", "ftrl. § 8.1 ledd", "ftrl. § 8.1. ledd", "ftrl. § 8.1 første ledd", "ftrl. § 8-1femte ledd andre punktum bokstav b", "ftrl. § 8-1femten",
               "ftrl. §§ 8.1 og 8-2", *DIBK_WORDINGS,
               "ftrl. § 8-1 a)", "ftrl. 8-1 a)", "ftrl. § 8.1 a)", "ftrl. § 8-1, a)", "ftrl. § 8-1 første ledd a)", "ftrl. § 8-1 L.2", "ftrl. 8-1 L.2", "ftrl. § 8-1 A)", "ftrl. § 8-1  a)",
               "ftrl. §§ 8-1 a) og 8-2", "ftrl. §§ 8-1 a), 8-1 a og 8-2 b)", "ftrl. §§ 8-1 a) til 8-2", "ftrl. § 8-1 a) og b)", "ftrl. § 8-1 i)", "ftrl. § 8-1a)", "ftrl. § 8-1 a))",
               "(ftrl. § 8-1 a)", "Lov om folketrygd (folketrygdloven) § 8-1 a)", "Lov om folketrygd (folketrygdloven § 8-1 a)", "SAK10 § 5-4 a)", "SAK10 § 8-1 L.2"]
    answers, outside = run_reader(folder, [("/cite", {"q": q}) for q in queries])
    assert outside == []
    for q, answer in zip(queries, answers):
        assert answer["ok"], (q, answer)
        mine, theirs = answer["body"], cite(api, q)
        assert (mine["data"], mine["caveats"], mine["caveats_nb"]) == (theirs["data"], theirs["caveats"], theirs["caveats_nb"]), q
    assert [s["id"] for s in dict(zip(queries, answers))["ftrl. § 8-1"]["body"]["data"]["sections"]] == [S81]


def view(function: str, argument) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "argument.json"
        path.write_text(json.dumps(argument, ensure_ascii=False), "utf-8")
        done = subprocess.run([NODE, str(ROOT / "tests" / "portal_view_run.js"), str(ROOT / "site" / "portal" / "src"), function, str(path)],
                              capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def text(node) -> str:
    return node if isinstance(node, str) else "".join(text(c) for c in node["children"])


def links(node) -> list[tuple[str, str]]:
    if isinstance(node, str):
        return []
    return ([(node["attrs"]["href"], text(node))] if node["tag"] == "a" else []) + [x for c in node["children"] for x in links(c)]


@needs_node
def test_the_search_view_puts_the_section_first_and_says_what_it_is(both):
    page = view("citationBlock", cite(both[1], "ftrl. § 8-1")["data"])
    assert links(page) == [("#section/" + S81.replace(":", "%3A"), "Gå til Folketrygdloven § 8-1")]
    assert "Lest som en henvisning til en paragraf" in text(page) and "Formål" in text(page)
    shared = view("citationBlock", cite(both[1], "forvaltningslovforskriften § 1")["data"])
    assert len(links(shared)) == 2 and "Nummeret står mer enn én gang" in text(shared)
    missing = view("citationBlock", cite(both[1], "folketrygdloven § 99")["data"])
    assert links(missing) == [("#document/" + FTRL.replace(":", "%3A"), "Folketrygdloven")] and "ingen § 99" in text(missing)
    assert "opphevet" not in text(missing)   # a section that is not in the data is never called repealed


@needs_node
def test_the_search_view_lists_every_section_of_a_list_and_does_not_call_them_one_number_twice(both):
    page = text(view("citationBlock", cite(both[1], "folketrygdloven §§ 8-1 til 8-2")["data"]))
    assert all(f"Gå til Folketrygdloven § {n}" in page for n in ("8-1", "8-1a", "8-2"))
    assert "Nummeret står mer enn én gang" not in page and "Lest som en henvisning til flere paragrafer" in page
    missing = text(view("citationBlock", cite(both[1], "ftrl. §§ 8-7 og 8-9")["data"]))
    assert "ingen §§ 8-7, 8-9 der" in missing


@needs_node
def test_the_search_view_shows_the_words_that_were_not_read(both):
    page = text(view("citationBlock", cite(both[1], "ftrl. § 8-1 og fvl. § 28")["data"]))
    assert "Ikke lest som del av henvisningen: «fvl. § 28»." in page and "Gå til Folketrygdloven § 8-1" in page
    assert "Ikke lest som del av henvisningen: «nr. 9»." in text(view("citationBlock", cite(both[1], "ftrl. § 99 nr. 9")["data"]))
    assert "Ikke lest" not in text(view("citationBlock", cite(both[1], "ftrl. §§ 8-1 andre ledd og 8-2")["data"]))


def chapter_ids(body: dict) -> list[str]:
    return [c["id"] for c in body["data"]["chapters"]]


def test_a_chapter_is_given_with_its_id_number_and_title(both):
    for q in ("folketrygdloven kapittel 8", "ftrl. kap. 8", "folketrygdlovens kapittel 8", "LOV-1997-02-28-19 kapittel 8", "Folketrygdloven, Kapittel 8."):
        data = cite(both[1], q)["data"]
        assert [(c["id"], c["number"], c["title"], c["first_section_id"], c["sections"]) for c in data["chapters"]] == [(KAP8, "8", "Sykepenger", S81, 3)], q
        assert ([d["id"] for d in data["documents"]], data["number"], data["numbers"], data["sections"], data["unread"]) == ([FTRL], None, [], [], []), q


def test_a_chapter_beside_a_section_is_read_with_it(both):
    api = both[1]
    for q in ("ftrl. § 8-1 og kapittel 11", "ftrl. kapittel 11 og § 8-1"):
        body = cite(api, q)
        assert (ids(body), chapter_ids(body), body["data"]["unread"]) == ([S81], [KAP11], []), q
    # "kapittel 8 § 8-1" has no joining word: the chapter is read, and the rest is given back.
    body = cite(api, "ftrl. kapittel 8 § 8-1")
    assert (ids(body), chapter_ids(body), body["data"]["unread"]) == ([], [KAP8], ["§ 8-1"])
    # A chapter the law does not have is read, and no row has it.
    body = cite(api, "ftrl. § 8-1 og kapittel 9")
    assert (ids(body), chapter_ids(body), body["data"]["chapter_numbers"], body["data"]["unread"]) == ([S81], [], ["9"], [])


def test_a_list_or_range_of_chapters_gives_each_and_the_lettered_ones_between(both):
    api = both[1]
    assert chapter_ids(cite(api, "ftrl. kapitlene 8, 11 og 12")) == [KAP8, KAP11, KAP12]
    ranged = cite(api, "ftrl. kapittel 11 til 12")
    assert chapter_ids(ranged) == [KAP11, KAP11A, KAP12] and ranged["data"]["chapter_range"] == [["11", "12"]]
    lettered = cite(api, "ftrl. kapittel 11 A til 12")
    assert chapter_ids(lettered) == [KAP11A, KAP12] and lettered["data"]["unread"] == []
    # Roman numbers are not counted: the two ends are read, and the words of the range are given back.
    roman = cite(api, "fvl. kapittel IV til VI")["data"]
    assert roman["chapter_numbers"] == ["IV", "VI"] and roman["unread"] == ["IV til VI"]


def test_a_chapter_is_found_by_its_number_as_the_law_writes_it(both):
    api = both[1]
    assert chapter_ids(cite(api, "ftrl. kap. 11a")) == chapter_ids(cite(api, "ftrl. kapittel 11 A")) == chapter_ids(cite(api, "ftrl. kapittel 11 a")) == [KAP11A]
    assert chapter_ids(cite(api, "fvl. kapittel VI a")) == []   # a chapter with a letter is not the one without
    assert chapter_ids(cite(api, "fvl. kapittel VI")) == ["chapter:1967-02-10-0:kapVI"]
    assert chapter_ids(cite(api, "fvl. kapittel 6")) == []   # a Roman number is not turned into a figure
    # The sections under a heading inside the chapter are the chapter's too.
    chapter = cite(api, "ftrl. kapittel 12")["data"]["chapters"][0]
    assert (chapter["id"], chapter["first_section_id"], chapter["first_section_number"], chapter["sections"]) == (KAP12, S121, "12-1", 1)


def test_a_title_that_holds_a_chapter_is_still_a_title(both):
    body = cite(both[1], "Ikrafttr. av småbåtregisterloven kapittel II § 1")
    assert (ids(body), chapter_ids(body)) == ([BOAT1], [])


def test_only_what_the_document_calls_a_chapter_is_one(both):
    # QA on PR 342: "ftrl kapittel I" gave a part inside chapter 12, and a part of an amending regulation titled "II" was "kapittel II".
    assert chapter_ids(cite(both[1], "ftrl. kapittel I")) == []
    assert chapter_ids(cite(both[1], "FOR-1997-12-12-1295 kapittel II")) == []   # Lovdata's anchor for it is "kapII"


@pytest.mark.parametrize("number, title, read", [
    ("20", "Vertskommune", "20"), ("28A", "Kapittel 28 A. Rett til innsyn", "28A"), ("5a", "Kapittel 5 a. Alderspensjon", "5a"), ("4", "4. kapitlet. – Skattesatser.", "4"), ("2", "2det kapitel. Om fuldmagt.", "2"),
    ("kap2", "Kapittel 2 Hovedredningssentralen", "2"), ("V", "Kapitel V. Om vekslens forfallstid.", "V"), ("V", "KAPITTEL VSLUTTBESTEMMELSER", "V"), ("II", "Chapter II. Constitution", "II"),
    ("IIA", "Kap. II A. Tilsyn med riksveg.", "IIA"), ("XIIIa", "Kapittel XIII a. Håndheving, tvangsmulkt", "XIIIa"), ("14", "Kapital- og soliditetskrav", "14"),
    ("I", "I. Innledende bestemmelser", None), ("I", "I Saklig domsmyndighet", None), ("kapII", "II", None), ("kapI", "I.", None), ("kapII", "II. Privatallmenninger", None),
    ("kap3", "3. Betinget dømte.", None), ("kap2", "2", None), ("3", "3. Kapital og reserver", None), ("II", "Avsnitt II. Erstatning.", None), ("III", "Part III", None),
    ("L", "Løyvehavar sine plikter", None), ("Va", "Vannkvalitet", None),
    ("0", "Uten kapittel", None), ("kapittel-1", "Første del. Generelle bestemmelser", None), ("vedlegg1", "Vedlegg 1. Kommunal planlegging", None), (None, None, None)])
def test_which_headings_are_numbered_chapters(number, title, read):  # numbers and titles from the packs of 19 Dec 2026
    assert chapter_number(number, title) == read


def test_a_chapter_number_two_chapters_share_gives_both_and_says_so(tmp_path):
    graph = citation_graph()
    graph["nodes"] += [{"id": f"chapter:2006-12-15-1456:{key}", "type": "chapter", "law_id": FVL_REG, "number": "1", "title": title}
                       for key, title in (("kapittel-3", "Innledning"), ("vedlegg-kapittel-1", "Regler i vedlegget"))]
    database = load(make_build(tmp_path, graph).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = cite(Api(database), "forvaltningslovforskriften kapittel 1")
    assert [c["title"] for c in body["data"]["chapters"]] == ["Innledning", "Regler i vedlegget"]   # "Del 1" calls itself a part
    assert body["data"]["chapters"][0]["first_section_id"] is None   # a heading with no section under it
    assert body["caveats"][0] == SHARED_CHAPTER and body["caveats_nb"][0].startswith("Et kapittelnummer er ikke entydig")
    if NODE:
        (answer,), _ = run_reader(tmp_path / "dist", [("/cite", {"q": "forvaltningslovforskriften kapittel 1"})])
        assert all(answer["body"][k] == body[k] for k in ("data", "caveats", "caveats_nb"))
        page = view("citationBlock", body["data"])
        assert "Kapittelnummeret står mer enn én gang" in text(page) and links(page)[0][0].startswith("#document/")


@needs_node
def test_the_search_view_links_to_the_chapter_and_says_where_the_link_goes(both):
    page = view("citationBlock", cite(both[1], "ftrl. kapittel 11 til 12")["data"])
    assert links(page) == [("#section/" + s.replace(":", "%3A"), f"Gå til Folketrygdloven kapittel {n}") for s, n in ((S111, "11"), (S11A1, "11A"), (S121, "12"))]
    assert "Tilleggsstønader" in text(page) and "Kapittel 11 A" not in text(page) and "Lest som en henvisning til flere kapitler" in text(page)
    one = text(view("citationBlock", cite(both[1], "ftrl. kapittel 8")["data"]))
    assert "Lenken åpner den første av 3 paragrafer i kapitlet, § 8-1." in one and "Lest som en henvisning til et kapittel." in one
    beside = text(view("citationBlock", cite(both[1], "ftrl. § 8-1 og kapittel 9")["data"]))
    assert "Gå til Folketrygdloven § 8-1" in beside and "Dataene våre har ikke noe kapittel 9 der." in beside and "Ikke lest" not in beside
    missing = text(view("citationBlock", cite(both[1], "ftrl. kapittel 99")["data"]))
    assert "men dataene våre har ikke noe kapittel 99 der" in missing and "opphevet" not in missing
    long = text(view("citationBlock", cite(both[1], "ftrl. kapittel 1 til 100")["data"]))
    assert "ikke noe kapittel 1, 2, 3, 4, 5 og 92 til der" in long
    assert "Dataene våre har ingen § 99 der." in text(view("citationBlock", cite(both[1], "ftrl. § 99 og kapittel 8")["data"]))
    assert "har ingen § 99 og ikke noe kapittel 9 der" in text(view("citationBlock", cite(both[1], "ftrl. § 99 og kapittel 9")["data"]))


@needs_node
def test_the_search_view_shows_a_chapters_title_without_its_number():
    titles = view("((...rows) => el('p', {}, rows.map(([number, title]) => chapterTitle({ number, title })).join('|')))", {"__args": [
        ["28A", "Kapittel 28 A. Rett til innsyn"], ["2", "2det kapitel. Om fuldmagt."], ["4", "4. kapitlet. – Skattesatser."], ["V", "Kapittel V. Om vedtaket."], ["20", "Vertskommune"]]})
    assert text(titles) == "Rett til innsyn|Om fuldmagt.|Skattesatser.|Om vedtaket.|Vertskommune"


@needs_node
def test_the_search_view_asks_for_a_citation_only_when_the_query_names_a_place():
    source = (ROOT / "site" / "portal" / "src" / "front.js").read_text("utf-8")
    assert 'const lookUp = () => api("/cite", { q })' in source and "CITES.test(q) ? lookUp() : null" in source and source.count('api("/cite"') == 1 and "show(searchKinds(shown, q), cited, " in source
    asks = view("((...qs) => el('p', {}, ...qs.map(q => CITES.test(q) ? 'ja ' : 'nei ')))",
                {"__args": ["ftrl. § 8-1", "kommuneloven kapittel 20", "kommuneloven kap. 20", "fvl. kapittel VI", "barnehage", "kapital 8", "utkapittel 2", "kapittel", "pbl. 18-1 tredje ledd", "SAK10 5-4", "barnehage 2-", "8-1"]})
    assert text(asks).split() == ["ja", "ja", "ja", "ja", "nei", "nei", "nei", "nei", "ja", "ja", "nei", "nei"]


@needs_node
def test_two_laws_of_one_name_are_told_apart_by_their_id():
    # As the pack of 21 Dec 2026 has it: the forvaltningsloven of 1967 and the one of 2025 are both in the pack; the one of 2025 is not in force (issue #255).
    cite_data = {"name": "forvaltningsloven", "number": "17",
                 "documents": [{"id": "law:1967-02-10-0", "kind": "law", "title": "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)",
                                "short_title": "Forvaltningsloven – fvl"},
                               {"id": "law:2025-06-20-81", "kind": "law", "title": "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)",
                                "short_title": "Forvaltningsloven"}],
                 "sections": [{"id": "section:1967-02-10-0:kapittel-4-paragraf-2", "document_id": "law:1967-02-10-0", "number": "17",
                               "title": "(forvaltningsorganets utrednings- og informasjonsplikt).", "status": "in_force",
                               "document_title": "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "document_short_title": "Forvaltningsloven – fvl"},
                              {"id": "section:2025-06-20-81:kapittel-2-paragraf-9", "document_id": "law:2025-06-20-81", "number": "17",
                               "title": "Saksbehandlingstid og plikt til å opplyse om sakens fremdrift", "status": "in_force",
                               "document_title": "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)", "document_short_title": "Forvaltningsloven"}]}
    page = text(view("citationBlock", cite_data))
    assert "(LOV-1967-02-10)" in page and "(LOV-2025-06-20-81)" in page
    one = text(view("citationBlock", {**cite_data, "documents": cite_data["documents"][:1], "sections": cite_data["sections"][:1]}))
    assert "LOV-" not in one   # one document: its name is enough


# Issue #1096: "paragraf" for §, and "mm" for "m.m.", said of two acts in force that they were not in the data. The titles as
# Lovdata's packs write them, and the queries of the issue.
HOL, AML, AML_CHANGE = "law:2011-06-24-30", "law:2005-06-17-62", "forskrift:2004-12-17-1"
HOL32, AML149, AMEND1 = "section:2011-06-24-30:paragraf-3-2", "section:2005-06-17-62:paragraf-14-9", "section:2004-12-17-1:paragraf-1-1"


@pytest.fixture(scope="module")
def typed(tmp_path_factory) -> tuple[Path, Api]:
    graph = citation_graph()
    for doc, kind, title, short, section, number in (
            (HOL, "law", "Lov om kommunale helse- og omsorgstjenester m.m. (helse- og omsorgstjenesteloven)", "Helse- og omsorgstjenesteloven – hol", HOL32, "3-2"),
            (AML, "law", "Lov om arbeidsmiljø, arbeidstid og stillingsvern mv. (arbeidsmiljøloven)", "Arbeidsmiljøloven – aml", AML149, "14-9"),
            (AML_CHANGE, "forskrift", "Forskrift om endringer i skatteforskriften mv.", "Endr. i skatteforskriften", AMEND1, "1-1")):
        lov_id = doc.partition(":")[2]
        graph["nodes"] += [
            {"id": doc, "type": kind, "title": title, "short_title": short, "lov_id": lov_id,
             "eli": f"https://lovdata.no/eli/{'lov' if kind == 'law' else 'forskrift'}/{'/'.join(lov_id.split('-'))}"},
            {"id": f"chapter:{lov_id}:0", "type": "chapter", "law_id": doc, "number": "0", "title": "Uten kapittel"},
            {"id": section, "type": "section", "law_id": doc, "chapter_id": f"chapter:{lov_id}:0", "number": number, "title": "Formål", "status": "in_force"}]
    tmp = tmp_path_factory.mktemp("typed")
    # The build asks for a row on where each law from 2001 on came from. These two get the test build's own stand-in row.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(test_publish, "ORIGINS", [*test_publish.ORIGINS, *({**test_publish.ORIGINS[0], "law": law, "id": "law_origin:" + law[4:]} for law in (HOL, AML))])
        database = load(make_build(tmp, graph).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


IN_WORDS = {"lov om kommunale helse og omsorgstjenester paragraf 3-2": HOL32, "lov om kommunale helse- og omsorgstjenester m.m. paragraf 3-2": HOL32,
            "helse- og omsorgstjenesteloven paragrafen 3-2": HOL32, "Helse- og omsorgstjenesteloven Par. 3-2": HOL32, "hol paragraf3-2 første ledd": HOL32,
            "forvaltningsloven paragraf 28": F28, "forvaltningsloven paragrafen 28": F28, "fvl. par. 28": F28, "jf. fvl. paragraf 28": F28,
            "lov om arbeidsmiljø, arbeidstid og stillingsvern mm § 14-9": AML149, "lov om arbeidsmiljø, arbeidstid og stillingsvern m.m § 14-9": AML149,
            "lov om arbeidsmiljø arbeidstid og stillingsvern mm § 14-9": None,  # a comma left out is another name
            "lov om arbeidsmiljø, arbeidstid og stillingsvern mm paragraf 14-9": AML149, "Lov om kommunale helse og omsorgstjenester mm § 3-2": HOL32}


@pytest.mark.parametrize("q, section", IN_WORDS.items())
def test_paragraf_is_read_as_the_sign_and_mm_as_the_ending_of_the_title(typed, q, section):
    data = cite(typed[1], q)["data"]
    assert ids({"data": data}) == ([section] if section else []), q
    assert "paragraf" not in (data["name"] or ""), q   # the word is no part of a law's name


def test_a_law_not_in_the_build_is_named_without_the_word_and_nothing_more_is_guessed(typed):
    api = typed[1]
    assert cite(api, "barnevernloven paragraf 4-5")["data"]["name"] == "barnevernloven"
    # An act that changes another one has no name without its ending (QA on PR 1038), and a title with no ending gets no "mm".
    for q in ("forskrift om endringer i skatteforskriften mm § 1-1", "lov om folketrygd mm § 8-1", "par 28", "paragraf 3-2", "forvaltningsloven paragraf"):
        assert cite(api, q)["data"]["documents"] == [], q
    # With a § in the query the word is left as it stands: it may belong to a title.
    assert [r["name"] for r in read_citations("forskrift etter paragraf 5 § 2")] == ["forskrift etter paragraf 5"]


@needs_node
def test_the_static_reader_reads_paragraf_and_mm_as_the_api_does(typed):
    folder, api = typed
    queries = [*IN_WORDS, "barnevernloven paragraf 4-5", "forskrift om endringer i skatteforskriften mm § 1-1", "lov om folketrygd mm § 8-1", "par 28", "paragraf 3-2",
               "forvaltningsloven paragraf", "forskrift etter paragraf 5 § 2", "ftrl paragraf 8-1 og paragraf 8-2", "ftrl kapittel 8 paragraf 8-1"]
    answers, outside = run_reader(folder, [("/cite", {"q": q}) for q in queries])
    assert outside == []
    for q, answer in zip(queries, answers):
        assert answer["ok"], (q, answer)
        theirs = cite(api, q)
        assert (answer["body"]["data"], answer["body"]["caveats"], answer["body"]["caveats_nb"]) == (theirs["data"], theirs["caveats"], theirs["caveats_nb"]), q
    assert ids(answers[0]["body"]) == [HOL32]


@needs_node
def test_the_search_view_asks_for_a_citation_written_with_paragraf(typed):
    asks = view("((...qs) => el('p', {}, ...qs.map(q => CITES.test(q) ? 'ja ' : 'nei ')))",
                {"__args": ["forvaltningsloven paragraf 28", "fvl paragrafen 28", "fvl par. 28", "matloven Paragraf7", "paragraf", "par 28", "avsnittsparagraf 2", "separ. 2"]})
    assert text(asks).split() == ["ja", "ja", "ja", "ja", "nei", "nei", "nei", "nei"]
    page = view("citationBlock", cite(typed[1], "forvaltningsloven paragraf 28")["data"])
    assert links(page) == [("#section/" + F28.replace(":", "%3A"), "Gå til Forvaltningsloven § 28")]
