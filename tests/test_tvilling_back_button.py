"""The browser's Back button and the name of the page in the browser's tab, on /tvilling/ (issue #1300)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
BACK = (SRC / "tilbake.js").read_text("utf-8")

WALK = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), said = {};
  for (const [name, width] of [["phone", 390], ["wide", 1440]]) {
    const page = await browser.newPage({ viewport: { width, height: 700 } }), out = (said[name] = {});
    const now = () => page.evaluate(() => [location.hash, ["dlg", "omd"].filter((i) => $(i).open).concat($("rpro").hidden ? [] : "rpro", $("app").matches(".det") ? "det" : []).join("+"), history.state?.over || 0]);
    const act = async (how) => { await page.evaluate(how); await page.waitForTimeout(80); return now(); };
    const back = async () => { await page.goBack(); await page.waitForTimeout(80); return now(); };
    await page.goto(PAGE + "#tjenester");
    await act(() => { location.hash = "lover"; });
    out.row = await act(() => $("app").classList.add("det"));
    out.window = await act(() => $("dlg").showModal());
    out.back1 = await back();
    out.back2 = await back();
    if (name === "phone") out.back3 = await back();
    await act(() => { $("app").classList.remove("det"); location.hash = "lover"; });
    await act(() => $("dlg").showModal());
    out.lukk = await act(() => $("dlg").close());
    await act(() => ($("rpro").hidden = false));
    out.over = await act(() => $("dlg").showModal());
    out.law = await back();
    out.proto = await back();
    await act(() => $("omd").showModal());
    out.swapped = await act(() => { $("omd").close(); $("dlg").showModal(); });
    out.away = await act(() => { $("dlg").close(); location.hash = "kommune"; });
    out.home = await back();
    out.first = await back();
    await act(() => $("dlg").showModal());
    await page.reload(); await page.waitForTimeout(80);
    out.again = await now();
    await page.close();
  }
  console.log(JSON.stringify(said));
  await browser.close();
})();
"""


def test_back_closes_what_lies_over_the_page_before_it_leaves_the_page(tmp_path):
    if not shutil.which("node") or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    page = tmp_path / "back.html"
    page.write_text("""<!doctype html><body><div id=app><button id=dx>Lukk</button><section id=rpro hidden></section></div><dialog id=omd>Om</dialog><dialog id=dlg>En lov</dialog><script>
const $ = (id) => document.getElementById(id), protoShut = () => ($("rpro").hidden = true);
$("dx").onclick = () => $("app").classList.remove("det");
""" + BACK + """
overWatch.observe($("rpro"), { attributeFilter: ["hidden"] }); overStart();</script>""", "utf-8")
    done = run_node("const PAGE = " + json.dumps(page.as_uri()) + ";" + WALK, timeout=60)
    assert done.returncode == 0, done.stderr[-1500:]
    said = json.loads(done.stdout)
    phone, wide = said["phone"], said["wide"]
    assert phone["row"] == ["#lover", "det", 1] and phone["window"] == ["#lover", "dlg+det", 2]
    assert [phone[k] for k in ("back1", "back2", "back3")] == [["#lover", "det", 1], ["#lover", "", 0], ["#tjenester", "", 0]], "the window, then the details, then the surface before"
    assert wide["row"] == ["#lover", "det", 0], "beside the table the details lie over nothing"
    assert [wide[k][:2] for k in ("back1", "back2")] == [["#lover", "det"], ["#tjenester", "det"]]
    for one in said.values():
        assert one["lukk"] == ["#lover", "", 0], "«Lukk» and Esc take their own step back"
        assert one["over"] == ["#lover", "dlg+rpro", 2] and one["law"] == ["#lover", "rpro", 1] and one["proto"] == ["#lover", "", 0]
        assert one["swapped"] == ["#lover", "dlg", 1], "one window in place of another is one step"
        assert one["away"] == ["#kommune", "", 0] and one["home"] == ["#lover", "", 0] and one["first"] == ["#tjenester", "", 0], "no press of Back that does nothing"
        assert one["again"] == ["#tjenester", "", 0]


def test_every_surface_has_its_own_name_in_the_browsers_tab():
    if not shutil.which("node"):
        pytest.skip("no node")
    code = BACK[BACK.index("function titled() {"):]
    done = run_node("""let A; const asShown = (x) => x, NAV = { lover: "Lovverk", kommune: "Kommune", krav: "Kommune", min: "Kommune", tjenester: "Tjenester", "dep-kunnskaps": "Forvaltningen" }, navN = () => NAV[A.id],
  surfN = (id) => ({ lover: "Lover og forskrifter", kommune: "Alle kommuner", krav: "Krav fra staten", min: "Min kommune", tjenester: "Tjenester" })[id];
""" + code + """
console.log(JSON.stringify([{ id: "tvillingen" }, { id: "lover" }, { id: "kommune" }, { id: "krav" }, { id: "min" }, { id: "tjenester" }, { id: "dep-kunnskaps", dept: {}, name: "Kunnskapsdepartementet" }].map((a) => ((A = a), titled()))));""", timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    site = " – Forvaltningstvilling Norge"
    assert json.loads(done.stdout) == [site[3:], "Lover og forskrifter, Lovverk" + site, "Alle kommuner" + site, "Krav fra staten, Kommune" + site, "Min kommune" + site, "Tjenester" + site, "Kunnskapsdepartementet, Forvaltningen" + site]
    assert "document.title = titled();" in (SRC / "tilstand.js").read_text("utf-8")
    assert "overStart();" in (SRC / "om.js").read_text("utf-8") and 'overWatch.observe($("rpro"), { attributeFilter: ["hidden"] });' in (SRC / "reise-rom.js").read_text("utf-8")
