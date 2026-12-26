"""The whole country's spending per KOSTRA function, set next to the service types (issue #191, step 1). No network."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from ogl_publish.build import Input
from ogl_publish.steps import kostrafunctions
from ogl_ontology.services import read_drafts
from public_services.http import SourceError
from ssb_pxweb import accounts, counts
from ssb_pxweb.__main__ import TOTALS_FILE, TOTALS_MANIFEST, run_function_totals
from test_publish import SSB, TIES, TYPE, make_build

COMMITTED = Path(__file__).resolve().parents[1] / "core" / "publish" / "drafts" / "service_count_ties.jsonl"

FUNCTIONS = {"201": "Førskole", "202": "Grunnskole", "301": "Plansaksbehandling", "304": "Bygge- og delesaksbehandling", "FGK7": "Barnehage"}


FYLKE_FUNCTIONS = {"510": "Skolelokaler", "570": "Fagopplæring i arbeidslivet", "FG1": "Videregående opplæring"}


def one_cell(url, value=49337, mark=None):
    """What SSB answers when one cell is asked for: every variable of the address with its one code."""
    table = urlsplit(url).path.split("/")[-2]
    asked = {k[len("valueCodes["):-1]: v[0] for k, v in parse_qs(urlsplit(url).query).items() if k.startswith("valueCodes[")}
    asked["Tid"] = "2025"
    dimension = {name: {"category": {"index": {code: 0}, "label": {code: "Lærlinger (antall)" if name == "ContentsCode" else code}}} for name, code in asked.items()}
    return {"class": "dataset", "label": f"{table}: Nøkkeltall", "updated": "2026-06-15T06:00:00Z", "id": list(dimension), "size": [1] * len(dimension),
            "dimension": dimension, "value": [value], "status": {"0": mark} if mark else {}}


def answer(url):
    """What SSB answers: the kommuner's table, the fylkeskommuner's, or one count."""
    if "/12367/" not in url and "/12368/" not in url:
        return one_cell(url)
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
    lines = [json.loads(line) for line in (tmp_path / TOTALS_FILE).read_text("utf-8").splitlines()]
    taken_apart = [r for r in lines if r.get("type") == "function_breakdown"]   # tests/test_kostra_parts.py
    assert manifest["ok"] and manifest["records"] == len(lines) == len(FUNCTIONS) + len(FYLKE_FUNCTIONS) + len(counts.COUNTS) + len(taken_apart) and manifest["year"] == "2025"
    assert "valueCodes%5BKOKkommuneregion0000%5D=EAK" in asked[0] and "top%281%29" in asked[0]
    records = {r["function"]: r for r in map(json.loads, (tmp_path / TOTALS_FILE).read_text("utf-8").splitlines()) if "function" in r and "type" not in r}
    assert (records["201"]["net_operating_expenditure"], records["201"]["gross_operating_expenditure"]) == (1000, 1001)
    # the fylkeskommuner have a table of their own, and each record says which it is from
    assert (records["570"]["id"], records["570"]["table"]) == ("ssb:12368:EAFK:2025:570", "12368") and records["201"]["table"] == "12367"
    # a cell without a figure is empty with SSB's mark, never zero
    assert records["304"]["net_operating_expenditure"] is None and records["304"]["marks"] == {"net_operating_expenditure": ".", "gross_operating_expenditure": "."}
    assert records["201"]["id"] == "ssb:12367:EAK:2025:201" and records["201"]["provenance"]["table_updated"] == "2026-06-15T06:00:00Z"
    assert json.loads((tmp_path / TOTALS_MANIFEST).read_text("utf-8"))["outputs"][TOTALS_FILE]["bytes"] > 0


def test_the_connector_fails_a_table_that_was_not_read_whole(tmp_path):
    manifest = run_function_totals(tmp_path, "2026-12-21T12:00:00Z", answer)
    assert not manifest["ok"] and manifest["failures"] == ["too_few_functions", "too_few_functions_broken_down"]


def test_the_query_asks_for_every_function_of_the_whole_country():
    assert accounts.TOTALS_SELECT["KOKfunksjon0000"] == "*" and accounts.TOTALS_SELECT["KOKkommuneregion0000"] == ["EAK"]


def _with_totals(tmp_path: Path, records: list[dict], ties: list[dict] | None = None):
    build = make_build(tmp_path, drafts=[*TIES, *(ties or [])])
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


# --- how many a service reaches ---------------------------------------------------------------------------------

LEARNERS = {"laerlinger": counts.COUNTS["laerlinger"]}


def test_a_count_is_one_cell_with_ssbs_table_label_and_year():
    (record,) = counts.read("2026-12-22T12:00:00Z", one_cell, LEARNERS)
    assert (record["id"], record["type"], record["table"], record["year"], record["count"], record["mark"]) == ("ssb:count:laerlinger", "service_count", "12609", "2025", 49337, None)
    assert record["contents_label"] == "Lærlinger (antall)" and record["cell"] == {"KOKfylkesregion0000": "EAFK"}
    (empty,) = counts.read("2026-12-22T12:00:00Z", lambda url: one_cell(url, None, ".."), LEARNERS)
    assert empty["count"] is None and empty["mark"] == ".."


def test_a_count_that_is_a_part_of_ssbs_figure_says_which_part():
    """SSB calls the users of support contacts "Brukarar av omsorgstenester": without the part it reads as everyone who gets care."""
    (whole,), (part,) = (counts.read("2026-12-22T12:00:00Z", one_cell, {n: counts.COUNTS[n]}) for n in ("laerlinger", "stoettekontakt"))
    assert (whole["part_label"], part["part_label"]) == (None, "09")   # the test's answer has the code as the label


def test_an_answer_with_more_than_the_one_cell_is_refused():
    with pytest.raises(SourceError):
        counts.read("2026-12-22T12:00:00Z", lambda url: dataset(table="12609"), LEARNERS)


def test_every_count_that_is_read_is_tied_to_a_service_and_the_file_holds_no_figure():
    lines, known = [json.loads(line) for line in COMMITTED.read_text("utf-8").splitlines()], {t["id"] for t in read_drafts(COMMITTED.with_name("service_types.jsonl"))["service_types"]}
    assert kostrafunctions.tie_faults(lines, known) == []
    assert {line["count_id"] for line in lines} == {f"ssb:count:{name}" for name in counts.COUNTS}
    for change in ({"review_status": "accepted"}, {"generated_by": {"model": "x"}}, {"words": " "}, {"service_types": ["service_type:finnes-ikke"]}, {"count": 5}):
        assert [name for name, _ in kostrafunctions.tie_faults([{**lines[0], **change}], known)] == [lines[0]["id"]], change
    assert kostrafunctions.tie_faults([lines[0], lines[0]], known)


def test_the_build_ties_a_count_to_its_service_and_leaves_out_one_that_is_empty_or_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(kostrafunctions, "FEWEST_ROWS", 3)
    names = ["laerlinger", "sfo", "sosialhjelp", "fastlege"]
    lines = [{"id": f"count-{n}", "kind": "service_count_tie", "count_id": f"ssb:count:{n}", "words": "prøvende", "service_types": [TYPE], "written_on": "2026-12-22",
              "generated_by": {"model": "a model", "version": "1"}, "review_status": "unreviewed"} for n in names[:3]]
    figures = {"laerlinger": 49337, "sfo": 0, "sosialhjelp": None, "fastlege": 5}
    counted = [r for n in names for r in counts.read("2026-12-22T12:00:00Z", lambda url: one_cell(url, figures[n], None if figures[n] is not None else ":"), {n: counts.COUNTS[n]})]
    build = _with_totals(tmp_path, accounts.function_totals(dataset(), "https://data.ssb.no/x", "2026-12-21T12:00:00Z") + counted, lines)
    (row,) = build.rows("service_count")
    assert (row["count"], row["words"], row["service_types"], row["ssb_table"], row["review_status"], row["generated_by"]) == (49337, "prøvende", [TYPE], "12609", "unreviewed", {"model": "a model", "version": "1"})
    assert build.notes["service_counts"]["read_and_left_out"] == ["ssb:count:fastlege", "ssb:count:sfo", "ssb:count:sosialhjelp"]
    assert all(c["passed"] for c in build.checks)
