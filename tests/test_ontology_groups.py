"""User groups, GJELDER_GRUPPE links and kommune profiles (issue #41)."""

from __future__ import annotations

import os
import tarfile
from pathlib import Path

import pytest

from ogl_ontology import groups
from ogl_ontology.groups import Group

AGE_CODES = [f"{a:03d}" for a in range(105)] + ["105+"]


def series(code, series_name, alternative, years):
    return {"type": "population_by_age", "table": "ssb:table:07459" if series_name == "registered" else "ssb:table:14746",
            "series": series_name, "alternative": alternative, "region_klass": 131, "region_code": code,
            "region_name": "Testvik", "region_valid_from": "2024-01-01", "age_codes": AGE_CODES, "years": years}


def test_partition_groups_cover_every_age_once():
    all_groups = groups.load_groups()
    for age in range(0, 106):
        assert sum(1 for g in all_groups if g.partition and g.covers(age)) == 1, age


def test_age_codes_and_counts():
    assert groups.age_of("007") == 7 and groups.age_of("105+") == 105
    values = list(range(106))
    assert groups.count(values, AGE_CODES, Group("g", 1, 5, False, "")) == 1 + 2 + 3 + 4 + 5
    assert groups.count(values, AGE_CODES, Group("g", 104, None, False, "")) == 104 + 105
    values[3] = None
    assert groups.count(values, AGE_CODES, Group("g", 1, 5, False, "")) is None
    assert groups.count(values, AGE_CODES, Group("g", 6, 9, False, "")) == 30


def test_links_from_the_curated_file():
    links = groups.group_links()
    assert len({l["id"] for l in links}) == len(links) == 8
    assert {l["type"] for l in links} == {"GJELDER_GRUPPE"}
    assert {(l["link_class"], l["review_status"], l["confidence"]) for l in links} == {("curated", "unreviewed", None)}
    barnehage = next(l for l in links if l["from"] == "service_area:barnehage")
    assert barnehage["to"] == "group:age:1-5" and barnehage["id"] == groups.link_id("service_area:barnehage", "group:age:1-5")
    assert barnehage["legal_basis"]["document"] == "law:2005-06-17-64"
    assert barnehage["legal_basis"]["status"] == "current;section_not_looked_up"
    health = next(l for l in links if l["from"] == "service_area:helsestasjon-skolehelse")
    assert health["age_rule_source"]["document"] == "forskrift:2018-10-19-1584"
    assert health["age_rule_source"]["status"] == "regulation_not_checked_against_pack"
    care = [l for l in links if l["from"] == "service_area:omsorgstjenester"]
    assert {l["to"] for l in care} == {"group:age:67+", "group:age:80+"}
    assert all(l["basis"] == "not_age_limited" and l["age_rule_source"] is None for l in care)
    assert {l["method"] for l in care} == {"curated_planning_group"}
    assert {l["method"] for l in links if l not in care} == {"curated_age_rule"}
    # issue #221: 80+ is the planning group of the care lines; 67+ is not set against a cost and says why
    reasons = {l["to"]: l["no_cost_line_reason"] for l in care}
    assert reasons["group:age:80+"] is None and "80 år og eldre" in reasons["group:age:67+"]
    assert all(l["no_cost_line_reason"] is None for l in links if l not in care)


def test_every_planning_group_is_used_by_a_cost_line_or_says_why_not():
    """Issue #221: the choice to leave a planning group without a cost line is written where a reader can see it."""
    from ogl_ontology.groups import costs
    used = {(l["service_area"], l["per_resident_group"]) for l in costs.load_cost_lines() if l["per_resident_group"]}
    planning = [l for l in groups.group_links() if l["basis"] == "not_age_limited"]
    assert planning and all(((l["from"], l["to"]) in used) != bool(l["no_cost_line_reason"]) for l in planning)


@pytest.mark.parametrize("change", [
    {"group_id": "group:age:nope"}, {"basis": "guess"}, {"level": "stat"},
    {"basis": "not_age_limited"}, {"age_rule_source": ""},
    {"no_cost_line_reason": "Bare en planleggingsgruppe kan si hvorfor den ikke brukes."},   # the first row has an age in law
])
def test_links_refuse_a_bad_row(change):
    row = {**groups.load_service_areas()[0], **change}
    with pytest.raises(ValueError):
        groups.group_links([row])


def test_links_refuse_the_same_pair_twice():
    row = groups.load_service_areas()[0]
    with pytest.raises(ValueError):
        groups.group_links([row, row])


def test_section_lookup_uses_the_index():
    class Index:
        def sections(self, lov_id):
            return {"16": ["section:2005-06-17-64:kapittel-4-paragraf-6"]} if lov_id == "2005-06-17-64" else {}

    links = groups.group_links(index=Index())
    barnehage = next(l for l in links if l["from"] == "service_area:barnehage")
    assert barnehage["legal_basis"]["section"] == "section:2005-06-17-64:kapittel-4-paragraf-6"
    assert barnehage["legal_basis"]["status"] == "current"
    school = next(l for l in links if l["from"] == "service_area:grunnskole")
    assert school["legal_basis"]["section"] is None
    assert school["legal_basis"]["status"] == "section_not_found_in_law_graph"


def test_profile_counts_projects_and_links():
    ones, twos = [1] * 106, [2] * 106
    population = [
        series("3101", "registered", None, {"2026": ones}),
        series("3101", "projected", "MMMM", {"2026": ones, "2030": twos, "2040": ones, "2050": [0] * 106}),
        series("3101", "projected", "HHMH", {"2026": ones, "2030": twos, "2040": twos, "2050": twos}),
    ]
    links = groups.group_links()
    (profile,) = groups.kommune_profiles(population, links)
    assert profile["region_id"] == "region:131:3101@2024-01-01"
    assert profile["registered_total"] == 106 and profile["registered_year"] == "2026"
    assert profile["counts_are"] == "residents_in_age_band"
    assert profile["sources"] == ["ssb:table:07459", "ssb:table:14746"]
    by = {g["group_id"]: g for g in profile["groups"]}
    small = by["group:age:1-5"]
    assert small["registered"] == 5
    assert small["projected"] == {"HHMH": {"2030": 10, "2040": 10, "2050": 10}, "MMMM": {"2030": 10, "2040": 5, "2050": 0}}
    assert small["change_pct"] == {"2030": 100.0, "2040": 0.0, "2050": -100.0}
    assert [a["service_area"] for a in small["service_areas"]] == ["service_area:barnehage"]
    assert by["group:age:90+"]["registered"] == 16
    assert by["group:age:19-66"]["service_areas"] == []
    assert sum(g["registered"] for g in profile["groups"] if g["partition"]) == 106
    summary = groups.summarise([profile], links)
    assert summary["kommuner_where_partition_sums_to_total"] == 1 and summary["service_areas"] == 7
    assert summary["sum_of_kommuner"]["group:age:1-5"] == {"registered": 5, "projected_main": {"2030": 10, "2040": 5, "2050": 0}}


def test_profile_without_a_registered_series_has_no_change():
    (profile,) = groups.kommune_profiles([series("3101", "projected", "MMMM", {"2030": [1] * 106})], [])
    group = profile["groups"][0]
    assert profile["registered_total"] is None and group["registered"] is None
    assert group["change_pct"] == {"2030": None}


def test_base_year_difference_counts_cells():
    ones = [1] * 106
    off = [1] * 104 + [4, 1]
    population = [series("3101", "registered", None, {"2026": ones}), series("3101", "projected", "MMMM", {"2026": off}),
                  series("0301", "registered", None, {"2026": ones}), series("0301", "projected", "MMMM", {"2026": ones})]
    assert groups.base_year_difference(population) == {
        "cells_compared": 212, "cells_differing": 1, "persons_absolute_difference": 3, "kommuner_with_a_difference": 1}


def test_curated_references_resolve_in_the_lovdata_packs():
    """Every curated reference must point at a section that exists. Needs the pinned packs."""
    laws = Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")
    regulations = Path(os.environ.get("NLOD_FORSKRIFT_PACK") or "/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")
    if not laws.is_file() or not regulations.is_file():
        pytest.skip("NLOD packs not available")
    from law_graph_agent.parser import parse_law_html
    from ogl_ontology.links import PackSectionIndex

    links = groups.group_links(index=PackSectionIndex(laws))
    for link in links:
        assert link["legal_basis"]["status"] == "current", link["from"]
        assert link["legal_basis"]["section"], link["from"]
    for source in [l["age_rule_source"] for l in links if l["age_rule_source"]]:
        if source["document"].startswith("law:"):
            assert source["section"], source["ref"]
            continue
        with tarfile.open(regulations) as archive:
            html = archive.extractfile("sf/sf-20181019-1584.xml").read().decode("utf-8")
        graph = parse_law_html(html, source="sf/sf-20181019-1584.xml")
        assert source["document"] in {n["id"] for n in graph["nodes"]}
        assert any(n["type"] == "section" and str(n.get("number")) == source["section_number"] for n in graph["nodes"])
