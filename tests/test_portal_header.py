"""The header (issue #298): the search in it, one or two short rows on a wide screen, and a folded menu on a phone."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

from portal_no_build import NO_BUILD, READER

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
PAGE = (SRC / "page.html").read_text("utf-8")
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)


def test_the_order_in_the_page_is_brand_menu_search_tools_and_the_search_band_is_gone():
    marks = ['class="brand"', 'id="meny-knapp"', 'id="meny"', 'id="search"', 'id="vis-som"', 'id="tema"', 'aria-label="Om prosjektet"', 'id="status"', "</header>", '<main id="view"']
    places = [PAGE.index(m) for m in marks]
    assert places == sorted(places) and "searchband" not in PAGE and "searchband" not in (SRC / "styles.css").read_text("utf-8")


def test_the_search_keeps_its_label_its_hint_and_its_role_for_a_screen_reader():
    form = PAGE[PAGE.index('<form id="search"'):PAGE.index("</form>")]
    assert 'role="search"' in form and '<label for="q">Søk i lover, forskrifter, tjenester og kommuner</label>' in form
    assert 'aria-describedby="q-hint"' in form and 'id="q-hint"' in form and "barnehage*" in form
    assert "<select" not in form and 'aria-label="Søk"' in form   # one field: where the hits come from is chosen on the page with the hits
    assert '<span>Privat initiativ · ikke en offentlig tjeneste</span>' in PAGE


def test_the_band_over_the_header_says_how_far_the_portal_has_come_and_the_header_has_the_name():
    band = PAGE[PAGE.index('<aside class="stage"'):PAGE.index("</aside>")]
    assert "<strong>TEST / BETA</strong>" in band and "andre halvår 2027" in band and PAGE.index("</aside>") < PAGE.index('<header class="top">')
    assert "<strong>Forvaltningstvilling Norge</strong>" in PAGE and "Lovgraf Norge" not in PAGE


def test_the_logo_is_drawn_in_the_page_and_the_tab_has_the_same_drawing_as_a_phone():
    mark = PAGE[PAGE.index('<span class="mark"'):PAGE.index('<a class="name"')]
    icon = (ROOT / "site" / "portal" / "favicon.svg").read_text("utf-8")
    shapes = lambda svg: re.findall(r'<(?:path|circle|rect)[^>]*?((?: (?:d|cx|cy|r|rx)="[^"]+")+)', svg)  # noqa: E731
    small = mark[mark.index('<svg class="small"'):]
    assert mark.count("<svg") == 2 and 'aria-hidden="true"' in mark and "href" not in mark   # nothing is fetched for it
    assert shapes(small) == shapes(icon) and len(shapes(icon)) == 7
    ids = re.findall(r'id="([^"]+)"', mark)
    assert sorted(ids) == sorted(re.findall(r"url\(#([^)]+)\)", mark)) == ["logo-s", "logo-w"]
    styles = (SRC / "styles.css").read_text("utf-8")
    assert all(styles.count(f"--logo-{n}:") == 3 for n in (1, 2, 3))   # light, dark by the system, dark by the reader's choice


def test_the_logo_leads_to_the_code_and_the_name_to_the_twin():
    """The owner, 29 Dec 2026. The link gets its address from el(), as every link out of the portal, and a name, since the drawing is hidden from screen readers."""
    brand = PAGE[PAGE.index('<div class="brand">'):PAGE.index('id="meny-knapp"')]
    code, name = re.findall(r"<a [^>]*>", brand)
    assert code == '<a class="code">' and 'el("a", { class: "code", href: REPO, title: says, "aria-label": says }' in (SRC / "share.js").read_text("utf-8")
    assert name == '<a class="name" href="tvilling/">' and brand.index('class="mark"') < brand.index(name)


RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms));
async function at(width, steps, font, date) {
  const frame = document.createElement("iframe"); frame.style.cssText = "width:" + width + "px;height:900px;border:0"; frame.src = "index.html"; document.body.append(frame);
  await new Promise(r => frame.addEventListener("load", r)); await wait(300);
  const d = frame.contentDocument, w = frame.contentWindow, box = id => d.getElementById(id).getBoundingClientRect(), shown = node => !!node.offsetParent;
  // Issue #367: the header as a reader has it, with the day of the data shown (the widest the page writes it), and in a named font.
  if (font) d.body.style.fontFamily = '"' + font + '"';
  if (date) { const pill = d.getElementById("status"); pill.hidden = false; pill.textContent = "Lover per 22.12.2026 \u00b7 forskrifter per 22.12.2026"; }
  if (font || date) await wait(100);
  const read = () => ({ header: Math.round(d.querySelector("header.top").getBoundingClientRect().height), button: shown(d.getElementById("meny-knapp")), expanded: d.getElementById("meny-knapp").getAttribute("aria-expanded"),
    menu: shown(d.getElementById("meny")), tools: shown(d.getElementById("tema")), role: shown(d.getElementById("vis-som")), search: shown(d.getElementById("q")), sideways: d.documentElement.scrollWidth - d.documentElement.clientWidth,
    searchRow: Math.round(box("q").top - d.querySelector(".brand").getBoundingClientRect().top), sticky: w.getComputedStyle(d.querySelector("header.top")).position, label: Math.round(d.querySelector("#search > label").getBoundingClientRect().width),
    field: Math.round(box("q").width), order: outOfOrder(), cut: cut(), words: d.getElementById("q").placeholder, skip: skipShows() });
  // The skip link when the keyboard reaches it: what stands at its middle on the screen is the link itself, not the header over it.
  function skipShows() {
    const link = d.querySelector("a.skip"), before = d.activeElement; link.focus();
    const b = link.getBoundingClientRect(), top = d.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2), seen = top === link && b.left >= 0 && b.top >= 0;
    if (before && before.focus) before.focus(); else link.blur();
    return seen;
  }
  // The stops of the keyboard in the header, in the order of the page, and those that stand before the stop ahead of them on
  // the screen: higher up, or further left on the same row.
  function outOfOrder() {
    const stops = [...d.querySelectorAll("header.top a, header.top button, header.top input, header.top select")].filter(shown).map(n => { const b = n.getBoundingClientRect(); return { name: n.id || n.textContent.trim().slice(0, 12), top: b.top + b.height / 2, left: b.left }; });
    return stops.filter((s, i) => i && (s.top < stops[i - 1].top - 14 || (Math.abs(s.top - stops[i - 1].top) <= 14 && s.left < stops[i - 1].left))).map(s => s.name);
  }
  // The field's own words, when they do not fit in it.
  function cut() {
    const wide = (words, like, part) => { const c = d.createElement("canvas").getContext("2d"), s = w.getComputedStyle(like), size = part ? w.getComputedStyle(like, part).fontSize : s.fontSize; c.font = s.fontWeight + " " + size + " " + s.fontFamily; return c.measureText(words).width; };
    // clientWidth of a search field leaves its padding out in Chrome, so the room is measured from the outer width.
    const room = (node, extra) => { const s = w.getComputedStyle(node); return node.offsetWidth - ["paddingLeft", "paddingRight", "borderLeftWidth", "borderRightWidth"].reduce((n, side) => n + parseFloat(s[side]), 0) - extra; };
    const q = d.getElementById("q");
    return [wide(q.placeholder, q, "::placeholder") > room(q, 0) ? "field" : null].filter(Boolean);
  }
  const out = { start: read() };
  if (steps) {
    d.getElementById("meny-knapp").click(); out.open = read();
    w.location.hash = "bidra"; await wait(300); out.afterGoing = read();
    d.getElementById("meny-knapp").click(); d.getElementById("q").focus(); d.dispatchEvent(new w.KeyboardEvent("keydown", { key: "Escape" })); out.escapeInField = read();
    d.getElementById("meny-knapp").focus(); d.dispatchEvent(new w.KeyboardEvent("keydown", { key: "Escape" })); out.afterEscape = read(); out.focus = d.activeElement.id;
  }
  frame.remove(); return out;
}
// A font this machine has draws a word another width than the two fallbacks do.
function has(font) { const c = document.createElement("canvas").getContext("2d"), wide = f => { c.font = "72px " + f; return c.measureText("Lovgraf mmmlli 0123").width; }; return wide('"' + font + '", monospace') !== wide("monospace") || wide('"' + font + '", serif') !== wide("serif"); }
(async () => {
  const dated = {}; for (const font of ["", "Inter", "DejaVu Sans", "Liberation Sans"]) if (!font || has(font)) { dated[font] = {}; for (const width of [1152, 1280, 1366, 1440, 1600, 1759]) dated[font][width] = (await at(width, false, font, true)).start; }
  document.getElementById("out").textContent = JSON.stringify({ phone: await at(375, true), mid: await at(1440, false), wide: await at(1920, false), widest: await at(2016, false), dated });
})();
</script>
"""


@pytest.fixture(scope="module")
def seen(tmp_path_factory) -> dict:
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to measure the header")
        pytest.skip("Chrome or Chromium is needed to measure the header")
    tmp = tmp_path_factory.mktemp("header")
    (tmp / "index.html").write_text(join(SRC).replace(READER, NO_BUILD), "utf-8")
    (tmp / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", "--window-size=2000,1200", f"--user-data-dir={tmp / 'profile'}",
                           "--virtual-time-budget=30000", "--dump-dom", (tmp / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))


def test_on_a_phone_the_header_is_the_brand_the_button_and_the_search(seen: dict):
    start = seen["phone"]["start"]
    assert start["header"] <= 150 and start["button"] and start["expanded"] == "false" and start["search"]   # with the row for the day of the data
    assert not start["menu"] and not start["tools"] and start["role"] and start["sideways"] <= 0 and start["sticky"] != "sticky"


def test_the_button_opens_the_menu_and_the_tools_and_they_close_on_another_address_and_on_escape(seen: dict):
    phone = seen["phone"]
    assert phone["open"]["expanded"] == "true" and phone["open"]["menu"] and phone["open"]["tools"] and phone["open"]["sideways"] <= 0
    assert phone["afterGoing"]["expanded"] == "false" and not phone["afterGoing"]["menu"]
    assert phone["afterEscape"]["expanded"] == "false" and not phone["afterEscape"]["menu"] and phone["focus"] == "meny-knapp"


def test_the_keyboard_goes_the_way_the_eye_does_at_every_width_also_with_the_menu_open(seen: dict):
    """QA on PR 356: the open menu was drawn under the search and stood before it in the page (WCAG 2.4.3)."""
    assert seen["phone"]["start"]["order"] == [] and seen["phone"]["open"]["order"] == []
    assert seen["mid"]["start"]["order"] == [] and seen["wide"]["start"]["order"] == []
    styles = (SRC / "styles.css").read_text("utf-8")
    header = styles[styles.index("/* topp (issue #298)"):styles.index("input[type=search], select, textarea {")]
    assert not re.search(r"(?<![a-z-])order\s*:", re.sub(r"/\*.*?\*/", "", header, flags=re.S)) and "grid-area" not in header


def test_the_search_controls_show_their_words_whole_at_every_width(seen: dict):
    assert seen["phone"]["start"]["cut"] == [] and seen["phone"]["open"]["cut"] == [] and seen["mid"]["start"]["cut"] == [] and seen["wide"]["start"]["cut"] == [] and seen["widest"]["start"]["cut"] == []


def test_the_field_says_what_it_finds_in_the_same_words_at_every_width(seen: dict):
    assert all(seen[size]["start"]["words"] == "Søk lov, tjeneste, kommune" for size in ("phone", "mid", "wide", "widest"))


def test_the_skip_link_shows_when_the_keyboard_reaches_it_also_over_the_header_that_stays_at_the_top(seen: dict):
    """QA on PR 356, round 2: the sticky header lay over the focused link from 1152 px up (WCAG 2.4.7)."""
    assert seen["phone"]["start"]["skip"] and seen["mid"]["start"]["skip"] and seen["wide"]["start"]["skip"]


def test_escape_in_the_search_field_is_the_fields_own_and_leaves_the_menu_open(seen: dict):
    assert seen["phone"]["escapeInField"]["expanded"] == "true"


def test_the_label_is_for_a_screen_reader(seen: dict):
    assert all(seen[size]["start"]["label"] <= 1 for size in ("phone", "mid", "wide"))


def test_on_a_wide_screen_nothing_is_folded_and_the_header_is_short_and_stays_at_the_top(seen: dict):
    for size, tallest in (("mid", 125), ("wide", 105)):
        start = seen[size]["start"]
        assert not start["button"] and start["menu"] and start["tools"] and start["search"], size
        assert start["header"] <= tallest and start["sticky"] == "sticky" and start["sideways"] <= 0, (size, start["header"])


def test_on_the_widest_screens_the_search_stands_in_the_first_row(seen: dict):
    assert abs(seen["wide"]["start"]["searchRow"]) <= 12 and seen["mid"]["start"]["searchRow"] > 30


def test_between_the_two_wide_layouts_the_search_field_is_at_least_320_pixels_and_the_header_no_taller(seen: dict):
    """Issue #367: with the day of the data shown, the field was 160 to 280 pixels at 1440. It is measured in the page's own
    font here and in each of Inter, DejaVu Sans and Liberation Sans that this machine has."""
    assert "" in seen["dated"]
    for font, widths in seen["dated"].items():
        for width, start in widths.items():
            assert start["field"] >= 320 and start["sideways"] <= 0 and start["cut"] == [], (font, width, start["field"])
        at_1440 = widths["1440"]
        assert at_1440["header"] <= 117 and at_1440["order"] == [] and at_1440["searchRow"] > 30, (font, at_1440["header"], at_1440["order"])


def test_the_front_page_and_every_demo_name_the_icon_and_may_load_it():
    """The export puts /tvilling/ and demo/<name>/ beside favicon.svg. A demo's own content policy must let the picture through."""
    site = ROOT / "site"
    demos = sorted((site / "portal" / "demo").glob("*/index.html"))
    assert demos
    for path, address in [(site / "tvilling" / "src" / "page.html", "../favicon.svg"), *((demo, "../../favicon.svg") for demo in demos)]:
        page = path.read_text("utf-8")
        assert re.findall(r'<link rel="icon" href="([^"]+)"', page) == [address], path
        if "Content-Security-Policy" in page:
            assert "img-src 'self' data:" in page, path
