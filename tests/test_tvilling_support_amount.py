"""What the page says office work and IT cost, on #tjenester: never "0 milliarder", and nothing when there is no amount (issue #1260)."""

from __future__ import annotations

import json
import shutil

import pytest

from test_tvilling_amounts import SRC, _numbers, _run

TEXT = (SRC / "flater.js").read_text("utf-8")


def _suggestion(years: list[list[float]]) -> list[str]:
    """The suggestion as the page makes it, from occupations of the group with these ``[milliards, person-years]`` in 2025: its name, fact and link, or nothing."""
    if not shutil.which("node"):
        pytest.skip("no node")
    helper = TEXT[TEXT.index("    mrdWords = (v) =>"):TEXT.index("    support = ocRows")].strip().rstrip(",")
    begins = TEXT.index("        // Left out when the build has no amount for it.")
    block = TEXT[begins:TEXT.index("      ].filter(Boolean),", begins)]
    rows = [{"group": "stotte", "years": {"2025": y}} for y in years]
    return _run(
        _numbers()
        + f"const ocRows = {json.dumps(rows)}, support = ocRows, bn = (L) => L.reduce((n, r) => n + (r.years['2025'] || [0])[0], 0), admAll = bn(ocRows);\n"
        + f"const {helper};\n"
        + f"console.log(JSON.stringify([\n{block}].filter(Boolean).flatMap((a) => [a.name(), a.fact(), a.src[1]])));"
    )


@pytest.mark.parametrize(
    ("amount", "said"),
    [(0.0004, "0,4 millioner"), (0.12, "120 millioner"), (0.4999, "500 millioner"), (0.5, "0,5 milliarder"), (3.24, "3,2 milliarder"), (45.6, "46 milliarder")],
)
def test_an_amount_is_said_in_millions_under_half_a_milliard(amount: float, said: str):
    name, fact, link = _suggestion([[amount, 80]])
    assert name == "Kontor, økonomi, personal og IT koster " + said
    assert "All administrasjon koster " + said + "." in fact
    assert link == "https://www.ssb.no/statbank/table/11418"


@pytest.mark.parametrize("years", [[], [[0, 0]]])
def test_the_suggestion_is_left_out_without_an_amount(years: list[list[float]]):
    assert _suggestion(years) == []
