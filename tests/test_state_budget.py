"""The state budget as one shared set of figures, and the money round the pyramid (the owner, 26 December 2026). No network.

The figures are made up and small, so that every sum can be done in the head.
"""

import json
import re
import subprocess
from pathlib import Path

import pytest

from ogl_publish import statebudget
from ogl_publish.api import STATE_BUDGET_STATEMENTS
from ogl_publish.modeltext import marking_faults

from test_accessibility_check import NODE
from test_ministry import built as made, served  # noqa: F401  (a small build with a budget)
from test_portal_reader import run_reader
from test_publish import get

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
MONEY, PYRAMID, RIVER = ((SRC / name).read_text("utf-8") for name in ("pyramid_money.js", "pyramid.js", "budget_river.js"))
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")


def dfo(year: int, chapter: str, post: str, amount: int) -> dict:
    income = chapter >= "3000"
    return {"year": year, "kapittel": chapter, "kapittel_name": f"Kapittel {chapter}", "post": post, "post_name": "Post", "fagdepartement": {"name": "Finansdepartementet"},
            "side": "income" if income else "expenditure", "adopted": -amount if income else amount, "adopted_rows": 1}


def decided(chapter: str, post: str, amount: int) -> dict:
    return {"kapittel": chapter, "kapittel_name": f"Kapittel {chapter}", "post": post, "post_name": "Post, kan overføres ...", "amount": amount}


# Ordinary spending 100, of which tax 60, fees 10 and 30 from the fund. Oil gives 50, takes 5 and leaves 45 for the fund.
YEAR = [("0100", "01", 100), ("2440", "30", 5), ("2800", "50", 45), ("2650", "90", 7), ("5501", "70", 40), ("5501", "74", 20), ("5521", "70", 6), ("5536", "71", 4), ("5800", "50", 30), ("5440", "24", 20), ("5507", "71", 30), ("5310", "90", 7)]
OLD = [dfo(2026, *r) for r in YEAR]
NEW = [{"kind": "budget", "session": "2026-2027", "provenance": {"source_page": "https://www.stortinget.no/vedtak"}, "appropriations": [decided(c, p, 2 * n) for c, p, n in YEAR]}]


def test_the_budget_balances_and_oil_the_fund_and_loans_stand_apart():
    found = statebudget.of(statebudget.post_rows(OLD, NEW))
    assert (found["year_before"], found["year"], found["total"], found["adopted_by"]) == (2026, 2027, {"before": 105, "now": 210}, "stortinget")
    for year, times in zip(found["balance"], (1, 2)):
        assert year == {"year": 2025 + times, "spending": 100 * times, "income": 70 * times, "from_fund": 30 * times, "left_over": 0, "petroleum_income": 50 * times, "petroleum_spending": 5 * times,
                        "to_fund": 45 * times, "petroleum_left_over": 0, "lent": 7 * times, "paid_back_and_borrowed": 7 * times}
    held = {g["id"]: g for g in found["income"]}
    assert {k: g["before"] for k, g in held.items() if g["before"]} == {"vat": 6, "tax_people": 40, "tax_companies": 20, "fees": 4, "fund": 30, "petroleum": 50}
    assert [k for k, g in held.items() if not g["counted"]] == ["petroleum"] and sum(g["now"] for g in held.values() if g["counted"]) == 200


def test_a_figure_that_is_lost_shows_in_the_balance():
    short = [{**NEW[0], "appropriations": [a for a in NEW[0]["appropriations"] if a["kapittel"] != "5440"]}]
    before, now = statebudget.of(statebudget.post_rows(OLD, short))["balance"]
    assert before["petroleum_left_over"] == 0 and now["petroleum_left_over"] == -40


def test_a_line_joins_on_chapter_and_post_and_names_its_source():
    found = statebudget.of(statebudget.post_rows(OLD, NEW, {"0100": "Kunnskapsdepartementet"}))
    first = found["spending_lines"][0]
    assert first == {"chapter": "0100", "post": 1, "chapter_title": "Kapittel 0100", "post_title": "Post, kan overføres", "ministry": "Kunnskapsdepartementet", "post_group": "operations", "part": "ordinary", "receiver": "state", "receiver_by": statebudget.RECEIVERS_BY,
                     "before": 100, "now": 200, "source": "stortinget", "source_url": "https://www.stortinget.no/vedtak", "source_url_before": statebudget.post_rows(OLD, [])[0]["source_url"]}
    assert first["source_url_before"] != first["source_url"]
    assert {line["part"] for line in found["income_lines"]} == set(statebudget.PARTS) and all(line["now"] > 0 for line in found["income_lines"])
    assert statebudget.of([]) is None and statebudget._title("Avgifter mv. ...") == "Avgifter mv."


@pytest.mark.parametrize("chapter, post, group", [("5700", 71, "social_security"), ("5700", 72, "employers"), ("5701", 71, "other"), ("5502", 71, "tax_companies"), ("5565", 70, "fees"), ("5583", 70, "fees"), ("5351", 85, "returns"),
                                                  ("5685", 85, "petroleum"), ("5656", 85, "returns"), ("3400", 1, "other"), ("5999", 90, None), ("5509", 70, "petroleum")])
def test_where_an_income_is_sorted(chapter, post, group):
    assert statebudget.income_group(chapter, post) == group


def test_the_route_the_file_and_the_page_have_the_same_figures(served):
    dist, api = served
    body, file = get(api, "/v1/state-budget"), json.loads((dist / "data" / "state_budget.json").read_text("utf-8"))
    assert body["data"] == file and file["total"]["now"] == sum(m["now"] for m in file["ministries"]) + 5   # the new chapter 2950 has no ministry, and is in the sum
    assert body["provenance"] and all(nb != c for c, nb in zip(body["caveats"], body["caveats_nb"])) and set(body["statements"]) >= {"link_class", "review_status"}
    pyramid = get(api, "/v1/pyramid")["data"]["budget"]
    assert pyramid["income"] == file["income"] and pyramid["receivers"] == file["receivers"] and pyramid["balance"] == file["balance"]
    answers, outside = run_reader(dist, [("/state-budget", {})])
    assert outside == [] and answers[0]["body"]["data"] == file and any("oljefondet" in c for c in answers[0]["body"]["caveats_nb"])


# --- the page -----------------------------------------------------------------------------------------------------------

def _run(code: str):
    stub = "const kroner = n => n + ' tusen', el = (tag, more, ...inside) => ({ tag, more, inside }), outside = (url, words) => words;"
    return json.loads(subprocess.run([NODE, "-e", stub + MONEY + RIVER + code], capture_output=True, text=True, check=True).stdout)


def _budget() -> dict:
    """What the page gets: every source of income and every receiver, each with an amount of its own, and the two sides equal."""
    income = [{"id": key, "title": title, "what": "", "counted": key != "petroleum", "note": None, "before": 20e9 + i * 1e9, "now": 25e9 + i * 1e9} for i, (key, title, _) in enumerate(statebudget.GROUPS)]
    paid = {year: sum(g[year] for g in income if g["counted"]) for year in ("before", "now")}
    receivers = [{"id": key, "title": title, "what": "", "before": 5e9, "now": 5e9} for key, title, _ in statebudget.RECEIVERS]
    receivers[0].update({year: paid[year] - 5e9 * (len(receivers) - 1) for year in paid})
    return {"year": 2027, "year_before": 2026, "amounts": [110, 90, None], "amounts_before": [100, 100, None], "balance": [], "income": income, "receivers": receivers, "receivers_by": statebudget.RECEIVERS_BY}


@needs_node
def test_the_rim_follows_the_change():
    got = _run(f"""pyramidMoney.read({json.dumps(_budget())});
      console.log(JSON.stringify({{ rims: [pyramidMoney.rim(0, 110), pyramidMoney.rim(1, 90), pyramidMoney.rim(2, null)], said: [[110, 100], [90, 100], [5, 0], [10000, 10001]].map(([a, b]) => pyramidMoney.words.change(a, b)) }}));""")
    more, less, none = got["rims"]
    assert more["deep"] == pytest.approx(less["deep"]) and not more["less"] and less["less"] and none is None
    assert got["said"] == ["+10,0\u00a0%", "−10,0\u00a0%", "ny", "0,0\u00a0%"]


@needs_node
def test_without_last_years_figures_there_is_no_money_to_show():
    assert _run("pyramidMoney.read({ year: 2027, amounts: [1] }); budgetRiver.read(pyramidMoney.budget); console.log(JSON.stringify([pyramidMoney.there, budgetRiver.rows]));") == [False, {"from": [], "to": []}]


@needs_node
@pytest.mark.parametrize("wide, high", [(700, 690), (880, 690), (1520, 850), (2160, 1300)])
def test_the_bands_are_as_wide_as_their_amounts_and_stand_clear_of_each_other(wide, high):
    budget = _budget()
    at = _run(f"budgetRiver.read({json.dumps(budget)}); console.log(JSON.stringify(budgetRiver.wide({wide}, {high})));")
    total = sum(g["now"] for g in budget["receivers"])
    for side in (at["from"], at["to"]):
        assert sum(p["r"]["now"] for p in side) == pytest.approx(total) and sum(p["h"] for p in side) == pytest.approx(at["deep"])   # both sides fill the treasury
        assert all(p["h"] / p["r"]["now"] == pytest.approx(at["k"]) for p in side)   # one scale for all
        assert all(a["mid"] + a["slot"] / 2 < b["mid"] - b["slot"] / 2 for a, b in zip(side, side[1:])) and side[-1]["mid"] + side[-1]["slot"] / 2 <= high
    assert at["gate"][1] >= 0 and at["gate"][1] + at["deep"] <= high and at["x0"] < at["left"] < at["gate"][0] < at["right"] < at["x1"]


@needs_node
def test_on_a_phone_the_money_runs_down_one_trunk():
    at = _run(f"budgetRiver.read({json.dumps(_budget())}); console.log(JSON.stringify(budgetRiver.narrow(359)));")
    assert at["from"][0]["x"] == pytest.approx(at["x0"]) and at["to"][-1]["x"] == pytest.approx(at["x0"])   # both sides fill the trunk from edge to edge
    assert [p["x"] for p in at["from"]] == sorted(p["x"] for p in at["from"]) and [p["x"] for p in at["to"]] == sorted((p["x"] for p in at["to"]), reverse=True)   # so no band crosses another
    assert at["arm"] < 359 * 0.55


@needs_node
def test_every_group_of_the_build_has_a_row_and_one_the_page_does_not_know_is_not_lost():
    budget = _budget()
    rows = _run(f"budgetRiver.read({json.dumps(budget)}); console.log(JSON.stringify(budgetRiver.rows));")
    assert [len(rows["from"]), len(rows["to"])] == [6, 15]
    assert sorted(i for r in rows["to"] for i in r["of"]) == sorted(key for key, _, _ in statebudget.RECEIVERS)
    assert sorted(i for r in rows["from"] for i in r["of"]) == sorted(key for key, _, _ in statebudget.GROUPS if key != "petroleum")
    budget["receivers"].append({"id": "new", "title": "Ny", "what": "", "before": 1, "now": 1})
    assert _run(f"budgetRiver.read({json.dumps(budget)}); console.log(JSON.stringify(budgetRiver.rows.to.at(-1)));")["title"] == "Ny"


def test_the_page_says_what_the_money_does_not_mean():
    assert "er ikke justert for prisstigning" in MONEY and "Størrelsen sier ikke hvor viktig et departement er." in MONEY
    assert "går inn i oljefondet" in RIVER and "går ikke opp" in RIVER and "ikke det som faktisk ble betalt" in RIVER and "Budsjettet sier ikke hvilken inntekt som betaler hvilken utgift." in RIVER
    assert "ikke én person" in RIVER and "netto" not in RIVER.lower()   # the two ways are not subtracted


def test_the_sorting_is_marked_as_ais_where_it_stands():
    assert "KI har sortert utgiftene etter hvem som får dem" in RIVER and "Ikke validert." in RIVER and "sortert av KI, ikke validert" in RIVER and "wrote(paid.receivers_by)" in RIVER and "wrote(g.note)" in RIVER
    assert statebudget.RECEIVERS_BY["review_status"] == "unreviewed" and statebudget.RECEIVERS_BY["generated_by"]["model"]


def test_every_part_of_the_picture_can_be_hidden():
    for part in ('"data-pl": layer', "xp-pcross", "xp-pgroups", "xp-pmoney"):
        assert part in PYRAMID
    assert re.search(r'role: "group", "aria-label": "Vis eller skjul deler av bildet"', PYRAMID) and "hidden.delete(n.layer)" in PYRAMID   # what the reader chooses in a list is shown again
    assert 'chip("from", "Inntekter")' in RIVER and 'chip("to", "Utgifter")' in RIVER


def test_the_river_calls_no_other_site_and_every_name_in_it_is_a_button():
    assert "fetch(" not in RIVER and "innerHTML" not in RIVER and 'api("/state-budget")' in RIVER
    assert 'el("button", { type: "button", class: `rname' in RIVER and '"aria-hidden": "true", focusable: "false"' in RIVER


# --- who gets the money first -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("chapter, post, group, name, to", [
    ("0571", 60, "transfers_to_kommuner", "Kommunal- og distriktsdepartementet", "kommuner"), ("0732", 72, "transfers_to_others", "Helse- og omsorgsdepartementet", "hospitals"), ("2670", 70, "transfers_to_others", "Arbeids- og inkluderingsdepartementet", "pension"),
    ("1750", 21, "operations", "Forsvarsdepartementet", "abroad"), ("1720", 1, "operations", "Forsvarsdepartementet", "defence"), ("0440", 1, "operations", "Justis- og beredskapsdepartementet", "state"), ("1820", 1, "operations", "Energidepartementet", "state"),
    ("1820", 77, "transfers_to_others", "Energidepartementet", "power"), ("0260", 50, "transfers_within_state", "Kunnskapsdepartementet", "schools"), ("0634", 1, "operations", "Arbeids- og inkluderingsdepartementet", "state"), ("0634", 76, "transfers_to_others", "Arbeids- og inkluderingsdepartementet", "jobless"),
    ("1150", 74, "transfers_to_others", "Landbruks- og matdepartementet", "farming"), ("0335", 79, "transfers_to_others", "Kultur- og likestillingsdepartementet", "associations"), ("9998", 70, "transfers_to_others", None, "others"),
    ("2440", 30, "investment", "Energidepartementet", None), ("2800", 50, "transfers_within_state", "Finansdepartementet", None), ("2410", 90, "loans_and_capital", "Kunnskapsdepartementet", None)])
def test_who_gets_the_money_first(chapter, post, group, name, to):
    assert statebudget.receiver(chapter, post, group, name) == to


def test_every_receiver_carries_the_mark_and_a_build_where_one_does_not_is_stopped(tmp_path, monkeypatch):
    found = statebudget.of(statebudget.post_rows(OLD, NEW))
    assert found["receivers"] and all(not marking_faults(r) and r["generated_by"] == found["receivers_by"]["generated_by"] for r in found["receivers"])
    lines = found["spending_lines"]
    assert any(line["receiver"] for line in lines) and all(line["receiver_by"] == (found["receivers_by"] if line["receiver"] else None) for line in lines), "a line read alone is marked too"
    assert (STATE_BUDGET_STATEMENTS["link_class"], STATE_BUDGET_STATEMENTS["review_status"]) == ("mixed", "unreviewed")
    failed = lambda build: [c["check"] for c in build.checks if not c["passed"] and "who gets the money first" in c["check"]]  # noqa: E731
    for name in ("marked", "unmarked", "one-line"):
        (tmp_path / name).mkdir()
    assert not failed(made(tmp_path / "marked"))
    monkeypatch.setattr(statebudget, "RECEIVERS_BY", {**statebudget.RECEIVERS_BY, "review_status": "reviewed"})
    assert failed(made(tmp_path / "unmarked"))
    monkeypatch.undo()
    whole = statebudget.of

    def one_line_bare(rows):
        budget = whole(rows)
        next(line for line in budget["spending_lines"] if line["receiver"])["receiver_by"] = None
        return budget
    monkeypatch.setattr(statebudget, "of", one_line_bare)
    assert failed(made(tmp_path / "one-line"))


def test_the_receivers_add_up_to_what_the_state_spends():
    found = statebudget.of(statebudget.post_rows([*OLD, dfo(2026, "0571", "60", 30), dfo(2026, "5800", "51", 30)], NEW))
    for year, balance in zip(("before", "now"), found["balance"]):
        assert sum(r[year] for r in found["receivers"]) == balance["spending"] == balance["income"] + balance["from_fund"]
    held = {r["id"]: r["before"] for r in found["receivers"] if r["before"]}
    assert held == {"state": 100, "kommuner": 30} and {line["receiver"] for line in found["spending_lines"] if line["part"] != "ordinary"} == {None}
    assert all("receiver" not in line for line in found["income_lines"]) and len({key for key, _, _ in statebudget.RECEIVERS}) == len(statebudget.RECEIVERS)


def test_the_notes_are_for_the_year_they_were_written_for():
    for (year, group), note in statebudget.NOTES.items():
        assert group in {key for key, _, _ in statebudget.GROUPS} and str(year) in note["links"][0]["words"] and all(link["url"].startswith("https://www.stortinget.no/") for link in note["links"])


def test_a_new_post_has_no_source_for_the_year_before():
    new = [{**NEW[0], "appropriations": [*NEW[0]["appropriations"], decided("0999", "01", 5)]}]
    line = next(r for r in statebudget.of(statebudget.post_rows(OLD, new))["spending_lines"] if r["chapter"] == "0999")
    assert (line["before"], line["source_url_before"]) == (0, None) and line["source_url"]


def test_a_note_says_that_ai_wrote_it():
    group = next(g for g in statebudget.of(statebudget.post_rows(OLD, NEW))["income"] if g["id"] == "tax_people")
    assert group["note"]["review_status"] == "unreviewed" and group["note"]["generated_by"]["model"] and " Skrevet av KI" in RIVER and "Ikke validert." in RIVER


def test_a_budget_is_spending_and_income():
    """The owner on 26 December 2026: "Change 'penger' to Utgifter. I think a 'budsjett' consist of inntekter and utgifter"."""
    assert 'chip({ id: "xp-pmoney" }, "--accent", "Utgifter")' in PYRAMID and '"#utforsk/budsjett"' in PYRAMID and '"Penger"' not in PYRAMID + RIVER
    assert 'el("h3", {}, "Inntekter")' in RIVER and 'el("h3", {}, "Utgifter")' in RIVER
