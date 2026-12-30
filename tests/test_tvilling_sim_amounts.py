"""SIM Norge in the new surfaces never writes a small amount of kroner as 0, and leaves out a line with no amount (issue #1351, part 3).

Under half a milliard an amount is said in millions, as #1337 and #1354 do. The words are taken from strommer.js itself and run in Node.
"""

from __future__ import annotations

import pytest

from test_tvilling_amounts import SRC, _numbers, _run

TEXT = (SRC / "strommer.js").read_text("utf-8")
MONEY = ("own", "auto", "protect")   # the measures in milliards of kroner a year


def _words(calls: str, plan: list[dict[str, float]] | None = None) -> object:
    """Runs ``calls`` after the page's own LEV2, AS1, mrdYear, levWord and planWord, with a chosen plan of these terms."""
    lev = TEXT[TEXT.index("const LEV2 = {"):TEXT.index("  LGR = [")].rstrip().rstrip(",") + ";\n"
    words = TEXT[TEXT.index("const AS1 = {"):TEXT.index("function simSurface()")]
    stub = f"const simModel = {{ TERMS: [2026, 2030, 2034] }}, simRun = () => ({{ plan: {plan or [{}]} }});\n"
    return _run(_numbers() + lev + stub + words + f"console.log(JSON.stringify({calls}));")


@pytest.mark.parametrize(("amount", "said"), [(0.0004, "0,4 mill. kr i året"), (0.04, "40 mill. kr i året"), (0.1, "100 mill. kr i året"), (0.5, "0,5 mrd. kr i året"), (12.25, "12,3 mrd. kr i året")])
def test_a_measure_in_kroner_is_said_in_millions_under_half_a_milliard(amount: float, said: str):
    assert _words(f"[{', '.join(f'levWord({k!r}, {amount})' for k in MONEY)}]") == [said] * 3


def test_nothing_chosen_is_nothing_and_no_amount_has_no_words():
    assert _words("[levWord('own', 0), levWord('auto', undefined), levWord('protect', NaN)]") == ["ingenting", "", ""]


def test_the_other_measures_keep_their_own_words():
    assert _words("[levWord('oil', 1), levWord('power', 0.04), levWord('tax', 0)]") == ["Som ventet", "0,04 TWh i året", "0 % av økonomien"]


def test_a_plan_that_changes_later_says_both_amounts_in_kroner():
    plan = [{"own": 0.1}, {"own": 0.1}, {"own": 2}]
    assert _words("planWord('own')", plan) == "100 mill. kr i året, 2 mrd. kr i året fra 2034"


def test_a_line_with_no_amount_is_left_out_of_the_facts():
    facts = TEXT[TEXT.index('        ["I dag", levWord(r.k, SM.today[r.k])],'):]
    assert facts[:facts.index("    lists: () => [],")].rstrip().endswith('].filter(([, v]) => v !== ""),')
    assert TEXT.count(' mrd. kr i året"]') == 3 and "nf(v, LEV2[k][1]) + LEV2[k][2]" in TEXT
