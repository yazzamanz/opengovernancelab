"""Warnings from NVE and buildings on exposed ground from SSB: the real answers of 24 December 2026, cut to six kommuner."""

from __future__ import annotations

import copy
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from kommune_outlook import common, hazard

from node_script import run_node
from test_kommune_outlook import SHOWN
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
ANSWERS = json.loads((ROOT / "tests/fixtures/kommune_outlook/hazard.json").read_text("utf-8"))
FIVE = "2021-01-01/2025-12-31"


def read(answers=ANSWERS):
    def get(address: str):
        if table := re.search(r"/tables/(\d+)/", address):
            return answers[table[1]]
        if address.endswith("/Region/"):
            return answers["region"]
        kind, year = re.search(r"/(flood|landslide)/v[\d.]+/api/Warning/1/(\d{4})-01-01/\2-12-31$", address).groups()
        return answers[kind + year]
    return hazard.read(get, date(2026, 12, 24))


@pytest.fixture(scope="module")
def found():
    return read()


def row(found, measure, kommune, period="2026"):
    one, = (r for r in found.rows if (r.measure, r.region_code, r.period) == (measure, kommune, period))
    return one


@pytest.mark.parametrize(("kommune", "days"), [("0301", (45, 6, 12, 1)), ("4032", (22, 0, 21, 0)), ("5610", (31, 0, 18, 0)), ("1508", (34, 4, 50, 6)), ("4601", (52, 7, 59, 6))])
def test_days_with_a_warning_are_what_nve_gives_for_the_kommune_alone(found, kommune, days):
    """Counted by hand from NVE's own list for one kommune (Warning/Municipality), which is another question than the one the source asks."""
    ids = ("nve-flood-warning-days", "nve-flood-warning-days-high", "nve-landslide-warning-days", "nve-landslide-warning-days-high")
    assert tuple(row(found, i, kommune, FIVE).value for i in ids) == days


def _first(answers, kommune="4032"):
    return next(w for w in answers["flood2025"] if {"Id": kommune} in w["MunicipalityList"] and w["ActivityLevel"] == "2")


def test_a_day_counts_once_with_the_level_published_last():
    answers = copy.deepcopy(ANSWERS)
    again = {**_first(answers), "Id": "a later version", "ActivityLevel": "3", "PublishTime": "2025-12-31T23:00:00"}
    answers["flood2025"].insert(0, again)
    found = read(answers)
    assert row(read({**answers, "flood2025": answers["flood2025"][1:] + [again]}), "nve-flood-warning-days-high", "4032", FIVE).value == 1, "wherever in the list it stands"
    assert row(found, "nve-flood-warning-days", "4032", FIVE).value == 22 and row(found, "nve-flood-warning-days-high", "4032", FIVE).value == 1
    again["ActivityLevel"] = "1"  # called off
    assert row(read(answers), "nve-flood-warning-days", "4032", FIVE).value == 21
    again["CapStatus"] = "test"
    assert row(read(answers), "nve-flood-warning-days", "4032", FIVE).value == 22


def test_of_two_different_warnings_the_same_day_the_higher_counts():
    answers = copy.deepcopy(ANSWERS)
    answers["flood2025"].append({**_first(answers), "Id": "x", "MasterId": "another", "ActivityLevel": "4"})
    found = read(answers)
    assert row(found, "nve-flood-warning-days", "4032", FIVE).value == 22 and row(found, "nve-flood-warning-days-high", "4032", FIVE).value == 1


def test_the_link_goes_to_the_kommunes_page_on_varsom(found):
    assert row(found, "nve-flood-warning-days", "1508", FIVE).url == "https://www.varsom.no/flom-og-jordskred/varsling/varsel/M%C3%B8re%20og%20Romsdal/%C3%85lesund/"
    assert row(found, "nve-flood-warning-days", "5610", FIVE).url.endswith("/varsel/Finnmark/Karasjok/")


def test_buildings_are_ssbs_figures(found):
    assert [row(found, f"ssb-{m}", "4032").value for m in ("flood-area-buildings", "debris-slide-area-buildings", "avalanche-area-buildings", "storm-surge-2100-buildings")] == [913, 1173, 464, 0]
    assert row(found, "ssb-flood-zone-buildings", "5610").value == 125 and row(found, "ssb-permits-in-hazard-zone", "1508").value == 11
    assert next(m.country for m in found.measures if m.id == "ssb-flood-zone-buildings") == (("2026", 28101),)
    assert {r.period for r in found.rows} == {FIVE, "2026"}, "the newest year alone"
    assert row(found, "ssb-flood-area-buildings", "4032").url == (
        "https://data.ssb.no/api/pxwebapi/v2/tables/14345/data?lang=no&outputFormat=html&outputFormatParams=IncludeTitle"
        "&valueCodes%5BRegion%5D=4032&valueCodes%5BAktsomhetsOmr%5D=01_flom&valueCodes%5BContentsCode%5D=Bygninger&valueCodes%5BTid%5D=2026")


def test_not_mapped_is_a_mark_and_not_a_zero(found):
    fyresdal = row(found, "ssb-flood-zone-buildings", "4032")
    assert fyresdal.value is None and fyresdal.mark.startswith("Kanskje ikke kartlagt: ") and "ikke er kartlagt" in fyresdal.mark
    assert row(found, "ssb-quick-clay-high-buildings", "5610").mark and row(found, "ssb-permits-in-hazard-zone", "4032").mark


def test_a_zero_stands_where_another_zone_or_a_road_shows_that_it_is_mapped():
    answers = copy.deepcopy(ANSWERS)
    table = answers["13902"]
    regions, kinds = (list(table["dimension"][v]["category"]["index"]) for v in ("Region", "Naturfare"))
    table["value"][((regions.index("4032") * len(kinds) + kinds.index("07_kvikkleire_lf")) * 2 + 1) * 3 + 2] = 0.4  # km of road, 2026
    assert row(read(answers), "ssb-quick-clay-high-buildings", "4032").value == 0
    assert row(read(answers), "ssb-flood-zone-buildings", "4032").mark


def test_it_passes_the_common_checks_but_for_the_cut(found):
    assert all("and no word of why" in f for f in common.failures(found))
    assert {m.basis for m in found.measures} == {"warnings", "modelled"} and len(found.measures) == 11


def _new_level(a):
    a["flood2023"][0]["ActivityLevel"] = "5"


def _other_warning(a):
    a["landslide2023"][0]["DangerTypeName"] = "Snøskredfare"


def _empty_year(a):
    a["flood2022"] = []


def _unknown_kommune(a):
    a["flood2024"][0]["MunicipalityList"] = [{"Id": "3823"}]


def _region_lacks_one(a):
    a["region"] = a["region"][1:]


def _renamed(a):
    a["14345"]["dimension"]["AktsomhetsOmr"]["category"]["label"]["01_flom"] = "Flom og overvann"


def _short(a):
    a["13902"]["value"].pop()


def _empty_cell(a):
    a["14348"]["value"][-4] = None  # building permits inside a hazard zone, 2026


@pytest.mark.parametrize("spoil", [_new_level, _other_warning, _empty_year, _unknown_kommune, _region_lacks_one, _renamed, _short, _empty_cell])
def test_an_answer_in_another_shape_is_refused(spoil):
    answers = copy.deepcopy(ANSWERS)
    spoil(answers)
    with pytest.raises(common.SourceError):
        read(answers)


def test_the_law_and_nves_grant_bear_on_every_kommune(found):
    ties = {m.id: [(t.kind, t.section or t.url, t.answers) for t in m.ties] for m in found.measures if m.ties}
    assert ties == {"nve-flood-warning-days": [("law", "20", ())], "ssb-flood-zone-buildings": [("advice", hazard.GRANT, ())] * 2, "ssb-permits-in-hazard-zone": [("law", "28-1", ())]}


@needs_node
def test_the_page_never_takes_a_warning_for_an_event_or_not_mapped_for_safe(found):
    measures = [{**vars(m), "ties": [{**vars(t), "document_title": "Loven", "document_short_title": None, "section_id": "s", "section_number": t.section} for t in m.ties]} for m in found.measures]
    outlook = lambda code: [{**m, "figures": [vars(r) for r in found.rows if (r.region_code, r.measure) == (code, m["id"])]} for m in measures]  # noqa: E731
    parts = "".join((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("prepared.js", "hazard.js"))
    given = json.dumps([outlook("4032"), outlook("5610"), outlook("1508"), []])
    out = run_node(SHOWN + parts + f"\nconsole.log(JSON.stringify({given}.map(o => {{ const n = hazardOf(o, 'Kommunen', '1'); return n && flat(n); }})));", check=True, timeout=30).stdout
    fyresdal, karasjok, alesund, nothing = json.loads(out)
    assert "NVE varslet om flom 22 dager og om jordskred, flomskred og sørpeskred 21 dager i Kommunen i årene 2021–2025." in fyresdal and "Ingen av varslene var på de to høyeste nivåene" in fyresdal
    assert "4 dager med varsel om flom og 6 dager med varsel om skred" in alesund
    first = fyresdal.split("Alle tallene om naturfare")[0]
    assert "Flomfaren er kanskje ikke kartlagt i detalj" in first and "Det betyr ikke at det er trygt" in first and "913 bygninger" in first and "stormflo kan nå" not in first
    assert "125 bygninger i kartlagt flomsone" in karasjok and "ikke kartlagt i detalj" not in karasjok.split("Alle tallene")[0]
    assert "11 tillatelser til å bygge i faresone" in alesund and "Loven sier: «Grunn kan bare bebygges" in alesund
    for text in (fyresdal, karasjok, alesund):
        assert "det sier ikke at noe skjedde" in text and "[Ikke validert]" in text and "NVE<https://www.nve.no/" in text and "undefined" not in text and "null " not in text.replace("har null", "")
    assert nothing is None


def test_a_hazard_stands_under_preparedness_and_a_missing_figure_says_why():
    """Without its own topic a hazard stood under the residents, and "not mapped" was shown as a dash (issue #636)."""
    from types import SimpleNamespace

    from ogl_publish.tvilling.topics import _one

    def measure(name: str, topic: str, period: str, **given: Any) -> dict[str, Any]:
        return {"id": name, "topic": topic, "label": name, "basis": "modelled", "country": [["2026", 28101]], "ties": [], "figures": [{"period": period, "value": None, "text": None, "mark": None, "url": None, **given}]}

    outlook = [measure("nve-flood-warning-days", "hazard", "2021-01-01/2025-12-31", value=0), measure("ssb-flood-zone-buildings", "hazard", "2026", mark="Kanskje ikke kartlagt"),
               measure("climate-temperature", "climate", "2071-2100", value=3.0), measure("dsb-ku-plan", "preparedness", "2026", text="Ja"), measure("fhi-water-steady", "supply", "2025", value=95), measure("nkom-mobile-area", "supply", "2025", value=80)]
    source = SimpleNamespace(rules={}, read=lambda path: {"size": 0, "figures": {}})
    measures: dict[str, list[Any]] = {}
    one = _one(SimpleNamespace(source=source, own={"4032": {"outlook": outlook, "state_grants": None, "buildings": None, "robek": None}}), "4032", [], measures)
    assert [(name, measures[name][2]) for name in measures] == [("nve-flood-warning-days", 14), ("ssb-flood-zone-buildings", 14), ("climate-temperature", 12), ("dsb-ku-plan", 14), ("fhi-water-steady", 11), ("nkom-mobile-area", 14)]
    assert [row[1:3] for row in one["o"]] == [[0, "2021–2025"], ["Kanskje ikke kartlagt", "2026"], [3.0, "2071–2100"], ["Ja", "2026"], [95, "2025"], [80, "2025"]]
