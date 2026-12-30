"""A dead link is never offered as working (issue #424): the table, the route, the export, the page and the hard check. No network."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ogl_publish import export as module, outsidelinks
from ogl_publish.api import LINKS_NOTED, NORWEGIAN, Api, link_status_of
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.privacy import place_of
from ogl_publish.steps import linkstatus
from ogl_publish.store import load

from test_portal_reader import NODE, ROOT, run_reader
from test_publish import FORM, get, make_build
from test_rundskriv_comments_portal import find, render, text

SRC = ROOT / "site" / "portal" / "src"
FORM_PAGE = "https://www.brreg.no/skjema"   # the address of the form in test_publish
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's code")


def record(url: str, verdict: str, status: int | None = None, **more) -> dict:
    return {"url": url, "verdict": verdict, "http_status": status, "final_url": None, "page_title": None, "names_the_form": None, "why": None,
            "checked_on": "2026-12-22", "places": 1, "carried_by": [{"file": "data/forms.json", "field": "web_address", "id": FORM, "page": "#form/" + FORM}], **more}


RECORDS = [record(FORM_PAGE, "dead", 404, page_title="Side ikke funnet"), record("https://etat.example.no/a", "ok", 200, names_the_form=False, checked_on="2026-12-19"),
           record("https://etat.example.no/b", "moved_home", 200, final_url="https://etat.example.no/"), record("https://etat.example.no/c", "error", why="no answer: timed out"),
           record("https://etat.example.no/d", "refused", 403), record("https://etat.example.no/e", "unclear", 400), record("https://lovdata.no/eli/lov/2001/01/01/1", "skipped")]


def with_check(folder: Path, records: list[dict] = RECORDS):
    build = make_build(folder)
    path = folder / "link_status.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), "utf-8")
    checked = Input(name=linkstatus.INPUT, path=str(path), source="this project's link check", licence="Apache-2.0", licence_verified=False, attribution="Kontroll", retrieved_at="2026-12-22")
    build.inputs.append(checked)
    build.input_sha256[linkstatus.INPUT] = "0" * 64
    linkstatus.run(build, {})
    return build


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, Api, Path]:
    tmp = tmp_path_factory.mktemp("links")
    database = load(with_check(tmp).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return tmp / "dist", Api(database), database


def failed(build) -> set[str]:
    return {c["check"] for c in build.checks if not c["passed"]}


# --- the table -----------------------------------------------------------------------------------------------------

def test_a_build_with_dead_links_passes_and_its_notes_count_them(tmp_path):
    build = with_check(tmp_path)
    assert not failed(build)
    notes = build.notes["link_status"]
    assert notes["verdicts"] == {"ok": 1, "dead": 1, "moved_home": 1, "unclear": 1, "error": 1, "refused": 1, "skipped": 1}
    assert (notes["not_offered_as_links"], notes["links_with_a_note"], notes["form_pages_that_do_not_name_the_form"], notes["checked_on"], notes["oldest_checked_on"]) == (1, 3, 1, "2026-12-22", "2026-12-19")  # one address was not reached this time
    assert not failed(with_check(tmp_path / "all", [record(f"https://etat.example.no/{n}", "dead", 404) for n in range(5)]))   # even when every one is dead


@pytest.mark.parametrize("records, check", [
    ([], "the check has records"), ([RECORDS[0]] * 2, "no address is there twice"), ([record("https://a.example.no", "gone")], "every verdict"),
    ([record("https://a.example.no", "ok", 200, checked_on="i går")], "every record has the day"), ([record("https://a.example.no", "dead", 400)], "only an answer of 404 or 410"), ([record("https://lovdata.no/x", "ok", 200)], "lovdata.no was not asked")])
def test_a_check_that_was_not_made_right_stops_the_build(tmp_path, records, check):
    assert any(check in name for name in failed(with_check(tmp_path, records)))


def test_no_words_of_an_outside_page_are_taken_in_and_an_address_with_an_e_mail_is_left_out(tmp_path):
    build = with_check(tmp_path, [record("https://a.example.no", "ok", 200, page_title="Etatens egne ord", final_url="https://a.example.no/post@etat.example.no")])
    row, = build.rows("link_status")
    assert "page_title" not in row and row["final_url"] is None
    assert build.write(tmp_path / "builds")


# --- the route and the export ----------------------------------------------------------------------------------------

def test_the_route_gives_every_link_and_can_give_only_those_the_page_says_something_of(built):
    _, api, _ = built
    body = get(api, "/v1/link-status")
    assert [r["url"] for r in body["data"]] == sorted(r["url"] for r in RECORDS)
    row = next(r for r in body["data"] if r["url"] == FORM_PAGE)
    assert (row["verdict"], row["http_status"], row["checked_on"], row["carried_by"][0]["page"]) == ("dead", 404, "2026-12-22", "#form/" + FORM)
    assert {r["verdict"] for r in get(api, "/v1/link-status", "verdict=noted")["data"]} == {"dead", "moved_home", "unclear", "error"}
    assert [r["verdict"] for r in get(api, "/v1/link-status", "verdict=refused")["data"]] == ["refused"]
    first = get(api, "/v1/link-status", "limit=4")
    assert [r["url"] for r in first["data"] + get(api, "/v1/link-status", "limit=4&after=" + first["page"]["next_after"])["data"]] == [r["url"] for r in body["data"]]
    assert "withdrawn" in body["caveats"][0] and body["caveats"][0] in NORWEGIAN and body["statements"]["link_class"] == "derived"
    assert [p["input"] for p in body["provenance"]] == ["link_status"] and body["provenance"][0]["retrieved_at"] == "2026-12-22"
    assert api.answer("GET", "/v1/link-status", "verdict=borte")[0] == 400


def test_a_build_without_the_check_says_so_and_writes_no_file(tmp_path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    assert Api(database).answer("GET", "/v1/link-status", "")[0] == 404
    assert not list((tmp_path / "dist" / "data").glob("link*")) and json.loads((tmp_path / "dist" / "data" / "build.json").read_text("utf-8"))["has_link_status"] is False


@needs_node
def test_the_pages_reader_gives_what_the_api_gives(built):
    folder, api, _ = built
    wanted = [("/link-status", {"limit": 200}), ("/link-status", {"verdict": "noted", "limit": 200}), ("/link-status", {"verdict": "ok"})]
    answers, _ = run_reader(folder, wanted)
    for (route, params), answer in zip(wanted, answers):
        theirs = get(api, "/v1" + route, "&".join(f"{k}={v}" for k, v in params.items()))
        assert answer["ok"] and all(answer["body"][k] == theirs[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


@pytest.fixture(scope="module")
def many(tmp_path_factory) -> tuple[Path, Api, Path, list[dict]]:
    """A build with so many answers that they pass the export's limit for one file (issue #1056)."""
    tmp = tmp_path_factory.mktemp("many")
    records = RECORDS + [record(f"https://etat.example.no/ø/{n:06}", "refused" if n % 3 else "ok", 403 if n % 3 else 200, why="s" * 250) for n in range(33_000)]
    database = load(with_check(tmp, records).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return tmp / "dist", Api(database), database, records


def test_every_answer_is_kept_in_parts_and_none_is_near_the_limit(many):
    dist, api, _, records = many
    said = json.loads((dist / outsidelinks.STATUS_FILE).read_text("utf-8"))
    texts = [(dist / part["file"]).read_bytes() for part in said["parts"]]
    assert sum(map(len, texts)) > module.MAX_FILE_BYTES                       # in one file the export would have stopped
    assert len(texts) > 3 and max(map(len, texts)) <= outsidelinks.PART_BYTES < module.MAX_FILE_BYTES / 3
    assert [part["file"] for part in said["parts"]] == [f"data/link_status/{n}.json" for n in range(1, len(texts) + 1)]
    rows = [row for text in texts for row in json.loads(text)]
    assert rows == link_status_of(api.db) and said["links"] == len(rows) == len(records)
    assert {r["url"]: r["verdict"] for r in rows} == {r["url"]: r["verdict"] for r in records}
    assert not any("/ø/" in url for url in outsidelinks.collect(dist))        # an address nothing carries any more is not asked for again because its answer is here
    assert {place_of(part["file"]) for part in said["parts"]} == {"data/link_status/*.json"}


@needs_node
def test_the_pages_reader_gives_the_same_from_all_the_parts(many):
    dist, api, _, records = many
    wanted = [("/link-status", {"limit": 200}), ("/link-status", {"limit": 100_000}), ("/link-status", {"verdict": "ok", "limit": 100_000}), ("/link-status", {"verdict": "noted", "limit": 200})]
    answers, _ = run_reader(dist, wanted)
    for (_, params), answer in zip(wanted, answers):
        assert answer["ok"] and answer["body"]["data"] == link_status_of(api.db, params.get("verdict"), limit=params["limit"])
    assert len(answers[1]["body"]["data"]) == len(records)
    index = dist / outsidelinks.STATUS_FILE
    whole = index.read_text("utf-8")
    try:
        for other in ({**json.loads(whole), "links": 7}, records[:2]):   # the index of one build and the parts of another; the list itself, as it was before the parts
            index.write_text(json.dumps(other), "utf-8")
            (answer,), _ = run_reader(dist, wanted[:1])
            assert not answer["ok"] and "to ulike bygg" in answer["error"]
    finally:
        index.write_text(whole, "utf-8")


def test_check_export_finds_an_answer_that_is_gone_or_changed(built, tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import check_export
    finally:
        sys.path.pop(0)
    folder, api, _ = built
    dist = tmp_path / "dist"
    shutil.copytree(folder, dist)
    assert check_export.answers_not_kept(dist, api.db) == []
    rows = json.loads((dist / "data/link_status/1.json").read_text("utf-8"))
    for changed in (rows[1:], [{**rows[0], "checked_on": "2026-01-01"}, *rows[1:]]):
        said, texts = outsidelinks.in_parts(changed, outsidelinks.STATUS_PARTS)   # whole in itself, and not what the build has
        for name, text in {**texts, outsidelinks.STATUS_FILE: json.dumps(said)}.items():
            (dist / name).write_text(text, "utf-8")
        assert check_export.answers_not_kept(dist, api.db) == [f"what this link answered is not the same in data/link_status/ and in the build: {rows[0]['url']}"]
    (dist / "data/link_status/1.json").unlink()
    assert "data/link_status.json names data/link_status/1.json, which is not in the folder" in check_export.answers_not_kept(dist, api.db)


# --- the page --------------------------------------------------------------------------------------------------------

def shown(function: str, argument: dict, rows: list[dict] = RECORDS) -> dict:
    """What the page builds when the links answered so."""
    marks = [r for r in rows if r["verdict"] in LINKS_NOTED]
    return render(f"((x) => {{ for (const r of {json.dumps(marks)}) linksNoted.set(r.url, r); return el('div', {{}}, {function}(x)); }})", argument)


A_FORM = {"title": "Skogfond", "number": "LDIR-910", "owner_name": "Landbruksdirektoratet", "web_address": FORM_PAGE, "register_page": "https://data.brreg.no/oppgaveregisteret/oppslag/skjema/101"}


@needs_node
def test_a_dead_form_link_is_text_with_the_day_and_the_registers_name_and_record():
    page = shown("formPage", A_FORM)
    assert [a["attrs"]["href"] for a in find(page, "a")] == ["https://data.brreg.no/oppgaveregisteret/oppslag/skjema/101"]   # the dead address is no link; the register's page is
    words = text(page)
    assert "Lenken svarte 404 da vi sjekket den 22.12.2026." in words and FORM_PAGE in words
    assert "Registeret kaller skjemaet «Skogfond», nummer LDIR-910. Søk etter navnet eller nummeret hos Landbruksdirektoratet." in words
    assert not re.search(r"trukket|fjernet|nedlagt|lagt ned|avviklet|stengt|opphevet", words)


@needs_node
@pytest.mark.parametrize("address", ["se brevet", "javascript:alert(1)"])
def test_what_is_no_web_address_is_text(address):
    page = shown("(x => outside(x.a, 'Siden'))", {"a": address})
    assert not find(page, "a") and text(page).startswith("Siden. Kilden oppgir ikke en hel nettadresse") and address in text(page)


@needs_node
@pytest.mark.parametrize("answer, words", [
    (("error", 302), "Vi kom ikke fram til siden da vi sjekket lenken 22.12.2026."), (("error", 502), "Nettstedet svarte med feil 502 da vi sjekket lenken 22.12.2026."),
    (("moved_home", 200), "Lenken førte til forsiden av et nettsted da vi sjekket den 22.12.2026."), (("unclear", 400), "Lenken svarte 400 da vi sjekket den 22.12.2026."),
    (("unclear", 200), "Det var uklart om lenken førte til riktig side da vi sjekket den 22.12.2026.")])
def test_a_link_without_a_clear_answer_is_still_a_link_with_a_note(answer, words):
    """A timeout, a fault at the site or an odd answer does not say that the page is gone; a reader may well get through."""
    page = shown("formPage", A_FORM, [record(FORM_PAGE, *answer)])
    assert FORM_PAGE in [a["attrs"]["href"] for a in find(page, "a")] and "Skjemaets side hos etaten. " + words in text(page)
    assert "finnes ikke" not in text(page) and "Registeret kaller skjemaet" in text(page)


@needs_node
@pytest.mark.parametrize("address", ["https://etat.example.no/a", "https://etat.example.no/c", "https://etat.example.no/d", "https://ny.example.no/ikke-sjekket"])
def test_a_link_that_worked_or_was_refused_or_not_checked_is_a_plain_link(address):
    """/c gave no answer at all, which may be the checker's own network (issue #1030)."""
    page = shown("formPage", {**A_FORM, "web_address": address, "register_page": None})
    assert [a["attrs"] for a in find(page, "a")] == [{"href": address, "target": "_blank", "rel": "noopener"}] and text(page) == "Skjemaets side hos etaten"


@needs_node
@pytest.mark.parametrize("address, words", [("https://etat.example.no", "Nettstedet til etaten"), ("https://www.etat.example.no/", "Nettstedet til etaten"), ("www.etat.example.no", "Nettstedet til etaten"), ("https://etat.example.no/skjema/x", "Skjemaets side hos etaten"), ("https://etat.example.no/?skjema=1", "Skjemaets side hos etaten")])
def test_the_address_of_a_whole_site_is_not_called_the_forms_page(address, words):
    """Issue #1030: 86 forms have only the address of the body's front page."""
    assert text(shown("formPage", {**A_FORM, "web_address": address, "register_page": None})) == words


@needs_node
def test_an_address_without_https_is_a_link_to_that_site_and_not_to_ours():
    assert find(shown("formPage", {**A_FORM, "web_address": "www.altinn.no", "register_page": None}), "a")[0]["attrs"]["href"] == "https://www.altinn.no"
    assert not find(shown("formPage", {**A_FORM, "web_address": "www.altinn.no", "register_page": None}, [record("www.altinn.no", "dead", 404)]), "a")


def test_no_part_of_the_page_makes_a_link_to_an_address_in_the_data_by_itself():
    past = [f"{part.name}: {m}" for part in sorted(SRC.glob("*.js")) for m in re.findall(r'el\("a", \{ href: ([A-Za-z_.]+), rel', part.read_text("utf-8"))]
    assert past == ["share.js: body.url"]   # all else goes through the one function; this is the reader's own report on GitHub
    route = (SRC / "share.js").read_text("utf-8")
    assert re.search(r"readLinkStatus\(\)\.then\(\(\) => \{[^\n]*route\(\); \}\);", route) and not re.search(r"^route\(\);", route, re.MULTILINE)


@needs_node
def test_the_page_about_the_data_links_to_the_files_that_hold_the_answers(many):
    """What is called the whole check must open the answers, and not the file that only names the parts (issue #1056)."""
    dist, _, _, records = many
    said = json.loads((dist / outsidelinks.STATUS_FILE).read_text("utf-8"))
    page = render("((x) => el('p', {}, ...wholeCheck(x)))", said)
    count = len(said["parts"])
    assert text(page) == "Se hele kontrollen (rådata): " + ", ".join(f"del {n} av {count}" for n in range(1, count + 1))
    assert sum(len(json.loads((dist / a["attrs"]["href"]).read_text("utf-8"))) for a in find(page, "a")) == len(records)
    page = render("((x) => el('p', {}, ...wholeCheck(null)))", {})                                  # the index could not be read
    assert text(page) == "Se listen over filene med hele kontrollen (rådata)" and [a["attrs"]["href"] for a in find(page, "a")] == [outsidelinks.STATUS_FILE]
    front = (SRC / "front.js").read_text("utf-8")
    assert '...wholeCheck(linkCheck)' in front and front.count("data/link_status.json") == 1


# --- the hard check -----------------------------------------------------------------------------------------------------

@needs_node
def test_check_export_stops_a_folder_that_would_offer_a_dead_link(built, tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import check_export
    finally:
        sys.path.pop(0)
    folder, api, database = built
    assert check_export.dead_links_offered(folder, api.db) == []
    file = folder / "data" / "links_noted.json"
    whole = file.read_text("utf-8")
    page = folder / "index.html"
    before = page.read_text("utf-8")
    try:
        file.write_text(json.dumps([r for r in json.loads(whole) if r["url"] != FORM_PAGE]), "utf-8")
        assert check_export.dead_links_offered(folder, api.db) == [f"a dead link is not in links_noted.json: {FORM_PAGE}"]
        file.write_text(whole, "utf-8")
        page.write_text(before + 'el("a", { href: f.web_address, rel: "noopener" }, "Skjemaet")', "utf-8")
        assert check_export.dead_links_offered(folder, api.db) == ["the page links to f.web_address without looking at the check"]
    finally:
        file.write_text(whole, "utf-8")
        page.write_text(before, "utf-8")


def test_the_ordinary_pages_offer_no_dead_link_either(built):
    """The pages for a reader that runs no script (ogl_publish.plainpages) say the same of a link as the portal's own (front.js linkNote)."""
    from ogl_publish.plainpages import link_note

    pages = "".join(p.read_text("utf-8") for p in (built[0] / "les").rglob("*.html"))
    assert f'href="{FORM_PAGE}"' not in pages
    assert f"(Lenken svarte 404 da vi sjekket den 22.12.2026. Adressen er <code>{FORM_PAGE}</code>)" in pages
    noted = {r["url"]: r for r in [*RECORDS, record("https://etat.example.no/f", "error", 302)] if r["verdict"] in LINKS_NOTED}
    front = (SRC / "front.js").read_text("utf-8")
    for url, words in (("https://etat.example.no/b", "Lenken førte til forsiden av et nettsted da vi sjekket den 22.12.2026."), ("https://etat.example.no/f", "Vi kom ikke fram til siden da vi sjekket lenken 22.12.2026."),
                       ("https://etat.example.no/e", "Lenken svarte 400 da vi sjekket den 22.12.2026.")):
        assert link_note(url, noted) == (True, words)
        assert words.split(" da vi")[0].replace("400", '" + status') in front
    assert "https://etat.example.no/c" in noted and link_note("https://etat.example.no/c", noted) is None   # no answer at all: nothing is said (issue #1030)
    assert link_note("https://etat.example.no/a", noted) is None and link_note("www.altinn.no", noted) is None and link_note("ta kontakt", noted)[0] is False
