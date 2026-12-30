"""The way from /tvilling/ to the workbenches and the other pages of the portal (issue #1264)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SITE = Path(__file__).resolve().parents[1] / "site"
SRC = SITE / "tvilling" / "src"
OLD = SITE / "portal" / "src"


@pytest.fixture(scope="module")
def tools() -> dict:
    if not shutil.which("node"):
        pytest.skip("no node")
    program = ("const location = {href: 'https://portal.example/tvilling/#lover'}, store = {lock: ''}, out = (u, w) => [u, w];\n" + (SRC / "verktoy.js").read_text("utf-8")
               + "\nconst all = () => Object.keys(TOOL).map(toolLink); const free = all(); store.lock = '1103'; console.log(JSON.stringify({TOOL, TOOLS, AREA, free, locked: all()}));")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_every_workbench_can_be_reached_and_every_address_is_one_the_portal_knows(tools):
    benches = set(re.findall(r'if \(code === "(\w+)"\) return \w+Bench\(', (OLD / "workbench.js").read_text("utf-8")))
    assert len(benches) == 10, "the eleventh is the one for a kommune, and has no word of its own"
    there = {at for at, _ in tools["TOOL"].values()}
    assert {"arbeidsbenk", *(f"arbeidsbenk/{name}" for name in benches)} <= there and "landet" in there
    routes = set(re.findall(r'name === "([\w-]+)"', (OLD / "share.js").read_text("utf-8")))
    assert {at.split("/")[0] for at in there} | {"duties-doc"} <= routes


def test_the_page_of_every_area_of_work_can_be_reached_by_its_own_name(tools):
    front = (OLD / "front.js").read_text("utf-8")
    areas = dict(re.findall(r'^  (\w+): \{ group: "\w+", name: "([^"]+)"', front[front.index("const ROLES = {"):], re.M))
    assert len(areas) == 11 and tools["AREA"] == areas
    assert "areaAll()," in (SRC / "om.js").read_text("utf-8")


# What a reader sees: each link in the window «Alle verktøy», drawn by the page's own code.
SEEN = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 375, height: 800 } });
  await page.goto("about:blank");
  await page.setContent("<div id=box></div>");
  const seen = await page.evaluate(code => { new Function(code)(); return [...document.querySelectorAll("#box a")].filter(a => a.offsetWidth && a.offsetHeight && a.textContent.trim()).map(a => a.getAttribute("href").split("#")[1]); }, %s);
  console.log(JSON.stringify(seen));
  await browser.close();
})();
"""


def test_every_tool_and_every_area_is_a_link_one_can_see(tools, tmp_path: Path):
    if run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    base = (SRC / "grunn.js").read_text("utf-8")
    code = (base[: base.index("const T0 =")] + base[base.index("  out = (u, w)"): base.index("let DATA, DEP;")].replace("  out =", "const out =", 1)
            + "const location = {href: 'https://portal.example/tvilling/'}, store = {lock: ''};\n" + (SRC / "verktoy.js").read_text("utf-8")
            + "\ndocument.getElementById('box').append(toolAll(), areaAll());")
    done = run_node(SEEN % json.dumps(code), timeout=60)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [at for at, _ in tools["TOOL"].values()] + [f"for/{name}" for name in tools["AREA"]]


def test_the_links_stay_in_the_same_build_and_take_the_kommune_along(tools):
    assert all(url.startswith("https://portal.example/#") for url, _ in tools["free"])
    assert sorted(set(url for url, _ in tools["locked"]) - set(url for url, _ in tools["free"])) == ["https://portal.example/#arbeidsbenk/1103", "https://portal.example/#arbeidsbenk/motet/1103"]


def test_every_surface_has_its_tools_and_the_way_to_all_of_them(tools):
    ids = set(re.findall(r'"(\w+)"', re.search(r"const NAV = \[(.*?)\n  \],", (SRC / "pyramide.js").read_text("utf-8"), re.S)[1])) - {"Tvillingen", "Borgerreisen", "Lovverk", "Tjenester", "Forvaltningen", "Kommune"}
    assert ids <= set(tools["TOOLS"]) and "min" in tools["TOOLS"]
    assert all(names and set(names) <= set(tools["TOOL"]) for names in tools["TOOLS"].values())
    assert "  toolRail();\n" in (SRC / "tilstand.js").read_text("utf-8") and '["verktoy", "Verktøy"]' in (SRC / "rader.js").read_text("utf-8")
    assert re.search(r'if \(t === "verktoy"\)\s+return \[[^;]*toolAll\(\)', (SRC / "om.js").read_text("utf-8"))


def test_the_window_of_a_law_leads_to_its_duties_and_to_what_a_change_would_touch():
    code = re.sub(r"\s+", " ", (SRC / "vindu-innhold.js").read_text("utf-8"))
    assert 'more: ["konsekvens", "duties-doc"].map((at, z) => [ old(at + "/" + encodeURIComponent((isLaw ? "law:" : "forskrift:") + x.k.slice(1))),' in code


def test_the_count_of_possible_duties_says_which_lists_it_holds():
    """Issue #1264: the count holds both lists, and each tip says so from the totals the build sends (dutyLists), not in fixed words."""
    said = [line for name in ("temaer.js", "samme-tid.js") for line in (SRC / name).read_text("utf-8").splitlines()
            if re.search(r'"Paragrafer.*en kommune skal gjøre noe|"Mulige plikter for kommuner som', line)]
    assert len(said) == 3 and all("dutyLists()" in line and "første av to lister" not in line for line in said)


def _duty_page(case: str) -> object:
    """The page's own functions for the count of duties, run in Node on what the build sends (issue #1264). ``el`` gives what it would draw."""
    import json
    import shutil

    from node_script import run_node
    if not shutil.which("node"):
        pytest.skip("no node")
    part = lambda name, start, end: (lambda t: t[t.index(start): t.index(end)])((SRC / name).read_text("utf-8"))  # noqa: E731
    program = ("const EN = false, LOC = 'nb-NO', el = (t, a = {}, ...k) => ({ t, k: k.flat(3) }), kiWords = () => 'KIW';\nconst " + part("grunn.js", "nf = (n, d = 0) =>", "calm =").rstrip().rstrip(",") + ";\n"
               + part("grunn.js", "const T0 =", "// \"Today\"") + part("forslag.js", "const madeBy =", "/* ---- What to look at first")
               + part("temaer.js", "const dutyAI =", "const aspOf =") + part("sporsmal.js", "const abtParts =", "function qRail()") + case)
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


OPUS = "{ai: [{file: 'kom.json', part: 'duty', written_on: '2026-12-24', generated_by: [{model: 'Claude Opus', version: '5.6'}]}]}"
SAY = "console.log(JSON.stringify([dutyLists(), dutyBy(), dutyKi(), abtParts({ who: 'W', a: 'A', lists: 1 }), abtParts({ who: 'W', a: 'A' })]));"


def test_the_count_of_duties_says_which_lists_and_who_found_them():
    lists, by, ki, box, other = _duty_page(f"let ABOUT = {OPUS}, KOM = {{ dl: [1235, 1833, 1819] }};\n" + SAY)
    assert lists == ("Tallet teller begge listene over mulige plikter: 1\u00a0235 paragrafer fra den første og 1\u00a0833 fra den andre. "
                     "1\u00a0819 av dem på den andre listen er funnet av KI (Claude Opus 5.6, 24. desember 2026). Ikke validert. "
                     "Ingen paragraf står på begge listene. Et funn på den andre listen er tatt ut når ordene allerede står i et kapittel rundt eller inni som er på den første. "
                     "I noen forskrifter står både et kapittel og kapitler i det på samme liste, så noen ord kan være talt mer enn én gang.")
    assert by == "funnet av et program og av KI (Claude Opus 5.6, 24. desember 2026). Ikke validert." and ki == 1
    # The line of lists comes after AI's words and their mark, and a question without it gets nothing in its place: replaceChildren writes null as "null".
    assert box == [{"t": "b", "k": ["W. "]}, "A", {"t": "small", "k": ["KIW"]}, {"t": "span", "k": [lists]}] and other == box[:3]


def test_without_ai_or_without_the_second_list_the_count_says_so():
    lists, by, ki, box, _ = _duty_page(f"let ABOUT = {OPUS}, KOM = {{ dl: [10, 5, 0] }};\n" + SAY)
    assert "KI" not in lists and lists.startswith("Tallet teller begge listene") and by == "funnet av et program. Ikke validert." and ki == 0
    lists, by, ki, box, _ = _duty_page(f"let ABOUT = {OPUS}, KOM = {{ dl: [37, null, null] }};\n" + SAY)
    assert lists == "Tallet teller bare den første listen over mulige plikter, 37 paragrafer. Den andre listen var ikke med da tallene ble laget." and ki == 0 and box[-1]["k"] == [lists]
    lists, by, ki, box, _ = _duty_page("let ABOUT = null, KOM = null;\n" + SAY)
    assert lists == "" and len(box) == 3 and None not in box



def test_the_front_page_and_the_tab_on_complaints_lead_to_help_with_one(tools):
    """Issue #1327: the front page had no way to help with a right or a complaint."""
    assert tools["TOOLS"]["tvillingen"][0] == "innbygger" and tools["TOOL"]["innbygger"] == ["arbeidsbenk/innbygger", "Få hjelp til et spørsmål eller en klage"]
    window = (SRC / "vindu-innhold.js").read_text("utf-8")
    tab = window[window.index('"klage",\n          "Klage",'): window.index('"hvem",\n          "Kommuner og kilder"')]
    assert tab.rstrip().endswith('el("p", {}, toolLink("innbygger")),\n          ],\n        ],\n        [') and tab.index("Vi har ikke lest") < tab.index('toolLink("innbygger")'), "whether we have read a rule or not"


def test_the_open_hearings_are_counted_as_on_the_portals_own_page():
    """Issue #1327: the question on bills said nothing of the ministries' hearings. The two pages must never say two figures."""
    if not shutil.which("node"):
        pytest.skip("no node")
    ours, theirs = (SRC / "verktoy.js").read_text("utf-8"), (OLD / "hearings.js").read_text("utf-8")
    rule = "\n".join(line for line in theirs.splitlines() if re.match(r"const (hearingEnd|endIsOver|hearingOpen|timeOf|asksFirst|nextDeadline|byDeadline|openOnes|osloDay) = ", line))
    assert rule.count("\n") == 8
    done = run_node(rule + "\n" + ours[ours.index("function openHearings("): ours.index("/* The bills are half")] + """
const s = (o) => ({ cases: [{}], cancelled: false, input_deadline: null, start: null, ...o }), m = (o) => ({ deadline: null, ...o }), now = Date.parse("2026-12-30T22:30:00Z"),
  storting = [s({ input_deadline: "2027-01-05T18:00:00+01:00" }), s({ input_deadline: "2026-12-30T18:00:00+01:00" }), s({ start: "2027-01-08T09:00:00+01:00" }), s({ start: "2027-01-08T09:00:00+01:00", cancelled: true }), s({})],
  sent = [m({ deadline: "2026-12-30" }), m({ deadline: "2026-12-29" }), m({ deadline: "2027-03-21" }), m({})],
  both = (d, at) => { const open = openOnes(d, at); return [openHearings(d, at), [open.filter((h) => h.cases).length, open.filter((h) => !h.cases).length]]; };
console.log(JSON.stringify([both({ storting_hearings: storting, ministry_consultations: sent }, now), both({ storting_hearings: storting, ministry_consultations: sent }, now + 36e5),
  openHearings({ storting_hearings: storting, ministry_consultations: null }, now), openHearings({ storting_hearings: [], ministry_consultations: [m({})] }, now)]));""", timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    first, after_midnight, no_list, no_deadlines = json.loads(done.stdout)
    assert first == [[2, 2], [2, 2]] and after_midnight == [[2, 1], [2, 1]], "a ministry's day is over at midnight in Norway"
    assert no_list == [2, None] and no_deadlines == [0, None], "without the ministries' deadlines nothing is said of them"
    bills = (SRC / "rader.js").read_text("utf-8")
    assert "too: hearingsToo," in bills[bills.index('id: "forslag",'): bills.index("QI.lovendringer.forslag")]
    assert "...(now.too ? [now.too()] : [])," in (SRC / "sporsmal.js").read_text("utf-8") and 'out(old("horinger"), "Se høringene du kan svare på")' in ours


def test_a_year_that_cannot_be_changed_is_not_compared_with_itself():
    """Issue #1327: on Min kommune the sum said «Stiplet er 2026» of 2026."""
    code = (SRC / "flere-bilder.js").read_text("utf-8")
    part = code[code.index("function drawCalc() {"): code.index("/* What one person of working age stands for")]
    was, words = re.search(r"was = (.+?), //", part)[1], re.search(r'^    ("Hvor mange, ganger .+),$', part, re.M)[1]
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node("const say = (A, first, now) => { const was = " + was + "; return " + words + "; };\n"
                    "console.log(JSON.stringify([say({ notime: 1 }, { y: 2026 }, { y: 2026 }), say({}, { y: 2026 }, { y: 2026 }), say({}, { y: 2026 }, { y: 2040 })]));", timeout=30)
    assert json.loads(done.stdout) == ["Hvor mange, ganger hva én koster. Fargen er alder.", *["Hvor mange, ganger hva én koster. Stiplet er 2026. Fargen er alder."] * 2]
    assert part.count("if (was) dash(") == part.count("dash(") == 2
