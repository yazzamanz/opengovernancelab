"""The width of a side of the pyramid is the ministry's share of the state budget (the owner, 26 December 2026)."""

import json
import math
import re
import sqlite3
import subprocess
from pathlib import Path

import pytest

from ogl_publish import ministry, pyramid
from test_accessibility_check import NODE

JS = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "pyramid.js").read_text("utf-8")
GROUPS = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "pyramid_groups.js").read_text("utf-8")
PERSPECTIVES = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "pyramid_perspectives.js").read_text("utf-8")
MONEY = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "pyramid_money.js").read_text("utf-8")
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
WHOLE = ["Stor", "Middels", "Liten", "Uten tall"]


def _placed(budget) -> dict:
    """What the page's own code makes of four ministries with one law each."""
    nodes = [{"id": f"law:{i}", "t": "law", "name": "Lov", "m": [i]} for i in range(len(WHOLE))]
    inside = JS[:JS.index("  // ---- the picture")] + "return { read, get sides() { return sides; }, get folds() { return folds; }, get nodes() { return nodes; } }; })();"
    code = f"{GROUPS}{MONEY}{PERSPECTIVES}{inside}\npyramidView.read({json.dumps({'data': {'ministries': WHOLE, 'nodes': nodes, 'links': [], 'budget': budget}})});" \
           "console.log(JSON.stringify({ sides: pyramidView.sides, folds: pyramidView.folds.map(f => ({ from: f.from, to: f.to })), nodes: pyramidView.nodes }));"
    return json.loads(subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_a_side_takes_its_share_and_the_narrowest_can_still_be_seen():
    found = _placed({"year": 2027, "amounts": [890, 100, 10, None]})
    big, middle, small, none = found["sides"]
    assert small["part"] == none["part"] == pytest.approx(6 / 360) and small["widened"] and not big["widened"]
    assert big["part"] / middle["part"] == pytest.approx(8.9)   # the others keep their size against each other
    assert sum(s["part"] for s in found["sides"]) == pytest.approx(1) and small["share"] == pytest.approx(0.01) and none["share"] is None
    # a wide side is folded, so that it covers as much as its share: no fold is wider than a ninth of half the way round
    assert big["many"] > 10 and all(f["to"] - f["from"] <= math.pi / 9 + 1e-6 for f in found["folds"]) and found["folds"][-1]["to"] == pytest.approx(2 * math.pi)
    assert all("fold" in n for n in found["nodes"])


@needs_node
def test_without_a_budget_the_width_follows_what_stands_on_the_side():
    parts = [s["part"] for s in _placed(None)["sides"]]
    assert parts == pytest.approx([0.25] * 4)


def test_the_page_says_what_the_width_means_and_what_is_left_out():
    assert "Bredden på hver side viser hvor stor del av utgiftene i statsbudsjettet" in JS and "Lån og overføringen til oljefondet er ikke med." in JS and "folketrygden er med" in JS
    assert "er tegnet bredere enn andelen sin" in JS and "Vi fikk ikke hentet statsbudsjettet." in JS and "Utgiftene står hos Finansdepartementet i statsregnskapet." in JS
    assert "Bredden sier bare hvor mye penger departementet har på budsjettet. Den sier ikke hvor viktig departementet er, eller hvor mye regelverk det har." in JS
    assert "er ikke et departement, og er også tegnet like smalt." in JS and "(b[0].s.i === side) - (a[0].s.i === side)" in JS   # the chosen side keeps its name on a small screen
    assert re.search(r'"#departementer/" \+ enc\(s\.whole\) \+ "/budsjett"', JS)


def test_the_amounts_are_the_totals_of_the_ministries_own_pages():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    assert pyramid._budget(db, WHOLE) is None
    db.execute("CREATE TABLE ministry_budget (year, chapter, chapter_title, post_group, ministry, ministry_from, amount, source, source_url)")
    for year, chapter, group, name, amount in ((2027, "0001", "operations", "Stor", 70), (2027, "0002", ministry.APART, "Stor", 900), (2027, ministry.OIL_FUND, "transfers_within_state", "Stor", 900),
                                               (2026, "0001", "operations", "Stor", 5), (2027, "0003", "investment", "Liten", 30)):
        db.execute("INSERT INTO ministry_budget VALUES (?, ?, 'Kapittel', ?, ?, 'dfo', ?, 'dfo', 'https://statsregnskapet.dfo.no/')", (year, chapter, group, name, amount))
    assert pyramid._budget(db, WHOLE) == {"year": 2027, "year_before": 2026, "amounts": [70, None, 30, None], "amounts_before": [5, None, 0, None], "income": [], "receivers": [], "receivers_by": None, "balance": []}
    assert "ministry_budget" in pyramid.tables(db)
