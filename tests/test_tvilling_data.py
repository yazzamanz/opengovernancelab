"""The files behind /tvilling/ (issue #1153): what is read from the export, what a missing pack leads to, and the check that every file the page asks for is there."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from ogl_publish import outsidelinks, privacy, tvilling
from ogl_publish.portal import served
from ogl_publish.tvilling import bodies, check, kommuner, maps, marks, money, rules, texts
from ogl_publish.tvilling.common import Files, Source, TvillingError, day, key, last_written, models_of, tail
from ogl_publish.tvilling.pack import FILES, JOB_OF, PARTS, Pack
from ogl_publish.tvilling.supervisors import supervisors_in
from ogl_publish.tvilling.topics import duty_counts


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


def test_the_duties_of_a_kommune_are_counted_from_both_lists_and_the_page_is_told_which():
    """Issue #1264: /tvilling/ counted the first list only. The build keeps the lists apart, so the counts of a document are added;
    a section on the first list is never on the second ("more duties: no section is also a duty candidate")."""
    more = lambda found, by_model: {"found": found, "found_by_words": found - by_model, "found_by_a_model": by_model}  # noqa: E731
    ministries = {"duty_candidates": {"law:a": 35, "law:b": 2, "law:gone": 9},
                  "more_duties": {"law:a": more(18, 5), "law:c": more(4, 0), "law:d": more(0, 0), "law:gone": more(7, 7)}}
    rules = {"law:a": 0, "law:b": 1, "law:c": 2, "law:d": 3}
    assert duty_counts(ministries, rules) == ({0: 53, 1: 2, 2: 4}, [37, 22, 5])
    # A build without the second list counts the first, and says that the second was not there: not that it was empty.
    assert duty_counts({**ministries, "more_duties": None}, rules) == ({0: 35, 1: 2}, [37, None, None])
    assert duty_counts({"duty_candidates": None, "more_duties": None}, rules) == ({}, [0, None, None])


def test_a_ministry_has_its_own_running_costs_apart_from_its_agencies(tmp_path: Path):
    assert money.ministries(budget(tmp_path))["depadm"] == {"Arbeidsdepartementet": [1, 2, 2, 7, 16, "https://www.stortinget.no/a", [["601", "Etaten", 1, "Driftsutgifter", 5.0]]]}


def test_a_ministry_names_its_own_decision_and_the_largest_posts_besides_its_own(tmp_path: Path):
    """Issue #1310: the page linked one decision for all ministries, and called every post for running costs the agencies'."""
    line = {"chapter": "1600", "chapter_title": "Finansdepartementet", "post": 1, "post_title": "Driftsutgifter", "post_group": "operations", "ministry": "Finansdepartementet",
            "receiver": "state", "source": "stortinget", "source_url": "https://www.stortinget.no/fin", "before": 1, "now": 400_000_000}
    lines = [line, {**line, "chapter": "1633", "chapter_title": "Nettoordning, statlig betalt merverdiavgift", "source_url": "https://www.stortinget.no/other", "now": 14_500_000_000},
             {**line, "chapter": "2309", "chapter_title": "Tilfeldige utgifter", "now": 6_300_000_000}, {**line, "chapter": "1602", "chapter_title": "Finanstilsynet", "now": 500_000_000},
             {**line, "chapter": "1605", "chapter_title": "Direktoratet for forvaltning og økonomistyring", "post": 22, "post_title": "Fellesføringer", "now": 600_000_000},
             {**line, "chapter": "1610", "chapter_title": "Tolletaten", "now": None},
             {**line, "chapter": "1700", "chapter_title": "Forsvarsdepartementet", "ministry": "Forsvarsdepartementet", "source": "other", "now": 9},
             {**line, "chapter": "1650", "chapter_title": "Statsgjeld", "post": 89, "post_group": "other", "now": 99_000_000_000}]
    put(tmp_path / "data", "state_budget.json", {"spending_lines": lines, "income_lines": []})
    put(tmp_path / "data", "pyramid.json", {"ministries": ["Finansdepartementet"], "budget": {"amounts": [1]}, "nodes": []})
    said = money.ministries(Source(tmp_path))["depadm"]
    assert said["Finansdepartementet"][5] == "https://www.stortinget.no/fin"
    assert said["Finansdepartementet"][6] == [["1633", "Nettoordning, statlig betalt merverdiavgift", 1, "Driftsutgifter", 14500.0], ["2309", "Tilfeldige utgifter", 1, "Driftsutgifter", 6300.0],
                                              ["1605", "Direktoratet for forvaltning og økonomistyring", 22, "Fellesføringer", 600.0]]
    assert said["Forsvarsdepartementet"][5:] == [None, []], "a line that is not Stortinget's own gives no address"


def test_a_budget_line_is_counted_once_for_a_law(tmp_path: Path):
    # two ties to the same post: the sum has the line once, and each tie says what it is made of (issue #1309)
    assert money.paid_by_law(budget(tmp_path)) == {0: [[0.001, 0.002], [0, 0], [[0, "0600", None, [[1, None]], 1.0, 2.0, None, "", None]] * 2]}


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


# --- the new EU acts (issue #1307)

def test_an_eu_act_that_only_corrects_a_language_version_is_not_counted_and_each_act_says_if_a_decision_names_it(tmp_path: Path):
    put(tmp_path / "data", "twin_time.json", {"to": "2014-06-30"})
    put(tmp_path / "data", "pyramid.json", {"nodes": [{"id": "law:2000-01-01-1", "t": "law"}]})
    act = {"designation": "Forordning (EU) 2024/1", "adopted": "2024-01-10", "url": "https://eur-lex.europa.eu/a", "documents": ["law:2000-01-01-1"]}
    put(tmp_path / "data", "eu_changes.json", {"acts": [
        {**act, "subject": "correcting the Czech language version of Regulation (EU) 2022/720", "decisions": ["d"]},
        {**act, "subject": "correcting certain language versions of Implementing Regulation (EU) 2019/773", "decisions": []},
        {**act, "subject": "amending Regulation (EU) 2019/773", "decisions": ["d"]},
        {**act, "subject": "on the language versions to be used in procedures", "decisions": []}]})
    got = rules.eu_waiting(Source(tmp_path))
    assert [(e[1], e[5]) for e in got["eu"]] == [("amending Regulation (EU) 2019/773", 1), ("on the language versions to be used in procedures", 0)]
    assert got["euj"] == 1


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

def test_each_kommune_keeps_all_its_names_in_source_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # From https://forvaltningstvilling.no/data/kommune_spending.json on 29 December 2026.
    places = [
        ["0301", "Oslo - Oslove", 728714],
        ["1826", "Aarborte - Hattfjelldal", 1255],
        ["5540", "Gáivuotna - Kåfjord - Kaivuono", 1939],
        ["5601", "Alta", 22074],
        ["5612", "Guovdageaidnu - Kautokeino", 2886],
        ["5628", "Deatnu - Tana", 2806],
    ]
    put(tmp_path / "data", "kommune_spending.json", {"year": "2025", "residents_year": "2026", "functions": {}, "kommuner": places})
    for code, _, _ in places:
        put(tmp_path / "data", f"kommune/{code}.json", {})
    monkeypatch.setattr(kommuner, "_measures", lambda k, pack: ({}, {}))
    rows = kommuner.kom(kommuner.Kommuner(Source(tmp_path)), {})["rows"]
    assert [row[:2] for row in rows] == [row[:2] for row in places]


def test_the_last_year_of_a_period():
    assert [kommuner._last_year(p) for p in ("2025", "2022-2024", "2023/24-2025/26", "2071-2100", "mot slutten av århundret")] == ["2025", "2024", "2026", "2100", None]


def test_every_kostra_function_has_one_group():
    functions = [f for _, group in kommuner.USES for f in group]
    assert len(functions) == len(set(functions)) and kommuner.ADMINISTRATION not in functions


@pytest.mark.parametrize(("own", "said"), [({"robek": {"listed": True}}, True), ({"robek": {"listed": False}}, False), ({"robek": None}, None), ({}, None)])
def test_a_register_nobody_read_does_not_say_a_kommune_is_not_on_it(own: dict[str, Any], said: bool | None):
    assert kommuner.on_robek(own) is said


def test_the_robek_list_has_its_day_and_the_name_of_the_copy():
    register = {"as_of": "2026-10-09", "read_from": "A copy", "read_from_url": "https://copy.example", "register_url": "https://register.example", "listed": False}
    assert kommuner.robek_of({"robek": register}) == {"robek_on": "2026-10-09", "robek_from": ["A copy", "https://copy.example", "https://register.example"]}
    assert kommuner.robek_of({"robek": None}) == {"robek_on": None, "robek_from": None}


# --- the day a source was read

def test_a_publisher_has_a_day_only_when_every_input_has_one(tmp_path: Path):
    row = lambda name, day: {"input": name, "retrieved_at": day, "as_of": "2026-01-01"}  # noqa: E731
    put(tmp_path / "data", "build.json", {"provenance": {"a": [row("state_budget", "2026-12-28T10:00:00Z"), row("storting_law_cases", "2026-12-28"), row("storting_audits", "2026-12-26")],
                                                         "b": [row("storting_budget", "2026-12-27"), row("forms", None), row("form_links", "2026-12-28"), row("ssb_state_services", "2026-12-28")]}})
    assert tvilling.read_on(Source(tmp_path)) == {"dfo": "2026-12-28", "stortinget": "2026-12-26"}


# --- the pack

def test_without_a_pack_everything_it_brings_is_named_as_missing():
    missing = Pack(None).missing()
    assert len(missing) == len(FILES) + len(PARTS) and all(row["what"] and row["source"] and row["why"] is None for row in missing)
    assert {row["file"] for row in missing if row["file"]} == {*FILES, "lag-folk.json"}


def test_a_pack_is_copied_and_only_what_it_lacks_is_missing(tmp_path: Path):
    put(tmp_path / "pack", "pack.json", {"read_on": "2026-12-28", "sources": [{"id": "x"}], "parts": {"administration": {"0301": {"2020": 1}}}})
    put(tmp_path / "pack", "krets-03.json", {"0301": []})
    pack, files = Pack(tmp_path / "pack"), Files(tmp_path / "t")
    pack.copy(files, Source(tmp_path))
    assert list(files.written) == ["krets-03.json"] and "krets-*.json" not in {row["file"] for row in pack.missing()} and len(pack.missing()) == len(FILES) + len(PARTS) - 2


def test_a_missing_part_says_why_only_when_the_pack_does(tmp_path: Path):
    put(tmp_path, "pack.json", {"read_on": "2026-12-28", "not_read": [{"job": "cables", "why": "TimeoutError"}, {"job": "places", "why": "lag-bhg.json named somebody and was left out"}]})
    why = {row["file"]: row["why"] for row in Pack(tmp_path).missing()}
    assert (why["lag-kabel.json"], why["lag-bhg.json"], why["lag-skole.json"]) == ("not_read", "names_somebody", None)
    assert {why[file] for file in why if file not in ("lag-kabel.json", "lag-bhg.json")} == {None}, "a job with no line about it gives no reason, and one layer taken out says nothing of the others"
    said = (Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src" / "tilstand.js").read_text("utf-8")
    assert '  names_somebody: "Vi tok dette ut, fordi det kunne vise navn på privatpersoner.",' in said and "  not_read: " in said


def test_every_part_of_the_pack_has_the_job_that_brings_it():
    from datetime import date

    from tvilling_pack.__main__ import jobs
    assert set(JOB_OF) == {*FILES, *PARTS} and set(JOB_OF.values()) == set(jobs(None, date(2026, 12, 29)))  # type: ignore[arg-type]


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
    put(at, "om.json", {"missing": missing, "ai": marks.of(Source(tmp_path)), "read": []})
    put(at, "win.json", {"shard": {"l1": 0}, "per": 18, "forms": [{"pv": 20}], "tj": [], "demo": {}})
    put(at, "data.json", {"kom": {"rows": [["0301", "Oslo"]]}})
    (at / "index.html").write_text(page, "utf-8")
    return tmp_path


PAGE = 'fetch("data.json"); getF("t-" + n + ".json"); getF("skj-" + Math.floor(i / WD.per) + ".json"); getF("krets-" + f + ".json"); getF("oil.json"); saveFile(name + ".json")'


def test_the_check_names_every_file_that_is_not_there(tmp_path: Path):
    found = check.faults(folder(tmp_path, PAGE, []), tmp_path)
    assert [f.split(" asks for ")[1].split(",")[0] for f in found] == ["krets-03.json", "oil.json", "skj-1.json", "t-0.json"]


def test_the_check_refuses_a_suggestion_linked_to_an_address_of_the_portals_own(tmp_path: Path):
    """Issue #1312: «#departementer/…» opened /tvilling/ in a new tab, not the figure it names."""
    dist = folder(tmp_path, "", [])
    sources = [["SSB", "Tabell 1", "https://www.ssb.no/statbank/table/1"], ["Forvaltningstvilling Norge", "Regnestykke", "#departementer/X/brukere"]]
    put(dist / "tvilling", "six.json", {"dept": [{"n": "X", "k": [["Hva?", "2027", "Fordi.", [], sources]]}]})
    assert check.faults(dist, dist) == ["tvilling/six.json: X links «Hva?» to #departementer/X/brukere, which is not a whole address"]
    put(dist / "tvilling", "six.json", {"dept": [{"n": "X", "k": [["Hva?", "2027", "Fordi.", [], sources[:1]]]}]})
    assert check.faults(dist, dist) == []


def test_a_file_named_as_missing_is_no_fault_and_one_that_is_there_must_not_be_named(tmp_path: Path):
    dist = folder(tmp_path, PAGE, [{"file": "krets-*.json"}, {"file": "oil.json"}, {"file": None}])
    put(dist / "tvilling", "t-0.json", {})
    put(dist / "tvilling", "skj-1.json", [])
    assert check.faults(dist, dist) == []
    put(dist / "tvilling", "oil.json", {})
    assert check.faults(dist, dist) == ["tvilling/om.json says that oil.json is missing, and it is there"]


def test_a_new_family_of_files_is_not_let_through_unseen(tmp_path: Path):
    assert any("new-" in f for f in check.faults(folder(tmp_path, 'getF("new-" + n + ".json")', []), tmp_path))


def test_every_family_the_page_itself_asks_for_is_known(tmp_path: Path):
    """The page as it is joined, not a line written for the test: a fetch in a new part would else stop the first real publish (QA on PR 1266)."""
    page = served(Path(__file__).resolve().parents[1] / "site" / "tvilling")[0]
    assert {"../data/doc/", "../data/legal_sources/", "../data/outside_text/", "t-"} <= set(check.ASKED_WITH_A_PART.findall(page))
    assert [f for f in check.faults(folder(tmp_path, page, []), tmp_path) if "does not know" in f] == []


def test_the_files_behind_the_rows_are_asked_for_where_the_document_says_it_has_them(tmp_path: Path):
    page = " ".join(f'fetch("../data/{name}/" + id + ".json");' for name in ("doc", "legal_sources", "outside_text"))
    dist = folder(tmp_path, page, [])
    put(dist / "tvilling", "win.json", {"shard": {"l1": 0, "f2": 0, "f3": 0}, "per": 18, "forms": [], "tj": [], "demo": {}})
    put(dist / "data", "doc/law-1.json", {"legal_sources": ["circular_requirements"], "outside_texts": [{"characters": 0, "withheld": None}]})
    put(dist / "data", "doc/forskrift-2.json", {"legal_sources": ["bill_remarks"], "outside_texts": [{"characters": 5, "withheld": None}]})
    asked = lambda: [f.split(" asks for ")[1].split(",")[0] for f in check.faults(dist, dist)]  # noqa: E731
    assert asked() == ["../data/doc/forskrift-3.json", "../data/legal_sources/law-1.json", "../data/outside_text/forskrift-2.json"]
    for name in ("doc/forskrift-3", "legal_sources/law-1", "outside_text/forskrift-2"):
        put(dist / "data", f"{name}.json", {})
    assert asked() == []


def test_the_files_of_the_search_in_the_sections_are_the_ones_its_index_says(tmp_path: Path):
    dist = folder(tmp_path, 'fetch("../data/search/index.json"); fetch("../data/search/s-" + k + ".json");', [])
    put(dist / "data", "search/index.json", {"sections": 2001, "sections_per_file": 2000, "files": {"ba": "w-ba.json", "fo": None}})
    asked = lambda: [f.split(" asks for ")[1].split(",")[0] for f in check.faults(dist, dist) if "data/search" in f]  # noqa: E731
    assert asked() == ["../data/search/s-0.json", "../data/search/s-1.json", "../data/search/w-ba.json"]
    for name in ("s-0", "s-1", "w-ba"):
        put(dist / "data", f"search/{name}.json", {})
    assert asked() == []


def test_a_real_build_that_loses_a_file_the_page_rests_on_is_a_fault(tmp_path: Path):
    site = tmp_path / "site"
    (site / "src").mkdir(parents=True)
    (site / "src" / "kart.js").write_text("// a part that came before the page", "utf-8")
    put(tmp_path / "data", "documents.json", [[]] * check.REAL_BUILD)
    assert check.faults(tmp_path, site) == []  # the page is not in the repository yet
    (site / "src" / "page.html").write_text("<!doctype html>", "utf-8")
    assert "the build lacks" in check.faults(tmp_path, site)[0] and "pyramid.json" in check.faults(tmp_path, site)[0]
    put(tmp_path / "data", "documents.json", [[]])  # a small build, made for a test
    assert check.faults(tmp_path, site) == []
    for name in tvilling.NEEDED:
        put(tmp_path / "data", name, {})
    assert "not whole" in check.faults(tmp_path, site)[0]


# --- who wrote what (rule 4)

MARK = {"generated_by": {"model": "A", "version": "1"}, "written_on": "2026-12-20", "review_status": "unreviewed"}


def topics(tmp_path: Path, **more: Any) -> Path:
    put(tmp_path / "data", "topics.json", {"topics": [{"figures": [{"ask": {"high": MARK, "low": None}, **more}]}]})
    return tmp_path


def test_the_claims_beside_a_figure_keep_their_mark(tmp_path: Path):
    """QA, 28 December 2026: 78 of 93 figures lost it on the way to km.json."""
    said = marks.of(Source(topics(tmp_path)))
    (row,) = [r for r in said if r["file"] == "km.json"]
    assert row == {"file": "km.json", "part": "f.h", "from": "data/topics.json/topics[]/figures[]/ask/high", "generated_by": [{"model": "A", "version": "1"}], "written_on": "2026-12-20", "review_status": "unreviewed"}
    assert marks.faults(tmp_path / "data", {"ai": said, "read": []}) == []


def test_a_row_only_a_program_read_says_so(tmp_path: Path):
    put(tmp_path / "data", "pending_bills.json", {"bills": [{"review_status": "unreviewed", "title": "x"}]})
    assert {(r["file"], r["generated_by"][0]["model"]) for r in marks.of(Source(tmp_path)) if r["part"] == "bills"} == {("six.json", "program"), ("win.json", "program"), ("data.json", "program")}


def test_a_new_kind_of_marked_row_stops_the_check(tmp_path: Path):
    (found,) = marks.faults(topics(tmp_path, advice=MARK) / "data", {"ai": marks.of(Source(tmp_path)), "read": []})
    assert "data/topics.json/topics[]/figures[]/advice" in found


def test_a_part_om_json_forgets_stops_the_check(tmp_path: Path):
    said = marks.of(Source(topics(tmp_path)))
    for row in said:
        (found,) = marks.faults(tmp_path / "data", {"ai": [r for r in said if r is not row], "read": []})
        assert f"does not say who wrote {row['file']} {row['part']}" in found  # what the step itself reads out of the sources, too


@pytest.mark.parametrize("name", ["role_briefs.json", "forms.json", "new_folder/a.json"])
def test_marks_in_a_file_nobody_thought_of_are_found_once_it_is_read(tmp_path: Path, name: str):
    """QA's two mutants of 28 December 2026: a file AI wrote that the step begins to read, and a row that gets a mark in a file it reads already."""
    put(topics(tmp_path) / "data", name, {"rows": [MARK]})
    source = Source(tmp_path)
    said = {"ai": marks.of(source), "read": sorted(source.seen)}
    assert marks.faults(tmp_path / "data", said) == []  # it is not read, so none of its words are in /tvilling/
    list(source.each("new_folder")) if "/" in name else source.read(name)
    (found,) = marks.faults(tmp_path / "data", {**said, "read": sorted(source.seen)})
    assert name.split("/")[0] in found and "/rows[] is marked" in found


def test_the_names_of_the_marks_the_page_looks_up_stand():
    """The page finds the model and the day of a mark in ``om.json`` by these names."""
    assert {"data.json services", "six.json feil", "six.json lab.laws", "six.json sim.assumptions", "six.json sol", "win.json tj.app"} <= {part for parts in marks.PLACES.values() for part in parts}


def test_a_note_by_the_ai_that_checked_a_row_is_named(tmp_path: Path):
    put(tmp_path / "data", "service_types.json", [{"legal_basis": [{"fit_note": "x", "checked_by": {"model": "B", "version": "2"}}]}])
    assert [r["generated_by"] for r in marks.of(Source(tmp_path)) if (r["file"], r["part"]) == ("win.json", "tj.law")] == [[{"model": "B", "version": "2"}]]


def test_the_builds_own_account_of_its_tables_gives_days_and_no_words(tmp_path: Path):
    put(tmp_path / "data", "build.json", {"statements": {"accuracy": MARK}, "provenance": {"a": [{"input": "state_budget", "retrieved_at": "2026-12-28", "note": "words"}]}})
    source = Source(tmp_path)
    assert tvilling.read_on(source) == {"dfo": "2026-12-28"} and source.seen == set()
    assert marks.faults(tmp_path / "data", {"ai": marks.of(source), "read": sorted(source.seen)}) == []


def test_an_om_json_that_does_not_say_what_was_read_is_a_fault(tmp_path: Path):
    (found,) = marks.faults(tmp_path / "data", {"ai": marks.of(Source(tmp_path))})
    assert "which files of data/ were read" in found


# Where a file may be opened without ``Source.read``, how many times, and what is read there. One more is a line to look at, and to add here when it reads no words of ``data/``.
OPENED = {"common.py": 3,  # ``read``, ``each``, and ``days_read``, which lets only days out
          "marks.py": 2,  # looks for the marks
          "check.py": 6,  # what is written, how many laws there are, which files each document and the index of the search say there are, and the weights in the page
          "pack.py": 2,  # the pack, whose marks are in pack.json
          "texts.py": 2}  # the pages of the demos


def test_nothing_reads_data_past_the_note_of_what_was_read():
    """QA's third mutant: a file read without ``Source`` is not in ``read``, and no mark in it would be seen."""
    opens = re.compile(r"\bread_text\(|\bread_bytes\(|\bopen\(|\bjson\.load\(")
    found = {path.name: len(opens.findall(path.read_text("utf-8"))) for path in Path(marks.__file__).parent.glob("*.py")}
    assert {name: count for name, count in found.items() if count} == OPENED



def test_every_export_in_the_tests_is_looked_through_for_marks_without_a_place(tmp_path: Path):
    """``conftest.py`` does it. A field nobody thought of stops a publish, so it must stop the pull request that adds it."""
    from conftest import without_a_place

    from ogl_publish.export import export
    assert export.__name__ == "export" and export.__wrapped__.__module__ == "ogl_publish.export"
    put(tmp_path / "ministry", "a.json", {"issues": [{**MARK, "topics": [{"points": [{"facts": [{"retold": MARK}]}]}], "new": MARK}]})
    put(tmp_path, "form_links.json", [{"repeal": MARK}])
    assert without_a_place(tmp_path) == ["data/ministry/a.json /issues[]/new"]


# --- nobody named, and no wider door than needed (rule 3)

def test_a_case_worker_named_in_a_form_is_left_out_everywhere(tmp_path: Path):
    """The rule itself is ``people.without_people`` (issue #1160). The words are made up."""
    text = "Ta kontakt med vår saksbehandler: Kari Nordmann på 22 00 00 00"
    field = {"kind": "one", "label": text, "help": text, "options": [text], "saksbehandler": text, "fields": [{"kind": "notice", "help": text, "kontaktperson": text}]}
    form = {"title": text, "web_address": None, "definition_address": None, "retrieved_at": "2026-12-20", "field_count": 1, "pages": [{"title": text, "fields": [field]}], "forms": [], "services": [], "behandlet_av": text}
    put(tmp_path / "data" / "form_preview", "a.json", form)
    texts.write_form_pictures(Files(tmp_path / "t"), Source(tmp_path))
    path = tmp_path / "t" / "skj-0.json"
    out = path.read_text("utf-8")
    assert "Nordmann" not in out and "22 00" not in out and out.count("[navn utelatt]") == 6
    assert list(privacy.file_faults(path, "tvilling/skj-0.json")) == []
    path.write_text(json.dumps([{"p": [["Side", 0, [[0, text, None, 0, None, None]]]]}]), "utf-8")
    assert "names a person" in next(privacy.file_faults(path, "tvilling/skj-0.json"))  # and the check before a folder is published looks here too


def test_a_field_with_no_options_listed_is_not_a_field_without_options():
    assert texts._field({"kind": "one", "options": []})[4] == [] and texts._field({"kind": "short"})[4] is None


def test_only_the_purpose_of_a_form_may_give_a_mailbox(tmp_path: Path):
    row = ["Skjema", "Eier", 1, 1, 1, 1, "Papir", "Send til post@etat.no", "https://x", 0, None, None]
    path = tmp_path / "six.json"

    def faults(**content: Any) -> list[str]:
        path.write_text(json.dumps({"skjema": [row], **content}), "utf-8")
        return list(privacy.file_faults(path, "tvilling/six.json"))
    assert faults() == []
    assert faults(dept=[{"h": "kari@etat.no"}]) == faults(feil=[["kari@etat.no"]]) == faults(skjema=[["kari@etat.no", *row[1:]]]) == ["tvilling/six.json: holds an e-mail address"]


def test_an_address_that_stands_only_in_tvilling_is_on_the_list_the_link_check_reads(tmp_path: Path):
    for name, content in {"data/a.json": {"web_address": "https://known.example/"}, "tvilling/oil.json": {"f": [["Troll", "https://new.example/field", "https://known.example/", "https://lovdata.no/lov/1", "https://forvaltningstvilling.no/demo/a/"]]}}.items():
        path = tmp_path / name
        path.parent.mkdir()
        path.write_text(json.dumps(content), "utf-8")
    links = outsidelinks.collect(tmp_path)
    assert {url: link.places for url, link in links.items()} == {"https://known.example/": 1, "https://new.example/field": 1}
    assert links["https://new.example/field"].carried_by == [{"file": "tvilling/oil.json", "field": "f", "id": None, "page": None}]


def test_the_answers_of_the_links_are_read_from_all_their_parts(tmp_path: Path):
    """The export writes them in parts (issue #1056)."""
    rows = [{"url": "https://a.example/skjema", "verdict": "dead", "final_url": None}, {"url": "https://b.example/skjema", "verdict": "moved_home", "final_url": "https://b.example/"}, {"url": "https://c.example/skjema", "verdict": "ok", "final_url": "https://c.example/skjema"}]
    parts, written = outsidelinks.in_parts(rows, outsidelinks.STATUS_PARTS)
    put(tmp_path, outsidelinks.STATUS_FILE, parts)
    for name, content in written.items():
        put(tmp_path, name, json.loads(content))
    forms = [{"web_address": row["url"]} for row in rows]
    assert bodies._form_links(Source(tmp_path), forms) == {"https://a.example/skjema": "d", "https://b.example/skjema": "h"}
    (tmp_path / outsidelinks.STATUS_FILE).unlink()
    assert bodies._form_links(Source(tmp_path), forms) == {}


def test_a_bill_names_its_committee_says_when_there_is_none_and_when_it_was_not_read(tmp_path: Path):
    """Issue #1364: the last place of a bill's row in six.json."""
    from ogl_publish.tvilling import lists

    source = Source(tmp_path)
    assert lists._committee_read(source) is False   # no bills at all
    put(tmp_path / "data", "pending_bills.json", {"committee_read": True, "bills": []})
    read = lists._committee_read(source)
    assert read is True
    assert [lists._committee(b, read) for b in ({"committee": "Finanskomiteen"}, {"committee": None})] == ["Finanskomiteen", ""]
    put(tmp_path / "data", "pending_bills.json", {"bills": []})   # an older build: the committee was not read, so nothing is said of it
    assert lists._committee({"committee": None}, lists._committee_read(source)) is None


@pytest.mark.parametrize("read, committees, shown", [(True, ["Finanskomiteen", None], ["Finanskomiteen", ""]), (False, ["Finanskomiteen", None], [None, None])])
def test_the_bill_rows_six_json_gets_end_with_the_committee(tmp_path: Path, read: bool, committees: list, shown: list):
    """Issue #1364: the row write_six writes, place 6: the name, "" when Stortinget names none, null when the build did not read it."""
    from ogl_publish.tvilling import lists

    bill = {"title": "Lov", "reference": "Prop. 1 L", "events": [{"code": "FREMMET", "date": "2026-12-01", "step": "Lovforslag"}], "may_concern_kommuner": False, "url": "https://www.stortinget.no/x", "state": "in_storting"}
    put(tmp_path / "data", "pending_bills.json", {"committee_read": read, "bills": [{**bill, "committee": c} for c in committees]})
    rows = lists._bill_rows(Source(tmp_path))
    assert [r[6] for r in rows] == shown and all(len(r) == 7 for r in rows)
    assert rows[0][:6] == ["Lov", "Prop. 1 L", [["FREMMET", "2026-12-01", "Lovforslag"]], False, "https://www.stortinget.no/x", "in_storting"]
    assert "bills = _bill_rows(source)" in Path(lists.__file__).read_text("utf-8")   # the rows write_six writes are these


def test_the_first_list_of_duties_has_its_place(tmp_path: Path):
    """QA's gate on 3133e98: krav.json p began to read data/duties.json (#1359), whose rows a program found and nobody has reviewed."""
    put(tmp_path / "data", "duties.json", [{"id": "d1", "method": "rules", "review_status": "unreviewed"}])
    source = Source(tmp_path)
    source.read("duties.json")
    said = {"ai": marks.of(source), "read": sorted(source.seen)}
    assert marks.faults(tmp_path / "data", said) == []
    assert [(r["file"], r["part"], r["generated_by"]) for r in said["ai"] if r["from"] == "data/duties.json[]"] == [("krav.json", "p", [marks.PROGRAM])]


def test_the_ties_of_the_grant_changes_have_their_place(tmp_path: Path):
    """Issue #1269: a tie in data/state_demands.json carries the model that made it, and krav.json g.r takes its words."""
    tie = {"tie": "none", "why_nb": "Ordene nevner ingen plikt.", "generated_by": {"model": "Claude Opus", "version": "5.5"}, "review_status": "unreviewed", "written_on": "2026-12-31"}
    put(tmp_path / "data", "state_demands.json", {"demands": [], "grant_changes": [{"year": 2027, "ordinal": 1, "words": "Noe", "kommuner": 1, "tie": tie}]})
    source = Source(tmp_path)
    source.read("state_demands.json")
    said = {"ai": marks.of(source), "read": sorted(source.seen)}
    assert marks.faults(tmp_path / "data", said) == []
    assert [(r["file"], r["part"]) for r in said["ai"] if r["from"] == "data/state_demands.json/grant_changes[]/tie"] == [("krav.json", "g.r")]
