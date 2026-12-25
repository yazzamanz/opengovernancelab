"""Helsedirektoratet's lovkommentarer: the comment to each section, tied by the page's own markup (issue #152). No network."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from helsedirektoratet import __main__ as entry
from helsedirektoratet import commentaries
from helsedirektoratet.__main__ import MANIFEST_FILE, RECORDS_FILE, Fetcher, SourceError, run_commentaries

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


COVER = commentaries.NOT_IN_THE_SITEMAP[0]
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


@pytest.fixture(autouse=True)
def _one_first_page(monkeypatch):
    """The runs below ask for one first page that is not in the sitemap; what is in the real list is tested on its own."""
    monkeypatch.setattr(commentaries, "NOT_IN_THE_SITEMAP", (COVER,))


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


NAMED = f"{SITE_PATH}/{commentaries.NAMED[0]}"


def letter(heading: str, text: str) -> str:
    """A block for one letter of a section, which has the comment alone and no link to the section."""
    return f"""<div class="b-collapsible b-collapsible--background" data-parent-id="y"><button><span class="b-collapsible__heading h2">{heading}</span></button>
      <div class="b-collapsible__content"><div class="t-body-text"><p>{text}</p><h3>Eksempler</h3><p>Et eksempel.</p></div><button>Lukk</button><p>Siste faglige endring:</p><p>8. juni 2026</p></div></div>"""


def test_a_comment_to_a_letter_goes_under_the_section_above_it_and_never_under_another():
    markup = ("<html><body><h1>3. Omtale</h1>" + block("paragraf-4", "SF/forskrift/2011-12-16-1255/§4", "§ 4 Barn", "Om barn.") + block("paragraf-5", "SF/forskrift/2011-12-16-1255/§5", "§ 5 Hjelp", "Om hjelp.")
              + letter("§ 5 bokstav a – det som ikke kan vente", "Om a.") + letter("§ 5 bokstav b – fødsel", "Om b.") + letter("§ 4 bokstav a – feil sted", "Hører ikke hjemme her.") + "</body></html>")
    page = commentaries.read_page(markup, NAMED + "/omtale")
    four, five = page["records"]
    assert four["comment"] == "Om barn.\nAndre avsnitt." and four["last_changed"] == "2024-05-31"
    assert five["comment"] == ("Om hjelp.\nAndre avsnitt.\n\n§ 5 bokstav a – det som ikke kan vente\n\nOm a.\nEksempler\nEt eksempel."
                               "\n\n§ 5 bokstav b – fødsel\n\nOm b.\nEksempler\nEt eksempel.")
    assert five["last_changed"] == "2026-06-08" and five["section_id"] == "section:2011-12-16-1255:paragraf-5"
    assert page["unread"] == ["§ 4 bokstav a – feil sted"]


def test_only_commentary_pages_and_the_sitemap_may_be_asked_for():
    commentaries.allowed(commentaries.SITEMAP)
    commentaries.allowed(PAGE)
    commentaries.allowed(NAMED)
    commentaries.allowed(NAMED + "/omtale")
    for address in ("https://www.helsedirektoratet.no/retningslinjer/x", "https://lovdata.no/lov/2001-01-01-1", f"{SITE_PATH}/folketrygdloven-kap-5/x", PAGE + "/../../search"):
        with pytest.raises(commentaries.NotAllowed):
            commentaries.allowed(address)


def test_the_sitemap_gives_the_commentary_pages_once_each():
    xml = "".join(f"<url><loc>{u}</loc></url>" for u in (PAGE, PAGE + "/", "https://www.helsedirektoratet.no/rundskriv/proveloven-med-kommentarer",
                                                       "https://www.helsedirektoratet.no/veiledere/x/y"))
    assert commentaries.pages_in_sitemap(xml) == [PAGE]


def test_a_run_writes_records_and_a_manifest_and_counts_a_page_that_is_gone(tmp_path, monkeypatch):
    monkeypatch.setattr("helsedirektoratet.__main__.FEWEST_PAGES", 1)
    gone = PAGE.replace("rett-til-proving", "borte")
    site = {commentaries.SITEMAP: (200, f"<loc>{PAGE}</loc><loc>{gone}</loc>"), PAGE: (200, MARKUP), gone: (404, ""), COVER: (404, "")}
    waits = []
    fetcher = Fetcher(tmp_path / "cache", http=lambda a: site[a], sleep=waits.append)
    manifest = run_commentaries(tmp_path / "out", tmp_path / "cache", fetcher=fetcher, retrieved_at="2026-12-21T12:00:00Z")
    assert manifest["ok"] and manifest["records"] == 3 and manifest["with_a_comment"] == 2 and manifest["pages_gone"] == [gone]
    assert waits == [3.0, 3.0, 3.0]                                     # a pause before every request but the first
    assert manifest["licence"].startswith("NLOD") and manifest["attribution"] == "Kilde: Helsedirektoratet"
    lines = [json.loads(line) for line in (tmp_path / "out" / RECORDS_FILE).read_text("utf-8").splitlines()]
    assert lines[0]["provenance"]["page_url"] == PAGE and json.loads((tmp_path / "out" / MANIFEST_FILE).read_text("utf-8"))["records"] == 3
    # a second run takes the pages from the cache and asks only for the sitemap again
    again = Fetcher(tmp_path / "cache", http=lambda a: site[a], sleep=waits.append)
    run_commentaries(tmp_path / "out", tmp_path / "cache", fetcher=again, retrieved_at="2026-12-21T12:00:00Z")
    assert again.requested == [commentaries.SITEMAP, COVER, gone] and manifest["first_pages_without_chapters"] == [COVER]


def test_the_rundskriv_the_sitemap_leaves_out_is_read_from_its_own_first_page(tmp_path, monkeypatch):
    monkeypatch.setattr("helsedirektoratet.__main__.FEWEST_PAGES", 1)
    chapter = COVER + "/kommunenes-ansvar"
    first = f'<a href="{chapter}">3.</a><a href="{chapter}#paragraf-1">§</a><a href="/rundskriv/helse-og-omsorgstjenesteloven-med-kommentarer/formal">1.</a><a href="{PAGE}">En annen</a><a href="{COVER}">Her</a>'
    assert commentaries.chapters_of(COVER, first) == [chapter, COVER + "/formal"]
    markup = MARKUP.replace("2001-01-01-1", "2011-06-24-30")
    site = {commentaries.SITEMAP: (200, f"<loc>{PAGE}</loc>"), COVER: (200, first), PAGE: (200, MARKUP), chapter: (200, markup), COVER + "/formal": (404, "")}
    fetcher = Fetcher(tmp_path / "cache", http=lambda a: site[a], sleep=lambda s: None)
    manifest = run_commentaries(tmp_path / "out", tmp_path / "cache", fetcher=fetcher, retrieved_at="2026-12-22T12:00:00Z")
    assert manifest["ok"] and manifest["by_rundskriv"] == {"proveloven-med-kommentarer": 3, "helse-og-omsorgstjenesteloven-med-kommentarer": 3}
    assert (manifest["pages_listed"], manifest["pages_in_the_sitemap"], manifest["first_pages_without_chapters"]) == (3, 1, [])


def test_a_refusal_from_the_site_stops_the_run(tmp_path):
    fetcher = Fetcher(tmp_path / "cache", http=lambda a: (403, ""), sleep=lambda s: None)
    with pytest.raises(Exception, match="403"):
        run_commentaries(tmp_path / "out", tmp_path / "cache", fetcher=fetcher)


def test_a_page_with_no_breadcrumb_to_the_rundskriv_gives_no_title_and_none_is_made_from_the_address():
    page = commentaries.read_page(MARKUP.replace(BREADCRUMB, f'<a href="{SITE_PATH}/proveloven-med-kommentarer">Meny</a>'), PAGE)
    assert page["title"] is None and {r["rundskriv_title"] for r in page["records"]} == {None}
    assert page["records"][0]["chapter_heading"] == "2. Rett til prøving"


# --- when the source cannot be read (issue #432) -----------------------------------------------------------------------------

def _run(tmp_path, monkeypatch, http, name="out", *more):
    monkeypatch.setattr(entry, "FEWEST_PAGES", 1)
    monkeypatch.setattr(entry, "Fetcher", lambda cache: Fetcher(cache, http=http, sleep=lambda seconds: None))
    out = tmp_path / name
    code = entry.main(["commentaries", "--out", str(out), "--cache", str(tmp_path / f"cache-{name}"), *more])
    return code, out


def _site(address):
    return 200, f"<loc>{PAGE}</loc>" if address == commentaries.SITEMAP else MARKUP


def _dead(address):
    raise SourceError(f"{address} gave no answer in 3 tries")


def _days_ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_the_comments_of_the_last_good_run_stand_in_for_a_source_that_cannot_be_read(tmp_path, monkeypatch, capsys):
    kept = ("--last-good", str(tmp_path / "kept"))
    code, first = _run(tmp_path, monkeypatch, _site, "first", *kept, "--retrieved-at", _days_ago(3))
    assert code == 0 and "[comments]" not in capsys.readouterr().out
    code, second = _run(tmp_path, monkeypatch, _dead, "second", *kept)
    said = capsys.readouterr().out
    assert code == 0 and f"as they were read on {_days_ago(3)[:10]} are used" in said and "gave no answer" in said
    assert {f.name: f.read_bytes() for f in first.iterdir()} == {f.name: f.read_bytes() for f in second.iterdir()}   # with the time they were read


@pytest.mark.parametrize("spoil", ["none kept", "too old", "from tomorrow", "damaged", "not good"])
def test_comments_that_are_old_damaged_or_missing_never_stand_in(tmp_path, monkeypatch, capsys, spoil):
    kept = tmp_path / "kept"
    if spoil != "none kept":
        _run(tmp_path, monkeypatch, _site, "first", "--last-good", str(kept), "--retrieved-at", _days_ago({"too old": 15, "from tomorrow": -2}.get(spoil, 1)))
    if spoil == "damaged":
        with (kept / "helsedirektoratet_commentaries.jsonl").open("a") as handle:
            handle.write("{}\n")
    if spoil == "not good":
        path = kept / "helsedirektoratet_commentaries.manifest.json"
        path.write_text(path.read_text("utf-8").replace('"ok": true', '"ok": false'), "utf-8")
    code, out = _run(tmp_path, monkeypatch, _dead, "second", "--last-good", str(kept))
    assert code == 2 and not out.exists() and "gave no answer" in capsys.readouterr().err


def test_without_a_folder_for_them_a_dead_source_stops_the_run(tmp_path, monkeypatch):
    assert _run(tmp_path, monkeypatch, _dead)[0] == 2


def test_a_run_that_fails_its_checks_is_not_kept(tmp_path, monkeypatch):
    code, _ = _run(tmp_path, monkeypatch, lambda a: (200, f"<loc>{PAGE}</loc>") if a == commentaries.SITEMAP else (404, ""), "first", "--last-good", str(tmp_path / "kept"))
    assert code == 1 and not (tmp_path / "kept").exists()


# --- pages from the cache (issue #524) ---------------------------------------------------------------------------------------

def _read(tmp_path, day, monkeypatch):
    monkeypatch.setattr("helsedirektoratet.__main__.FEWEST_PAGES", 1)
    now = datetime(2026, 12, day, 12, tzinfo=timezone.utc)
    fetcher = Fetcher(tmp_path / "cache", http=_site, sleep=lambda s: None, clock=lambda: now)
    manifest = run_commentaries(tmp_path / f"out-{day}", tmp_path / "cache", fetcher=fetcher, retrieved_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    records = [json.loads(line) for line in (tmp_path / f"out-{day}" / RECORDS_FILE).read_text("utf-8").splitlines()]
    return {r["provenance"]["retrieved_at"][:10] for r in records}, manifest["retrieved_at"][:10], fetcher.requested


def test_a_page_from_the_cache_keeps_the_day_it_was_read_and_is_read_again_after_a_week(tmp_path, monkeypatch):
    assert _read(tmp_path, 1, monkeypatch) == ({"2026-12-01"}, "2026-12-01", [commentaries.SITEMAP, COVER, PAGE])
    assert _read(tmp_path, 7, monkeypatch) == ({"2026-12-01"}, "2026-12-01", [commentaries.SITEMAP, COVER])     # not said to be read on the 7th
    assert _read(tmp_path, 8, monkeypatch) == ({"2026-12-08"}, "2026-12-08", [commentaries.SITEMAP, COVER, PAGE])


@pytest.mark.parametrize("stamp", [None, "", "yesterday", "2027-01-01T00:00:00Z"])
def test_a_page_in_the_cache_with_no_day_that_can_be_believed_is_read_again(tmp_path, monkeypatch, stamp):
    _read(tmp_path, 1, monkeypatch)
    (path,) = (tmp_path / "cache").glob("*.read")
    path.unlink() if stamp is None else path.write_text(stamp, "utf-8")
    assert _read(tmp_path, 2, monkeypatch) == ({"2026-12-02"}, "2026-12-02", [commentaries.SITEMAP, COVER, PAGE])


def test_a_comment_goes_on_under_a_heading_of_its_own():
    said = "Paragrafen gjelder alle.</p><h3>Første ledd</h3><p>Kommunen skal prøve.</p><h3>Andre ledd</h3><p>Kommunen kan la være."
    first = "</p><h3>Rett til prøving</h3><p>Alle har rett til det."
    page = MARKUP.replace("Kommunen skal prøve.", said, 1).replace("Forskriften sier mer.", first, 1)
    law, _, regulation = commentaries.read_page(page, PAGE)["records"][:3]
    lines = [line for line in law["comment"].splitlines() if line]
    assert lines == ["Paragrafen gjelder alle.", "Første ledd", "Kommunen skal prøve.", "Andre ledd", "Kommunen kan la være.", "Andre avsnitt."] and law["last_changed"] == "2024-05-31"
    assert regulation["comment"].startswith("Rett til prøving") and "Alle har rett til det." in regulation["comment"] and "Lovtekst" not in regulation["comment"]
