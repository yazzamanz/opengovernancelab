"""Whom the state's own services reach, its staff and the residents by age, from SSB (issue #634). No network: SSB is a fake that answers what it is asked."""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from public_services.http import SourceError
from ssb_pxweb import country_figures, map_game, reference, service_use, simulation, state_services
from ssb_pxweb.__main__ import MINISTRIES, STATE_FILE, run_state_services

UNITS = {"0": "Staten i alt", **{f"{n:02}.01.00": f"Prøve{n}departementet med underliggende enheter" for n in range(1, MINISTRIES + 1)}, "01.01.01": "En etat", "17.02.00": "Noe annet"}
AGES = [f"{n:03}" for n in range(105)] + ["105+"]
EVERY = {"StatligEnhet": list(UNITS), "Alder": AGES, "BygnType": ["01", "02"], "Byggeareal": ["01", "02", "03"], "KjoringensArt": ["1", "2"], "Tid": ["2026", "2027"], "SITC": ["-", "0", "03", "33"], "Region": ["0", "31"]}
YEARS = {"top(1)": ["2025"], "top(9)": ["2024", "2025"], "top(10)": ["2024", "2025"], "top(11)": ["2025", "2026"], **{f"from({y})": ["2025", "2026"] for y in (1970, 1991, 1995, 2010)}, "top(41)": [f"2025K{q}" for q in range(1, 5)]}


def ssb(url: str, missing: str | None = None) -> dict:
    parsed = urlparse(url)
    table = parsed.path.split("/tables/")[1].split("/")[0]
    asked = {k[len("valueCodes["):-1]: v[0] for k, v in parse_qs(parsed.query).items() if k.startswith("valueCodes[")}
    dims = {n: EVERY[n] if v == "*" else YEARS.get(v) or v.split(",") for n, v in asked.items()}
    cells = list(product(*dims.values()))
    values = [None if table == missing else 1 if table in ("07459", "14740") else 100 + n for n, _ in enumerate(cells)]
    return {"class": "dataset", "label": f"{table}: prøve", "updated": "2026-06-15T06:00:00Z", "id": list(dims), "size": [len(c) for c in dims.values()], "value": values,
            "status": {str(n): ":" for n, v in enumerate(values) if v is None},
            "dimension": {n: {"category": {"index": {c: i for i, c in enumerate(codes)}, "label": {c: UNITS.get(c, c) if n == "StatligEnhet" else f"navn {c}" for c in codes}, **({"unit": {c: {"base": "tonn" if table == "07326" else "MWh" if table in ("14092", "14093") else "GWh"} for c in codes}} if n == "ContentsCode" else {})}} for n, codes in dims.items()}}


def test_the_run_writes_every_line_every_ministry_and_every_age(tmp_path: Path):
    manifest = run_state_services(tmp_path, "2026-12-24T12:00:00Z", ssb)
    assert manifest["failures"] == [] and manifest["lines"] == len(state_services.SERIES) and manifest["staff_units"] == MINISTRIES + 1
    records = {r["id"]: r for r in map(json.loads, (tmp_path / STATE_FILE).read_text("utf-8").splitlines())}
    assert (records["ssb:state:sykehus-pasienter:90+"]["age_from"], records["ssb:state:sykehus-pasienter:90+"]["age_to"]) == (90, None)
    assert "ssb:state-staff:01.01.01" not in records and records["ssb:state-staff:01.01.00"]["unit_name"].startswith("Prøve1departementet")
    assert records["ssb:national-age:registered:000"]["years"] == {"2025": 2, "2026": 2}, "women and men are added"
    assert records["ssb:national-age:MMM:105+"]["and_older"] and records["ssb:national-age:MMM:105+"]["age"] == 105
    assert all(r["provenance"]["source_url"].startswith("https://data.ssb.no/") for r in records.values())


def test_a_year_without_a_figure_stays_empty_with_ssbs_mark_and_a_line_with_none_at_all_fails_the_run(tmp_path: Path):
    manifest = run_state_services(tmp_path, "2026-12-24T12:00:00Z", lambda url: ssb(url, missing="10535"))
    assert manifest["failures"] == ["line_without_a_figure"] and manifest["lines_without_a_figure"] == ["ssb:state:nyinnsettelser:all"]
    row = next(r for r in map(json.loads, (tmp_path / STATE_FILE).read_text("utf-8").splitlines()) if r["line"] == "nyinnsettelser")
    assert set(row["years"].values()) == {None} and set(row["status"].values()) == {":"}


def test_a_missing_number_of_residents_stops_the_run():
    with pytest.raises(SourceError, match="residents is missing"):
        state_services.ages("2026-12-24T12:00:00Z", lambda url: ssb(url, missing="14740"))


def test_what_sim_norge_starts_from_is_in_the_same_file_with_its_table_and_what_was_added(tmp_path: Path):
    manifest = run_state_services(tmp_path, "2026-12-24T12:00:00Z", ssb)
    records = {r["id"]: r for r in map(json.loads, (tmp_path / STATE_FILE).read_text("utf-8").splitlines())}
    assert manifest["simulation_figures"] == len(simulation.FIGURES) and manifest["simulation_ages"] == 3 * len(AGES) and manifest["simulation_failed"] is None
    whole, added = records["ssb:simulation:bought"], records["ssb:simulation:bought_other"]
    assert whole["added_over"] is None and added["added_over"] == "SITC" and added["cell"]["SITC"] == ["3", "4", "9"] and added["years"]["2025"] == 100 + 102 + 104, "three codes, and the years between them"
    assert records["ssb:simulation-age:MM0:003"]["years"] == {"2026": 2, "2027": 2} and records["ssb:simulation-age:registered:105+"]["alternative"] is None


def test_a_sum_that_lacks_a_part_is_no_figure():
    def one_gone(url: str) -> dict:
        answer = ssb(url)
        return {**answer, "value": [None, *answer["value"][1:]]}
    found = simulation.figures("2026-12-24T12:00:00Z", one_gone, {"bought_other": simulation.FIGURES["bought_other"]})
    assert found[0]["years"]["2025"] is None and found[0]["years"]["2026"] is not None


def test_a_table_only_sim_norge_needs_never_takes_the_ministries_figures_with_it(tmp_path: Path):
    def changed(url: str) -> dict:
        if "/09283/" in url:
            raise SourceError("SSB table 09283: gone")
        return ssb(url)
    manifest = run_state_services(tmp_path, "2026-12-24T12:00:00Z", changed)
    assert manifest["ok"] and manifest["simulation_failed"] == "SSB table 09283: gone" and manifest["simulation_figures"] == 0 and manifest["lines"] == len(state_services.SERIES)


def test_a_figure_for_the_country_is_ssbs_own_or_the_sum_over_one_variable_and_never_nought_for_a_gap():
    read = {r["line"]: r for r in country_figures.read("2026-12-26T12:00:00Z", ssb)}
    assert set(read) == set(country_figures.FIGURES)
    assert read["korn"]["years"] == {"2024": 100, "2025": 101} and read["korn"]["added_over"] is None
    assert read["boliger"]["years"] == {"2024": 100 + 102, "2025": 101 + 103} and read["boliger"]["added_over"] == "BygnType"
    gone = {r["line"]: r for r in country_figures.read("2026-12-26T12:00:00Z", lambda url: ssb(url, missing="06265"))}
    assert set(gone["boliger"]["years"].values()) == {None}


def test_a_figure_that_comes_back_split_stops_the_run():
    line = {"boliger": {k: v for k, v in country_figures.FIGURES["boliger"].items() if k != "adds"}}
    with pytest.raises(SourceError, match="split by BygnType"):
        country_figures.read("2026-12-26T12:00:00Z", ssb, line)


def test_who_uses_the_services_is_in_the_same_file_by_age_and_a_group_ssb_lacks_is_a_difference(tmp_path: Path):
    """Issue #933."""
    manifest = run_state_services(tmp_path, "2026-12-27T12:00:00Z", ssb)
    records = {r["id"]: r for r in map(json.loads, (tmp_path / STATE_FILE).read_text("utf-8").splitlines())}
    groups = sum(len(line["ages"]) for line in service_use.USERS.values())
    assert manifest["service_use"] == groups + len(service_use.COSTS) + len(service_use.INDUSTRIES) + 1 and manifest["service_use_failed"] is None and set(service_use.USERS) == set(service_use.COSTS)
    young = records["ssb:service-use:child_welfare:18-24"]
    assert young["less"] == "F000-017" and young["years"] == {"2024": 102 - 100, "2025": 103 - 101}, "0 to 24 without 0 to 17"
    assert records["ssb:service-use:school:6-6"]["cell"]["KOKtrinn0000"] == ["01"] and records["ssb:service-use:after_school:6-9"]["less"] is None
    assert (records["ssb:service-use:hospital:90-"]["age_from"], records["ssb:service-use:hospital:90-"]["age_to"]) == (90, None)
    assert records["ssb:service-cost:kindergarten"]["years"] == {"2024": (100 + 102 + 104) * 1000, "2025": (101 + 103 + 105) * 1000}, "three functions, in kroner"
    assert records["ssb:service-cost:hospital"]["years"]["2024"] == 100 * 1_000_000 and len(records["ssb:industry-hours:pub2X85"]["years"]) == 2


def test_a_table_only_the_services_need_takes_nothing_else_with_it_and_a_gap_is_never_nought(tmp_path: Path):
    def changed(url: str) -> dict:
        if "/10814/" in url:
            raise SourceError("SSB table 10814: gone")
        return ssb(url)
    manifest = run_state_services(tmp_path, "2026-12-27T12:00:00Z", changed)
    assert manifest["ok"] and manifest["service_use_failed"] == "SSB table 10814: gone" and manifest["service_use"] == 0 and manifest["simulation_figures"] == len(simulation.FIGURES)

    def one_gone(url: str) -> dict:
        answer = ssb(url)
        return {**answer, "value": [None, *answer["value"][1:]]}
    assert service_use.costs("2026-12-27T12:00:00Z", one_gone, {"school": service_use.COSTS["school"]})[0]["years"] == {"2024": None, "2025": (101 + 103 + 105) * 1000}
    assert [r["years"]["2024"] for r in service_use.users("2026-12-27T12:00:00Z", one_gone, {"child_welfare": service_use.USERS["child_welfare"]})] == [None, None], "nothing can be taken from a figure that is not there"


def test_users_that_come_back_split_by_something_else_stop_the_run():
    line = {**service_use.USERS["kindergarten"], "select": {"Region": ["0", "31"]}}
    with pytest.raises(SourceError, match="split by Region"):
        service_use.users("2026-12-27T12:00:00Z", ssb, {"kindergarten": line})


def test_electricity_year_by_year_is_in_the_same_file_and_takes_nothing_else_with_it(tmp_path: Path):
    """Issue #1120."""
    manifest = run_state_services(tmp_path, "2026-12-28T12:00:00Z", ssb)
    lines = [r for r in map(json.loads, (tmp_path / STATE_FILE).read_text("utf-8").splitlines()) if r["type"] == reference.LINE]
    assert manifest["reference_lines"] == len(lines) == len(reference.MADE) + len(reference.USED) + len(reference.FISH) + len(reference.MADE_IN) + len(reference.USED_IN) and manifest["reference_failed"] is None and {r["unit"] for r in lines} == {"GWh", "tonn", "MWh"}

    def other_unit(url: str) -> dict:
        answer = ssb(url)
        if "/08307/" in url:
            answer["dimension"]["ContentsCode"]["category"]["unit"] = {c: {"base": "TWh"} for c in answer["dimension"]["ContentsCode"]["category"]["index"]}
        return answer
    manifest = run_state_services(tmp_path, "2026-12-28T12:00:00Z", other_unit)
    assert manifest["ok"] and manifest["reference_lines"] == 0 and "not GWh" in manifest["reference_failed"] and manifest["service_use"]


def test_what_the_map_game_starts_from_is_in_the_same_file_and_takes_nothing_else_with_it(tmp_path: Path):
    manifest = run_state_services(tmp_path, "2026-12-29T12:00:00Z", ssb)
    records = {r["id"]: r for r in map(json.loads, (tmp_path / STATE_FILE).read_text("utf-8").splitlines())}
    assert manifest["map_failed"] is None and manifest["map_records"] == len(map_game.LINES) + 2 * len(map_game.PLACES) + 2
    assert records["ssb:map:school_cost"]["years"] == {"2024": 100 + 102 + 104, "2025": 101 + 103 + 105} and records["ssb:map:school_cost"]["added_over"] == "KOKfunksjon0000"
    sold = records["ssb:map-trade:sold:SE"]
    assert set(sold["goods"]) == {"-", "03", "33"} and sold["year"] == "2025" and sold["provenance"]["source_url"].startswith("https://data.ssb.no/"), "the groups with two digits, and SSB's total"
    assert len({r["goods"]["33"] for r in records.values() if r["type"] == map_game.TRADE}) == 2 * len(map_game.PLACES), "each country and way has its own cells"
    assert records["ssb:map-made:31"]["goods"]["03"] == 106 and records["ssb:map-made:31"]["goods_names"]["03"] == "navn 03"

    def changed(url: str) -> dict:
        if "/10482/" in url:
            raise SourceError("SSB table 10482: gone")
        return ssb(url)
    manifest = run_state_services(tmp_path, "2026-12-29T12:00:00Z", changed)
    assert manifest["ok"] and manifest["map_failed"] == "SSB table 10482: gone" and manifest["map_records"] == 0 and manifest["simulation_figures"] == len(simulation.FIGURES)
