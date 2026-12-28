"""The files behind /tvilling/ (issue #1153): what is read from the export, what a missing pack leads to, and the check that every file the page asks for is there."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from ogl_publish import tvilling
from ogl_publish.tvilling import bodies, check, kommuner, maps, money, rules
from ogl_publish.tvilling.common import Files, Source, TvillingError, day, key, last_written, models_of, tail
from ogl_publish.tvilling.pack import FILES, PARTS, Pack
from ogl_publish.tvilling.supervisors import supervisors_in


def put(folder: Path, name: str, value: Any) -> None:
    (folder / name).parent.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(json.dumps(value), "utf-8")


def section(text: str, status: str = "in_force") -> dict[str, Any]:
    return {"id": "section:2000-01-01-1:paragraf-1", "number": "1", "status": status, "text": text}


# --- small things every file rests on

def test_ids_and_days():
    assert key("law:1997-06-13-55") == "l1997-06-13-55" and key("forskrift:2004-06-01-931") == "f2004-06-01-931"
    assert tail("section:1957-06-28-16:kapittel-1-paragraf-3") == "kapittel-1-paragraf-3" and tail(None) is None
    assert (day("2014-01-01"), day("2013-12-31"), day("2015-01-01")) == (0, -1, 365)


def test_models_and_dates_are_found_wherever_they_stand():
    rows = [{"generated_by": {"model": "A", "version": "1"}, "written_on": "2026-01-01"}, {"ways": [{"generated_by": [{"model": "B", "version": "2"}], "written_on": "2026-02-01"}]}]
    assert models_of(rows) == [{"model": "A", "version": "1"}, {"model": "B", "version": "2"}] and last_written(rows) == "2026-02-01"


def test_no_file_is_larger_than_the_limit(tmp_path: Path):
    files = Files(tmp_path / "t")
    with pytest.raises(TvillingError, match="the limit is"):
        files.put("large.json", b" " * (5 * 1024 * 1024 + 1))
    assert not (tmp_path / "t" / "large.json").exists()


# --- who supervises

@pytest.mark.parametrize(("text", "bodies_named"), [
    ("Statsforvalteren fører tilsyn med at kommunen følger loven.", ["Statsforvalteren"]),
    ("Mattilsynet og Fiskeridirektoratet fører tilsyn med anleggene.", ["Mattilsynet", "Fiskeridirektoratet"]),
    ("Tilsynet etter denne loven føres av Arbeidstilsynet.", ["Arbeidstilsynet"]),
])
def test_the_body_beside_the_verb_supervises(text: str, bodies_named: list[str]):
    assert supervisors_in([section(text)])[0][0] == bodies_named


@pytest.mark.parametrize("text", [
    "Departementet bestemmer hvem som skal føre tilsyn med loven.",
    "Kongen fører tilsyn med loven.",
    "Mattilsynet kan gi forskrift om gebyr.",
])
def test_a_sentence_that_names_nobody_gives_nobody(text: str):
    assert supervisors_in([section(text)]) == []


def test_a_section_that_is_repealed_says_nothing():
    assert supervisors_in([section("Mattilsynet fører tilsyn med loven.", "repealed")]) == []


# --- complaints

@pytest.mark.parametrize(("text", "body", "given_on"), [
    ("Statsforvalteren.", "Statsforvalteren", False),
    ("Kommunestyret, eller en klagenemnd det har valgt.", "Kommunens egen klagenemnd", False),
    ("Kommunestyret eller fylkestinget.", "Klagenemnd i kommunen eller fylket", False),
    ("Departementet. Det kan ha gitt oppgaven videre til et annet organ.", "Et annet organ", True),
])
def test_complaint_body(text: str, body: str, given_on: bool):
    assert bodies.complaint_body(text) == (body, given_on)


# --- money

def budget(tmp_path: Path) -> Source:
    line = {"chapter": "600", "chapter_title": "Arbeidsdepartementet", "post": 1, "post_title": "Driftsutgifter", "post_group": "operations", "ministry": "Arbeidsdepartementet",
            "receiver": "state", "source": "stortinget", "source_url": "https://www.stortinget.no/a", "before": 1_000_000, "now": 2_000_000}
    put(tmp_path / "data", "state_budget.json", {"spending_lines": [line, {**line, "chapter": "601", "chapter_title": "Etaten", "now": 5_000_000}, {**line, "post": 70, "post_group": "transfers_to_others", "now": 9_000_000}],
                                                 "income_lines": []})
    put(tmp_path / "data", "pyramid.json", {"ministries": ["Arbeidsdepartementet"], "budget": {"amounts": [16_000_000]}, "nodes": [{"id": "law:2000-01-01-1", "t": "law"}]})
    tie = {"side": "spending", "document_id": "law:2000-01-01-1", "budget_chapter": "0600", "posts": [{"post": 1}]}
    put(tmp_path / "data", "budget_ties.json", [tie, tie])
    return Source(tmp_path)


def test_a_ministry_has_its_own_running_costs_apart_from_its_agencies(tmp_path: Path):
    assert money.ministries(budget(tmp_path))["depadm"] == {"Arbeidsdepartementet": [1, 2, 2, 7, 16]}


def test_a_budget_line_is_counted_once_for_a_law(tmp_path: Path):
    assert money.paid_by_law(budget(tmp_path)) == {0: [[0.001, 0.002], [0, 0]]}


def test_the_budget_lines_name_stortingets_decision(tmp_path: Path):
    source = budget(tmp_path)
    money.write_lines(Files(tmp_path / "t"), source)
    said = json.loads((tmp_path / "t" / "budsjett.json").read_text("utf-8"))
    assert said["u"] == ["https://www.stortinget.no/a"] and said["g"]["outstate"][1] == [[0, 2.0]]
    assert [(row[0], row[3]) for row in said["g"]["outstate"][0]] == [("600", 11.0), ("601", 5.0)]


# --- the stack of laws

def test_a_law_without_text_is_not_a_law_of_no_length(tmp_path: Path):
    put(tmp_path / "data", "twin_time.json", {"to": "2014-06-30"})
    put(tmp_path / "data", "pyramid.json", {"nodes": [{"id": "law:2000-01-01-1", "t": "law"}]})
    day_2014 = 4750  # after 31 December 2013, counted from 2001
    put(tmp_path / "data", "law_stack.json", {"laws": [["law:2000-01-01-1", "A", 0, None, [["1", None, 0, 100, day_2014, 150], ["2", day_2014, 0, 40]]], ["law:x", "B", 0, None, []], ["law:y", "C", 9999, None, []]]})
    assert rules.stack(Source(tmp_path)) == [[0, "A", [140, 150], [2, 1]], [-1, "B", [-1, -1], [0, 0]]]


# --- the map

def test_utm_on_the_middle_line_of_the_zone_and_the_same_on_both_sides():
    """On 15 degrees east the easting is 500 000, and the northing is the length of the meridian from the equator (6 654 072.8 m to 60 degrees on GRS80) times 0.9996."""
    assert maps.utm33(15.0, 60.0) == (500_000, 6_651_411)
    west, east = maps.utm33(11.0, 60.0), maps.utm33(19.0, 60.0)
    assert west[1] == east[1] and west[0] + east[0] == 1_000_000


def test_the_map_is_drawn_without_the_hazard_map_and_not_without_the_borders(tmp_path: Path):
    source, files = Source(tmp_path), Files(tmp_path / "t")
    assert maps.write_map(files, source, {}) is False and not (tmp_path / "t" / "map.json").exists()
    put(tmp_path / "data", "kommunegrenser.json", {"kommuner": {"0301": [[107000, 599000, 108000, 599000, 108000, 600000, 107000, 599000]]}})
    assert maps.write_map(files, source, {}) is True
    said = json.loads((tmp_path / "t" / "map.json").read_text("utf-8"))
    assert said["files"] == [] and said["read"] is None and len(said["k"]["0301"][0]) == 8 and said["land"] == said["k"]["0301"]


# --- kommuner

def test_the_last_year_of_a_period():
    assert [kommuner._last_year(p) for p in ("2025", "2022-2024", "2023/24-2025/26", "2071-2100", "mot slutten av århundret")] == ["2025", "2024", "2026", "2100", None]


def test_every_kostra_function_has_one_group():
    functions = [f for _, group in kommuner.USES for f in group]
    assert len(functions) == len(set(functions)) and kommuner.ADMINISTRATION not in functions


# --- the pack

def test_without_a_pack_everything_it_brings_is_named_as_missing():
    missing = Pack(None).missing()
    assert len(missing) == len(FILES) + len(PARTS) and all(row["what"] and row["source"] for row in missing)
    assert {row["file"] for row in missing if row["file"]} == {*FILES, "lag-folk.json"}


def test_a_pack_is_copied_and_only_what_it_lacks_is_missing(tmp_path: Path):
    put(tmp_path / "pack", "pack.json", {"read_on": "2026-12-28", "sources": [{"id": "x"}], "parts": {"administration": {"0301": {"2020": 1}}}})
    put(tmp_path / "pack", "krets-03.json", {"0301": []})
    pack, files = Pack(tmp_path / "pack"), Files(tmp_path / "t")
    pack.copy(files, Source(tmp_path))
    assert list(files.written) == ["krets-03.json"] and "krets-*.json" not in {row["file"] for row in pack.missing()} and len(pack.missing()) == len(FILES) + len(PARTS) - 2


@pytest.mark.parametrize(("name", "content"), [("strange.json", {}), ("pack.json", {"parts": {"strange": 1}})])
def test_a_pack_with_something_the_page_does_not_read_is_refused(tmp_path: Path, name: str, content: Any):
    put(tmp_path, "pack.json", {})
    put(tmp_path, name, content)
    with pytest.raises(TvillingError, match="does not read"):
        Pack(tmp_path)


def test_a_file_cut_short_stops_the_export(tmp_path: Path):
    put(tmp_path / "pack", "pack.json", {})
    (tmp_path / "pack" / "oil.json").write_text('{"f": [', "utf-8")
    with pytest.raises(ValueError):
        Pack(tmp_path / "pack").copy(Files(tmp_path / "t"), Source(tmp_path))


def test_a_small_build_gets_no_page_and_the_report_says_why(tmp_path: Path):
    (tmp_path / "data").mkdir()
    said = tvilling.write(tmp_path, tmp_path, tmp_path)
    assert "pyramid.json" in said["left_out"] and not (tmp_path / "tvilling").exists()


# --- the check before a folder is published

def folder(tmp_path: Path, page: str, missing: list[dict[str, Any]]) -> Path:
    at = tmp_path / "tvilling"
    put(at, "om.json", {"missing": missing})
    put(at, "win.json", {"shard": {"l1": 0}, "per": 18, "forms": [{"pv": 20}], "tj": [], "demo": {}})
    put(at, "data.json", {"kom": {"rows": [["0301", "Oslo"]]}})
    (at / "index.html").write_text(page, "utf-8")
    return tmp_path


PAGE = 'fetch("data.json"); getF("t-" + n + ".json"); getF("skj-" + Math.floor(i / WD.per) + ".json"); getF("krets-" + f + ".json"); getF("oil.json"); saveFile(name + ".json")'


def test_the_check_names_every_file_that_is_not_there(tmp_path: Path):
    found = check.faults(folder(tmp_path, PAGE, []))
    assert [f.split(" asks for ")[1].split(",")[0] for f in found] == ["krets-03.json", "oil.json", "skj-1.json", "t-0.json"]


def test_a_file_named_as_missing_is_no_fault_and_one_that_is_there_must_not_be_named(tmp_path: Path):
    dist = folder(tmp_path, PAGE, [{"file": "krets-*.json"}, {"file": "oil.json"}, {"file": None}])
    put(dist / "tvilling", "t-0.json", {})
    put(dist / "tvilling", "skj-1.json", [])
    assert check.faults(dist) == []
    put(dist / "tvilling", "oil.json", {})
    assert check.faults(dist) == ["tvilling/om.json says that oil.json is missing, and it is there"]


def test_a_new_family_of_files_is_not_let_through_unseen(tmp_path: Path):
    assert any("new-" in f for f in check.faults(folder(tmp_path, 'getF("new-" + n + ".json")', [])))


def test_a_real_build_without_the_page_is_a_fault_and_a_small_one_is_not(tmp_path: Path):
    assert check.faults(tmp_path) == []
    for name in tvilling.NEEDED:
        put(tmp_path / "data", name, {})
    assert "not whole" in check.faults(tmp_path)[0]
