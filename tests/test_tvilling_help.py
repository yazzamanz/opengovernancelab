"""Issue #1389: someone who opens an event about violence, mental distress or a child who needs protection may be in it now. The numbers to call stand wherever the event is shown,
and no prototype ends by saying that a made-up service has started."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
SRC = SITE / "src"

# A page of plain objects: what is drawn is read as its words and its links
FRAME = """
const el = (tag, at, ...inside) => ({localName: tag, at: at || {}, inside: inside.flat(9).filter((x) => x != null && x !== false)}), nf = String, times = (n, one, many) => n + " " + (n === 1 ? one : many);
const out = (u, w) => el("a", {href: u}, w), words = (x) => typeof x === "object" ? x.inside.map(words).join(" ") : String(x), links = (x) => typeof x === "object" ? [...(x.at.href ? [x.at.href] : []), ...x.inside.flatMap(links)] : [];
"""


def _run(program: str) -> object:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def _help() -> str:
    code = (SRC / "grunn.js").read_text("utf-8")
    return code[code.index("const HELPNO = {"):]


def _drawn(questions: str, event: str, answers: str) -> list[dict[str, object]]:
    """Every screen of the prototype of an event, with the answer given to each question."""
    return _run(FRAME + _help() + """
const FP = null, DATA = {services: [["Krisesenter"]]}, RG = {slug: new Map([["a", 0]])}, KNOWN = {P: ["Navn", "Folkeregisteret"]}, MOST = new Set(["a"]), LDAY = "", LIV = [{id: """ + json.dumps(event) + """, w: "Hendelsen", s: ["a"]}];
const fixAt = () => ["Forslaget", "Hva", """ + questions + """], burden = () => ({forms: 2, co: 1, again: 1, twice: 1, know: ["P"]}), isNew = () => false, evFlow = () => ({err: []}), asks = () => ({how: "s", alt: ""});
const hostOf = () => "Kommunen", hm = String, chainB = () => null, realBox = () => [], kib = () => null, nsign = () => null, appealOf = () => [], asShown = (t) => t;
const B = {hidden: false, replaceChildren(...x) { this.now = el("div", {}, ...x); }, querySelector: () => null}, $ = () => B;
""" + (SRC / "liv-proto.js").read_text("utf-8") + """
PRO.i = 0; PRO.ans = """ + answers + """;
const screens = []; for (let k = 0; k <= fixAt()[2].length + 3; k++) { PRO.step = k; protoDraw(); screens.push({words: words(B.now), links: links(B.now)}); }
console.log(JSON.stringify(screens));""")


@pytest.mark.parametrize(("event", "question", "urgent", "numbers"), [
    ("vold", "Er du trygg nå?", "Nei", ["112", "116006", "113", "116117"]),
    ("psyk", "Når trenger du noen å snakke med?", "I dag", ["113", "116117", "116123"]),
    ("vern", "Haster det?", "Ja", ["112", "116111", "113"]),
])
def test_whoever_answers_in_earnest_has_the_numbers_on_every_screen(event: str, question: str, urgent: str, numbers: list[str]):
    screens = _drawn(json.dumps([[question, [[urgent, ["a"]], ["Annet", []]]]]), event, "[0]")
    assert len(screens) == 5 and question in screens[2]["words"]
    for screen in screens:
        assert [x[4:] for x in screen["links"] if x.startswith("tel:")] == numbers
    # Under the heading of the screen, which the page rolls to: over it, the numbers were rolled out of sight on a phone
    assert screens[2]["words"].index(question) < screens[2]["words"].index("Ring:") < screens[2]["words"].index(urgent, screens[2]["words"].index("Ring:"))


def test_no_prototype_ends_by_saying_that_something_has_started():
    end = _drawn("[]", "ledig", "[]")[-1]
    assert "Ingenting er sendt eller satt i gang." in end["words"] and "er i gang" not in end["words"] and "Knappen står" not in end["words"]
    assert not [x for x in end["links"] if x.startswith("tel:")], "an event with no danger in it has no numbers"


def test_every_number_leads_to_the_site_that_gives_it():
    made = _run(FRAME + _help() + "console.log(JSON.stringify([Object.values(HELPNO), Object.values(HELPAT).flat().every((k) => HELPNO[k])]));")
    assert made[1] and {row[0]: row[3] for row in made[0]} == {"112": "politiet.no", "113": "helsenorge.no", "116 117": "helsenorge.no", "116 006": "volinjen.no", "116 123": "mentalhelse.no", "116 111": "116111.no"}
    for _, _, url, site in made[0]:
        assert re.match(rf"https://(www\.)?{re.escape(site)}/", url)


def test_the_numbers_stand_on_the_cards_in_the_panel_and_in_the_windows():
    code = {name: (SRC / name).read_text("utf-8") for name in ("liv.js", "liv-byrde.js", "livskvalitet.js", "detaljer.js", "vindu-ramme.js", "tabell.js")}
    assert code["liv.js"].count("helpNow(e.id)") == 3, "the three levels of the event's card"
    assert code["liv-byrde.js"].count("helpNow(e.id)") == 2, "the proposal and the prototype"
    assert "helpNow(LIV[i].id)" in code["livskvalitet.js"] and "helpNow(r.e.id)" in code["detaljer.js"] and "helpNow(v.r?.e?.id)" in code["vindu-ramme.js"]
    assert "helpFor(S.q)" in code["tabell.js"]


def test_a_search_for_ones_own_despair_gives_the_numbers():
    assert _run(FRAME + _help() + 'console.log(JSON.stringify(["selvmord", "Selvskading", "suicide", "skole", ""].map((q) => !!helpFor(q))));') == [True, True, True, False, False]


def test_the_events_with_numbers_are_events_of_the_page():
    """An event that gets another name must not lose its numbers unseen."""
    names = set(re.findall(r'^    "?[a-z0-9-]+"?: \["([a-z0-9]+)", \{', (SRC / "liv-data.js").read_text("utf-8"), re.M))
    assert {"vold", "psyk", "vern"} <= names
