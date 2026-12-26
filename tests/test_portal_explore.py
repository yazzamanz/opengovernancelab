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
    assert '<a href="#utforsk" data-menu="utforsk">Tvillingen</a>' in joined
    assert 'if (name === "utforsk") { exploreView.open(args[0]); return; }' in joined and "exploreView.close();" in joined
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
        for selector in rule.split(","):
            assert selector.strip().startswith("#xp"), selector
    # its element ids are its own: none can be taken for one of the page's
    for key in re.findall(r'\bid: "([^"]+)"', JS) + re.findall(r'\$\("([^"]+)"\)', JS):
        assert key == "xp" or key.startswith(("xp-", "xpg-")) or re.fullmatch(r"[a-z]+", key), key


def test_the_view_builds_its_elements_and_never_writes_markup_from_a_string():
    assert "innerHTML" not in JS and "insertAdjacentHTML" not in JS and "outerHTML" not in JS and "DOMParser" not in JS
    assert "<h1" not in JS and 'el("h1"' in JS


def test_the_graph_is_gone_and_every_old_address_leads_to_the_pyramid():
    """The owner, 24 Dec 2026: "Remove the graph. The pyramid rules"."""
    assert 'const PICTURES = [["utforsk", "Pyramide"], ["utforsk/budsjett", "Budsjett"], ["utforsk/tabell", "Tabell"]];' in JS and 'const asTable = picture === "tabell",' in JS
    assert "xp-graph" not in JS + CSS and "svg(" not in JS and 'localStorage.removeItem("lovgraf-utforsk-1")' in JS


def test_what_nobody_has_checked_says_so_in_the_table_and_in_what_is_handed_on():
    assert "r.marks()" in JS and '"Merknad", "Kilde", "Adresse"' in JS and "r.remarks" in JS   # copied and downloaded rows have the same columns
    assert '"utkast skrevet av KI (" + aiWrote([n])' in PYRAMID and '"koblet av KI" : "koblet av et program"' in PYRAMID and PYRAMID.count("madeBy(n)") == 2


def test_the_view_claims_nothing_it_does_not_have():
    words = re.sub(r'"aria-live": "\w+"', "", JS).lower()  # the attribute that tells a screen reader to read a change is not a claim
    for claim in ("live", "sanntid", "synkronisert", "oppdateres løpende", "prototype"):
        assert not re.search(rf"\b{claim}\b", words), claim
    # the dates are Lovdata's, named as such, and a strip that could not be read says so
    assert '"Lovdatas filer per " + day(dates.laws)' in JS and "ikke fra når filene ble lest" in JS
    assert "Vi fikk ikke hentet endringene akkurat nå." in JS and "Det gikk ikke å hente tabellen. " in JS


# Utforsk itself, opened on a small answer: the table is narrowed as a reader does it, and the addresses the graph had are tried.
RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const frame = document.createElement("iframe"); frame.style.cssText = "width:1200px;height:800px"; frame.src = "index.html#utforsk/tabell"; document.body.append(frame);
const wait = ms => new Promise(done => setTimeout(done, ms));
frame.addEventListener("load", async () => {
  await wait(1200);
  const d = frame.contentDocument, w = frame.contentWindow, out = {}, names = () => [...d.querySelectorAll("#xp-table tbody [data-go]")].map(b => b.textContent);
  const change = (id, set) => { const e = d.getElementById(id); set(e); e.dispatchEvent(new w.Event("change", { bubbles: true })); return names(); };
  out.all = names();
  out.type = change("xp-ttype", e => { e.value = "Forskrift"; });
  out.cross = change("xp-tcross", e => { e.checked = true; });
  change("xp-tcross", e => { e.checked = false; }); change("xp-ttype", e => { e.value = ""; });
  out.level = change("xp-tlevel", e => { e.value = "kommune"; });
  out.row = d.querySelector("#xp-table tbody tr").textContent;
  d.querySelector("#xp-table tbody [data-go]").click(); await wait(300);
  out.went = [w.location.hash, d.getElementById("xp-pname").textContent, d.getElementById("xp-ppanel").textContent, d.activeElement.id];
  out.old = [];
  for (const at of ["utforsk/pyramide", "utforsk/noe-som-var"]) { w.location.hash = at; await wait(200); out.old.push(d.querySelector("#xp .pictures [aria-current]").textContent); }
  document.getElementById("out").textContent = JSON.stringify(out);
});
</script>
"""


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")
def test_the_table_narrows_a_name_in_it_opens_in_the_pyramid_and_old_addresses_still_lead_there(tmp_path: Path):
    build = {"id": "x", "law_data_as_of": {}}
    nodes = [{"id": "law:1", "t": "law", "name": "Prøvelov", "m": [0]}, {"id": "forskrift:1", "t": "forskrift", "name": "Egen forskrift", "m": [0]}, {"id": "forskrift:2", "t": "forskrift", "name": "Forskrift hos andre", "m": [1]},
             {"id": "service_type:1", "t": "service", "name": "Prøvetjeneste", "m": [0], "unreviewed": True, "generated_by": {"model": "testmodell", "version": "1"}, "drafted": "2026-12-24"}]
    whole = {"build": build, "provenance": [], "caveats_nb": [], "data": {"ministries": ["Helsedepartementet", "Klimadepartementet"], "nodes": nodes, "links": [[1, 0], [2, 0], [3, 0]],
             "left_out": {"forms": 0, "services": 0, "guidance": 0}, "without_a_ministry": 0}}
    slice_ = {"build": build, "data": {"nodes": [{"id": "law:1", "t": "law", "name": "Prøveloven"}, {"id": "section:1", "t": "section", "doc": "law:1", "name": "§ 1 Rett"}, {"id": "service_type:1", "t": "service", "name": "Prøvetjeneste", "level": "kommune"}],
              "edges": [{"k": "GRUNNLAG", "s": "service_type:1", "o": "section:1", "role": "right"}], "news": []}}
    stub = f"<script>const api = async path => path === '/pyramid' ? {json.dumps(whole)} : {json.dumps(slice_)};</script>"   # reader.js answers from the data files; here is no build
    (tmp_path / "index.html").write_text(page(ROOT / "site" / "portal").replace('<script src="reader.js"></script>', stub), "utf-8")
    (tmp_path / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert len(out["all"]) == 4 and set(out["type"]) == {"Egen forskrift", "Forskrift hos andre"}
    assert out["cross"] == ["Forskrift hos andre"] and out["level"] == ["Prøvetjeneste"] and "Ikke validert utkast skrevet av KI (testmodell 1, 24.12.2026)" in out["row"]
    at, name, details, focus = out["went"]
    assert at == "#utforsk" and name == "Prøvetjeneste" and focus == "xp-pname" and "Prøveloven § 1 Rett · rett" in details and "skrevet av KI" in details
    assert out["old"] == ["Pyramide", "Pyramide"]
