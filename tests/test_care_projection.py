"""Elderly care with SSB's projection of residents aged 80 and over (issue #221). No network.

The law sets no age for health and care services. The owner decided on 21 Dec 2026 that the care lines are set against
residents aged 80 and over as the project's planning group, and that the page says so next to the figure.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.steps import servicecosts
from ogl_publish.store import load

from test_publish import AREA, AREA_LINKS, KOMMUNE_COSTS, S1, area_link, get, make_build
from test_rundskriv_comments_portal import needs_node, render, text

ELDEST = "group:age:80+"
REASON = "Kostnadslinjen er regnet mot 80 år og eldre; 67 år og eldre brukes til brukertall."
# A planning group a line of cost uses, and one it does not use, with the project's reason.
PLANNING = [area_link(3, AREA, "Prøving", "kommune", ELDEST, S1, basis="not_age_limited", age_rule_source=None, method="curated_planning_group",
                      evidence="Loven setter ingen aldersgrense. Eldre er valgt som planleggingsgruppe; også yngre mottar tjenestene."),
            area_link(4, AREA, "Prøving", "kommune", "group:age:67+", S1, basis="not_age_limited", age_rule_source=None, method="curated_planning_group",
                      evidence="Loven setter ingen aldersgrense.", no_cost_line_reason=REASON)]


def eldest(record: dict) -> dict:
    """The record with its second line set against 80+, as ``run_kommune_costs.py`` writes a care line."""
    record = json.loads(json.dumps(record))
    line = record["lines"][1]
    line["per_resident"] = {"group_id": ELDEST, "residents": 8, "residents_year": "2026", "net_kroner": 500,
                            "projected_residents": {"MMMM": {"2030": 10, "2040": 12}, "LLML": {"2030": 9, "2040": 10}, "HHMH": {"2030": 11, "2040": 14}}}
    return record


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[servicecosts.Build, Api]:
    tmp = tmp_path_factory.mktemp("care")
    build = make_build(tmp)
    build.checks.clear()
    for name in ("service_area_link", "service_area_cost", "service_area_cost_kommune", "service_area_forecast_kommune", "kommune_key_figure", "kommune_buildings", "kommune_population"):
        build.tables.pop(name)
    (tmp / "area_links.jsonl").write_text("".join(json.dumps(c) + "\n" for c in AREA_LINKS + PLANNING), "utf-8")
    (tmp / "kommune_costs.jsonl").write_text("".join(json.dumps(eldest(c)) + "\n" for c in KOMMUNE_COSTS), "utf-8")
    servicecosts.run(build, {})
    return build, Api(load(build.write(tmp / "builds"), tmp / "served"))


def test_a_planning_group_used_by_a_line_or_with_a_reason_passes_the_checks(built):
    build, _ = built
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    assert {c["check"] for c in build.checks} >= {"service areas: every planning group (not_age_limited) is used by a line of cost or states why not",
                                                 "service areas: a link a line of cost uses gives no reason for not being used"}
    reasons = {r["group_id"]: r["no_cost_line_reason"] for r in build.rows("service_area_link")}
    assert reasons[ELDEST] is None and reasons["group:age:67+"] == REASON and reasons["group:age:1-5"] is None
    # the line set against 80+ is carried forward with SSB's projection, in every alternative
    rows = [r for r in build.rows("service_area_forecast_kommune") if r["cost_id"] == "cost:proving-annet" and r["region_code"] == "0301"]
    assert {(r["alternative"], r["year"], r["residents"]) for r in rows} == {("MMMM", "2030", 10), ("MMMM", "2040", 12), ("LLML", "2030", 9),
                                                                             ("LLML", "2040", 10), ("HHMH", "2030", 11), ("HHMH", "2040", 14)}
    main_2040 = next(r for r in rows if (r["alternative"], r["year"]) == ("MMMM", "2040"))
    assert main_2040["net_at_unchanged_cost_per_resident"] == 6 and main_2040["net_change"] == 2   # 4 x 12 / 8


def test_the_api_gives_the_reason_and_says_the_group_is_a_planning_choice(built):
    _, api = built
    links = {l["group_id"]: l for l in get(api, f"/v1/service-areas/{AREA}")["data"]["links"]}
    assert links["group:age:67+"]["no_cost_line_reason"] == REASON and links[ELDEST]["basis"] == "not_age_limited"
    body = get(api, f"/v1/service-areas/{AREA}/kommuner/0301")
    line = next(l for l in body["data"]["lines"] if l["cost_id"] == "cost:proving-annet")
    assert line["group_id"] == ELDEST and line["forecast"]
    assert any("planning choice" in c and "80" in c for c in body["caveats"])
    assert any("planleggingsvalg" in c and "også yngre mottar tjenestene" in c for c in body["caveats_nb"])
    assert all(c in NORWEGIAN for c in body["caveats"])
    assert "saving" not in json.dumps(body["data"]) and "innsparing" not in json.dumps(body["data"], ensure_ascii=False)


@needs_node
def test_the_page_says_next_to_the_projection_that_80_and_over_is_the_projects_choice(built):
    _, api = built
    area = get(api, f"/v1/service-areas/{AREA}")["data"]
    lines = {l["cost_id"]: l for l in get(api, f"/v1/service-areas/{AREA}/kommuner/0301")["data"]["lines"]}
    node = render("forecastOfLine", {"__args": [lines["cost:proving-annet"], "Oslo", area["links"]]})
    care = text(node)
    assert "prosjektets eget valg av planleggingsgruppe" in node["attrs"]["data-short"]   # the short note says it too (QA on PR 480)
    assert "I 2040 venter SSB 12 innbyggere 80 år og eldre i Oslo" in care and "hovedalternativet" in care
    assert "Loven setter ingen aldersgrense for disse tjenestene. 80 år og eldre er prosjektets eget valg av planleggingsgruppe" in care
    assert "også yngre mottar tjenestene" in care and "innsparing" not in care
    # a group the law states gets no such sentence
    school = text(render("forecastOfLine", {"__args": [lines["cost:proving"], "Oslo", area["links"]]}))
    assert "planleggingsgruppe" not in school and "venter SSB" in school
    # the area's own page: the caveat next to the figure per resident, and the reason on the link no line uses
    block = text(render("serviceAreaBlock", area))
    assert "kr netto per innbygger i gruppen" in block and "prosjektets eget valg av planleggingsgruppe" in block
    assert "Ingen kostnadslinje er regnet mot denne gruppen: " + REASON in text(render("serviceLink", next(l for l in area["links"] if l["group_id"] == "group:age:67+")))


@needs_node
def test_a_line_without_an_age_group_gives_the_real_reason(built):
    _, api = built
    line = dict(get(api, f"/v1/service-areas/{AREA}/kommuner/0301")["data"]["lines"][0], group_id=None, residents=None, forecast=[])
    words = text(render("forecastOfLine", {"__args": [line, "Oslo", []]}))
    assert "Prosjektet har ikke satt en aldersgruppe for denne linjen" in words and "i loven" not in words
