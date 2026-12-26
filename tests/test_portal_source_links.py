"""Every source is in the view and can be opened (the owner's order, 22 Dec 2026), and the battery that looks for it.

The page's own functions are run with node. The battery (`scripts/source_links.mjs`) is run on two small pages made for the
test: one where every source can be opened, and one with a fault for each check. That needs node with Playwright; without it
those tests are skipped. No outside address is asked for anything.
"""

from __future__ import annotations

import functools
import json
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from test_accessibility_check import NODE, ROUTES, Quiet, needs_browser
from test_rundskriv_comments_portal import find, render, text

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
SCRIPT = ROOT / "scripts" / "source_links.mjs"
CODE = SCRIPT.read_text("utf-8")
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
NOTHING = 'document.createElement("nothing")'
REG = "https://lovdata.no/eli/forskrift/2002/02/02/2"


@needs_node
def test_every_source_the_build_can_name_has_a_page_a_reader_can_open():
    publish = ROOT / "core" / "publish" / "ogl_publish"
    named = {s for part in (publish / "__main__.py", *(publish / "steps").glob("*.py")) for s in re.findall(r'\bsource="([^"]+)"', part.read_text("utf-8"))}
    assert {"lovdata", "brreg-kor", "ssb-kostra", "stortinget", "udir"} <= named
    for source in {s for s in named if not s.startswith("this project's ")}:   # the project's own work has no outside source
        line = render("openableSources", [{"source": source}])
        assert find(line, "a") and all(a["attrs"]["href"].startswith("https://") for a in find(line, "a")), source


@needs_node
def test_the_sources_of_a_view_are_named_once_each_and_one_without_a_page_is_no_link():
    line = render("openableSources", [{"source": "lovdata"}, {"source": "ogl_ontology.services, on lovdata"}, {"source": "ssb-kostra"}])
    assert text(line) == "Kilder: Lovdata · SSB, KOSTRA"
    assert render(f"(p => openableSources(p) || {NOTHING})", [{"source": "ukjent"}, {}])["tag"] == "nothing"


@needs_node
@pytest.mark.parametrize("href, at", [
    ("forskrift/2026-12-11-2762", "https://lovdata.no/dokument/LTI/forskrift/2026-12-11-2762"), ("lov/2026-06-19-45", "https://lovdata.no/dokument/LTI/lov/2026-06-19-45"),
    ("forskrift/2000-12-11-1", None), ("lov/1971-10-13", None), ("forskrift/2020-06-22-2122", None), ("javascript:alert(1)", None), (None, None)])
def test_an_amending_act_leads_to_its_announcement_only_where_lovtidend_has_it(href, at):
    shown = render('(o => el("p", {}, announced(o.href, "ordene")))', {"href": href})
    assert text(shown) == "ordene" and [a["attrs"]["href"] for a in find(shown, "a")] == ([at] if at else [])


def test_every_window_and_the_details_in_utforsk_begin_with_the_way_to_the_source():
    explore = (SRC / "explore.js").read_text("utf-8")
    pyramid = (SRC / "pyramid.js").read_text("utf-8")
    assert explore.index("const atHome = atLovdata(") < explore.index('el("div", { class: "xsrc" }, atHome') < explore.index('el("div", { class: "figs" }')
    assert "about(n), marks(n)), sourceOf(n)," in pyramid and "made, pyramidView.sources()" in explore


def test_the_battery_looks_at_every_route_and_asks_no_other_host():
    assert 'import { ROUTES } from "./accessibility_check.mjs"' in CODE and "r.abort()" in CODE
    inside = CODE[CODE.index("NO_SOURCE = {"):CODE.index("export const documentOf")]
    assert set(re.findall(r"([\w-]+)\"?: \"", inside)) == {"assistant", "tilgjengelighet", "personvern", "bidra", "om-prosjektet", "slik-er-det-bygget", "lesertall"} <= set(ROUTES)


VIEW = '<h1>Side</h1><p class="sources">Kilde: <a href="https://api.lovdata.no/">Lovdata</a></p>'
LAW_LINK = f'<a href="{REG}">Les hele forskriften</a>'
PAGE = """<!doctype html><html lang="nb"><body><main id="view"></main><footer id="foot"><a href="https://example.org/bunn">Åpne kilden</a></footer><div id="xp"></div><script>
const VIEWS = %s, WINDOW = %s, DETAILS = %s;
const show = () => { const at = decodeURIComponent(location.hash.slice(1)); if (at === "utforsk/tabell" && document.getElementById("xp-app")) return; if (at !== "utforsk") { view.innerHTML = VIEWS[at] || '<h1>Feil</h1><p class="error" role="alert">Ingen visning</p>'; return; }
  document.getElementById("xp").innerHTML = '<div id="xp-app"><button data-news="0">Endring</button><div id="xp-pyramid"><p class="sources"><a href="https://api.lovdata.no/">Lovdata</a></p><select id="xp-ttype"><option value="Forskrift"></select><div id="xp-table"><button data-go="forskrift:2002-02-02-2">F</button></div><div id="xp-ppanel"></div></div><div id="xp-modal"><div class="dlg"></div><button id="xp-mclose"></button></div></div>';
  document.querySelector("[data-news]").onclick = () => { document.querySelector(".dlg").innerHTML = WINDOW; }; document.querySelector("[data-go]").onclick = () => { document.getElementById("xp-ppanel").innerHTML = '<button id="xp-pback">Tilbake</button>' + DETAILS; }; };
const view = document.getElementById("view"); addEventListener("hashchange", show); show();
</script></body></html>"""
HERE = '<a href="#document/forskrift:2002-02-02-2">Åpne</a>'


def _outward(value):
    """Links out of the page open in a window of their own, as core.js ``outward`` makes them, but for one that is made wrong on purpose."""
    return {k: _outward(v) for k, v in value.items()} if isinstance(value, dict) else re.sub(r'<a (href="https://)', r'<a target="_blank" \1', value)


def _run(folder: Path, views: dict, window: str, details: str, *more: str) -> tuple[int, dict, str]:
    (folder / "data" / "doc").mkdir(parents=True)
    (folder / "index.html").write_text(_outward(PAGE) % tuple(json.dumps(_outward(x), ensure_ascii=False) for x in (views, window, details)), "utf-8")
    (folder / "data" / "doc" / "forskrift-2002-02-02-2.json").write_text(json.dumps({"document": {"eli": REG}}), "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([NODE, str(SCRIPT), f"http://127.0.0.1:{server.server_port}", "--only", "search,section,document,duties,utforsk", "--json", str(folder / "out.json"), *more],
                              capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    assert (folder / "out.json").exists(), done.stdout[-1500:] + done.stderr[-1500:]
    return done.returncode, {r["route"]: r for r in json.loads((folder / "out.json").read_text("utf-8"))["results"]}, done.stdout


GOOD = {"search/section/barnehage*": VIEW + '<a href="#section/a">§ 1</a>', "section/a": VIEW + LAW_LINK + HERE, "document/forskrift:2002-02-02-2": VIEW + LAW_LINK, "duties": VIEW}


@needs_browser
def test_a_portal_where_every_source_can_be_opened_passes_and_its_links_are_handed_to_the_link_checker(tmp_path: Path):
    code, out, said = _run(tmp_path / "good", GOOD, LAW_LINK + HERE, LAW_LINK + HERE, "--links", str(tmp_path / "links.json"))
    assert code == 0 and all(r["faults"] == [] for r in out.values()), said
    assert "none was opened" in said   # it never says that an outside page answered when nobody asked it
    assert json.loads((tmp_path / "links.json").read_text("utf-8")).keys() >= {REG, "https://example.org/bunn"} and len(out) == 5   # the footer's links too


@needs_browser
def test_a_dead_link_in_the_footer_is_a_fault(tmp_path: Path):
    (tmp_path / "status").write_text(json.dumps({"url": "https://example.org/bunn", "verdict": "dead"}) + "\n", "utf-8")
    code, out, said = _run(tmp_path / "foot", GOOD, LAW_LINK + HERE, LAW_LINK + HERE, "--status", str(tmp_path / "status"))
    assert code == 1 and all(r["faults"] == ["dead: https://example.org/bunn is shown as a link, and was dead when it was last checked"] for r in out.values()), said


@needs_browser
def test_each_way_a_source_can_be_out_of_reach_is_a_fault(tmp_path: Path):
    (tmp_path / "status").write_text(json.dumps({"url": "https://example.org/borte", "verdict": "dead"}) + "\n", "utf-8")
    wrong = REG.replace("/2002/02/02/2", "/2003/03/03/3")
    views = {**GOOD, "search/section/barnehage*": '<h1>Søk</h1><a href="#section/a">§ 1</a>', "section/a": VIEW + f"<details><summary>Mer</summary>{LAW_LINK}</details>" + HERE,
             "document/forskrift:2002-02-02-2": VIEW + f'<a href="{wrong}">Feil dokument</a>', "duties": VIEW + '<a href="https://example.org/borte">Skjema</a>'}
    # the window as the owner met it: the legal basis is there, and no way to the regulation itself
    code, out, said = _run(tmp_path / "bad", views, "<p>Gitt med hjemmel i matloven</p>", LAW_LINK + '<a href="#document/borte">Åpne</a>', "--status", str(tmp_path / "status"))
    faults = {name: " | ".join(r["faults"]) for name, r in out.items()}
    assert code == 1
    assert faults["search"].startswith("named:") and faults["section"].startswith("visible:")
    assert f"address: {wrong}" in faults["document"] and "not in the build" in faults["document"]
    assert faults["duties"].startswith("dead: https://example.org/borte")
    assert "itself: the window over change 1 has no link to the document at Lovdata" in faults["utforsk"] and "way: #document/borte did not open" in faults["utforsk"]


@needs_browser
def test_a_source_that_takes_the_reader_away_from_the_portal_is_a_fault(tmp_path: Path):
    """The owner met it on 26 Dec 2026, on a guide in the details beside the pyramid (issue #710)."""
    away, inside = '<a  href="https://example.org/bort">Åpne dokumentet</a>', '<a target="_blank" href="#section/a">§ 1</a>'
    code, out, said = _run(tmp_path / "away", {**GOOD, "duties": VIEW + away, "section/a": VIEW + LAW_LINK + HERE + inside}, LAW_LINK + HERE, LAW_LINK + HERE + away)
    assert code == 1 and out["search"]["faults"] == out["document"]["faults"] == [], said
    assert out["duties"]["faults"] == ["window: https://example.org/bort takes the reader away from the portal"]
    assert out["section"]["faults"] == ["window: #section/a stays in the portal, and opens a new window"]
    assert out["utforsk"]["faults"] == ["window: https://example.org/bort takes the reader away from the portal, in the details of a «Forskrift»"]
