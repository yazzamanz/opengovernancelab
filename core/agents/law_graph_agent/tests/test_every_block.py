"""Every text block under a section is in its text, in the order of the source, whatever its markup (issue #488)."""

from __future__ import annotations

import tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup

from law_graph_agent import parser
from law_graph_agent.parser import _act_blocks, _section_blocks, _signs, _source_signs, parse_law_html
from test_corpus_regression import _load_member, nlod_pack  # noqa: F401 - the fixture
from test_nested_lists import article, document, li, p, paragraphs

SECTION = "section:2001-01-01-1:paragraf-1"
CHAPTER = "section:2001-01-01-1:kapittel-1"


def margin(number: str, body: str) -> str:
    return f'<article class="marginIdArticle"><span class="data-marginOriginalId">{number}</span>{body}</article>'


def default(body: str) -> str:
    return f'<article class="defaultP">{body}</article>'


def left_out(html: str) -> list[str]:
    return parse_law_html(html, source="nl/nl-20010101-001.xml")["meta"]["sections_with_words_left_out"]


def test_blocks_of_every_kind_stand_in_the_order_of_the_source():
    body = (p("Med dette menes:") + default("<i>Lege:</i> den som er lege<ul>" + li("-", p("i Norge")) + "</ul>eller tannlege.") + p("Andre ledd.")
            + '<article class="centeredP">A</article><div class="indent">' + p("Innrykket ledd.") + default("Innrykket.") + "</div>"
            + "<blockquote>" + default("«Sitat»") + "</blockquote><table><tr><td>Vekt</td><td>10</td></tr></table>")
    assert paragraphs(article(body), SECTION) == [
        ("ledd", "Med dette menes:"), ("avsnitt", "Lege: den som er lege"), ("punkt:-", "i Norge"), ("avsnitt", "eller tannlege."), ("ledd", "Andre ledd."),
        ("avsnitt", "A"), ("ledd", "Innrykket ledd."), ("avsnitt", "Innrykket."), ("avsnitt", "«Sitat»"), ("avsnitt", "Vekt 10"),
    ]
    assert left_out(article(body)) == []


def test_a_number_in_the_margin_is_the_label_of_its_first_line():
    body = (margin("1.", '<span class="miscHeadline"><i>Luftrør</i></span>') + margin("1.1.", p("Høyde over dekk.") + p("Nytt ledd:<ol>" + li("a.", p("dekk")) + "</ol>"))
            + margin("1.2.", "<ol>" + li("a.", p("bare liste")) + "</ol>") + margin("1.3.", ""))
    want = [("nummer:1.", "Luftrør"), ("nummer:1.1.", "Høyde over dekk."), ("nummer", "Nytt ledd:"), ("punkt:a.", "dekk"), ("nummer:1.2. a.", "bare liste"), ("nummer", "1.3.")]
    assert paragraphs(article(body), SECTION) == want and left_out(article(body)) == []
    assert paragraphs(document(body), CHAPTER) == want and left_out(document(body)) == []


def test_words_that_go_on_after_a_ledd_belong_to_it_and_stray_words_are_read():
    body = p("Den som<ol>" + li("a.", p("bor her")) + "</ol>") + '<p class="leddfortsettelse">har rett til hjelp.</p>Løse <a href="lov/2001-01-01-1">ord</a>.'
    assert paragraphs(article(body), SECTION) == [("ledd", "Den som"), ("punkt:a.", "bor her"), ("fortsettelse", "har rett til hjelp."), ("avsnitt", "Løse ord.")]


def test_a_changed_text_has_its_lead_in_and_the_number_of_the_new_section():
    new = ('<article class="futureLegalArticle"><span class="futureLegalArticleHeader"><span class="legalArticleValue">§ 4</span>. '
           '<span class="legalArticleTitle">Navn</span></span>' + p("Navnet skal meldes.") + "</article>")
    change = '<article class="document-change">' + default("I loven gjøres følgende endring:") + '<article class="change">' + default("§ 4 skal lyde:") + new + "</article></article>"
    assert paragraphs(article(change), SECTION) == [
        ("avsnitt", "I loven gjøres følgende endring:"), ("avsnitt", "§ 4 skal lyde:"), ("avsnitt", "§ 4. Navn"), ("ledd", "Navnet skal meldes.")]
    assert paragraphs(document(change), CHAPTER)[2:] == [("avsnitt", "§ 4. Navn"), ("ledd", "Navnet skal meldes.")]


def test_an_act_without_sections_keeps_its_numbered_ledd():
    body = f'<article class="numberedLegalP">(1) Første. {p("Mer.")}</article>' + default("– – –") + margin("2.", p("– – –")) + "<ol>" + li("a.", p("Tekst.") + p("– – –")) + "</ol>"
    assert paragraphs(document(body), CHAPTER) == [("ledd", "(1) Første. Mer."), ("nummer:2.", "– – –"), ("punkt:a.", "Tekst."), ("punkt", "– – –")]


def test_notes_and_footnotes_are_not_lines_of_the_text():
    body = p("Tekst.") + '<article class="changesToParent">Endret ved lov.</article><footer class="footnotes"><article class="footnote">1 Note.</article></footer>'
    assert paragraphs(article(body), SECTION) == [("ledd", "Tekst.")] and left_out(article(body)) == []


def test_a_number_in_the_blocks_is_not_taken_for_a_section_of_the_document_but_a_link_is_read():
    """As in forskrift 1987-09-04-743, 2021-04-09-1194 and 2010-06-22-4998 (QA on #517)."""
    first = ('<article class="legalArticle" id="paragraf-1" data-name="§1"><h3 class="legalArticleHeader"><span class="legalArticleValue">§ 1</span></h3>'
             + p("Første.") + "</article>")
    second = ('<article class="legalArticle" id="paragraf-2" data-name="§2"><h3 class="legalArticleHeader"><span class="legalArticleValue">§ 2</span></h3>'
              + p("Andre.") + "{}</article>")

    def goes_to(body: str) -> set[str]:
        graph = parse_law_html(document(first + second.format(body)), source="nl/nl-20010101-001.xml")
        return {e["to"] for e in graph["edges"] if e["type"] != "CONTAINS"}

    assert goes_to(margin("1.1.", p("Anlegg i samsvar med § 1 i forskrift av 22. juni 1990 nr. 536."))) == {"reference:s-1-i-forskrift-av-22-juni-1990-nr-536"}
    assert goes_to(default("§ 1 i forskriften skal lyde:")) == {"reference:s-1"}
    assert goes_to(default("§ 2.1. Veiledningens innhold")) == set()
    assert goes_to(default('Se <a href="lov/2001-01-01-1/§1">§ 1</a>.')) == {SECTION} == goes_to(p("Se § 1."))


def test_a_footnote_mark_is_not_in_the_text_whichever_reader_made_it():
    """As in forskrift 1977-06-24-9453 kap. 1 § 2, which read "Kongen 1 kan kreve" (issue #501)."""
    mark = '<sup class="footnotereference">1</sup>'
    body = (p(f"Kongen{mark} kan kreve.") + p(f"Etter <i>loven{mark}</i> gjelder dette.") + f'<article class="numberedLegalP">(2) {p(f"Staten{mark} betaler.")}</article>'
            + default(f"<b>Lege:{mark}</b> den som er lege.") + p(f"Følgende gjelder{mark}<ol>" + li("a.", p(f"<i>båt{mark}</i>")) + "</ol>") + margin("1.", p(f"<i>Rør{mark}</i>")))
    want = ["Kongen kan kreve.", "Etter loven gjelder dette.", "(2) Staten betaler.", "Lege: den som er lege.", "Følgende gjelder", "båt", "Rør"]
    assert [text for _, text in paragraphs(article(body), SECTION)] == want
    assert "1" not in "".join(text for _, text in paragraphs(document(body), CHAPTER))


def test_a_block_that_a_reader_drops_or_moves_is_named(monkeypatch):
    body = p("Første ledd.") + default("Andre avsnitt.") + p("Tredje ledd.")
    whole = parser._section_blocks
    monkeypatch.setattr(parser, "_section_blocks", lambda tag, **how: [b for b in whole(tag, **how) if b[1] != "avsnitt"])
    assert left_out(article(body)) == [SECTION]
    monkeypatch.setattr(parser, "_section_blocks", lambda tag, **how: whole(tag, **how)[::-1])
    assert left_out(article(body)) == [SECTION]
    monkeypatch.setattr(parser, "_section_blocks", lambda tag, **how: [])
    assert left_out(document(body)) == [CHAPTER]


def _out_of_step(item: tuple[str, str]) -> tuple[int, list[tuple[str, str | None]]]:
    """How many sections of a file were compared, and those whose words are not the file's, each once and in order, without footnote marks."""
    member, raw = item
    soup = BeautifulSoup(raw, "lxml")
    articles = soup.select("article.legalArticle")
    read = _section_blocks if articles else _act_blocks
    sections = articles or soup.select("main.documentBody section")
    wrong = []
    for section in sections:
        blocks = read(section)
        same = _signs("".join(f"{label or ''}{text}" for text, _, label, _ in blocks)) == _source_signs(section)
        if not same:
            wrong.append((member, section.get("id")))
    return len(sections), wrong


def test_every_section_in_the_laws_pack_has_the_words_of_the_file_and_no_more(nlod_pack: Path):  # noqa: F811
    with tarfile.open(nlod_pack, "r:bz2") as tar:
        files = [(m.name, tar.extractfile(m).read().decode("utf-8")) for m in tar if m.name.endswith(".xml")]
    with ProcessPoolExecutor(4) as pool:
        found = list(pool.map(_out_of_step, files, chunksize=8))
    wrong = [w for _, bad in found for w in bad]
    assert wrong == [] and sum(n for n, _ in found) > 15000, (sum(n for n, _ in found), len(wrong), wrong[:10])


def test_law_1994_06_24_39_section_with_an_indented_block(nlod_pack: Path):  # noqa: F811
    graph = parse_law_html(_load_member(nlod_pack, "nl/nl-19940624-039.xml"), source="nl/nl-19940624-039.xml")
    text = [n["text"] for n in graph["nodes"] if n["type"] == "paragraph" and n["section_id"] == "section:1994-06-24-39:kapittel-9-paragraf-2"]
    assert any(t.startswith("«bortfrakter» betyr en person") for t in text)
