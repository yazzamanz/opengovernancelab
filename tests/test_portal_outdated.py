"""The list of possible outdated references on the portal (issue #559): what a row says, what the page never says, and what a report carries."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest

from ogl_publish import api, plainpages
from ogl_publish.api import Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import outdatedreferences as step
from ogl_publish.store import load

from test_feedback_function import GOOD, block_of, run
from test_portal_reader import NODE, ROOT, run_reader
from test_publish import LAW, LOVTIDEND, R1, REG, S1, S2, make_build
from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
ID = "outdated:" + "a" * 20
CHECK = {"answer": "outdated", "source": "https://lovdata.no/dokument/LTI/lov/2017-06-16-67", "source_says": "Lov 4. mars 1983 nr. 3 oppheves.", "report": "https://github.com/yazzamanz/opengovernancelab/issues/1", "checked_on": "2026-12-24"}


def row(n: int, section: str, **other) -> dict:
    return {"id": "outdated:" + str(n) * 20, "document_id": LAW if section in (S1, S2) else REG, "section_id": section, "kind": "document_repealed", "cited_document_id": "law:1983-03-04-3", "cited_section_id": None,
            "cited_paths": ["lov/1983-03-04-3/§8", "lov/1983-03-04-3/§10/ledd/2"], "citation": "tjenestemannsloven §§ 8", "words": "Saker som nevnt i tjenestemannsloven §§ 8 til 10.", "links": 2,
            "evidence": {"from": "lovtidend", "words": "Følgende lov oppheves: Lov 4. mars 1983 nr. 3.", "act_id": "law:2017-06-16-67", "act_title": "Lov om statens ansatte", "date_in_force_raw": "Kongen bestemmer", "how": "sentence"},
            "lovdata_footnotes": ["1 Inkurie: Loven er opphevet."], "set_aside": None, "mentions_kommune": False, "in_sample": True, "method": step.METHOD, "method_version": 1, "review_status": "unreviewed", **other}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("outdated")
    build = make_build(tmp)
    for name in (step.INPUT, step.CHECKS):
        build.inputs.append(Input(name=name, path=str(ROOT / "LICENSE"), **LOVTIDEND))
        build.input_sha256[name] = "0" * 64
    build.add(step.OUTDATED_REFERENCE, [row(1, S1), row(2, S2, kind="document_not_in_packs", evidence=None, lovdata_footnotes=[]), row(3, S2, set_aside="name_only", in_sample=False), row(4, R1)])
    build.add(step.OUTDATED_REFERENCE_CHECK, [{"id": f"check:{n}", "reference_id": "outdated:" + "1" * 20, **CHECK, **other} for n, other in ((1, {}), (2, {"answer": "right"}))])
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return database, tmp / "dist"


def test_the_route_and_the_files_give_the_same_rows_without_those_set_aside(built):
    database, dist = built
    asks = [("/outdated-references", {"limit": 200}), ("/outdated-references", {"kind": "forskrift", "limit": 1}), ("/outdated-references", {"limit": 1, "after": "1"})]
    answers, _ = run_reader(dist, asks)
    for (path, params), mine in zip(asks, answers):
        theirs = json.loads(json.dumps(Api(database).answer("GET", "/v1" + path, "&".join(f"{k}={v}" for k, v in params.items()))[1]))
        assert {k: mine["body"][k] for k in ("data", "page", "caveats", "statements")} == {k: theirs[k] for k in ("data", "page", "caveats", "statements")}
    whole = answers[0]["body"]
    assert [r["id"][-1] for r in whole["data"]] == ["1", "2", "4"] and whole["page"]["rows"] == 3 and whole["page"]["checked"] == 1
    assert [c["answer"] for c in whole["data"][0]["checks"]] == ["outdated", "right"] and whole["data"][1]["checks"] == []
    assert all(entry["source"] for entry in whole["provenance"]) and {step.INPUT, step.CHECKS} <= {entry["input"] for entry in whole["provenance"]}
    assert all(nb != en for nb, en in zip(whole["caveats_nb"], whole["caveats"])) and len(whole["caveats_nb_short"]) == len(whole["caveats"]) and all(len(c) <= 160 for c in whole["caveats_nb_short"])
    assert Api(database).answer("GET", "/v1/outdated-references", "kind=eu")[0] == 400


def test_a_build_without_the_list_says_so(tmp_path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    assert Api(database).answer("GET", "/v1/outdated-references", "")[0] == 404


@pytest.fixture(scope="module")
def rows(built) -> list[dict]:
    with sqlite3.connect(built[0]) as db:
        db.row_factory = sqlite3.Row
        return [api.outdated_reference(dict(r), api.outdated_checks(db)) for r in db.execute(api.OUTDATED_ROW + api.OUTDATED_ORDER)]


def test_every_row_is_marked_and_shows_its_words_its_evidence_and_its_checks(rows):
    table = render("outdatedTable", {"__args": [rows]})
    first, second, _ = [r for r in find(table, "tr") if find(r, "td")]
    assert all("Ikke validert" in text(r) for r in (first, second)) and [text(m) for m in find(first, "mark")] == ["tjenestemannsloven §§ 8"]
    assert "lov 4. mars 1983 nr. 3 § 8, § 10 ledd 2" in text(first) and "«Følgende lov oppheves: Lov 4. mars 1983 nr. 3.»" in text(first) and "Inkurie: Loven er opphevet." in text(first)
    addresses = [a["attrs"]["href"] for a in find(first, "a")]
    assert "https://lovdata.no/dokument/LTI/lov/2017-06-16-67" in addresses and CHECK["report"] in addresses and any(a.startswith("#section/") for a in addresses)
    assert "Kontrollene er uenige" in text(first) and "utdatert" in text(first) and "riktig som den står" in text(first)
    assert "er opphevet" not in text(second).replace("ikke at den er opphevet", "") and "Det betyr ikke at den er opphevet" in text(second)   # not found is not repealed


def test_the_page_gives_no_share_before_every_row_of_the_sample_is_read(rows):
    unread = text(render("outdatedProgress", {"__args": [rows]}))
    assert "1 av 3 er kontrollert mot en kilde" in unread and "Hvor mange av resten som er feil, vet vi ikke" in unread and "1 av dem er lest" in unread and "er utdaterte" not in unread
    read = [{**r, "checks": r["checks"] or [{**CHECK, "answer": answer}]} for r, answer in zip(rows, ("", "outdated", "unsure"))]
    assert "1 er utdaterte, 0 er riktige som de står, og for 2 er det usikkert eller uenighet" in text(render("outdatedProgress", {"__args": [read]}))


def test_a_report_about_a_row_carries_its_id_and_the_answer_and_needs_a_source(tmp_path):
    report = {**GOOD, "kind": "annet", "row": ID, "answer": "right"}
    good, no_source, no_answer, not_a_row, own_words = run(tmp_path, [{"report": r} for r in (
        report, {**report, "source": ""}, {**report, "answer": "ja"}, {**report, "row": "outdated:x"}, {**report, "row": ID + "\n@alle"})])
    before, _, _ = block_of(good["issue"]["body"])
    assert f"- Henvisning: `{ID}`" in before and "- Leserens svar: Riktig som den står" in before and "Den validerer ingenting" in before
    assert good["issue"]["labels"] == ["feedback", "feedback:vurdering", "source:official", "outdated-reference"] and good["issue"]["title"].startswith("[Portalen] Mulig utdatert henvisning: ")
    assert [x["status"] for x in (no_source, no_answer, not_a_row, own_words)] == [400] * 4 and all(x["sent"] == [] for x in (no_source, no_answer, not_a_row, own_words))
    (plain,) = run(tmp_path, [{"report": GOOD}])
    assert "Henvisning:" not in plain["issue"]["body"] and "outdated-reference" not in plain["issue"]["labels"]


def test_the_form_the_function_and_the_checks_know_the_same_answers():
    page, function = portal_page(ROOT / "site" / "portal"), (ROOT / "netlify" / "functions" / "feedback.mjs").read_text("utf-8")
    for answer in step.ANSWERS:
        assert f'name="answer" value="{answer}"' in page and f"{answer}: " in function[function.index("export const ANSWERS"):function.index("const ROW")]
        assert f"{answer}: " in page[page.index("const CHECKED = {"):page.index("const CHECKED = {") + 120]
    assert page.count('name="answer" value=') == len(step.ANSWERS)
    assert "#feedback fieldset[hidden] { display: none; }" in page   # the fieldset is a grid, which would show it although it is hidden


def test_a_cut_in_the_words_falls_between_words():
    words = "ord " * 60 + "loven § 8" + " etter" * 40
    said = text(render('(r => el("p", {}, citingWords(r)))', {"words": words, "citation": "loven § 8"}))
    assert said.startswith("«… ord ord") and said.endswith("etter …»") and "loven § 8" in said


def test_the_ordinary_pages_give_the_same_rows_with_their_mark_and_the_way_to_report(built):
    """A reader that runs no script, such as an AI assistant, gets the list too, and is never told that a row is a fault."""
    folder = built[1] / "les"
    laws, regulations = ((folder / f"utdaterte-henvisninger{end}.html").read_text("utf-8") for end in ("", "-forskrifter-1"))
    rows = json.loads((built[1] / "data" / "outdated_references.json").read_text("utf-8"))
    for r in rows:
        page = laws if r["document_kind"] == "law" else regulations
        assert page.count("../#outdated-references/outdated%3A" + r["id"].split(":")[1]) == 1
    assert laws.count("[Ikke validert]") + regulations.count("[Ikke validert]") == len(rows) == 3
    assert ": Lovdatas lenke går til lov 4. mars 1983 nr. 3 § 8, § 10 ledd 2. [Ikke validert]" in laws and "Lov om statens ansatte (2017-06-16-67) i Norsk Lovtidend: «Følgende lov oppheves" in laws
    assert "Det betyr ikke at den er opphevet." in laws and "Antallet er ikke et antall feil." in laws and "ikke en påvist feil" in regulations
    assert "1 av 3 er kontrollert mot en kilde." in laws and "Kontrollene er uenige." in laws and CHECK["source"] in laws and CHECK["report"] in laws
    assert 'href="les/utdaterte-henvisninger.html"' in (built[1] / "index.html").read_text("utf-8")


def test_the_ordinary_pages_and_the_portal_use_the_same_words():
    script = (ROOT / "site" / "portal" / "src" / "outdated.js").read_text("utf-8")
    for name, words in (("REASON", plainpages.OUTDATED_REASON), ("NOT_FOUND", plainpages.OUTDATED_NOT_FOUND), ("CHECKED", plainpages.OUTDATED_ANSWER)):
        found = re.search(rf"const {name} = \{{(.*?)\}};", script, re.S)[1]
        assert dict(re.findall(r'(\w+): "([^"]*)"', found)) == words
