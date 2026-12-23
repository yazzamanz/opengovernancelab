"""The whole country's spending per KOSTRA function, set next to the service types (issue #191, step 1). No network."""

from __future__ import annotations

import json
from pathlib import Path

from ogl_publish.build import Input
from ogl_publish.steps import kostrafunctions
from ssb_pxweb import accounts
from ssb_pxweb.__main__ import TOTALS_FILE, TOTALS_MANIFEST, run_function_totals
from test_publish import SSB, TYPE, make_build

FUNCTIONS = {"201": "Førskole", "202": "Grunnskole", "301": "Plansaksbehandling", "304": "Bygge- og delesaksbehandling", "FGK7": "Barnehage"}


FYLKE_FUNCTIONS = {"510": "Skolelokaler", "570": "Fagopplæring i arbeidslivet", "FG1": "Videregående opplæring"}


def answer(url):
    """What SSB answers: the kommuner's table, or the fylkeskommuner's."""
    return dataset(FYLKE_FUNCTIONS, table="12368", region=("KOKfylkesregion0000", "EAFK")) if "/12368/" in url else dataset()


def dataset(functions=FUNCTIONS, year="2025", table="12367", region=("KOKkommuneregion0000", "EAK")):
    """A JSON-stat2 answer as SSB gives it: region, scope, function, art, contents, year; the last varies fastest."""
    codes = list(functions)
    values, status = [], {}
    for i, code in enumerate(codes):
        for j, art in enumerate(("AGD2", "AGD10")):
            if code == "304":       # a function with no figure that year: SSB marks it "." and gives no value
                values.append(None)
                status[str(i * 2 + j)] = "."
            else:
                values.append((i + 1) * 1000 + j)
    dimension = {
        region[0]: {"category": {"index": {region[1]: 0}, "label": {region[1]: "Landet"}}},
        "KOKregnskapsomfa0000": {"category": {"index": {"A": 0}}},
        "KOKfunksjon0000": {"category": {"index": {c: n for n, c in enumerate(codes)}, "label": dict(functions)}},
        "KOKart0000": {"category": {"index": {"AGD2": 0, "AGD10": 1}}},
        "ContentsCode": {"category": {"index": {"KOSbelop0000": 0}}},
        "Tid": {"category": {"index": {year: 0}}},
    }
    return {"class": "dataset", "label": f"{table}: Detaljerte regnskapstall", "updated": "2026-06-15T06:00:00Z",
            "id": list(dimension), "size": [1, 1, len(codes), 2, 1, 1], "dimension": dimension, "value": values, "status": status}


def test_the_connector_writes_one_record_per_function_and_keeps_ssbs_marks(tmp_path, monkeypatch):
    monkeypatch.setattr("ssb_pxweb.__main__.FEWEST_FUNCTIONS", 3)
    asked = []
    manifest = run_function_totals(tmp_path, "2026-12-21T12:00:00Z", lambda url: asked.append(url) or answer(url))
    assert manifest["ok"] and manifest["records"] == len(FUNCTIONS) + len(FYLKE_FUNCTIONS) and manifest["year"] == "2025"
    assert "valueCodes%5BKOKkommuneregion0000%5D=EAK" in asked[0] and "top%281%29" in asked[0]
    records = {r["function"]: r for r in map(json.loads, (tmp_path / TOTALS_FILE).read_text("utf-8").splitlines())}
    assert (records["201"]["net_operating_expenditure"], records["201"]["gross_operating_expenditure"]) == (1000, 1001)
    # the fylkeskommuner have a table of their own, and each record says which it is from
    assert (records["570"]["id"], records["570"]["table"]) == ("ssb:12368:EAFK:2025:570", "12368") and records["201"]["table"] == "12367"
    # a cell without a figure is empty with SSB's mark, never zero
    assert records["304"]["net_operating_expenditure"] is None and records["304"]["marks"] == {"net_operating_expenditure": ".", "gross_operating_expenditure": "."}
    assert records["201"]["id"] == "ssb:12367:EAK:2025:201" and records["201"]["provenance"]["table_updated"] == "2026-06-15T06:00:00Z"
    assert json.loads((tmp_path / TOTALS_MANIFEST).read_text("utf-8"))["outputs"][TOTALS_FILE]["bytes"] > 0


def test_the_connector_fails_a_table_that_was_not_read_whole(tmp_path):
    manifest = run_function_totals(tmp_path, "2026-12-21T12:00:00Z", answer)
    assert not manifest["ok"] and manifest["failures"] == ["too_few_functions"]


def test_the_query_asks_for_every_function_of_the_whole_country():
    assert accounts.TOTALS_SELECT["KOKfunksjon0000"] == "*" and accounts.TOTALS_SELECT["KOKkommuneregion0000"] == ["EAK"]


def _with_totals(tmp_path: Path, records: list[dict]):
    build = make_build(tmp_path)
    path = tmp_path / "totals.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), "utf-8")
    build.inputs.append(Input(name=kostrafunctions.INPUT, path=str(path), **SSB, content_sha256=kostrafunctions.records_sha256(path), sha256_covers=kostrafunctions.COVERS))
    build.input_sha256[kostrafunctions.INPUT] = kostrafunctions.records_sha256(path)
    kostrafunctions.run(build, {})
    return build


def test_the_build_sets_each_function_next_to_the_service_types_that_name_it(tmp_path, monkeypatch):
    monkeypatch.setattr(kostrafunctions, "FEWEST_ROWS", 3)
    records = accounts.function_totals(dataset(), "https://data.ssb.no/x", "2026-12-21T12:00:00Z")
    build = _with_totals(tmp_path, records)
    rows = {r["code"]: r for r in build.rows("kostra_function")}
    assert rows["201"]["kind"] == "function" and TYPE in rows["201"]["service_types"]   # the test's service type names function 201
    assert rows["301"]["service_types"] == []                                           # spent on, not described yet
    assert rows["FGK7"]["kind"] == "group" and rows["FGK7"]["service_types"] == []       # SSB's own sum is kept apart
    assert rows["304"]["net_operating_expenditure"] is None and rows["304"]["ssb_marks"]["net_operating_expenditure"] == "."
    assert all(c["passed"] for c in build.checks if c["check"].startswith("kostra functions")), [c for c in build.checks if not c["passed"]]
    notes = build.notes["kostra_functions"]
    assert notes["functions"] == 4 and notes["groups"] == 1 and notes["functions_with_a_service_type"] == 1
    # the sum is over functions only, never with SSB's groups: 201 (1000) + 202 (2000) + 301 (3000); 304 has no figure
    assert notes["net_operating_expenditure_1000_kr"] == 6000 and notes["of_which_on_functions_with_a_service_type"] == 1000


def test_an_empty_figure_without_a_mark_or_a_second_year_stops_the_build(tmp_path, monkeypatch):
    monkeypatch.setattr(kostrafunctions, "FEWEST_ROWS", 3)
    records = accounts.function_totals(dataset(), "https://data.ssb.no/x", "2026-12-21T12:00:00Z")
    records[0] = {**records[0], "net_operating_expenditure": None, "marks": {}}
    records[1] = {**records[1], "year": "2024"}
    build = _with_totals(tmp_path, records)
    failed = {c["check"] for c in build.checks if not c["passed"]}
    assert {"kostra functions: a figure that is empty carries SSB's mark", "kostra functions: all figures are for one year"} <= failed


def test_the_build_says_the_day_each_file_of_ssbs_was_read(tmp_path):
    """Issue #547: the page shows it, since a build can use figures an earlier build read."""
    from ogl_publish.steps import kostrafunctions, kostraindicators, servicecosts
    totals, costs, none = (tmp_path / name for name in ("totals", "costs", "none"))
    totals.write_text('{"provenance": {"retrieved_at": "2026-12-11T10:00:00Z"}}\n', "utf-8")
    costs.write_text('{"source_details": [{"retrieved_at": "2026-12-23T10:00:00Z"}, {"retrieved_at": "2026-12-12T10:00:00Z"}, {}]}\n{}\n', "utf-8")
    none.write_text("{}\n", "utf-8")
    assert (kostrafunctions.read_on(totals), kostraindicators.read_on(totals), servicecosts.read_on(costs)) == ("2026-12-11", "2026-12-11", "2026-12-12")
    assert kostrafunctions.read_on(none) is None is servicecosts.read_on(none)
    source = (Path(kostrafunctions.__file__).parents[1] / "__main__.py").read_text("utf-8")
    for call in ("servicecosts.read_on(args.kommune_costs)", "kostrafunctions.read_on(args.kostra_functions)", "kostraindicators.read_on(args.kostra_indicators)"):
        assert f"retrieved_at={call}" in source
