"""What a service costs to run, apart from what is paid out, against how much it delivers: connector, sums, build step, routes, export and page. No network."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from ogl_ontology.groups import production as rules
from ogl_publish.__main__ import SSB
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, Api
from ogl_publish.export import export
from ogl_publish.steps import servicecosts, serviceproduction
from ogl_publish.store import load
from ssb_pxweb import production, users

from test_portal_reader import run_reader
from test_publish import KOMMUNE_COSTS, get, make_build
from test_rundskriv_comments_portal import needs_node, render, text
from test_ssb_service_users import KOMMUNER, FakeSsb

PAGE = Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "production.js"
SOS, INTRO, BYGG, PLAN, ADMIN = (f"production:{n}" for n in ("sosialhjelp", "introduksjonsprogram", "byggesak", "plansak", "administrasjon"))
CASES, PAID = "13995:KOSsosantkliente0000", "13995:KOSBidrag0000"
INTRO_CASES, INTRO_PAID = "12269:KOSintromottaker0002", "12269:KOStotintrostona0000"
BUILDING = {"12597:KOSbyggesokalleb0000": 30, "12597:KOSoppretgruneie0000": 15, "12597:KOSeierseksjoner0000": 5}


def record(amounts: dict, counts: dict, year: str = "2025") -> dict:
    return {"year": year, "amounts": amounts, "counts": counts, "count_years": dict.fromkeys(counts, year)}


def own(value: int, **more: int) -> dict:
    return {"own": value, "bought": 0, "transfers": 0, "wages": value // 2, **more}


ONE = record({"242": own(5000), "281": own(100, transfers=3000), "275": own(2000), "302": own(1000), "301": own(700), "120": own(9000)},
             {CASES: 100, PAID: 2_900_000, INTRO_CASES: 10, INTRO_PAID: 1_500_000, **BUILDING})


def lines_of(rec: dict, residents: int | None = 3000) -> dict[str, dict]:
    return {line["id"]: line for line in rules.lines(rec, (), residents)}


# --- the list and the sums ---------------------------------------------------------------------------------------

def test_every_function_and_count_of_the_list_is_one_the_connector_reads():
    services = rules.load_services()
    assert {f for s in services for f in s["functions"]} == set(production.FUNCTIONS)
    read = {production.count_key(t, c, spec["select"]) for t, spec in production.COUNTS.items() for c in spec["contents"]}
    asked_as_users = {table for table in users.TABLES}
    for service in services:
        for cell in filter(None, [*service["count_cells"], service["payout_cell"]]):
            assert cell == rules.RESIDENTS or cell in read or cell.split(":")[0] in asked_as_users, cell


def test_running_cost_is_what_was_spent_less_what_ssb_counts_as_paid_out():
    lines = lines_of(ONE)
    # 5000 + 100 spent, 3000 passed on, of which SSB counts 2900 as paid to people: the rest is a cost of the service
    assert (lines[SOS]["spent"], lines[SOS]["payouts"], lines[SOS]["operations"], lines[SOS]["kroner_per_unit"]) == (8100, 2900, 5200, 52000)
    assert (lines[INTRO]["operations"], lines[INTRO]["payouts"], lines[INTRO]["kroner_per_unit"], lines[INTRO]["wages"]) == (500, 1500, 50000, None)   # the payout is booked as wages
    assert (lines[BYGG]["count"], lines[BYGG]["kroner_per_unit"]) == (50, 20000)
    assert (lines[PLAN]["operations"], lines[PLAN]["kroner_per_unit"], lines[PLAN]["problem"]) == (700, None, None)   # no count fits, and the list says why
    assert lines[ADMIN]["kroner_per_unit"] == 3000


def test_a_kommune_that_lets_another_pay_out_does_not_get_the_payout_as_running_cost():
    # nothing is booked as a transfer: the whole bill from the host kommune is a service bought
    host = record({"242": own(1000, bought=4000)}, {CASES: 50, PAID: 3_000_000})
    assert (lines_of(host)[SOS]["operations"], lines_of(host)[SOS]["payouts"]) == (2000, 3000)


def test_what_is_missing_is_said_and_never_filled_in():
    none = lines_of(record({}, {}))
    assert none[SOS]["problem"] == rules.NO_ACCOUNTS and none[SOS]["operations"] is None
    assert lines_of(record({"242": own(5000)}, {CASES: 10}))[SOS]["problem"] == rules.NO_PAYOUT
    too_large = lines_of(record({"275": own(1000)}, {INTRO_CASES: 5, INTRO_PAID: 1_200_000}))[INTRO]
    assert (too_large["problem"], too_large["operations"], too_large["kroner_per_unit"], too_large["spent"]) == (rules.PAYOUT_TOO_LARGE, None, None, 1000)
    withheld = lines_of(record({"302": own(1000)}, {**BUILDING, "12597:KOSeierseksjoner0000": None}))[BYGG]
    assert (withheld["problem"], withheld["count"]) == (rules.NO_COUNT, None)   # a sum with a hole in it is no count
    old = record({"302": own(1000)}, BUILDING)
    old["count_years"] = dict.fromkeys(BUILDING, "2024")
    assert lines_of(old)[BYGG]["problem"] == rules.OTHER_YEAR


def test_the_connector_writes_one_record_per_kommune_and_keeps_ssbs_marks():
    records, facts = production.build(KOMMUNER, get=FakeSsb(), retrieved_at="2026-12-19T12:00:00Z")
    assert [r["region_code"] for r in records] == [k["code"] for k in KOMMUNER] and set(facts) == {"12367", *production.COUNTS}
    one = records[0]
    assert one["type"] == production.RECORD_TYPE and set(one["amounts"]) == set(production.FUNCTIONS) and set(one["amounts"]["242"]) == set(production.ARTS.values())
    assert set(one["count_years"].values()) == {"2025"} and one["provenance"]["licence_verified"] is False


# --- the build step ----------------------------------------------------------------------------------------------

def kommuner(count: int) -> list[dict]:
    """The two kommuner of the shared fixture, and enough small ones to compare with: each costs a little more per case than the one before."""
    out = []
    for n in range(count):
        code, name = [("0301", "Oslo"), ("1820", "Alstahaug")][n] if n < 2 else (f"9{n:03d}", f"Prøvevik {n}")
        rec = record({**ONE["amounts"], "302": own(1000 + 100 * n), **({"275": own(1000)} if n == 1 else {})}, {**ONE["counts"], **({CASES: 5} if n == 2 else {})})
        whole = json.loads(json.dumps(KOMMUNE_COSTS[min(n, 1)]))
        whole.update(id=f"costs:{code}", region_code=code, region_name=name, production=rules.lines(rec, (), 3000))
        whole["population"]["groups"][0]["registered"] = 3000
        out.append(whole)
    return out


def with_production(tmp: Path, records: list[dict]):
    build = make_build(tmp)
    build.checks.clear()
    for table in serviceproduction.TABLES:
        build.tables.pop(table.name)
    (tmp / "kommune_costs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), "utf-8")
    serviceproduction.run(build, {})
    return build


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[object, Path, Api]:
    tmp = tmp_path_factory.mktemp("production")
    build = with_production(tmp, kommuner(12))
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return build, tmp / "dist", Api(database)


def test_the_country_is_the_sum_of_the_kommuner_and_takes_in_those_that_do_not_fit(built):
    build, _, _ = built
    whole = {r["id"]: r for r in build.rows("service_production")}
    assert whole[BYGG]["operations"] == sum(1000 + 100 * n for n in range(12)) and whole[BYGG]["count"] == 600
    # one kommune booked less than it paid out; leaving it out would make running cost look higher than it is
    assert whole[INTRO]["operations"] == 11 * 500 - 500 and whole[INTRO]["kommuner"] == 12
    assert {(r["link_class"], r["review_status"]) for r in whole.values()} == {("curated", "unreviewed")}


def test_a_kommune_with_few_cases_is_marked_and_kept_out_of_the_comparison(built):
    build, _, _ = built
    few = [r for r in build.rows("service_production_kommune") if r["production_id"] == SOS and r["few_units"]]
    assert [r["region_code"] for r in few] == ["9002"]
    spread = {(r["production_id"], r["size"]): r for r in build.rows("service_production_spread")}
    assert spread[(SOS, "small")]["kommuner"] == 11
    assert [spread[(BYGG, "small")][k] for k in ("kommuner", "lower", "median", "upper")] == [12, 25500, 31000, 36500]


def test_too_few_kommuner_give_no_comparison_and_a_file_without_the_records_gives_no_table(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert with_production(tmp_path / "a", kommuner(5)).rows("service_production_spread") == []
    assert "service_production" not in with_production(tmp_path / "b", [{**r, "production": []} for r in KOMMUNE_COSTS]).tables


def test_a_figure_per_unit_that_does_not_follow_from_the_rest_stops_the_build(tmp_path):
    records = kommuner(3)
    next(line for line in records[0]["production"] if line["id"] == BYGG)["kroner_per_unit"] += 5
    failed = [c["check"] for c in with_production(tmp_path, records).checks if not c["passed"]]
    assert failed == ["service production: kroner per unit times the units is the running cost, to the rounding"]


@pytest.mark.parametrize("residents, size", [(0, "small"), (4999, "small"), (5000, "medium"), (19999, "medium"), (20000, "large"), (None, None)])
def test_the_size_of_a_kommune(residents, size):
    assert serviceproduction.size_of(residents) == size


# --- the routes and the export -------------------------------------------------------------------------------------

def test_the_routes_give_the_country_and_one_kommune_with_what_must_be_said(built):
    _, _, api = built
    for path in ("/v1/service-production", "/v1/service-production/1820"):
        body = get(api, path)
        assert body["statements"]["review_status"] == "unreviewed" and {e["input"] for e in body["provenance"]} == {servicecosts.COSTS}
        assert all(c in NORWEGIAN and len(NORWEGIAN_SHORT[c].split()) <= 20 for c in body["caveats"]) and len(body["caveats"]) == 2
    one = get(api, "/v1/service-production/1820")["data"]
    assert (one["region_name"], one["size"], [line["production_id"] for line in one["lines"]]) == ("Alstahaug", "small", [s["id"] for s in rules.load_services()])
    assert api.answer("GET", "/v1/service-production/0000", "")[0] == 404


@needs_node
def test_the_pages_reader_gives_what_the_api_gives(built):
    _, folder, api = built
    paths = ["/service-production", "/service-production/0301", "/service-production/1820"]
    answers, outside = run_reader(folder, [(p, {}) for p in paths])
    assert outside == []
    for path, answer in zip(paths, answers):
        expected = get(api, "/v1" + path)
        for field in ("data", "statements", "provenance", "caveats_nb", "caveats_nb_short"):
            assert answer["body"][field] == expected[field], (path, field)


@needs_node
def test_one_file_holds_the_kommuner_of_a_fylke_and_a_number_that_is_not_there_is_said(built):
    """A file for each kommune would take the folder over the number of files it may hold."""
    _, folder, _ = built
    files = {p.name: json.loads(p.read_text("utf-8")) for p in (folder / "data" / "service_production").iterdir()}
    assert {"03.json", "18.json"} <= set(files) and all(code[:2] + ".json" == name for name, those in files.items() for code in those)
    answers, _ = run_reader(folder, [("/service-production/1899", {}), ("/service-production/5599", {})])
    assert all("Vi har ingen tall for hva tjenestene koster" in json.dumps(a, ensure_ascii=False) and "body" not in a for a in answers)


def test_the_plain_pages_have_the_figures(built):
    _, folder, _ = built
    country, kommune = ((folder / "les" / p).read_text("utf-8") for p in ("drift.html", "kommune/1820.html"))
    assert "Hva det koster å drive tjenestene" in country and "Byggesak, deling og seksjonering" in country and "ikke en innsparing" in country
    assert 'id="drift"' in kommune and "../drift.html" in kommune
    # what belongs to a service is the project's own unreviewed list: the mark stands at the figures, not only in the footer
    heading, table = kommune.split('id="drift">', 1)[1].split("</h2>", 1)
    assert "[Ikke validert]" in heading and all("[Ikke validert]" in t.split("<caption>", 1)[1].split("</caption>", 1)[0] for t in (country, table))


@needs_node
def test_the_page_points_an_assistant_to_the_plain_page_with_the_same_figures(built):
    _, folder, _ = built
    share = (PAGE.parent / "share.js").read_text("utf-8")
    script = """const document = { getElementById: () => ({}) }, location = { origin: "", pathname: "/" }, view = { querySelector: () => null };\n""" + share[
        share.index("const PLAIN_LISTS"):share.index("// The document a section's page")] + """
console.log(JSON.stringify(["#produksjon/alle", "#produksjon/1820"].map(h => plainAddress(h, null))));"""
    country, kommune = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert (country, kommune) == ("/les/drift.html", "/les/kommune/1820.html") and all((folder / a.lstrip("/")).is_file() for a in (country, kommune))


def test_the_source_line_names_every_table_behind_the_figures():
    assert not [t for s in rules.load_services() for t in rules.tables_of(s) if t.rsplit(":", 1)[-1] not in SSB]


def test_the_page_has_no_proposal_of_a_model_without_the_mark():
    """What could be automated is an assessment. It comes with the KI block and its sources (issue #572), never as the page's own words."""
    page = PAGE.read_text("utf-8")
    assert "Vår vurdering" not in page and "stedet å lete" not in page


# --- the page ------------------------------------------------------------------------------------------------------

def shown(built, function: str, *more) -> str:
    _, _, api = built
    return text(render(function, {"__args": [get(api, "/v1/service-production")["data"], *more]}))


@needs_node
def test_the_table_for_the_country_gives_cost_payout_count_and_the_middle_kommune(built):
    words = shown(built, "productionTable", None, None, "2025", "case")
    assert "Betalt ut" in words and "behandlede søknader" in words and "per søknad" in words and "SSB-tabell 12367" in words.replace("\n", "")


@needs_node
def test_a_place_outside_the_middle_half_is_said_and_few_cases_are_not_compared():
    service = {"spread": {"small": {"lower": 10, "median": 20, "upper": 30}}}
    line = {"kroner_per_unit": 31, "few_units": 0}
    for given, size, place in ((line, "small", "above"), ({**line, "kroner_per_unit": 9}, "small", "below"), ({**line, "kroner_per_unit": 30}, "small", "inside"),
                               ({**line, "few_units": 1}, "small", None), ({**line, "kroner_per_unit": None}, "small", None), (line, "large", None)):
        assert render("productionPlace", {"__args": [service, given, size]}) == place


def test_the_page_ranks_nothing_and_calls_no_lower_figure_a_saving():
    words = PAGE.read_text("utf-8").lower().replace("fri tid er ikke en innsparing", "").replace("called good, bad or a saving", "").replace("nothing is ranked", "")
    for word in ("innspar", "besparelse", "billigst", "dyrest", "rangert", "best", "verst", "sløs"):
        assert word not in words, word
    assert set(rules.PROBLEMS) == {p for p in rules.PROBLEMS if f"{p}:" in PAGE.read_text("utf-8")}
