"""Public health per kommune: the latest figures come through beside the country's, and a hidden figure is a mark and never a zero."""

from __future__ import annotations

import itertools
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import NODE, needs_node

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core/connectors/kommune_outlook"))

from kommune_outlook import common, folkehelse  # noqa: E402

YEARS = [str(y) for y in range(2018, 2026)]


def answer(cell):
    """Stands in for the bank's API: ``cell(table, place, year)`` is one figure or one of the bank's signs."""
    def get(address: str, body=None):
        table = int(address.split("/")[-2])
        choices = next(a for a in folkehelse.ASKED if a.table == table).choices
        if address.endswith("/dimension"):
            places = [{"value": "0", "children": [{"value": "46", "children": [{"value": "4601", "children": [{"value": "460108", "children": None}]}, {"value": "4602", "children": []}]}]}]
            return {"dimensions": [{"code": "GEO", "categories": places}, {"code": "AAR", "categories": []}, *({"code": c, "categories": []} for c in choices)]}
        asked = {d["code"]: d["values"] for d in body["dimensions"]}
        assert asked["GEO"] == ["0", "4601", "4602"] and all(asked[c] == [v] for c, v in choices.items())
        cats = {"GEO": asked["GEO"], "AAR": [f"{y}_{y}" for y in YEARS], **{c: [v] for c, v in choices.items()}}
        return {"id": list(cats), "dimension": {c: {"category": {"index": v, "label": {x: x[:4] for x in v}}} for c, v in cats.items()},
                "value": [cell(table, key[0], key[1][:4]) for key in itertools.product(*cats.values())]}
    return get


def test_the_latest_five_figures_and_the_countrys_own():
    found = folkehelse.read(get=answer(lambda table, place, year: 10.04 if place == "0" else ":" if year == "2025" else int(year) - 2000))
    first = [r for r in found.rows if r.measure == "fh-neet" and r.region_code == "4601"]
    assert [(r.period, r.value) for r in first] == [*((str(y), y - 2000) for y in range(2020, 2025)), ("2025", None)], "a newest year that is hidden is said after the five"
    assert next(m for m in found.measures if m.id == "fh-neet").country[-1] == ("2025", 10.0)
    assert [f for f in common.failures(found) if "no word of why" not in f] == []


def test_a_kommune_without_figures_has_one_mark():
    found = folkehelse.read(get=answer(lambda table, place, year: 10.0 if place == "0" else ":" if place == "4601" else 0))
    assert [(r.period, r.value, r.mark) for r in found.rows if r.measure == "fh-bullying" and r.region_code == "4601"] == [("2025", None, folkehelse.MARKS[":"])]
    assert {r.value for r in found.rows if r.region_code == "4602"} == {0}, "a zero the bank gives is a zero"


def test_a_sign_the_bank_does_not_explain_stops_the_run():
    with pytest.raises(common.SourceError, match="sign"):
        folkehelse.read(get=answer(lambda table, place, year: 1.0 if place == "0" else "?"))


STAND_IN = """
const el = (tag, attrs, ...children) => ({ children }), outside = (to, words) => words, link = outside, enc = x => x, number = String, docName = (t, s) => s || t, sectionHead = n => "§ " + n, notReviewed = () => "[Ikke validert]";
const flat = n => n === null || n === undefined ? "" : Array.isArray(n) ? n.map(flat).join("") : typeof n === "object" ? flat(n.children) + "\\n" : String(n);
"""


def shown(*measures: dict) -> str:
    parts = "".join((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("prepared.js", "health.js"))
    code = STAND_IN + parts + f"\nconsole.log(flat(healthOf({json.dumps(measures)}, 'Bergen')));"
    return subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True, timeout=30).stdout


def measured(name: str, value: float | None, attention: str = "higher", period: str = "2025", country: float = 10) -> dict:
    ties = [{"kind": "law", "quote": f"Setning {n}.", "section_id": n, "section_number": n, "document_title": "Folkehelseloven", "document_short_title": None, "answers": []} for n in ("5", "6")]
    return {"id": name, "topic": "health", "label": name, "asked": "Spurt", "note": "Merk", "unit": "prosent", "page": "https://example.no", "attention": attention, "ties": ties,
            "country": [[period, country], ["2025", country]] if period != "2025" else [["2025", country]],
            "figures": [{"period": period, "value": value, "mark": None if value is not None else "Skjult"}]}


@needs_node
def test_the_page_says_first_what_is_a_fifth_away_and_on_which_side():
    text = shown(measured("fh-neet", 12), measured("fh-flu-vaccine", 7, "lower"), measured("fh-bullying", 11.9), measured("fh-loneliness", 8), measured("fh-living-alone-75", None))
    assert "2 tall bør dere se nærmere på." in text
    assert text.index("fh-flu-vaccine") < text.index("fh-neet"), "the one furthest from the country first"
    assert re.search(r"på den andre siden: \s*fh-loneliness \(lavere\)\.", text)
    assert "Skjult" in text and "Setning 5." in text and "Setning 6." in text and "[Ikke validert]" in text
    assert re.search(r"12 prosent\s+\(2025\), høyere enn landet \(10 prosent\)", text) and re.search(r"7 prosent\s+\(2025\), lavere enn landet", text)
    assert "er vår vurdering, ikke Helsedirektoratets" in text and not re.search("tunge|lette|godt nytt|bør følges opp", text), "no word for better or worse that the source does not use"


@needs_node
def test_a_period_in_school_years_has_a_year_and_a_newer_hidden_figure_is_said():
    old = measured("fh-bullying", 30, period="2017/18-2019/20")   # the last year is 2020
    assert "Det finnes for få tall om Bergen" in shown(old)
    one = measured("fh-neet", 12, period="2024")
    one["figures"].append({"period": "2025", "value": None, "mark": "Skjult"})
    text = shown(one)
    assert re.search(r"12 prosent\s+\(2024\)", text) and "2025: Skjult" in text


@needs_node
def test_an_old_survey_is_not_something_to_act_on_and_few_figures_are_said_so():
    text = shown(measured("fh-loneliness", 30, period="2019"), measured("fh-neet", None))
    assert "Det finnes for få tall om Bergen" in text and "30 prosent" in text


def test_the_plain_page_gives_the_latest_figure_and_says_when_a_newer_one_is_hidden():
    from ogl_publish.plainpages import _health
    one = measured("fh-neet", 12, period="2024")
    one["figures"].append({"period": "2025", "value": None, "mark": "Skjult"})
    text = "".join(_health([one], "Bergen"))
    assert "12 prosent" in text and "2024<br>2025: Skjult" in text
