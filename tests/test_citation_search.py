"""A citation such as "matloven § 8-1" goes to the section (issue #223).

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

from ogl_publish.api import SHARED_NUMBER, Api, read_citation
from ogl_publish.export import export
from ogl_publish.store import load

from test_publish import make_build, small_graph
from test_portal_reader import run_reader

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")

# Titles, short titles and ids as Lovdata's pack gives them (gjeldende-lover, 21 Dec 2026). Folketrygdloven stands in for the issue's
# matloven: the same shapes ("Matloven – matl", "Lov om ... (matloven)"), and a law from before 2001 needs no row from Lovtidend in the test build.
FTRL, FVL, FVL_REG = "law:1997-02-28-19", "law:1967-02-10-0", "forskrift:2006-12-15-1456"
S81, S81A, S82 = "section:1997-02-28-19:kapittel-8-paragraf-8-1", "section:1997-02-28-19:kapittel-8-paragraf-8-1a", "section:1997-02-28-19:kapittel-8-paragraf-8-2"
TEK, TEK_CHANGE, GRL, FTRL_DELEG = "forskrift:2017-06-19-840", "forskrift:2026-12-15-2880", "law:1814-05-17-0", "forskrift:1997-03-14-220"
F28, R1A, R1B = "section:1967-02-10-0:paragraf-28", "section:2006-12-15-1456:del-1-paragraf-1", "section:2006-12-15-1456:del-2-paragraf-1"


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
        {"id": "chapter:1967-02-10-0:kapVI", "type": "chapter", "law_id": FVL, "number": "VI", "title": "Om klage og omgjøring"},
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
    # A name only a title or a bracket gives is used when no short title or id has it; the amending regulation has no § 12-2.
    tek = cite(api, "TEK17 § 12-2")["data"]
    assert [d["id"] for d in tek["documents"]] == [TEK, TEK_CHANGE] and ids({"data": tek}) == ["section:2017-06-19-840:kapittel-12-paragraf-2"]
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
    for q in ("folketrygdlov § 8-1", "trygd § 8-1", "folketrygdloven 8-1", "folketrygdloven", "§ 8-1", "folketrygdloven § ", "folketrygdloven § åtte", "loven § 1"):
        assert cite(api, q)["data"]["documents"] == [], q
    missing = cite(api, "folketrygdloven § 99")["data"]
    assert [d["id"] for d in missing["documents"]] == [FTRL] and missing["sections"] == []   # the law is named; it has no such section
    assert read_citation("folketrygdloven 8-1") is None and read_citation("ftrl. § 8-1 b") == {"name": "ftrl", "numbers": ["8-1b"], "range": [], "unread": []}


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
    for q, unread in (("ftrl. § 8-1 og 8-2", ["8-2"]), ("ftrl. §§ 8-1 og 8-2 og kapittel 9", ["kapittel 9"]),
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
               "ftrl. § 8-1 siste ledd", "ftrl. § 8-1 i kapittel 8", "ftrl. § 8-1 i", "ftrl. § 8-1 og fvl. § 28", "ftrl. §§ 8-1, og 8-2, jf.", "ftrl. §§ 8-1 eller 8-2 med mer"]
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
    page = text(view("citationBlock", cite(both[1], "ftrl. § 8-1 og kapittel 9")["data"]))
    assert "Ikke lest som del av henvisningen: «kapittel 9»." in page and "Gå til Folketrygdloven § 8-1" in page
    assert "Ikke lest som del av henvisningen: «kapittel 9»." in text(view("citationBlock", cite(both[1], "ftrl. § 99 og kapittel 9")["data"]))
    assert "Ikke lest" not in text(view("citationBlock", cite(both[1], "ftrl. §§ 8-1 andre ledd og 8-2")["data"]))


def test_the_search_view_asks_for_a_citation_only_when_the_query_has_the_sign():
    source = (ROOT / "site" / "portal" / "src" / "front.js").read_text("utf-8")
    assert 'q.includes("§") ? api("/cite", { q })' in source and "show(cited, " in source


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
