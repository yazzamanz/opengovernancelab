"""Two things a kommuneleder needs on the kommune's pages (issue #409): the sheet for one service says that the cost is
not the level the law requires, and a changed section says which decision of Stortinget the change came from."""

from __future__ import annotations

import re
from pathlib import Path

from test_portal_titles import found  # noqa: F401  (the small build opened in Chrome)
from test_care_projection import built  # noqa: F401

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
SHEET = "service-area-kommune/service_area:proving/0301"


def test_the_sheet_for_one_service_says_the_cost_is_not_what_the_law_requires(found):  # noqa: F811
    said = found[SHEET]["caveat"]
    assert found[SHEET]["h1"] != ["Det gikk ikke"] and said, "the sheet of the small build could not be opened, or has no such words"
    assert said.startswith("Tallene sier ikke hva loven krever.")
    assert "ikke hva som er det laveste nivået loven tillater" in said and "står ikke i dataene" in said


def test_the_words_name_no_level_and_no_saving(found):  # noqa: F811
    said = found[SHEET]["caveat"]
    assert not re.search(r"\d", said), "a figure in the caveat would read as a level"
    for claim in ("innsparing", "kan kuttes", "kan spares", "lovpålagt minimum er", "minstenivået er"):
        assert claim not in said, claim


def test_no_other_view_carries_the_caveat(found):  # noqa: F811
    assert [view for view, row in found.items() if row.get("caveat") and view != SHEET] == []


def test_a_changed_section_on_the_kommunes_page_asks_its_own_history_for_stortingets_decision():
    """The row names the act; the section's history says where that act came from. Nothing is shown for a row whose
    history has no decision, and only the rows in the chosen window are asked for."""
    lab = (SRC / "lab.js").read_text("utf-8")
    assert 'api("/sections/" + enc(r.section_id) + "/changes")' in lab
    assert "rows.find(h => h.act_id === r.act_id && h.origin)" in lab, "the decision must be the one behind this row's act, not the newest in the history"
    assert 'place.append("Endringen kom fra: ", originLine(origin))' in lab and "showDecisions(inside);" in lab
    assert "rows.slice(0, 30)" in lab, "the number of extra requests is bounded"
