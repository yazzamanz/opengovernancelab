"""Water, sewage and work from SSB: the real answers of 24 December 2026, cut to a few kommuner."""

from __future__ import annotations

import copy
import json
import re
from datetime import date
from pathlib import Path

import pytest

from kommune_outlook import common, conditions

ANSWERS = json.loads((Path(__file__).parent / "fixtures/kommune_outlook/conditions.json").read_text("utf-8"))


@pytest.fixture(autouse=True)
def few(monkeypatch):
    monkeypatch.setattr(conditions, "FEWEST", 5)


def read(answers=ANSWERS):
    def get(address: str):
        if "/klass/" in address:
            return answers["changes" if "/changes?" in address else "codes"]
        return answers[re.search(r"/tables/(\d+)/", address)[1]]
    return conditions.read(get, date(2026, 12, 24))


@pytest.fixture(scope="module")
def found():
    before, conditions.FEWEST = conditions.FEWEST, 5
    yield read()
    conditions.FEWEST = before


def rows(found, measure, kommune):
    return {r.period: r for r in found.rows if (r.measure, r.region_code) == (f"ssb-{measure}", kommune)}


def values(found, measure, kommune):
    return [r.value for r in rows(found, measure, kommune).values()]


def test_the_figures_are_ssbs(found):
    assert values(found, "water-leakage", "0301") == [39, 33, 32, 31, 30]
    assert values(found, "water-fee", "5610")[-1] == 7267 and list(rows(found, "water-fee", "5610"))[-1] == "2026"
    assert values(found, "sick-leave", "1580")[-1] == 5.6
    assert values(found, "teachers-60-and-over", "4032")[-1] == 16.2


def test_a_new_number_keeps_its_history_and_no_zero_from_an_unused_number(found):
    assert values(found, "commuting-out", "4032") == [194, 195, 199, 196, 206]
    assert values(found, "sick-leave", "4032") == [5.5, 4.2, 4.7, 4, 4.6]
    assert "=3823&" in rows(found, "commuting-out", "4032")["2023"].url
    assert None not in values(found, "commuting-out", "3207")  # got a piece of land in 2026, and is the same kommune


@pytest.mark.parametrize("kommune", ["1508", "1580"])
def test_a_split_kommune_has_a_mark_and_no_figure_before_the_split(found, kommune):
    got = rows(found, "commuting-out", kommune)
    assert [r.mark for r in got.values()] == [conditions.SPLIT] * 3 + [None] * 2


def test_a_missing_figure_says_why_and_is_not_zero(found):
    assert rows(found, "teachers-60-and-over", "4032")["2023"].mark == "Vises ikke av hensyn til personvernet (SSB)"
    row = rows(found, "sewage-demands-not-met", "1580")["2025"]
    assert row.value is None and "34,2 prosent av innbyggerne er knyttet til anlegg som oppfyller kravene" in row.mark


def test_the_same_quarter_of_each_year(found):
    assert list(rows(found, "sick-leave", "0301")) == ["2022K3", "2023K3", "2024K3", "2025K3", "2026K3"]


def test_the_country_is_ssbs_own_figure_or_left_out(found):
    assert found.notes["country"]["ssb-water-leakage"]["2025"] == 29.7 and found.notes["country"]["ssb-sick-leave"]["2026K3"] == 4.9
    assert "ssb-commuting-out" not in found.notes["country"]
    assert found.notes["commuting"]["4032"]["2025"] == {"employed_residents": 654, "commuters_in": 79, "jobs_in_kommune": 527}


def test_the_address_opens_on_the_one_figure(found):
    assert rows(found, "care-staff-with-health-education", "4032")["2025"].url == (
        "https://data.ssb.no/api/pxwebapi/v2/tables/12209/data?lang=no&outputFormat=html&outputFormatParams=IncludeTitle"
        "&valueCodes%5BKOKkommuneregion0000%5D=4032&valueCodes%5BContentsCode%5D=KOSandelmhelseut0000&valueCodes%5BTid%5D=2025")


def test_it_passes_the_common_checks_but_for_the_cut(found):
    assert all("and no word of why" in f for f in common.failures(found))
    assert 6 <= len(found.measures) <= 10


def test_a_newest_year_without_figures_is_not_used():
    answers = copy.deepcopy(ANSWERS)
    table = answers["12209"]
    years = table["size"][-1]
    for i in range(years - 1, len(table["value"]), years):
        table["value"][i], table["status"][str(i)] = None, ".."
    assert list(rows(read(answers), "care-staff-with-health-education", "0301"))[-1] == "2024"


def _renamed(a):
    a["11791"]["dimension"]["ContentsCode"]["category"]["label"]["KOSVREGLekkVann0000"] = "Mengde vann"


def _short(a):
    a["12842"]["value"].pop()


def _other_table(a):
    a["11616"] = a["12209"]


def _unknown_mark(a):
    a["12282"]["status"] = {k: "?" for k in a["12282"]["status"]}


def _few_kommuner(a):
    a["codes"]["codes"] = a["codes"]["codes"][:2]


@pytest.mark.parametrize("spoil", [_renamed, _short, _other_table, _unknown_mark, _few_kommuner])
def test_an_answer_in_another_shape_is_refused(spoil):
    answers = copy.deepcopy(ANSWERS)
    spoil(answers)
    with pytest.raises(common.SourceError):
        read(answers)
