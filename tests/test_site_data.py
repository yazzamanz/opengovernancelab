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
    assert "s.residents += g.registered" in html  # national rate uses only kommuner with a figure
