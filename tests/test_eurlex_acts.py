"""EU acts from the Publications Office: what is read of a page, and how the run asks for it (issue #577). No network.

The pages are short excerpts of real ones (Directive 2006/24/EC, Regulations (EEC, Euratom) No 1182/71 and (EEC) No 1893/79, Directives 97/36/EC
and 88/357/EEC), shortened, with the footnotes' text cut and the names of those who signed replaced by "A. SIGNATORY".
"""

from __future__ import annotations

import json
import urllib.parse

import pytest

from eurlex import acts, sparql
from eurlex.__main__ import Fetcher, SourceError, read_wanted, run_acts, wanted_from_mentions

OJ = """<?xml version="1.0" encoding="UTF-8"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>L_2006105EN</title></head><body>
<table><tr><td><p class="oj-hd-date">13.4.2006</p></td><td><p class="oj-hd-ti">Official Journal of the European Union</p></td></tr></table>
<p class="oj-doc-ti">DIRECTIVE 2006/24/EC OF THE EUROPEAN PARLIAMENT AND OF THE COUNCIL</p>
<p class="oj-normal">Having regard to the Treaty establishing the European Community, and in particular Article 95 thereof,</p>
<p class="oj-normal">Whereas:</p>
<div class="eli-subdivision" id="rct_1"><table><tbody><tr><td><p class="oj-normal">(1)</p></td><td><p class="oj-normal">Directive 95/46/EC on the protection of individuals
 with regard to the processing of personal data <a id="ntc3" href="#ntr3-L_2006105EN.01005401-E0003">(<span class="oj-super oj-note-tag">3</span>)</a> requires Member States to protect the rights of natural persons.</p></td></tr></tbody></table></div>
<p class="oj-normal">HAVE ADOPTED THIS DIRECTIVE:</p>
<p class="oj-ti-section-1">CHAPTER I</p><p class="oj-ti-section-2">General</p>
<div class="eli-subdivision" id="art_1"><p class="oj-ti-art">Article 1</p><div class="eli-title"><p class="oj-sti-art">Subject matter and scope</p></div>
<div id="001.001"><p class="oj-normal">1.   This Directive aims to harmonise Member States' provisions.</p></div>
<div id="001.002"><p class="oj-normal">2.   In particular:</p><table><tr><td><p class="oj-normal">(a)</p></td><td><p class="oj-normal">data on CO<span class="oj-sub">2</span>;</p>
<table><tr><td><p class="oj-normal">(i)</p></td><td><p class="oj-normal">traffic data;</p></td></tr></table></td></tr><tr><td><p class="oj-normal">(b)</p></td><td><p class="oj-normal">location data.</p></td></tr></table></div></div>
<div class="eli-subdivision" id="art_2"><p class="oj-ti-art">Article 2</p><div class="eli-title"><p class="oj-sti-art">Amendment of Directive 2002/58/EC</p></div>
<p class="oj-normal">Article 15 is replaced by the following:</p><p class="oj-ti-art">‘Article 15</p><p class="oj-sti-art">Application</p><p class="oj-normal">Paragraph 1 shall not apply.’</p>
<p class="oj-note">(*1) OJ L 105, 13.4.2006, p. 54.</p></div>
<div class="eli-subdivision" id="art_3"><p class="oj-ti-art">Aricle 3</p><p class="oj-normal">This Directive is addressed to the Member States.</p></div>
<div class="oj-final"><p class="oj-normal">Done at Strasbourg, 15 March 2006.</p><div class="oj-signatory"><p class="oj-signatory">For the Council</p><p class="oj-signatory">A. SIGNATORY</p></div></div>
<div class="eli-container" id="anx_I"><p class="oj-doc-ti">ANNEX I</p><p class="oj-doc-ti">Categories of data</p><p class="oj-normal">The annex's own text.</p></div>
</body></html>"""

OLD = """<html><body><p class="doc-ti">REGULATION (EEC, EURATOM) No 1182/71 OF THE COUNCIL</p>
<p class="normal">Whereas it is necessary to establish uniform general rules on the subject;</p>
<p class="normal">Whereas no authority to establish such rules is provided for in the Treaties;</p>
<p class="normal">HAS ADOPTED THIS REGULATION:</p>
<p class="ti-art">Article 1</p><p class="normal">Save as otherwise provided, this Regulation shall apply to acts of the Council or Commission.</p>
<p class="ti-section-1">CHAPTER I</p><p class="ti-section-2"><span class="bold">Periods</span></p>
<p class="ti-art">Article 2</p><p class="normal">1.   For the purposes of this Regulation, ‘public holidays’ means all days designated as such.</p>
<p class="normal">Done at Luxembourg, 3 June 1971.</p><div class="signatory"><p class="signatory">A. SIGNATORY</p></div></body></html>"""


def plain(*paragraphs: str) -> str:
    return "<html><body><div id=\"TexteOnly\"><TXT_TE>" + "".join(f"<p>{p}  </p>" for p in paragraphs) + "</TXT_TE></div></body></html>"


def shape(read: dict) -> list[tuple]:
    return [(a["number"], a["heading"], a["title"], a["text"]) for a in read["articles"]]


def test_a_page_with_marks_keeps_numbers_titles_and_lines():
    read = acts.read_act(OJ)
    assert (read["layout"], read["text_read"], read["parts_not_read"]) == ("oj", True, 0)
    assert read["recitals"] == [{"number": "1", "text": "Directive 95/46/EC on the protection of individuals with regard to the processing of personal data requires Member States to protect the rights of natural persons."}]
    first, second, third = shape(read)
    assert first == ("1", "CHAPTER I General", "Subject matter and scope", "1. This Directive aims to harmonise Member States' provisions.\n2. In particular:\n(a) data on CO₂;\n(i) traffic data;\n(b) location data.")
    assert second[:1] + second[2:] == ("2", "Amendment of Directive 2002/58/EC", "Article 15 is replaced by the following:\n‘Article 15\nApplication\nParagraph 1 shall not apply.’"), "a quoted article stays in the one that quotes it"
    assert third[0] == "3", "the page itself has 'Aricle'"
    assert read["annexes"] == ["ANNEX I Categories of data"]
    whole = json.dumps(read, ensure_ascii=False)
    assert not any(word in whole for word in ("SIGNATORY", "Done at", "Official Journal", "OJ L", "Having regard", "annex's own"))


def test_an_older_page_with_marks():
    read = acts.read_act(OLD)
    assert (read["layout"], [r["number"] for r in read["recitals"]]) == ("old", [None, None])
    assert [(a[0], a[1]) for a in shape(read)] == [("1", None), ("2", "CHAPTER I Periods")]
    assert "SIGNATORY" not in json.dumps(read)


def test_a_plain_page_is_read_by_its_words():
    read = acts.read_act(plain(
        "COUNCIL DIRECTIVE of 22 June 1988", "Whereas Directive 73/239/EEC (3) was adopted on 24 July 1973 (4); Whereas Article 7 (1) of that Directive applies;", "HAS ADOPTED THIS DIRECTIVE: TITLE I General provisions Article 1 The object of this Directive is:",
        "(a) to supplement the first Directive;  (b) to lay down special provisions.", "Article 2", "Definitions", "For the purposes of this Directive the ratio is &amp;gt;= 1 %.",
        "The rules in Article 2 apply. Article 3", "1. This Directive is addressed to the Member States. Done at Luxembourg, 22 June 1988. For the Council", "A. SIGNATORY", "ANNEX", "List of risks", "(3) OJ No L 228, 16. 8. 1973, p. 3.", "(4) OJ No C 1, 1. 1. 1974, p. 1."))
    assert read["layout"] == "plain"
    assert [r["text"] for r in read["recitals"]] == ["Whereas Directive 73/239/EEC was adopted on 24 July 1973;", "Whereas Article 7 (1) of that Directive applies;"], "footnote marks go, a paragraph's number stays"
    assert shape(read) == [
        ("1", "TITLE I General provisions", None, "The object of this Directive is:\n(a) to supplement the first Directive;\n(b) to lay down special provisions."),
        ("2", "TITLE I General provisions", "Definitions", "For the purposes of this Directive the ratio is >= 1 %.\nThe rules in Article 2 apply."),
        ("3", "TITLE I General provisions", None, "1. This Directive is addressed to the Member States."),
    ]
    assert read["annexes"] == ["ANNEX List of risks"] and "SIGNATORY" not in json.dumps(read)


def test_quoted_articles_on_a_plain_page_stay_where_they_are_quoted():
    read = acts.read_act(plain(
        "HAVE ADOPTED THIS DIRECTIVE:", "Article 1", "Directive 89/552/EEC is hereby amended as follows:", "2. Article 2 shall be replaced by the following:", "'Article 2", "1. Each Member State shall ensure that broadcasts comply.",
        "Article 3", "This one is quoted too.`;", "Article 2", "Member States shall comply not later than 30 December 1998.", "Article 3", "This Directive is addressed to the Member States."))
    assert [(a[0], a[3].count("\n")) for a in shape(read)] == [("1", 5), ("2", 0), ("3", 0)]


def test_a_quotation_that_is_never_closed_does_not_swallow_the_act():
    read = acts.read_act(plain("HAS ADOPTED THIS DIRECTIVE:", "Article 1", "The following Article is added:", "'Article 19", "The rules apply.", "Article 2", "Until 1992 trade is free.", "Article 3", "'2a. Experts may take part.'.", "Article 4", "Addressees."))
    assert [a[0] for a in shape(read)] == ["1", "2", "3", "4"]


def test_a_sole_article_and_an_act_without_articles():
    sole = acts.read_act(plain("HAS ADOPTED THIS REGULATION:", "Sole Article", "This Regulation shall enter into force on 1 January 1980."))
    assert shape(sole) == [(None, None, "Sole Article", "This Regulation shall enter into force on 1 January 1980.")]
    undivided = acts.read_act(plain("HEREBY RECOMMENDS:", "1. Definitions should be respected."))
    assert shape(undivided) == [(None, None, None, "1. Definitions should be respected.")]


def test_a_page_the_reader_does_not_know_gives_no_text():
    assert acts.read_act("<html><body><p>Something else</p></body></html>") == {"layout": None, "text_read": False, "recitals": [], "articles": [], "annexes": [], "parts_not_read": 0}


def test_the_data_on_an_act():
    row = {"celex": "32016R0679", "title": "Regulation (EU) 2016/679 of 27 April 2016 (General Data Protection Regulation) (Text with EEA relevance)#Extra", "adopted": "2016-05-04", "in_force": "1", "end": "9999-12-31", "eli": "http://data.europa.eu/eli/reg/2016/679/oj"}
    got = sparql.metadata([row, {**row, "end": "2030-01-01"}])["32016R0679"]
    assert (got["adopted"], got["in_force_in_eu"], got["end_of_validity"], got["eea_relevance"]) == ("2016-04-27", True, None, True), "the title's own day, and no last day while the data also say there is none"
    assert got["document_title"].endswith("relevance) Extra")
    versions = [{"celex": "32016R0679", "version": f"02016R0679-{day}"} for day in ("20160504", "20270101", "20240101")]
    assert sparql.newest(versions, "2026-12-24") == {"32016R0679": "02016R0679-20240101"}, "a version with its day still to come is not the newest"


@pytest.mark.parametrize("act, celex", [("32019r0628*", "32019R0628"), ("31999d0185r(01)", "31999D0185"), ("21994d1229(06)", "21994D1229(06)"), ("21994d1229(06)r(01)", "21994D1229(06)")])
def test_the_number_of_an_act(act, celex):
    assert sparql.celex_of(act) == celex and sparql.is_celex(celex)


def test_which_texts_are_wanted():
    rows = [{"act": "32006l0024", "document_id": "forskrift:1", "relation": "carries_out"}, {"act": "32016r0679", "document_id": "law:2", "relation": "names"}, {"act": "31999r0001", "document_id": "forskrift:3", "relation": "names"},
            {"act": "22018d1022", "document_id": "law:2", "relation": "names"}]
    want = {"32006L0024": True, "32016R0679": True, "31999R0001": False, "22018D1022": False}
    assert wanted_from_mentions(rows) == want == read_wanted(json.dumps(rows)) == read_wanted("\n".join(map(json.dumps, rows)))
    assert read_wanted("32006L0024 text\n# a comment\n31999r0001\n") == {"32006L0024": True, "31999R0001": False}


class Source:
    """Answers as the Publications Office does; ``pages`` holds what it has."""

    def __init__(self, pages: dict[str, str], busy: int = 0):
        self.pages, self.busy, self.asked = pages, busy, []

    def __call__(self, address, data, headers):
        self.asked.append(address)
        if self.busy:
            self.busy -= 1
            return 503, b""
        if address == sparql.ENDPOINT:
            query = urllib.parse.parse_qs(data.decode())["query"][0]
            known = [c for c in ("32006L0024", "31971R1182", "31973R2024") if f'"{c}"' in query]
            rows = [{"celex": c, "version": f"0{c[1:]}-20200101"} for c in known if c == "32006L0024"] if "?version" in query else [{"celex": c, "title": f"Act {c}", "adopted": "2006-03-15"} for c in known]
            return 200, json.dumps({"results": {"bindings": [{k: {"value": v} for k, v in row.items()} for row in rows]}}).encode()
        page = self.pages.get(address.rsplit("/", 1)[1])
        return (200, page.encode()) if page else (404, b"")


def test_a_run_and_the_next(tmp_path):
    source, waits = Source({"32006L0024": OJ, "31971R1182": OLD}, busy=1), []
    wanted = {"32006L0024": True, "31971R1182": False, "31973R2024": True, "39999R0001": False, "32007*0069": False}
    first = run_acts(tmp_path / "a", tmp_path / "c", wanted, Fetcher(tmp_path / "c", http=source, sleep=waits.append), retrieved_at="2026-12-24T00:00:00Z")
    assert first["ok"] and waits[0] == 10.0 and set(waits[1:]) == {0.5}
    assert (first["records"], first["texts_read"], first["not_a_number"], first["not_known_to_the_source"]) == (3, 1, ["32007*0069"], ["39999R0001"])
    assert first["no_english_page"] == [{"celex": "31973R2024", "reason": "answered 404"}]
    records = {r["celex"]: r for r in map(json.loads, (tmp_path / "a/eu_acts.jsonl").read_text("utf-8").splitlines())}
    assert records["32006L0024"]["consolidated"] == "02006L0024-20200101" and records["32006L0024"]["kind"] == "directive" and len(records["32006L0024"]["articles"]) == 3
    assert not records["31973R2024"]["text_read"] and not records["31971R1182"]["text_read"] and records["31971R1182"]["document_title"] == "Act 31971R1182"
    assert (tmp_path / "c/32006L0024.html.gz").exists()

    again = Source({})
    second = run_acts(tmp_path / "b", tmp_path / "empty", {"32006L0024": True}, Fetcher(tmp_path / "empty", http=again, sleep=waits.append), before=records.values(), retrieved_at="2026-12-25T00:00:00Z")
    assert second["texts_kept_from_before"] == 1 and set(again.asked) == {sparql.ENDPOINT}, "a text read before is not asked for again; the data are"
    old = {**records["32006L0024"], "parser_version": 0}
    third = Source({"32006L0024": OJ})
    run_acts(tmp_path / "d", tmp_path / "empty2", {"32006L0024": True}, Fetcher(tmp_path / "empty2", http=third, sleep=waits.append), before=[old])
    assert third.asked[-1].endswith("/32006L0024"), "an act read by an older reader is read again"


def test_the_most_pages_of_one_run(tmp_path):
    source = Source({"32006L0024": OJ, "31971R1182": OLD})
    manifest = run_acts(tmp_path, tmp_path / "c", ["32006L0024", "31971R1182"], Fetcher(tmp_path / "c", http=source, sleep=lambda _: None), most=1)
    assert (manifest["texts_read"], manifest["left_for_the_next_run"], manifest["records"]) == (1, 1, 2)


def test_what_the_fetcher_does_not_ask(tmp_path):
    fetcher = Fetcher(tmp_path, http=lambda *_: (403, b""), sleep=lambda _: None)
    with pytest.raises(SourceError):
        fetcher.page("../../etc/passwd")
    with pytest.raises(SourceError, match="403"):
        fetcher.page("32006L0024")
    assert len(fetcher.requested) == 1, "a refusal is not asked again"
