"""The connector ``udir``: Udir's two lists, the documents on them, and what a page says of itself. No network.

The pages in ``fixtures/udir`` are cut from udir.no on 22 Dec 2026: fewer list items and chapters, the rest as it stood.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from udir import guidance
from udir.__main__ import MANIFEST_FILE, RECORDS_FILE, Fetcher, SourceError, http_page, run_guidance

PAGES = Path(__file__).resolve().parent / "fixtures" / "udir"
SCHOOL = "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/"
SKYSS = SCHOOL + "rundskriv-skyss/"
CHAPTER = SKYSS + "korte-trekk/"
SITE = {guidance.LISTS[0]: "list-barnehage.html", guidance.LISTS[1]: "list-skole.html", SKYSS: "skyss-front.html", CHAPTER: "skyss-korte-trekk.html"}


def page(name: str) -> str:
    return (PAGES / name).read_text("utf-8")


def test_a_list_gives_its_documents_and_not_what_stands_under_the_next_heading():
    here, elsewhere = guidance.documents_in_list(page("list-skole.html"), guidance.LISTS[1])
    assert here[SKYSS] == "Rundskriv om skyss" and SCHOOL + "artikler-tema/" not in here and elsewhere == {}
    here, elsewhere = guidance.documents_in_list(page("list-barnehage.html"), guidance.LISTS[0])
    assert any(a.startswith("https://www.udir.no/regelverkstolkninger/") for a in here)
    assert [a.split("/")[2] for a in elsewhere] == ["www.helsedirektoratet.no"]   # named, and not read


def test_a_list_without_its_heading_is_not_read_as_an_empty_one():
    with pytest.raises(guidance.NotRead):
        guidance.documents_in_list("<main><h2>Noe annet</h2></main>", guidance.LISTS[0])


def test_the_chapters_are_the_pages_under_the_documents_own_address():
    chapters = guidance.chapters_of(page("skyss-front.html"), SKYSS)
    assert CHAPTER in chapters and SKYSS not in chapters and len(chapters) == len(set(chapters)) and all(c.startswith(SKYSS) for c in chapters)


def test_a_page_says_its_kind_dates_and_status_in_udirs_own_words():
    read = guidance.read_page(page("skyss-korte-trekk.html"), CHAPTER)
    assert (read["kind"], read["publisher_status"], read["historic"], read["language"]) == ("Rundskriv", "Gyldig innhold", False, "nb")
    assert read["published"].startswith("2026-03-") and read["last_changed"].startswith("2026-")


def test_the_passages_are_the_pages_text_with_the_heading_each_stands_under():
    read = guidance.read_page(page("skyss-korte-trekk.html"), CHAPTER)
    [cited] = [p for p in read["passages"] if "opplæringsloven § 22-1" in p["text"]]
    assert (cited["heading"], cited["anchor"]) == ("Andre grupper", "andre-grupper")
    texts = [p["text"] for p in read["passages"]]
    assert not any(menu in text for text in texts for menu in ("Vis alle kapitler", "Til første side", "Til toppen", "Forside"))
    assert len(texts) == len(set(texts))   # a list item inside a list is read once


@pytest.mark.parametrize("address", [
    "https://www.udir.no/api/PdfApi/PrintPageAsPdfDocument/158058", "https://www.udir.no/regelverk-og-tilsyn/../api/x/", "https://www.udir.no/regelverk-og-tilsyn/%2e%2e/api/x/",
    "https://www.udir.no/regelverk-og-tilsyn/x/?a=1", "http://www.udir.no/regelverk-og-tilsyn/x/", "https://lovdata.no/lov/2005-06-17-64/", "https://www.udir.no.example.org/regelverk-og-tilsyn/x/"])
def test_no_other_address_is_asked_for(address: str, tmp_path: Path):
    asked = []
    with pytest.raises(guidance.NotAllowed):
        Fetcher(tmp_path, http=lambda a: asked.append(a)).get(address)
    assert asked == []


def fetcher(tmp_path: Path, answers=None) -> Fetcher:
    def http(address: str) -> tuple[int, str, str]:
        return (answers or {}).get(address) or ((200, address, page(SITE[address])) if address in SITE else (404, address, ""))
    slept: list[float] = []
    made = Fetcher(tmp_path / "cache", http=http, sleep=slept.append)
    made.slept = slept
    return made


def test_a_run_writes_one_record_a_page_and_names_what_is_gone(tmp_path: Path):
    first = fetcher(tmp_path)
    manifest = run_guidance(tmp_path / "out", tmp_path / "cache", first, "2026-12-22T00:00:00Z")
    records = [json.loads(line) for line in (tmp_path / "out" / RECORDS_FILE).read_text("utf-8").splitlines()]
    assert [r["page_url"] for r in records] == [SKYSS, CHAPTER] and {r["document_title"] for r in records} == {"Rundskriv om skyss"}
    assert records[1]["id"] == "udir:regelverk-og-tilsyn/skole-og-opplaring/rundskriv-skyss/korte-trekk"
    assert SKYSS + "skolemiljo/" in manifest["pages_gone"] and manifest["listed_on_other_sites"] and manifest["documents_by_kind"] == {"Rundskriv": 1}
    assert len(first.slept) == len(first.requested) - 1 and set(first.slept) == {3.0}
    assert manifest["ok"] is False and "too_few_documents_in_the_lists" in manifest["failures"]   # the cut lists are short, and the run says so
    assert json.loads((tmp_path / "out" / MANIFEST_FILE).read_text("utf-8")) == manifest
    again = fetcher(tmp_path)
    run_guidance(tmp_path / "out", tmp_path / "cache", again, "2026-12-22T00:00:00Z")
    assert SKYSS not in again.requested and again.from_cache == 2


def test_a_chapter_linked_only_from_another_chapter_is_read_too(tmp_path: Path):
    """As in the rundskriv on skolemiljø, where 6.3.2 is linked from 6.3 and not from the front page."""
    below = CHAPTER + "under/"
    linking = page("skyss-korte-trekk.html").replace("</main>", f'<p><a href="{below}">Neste</a></p></main>')
    run = fetcher(tmp_path, {CHAPTER: (200, CHAPTER, linking), below: (200, below, page("skyss-korte-trekk.html"))})
    run_guidance(tmp_path / "out", tmp_path / "cache", run)
    assert below in [json.loads(line)["page_url"] for line in (tmp_path / "out" / RECORDS_FILE).read_text("utf-8").splitlines()]


def test_a_page_that_has_moved_is_named_and_not_read_as_the_old_one(tmp_path: Path):
    moved = "https://www.udir.no/regelverk-og-tilsyn/annet/"
    manifest = run_guidance(tmp_path / "out", tmp_path / "cache", fetcher(tmp_path, {CHAPTER: (301, moved, "")}))
    assert manifest["pages_moved"] == {CHAPTER: moved} and CHAPTER not in manifest["pages_gone"]


def test_a_refusal_stops_the_run_and_nothing_is_written(tmp_path: Path):
    with pytest.raises(SourceError):
        run_guidance(tmp_path / "out", tmp_path / "cache", fetcher(tmp_path, {CHAPTER: (403, CHAPTER, "")}))
    assert not (tmp_path / "out").exists()


def test_a_redirect_is_written_down_and_never_followed():
    """The other site would be asked if it were followed: here it is a second server that counts what it is asked."""
    asked: list[str] = []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            self.send_response(302 if self.path == "/from/" else 200)
            if self.path == "/from/":
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/elsewhere/")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        site = f"http://127.0.0.1:{server.server_port}"
        assert http_page(site + "/from/") == (302, site + "/elsewhere/", "") and asked == ["/from/"]
    finally:
        server.shutdown()
        server.server_close()


def test_a_page_is_asked_for_again_when_the_site_fails_and_not_when_it_refuses(tmp_path: Path):
    def made(name: str, *answers) -> Fetcher:
        left = list(answers)

        def http(address: str):
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        return Fetcher(tmp_path / name, http=http, sleep=lambda seconds: None)

    ok, busy, refused = (200, SKYSS, "x"), (503, SKYSS, ""), (403, SKYSS, "")
    assert made("a", busy, SourceError("no answer"), ok).get(SKYSS) == "x"
    for name, answers in (("b", (busy, busy, busy)), ("c", (SourceError("no answer"),) * 3), ("d", (refused, ok))):
        with pytest.raises(SourceError):
            made(name, *answers).get(SKYSS)


# --- only what changed is asked for (issue #432) ------------------------------------------------------------------------------


def sitemap(**changed: str) -> tuple[int, str, str]:
    pages = {SKYSS: "2026-12-01T10:00:00+01:00", CHAPTER: "2026-12-02T10:00:00+01:00", **{k.replace("_", "/"): v for k, v in changed.items()}}
    return 200, guidance.SITEMAP, "<urlset>" + "".join(f"<url><loc>{a}</loc><lastmod>{t}</lastmod></url>" for a, t in pages.items() if t) + "</urlset>"


def known_from(folder: Path, manifest: dict) -> dict:
    records = {r["page_url"]: r for r in map(json.loads, (folder / RECORDS_FILE).read_text("utf-8").splitlines())}
    return {address: {**facts, "record": records[address]} for address, facts in manifest["page_facts"].items()}


def two_runs(tmp_path: Path, second_sitemap: tuple[int, str, str], answers: dict | None = None) -> tuple[Fetcher, dict, dict, list[str], list[str]]:
    first = run_guidance(tmp_path / "one", tmp_path / "c1", fetcher(tmp_path / "1", {guidance.SITEMAP: sitemap()}), "2026-12-20T00:00:00Z", known={})
    again = fetcher(tmp_path / "2", {**(answers or {}), guidance.SITEMAP: second_sitemap})
    second = run_guidance(tmp_path / "two", tmp_path / "c2", again, "2026-12-27T00:00:00Z", known=known_from(tmp_path / "one", first))
    lines = [(tmp_path / name / RECORDS_FILE).read_text("utf-8").splitlines() for name in ("one", "two")]
    return again, first, second, *lines


def test_a_page_with_the_same_time_in_the_sitemap_is_not_asked_for_and_its_record_stands(tmp_path: Path):
    again, _, manifest, before, now = two_runs(tmp_path, sitemap())
    assert SKYSS not in again.requested and CHAPTER not in again.requested and guidance.SITEMAP in again.requested
    assert now == before and manifest["pages_unchanged"] == [SKYSS, CHAPTER]
    assert set(guidance.LISTS) <= set(again.requested)  # the lists are asked for anew each run


def test_a_page_with_another_time_is_read_again_and_the_others_are_not(tmp_path: Path):
    changed = page("skyss-korte-trekk.html").replace("</main>", "<p>Ny setning.</p></main>")
    again, _, manifest, before, now = two_runs(tmp_path, sitemap(**{CHAPTER: "2026-12-24T10:00:00+01:00"}), {CHAPTER: (200, CHAPTER, changed)})
    assert CHAPTER in again.requested and SKYSS not in again.requested
    assert now[0] == before[0] and "Ny setning." in now[1] and "Ny setning." not in before[1]
    assert manifest["page_facts"][CHAPTER]["listed_change"] == "2026-12-24T10:00:00+01:00"


@pytest.mark.parametrize("second", [
    sitemap(**{SKYSS + "nytt-kapittel/": "2026-12-23T10:00:00+01:00"}),  # a new page under the document
    sitemap(**{CHAPTER: ""}),                                            # a page without a time any more
    (404, guidance.SITEMAP, ""),                                         # no sitemap
])
def test_when_the_sitemap_does_not_say_enough_the_document_is_read_whole(tmp_path: Path, second):
    again, _, manifest, _, _ = two_runs(tmp_path, second)
    assert {SKYSS, CHAPTER} <= set(again.requested) and manifest["pages_unchanged"] == []


def test_without_a_run_before_the_sitemap_is_not_asked_for(tmp_path: Path):
    run = fetcher(tmp_path)
    manifest = run_guidance(tmp_path / "out", tmp_path / "cache", run)
    assert guidance.SITEMAP not in run.requested and manifest["pages_unchanged"] == []
