"""A list inside a list: every point stands once, with its own words and its own number or letter (issue #471)."""

from __future__ import annotations

import re
import tarfile
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup, Tag

from law_graph_agent.parser import _direct_legal_paragraphs, _is_skipped, parse_law_html
from test_corpus_regression import NLOD_EXCERPT, nlod_pack  # noqa: F401 - the fixture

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


def _letters(node: Tag) -> Counter[str]:
    """The letters of an element without Lovdata's notes: what a reader of it should find, each once."""
    out: Counter[str] = Counter()
    for text in node.find_all(string=True):
        if not any(isinstance(q, Tag) and _is_skipped(q) for q in text.parents):
            out.update(re.sub(r"\s+", "", text))
    return out


def test_every_section_of_the_laws_pack_with_an_inner_list_has_its_words_once(nlod_pack: Path):  # noqa: F811
    """Against the source itself: the letters of the ledd and lists in the file are those of the paragraphs, no more and no fewer."""
    seen, wrong = 0, []
    with tarfile.open(nlod_pack, "r:bz2") as tar:
        for member in tar:
            raw = tar.extractfile(member).read().decode("utf-8") if member.name.endswith(".xml") else ""
            if not re.search(r"<li\b(?:(?!</li>).)*<li\b", raw, re.DOTALL):
                continue
            for section in BeautifulSoup(raw, "lxml").select("article.legalArticle"):
                if not section.select_one("li li"):
                    continue
                read = [c for c in section.find_all(["article", "ol", "ul"], recursive=False)
                        if c.name != "article" or {"legalP", "numberedLegalP"} & set(c.get("class") or [])]
                want = sum((_letters(c) for c in read), Counter())
                have = Counter(re.sub(r"\s+", "", "".join(text for text, *_ in _direct_legal_paragraphs(section))))
                if section.select_one("article.document-change"):
                    continue
                seen += 1
                if have != want:
                    wrong.append((member.name, section.get("id"), dict(have - want), dict(want - have)))
    assert wrong == [] and seen > 100, (seen, wrong[:5])
