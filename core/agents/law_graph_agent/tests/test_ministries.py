"""The ministries a document's header names (``dd.ministry``), kept on the document node as Lovdata writes them."""

from __future__ import annotations

import pytest

from law_graph_agent.parser import parse_law_html

PAGE = """<html lang="nb"><head><title>Lov om prøve</title></head><body><header class="documentHeader"><dl class="data-document-key-info">
<dt class="legacyID">Datokode</dt><dd class="legacyID">{legacy}</dd><dt class="dokid">DokumentID</dt><dd class="dokid">{dokid}</dd>{ministry}
<dt class="title">Tittel</dt><dd class="title">Lov om prøve</dd></dl></header>
<main class="documentBody"><article class="legalArticle" data-name="§1" id="paragraf-1"><h2 class="legalArticleHeader"><span class="legalArticleValue">§ 1</span></h2>
<article class="legalP">Tekst.</article></article></main></body></html>"""
LAW = {"legacy": "LOV-2001-01-01-1", "dokid": "NL/lov/2001-01-01-1"}
REGULATION = {"legacy": "FOR-2002-02-02-2", "dokid": "SF/forskrift/2002-02-02-2"}


def document(header: str, kind: dict[str, str] = LAW) -> dict:
    return next(n for n in parse_law_html(PAGE.format(ministry=header, **kind))["nodes"] if n["type"] in ("law", "forskrift"))


def field(*names: str) -> str:
    return '<dt class="ministry">Departement</dt><dd class="ministry"><ul>' + "".join(f"<li>{n}</li>" for n in names) + "</ul></dd>"


@pytest.mark.parametrize("kind", [LAW, REGULATION])
def test_the_ministry_is_kept_as_written_on_laws_and_regulations(kind):
    assert document(field("Kommunal- og distriktsdepartementet"), kind)["ministries"] == ["Kommunal- og distriktsdepartementet"]


def test_several_ministries_are_kept_in_the_order_of_the_header_and_each_once():
    assert document(field("Landbruks- og matdepartementet", "Klima- og miljødepartementet", "Landbruks- og matdepartementet"))["ministries"] == [
        "Landbruks- og matdepartementet", "Klima- og miljødepartementet"]


def test_a_name_that_is_not_in_a_list_is_read_too():
    assert document('<dt class="ministry">Departement</dt><dd class="ministry">Finansdepartementet</dd>')["ministries"] == ["Finansdepartementet"]


@pytest.mark.parametrize("header", ["", field(), '<dt class="ministry">Departement</dt><dd class="ministry"> </dd>'])
def test_a_header_without_a_ministry_gives_no_field_and_no_guess(header):
    assert "ministries" not in document(header)
