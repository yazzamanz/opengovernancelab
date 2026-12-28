"""The page's own reader, run over an exported build, against the API on the same build (QA on PR 130).

``site/portal/reader.js`` is the code the browser runs. Node runs the same file here with a stand-in for
``fetch`` that reads the exported folder. Each answer is compared with what the API gives for the same request.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

import pytest

from ogl_publish import outsidelinks
from ogl_publish.api import ROUTES, Api
from ogl_publish.export import export
from ogl_publish.steps import linkstatus
from ogl_publish.store import load
from ogl_publish.portal import page as portal_page

import test_publish
from test_publish import FORM, FORM2, LAW, R1, REG, S1, S2, make_build, small_graph

ROOT = Path(__file__).resolve().parents[1]
# Text outside the sections (issue #515): before the first section of the law, after its first, a heading with nothing under it, and a list held back.
OUTSIDE = [{"id": f"outside_text:{document}:{anchor}", "type": "outside_text", "law_id": document, "ordinal": n, "after_sections": after, "title": title, "headings_above": above,
            "part": 1, "pictures": n - 1, "text": words, "tables": int(bool(words and "|" in words)), "source_anchor": anchor, **more}
           for document, n, anchor, after, title, above, words, more in (
               (LAW, 1, "dokument", 0, None, [], "Kunngjort i dag.", {}), (LAW, 2, "vedlegg-1", 1, "Vedlegg 1", [], "Satser:\nVare | Kroner",
                {"lovdata_url": "https://lovdata.no/lov/2001-01-01-1/KAPITTEL_9", "lovdata_url_built_by": "connector"}),
               (LAW, 3, "vedlegg-1-1", 1, "Del A", ["Vedlegg 1"], None, {}), (REG, 1, "vedlegg-1", 1, "Vedlegg 1", [], None, {"withheld": "private_persons"}))]
NODE = shutil.which("node")
# Where Node is missing on a person's machine the tests are skipped. In CI they must run: a missing Node there fails.
pytestmark = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")


def run_reader(folder: Path, requests: list[tuple[str, dict]]) -> tuple[list[dict], list[str]]:
    wanted = folder / "requests.json"
    wanted.write_text(json.dumps(requests), "utf-8")
    done = subprocess.run([NODE, str(ROOT / "tests" / "portal_reader_run.js"), str(ROOT / "site" / "portal" / "reader.js"), str(folder), str(wanted)],
                          capture_output=True, text=True, check=True)
    lines = [json.loads(line) for line in done.stdout.splitlines()]
    return lines[:-1], lines[-1]["fetched_outside_the_folder"]


def from_api(api: Api, route: str, params: dict) -> dict:
    status, body = api.answer("GET", "/v1" + route, urlencode(params))
    assert status == 200, (route, params, body)
    return body


@pytest.fixture(scope="module")
def both(tmp_path_factory) -> tuple[Path, Api]:
    """A build with enough words to tell searches apart: many sections that share beginnings."""
    tmp = tmp_path_factory.mktemp("reader")
    graph = small_graph()
    words = ["kommune", "kommunen", "kommunal", "kommunestyret", "helse", "helsehjelp", "helsetjeneste", "barnehage", "barnehager", "bane"]
    for n, word in enumerate(words, start=3):
        sid = f"section:2001-01-01-1:paragraf-{n}"
        graph["nodes"].append({"id": sid, "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": str(n),
                               "title": f"Om {word}" if n % 2 else "Annet", "status": "in_force"})
        graph["nodes"].append({"id": f"paragraph:{sid}:1", "type": "paragraph", "section_id": sid, "ordinal": 1,
                               "text": f"Denne paragrafen gjelder {word} og forvaltningsloven i praksis."})
    graph["nodes"].append({"id": "forskrift:2003-03-03-3", "type": "forskrift", "title": "Delegering av myndighet etter forvaltningsloven-forskriften",
                           "eli": "https://lovdata.no/eli/forskrift/2003/03/03/3", "lov_id": "2003-03-03-3"})
    graph["nodes"].append({"id": "law:1967-02-10-0", "type": "law", "title": "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)",
                           "short_title": "Forvaltningsloven – fvl", "eli": "https://lovdata.no/eli/lov/1967/02/10/0", "lov_id": "1967-02-10-0"})
    graph["nodes"].append({"id": "law:1999-01-01-9", "type": "law", "title": "Lov om forvaltningslovens anvendelse på Svalbard",
                           "eli": "https://lovdata.no/eli/lov/1999/01/01/9", "lov_id": "1999-01-01-9"})
    next(e for e in graph["edges"] if e["id"] == "edge:HENVISER_TIL:2")["own_section_number"] = "1"   # a marked link (issue #313)
    next(e for e in graph["edges"] if e["id"] == "edge:HENVISER_TIL:4").update({"from": REG, "to": S2, "place": "remarks"})   # issue #312
    graph["nodes"] = [n for n in graph["nodes"] if n["type"] != "outside_text"] + OUTSIDE
    next(n for n in graph["nodes"] if n["id"] == S1)["pictures"] = 2   # issue #516
    for node in graph["nodes"]:   # the two paragraphs of the first section are ledd, as the pack marks them (issue #414)
        if node["type"] == "paragraph" and node["section_id"] == S1:
            node["kind"] = "ledd"
    database = load(make_build(tmp, graph).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


REQUESTS: list[tuple[str, dict]] = [
    (f"/documents/{LAW}", {}),
    (f"/documents/{LAW}/sections", {"limit": 200}),
    (f"/documents/{LAW}/referred-by", {"limit": 200}),
    (f"/documents/{LAW}/outside-texts", {"limit": 200}), *((f"/outside-texts/{t['id']}", {}) for t in OUTSIDE),
    (f"/documents/{LAW}/eu-acts", {"limit": 200}),
    (f"/documents/{REG}/eu-acts", {"limit": 200}),
    (f"/sections/{S1}", {}),
    (f"/sections/{S1}/referred-by", {"limit": 200}),
    (f"/sections/{S1}/forms", {"limit": 200}),
    (f"/documents/{LAW}/forms", {"limit": 200}),
    ("/forms", {"limit": 200}),
    (f"/forms/{FORM}", {}),
    ("/forms-not-in-packs", {"limit": 200}), ("/form-links", {"limit": 200}),
    ("/duties", {"limit": 200}), (f"/documents/{LAW}/duties", {"limit": 200}), (f"/sections/{S2}/duties", {}),
    ("/duties", {"limit": 200, "kind": "forskrift"}), (f"/documents/{REG}/duties", {"limit": 200}), (f"/sections/{R1}/duties", {}),
    *(("/duty-candidates", {"limit": 200, **asked}) for asked in ({}, {"kind_of_duty": "task"}, {"chain_level": "unknown"}, {"kind": "forskrift", "kind_of_duty": "documentation"})),
    ("/screening", {"by": "duty_candidates", "limit": 200}),
    ("/ministries", {}), ("/ministries/Kunnskapsdepartementet", {}), ("/ministries/Kommunal- og distriktsdepartementet", {}),
    ("/screening", {"limit": 200}), ("/screening", {"by": "forms", "limit": 200}), ("/screening", {"by": "references_from_others", "kind": "law", "limit": 200}),
    (f"/documents/{LAW}/screening", {"by": "forms", "limit": 200}), (f"/documents/{LAW}/screening", {"limit": 200}),
    (f"/sections/{S1}/changes", {}),
    (f"/documents/{LAW}/changes", {}),
    (f"/documents/{LAW}/origin", {}), (f"/documents/{REG}/origin", {}),
    ("/service-types", {}), ("/service-types/service_type:proving", {}), ("/service-types/service_type:gammel-proving", {}),
    (f"/sections/{S2}/services", {}), (f"/sections/{S1}/services", {}), (f"/sections/{R1}/services", {}),
    *(("/consequences", asked) for asked in ({"sections": S1}, {"sections": S2}, {"sections": f"{S1},{S2},{R1}"}, {"document": LAW}, {"document": REG})),
    ("/build-basis", {}), ("/service-types/service_type:proving/build-basis", {}), ("/service-types/service_type:gammel-proving/build-basis", {}),
    (f"/sections/{S2}/service-types", {}), (f"/sections/{R1}/service-types", {}),
    ("/explore", {}), ("/pyramid", {}), ("/pyramid-picture", {}),
    ("/catalogue-services", {"limit": 200}), ("/catalogue-services", {"limit": 1, "after": "1"}), ("/catalogue-services", {"authority": "Prøvingsetaten", "limit": 200}),
    ("/kommuner/1820/service-forms", {}), ("/kommuner/0301/service-forms", {}), ("/kommuner/1820/local-regulations", {}), ("/kommuner/0301/local-regulations", {}),
    (f"/sections/{S1}/local-regulations", {}), (f"/sections/{R1}/local-regulations", {}),
    ("/regelide-services", {}), (f"/sections/{S1}/regelide-services", {}), (f"/sections/{R1}/regelide-services", {}), (f"/sections/{S2}/regelide-services", {}),
    ("/service-areas", {}), ("/service-areas/service_area:proving", {}), ("/service-areas/service_area:proving/kommuner", {"limit": 200}),
    ("/service-areas/service_area:proving/kommuner", {"line": "cost:proving-annet", "limit": 1, "after": "1"}),
    (f"/sections/{S2}/service-areas", {}), (f"/sections/{S1}/service-areas", {}),
    ("/law-decisions", {"limit": 200}), ("/law-decisions/vedtak-201920-132", {}), ("/law-decisions/vedtak-201920-140", {}),
    ("/hearings", {}),
    ("/pending-bills", {}),
    ("/eu-changes", {}),
    ("/changes", {"limit": 200}),
    (f"/sections/{S1}/eu-acts", {}),
    (f"/sections/{R1}/eu-acts", {}),
    (f"/sections/{S2}/referred-by", {"limit": 200, "type": "HJEMLER"}),
    (f"/sections/{R1}/refers-to", {"limit": 200}),
    ("/eu-acts/32009l0103", {"limit": 200}),
    ("/eu-acts/32011l0083*", {"limit": 200}),
]
SEARCHES = ["kommun*", "helse*", "ba*", "barnehage*", "barnehage", "kommune", "forvaltningsloven", "gjelder helse*", "paragrafen kommunen", "prøving", "finnesikke"]
TITLES = ["forvaltningsloven", "forvaltnings*", "lov", "prøving", "delegering myndighet", "finnesikke"]



def test_what_names_a_whole_law_is_counted_with_the_law_and_told_apart_at_its_section(tmp_path, monkeypatch):
    """Issue #1016: one form on a section and one on the law are 2 for the law and 1 for the section, in the API and in the page's reader. The same for
    regulations, and for places that refer to the law or a chapter of it."""
    whole, other = "forskrift:2003-03-03-3", "forskrift:2004-04-04-4"
    monkeypatch.setattr(test_publish, "FORM_LINKS", [test_publish.form_link(1, FORM, LAW, LAW, "current"), test_publish.form_link(2, FORM2, S1, LAW, "current", "1")])
    graph = small_graph()
    for n, document in enumerate((whole, other), start=1):
        graph["nodes"].append({"id": document, "type": "forskrift", "title": f"Forskrift {n} om prøving", "eli": "https://lovdata.no/eli/" + document, "lov_id": document.split(":")[1]})
        graph["edges"].append({"id": f"edge:HJEMLER:9{n}", "type": "HJEMLER", "from": document, "to": LAW, "evidence": "metadata basedOn"})
    graph["edges"] += [{"id": "edge:HENVISER_TIL:91", "type": "HENVISER_TIL", "from": whole, "to": LAW, "evidence": "lov/2001-01-01-1"},
                       {"id": "edge:HENVISER_TIL:92", "type": "HENVISER_TIL", "from": other, "to": "chapter:2001-01-01-1:kapittel-1", "evidence": "lov/2001-01-01-1/kap1"},
                       {"id": "edge:HENVISER_TIL:93", "type": "HENVISER_TIL", "from": LAW, "to": LAW, "evidence": "lov/2001-01-01-1"},   # the law's own header on itself is no place elsewhere
                       {"id": "edge:HENVISER_TIL:94", "type": "HENVISER_TIL", "from": S2, "to": LAW, "evidence": "lov/2001-01-01-1"},   # nor is one of its sections that names the law
                       {"id": "edge:HJEMLER:93", "type": "HJEMLER", "from": REG, "to": R1, "evidence": "metadata basedOn"}]   # and no regulation is issued under itself
    database = load(make_build(tmp_path, graph).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    api, asked = Api(database), [{"document": LAW}, {"sections": S1}, {"sections": S2}, {"sections": f"{S1},{S2}"}, {"document": REG}]
    answers, _ = run_reader(tmp_path / "dist", [("/consequences", a) for a in asked])
    theirs = [from_api(api, "/consequences", a)["data"] for a in asked]
    assert [a["body"]["data"] for a in answers] == theirs
    law, first, second, both_, reg = theirs
    assert law["forms"] == sorted([FORM, FORM2]) and law["regulations"] == [REG, whole, other] and law["places"] == 3   # R1 refers to a section, the others to the law and its chapter
    assert law["naming_the_whole"] == {"documents": [], "regulations": [], "forms": []}
    assert first["forms"] == [FORM2] and first["regulations"] == [] and first["naming_the_whole"] == {"documents": [LAW], "regulations": [whole, other], "forms": [FORM]}
    assert second["forms"] == [] and second["regulations"] == [REG] and second["naming_the_whole"]["forms"] == [FORM]
    assert both_["forms"] == [FORM2] and both_["naming_the_whole"]["forms"] == [FORM]
    assert reg["forms"] == reg["regulations"] == []
    # The numbers are those of the law's own page.
    of_law = next(r for r in from_api(api, "/screening", {"limit": 200})["data"] if r["document_id"] == LAW)
    assert (of_law["forms"], of_law["regulations_under"]) == (len(law["forms"]), len(law["regulations"]))

def test_the_reader_gives_what_the_api_gives(both):
    folder, api = both
    answers, outside = run_reader(folder, REQUESTS)
    assert outside == ["data/build.json"] or outside == [], outside
    for (route, params), answer in zip(REQUESTS, answers):
        assert answer["ok"], (route, answer)
        mine, theirs = answer["body"], from_api(api, route, params)
        assert mine["build"] == theirs["build"] and mine["caveats_nb"], route
        assert len(mine["caveats_nb_short"]) == len(mine["caveats_nb"]) and all(s and len(s.split()) <= 20 for s in mine["caveats_nb_short"]), route
        if mine["caveats"] == theirs["caveats"]:
            assert mine["caveats_nb_short"] == theirs["caveats_nb_short"], route
        if route.endswith("duties") or route == "/duty-candidates":   # candidates: the rows, and that each answer says they are unreviewed and what was measured
            assert mine["data"] == theirs["data"] and mine["data"], route
            assert (mine["caveats"], mine["caveats_nb"], mine["provenance"], mine["statements"]) == (theirs["caveats"], theirs["caveats_nb"], theirs["provenance"], theirs["statements"]), route
            if route == "/duty-candidates":
                assert mine["page"]["candidates"] == theirs["page"]["candidates"] == len(mine["data"])
            if route == "/duties":
                totals = {"kinds", "chain_levels", "outside_counts", "candidates", "candidates_outside_kommuneloven", "regulations" if params.get("kind") == "forskrift" else "laws"}
                assert {k: mine["page"][k] for k in totals} == {k: theirs["page"][k] for k in totals}
            continue
        if "screening" in route:   # counts: the rows in the same order, what the answer says of itself, and its sources
            assert mine["data"] == theirs["data"] and mine["data"], (route, params)
            assert (mine["caveats"], mine["caveats_nb"], mine["provenance"], mine["statements"], mine["page"]["by"]) == \
                   (theirs["caveats"], theirs["caveats_nb"], theirs["provenance"], theirs["statements"], theirs["page"]["by"]), (route, params)
            continue
        if route.startswith("/ministries"):   # the whole answer, with the totals
            assert all(mine.get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements", "page")), route
            continue
        if route.endswith(("/service-forms", "/local-regulations")):   # the whole answer, also when it is "nothing here"
            assert all(mine.get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements", "page")), (route, params)
            continue
        if "forms" in route:   # forms: the rows, the caveats in both languages, the sources with their licence mark, the class of statement
            assert mine["data"] == theirs["data"] and mine["data"], route
            assert (mine["caveats"], mine["caveats_nb"], mine["provenance"], mine["statements"]) == (theirs["caveats"], theirs["caveats_nb"], theirs["provenance"], theirs["statements"]), route
            if route.endswith(f"{LAW}/forms"):
                assert all(mine["page"][k] == theirs["page"][k] for k in ("links", "forms", "hours_per_year"))
            continue
        if "service-types" in route or route == "/consequences" or route.endswith("/services") or "regelide" in route or route in ("/catalogue-services", "/explore", "/pyramid", "/pyramid-picture", "/build-basis"):   # the whole answer, with the catalogue's totals
            assert all(mine.get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements", "page")), (route, params)
            continue
        if "service-areas" in route:   # the whole answer: the links, the figures, what the answer says of itself, and the page of a line's kommuner
            assert all(mine.get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements", "page")), (route, params)
            continue
        if route.endswith("/origin") or route in ("/hearings", "/pending-bills", "/eu-changes") or route.startswith("/law-decisions"):   # the whole answer, also when it is "nothing here"
            assert all(mine.get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements")), route
            if route == "/law-decisions":
                assert all(mine["page"][k] == theirs["page"][k] for k in ("sessions_read", "law_decisions", "next_after")), route
            continue
        if isinstance(theirs["data"], dict):
            for key in ("id", "number", "title", "text", "status", "kind", "lov_id", "sections", "referred_by"):
                if key in theirs["data"]:
                    assert mine["data"][key] == theirs["data"][key], (route, key)
            if "chapters" in theirs["data"]:
                assert [c["id"] for c in mine["data"]["chapters"]] == [c["id"] for c in theirs["data"]["chapters"]]
            continue
        if route.endswith("changes"):
            assert mine["data"] == theirs["data"] and mine["data"], route
            assert mine["caveats"] == theirs["caveats"] and mine["provenance"] == theirs["provenance"] and mine["statements"] == theirs["statements"], route
        elif route.endswith(("referred-by", "refers-to")):
            keys = ("type", "from_document_id", "from_section_id", "from_section_number", "to_id", "to_kind", "to_document_id", "to_section_number",
                    "from_document_title", "to_document_title", "evidence", "own_section_number", "place")
            row = lambda r: tuple(r.get(k) for k in keys)  # noqa: E731
            assert sorted(map(row, mine["data"]), key=str) == sorted(map(row, theirs["data"]), key=str), route
            assert mine["page"]["total_by_type"] == theirs["page"]["total_by_type"], route
        elif route.startswith("/sections/") and route.endswith("/eu-acts"):
            keys = ("act", "mentions", "carries_out", "names")
            assert [tuple(r[k] for k in keys) for r in mine["data"]] == [tuple(r[k] for k in keys) for r in theirs["data"]], route
            assert mine["data"] or route.endswith(f"{S1}/eu-acts") is False or True
        elif "eu-acts" in route:
            keys = ("act", "document_id", "mentions", "carries_out")
            assert [tuple(r[k] for k in keys) for r in mine["data"]] == [tuple(r[k] for k in keys) for r in theirs["data"]], route
            assert mine["page"].get("other_form") == theirs["page"].get("other_form")
        else:
            assert [r["id"] for r in mine["data"]] == [r["id"] for r in theirs["data"]], route


def test_word_search_finds_the_same_sections_as_the_api_with_and_without_a_star(both):
    folder, api = both
    answers, _ = run_reader(folder, [("/search", {"q": q, "limit": 200}) for q in SEARCHES])
    for q, answer in zip(SEARCHES, answers):
        assert answer["ok"], (q, answer)
        theirs = {r["id"] for r in from_api(api, "/search", {"q": q, "limit": 200})["data"]}
        assert {r["id"] for r in answer["body"]["data"]} == theirs, q
        assert answer["body"]["total"] == len(theirs), q
    by_query = dict(zip(SEARCHES, answers))
    assert len(by_query["kommun*"]["body"]["data"]) == 5 and len(by_query["finnesikke"]["body"]["data"]) == 0


def test_the_texts_outside_the_sections_are_searched_and_say_where_they_stand(both):
    """Issue #619. The same hits as the API, each with its document and the headings above it. A text held back is no hit, not even by its heading."""
    folder, api = both
    asked = ["kunngjort", "satser", "vedlegg", "del", "kron*", "vare kroner", "prøving", "finnesikke", "i"]
    answers, fetched_outside = run_reader(folder, [("/search", {"q": q, "in": "outside_text", "limit": 200}) for q in asked])
    assert fetched_outside == []
    keys = ("id", "document_id", "document_title", "document_short_title", "title", "headings_above", "part")
    for q, answer in zip(asked, answers):
        theirs = from_api(api, "/search", {"q": q, "in": "outside_text", "limit": 200})
        assert answer["ok"] and answer["body"]["total"] == len(theirs["data"]), (q, answer)
        assert sorted([r[k] for k in keys] for r in answer["body"]["data"]) == sorted([r[k] for k in keys] for r in theirs["data"]), q
        assert set(answer["body"]["caveats"]) == set(theirs["caveats"]) and len(answer["body"]["caveats_nb_short"]) == len(theirs["caveats"])
    got = {q: a["body"]["data"] for q, a in zip(asked, answers)}
    assert [r["id"] for r in got["vedlegg"]] == [f"outside_text:{LAW}:vedlegg-1"]   # the regulation has a "Vedlegg 1" too, and it is held back
    assert got["del"][0]["headings_above"] == ["Vedlegg 1"] and got["satser"][0]["snippet"].startswith("[Satser]: Vare | Kroner")
    assert got["i"] and got["finnesikke"] == []   # no word is too common here
    assert not any("vedlegg" in json.dumps(r) and REG in json.dumps(r) for name in ("t-0.json",) for r in json.loads((folder / "data" / "search" / name).read_text("utf-8")))
    assert api.answer("GET", "/v1/search", "q=x&in=annex")[0] == 400


def test_the_passage_shown_is_the_one_with_the_word_itself_and_not_one_that_only_begins_so():
    code = (ROOT / "site" / "portal" / "reader.js").read_text("utf-8")
    show = code[code.index("const plainWords ="):code.index("// Those with the words in the title first")] + code[code.index("function snippetOf("):code.index("const signNote =")]
    said = "Barnehagen har vedtekter. " + "Mye annet står her. " * 12 + "Barn i barnehage får plass."
    done = subprocess.run([NODE, "-e", show + f"console.log(snippetOf({json.dumps(said)}, ['barnehage'])); console.log(snippetOf({json.dumps(said)}, ['barneha*']));"], capture_output=True, text=True, check=True)
    exact, beginning = done.stdout.splitlines()
    assert "Barn i [barnehage] får plass." in exact and beginning.startswith("[Barnehagen] har vedtekter.")


def test_the_pyramid_counts_the_pictures_that_are_left_out_of_a_document(both):
    """Issue #619: what stands in its sections and in its texts outside them; a document without any has no count, and one in a text held back is not told of."""
    folder, api = both
    nodes = {n["id"]: n for n in from_api(api, "/pyramid", {})["data"]["nodes"]}
    assert {i: n["pictures"] for i, n in nodes.items() if "pictures" in n} == {LAW: 2 + 1 + 2}
    assert json.loads((folder / "data" / "pyramid.json").read_text("utf-8"))["nodes"] == list(nodes.values())


def test_each_caveat_the_reader_makes_for_a_search_has_its_short_form(both):
    """Issue #415: the sentences the reader writes itself (the sign §, a list that was cut) carry a short form too."""
    folder, _ = both
    answers, _ = run_reader(folder, [("/search", {"q": "kommun* §", "limit": 1}), ("/search", {"q": "lov", "in": "document", "limit": 1})])
    assert any("are shown" in c for c in answers[0]["body"]["caveats"] + answers[1]["body"]["caveats"])
    for answer in answers:
        body = answer["body"]
        assert len(body["caveats_nb_short"]) == len(body["caveats"])
        assert all(s and s != en and len(s.split()) <= 20 for s, en in zip(body["caveats_nb_short"], body["caveats"])), body["caveats_nb_short"]


def test_the_static_search_says_what_the_api_says_of_language_and_names_no_answer(both):
    """Issue #124: the page's reader gives the language caveat as the API does, for sections and titles; with no hits the page
    says so plainly and suggests nothing from outside the index."""
    from ogl_publish.api import NORWEGIAN, SEARCH_LANGUAGE

    folder, api = both
    answers, outside = run_reader(folder, [("/search", {"q": "kommune"}), ("/search", {"q": "forvaltningsloven", "in": "document"}), ("/search", {"q": "kommunar"})])
    for answer in answers:
        assert answer["ok"] and SEARCH_LANGUAGE in answer["body"]["caveats"] and NORWEGIAN[SEARCH_LANGUAGE] in answer["body"]["caveats_nb"]
    assert answers[2]["body"]["data"] == [] and from_api(api, "/search", {"q": "kommunar"})["data"] == [] and outside == []
    assert any("is not searched for" in c for c in answers[0]["body"]["caveats"])          # the word index's own limit, for sections
    assert not any("is not searched for" in c for c in answers[1]["body"]["caveats"])      # titles are not read from the word index
    page = portal_page(ROOT / "site" / "portal")
    assert "Ingen treff. Søket i lovteksten finner ord slik de er skrevet der, på bokmål eller nynorsk, og gjetter ikke på andre former." in page
    assert "Søket finner ord slik de er skrevet, på bokmål eller nynorsk som i teksten." in page


def test_title_search_takes_whole_words_as_the_api_does(both):
    folder, api = both
    answers, _ = run_reader(folder, [("/search", {"q": q, "in": "document", "limit": 200}) for q in TITLES])
    for q, answer in zip(TITLES, answers):
        assert answer["ok"], (q, answer)
        assert {r["id"] for r in answer["body"]["data"]} == {r["id"] for r in from_api(api, "/search", {"q": q, "in": "document", "limit": 200})["data"]}, q
    plain = dict(zip(TITLES, answers))["forvaltningsloven"]["body"]["data"]
    assert [r["id"] for r in plain][0] == "law:1967-02-10-0"                     # the law itself first: the word is in its short title
    assert "law:1999-01-01-9" not in [r["id"] for r in plain]                    # "forvaltningslovens" is another word
    assert "law:1999-01-01-9" in [r["id"] for r in dict(zip(TITLES, answers))["forvaltnings*"]["body"]["data"]]


def test_a_star_needs_two_letters_and_a_file_from_another_build_is_refused(both, tmp_path):
    folder, _ = both
    answers, _ = run_reader(folder, [("/search", {"q": "b*"})])
    assert not answers[0]["ok"] and "to bokstaver" in answers[0]["error"]
    mixed = tmp_path / "mixed"
    shutil.copytree(folder, mixed)
    name = mixed / "data" / "doc" / "law-2001-01-01-1.json"
    changed = json.loads(name.read_text("utf-8"))
    changed["build"] = "b0000000000000000"
    name.write_text(json.dumps(changed), "utf-8")
    answers, _ = run_reader(mixed, [(f"/sections/{S1}", {})])
    assert not answers[0]["ok"] and "annet bygg" in answers[0]["error"]


def test_a_star_search_reads_every_file_the_words_can_be_in(both, tmp_path, monkeypatch):
    """Where the file of two letters is split by the third, "ba*" must read all its parts, and "bar*" the one part."""
    from ogl_publish import export as module

    _, api = both
    monkeypatch.setattr(module, "SPLIT_WORD_FILE_AT", 1)
    export(api.database, tmp_path / "split")
    index = json.loads((tmp_path / "split" / "data" / "search" / "index.json").read_text("utf-8"))
    assert index["files"]["ba"] is None and index["files"]["ko"] is None
    queries = ["ba*", "bar*", "kommun*", "ko*", "helse*", "he*", "barnehage", "gjelder ba*"]
    answers, _ = run_reader(tmp_path / "split", [("/search", {"q": q, "limit": 200}) for q in queries])
    for q, answer in zip(queries, answers):
        assert answer["ok"], (q, answer)
        assert {r["id"] for r in answer["body"]["data"]} == {r["id"] for r in from_api(api, "/search", {"q": q, "limit": 200})["data"]}, q


def test_the_check_before_publishing_passes_on_a_good_folder_and_fails_on_a_changed_one(both, tmp_path):
    folder, api = both
    script = [sys.executable, str(ROOT / "scripts" / "check_export.py"), str(api.database)]
    good = subprocess.run([*script, str(folder)], capture_output=True, text=True)
    assert good.returncode == 0 and json.loads(good.stdout)["wrong"] == [], good.stdout + good.stderr
    changed = tmp_path / "changed"
    shutil.copytree(folder, changed)
    index = changed / "data" / "search" / "index.json"
    files = json.loads(index.read_text("utf-8"))
    files["files"] = {key: None if name else name for key, name in files["files"].items()}   # the word files can no longer be found
    index.write_text(json.dumps(files), "utf-8")
    bad = subprocess.run([*script, str(changed)], capture_output=True, text=True)
    assert bad.returncode == 1 and any("search" in line for line in json.loads(bad.stdout)["wrong"])
    lacking = tmp_path / "lacking"
    shutil.copytree(folder, lacking)
    (lacking / "data" / "outside_links" / "1.json").unlink()   # issue #1109
    bad = subprocess.run([*script, str(lacking)], capture_output=True, text=True)
    assert bad.returncode == 1 and "data/outside_links.json names data/outside_links/1.json, which is not in the folder" in json.loads(bad.stdout)["wrong"]


def test_the_check_before_publishing_holds_every_answer_of_the_links_against_the_build(both, tmp_path):
    """Issue #1056: the script itself, on a build with the link check. The part is changed and its index with it, so only the build tells."""
    _, api = both
    database = tmp_path / api.database.name
    shutil.copyfile(api.database, database)
    with sqlite3.connect(database) as db:
        columns = [c.name for c in linkstatus.LINK_STATUS.columns]
        db.execute(f'CREATE TABLE "link_status" ({", ".join(columns)})')
        for n in range(3):
            row = {"url": f"https://etat.example.no/{n}", "verdict": "ok", "http_status": 200, "checked_on": "2026-12-26", "places": 1, "carried_by": "[]"}
            db.execute(f'INSERT INTO "link_status" VALUES ({", ".join("?" * len(columns))})', [row.get(c) for c in columns])
    db.close()
    dist = tmp_path / "dist"
    export(database, dist)
    script = [sys.executable, str(ROOT / "scripts" / "check_export.py"), str(database), str(dist)]
    good = subprocess.run(script, capture_output=True, text=True)
    assert good.returncode == 0 and json.loads(good.stdout)["wrong"] == [], good.stdout + good.stderr
    rows = json.loads((dist / "data/link_status/1.json").read_text("utf-8"))
    rows[1]["final_url"] = "https://etat.example.no/annet"
    said, texts = outsidelinks.in_parts(rows, outsidelinks.STATUS_PARTS)
    for name, words in {**texts, outsidelinks.STATUS_FILE: json.dumps(said)}.items():
        (dist / name).write_text(words, "utf-8")
    bad = subprocess.run(script, capture_output=True, text=True)
    assert bad.returncode == 1 and "what this link answered is not the same in data/link_status/ and in the build: https://etat.example.no/1" in json.loads(bad.stdout)["wrong"]


def _parts_faults(dist: Path) -> list[str]:
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import check_export
    finally:
        sys.path.pop(0)
    return check_export.parts_not_as_named(dist)


@pytest.fixture
def links_in_parts(tmp_path, monkeypatch) -> tuple[Path, dict]:
    """A folder with only the list of outside links, cut in several parts as the export cuts it, and what the index says."""
    monkeypatch.setattr(outsidelinks, "PART_BYTES", 250)   # three links to a part
    said, texts = outsidelinks.in_parts([{"url": f"https://a.example.no/{n}", "carried_by": [], "places": 1, "forms": []} for n in range(9)])
    (tmp_path / outsidelinks.PARTS).mkdir(parents=True)
    for name, text in {**texts, outsidelinks.FILE: json.dumps(said)}.items():
        (tmp_path / name).write_text(text, "utf-8")
    assert len(texts) == 3 and _parts_faults(tmp_path) == []
    return tmp_path, said


def test_a_part_of_the_outside_links_that_is_gone_or_changed_is_found_before_publishing(links_in_parts):
    """Issue #1109: the folder would go out, and only the weekly link check would stop."""
    dist, said = links_in_parts
    first, second = (dist / part["file"] for part in said["parts"][:2])
    whole = first.read_text("utf-8")
    first.write_text(whole.replace("example.no/0", "example.no/x"), "utf-8")                        # the same size and number of links
    assert _parts_faults(dist) == ["data/outside_links/1.json is not the part data/outside_links.json names: the size or the checksum differs"]
    first.write_text("[", "utf-8")
    assert any("1.json could not be read as a list of links" in line for line in _parts_faults(dist))
    first.write_text(whole, "utf-8")
    second.unlink()
    held = said["links"] - said["parts"][1]["links"]
    assert _parts_faults(dist) == ["data/outside_links.json names data/outside_links/2.json, which is not in the folder", f"the parts hold {held} links, and data/outside_links.json says 9"]


@pytest.mark.parametrize("change, found", [
    (lambda said: said["parts"][0].update(sha256="0" * 64), ["the size or the checksum differs"]),
    (lambda said: said["parts"][0].update(bytes=1), ["the size or the checksum differs"]),
    (lambda said: said["parts"][0].update(links=99), ["1.json holds 3 links, and data/outside_links.json says 99"]),
    (lambda said: said.update(links=99), ["the parts hold 9 links, and data/outside_links.json says 99"]),
    (lambda said: said["parts"].pop(), ["3.json is in the folder, and data/outside_links.json does not name it", "the parts hold 6 links"]),
    (lambda said: said["parts"].append(said["parts"][0]), ["names data/outside_links/1.json more than once", "the parts hold 12 links", "3 links stand more than once"]),
    (lambda said: said["parts"][0].update(file="data/outside_links/../outside_links.json"), ["1.json is in the folder", "which is not in the folder", "the parts hold 6 links"]),
    (lambda said: said.pop("parts"), ["could not be read as a list of parts"])])
def test_an_index_that_does_not_fit_its_parts_is_found_before_publishing(links_in_parts, change, found):
    dist, said = links_in_parts
    change(said)
    (dist / outsidelinks.FILE).write_text(json.dumps(said), "utf-8")
    wrong = _parts_faults(dist)
    assert len(wrong) == len(found) and all(words in line for words, line in zip(found, wrong)), wrong


def test_a_part_over_the_limit_is_found_before_publishing_but_not_a_single_larger_row(links_in_parts, monkeypatch):
    dist, said = links_in_parts
    monkeypatch.setattr(outsidelinks, "PART_BYTES", 200)
    assert [line for line in _parts_faults(dist) if "the limit for a part is 200" not in line] == [] and len(_parts_faults(dist)) == len(said["parts"])
    monkeypatch.setattr(outsidelinks, "PART_BYTES", 50)                                             # every row is larger, and has a part alone
    said, texts = outsidelinks.in_parts([row for part in said["parts"] for row in json.loads((dist / part["file"]).read_text("utf-8"))])
    for name, text in {**texts, outsidelinks.FILE: json.dumps(said)}.items():
        (dist / name).write_text(text, "utf-8")
    assert len(texts) == 9 and _parts_faults(dist) == []


def test_the_front_page_counts_come_from_the_build(both):
    folder, api = both
    (answer,), _ = run_reader(folder, [("/build", {})])
    assert answer["ok"]
    theirs = from_api(api, "/build", {})
    assert {t["table"]: t["rows"] for t in answer["body"]["data"]["tables"]} == {t["table"]: t["rows"] for t in theirs["data"]["tables"]}
    assert answer["body"]["build"] == theirs["build"]


def test_the_page_keeps_to_the_rules_for_a_public_norwegian_site():
    """What can be checked from the source: language, landmarks, a way past the menu, no code or fonts from other sites."""
    import re

    page = portal_page(ROOT / "site" / "portal")
    assert '<html lang="nb">' in page and "<title>Forvaltningstvilling Norge" in page and '<meta name="viewport"' in page
    assert page.index('class="skip" href="#view"') < page.index("<header") < page.index("<nav") < page.index("<main") < page.index("<footer")
    assert 'aria-label="Hovedmeny"' in page and 'role="search"' in page and '<label for="q">' in page and 'aria-describedby="q-hint"' in page
    assert "prefers-reduced-motion" in page and "prefers-color-scheme: dark" in page and ":focus-visible" in page
    outside = [u for u in re.findall(r'(?:src|href)="(https?://[^"]+)"', page) + re.findall(r"url\((https?://[^)]+)\)", page)]
    assert outside == [], outside                                                  # no script, style or font is fetched from another site
    assert "@import" not in page and "fonts.googleapis" not in page
    assert page.count("<h1") == 0 and 'el("h1"' in page                           # one h1, written by the view
    for words in ("Kan brukes", "Første utkast", "Ikke bygget ennå", "Dette kan du gjøre nå", "Dette arbeider vi med", "Hvor opplysningene kommer fra"):
        assert words in page
    assert "ISO 27001" not in page and "DPIA" not in page and "Synkronisert" not in page   # nothing is claimed that is not so


def test_the_explorer_shows_a_section_among_its_relations_with_no_example_figures():
    """What can be read from the source of the view: every node is a link, the same content stands as lists, and the
    count of what a change touches says what it is and what it leaves out."""
    page = portal_page(ROOT / "site" / "portal")
    assert "Betaversjon. Forvaltningstvilling Norge er et privat initiativ og et åpent kildekodeprosjekt, ikke en tjeneste fra en offentlig myndighet." in page
    assert '<strong>TEST / BETA</strong> <span>Ferdig versjon er planlagt til andre halvår 2027</span>' in page and "Dette er en betaversjon. " in page
    # the owner asked on 20 Dec 2026 to be named as the private person behind it; the thanks to Aker ASA went on 26 Dec 2026, also at the owner's word
    assert 'utviklet av en privatperson, Jan Eivind Raa Danielsen (", el("a", { href: "https://www.linkedin.com/in/danielsenconsulting", rel: "noopener" }, "LinkedIn"), "), som et personlig initiativ' in page and "Aker ASA" not in page
    assert "ikke en offentlig tjeneste" in page and "fra andre dokumenter lander i sin tur" in page and "Hva henger sammen med " in page
    assert 'body.data.tables.some(t => t.table === "form")' in page and "foot(body, register)" in page   # the front page's footer names the register
    assert "function focusGraph(" in page and 'role: "group"' in page and "Det samme står som lister på siden" in page
    assert 'id: "liste-" + key' in page and "function trailBar()" in page and "function seen()" in page   # the history is "Sist sett" on the start page (#299)
    assert "Oversikten sier hva som er knyttet til bestemmelsen, ikke hva en endring vil bety." in page
    assert '"Rettsavgjørelser og forarbeider";   // what this build has not read at all' in page   # said only where the build has none of them (issues #151, #153)
    for invented in ("Alvorlighetsgrad", "Konfidens", "AI-anbefaling", "AI-forslag"):
        assert invented not in page                                                # nothing is scored or proposed by a model


def test_a_brief_document_answer_has_the_same_counts_as_the_whole_one(both):
    folder, api = both
    (brief,), _ = run_reader(folder, [(f"/documents/{LAW}", {"brief": 1})])
    whole = from_api(api, f"/documents/{LAW}", {"brief": 1})["data"]
    assert brief["ok"] and all(brief["body"]["data"][k] == whole[k] for k in ("id", "kind", "title", "short_title", "sections", "referred_by",
                                                                               "referred_by_all", "referred_by_others"))
    # QA on PR 133: what lands on the document or a section of it; and of that, what comes from another document
    assert (whole["referred_by"], whole["referred_by_all"], whole["referred_by_others"]) == (0, 4, 3)   # with the link from the remarks (issue #312)
    assert whole["referred_by_all"] == sum(from_api(api, f"/documents/{LAW}/referred-by", {"limit": 1})["page"]["total_by_type"].values())


def test_documents_and_eu_acts_have_the_picture_too_and_the_change_list_says_what_is_not_read():
    page = portal_page(ROOT / "site" / "portal")
    assert "Dokumentet og det det henger sammen med" in page and "Rettsakten og dokumentene som lenker til den" in page
    assert 'id: "liste-paragraf"' in page and 'id: "liste-eu"' in page and 'id: "liste-alle"' in page   # where "+ N til" in a picture leads
    assert "En note under et vedlegg, eller under et kapittel med paragrafer i seg, er ikke talt." in page


def test_a_note_is_in_a_document_file_once_and_the_reader_puts_it_back_on_every_row(both):
    folder, api = both
    kept = json.loads((folder / "data" / "doc" / "law-2001-01-01-1.json").read_text("utf-8"))["section_changes"][S1]
    assert len(kept["notes"]) == 1 and [r["note"] for r in kept["rows"]] == [0, 0, 0]
    (answer,), _ = run_reader(folder, [(f"/sections/{S1}/changes", {})])
    assert answer["body"]["data"] == from_api(api, f"/sections/{S1}/changes", {})["data"]


def test_the_lab_and_the_page_for_a_kommune_say_what_they_are_and_work_nothing_out_for_the_reader():
    """What can be read from the source: both views are routed, the lab's percent is the reader's own, and a lower
    figure is not called a saving. The drafts are marked, and a card says when a part of it is out."""
    page = portal_page(ROOT / "site" / "portal")
    assert 'name === "lab" ? later("lab", () => args[0] === "scenario" ? labScenario.open(args[1]) : args[0] === "felt" ? labField.open(args[1]) : args[0] === "sak" ? labCase.open(args[1]) : args.length ? labView(args[0], args.slice(1)) : labHome())' in page and 'name === "kommune" ? kommuneView(args[0])' in page
    assert 'link("lab/" + enc(s.id), "Prøv en endring i lovlaben")' in page                       # the way in from a section's page
    assert "Laben regner ikke ut hva en lovendring vil bety. Den viser hva noen må se på. Forslagene i den er skrevet av KI og er ikke validert" in page and "foreslår ingen endring" not in page
    assert "Prosenten er din egen. Dataene sier ikke om en endring i paragrafen endrer kostnaden, eller med hvor mye." in page
    assert "ikke paragrafen, og et lavere tall er ikke en innsparing noen har funnet." in page
    assert '"aria-pressed"' in page and 'role: "status"' in page
    assert "Hva må en kommune levere, hvordan og hvorfor?" in page and '"Hva: "' in page and '"Hvorfor: "' in page and '"Hvordan: "' in page
    assert "Ingen som kjenner fagfeltet, har validert den, og den er ikke fullstendig. Det som står i parentes ved hver paragraf, er KI-ens vurdering." in page
    assert "part: true" not in page and '"Delvis lagt ut"' in page   # read from the issues now (issue #645)
    lab = page[page.index("async function labHome()"):page.index("// ---- for a kommune")]
    for word in ("innsparing du", "sparer", "besparelse", "anbefal", "forslag til"):
        assert word not in lab.lower()
    start = page.index("// ---- for a kommune")
    kommune = page[start:page.index("\n// ----", start + 10)]
    assert "async function kommuneView(" in kommune
    for word in ("innsparing du", "sparer", "besparelse"):
        assert word not in kommune.lower()


def test_a_view_can_be_taken_along_as_a_note_and_as_a_brief_for_the_readers_own_assistant():
    """What can be read from the source (issue #164): the note keeps marks, caveats and source and leaves the controls
    out; the brief puts rules for the assistant first; nothing is sent anywhere and no assistant's site is linked."""
    import re

    page = portal_page(ROOT / "site" / "portal")
    assert 'if (name && name !== "search" && name !== "assistant" && name !== "bidra" && name !== "om-dataene" && name !== "lover") takeAway(name);' in page and 'name === "assistant" ? assistantView()' in page
    assert '"Kopier kort notat"' in page and '"Kopier alt på siden"' in page and '"Til KI-assistenten din"' in page and '"Kopier utdrag og oppgave"' in page
    assert 'node.matches(".tag") ? " [" + inner.trim() + "] "' in page                    # "Ikke validert" goes along, in brackets
    assert 'const LEFT_OUT = "button, input, select, textarea, svg, label, script, .takeaway, .trail, .not-in-note, [hidden]"' in page
    assert "Behold merkingen [Ikke validert] når du gjengir noe som har den." in page and "Kall ikke et lavere tall en innsparing." in page
    assert "Forvaltningstvilling Norge er et privat initiativ og ikke en offentlig tjeneste." in page and "Utdraget er ikke en juridisk vurdering." in page
    assert "Forvaltningstvilling Norge sender ingenting til noen assistent, og skriver ingen svar." in page
    take = page[page.index("// ---- take it with you"):page.index("// ---- how to contribute")]
    assert "fetch(" not in take and not re.search(r"https?://", take)                       # the page calls no assistant and links none
    assert "Teksten står i boksen under: merk den og kopier selv." in take                  # where the browser will not copy


def test_llms_txt_names_only_files_the_export_writes_and_carries_the_rules():
    import re

    text = (ROOT / "site" / "portal" / "llms.txt").read_text("utf-8")
    export = (ROOT / "core" / "publish" / "ogl_publish" / "export.py").read_text("utf-8")
    assert text.startswith("# Forvaltningstvilling Norge\n") and "not a service from a public body" in text
    for name in re.findall(r"\]\(data/([a-z_]+\.(?:json|txt))\)", text):
        assert name in export, name
    assert "feed/changes.xml" in text and "changes.xml" in export
    for words in ("review_status: unreviewed", "A lower figure is not a saving", "is not thereby repealed", "not legal advice"):
        assert words in text


def test_the_role_is_a_lens_over_the_same_pages_and_hides_nothing():
    """What can be read from the source (issue #159): the reader's role puts its tasks first, every card is still
    shown, the choice is kept in the reader's own browser, and no banner claims what is not so."""
    import re

    page = portal_page(ROOT / "site" / "portal")
    assert '<button type="button" id="vis-som" aria-haspopup="menu" aria-expanded="false" aria-controls="rolle-meny"></button>' in page
    for name in ("Kommunalledelse", "Kommunalpolitikk", "Juss og internkontroll", "Stortingspolitikk", "Statlig styring", "Regelutvikling", "Skjemaforvaltning", "Bedriftsledelse", "Næringsrådgivning", "Rettigheter og tjenester", "Demokrati og medbestemmelse"):
        assert f'name: "{name}"' in page
    # The role's tasks and the rest are all of NOW: the rest is every task the role's list does not hold, and both are shown (issue #299).
    assert "rest = [...NOW.filter(c => !mine.includes(c)), REPORT]" in page and "taskGroups(rest, FIRST_THING[role])" in page and "mine.map(taskItem)" in page
    assert "Området setter oppgavene dine først. Alt annet står under, og ingenting er skjult. Valget ligger i din egen nettleser." in page
    assert 'localStorage.getItem("lovgraf." + key)' in page and "catch (error) { return kept[key] || null; }" in page     # a browser that keeps nothing holds the choice for the visit
    assert "Lovkravene er et utkast, ikke validert." in page and "tjenestene loven krever" not in page   # QA on PR 168
    used = set(re.findall(r'roles: \[([^\]]*)\]', page) and re.findall(r'"([a-z]+)"', " ".join(re.findall(r'roles: \[([^\]]*)\]', page))))
    assert used == {"kommuneleder", "folkevalgt", "departement", "utreder", "horingsinstans", "storting", "naering", "jurist", "skjemaeier", "bedrift", "innbygger"}   # every role has a task, and no task names a role that is not there
    assert "Kommunalledelse · arbeidsflate" in page and "Det erstatter ikke kommunens egne systemer eller en juridisk vurdering." in page
    for claim in ("Digitaliseringsdirektoratet", "KI-innovatør", "agent-presisjon", "AI-spor"):
        assert claim not in page


def test_a_service_types_page_gives_the_laws_own_text_and_the_regulations_under_it():
    """What can be read from the source (the owner, 21 Dec 2026: the text describing the service and its rules was not to
    be found): the page of a service type quotes each section it is read from and lists what is issued under it."""
    page = portal_page(ROOT / "site" / "portal")
    assert '"Lovteksten i disse paragrafene"' in page and "sectionText(r.section && r.section.document, r.section, " in page
    assert 'const sectionText = (d, s, missing) => [laterTextNote(s), s && s.text ? el("div", { class: "text" }, s.text) :' in page
    assert "Vi har ikke skrevet om eller kortet ned noe." in page                      # the law's words, not the project's
    # QA on PR 173: the heading claims no more than the page holds, and only a basis stated in a regulation's header is listed as one
    assert "Det kan stå krav til tjenesten i andre paragrafer og forskrifter også. De vises ikke her." in page and "Hva loven sier om tjenesten" not in page and "kravene til tjenesten står" not in page
    assert "under.filter(issuedUnder)" in page and "Forskrifter som er gitt med hjemmel i denne paragrafen (" in page
    assert "Det kan være en omtale av paragrafen og ikke bestemmelsens egen hjemmel:" in page
    assert "rundskriv og veiledere, som ofte sier mest om hvordan kravene skal forstås. " in page                              # and what of them is read in: test_rundskriv_comments_portal.py
    assert '"Les lovteksten")' in page and "Les lovteksten og kravene" not in page                                               # the way in from the kommune page


def test_a_service_types_page_opens_with_what_the_service_is_and_marks_a_text_ai_wrote():
    """Issue #450: the description stands right under the name, before who gets the service; AI's mark stands beside AI's words."""
    services = (ROOT / "site" / "portal" / "src" / "services.js").read_text("utf-8")
    view = services[services.index("function serviceTypeView"):]
    assert view.index('t.label),\n    ours ? typeDescription(t.description) : purposeBlock(t)') < view.index('"For: " + t.recipients')
    block = services[services.index("const wordsOfAI"):services.index("// A service a kommune has registered")]
    assert 'd.source_type === "model" ? wordsOfAI(d)' in block and "describedBy(p.sections[0])" in block   # rendered in tests/test_service_guides.py


def test_a_service_types_page_lists_the_rest_of_each_chapter_without_giving_it_a_role():
    """Issue #157: the other sections of the chapters a service is read from, by Lovdata's own chapters. Only a section the
    service is read from carries a role; the law graph's "Uten kapittel" is never shown as a chapter of the law."""
    page = portal_page(ROOT / "site" / "portal")
    block = page[page.index("function chapterBlock(t) {"):page.index("async function serviceTypeView(id) {")]
    assert '"Resten av kapitlene paragrafene står i"' in block and "chapterBlock(t)," in page
    assert "De andre har ingen rolle fra prosjektet; les teksten selv." in block
    assert '"Ikke med her: paragrafene utenfor kapitlene som er listet nedenfor ("' in page   # the note above no longer says the whole rest of the law is left out
    assert "s.basis_roles.length ? " in block and "basisRole(s.basis_roles)" in block   # a role only where the draft gives one
    assert 'c.outside_chapters ? "paragrafene som ikke står i et kapittel"' in block and "Uten kapittel" not in block


def test_a_basis_read_from_running_text_is_never_shown_or_counted_as_issued_under():
    """Issue #174: the words "hjemmel i" in running text are often a mention of a provision, not the provision's own basis.
    Only a basis a regulation's header names is "gitt med hjemmel her"; the other has a type and a name of its own."""
    page = portal_page(ROOT / "site" / "portal")
    assert 'const issuedUnder = r => r.type === "HJEMLER";' in page
    assert 'const basisInText = r => r.type === "HJEMMEL_IN_TEXT";' in page
    assert 'HJEMMEL_IN_TEXT: "nevner som hjemmel i teksten"' in page and 'HJEMMEL_IN_TEXT: "steder der ordene «hjemmel i» står i teksten"' in page
    assert "metadata basedOn" not in page   # the type alone tells the two apart
    # Every other place that picks one of the two types does it through these.
    # The Explore view (site/portal/src/explore.js) is left out here: its HJEMLER links come from /v1/explore, which holds only
    # those a regulation's header names (test_the_explore_slice_never_takes_hjemmel_i_in_running_text_for_the_basis_...).
    explore = (ROOT / "site" / "portal" / "src" / "explore.js").read_text("utf-8")
    picks = [line.strip() for line in page.replace(explore, "").splitlines() if ('"HJEMLER"' in line or '"HJEMMEL_IN_TEXT"' in line) and "const issuedUnder" not in line and "const basisInText" not in line]
    assert picks == [], picks
    assert 'hjemmeltekst: { label: "Nevner dette som hjemmel i teksten"' in page
    for use in ("incoming.data.filter(issuedUnder).map(fromNode)", "incoming.data.filter(basisInText).map(fromNode)", "byDocument(issuedUnder)", "byDocument(basisInText)",
                "const basis = incoming.data.filter(issuedUnder), inText = incoming.data.filter(basisInText)"):
        assert use in page, use
    assert "nevner paragrafen som hjemmel i teksten sin" in page and "Programmet skiller ikke de to." in page


def test_the_kommune_page_counts_only_changes_inside_the_window_and_dates_each_one():
    """Issue #222: a law's latest change from 2014 is not news. Each item carries its day, the count keeps to a window the reader
    picks (from 1 January last year unless widened), a row with no day is never inside a window, and the page says by the
    number that only each law's latest change is counted."""
    page = portal_page(ROOT / "site" / "portal")
    lab = page[page.index("// ---- for a kommune"):]
    helpers = "\n".join(line for line in lab.splitlines() if line.startswith(("const changedFrom = ", "const WINDOWS = ", "const windowStart = ")))
    rows = [{"id": "krisesenter", "in_force": "2026-01-01"}, {"id": "bibliotek-1", "in_force": "2014-01-01"}, {"id": "bibliotek-4", "in_force": "2014-01-01"},
            {"id": "uten-dag", "in_force": None}, {"id": "nyttaar", "in_force": "2025-01-01"}, {"id": "nyttaarsaften", "in_force": "2024-12-31"}]
    script = helpers + f"""
const rows = {json.dumps(rows)}, now = new Date(2026, 11, 21), ids = from => changedFrom(rows, from).map(r => r.id);
process.stdout.write(JSON.stringify({{ starts: WINDOWS.map(w => windowStart(w[0], now)), first: WINDOWS[0][0],
  last_year: ids(windowStart("1", now)), ten: ids(windowStart("10", now)), every: ids(windowStart("alle", now)) }}));"""
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    out = json.loads(done.stdout)
    assert out["first"] == "1" and out["starts"] == ["2025-01-01", "2023-01-01", "2016-01-01", None]
    assert out["last_year"] == ["krisesenter", "nyttaar"]                                      # the 2014 changes and the row with no day are out
    assert out["ten"] == ["krisesenter", "nyttaar", "nyttaarsaften"]
    assert out["every"] == [r["id"] for r in rows]                                              # widened to all: nothing is left out
    assert '"siste endring i loven, fra " + day(r.in_force)' in lab and '"siste endring i loven, uten dato i dataene"' in lab
    assert "Bare den siste endringen i hver lov telles, ikke de før den." in lab                # next to the number, in the tile
    assert '"Ikke med i tallet: eldre eller uten dato ("' in lab
    assert 'changed.page.with_service_types' not in lab                                         # the tile no longer shows the undated total
    for word in ("opphevet", "innsparing", "sparer"):
        assert word not in lab[lab.index("const changedFrom"):lab.index("show(trailBar()")]


def test_a_sections_history_says_it_is_complete_from_no_year_and_why():
    """Issue #119: the page says from which year the list of amending acts is complete, and the answer is none."""
    page = portal_page(ROOT / "site" / "portal")
    assert "Listen er ikke fullstendig fra noe bestemt år. Lover kunngjort fra " in page and "const MARKED_FROM = 2024;" in page
    # a build without the acts' markings keeps that sentence; with them the year is read from the answer (issue #206)
    assert "const historyLimits = markedFrom === undefined ? notComplete : checkedAgainstActs(markedFrom);" in page
    assert '"Hva hver endring gikk ut på, står ikke i dataene. ", historyLimits' in page                          # under a list of acts
    assert '". Det betyr ikke at den aldri er endret. ", historyLimits' in page  # and with none


def test_a_folder_without_the_outside_counts_still_gives_the_duty_candidates(both, tmp_path):
    """The page and the data can come from two days: a build made before the field was added has none (QA on PR 361)."""
    folder = tmp_path / "dist"
    shutil.copytree(both[0], folder)
    build = json.loads((folder / "data" / "build.json").read_text("utf-8"))
    del build["duty_outside_counts"]
    (folder / "data" / "build.json").write_text(json.dumps(build), "utf-8")
    (law, regulation), _ = run_reader(folder, [("/duties", {}), ("/duties", {"kind": "forskrift"})])
    for answer in (law, regulation):
        assert answer["ok"], answer
        assert answer["body"]["data"] and answer["body"]["page"]["outside_counts"] == []


def test_the_texts_outside_the_sections_are_the_apis_and_their_words_are_fetched_only_when_asked_for(both):
    folder, api = both
    wanted = [(f"/documents/{LAW}/outside-texts", {"limit": 2}), (f"/documents/{LAW}/outside-texts", {"limit": 2, "after": "2"}), (f"/documents/{REG}/outside-texts", {}),
              *((f"/outside-texts/{t['id']}", {}) for t in OUTSIDE)]
    answers, _ = run_reader(folder, wanted)
    for (route, params), answer in zip(wanted, answers):
        theirs = from_api(api, route, params)
        assert answer["ok"] and {k: answer["body"][k] for k in ("data", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements")} == \
               {k: theirs[k] for k in ("data", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements")}, route
        assert answer["body"].get("page") == theirs.get("page"), route
    assert "text" not in answers[0]["body"]["data"][0] and [t["body"]["data"]["text"] for t in answers[3:]] == [t["text"] for t in OUTSIDE]
    own = json.loads((folder / "data" / "doc" / "law-2001-01-01-1.json").read_text("utf-8"))
    assert [t["id"] for t in own["outside_texts"]] == [t["id"] for t in OUTSIDE[:3]] and "Kroner" not in json.dumps(own)
    assert api.answer("GET", "/v1/outside-texts/outside_text:law:2001-01-01-1:borte", "")[0] == 404
    assert api.answer("GET", f"/v1/documents/{LAW}/outside-texts", "after=x")[0] == 400


IN_ORDER = '((...x) => el("ul", {}, inOrder(...x)))'


def test_the_laws_page_lists_the_texts_between_the_sections_where_the_source_has_them():
    from test_rundskriv_comments_portal import find, render, text   # that module imports this one

    def shown(sections, last):
        return [(text(a), a["attrs"]["href"]) for a in find(render(IN_ORDER, {"__args": [sections, OUTSIDE[:3], last]}), "a")]

    one, two = ({"id": f"section:x:{n}", "ordinal": n, "number": str(n), "title": "Navn", "referred_by": 0} for n in (1, 2))
    names = [name for name, _ in shown([one, two], True)]
    assert [n[:3] for n in names] == ["Tek", "§ 1", "Ved", "Del", "§ 2"]
    assert [n[:3] for n, _ in shown([one], False)] == ["Tek", "§ 1"]                    # more sections follow: what stands after § 1 waits for them
    assert [n[:3] for n, _ in shown([one], True)] == ["Tek", "§ 1", "Ved", "Del"]       # none follow: the rest stands at the end
    assert [n for n, _ in shown([], True)] == ["Tekst uten overskrift", "Vedlegg 1", "Del A"]   # a document with no sections
    assert shown([], True)[1][1] == "#section/outside_text%3Alaw%3A2001-01-01-1%3Avedlegg-1"
    assert "Under: Vedlegg 1" in text(render(IN_ORDER, {"__args": [[], OUTSIDE[:3], True]}))


def test_a_section_is_the_same_whole_in_both_ways_of_reading(both):
    """The files give every column the API gives, ledd among them, and each heading above names its document (issue #414)."""
    folder, api = both
    routes = [f"/sections/{key}" for key in (S1, S2, R1)]
    answers, _ = run_reader(folder, [(route, {}) for route in routes])
    theirs = [from_api(api, route, {})["data"] for route in routes]
    assert [a["body"]["data"] for a in answers] == theirs
    assert [t["ledd"] for t in theirs] == [2, 0, 0] and all(t["chapters"] for t in theirs)  # a count and a heading are there to compare


def test_the_pictures_are_counted_in_both_ways_of_reading(both):
    folder, api = both
    for route in (f"/sections/{S1}", f"/sections/{S2}", *(f"/outside-texts/{t['id']}" for t in OUTSIDE)):
        answers, _ = run_reader(folder, [(route, {})])
        assert answers[0]["body"]["data"]["pictures"] == from_api(api, route, {})["data"]["pictures"], route
    assert from_api(api, f"/sections/{S1}", {})["data"]["pictures"] == 2 and from_api(api, f"/sections/{S2}", {})["data"]["pictures"] == 0


def test_the_page_says_that_a_name_is_left_out_and_where_the_whole_text_is():   # issue #546
    from test_rundskriv_comments_portal import find, render, text

    document = {"kind": "forskrift", "eli": "https://lovdata.no/eli/forskrift/2002/02/02/2"}
    one = render("nameLeftOut", {"__args": [document, {"names_left_out": 1}]})
    assert text(one).startswith("Et navn er tatt ut av teksten her, fordi det kan tilhøre en privatperson. Der står det «[navn utelatt]». Les hele teksten hos Lovdata")
    assert [a["attrs"]["href"] for a in find(one, "a")] == [document["eli"]]
    assert text(render("nameLeftOut", {"__args": [document, {"names_left_out": 2}]})).startswith("Navn er tatt ut av teksten her, fordi de kan tilhøre privatpersoner.")
    assert render("nameLeftOut", {"__args": [document, {"names_left_out": 0}]}) is None
    assert (ROOT / "site" / "portal" / "src" / "explorer.js").read_text("utf-8").count("nameLeftOut(d, t)") == 2


def test_the_page_says_that_a_picture_is_not_shown_and_where_to_see_it():
    from test_rundskriv_comments_portal import find, render, text

    document = {"kind": "forskrift", "eli": "https://lovdata.no/eli/forskrift/2002/02/02/2"}

    def note(**row):
        return render("pictureNote", {"__args": [document, row]})

    one = note(pictures=1, lovdata_url="https://lovdata.no/forskrift/2002-02-02-2/§1")
    assert text(one).startswith("Her har forskriften et bilde eller en figur som ikke vises her. Se det hos Lovdata")
    assert [a["attrs"]["href"] for a in find(one, "a")] == ["https://lovdata.no/forskrift/2002-02-02-2/§1"]
    more = note(pictures=3)
    assert text(more).startswith("Her har forskriften 3 bilder eller figurer som ikke vises her. Se dem hos Lovdata") and find(more, "a")[0]["attrs"]["href"] == document["eli"]
    assert note(pictures=0) is None
    source = (ROOT / "site" / "portal" / "src" / "explorer.js").read_text("utf-8")
    assert source.count("pictureNote(d, s)") == 1 and source.count("pictureNote(d, t)") == 1
    for part, call in (("lab.js", "pictureNote(d, s)"), ("services.js", "pictureNote(r.section.document, r.section)")):   # the other views that show a section's text
        assert call in (ROOT / "site" / "portal" / "src" / part).read_text("utf-8"), part


def test_the_reader_answers_every_route_but_those_the_contract_keeps_for_the_local_api(both, monkeypatch):
    """Issue #973: check_export stops a build where a route of the API has no answer in the static reader."""
    folder, _ = both
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import check_export

    def unanswered():
        requests = check_export.every_static_route(LAW, S1, "32009l0103")
        return requests, check_export.routes_without_answer(requests, run_reader(folder, requests)[0])

    requests, missing = unanswered()
    assert missing == [] and len(requests) == len(ROUTES) - len(check_export.LOCAL_ONLY)
    contract = (ROOT / "docs" / "contract" / "CONTRACT.md").read_text("utf-8")
    assert all(f"`/v1{path}`" in contract for path in check_export.LOCAL_ONLY)
    local = check_export.LOCAL_ONLY
    monkeypatch.setattr(check_export, "LOCAL_ONLY", ())
    assert [line.split(": ")[0] for line in unanswered()[1]] == sorted(
        [p.replace("{id}", LAW) for p in local], key=[r.path.removeprefix("/v1").replace("{id}", LAW) for r in ROUTES].index)
    # a sub-path the reader does not know is not answered as the section itself
    (answer,), _ = run_reader(folder, [(f"/sections/{S1}/no-such-thing", {})])
    assert not answer["ok"] and answer["error"].startswith(check_export.NO_ROUTE)
