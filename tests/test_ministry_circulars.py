"""A ministry's circular that is issued under one section: kept in the repository, set under the section, and its rates shown first. No network."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import PUBLIC_STATEMENTS, Input
from ogl_publish.export import export
from ogl_publish.steps import rundskrivcomments as step
from ogl_publish.store import load

from test_publish import LAW, S1, get, make_build
from test_rundskriv_comments_portal import find, needs_node, render, text

RECORDS = [json.loads(line) for line in step.MINISTRY_FILE.read_text("utf-8").splitlines()]
WORDS = "Departementet gir retningslinjer etter prøveloven § 1.\nEinslege: kr 8500 (kr 8300)\nBarn 0-5 år: kr 4150 (kr 4050)\nTa omsyn til barn: det kan koste kr 100 i veka."
SMALL = {**RECORDS[0], "document_id": LAW, "section_id": S1, "names_the_section_as": "prøveloven § 1", "comment": WORDS}


def built(folder: Path, record: dict = SMALL):
    build = make_build(folder)
    kept = build.tables.pop(step.RUNDSKRIV_COMMENT.name)
    assert kept
    path = folder / "ministry.jsonl"
    path.write_text(json.dumps(record, ensure_ascii=False) + "\n", "utf-8")
    build.input_sha256[step.MINISTRY] = step.records_sha256(path)
    build.inputs.append(Input(name=step.MINISTRY, path=str(path), source="regjeringen", licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution=step.ministries(),
                              retrieved_at="2026-12-25", content_sha256=build.input_sha256[step.MINISTRY], sha256_covers=step.COVERS))
    step.run(build, {"fewest_rundskriv_comments": 1})
    return build


def test_the_guidelines_for_2027_are_whole_and_name_no_one():
    (a1,) = RECORDS
    assert "Einslege: kr 8500 (kr 8300)" in a1["comment"] and "Ektepar/sambuar: kr 14 150 (kr 13 800)" in a1["comment"] and "Barn 11-17 år: kr 5500 (kr 5400)" in a1["comment"]
    assert a1["last_changed"] == "2026-12-18" and "Med hilsen" not in a1["comment"] and "ekspedisjonssjef" not in a1["comment"] and a1["page_url"].endswith("/id3197990/")


def test_it_stands_under_its_section_beside_the_directorates_comments(tmp_path: Path):
    served = load(built(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    body = get(Api(served), f"/v1/sections/{S1}/comments")
    rows = {r["link_basis"]: r for r in body["data"]}
    row = rows["names_the_section"]
    assert set(rows) == {"publisher_link", "names_the_section"} and row["issuer"] == "Arbeids- og inkluderingsdepartementet" and row["comment"] == WORDS and row["link_class"] == "asserted" and row["review_status"] is None
    assert step.MINISTRY in {p["input"] for p in body["provenance"]} and "et rundskriv fra et departement" in " ".join(body["caveats_nb"])
    export(served, tmp_path / "dist")
    assert WORDS.split("\n")[1] in (tmp_path / f"dist/data/doc/{LAW.replace(':', '-')}.json").read_text("utf-8")


@pytest.mark.parametrize("change", [{"names_the_section_as": "prøveloven § 11"}, {"names_the_section_as": "prøveloven § 1 b"}, {"page_url": "https://example.no/"}, {"last_changed": "desember"}])
def test_a_circular_that_does_not_name_its_section_stops_the_build(tmp_path: Path, change):
    build = built(tmp_path, {**SMALL, **change, **({"comment": WORDS.replace("prøveloven § 1", change["names_the_section_as"])} if "names_the_section_as" in change else {})})
    assert ["ministry circulars" in c["check"] for c in build.checks if not c["passed"]] == [True]


@needs_node
def test_the_rates_are_shown_before_the_text(tmp_path: Path):
    row = {**SMALL, "input": step.MINISTRY, "link_basis": "names_the_section", "comment_characters": len(WORDS)}
    tree = render("circularsBlock", {"data": [row], "caveats": [], "caveats_nb": [], "provenance": [{"input": step.MINISTRY, "source": "regjeringen", "attribution": step.ministries(),
                                                                                                "licence": None, "licence_verified": False, "retrieved_at": "2026-12-25", "reuse_basis": PUBLIC_STATEMENTS}]})
    assert [text(r) for r in find(tree, "tr")] == ["Einslegekr 8500 (kr 8300)", "Barn 0-5 årkr 4150 (kr 4050)"]
    assert WORDS in text(tree) and "ikke lovens og ikke våre" in text(tree) and re.search(r"18\.12\.2026|18\. desember 2026", text(tree))
