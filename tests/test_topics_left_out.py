"""The table of spending on a kommune's page for elected members says what it leaves out (issue #1011). The sentence is made from a named list in the
page's code, and every KOSTRA function outside the topics has to be on that list."""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

ROOT = Path(__file__).resolve().parents[1]
TOPICS = list(csv.DictReader((ROOT / "core/ontology/ogl_ontology/groups/data/topics.csv").open(encoding="utf-8")))
IN_TOPIC = {f for row in TOPICS for f in row["functions"].split()}
GUIDE = {f["function"] for f in json.loads((ROOT / "core/publish/sources/kostra_guide.json").read_text("utf-8"))["functions"]}
# SSB's table 12367 also has these, which the guide to the accounts for 2025 does not describe (read from the published build of 31 December 2026).
ONLY_AT_SSB = {"170", "190", "254", "255", "273", "304", "305"}
LIST = "(() => el('p', {}, JSON.stringify(topicPages.parts.LEFT_OUT)))"


def left_out() -> list:
    return json.loads(text(render(LIST, {})))


def test_every_kostra_function_outside_the_topics_is_on_the_named_list():
    listed = [code for _, codes in left_out() for code in codes]
    assert len(listed) == len(set(listed)), "a function stands under two names"
    assert (GUIDE | ONLY_AT_SSB) - IN_TOPIC == set(listed)   # none is missing, and none on the list is a topic's own, which the table has
    assert {"100", "110", "120", "213", "390"} <= set(listed)   # the ones the issue names: politics, administration, adult education and church


def topics() -> list[dict]:
    return [{"id": row["id"], "functions": row["functions"].split()} for row in TOPICS]


def function(code: str, net: int | None, year: str = "2025") -> dict:
    return {"code": code, "label": "x", "kind": "function", "net_operating_expenditure": net, "year": year}


def note(functions: list[dict] | None) -> str:
    code = "(a => topicPages.parts.leftOutNote(a.topics, a.functions && { data: { functions: a.functions, totals: { year: '2025' } } }))"
    return text(render(code, {"topics": topics(), "functions": functions}))


def test_the_sentence_names_what_is_left_out_with_ssbs_amount_for_administration():
    """folkevalgt-4: the page said only that water, sewage and waste are left out."""
    said = note([function("120", 24595422), function("100", 2686239), function("213", 2533481), function("390", 3314448), function("171", 13510783), function("202", 78767147), function("254", None)])
    assert said.startswith("Tabellen har ikke med alt kommunen bruker penger på. Vann, avløp og avfall er ikke med, fordi innbyggerne betaler for det med gebyrer. Disse er heller ikke med: "
                           "administrasjon; politisk styring, kontroll og revisjon; voksenopplæring; kirke, tros- og livssynssamfunn og gravplasser; pensjonsposter som flyttes mellom år. ")
    assert "Vi har ikke tallet for administrasjon i hver kommune. Alle kommunene til sammen brukte 24,6 milliarder kroner netto på administrasjon i 2025 (SSB, KOSTRA-funksjon 120)." in said.replace("\u00a0", " ")
    assert "kulturminner" not in said   # not in SSB's list here, so it is not named


def test_a_function_nobody_has_named_is_counted_and_not_passed_over():
    said = note([function("120", 1000000), function("999", 5), function("998", None)])
    assert "Disse er heller ikke med: administrasjon; og 1 annen post i regnskapet. " in said


def test_without_ssbs_list_every_name_is_said_and_no_amount():
    said = note(None)
    names = [name for name, _ in left_out() if name]
    assert "Disse er heller ikke med: " + "; ".join(names) + ". Vi har ikke beløpene for disse." in said and "milliarder" not in said and len(names) == 11


def test_the_page_asks_for_ssbs_list_and_puts_the_sentence_under_the_table():
    page = (ROOT / "site/portal/src/topics.js").read_text("utf-8")
    assert 'await api("/kostra-functions").catch(notThere)' in page and "leftOutNote(whole.topics, functions, ownAdmin(admin, code, name))) : null" in page
    link = [a["attrs"]["href"] for a in find(render("(a => topicPages.parts.leftOutNote([], { data: { functions: a.f } }))", {"f": [function("120", 5)]}), "a")]
    assert link == ["#kostra-functions/120"]
