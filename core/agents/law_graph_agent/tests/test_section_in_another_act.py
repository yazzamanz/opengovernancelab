"""A section number followed by the act it is in is not a section of the document it stands in (issue #494)."""

from __future__ import annotations

import time

import pytest

from law_graph_agent.parser import parse_law_html

LAW, REGULATION = "NL/lov/2001-01-01-1", "SF/forskrift/2001-01-01-1"


def references(text: str, *, document: str = REGULATION, title: str = "Forskrift om prøving", more: str = "", block: str = "legalP") -> list[tuple]:
    """(where it goes or the words, href) for each reference § 3 of a small document makes. It has §§ 1 to 3."""
    def article(n: int, body: str) -> str:
        return (f'<article class="legalArticle" id="paragraf-{n}" data-name="§{n}"><h3 class="legalArticleHeader"><span class="legalArticleValue">§ {n}</span></h3>{body}</article>')
    body = "".join(f'<article class="{block}">{part}</article>' for part in text.split("\n"))
    html = (f'<html><head><title>{title}</title></head><body><dl><dt class="dokid">DokumentID</dt><dd class="dokid">{document}</dd><dt class="refid">RefID</dt><dd class="refid">{document[3:]}</dd></dl><main class="documentBody">'
            f'<section class="section" id="kapittel-1" data-name="kap1"><h2>Kapittel 1</h2>{article(1, "<article class=legalP>Første.</article>")}'
            f'{article(2, f"<article class=legalP>Andre. {more}</article>")}{article(3, body)}</section></main></body></html>')
    graph = parse_law_html(html, source=("nl/nl" if document == LAW else "sf/sf") + "-20010101-0001.xml")
    nodes = {n["id"]: n for n in graph["nodes"]}
    return [(nodes[e["to"]].get("citation") or f"§ {nodes[e['to']]['number']} her", nodes[e["to"]].get("href")) for e in graph["edges"]
            if e["from"] == "section:2001-01-01-1:paragraf-3" and e["type"] == "HENVISER_TIL"]


@pytest.mark.parametrize(("text", "wanted"), [
    ("Nedsatt sikt, § 1 i forskrift av 25. januar 1990 nr. 92 om bruk av kjøretøy", [("§ 1 i forskrift av 25. januar 1990 nr. 92", "forskrift/1990-01-25-92/§1")]),
    ("Rente etter § 2 første ledd nr. 1 i lov 17. desember 1976 nr. 100 om renter.", [("§ 2 i lov 17. desember 1976 nr. 100", "lov/1976-12-17-100/§2")]),
    ("etter § 1 eller § 2 i forskrift av 17. juni 1986 om brann", [("§ 1 i forskrift av 17. juni 1986", None), ("§ 2 i forskrift av 17. juni 1986", None)]),
    ("jf. § 1 i forskrift om krav til beredskap.", [("§ 1 i forskrift om krav til beredskap", None)]),
    ("mulkt etter § 1 i loven, kan ilegges", [("§ 1 i loven", None)]),
    ("I forskriften skal § 2 skal lyde:", [("§ 2", None)]),
    ("§ 1 i forskriften skal lyde:\nKommunen skal følge § 2.", [("§ 1", None), ("§ 2", None)]),   # what follows is the other act's text
])
def test_the_words_after_the_number_say_which_act_it_is_in(text, wanted):
    assert sorted(r for r in references(text) if r[0].startswith("§")) == sorted(wanted)


@pytest.mark.parametrize(("text", "words"), [
    ("§ 1 i lov om endringer i lov 9. juni 1978 nr. 50 om kulturminner, som", "i lov om endringer i lov 9. juni 1978 nr. 50 om kulturminner"),
    ("jf. § 1 i lov om laksefisk og innlandsfisk m.v.", "i lov om laksefisk og innlandsfisk m.v."),
    ("etter § 1 i lov om skipsfart mv. Den som", "i lov om skipsfart mv."),
    ("(jf. § 1 i lov om skipsfart m.m) gjelder", "i lov om skipsfart m.m"),
    ("tilskott etter § 1 i forskrift om tilskott etter tilskottsloven kapittel 4 eller tillegg etter § 3 i forskrift om tillegg.", "i forskrift om tilskott etter tilskottsloven kapittel 4"),
    ("etter § 1 i lov om jakt og fangst.", "i lov om jakt og fangst"),
    ("jf. § 1 i lov om produksjon, transport og omsetning av agn.", "i lov om produksjon, transport og omsetning av agn"),
    ("etter § 1 i forskrift om fagskoleutdanning kan studentar som", "i forskrift om fagskoleutdanning"),
    ("etter § 1 i lov om pensjonering for militærpersoner og, om nødvendig", "i lov om pensjonering for militærpersoner"),
    ("etter § 1 i lov om arbeidervern i 2005. Den som", "i lov om arbeidervern i 2005"),
    ("etter § 1 i lov om " + "ord uten slutt " * 12, "i lov om …"),
])
def test_an_act_named_by_its_title_alone_is_cited_by_the_title_and_not_by_the_sentence(text, words):
    """QA on #542: "§ 9a i lov om endringer i lov 9" and "§ 1-1 i forskrift om fagskoleutdanning kan studentar som kan …"."""
    assert (f"§ 1 {words}", None) in references(text)


@pytest.mark.parametrize("text", [
    "Etter § 1 kan kommunen gi hjelp.", "etter § 1 i forskriften her gjelder", "etter § 1 i denne forskriften gjelder", "nemnd etter § 1 i forskriften, og", "§ 1 første ledd skal det opplyses om",
    "vilkårene i § 1 eller i forskrift gitt med hjemmel i lov", "§ 1 i forskrift av 1. januar 2001 nr. 1 om prøving", "etter § 1 i minst ti år", "§ 1, og i lov om bygg står det mer",
])
def test_a_section_of_the_document_itself_is_still_found(text):
    assert ("§ 1 her", None) in references(text)


def test_a_date_after_the_title_names_the_act_too():
    """As in law 1975-12-19-26 § 1, which suspends a law of 1962."""
    text = "I medhold av § 1 annet ledd i lov om skattefrie fondsavsetninger av 14. desember 1962 nr. 1 suspenderes loven med virkning"
    assert references(text)[-1:] == [("§ 1 i lov om skattefrie fondsavsetninger av 14. desember 1962 nr. 1", "lov/1962-12-14-1/§1")]
    of_another = "§ 1 i lov om endringer i lov av 9. juni 1903 nr. 7 om kontroll"   # the date is that of the law it changes
    assert ("§ 1 i lov om endringer i lov av 9. juni 1903 nr. 7 om kontroll", None) in references(of_another)


@pytest.mark.parametrize("and_so_on", ["m.v.", "m. v.", "mv.", "m.m."])
def test_a_date_is_read_after_a_title_that_ends_in_and_so_on(and_so_on):
    """"§ 28 i lov om løsgjengeri m.v. av 31. mai 1900" (issue #587)."""
    assert references(f"straff etter § 1 i lov om løsgjengeri {and_so_on} av 31. mai 1900 nr. 5 kan") == [(f"§ 1 i lov om løsgjengeri {and_so_on} av 31. mai 1900 nr. 5", "lov/1900-05-31-5/§1")]
    assert references(f"straff etter § 1 i lov om løsgjengeri {and_so_on} av 31. mai 1900.") == [(f"§ 1 i lov om løsgjengeri {and_so_on} av 31. mai 1900", None)]


def test_a_law_calls_itself_the_law_and_the_regulation_is_another_act():
    assert references("etter § 1 i loven", document=LAW, title="Lov om prøving") == [("§ 1 her", None)]
    assert references("etter § 1 i forskriften", document=LAW, title="Lov om prøving") == [("§ 1 i forskriften", None)]
    assert references("etter § 1 i prøveloven", document=LAW, title="Lov om prøving (prøveloven)")[-1] == ("§ 1 her", None)


def test_a_short_name_stands_for_the_act_the_documents_own_links_give_it():
    link = 'Se <a href="lov/2018-06-08-28/§9">fagskoleloven § 9</a>'
    assert references("jf. § 1 i fagskoleloven.", more=link)[-1] == ("§ 1 i fagskoleloven", "lov/2018-06-08-28/§1")
    two = link + ' og <a href="lov/2003-01-01-1/§9">fagskoleloven § 9</a>'
    assert references("jf. § 1 i fagskoleloven.", more=two)[-1] == ("§ 1 i fagskoleloven", None)


def test_the_words_of_every_block_are_read_and_a_sub_heading_is_not_a_citation():
    """#488 kept these blocks out of the reading until this was solved."""
    assert references("Se § 1.", block="defaultP") == [("§ 1 her", None)]
    assert references("§ 2.1. Veiledningens innhold", block="defaultP") == []


def test_a_long_list_of_numbers_is_read_in_a_moment():
    start = time.monotonic()
    references("etter " + ", ".join(f"§ {n} første ledd nr. {n}" for n in range(1, 400)) + " x")
    assert time.monotonic() - start < 20
