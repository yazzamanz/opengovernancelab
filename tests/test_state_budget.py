"""The state budget as one shared set of figures, and the money round the pyramid (the owner, 26 December 2026). No network.

The figures are made up and small, so that every sum can be done in the head.
"""

import json
import re
import subprocess
from pathlib import Path

import pytest

from ogl_publish import statebudget

from test_accessibility_check import NODE
from test_ministry import served  # noqa: F401  (a small build with a budget)
from test_portal_reader import run_reader
from test_publish import get

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
MONEY, PYRAMID = (SRC / "pyramid_money.js").read_text("utf-8"), (SRC / "pyramid.js").read_text("utf-8")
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
    assert first == {"chapter": "0100", "post": 1, "chapter_title": "Kapittel 0100", "post_title": "Post, kan overføres", "ministry": "Kunnskapsdepartementet", "post_group": "operations", "part": "ordinary",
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
    assert pyramid["income"] == file["income"] and pyramid["balance"] == file["balance"]
    answers, outside = run_reader(dist, [("/state-budget", {})])
    assert outside == [] and answers[0]["body"]["data"] == file and any("oljefondet" in c for c in answers[0]["body"]["caveats_nb"])


# --- the page -----------------------------------------------------------------------------------------------------------

def _run(code: str):
    stub = "const kroner = n => n + ' tusen', el = (tag, more, ...inside) => ({ tag, more, inside }), outside = (url, words) => words;"
    return json.loads(subprocess.run([NODE, "-e", stub + MONEY + code], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_the_rim_follows_the_change_and_a_blobs_area_its_amount():
    group = {"title": "T", "what": "", "counted": True, "note": None}
    budget = {"year": 2027, "year_before": 2026, "amounts": [110, 90, None], "amounts_before": [100, 100, None], "balance": [],
              "income": [{**group, "id": "vat", "before": 4e9, "now": 1e9}, {**group, "id": "fund", "before": 1e9, "now": 4e9}]}
    got = _run(f"""pyramidMoney.read({json.dumps(budget)}); pyramidMoney.layout(1000, 100);
      console.log(JSON.stringify({{ rims: [pyramidMoney.rim(0, 110), pyramidMoney.rim(1, 90), pyramidMoney.rim(2, null)], said: [pyramidMoney.change(110, 100), pyramidMoney.change(90, 100), pyramidMoney.change(5, 0), pyramidMoney.change(10000, 10001)], at: pyramidMoney.places() }}));""")
    more, less, none = got["rims"]
    assert more["deep"] == pytest.approx(less["deep"]) and not more["less"] and less["less"] and none is None
    assert got["said"] == ["+10,0\u00a0%", "−10,0\u00a0%", "ny", "0,0\u00a0%"]
    assert got["at"][1]["r"] == pytest.approx(2 * got["at"][0]["r"]) and got["at"][0]["was"] == pytest.approx(2 * got["at"][0]["r"])   # four times the amount, four times the area


@needs_node
def test_without_last_years_figures_there_is_no_money_to_show():
    assert _run("pyramidMoney.read({ year: 2027, amounts: [1] }); console.log(JSON.stringify([pyramidMoney.there, pyramidMoney.income, pyramidMoney.high(400)]));") == [False, False, 0]


def test_the_page_says_what_the_money_does_not_mean():
    assert "er ikke justert for prisstigning" in MONEY and "Størrelsen sier ikke hvor viktig et departement er." in MONEY and "ikke det som faktisk kom inn" in MONEY
    assert "fordi de går inn i oljefondet" in MONEY and "går ikke opp" in MONEY and "Vi har sortert inntektene i grupper" in MONEY


def test_every_part_of_the_picture_can_be_hidden():
    for part in ('"data-pl": layer', "xp-pcross", "xp-pgroups", "xp-pmoney", "xp-pincome"):
        assert part in PYRAMID
    assert re.search(r'role: "group", "aria-label": "Vis eller skjul deler av bildet"', PYRAMID) and "hidden.delete(n.layer)" in PYRAMID   # what the reader chooses in a list is shown again


def test_the_notes_are_for_the_year_they_were_written_for():
    for (year, group), note in statebudget.NOTES.items():
        assert group in {key for key, _, _ in statebudget.GROUPS} and str(year) in note["links"][0]["words"] and all(link["url"].startswith("https://www.stortinget.no/") for link in note["links"])


def test_a_new_post_has_no_source_for_the_year_before():
    new = [{**NEW[0], "appropriations": [*NEW[0]["appropriations"], decided("0999", "01", 5)]}]
    line = next(r for r in statebudget.of(statebudget.post_rows(OLD, new))["spending_lines"] if r["chapter"] == "0999")
    assert (line["before"], line["source_url_before"]) == (0, None) and line["source_url"]


def test_a_note_says_that_ai_wrote_it():
    group = next(g for g in statebudget.of(statebudget.post_rows(OLD, NEW))["income"] if g["id"] == "tax_people")
    assert group["note"]["review_status"] == "unreviewed" and group["note"]["generated_by"]["model"] and "Skrevet av KI" in MONEY and "Ikke validert." in MONEY


def test_a_budget_is_spending_and_income():
    """The owner on 26 December 2026: "Change 'penger' to Utgifter. I think a 'budsjett' consist of inntekter and utgifter"."""
    assert '"Budsjett"), chip({ id: "xp-pmoney" }, "--accent", "Utgifter")' in PYRAMID and '"--money", "Inntekter"' in PYRAMID and '"Penger"' not in PYRAMID
    assert "Statsbudsjettet har to deler: utgifter og inntekter." in MONEY and "Hele budsjettet" not in MONEY
