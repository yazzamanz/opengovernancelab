"""The accessibility battery (issue #257) and the statement on the portal that tells what it measured.

The battery is run on two small pages: one with nothing wrong, and one with a planted fault for every check. That needs node
with Playwright, which is no dependency of this project; where it is missing those tests are skipped. The rest reads text.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.portal import join

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
SCRIPT = ROOT / "scripts" / "accessibility_check.mjs"
NODE = shutil.which("node")
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)
CODE = SCRIPT.read_text("utf-8")
STATEMENT = (SRC / "accessibility.js").read_text("utf-8")
ROUTES = re.findall(r'\{ name: "([a-z-]+)"', CODE[CODE.index("export const ROUTES"):CODE.index("export const MODES")])


def _playwright() -> bool:
    return NODE is not None and subprocess.run([NODE, "-e", "require('playwright')"], cwd=ROOT / "scripts", capture_output=True).returncode == 0


needs_browser = pytest.mark.skipif(not _playwright(), reason="node with Playwright is needed to run the battery")


def test_the_battery_opens_every_address_the_page_knows():
    router = (SRC / "share.js").read_text("utf-8")
    known = set(re.findall(r'name === "([a-z-]+)"', router[router.index("function route()"):]))
    assert known - set(ROUTES) == set()   # a new address is given its line in the battery, or this fails


def _apart() -> list[dict]:
    """The pages measured after the run of the whole battery, one object to a line."""
    lines = re.search(r"const MEASURED_APART = \[\n(.*?)\];", STATEMENT, re.S).group(1).splitlines()
    return [json.loads(re.sub(r"(\w+): ", r'"\1": ', line.strip().rstrip(","))) for line in lines]


def test_a_page_measured_for_itself_has_one_line_with_its_own_day_and_build():
    apart = _apart()
    assert [a["route"] for a in apart] == sorted({a["route"] for a in apart}) and {a["route"] for a in apart} <= set(ROUTES)
    for a in apart:
        assert set(a) == {"route", "what", "day", "build", "faults", "open", "left"}, a
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", a["day"]) and re.fullmatch(r"b[0-9a-f]{16}", a["build"]) and 0 <= a["left"] <= a["open"], a


def test_the_statement_gives_the_size_of_the_battery_it_reports():
    run = re.search(r"const ACCESSIBILITY_RUN = \{(.*?)\};", STATEMENT, re.S).group(1)
    apart = _apart()
    assert int(re.search(r"routes: (\d+)", run).group(1)) + len(apart) == len(ROUTES) == len(set(ROUTES))
    assert re.search(r"widths: \[([\d, ]+)\]", run).group(1) == re.search(r"MODES = \[([\d, ]+)\]", CODE).group(1)
    of = {k: int(v) for k, v in re.findall(r"(\w+): (\d+)[,\s]", run + ",")}
    assert of["openLeft"] + of["openLow"] <= of["openInUtforsk"] <= of["open"]
    assert "Ingen person har gått gjennom stedene" in STATEMENT
    assert re.search(r'day: "\d{4}-\d{2}-\d{2}"', run) and re.search(r'axe: "\d+\.\d+\.\d+"', run)


def test_the_statement_claims_no_certification_and_says_what_nobody_has_tested():
    assert "ikke en sertifisering" in STATEMENT and "Verken Uutilsynet eller andre utenforstående har kontrollert" in STATEMENT
    assert "viser ikke at alle kravene er oppfylt" in STATEMENT and "Dette er ikke kontrollert" in STATEMENT and "skjermleser" in STATEMENT
    text = STATEMENT.lower().replace("ikke en sertifisering", "")
    for claim in ("sertifiser", "godkjent", "oppfyller kravene", "i samsvar med", "fullt tilgjengelig"):
        assert claim not in text, claim


def test_the_statement_has_an_address_and_a_link_at_the_foot_of_every_page():
    page = (SRC / "page.html").read_text("utf-8")
    assert '<a href="#tilgjengelighet">Tilgjengelighetserklæring</a>' in page[page.index("<footer>"):page.index("</footer>")]
    assert 'name === "tilgjengelighet" ? accessibilityView()' in (SRC / "share.js").read_text("utf-8")


HEAD = '<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>Prøve</title><style>:focus-visible{{outline:3px solid #000}} .bare:focus-visible{{outline:none}}</style></head><body>'
HEADER = '<header><form role="search"><label for="q">Søk</label><input id="q" type="search"></form><label for="vis-som">Vis som</label><select id="vis-som"><option>Alle</option></select></header>'
CLEAN = HEAD.format(lang="nb") + HEADER + """<main id="view"><h1>Prøve</h1><a href="#x">En lenke</a>
<label><input type="radio" name="r" checked> A</label><label><input type="radio" name="r"> B</label>
<details><summary>Mer</summary><a href="#y">Foldet lenke</a></details>
<table><caption>Tall</caption><tr><th scope="col">År</th></tr><tr><td>1</td></tr></table>
<svg aria-hidden="true" width="9" height="9"></svg><svg role="img" aria-label="Figur" width="9" height="9"></svg><button tabindex="-1" aria-hidden="true">felle</button></main></body></html>"""
FAULTY = HEAD.format(lang="en") + """<main id="view"><h1>En</h1><h1>To</h1><div style="width:3000px">bred</div>
<a href="#a" class="bare">Uten fokus</a><a href="#b" style="position:absolute;left:-900px">Utenfor</a><button tabindex="-1">Tatt ut</button>
<a href="#d" style="position:fixed;left:0;top:400px">Dekket</a><div id="over" style="position:fixed;left:0;top:380px;width:300px;height:80px;background:#fff">Over</div>
<table><caption>Uten hode</caption><tr><td>1</td></tr></table><table><caption>Uten scope</caption><tr><th>År</th></tr></table>
<svg width="9" height="9"></svg><img src="data:," width="9" height="9"><img src="http://other.invalid/x.png" alt="annet sted">
<button id="trap">Felle</button><a href="#c">Etter fellen</a></main>
<script>document.getElementById("trap").addEventListener("keydown", e => { if (e.key === "Tab") e.preventDefault(); });</script></body></html>"""
FAILED = HEAD.format(lang="nb") + HEADER + '<main id="view"><h1>Det gikk ikke</h1><p role="alert">Fant ikke filen</p></main></body></html>'


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def _run(folder: Path, html: str, *more: str) -> tuple[subprocess.CompletedProcess, dict]:
    folder.mkdir()
    (folder / "index.html").write_text(html, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([NODE, str(SCRIPT), f"http://127.0.0.1:{server.server_port}/", "--json", str(folder / "out.json"), "--log", str(folder / "log.jsonl"), *more],
                              capture_output=True, text=True, timeout=120, env=os.environ)
    finally:
        server.shutdown()
        server.server_close()
    assert (folder / "out.json").exists(), done.stderr[-2000:]
    return done, json.loads((folder / "out.json").read_text("utf-8"))


@needs_browser
def test_a_page_with_nothing_wrong_passes_in_both_widths_and_both_themes(tmp_path: Path):
    done, out = _run(tmp_path / "clean", CLEAN, "--only", "front")
    assert done.returncode == 0, done.stdout
    assert [(r["width"], r["theme"], r["stops"], r["faults"]) for r in out["results"]] == [(w, t, 5, []) for w in (1920, 2560, 375) for t in ("light", "dark")]
    assert "axe not run" in done.stdout and "axe was not run" in done.stdout   # never silent about what was left out
    counts = json.loads((tmp_path / "clean" / "log.jsonl").read_text("utf-8"))["counts"]
    assert counts["front/375/light"] == {"own": 0, "axe": None, "left_open_by_axe": None, "to_look_at": None}


@needs_browser
def test_every_planted_fault_is_found(tmp_path: Path):
    done, out = _run(tmp_path / "faulty", FAULTY, "--only", "front")
    assert done.returncode == 1
    for r in out["results"]:
        said = [f["check"] + ": " + f["text"] for f in r["faults"]]
        for words in ("lang: lang is «en»", "h1: 2 headings", "width: the page is", "keyboard: no visible focus on a «Uten fokus»", "keyboard: outside the window when it has focus: a «Utenfor»",
                      "keyboard: covered when it has focus: a «Dekket», by div#over", "keyboard: taken out of the keyboard's order: button «Tatt ut»", "keyboard: the keyboard is caught at button#trap", "keyboard: 1 controls not reached with Tab: a «Etter fellen»",
                      "keyboard: the search field is not reached", "keyboard: «Vis som» is not reached", "table: table «Uten hode» has no header cell", "table: table «Uten scope»: 1 of 1 header cells have no scope",
                      "requests: the page asks another host: http://other.invalid", "picture: svg", "picture: img"):
            assert any(s.startswith(words) for s in said), (words, said)


@needs_browser
def test_a_view_that_could_not_be_made_and_a_route_that_was_not_found_are_never_a_pass(tmp_path: Path):
    done, out = _run(tmp_path / "failed", FAILED, "--only", "front,form")
    assert done.returncode == 1
    of = {r["route"]: r for r in out["results"]}
    assert [f["check"] for f in of["front"]["faults"]] == ["view"]
    assert of["form"]["not_measured"].startswith("no link to one was found") and "NOT MEASURED" in done.stdout


@needs_browser
def test_an_address_that_does_not_answer_is_said_in_one_line_and_is_no_pass():
    done = subprocess.run([NODE, str(SCRIPT), "http://127.0.0.1:1", "--only", "front"], capture_output=True, text=True, timeout=60)
    assert done.returncode == 1 and done.stderr.startswith("NOT MEASURED: ") and done.stderr.count("\n") == 1


@needs_browser
def test_a_wrong_call_says_so():
    done = subprocess.run([NODE, str(SCRIPT), "http://127.0.0.1:1", "--only", "nowhere"], capture_output=True, text=True, timeout=60)
    assert done.returncode == 2 and "no such route: nowhere" in done.stderr


# What the first run found, held on the joined page in Chrome alone, so that it is held in CI too.
PRESS = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const frame = document.createElement("iframe"); frame.style.cssText = "width:375px;height:800px"; frame.src = "index.html#feedback"; document.body.append(frame);
frame.addEventListener("load", () => setTimeout(() => {
  const d = frame.contentDocument, w = frame.contentWindow, cut = "Forskrift om alkoholstyrke og mye annet som ikke får plass";
  const figure = w.focusGraph({ label: "Midten", sub: "Lov" }, [{ key: "henviser", nodes: [{ label: "§ 7", sub: "Matloven", hash: "bidra" }, { label: cut, sub: "Forskrift", hash: "bidra" }] }]);
  d.body.append(figure);
  const mark = d.createElement("p"); mark.className = "soft"; mark.innerHTML = "<mark>ord</mark>"; d.body.append(mark);
  document.getElementById("out").textContent = JSON.stringify({ heads: d.querySelectorAll("#view h1").length, focus: d.activeElement.id,
    boxes: [...figure.querySelectorAll("a")].map(a => ({ name: a.getAttribute("aria-label"), shown: [...a.querySelectorAll("text")].map(t => t.textContent).join(" ") })),
    mark: w.getComputedStyle(mark.firstChild).color === w.getComputedStyle(d.body).color });
}, 500));
</script>
"""


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")
def test_the_form_opened_directly_has_a_page_over_it_and_a_box_in_the_picture_is_named_with_the_words_it_shows(tmp_path: Path):
    (tmp_path / "index.html").write_text(join(SRC).replace('<script src="reader.js"></script>', ""), "utf-8")
    (tmp_path / "run.html").write_text(PRESS, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))
    assert out["heads"] == 1 and out["focus"] == "feedback-message" and out["mark"] is True
    whole, cut = out["boxes"]
    assert whole["name"].endswith(": § 7 Matloven") and whole["shown"] == "§ 7 Matloven"
    assert "…" in cut["shown"] and cut["shown"] in cut["name"] and "(Forskrift om alkoholstyrke og mye annet som ikke får plass, Forskrift)" in cut["name"]


def test_the_faults_the_first_run_found_stay_away():
    explore, services = (SRC / "explore.js").read_text("utf-8"), (SRC / "services.js").read_text("utf-8")
    assert 'el("th", {}' not in explore and 'el("th", {}' not in services   # every header cell has scope
    assert explore.count('role: "separator"') == explore.count('"aria-valuemin"') == 3 and '"aria-valuenow"' in explore
    assert '<a class="brand" href="#">' in (SRC / "page.html").read_text("utf-8")
    assert '.tick").addEventListener("focusin", e => e.target.scrollIntoView(' in explore   # a change with focus is not left behind the buttons


# What the texts axe leaves open stand on is read from the picture (issue #390). Each planted text has a contrast that can be worked out by hand.
PICTURE = """<!doctype html><html><body style="margin:0;background:#fff;font:20px sans-serif"><style>#g{background:linear-gradient(#000,#111)}</style>
<svg width="600" height="200"><rect width="600" height="100" fill="#000"/><text id="good" x="10" y="50" fill="#fff">Hvitt på svart</text>
<g opacity=".5"><text id="faded" x="10" y="150" fill="#000">Halvt borte</text></g><text id="outlined" x="300" y="50" fill="#000" stroke="#fff" stroke-width="8" style="paint-order:stroke">Kantet</text></svg>
<p id="g" style="color:#000">Svart på nesten svart <b id="inner" style="color:#fff">men dette er hvitt</b></p>
<div style="height:60px;overflow:auto"><div style="height:900px"></div><p id="below" style="color:#767676">Må rulles fram</p></div>
<p id="pale" style="background:linear-gradient(90deg,#000,#000 50%,#fff 50%);width:200px;color:#f4f4f4;margin:0">Lys tekst over svart og hvitt</p>
<div style="position:relative"><p id="hidden">Dekket</p><div style="position:absolute;inset:0;background:#fff"></div></div></body></html>"""


@needs_browser
def test_the_contrast_is_read_from_the_picture_where_axe_cannot_say(tmp_path: Path):
    (tmp_path / "p.html").write_text(PICTURE, "utf-8")
    names = ["good", "faded", "outlined", "g", "inner", "below", "pale", "hidden"]
    (tmp_path / "run.mjs").write_text(f"""import {{ createRequire }} from "node:module"; import {{ contrast }} from {json.dumps(SCRIPT.as_uri())};
const {{ chromium }} = createRequire({json.dumps(str(SCRIPT))})("playwright"), browser = await chromium.launch(), page = await (await browser.newContext()).newPage();
await page.goto({json.dumps((tmp_path / "p.html").as_uri())}); const before = await page.content();
const answers = await contrast(page, {json.dumps(["#" + n for n in names])});
console.log(JSON.stringify({{ answers, before, after: await page.content() }})); await browser.close();""", "utf-8")
    done = subprocess.run([NODE, str(tmp_path / "run.mjs")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    of = {n: a["ratio"] for n, a in zip(names, out["answers"], strict=True)}
    assert of["good"] > 20 and of["outlined"] > 20 and of["inner"] > 17   # an outline is what the letters stand on; an inner element keeps its own colour
    assert 3.8 < of["faded"] < 4.1 and of["g"] < 1.2 and 4.4 < of["below"] < 4.6   # half black on white is 3.95 to 1, #767676 is 4.54 to 1
    assert 1 < of["pale"] < 1.2   # half of it cannot be read, and the half that can does not hide that
    assert of["hidden"] is None   # what cannot be seen is left for a person, not passed
    assert out["before"] == out["after"]   # the page is put back as it was


# Utforsk itself, drawn from a small answer: a law four links away in a chain, so that every distance from the chosen node is there.
EXPLORE = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const frame = document.createElement("iframe"); frame.style.cssText = "width:1600px;height:900px"; frame.src = "index.html#utforsk"; document.body.append(frame);
frame.addEventListener("load", () => setTimeout(() => {
  const d = frame.contentDocument, w = frame.contentWindow, out = {};
  const c = d.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const rgb = colour => { c.clearRect(0, 0, 1, 1); c.fillStyle = colour; c.fillRect(0, 0, 1, 1); return [...c.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const light = v => v.map(x => (x /= 255) <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4).reduce((s, x, i) => s + x * [.2126, .7152, .0722][i], 0);
  for (const theme of ["light", "dark"]) {
    d.documentElement.dataset.theme = theme;
    out[theme] = [...d.querySelectorAll("#xp-graph .nd text")].map(t => {
      let seen = 1; for (let e = t; e.id !== "xp"; e = e.parentElement) seen *= w.getComputedStyle(e).opacity;
      const under = rgb(w.getComputedStyle(t).stroke), ink = rgb(w.getComputedStyle(t).fill).map((x, i) => x * seen + under[i] * (1 - seen));
      const [a, b] = [light(ink), light(under)];
      return [t.parentElement.getAttribute("class").split(" ")[1], (Math.max(a, b) + .05) / (Math.min(a, b) + .05)];
    });
  }
  const save = d.getElementById("xp-save"), panel = d.getElementById("xp-left").getBoundingClientRect(), box = save.getBoundingClientRect();
  out.save = { fits: save.scrollWidth <= save.clientWidth, inside: box.right <= panel.right, name: d.getElementById("xp-vname").getBoundingClientRect().width };
  document.getElementById("out").textContent = JSON.stringify(out);
}, 1500));
</script>
"""


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")
def test_the_names_in_utforsk_do_not_fade_with_the_distance_and_the_save_button_stays_in_its_panel(tmp_path: Path):
    laws = [{"id": f"law:{n}", "t": "law", "name": f"Prøvelov {n}"} for n in range(12)]
    edges = [{"k": "HENVISER_TIL", "s": "law:0", "o": "law:1"}, {"k": "HENVISER_TIL", "s": "law:1", "o": "law:2"}] + [{"k": "HENVISER_TIL", "s": "law:2", "o": f"law:{n}"} for n in range(3, 12)]
    answer = json.dumps({"build": {"id": "x", "law_data_as_of": {}}, "data": {"nodes": laws, "edges": edges, "news": []}})
    stub = f"<script>const api = async () => ({answer});</script>"   # reader.js answers from the data files; here is no build
    (tmp_path / "index.html").write_text(join(SRC).replace('<script src="reader.js"></script>', stub), "utf-8")
    (tmp_path / "run.html").write_text(EXPLORE, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))
    for theme in ("light", "dark"):
        assert {far for far, _ in out[theme]} >= {"d0", "d1", "d2"}, out   # the chosen one, its neighbour and one farther away have names
        assert [x for x in out[theme] if x[1] < 4.5] == [], theme
    assert out["save"]["fits"] and out["save"]["inside"] and out["save"]["name"] > 100, out["save"]


def test_the_battery_waits_for_the_route_to_move_the_keyboard_before_it_walks():
    """QA on #228: "Henter …" can go before the view has all it waits for (the laws wait for /build); the Tab walk started
    before route() moved the focus to #view and jumped. The check waits for that move on every address but the two that
    put the focus elsewhere, and leaves a view that never takes it to the walk to report."""
    opened = CODE[CODE.index("async function open("):CODE.index("// Follows the first link")]
    assert opened.index("Henter …") < opened.index('document.activeElement.id === "view"') < opened.index("page.evaluate(inPage)")
    assert "(utforsk|feedback)" in opened
    share = (SRC / "share.js").read_text("utf-8")
    assert re.search(r'name === "utforsk"\) \{ exploreView\.open\(args\[0\]\); return; \}', share) and "if (name) view.focus({ preventScroll: true }); })" in share
