"""Bufdir's guidance documents: title, kind, date and the paragraphs that cite a section (issue #152). No network.

The markup is cut from pages of bufdir.no as they were on 22 Dec 2026, shortened. The line that names who a letter is to
has a made-up receiver.
"""

from __future__ import annotations

import json

import pytest

from bufdir import documents
from bufdir.__main__ import MANIFEST_FILE, RECORDS_FILE, Fetcher, SourceError, main, run_documents

GUIDE = "https://www.bufdir.no/fagstotte/produkter/veileder_internkontroll_for_kommunens_barnevernstjeneste/"
CIRCULAR = "https://www.bufdir.no/fagstotte/produkter/saksbehandlingsrundskrivet/"
LETTER = documents.LAW_PAGES + "/tolkningsuttalelser/51377-2-2023/"
OLD_LETTER = documents.LAW_PAGES + "/tolkningsuttalelser/4234-2014/"


def crumbs(last: str) -> str:
    return (f'<nav class="bd-breadcrumbsv2__navigation " aria-label="Du er her:"><ul><li><a href="https://www.bufdir.no/">Forside</a></li>'
            f'<li><span>{last}</span></li></ul></nav>')


def guide(title: str, published: str, box: str, body: str) -> str:
    """A page on the list of veiledere, in the shape bufdir.no writes it: the title twice, a table of contents, a box, the text."""
    return f"""<html><body><header><p>Søk § 1</p></header><main id="main">{crumbs(title)}<div class="bd-guideline-page"><h1 class="sr-only">{title}</h1>
<aside class="bd-side-menu"><ul><li><a href="#heading-contentlink-8147">Formål § 9-9</a></li></ul></aside>
<div class="bd-guideline-page__right-section"><h1 class="bd-guideline-page__main-header" aria-hidden="true">{title}</h1>
<p class="bl-m-b-1"><span class="bl-semibold">Utarbeidet av<!-- -->: </span><span>Bufdir</span></p>
<p><span class="bl-semibold">Publisert<!-- -->: </span><time dateTime="{published}">en dag</time></p>
<div data-epi-edit="OnConsultation"><div class="bl-info-box">{box}</div></div>{body}</div></div></main><footer><p>§ 2</p></footer></body></html>"""


NOTICE = """<p class="bl-size-5">Innholdet på denne siden kan være utdatert</p><div class="bl-rich-text">
<p>Innholdet er ikke oppdatert i henhold til ny barnevernslov som trådte i kraft 1. januar 2023.</p>
<p><a href="https://www.bufdir.no/fagstotte/barnevern-oppvekst/ny-barnevernslov/">Les mer om ny barnevernslov</a></p></div>"""
GUIDE_PAGE = guide("Internkontroll for kommunens barnevernstjeneste - en veileder", "2022-03-02T09:02:56Z", NOTICE, """
<section><h2 id="heading-contentlink-8147">Formål</h2><article><h3 id="heading-contentlink-8149">Hva er formålet med veilederen?</h3>
<p>Plikten til å føre internkontroll med kommunens barnevernstjeneste følger av barnevernloven § 2-1 andre ledd. </p>
<h4>Barnevernloven § 2-1 andre ledd</h4><p>Kommunen skal ha internkontroll.</p>
<ul><li>Kravene<ul><li>kommuneloven § 25-1</li></ul></li></ul></article></section>""")
CIRCULAR_PAGE = guide("Barnevernsrundskrivet", "2023-03-30T09:48:00Z", '<p class="bl-size-5">Sist faglig oppdatert:</p><div><p>16. april 2026</p></div>', """
<h3 id="heading-contentlink-4252">42.5 Valg av fosterhjem</h3>
<p>Se barnevernsloven §§ <a href="https://lovdata.no/dokument/NL/lov/2021-06-18-97/KAPITTEL_1#%C2%A71-3">1-3</a> og
<a href="https://lovdata.no/dokument/NL/lov/2021-06-18-97/KAPITTEL_1#%C2%A71-8">1-8</a>.<br>Dette står i
<a href="https://lovdata.no/dokument/SF/forskrift/2023-10-13-1632">fosterhjemsforskriften</a> § 5, jf.
<a href="https://www.regjeringen.no/no/dokumenter/x/">Prop. 133 L</a>.</p>
<p>Forskrift om barns rettigheter i barnevernsinstitusjon av 20. desember 2022 (rettighetsforskriften) gjelder.</p>""")
LETTER_TITLE = "Barnevernstjenestens dekning av advokatutgifter i forbindelse med saker etter barneloven, barnevernsloven § 3-1"
LETTER_PAGE = f"""<html><body><main id="main">{crumbs("2023-11-20. 51377-2/2023. " + LETTER_TITLE)}<h1 data-epi-edit="Heading">{LETTER_TITLE}</h1>
<div data-epi-edit="MainIntro">Bufdirs tolkningsuttalelse</div><ul><li><strong>Til:</strong> Prøvemottaker, Prøveveien 1</li>
<li><strong>Vår ref:</strong> 2023/51377-2</li><li><strong>Dato:</strong> 21.11.2023</li></ul>
<h2>Det rettslige grunnlaget</h2><p>Kommer barnevernsloven § 12-5 andre punktum (tidligere barnevernloven § 6-3 a) til anvendelse?</p></main></body></html>"""


def test_a_guide_gives_its_own_title_kind_date_and_notice():
    page = documents.read_page(GUIDE_PAGE, GUIDE)
    assert page["document_title"] == "Internkontroll for kommunens barnevernstjeneste - en veileder" and page["kind"] == "veileder"
    assert (page["published"], page["date_label"], page["last_changed"]) == ("2022-03-02", "Publisert", None)
    assert page["issuer"] == "Bufdir" and page["id"] == "bufdir:veiledere-og-retningslinjer:veileder_internkontroll_for_kommunens_barnevernstjeneste"
    # word for word, and without the paragraph that is only a link
    assert page["publisher_notice"] == ("Innholdet på denne siden kan være utdatert\n"
                              "Innholdet er ikke oppdatert i henhold til ny barnevernslov som trådte i kraft 1. januar 2023.")


def test_a_box_about_something_else_is_no_notice():
    box = '<p>Er du på rett sted?</p><p>Under revisjon</p><p>Det er utarbeidet nye maler.</p>'
    assert documents.read_page(guide("CRPD", "2021-06-23T00:00:00Z", box, ""), GUIDE)["publisher_notice"] == "Under revisjon"


def test_the_paragraphs_with_a_section_sign_are_kept_once_under_their_heading():
    page = documents.read_page(GUIDE_PAGE, GUIDE)
    assert [(p["heading"], p["anchor"], p["text"], p["in_heading"]) for p in page["passages"]] == [
        ("Hva er formålet med veilederen?", "heading-contentlink-8149",
         "Plikten til å føre internkontroll med kommunens barnevernstjeneste følger av barnevernloven § 2-1 andre ledd.", False),
        # a heading with no id of its own is reached by the one above it
        ("Barnevernloven § 2-1 andre ledd", "heading-contentlink-8149", "Barnevernloven § 2-1 andre ledd", True),
        ("Barnevernloven § 2-1 andre ledd", "heading-contentlink-8149", "kommuneloven § 25-1", False),   # not again with the point around it
    ]
    assert page["signs_outside_passages"] == 0   # and the menu, the header and the footer are not the document


def test_the_date_of_the_last_change_is_read_as_a_date_and_is_no_notice():
    page = documents.read_page(CIRCULAR_PAGE, CIRCULAR)
    assert (page["published"], page["last_changed"], page["publisher_notice"], page["kind"]) == ("2023-03-30", "2026-04-16", None, "rundskriv")


def test_links_to_lovdata_and_the_short_names_a_document_explains_are_kept():
    page = documents.read_page(CIRCULAR_PAGE, CIRCULAR)
    [passage] = page["passages"]
    assert [link["text"] for link in passage["links"]] == ["1-3", "1-8", "fosterhjemsforskriften"]
    assert "1-8. Dette står i" in passage["text"]   # a line break is a space
    assert page["names"] == [
        {"name": "fosterhjemsforskriften", "href": "https://lovdata.no/dokument/SF/forskrift/2023-10-13-1632"},
        {"name": "rettighetsforskriften", "before": "Forskrift om barns rettigheter i barnevernsinstitusjon av 20. desember 2022"}]


def test_a_letter_gives_the_date_on_it_and_never_who_it_is_to():
    page = documents.read_page(LETTER_PAGE, LETTER)
    assert (page["kind"], page["published"], page["date_label"]) == ("tolkningsuttalelse", "2023-11-21", "Dato")
    assert page["document_title"] == LETTER_TITLE and [p["in_heading"] for p in page["passages"]] == [True, False]
    assert "Prøvemottaker" not in json.dumps(page, ensure_ascii=False) and "Prøveveien" not in json.dumps(page, ensure_ascii=False)


def test_a_letter_with_no_date_line_gives_the_date_of_its_entry_in_the_list():
    markup = LETTER_PAGE.replace("<li><strong>Dato:</strong> 21.11.2023</li>", "")
    page = documents.read_page(markup, OLD_LETTER)
    assert (page["published"], page["date_label"]) == ("2023-11-20", "Dato i listen")
    page = documents.read_page(markup.replace("2023-11-20. ", ""), OLD_LETTER)
    assert (page["published"], page["date_label"]) == (None, None)   # none is made up


@pytest.mark.parametrize("title, kind", [
    ("Adopsjon – Rundskriv: Saksbehandlingen ved søknad om innen- og utenlandsadopsjon", "rundskriv"),
    ("Akuttarbeid i kommunal barnevernstjeneste – kunnskapsbasert retningslinje", "retningslinje"),
    ("Råda for personar med funksjonsnedsetting - rettleiar", "veileder"),
    ("CRPD kort forklart", None),                         # the title does not say, so neither do we
])
def test_the_kind_is_a_word_of_the_title(title, kind):
    assert documents.kind_of(title, "veiledere-og-retningslinjer") == kind


def test_only_documents_on_the_lists_and_the_sitemap_may_be_asked_for():
    for address in (documents.SITEMAP, GUIDE, LETTER, documents.LAW_PAGES + "/tolkningsuttalelser-fra-bfd/24-65/"):
        assert documents.allowed(address) == address
    for address in ("https://www.bufdir.no/fosterhjem/kontorer/oslo/", "https://www.bufdir.no/fagstotte/produkter/", GUIDE + "../../x/",
                    "https://lovdata.no/lov/2021-06-18-97", "https://www.bufdir.no.example.org/fagstotte/produkter/x/"):
        with pytest.raises(documents.NotAllowed):
            documents.allowed(address)


def test_the_sitemap_gives_each_document_once():
    xml = "".join(f"<url><loc>{u}</loc></url>" for u in (GUIDE, GUIDE.rstrip("/"), LETTER, "https://www.bufdir.no/barnevern/", "https://www.bufdir.no/fagstotte/produkter/"))
    assert documents.pages_in_sitemap(xml) == [LETTER, GUIDE]


def test_a_run_writes_records_and_a_manifest_and_asks_for_nothing_twice(tmp_path, monkeypatch):
    monkeypatch.setattr("bufdir.__main__.FEWEST_PAGES", 1)
    site = {documents.SITEMAP: (200, "".join(f"<loc>{u}</loc>" for u in (GUIDE, LETTER, OLD_LETTER))), GUIDE: (200, GUIDE_PAGE), LETTER: (200, LETTER_PAGE),
            OLD_LETTER: (404, "")}
    waits: list[float] = []
    manifest = run_documents(tmp_path / "out", tmp_path / "cache", fetcher=Fetcher(tmp_path / "cache", http=site.get, sleep=waits.append), retrieved_at="2026-12-22T05:00:00Z")
    assert manifest["ok"] and manifest["records"] == 2 and manifest["pages_gone"] == [OLD_LETTER] and waits == [3.0, 3.0, 3.0]
    assert manifest["licence"] is None and manifest["by_kind"] == {"tolkningsuttalelse": 1, "veileder": 1} and len(manifest["with_a_notice"]) == 1
    lines = [json.loads(line) for line in (tmp_path / "out" / RECORDS_FILE).read_text("utf-8").splitlines()]
    assert [r["provenance"]["page_url"] for r in lines] == [LETTER, GUIDE] and json.loads((tmp_path / "out" / MANIFEST_FILE).read_text("utf-8")) == manifest
    again = Fetcher(tmp_path / "cache", http=site.get, sleep=waits.append)
    run_documents(tmp_path / "out", tmp_path / "cache", fetcher=again)
    assert again.requested == [documents.SITEMAP, OLD_LETTER] and again.from_cache == 2


def test_a_refusal_stops_the_run_and_an_unknown_layout_fails_it(tmp_path, monkeypatch, capsys):
    with pytest.raises(SourceError, match="403"):
        run_documents(tmp_path / "out", tmp_path / "a", fetcher=Fetcher(tmp_path / "a", http=lambda a: (403, ""), sleep=lambda s: None))
    site = {documents.SITEMAP: (200, f"<loc>{GUIDE}</loc>"), GUIDE: (200, "<html><body><main><p>Noe annet</p></main></body></html>")}
    manifest = run_documents(tmp_path / "out", tmp_path / "b", fetcher=Fetcher(tmp_path / "b", http=site.get, sleep=lambda s: None))
    assert not manifest["ok"] and manifest["pages_in_a_layout_not_known"] == [GUIDE] and "too_few_pages_in_the_sitemap" in manifest["failures"]
    monkeypatch.setattr("bufdir.__main__.http_page", lambda a: (500, ""))
    monkeypatch.setattr("bufdir.__main__.Fetcher.__init__.__defaults__", (3.0, lambda a: (500, ""), lambda s: None))
    assert main(["documents", "--out", str(tmp_path / "c"), "--cache", str(tmp_path / "c")]) == 2 and "500" in capsys.readouterr().err
