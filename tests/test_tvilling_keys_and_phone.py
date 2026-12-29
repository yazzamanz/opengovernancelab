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
    assert _file("kommune.js").count("onkeydown: askFirst") == 1 and _file("tilstand.js").count("onkeydown: askFirst") == 1


def test_the_names_stay_when_a_table_is_moved_on_a_phone():
    assert "#rows .nm { position: sticky; left: 0 !important; }" in _phone("stil-ramme.css")


def test_in_full_screen_on_a_phone_the_picture_has_the_room_under_the_bar():
    phone = _phone("stil-flater.css")
    assert "grid-template-rows: auto minmax(0, 1fr);" in phone and "#app.full #stage { height: auto; }" in phone and "isolation: isolate;" in phone


def test_the_kommune_goes_along_to_the_other_language():
    """The rest of the choices stay behind: the names of columns are in them."""
    code = _file("sprak.js")
    carry = code[code.index("function sameKommune() {"): code.index("function langLink() {")]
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
    got = _run('const EN = true, WORDS = { Fylke: "County", "tjenester": "services" };\n' + shown + """
console.log(JSON.stringify(["Fylke:", "Fylke: ", "tjenester.", "4,2 %", "Oslo:"].map(asShown)));""")
    assert got == ["County:", "County: ", "services.", "4,2%", "Oslo:"]
