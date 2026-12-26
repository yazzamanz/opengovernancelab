"""The link checker (issue #424): what it asks, what it never asks, and what it says of an answer. No outside network."""

from __future__ import annotations

import gzip
import http.cookiejar
import importlib.util
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

from ogl_publish import outsidelinks

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("link_status", ROOT / "scripts" / "link_status.py")
link_status = importlib.util.module_from_spec(_spec)
sys.modules["link_status"] = link_status  # dataclasses look the module up by name
_spec.loader.exec_module(link_status)
Reply, Link = link_status.Reply, link_status.Link

HTML = {"content-type": "text/html; charset=utf-8"}


def page(words: str, status: int = 200) -> Reply:
    return Reply(status, HTML, f"<html><head><title>{words}</title></head><body><p>{words}</p></body></html>".encode())


def to(address: str) -> Reply:
    return Reply(302, {"location": address})


class Web:
    """A stand-in for the web: address -> the answer. Everything asked is written down; robots.txt is 404 where none is given."""

    def __init__(self, answers: dict):
        self.answers, self.asked, self.accepts = answers, [], []

    def __call__(self, method, url, cookies, accept=link_status.ACCEPT) -> Reply:
        self.asked.append((method, url))
        self.accepts.append(accept)
        answer = self.answers.get(url)
        if callable(answer):
            answer = answer(method)
        if answer is None:
            if url.endswith("/robots.txt"):
                return Reply(404, {})
            raise link_status.NoAnswer("no such host")
        return answer


def ask(url: str, answers: dict, forms: list | None = None) -> tuple[dict, Web]:
    web = Web(answers)
    return link_status.check(Link(url, forms=forms or []), link_status.Asker(web, pause=0)), web


A = "https://etat.example.no/skjema"


@pytest.mark.parametrize("answer, verdict, status", [
    (page("Skjema"), "ok", 200), (page("Borte", 404), "dead", 404), (page("Borte", 410), "dead", 410), (page("Feil", 400), "unclear", 400),
    (page("Nei", 406), "unclear", 406), (page("For sent", 408), "unclear", 408), (page("Sperret", 451), "unclear", 451),
    (page("Nei", 401), "refused", 401), (page("Nei", 403), "refused", 403), (page("For mange", 429), "refused", 429), (page("Feil", 503), "error", 503),
    (page("Beklager, siden finnes ikke"), "unclear", 200), (page("Side ikke funnet - Etaten"), "unclear", 200), (page("Denne siden fant vi ikke"), "unclear", 200)])
def test_only_404_and_410_are_dead_and_every_other_answer_has_its_own_word(answer, verdict, status):
    record, _ = ask(A, {A: answer})
    assert (record["verdict"], record["http_status"]) == (verdict, status)


def test_a_page_that_only_has_the_words_of_an_error_page_in_a_script_is_not_dead():
    record, _ = ask(A, {A: Reply(200, HTML, b"<title>Skjema</title><script>const t = 'Page not found'</script><p>Velkommen</p>")})
    assert record["verdict"] == "ok" and record["page_title"] == "Skjema"


def test_no_answer_is_an_error_with_its_reason_and_no_status():
    record, web = ask(A, {})
    assert record["verdict"] == "error" and record["http_status"] is None and "no such host" in record["why"]
    assert [m for m, u in web.asked if u == A] == ["HEAD", "GET"]


def test_a_redirect_is_followed_and_recorded():
    end = "https://ny.example.no/skjema/12"
    record, web = ask(A, {A: to("/skjema/"), A + "/": to(end + "?visit=8f3a"), end + "?visit=8f3a": page("Skjemaet")})
    assert record["verdict"] == "ok" and record["page_title"] == "Skjemaet"
    assert record["final_url"] == end                                         # the key the site made for this visit is not kept
    assert ("GET", "https://ny.example.no/robots.txt") in web.asked           # a new site's rules are asked for before its page
    assert ask(A, {A: page("Her")})[0]["final_url"] is None


def test_a_link_that_ends_at_the_front_page_is_not_ok():
    record, _ = ask(A, {A: to("https://etat.example.no/"), "https://etat.example.no/": page("Forsiden")})
    assert record["verdict"] == "moved_home" and record["final_url"] == "https://etat.example.no/"
    front = "https://etat.example.no"
    assert ask(front, {front: to(front + "/"), front + "/": page("Forsiden")})[0]["verdict"] == "ok"   # it pointed there itself


def test_a_link_that_ends_at_the_sites_page_for_what_it_cannot_show_is_not_called_dead():
    """Jernbanetilsynet's page of that name says «ikke tilgjengelig for øyeblikket», not that the form does not exist."""
    end = "https://etat.example.no:443/ugyldigskjema.aspx"
    record, _ = ask(A, {A: to(end), end: page("Etaten")})
    assert (record["verdict"], record["http_status"], record["final_url"]) == ("unclear", 200, "https://etat.example.no/ugyldigskjema.aspx")


def test_redirects_in_a_ring_end():
    record, web = ask(A, {A: to(A)})
    assert record["verdict"] == "error" and "redirects" in record["why"] and len(web.asked) < 15


@pytest.mark.parametrize("url", ["https://lovdata.no/eli/lov/2001/01/01/1", "http://lovdata.no/dokument/NL/lov/2001-01-01-1", "https://www.lovdata.no/x",
                                 "https://api.lovdata.no/v1/publicData/list", "https://LOVDATA.no./eli/lov/2001/01/01/1"])
def test_lovdata_is_never_asked(url):
    record, web = ask(url, {})
    assert web.asked == [] and record["verdict"] == "skipped" and "lovdata.no" in record["why"]


def test_lovdata_is_not_asked_when_another_address_leads_there():
    record, web = ask(A, {A: to("https://lovdata.no/dokument/NL/lov/2001-01-01-1")})
    assert record["verdict"] == "skipped" and record["final_url"].startswith("https://lovdata.no/")
    assert not any("lovdata.no" in url for _, url in web.asked)


def test_a_name_that_only_looks_like_lovdata_is_another_site():
    assert link_status.why_never("https://lovdata.no.example.org/x") is None and link_status.why_never("https://minlovdata.no/x") is None


@pytest.mark.parametrize("url", ["https://www.regjeringen.no/no/dokumenter/en-horing/id3048094/", "https://regjeringen.no/no/dep/"])
def test_regjeringen_is_never_asked_nor_followed_to(url):
    record, web = ask(url, {})
    assert record["verdict"] == "skipped" and web.asked == []
    record, web = ask(A, {A: to(url)})
    assert record["verdict"] == "skipped" and not any("regjeringen.no" in u for _, u in web.asked)


def test_an_address_without_https_is_asked_with_it_and_recorded_as_the_source_gives_it():
    record, web = ask("www.example.no/Skjema", {"https://www.example.no/Skjema": page("Skjema")})
    assert (record["url"], record["verdict"], record["final_url"]) == ("www.example.no/Skjema", "ok", None) and ("GET", "https://www.example.no/Skjema") in web.asked
    assert ask("www.lovdata.no", {})[1].asked == [] and ask("se brevet", {})[0]["why"] == "not a web address"


@pytest.mark.parametrize("url", ["http://127.0.0.1/x", "http://169.254.169.254/latest", "http://localhost/x", "http://intranett/x", "ftp://etat.example.no/x",
                                 "http://[::1", "https://etat.example.no:port/x"])
def test_what_is_not_on_the_open_web_is_not_asked(url):
    record, web = ask(url, {}) if not url.startswith("http://[") else ({"verdict": "skipped" if link_status.why_never(url) else "ok"}, Web({}))
    assert record["verdict"] == "skipped" and web.asked == []


# --- how it asks --------------------------------------------------------------------------------------------------------


def test_head_first_then_get_for_a_page_or_when_head_is_refused():
    pdf = "https://etat.example.no/skjema.pdf"
    record, web = ask(pdf, {pdf: Reply(200, {"content-type": "application/pdf"})})
    assert record["verdict"] == "ok" and [m for m, u in web.asked if u == pdf] == ["HEAD"]          # the file is not fetched
    record, web = ask(pdf, {pdf: lambda method: Reply(405 if method == "HEAD" else 200, {"content-type": "application/pdf"})})
    assert record["verdict"] == "ok" and [m for m, u in web.asked if u == pdf] == ["HEAD", "GET"]
    record, web = ask(A, {A: lambda method: page("", 404) if method == "HEAD" else page("Skjema")})
    assert record["verdict"] == "ok"                                                               # a 404 to HEAD alone is not dead


@pytest.mark.parametrize("status", [401, 403, 429])
def test_a_site_that_says_no_is_not_asked_again_for_the_address(status):
    record, web = ask(A, {A: page("Nei", status)})
    assert record["verdict"] == "refused" and [m for m, u in web.asked if u == A] == ["HEAD"]


def test_ssbs_open_api_gets_the_pause_its_limit_asks_for():
    slept, one = [], "https://data.ssb.no/api/x"
    asker = link_status.Asker(Web({one: page("Tall"), A: page("Tittel")}), pause=1, sleep=slept.append, clock=lambda: 0.0)
    for url in (one, one, A, A):
        asker.ask("GET", url, None)
    assert slept == [2.1, 1]


def test_a_site_that_says_too_many_gets_the_longest_pause():
    slept = []
    asker = link_status.Asker(Web({A: page("", 429), A + "/2": page("To")}), pause=1, sleep=slept.append, clock=lambda: 0.0)
    assert [link_status.check(Link(u), asker)["verdict"] for u in (A, A + "/2")] == ["refused", "ok"]
    assert slept == [1, link_status.LONGEST_DELAY, link_status.LONGEST_DELAY]


@pytest.mark.parametrize("status", [405, 406])
def test_a_site_that_dislikes_what_we_would_like_is_asked_once_more_for_anything(status):
    said = iter([page("", 405), page("", status), page("Skjema")])
    record, web = ask(A, {A: lambda method: next(said)})
    assert record["verdict"] == "ok" and web.accepts[1:] == [link_status.ACCEPT] * 2 + ["*/*"]
    record, web = ask(A, {A: page("", status)})
    assert (record["verdict"], record["http_status"]) == ("unclear", status) and len(web.asked) == 4     # robots.txt, HEAD, GET, GET


def test_a_host_that_has_needed_get_is_asked_once_for_its_next_pages_and_a_file_still_by_head():
    first, second, pdf = A + "/1", A + "/2", A + "/3.PDF"
    web = Web({first: page("En"), second: page("To"), pdf: Reply(200, {"content-type": "application/pdf"})})
    asker = link_status.Asker(web, pause=0)
    assert [link_status.check(Link(u), asker)["verdict"] for u in (first, second, pdf)] == ["ok"] * 3
    assert [(m, u) for m, u in web.asked if "robots" not in u] == [("HEAD", first), ("GET", first), ("GET", second), ("HEAD", pdf)]


ROBOTS = """User-agent: *
Disallow: /intern
Disallow: /*?uid=
Allow: /intern/apent
Disallow: /slutt$
Crawl-delay: 7

User-agent: en-annen
Disallow: /
"""


@pytest.mark.parametrize("path, allowed", [("/", True), ("/intern/x", False), ("/intern/apent/x", True), ("/side?uid=3", False), ("/side?id=3", True),
                                           ("/slutt", False), ("/slutt/mer", True)])
def test_robots_txt_is_read_with_its_stars_and_the_longest_rule_decides(path, allowed):
    rules = link_status.Rules(ROBOTS)
    assert rules.allows("https://etat.example.no" + path) is allowed and rules.delay == 7


def test_robots_txt_can_name_this_program_and_more_than_one_at_a_time():
    assert not link_status.Rules(f"User-agent: x\nUser-agent: {link_status.AGENT}\nDisallow: /\n\nUser-agent: *\nAllow: /").allows(A)
    assert not link_status.Rules("\ufeffUser-agent: *\nDisallow: /").allows(A)   # innsynpluss.onacos.no writes it so (seen 25 December 2026): the mark hid the first rule
    assert link_status.Rules("").allows(A) and link_status.Rules("User-agent: *\nDisallow:").allows(A)


def test_what_robots_txt_closes_is_not_asked_and_a_site_that_cannot_say_is_not_either():
    robots = "https://etat.example.no/robots.txt"
    record, web = ask(A, {robots: Reply(200, {}, b"User-agent: *\nDisallow: /skjema"), A: page("Skjema")})
    assert record["verdict"] == "refused" and web.asked == [("GET", robots)]
    record, web = ask(A, {robots: Reply(503, {}), A: page("Skjema")})
    assert record["verdict"] == "error" and web.asked == [("GET", robots)]


def test_one_host_is_asked_one_at_a_time_with_a_pause_also_across_links_that_redirect_to_it():
    now, slept, running, most = [0.0], [], [0], [0]
    count = threading.Lock()

    def sender(method, url, cookies):
        if "b.example.no" in url:
            with count:
                running[0] += 1
                most[0] = max(most[0], running[0])
            threading.Event().wait(0.01)
            with count:
                running[0] -= 1
        if url.endswith("/robots.txt"):
            return Reply(404, {})
        return page("Side") if "b.example.no" in url else to("https://b.example.no/side")

    asker = link_status.Asker(sender, pause=2.0, sleep=slept.append, clock=lambda: now[0])
    links = {u: Link(u) for u in [f"https://a{n}.example.no/x" for n in range(6)] + ["https://b.example.no/y"]}
    records = link_status.check_all(links, asker, "2026-12-22")
    assert {r["verdict"] for r in records} == {"ok"} and most[0] == 1
    assert slept and all(s == 2.0 for s in slept)


def test_an_address_that_did_not_answer_is_tried_once_more_at_the_end():
    calls = []

    def sender(method, url, cookies):
        if url.endswith("/robots.txt"):
            return Reply(404, {})
        calls.append(method)
        if len(calls) <= 2:
            raise link_status.NoAnswer("timed out")
        return page("Skjema")

    (record,) = link_status.check_all({A: Link(A)}, link_status.Asker(sender, pause=0), "2026-12-22")
    assert record["verdict"] == "ok" and record["checked_on"] == "2026-12-22"


def test_when_the_time_is_out_the_rest_keep_their_record_from_before_and_the_oldest_are_asked_first():
    """Stortinget asks for five seconds between requests and has thousands of links: one run cannot ask for them all."""
    now, asked = [0.0], []

    def sender(method, url, cookies):
        now[0] += 25
        if url.endswith("/robots.txt"):
            return Reply(404, {})
        asked.append(url)
        return Reply(404, {})

    new, old, older, last = (f"https://a.no/{name}.pdf" for name in ("new", "old", "older", "last"))
    before = {url: {"url": url, "verdict": "ok", "checked_on": day, "places": 9, "carried_by": ["gone"]}
              for url, day in ((old, "2026-12-12"), (older, "2026-12-05"), (last, "2026-12-19"), ("https://a.no/no-longer-carried", "2026-12-05"))}
    asker = link_status.Asker(sender, pause=0, clock=lambda: now[0])
    links = {url: Link(url, places=1) for url in (last, old, older, new, "https://a.no/zz.pdf", "https://lovdata.no/dokument/NL/lov/1967-02-10")}
    records = {r["url"]: r for r in link_status.check_all(links, asker, "2026-12-26", before=before, minutes=2)}
    assert list(dict.fromkeys(asked)) == [new, "https://a.no/zz.pdf"]
    assert {url: (records[url]["verdict"], records[url]["checked_on"]) for url in (new, older, old, last)} == {
        new: ("dead", "2026-12-26"), older: ("ok", "2026-12-05"), old: ("ok", "2026-12-12"), last: ("ok", "2026-12-19")}
    assert records[old]["places"] == 1 and records[old]["carried_by"] == []  # where it stands is of today
    assert "https://a.no/no-longer-carried" not in records and records["https://lovdata.no/dokument/NL/lov/1967-02-10"]["verdict"] == "skipped"
    never = link_status.check_all({new: Link(new)}, asker, "2026-12-26", minutes=0)
    assert never == []  # nothing is said of an address that was never reached


def test_a_real_request_says_who_asks_sends_cookies_back_and_does_not_follow_by_itself():
    seen = []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.command, self.path, self.headers["User-Agent"], self.headers["Cookie"]))
            self.send_response(302 if self.path == "/a" else 404)
            self.send_header("Set-Cookie", "besok=1")
            self.send_header("Location", "/b")
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            if self.command == "GET":
                self.wfile.write(b"x" * (link_status.MOST_READ + 5000))

        do_HEAD = do_GET

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base, cookies = f"http://127.0.0.1:{server.server_port}", http.cookiejar.CookieJar()
    try:
        first, second = link_status.send("HEAD", base + "/a", cookies), link_status.send("GET", base + "/å b", cookies)
    finally:
        server.shutdown()
        server.server_close()
    assert first.status == 302 and first.headers["location"] == "/b" and second.status == 404 and len(second.body) == link_status.MOST_READ
    assert seen == [("HEAD", "/a", link_status.USER_AGENT, None), ("GET", "/%C3%A5%20b", link_status.USER_AGENT, "besok=1")]


# --- which links, and what is written -----------------------------------------------------------------------------------


@pytest.fixture
def dist(tmp_path) -> Path:
    folder = tmp_path / "dist"
    files = {
        "data/forms.json": [{"id": "form:1", "number": "LDIR-910", "title": "Skogfond", "web_address": A, "source_uri": "https://register.example.no/1"},
                            {"id": "form:2", "number": None, "title": "Annet", "web_address": A, "source_uri": "https://register.example.no/2"}],
        "data/doc/law-2001-01-01-1.json": {"document": {"id": "law:2001-01-01-1", "eli": "https://lovdata.no/eli/lov/2001/01/01/1"},
                                           "sections": [{"id": "section:1", "text": "Se https://tekst.example.no/i-loven for mer."}],
                                           "refers_to": [["HENVISER_TIL", "section:1", None, None, None, None, "Se", "https://ut.example.no/side", "ev"]]},
        "data/search/s-0.json": ["https://sok.example.no/"], "data/link_status.json": [{"url": "https://gammel.example.no/"}]}
    for name, value in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(json.dumps(value), "utf-8")
    (folder / "index.html").write_text('<a href="https://prosjekt.example.no/a?x=1&amp;y=2">x</a><script>const R = "https://prosjekt.example.no/b"; '
                                       'const N = "http://www.w3.org/2000/svg"; const T = `https://prosjekt.example.no/${x}`;</script>', "utf-8")
    return folder


def test_every_outside_link_of_the_export_is_collected_with_the_page_that_carries_it(dist):
    links = outsidelinks.collect(dist)
    assert set(links) == {A, "https://register.example.no/1", "https://register.example.no/2", "https://ut.example.no/side",
                          "https://prosjekt.example.no/a?x=1&y=2", "https://prosjekt.example.no/b"}
    assert links[A].places == 2 and links[A].forms == [("LDIR-910", "Skogfond"), (None, "Annet")]
    file = dist / "data" / "forms.json"
    file.write_text(json.dumps([{"id": "form:3", "number": "X", "title": "Y", "web_address": "Altinn.no"}]), "utf-8")
    assert "Altinn.no" in outsidelinks.collect(dist)                       # not an address at all, and the portal has it as a form's page
    assert links[A].carried_by[0] == {"file": "data/forms.json", "field": "web_address", "id": "form:1", "page": "#form/form:1"}
    assert links["https://ut.example.no/side"].carried_by == [{"file": "data/doc/law-2001-01-01-1.json", "field": "refers_to", "id": "law:2001-01-01-1", "page": "#document/law:2001-01-01-1"}]
    assert links["https://register.example.no/1"].forms == []


def test_an_address_the_page_builds_itself_is_in_the_list_as_a_reader_would_open_it(dist):
    """Issue #767: a slot for the kommune is filled in for one, and the SSB tables a source line names are those the plain pages link to."""
    table, figure = "https://www.ssb.no/statbank/table/12368", "https://data.ssb.no/api/pxwebapi/v2/tables/07459/data?valueCodes%5BRegion%5D={code}"
    (dist / "data" / "kommuner.json").write_text(json.dumps({"exact": {"all": [figure]}}), "utf-8")
    (dist / "les" / "kommune").mkdir(parents=True)
    for code in ("0301", "5610"):
        (dist / "les" / "kommune" / f"{code}.html").write_text(f'<p>Tabell <a href="{table}">12368</a> og <a href="{table}">12368</a>, <a href="https://annet.example.no/x">annet</a></p>', "utf-8")
    links = outsidelinks.collect(dist)
    assert figure.replace("{code}", "0301") in links and not any("{" in url for url in links)
    assert links[table].places == 2 and links[table].carried_by[0]["file"] == "les/kommune/0301.html"
    assert "https://annet.example.no/x" not in links   # the other links of the plain pages come from the data files, which are read


def test_the_list_does_not_grow_with_the_sections_of_the_laws(dist):
    """Every section has its address at Lovdata: with those in it the list was 31.5 MB and no build could be deployed."""
    before = outsidelinks.rows(outsidelinks.collect(dist))
    sections = [{"id": f"section:{n}", "lovdata_url": f"https://lovdata.no/lov/2001-01-01-1/§{n}"} for n in range(2000)]
    (dist / "data" / "doc" / "law-2002-01-01-1.json").write_text(json.dumps({"document": {"id": "law:2002-01-01-1"}, "sections": sections}), "utf-8")
    assert outsidelinks.rows(outsidelinks.collect(dist)) == before


@pytest.mark.parametrize("words, named", [("Skjema LDIR-910 for skogeiere", True), ("Søk om SKOGFOND her", True), ("Om skogbruk", False), ("LDIR-9101", False)])
def test_a_page_that_does_not_name_the_form_is_marked_and_still_ok(words, named):
    record, _ = ask(A, {A: page(words)}, [("LDIR-910", "Skogfond")])
    assert record["verdict"] == "ok" and record["names_the_form"] is named
    assert ask(A, {A: page(words)})[0]["names_the_form"] is None                      # not the address of a form
    assert ask(A, {A: page(words, 404)}, [("LDIR-910", "Skogfond")])[0]["names_the_form"] is None


def run(dist: Path, out: Path, monkeypatch, answers: dict) -> tuple[int, Web]:
    web = Web(answers)
    asker = link_status.Asker
    monkeypatch.setattr(link_status, "Asker", lambda: asker(web, pause=0))
    listed = dist / outsidelinks.FILE
    listed.write_text(json.dumps(outsidelinks.rows(outsidelinks.collect(dist))), "utf-8")
    assert outsidelinks.read(listed) == outsidelinks.collect(dist)          # what is written is what is read, and the list itself is left out
    return link_status.main(["check", str(listed), "--out", str(out)]), web


def test_dead_links_do_not_fail_the_check_and_the_record_says_when_and_where(dist, tmp_path, monkeypatch, capsys):
    answers = {url: page("Borte", 404) for url in outsidelinks.collect(dist)}
    code, web = run(dist, tmp_path / "out", monkeypatch, answers)
    assert code == 0 and not any("lovdata" in url for _, url in web.asked)
    lines = [json.loads(line) for line in (tmp_path / "out" / "link_status.jsonl").read_text("utf-8").splitlines()]
    summary = json.loads((tmp_path / "out" / "link_status.json").read_text("utf-8"))
    assert summary["verdicts"] == {"ok": 0, "dead": 6, "moved_home": 0, "unclear": 0, "error": 0, "refused": 0, "skipped": 0} and summary["addresses"] == len(lines) == 6
    record = next(r for r in lines if r["url"] == A)
    assert set(record) == {"url", "verdict", "http_status", "final_url", "page_title", "names_the_form", "why", "checked_on", "carried_by", "places"}
    assert record["places"] == 2 and record["carried_by"][1]["page"] == "#form/form:2" and record["checked_on"] == summary["checked_on"]


def test_the_check_fails_only_when_the_checker_does(dist, tmp_path, monkeypatch, capsys):
    code, _ = run(dist, tmp_path / "out", monkeypatch, {})                            # nothing answers: the network, not the sites
    assert code == 1 and not (tmp_path / "out").exists() and "not to be trusted" in capsys.readouterr().err
    (tmp_path / "empty.json").write_text("[]", "utf-8")
    assert link_status.main(["check", str(tmp_path / "empty.json"), "--out", str(tmp_path / "out")]) == 1
    assert link_status.main(["check", str(tmp_path / "nowhere"), "--out", str(tmp_path / "out")]) == 1


# --- the stored copy and the workflow --------------------------------------------------------------------------------------

STORED = {"url": A, "verdict": "dead", "http_status": 404, "checked_on": "2026-12-01"}


def packed(*records: dict) -> bytes:
    return gzip.compress("".join(json.dumps(r) + "\n" for r in records).encode())


def test_the_build_reads_the_stored_check_and_says_how_old_it_is(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(link_status, "download", lambda address: packed(STORED))
    assert link_status.read_stored("x", tmp_path, "2026-12-08") == 0
    assert json.loads((tmp_path / "link_status.jsonl").read_text("utf-8")) == STORED
    assert "between 7 and 7 days ago" in (said := capsys.readouterr().out) and "1 dead" in said


def test_no_answer_older_than_three_weeks_is_used_one_by_one(tmp_path, monkeypatch, capsys):
    """An address the weekly run has not reached keeps its earlier answer, which must not mark a link for ever."""
    newer = {**STORED, "url": A + "/2", "checked_on": "2026-12-26"}
    monkeypatch.setattr(link_status, "download", lambda address: packed(STORED, newer))
    file = tmp_path / "link_status.jsonl"
    for today, kept in (("2026-12-22", [STORED, newer]), ("2026-12-23", [newer])):   # 21 days, and 22
        assert link_status.read_stored("x", tmp_path, today) == 0
        assert [json.loads(line) for line in file.read_text("utf-8").splitlines()] == kept
    assert "TOO OLD: 1 of 2" in capsys.readouterr().out
    assert link_status.read_stored("x", tmp_path, "2027-12-23") == 0 and not file.exists()   # nothing left: the build is made without


def test_with_no_stored_check_there_is_no_file_and_a_broken_one_is_an_error(tmp_path, monkeypatch, capsys):
    (tmp_path / "link_status.jsonl").write_text("from an earlier build", "utf-8")
    monkeypatch.setattr(link_status, "download", lambda address: None)
    assert link_status.read_stored("x", tmp_path, "2026-12-08") == 0
    assert not (tmp_path / "link_status.jsonl").exists() and "NO STORED CHECK YET" in capsys.readouterr().out
    for broken in (packed(STORED)[:-9], b"<html>", packed(), packed({"url": A}), packed({**STORED, "verdict": "borte"})):
        monkeypatch.setattr(link_status, "download", lambda address, broken=broken: broken)
        assert link_status.read_stored("x", tmp_path, "2026-12-08") == 1 and not (tmp_path / "link_status.jsonl").exists()


def test_the_workflow_holds_a_writing_token_only_where_it_stores_and_the_build_asks_no_site():
    text = (ROOT / ".github" / "workflows" / "link-status.yml").read_text("utf-8")
    flow = yaml.safe_load(text)
    assert set(flow[True]) == {"schedule", "workflow_dispatch"} and flow["permissions"] == {"contents": "read"}   # yaml reads "on" as True
    assert "permissions" not in flow["jobs"]["check"] and flow["jobs"]["keep"]["permissions"] == {"contents": "write"}
    assert "GH_TOKEN" not in json.dumps(flow["jobs"]["check"]) and "default_branch" in flow["jobs"]["check"]["if"]
    used = [step["uses"] for job in flow["jobs"].values() for step in job["steps"] if "uses" in step]
    assert used and all(re.fullmatch(r"[\w/-]+@[0-9a-f]{40}", u) for u in used) and "secrets." not in text
    script = (ROOT / "scripts" / "netlify_build.sh").read_text("utf-8")
    assert "link_status.py read" in script and "link_status.py check" not in script
    assert script.index("link_status.py read") < script.index("-m ogl_publish build")
    # The check only adds marks: a stored copy that cannot be read does not hold back new law data.
    assert re.search(r'link_status\.py read --out "\$LINKS" \|\| echo "NO LINK CHECK', script)
