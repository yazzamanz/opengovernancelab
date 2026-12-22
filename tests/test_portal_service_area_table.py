"""The kommuner of a service area stand in the shared table (issue #303), a row per kommune and a column per figure, so
that a reader can put kommuner beside each other. A figure SSB does not give is a dash and never 0, and nothing is ranked."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

SERVICES = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "services.js").read_text("utf-8")
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
LINE = {"id": "line:a", "label": "Prøvelinje", "year": 2025, "group_id": "group:age:1-5", "users_label": "Barn i prøve"}
# Made-up rows of the shape the route gives; the names are no kommuner.
ROWS = [
    {"region_code": "9002", "region_name": "Prøvevik", "net": 2000, "net_share_of_kommune_net_pct": 10.5, "users": 20, "net_kroner_per_user": 100000, "residents": 25, "net_kroner_per_resident": 80000},
    {"region_code": "9001", "region_name": "Annenby", "net": 1500000, "net_share_of_kommune_net_pct": 12, "users": None, "net_kroner_per_user": None, "residents": 0, "net_kroner_per_resident": None},
]


def table(line=LINE, rows=ROWS):
    return render("kommuneTable", {"__args": ["service_area:x", line, rows]})


def cells(node):
    return [[text(c).replace("\xa0", " ") for c in row["children"]] for row in find(find(node, "tbody")[0], "tr")]


def test_a_row_per_kommune_by_name_with_a_column_per_figure_and_a_link_to_the_kommunes_sheet():
    node = table()
    assert [text(h) for h in find(find(node, "thead")[0], "th")] == ["Kommune", "Netto", "Andel av kommunens netto (%)", "Brukere", "Kr per bruker", "Innbyggere i gruppen", "Kr per innbygger i gruppen"]
    assert cells(node) == [["Annenby", "1,5 mrd. kr", "12", "–", "–", "0", "–"],
                           ["Prøvevik", "2 mill. kr", "10,5", "20", "100 000", "25", "80 000"]]
    assert [a["attrs"]["href"] for a in find(find(node, "tbody")[0], "a")] == ["#service-area-kommune/service_area%3Ax/9001", "#service-area-kommune/service_area%3Ax/9002"]


def test_a_figure_ssb_does_not_give_is_a_dash_and_the_page_says_what_the_dash_means():
    said = text(table())
    assert "En strek (–) betyr at SSB ikke oppgir tallet for kommunen. Det er ikke det samme som null." in said
    assert cells(table())[0][3] == "–" and cells(table())[0][5] == "0"   # no figure is a dash; a counted 0 stays 0


def test_the_table_opens_by_name_and_says_that_it_ranks_nothing():
    node = table()
    assert "Rekkefølgen er din egen; tabellen vurderer ingenting." in text(find(node, "caption")[0])
    assert [h["attrs"].get("aria-sort") for h in find(find(node, "thead")[0], "th")][:2] == ["ascending", "none"]
    for word in ("best", "dårligst", "billigst", "dyrest", "rangering", "innsparing", "spare"):
        assert word not in text(node).lower(), word


def test_a_line_without_users_or_an_age_group_has_no_such_columns():
    rows = [{"region_code": "9001", "region_name": "Annenby", "net": 10, "net_share_of_kommune_net_pct": None, "users": None, "net_kroner_per_user": None, "residents": None, "net_kroner_per_resident": None}]
    node = table({**LINE, "users_label": None, "group_id": None}, rows)
    assert [text(h) for h in find(find(node, "thead")[0], "th")] == ["Kommune", "Netto"]


def test_the_page_uses_the_table_and_the_long_list_is_gone():
    view = SERVICES[SERVICES.index("async function serviceAreaView("):SERVICES.index("// ---- one kommune:")]
    assert "table.append(...kommuneListHead(id, a, chosen), kommuneTable(id, chosen, rows));" in view
    assert "kommune-filter" not in SERVICES and 'el("ol", { class: "list" })' not in view
