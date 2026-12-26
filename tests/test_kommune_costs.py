"""Kommune accounts fetch and the cost split per service area (issue #13, first part). No network."""

from __future__ import annotations

import json

import pytest

from ogl_ontology import groups
from ogl_ontology.groups import costs
from ssb_pxweb import accounts, users
from ssb_pxweb.__main__ import ACCOUNTS_FILE, ACCOUNTS_MANIFEST, run_accounts
from test_ssb_service_users import REGIONS, FakeSsb, number

BASE = {"region_klass": 131, "region_name": "Testvik", "region_valid_from": "2024-01-01", "status": {}}


def account(code, function, art, value):
    return {**BASE, "region_code": code, "table": "ssb:table:12367", "contents_code": "KOSbelop0000",
            "dimensions": {"KOKregnskapsomfa0000": "A", "KOKfunksjon0000": function, "KOKart0000": art},
            "years": {"2025": value}}


def finance(code, art, value):
    return {**BASE, "region_code": code, "table": "ssb:table:12364", "contents_code": "KOSbelop0000",
            "dimensions": {"KOKartkap0000": art}, "years": {"2025": value}}


def users_record(code, value):
    return {**BASE, "region_code": code, "table": "ssb:table:14522", "contents_code": "KOSbhgbarn0000",
            "dimensions": {"KOKalder0000": "F001-005", "KOKeierforhold0000": "0", "KOKoppholdstid0000": "0000"},
            "years": {"2025": value}}


def barnehage(code, scale=1):
    rows = []
    for function, gross, own, bought, moved, others, fees, income, net in (
            ("201", 1000, 400, 580, 20, 5, 30, 100, 900), ("211", 100, 100, 0, 0, 0, 0, 0, 100),
            ("221", 50, 50, 0, 0, 0, 0, 10, 40)):
        for art, value in zip(("AGD10", "AGD4", "AGD51", "AG34", "A470", "A600", "AGD14", "AGD2"),
                              (gross, own, bought, moved, others, fees, income, net)):
            rows.append(account(code, function, art, value * scale))
    return rows


def profile(code, each):
    age_codes = [f"{a:03d}" for a in range(105)] + ["105+"]
    series = {"type": "population_by_age", "region_klass": 131, "region_code": code, "region_name": "Testvik",
              "region_valid_from": "2024-01-01", "age_codes": age_codes, "table": "ssb:table:07459",
              "series": "registered", "alternative": None, "years": {"2026": [each] * 106}}
    return groups.kommune_profiles([series], groups.group_links())


def test_cost_lines_are_curated_and_disjoint():
    lines = costs.load_cost_lines()
    assert len(lines) == 8
    functions = [f for l in lines for f in l["functions"]]
    assert sorted(functions) == sorted(accounts.FUNCTIONS)  # the connector fetches exactly what the lines use
    assert set(costs.PARTS.values()) == set(accounts.ARTS) and set(costs.FINANCING.values()) == set(accounts.FINANCING)
    care = [l for l in lines if l["service_area"] == "service_area:omsorgstjenester"]
    # the law sets no age; 80+ is the project's planning group, by the owner's decision of 21 Dec 2026 (issue #221)
    assert len(care) == 3 and all(l["per_resident_group"] == "group:age:80+" for l in care)
    assert all("F000-120" in l["users_cell"] for l in care)  # all ages, because the cost is for all ages
    school = next(l for l in lines if l["id"] == "cost:grunnskole")
    assert "KOKeierfh0000=K;" in school["users_cell"] + ";"  # municipal pupils only: the state pays for private schools
    assert "kommunale grunnskoler" in school["users_label_nb"] and "private" in school["users_label_nb"]
    for line in lines:  # every user cell is one the connector fetches
        if line["users_cell"]:
            spec = users.TABLES[line["users_table"]]
            assert line["users_contents"] in spec["contents"]
            assert all(part.split("=")[1] in spec["select"][part.split("=")[0]] for part in line["users_cell"].split(";"))


def test_split_sums_functions_and_keeps_the_remainder():
    records = costs.kommune_costs(
        barnehage("3101") + [finance("3101", "AGD1", 4000), finance("3101", "AG11", 3000), finance("3101", "A800", 1200)],
        profile("3101", 2), [users_record("3101", 8)])
    (record,) = records
    assert record["id"] == "costs:3101" and record["region_id"] == "region:131:3101@2024-01-01"
    assert record["year"] == "2025" and record["unit"] == "1000 NOK" and record["free_income_is_not_earmarked"] is True
    assert record["financing"]["general_grant"] == 1200 and record["financing"]["tax"] is None
    assert record["general_grant_share_of_free_income_pct"] == 40.0
    line = next(l for l in record["lines"] if l["id"] == "cost:barnehage")
    assert line["functions"] == ["kostra:funksjon:201", "kostra:funksjon:211", "kostra:funksjon:221"]
    assert (line["gross"], line["own_production"], line["purchased_production"], line["transfers"]) == (1150, 550, 580, 20)
    assert (line["transfers_to_others"], line["user_fees"], line["operating_income"], line["net"]) == (5, 30, 110, 1040)
    assert line["not_in_the_split"] == 0 and line["functions_without_figure"] == []
    assert line["transfers_share_of_gross_pct"] == 1.7 and line["purchased_share_of_gross_pct"] == 50.4
    assert line["net_share_of_kommune_net_pct"] == 26.0
    projected = line["per_resident"].pop("projected_residents")   # SSB's projection of the group, carried along as the profile has it
    assert line["per_resident"] == {"group_id": "group:age:1-5", "residents": 10, "residents_year": "2026", "net_kroner": 104000}
    assert projected == {}   # this profile has registered residents only
    # with SSB's projection in the profile, it is carried along untouched: alternative, year, residents
    profiles = profile("3101", 2)
    next(g for g in profiles[0]["groups"] if g["group_id"] == "group:age:1-5")["projected"] = {"MMMM": {"2030": 12, "2040": 9}, "LLML": {"2030": 8}}
    again = costs.kommune_costs(barnehage("3101") + [finance("3101", "AGD1", 4000)], profiles, [])
    assert next(l for l in again[0]["lines"] if l["id"] == "cost:barnehage")["per_resident"]["projected_residents"] == {"MMMM": {"2030": 12, "2040": 9}, "LLML": {"2030": 8}}
    assert line["per_user"] == {"label": "Barn 1–5 år i barnehage", "table": "ssb:table:14522", "users": 8,
                                "users_year": "2025", "net_kroner": 130000, "gross_kroner": 143750}
    school = next(l for l in record["lines"] if l["id"] == "cost:grunnskole")
    assert school["gross"] is None and school["functions_without_figure"] == ["202", "222", "223"]
    assert school["net_share_of_kommune_net_pct"] is None and school["per_user"] is None
    assert record["lines_net_share_of_kommune_net_pct"] == 26.0
    assert record["sources"] == ["ssb:table:12364", "ssb:table:12367", "ssb:table:14522"]


def test_no_per_user_figure_without_users():
    (record,) = costs.kommune_costs(barnehage("3101"), profile("3101", 0), [users_record("3101", None)])
    line = record["lines"][0]
    assert line["per_user"]["users"] is None and line["per_user"]["net_kroner"] is None
    assert line["per_resident"]["residents"] == 0 and line["per_resident"]["net_kroner"] is None
    (bare,) = costs.kommune_costs(barnehage("3101"))
    assert bare["lines"][0]["per_user"] is None and bare["lines"][0]["per_resident"] is None
    assert bare["financing"]["free_income"] is None and bare["lines"][0]["net_share_of_kommune_net_pct"] is None


def test_kommuner_are_kept_apart_and_summed():
    rows = barnehage("0301", 10) + barnehage("3101") + [finance("0301", "AGD1", 40000), finance("3101", "AGD1", 4000)]
    records = costs.kommune_costs(rows, profile("0301", 20) + profile("3101", 2),
                                  [users_record("0301", 80), users_record("3101", None)])
    assert [r["lines"][0]["gross"] for r in records] == [11500, 1150]
    summary = costs.summarise_costs(records)
    line = summary["lines"]["cost:barnehage"]
    assert line["gross"] == 12650 and line["net"] == 11440 and line["users"] == 80
    assert line["net_kroner_per_user"] == 130000  # only the kommune with a user count
    assert line["net_kroner_per_resident_in_group"] == 104000
    assert summary["financing_sum_of_kommuner"]["net_operating_expenditure"] == 44000
    assert summary["lines_net_share_of_kommune_net_pct"] == 26.0


def test_mixed_years_are_refused():
    rows = barnehage("3101")
    rows[0] = {**rows[0], "years": {"2024": 1}}
    with pytest.raises(ValueError):
        costs.kommune_costs(rows)


@pytest.mark.parametrize("change", [{"service_area": "service_area:nope"}, {"per_resident_group": "group:age:80+"}])
def test_a_bad_cost_line_is_refused(monkeypatch, change):
    row = {"id": "cost:x", "service_area": "service_area:barnehage", "label_nb": "x", "functions": "201",
           "per_resident_group": "group:age:1-5", "users_label_nb": "", "users_table": "", "users_contents": "",
           "users_selection": "", **change}
    monkeypatch.setattr(costs, "_rows", lambda name: [row])
    with pytest.raises(ValueError):
        costs.load_cost_lines()


def test_a_function_cannot_be_counted_twice(monkeypatch):
    row = {"id": "cost:x", "service_area": "service_area:barnehage", "label_nb": "x", "functions": "201|211",
           "per_resident_group": "", "users_label_nb": "", "users_table": "", "users_contents": "", "users_selection": ""}
    monkeypatch.setattr(costs, "_rows", lambda name: [row, {**row, "id": "cost:y", "functions": "211"}])
    with pytest.raises(ValueError):
        costs.load_cost_lines()


def test_connector_writes_accounts(tmp_path):
    manifest = run_accounts(tmp_path, "2026-01-01", "2026-12-19T12:00:00Z", FakeSsb())
    per_kommune = len(accounts.FUNCTIONS) * len(accounts.ARTS) + len(accounts.FINANCING) + len(accounts.KEY_FIGURES)
    assert manifest["ok"] and manifest["records"] == 2 * (per_kommune + 2 + 1 + 1 + 1)   # the two of the buildings, one record with every function, one with the figures of the topics, and one with what its services cost to run
    assert manifest["tables"]["12367"]["cells_expected_per_kommune"] == 128
    lines = (tmp_path / ACCOUNTS_FILE).read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    assert first["table"] in ("ssb:table:12364", "ssb:table:12367") and first["type"] == "table_observation"
    assert json.loads((tmp_path / ACCOUNTS_MANIFEST).read_text())["klass_date"] == "2026-01-01"
    records = costs.kommune_costs([json.loads(l) for l in lines])
    assert len(records) == 2 and all(l["gross"] is not None for r in records for l in r["lines"])


def test_a_kommune_missing_in_two_kinds_of_tables_is_one_failure(tmp_path):
    whole, short = FakeSsb(), FakeSsb([r for r in REGIONS if r != "3101"])
    missing_in = {"12364", "12160"}   # one of the accounts, and one of the counts of what the services deliver
    manifest = run_accounts(tmp_path, "2026-01-01", "2026-12-19T12:00:00Z", lambda url: (short if any(f"/tables/{t}/" in url for t in missing_in) else whole)(url))
    for kind in ("tables", "production_tables"):
        assert any(t["kommuner_not_in_table"] for t in manifest[kind].values()), kind
    assert manifest["failures"] == ["kommune_missing_in_table"] and not manifest["ok"]


def spending(*cells):
    """An answer from SSB on table 12367 with the cells given, as (region, function, art, value)."""
    axes = [sorted({c[i] for c in cells}) for i in range(3)]
    at = {c[:3]: c[3] for c in cells}
    return {"id": ["KOKkommuneregion0000", "KOKfunksjon0000", "KOKart0000", "Tid"], "size": [*map(len, axes), 1], "updated": "2026-06-15T06:00:00Z",
            "value": [at.get((r, f, a)) for r in axes[0] for f in axes[1] for a in axes[2]],
            "dimension": {n: {"category": {"index": {c: i for i, c in enumerate(codes)}}} for n, codes in zip(("KOKkommuneregion0000", "KOKfunksjon0000", "KOKart0000", "Tid"), [*axes, ["2025"]])}}


def test_every_function_is_one_record_per_kommune_and_no_figure_is_not_zero():
    answer = spending(("3101", "202", "AGD2", 90), ("3101", "202", "AGD10", 100), ("3101", "254", "AGD2", None), ("3101", "FGK9", "AGD2", 500), ("0101", "202", "AGD2", 7), ("EAK", "202", "AGD2", 90))
    (record,) = accounts.function_spending(answer, [{"code": "3101", "name": "Testvik", "valid_from": "2024-01-01"}], "2026-12-24T08:00:00Z")
    assert record["functions"] == {"202": {"net": 90, "gross": 100}} and (record["region_code"], record["year"], record["type"]) == ("3101", "2025", costs.FUNCTION_SPENDING)
    (kommune,) = costs.kommune_costs([*barnehage("3101"), record])
    assert kommune["functions"] == record["functions"] and kommune["lines"][0]["gross"] == 1150
    assert costs.kommune_costs(barnehage("3101"))[0]["functions"] == {}   # accounts kept from before have none
    with pytest.raises(ValueError):
        costs.kommune_costs([*barnehage("3101"), {**record, "year": "2024"}])


def test_key_figures_keep_every_year_beside_the_country_and_a_missing_year_is_not_zero(tmp_path):
    run_accounts(tmp_path, "2026-01-01", "2026-12-19T12:00:00Z", FakeSsb())
    rows = [json.loads(line) for line in (tmp_path / ACCOUNTS_FILE).read_text(encoding="utf-8").splitlines()]
    for row in rows:   # SSB has no figure for the years before a kommune got its number
        if row["table"] == costs.KEY_FIGURES_TABLE and row["region_code"] == "3101":
            row["years"]["2024"] = None
    records = {r["region_code"]: r for r in costs.kommune_costs(rows)}
    assert set(costs.KEY_FIGURES.values()) == set(accounts.KEY_FIGURES)
    assert records["3101"]["year"] == "2025"   # the accounts are still of one year
    for figure in records["3101"]["key_figures"]:
        assert figure["years"]["2024"]["value"] is None and figure["years"]["2024"]["country"] is not None and figure["years"]["2025"]["value"] is not None
    assert costs.KEY_FIGURES_TABLE in records["0301"]["sources"] and records["0301"]["population"] is None


def test_the_buildings_are_kept_year_by_year_beside_the_country_without_oslo(tmp_path):
    ssb = FakeSsb()
    run_accounts(tmp_path, "2026-01-01", "2026-12-25T12:00:00Z", ssb)
    rows = [json.loads(line) for line in (tmp_path / ACCOUNTS_FILE).read_text(encoding="utf-8").splitlines()]
    fetched = {r["table"]: r for r in rows if r["table"] in costs.BUILDINGS and r["region_code"] == "3101"}
    assert fetched["ssb:table:11906"]["dimensions"] == {"KOKeieform0000": "eid", "KOKfunksjon0000": "FGK6"} and "country_years" not in fetched["ssb:table:11906"]
    fetched["ssb:table:12051"]["years"]["2024"] = None   # SSB has no figure for the year
    record = next(r for r in costs.kommune_costs(rows) if r["region_code"] == "3101")
    without_oslo = number("12051", "EAKUO", accounts.MAINTENANCE, [])
    assert without_oslo != number("12051", "EAK", accounts.MAINTENANCE, [])
    assert record["buildings"]["2024"]["maintenance_per_m2"] is None and list(record["buildings"]) == ["2024", "2025"]
    assert record["buildings"]["2025"] == {"maintenance_per_m2": number("12051", "3101", accounts.MAINTENANCE, []), "maintenance_per_m2_without_oslo": without_oslo,
                                           "owned_m2": number("11906", "3101", accounts.OWNED_AREA, ["KOKeieform0000=eid", "KOKfunksjon0000=FGK6"])}
    assert record["year"] == "2025" and set(costs.BUILDINGS) <= set(record["sources"])
    assert costs.kommune_costs(barnehage("3101"))[0]["buildings"] == {}   # accounts kept from before have none


def test_the_whole_kommune_is_every_age_once():
    (record,) = costs.kommune_costs(barnehage("3101"), profile("3101", 2))
    groups = {g["group_id"]: g["registered"] for g in record["population"]["groups"]}
    assert groups[costs.WHOLE] == 212 and groups["group:age:80+"] == 52
    assert sum(n for g, n in groups.items() if g != costs.WHOLE) == 210   # all but the children under one year


def care(code):
    """Home services (functions 257 and 258) for one kommune: net 300 and 200."""
    return [account(code, function, art, value) for function, net in (("257", 300), ("258", 200))
            for art, value in zip(("AGD10", "AGD2"), (net + 50, net))]


def test_care_lines_are_set_against_residents_aged_80_and_over_with_ssbs_projection():
    """Issue #221: the kommuneleder sees how many 80+ residents SSB expects, and the cost carried forward with them."""
    profiles = profile("3101", 2)   # two residents of every age 0-105: 52 aged 80 and over
    eldest = next(g for g in profiles[0]["groups"] if g["group_id"] == "group:age:80+")
    eldest["projected"] = {"MMMM": {"2030": 60, "2050": 90}, "LLML": {"2050": 80}, "HHMH": {"2050": 100}}
    (record,) = costs.kommune_costs(care("3101"), profiles, [])
    home = next(l for l in record["lines"] if l["id"] == "cost:omsorg-hjemme")
    assert home["net"] == 500
    assert home["per_resident"] == {"group_id": "group:age:80+", "residents": 52, "residents_year": "2026", "net_kroner": round(500_000 / 52),
                                    "projected_residents": {"MMMM": {"2030": 60, "2050": 90}, "LLML": {"2050": 80}, "HHMH": {"2050": 100}}}
    # 67+ is not a cost group: it has its own measures of users, and the curated file says so
    assert all((l["per_resident"] or {}).get("group_id") != "group:age:67+" for l in record["lines"])
