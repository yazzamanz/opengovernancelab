"""The page SIM Norge, drawn in a browser from the real starting figures: what it says first, and that it keeps figure, model, assumption and AI proposal apart."""

from __future__ import annotations

import functools
import html
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_simulator import DRAFTS, ROOT, built

CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)
SRC = ROOT / "site" / "portal" / "src"
VIEW = (SRC / "sim_view.js").read_text("utf-8")
RUN = """<meta charset="utf-8"><iframe id="f" style="width:1200px;height:900px;border:0" src="index.html#simnorge"></iframe><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms)), f = document.getElementById("f"), d = () => f.contentDocument, words = n => n ? n.textContent.replace(/\\s+/g, " ") : null;
(async () => {
  const until = async of => { for (let i = 0; i < 200 && !of(); i++) await wait(50); return of(); };
  await until(() => d() && d().querySelector(".sim-chart path")); const out = {}, sim = d().querySelector(".sim"), press = n => { n.click(); return wait(300); };
  const top = sim.cloneNode(true); top.querySelectorAll("details > :not(summary)").forEach(n => n.remove()); out.first = words(top).slice(0, 1600);   // as it stands before anything is opened
  const moving = d().querySelector(".sim-land"), seen = () => [words(moving.querySelector(".says")), [...moving.querySelectorAll("svg .sim-thing")].filter(n => !n.classList.contains("gone")).length], until2060 = async () => { const all = [seen()]; for (let i = 0; i < 80 && !all.at(-1)[0].startsWith("2060"); i++) { await wait(700); if (seen()[0] !== all.at(-1)[0]) all.push(seen()); } return all; };
  out.land = { years: await until2060(), all: words(moving), name: moving.querySelector("a").getAttribute("aria-label") };
  moving.dispatchEvent(new PointerEvent("pointerenter", { pointerType: "mouse" })); const at = seen()[0]; await wait(3000); out.land.held = [at, seen()[0], moving.classList.contains("held")]; moving.dispatchEvent(new PointerEvent("pointerleave", { pointerType: "mouse" }));
  await press(moving.querySelector("a")); out.land.leads = d().activeElement.id;
  const slide = async y => { const s = d().getElementById("sim-year"); s.value = y; s.dispatchEvent(new Event("input", { bubbles: true })); await wait(400); return [...d().querySelectorAll(".sim table")].filter(t => words(t.querySelector("caption"))?.startsWith("Inntekter i " + y)).map(t => [...t.querySelectorAll("tbody tr")].map(r => [words(r.querySelector("th")), words(r.querySelector("td"))]))[0]; }, was = d().getElementById("sim-year").value; out.budget = [await slide(2035), await slide(2060), words(sim)]; await slide(was);
  out.all = words(sim); const over = () => d().documentElement.scrollWidth - d().documentElement.clientWidth; out.wide = over(); out.at = f.contentWindow.location.hash;
  await press(d().querySelectorAll(".sim-question button")[1]); out.tried = [f.contentWindow.location.hash, words(d().querySelector("#sim-spill [role=status]"))];
  const tax = d().getElementById("sim-tax"); tax.value = 99; tax.dispatchEvent(new Event("input", { bubbles: true })); await wait(400); out.taxed = f.contentWindow.location.hash; out.rules = [[...d().querySelectorAll(".sim-rules")].find(a => a.textContent.includes("veien din")).getAttribute("href"), [...d().querySelectorAll(".sim-question tbody tr")].filter(r => !r.querySelector(".sim-rules")).length];
  await press([...d().querySelectorAll(".sim button")].find(b => b.textContent === "Lag en ny vei herfra")); out.paths = d().querySelectorAll('[aria-label="Veiene dine"] button').length;
  const what = () => d().getElementById("sim-hva-om"), other = [...what().querySelectorAll(".sim-row button")].find(b => b.textContent.startsWith("KI finner")); out.what = []; for (const i of [0, 1, 2, 3, 4, 5]) { await press(what().querySelectorAll(".sim-row button")[i]); out.what.push(words(what())); }
  await press([...what().querySelectorAll(".sim-row button")].find(b => b.textContent === other.textContent)); await press([...what().querySelectorAll("button")].find(b => b.textContent === "Legg hendelsen inn i spillet")); out.placed = [f.contentWindow.location.hash, words(d().querySelector(".sim-placed")), d().querySelectorAll(".sim-chart .sim-event").length, d().querySelectorAll(".sim-chart .sim-l-without").length];
  await press([...d().querySelectorAll(".sim-placed button")].at(-1)); out.gone = f.contentWindow.location.hash;
  const field = d().getElementById("sim-a-fund_return"), said = () => words(d().querySelector("#sim-antakelser [role=status]")), set = v => { field.value = v; field.dispatchEvent(new Event("change", { bubbles: true })); return wait(500); };
  out.fields = d().querySelectorAll("#sim-antakelser .sim-fields input").length; out.groups = [...d().querySelectorAll("#sim-antakelser .sim-assumed")].map(words); const adopted = () => { const t = [...d().querySelectorAll(".sim table")].find(t => words(t.querySelector("caption")).startsWith("Inntekter, ")); return [...t.querySelectorAll("tbody th")].map(words); };
  await set("4"); out.changed = [said(), words(sim), f.contentWindow.location.hash]; await slide(2060); out.adopted = adopted(); await set("0"); out.adopted_none = adopted(); await set("4"); await slide(was); await set(""); out.refused = [said(), field.value];
  // Every table and drawing with the model's results, and whether the words that they rest on guesses stand in the same part of the page.
  const from = n => { for (let up = n.parentElement; up && !up.classList.contains("sim"); up = up.parentElement) if (up.matches(".sim > section, .sim-see, .sim-two > div, .sim-hero")) return words(up).includes("KI-antakelser, ikke validert"); return false; };
  out.unmarked = [...d().querySelectorAll(".sim table, .sim-chart, .sim-scene, .sim-land svg")].filter(n => !from(n)).map(n => words(n).slice(0, 80));
  await press(what().querySelectorAll(".sim-row button")[0]); const care = () => words(what().querySelector(".sim-if tbody tr")), share = d().getElementById("sim-a-event_robot_care"), earlier = care();
  share.value = 40; share.dispatchEvent(new Event("change", { bubbles: true })); await wait(500); out.guess = [earlier, care(), words(what().querySelector(".sim-facts")).includes("endret av deg")];
  out.if_heads = [...what().querySelectorAll(".sim-if thead th")].map(words);
  const land = [...d().querySelectorAll(".sim-controls details, .sim-two details")].find(n => words(n.querySelector("summary")) === "Verden utenfor Norge"), world = () => words(land);
  const again = () => [...d().querySelectorAll(".sim-two details")].find(n => words(n.querySelector("summary")) === "Verden utenfor Norge"), oil = () => d().getElementById("sim-w-oilPrice").value;
  out.world = [world()]; await press([...land.querySelectorAll("button")].find(b => b.textContent === "Lav oljepris")); out.world.push(oil()); const low = d().getElementById("sim-a-world_oil_low");
  low.value = 55; low.dispatchEvent(new Event("change", { bubbles: true })); await wait(500); out.world.push(oil(), words(again())); await press([...again().querySelectorAll("button")].find(b => b.textContent === "Som ventet")); out.world.push(oil());
  out.points = [...d().querySelectorAll(".sim > section")].filter(n => /av 100 poeng|Poeng fra 0 til 100/.test(words(n))).map(words);
  out.tables = [...d().querySelectorAll(".sim table")].map(t => [...t.querySelectorAll("thead th")].map(h => h.textContent));
  out.tablet = []; for (const w of [768, 900, 1024]) { f.style.width = w + "px"; await wait(300); out.tablet.push(over()); } f.style.width = "375px"; await wait(400); out.narrow = over();
  d().querySelectorAll(".sim-holds").forEach(n => { for (let up = n; up; up = up.parentElement) if (up.tagName === "DETAILS") up.open = true; }); await wait(200); out.sums = [...d().querySelectorAll(".sim-holds .sim-sum")].map(n => n.getClientRects().length); out.sums_wide = over();
  d().querySelectorAll(".sim-holds").forEach(n => { n.open = false; n.parentElement.open = false; });
  const inView = n => {
    const b = n.getBoundingClientRect();
    return b.left >= 0 && b.right <= f.contentWindow.innerWidth && b.top >= 0 && b.bottom <= f.contentWindow.innerHeight &&
      d().elementFromPoint(b.left + b.width / 2, b.top + b.height / 2) === n;
  };
  const messages = () => [...sim.querySelectorAll("#sim-spill [role=status]")].filter(n => words(n));
  const choose = async name => {
    const button = [...sim.querySelectorAll("button")].find(b => words(b) === name);
    for (let fold = button.closest("details"); fold; fold = fold.parentElement.closest("details")) fold.open = true;
    button.scrollIntoView({ block: "center" }); button.focus(); await press(button);
  };
  const jump = async (name, running) => {
    await slide(2026);
    const play = sim.querySelector(".sim-clock button"), year = sim.querySelector(".sim-year");
    if (running) play.click();
    const before = words(play);
    await choose(name);
    if (running) await wait(300);   // past the next tick
    const live = messages();
    return [live.map(words), live.every(inView), words(year), inView(year), d().getElementById("sim-year").value, before, words(play), d().activeElement.id];
  };
  out.plans = {};
  for (const [width, height, running] of [[390, 664, false], [390, 664, true], [375, 664, true], [1200, 900, true]]) {
    f.style.width = width + "px"; f.style.height = height + "px";
    out.plans[running ? width : "390-idle"] = [await jump("Prøv dette: Høyere skatt", running), await jump("Overta denne planen", running)];
    if (!running) {   // reset after the first takeover, before the other runs add more plans
      await choose("Start på nytt");
      out.reset = [messages().map(words), messages().every(inView)];
    }
  }
  f.contentWindow.location.hash = "simnorge/n1:tull"; await wait(900); out.bad = words(d().querySelector(".sim .error"));
  document.getElementById("out").textContent = JSON.stringify(out);
})();
</script>"""


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


@pytest.fixture(scope="module")
def drawn(tmp_path_factory) -> dict:
    if CHROME is None and not os.environ.get("CI"):
        pytest.skip("Chrome or Chromium is needed to draw the page")
    folder = tmp_path_factory.mktemp("sim")
    export(load(built(folder).write(folder / "builds"), folder / "served"), folder / "dist", ROOT / "site" / "portal")
    (folder / "dist" / "run.html").write_text(RUN, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={folder / 'profile'}", "--virtual-time-budget=90000", "--dump-dom",
                               f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
    return json.loads(html.unescape(re.search(r'<pre id="out">(.*?)</pre>', done.stdout, re.S).group(1)))


@pytest.fixture(scope="module")
def assumptions() -> list[dict]:
    return [line for line in DRAFTS if line["kind"] == "simulator_assumption"]


def test_the_page_opens_with_what_happens_when_how_much_and_what_must_be_chosen(drawn):
    first = drawn["first"]
    assert "ikke en prognose" in first and first.index("Hva skjer hvis vi fortsetter som i dag?") < first.index("Dette må Norge velge")
    assert re.search(r"28,\d prosent av alt arbeid i 2060, mot 20,\d prosent i 2026", first) and re.search(r"Fra 20\d\d mangler det penger hvert år", first) and "Hvem skal gjøre arbeidet i helse og omsorg?" in first


def test_the_living_picture_shows_the_years_in_words_too_says_what_it_rests_on_and_leads_to_the_game(drawn):
    """The owner, 27 December 2026: a moving picture of the game in the open space beside the heading, as the pyramid on the front page."""
    land = drawn["land"]
    years = [int(said[:4]) for said, _ in land["years"]]
    assert years == list(range(years[0], 2061)) and len({things for _, things in land["years"]}) > 3, "every year is shown once, in order, and the country changes"
    assert land["years"][-1][0].startswith("2060 Sokkelen: ") and all(re.search(r": .*\d", said) for said, _ in land["years"])
    assert "Hvis vi fortsetter som i dag." in land["all"] and "Bygger på KI-antakelser, ikke validert" in land["all"] and "NaN" not in land["all"]
    assert land["held"][0] == land["held"][1] and land["held"][2], "it stands still while it is pointed at"
    assert land["name"].startswith("Gå til spillet") and land["leads"] == "sim-spill"


def test_the_living_picture_counts_as_the_eight_pictures_do_and_stands_still_for_those_who_ask():
    scene, land, css = ((SRC / name).read_text("utf-8") for name in ("sim_scene.js", "sim_land.js", "sim.css"))
    assert set(re.findall(r"COUNTS\.(\w+)", land)) == set(re.findall(r"COUNTS\.(\w+)", scene)) and not re.search(r"\ba\.(oil|cod|em|fund|freed|built)\b", land)
    assert "prefers-reduced-motion: reduce" in land and re.search(r"prefers-reduced-motion: reduce\) \{ \.sim-land \* \{ animation: none", css)


def test_figure_model_assumption_and_proposal_are_told_apart_in_words(drawn):
    page = drawn["all"]
    for mark in ("Regnet ut av modellen", "Fra kilden", "Forslag fra KI", "Antakelse foreslått av KI", "Bygger på KI-antakelser, ikke validert", "ingen kilde – skjønn", "Ikke validert", "Fasit modellen måles mot", "Claude Opus 5.6"):
        assert mark in page, mark
    assert "NaN" not in page and "undefined" not in page and "Infinity" not in page
    assert "Hvis KI ikke leverer" in page   # what a proposal rests on is said beside it


def test_every_assumption_can_be_seen_and_changed_before_the_first_result(drawn, assumptions):
    """The ruling on PR 860, points 1, 4 and 5."""
    assert drawn["fields"] == sum(len(a["values"]) for a in assumptions) and drawn["first"].index("Se og endre antakelsene") < drawn["first"].index("Hva skjer hvis vi fortsetter som i dag?")
    assert len(drawn["groups"]) == len(assumptions) and all("Antakelse foreslått av KI" in g and "Ikke validert" in g and "Claude Opus 5.6" in g for g in drawn["groups"])
    said, page, address = drawn["changed"]
    assert "KI foreslo 3." in said and "noen endret av deg" in page and address.endswith("/a:fund_return=4"), "the address says what the result rests on"
    assert not re.search(r"I 2060 mangler det 4,\d prosent", page), "the first result is worked out again"
    assert drawn["refused"] == ["Modellen kan ikke regne med det tallet. Det gamle står.", "4"]


def test_the_budget_table_names_what_is_missing(drawn):
    """Issue #1092."""
    early, late, page = drawn["budget"]
    late_, over = dict(late), "Ut over 3 prosent (det som mangler)"
    assert over not in dict(early) and "Fra oljefondet, inntil 3 prosent av fondet" in late_
    missing = late_[over]
    assert f"Det som mangler i 2060, er {missing} milliarder kroner" in page and "når 3 prosent av oljefondet er brukt. Fra 20" in page


def test_the_adopted_budget_keeps_its_own_words_whatever_the_reader_assumes(drawn):
    assert drawn["adopted"] == drawn["adopted_none"] and "Fra oljefondet" in drawn["adopted"]
    assert not any("prosent" in row or "Til overs" in row for row in drawn["adopted"])


def test_the_page_lists_what_each_part_of_the_adopted_expenses_holds(drawn):
    page = drawn["all"].split("Se hva hver del av utgiftene inneholder")[1]
    assert re.search(r"Pensjon: \d+,\d.*\(kapittel 612\): \d+,\d", page) and "Sykdom, uførhet, familie og ledighet: " in page


def test_an_amount_in_the_budget_list_never_stands_alone_on_a_line_on_a_phone(drawn):
    assert drawn["sums"] and set(drawn["sums"]) == {1} and drawn["sums_wide"] == 0


def test_no_table_has_both_adopted_budgets_and_the_models_results(drawn):
    assert ["2026", "2027", "Endring", "Andel i 2027"] in drawn["tables"] and not any({"2026", "2027"} & set(heads) and any("vei" in h or "kurs" in h for h in heads) for heads in drawn["tables"])


def test_a_choice_changes_the_path_and_the_address_and_never_leaves_the_rules(drawn):
    assert drawn["at"] == "#simnorge" and drawn["tried"][0].startswith("#simnorge/n1:pension=") and "lagt til" in drawn["tried"][1]
    assert "tax=2," in drawn["taxed"] and drawn["paths"] == 2   # two per cent is the most one term can raise it


@pytest.mark.parametrize("case", ["390-idle", "390", "375", "1200"])
def test_trying_a_choice_or_taking_a_plan_shows_the_message_and_the_last_year(drawn, case):
    tried, taken = drawn["plans"][case]
    before = "Spill av årene" if case == "390-idle" else "Stopp"
    assert len(tried[0]) == 1 and tried[0][0].startswith("«Høyere skatt» er lagt til i «")
    assert taken[0] == ["Du har overtatt planen og kan endre den."]
    assert tried[1:] == taken[1:] == [True, "2060", True, "2060", before, "Spill av årene", "sim-spill"]


def test_starting_over_replaces_the_plan_message_by_the_controls_on_a_phone(drawn):
    (message,), visible = drawn["reset"]
    assert visible and message.endswith("følger dagens kurs igjen.")


def test_each_event_shows_sources_guesses_and_judgement_apart_and_what_must_be_decided(drawn):
    assert len(drawn["what"]) == 6
    for text in drawn["what"]:
        for words in ("Ingen vet om eller når den kommer", "Dette sier kildene", "Fra kilden", "Dette antar KI", "KIs vurdering", "Dette må mennesker avgjøre", "Lover som må leses på nytt", "Ikke validert", "Regnet ut av modellen"):
            assert words in text, words


def test_an_event_put_in_the_game_stands_on_the_timeline_in_the_chart_and_in_the_address(drawn):
    address, line, marks, without = drawn["placed"]
    assert "/e:medicine=2035_1_12" in address and "2035: KI finner nye medisiner" in line and marks == without == 1
    assert "/e:" not in drawn["gone"]


def test_the_ready_made_worlds_are_assumptions_marked_where_they_stand(drawn):
    before, low, changed, after, back = drawn["world"]
    row = next(r for r in DRAFTS if r["id"] == "simulator-verdener")
    model = row["generated_by"]["model"] + " " + row["generated_by"]["version"]
    assert "Antakelse foreslått av KI" in before and "Ikke validert" in before and model in before and "2026" in before
    assert "Oljepris: 40 dollar fatet (ingen kilde – skjønn)" in before and before.count("ingen kilde – skjønn") == 3 and before.count("et valg i spillet") == 3
    assert low == "40" and changed == "55" and "Oljepris: 55 dollar fatet (endret av deg)" in after and back == "70", "a changed number moves the world the reader stands in"


def test_no_world_is_written_into_the_page():
    assert not re.search(r"(oilPrice|trade|growth|heat|ai|births|ret): ?[\d.]", VIEW)


def test_every_table_of_points_says_that_an_ai_decided_them(drawn):
    row = next(r for r in DRAFTS if r["id"] == "simulator-malene")
    says = f"KI ({row['generated_by']['model']} {row['generated_by']['version']}, "
    assert len(drawn["points"]) == 2, "the goals, and the reader against the AIs"
    for section in drawn["points"]:
        assert says in section and "2026) har bestemt hvordan poengene gis. De er et valg, og ikke et mål på hva som er riktig. Ikke validert" in section


def test_an_event_on_the_timeline_is_said_to_be_imagined_there_too(drawn):
    assert "Tenkt hendelse på tidslinjen: " in " ".join(map(str, drawn["placed"]))


def test_every_result_says_in_its_own_part_of_the_page_that_it_rests_on_guesses(drawn):
    """Condition 5 of the ruling on PR 860. What is not a result: the adopted budgets, the figures with a source, and the assumptions themselves."""
    assert not [t for t in drawn["unmarked"] if not t.startswith(("Utgifter, milliarder kroner20262027", "Inntekter, milliarder kroner20262027", "TallVerdi"))], drawn["unmarked"]
    assert drawn["if_heads"] == ["Uten", "Med", "Med, og landet er klart"], "an event's table has the model's figures and no measured ones"


def test_the_guesses_behind_an_event_can_be_changed_like_every_other(drawn):
    """Condition 4."""
    before, after, told = drawn["guess"]
    assert before != after and told


def test_a_path_and_every_alternative_open_their_rules_in_lovlab_with_the_same_code(drawn):
    href, without = drawn["rules"]
    assert href == "#lab/scenario/" + drawn["taxed"].split("/", 1)[1] and not without


def test_lovlab_knows_every_choice_with_the_same_range_and_start():
    """The two share one code. A choice Lovlab does not know, or knows with another range, would be left out of the scenario there."""
    numbers = {k: v["value"] for r in DRAFTS if r["kind"] == "simulator_assumption" for k, v in ((v["key"], v) for v in r["values"])}
    theirs = {c["choice"]: c for c in json.loads((ROOT / "core" / "publish" / "sources" / "scenario_choices.json").read_text("utf-8"))["choices"] if c["world"] == "n"}
    ours = {k.removeprefix("start_") for k in numbers if k.startswith("start_") and "most_" + k.removeprefix("start_") in numbers}
    assert ours == set(theirs)
    assert not [(k, t["today"], t["least"], t["most"]) for k, t in theirs.items() if (t["today"], t["least"], t["most"]) != (numbers["start_" + k], numbers["least_" + k], numbers["most_" + k])]
    course = {k: [numbers["start_" + k]] * 3 + [numbers["later_" + k]] * 5 for k in ours if "later_" + k in numbers}
    assert numbers["later_from"] == 2038 and {k: t["course"] for k, t in theirs.items() if t.get("course")} == course, "today's course, period by period"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run Lovlab's own reader")
def test_lovlabs_own_reader_knows_every_choice_in_every_plan():
    plans = [r["code"] for r in DRAFTS if r["kind"] == "simulator_plan"]
    choices = [{**c, "laws": []} for c in json.loads((ROOT / "core" / "publish" / "sources" / "scenario_choices.json").read_text("utf-8"))["choices"]]
    run = f"const lab = new Function('number', {json.dumps((SRC / 'lab_scenario.js').read_text('utf-8') + '; return labScenario;')})(String); console.log(JSON.stringify({json.dumps(plans)}.map(c => lab.touched(lab.read(c), {json.dumps(choices)})).map(t => [t.known.length, t.unknown])))"
    read = json.loads(subprocess.run(["node", "-"], input=run, capture_output=True, text=True, check=True).stdout)
    assert len(read) == len(plans) > 10 and not [(code, unknown) for code, (known, unknown) in zip(plans, read) if unknown or not known]


def test_an_address_that_is_no_path_says_so(drawn):
    assert "ikke en vei vi kan lese" in drawn["bad"]


def test_the_page_is_no_wider_than_the_screen(drawn):
    assert drawn["wide"] == 0 and drawn["narrow"] == 0 and drawn["tablet"] == [0, 0, 0]


def test_a_plan_without_its_mark_is_not_drawn_and_no_measure_or_choice_lacks_words():
    assert 'p.plan && p.generated_by && p.review_status === "unreviewed"' in VIEW
    model = (SRC / "sim_model.js").read_text("utf-8")
    levers = re.findall(r"(\w+): [\d.]", model[model.index("const STEPS = {"):model.index("  // What if:")])
    named = re.findall(r'^    (\w+): \["', VIEW[VIEW.index("const CHOICES"):VIEW.index("const GROUPS")], re.M)
    grouped = re.findall(r'"(\w+)"', " ".join(re.findall(r'", (\[[^\]]*\])', VIEW[VIEW.index("const GROUPS"):VIEW.index("const OUTSIDE")])))
    assert sorted(levers) == sorted(named) == sorted(grouped)


def test_a_turbine_has_a_hub_and_three_whole_blades_and_turns_about_its_hub(tmp_path):
    """The owner on 28 Dec 2026: parts of the turbines were missing. The origin of a rotation in a view box is not read the same way by all browsers."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is needed to draw the turbine")
    script = ('const svg = (tag, attrs, ...kids) => ({ tag, attrs, kids: kids.flat(9).filter(Boolean) });\n' + (SRC / "sim_scene.js").read_text("utf-8") +
              '\nconst all = n => [n, ...n.kids.flatMap(all)], rotors = n => all(n).filter(x => x.attrs.class === "sim-turn").map(r => r.kids.map(k => k.tag));'
              '\nconsole.log(JSON.stringify([0, 98].map(built => rotors(simScene.draw("mountains", { supply: 150, bal: 140, built })))));')
    (tmp_path / "draw.js").write_text(script, "utf-8")
    few, most = json.loads(subprocess.run([node, str(tmp_path / "draw.js")], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert len(few) == 2 and len(most) == 16 and all(r == ["circle", "path", "path", "path", "circle"] for r in few + most)
    assert ".sim-turn { transform-box: fill-box; transform-origin: center;" in (SRC / "sim.css").read_text("utf-8")
