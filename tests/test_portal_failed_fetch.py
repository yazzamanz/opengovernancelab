"""A request that did not get through is told as that, and never as "not in the data" (issue #449, AGENTS.md rule 5).

A small build is exported and used in Chrome while the server answers 502 for some files. No network.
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

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
needs_chrome = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to use the page")
MISSING = ("har ingen høringer", "ikke i data", "ikke teksten til denne", "Ingen forskrift", "Ingen paragraf")


class Failing(Quiet):
    part = "none"

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def answer(self, usual) -> None:
        if self.path.startswith("/__fail/"):
            Failing.part = self.path.removeprefix("/__fail/")
            self.send_response(204)
            self.end_headers()
        elif Failing.part in self.path:
            self.send_error(502)
        else:
            usual()

    def do_GET(self) -> None:
        self.answer(super().do_GET)

    def do_HEAD(self) -> None:
        self.answer(super().do_HEAD)


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("failed")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_failed_fetch_run.html", tmp / "dist" / "run.html")
    Failing.part = "none"
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Failing, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}",
                               "--virtual-time-budget=90000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out["error"]
    return out


@needs_chrome
def test_a_service_page_says_that_the_law_text_was_not_fetched_and_a_new_try_shows_it(used):
    quote = used["type"]["quote"]
    assert "Vi fikk ikke hentet lovteksten akkurat nå. Det betyr ikke at noe mangler." in quote and "Prøv igjen" in quote and used["type"]["alert"]
    assert not [words for words in MISSING if words in quote]
    assert "Vi fikk ikke hentet" not in used["typeAgain"] and "gitt med hjemmel i denne paragrafen" in used["typeAgain"]


@needs_chrome
def test_a_build_basis_that_was_not_fetched_is_never_told_as_a_service_without_one(used):
    assert "Vi fikk ikke hentet grunnlaget for å bygge tjenesten akkurat nå." in used["basis"] and "Lovteksten i disse paragrafene" in used["basis"]
    assert "Grunnlag for å bygge tjenesten" not in used["basis"] and "Grunnlag for å bygge tjenesten" in used["basisAgain"]


@needs_chrome
@pytest.mark.parametrize("page", ["section", "build", "hearings", "kommune"])
def test_a_page_that_could_not_be_fetched_says_so_and_a_new_try_shows_it(used, page):
    assert used[page].startswith("Vi fikk ikke hentet siden") and "Det betyr ikke at opplysningene mangler." in used[page]
    assert not [words for words in MISSING if words in used[page]]
    assert used[page + "Again"] and "fikk ikke" not in used[page + "Again"]


@needs_chrome
def test_a_citation_that_could_not_be_looked_up_says_so_beside_the_word_hits_and_a_new_try_finds_it(used):
    assert "Vi fikk ikke hentet paragrafen du søkte etter akkurat nå." in used["cite"]["view"] and used["cite"]["heading"].endswith("«prøveloven § 1»")
    assert "ikke i dataene våre" not in used["cite"]["view"]
    assert used["citeAgain"].startswith("Gå til Prøveloven § 1")


@needs_chrome
def test_what_is_truly_not_there_is_still_said_plainly_and_without_a_new_try(used):
    assert used["gone"].startswith("Det gikk ikke") and "Prøv igjen" not in used["gone"] and "fikk ikke hentet" not in used["gone"]


def test_no_view_turns_a_failed_request_into_nothing_there():
    """Only pages that say nothing about the data, or a block that is then left out, may let a failure pass in silence."""
    silent = {(p.name, line.strip()[:60]) for p in SRC.glob("*.js") for line in p.read_text("utf-8").splitlines() if re.search(r"catch\(\(\) => (null|\[\]|\{\}|\(\{)", line)}
    # The button that finds the reader's kommune from the place: without the map it is not shown, and nothing is said about the data.
    place = {("kommune.js", 'if (navigator.geolocation && window.isSecureContext) fetch("data/kommunegrenser.json"'[:60]), ("lab.js", "if (!home && !asked) placeAllowed().then(yes => { if (yes && picker.isConnected)"[:60])}
    assert place <= silent
    # The link to the whole link check: without the names of its parts the link says that it opens the list of them (issue #1056).
    listed = {("front.js", 'const linkCheck = links ? await file("link_status.json").catch(() => null) : null;'[:60])}
    assert listed <= silent
    # teller.js: the page then says that the counts could not be read ("Tallene kunne ikke hentes nå").
    # floor_view.js: the link to the case in Lovlab is then left out.
    assert {name for name, _ in silent - place - listed} == {"share.js", "accessibility.js", "privacy.js", "about.js", "built.js", "explorer.js", "teller.js", "floor_view.js"}, silent


def test_the_labs_list_of_kommuner_tells_only_a_lost_request_as_lost():
    lab = (SRC / "lab.js").read_text("utf-8")
    assert "lost = Boolean(error && error.failed);" in lab and 'lost ? "Hele landet (vi fikk ikke hentet kommunene)" : "Hele landet"' in lab


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the reader")
@pytest.mark.parametrize("status, body, lost", [(404, "<html>", False), (404, '{"error": {"message": "Finnes ikke"}}', False), (502, "<html>", True), (200, "<html>", True)])
def test_the_api_reader_tells_a_404_from_a_request_that_was_lost(status, body, lost):
    script = ('const vm = require("vm"), fs = require("fs"); const [file, status, body] = process.argv.slice(1);'
              'const c = vm.createContext({ setTimeout: run => run(), URLSearchParams, console, module: { exports: {} }, fetch: async () => ({ ok: status === "200", status: Number(status), statusText: "", json: async () => JSON.parse(body) }) });'
              'vm.runInContext(fs.readFileSync(file, "utf8"), c); c.module.exports.serverApi("/x").then(() => console.log("ok"), e => console.log(JSON.stringify([Boolean(e.failed), e.message])));')
    done = subprocess.run(["node", "-e", script, str(ROOT / "site" / "portal" / "reader.js"), str(status), body], capture_output=True, text=True, check=True)
    failed, message = json.loads(done.stdout)
    assert failed is lost and message


def test_a_regulations_legal_basis_is_told_in_everyday_words():
    for path in SRC.glob("*.js"):
        assert "i hodet" not in path.read_text("utf-8"), path.name
