"""A list inside a list: every point stands once, with its own words and its own number or letter (issue #471)."""

from __future__ import annotations

import re
import tarfile
from pathlib import Path

from bs4 import BeautifulSoup, Tag

from law_graph_agent.parser import _act_blocks, _direct_legal_paragraphs, _is_ledd, _is_skipped, _outermost, parse_law_html
from test_corpus_regression import NLOD_EXCERPT, _load_member, nlod_pack  # noqa: F401 - the fixture

HOL_3_2 = "section:2011-06-24-30:kapittel-3-paragraf-2"


def paragraphs(html: str, section: str) -> list[tuple[str, str]]:
    graph = parse_law_html(html, source="nl/" + ("nl-20110624-030.xml" if "2011" in section else "nl-20010101-001.xml"))
    return [(n["kind"], n["text"]) for n in graph["nodes"] if n["type"] == "paragraph" and n["section_id"] == section]


def test_hol_3_2_has_each_point_once_with_its_number():
    found = paragraphs(NLOD_EXCERPT.read_text("utf-8"), HOL_3_2)
    assert found[0][0] == "ledd" and found[0][1].endswith("skal kommunen blant annet tilby følgende:")
    assert found[1:11] == [
        ("punkt:1.", "Helsefremmende og forebyggende tjenester, herunder:"),
        ("punkt:a.", "helsetjeneste i skoler og"),
        ("punkt:b.", "helsestasjonstjeneste"),
        ("punkt:2.", "Svangerskaps- og barselomsorgstjenester"),
        ("punkt:3.", "Hjelp ved ulykker og andre akutte situasjoner, herunder:"),
        ("punkt:a.", "legevakt,"),
        ("punkt:b.", "heldøgns medisinsk akuttberedskap,"),
        ("punkt:c.", "medisinsk nødmeldetjeneste, og"),
        ("punkt:d.", "psykososial beredskap og oppfølging."),
        ("punkt:4.", "Utredning, diagnostisering og behandling, herunder fastlegeordning"),
    ]


def document(body: str) -> str:
    return ('<html><head><title>Prøvelov</title></head><body><dl><dt class="dokid">DokumentID</dt><dd class="dokid">NL/lov/2001-01-01-1</dd></dl>'
            f'<main class="documentBody"><section class="section" id="kapittel-1" data-name="kap1"><h2>Kapittel 1. Om loven</h2>{body}</section></main></body></html>')


def article(body: str) -> str:
    return document('<article class="legalArticle" id="paragraf-1" data-name="§1"><h3 class="legalArticleHeader"><span class="legalArticleValue">§ 1</span>. '
                    f'<span class="legalArticleTitle">Liste</span></h3>{body}</article>')


def li(label: str, body: str) -> str:
    return f'<li data-name="{label}"><article class="listArticle">{body}</article></li>'


def p(body: str) -> str:
    return f'<article class="legalP">{body}</article>'


NESTED = ("<ol>" + li("1.", p("Første, herunder:<ol>" + li("a.", p("en og")) + li("b.", p("to")) + "</ol>") + '<article class="defaultP">Dette gjelder begge.</article>')
          + li("2.", p("<ol>" + li("a.", p("bare liste")) + "</ol>")) + "</ol>")
POINTS = [("punkt:1.", "Første, herunder:"), ("punkt:a.", "en og"), ("punkt:b.", "to"), ("punkt", "Dette gjelder begge."), ("punkt:2. a.", "bare liste")]


def test_words_after_an_inner_list_come_after_it_and_a_point_without_words_keeps_its_number():
    assert paragraphs(article(p("Følgende:" + NESTED)), "section:2001-01-01-1:paragraf-1") == [("ledd", "Følgende:"), *POINTS]


def test_a_list_right_under_the_section_and_one_in_a_ledd_inside_a_ledd():
    assert paragraphs(article(NESTED), "section:2001-01-01-1:paragraf-1") == POINTS
    inner = f'<article class="numberedLegalP">(1) Innledning. {p("Følgende:" + NESTED)}</article>'
    assert paragraphs(article(inner), "section:2001-01-01-1:paragraf-1") == [("ledd", "(1) Innledning. Følgende:"), *POINTS]


def test_a_changed_text_and_an_act_without_sections():
    changed = f'<article class="document-change"><article class="change">{p("Følgende:" + NESTED)}</article></article>'
    assert paragraphs(article(changed), "section:2001-01-01-1:paragraf-1") == [("ledd", "Følgende:"), *POINTS]
    assert paragraphs(document(p("Følgende:" + NESTED)), "section:2001-01-01-1:kapittel-1") == [("ledd", "Følgende:"), *POINTS]


def test_words_after_a_list_in_a_ledd_stand_after_it():
    """As in law:1948-12-03-7 kap. 3 § 1: joined to the words before the list, they say another rule (QA on #491)."""
    inner = f'<article class="numberedLegalP">1. {p("Kan medregnes<ol>" + li("a.", p("tid til sjøs")) + "</ol>")}{p("Tid som nevnt i annet ledd, kan ikke medregnes.")}</article>'
    want = [("ledd", "1. Kan medregnes"), ("punkt:a.", "tid til sjøs"), ("fortsettelse", "Tid som nevnt i annet ledd, kan ikke medregnes.")]
    assert paragraphs(article(inner), "section:2001-01-01-1:paragraf-1") == want
    after = p("Den som<ol>" + li("a.", p("bor her")) + '</ol><p class="leddfortsettelse">har rett til hjelp.</p>')
    assert paragraphs(document(after), "section:2001-01-01-1:kapittel-1") == [("ledd", "Den som"), ("punkt:a.", "bor her"), ("fortsettelse", "har rett til hjelp.")]


def test_a_heading_in_a_point_is_a_line_of_its_own():
    body = "<ol>" + li("8.", '<span class="miscHeadline">Innberetning</span>' + p("Kommunen skal melde fra.")) + "</ol>"
    assert paragraphs(article(body), "section:2001-01-01-1:paragraf-1") == [("punkt:8.", "Innberetning"), ("punkt", "Kommunen skal melde fra.")]


SIGNS = re.compile(r"\s+|[–—*-]")


def _source(parts: list[Tag]) -> str:
    """The words as they stand in the source, without spaces, dashes and Lovdata's notes."""
    return SIGNS.sub("", "".join(
        text for part in parts for text in part.find_all(string=True)
        if not any(isinstance(q, Tag) and _is_skipped(q) for q in text.parents)
    ))


def _read(blocks: list) -> str:
    return SIGNS.sub("", "".join(text for text, *_ in blocks))


def out_of_step(raw: str) -> tuple[int, list[str | None]]:
    """How many sections with a list were compared with the file, and those whose words are not the source's, each once and in order."""
    seen, wrong = 0, []
    soup = BeautifulSoup(raw, "lxml")
    articles = soup.select("article.legalArticle")
    for section in articles or soup.select("main.documentBody section"):
        if not section.find("li"):
            continue
        if articles:
            outer = [c for c in section.find_all(["article", "ol", "ul"], recursive=False) if c.name != "article" or _is_ledd(c)]
            # Text marked as changed is read too, but not its lead-ins (#488), so it is not compared.
            blocks = [] if section.select_one("article.document-change") else _direct_legal_paragraphs(section)
            if not blocks:
                continue
        else:
            outer = _outermost(section, lambda t: t.name == "article" and bool({"legalP", "defaultP"} & set(t.get("class") or [])))
            blocks = _act_blocks(section)
        seen += 1
        if _read(blocks) != _source(outer):
            wrong.append(section.get("id"))
    return seen, wrong


def kinds_and_openings(pack: Path, member: str, section: str) -> list[tuple[str, str]]:
    graph = parse_law_html(_load_member(pack, member), source=member)
    return [(n["kind"], " ".join(n["text"].split()[:5])) for n in graph["nodes"] if n["type"] == "paragraph" and n["section_id"] == section]


def test_words_after_the_list_in_law_1948_12_03_7_chapter_3_section_1(nlod_pack: Path):  # noqa: F811
    found = kinds_and_openings(nlod_pack, "nl/nl-19481203-007.xml", "section:1948-12-03-7:kapittel-3-paragraf-1")
    assert found[:6] == [
        ("ledd", "1. Rett til alderspensjon har"), ("punkt:a.", "opptjente premieuker etter lov 28."), ("punkt:b.", "opptjeningstid i andre pensjonsordninger, dersom"),
        ("punkt:c.", "vernepliktstjeneste avsluttet før 1981 dersom"), ("fortsettelse", "Tid som nevnt i annet"), ("ledd", "2. Pensjonsalderen er 60 år"),
    ]


def test_words_after_a_nested_list_in_law_1972_05_12_28_section_17(nlod_pack: Path):  # noqa: F811
    """Number 3 goes on after its points a and b, before number 4."""
    found = kinds_and_openings(nlod_pack, "nl/nl-19720512-028.xml", "section:1972-05-12-28:kapittel-3-paragraf-17")
    assert found[4:] == [
        ("punkt:3.", "Er det etter konvensjon domsmyndighet"), ("punkt:a.", "det foretas rettslig skritt til"), ("punkt:b.", "det settes fram rettidig begjæring"),
        ("punkt", "Blir domsmyndigheten lagt til Norge"), ("punkt:4.", "Paragrafen her gjelder ikke statens"),
    ]


def test_every_list_in_the_laws_pack_is_read_as_it_stands(nlod_pack: Path):  # noqa: F811
    seen, wrong = 0, []
    with tarfile.open(nlod_pack, "r:bz2") as tar:
        for member in tar:
            raw = tar.extractfile(member).read().decode("utf-8") if member.name.endswith(".xml") else ""
            if "<li" in raw:
                compared, bad = out_of_step(raw)
                seen += compared
                wrong += [(member.name, where) for where in bad]
    assert wrong == [] and seen > 1000, (seen, len(wrong), wrong[:10])
