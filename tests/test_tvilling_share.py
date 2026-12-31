"""Issue #1301: a view shared from Min kommune shows that kommune to whoever opens it, and a link to ticked rows is never an empty table.
Issue #1391: a view shared from a surface that is loaded late opens it in a fresh browser, and a life event chosen in the picture goes with it.

The page's own functions are run in Node, with the rest of the page made as small as it can be."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _between(code: str, begins: str, ends: str) -> str:
    return code[code.index(begins): code.index(ends, code.index(begins))]


CODE = (SRC / "pyramide.js").read_text("utf-8")
PARTS = "\n".join([
    _between(CODE, "const pack64 = async (o) => {", "function viewNow(only) {"),
    _between(CODE, "function viewNow(only) {", "/* A choice in the picture that a link"),
    _between(CODE, "async function share(o0, name, words, n) {", "async function route() {"),
    _between(CODE, "async function route() {", "/* ---- the menus ---- */"),
])
ROOM = (SRC / "reise-rom.js").read_text("utf-8")
EVENT = ROOM[ROOM.index("const evNow = () =>"):]
EVENT = EVENT[: EVENT.index("viewNow.ev = ")]
EVENT += _between(ROOM, "viewNow.ev = ", "\n") + "\n"

# The page round the functions. The receiver's store is a fresh object, as in a browser that has chosen nothing or another kommune.
FRAME = """
const KOMS = { "4227": "Kvinesdal", "5601": "Alta", "4228": "Sirdal" };
const isAna = () => false, nf = (n) => String(n), MAXK = 100, FKEYS = %s, HOMEURL = "https://forvaltningstvilling.no/tvilling/",
  komAt = (c) => Object.keys(KOMS).indexOf(c), nameOf = (C) => C.map((c) => KOMS[c]).join(" og "),
  PART = { min: "Min kommune" }, partOf = (id) => id, WK4 = [], NAV = [], FG = {}, orgAt = () => -1, el = (t, o, ...k) => ({ t, o, k }), $ = () => null;
let PK = null, PKW = null, A = null, S = { only: "" }, U = [], minAt = "", store = { s: {} }, CTX = {}, said = [], copied = [], made = [], opened = [], snap = {};
const pkNow = () => PK, surf = (id) => U.find((u) => u.id === id), surfN = (id) => PART[id] || id, ctx0 = () => (store.lock ? { place: store.lock } : {}),
  snapV = () => JSON.parse(JSON.stringify(snap)), keep = {}, places = () => [], readyMin = async () => made.push("ready"), minName = () => {},
  putMin = async (c) => { made.push(c); U = U.filter((u) => u.id !== "min"); if (c) U.push({ id: "min" }); minAt = c; },
  putMany = async (C) => { made.push(C.join()); minAt = C.join(); }, EASY = "forenkling", LAND = "landet", IMPROVE = 0,
  // The surfaces loaded late come only when their gate has run, as in a fresh browser (issue #1391)
  gated = [], late = (...ids) => { for (const id of ids) if (!surf(id)) U.push({ id, kinds: [] }); },
  lifeGate = async () => { gated.push("life"); late("borgerreisen"); }, readyEasy = async () => { gated.push("easy"); late(EASY); return true; }, readyLand = async () => { gated.push("land"); late(LAND); return true; },
  isImp = (id) => /^(forbedring$|prototyper$|sak-)/.test(id), impGate = async (id) => { gated.push("imp"); late("forbedring", "prototyper"); return !id.startsWith("sak-"); },
  open = (id) => { opened.push(id); A = surf(id) || { id: "tvillingen" }; }, location = { hash: "" }, history = { replaceState: (a, b, h) => (location.hash = h) },
  copy = async (text, done) => { copied.push(text); toast(done); };
let toast = (...n) => said.push(n.map((x) => (typeof x === "string" ? x : x.k?.[0])).join(" | "));
// The picture of Borgerreisen (reise-rom.js): which node is open, and the events of this build
let LIV = [{ at: "fodt", w: "Blir født" }, { at: "doedsfall", w: "Dødsfall og arv" }], reise = true;
const RV = { id: null, want: null }, isReise = () => reise;
%s
%s
const linkOf = (text) => text.split("\\n").at(-1).split("#")[1];
(async () => {
%s
})().catch((e) => { console.error(e); process.exit(1); });
"""


def _run(steps: str) -> list:
    if not shutil.which("node"):
        pytest.skip("node is not here")
    fkeys = _between(CODE, "FKEYS = ", ",\n").strip()[len("FKEYS = "):]
    done = run_node(FRAME % (fkeys, PARTS, EVENT, steps))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


SENDER_IN_KVINESDAL = """
A = { id: "min", kinds: [] }; U = [{ id: "min" }]; minAt = "4227"; store.lock = "4227";
snap = { kinds: [], ticked: [], only: "", q: "skole", money: 0 };
await share(viewNow(), "", [], 900);
const sent = copied[0], code = linkOf(sent);
"""


@pytest.mark.parametrize("own", [None, "5601", "4227"], ids=["nothing chosen", "Alta chosen", "the same kommune chosen"])
def test_a_view_of_min_kommune_opens_the_kommune_it_was_shared_from(own: str | None):
    got = _run(SENDER_IN_KVINESDAL + """
// the receiver: a fresh browser, with or without a kommune of its own
store = { s: {} }; U = []; minAt = ""; made = []; A = null; CTX = {};
const own = %s;
if (own) { store.lock = own; await putMin(own); made = []; }
location.hash = "#" + code; await route(); await new Promise((r) => setTimeout(r, 0));
const seen = { first: sent.split("\\n")[0], made: [...made], lock: store.lock || null, place: CTX.place, said: said.at(-1), hash: location.hash, minAt };
// Angre: the receiver's own choice comes back
const angre = said.length; made = [];
""" % json.dumps(own) + """
console.log(JSON.stringify(seen));
""")
    assert got["first"] == "Min kommune: Kvinesdal", "the copied text names the kommune"
    assert got["made"] == ["4227"], "the surface is made for the kommune of the link, whatever the receiver has chosen"
    assert got["lock"] == own, "the receiver's own kommune is kept"
    assert got["place"] == "4227" and got["minAt"] == "4227" and got["hash"] == "min"
    assert got["said"].startswith("Du ser en visning noen har delt med deg: Kvinesdal.")


def test_angre_brings_back_the_receivers_own_kommune():
    got = _run(SENDER_IN_KVINESDAL + """
store = { s: {} }; U = []; minAt = ""; A = null; store.lock = "5601"; await putMin("5601"); made = [];
let buttons = [];
toast = (...n) => { buttons = n.filter((x) => x && x.t === "button"); };
location.hash = "#" + code; await route(); await new Promise((r) => setTimeout(r, 0));
const shown = minAt; made = [];
await buttons.at(-1).o.onclick();
console.log(JSON.stringify([shown, minAt, made, store.lock, CTX.place, opened.at(-1)]));
""")
    assert got == ["4227", "5601", ["", "5601"], "5601", "5601", "min"]


def test_a_link_from_min_kommune_with_no_kommune_in_it_still_fails_openly():
    """A link made before this change names no kommune. In a browser without Min kommune it is refused, as before, and says so."""
    got = _run("""
const code = await pack64({ i: "min", s: {} });
location.hash = "#" + code; await route();
console.log(JSON.stringify([opened, said]));
""")
    assert got == [["tvillingen"], ["Lenken til visningen virker ikke. Be om å få den på nytt."]]


def test_a_number_that_is_no_kommune_is_refused():
    got = _run("""
const out = [];
for (const k of [["9999"], [], [4227], Array(101).fill("4227")]) {
  try { await viewGate(await unpack64(await pack64({ i: "min", s: {}, k }))); out.push("let in"); } catch { out.push("refused"); }
}
console.log(JSON.stringify(out));
""")
    assert got == ["refused"] * 4


def test_the_address_min_alone_opens_kommune_and_asks_for_one():
    got = _run("location.hash = '#min'; await route(); console.log(JSON.stringify([opened, location.hash, said]));")
    assert got == [["kommune"], "#kommune", ["Velg en kommune, så ser du det som gjelder den."]]


TICKED = """
A = { id: "skjemaer", kinds: [] }; U = [A];
const ticked = (n) => Array.from({ length: n }, (_, i) => "f" + i);
const send = async (n, only) => {
  snap = { kinds: [], ticked: ticked(n), only: "checked", q: "skjema", money: 0 };
  S.only = "checked"; copied = []; said = [];
  await share(viewNow(only), "", ["Søk: skjema"], only ? null : n);
  const o = await unpack64(linkOf(copied[0]));
  return { ticked: (o.s.ticked || []).length, only: o.s.only || "", told: said.join(" "), rows: copied[0].includes(" rader i ") };
};
"""


def test_150_ticked_rows_go_in_the_link():
    got = _run(TICKED + "console.log(JSON.stringify(await send(150)));")
    assert got == {"ticked": 150, "only": "checked", "told": "Kopiert. Lim den inn i Teams, Slack eller en e-post.", "rows": True}


def test_151_ticked_rows_leave_out_both_the_rows_and_bare_de_valgte_and_the_sender_is_told():
    got = _run(TICKED + "console.log(JSON.stringify(await send(151)));")
    assert got["ticked"] == 0 and got["only"] == "", "the receiver gets the rows of the filters, not an empty table"
    assert got["told"].startswith("Du har valgt 151 rader. En lenke kan ha 150")
    assert not got["rows"], "the copied text does not promise 151 rows"


def test_filters_only_never_send_bare_de_valgte():
    got = _run(TICKED + "console.log(JSON.stringify(await send(3, 1)));")
    assert got["ticked"] == 0 and got["only"] == ""


def test_a_saved_view_keeps_all_its_ticked_rows():
    got = _run(TICKED + """
snap = { kinds: [], ticked: ticked(400), only: "checked", money: 0 };
console.log(JSON.stringify(viewNow().s.ticked.length));
""")
    assert got == 400


# Issue #1391: Borgerreisen, Forbedre, Prototyper and Forenkling are made only when they are first opened. A link to one of them is opened
# in a browser where they are not there yet.
@pytest.mark.parametrize("sid,gate", [
    ("borgerreisen", "life"),
    ("forbedring", "imp"),
    ("prototyper", "imp"),
    ("forenkling", "easy"), ("landet", "land"),
])
def test_a_link_from_a_surface_loaded_late_opens_it_in_a_fresh_browser(sid: str, gate: str):
    got = _run("""
// the sender has the surface open
const sid = %s;
U = [{ id: sid, kinds: [] }]; A = U[0]; snap = { kinds: [], q: "arv", money: 0 };
await share(viewNow(), "", [], 3);
const code = linkOf(copied[0]);
// the receiver: a fresh browser, where the surface is not made yet
U = []; A = null; store = { s: {} }; said = []; opened = []; gated.length = 0;
const before = surf(sid) === undefined;
location.hash = "#" + code; await route(); await new Promise((r) => setTimeout(r, 0));
console.log(JSON.stringify({ before, gated, hash: location.hash, q: store.s[sid]?.q, said: said[0] }));
""" % json.dumps(sid))
    assert got["before"], "the frame is a fresh browser: the surface is not there before the link is opened"
    assert got["gated"] == [gate], "the surface is made before the view is checked"
    assert got["hash"] == sid and got["q"] == "arv", "the receiver sees the surface with the sender's filters"
    assert got["said"].startswith("Du ser en visning noen har delt med deg.")


def test_a_link_to_a_surface_that_is_not_there_is_still_refused():
    got = _run("""
location.hash = "#" + (await pack64({ i: "finnesikke", s: {} })); await route();
console.log(JSON.stringify([opened, said, U.map((u) => u.id)]));
""")
    assert got == [["tvillingen"], ["Lenken til visningen virker ikke. Be om å få den på nytt."], []]


def test_a_link_that_is_no_view_is_refused_before_any_surface_is_fetched():
    got = _run("""
const out = [];
for (const o of [{ s: {} }, { i: "borgerreisen" }, { i: "borgerreisen", s: null }, [1]]) {
  try { await unpack64(await pack64(o)); out.push("let in"); } catch { out.push("refused"); }
}
console.log(JSON.stringify([out, gated]));
""")
    assert got == [["refused"] * 4, []]


def test_the_field_for_a_pasted_link_makes_the_surface_first_too():
    """The field «Lim inn lenken her» and the address both open a view; neither may check it before its surface is made."""
    calls = [CODE[i - 40: i] for i in range(len(CODE)) if CODE.startswith("await unpack64(", i)]
    assert len(calls) == 2 and all(c.endswith("await viewGate(") for c in calls), calls


# Issue #1391, part 2: the life event chosen in the picture of Borgerreisen goes with the link, by its name in the build.
EVENT_SENDER = """
U = [{ id: "borgerreisen", kinds: [] }]; A = U[0]; snap = { kinds: [], money: 0 };
const send = async (at, only) => {
  RV.id = at == null ? null : "h" + LIV.findIndex((e) => e.at === at); copied = []; said = [];
  await share(viewNow(only), "", [], only ? null : 40);
  return { text: copied[0], code: linkOf(copied[0]) };
};
"""


def test_the_chosen_event_is_in_the_link_and_named_in_the_text():
    got = _run(EVENT_SENDER + """
const none = await send(null), dod = await send("doedsfall"), filters = await send("doedsfall", 1);
console.log(JSON.stringify({
  same: none.code === dod.code, e: (await unpack64(dod.code)).e, first: dod.text.split("\\n")[0], plain: none.text.split("\\n")[0],
  filters: (await unpack64(filters.code)).e ?? null,
}));
""")
    assert not got["same"], "a link with «Dødsfall og arv» chosen is not the same as one without"
    assert got["e"] == "doedsfall"
    assert got["first"] == "borgerreisen: Dødsfall og arv" and got["plain"] == "borgerreisen", "the frame names a surface by its id"
    assert got["filters"] is None, "«Del bare filtrene» does not carry the event"


def test_only_an_event_in_the_picture_goes_with_the_link():
    got = _run(EVENT_SENDER + """
const out = [];
reise = false; out.push((await unpack64((await send("doedsfall")).code)).e ?? null);
reise = true; RV.id = "l12"; out.push(viewNow().e ?? null);   // a law the reader has ridden to is not an event
console.log(JSON.stringify(out));
""")
    assert got == [None, None]


def test_the_receiver_has_the_event_open_in_a_fresh_browser():
    """The receiver's build may hold the events in another order: the link names the event, not its place."""
    got = _run(EVENT_SENDER + """
const { code } = await send("doedsfall");
U = []; A = null; store = { s: {} }; said = []; RV.id = null; RV.want = null;
LIV = [{ at: "bhg", w: "Begynner i barnehagen" }, { at: "fodt", w: "Blir født" }, { at: "doedsfall", w: "Dødsfall og arv" }];
location.hash = "#" + code; await route(); await new Promise((r) => setTimeout(r, 0));
const want = RV.want, hash = location.hash;
A = { id: "tvillingen" }; const elsewhere = evTake();          // another surface's picture does not take it
A = surf("borgerreisen"); const taken = evTake(), again = evTake();
console.log(JSON.stringify({ want, hash, elsewhere, taken, again }));
""")
    assert got["hash"] == "borgerreisen"
    assert got["want"] == "h2" and got["taken"] == "h2", "the picture rides to «Dødsfall og arv» in the receiver's build"
    assert got["elsewhere"] is None and got["again"] is None, "it is taken once, and only by Borgerreisen"


def test_an_event_that_is_not_in_this_build_is_left_out_and_the_view_still_opens():
    got = _run(EVENT_SENDER + """
const code = await pack64({ i: "borgerreisen", s: { q: "arv" }, e: "finnesikke" });
U = []; A = null; store = { s: {} }; said = [];
location.hash = "#" + code; await route(); await new Promise((r) => setTimeout(r, 0));
console.log(JSON.stringify([RV.want, location.hash, store.s.borgerreisen.q]));
""")
    assert got == [None, "borgerreisen", "arv"]


def test_the_picture_takes_the_event_when_it_is_drawn():
    """reiseDraw rides to the event a link asked for, both when the picture is made for the surface and when it is already there."""
    draw = ROOM[ROOM.index("function reiseDraw() {"): ROOM.index("const evNow = () =>")]
    assert "const id = evTake() || (sel && nodeId(sel));" in draw
    assert "} else if (RV.want)" in draw and draw.count("evTake()") == 2
