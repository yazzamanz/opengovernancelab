"""The kommune page: the choice first and remembered, the accounts as a table, and a field that finds a service (issue #303).

A small build is exported and used in Chrome (``portal_kommune_run.html``); what a reader's words find is run in node. No network.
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

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_portal_layout import CHROME, Quiet
from test_publish import make_build
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "site" / "portal" / "src" / "lab.js"
needs_chrome = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to use the page")


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("kommune")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_kommune_run.html", tmp / "dist" / "run.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}",
                               "--virtual-time-budget=60000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out["error"]
    return out


@needs_chrome
def test_the_choice_of_kommune_stands_first_and_the_groups_are_folded(used: dict):
    start = used["start"]
    assert start["first"] and start["names"] == ["Alstahaug", "Oslo"] and start["h1"].startswith("Hva må en kommune levere")
    assert start["hash"] == "#kommune" and not start["banner"]   # no role is chosen, so no role's banner
    assert start["groups"] == [{"head": "Prøving (1)", "open": False, "shown": ["Prøving for barn"]}, {"head": "Andre tjenester (1)", "open": False, "shown": ["Eldre prøving"]}]


@needs_chrome
def test_the_tile_for_the_services_is_in_plain_words_and_still_says_it_is_a_draft(used: dict):
    """The owner's rule: no project jargon. "Lest ut av" says how the list was made, and "pålegger" claims more than an
    unvalidated list can carry (AGENTS.md rule 5)."""
    (tile,) = [t for t in used["start"]["tiles"] if t.startswith("Tjenester")]
    assert tile.startswith("Tjenester knyttet til lovene") and "utkast, ikke validert" in tile
    assert "lest ut av" not in tile.lower() and "pålegger" not in tile.lower()


@needs_chrome
def test_a_kommune_is_found_by_the_start_of_its_name_and_an_unknown_name_is_said(used: dict):
    assert used["unknown"] == "Fant ikke én kommune med det navnet. Velg et navn fra listen."
    assert used["oslo"]["hash"] == "#kommune/0301"


@needs_chrome
def test_the_accounts_are_one_table_with_a_row_for_each_line_and_a_dash_for_what_is_not_given(used: dict):
    assert used["together"]["heads"] == ["Tjenesteområde", "Netto", "Brukere", "Se mer"] and len(used["together"]["rows"]) == 2
    oslo = used["oslo"]
    assert oslo["heads"] == ["Tjenesteområde", "Netto", "Andel av netto driftsutgifter", "Brukere", "Av brutto driftsutgifter", "Se mer"]
    assert [r[0] for r in oslo["rows"]] == ["PrøvingPrøving, med lokaler", "PrøvingAnnen prøving"]
    assert [r[2] for r in oslo["rows"]] == ["14,7 %", "14,7 %"] and [r[3] for r in oslo["rows"]] == ["30", "–"]
    assert oslo["link"] == "#service-area-kommune/service_area%3Aproving/0301"


@needs_chrome
def test_the_kommune_is_remembered_until_the_reader_asks_for_all(used: dict):
    assert used["remembered"] == "#kommune/0301"   # opened from the menu, with no kommune in the address
    assert not used["forgotten"]


@needs_chrome
def test_the_field_opens_the_groups_with_a_hit_and_says_when_there_is_none(used: dict):
    assert used["byName"] == {"groups": [{"head": "Andre tjenester (1)", "open": True, "shown": ["Eldre prøving"]}], "says": "1 av 2 tjenester"}
    assert [g["shown"] for g in used["bySection"]] == [["Prøving for barn"]]
    assert used["none"] == {"groups": [], "says": "0 av 2 tjenester", "link": "#search/section/romferd"}
    assert used["emptied"] == used["start"]["groups"]


@needs_chrome
def test_the_banner_is_the_kommuneleders_own(used: dict):
    assert used["banner"] == "Kommuneleder · arbeidsflate"


@needs_chrome
def test_the_roles_are_buttons_on_the_start_page_and_the_same_choice_as_in_the_header(used: dict):
    """The owner did not find the roles on a phone, where "Vis som" lies behind "Meny" (22 Dec 2026)."""
    roles = used["roles"]
    assert roles["names"] == ["Alle", "Kommuneleder", "Utreder", "Høringsinstans", "Stortingsrådgiver", "Næringsrådgiver", "Kommunejurist", "Skjemaeier"] and roles["before"]
    assert roles["start"]["pressed"] == ["Alle"] and roles["start"]["header"] == "" and roles["start"]["banner"] is None
    assert roles["chosen"] == {"pressed": ["Kommuneleder"], "header": "kommuneleder", "focus": "rolle-kommuneleder", "banner": "Kommuneleder · arbeidsflate"}


@needs_chrome
def test_an_areas_kommuner_are_the_shared_table_ordered_by_name(used: dict):
    area = used["area"]
    assert area["heads"][:3] == ["Kommune", "Netto", "Andel av netto driftsutgifter"] and [r[0] for r in area["rows"]] == ["Alstahaug", "Oslo"]
    assert area["rows"][0][3:5] == ["–", "–"] and area["rows"][1][3] == "30"   # SSB gives no users for Alstahaug, and that is not a zero
    assert area["link"] == "#service-area-kommune/service_area%3Aproving/1820"


BASIS = {"in_build": 1, "document_short_title": "Barnevernsloven – bvl.", "document_title": "Lov om barnevern"}
CARE = {"label": "Barneverntjeneste", "recipients": "Barn under 18 år", "area_label": "Barnevern",
        "legal_basis": [{**BASIS, "section_number": "1-6"}, {**BASIS, "section_number": "15-2"}, {"in_build": 1, "document_title": "Lov om noe annet", "document_short_title": None, "section_number": "16"}]}


@needs_node
def test_words_find_a_service_by_its_name_or_by_one_section_it_is_read_from(tmp_path: Path):
    source = LAB.read_text("utf-8")
    helpers = source[source.index("function serviceFinds"):source.index("// Without a code the page opens")]
    asked = {"barnevern": True, "barn 18": True, "barnevernsloven § 1-6": True, "bvl. § 15-2": True, "barnevernsloven § 15": True, "§ 1": True,
             "barnevernsloven § 16": False, "§ 5": False, "barnevernsloven 1-5": False, "barnehage": False, "": True}
    kommuner = [{"code": "1", "name": "Os"}, {"code": "2", "name": "Oslo"}, {"code": "3", "name": "Osen"}, {"code": "4", "name": "Våler (Østfold)"}, {"code": "5", "name": "Våler (Innlandet)"}]
    named = {"os": "1", "OSLO ": "2", "ose": "3", "o": None, "våler": None, "våler (ø": "4", "": None}
    script = (f"{helpers}\nconst t = {json.dumps(CARE)}, k = {json.dumps(kommuner)};\n"
              f"process.stdout.write(JSON.stringify([{json.dumps(list(asked))}.map(w => serviceFinds(t, w)), {json.dumps(list(named))}.map(w => (kommuneNamed(k, w) || {{ code: null }}).code)]));")
    (tmp_path / "run.js").write_text(script, "utf-8")
    done = subprocess.run([shutil.which("node"), str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    found, codes = json.loads(done.stdout)
    assert dict(zip(asked, found)) == asked and dict(zip(named, codes)) == named


def test_a_lower_figure_is_never_called_a_saving_and_nothing_is_ranked():
    view = LAB.read_text("utf-8")
    view = view[view.index("async function kommuneView"):].lower()
    for word in ("innspar", "besparelse", "billigst", "dyrest", "rangert"):
        assert word not in view
