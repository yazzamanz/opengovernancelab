"""The list in the menu «Kommune»: first the county, then one kommune or more (the owner, 30 December 2026). One alone is kept as the kommune the reader works with,
several as the filter, and the page is never left with both."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _between(name: str, start: str, end: str) -> str:
    text = (SRC / name).read_text("utf-8")
    return text[text.index(start): text.index(end, text.index(start))]


CODE = "\n".join([
    """const KS = { rows: [["0301", "Oslo", "Oslo"], ["4601", "Bergen", "Vestland"], ["4624", "Bjørnafjorden", "Vestland"], ["1103", "Stavanger", "Rogaland"], ["1108", "Sandnes", "Rogaland"]]
  .map(([code, name, fylke]) => ({ id: "k" + code, code, name, fylke, level: "k" })) };
const komName = (c) => KS.rows.find((r) => r.code === c).name, done = [];
let store = {}, A = { id: "krav" }, minAt = "", CTX = {}, HOME = "", deskKey = "x";
const flt = (n) => (store.flt ||= {})[n] || {}, navMark = () => {}, toast = (w) => done.push(w);
async function pickDo(C) { done.push(C.join()); }
""",
    _between("samme-tid.js", "const FY = {},", "  stedL = () =>").rstrip().rstrip(",") + ";",
    "const " + _between("samme-tid.js", "stedL = () =>", "  stedOn = ").strip().rstrip(",") + ";",
    "const " + _between("samme-tid.js", "stedK = () =>", "/* ---- Which kommuner"),
    "const " + _between("kart-filter.js", "places = () =>", "  many = ").strip().rstrip(",") + ";",
    _between("samme-tid.js", "const pickC = () =>", "/* The page follows the choice"),
    "const now = () => ({ lock: store.lock || null, sted: store.flt?.Kommune?.sted || null, place: CTX.place || null, shown: pickL().map(pickW) });",
])


def _run(steps: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(CODE + "(async () => {" + steps + "})();")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_one_kommune_is_the_one_to_work_with_and_several_are_the_filter():
    got = _run("""const out = []; fyOf("");
setSted("Vestland", "4601", true); out.push(now()); setSted("Rogaland", "1103", true); out.push(now());
setSted("Vestland", "4601", false); out.push(now()); setSted("Rogaland", "1103", false); out.push(now());
console.log(JSON.stringify(out));""")
    assert got == [
        {"lock": "4601", "sted": None, "place": "4601", "shown": ["Bergen"]},
        {"lock": None, "sted": ["k:4601", "k:1103"], "place": None, "shown": ["Bergen", "Stavanger"]},
        {"lock": "1103", "sted": None, "place": "1103", "shown": ["Stavanger"]},
        {"lock": None, "sted": None, "place": None, "shown": []},
    ]


def test_a_whole_county_is_one_tick_and_one_kommune_can_be_taken_out_of_it():
    got = _run("""const out = []; fyOf("");
setSted("Rogaland", "", true); out.push(now()); setSted("Rogaland", "1108", false); out.push(now());
setSted("Rogaland", "1108", true); out.push(now()); setSted("Rogaland", "", false); setSted("Oslo", "", true); out.push(now());
console.log(JSON.stringify(out));""")
    assert [(x["lock"], x["shown"]) for x in got] == [(None, ["Hele Rogaland"]), ("1103", ["Stavanger"]), (None, ["Hele Rogaland"]), ("0301", ["Oslo"])]


def test_the_theme_stays_when_the_kommuner_change():
    got = _run("""fyOf(""); store.flt = { Kommune: { ktema: ["Skole"], sted: ["k:4601", "k:1103"] } };
setSted("Rogaland", "1103", false); console.log(JSON.stringify([store.lock, store.flt.Kommune]));""")
    assert got == ["4601", {"ktema": ["Skole"]}]


def test_a_shared_view_shows_its_own_kommuner_as_chosen():
    got = _run("""fyOf(""); store.lock = "4601"; A = { id: "min" }; minAt = "1103,0301"; const seen = pickL().map(pickW);
A = { id: "krav" }; console.log(JSON.stringify([seen, pickL().map(pickW)]));""")
    assert got == [["Oslo", "Stavanger"], ["Bergen"]]


def test_only_the_last_of_quick_ticks_is_drawn():
    got = _run("""fyOf(""); setSted("Vestland", "4601", true); setSted("Vestland", "4624", true); setSted("Oslo", "", true); await pickQ;
console.log(JSON.stringify(done));""")
    assert got == ["4601,4624,0301"] or got == ["0301,4601,4624"]


def test_the_menu_has_one_list_and_no_search_where_there_is_nothing_to_choose():
    code = (SRC / "kart-filter.js").read_text("utf-8")
    assert "lockSel(" not in code and '(kom && k === "sted") || fltHas(k)' in code
    assert _between("kart-filter.js", "// Nothing to choose, nothing to search in", 'id: "nfq"').split("\n")[1].strip() == "K.length"
