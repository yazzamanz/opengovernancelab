"""An EU act on the portal (issue #577): what it is called in a list, what is said of the EEA Agreement, how a number in the search box is
read, and the ordinary pages under les/. The page's own code runs in node; no network."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from ogl_publish import plainpages

from test_portal_reader import NODE
from test_publish import LAW, REG
from test_rundskriv_comments_portal import find, render, text

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
EUACTS = (SRC / "euacts.js").read_text("utf-8")
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's code")
GDPR = {"act": "32016r0679", "designation_no": "Forordning (EU) 2016/679", "short_name": "General Data Protection Regulation", "subject": "on the protection of natural persons",
        "eea_status": "taken_in", "in_force_in_eu": True, "parts": ["a5", "vedleggII"]}
DECISION = {"decision_celex": "22018D1022", "number": "154/2018", "decided": "2018-07-06", "in_force_from": "2018-07-20", "conditional": True, "taken_in_as": "act", "point": "5e",
            "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:22018D1022"}


def line(row: dict) -> dict:
    return {"tag": "li", "attrs": {}, "children": [n for n in flat(render("euLine", {"__args": [row]}))]}


def flat(node) -> list:
    return [x for n in node for x in flat(n)] if isinstance(node, list) else [] if node is None or node is False else [node]


@needs_node
def test_an_act_is_named_first_and_the_number_in_eur_lex_stands_small_after_it():
    node = line(GDPR)
    said = text(node)
    assert said.startswith("Forordning (EU) 2016/679 General Data Protection Regulation 32016R0679")
    assert any(s["attrs"].get("class") == "celex" and text(s) == "32016R0679" for s in find(node, "span"))
    assert {a["attrs"]["href"] for a in find(node, "a")} == {"#eu-act/32016r0679", "#eu-act/32016r0679/a5", "#eu-act/32016r0679/vedleggII"}
    assert "EØS: vedtatt" in said and "Ikke lenger i kraft" not in said
    assert [s["attrs"]["lang"] for s in find(node, "span") + find(node, "div") if "lang" in s["attrs"]] == ["en", "en"], "the EU's own words are marked as English"


@needs_node
def test_only_an_act_known_to_be_out_of_force_is_said_to_be_that():
    assert "Ikke lenger i kraft i EU" in text(line({**GDPR, "in_force_in_eu": False}))
    assert "kraft" not in text(line({**GDPR, "in_force_in_eu": None})), "not known is not said to be gone"


@needs_node
def test_without_a_record_the_number_is_all_that_is_shown():
    node = line({"act": "32008r1331*", "designation_no": None, "short_name": None, "subject": None, "eea_status": None, "in_force_in_eu": None})
    assert text(node).strip() == "32008R1331*"


@needs_node
def test_a_decision_is_told_with_its_date_and_what_is_not_known():
    def said(**change):
        return text({"tag": "p", "attrs": {}, "children": flat(render("euDecision", {"__args": [{**DECISION, **change}]}))})
    assert said().startswith("Tatt inn i EØS-avtalen ved EØS-komiteens beslutning nr. 154/2018 av 6. juli 2018, som punkt 5e. EUs egne data oppgir at beslutningen gjelder fra 20. juli 2018.")
    waits = said(in_force_from=None)
    assert waits.startswith("Vedtatt tatt inn") and "vet ikke om det har skjedd" in waits, "a decision that waits for notifications is not said to apply"
    first = said(original_agreement=True, number=None, in_force_from=None, conditional=False, point="1", title="Agreement on the European Economic Area - Annex II - Technical regulations")
    assert first == "Sto i EØS-avtalen fra starten, i vedlegg II slik avtalen ble undertegnet i 1992, punkt 1.", "an annex of the Agreement as signed is no decision of the Committee"
    assert "som endring av en annen rettsakt" in said(taken_in_as="amendment")


def test_no_decision_found_is_never_worded_as_outside_the_agreement():
    for words in (EUACTS, (ROOT / "core/publish/ogl_publish/plainpages.py").read_text("utf-8")):
        assert "Det betyr ikke at den står utenfor EØS-avtalen" in words or "betyr ikke at rettsakten står utenfor EØS-avtalen" in words
        assert "ikke en del av EØS" not in words and "ikke del av EØS" not in words


@needs_node
@pytest.mark.parametrize("asked, first", [
    ("32016R0679", ["32016r0679"]), ("forordning 2016/679", ["32016r0679"]), ("direktiv 95/46/EF", ["31995l0046"]), ("forordning (EF) nr. 1907/2006", ["32006r1907"]),
    ("2016/679", ["32016r0679", "32016l0679", "32016d0679", "32016h0679"]), ("barnehage", []), ("12/2024/3", []), ("§ 3-4", []),
])
def test_a_number_in_the_search_box_is_read_as_eur_lex_writes_it(asked, first):
    got = render("euNumbers", {"__args": [asked]})
    assert set(first) <= set(got) if first else got == []


@needs_node
@pytest.mark.parametrize("part, there", [("a5", "artikkel-5"), ("a9/nummer/1/ledd/2", "artikkel-9"), ("kapIV", "eu-kapittel-IV"), ("vedleggii", "eu-vedlegg-II"), ("a", None), ("", None)])
def test_a_link_to_a_part_of_an_act_finds_its_place(part, there):
    got = render("euPart", {"__args": [part]})
    assert (got["id"] if got else None) == there


def test_the_two_addresses_are_known_wherever_an_address_must_be():
    share, page = (SRC / "share.js").read_text("utf-8"), (SRC / "page.html").read_text("utf-8")
    assert "include: euacts.js" in page
    for name in ('"eu-act": "eu-rettsakter"', '"eu-acts": "eu-rettsakter"', '"eu-act": "lover"', '"eu-acts": "lover"', '"eu-act": "eu"', '"eu-acts": "eu"'):
        assert name in share
    assert '["eu-acts", ' in (SRC / "front.js").read_text("utf-8"), "the list is reached from the page about laws and from the front page"


# --- the ordinary pages ------------------------------------------------------------------------------------------------

def written(tmp_path: Path, names: bool = True, years: int = 1) -> plainpages._Pages:
    data = tmp_path / "data"
    (data / "eu_text").mkdir(parents=True)
    acts = {"32016r0679": [[0, 3, 1], [1, 1, 0]], "31985l0374*": [[1, 1, 1]], "32001l0001": [[0, 1, 0]], **{f"32010r{n:04d}": [[0, 1, 1]] for n in range(1, years)}}
    columns = ["act", "designation_no", "short_name", "subject", "eea_status", "in_force_in_eu"]
    rows = [[GDPR[c] for c in columns], ["31985l0374*", "Direktiv 85/374/EØF", None, "on liability for <defective> products", "no_decision_found", 0]] if names else []
    for name, held in {"build.json": {"build": {}, "provenance": {}, "caveats_nb": {}}, "eu_acts.json": acts, "eu_acts_list.json": {"columns": columns, "rows": rows}}.items():
        (data / name).write_text(json.dumps(held), "utf-8")
    if names:
        (data / "eu_text" / "001.json").write_text(json.dumps({"acts": {"32016r0679": {"about": {}, "decisions": [DECISION], "text": []}}}), "utf-8")
    pages = plainpages._Pages(tmp_path)
    pages.anchors["index.html"] = set()
    documents = [[LAW, "law", "2001-01-01-1", "Lov om en ting", None], [REG, "forskrift", "2002-02-02-2", "Forskrift om en ting", None]]
    for d in documents:
        pages.document_page[d[0]] = f"dokument/{d[2]}.html"
        pages.anchors[pages.document_page[d[0]]] = set()
    plainpages._eu_acts(pages, documents)
    pages.check()
    return pages


def test_the_plain_pages_name_the_acts_that_are_carried_out_with_the_decision_and_the_documents(tmp_path):
    pages = written(tmp_path)
    gdpr, old = ((pages.root / f"eu-rettsakter-{y}.html").read_text("utf-8") for y in ("2016", "for-1990"))
    assert "Forordning (EU) 2016/679" in gdpr and "beslutning nr. 154/2018 av 6. juli 2018</a>, gjelder fra 20.7.2018 ifølge EUs egne data" in gdpr
    assert "Lov om en ting" in gdpr and "Forskrift om en ting" not in gdpr, "a document that only names the act is not said to carry it out"
    assert "CELEX:32016R0679" in gdpr
    assert "Ikke lenger i kraft i EU." in old and "Vi har ikke funnet den i EØS-avtalen" in old and "&lt;defective&gt;" in old and "CELEX:31985L0374\"" in old
    assert not (pages.root / "eu-rettsakter-2001.html").exists()
    assert "2 EU-rettsakter" in (pages.root / "eu-rettsakter.html").read_text("utf-8")


def test_a_build_without_eu_texts_gives_the_numbers_and_says_nothing_of_the_agreement(tmp_path):
    pages = written(tmp_path, names=False)
    said = (pages.root / "eu-rettsakter-2016.html").read_text("utf-8")
    assert "<strong>32016R0679</strong>" in said and "EØS-komiteen" not in said


def test_a_year_with_many_acts_goes_on_over_several_pages(tmp_path):
    pages = written(tmp_path, years=plainpages.EU_ACTS + 6)
    assert {"eu-rettsakter-2010.html", "eu-rettsakter-2010-2.html"} <= set(pages.anchors)
