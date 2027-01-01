"""The one search bar with suggestions, and the menu "Område" beside it, used with the keyboard in a browser. No network."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)

# A stand-in for reader.js: it answers what the bar asks for and notes the asking.
API = """<script>
window.asked = []; window.down = false;
const LAWS = [["law:3", "law", "Lov om endringer i prøveloven", "Endringslov til prøveloven", "in_force"], ["law:2", "law", "Lov om prøving (prøveloven)", "Prøveloven", "not_in_force"], ["law:1", "law", "Lov om prøving (prøveloven)", "Prøveloven – prl", "in_force"]];
async function api(path, params) {
  asked.push(path); const of = data => ({ data, build: {}, provenance: [], caveats: [], caveats_nb: [], caveats_nb_short: [], page: { next_after: null } });
  if (down) { const e = new Error("nede"); e.failed = true; throw e; }
  if (path === "/search") return of(params.in !== "document" ? [] : LAWS.filter(l => /^pr/.test(params.q)).map(([id, kind, title, short_title, in_force_state]) => ({ id, kind, title, short_title, in_force_state })));
  if (path === "/service-types") return of([{ id: "service_type:prove", label: "Prøving for barn", recipients: "Barn" }]);
  if (path === "/service-areas") return of([{ id: "a", label: "Prøving", cost_lines: [1] }]);
  if (path === "/service-areas/a/kommuner") return of([{ region_code: "4032", region_name: "Fyresdal" }]);
  if (path === "/cite") return of({ documents: [{}], sections: [{ id: "section:1:7", number: "7", title: "Prøve", document_id: "law:1", document_title: "Lov", document_short_title: "Prøveloven – prl", document_in_force_state: "in_force" }] });
  throw new Error("not there");
}
</script>"""
RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms));
const frame = document.createElement("iframe"); frame.style.cssText = "width:1300px;height:900px"; frame.src = "index.html"; document.body.append(frame);
frame.addEventListener("load", async () => {
  await wait(300); const d = frame.contentDocument, w = frame.contentWindow, out = {}, q = d.getElementById("q"), role = d.getElementById("vis-som"), menu = d.getElementById("rolle-meny");
  frame.focus(); w.focus();
  const press = key => d.activeElement.dispatchEvent(new w.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
  const type = async words => { q.focus(); q.value = words; q.dispatchEvent(new w.Event("input")); await wait(400); };
  const list = () => ({ open: q.getAttribute("aria-expanded"), lines: [...d.querySelectorAll("#q-forslag [role=option]")].map(o => o.textContent), foot: d.querySelector("#search .suggest > p").textContent, chosen: (d.getElementById(q.getAttribute("aria-activedescendant")) || {}).textContent || null });
  // The front page fetches its small picture when the browser is idle, at any time in its first three seconds (front_pyramid.js).
  // That request is the page's and not the bar's, so it is left out here; everything else asked for after focus still counts (issue #1584).
  w.asked.length = 0; q.focus(); await wait(200); out.empty = { ...list(), asked: w.asked.filter(path => path !== "/pyramid-picture") };
  await type("prøvel"); out.laws = list();
  press("ArrowDown"); out.down = list().chosen; press("ArrowUp"); out.up = list().chosen; press("ArrowUp"); out.last = list().chosen;
  press("Escape"); out.escape = [list().open, q.value];
  await type("Fyresdal"); out.kommune = list(); press("ArrowDown"); press("Enter"); await wait(300); out.went = w.location.hash;
  await type("prøveloven § 7"); out.cite = list();
  await type("prøving"); d.getElementById("search").requestSubmit(); await wait(400); out.searched = { hash: w.location.hash, open: q.getAttribute("aria-expanded"), says: d.getElementById("view").textContent.slice(0, 300), kinds: [...d.querySelectorAll(".searchkinds a")].map(a => a.textContent + (a.getAttribute("aria-current") ? "*" : "")), heads: [...d.querySelectorAll("#view h2")].map(h => h.textContent) };
  w.down = true; await type("prøveforskrift"); out.lost = list(); w.down = false;
  await type("<img src=x onerror=alert(1)>"); out.markup = d.querySelectorAll("#search img").length;
  d.querySelector("#search .clear").click(); out.cleared = [q.value, d.activeElement.id];
  // the menu "Område"
  out.role = [role.textContent, role.getAttribute("aria-label")];
  role.focus(); role.click(); out.roles = [...menu.querySelectorAll("button")].map(b => b.textContent + (b.getAttribute("aria-checked") === "true" ? "*" : "") + (b.querySelector("svg path") ? "" : " no icon")); out.first = d.activeElement.textContent;
  press("ArrowDown"); press("Escape"); out.closed = [menu.hidden, d.activeElement.id, role.value];
  role.click(); press("k"); press("k"); press("ArrowDown"); press("ArrowUp"); d.activeElement.click(); await wait(300);
  out.picked = { value: role.value, label: role.getAttribute("aria-label"), words: role.textContent, hidden: menu.hidden, hash: w.location.hash, kept: w.localStorage.getItem("lovgraf.rolle"), focus: d.activeElement.id };
  role.click(); menu.children[0].click(); await wait(300); out.all = [role.value, role.textContent, w.localStorage.getItem("lovgraf.rolle") || ""];
  document.getElementById("out").textContent = JSON.stringify(out);
});
</script>
"""


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to use the search bar")
        pytest.skip("Chrome or Chromium is needed to use the search bar")
    tmp = tmp_path_factory.mktemp("bar")
    (tmp / "index.html").write_text(join(SRC).replace('<script src="reader.js"></script>', API), "utf-8")
    (tmp / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", "--window-size=1400,1000", f"--user-data-dir={tmp / 'profile'}",
                           "--virtual-time-budget=30000", "--dump-dom", (tmp / "run.html").as_uri()], capture_output=True, text=True, encoding="utf-8", timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(found.group(1).replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))


def test_nothing_is_fetched_before_a_letter_is_typed(used):
    assert used["empty"]["asked"] == [] and used["empty"]["open"] == "false" and used["empty"]["lines"] == []


def test_the_law_in_force_stands_first_then_the_one_that_waits_then_the_act_that_amends(used):
    assert used["laws"]["open"] == "true"
    assert used["laws"]["lines"] == ["Prøveloven Lov", "Prøveloven Lov · Vedtatt, ikke i kraft", "Endringslov til prøveloven Lov", "Søk i alt etter «prøvel»"]


def test_the_arrow_keys_choose_and_past_the_ends_the_reader_is_back_in_the_field(used):
    assert used["down"] == "Prøveloven Lov" and used["up"] is None and used["last"] == "Søk i alt etter «prøvel»"
    assert used["escape"] == ["false", "prøvel"]   # Escape closes the list and leaves the words


def test_a_kommune_and_a_citation_are_one_press_away(used):
    assert used["kommune"]["lines"][0] == "Fyresdal" and used["went"] == "#kommune/4032"
    assert used["cite"]["lines"] == ["Prøveloven § 7 Prøve", "Søk i alt etter «prøveloven § 7»"]


def test_enter_searches_everything_and_the_page_offers_the_narrower_searches(used):
    assert used["searched"]["hash"] == "#search/alt/pr%C3%B8ving" and used["searched"]["open"] == "false"
    assert used["searched"]["kinds"] == ["Alt*", "Navn på lover og forskrifter", "Lovteksten"], used["searched"]["says"]
    assert {"Tjenester", "Lover og forskrifter"} <= set(used["searched"]["heads"])


def test_suggestions_that_could_not_be_fetched_are_told_as_that_and_the_search_is_still_offered(used):
    assert used["lost"]["lines"][-1] == "Søk i alt etter «prøveforskrift»" and used["lost"]["foot"].startswith("Vi fikk ikke hentet alle forslagene.")


def test_what_is_typed_is_text_and_the_cross_empties_the_field(used):
    assert used["markup"] == 0 and used["cleared"] == ["", "q"]


def test_the_role_is_a_button_with_an_icon_that_opens_a_menu_of_all_roles(used):
    assert used["role"] == ["Område", "Område: alle"]
    assert used["roles"] == ["Alle*", "Kommunalledelse", "Kommunalpolitikk", "Juss og internkontroll", "Stortingspolitikk", "Statlig styring", "Regelutvikling", "Skjemaforvaltning", "Bedriftsledelse", "Næringsrådgivning", "Rettigheter og tjenester", "Demokrati og medbestemmelse"]
    assert used["first"] == "Alle" and used["closed"] == [True, "vis-som", ""]   # Escape chooses nothing


def test_one_press_chooses_the_role_and_the_bar_shows_it_and_alle_takes_it_away(used):
    assert used["picked"] == {"value": "folkevalgt", "label": "Område: Kommunalpolitikk", "words": "Kommunalpolitikk", "hidden": True, "hash": "#forside", "kept": "folkevalgt", "focus": "vis-som"}
    assert used["all"] == ["", "Område", ""]
