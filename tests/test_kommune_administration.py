"""Each kommune's own net amount on administration (KOSTRA function 120) is in the spending the page reads, beside the functions a service names
(issue #1507). It is kept apart from those, so that whoever adds up the functions in the file gets the same sums as before."""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish import consequence
from ogl_publish.tvilling.kommuner import ADMINISTRATION, USES, Kommuner
from test_rundskriv_comments_portal import find, render, text

ROOT = Path(__file__).resolve().parents[1]
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

# Three kommuner. A service names 201 and 202; nobody names 120 or 100. The third kommune has no figure on 120.
SPENT = [("0301", "201", 500), ("1820", "201", 30), ("5001", "201", 70), ("0301", "202", 900), ("1820", "202", 40),
         ("0301", "120", 2500000), ("1820", "120", 45300), ("0301", "100", 9)]


def database(spent: list[tuple[str, str, int]] = SPENT, year_of: dict[str, str] | None = None) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute('CREATE TABLE "kommune_function_spending" (region_code, function, year, net)')
    db.execute('CREATE TABLE "kommune_population" (region_code, region_name, residents, series, group_id, year)')
    db.execute('CREATE TABLE "service_type" (kostra_functions)')
    db.executemany('INSERT INTO "kommune_function_spending" VALUES (?, ?, ?, ?)', [(code, f, (year_of or {}).get(f, "2025"), net) for code, f, net in spent])
    db.executemany('INSERT INTO "kommune_population" VALUES (?, ?, ?, \'registered\', ?, \'2026\')',
                   [("0301", "Oslo", 700000, consequence.WHOLE), ("1820", "Alstahaug", 7000, consequence.WHOLE), ("5001", "Trondheim", 200000, consequence.WHOLE)])
    db.executemany('INSERT INTO "service_type" VALUES (?)', [(json.dumps(["201", "202"]),), (json.dumps(["202"]),)])
    return db


def test_administration_stands_beside_the_functions_a_service_names():
    spending = consequence.spending_of(database())
    assert spending["beside"] == {"120": [2500000, 45300, None]}   # the kommune SSB has no figure for is null, never 0
    assert "100" not in consequence.held(spending)   # only what a page tells is added


def test_the_functions_a_service_names_are_as_before():
    without = consequence.spending_of(database([row for row in SPENT if row[1] != "120"]))
    with_it = consequence.spending_of(database())
    assert without["beside"] == {}
    assert {k: v for k, v in with_it.items() if k != "beside"} == {k: v for k, v in without.items() if k != "beside"}
    assert with_it["functions"] == {"201": [500, 30, 70], "202": [900, 40, None]}
    for functions in (["201"], ["201", "202"]):
        assert consequence.kommuner_of(with_it, functions) == consequence.kommuner_of(without, functions)


def test_figures_of_another_year_are_not_put_beside():
    assert consequence.spending_of(database(year_of={"120": "2024"}))["beside"] == {}


def test_the_amount_of_one_kommune_is_asked_for_by_the_function():
    rows = consequence.kommuner_of(consequence.spending_of(database()), ["120"])
    assert [(r["region_code"], r["net"], r["without"]) for r in rows] == [("0301", 2500000, 0), ("1820", 45300, 0), ("5001", None, 1)]


class _Source:
    """The files the twin's kommuner read, held in memory."""

    def __init__(self, spending: dict[str, Any]) -> None:
        self.files = {"kommune_spending.json": spending}
        self.kommune_codes = [row[0] for row in spending["kommuner"]]

    def read(self, name: str) -> Any:
        return self.files.get(name, {})


def test_the_twin_adds_up_the_same_functions_as_before():
    """``tvilling/kommuner.py`` lists and adds up every function in ``functions``: administration beside them changes none of its sums."""
    with_it = consequence.spending_of(database())
    before, after = Kommuner(_Source({k: v for k, v in with_it.items() if k != "beside"})), Kommuner(_Source(with_it))
    assert list(after.spending) == list(before.spending) == ["201", "202"] and ADMINISTRATION not in after.spending
    rest = tuple(f for f in after.spending if f != ADMINISTRATION and not any(f in functions for _, functions in USES))
    for code in after.codes:
        for functions in (("201",), ("201", "202"), rest, tuple(after.spending)):
            assert after.per_resident(code, functions) == before.per_resident(code, functions)


@needs_node
def test_the_reader_answers_as_the_route_does():
    reader = (ROOT / "site/portal/reader.js").read_text("utf-8")
    branch = re.search(r'  if \(parts\[0\] === "kommune-spending"\) \{.+?\n  \}\n', reader, re.S).group(0)
    spending = consequence.spending_of(database())
    program = f"""const all = {json.dumps(spending)}, file = async () => all, missing = () => e => {{ throw e; }}, envelope = async (data, kind, page) => ({{ data, page }});
      const answer = async (parts, params) => {{\n{branch}\n}};
      (async () => {{ const out = [];
        for (const functions of ["120", "201,202", "201,120"]) out.push(await answer(["kommune-spending"], {{ functions }}));
        out.push(await answer(["kommune-spending"], {{ functions: "100" }}).catch(e => e.message));
        console.log(JSON.stringify(out)); }})();"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    *answers, unknown = json.loads(done.stdout)
    for functions, answer in zip((["120"], ["201", "202"], ["201", "120"]), answers):
        assert answer["data"] == consequence.kommuner_of(spending, functions)
        assert answer["page"] == {"functions": functions, "year": "2025", "residents_year": "2026", "unit": "1000 kr"}
    assert unknown == "Vi har ikke tall for funksjonen 100"


def function(code: str, net: int | None) -> dict:
    return {"code": code, "label": "x", "kind": "function", "net_operating_expenditure": net, "year": "2025"}


def note(code: str, spending: dict | None):
    """The sentence under the table for one kommune, from the answer of ``/kommune-spending?functions=120`` (or none)."""
    body = spending and {"data": consequence.kommuner_of(spending, ["120"]), "page": {"year": spending["year"]}}
    draw = "(a => topicPages.parts.leftOutNote([], { data: { functions: a.functions, totals: { year: '2025' } } }, topicPages.parts.ownAdmin(a.body, a.code)))"
    return render(draw, {"functions": [function("120", 24595422)], "body": body, "code": code})


@needs_node
def test_the_note_names_the_kommunes_own_amount_with_its_year_and_ssbs_table():
    drawn = note("1820", consequence.spending_of(database()))
    said = text(drawn).replace("\u00a0", " ")
    assert "Alstahaug brukte 45,3 millioner kroner netto på administrasjon i 2025 (KOSTRA-funksjon 120, SSB, tabell 12367). Se hva administrasjon består av" in said
    assert "Vi har ikke tallet for administrasjon i hver kommune" not in said and "Alle kommunene til sammen" not in said
    assert [a["attrs"]["href"] for a in find(drawn, "a")] == ["https://www.ssb.no/statbank/table/12367", "#kostra-functions/120"]
    assert "Oslo brukte 2,5 milliarder kroner netto på administrasjon i 2025" in text(note("0301", consequence.spending_of(database()))).replace("\u00a0", " ")


@needs_node
def test_a_kommune_ssb_has_no_figure_for_is_told_that_the_figure_is_missing_and_never_0():
    said = text(note("5001", consequence.spending_of(database()))).replace("\u00a0", " ")
    assert "SSB har ikke noe tall for administrasjon i Trondheim for 2025 (KOSTRA-funksjon 120, SSB, tabell 12367). Tallet mangler. Det betyr ikke at kommunen brukte 0 kroner." in said
    assert "Trondheim brukte" not in said and "Alle kommunene til sammen brukte 24,6 milliarder kroner netto på administrasjon i 2025" in said


@needs_node
def test_a_build_without_the_amounts_says_what_it_said_before():
    said = text(note("0301", None)).replace("\u00a0", " ")
    assert "Vi har ikke tallet for administrasjon i hver kommune. Alle kommunene til sammen brukte 24,6 milliarder kroner netto på administrasjon i 2025 (SSB, KOSTRA-funksjon 120)." in said


def test_the_page_asks_for_the_amount_and_names_its_source_at_the_foot():
    page = (ROOT / "site/portal/src/topics.js").read_text("utf-8")
    assert 'await api("/kommune-spending", { functions: "120" }).catch(notThere)' in page
    assert "leftOutNote(whole.topics, functions, ownAdmin(admin, code, name))) : null" in page and "spent.length ? admin : null" in page
