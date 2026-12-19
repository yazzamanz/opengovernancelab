"""The committed data file behind site/index.html (issue #46)."""

from __future__ import annotations

import json
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_data_file_is_consistent_and_carries_no_local_paths():
    text = (SITE / "data" / "impact.json").read_text("utf-8")
    assert "/home/" not in text and "/tmp/" not in text
    assert len(text.encode()) < 5_000_000
    data = json.loads(text)
    assert data["counts"]["kommuner"] == len(data["kommuner"]) == len({k["code"] for k in data["kommuner"]})
    assert len(data["inputs"]["laws_pack_sha256"]) == 64
    for query in data["queries"]:
        assert query["query"]["status"] == "ok" and query["query"]["section"]
        assert "kommuner" not in query and query["not_answered"]
        assert any(a["match"] == "section" for a in query["service_areas"])
        for group in query["groups"]:
            assert group in data["labels"]["groups"]
            assert all(group in k["groups"] for k in data["kommuner"])
            total = sum(k["groups"][group]["registered"] for k in data["kommuner"])
            assert total == query["totals"]["groups"][group]["registered"]
    for kommune in data["kommuner"]:
        for group in kommune["groups"].values():
            for measure_id, measure in group["measures"].items():
                assert measure_id in data["labels"]["measures"]
                assert (measure["users"] is None) == (measure["estimate"] is None)


def test_page_reads_the_data_file_and_names_its_limits():
    html = (SITE / "index.html").read_text("utf-8")
    assert "fetch('data/impact.json')" in html
    for phrase in ("ikke SSB-tall", "Hva det koster", "kuratert"):
        assert phrase in html
    assert "357" not in html  # counts come from the data file
    assert "D.national_users" in html and "ikke hele landet" in html  # the country row is SSB's figure or says what it sums
    assert "if (!m.complete) m.estimate = null" in html  # no estimate for the country from some of the kommuner
    assert "flere brukere enn innbyggere" in html
    assert 'href="${esc(q.query.eli)}"' not in html and 'href="${esc(r.eli)}"' not in html  # the ELI is not the reading link


def test_the_page_says_how_old_the_law_data_is():
    data = json.loads((SITE / "data" / "impact.json").read_text("utf-8"))
    for key in ("laws_pack_date", "regulations_pack_date"):
        date = data["inputs"][key]
        assert len(date) == 20 and date.endswith("Z") and date <= data["built_at"], key
    html = (SITE / "index.html").read_text("utf-8")
    assert "d.inputs.laws_pack_date" in html and "d.inputs.regulations_pack_date" in html and "ukjent dato" in html
    assert "hver natt" in html


def test_reading_links_go_to_the_document_page_and_sources_say_when_they_were_fetched():
    data = json.loads((SITE / "data" / "impact.json").read_text("utf-8"))
    for query in data["queries"]:
        law = query["query"]["document"].split(":", 1)[1]
        assert query["law"]["dokid"] == f"NL/lov/{law}"
        assert query["query"]["read_url"] == f"https://lovdata.no/dokument/NL/lov/{law}/§{query['query']['section_number']}"
        assert "/eli/" in query["query"]["eli"]
        for regulation in query["regulations"]:  # the folder is Lovdata's own: SF, DEL, INS or STV
            assert regulation["dokid"].endswith("/forskrift/" + regulation["id"].split(":", 1)[1])
            assert regulation["read_url"] == "https://lovdata.no/dokument/" + regulation["dokid"]
        assert all(r["collection"] == r["dokid"].split("/")[0].lower() for r in query["regulations"])
    counts = data["counts"]
    assert counts["regulations_pack_documents"] == (counts["regulations"] + counts["delegations"] + counts["instructions"]
                                                    + counts["storting_resolutions"])
    assert 0 < counts["delegations"] < counts["regulations"]  # "regulations" no longer means every file in the pack
    folders = {r["dokid"].split("/")[0] for q in data["queries"] for r in q["regulations"]}
    assert "SF" in folders and len(folders) > 1  # a build that puts everything under SF fails here
    sources = data["inputs"]["ssb_sources"]
    assert [s["table"] for s in sources] == data["inputs"]["ssb_tables"]
    for source in sources:
        assert source["link"] == "https://www.ssb.no/statbank/table/" + source["table"].rsplit(":", 1)[1]
        assert source["retrieved_at"] and source["table_updated"]


def test_the_country_figure_is_ssbs_own_and_not_below_the_sum_of_kommuner():
    data = json.loads((SITE / "data" / "impact.json").read_text("utf-8"))
    assert len(data["inputs"]["users_manifest_sha256"]) == 64
    sums: dict[str, list[int]] = {}
    for kommune in data["kommuner"]:
        for group in kommune["groups"].values():
            for measure_id, measure in group["measures"].items():
                slot = sums.setdefault(measure_id, [0, 0, 0])
                slot[0] += measure["users"] or 0
                slot[1] += measure["users"] is not None
                slot[2] += 1
                assert measure["more_users_than_residents"] == (None if measure["per_100"] is None else measure["per_100"] > 100)
    assert set(sums) == set(data["national_users"])
    for measure_id, (total, with_figure, kommuner) in sums.items():
        national = data["national_users"][measure_id]["users"]
        if national is None:  # SSB withholds a cell of the country figure too; the page then shows the sum and says so
            assert with_figure < kommuner, measure_id
            continue
        assert national >= total and (national == total or with_figure < kommuner), measure_id


def test_national_users_adds_the_cells_of_a_measure_and_gives_none_when_one_is_withheld():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_data", SITE / "build_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    measures = [{"id": "m:1", "table": "1", "contents_code": "C", "cells": ["A=1", "A=2"]},
                {"id": "m:2", "table": "1", "contents_code": "C", "cells": ["A=3"]},
                {"id": "m:3", "table": "9", "contents_code": "C", "cells": ["A=1"]}]
    manifest = {"tables": {"1": {"year": "2025", "national": {"C:A=1": 10, "C:A=2": 5, "C:A=3": None}}}}
    assert module.national_users(manifest, measures) == {
        "m:1": {"users": 15, "year": "2025", "table": "ssb:table:1"},
        "m:2": {"users": None, "year": "2025", "table": "ssb:table:1"}}
