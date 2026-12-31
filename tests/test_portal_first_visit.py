"""A first visit fetches only what the front page shows (issue #1072).

Every page's script and style used to come with the first one, with the whole law pyramid and the list of every law: 1,431 KB on
28 December 2026, from 573 KB four days before. The large parts that few readers open are now files of their own.
"""

from __future__ import annotations

import functools
import gzip
import html
import json
import os
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish import portal, pyramid
from ogl_publish.export import export
from ogl_publish.store import load

from node_script import run_node
from test_accessibility_check import NODE
from test_portal_layout import CHROME, Quiet
from test_publish import make_build

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site" / "portal"
SRC = SITE / "src"
needs_chrome = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to use the page")

# In thousands of bytes, compressed as a host sends them. The page was 459 and the reader 27 when this was written; the data the front page
# asks for was 205 on the live build. Is a change over the limit? Put what few readers open in a part that comes later (page.html), or
# move a part there. Raise the limit only when every visitor needs what is new.
PAGE_AND_READER = 510
FIRST_DATA = {"build.json", "hearings.json", "links_noted.json", "pyramid_picture.json"}
PARTS = {"council", "figures", "lab", "search", "sim", "twin", "workbench"}


def _compressed(text: str) -> float:
    return len(gzip.compress(text.encode("utf-8"), 6)) / 1000


def _part(path: str) -> str:
    return re.fullmatch(r"parts/([a-z]+)-[0-9a-f]{10}\.(?:js|css)", path)[1]


def test_the_page_a_first_visit_fetches_is_under_the_limit():
    front, later = portal.served(SITE)
    own = [path for path in later if _part(path) == portal.OWN]   # the page's own style, a file of its own since issue #1330, comes with the page
    size = _compressed(front) + _compressed((SITE / "reader.js").read_text("utf-8")) + sum(_compressed(later[path]) for path in own)
    assert size < PAGE_AND_READER, f"index.html, its style and reader.js are {size:.0f} KB compressed, and the limit is {PAGE_AND_READER} (see the top of this file)"
    assert len(own) == 1 and {_part(path) for path in later} == PARTS | {portal.OWN}


def test_nothing_is_lost_between_the_page_and_its_parts():
    front, later = portal.served(SITE)
    whole = portal.page(SITE)
    assert "<!-- later" not in front and "<!-- later" not in whole and portal.LATER_LIST in whole
    named = json.loads(re.search(r"^const LATER = (\{.*\});$", front, re.M)[1])
    own = next(path for path in later if _part(path) == portal.OWN)   # the page asks for its own style in its head, not when a part is opened
    assert sorted(path for some in named.values() for path in some) == sorted(set(later) - {own})
    guard = portal.GUARD.replace("HREF", own)
    assert front.count(guard) == 1   # the page's own style stands where the guard is, and the file shows the page at its end
    lines = front.replace(re.search(r"^const LATER = .*$", front, re.M)[0], "const LATER = {};").replace(guard, "<style>\n</style>\n").splitlines()
    for path, text in later.items():
        held = (text.removesuffix(portal.SHOWN) if path.startswith("parts/page-") else text).splitlines()
        assert path.endswith(".css") or held.pop(0) == '"use strict";'   # the page's own first line, which holds for its one script only
        lines += held
    assert sorted(lines) == sorted(whole.splitlines())


def test_a_part_has_a_new_name_when_it_changes(tmp_path: Path):
    def files(text: str) -> tuple[str, dict[str, str]]:
        (tmp_path / "page.html").write_text("<style>\n<!-- later: a -->\n<!-- include: a.css -->\n<!-- later ends -->\n</style>\n<script>\n<!-- include: core.js -->\n<!-- later: a -->\n<!-- include: a.js -->\n<!-- later ends -->\n</script>\n", "utf-8")
        for name, held in (("a.css", "p{}\n"), ("a.js", text), ("core.js", "const LATER = {};\n")):
            (tmp_path / name).write_text(held, "utf-8")
        return portal.split(tmp_path)

    (page, one), (_, two) = files("x()\n"), files("y()\n")
    assert sorted(one.values()) == ['"use strict";\nx()\n', "p{}\n"] and len(set(one) & set(two)) == 1   # the style is the same file still
    assert page == "<style>\n</style>\n<script>\nconst LATER = " + json.dumps({"a": list(one)}) + ";\n</script>\n"
    assert portal.join(tmp_path) == "<style>\np{}\n</style>\n<script>\nconst LATER = {};\ny()\n</script>\n"


@pytest.mark.parametrize("lines", ["<!-- later: a -->\n", "<!-- later ends -->\n"])
def test_a_half_line_stops_the_build(tmp_path: Path, lines: str):
    (tmp_path / "page.html").write_text("<script>\n" + lines + "</script>\n", "utf-8")
    with pytest.raises(ValueError, match="other half"):
        portal.split(tmp_path)


def test_code_outside_a_part_does_not_use_what_is_in_it_unasked():
    """Each place that uses a name from a part asks for the part on the same line, or looks whether it is there, or is counted here."""
    page, parts, inside = (SRC / "page.html").read_text("utf-8"), {}, set()
    for block in portal.LATER.finditer(page):
        files = [name for name in portal.INCLUDE.findall(block[2]) if name.endswith(".js")]
        inside.update(files)
        parts.setdefault(block[1], []).extend(files)
    asked = {   # file: how many lines use a name from a part. A new line here must stand behind fetchPart, or open with a page that does.
        "lab.js": 4,      # labHome and labView, which route() opens behind later("lab")
    }
    found: dict[str, int] = {}
    names = {name for files in parts.values() for f in files for name in re.findall(r"^(?:const|let|var|(?:async )?function) (\w+)", (SRC / f).read_text("utf-8"), re.M)}
    assert {"exploreView", "simPage", "labBench", "workbench"} <= names
    word = re.compile(r"(?<![\w.\"'/#-])(?:" + "|".join(sorted(names - {"VIEWS"})) + r")(?=[.(\[])|typeof (?:" + "|".join(sorted(names)) + r")\b")
    for f in portal.INCLUDE.findall(page):
        if f.endswith(".js") and f not in inside:
            lines = [line for line in (re.sub(r"(^|\s)//.*", "", text) for text in (SRC / f).read_text("utf-8").splitlines()) if word.search(line) and not re.search(r'later\("|fetchPart\("|typeof ', line)]
            if lines:
                found[f] = len(lines)
    assert found == asked


def test_the_small_pyramids_answer_is_the_same_pyramid():
    ai = {"generated_by": {"model": "Modell", "version": "1"}, "read_on": "2026-12-23"}
    nodes = [{"id": pyramid.TOP, "t": "law", "name": "Grunnlov", "m": [1]}, {"id": "law:2", "t": "law", "name": "Lov", "m": []}, *({"id": f"law:{k}", "t": "law", "name": f"Lov {k}", "m": [0]} for k in range(3, 6)),
             {"id": "forskrift:1", "t": "forskrift", "name": "Samler fem", "m": [0, 1]}, {"id": "forskrift:2", "t": "forskrift", "name": "Under én", "m": [0]},
             {"id": "guidance:1", "t": "guidance", "name": "Lest", "m": [0], "unreviewed": True, "tied_by_ai": True, **ai}, {"id": "guidance:2", "t": "guidance", "name": "Program", "m": [0], "unreviewed": True},
             {"id": "guidance:3", "t": "guidance", "name": "Utgiverens", "m": [0]}]
    links = [*([5, k] for k in range(5)), [6, 0], [7, 0], [8, 1]]
    got = pyramid.picture({"ministries": ["A", "B"], "nodes": nodes, "links": links, "budget": {"amounts": [5, None], "year": 2027}})
    assert got == {"ministries": ["A", "B"], "amounts": [5, None], "top": 0, "kinds": [["law", 5], ["forskrift", 2], ["guidance", 3]], "m": [1, [], 0, 0, 0, [0, 1], 0, 0, 0, 0],
                   "up": [[], [], [], [], [], [0, 1, 2, 3, 4], 0, 0, 1, []], "names": {"0": "Grunnlov", "1": "Lov", "5": "Samler fem"}, "made": [{"tied_by_ai": True, **ai}, {}], "made_of": {"7": 0, "8": 1}}
    assert pyramid.picture({"ministries": [], "nodes": [], "links": [], "budget": None})["amounts"] is None
    if NODE is None:
        return
    # drawn from either answer, each point has the same place, the same ties and the same marks
    code = (SRC / "pyramid_shape.js").read_text("utf-8") + """
const a = pyramidShape.of(whole.ministries, whole.nodes, whole.links, whole.budget), b = pyramidShape.picture(small);
const seen = p => [p.nodes.map(n => [n.x, n.y, n.z, n.fold, n.layer, n.side, n.m, n.t, !!n.unreviewed, !!n.tied_by_ai, n.read_on || null]), p.up, p.down, p.top];
console.log(JSON.stringify([seen(a), seen(b)]));"""
    whole = {"ministries": ["A", "B"], "nodes": nodes, "links": links, "budget": {"amounts": [5, None]}}
    one, other = json.loads(run_node(f"const [whole, small] = {json.dumps([whole, got])};\n" + code, check=True).stdout)
    assert one == other and one[3] == 0


RUN = """<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const out = {}, frame = document.createElement("iframe"); frame.style.cssText = "width:375px;height:800px"; document.body.append(frame);
const tick = (ms = 20) => new Promise(r => setTimeout(r, ms)), wait = async (test, what) => { for (let i = 0; i < 400; i++) { if (test()) return; await tick(); } throw new Error("waited for " + what); };
let w, d; const view = () => d.getElementById("view"), head = () => (view().querySelector("h1") || {}).textContent, twin = () => { const x = d.getElementById("xp"); return !!x && !x.hidden; };
const fetched = () => w.performance.getEntriesByType("resource").map(e => new URL(e.name).pathname.slice(1)).filter(p => /^(data|parts)\\//.test(p) && !/^parts\\/page-/.test(p));   // the page's own style comes with every page
const open_ = async hash => { await new Promise(r => { frame.onload = r; frame.src = "index.html?" + Math.random() + "#" + hash; }); w = frame.contentWindow; d = frame.contentDocument; await wait(() => head() || twin(), "a view at " + hash); };
// what the page puts in its head goes through `then`, so that a part can be made to be gone or to come late
const head_ = then => { d.head.append = n => then(n, () => w.Element.prototype.append.call(d.head, n)); return () => { delete d.head.append; }; };
async function run() {
  await open_(""); w.eval("window.IntersectionObserver = class { constructor(seen) { this.seen = seen; } observe() { this.seen([{ isIntersecting: true }]); } disconnect() {} }; window.requestIdleCallback = run => setTimeout(run, 0);");   // a page that is only dumped is never painted, so the picture is told that it is in sight
  view().prepend(w.eval("frontPyramid.part()")); await wait(() => fetched().includes("data/pyramid_picture.json"), "the small pyramid's data"); await tick(300); out.first = fetched();
  // a part that is gone since the page was opened
  let back = head_((n, put) => { if (n.src) n.src = n.src.replace("parts/", "parts/gone-"); put(); }); w.location.hash = "arbeidsbenk"; await wait(() => /ikke hentet denne delen/.test(view().textContent), "the words for the workbench"); out.gone = [head(), [...view().querySelectorAll("button")].map(b => b.textContent)];
  w.location.hash = "search/alt/prøviing"; await wait(() => view().querySelector(".notfetched button"), "the search without its part");
  out.spellingGone = [d.getElementById("q").value, view().querySelector(".notfetched button").textContent];
  w.location.hash = "tilgjengelighet"; await wait(() => /^Tilgjengelighet/.test(head()), "a page without a fault");   // so that the next words are the Twin's own
  w.location.hash = "utforsk"; await wait(() => d.querySelector(".on-its-way"), "the line at the foot"); await wait(() => !d.querySelector(".on-its-way"), "its end"); out.twinGone = [head(), twin(), d.title];
  view().append(w.eval(`(() => { const row = { kind: "law", date: "2100-02-02", title: "Prøveloven", short_title: null, document_id: "law:1", levels: [] }, p = lawPicture.part({ today: "2100-01-01", dated: [row], undated: [], bills: [], open: [], eu: [] }); setTimeout(() => lawPicture.start(p)); return p.node; })()`));
  await wait(() => d.querySelector(".le-picture .notfetched"), "the words beside the calendar"); out.pictureGone = [...d.querySelectorAll(".le-picture .notfetched > *")].map(e => e.textContent); back();
  // our own pages in the search: the first search fetches them, or the first letter that is typed
  const type = words => { const q = d.getElementById("q"); q.focus(); q.value = words; q.dispatchEvent(new w.Event("input")); }, offered = () => [...d.querySelectorAll("#q-forslag [role=option]")].map(o => o.getAttribute("href")), parts = () => fetched().filter(p => /^parts/.test(p));
  back = head_((n, put) => { if (n.src) n.src = n.src.replace("parts/", "parts/gone-"); put(); }); w.location.hash = "search/alt/skjemaer"; await wait(() => /^Søk på/.test(head()), "the search without the part"); out.searchGone = [...view().querySelectorAll(".notfetched > *")].map(e => e.textContent).concat(head());
  w.location.hash = "tilgjengelighet"; await wait(() => /^Tilgjengelighet/.test(head()), "a page before the typing"); type("skjemaer"); await wait(() => /Enter søker likevel/.test(d.querySelector("#search .suggest").textContent), "the words under the search bar"); out.typedGone = offered(); back();
  await open_("tilgjengelighet"); await wait(() => /^Tilgjengelighet/.test(head()), "a page before the search"); d.getElementById("q").focus(); await tick(300); out.focused = parts(); type("skjemaer"); await wait(() => offered().includes("#forms"), "our page among the suggestions"); out.typed = [offered()[0], parts()];
  // the reader goes on while the part is fetched
  back = head_((n, put) => setTimeout(put, 300)); w.location.hash = "arbeidsbenk/skjema"; await tick(60); w.location.hash = "utforsk"; await tick(60); w.location.hash = "tilgjengelighet"; await wait(() => /^Tilgjengelighet/.test(head()), "the page gone to"); await tick(900); out.wentOn = [head(), twin(), w.eval("typeof workbench + typeof exploreView")]; back();
  // and each opens, from a link and from its own address
  w.location.hash = "utforsk"; await wait(twin, "the Twin"); out.linked = w.getComputedStyle(d.getElementById("xp")).position; w.location.hash = "tilgjengelighet"; await wait(() => !twin(), "the Twin closed");
  out.direct = {}; for (const hash of ["utforsk", "simnorge", "simnorge/gulvet", "simnorge/ressurser", "produksjon", "lab", "lab/felt", "lab/scenario", "arbeidsbenk/skjema", "arbeidsbenk/paragraf", "arbeidsbenk/motet", "folkevalgt", "search/alt/skjemaer"]) {
    await open_(hash); await wait(() => twin() || !/Henter/.test(view().textContent), hash); out.direct[hash] = [twin() ? "Tvillingen" : view().textContent, fetched().filter(p => /^parts/.test(p))]; }
  await open_("search/alt/prøviing");
  const suggestion = () => view().querySelector(".nohits a[href^='#search/']");
  await wait(suggestion, "a spelling to try");
  out.spelling = [d.getElementById("q").value, suggestion().getAttribute("href"), fetched().filter(p => /^parts/.test(p))];
  suggestion().click(); await wait(() => frame.contentDocument?.querySelector("#view .beside"), "the service after choosing the spelling");
  out.chosen = frame.contentDocument.getElementById("q").value;
}
run().catch(e => { out.error = String(e && e.stack || e); }).finally(() => { document.getElementById("out").textContent = JSON.stringify(out); });
</script>"""


@pytest.fixture(scope="module")
def visited(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("first")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", SITE)
    (tmp / "dist" / "run.html").write_text(RUN, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'chrome'}", "--virtual-time-budget=90000", "--dump-dom",
                               f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=150)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out
    return out


@needs_chrome
def test_the_front_page_asks_for_no_part_and_only_the_data_it_shows(visited):
    asked = set(visited["first"])
    assert not {p for p in asked if p.startswith("parts/")} and {p.removeprefix("data/") for p in asked} <= FIRST_DATA
    assert "data/pyramid_picture.json" in asked


@needs_chrome
def test_every_part_opens_from_its_own_address_and_only_that_part_is_fetched(visited):
    assert {hash: {_part(p) for p in parts} for hash, (_, parts) in visited["direct"].items()} == {
        hash: {"figures" if hash in ("simnorge/ressurser", "produksjon") else {"utforsk": "twin", "simnorge": "sim", "lab": "lab", "arbeidsbenk": "workbench", "search": "search", "folkevalgt": "council"}[hash.split("/")[0]]} for hash in visited["direct"]}
    assert not [hash for hash, (text, _) in visited["direct"].items() if re.search("is not defined|ikke hentet denne delen", text)]
    assert visited["linked"] == "fixed"   # its style came with it
    assert "Rett til siden" in visited["direct"]["search/alt/skjemaer"][0]


@needs_chrome
def test_our_own_pages_come_with_the_first_letter_that_is_typed_and_a_search_without_them_still_answers(visited):
    assert visited["focused"] == [] and visited["typed"][0] == "#forms" and {_part(p) for p in visited["typed"][1]} == {"search"}
    assert visited["searchGone"] == ["Vi fikk ikke hentet sidene våre som kan passe akkurat nå. Det betyr ikke at noe mangler.", "Last siden på nytt", "Søk på «skjemaer»"]
    assert visited["typedGone"] == ["#search/alt/skjemaer"]


@needs_chrome
def test_a_part_that_is_gone_is_told_of_and_a_reader_who_goes_on_is_left_alone(visited):
    assert visited["gone"] == ["Det gikk ikke", ["Last siden på nytt"]]
    assert visited["twinGone"] == ["Det gikk ikke", False, "Det gikk ikke – Forvaltningstvilling Norge"]
    assert visited["pictureGone"] == ["Vi fikk ikke hentet pyramiden akkurat nå. Det betyr ikke at noe mangler.", "Last siden på nytt"]   # to try again asks for the same file, which is gone
    assert visited["wentOn"][0].startswith("Tilgjengelighet") and visited["wentOn"][1:] == [False, "objectobject"]   # both had come


@needs_chrome
def test_the_search_part_offers_a_spelling_and_waits_for_the_reader_to_choose_it(visited):
    word, href, parts = visited["spelling"]
    assert [_part(p) for p in parts] == ["search"]
    assert word == "prøviing" and href == "#search/alt/pr%C3%B8ving" and visited["chosen"] == "prøving"
    assert visited["spellingGone"] == ["prøviing", "Last siden på nytt"]
