"""Helsedirektoratet's lovkommentarer: the comment to each section, tied by the page's own markup (issue #152). No network."""

from __future__ import annotations

import json

import pytest

from helsedirektoratet import commentaries
from helsedirektoratet.__main__ import MANIFEST_FILE, RECORDS_FILE, Fetcher, run_commentaries

PAGE = "https://www.helsedirektoratet.no/rundskriv/proveloven-med-kommentarer/rett-til-proving"


def block(anchor: str, url: str | None, heading: str, comment: str | None, changed: str = "31. mai 2024") -> str:
    """One section block in the shape helsedirektoratet.no writes it."""
    article = f'<article class="legalArticle" data-lovdata-url="{url}" data-name="x" id="{anchor}">' if url else '<article class="legalArticle">'
    tail = (f'<h3>Helsedirektoratets kommentarer</h3><div class="t-body-text"><p>{comment}</p><p>Andre avsnitt.</p></div>'
            f'<button>Lukk</button><p>Siste faglige endring:</p><p>{changed}</p><a>Se tidligere versjoner</a>') if comment else ""
    return f"""<div class="b-collapsible b-collapsible--background" data-parent-id="{anchor}">
      <button><span class="b-collapsible__heading h2" role="heading">{heading}</span></button>
      <div id="{anchor}" class="b-collapsible__content">
        <div class="b-collapsible b-collapsible--small"><button><h3 class="b-collapsible__heading">Lovtekst</h3></button>
          <div><div class="b-quote"><section class="b-box lovdata-raw-content">{article}
            <h3 class="legalArticleHeader">{heading}</h3><article class="legalP">Lovteksten, som ikke skal med.</article></article></section>
            <script>var x = "ikke tekst";</script></div></div></div>
        {tail}
      </div>
    </div>"""


SITE_PATH = "https://www.helsedirektoratet.no/rundskriv"
# The breadcrumb as helsedirektoratet.no wrote it on 21 Dec 2026: a list for the desktop, and a link back for a phone.
BREADCRUMB = f"""<nav aria-label="Brødsmulesti" class="breadcrumbs"><nav aria-label="brødsmuler"><ol>
  <li><a href="https://www.helsedirektoratet.no/">Forsiden</a></li><li><a href="{SITE_PATH}">Rundskriv</a></li>
  <li><a href="{SITE_PATH}/proveloven-med-kommentarer">Prøveloven med kommentarer</a></li><li aria-current="page">Rett til prøving</li></ol></nav>
  <div><a href="{SITE_PATH}/proveloven-med-kommentarer"><svg></svg>Tilbake</a></div></nav>"""
MARKUP = ("<html><body>" + BREADCRUMB + "<h1>\n 2. Rett til prøving </h1>"
          + block("kapittel-2-paragraf-1", "NL/lov/2001-01-01-1/§2-1", "§ 2-1 Rett til prøving", "Kommunen skal prøve.")
          + block("kapittel-2-paragraf-2", "NL/lov/2001-01-01-1/§2-2", "§ 2-2 Opphevet", None)
          + block("kapittel-2-paragraf-3", "SF/forskrift/2002-02-02-2/§3", "§ 3 Forskriften", "Forskriften sier mer.", "6. januar 2026")
          + block("x", None, "§ 2-4 Uten lenke", "Kan ikke knyttes.")
          + "<footer><p>Kontakt oss og personvern</p></footer></body></html>")


def test_each_section_block_is_tied_to_its_section_by_the_pages_own_markup():
    page = commentaries.read_page(MARKUP, PAGE)
    assert page["title"] == "Prøveloven med kommentarer" and page["blocks"] == 4
    first, repealed, regulation = page["records"]
    assert first["section_id"] == "section:2001-01-01-1:kapittel-2-paragraf-1" and first["document_id"] == "law:2001-01-01-1"
    assert first["comment"] == "Kommunen skal prøve.\nAndre avsnitt." and first["last_changed"] == "2024-05-31"
    assert {(r["rundskriv_title"], r["chapter_heading"]) for r in page["records"]} == {("Prøveloven med kommentarer", "2. Rett til prøving")}
    assert first["section_url"] == PAGE + "#kapittel-2-paragraf-1" and first["heading"] == "§ 2-1 Rett til prøving"
    assert "Lovteksten" not in first["comment"] and "ikke tekst" not in first["comment"]   # the quoted law text and scripts are not kept
    assert "Kontakt oss" not in (regulation["comment"] or "")                               # the page footer is not part of the last comment
    assert repealed["comment"] is None and repealed["comment_characters"] == 0
    assert regulation["document_id"] == "forskrift:2002-02-02-2" and regulation["last_changed"] == "2026-01-06"
    assert page["unread"] == ["§ 2-4 Uten lenke"]                                           # a block without a section link is listed, not guessed


def test_only_commentary_pages_and_the_sitemap_may_be_asked_for():
    commentaries.allowed(commentaries.SITEMAP)
    commentaries.allowed(PAGE)
    for address in ("https://www.helsedirektoratet.no/retningslinjer/x", "https://lovdata.no/lov/2001-01-01-1", PAGE + "/../../search"):
        with pytest.raises(commentaries.NotAllowed):
            commentaries.allowed(address)


def test_the_sitemap_gives_the_commentary_pages_once_each():
    xml = "".join(f"<url><loc>{u}</loc></url>" for u in (PAGE, PAGE + "/", "https://www.helsedirektoratet.no/rundskriv/proveloven-med-kommentarer",
                                                       "https://www.helsedirektoratet.no/veiledere/x/y"))
    assert commentaries.pages_in_sitemap(xml) == [PAGE]


def test_a_run_writes_records_and_a_manifest_and_counts_a_page_that_is_gone(tmp_path, monkeypatch):
    monkeypatch.setattr("helsedirektoratet.__main__.FEWEST_PAGES", 1)
    gone = PAGE.replace("rett-til-proving", "borte")
    site = {commentaries.SITEMAP: (200, f"<loc>{PAGE}</loc><loc>{gone}</loc>"), PAGE: (200, MARKUP), gone: (404, "")}
    waits = []
    fetcher = Fetcher(tmp_path / "cache", http=lambda a: site[a], sleep=waits.append)
    manifest = run_commentaries(tmp_path / "out", tmp_path / "cache", fetcher=fetcher, retrieved_at="2026-12-21T12:00:00Z")
    assert manifest["ok"] and manifest["records"] == 3 and manifest["with_a_comment"] == 2 and manifest["pages_gone"] == [gone]
    assert waits == [3.0, 3.0]                                     # a pause before every request but the first
    assert manifest["licence"].startswith("NLOD") and manifest["attribution"] == "Kilde: Helsedirektoratet"
    lines = [json.loads(line) for line in (tmp_path / "out" / RECORDS_FILE).read_text("utf-8").splitlines()]
    assert lines[0]["provenance"]["page_url"] == PAGE and json.loads((tmp_path / "out" / MANIFEST_FILE).read_text("utf-8"))["records"] == 3
    # a second run takes the pages from the cache and asks only for the sitemap again
    again = Fetcher(tmp_path / "cache", http=lambda a: site[a], sleep=waits.append)
    run_commentaries(tmp_path / "out", tmp_path / "cache", fetcher=again, retrieved_at="2026-12-21T12:00:00Z")
    assert again.requested == [commentaries.SITEMAP, gone]


def test_a_refusal_from_the_site_stops_the_run(tmp_path):
    fetcher = Fetcher(tmp_path / "cache", http=lambda a: (403, ""), sleep=lambda s: None)
    with pytest.raises(Exception, match="403"):
        run_commentaries(tmp_path / "out", tmp_path / "cache", fetcher=fetcher)


def test_a_page_with_no_breadcrumb_to_the_rundskriv_gives_no_title_and_none_is_made_from_the_address():
    page = commentaries.read_page(MARKUP.replace(BREADCRUMB, f'<a href="{SITE_PATH}/proveloven-med-kommentarer">Meny</a>'), PAGE)
    assert page["title"] is None and {r["rundskriv_title"] for r in page["records"]} == {None}
    assert page["records"][0]["chapter_heading"] == "2. Rett til prøving"
