"""The answer key from DiBK's building-permit checklists and the script that looks it up (issue #215). No graph is needed."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from ogl_ontology.checklists import POINTS_FILE

LAB = Path(__file__).parents[1] / "core/ontology/lab"
_spec = importlib.util.spec_from_file_location("run_building_checklists", LAB / "run_building_checklists.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)

KEY = json.loads(POINTS_FILE.read_text("utf-8"))
READINGS = runner.readings(LAB.parents[1] / "publish/drafts/model_drafts.jsonl")
CONTROL = json.loads((runner.HOME / "control.json").read_text("utf-8"))
POINTS = KEY["points"]
BY_KEY = runner.readings_by_key(READINGS)


def test_source_day_checksum_and_licence_are_stated():
    assert KEY["address"].startswith("https://") and KEY["publisher"] and KEY["read"] == "2026-12-21"
    assert set(KEY["files"]) == set(runner.CATEGORIES) and all(len(f["sha256"]) == 64 for f in KEY["files"].values())
    assert sum(f["points"] for f in KEY["files"].values()) == 1436
    assert KEY["licence"]["claimed"] is None and KEY["licence"]["verified"] is False


def test_every_point_has_an_id_an_owner_and_the_day_it_was_updated():
    for p in POINTS:
        assert p["id"] and p["name"] and p["owner"] in KEY["owners"] and p["categories"] and len(p["updated"]) == 10
    assert len({(p["owner"], p["id"]) for p in POINTS}) == 441


def test_points_without_a_basis_are_kept_and_guidance_texts_are_not():
    assert len({(p["owner"], p["id"]) for p in POINTS if not p["basis"]} - {(p["owner"], p["id"]) for p in POINTS if p["basis"]}) == 189
    assert all(set(p) == {"owner", "id", "name", "theme", "categories", "updated", "basis"} for p in POINTS)


def test_every_wording_is_read_once_and_marked_unreviewed():
    used = {runner.key(b) for p in POINTS for b in p["basis"]}
    assert used == set(BY_KEY)
    assert sum(len(r["links"]) for r in READINGS["readings"]) == len(BY_KEY)
    assert all(r["cites"] and all(c["what"] in runner.KINDS for c in r["cites"]) for r in READINGS["readings"])
    for record in (READINGS, CONTROL):
        assert record["review_status"] == "unreviewed" and record["reviewed_by"] is None and record["generated_by"]["model"]


def test_every_section_read_stands_in_the_words():
    for r in READINGS["readings"]:
        for c in r["cites"]:
            if c["what"] == "place":
                assert (c.get("section") or c["chapter"]) in r["as_written"].replace(".", "-") or (c.get("section") or c["chapter"]) in r["as_written"]


def test_the_control_has_the_drawn_points():
    drawn = [(p["owner"], p["id"]) for p in runner.drawn(POINTS)]
    assert len(drawn) == 60
    for part in ("reader_1_what_the_words_name", "reader_2_does_the_text_fit_the_point"):
        assert [(r["owner"], r["id"]) for r in CONTROL[part]] == drawn
    assert len(CONTROL["duty_on_a_kommune"]) == 63


def test_points_under_a_point_are_copied_and_the_same_point_is_one_row():
    point = {"Id": "1.1", "Kommunenummer": "974760223", "Navn": "A?", "Oppdatert": "2026-01-02T00:00:00",
             "Lovhjemmel": [{"Lovhjemmel": "pbl. § 1-1", "LovhjemmelUrl": None}], "Undersjekkpunkter": []}
    under = {**point, "Id": "1.2", "Lovhjemmel": []}
    rows = runner.points_of({"ES": [{**point, "Undersjekkpunkter": [under]}], "TA": [{**point, "Oppdatert": "2026-03-04T00:00:00"}]})
    assert [(r["id"], r["categories"], r["updated"]) for r in rows] == [("1.1", ["ES", "TA"], "2026-03-04"), ("1.2", ["ES"], "2026-01-02")]


def test_a_section_an_empty_place_and_a_wrong_link_are_told_apart():
    law, reg = runner.PBL, runner.SAK10
    nodes = [{"id": law, "type": "law", "title": "Lov"}, {"id": reg, "type": "forskrift", "title": "Forskrift"},
             {"id": "section:a", "type": "section", "law_id": law, "number": "6-4", "status": "in_force"},
             {"id": "p1", "type": "paragraph", "section_id": "section:a", "kind": "ledd", "ordinal": 1, "text": "Tekst."}]
    basis = [{"as_written": "pbl. § 6-4 andre ledd", "link": "x"}, {"as_written": "SAK10 § 99-1", "link": None}]
    readings = {"readings": [
        {"as_written": "pbl. § 6-4 andre ledd", "links": ["x"], "link_names": {"document": reg, "section": "6-4"},
         "cites": [{"what": "place", "document": law, "section": "6-4", "ledd": [2]}]},
        {"as_written": "SAK10 § 99-1", "links": [None], "link_names": None, "cites": [{"what": "place", "document": reg, "section": "99-1"}]}]}
    record = runner.check(runner.LawGraph(nodes, []), nodes, [{"owner": "1", "id": "1", "basis": basis}], readings)
    assert record["summary"]["sections_in_the_graph"]["k"] == 1 and record["summary"]["sections_in_the_graph"]["n"] == 2
    assert [s["what"] for s in record["slips"]] == ["ledd_not_in_graph", "not_in_graph", "words_and_link_differ"]
