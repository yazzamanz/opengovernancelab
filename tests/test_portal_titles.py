"""What a view is called (issue #296): one h1, the tab's title, the name of the content area, and no live region on it.

A small build is exported and opened in Chrome without a window; ``tests/portal_titles.html`` loads each address.
"""

from __future__ import annotations

import functools
import html
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_care_projection import built  # noqa: F401
from test_portal_layout import CHROME, Quiet
from test_publish import LAW, S1, S2

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
SITE = "Forvaltningstvilling Norge – se hva en lovbestemmelse henger sammen med"
pytestmark = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")

# Every name the router knows, with an address the small build can answer or, where it has no such data, cannot: a view that
# could not be made has a heading too.
ROUTER = (SRC / "share.js").read_text("utf-8")
NAMES = sorted(set(re.findall(r'name === "([a-z-]+)"', ROUTER)) - {"utforsk", "feedback"})
ARGS = {"for": "utreder", "search": "section/barnehage*", "section": S1, "document": LAW, "eu-act": "32016r0679", "lab": S1, "kommune": "0301", "konsekvens": S1, "changed-doc": LAW, "duties-doc": LAW,
        "service-type": "service_type:proving", "service-area": "service_area:proving", "service-area-kommune": "service_area:proving/0301", "law-decision": "vedtak-202627-001",
        "screening-doc": f"{LAW}/regulations_under", "form": "service:brreg:1", "screening": "forms"}
WITH_DUTY = "section/" + S2   # a section the build has a duty candidate on: its page lists the candidate
VIEWS = [name + ("/" + ARGS[name] if name in ARGS else "") for name in NAMES] + ["", "finnes-ikke", "duties/forskrift", "departementer/Kunnskapsdepartementet", WITH_DUTY]


@pytest.fixture(scope="module")
def found(tmp_path_factory, built) -> dict[str, dict]:  # noqa: F811
    tmp = tmp_path_factory.mktemp("titles")
    database = load(built[0].write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_titles.html", tmp / "dist" / "titles.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}",
                               "--virtual-time-budget=240000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/titles.html#{quote(json.dumps(VIEWS))}"],
                              capture_output=True, text=True, timeout=240)
    finally:
        server.shutdown()
        server.server_close()
    got = re.search(r'<pre id="found">(.*?)</pre>', done.stdout, re.S)
    assert got and got.group(1), done.stderr[-2000:]
    return {row["hash"]: row for row in json.loads(html.unescape(got.group(1)))}


def test_every_view_the_router_knows_is_walked(found):
    assert len(NAMES) >= 29 and all(view in found for view in VIEWS)


def test_every_view_has_exactly_one_h1_also_one_that_could_not_be_made(found):
    assert {view: found[view]["h1"] for view in VIEWS if len(found[view]["h1"]) != 1} == {}


def test_a_roles_page_says_who_wrote_the_challenge_and_names_no_source_that_it_does_not_rest_on(found):
    """QA on PR 651: "Kilde: Lovdata" stood between the heading and a challenge that AI wrote from Riksrevisjonen's report."""
    page = found["for/utreder"]
    assert "Kilde" not in page["after"] and page["listFrom"].startswith("Kilde") and "Lovdata" in page["listFrom"]   # the list of sections does come from there
    assert "Kilde" not in found[""]["after"]   # nor over what the start page says of itself


def test_the_tab_says_the_views_heading_and_the_front_page_keeps_the_sites_title(found):
    assert found[""]["title"] == SITE and found["finnes-ikke"]["title"] == SITE   # an address the router does not know shows the front page
    for view in VIEWS:
        if view in ("", "finnes-ikke"):
            continue
        row = found[view]
        assert row["title"].endswith(" – Forvaltningstvilling Norge") and row["title"] != SITE, view
        assert row["h1"][0].startswith(row["title"][:-len(" – Forvaltningstvilling Norge")][:20]), (view, row)
    titles = [found[view]["title"] for view in VIEWS if found[view]["h1"] != ["Det gikk ikke"]]
    # Some views share a heading today: a law's page, its duty candidates and its changed sections are all headed by the law's
    # name, and the screening lists by one question. The tab cannot tell those apart yet; most views it can.
    assert len(set(titles)) >= 20


def test_a_section_with_a_duty_candidate_is_shown_with_its_candidate(found):
    """QA on PR 401: the section page failed wherever a section had a candidate, and no test opened such a page."""
    assert found[WITH_DUTY]["h1"] != ["Det gikk ikke"] and found[WITH_DUTY]["duty"] is True
    assert found["section/" + S1]["h1"] != ["Det gikk ikke"] and found["section/" + S1]["duty"] is False
    assert found["duties-doc/" + LAW]["h1"] != ["Det gikk ikke"]


def test_the_duty_candidates_of_laws_and_of_regulations_are_two_views_with_names_of_their_own(found):
    assert found["duties"]["h1"] == ["Paragrafer i lov som kan legge en plikt på kommunen"]
    assert found["duties/forskrift"]["h1"] == ["Paragrafer i sentrale forskrifter som kan legge en plikt på kommunen"]


def test_the_supervision_of_a_kommune_is_a_view_with_a_name_of_its_own(found):
    assert found["supervision"]["h1"] == ["Paragrafer som kan gi staten tilsyn med kommunen, eller en sanksjon mot den"]


def test_the_ministries_are_a_view_and_each_ministry_is_one_named_by_it(found):
    assert found["departementer"]["h1"] == ["Hvilke departementer kommer kommunens plikter fra?"]
    assert found["departementer/Kunnskapsdepartementet"]["h1"] == ["Kunnskapsdepartementet"]


def test_a_mark_beside_the_heading_is_not_part_of_the_tabs_title(found):
    assert all("Lisens ikke bekreftet" not in row["title"] and "Ikke validert" not in row["title"] for row in found.values() if "title" in row)


def test_the_content_area_is_named_by_the_heading_and_is_no_live_region(found):
    for view in VIEWS:
        assert found[view]["live"] is None and found[view]["named"] == found[view]["h1"][0], view
    assert 'aria-live' not in (SRC / "page.html").read_text("utf-8").split('<main id="view"')[1].split(">")[0]


def test_focus_stands_on_the_content_after_a_change_of_view_and_not_on_the_front_page(found):
    assert found[""]["focus"] != "view"
    assert {view for view in VIEWS if view not in ("", "finnes-ikke") and found[view]["focus"] != "view"} == set()


def test_the_search_field_keeps_the_words_on_the_search_page_and_is_emptied_on_another(found):
    walk = found["__walk"]
    assert walk["before"]["q"] == "barnehage*" and "treff på «barnehage*»" in walk["before"]["title"]
    assert walk["after"] == {"q": "", "title": "Bidra til Forvaltningstvilling Norge – Forvaltningstvilling Norge"} and walk["home"] == SITE
    assert walk["anchor"] == {"q": "", "title": SITE}   # a place on the front page shows the front page
    assert walk["about"] == {"q": "", "title": "Hvor opplysningene kommer fra – Forvaltningstvilling Norge"}
    assert walk["form"]["q"] == "barnehage*" and "treff på «barnehage*»" in walk["form"]["h1"]   # the form lies under the search, which is still shown


def test_the_waiting_line_is_a_status_and_a_failure_is_an_alert():
    assert 'show(el("p", { class: "soft", role: "status" }, "Henter …"));' in ROUTER
    fail = (SRC / "core.js").read_text("utf-8").split("function fail(error) {")[1].split("\n}")[0]
    assert '"Vi fikk ikke hentet siden" : "Det gikk ikke"' in fail and 'el("p", { class: "error", role: "alert" }' in fail and ": error.message)" in fail


def test_a_report_names_the_page_where_the_reader_pressed_si_fra(found):
    """The link to the form changes the address to #feedback, and that address was what the report carried."""
    sent = [(report["page"], report["view"]) for report in found["__walk"]["sent"]]
    assert [page for page, _ in sent] == ["#bidra", "#om-dataene", "#lover", "#utforsk"]
    assert sent[3][1] == "Tvillingen" and all(view for _, view in sent) and sent[0][1] != sent[2][1]
    assert found["__walk"]["sent"][2]["area"] == found["__walk"]["sent"][0]["area"] == ""
