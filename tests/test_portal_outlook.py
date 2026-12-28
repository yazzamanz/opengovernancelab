"""The outlook on a kommune's page: the load on each person of working age, the words for it, and what the reader is warned of.

The model is run in node on one made-up kommune, changed a figure at a time; the page itself is used in Chrome. No network.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from test_portal_kommune import ROOT, needs_chrome, used  # noqa: F401  (used is a fixture)
from test_rundskriv_comments_portal import needs_node

SOURCE = ROOT / "site" / "portal" / "src" / "outlook.js"
LINES = ("barnevern", "helsestasjon-skolehelse", "barnehage", "grunnskole", "skolefritidsordning", "omsorg-aktivisering", "omsorg-hjemme", "omsorg-institusjon")
AGES = ("1-5", "6-15", "16-18", "19-66", "67-79", "80+")


def kommune(people: dict | None = None, cost: dict | None = None, figures: dict | None = None, spread: float = 0.0) -> dict:
    """A kommune where nothing changes: 100 in each age group and 1000 on each line. ``people`` and ``cost`` give the change per year."""
    people, cost = people or {}, cost or {}
    alternatives = {"LLML": -spread, "MMMM": 0.0, "HHMH": spread}
    population = [{"group_id": f"group:age:{g}", "series": "registered", "year": "2026", "residents": 100} for g in AGES]
    population += [{"group_id": f"group:age:{g}", "series": a, "year": str(y), "residents": round(100 * (1 + people.get(g, {}).get(y, 0)))}
                   for g in AGES for a in alternatives for y in (2030, 2040, 2050)]
    lines = [{"cost_id": f"cost:{line}", "forecast": [{"alternative": a, "year": str(y), "net_at_unchanged_cost_per_resident": 1000 * (1 + cost.get(y, 0) + d), "net_change": 1000 * (cost.get(y, 0) + d)}
             for a, d in alternatives.items() for y in (2030, 2040, 2050)]} for line in LINES]
    accounts = {"net_operating_result": (2, 2), "free_reserve": (10, 10), "net_loan_debt": (90, 90), **(figures or {})}
    return {"whole": {"population": population, "key_figures": [{"figure": f, "year": "2025", "value": v, "country": c} for f, (v, c) in accounts.items()]}, "lines": lines}


def run(tmp_path: Path, expression: str, *cases: dict) -> list:
    script = ("const node = () => ({ append() {}, setAttribute() {}, addEventListener() {}, style: {} }), el = node, svg = node, enc = x => x, link = node;\n" + SOURCE.read_text("utf-8")
              + f"\nprocess.stdout.write(JSON.stringify({json.dumps(cases)}.map(c => {{ const m = outlook.modelOf(c.whole, c.lines, 'Prøve'); return {expression}; }})));")
    (tmp_path / "run.js").write_text(script, "utf-8")
    done = subprocess.run([shutil.which("node"), str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


@needs_node
def test_the_load_is_what_the_services_take_over_those_who_carry_it(tmp_path: Path):
    same, more, fewer, both = run(tmp_path, "[2030, 2040, 2050].map(y => Math.round(m.press('MMMM', y) * 100))",
                                  kommune(), kommune(cost={2040: .2}), kommune(people={"19-66": {2040: -.2}}), kommune(people={"19-66": {2040: .2}}, cost={2040: .2}))
    assert same == [0, 0, 0] and more == [0, 20, 0] and fewer == [0, 25, 0] and both == [0, 0, 0]


@needs_node
def test_a_change_the_reader_makes_moves_only_its_own_service_and_never_today(tmp_path: Path):
    (now, then, layers), = run(tmp_path, "[m.press('MMMM', 2026, { eldre: -20 }), Math.round(m.press('MMMM', 2040, { eldre: -20 }) * 1000), ['helse', 'barnehage', 'skole', 'eldre'].map(l => Math.round(m.share(l, 'MMMM', 2040, { eldre: -20 }) * 1000))]", kommune())
    assert now == 0 and then == -75 and layers == [250, 125, 250, 300]   # three of the eight lines, a fifth down


@needs_node
def test_one_missing_figure_means_no_picture_rather_than_a_lighter_sack(tmp_path: Path):
    whole, line, amount, age, future = kommune(), kommune(), kommune(), kommune(), kommune()
    line["lines"].pop()
    amount["lines"][0]["forecast"][4]["net_change"] = None
    age["whole"]["population"] = [r for r in age["whole"]["population"] if not (r["group_id"].endswith("80+") and r["series"] == "HHMH")]
    future["whole"]["population"] = [r for r in future["whole"]["population"] if r["series"] != "registered"]
    assert run(tmp_path, "[m.ok, outlook.watchOf(m).length]", whole, line, amount, age, future) == [[True, 0], [False, 0], [False, 0], [False, 0], [False, 0]]


@needs_node
def test_little_maintenance_is_a_warning_only_under_half_of_the_country_without_oslo(tmp_path: Path):
    def spends(*figures: int | None) -> dict:
        case = kommune()
        case["whole"]["buildings"] = [{"year": str(2026 - len(figures) + i), "maintenance_per_m2": n, "maintenance_per_m2_without_oslo": 112} for i, n in enumerate(figures)]
        return case
    said = run(tmp_path, "outlook.watchOf(m).map(w => w.title)", spends(55), spends(56), spends(20, 90), spends(20, None), spends(None))
    title = "Vedlikehold av bygg: {} kroner per kvadratmeter her, 112 i landet uten Oslo"
    assert said == [[title.format(55)], [], [], [title.format(20)], []]
    (item,), = [run(tmp_path, "outlook.watchOf(m)[0]", spends(55))]
    assert item["mini"] == {"a": 112, "b": 55, "la": "uten Oslo", "lb": "her"}   # "landet" is SSB's figure with Oslo, another number
    assert "Vi har satt grensen" in item["text"]
    full = kommune(people={"80+": {2030: .3}, "19-66": {2030: -.1}, "6-15": {2030: -.3}, "1-5": {2030: -.3}}, figures={"net_operating_result": (-1, 2)})
    full["whole"]["buildings"] = spends(20)["whole"]["buildings"]
    (titles,), = [run(tmp_path, "outlook.watchOf(m).map(w => w.title)", full)]
    assert len(titles) == 5 and title.format(20) not in titles   # it never takes the place of a warning about people or the economy


@needs_node
def test_the_warning_on_maintenance_says_when_the_area_moved_by_more_than_a_quarter(tmp_path: Path):
    """Issue #778: the figure per square metre falls when the area grows, also when as much is spent."""
    def areas(*owned: int | None, first: int = 2023) -> dict:
        case = kommune()
        case["whole"]["buildings"] = [{"year": str(first + i), "maintenance_per_m2": 37, "maintenance_per_m2_without_oslo": 112, "owned_m2": n} for i, n in enumerate(owned)]
        return case
    gap = areas(100, 200)
    gap["whole"]["buildings"][0]["year"] = "2021"   # not the year before: what lies between is not known
    said = run(tmp_path, "outlook.watchOf(m)[0].text.split('uten Oslo. ')[1] || null", areas(12921, 8528, 12976), areas(200, 100, 100), areas(100, 125), areas(100, 126), areas(100, 74), areas(100, None, 200), gap)
    assert said[0] == "Arealet kommunen har rapportert til SSB, gikk fra 8\u00a0528 kvadratmeter i 2024 til 12\u00a0976 i 2025. Da kan tallet endre seg uten at dere bruker mer eller mindre. Sjekk arealet dere har rapportert."
    assert [bool(s) for s in said] == [True, False, False, True, True, False, False]   # the second moved the year before the one warned about


NUMBERS = {"renumbered": [{"old_code": "3823", "old_name": "Fyresdal", "changed_on": "2024-01-01", "how": "new_number"}], "kept": [],
           "split": [{"old_code": "1507", "old_name": "Ålesund", "changed_on": "2024-01-01", "how": "split"}]}


@needs_node
def test_the_notes_tell_an_old_number_a_split_and_a_figure_ssb_lacks_apart(tmp_path: Path):
    """Issue #777: a renumbered kommune, one that kept its number, and Ålesund and Haram."""
    source = (ROOT / "site" / "portal" / "src" / "kommune.js").read_text("utf-8")
    body = source[source.index("function numberNotes("):source.index("// The economy: the latest year")]
    old = [{"year": y, "number_then": "3823"} for y in ("2022", "2023")] + [{"year": "2024", "number_then": None}]
    cases = [[{"earlier_numbers": NUMBERS["renumbered"]}, old, ["2021"]], [{"earlier_numbers": NUMBERS["kept"]}, old[2:], ["2021"]], [{"earlier_numbers": NUMBERS["split"]}, old[2:], ["2021", "2022", "2023", "2025"]]]
    (tmp_path / "notes.js").write_text(body + f"process.stdout.write(JSON.stringify({json.dumps(cases)}.map(c => numberNotes(...c))));", "utf-8")
    renumbered, kept, split = json.loads(subprocess.run([shutil.which("node"), str(tmp_path / "notes.js")], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert renumbered == {"before": [], "missing": ["2021"], "words": ["Tallene for 2022 og 2023 har SSB under kommunens gamle nummer, 3823."]}
    assert kept == {"before": [], "missing": ["2021"], "words": []}
    assert split["before"] == ["2021", "2022", "2023"] and split["missing"] == ["2025"]
    assert split["words"] == ["Kommunen fikk nytt nummer i 2024, da Ålesund (nummer 1507) ble delt. SSBs tall fra før det gjelder hele den gamle kommunen. Derfor viser vi dem ikke her."]


@needs_node
def test_the_head_says_which_way_and_never_how_bad(tmp_path: Path):
    asked = {-.6: "mindre", -.05: "mindre", -.004: "like mye", 0: "like mye", .004: "like mye", .05: "mer", .6: "mer"}
    (said, amounts), = run(tmp_path, f"[{json.dumps(list(asked))}.map(x => outlook.wayOf(x).word), [.1, .25, -.33, .5, 1, 2].map(outlook.amountWords)]", kommune())
    assert said == list(asked.values())
    assert amounts == ["om lag en tidel mer", "om lag en firedel mer", "om lag en tredel mindre", "om lag halvparten mer", "om lag dobbelt så mye", "mer enn dobbelt så mye"]


@needs_node
@pytest.mark.parametrize(("case", "titles"), [
    (kommune(), []),
    (kommune(figures={"net_operating_result": (-.1, 2), "free_reserve": (4.9, 10), "net_loan_debt": (113, 90)}), ["Driften gikk i minus", "Disposisjonsfond: 4,9 prosent her, 10,0 i landet", "Netto lånegjeld: 113,0 prosent her, 90,0 i landet"]),
    (kommune(figures={"net_operating_result": (0, 2), "free_reserve": (5, 10), "net_loan_debt": (112, 90)}), []),
    (kommune(figures={"net_operating_result": (None, 2), "free_reserve": (None, 10), "net_loan_debt": (200, None)}), []),
    (kommune(people={"80+": {2030: .2}}), ["Mange flere på 80 år og eldre"]),
    (kommune(people={"80+": {2030: .19, 2040: .49}}), []),
    (kommune(people={"6-15": {2040: -.15}, "1-5": {2030: .1}}), ["Flere barnehagebarn", "Færre skolebarn"]),   # the nearest in time first
    (kommune(cost={2030: -.02, 2040: .15, 2050: .15}), ["Mindre å bære først, mer siden"]),
    (kommune(cost={2040: .15, 2050: .15}), ["Like mye å bære først, mer siden"]),
    (kommune(cost={2030: .01, 2040: .15, 2050: .15}), ["Brattest fra 2030 til 2040"]),
    (kommune(spread=.1), ["Retningen er usikker"]),
])
def test_what_the_reader_is_warned_of_follows_a_limit(tmp_path: Path, case: dict, titles: list):
    assert run(tmp_path, "outlook.watchOf(m).map(w => w.title)", case) == [titles]


@needs_node
def test_never_more_than_five_warnings(tmp_path: Path):
    case = kommune(people={"80+": {2030: .3}, "19-66": {2030: -.1}, "6-15": {2030: -.3}, "1-5": {2030: -.3}}, figures={"net_operating_result": (-1, 2), "free_reserve": (1, 10), "net_loan_debt": (200, 90)})
    assert run(tmp_path, "outlook.watchOf(m).length", case) == [5]


@needs_node
def test_the_drawn_way_meets_ssbs_years_and_makes_no_top_of_its_own(tmp_path: Path):
    (at, inside), = run(tmp_path, "(() => { const ys = [0, -.05, .3, .32], f = outlook.smooth(ys, m.years), all = Array.from({ length: 97 }, (_, i) => f(2026 + i / 4)); return [m.years.map(y => Math.round(f(y) * 1000)), Math.min(...all) >= -.0501 && Math.max(...all) <= .3201]; })()", kommune())
    assert at == [0, -50, 300, 320] and inside


def test_the_page_says_what_the_picture_is_not():
    source = SOURCE.read_text("utf-8")
    for words in ("Dette er ikke en budsjettprognose: ", "inntektene framover er ikke med", "all eldreomsorg følger tallet på dem som er 80 år og eldre", "Siden vet ikke hva valget gjør med tilbudet", "kan ikke sammenlignes med bakken i en annen kommune"):
        assert words in source
    for word in ("uventet", "merkes da", "sjekk om", "tyngre", "lettere", "innspar", "besparelse", "krise", "billigst", "dyrest"):
        assert word not in source.lower()


@needs_chrome
def test_a_reader_can_choose_a_year_and_repack_the_sack(used: dict):  # noqa: F811
    way = used["outlook"]
    assert way["start"].startswith("Mot 2040 får hver i arbeidsfør alder mer å bære") and way["year"].startswith("Mot 2030 får hver i arbeidsfør alder like mye å bære")
    assert way["warned"] == ["Like mye å bære først, mer siden", "Mange flere på 80 år og eldre"] and way["link"] == "#service-area-kommune/service_area%3Aomsorgstjenester/0301"
    assert way["packed"].startswith("Valget gir hver mindre å bære.") and "med endringene du har valgt" in way["lead"] and "eldreomsorg −5 % per innbygger" in way["table"]
    assert way["reset"].startswith("Trykk pluss eller minus") and way["wide"] <= 0
    assert "Mot 2040 får hver i arbeidsfør alder mer å bære" in way["note"] and "Pakk om sekken" not in way["note"] and "Dette er ikke en budsjettprognose" in way["note"]


def test_the_words_on_the_hill_have_an_edge_so_that_no_line_runs_through_them():   # issue #602
    source, styles = (ROOT / "site" / "portal" / "src" / "outlook.js").read_text("utf-8"), (ROOT / "site" / "portal" / "src" / "styles.css").read_text("utf-8")
    assert 'class: "halo on-hill" }, "Brattest her")' in source
    assert ".o-land .halo{paint-order:stroke;" in styles and ".o-land .on-hill{stroke:var(--hill-2)}" in styles


@needs_chrome
def test_the_box_with_figures_goes_away_when_the_page_is_scrolled_or_another_place_is_tapped(used: dict):  # noqa: F811
    tip = used["tip"]
    assert tip["tapped"] and tip["mouse"], "a tap and a resting mouse both show the figures"
    assert not tip["scrolled"] and not tip["elsewhere"] and not tip["escaped"] and not tip["left"]


@needs_chrome
def test_the_row_of_ways_is_one_line_high_on_a_phone(used: dict):  # noqa: F811
    row = used["phoneRow"]
    assert len(row["heights"]) > 2 and all(44 <= height <= 48 for height in row["heights"]), row
    assert row["sideways"] <= 0
