"""What the testers met with the keyboard, on a phone and in English on 29 December 2026."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
SRC = SITE / "src"


def _file(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _run(script: str):
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _phone(sheet: str) -> str:
    return " ".join(re.sub(r"\s+", " ", block) for block in re.findall(r"@media \(max-width: 760px\) \{(.*?)\n\}", _file(sheet), re.S))


def test_the_button_that_takes_the_place_of_the_pressed_one_gets_the_focus():
    code = _file("grunn.js")
    begins = code.index("{\n  const fill = Element.prototype.replaceChildren;")
    keeper = code[begins: code.index("\n}\n", begins) + 3]
    got = _run("""
const document = { activeElement: null };
class Element {
  constructor(tag, id, words) { Object.assign(this, { tagName: tag, id, textContent: words || "", kids: [], isConnected: true }); }
  getAttribute() { return null; }
  contains(e) { return e === this || this.kids.some((k) => k.contains(e)); }
  closest() { return null; }
  querySelectorAll(tag) { return this.kids.filter((k) => k.tagName === tag); }
  focus() { document.activeElement = this; }
}
Element.prototype.replaceChildren = function (...k) { this.kids.forEach((x) => (x.isConnected = false)); if (this.kids.includes(document.activeElement)) document.activeElement = null; this.kids = k; };
""" + keeper + """
const box = new Element("DIV", "box"), make = () => [new Element("BUTTON", "", "Lover"), new Element("BUTTON", "", "Penger")], out = [];
box.replaceChildren(...make()); box.kids[1].focus(); box.replaceChildren(...make());
out.push(document.activeElement === box.kids[1]);
box.replaceChildren(new Element("BUTTON", "", "Lover")); out.push(document.activeElement);
box.replaceChildren(...make()); out.push(document.activeElement);
console.log(JSON.stringify(out));""")
    assert got == [True, None, None], "only one that had the focus, and only where the same button is there again"


def test_an_arrow_in_the_list_of_kommuner_opens_it_and_does_not_choose():
    code = _file("grunn.js")
    ask = code[code.index("const askFirst = "): code.index("\n};\n", code.index("const askFirst = ")) + 4]
    got = _run(ask + """
const press = (key, more) => { let opened = 0, stopped = 0; askFirst({ key, ...more, target: { showPicker: () => opened++ }, preventDefault: () => stopped++ }); return [opened, stopped]; };
console.log(JSON.stringify([press("ArrowDown"), press("ø"), press("Tab"), press("Enter"), press("a", { ctrlKey: true })]));""")
    assert got == [[1, 1], [1, 1], [0, 0], [0, 0], [0, 0]]
    assert _file("kommune.js").count("onkeydown: askFirst") == 1


def test_the_kommune_is_chosen_in_the_menu_and_not_once_more_beside_the_map():
    """The owner on 30 December 2026: the main menu already has "Velg kommune"."""
    assert "stedTree(p)" in _file("kart-filter.js"), "the menu has the list"
    rail = _file("tilstand.js")
    assert "Din kommune" not in rail and "lockTo(" not in rail


def test_the_names_stay_when_a_table_is_moved_on_a_phone():
    assert "#rows .nm { position: sticky; left: 0 !important; }" in _phone("stil-ramme.css")


def test_in_full_screen_on_a_phone_the_picture_has_the_room_under_the_bar():
    phone = _phone("stil-flater.css")
    assert "grid-template-rows: auto minmax(0, 1fr);" in phone and "#app.full #stage { height: auto; }" in phone and "isolation: isolate;" in phone


def test_the_kommune_goes_along_to_the_other_language():
    """The rest of the choices stay behind: the names of columns are in them."""
    code = _file("tilstand.js")
    carry = code[code.index("function sameKommune() {"):]
    got = _run("""
const STORE = "lovgraf.a", STOREEN = "lovgraf.b", EN = false, kept = { "lovgraf.b": JSON.stringify({ v: 8, s: { min: { sort: "Name" } }, lock: "0301" }) },
  localStorage = { getItem: (k) => kept[k] ?? null, setItem: (k, v) => (kept[k] = v) };
let store = { lock: "4631", home: "k4631", s: { min: { sort: "Navn" } } };
""" + carry + """
sameKommune(); const one = JSON.parse(kept[STOREEN]);
store = { s: {} }; sameKommune();
console.log(JSON.stringify([one, JSON.parse(kept[STOREEN])]));""")
    assert got == [{"v": 8, "s": {"min": {"sort": "Name"}}, "lock": "4631", "home": "k4631"}, {"v": 8, "s": {"min": {"sort": "Name"}}}]


def test_a_label_with_a_colon_is_in_english_and_per_cent_is_written_in_one_way():
    code = _file("grunn.js")
    shown = code[code.index("const asShown = "): code.index("\n};\n", code.index("const asShown = ")) + 4]
    got = _run('const EN = true, DRAFT = {}, ASIS = new Set(), WORDS = { Fylke: "County", "tjenester": "services" };\n' + shown + """
console.log(JSON.stringify(["Fylke:", "Fylke: ", "tjenester.", "4,2 %", "Oslo:"].map(asShown)));""")
    assert got == ["County:", "County: ", "services.", "4,2%", "Oslo:"]


def _part_of(name: str, begins: str, ends: str) -> str:
    code = _file(name)
    at = code.index(begins)
    return code[at: code.index(ends, at)]


SMALL = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), said = {};
  const at = async (width, height, what) => {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.goto(PAGE);
    await page.evaluate(CODE);
    const got = await what(page);
    await page.close();
    return got;
  };
  const inside = (page, q) => page.evaluate((q) => { const r = document.querySelector(q).getBoundingClientRect(); return r.height > 0 && r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight; }, q);
  for (const width of [320, 390, 768, 1600]) said[width] = await at(width, 664, async (page) => {
    const few = await page.evaluate(() => (navFit(), document.getElementById("top").classList.contains("few")));
    if (!few) return { few, all: (await Promise.all(NAMES.map((n) => inside(page, `#top [data-u="${n}"]`)))).every(Boolean) };
    await page.click("#mny");
    const names = await page.locator("#navm button:visible").allInnerTexts(), current = await page.locator("#navm [aria-current]").innerText(), icons = await inside(page, "#top .tr"), here = await inside(page, "#top [aria-current]");
    await page.click("#mny");
    const shut = !(await page.locator("#navm").isVisible());
    await page.click("#mny");
    await page.click("#navm button:nth-child(6)");
    return { few, names, current, icons, here, shut, went: await page.evaluate(() => window.went), gone: !(await page.locator("#navm").isVisible()), fits: await page.evaluate(() => document.getElementById("top").scrollWidth <= innerWidth) };
  });
  said.details = await at(640, 360, async (page) => {
    await page.evaluate(() => scrollTo(0, document.getElementById("tab").offsetTop));
    const before = await page.evaluate(() => document.getElementById("det").getBoundingClientRect().bottom);
    await page.evaluate(() => seeDet());
    return page.evaluate((before) => { const h = document.querySelector("#det h2").getBoundingClientRect(), t = document.getElementById("time").getBoundingClientRect(); return [before <= 0, h.top >= t.bottom, h.bottom <= innerHeight, document.activeElement.tagName]; }, before);
  });
  said.cut = await at(390, 664, (page) => page.evaluate(() => { const b = document.querySelector("#top [aria-current]"); navFit(); b.append(Object.assign(document.createElement("span"), { style: "display:inline-flex;width:14px" })); return b.scrollWidth > b.clientWidth; }));
  said.wide = await at(1600, 700, (page) => page.evaluate(() => (seeDet(), document.activeElement.tagName)));
  console.log(JSON.stringify(said));
  await browser.close();
})();
"""


def test_on_a_small_window_every_surface_has_a_way_in_and_the_details_come_into_view(tmp_path):
    """Issues #1326 and #1327: two of seven surfaces were seen on a phone and nothing said there were more, and a press on a row could open the details above the window."""
    if not shutil.which("node") or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    names = re.findall(r'^    \["([^"]+)", \[', _part_of("pyramide.js", "const NAV = [", "  PART = {"), re.M)
    assert len(names) == 7 and names[0] == "Tvillingen" and names[5] == "Kommune"
    style = "".join(_file(f"stil-{name}.css") for name in ("ramme", "flater", "meny", "sprak"))
    row = "".join(f'<button type=button data-u="{n}"{" aria-current=page" if n == "Forvaltningen" else ""}>{n}</button>' for n in names)
    page = tmp_path / "small.html"
    page.write_text(f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><style>{style}</style><body><div id=app class=det>
<nav id=top><div class=brand><a class=code href="#"><svg class=kim></svg></a><a class=name href="#">Forvaltningstvilling</a></div><button type=button id=mny popovertarget=navm>Meny</button>{row}<span></span>
<div class=tr><button id=topq type=button>i</button><button id=fbb type=button>i</button><button id=omb type=button>i</button><a class=lang href="#">i</a><button id=dn type=button title="Bytt til mørk visning">i</button></div></nav>
<aside id=rail style="height:600px"></aside><section id=time style="height:92px"></section><main id=stage></main><aside id=det style="height:700px"><h2>En lov</h2></aside><section id=tab style="height:560px"></section></div>
<nav id=navm popover></nav>""", "utf-8")
    code = """window.$ = (id) => document.getElementById(id); window.clamp = (v, a, b) => Math.min(b, Math.max(a, v)); window.NAV = NAMES.map((n) => [n, [n.toLowerCase()]]); window.navGo = (w) => (window.went = w);
window.el = (t, a, ...k) => { const n = document.createElement(t); for (const x in a) x.startsWith("on") ? (n[x] = a[x]) : n.setAttribute(x, a[x]); n.append(...k); return n; };
""".replace("NAMES", json.dumps(names)) + _part_of("samme-tid.js", "function navFit() {", 'let fq = "",') + _part_of("detaljer.js", "function seeDet() {", "\nfunction body(") + """
Object.assign(window, { navFit, menuFill, menuPlace, seeDet });""" + _part_of("om.js", '  $("navm").onbeforetoggle', "  // A press outside")
    said = _run("const PAGE = " + json.dumps(page.as_uri()) + ", NAMES = " + json.dumps(names) + ", CODE = " + json.dumps(code) + ";" + SMALL)
    for width in ("320", "390", "768"):
        assert said[width] == {"few": True, "names": names + (["Bytt til mørk visning"] if width != "768" else []), "current": "Forvaltningen", "icons": True, "here": True, "shut": True, "went": "Kommune", "gone": True, "fits": True}, width
    assert said["cut"] is False, "the longest name has its room on a phone"
    assert said["1600"] == {"few": False, "all": True}
    assert said["details"] == [True, True, True, "H2"], "under the timeline, which stands still at the top"
    assert said["wide"] == "BODY", "beside the table the details are in view already"
    choose = _part_of("detaljer.js", "function choose(r) {", "\n}\n")
    assert "if (sel) seeDet();" in choose
    assert 'id: "mny", popovertarget: "navm"' in _file("om.js") and "navFit();" in _part_of("samme-tid.js", "function navMark() {", "\n}\n")


def test_the_window_of_hypotheses_can_be_closed_from_where_it_opens(tmp_path):
    """Issue #1326: it opened in the middle of a long list, «Lukk» was three screens down, and a press outside did nothing."""
    if not shutil.which("node") or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    page = tmp_path / "window.html"
    page.write_text(f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><style>{_file('stil-ramme.css')}{_file('stil-flater.css')}{_file('stil-meny.css')}</style><body><dialog id=dlg></dialog>", "utf-8")
    stubs = """const $ = (id) => document.getElementById(id), el = (t, a, ...k) => { const n = document.createElement(t); for (const x in a) x.startsWith("on") ? (n[x] = a[x]) : n.setAttribute(x, a[x]); n.append(...k.flat(9).filter((c) => c != null)); return n; },
  nf = String, S = { focus: new Set() }, A = {}, isKI = () => false, out = () => "", restsOn = () => null, follow = () => {}, kib = () => el("p", { class: "kiw" }, "Laget av KI. Ikke validert"),
  L = Array.from({ length: 9 }, (_, i) => ({ id: "h" + i, name: () => "Forslag " + i, fact: () => "Et faktum.", read: "Fordi det betyr noe. ".repeat(20) })), acts = () => L, actOf = () => [];
"""
    code = stubs + _part_of("forslag.js", "function suggest(one) {", "\n}\n") + "\n}\n" + _part_of("om.js", "  let outside = false;", "  $(\"betam\")") + "window.open5 = () => suggest(L[5]);"
    said = _run("""const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 390, height: 664 } });
  await page.goto(""" + json.dumps(page.as_uri()) + """);
  await page.addScriptTag({ content: """ + json.dumps("{" + code + "}") + """ });
  const seen = (q) => page.evaluate((q) => { const e = document.querySelector(q), r = e.getBoundingClientRect(); return e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + 8)); }, q), isOpen = () => page.evaluate(() => document.getElementById("dlg").open), out = [];
  await page.evaluate(() => open5()); await page.waitForTimeout(300);
  out.push(await page.evaluate(() => document.getElementById("dlg").scrollTop > 400), await seen(".sgh .btn"), await seen("#sug-h5 label"));
  await page.mouse.click(195, 400); out.push(await isOpen());
  await page.mouse.move(195, 400); await page.mouse.down(); await page.mouse.move(3, 3); await page.mouse.up(); out.push(await isOpen());
  await page.mouse.click(3, 3); out.push(await isOpen());
  await page.evaluate(() => { open5(); document.getElementById("dlg").append(document.createElement("form")); });
  await page.mouse.click(3, 3); out.push(await isOpen());
  await page.click(".sgh .btn"); out.push(await isOpen());
  console.log(JSON.stringify(out));
  await browser.close();
})();""")
    assert said == [True, True, True, True, True, False, True, False], "a press inside, a drag from the inside and a window with a form do not close it"


def test_the_figures_do_not_run_by_themselves_where_the_stop_button_is_not_seen():
    """Issue #1327: on a phone the figures changed for a quarter of a minute, with «Pause» two screens down."""
    code = _part_of("pyramide.js", "const onScreen = ", "const busy = ")
    got = _run("""
let playing, last, timed, held = false, innerWidth, innerHeight = 664, top0;
const calm = false, S = {}, A = { id: "tvillingen" }, wake = () => {}, $ = () => ({ getBoundingClientRect: () => ({ top: top0, bottom: top0 + 92 }) });
""" + code + """
console.log(JSON.stringify([[390, 1190], [390, 300], [1440, 1190], [390, -200]].map(([w, t]) => { innerWidth = w; top0 = t; playing = false; Object.assign(S, { from: 0, to: 9, t: 9 }); autoplay(); return [playing, S.t]; })));""")
    assert got == [[False, 9], [True, 0], [True, 0], [False, 9]]


def test_the_yellow_button_is_what_a_finger_meets_wherever_the_reader_has_scrolled(tmp_path):
    """Issue #1623: on a phone it lay under the picture and the table, and a tap opened a row."""
    if not shutil.which("node") or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    style = "".join(_file(f"stil-{name}.css") for name in ("ramme", "flater", "meny", "sprak"))
    page = tmp_path / "button.html"
    page.write_text(f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><style>{style}</style><body><div id=app>
<nav id=top><div class=tr><button id=fbb class=big type=button><svg width=22 height=22></svg><span>Rapporter feil og ideer</span></button></div></nav>
<aside id=rail style="height:900px"></aside><section id=time style="height:92px"></section><main id=stage style="height:900px"></main><section id=tab style="height:1400px"></section></div>""", "utf-8")
    said = _run("""const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 375, height: 700 } });
  await page.goto(""" + json.dumps(page.as_uri()) + """);
  const met = (q) => page.evaluate((q) => { scrollTo(0, q ? document.querySelector(q).offsetTop : 0); const b = document.getElementById("fbb"), r = b.getBoundingClientRect(); return [r.bottom <= innerHeight && r.top > innerHeight - 90, b.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)), scrollY > 0]; }, q);
  console.log(JSON.stringify([await met(""), await met("#stage"), await met("#tab")]));
  await browser.close();
})();""")
    assert said == [[True, True, False], [True, True, True], [True, True, True]], "[at the foot of the window, on top, scrolled]"
