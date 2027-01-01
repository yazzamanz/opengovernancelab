"""The countdown and the code before the portal opens (ogl_publish.testgate): off it leaves no trace, on it asks once and leads to where the link went."""

from __future__ import annotations

import functools
import html
import json
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish import testgate
from test_portal_first_visit import CHROME, Quiet, needs_chrome

FOLDER = Path(__file__).resolve().parents[1] / "site" / "velkommen"
PAGE = '<!doctype html>\n<html lang="nb">\n<head>\n<meta charset="utf-8">\n<title>portal</title></head><body>the portal</body></html>'
NAMES = ("index.html", "tvilling/index.html", "tvilling/en.html")


def made(tmp: Path, **changed) -> tuple[Path, bool]:
    folder, out = tmp / "velkommen", tmp / "dist"
    folder.mkdir()
    for name in ("page.html", "on.html"):
        (folder / name).write_text((FOLDER / name).read_text("utf-8"), "utf-8")
    given = {"on": True, "opens": "2099-01-19T09:00:00+01:00", "code_sha256": testgate.code_hash("Prøve 1"), "hosts": ["127.0.0.1"], **changed}
    (folder / "settings.json").write_text(json.dumps(given), "utf-8")
    (out / "tvilling").mkdir(parents=True)
    for name in NAMES:
        (out / name).write_text(PAGE.replace('utf-8">', 'utf-8" />') if "tvilling" in name else PAGE, "utf-8")
    return out, testgate.write(out, folder)


def test_the_settings_in_the_repository_can_be_used():
    assert testgate.settings(FOLDER)["hosts"] == ["forvaltningstvilling.no", "www.forvaltningstvilling.no"]


def test_switched_off_the_pages_are_as_they_were_and_the_address_leads_on(tmp_path: Path):
    out, on = made(tmp_path, on=False)
    assert not on and all("velkommen" not in (out / name).read_text("utf-8") for name in NAMES)
    page = (out / "velkommen" / "index.html").read_text("utf-8")
    assert "location.replace(to)" in page and not re.search(r"2099|januar|kode", page)


def test_switched_on_it_stands_first_in_the_three_pages_and_says_when(tmp_path: Path):
    out, on = made(tmp_path)
    assert on
    for name in NAMES:
        assert re.search(r'<head>\n<meta charset="utf-8"( /)?>\n<script>\n\(\(\) => \{\n  const gate = \{"on": true', (out / name).read_text("utf-8")), name
    page = (out / "velkommen" / "index.html").read_text("utf-8")
    assert "Vi åpner mandag 19. januar 2099 kl. 09.00" in page and "__" not in page
    assert "Koden holder ingenting hemmelig" in page and "/#personvern" in page and "/les/index.html" in page


@pytest.mark.parametrize("wrong", [{"on": "false"}, {"opens": "2027-01-19T09:00:00"}, {"code_sha256": "NORGE"}, {"hosts": []}, {"more": 1}])
def test_half_set_settings_stop_the_build(tmp_path: Path, wrong: dict):
    with pytest.raises(testgate.TestGateError):
        made(tmp_path, **wrong)


def test_a_code_is_the_same_however_it_is_typed():
    assert len({testgate.code_hash(code) for code in ("Blå bil 7", "BLÅ-BIL-7", " blåbil7 ")}) == 1
    with pytest.raises(testgate.TestGateError):
        testgate.code_hash(" - ")


RUN = """<!doctype html><meta charset="utf-8"><pre id="out"></pre><iframe id="f"></iframe><script>
const f = document.getElementById("f"), wait = ms => new Promise(r => setTimeout(r, ms)), out = {};
const at = () => { const l = f.contentWindow.location; return l.pathname + l.search + l.hash; };
const go = async to => { f.src = "about:blank"; await wait(200); f.src = to; await wait(1200); return at(); };
const type = async code => { const d = f.contentDocument; d.getElementById("code").value = code; d.getElementById("form").requestSubmit(); await wait(800); };
const link = "/?x=1#kommune/4032";
(async () => {
  out.driven = navigator.webdriver;
  out.asked = await go(link);
  out.shown = [...f.contentDocument.querySelectorAll("#clock, #form")].every(e => !e.hidden) && Number(f.contentDocument.getElementById("d").textContent) > 1000;
  await type("feil"); out.wrong = [at() === out.asked, f.contentDocument.getElementById("says").textContent];
  await type("prøve-1"); out.right = at();
  out.again = await go("/tvilling/#lover");
  localStorage.clear();
  out.privacy = await go("/#personvern"); f.contentWindow.location.hash = "#lover"; await wait(1000); out.from_privacy = at();
  out.open_view_in_link = [await go("/?kode=pr%C3%B8ve1#feedback"), localStorage.length]; localStorage.clear();
  out.surface = await go("/tvilling/#personvern");
  out.in_link = await go("/tvilling/en.html?kode=Pr%C3%B8ve%201#kart");
  out.in_link_known = await go("/?kode=Pr%C3%B8ve1#kommune/4032");
  localStorage.clear();
  out.elsewhere = await go("/velkommen/#kode=pr%C3%B8ve1&til=" + encodeURIComponent("//example.org/x"));
  document.getElementById("out").textContent = JSON.stringify(out);
})().catch(e => { document.getElementById("out").textContent = JSON.stringify({ error: String(e) }); });
</script>"""


@needs_chrome
def test_in_a_browser_it_asks_once_and_leads_to_where_the_link_went(tmp_path: Path):
    out, _ = made(tmp_path)
    (out / "run.html").write_text(RUN, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(out)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--disable-blink-features=AutomationControlled", f"--user-data-dir={tmp_path / 'chrome'}",
                               "--virtual-time-budget=60000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = json.loads(html.unescape(re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)[1]))
    assert "error" not in found and not found["driven"], found
    assert found["asked"] == "/velkommen/#til=%2F%3Fx%3D1%23kommune%2F4032" and found["shown"]
    assert found["wrong"] == [True, "Koden stemmer ikke. Se om du har skrevet den riktig."]
    assert found["right"] == "/?x=1#kommune/4032" and found["again"] == "/tvilling/#lover"
    assert found["privacy"] == "/#personvern" and found["from_privacy"] == "/velkommen/#til=%2F%23lover"
    assert found["open_view_in_link"] == ["/#feedback", 1]
    assert found["surface"].startswith("/velkommen/")
    assert found["in_link"] == "/tvilling/en.html#kart" and found["in_link_known"] == "/#kommune/4032"
    assert found["elsewhere"] == "/"


def test_the_testers_are_told_which_button_to_use_and_it_is_large_while_the_code_is_asked_for():
    """The owner, 1 January 2027: a large, clear button that says «Rapporter feil og ideer», and the page with the code tells the testers to use it."""
    site, name = FOLDER.parent, "Rapporter feil og ideer"
    page = (FOLDER / "page.html").read_text("utf-8")
    assert f"Bruk alltid den gule knappen «{name}»" in page and re.search(rf'<a href="/#feedback">.+?</svg>{name}</a>', page) and "feedback" in testgate.OPEN_VIEWS
    surface, sheet = (site / "tvilling/src/om.js").read_text("utf-8"), (site / "tvilling/src/stil-meny.css").read_text("utf-8")
    assert f'const REPORT = () => (window.testPeriod ? "{name}" : "Tilbakemelding");' in surface and surface.count("REPORT()") == 2
    assert 'class: window.testPeriod ? "big" : null,' in surface and "#top #fbb.big span {\n  display: block;" in sheet   # its words are never hidden
    assert json.loads((site / "tvilling/en/words.json").read_text("utf-8"))["text"][name] == "Report errors and ideas"
    portal = (site / "portal/src/share.js").read_text("utf-8")
    assert f'if (window.testPeriod) {{\n  const go = el("a", {{ href: "#feedback", class: "report-big" }}, "{name}");' in portal
