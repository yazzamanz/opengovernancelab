"""A dead link is never offered as working (issue #424): the table, the route, the export, the page and the hard check. No network."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.build import Input
from ogl_publish.export import export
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
           record("https://etat.example.no/d", "refused", 403), record("https://lovdata.no/eli/lov/2001/01/01/1", "skipped")]


def with_check(folder: Path, records: list[dict] = RECORDS):
    build = make_build(folder)
    path = folder / "link_status.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), "utf-8")
    checked = Input(name=linkstatus.INPUT, path=str(path), source="this project's link check", licence=None, licence_verified=False, attribution="Kontroll", retrieved_at="2026-12-22")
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
    assert notes["verdicts"] == {"ok": 1, "dead": 1, "moved_home": 1, "error": 1, "refused": 1, "skipped": 1}
    assert (notes["not_offered_as_links"], notes["form_pages_that_do_not_name_the_form"], notes["checked_on"], notes["oldest_checked_on"]) == (3, 1, "2026-12-22", "2026-12-19")  # one address was not reached this time
    assert not failed(with_check(tmp_path / "all", [record(f"https://etat.example.no/{n}", "dead", 404) for n in range(5)]))   # even when every one is dead


@pytest.mark.parametrize("records, check", [
    ([], "the check has records"), ([RECORDS[0]] * 2, "no address is there twice"), ([record("https://a.example.no", "gone")], "every verdict"),
    ([record("https://a.example.no", "ok", 200, checked_on="i går")], "every record has the day"), ([record("https://lovdata.no/x", "ok", 200)], "lovdata.no was not asked")])
def test_a_check_that_was_not_made_right_stops_the_build(tmp_path, records, check):
    assert any(check in name for name in failed(with_check(tmp_path, records)))


def test_words_of_an_outside_page_that_would_break_the_privacy_check_are_left_out(tmp_path):
    build = with_check(tmp_path, [record("https://a.example.no", "ok", 200, page_title="Skriv til post@etat.example.no")])
    assert build.rows("link_status")[0]["page_title"] is None
    assert build.write(tmp_path / "builds")


# --- the route and the export ----------------------------------------------------------------------------------------

def test_the_route_gives_every_link_and_can_give_only_those_that_did_not_work(built):
    _, api, _ = built
    body = get(api, "/v1/link-status")
    assert [r["url"] for r in body["data"]] == sorted(r["url"] for r in RECORDS)
    row = next(r for r in body["data"] if r["url"] == FORM_PAGE)
    assert (row["verdict"], row["http_status"], row["checked_on"], row["carried_by"][0]["page"]) == ("dead", 404, "2026-12-22", "#form/" + FORM)
    assert {r["verdict"] for r in get(api, "/v1/link-status", "verdict=not_working")["data"]} == {"dead", "moved_home", "error"}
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
    wanted = [("/link-status", {"limit": 200}), ("/link-status", {"verdict": "not_working", "limit": 200}), ("/link-status", {"verdict": "ok"})]
    answers, _ = run_reader(folder, wanted)
    for (route, params), answer in zip(wanted, answers):
        theirs = get(api, "/v1" + route, "&".join(f"{k}={v}" for k, v in params.items()))
        assert answer["ok"] and all(answer["body"][k] == theirs[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


# --- the page --------------------------------------------------------------------------------------------------------

def shown(function: str, argument: dict, rows: list[dict] = RECORDS) -> dict:
    """What the page builds when these links did not work."""
    marks = [r for r in rows if r["verdict"] in linkstatus.NOT_WORKING]
    return render(f"((x) => {{ for (const r of {json.dumps(marks)}) notWorking.set(r.url, r); return el('div', {{}}, {function}(x)); }})", argument)


A_FORM = {"title": "Skogfond", "number": "LDIR-910", "owner_name": "Landbruksdirektoratet", "web_address": FORM_PAGE, "source_uri": "https://data.brreg.no/oppgaveregisteret/api/skjema/101"}


@needs_node
def test_a_dead_form_link_is_text_with_the_day_and_the_registers_name_and_record():
    page = shown("formPage", A_FORM)
    assert [a["attrs"]["href"] for a in find(page, "a")] == ["https://data.brreg.no/oppgaveregisteret/oppslag/skjema/101"]   # the dead address is no link; the register's page is
    words = text(page)
    assert "Lenken svarte ikke da vi sjekket den 22.12.2026 (404)." in words and FORM_PAGE in words
    assert "Registeret kaller skjemaet «Skogfond», nummer LDIR-910. Søk etter navnet eller nummeret hos Landbruksdirektoratet." in words
    assert not re.search(r"trukket|fjernet|nedlagt|lagt ned|avviklet|stengt|opphevet", words)


@needs_node
@pytest.mark.parametrize("address, words", [
    ("https://etat.example.no/b", "Lenken førte bare til forsiden av nettstedet da vi sjekket den 22.12.2026."), ("https://etat.example.no/c", "Lenken svarte ikke da vi sjekket den 22.12.2026."),
    ("se brevet", "Kilden oppgir ikke en hel nettadresse"), ("javascript:alert(1)", "Kilden oppgir ikke en hel nettadresse")])
def test_every_other_link_that_did_not_work_is_text_too(address, words):
    page = shown("(x => outside(x.a, 'Siden'))", {"a": address})
    assert not find(page, "a") and words in text(page) and text(page).startswith("Siden. ") and address in text(page)


@needs_node
def test_a_soft_404_is_said_as_what_it_is():
    assert "Siden sa at den ikke finnes da vi sjekket lenken 22.12.2026." in text(shown("formPage", A_FORM, [record(FORM_PAGE, "dead", 200)]))


@needs_node
@pytest.mark.parametrize("address", ["https://etat.example.no/a", "https://etat.example.no/d", "https://ny.example.no/ikke-sjekket"])
def test_a_link_that_worked_or_was_refused_or_not_checked_is_a_plain_link(address):
    page = shown("formPage", {**A_FORM, "web_address": address})
    assert [a["attrs"] for a in find(page, "a")] == [{"href": address, "rel": "noopener"}] and text(page) == "Skjemaets side hos etaten"


@needs_node
def test_an_address_without_https_is_a_link_to_that_site_and_not_to_ours():
    assert find(shown("formPage", {**A_FORM, "web_address": "www.altinn.no"}), "a")[0]["attrs"]["href"] == "https://www.altinn.no"
    assert not find(shown("formPage", {**A_FORM, "web_address": "www.altinn.no", "source_uri": None}, [record("www.altinn.no", "dead", 404)]), "a")


def test_no_part_of_the_page_makes_a_link_to_an_address_in_the_data_by_itself():
    past = [f"{part.name}: {m}" for part in sorted(SRC.glob("*.js")) for m in re.findall(r'el\("a", \{ href: ([A-Za-z_.]+), rel', part.read_text("utf-8"))]
    assert past == ["share.js: body.url"]   # all else goes through the one function; this is the reader's own report on GitHub
    route = (SRC / "share.js").read_text("utf-8")
    assert re.search(r"readLinkStatus\(\)\.then\(\(\) => \{[^\n]*route\(\); \}\);", route) and not re.search(r"^route\(\);", route, re.MULTILINE)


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
    file = folder / "data" / "links_not_working.json"
    whole = file.read_text("utf-8")
    page = folder / "index.html"
    before = page.read_text("utf-8")
    try:
        file.write_text(json.dumps([r for r in json.loads(whole) if r["url"] != FORM_PAGE]), "utf-8")
        assert check_export.dead_links_offered(folder, api.db) == [f"a link that did not work is not in links_not_working.json: {FORM_PAGE}"]
        file.write_text(whole, "utf-8")
        page.write_text(before + 'el("a", { href: f.web_address, rel: "noopener" }, "Skjemaet")', "utf-8")
        assert check_export.dead_links_offered(folder, api.db) == ["the page links to f.web_address without looking at the check"]
    finally:
        file.write_text(whole, "utf-8")
        page.write_text(before, "utf-8")
