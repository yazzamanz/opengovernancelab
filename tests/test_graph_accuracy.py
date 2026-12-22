"""How often the graph is right, counted on a drawn sample (issues #198 and #116). No network and no pack."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from ogl_ontology.accuracy import compare_references, figures, interval, judge_link, measure
from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.build import OPEN_DOCUMENTS, Input
from ogl_publish.export import export
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import accuracy, modeltext
from ogl_publish.tables import Column, Table
from ogl_publish.store import load

from test_portal_reader import NODE, ROOT, run_reader
from test_publish import get, make_build

LAB = ROOT / "core" / "ontology" / "lab"
sys.path.insert(0, str(LAB))
import run_graph_accuracy as lab  # noqa: E402


def kept(name: str) -> dict:
    return json.loads((LAB / "graph_accuracy_test" / f"{name}.json").read_text("utf-8"))


def result() -> dict:
    return measure(*(kept(n) for n in ("sample", "count_sections", "count_links", "graph_answer", "second_reading")))


# --- the arithmetic ------------------------------------------------------------------------------------------------

def test_the_interval_is_wilsons_and_nothing_is_a_share_of_nothing():
    assert interval(46, 50) == (0.812, 0.968)
    assert interval(5, 5) == (0.566, 1.0) and interval(0, 5) == (0.0, 0.434) and interval(0, 0) == (None, None)


S = "section:2001-01-01-1:p1"


def ref(document: str, **more) -> dict:
    return dict({"section": S, "document": document, "place": "p"}, **more)


def test_references_are_sorted_by_who_found_them_and_unsure_is_kept_out_of_the_shares():
    count = [ref("law:a", answer="yes"), ref("law:b", answer="yes"), ref("law:c", answer="no"), ref("law:d", answer="unsure"), ref("law:e", answer="no")]
    graph = {S: [{"document": d, "place": "p"} for d in ("law:a", "law:c", "law:d", "law:f")]}
    second = [ref("law:b", verdict="graph_missed"), ref("law:c", verdict="graph_wrong"), ref("law:f", verdict="reader_missed")]
    rows = compare_references(count, graph, second)
    assert {r["document_id"]: r["found_by"] for r in rows} == {"law:a": "both", "law:b": "count", "law:c": "graph", "law:d": "unsure", "law:f": "graph"}
    by = {f["id"]: (f["hits"], f["of"], f["unsure"]) for f in figures(rows, [])}
    assert by["uc1_precision_first"] == (1, 3, 1) and by["uc1_found_first"] == (1, 2, 1)
    assert by["uc1_precision"] == (2, 3, 1) and by["uc1_found"] == (2, 3, 1)   # what the reader missed is right after the second reading


@pytest.mark.parametrize("second", [[], [ref("law:a", verdict="reader_wrong")], [ref("law:b", verdict="graph_wrong"), ref("law:a", verdict="graph_wrong")]])
def test_a_difference_must_be_read_again_with_a_verdict_of_its_side_and_nothing_else_may_be(second):
    with pytest.raises(ValueError):
        compare_references([ref("law:a", answer="yes")], {S: [{"document": "law:a", "place": "p"}, {"document": "law:b", "place": "p"}]}, second)


LANDED = {"landed_document": "law:a", "landed_number": "3", "document_in_packs": True, "numbers_in_packs": ["3"]}


@pytest.mark.parametrize("stated, numbers, landed, outcome", [
    ("section", ["3"], {}, "right"), ("sections", ["2", "3"], {}, "right"), ("section", ["3a"], {"landed_number": "3A"}, "right"),
    ("section", ["4"], {}, "wrong"), ("section", ["3"], {"landed_document": "law:b"}, "wrong"), ("document", [], {}, "wrong"),
    ("section", ["3"], {"landed_number": None}, "missed"), ("document", [], {"landed_number": None}, "right_document"),
    ("section", ["3"], {"landed_number": None, "numbers_in_packs": []}, "not_in_the_packs"),
    ("document", [], {"landed_number": None, "landed_document": None, "document_in_packs": False}, "not_in_the_packs"), ("unsure", [], {}, "unsure")])
def test_where_a_stated_basis_landed(stated, numbers, landed, outcome):
    assert judge_link({"stated": stated, "document": "law:a", "numbers": numbers}, dict(LANDED, **landed)) == outcome


# --- the net, which shares no code with the graph --------------------------------------------------------------------

PAGE = """<html><body><header class="documentHeader"><dl><dt class="titleShort">x</dt><dd class="titleShort">{short}</dd><dt class="title">x</dt>
<dd class="title">{title}</dd><dt class="basedOn">x</dt><dd class="basedOn">{basis}</dd></dl></header><main class="documentBody">{body}</main></body></html>"""


def document(name: str, title: str, body: str, short: str = "", basis: str = "") -> lab.Document:
    return lab.read_document((name, PAGE.format(title=title, short=short, body=body, basis=basis).encode("utf-8")))


def article(number: str, text: str, after: str = "") -> str:
    return (f'<article class="legalArticle" data-name="§{number}" id="paragraf-{number}"><h3 class="legalArticleHeader">§ {number}</h3>'
            f'<article class="legalP">{text}</article>{after}</article>')


def test_the_net_finds_lists_ranges_and_headers_and_leaves_out_amendment_notes():
    law = document("/nl/nl-20010101-001.xml", "Lov om prøving (prøveloven)", article("3", "Dette er teksten.") + article("4", "Unntak fra § 3 første ledd.")
                   + article("5", "Uten.", '<article class="changesToParent">Endret ved § 3.</article>') + article("6", "Se §§ 2 til 4."), "Prøveloven – prl")
    other = document("/sf/sf-20020202-0002.xml", "Forskrift", "<p>Fastsatt med hjemmel i prøveloven §§ 1, 3 og 7.</p>" + article("1", "Etter vår § 3 a gjelder noe annet."),
                     basis='<a href="lov/2001-01-01-1/§3">x</a>')
    stranger = document("/sf/sf-20030303-0003.xml", "Forskrift", article("1", "Se § 3."))
    documents = [law, other, stranger]
    target = next(p for p in law.places if p.number == "3")
    found = {(r["document"], r["place"]): r["range"] for r in lab.cast(law, target, documents, {d.id: lab.everything(d) for d in documents})}
    assert found == {("law:2001-01-01-1", "paragraf-4"): False, ("law:2001-01-01-1", "paragraf-6"): True,
                     ("forskrift:2002-02-02-2", "header"): False, ("forskrift:2002-02-02-2", "outside"): False}


def test_the_link_sheet_does_not_tell_the_reader_what_the_graph_or_the_connector_made_of_a_link():
    row = {"id": "link:1", "form_title": "F", "owner_name": "O", "reference_as_written": "§ 8-16, 1-ledd", "title_as_written": "T", "section_number": "1",
           "target_url": "https://lovdata.no/lov/1999-03-26-14/§1", "to_id": "law:1999-03-26-14", "target_status": "current"}
    (sheet,) = lab.link_sheet([row], ["link:1"])
    assert sheet == {"id": "link:1", "form": "F", "owner": "O", "reference": "§ 8-16, 1-ledd", "title": "T", "code": "lov/1999-03-26-14"}


def test_the_graphs_answer_is_read_by_place_and_a_made_section_is_text_outside_sections():
    law = document("/nl/nl-20010101-001.xml", "Lov om prøving", article("3", "Tekst."))
    act = document("/nl/nl-20020202-002.xml", "Lov om endringer", "<p>Se § 3.</p>")
    target, own, made = "section:2001-01-01-1:paragraf-3", "law:2001-01-01-1", "section:2002-02-02-2:kapittel-1"
    graph = {"nodes": [{"id": own, "type": "law", "title": "a"}, {"id": "law:2002-02-02-2", "type": "law", "title": "b"},
                       {"id": target, "type": "section", "law_id": own, "number": "3"}, {"id": made, "type": "section", "law_id": "law:2002-02-02-2", "number": "kapI"}],
             "edges": [{"type": "HENVISER_TIL", "from": made, "to": target}, {"type": "HENVISER_TIL", "from": target, "to": target},
                       {"type": "HJEMLER", "from": "law:2002-02-02-2", "to": target, "evidence": "metadata basedOn"}]}
    article_two = "section:2002-02-02-2:paragraf-2"
    act.places.append(lab.Place("paragraf-2", "2"))
    graph["nodes"].append({"id": article_two, "type": "section", "law_id": "law:2002-02-02-2", "number": "2"})
    graph["edges"].append({"type": "HJEMMEL_IN_TEXT", "from": article_two, "to": target, "evidence": "hjemmel i"})   # a type of its own since issue #174
    sample = {"sections": {"few": [{"section": target, "law": own, "number": "3", "places": 1}]}}
    answer = lab.answer_of_the_graph(graph, [law, act], sample, [], [], [])
    assert answer["sections"][target] == [{"document": "law:2002-02-02-2", "place": "header"}, {"document": "law:2002-02-02-2", "place": "outside"},
                                          {"document": "law:2002-02-02-2", "place": "paragraf-2"}]


# --- the count that is kept in the repository --------------------------------------------------------------------------

def test_the_kept_count_is_of_the_drawn_sample_and_every_row_is_unreviewed():
    sample, r = kept("sample"), result()
    assert {g: len(rows) for g, rows in sample["sections"].items()} == {g: size for g, (_, _, size) in lab.GROUPS.items()}
    assert sample["links"] == sorted(sample["links"], key=lab.order) and len(sample["links"]) == lab.LINKS
    assert hashlib.sha256(b"graph-accuracy-1|x").hexdigest() == lab.order("x")
    places = {s["section"]: s["places"] for rows in sample["sections"].values() for s in rows}
    count = kept("count_sections")["rows"]
    assert {s: sum(c["section"] == s for c in count) for s in places} == places   # every place the net brought up has an answer
    assert {x["review_status"] for part in ("sections", "references", "links") for x in r[part]} == {"unreviewed"}


def test_the_figures_that_are_published():
    """Written out so that a change to the count, the graph's answer or the rules is seen as a change to a figure."""
    assert {f["id"]: f["unsure"] for f in result()["figures"]}["uc5_found"] == 2
    assert {f["id"]: (f["hits"], f["of"]) for f in result()["figures"]} == {
        "uc1_precision_first": (53, 57), "uc1_found_first": (53, 58), "uc1_precision": (53, 57), "uc1_found": (53, 58),
        "uc5_precision": (52, 52), "uc5_found": (52, 55), "uc5_whole_statement": (20, 22)}


def test_a_count_of_another_sample_is_refused():
    sample = kept("sample")
    sample["links"] = sample["links"][1:]
    with pytest.raises(ValueError, match="not of the sample"):
        measure(sample, *(kept(n) for n in ("count_sections", "count_links", "graph_answer", "second_reading")))


def test_the_result_command_needs_no_pack_and_no_graph(tmp_path: Path):
    out = tmp_path / "w" / "graph_accuracy.json"
    run = subprocess.run([sys.executable, str(LAB / "run_graph_accuracy.py"), "result", "--out", str(out)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    assert json.loads(out.read_text("utf-8")) == json.loads(json.dumps(result()))


def test_the_build_script_makes_the_result_before_the_build():
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert script.index("run_graph_accuracy.py result") < script.index("-m ogl_publish build")


# --- the build, the route, the export and the page ----------------------------------------------------------------------

def with_accuracy(tmp: Path, data: dict):
    build, path = make_build(tmp), tmp / "graph_accuracy.json"
    path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    build.inputs.append(Input(name=accuracy.INPUT, path=str(path), source="ogl_ontology.accuracy", licence="NLOD-2.0 (not confirmed by the publisher)",
                              licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution="Kilde"))
    build.input_sha256[accuracy.INPUT] = hashlib.sha256(path.read_bytes()).hexdigest()
    accuracy.run(build, {})
    return build


def failed(build) -> set[str]:
    return {c["check"] for c in build.checks if not c["passed"]}


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, Api]:
    tmp = tmp_path_factory.mktemp("accuracy")
    build = with_accuracy(tmp, result())
    assert not failed(build)
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


def test_a_figure_without_its_rows_or_a_row_called_reviewed_stops_the_build(tmp_path: Path):
    better = result()
    better["figures"][0]["hits"] += 1
    reviewed = result()
    reviewed["references"][0]["review_status"] = "reviewed"
    unnamed = result()
    unnamed["links"][0]["generated_by"] = {"model": "x"}
    uneven = result()
    uneven["sections"][1]["both"] += 1
    for n, (data, check) in enumerate(((better, "accuracy: every figure is the count of its rows"), (reviewed, "accuracy: every row is unreviewed and says who counted, with agent, model and date"),
                                       (unnamed, "accuracy: every row is unreviewed and says who counted, with agent, model and date"),
                                       (uneven, "accuracy: every section's counts are the count of its rows"))):
        (tmp_path / str(n)).mkdir()
        assert failed(with_accuracy(tmp_path / str(n), data)) == {check}


def test_the_guard_on_model_text_lets_the_count_in_and_nothing_else(tmp_path: Path):
    build = with_accuracy(tmp_path, result())
    modeltext.guard(build, {})
    assert not failed(build)
    assert not any(c.name == "note" for t in accuracy.TABLES for c in t.columns)   # the reader's sentences are not in the build
    build.add(Table(name="other", description="x", key=("id",), columns=(Column("id"), Column("generated_by", "json"))), [])
    modeltext.guard(build, {})
    assert len(failed(build)) == 1


def test_an_answer_outside_the_fixed_lists_stops_the_build(tmp_path: Path):
    data = result()
    next(r for r in data["references"] if r["cause"])["cause"] = "A sentence a model wrote."
    assert failed(with_accuracy(tmp_path, data)) == {"accuracy: every answer is one of the fixed lists, so no text a model wrote is here"}


def test_the_route_gives_the_figures_and_every_row_behind_them(built):
    _, api = built
    body = get(api, "/v1/accuracy")
    data = body["data"]
    assert len(data["sections"]) == 12 and len(data["links"]) == 80
    rows = [r for s in data["sections"] for r in s["references"]]
    both, only = sum(r["found_by"] == "both" for r in rows), [r for r in rows if r["found_by"] == "graph"]
    assert (data["figures"]["uc1_precision"]["hits"], data["figures"]["uc1_precision"]["of"]) == (both, both + len(only))
    assert all(r["verdict"] and r["cause"] for r in rows if r["found_by"] in ("graph", "count"))
    assert not any(s["in_build"] for s in data["sections"])   # the test build has none of the sampled sections, and says so
    assert body["statements"]["review_status"] == "unreviewed" and data["about"]["measured"]["pack_dates"]["laws"].startswith("2026-12-19")
    assert len(body["caveats"]) == 3 and all(c in NORWEGIAN for c in body["caveats"])
    assert {p["input"]: (p["licence_verified"], p["reuse_basis"]) for p in body["provenance"]} == {accuracy.INPUT: (False, OPEN_DOCUMENTS)}   # as the register of forms it repeats


def test_the_export_file_holds_what_the_route_gives_and_the_pages_reader_gives_it(built):
    folder, api = built
    theirs = get(api, "/v1/accuracy")
    assert json.loads((folder / "data" / "accuracy.json").read_text("utf-8")) == theirs["data"]
    assert json.loads((folder / "data" / "build.json").read_text("utf-8"))["has_accuracy"] is True
    if NODE is None:
        pytest.skip("node is needed to run the page's reader")
    (answer,), _ = run_reader(folder, [("/accuracy", {})])
    assert answer["ok"], answer
    assert all(answer["body"][k] == theirs[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_a_build_without_the_count_says_so_and_writes_no_file(tmp_path: Path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    status, body = Api(database).answer("GET", "/v1/accuracy", "")
    assert status == 404 and "no count" in body["error"]["message"]
    export(database, tmp_path / "dist")
    assert not (tmp_path / "dist" / "data" / "accuracy.json").exists()
    assert json.loads((tmp_path / "dist" / "data" / "build.json").read_text("utf-8"))["has_accuracy"] is False


@pytest.mark.skipif(NODE is None, reason="node is needed to parse the page's script")
def test_the_pages_parts_parse_as_one_script(tmp_path: Path):
    """The parts share one scope: a name two of them declare stops the whole page, and each part alone still parses."""
    script = re.search(r"<script>\n(.*)</script>", portal_page(ROOT / "site" / "portal"), re.DOTALL).group(1)
    (tmp_path / "page.js").write_text(script, "utf-8")
    run = subprocess.run([NODE, "--check", str(tmp_path / "page.js")], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr


def test_the_page_marks_the_count_as_an_unvalidated_ai_draft_and_shows_no_share_without_its_counts():
    page = portal_page(ROOT / "site" / "portal")
    start = page.index("// ---- how often the graph is right")
    part = page[start: page.index("\n// ----", start + 10)]
    assert "notReviewed()" in part and "gjort av en KI-økt" in part and "Ingen person og ingen jurist" in part
    assert 'number(f.hits) + " av " + number(f.of)' in part and "accuracyPercent(f.low)" in part and "accuracyPercent(f.high)" in part
    assert 'name === "accuracy" ? accuracyView()' in page
    verdicts = {(r["verdict"], r["cause"]) for r in result()["references"] if r["verdict"]}
    assert all(f'"{v}/{c}"' in part for v, c in verdicts)   # every reason in the count has its sentence in Norwegian
    assert "Slik var det da vi målte." in part and "accuracySince([312, 313])" in part and "accuracySince([314])" in part   # a mended fault does not change the figures
    assert 'accuracy: "om"' in page
    assert "about.generated_by.model" in part and "about.generated_by.agent" in part and "Ifølge KI-økten som telte" in part
    assert not re.search(r"nøyaktighet på \d|\d+ prosent", part)   # no figure is written into the page
