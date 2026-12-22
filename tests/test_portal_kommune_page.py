"""The kommune page (issue #303): the kommune is chosen first, the areas with accounts stand as one table, the lists of
services are folded, and the kommuneleder's banner stands only when that role is chosen.

A small build is exported and opened in Chrome without a window; ``tests/portal_kommune.html`` loads the page.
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

from test_care_projection import built  # noqa: F401
from test_portal_layout import CHROME, Quiet

ROOT = Path(__file__).resolve().parents[1]
LAB = (ROOT / "site" / "portal" / "src" / "lab.js").read_text("utf-8")
pytestmark = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")


@pytest.fixture(scope="module")
def page(tmp_path_factory, built) -> dict:  # noqa: F811
    tmp = tmp_path_factory.mktemp("kommune")
    database = load(built[0].write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_kommune.html", tmp / "dist" / "kommune.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}",
                               "--virtual-time-budget=120000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/kommune.html"], capture_output=True, text=True, timeout=180)
    finally:
        server.shutdown()
        server.server_close()
    got = re.search(r'<pre id="found">(.*?)</pre>', done.stdout, re.S)
    assert got and got.group(1), done.stderr[-2000:]
    found = json.loads(html.unescape(got.group(1)))
    assert "error" not in found, found.get("error")
    return found


def test_the_page_can_be_made_with_no_kommune_and_with_one(page):
    assert page["all"]["alert"] is None and page["one"]["alert"] is None
    assert len(page["all"]["h1"]) == 1 and len(page["one"]["h1"]) == 1 and page["one"]["h1"][0].endswith(": hva må kommunen levere, hvordan og hvorfor?")


def test_the_kommune_is_chosen_first_in_a_field_with_the_names_as_suggestions(page):
    for view in ("all", "one"):
        pick = page[view]["pick"]
        assert pick["tag"] == "input" and pick["list"] == "kommune-navn" and len(pick["names"]) >= 2 and pick["names"] == sorted(pick["names"], key=str.casefold)
        assert page[view]["order"][0] == "picker", page[view]["order"]
    assert page["all"]["pick"]["label"] == "Velg kommune" and page["all"]["pick"]["value"] == ""
    assert page["one"]["pick"]["label"] == "Bytt kommune" and page["one"]["h1"][0].startswith(page["one"]["pick"]["value"] + ":")


def test_a_name_that_is_no_kommunes_stays_on_the_page_and_says_so(page):
    assert "Ingen kommune i dataene heter «Atlantis»" in page["unknown"]["status"] and page["unknown"]["hash"] == "#kommune/0301"


def test_a_kommunes_name_written_in_any_case_opens_that_kommune(page):
    other = page["other"]
    assert other["hash"].startswith("#kommune/") and other["hash"] != "#kommune/0301" and other["h1"][0].startswith(other["name"] + ":")


def test_the_areas_with_accounts_are_one_table_before_the_services(page):
    one = page["one"]
    assert one["order"].index("accounts") < one["order"].index("services")
    assert one["heads"] == ["Tjenesteområde", "Linje i regnskapet", "Netto", "Andel av kommunens netto", "Brukere", "Av brutto"]
    assert page["all"]["heads"] == ["Tjenesteområde", "Linje i regnskapet", "Netto", "Brukere"], "the share and the split are the kommune's own figures"
    assert one["rows"] and all(len(r) == 6 for r in one["rows"])
    assert all(link.startswith("#service-area-kommune/") and link.endswith("/0301") for link in one["rowLinks"]), "a row leads to the kommune's own sheet"
    assert all(link.startswith("#service-area/") for link in page["all"]["rowLinks"])
    assert "Tallene er SSBs" in one["caption"]


def test_the_table_makes_no_claim_about_savings_and_says_the_order_is_the_readers(page):
    said = page["one"]["said"]
    assert "Rekkefølgen er din egen" in said and "Tallene sier ikke hva loven krever" in said
    assert "innsparing" not in said.lower() and "spare" not in said.lower()


def test_every_list_of_services_is_folded_with_its_count(page):
    folds = page["one"]["folds"]
    assert folds and all(not opened for _, opened in folds), "a list of services stands open"
    assert folds[0][0] == "Slik er listen laget, og hva som mangler"
    assert all(re.search(r" \(\d+\)$", words) for words, _ in folds[1:]), [w for w, _ in folds]


def test_the_banner_of_the_workspace_stands_only_when_the_role_is_chosen(page):
    assert page["all"]["banner"] is False and page["one"]["banner"] is False
    assert page["role"]["banner"] is True and len(page["role"]["h1"]) == 1


def test_the_picker_is_wired_through_the_page_and_the_old_list_of_costs_is_gone():
    assert 'picker.addEventListener("submit"' in LAB and 'pick.addEventListener("change", choose)' in LAB
    assert "const money = " not in LAB, "the list of costs per area is replaced by the table"
