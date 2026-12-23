"""The 40 requirements of KS/Menon 143/2026 and the script that looks them up in the graph (issue #232).

The fixture tests need only the file. The runner is tested on a hand-made graph with invented law text.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

from ogl_ontology.ids import resolve_legal_refs

ROOT = Path(__file__).parents[1]
LAB = ROOT / "core/ontology/lab"
_spec = importlib.util.spec_from_file_location("run_menon_requirements", LAB / "run_menon_requirements.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)

FIXTURE = json.loads(runner.FIXTURE.read_text("utf-8"))
ROWS = FIXTURE["requirements"]
CANDIDATES = json.loads((LAB / "report_requirements/menon2026_candidates.json").read_text("utf-8"))["candidates"]


def both(row):
    return [(row["as_written"], row["cites"])] + ([(row["table_3_6"]["as_written"], row["table_3_6"]["cites"])] if "table_3_6" in row else [])


# --- the fixture ----------------------------------------------------------------------------------------------

def test_forty_requirements_in_the_reports_own_groups():
    assert [r["number"] for r in ROWS] == list(range(1, 41))
    assert [r["id"] for r in ROWS] == [f"M26-T{n:02d}" for n in range(1, 41)]
    groups = Counter(r["group"] for r in ROWS)
    assert groups == {"law": 18, "regulation": 4, "circular_or_interpretation": 11, "grant_terms": 2, "agreement": 3,
                      "practice": 1, "unclear": 1}
    assert 40 - groups["law"] - groups["regulation"] == 18   # the report says so itself, p. 14


def test_report_counts_agree_with_the_text_of_the_report():
    """Page 14: 34 of the 40 measures come from one report, and six from two or more."""
    assert Counter(r["reports"] > 1 for r in ROWS) == {False: 34, True: 6}


def test_every_row_says_where_it_stands():
    for r in ROWS:
        assert r["measure"] and r["as_written"] and r["page"] in {52, 53, 54, 55} and f"p. {r['page']}" in r["where_in_report"], r["id"]


def test_source_and_ai_mark_are_stated():
    assert FIXTURE["address"].startswith("https://www.ks.no/") and FIXTURE["publisher"]
    assert FIXTURE["licence"]["claimed"] is None and FIXTURE["licence"]["verified"] is False
    assert FIXTURE["generated_by"]["model"] and FIXTURE["review_status"] == "unreviewed" and FIXTURE["reviewed_by"] is None


def test_every_part_is_quoted_from_the_basis_in_order():
    for row in ROWS:
        for text, cites in both(row):
            at = 0
            for cite in cites:
                assert cite["what"] in runner.KINDS, row["id"]
                found = text.find(cite["quote"], at)
                assert found >= 0, (row["id"], cite["quote"])
                at = found + len(cite["quote"])


def test_a_place_is_never_filled_in_for_the_report():
    """Each section, chapter and letter in a cite is in the words quoted; a range holds the numbers between its ends."""
    between = {"11-10", "18", "19"}
    for row in ROWS:
        for _, cites in both(row):
            for cite in cites:
                assert ("places" in cite) == (cite["what"] == "place"), row["id"]
                for place in cite.get("places", []):
                    number = place.get("section", place.get("chapter")).removeprefix("kap")
                    assert number in cite["quote"] or (number in between and ("til" in cite["quote"] or "–" in cite["quote"])), (row["id"], place)
                    assert "ledd" not in place or "ledd" in cite["quote"], row["id"]
                    assert "letter" not in place or f"bokstav {place['letter']}" in cite["quote"], row["id"]


def test_the_thirteen_candidates_are_the_same_measures():
    ours = {r["table_3_6"]["candidate"]: r["number"] for r in ROWS if "table_3_6" in r}
    assert ours == {c["id"]: c["measure_in_report"] for c in CANDIDATES}


# --- the citation reader on the 21 bases that name a place (issue #319) -----------------------------------------------

WITH_A_PLACE = [r for r in ROWS if any(c["what"] == "place" for c in r["cites"])]
FVL = ["1967-02-10", "2025-06-20-81"]     # two current laws are named forvaltningsloven, so the reader gives both (#253, #255)
UNREAD = {
    3: ["tilsynshjemlene i særlovgivningen"],
    10: ["samarbeidsmodellene"],
    24: ["Nasjonale faglige retningslinjer og veiledere"],
    28: ["Rundskriv R-35, kravet om enkeltvedtak"],
    31: ["Rundskriv R-35, tremånedersgrensen og gruppeforbudet"],
    32: ["Rundskriv R-35, forbudet mot vilkår"],
}


def test_twenty_one_bases_name_a_place():
    assert [r["number"] for r in WITH_A_PLACE] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 16, 17, 19, 21, 24, 28, 31, 32, 33]


@pytest.mark.parametrize("row", WITH_A_PLACE, ids=[r["id"] for r in WITH_A_PLACE])
def test_the_reader_gives_each_place_of_the_basis_and_the_words_it_did_not_read(row):
    wanted = [(c["document"], [runner.as_read(p) for p in c["places"]]) for c in row["cites"] if c["what"] == "place"]
    read = resolve_legal_refs(row["as_written"])
    got = [("law:1967-02-10-0" if r["candidates"] == FVL else r["law_graph_id"], [runner.as_read(p) for p in r["places"]]) for r in read["refs"]]
    assert got == wanted
    assert read["unread"] == UNREAD.get(row["number"], [])
    assert [r["status"] for r in read["refs"]].count("ambiguous_name") == (row["number"] in (4, 5, 7))
    alone = runner.reader_alone(row["as_written"], row["cites"], None, None)
    assert alone["result"] == {4: "none", 5: "none", 7: "some"}.get(row["number"], "all") and alone["not_in_the_basis"] == []


# --- the runner, on a hand-made graph ---------------------------------------------------------------------------

LAW, REG, OTHER = "law:2001-01-01-1", "forskrift:2002-02-02-2", "forskrift:2003-03-03-3"
NODES = [
    {"type": "law", "id": LAW, "title": "Lov om prøver (prøveloven)", "short_title": "Prøveloven", "dokid": "NL/lov/2001-01-01-1"},
    {"type": "forskrift", "id": REG, "title": "Forskrift om prøver"},
    {"type": "forskrift", "id": OTHER, "title": "Forskrift om rundskriv X-1"},
    {"type": "chapter", "id": "c1", "law_id": LAW, "number": "1", "parent_chapter_id": None},
    {"type": "chapter", "id": "c1a", "law_id": LAW, "number": "I", "parent_chapter_id": "c1"},
    {"type": "section", "id": "section:2001-01-01-1:p1", "law_id": LAW, "number": "1-1", "chapter_id": "c1", "status": "in_force"},
    {"type": "section", "id": "section:2001-01-01-1:p2", "law_id": LAW, "number": "1-2", "chapter_id": "c1a", "status": "in_force"},
    {"type": "section", "id": "section:2001-01-01-1:p3", "law_id": LAW, "number": "1-3", "chapter_id": "c1", "status": "repealed"},
    {"type": "section", "id": "section:2002-02-02-2:p1", "law_id": REG, "number": "1", "status": "in_force"},
    {"type": "paragraph", "id": "p1", "section_id": "section:2001-01-01-1:p1", "ordinal": 1, "kind": "ledd", "text": "Kommunen skal tilby prøver."},
    {"type": "paragraph", "id": "p2", "section_id": "section:2001-01-01-1:p1", "ordinal": 2, "kind": "punkt:a.", "text": "den første"},
    {"type": "paragraph", "id": "p3", "section_id": "section:2001-01-01-1:p1", "ordinal": 3, "kind": "ledd", "text": "Kongen kan gi forskrift."},
]
EDGES = [
    {"id": "e1", "type": "HJEMLER", "from": REG, "to": "section:2001-01-01-1:p1", "evidence": "metadata basedOn"},
    {"id": "e2", "type": "HENVISER_TIL", "from": "section:2002-02-02-2:p1", "to": "section:2001-01-01-1:p2"},
    {"id": "e3", "type": "HENVISER_TIL", "from": "p1", "to": "section:2001-01-01-1:p2"},
]
PLACE = {"quote": "q", "what": "place", "document": LAW}
OUTSIDE = {"quote": "q", "what": "outside", "source_kind": "circular", "look_for": ["R-35"]}
NAMED = {"quote": "q", "what": "document", "document": LAW}


@pytest.fixture(scope="module")
def places():
    return runner.Places(NODES, EDGES)


@pytest.mark.parametrize("place, status", [
    ({"section": "1-1"}, "found"), ({"section": "1-1", "ledd": [1, 2]}, "found"), ({"section": "1-1", "letter": "a"}, "found"),
    ({"section": "1-1", "ledd": [3]}, "ledd_not_found"), ({"section": "1-1", "letter": "b"}, "letter_not_found"),
    ({"section": "9-9"}, "section_not_found"), ({"section": "1-3"}, "section_not_in_force"),
    ({"chapter": "1"}, "found"), ({"chapter": "7"}, "chapter_not_found"),
])
def test_a_place_is_looked_up_to_the_letter(places, place, status):
    assert places.find(LAW, place)["status"] == status


def test_a_chapter_covers_the_sections_of_its_parts(places):
    assert places.find(LAW, {"chapter": "1"})["sections"] == [f"section:2001-01-01-1:p{n}" for n in (1, 2, 3)]
    assert places.find("law:1999-09-09-9", {"section": "1"})["status"] == "document_not_in_graph"


@pytest.mark.parametrize("cites, expected", [
    ([{**PLACE, "places": [{"section": "1-1"}]}], "found"),
    ([{**PLACE, "places": [{"section": "1-1"}, {"section": "9-9"}]}], "found_in_part"),
    ([{**PLACE, "places": [{"section": "1-1"}]}, OUTSIDE], "found_in_part"),
    ([{**PLACE, "places": [{"section": "9-9"}]}], "document_only"),
    ([NAMED, OUTSIDE], "document_only"),
    ([OUTSIDE], "not_found"), ([{"quote": "q", "what": "unnamed"}], "not_found"),
    ([{**NAMED, "document": "law:1999-09-09-9"}], "not_found"),
])
def test_outcomes(places, cites, expected):
    assert runner.outcome([runner.check_cite(places, c) for c in cites]) == expected


def test_a_title_that_may_be_the_circular_is_shown_and_not_counted_as_found(places):
    cite = runner.check_cite(places, {**OUTSIDE, "look_for": ["x-1"]})
    assert cite["title_hits"] == [OTHER] and cite["reason"] == "title_to_read_by_hand"
    assert runner.outcome([cite]) == "not_found"


def test_the_two_tables_are_compared_only_when_both_give_a_place(places):
    def cites(*wanted):
        return [runner.check_cite(places, {**PLACE, "places": list(wanted)})]
    one, two, chapter = cites({"section": "1-1"}), cites({"section": "1-2"}), cites({"chapter": "1"})
    assert runner.two_tables(one, one) == "same_sections" and runner.two_tables(one, chapter) == "one_inside_the_other"
    assert runner.two_tables(one, two) == "no_section_in_common"
    assert runner.two_tables(one, [runner.check_cite(places, NAMED)]) == "not_comparable"


def fixture(*rows):
    base = {k: v for k, v in FIXTURE.items() if k != "requirements"}
    return {**base, "requirements": [{"id": f"X{n}", "number": n, "group": "law", "measure": "m", "page": 1, **row}
                                     for n, row in enumerate(rows, 1)]}


def test_record_counts_what_hangs_on_a_place_and_what_the_reader_reads_alone():
    names = runner_names()
    record = runner.check(NODES, EDGES, fixture(
        {"as_written": "Prøveloven §§ 1-1 og 1-2", "cites": [{**PLACE, "places": [{"section": "1-1"}, {"section": "1-2"}]}]},
        {"as_written": "Prøveloven § 1-1 og prøvereglene kapittel 1", "cites": [{**PLACE, "places": [{"section": "1-1"}, {"chapter": "1"}]}]},
        {"as_written": "Prøvereglene kapittel 1", "cites": [{**PLACE, "places": [{"chapter": "1"}]}]},
        {"as_written": "Rundskriv R-35", "cites": [OUTSIDE]},
    ), comments=[{"section_id": "section:2001-01-01-1:p1"}], services={"service_types": [{"id": "service_type:prove", "legal_basis": [{"ref": "LOV-2001-01-01-1 § 1-1"}]}]},
        laws={"2001-01-01-1": None}, names=names, regulations=[])
    first, part, chapter, circular = record["rows"]
    assert first["on_the_places_found"] == {"sections": 2, "other_laws_that_refer": 0, "other_regulations_that_refer": 1,
                                            "issued_under_them": 1, "health_directorate_comments": 1,
                                            "proposed_service_types": ["service_type:prove"]}
    assert [r["citation_reader_alone"] and r["citation_reader_alone"]["result"] for r in record["rows"]] == ["all", "some", "none", None]
    assert part["citation_reader_alone"]["unread"] == ["prøvereglene kapittel 1"]   # not read, and said so
    assert part["citation_reader_alone"]["missed"] == [f"{LAW} chapter 1"] and chapter["citation_reader_alone"]["status"] == ["unparsed"]
    assert circular["on_the_places_found"] is None
    summary = record["summary"]
    assert summary["by_outcome"] == {"found": 3, "found_in_part": 0, "document_only": 0, "not_found": 1}
    assert summary["outcome_by_group"] == {"law": summary["by_outcome"]}
    assert summary["parts_of_a_basis"] == {"place": 3, "document": 0, "outside": 1, "unnamed": 0}
    assert {k: summary["citation_reader_alone"][k] for k in ("all", "some", "none")} == {"all": 1, "some": 1, "none": 1}
    assert summary["law_sections_named_by_number"] == 2 and summary["of_them_marked_by_the_duty_reader"] == 1


def runner_names():
    from ogl_ontology.ids.citation import law_names
    return law_names({"2001-01-01-1": {"title": "Lov om prøver (prøveloven)", "short_title": "Prøveloven"}})


def test_the_command_puts_each_of_the_forty_in_one_group(tmp_path):
    graph = tmp_path / "graph.json"
    graph.write_text(json.dumps({"nodes": NODES, "edges": EDGES}), "utf-8")
    assert runner.main([str(graph), "--out", str(tmp_path)]) == 0
    record = json.loads((tmp_path / "menon2026_requirements.json").read_text("utf-8"))
    summary = record["summary"]
    assert sum(summary["by_outcome"].values()) == 40 == sum(sum(g.values()) for g in summary["outcome_by_group"].values())
    assert summary["by_outcome"]["not_found"] == 40      # the hand-made graph has none of the laws the report cites
    assert record["review_status"] == "unreviewed" and record["generated_by"]["model"] and record["address"]
    assert (tmp_path / "menon2026_requirements.md").read_text("utf-8").count("\n") == 42


def test_a_place_with_the_wrong_ledd_or_letter_is_not_counted_as_read():
    def result(text, place):
        return runner.reader_alone(text, [{**PLACE, "places": [place]}], {"2001-01-01-1": None}, runner_names(), [])["result"]
    assert result("Prøveloven § 1-1 andre ledd", {"section": "1-1", "ledd": [2]}) == "all"
    assert result("Prøveloven § 1-1 første ledd", {"section": "1-1", "ledd": [2]}) == "none"
    assert result("Prøveloven § 1-1", {"section": "1-1", "letter": "a"}) == "none"


def test_the_check_does_not_change_the_fixture():
    before = copy.deepcopy(FIXTURE)
    runner.check(NODES, EDGES, FIXTURE)
    assert before == FIXTURE


# --- with the circulars that are read (issue #152) -------------------------------------------------------------

HELD = json.loads(runner.IN_CIRCULARS.read_text("utf-8"))


def test_what_a_circular_holds_points_at_readings_that_are_there():
    file = ROOT / "core/publish/drafts/circular_requirements.jsonl"
    readings = {r["id"]: r for r in map(json.loads, file.read_text("utf-8").splitlines())}
    rests_outside = {r["number"] for r in ROWS if any(c["what"] == "outside" for c in r["cites"])}
    assert HELD["review_status"] == "unreviewed" and HELD["generated_by"]["model"] and len({h["number"] for h in HELD["requirements"]}) == len(HELD["requirements"])
    for h in HELD["requirements"]:
        assert h["number"] in rests_outside and h["note"] and set(h["readings"]) <= set(readings), h["number"]
        assert h["held"] == "in_part" or h["readings"], "held in full only with the requirements themselves"
        assert {readings[i]["document"] for i in h["readings"]} <= set(h["documents"])


def test_the_count_with_circulars_lifts_and_never_lowers():
    place = lambda reason: {"what": "place", "reason": reason}
    rows = [{"number": 28, "outcome": "found_in_part", "cites": [place(None), {"what": "outside", "reason": "x"}]}, {"number": 31, "outcome": "found_in_part", "cites": [place("section_not_found")]},
            {"number": 26, "outcome": "not_found", "cites": []}, {"number": 40, "outcome": "not_found", "cites": []}, {"number": 1, "outcome": "found", "cites": [place(None)]}]
    held = {**HELD, "requirements": [*HELD["requirements"], {"number": 28, "held": "in_full"}]}
    got = runner.with_circulars(rows, held)
    assert got["changed"] == {28: ["found_in_part", "found"], 26: ["not_found", "found_in_part"]} and got["by_outcome"] == {"found": 2, "found_in_part": 2, "document_only": 0, "not_found": 1}
