"""The full-screen Explore view on the portal (issue #185): what the page part must keep to.

The view's data is tested with the API and the reader (test_publish.py, test_portal_reader.py). These tests read the part
itself: that it is joined into the page and reached at #utforsk, that it asks nothing of another site, that its styles
cannot reach the rest of the page, and that the project's drafts are marked wherever the view shows or hands them on.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import page

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
JS = (SRC / "explore.js").read_text("utf-8")
PYRAMID = (SRC / "pyramid.js").read_text("utf-8")
CSS = (SRC / "explore.css").read_text("utf-8")
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)


def test_the_view_is_in_the_page_and_opens_at_its_own_address():
    joined = page(ROOT / "site" / "portal")
    assert "const exploreView" in joined and "#xp{" in joined.replace(" ", "")
    assert '<a href="tvilling/" data-menu="utforsk">Tvillingen</a>' in joined   # the name leads to the front page (issue #1327); #utforsk is the older picture
    assert 'if (name === "utforsk") { openTwin(args[0]); return; }' in joined and "{ exploreView.open(picture); return; }" in joined and "exploreView.close();" in joined
    # the part is defined before the router that calls it runs
    assert joined.index("const exploreView") < joined.index("function route()")


def test_the_view_reads_only_the_builds_own_answer_and_calls_no_other_site():
    assert 'api("/explore")' in JS
    assert "fetch(" not in JS and "XMLHttpRequest" not in JS and "sendBeacon" not in JS
    assert not re.search(r"https?://", JS + CSS) and "@import" not in CSS


def test_the_views_styles_stay_inside_it():
    body = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    for rule in re.findall(r"([^{}]+)\{", body):
        rule = rule.strip()
        if rule.startswith("@") or re.fullmatch(r"(from|to|[\d.]+%)", rule):
            continue
        for selector in re.sub(r":(is|not)\([^()]*(\([^()]*\)[^()]*)*\)", "", rule).split(","):
            assert selector.strip().startswith("#xp"), selector
    # its element ids are its own: none can be taken for one of the page's
    for key in re.findall(r'\bid: "([^"]+)"', JS) + re.findall(r'\$\("([^"]+)"\)', JS):
        assert key == "xp" or key.startswith(("xp-", "xpg-")) or re.fullmatch(r"[a-z]+", key), key


def test_the_view_builds_its_elements_and_never_writes_markup_from_a_string():
    assert "innerHTML" not in JS and "insertAdjacentHTML" not in JS and "outerHTML" not in JS and "DOMParser" not in JS
    assert "<h1" not in JS and 'el("h1"' in JS


def test_the_graph_is_gone_and_every_old_address_leads_to_the_pyramid():
    """The owner, 24 Dec 2026: "Remove the graph. The pyramid rules"."""
    assert 'const PARTS = [["utforsk", "Pyramide", "stage"], ["utforsk/budsjett", "Inntekter og utgifter", "rstage"], ["utforsk/tabell", "Søk og tabell", "table"]];' in JS
    assert "xp-graph" not in JS + CSS and "svg(" not in JS and 'localStorage.removeItem("lovgraf-utforsk-1")' in JS


def test_what_nobody_has_checked_says_so_in_the_table_and_in_what_is_handed_on():
    assert "r.marks()" in JS and '"Merknad", "Kilde", "Adresse"' in JS and "r.remarks" in JS   # copied and downloaded rows have the same columns
    assert '"utkast skrevet av KI (" + aiWrote([n])' in PYRAMID and '"koblet av KI" : "koblet av et program"' in PYRAMID and PYRAMID.count("madeBy(n)") == 2


def test_the_view_claims_nothing_it_does_not_have():
    words = re.sub(r'"aria-live"(: "\w+")?', "", JS).lower()  # the attribute that tells a screen reader to read a change is not a claim
    for claim in ("live", "sanntid", "synkronisert", "oppdateres løpende", "prototype"):
        assert not re.search(rf"\b{claim}\b", words), claim
    # the dates are Lovdata's, named as such, and a strip that could not be read says so
    assert '[["lover", dates.laws], ["forskrifter", dates.regulations]]' in JS and "ikke fra når filene ble lest" in JS
    assert "Vi fikk ikke hentet endringene akkurat nå." in JS and "Det gikk ikke å hente tabellen. " in JS


# Utforsk itself, opened on a small answer: the table is narrowed as a reader does it, and the addresses the graph had are tried.
RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const frame = document.createElement("iframe"); frame.style.cssText = "width:1200px;height:800px"; frame.src = "index.html#utforsk/tabell"; document.body.append(frame);
const wait = ms => new Promise(done => setTimeout(done, ms));
frame.addEventListener("load", async () => {
  await wait(1200);
  const d = frame.contentDocument, w = frame.contentWindow, out = {}, names = () => [...d.querySelectorAll("#xp-table tbody [data-go]")].map(b => b.textContent), said = () => d.getElementById("xp-said").textContent;
  const change = (id, set) => { const e = d.getElementById(id); set(e); e.dispatchEvent(new w.Event("change", { bubbles: true })); return names(); };
  out.all = names(); out.within = [["xp-pq", "xp-filters", "xp-tsort", "xp-tdir"].every(id => d.getElementById("xp-table").contains(d.getElementById(id))), d.querySelectorAll("#xp-table tbody tr").length];
  out.asof = [...d.querySelectorAll("#xp-asof span")].map(s => s.textContent);
  out.type = change("xp-ttype", e => { e.value = "Forskrift"; });
  out.cross = change("xp-tup", e => { e.value = "krysser"; }); out.crossAt = w.location.hash;
  change("xp-tup", e => { e.value = ""; }); change("xp-ttype", e => { e.value = ""; }); out.under = change("xp-tdown", e => { e.value = "1"; }); change("xp-tdown", e => { e.value = ""; });
  out.byName = change("xp-tsort", e => { e.value = "0"; }); d.getElementById("xp-tdir").click(); out.turned = [names(), d.querySelector("#xp-table thead th").getAttribute("aria-sort")];
  out.level = change("xp-tlevel", e => { e.value = "kommune"; });
  out.row = d.querySelector("#xp-table tbody tr").textContent;
  d.querySelector("#xp-table tbody [data-go]").click(); await wait(300);
  out.went = [w.location.hash, d.getElementById("xp-pname").textContent, d.getElementById("xp-ppanel").textContent, d.activeElement.id];
  out.side = [d.getElementById("xp-body").className, d.getElementById("xp-card").previousElementSibling.id, d.querySelector("#xp-ppanel .plead").nextElementSibling.id];
  d.querySelector("#xp-ppanel [data-pmore]").click(); await wait(100); out.window = [d.getElementById("xp-modal").className, d.getElementById("xp-mtitle").textContent]; d.getElementById("xp-mclose").click();
  out.lit = [said(), d.getElementById("xp-links").textContent, names()];
  w.history.back(); await wait(300); out.back = [w.location.hash, names().length];
  d.getElementById("xp-reset").click(); await wait(100); out.whole = [w.location.hash, names().length, said()];
  const q = d.getElementById("xp-pq"); q.value = "forskrift"; q.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(300); out.search = [w.location.hash, names(), said()];
  w.location.hash = "utforsk/valg/departement=Klimadepartementet/type=Forskrift"; await wait(300); out.shared = [names(), d.getElementById("xp-tministry").value, d.getElementById("xp-ttype").value];
  d.querySelector("#xp-ppanel [data-pmore]").click(); await wait(100); out.ministry = [d.getElementById("xp-mtitle").textContent, d.getElementById("xp-mbody").textContent]; d.querySelector("#xp-mbody [data-pn]").click(); await wait(100); out.on = [d.getElementById("xp-modal").className, w.location.hash.includes("punkt=")];
  out.old = [];
  for (const at of ["utforsk/pyramide", "utforsk/noe-som-var"]) { w.location.hash = at; await wait(200); out.old.push([d.getElementById("xp-chosen").classList.contains("on"), names().length]); }
  document.getElementById("out").textContent = JSON.stringify(out);
});
</script>
"""


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")
def test_the_table_narrows_a_name_in_it_opens_in_the_pyramid_and_old_addresses_still_lead_there(tmp_path: Path):
    build = {"id": "x", "law_data_as_of": {"laws": "2026-12-24T02:31:30Z", "regulations": "2026-12-28T02:31:38Z"}}
    nodes = [{"id": "law:1", "t": "law", "name": "Prøvelov", "m": [0]}, {"id": "forskrift:1", "t": "forskrift", "name": "Egen forskrift", "m": [0]}, {"id": "forskrift:2", "t": "forskrift", "name": "Forskrift hos andre", "m": [1]},
             {"id": "service_type:1", "t": "service", "name": "Prøvetjeneste", "m": [0], "unreviewed": True, "generated_by": {"model": "testmodell", "version": "1"}, "drafted": "2026-12-24"}]
    whole = {"build": build, "provenance": [], "caveats_nb": [], "data": {"ministries": ["Helsedepartementet", "Klimadepartementet"], "nodes": nodes, "links": [[1, 0], [2, 0], [3, 0]],
             "left_out": {"forms": 0, "services": 0, "guidance": 0}, "without_a_ministry": 0}}
    slice_ = {"build": build, "data": {"nodes": [{"id": "law:1", "t": "law", "name": "Prøveloven"}, {"id": "section:1", "t": "section", "doc": "law:1", "name": "§ 1 Rett"}, {"id": "service_type:1", "t": "service", "name": "Prøvetjeneste", "level": "kommune"}],
              "edges": [{"k": "GRUNNLAG", "s": "service_type:1", "o": "section:1", "role": "right"}], "news": []}}
    stub = f"<script>const api = async path => {{ if (/budget/.test(path)) throw Object.assign(new Error('x'), {{ failed: true }}); return path === '/pyramid' ? {json.dumps(whole)} : {json.dumps(slice_)}; }};</script>"   # reader.js answers from the data files; here is no build
    (tmp_path / "index.html").write_text(page(ROOT / "site" / "portal").replace('<script src="reader.js"></script>', stub), "utf-8")
    (tmp_path / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert out["asof"] == ["lover per 24.12.2026", "forskrifter per 28.12.2026"]   # the two files have a day each (issue #1046)
    assert len(out["all"]) == 4 and set(out["type"]) == {"Egen forskrift", "Forskrift hos andre"}
    assert out["cross"] == ["Forskrift hos andre"] and out["level"] == ["Prøvetjeneste"] and "Ikke validert utkast skrevet av KI (testmodell 1, 24.12.2026)" in out["row"]
    # the search, a filter for each column and the order are part of the table (the owner, 28 December 2026)
    assert out["within"] == [True, 4]
    assert out["crossAt"] == "#utforsk/valg/type=Forskrift/krysser=ja" and out["under"] == ["Prøvelov"]
    assert out["byName"] == ["Egen forskrift", "Forskrift hos andre", "Prøvelov", "Prøvetjeneste"] and out["turned"] == [out["byName"][::-1], "descending"]
    # the details stand beside the picture: the name, what it hangs together with, and the way to the window with everything
    assert out["side"] == ["side", "xp-view", "xp-links"] and out["window"] == ["open", "Prøvetjeneste"]
    assert out["ministry"][0] == "Klimadepartementet" and "Forskrift hos andre" in out["ministry"][1] and out["on"] == ["", True]
    at, name, details, focus = out["went"]
    assert at == "#utforsk/valg/punkt=service_type%3A1/niva=kommune" and name == "Prøvetjeneste" and focus == "xp-pname" and "Prøveloven § 1 Rett · rett" in details and "skrevet av KI" in details
    said, card, rows = out["lit"]
    assert said.startswith("Prøvetjeneste. Vi fikk ikke hentet koblingene til budsjettet nå.") and "Ingen kjent" not in said + card and rows == ["Prøvetjeneste"]   # what was lost on the way is not told as missing
    assert out["back"] == ["#utforsk/valg/niva=kommune", 1] and out["whole"][:2] == ["#utforsk", 4] and out["whole"][2].startswith("Trykk på en inntekt")
    assert out["search"][0] == "#utforsk/valg/ord=forskrift" and set(out["search"][1]) == {"Egen forskrift", "Forskrift hos andre"} and out["search"][2].startswith("«forskrift»: 2 forskrifter")
    assert out["shared"] == [["Forskrift hos andre"], "Klimadepartementet", "Forskrift"]
    assert out["old"] == [[False, 4], [False, 4]]   # an address nobody knows leads to the whole


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's code")
def test_an_act_with_no_number_in_the_packs_is_named_by_its_date_only():
    """The strip names the act that changed a law by its id. An id that ends in "-0" has no number in Lovdata's packs: never "nr. 0" (issue #1336)."""
    from test_rundskriv_comments_portal import render, text
    ids = ["law:1967-02-10-0", "forskrift:2026-12-15-2813", "law:2018-06-22-83", "noe annet"]
    named = json.loads(text(render(f"(() => el('p', {{}}, JSON.stringify({json.dumps(ids)}.map(exploreView.actName))))", {"__args": []})))
    assert named == ["lov 10.2.1967", "forskrift 15.12.2026 nr. 2813", "lov 22.6.2018 nr. 83", "noe annet"]
    assert not any(re.search(r"nr\. ?0\b", n) for n in named)
