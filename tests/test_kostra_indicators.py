"""KOSTRA figures beside the section each bears on: the connector's cells, the build tables, the route, the export and the page's reader
(issue #233, persona task P-2). The figures and the small law here are made up for the test. No network."""

from __future__ import annotations

import json
import re
from itertools import product
from pathlib import Path

import pytest

from ogl_publish import __main__ as cli
from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.build import BuildFailed, Input
from ogl_publish.export import export
from ogl_publish.steps import kostraindicators
from ogl_publish.store import load
from ssb_pxweb import indicators

from test_portal_reader import NODE, ROOT, run_reader
from test_publish import LAW, S1, S2, SSB, get, make_build

TIES = json.loads(kostraindicators.TIES_FILE.read_text("utf-8"))
A, B = "kostra_indicator:a", "kostra_indicator:b"
KOMMUNER = [("0301", "Oslo"), ("3101", "Halden"), ("3103", "Moss"), ("3105", "Sarpsborg")]


def tie(key: str, number: str, contents: str, **more) -> dict:
    return {"id": key, "document_id": LAW, "section_number": number, "table": "13124", "table_title": "Tabell", "contents": contents, "dimensions": {"D": "aialt"},
            "tie_basis": "label_names_the_section", **more}


def record(contents: str, code: str, name: str, figure: int | None, mark: str | None = None, year: str = "2025", part: str = "aialt") -> dict:
    return {"type": "table_observation", "id": f"{contents}:{part}:{code}", "table": "ssb:table:13124", "table_updated": "2026-06-15T06:00:00Z", "contents_code": contents,
            "contents_label": f"{contents} (antall)", "dimensions": {"D": part}, "dimension_labels": {"D": "I alt"}, "region_code": code, "region_name": name,
            "years": {year: figure}, "status": {year: mark} if mark else {}, "provenance": {"source_url": "https://data.ssb.no/x", "retrieved_at": "2026-12-22T12:00:00Z"}}


def records(contents: str = "X") -> list[dict]:
    given = [(5, None), (0, None), (None, "."), (None, "..")]
    return [record(contents, code, name, *cell) for (code, name), cell in zip(KOMMUNER, given)]


def with_indicators(tmp_path: Path, ties: list[dict], figures: list[dict], **stated):
    build = make_build(tmp_path)
    (tmp_path / "ties.json").write_text(json.dumps({**TIES, "ties": ties, **stated}), "utf-8")
    (tmp_path / "figures.jsonl").write_text("".join(json.dumps(r) + "\n" for r in figures), "utf-8")
    for name, file, terms in ((kostraindicators.TIES, "ties.json", dict(source="ties", licence="Apache-2.0", licence_verified=False, attribution="x")),
                              (kostraindicators.FIGURES, "figures.jsonl", SSB)):
        build.inputs.append(Input(name=name, path=str(tmp_path / file), **terms))
        build.input_sha256[name] = "0" * 64
    kostraindicators.run(build, {})
    return build


@pytest.fixture
def few(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(kostraindicators, "FEWEST_KOMMUNER", 4)


def number_of(section: str, tmp_path: Path) -> str:
    return next(r["number"] for r in make_build(tmp_path / "look").rows("section") if r["id"] == section)


# --- the curated ties --------------------------------------------------------------------------------------

def test_building_supervision_is_tied_to_its_section_and_every_tie_is_a_draft():
    assert TIES["review_status"] == "unreviewed" and set(TIES["tie_basis"]) == set(kostraindicators.TIE_BASES)
    of_section = [t for t in TIES["ties"] if (t["document_id"], t["section_number"]) == ("law:2008-06-27-71", "25-1")]
    assert {(t["table"], t["contents"]) for t in of_section} == {("13124", "KOStilsynbyggsak0027"), ("13124", "KOStilsynbyggsak0028")}
    assert len({t["id"] for t in TIES["ties"]}) == len(TIES["ties"])


def test_the_connector_fetches_every_cell_a_tie_names():
    fetched = {(table, contents, tuple(sorted(zip(spec["select"], codes)))) for table, spec in indicators.TABLES.items()
               for contents in spec["contents"] for codes in product(*spec["select"].values())}
    assert {(t["table"], t["contents"], tuple(sorted(t["dimensions"].items()))) for t in TIES["ties"]} <= fetched


def test_the_attribution_names_the_tables_the_ties_use():
    assert set(re.findall(r"\d{5}", cli.SSB_INDICATORS)) == {t["table"] for t in TIES["ties"]}


# --- the build ---------------------------------------------------------------------------------------------

def test_the_build_counts_zero_and_no_figure_apart_and_keeps_ssbs_marks(tmp_path: Path, few):
    other_part = [record("X", code, name, 99, part="nyebygg") for code, name in KOMMUNER]   # another cell of the same table is not read
    build = with_indicators(tmp_path, [tie(A, number_of(S1, tmp_path), "X")], records() + other_part)
    [row] = build.rows("section_kostra_indicator")
    assert (row["section_id"], row["table_number"], row["year"], row["contents_label"]) == (S1, "13124", "2025", "X (antall)")
    assert (row["kommuner"], row["kommuner_above_zero"], row["kommuner_zero"], row["kommuner_without_figure"]) == (4, 1, 1, 2)
    assert row["ssb_marks"] == {".": 1, "..": 1} and row["sum_over_kommuner"] == 5
    assert (row["link_class"], row["review_status"]) == ("curated", "unreviewed")
    one = {r["region_code"]: r for r in build.rows("section_kostra_indicator_kommune")}
    assert (one["3101"]["figure"], one["3101"]["ssb_mark"]) == (0, None) and (one["3103"]["figure"], one["3103"]["ssb_mark"]) == (None, ".")
    assert all(c["passed"] for c in build.checks if c["check"].startswith("kostra indicators")), build.checks
    assert build.input(kostraindicators.FIGURES).as_of == "2025"


def test_a_tie_whose_section_is_not_in_the_build_is_named_and_gives_no_row(tmp_path: Path, few):
    build = with_indicators(tmp_path, [tie(A, number_of(S1, tmp_path), "X"), tie(B, "999-9", "X")], records())
    assert [r["id"] for r in build.rows("section_kostra_indicator")] == [A]
    assert build.notes["kostra_indicators"]["ties_with_no_section_in_this_build"] == [B]
    build.write(tmp_path / "builds")


@pytest.mark.parametrize("wrong, says", [
    (dict(stated={"review_status": "accepted"}), "every tie is unreviewed"),
    (dict(tie={"tie_basis": "a guess"}), "every tie says what it rests on"),
    (dict(tie={"contents": "Y"}), "has its figures"),
    (dict(figures=records()[:3]), "at least 4 kommuner"),
    (dict(figures=[*records()[:3], record("X", "3105", "Sarpsborg", 1, year="2024")]), "for one year"),
    (dict(figures=[*records()[:3], record("X", "3105", "Sarpsborg", None)]), "a figure or SSB's mark"),
])
def test_what_does_not_hold_stops_the_build(tmp_path: Path, few, wrong, says):
    build = with_indicators(tmp_path, [{**tie(A, number_of(S1, tmp_path), "X"), **wrong.get("tie", {})}], wrong.get("figures", records()), **wrong.get("stated", {}))
    with pytest.raises(BuildFailed, match=says):
        build.write(tmp_path / "builds")


# --- the route, the export and the page's reader ------------------------------------------------------------

def test_the_route_gives_table_year_and_each_kommune_and_says_the_tie_is_not_checked(tmp_path: Path, few):
    number = number_of(S1, tmp_path)
    build = with_indicators(tmp_path, [tie(B, number, "Y", tie_basis="project_reading"), tie(A, number, "X")], records() + records("Y"))
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    body = get(api, f"/v1/sections/{S1}/kostra-indicators")
    assert [r["id"] for r in body["data"]] == [A, B]   # the one SSB's own label ties to the section comes first
    first = body["data"][0]
    assert (first["table_number"], first["year"], first["dimensions"]) == ("13124", "2025", {"D": {"code": "aialt", "label": "I alt"}})
    assert first["figures"] == [{"region_code": code, "region_name": name, "figure": f, "ssb_mark": m}
                                for (code, name), (f, m) in zip(KOMMUNER, [(5, None), (0, None), (None, "."), (None, "..")])]
    assert (body["statements"]["link_class"], body["statements"]["review_status"]) == ("curated", "unreviewed")
    assert all(c in NORWEGIAN for c in body["caveats"]) and any("Ikke validert" in c for c in body["caveats_nb"])
    assert any("does not say that a kommune meets the duty" in c for c in body["caveats"]) and any("never read as zero" in c for c in body["caveats"])
    assert {p["input"]: p["licence_verified"] for p in body["provenance"]} == {kostraindicators.TIES: False, kostraindicators.FIGURES: False}
    assert get(api, f"/v1/sections/{S2}/kostra-indicators")["data"] == []


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's reader")
def test_the_static_reader_gives_what_the_route_gives(tmp_path: Path, few):
    build = with_indicators(tmp_path, [tie(A, number_of(S1, tmp_path), "X")], records())
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist", ROOT / "site/portal")
    assert json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_section_kostra_indicators"] is True
    asked, api = [(f"/sections/{S1}/kostra-indicators", {}), (f"/sections/{S2}/kostra-indicators", {})], Api(database)
    for (route, _), answer in zip(asked, run_reader(tmp_path / "dist", asked)[0]):
        assert answer["ok"], answer
        theirs = get(api, "/v1" + route)
        assert all(answer["body"].get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements")), route


def test_a_build_without_the_table_says_so_and_writes_no_file(tmp_path: Path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    status, body = Api(database).answer("GET", f"/v1/sections/{S1}/kostra-indicators", "")
    assert status == 404 and "no KOSTRA indicators" in body["error"]["message"]
    export(database, tmp_path / "dist")
    assert not (tmp_path / "dist/data/section_kostra_indicators.json").exists()
    assert json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_section_kostra_indicators"] is False


# --- the nightly build --------------------------------------------------------------------------------------

def test_the_build_script_fetches_the_figures_before_the_build():
    script = (ROOT / "scripts/netlify_build.sh").read_text("utf-8")
    assert script.index("-m ssb_pxweb duty-indicators") < script.index("-m ogl_publish build") < script.index('--kostra-indicators "$SSBDIR/ssb_duty_indicators.jsonl"')
