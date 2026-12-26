"""A real section with the marks of a consolidated EU act: gone from the page's text, kept in the graph (issue #502)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from law_graph_agent.eu_markers import acts_listed
from law_graph_agent.parser import parse_law_html
from ogl_publish.api import Api
from ogl_publish.export import export
from ogl_publish.store import load
from test_publish import S1, get, make_build, small_graph

REAL = "section:2010-07-09-1131:kapittel-9-kapittel-1-kapittel-1-kapittel-2-kapittel-1-paragraf-3"
WORDS = ("Som unntak fra artikkel 13 skal alt storfekjøtt som importeres til Unionens territorium, og som ikke alle de opplysninger som er fastsatt i "
         "artikkel 13, foreligger for, merkes med angivelsen: «Opprinnelse: utenfor EU» og «Slaktet i: (tredjestatens navn)».")
# forskrift 9 July 2010 no. 1131, artikkel 15, as the pack of 23 December 2026 has it.
FILE = f"""<html><head><title>Forskrift om omsetning mv. av kjøtt og melk</title></head><body>
<dl><dt class="dokid">DokumentID</dt><dd class="dokid">SF/forskrift/2010-07-09-1131</dd></dl><main class="documentBody"><section class="section" id="kapittel-9" data-name="kap9"><h2>Kapittel 9</h2>
<article class="legalArticle" data-lovdata-url="SF/forskrift/2010-07-09-1131/a15" data-name="a15" id="kapittel-9-kapittel-1-kapittel-1-kapittel-2-kapittel-1-paragraf-3">
<div aria-level="7" class="legalArticleHeader" data-text-align="center" role="heading"><span class="legalArticleValue">Artikkel 15</span><br/><span class="legalArticleTitle">Obligatorisk merking av storfekjøtt fra tredjestater</span></div>
<article class="legalP" id="ledd-1">{WORDS}<p class="leddfortsettelse">◄ <strong>M3</strong></p><p class="leddfortsettelse">► <strong>M3</strong></p></article></article></section><section class="section" id="vedlegg-1"><h2>Vedlegg</h2><article class="defaultP">► <strong>M3</strong></article><article class="defaultP">Merking av kjøtt.</article></section>
<section class="section" id="vedlegg-7"><h2>►M1 Vedlegg VII (opphevet) ◄M1</h2></section><section class="section" id="vedlegg-8"><h2>Vedlegg VIII</h2><article class="defaultP">► M7 M7 ◄</article></section></main></body></html>"""


def test_a_real_section_loses_the_marks_on_the_page_and_keeps_them_in_the_graph(tmp_path: Path):
    real = parse_law_html(FILE, source="sf/sf-20100709-1131.xml")
    assert next(n["text"] for n in real["nodes"] if n["type"] == "paragraph") == f"{WORDS} ◄ M3 ► M3"
    assert real["meta"]["sections_with_words_left_out"] == []
    graph = small_graph()
    graph["nodes"] += real["nodes"]
    graph["edges"] += real["edges"]
    annex = next(n for n in graph["nodes"] if n["type"] == "outside_text" and n["law_id"] == "forskrift:2010-07-09-1131")
    assert annex["text"] == "► M3\nMerking av kjøtt."
    database = load(make_build(tmp_path, graph).write(tmp_path / "builds"), tmp_path / "served")
    shown = get(Api(database), f"/v1/sections/{REAL}")["data"]
    assert (shown["text"], shown["eu_markers_removed"], shown["ledd"]) == (WORDS, True, 1)
    assert get(Api(database), f"/v1/sections/{S1}")["data"]["eu_markers_removed"] is False
    export(database, tmp_path / "dist")
    document = json.loads((tmp_path / "dist" / "data" / "doc" / "forskrift-2010-07-09-1131.json").read_text("utf-8"))
    assert [(s["text"], s["eu_markers_removed"]) for s in document["sections"]] == [(WORDS, True)]
    outside = get(Api(database), f"/v1/outside-texts/{annex['id']}")["data"]   # text outside the sections (#515) is treated the same way
    assert (outside["text"], outside["characters"], outside["eu_markers_removed"]) == ("Merking av kjøtt.", 17, True)
    assert [(t["title"], t["eu_markers_removed"], t["only_eu_markers"]) for t in document["outside_texts"]] == [
        ("Vedlegg", True, False), ("Vedlegg VII (opphevet)", True, False), ("Vedlegg VIII", True, True)]   # a mark in the heading alone is not a text of marks (QA on #540)
    assert (shown["only_eu_markers"], document["sections"][0]["only_eu_markers"]) == (False, False)


# forskrift 6 June 2011 no. 668, as the pack of 23 December 2026 has it, cut short: two EU acts, each with its own list. MX is not the same act in both.
TWO_LISTS = """<html><head><title>Forskrift om tilsetningsstoffer til næringsmidler</title></head><body>
<dl><dt class="dokid">DokumentID</dt><dd class="dokid">SF/forskrift/2011-06-06-668</dd></dl><main class="documentBody"><section class="section" id="kapittel-2" data-name="kap2"><h2>Forordninger</h2>
<section class="section" id="kapittel-2-kapittel-1"><h3>Konsolidert forordning (EF) nr. 1333/2008</h3><article class="defaultP">► <strong>M49</strong> Forordning (EU) 2023/2379 (skal gjelde/må følges i EØS fra 23. april 2024)</article>
<article class="defaultP">► <strong>MX</strong> Forordning (EU) 2025/666 (skal gjelde / må følges i EØS fra 27. april 2027)</article><article class="defaultP">► <strong>MZ</strong> Forordning (EU) 2026/196 (skal gjelde / må følges i EØS fra 18. august 2026)</article>
<section class="section" id="kapittel-2-kapittel-1-kapittel-1"><h4>Vedlegg II</h4><article class="defaultP">►<strong>MX</strong> NB: For E 466, se overgangsbestemmelsene. ◄<strong>MX</strong></article></section>
<article class="legalArticle" data-name="a4" id="kapittel-2-kapittel-1-paragraf-4"><h4 class="legalArticleHeader"><span class="legalArticleValue">Artikkel 4</span></h4><article class="legalP">►<strong>MZ</strong> E 412 kan brukes. ◄<strong>MZ</strong></article></article></section>
<section class="section" id="kapittel-2-kapittel-3"><h3>Konsolidert forordning (EU) nr. 231/2012</h3><article class="defaultP">►<strong>M48</strong> Forordning (EU) 2025/652</article><article class="defaultP">►<strong>MX</strong> Forordning (EU) 2026/196</article>
<section class="section" id="kapittel-2-kapittel-3-kapittel-1"><h4>Vedlegg</h4><article class="defaultP">►<strong>MX</strong> E 412 GUARKJERNEMEL ◄<strong>MX</strong></article><article class="defaultP">►<strong>MZ</strong> Ord. ◄<strong>MZ</strong></article></section></section></section>
<section class="section" id="kapittel-20"><h2>Vedlegg uten liste</h2><article class="defaultP">►<strong>MX</strong> Ord. ◄<strong>MX</strong></article></section></main></body></html>"""


def test_the_nearest_list_says_which_act_and_from_which_date(tmp_path: Path):
    """The same mark is another act under another list, and a list can lack the date: then none is given (issue #544)."""
    real, graph = parse_law_html(TWO_LISTS, source="sf/sf-20110606-0668.xml"), small_graph()
    graph["nodes"] += real["nodes"]
    graph["edges"] += real["edges"]
    database = load(make_build(tmp_path, graph).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    document = json.loads((tmp_path / "dist" / "data" / "doc" / "forskrift-2011-06-06-668.json").read_text("utf-8"))
    start = "outside_text:forskrift:2011-06-06-668:"
    first, third = f"{start}kapittel-2-kapittel-1", f"{start}kapittel-2-kapittel-3"
    said = {t["id"].removeprefix(start): t["later_acts"] for t in document["outside_texts"]}
    mx = {"mark": "MX", "act": "Forordning (EU) 2025/666", "followed_from": "2027-04-27", "list_id": first}
    mz = {"mark": "MZ", "act": "Forordning (EU) 2026/196", "followed_from": "2026-08-18", "list_id": first}
    assert said["kapittel-2-kapittel-1-kapittel-1"] == [mx]
    assert said["kapittel-2-kapittel-3-kapittel-1"] == [{"mark": "MX", "act": "Forordning (EU) 2026/196", "followed_from": None, "list_id": third}]   # MZ is not in this list, and the other list is not asked
    assert said["kapittel-20"] is None
    [article] = document["sections"]
    assert article["later_acts"] == [mz]
    assert get(Api(database), f"/v1/sections/{article['id']}")["data"]["later_acts"] == [mz]
    assert get(Api(database), f"/v1/outside-texts/{start}kapittel-2-kapittel-1-kapittel-1")["data"]["later_acts"] == [mx]
    assert get(Api(database), f"/v1/sections/{S1}")["data"]["later_acts"] is None
    # The plain page of a document with sections (issue #628): the words above the article link to where the last page names the texts
    # outside the sections, the list among them. The export stops on a link that leads nowhere, so the address is there.
    export(database, tmp_path / "plain", Path(__file__).resolve().parents[1] / "site" / "portal")
    plain = (tmp_path / "plain" / "les" / "dokument" / "forskrift-2011-06-06-668.html").read_text("utf-8")
    assert ('<p>►MZ viser tekst fra forordning (EU) 2026/196. Den skal følges i EØS fra 18.8.2026, etter listen over rettsakter i forskriften. '
            '<a href="../dokument/forskrift-2011-06-06-668.html#utenfor-paragrafene">Listen står blant tekstene utenfor paragrafene</a>.</p>') in plain
    assert '<h2 id="utenfor-paragrafene">Vedlegg og annen tekst utenfor paragrafene</h2>' in plain and "Konsolidert forordning (EF) nr. 1333/2008" in plain.split('id="utenfor-paragrafene"')[1]


@pytest.mark.parametrize("line", ["►MX Forordning (EU) 2026/1 (skal gjelde fra en dag)", "►MX Ord (EU) 2026/1", "MX Forordning (EU) 2026/1",
                                  "►MX Forordning (EU) 2026/1\n►MX Forordning (EU) 2026/2"])
def test_a_list_that_is_not_clear_is_not_read(line: str):
    assert "MX" not in acts_listed(line)
