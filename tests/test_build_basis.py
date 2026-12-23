"""The build basis of a service (issue #191): the shipped files, the rules run on their test cases, and what the build makes of them."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from ogl_ontology.services import read_drafts
from ogl_ontology.services import build_basis as bases
from ogl_ontology.services import fees
from ogl_publish import buildbasis as read
from ogl_publish.export import export
from ogl_publish.steps import buildbasis as step
from ogl_publish.store import load, open_readonly

from test_publish import BUILD_BASIS, BUILD_SOLUTIONS, S1, S2, TYPE, TYPE_GONE, make_build

KNOWN = [t["id"] for t in read_drafts(Path(__file__).resolve().parents[1] / "core/publish/drafts/service_types.jsonl")["service_types"]]
SHIPPED = bases.load_bases()
FIRST = SHIPPED["service_type:redusert-foreldrebetaling-i-barnehage"]


def rebuilt(tmp_path: Path, basis: dict):
    build = make_build(tmp_path)
    for name in ("service_build_basis", "service_solution"):
        build.tables.pop(name)
    build.checks.clear()
    step.run(build, {"build_bases": {TYPE: basis}, "build_solutions": BUILD_SOLUTIONS})
    return build


# --- the shipped files ------------------------------------------------------------------------------------------

def test_the_shipped_files_follow_the_rules():
    for basis in SHIPPED.values():
        bases.check_basis(basis, KNOWN)
    bases.check_solutions(bases.load_solutions(), KNOWN)


@pytest.mark.parametrize("test", FIRST["tests"], ids=lambda t: t["id"])
def test_the_rules_give_the_answer_of_every_test_case(test: dict):
    assert fees.answer(FIRST, test) == test["expect"]


def test_the_first_service_has_answers_from_a_public_body():
    assert sum(t["origin"] == "official" for t in FIRST["tests"]) >= 5


def test_a_day_without_a_rate_is_an_error_and_not_the_nearest_rate():
    with pytest.raises(ValueError, match="no value for"):
        bases.rate(FIRST, "max_price_month", "2019-08-01")


# --- what a file may not do ---------------------------------------------------------------------------------------

def _changed(change) -> dict:
    basis = copy.deepcopy(BUILD_BASIS)
    change(basis)
    return basis


@pytest.mark.parametrize("change, words", [
    (lambda b: b.update(review_status="reviewed"), "unreviewed"),
    (lambda b: b.update(generated_by={}), "which model"),
    (lambda b: b.update(service_type="service_type:finnes-ikke"), "not a known"),
    (lambda b: b["rules"][0].update(basis=[]), "has no source"),
    (lambda b: b["rules"][0].update(basis=[{"source": "ukjent"}]), "not among the sources"),
    (lambda b: b["rules"][0]["basis"][0].pop("quote"), "without the section and its words"),
    (lambda b: b["rules"][0].update(kind="discretion"), "discretion is a person's"),
    (lambda b: b["process"][0].update(rules=[]), "every rule belongs to a step"),
    (lambda b: b["process"][0].pop("step"), "numbered from 1"),
    (lambda b: b["sources"][1].pop("state_note"), "does not say why"),
    (lambda b: b["tests"][0].update(origin="official"), "official answer with its source"),
])
def test_a_file_that_breaks_a_rule_is_refused(change, words):
    with pytest.raises(ValueError, match=words):
        bases.check_basis(_changed(change), [TYPE])


@pytest.mark.parametrize("change, words", [
    ({"licence": None}, "open source with a licence"), ({"url": "http://example.no"}, "https"), ({"service_types": ["service_type:finnes-ikke"]}, "known service types")])
def test_a_solution_that_breaks_a_rule_is_refused(change, words):
    found = copy.deepcopy(BUILD_SOLUTIONS)
    found["solutions"][0].update(change)
    with pytest.raises(ValueError, match=words):
        bases.check_solutions(found, [TYPE])


# --- the build ----------------------------------------------------------------------------------------------------

def test_the_build_says_what_it_has_and_what_is_missing(tmp_path: Path):
    build = rebuilt(tmp_path, BUILD_BASIS)
    rows = {r["service_type_id"]: r for r in build.rows("service_build_basis")}
    states = {id_: {p["part"]: (p["state"], p["count"]) for p in r["parts"]} for id_, r in rows.items()}
    assert states[TYPE]["rules"] == ("have", 1) and states[TYPE]["solutions"] == ("have", 1) and states[TYPE]["definition"] == ("have", 1)
    assert states[TYPE_GONE]["rules"] == ("missing", 0) and states[TYPE_GONE]["solutions"] == ("none_found", 0) and states[TYPE_GONE]["sections"] == ("missing", 0)
    assert set(rows[TYPE]["section_ids"]) == {S1, S2} and rows[TYPE]["quotes"] == 1 and rows[TYPE]["quotes_not_found"] == []
    assert build.checks and all(c["passed"] for c in build.checks)


def test_a_quote_the_law_no_longer_has_is_listed_and_does_not_stop_the_build(tmp_path: Path):
    build = rebuilt(tmp_path, _changed(lambda b: b["rules"][0]["basis"][0].update(quote="Loven skal hindre prøving.")))
    row = next(r for r in build.rows("service_build_basis") if r["service_type_id"] == TYPE)
    assert [q["used_in"] for q in row["quotes_not_found"]] == ["rules R01"]
    assert all(c["passed"] for c in build.checks)
    db = open_readonly(load(build.write(tmp_path / "again"), tmp_path / "again-served"))
    assert "0 av 1 sitater" in read.whole(db, TYPE)["brief"]


def test_a_build_without_service_types_has_no_build_basis(tmp_path: Path):
    build = make_build(tmp_path)
    for name in ("service_type", "service_build_basis", "service_solution"):
        build.tables.pop(name)
    step.run(build, {})
    assert "service_build_basis" not in build.tables


def test_every_system_and_catalogue_says_which_model_wrote_it_and_when(tmp_path: Path):
    build = rebuilt(tmp_path, BUILD_BASIS)
    assert all(r["generated_by"] == BUILD_SOLUTIONS["generated_by"] and r["review_status"] == "unreviewed" for r in build.rows("service_solution"))
    named = {c["check"]: c["passed"] for c in build.checks}
    assert named["build basis: every solution is unreviewed and says which model wrote it and when"]


# --- what an agent is given -----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def folder(tmp_path_factory) -> Path:
    tmp = tmp_path_factory.mktemp("basis")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist")
    return tmp / "dist" / "data"


def test_the_exported_brief_holds_the_whole_basis_and_says_it_is_a_draft(folder: Path):
    text = (folder / "build_basis" / "proving.md").read_text("utf-8")
    assert "Utkast fra KI, ikke validert" in text and "test-model" in text
    for words in ("## Oppdraget", "R01", "Loven skal sikre prøving.", "T01", "Pris for voksne.", "Prøvingssystemet", "Uklar alder", "syntetiske personer"):
        assert words in text, words
    assert json.loads((folder / "build_basis" / "proving.json").read_text("utf-8"))["brief"].strip() == text.strip()


def test_a_service_without_rules_asks_for_the_rules_and_not_for_code(folder: Path):
    text = (folder / "build_basis" / "gammel-proving.md").read_text("utf-8")
    assert "kan ikke bygges ennå" in text and "ikke koden" in text and "Bygg regnemotoren" not in text


def test_the_overview_names_every_service_and_every_system(folder: Path):
    data = json.loads((folder / "build_basis.json").read_text("utf-8"))
    assert {s["id"]: s["has_basis"] for s in data["services"]} == {TYPE: True, TYPE_GONE: False}
    assert [len(data[k]) for k in ("solutions", "shared_parts", "catalogues")] == [1, 1, 1]
    assert all(s["generated_by"]["model"] == "test-model" for k in ("solutions", "shared_parts", "catalogues") for s in data[k])
    assert [s["generated_by"] and s["generated_by"]["model"] for s in data["services"]] == ["test-model" if s["has_basis"] else None for s in data["services"]]


def test_a_list_of_systems_is_marked_as_the_work_of_ai_also_where_no_rules_are_written(folder: Path):
    text = (folder / "build_basis" / "gammel-proving.md").read_text("utf-8")
    assert "Utkast fra KI, ikke validert. Listen er skrevet av test-model" in text


def test_the_page_names_the_model_and_the_day_at_every_list_of_systems():
    page = (Path(__file__).parents[1] / "site" / "portal" / "src" / "buildbasis.js").read_text("utf-8")
    assert page.count("listedByAi(") == 3 and "Listen er laget av KI (\" + writtenBy(rows)" in page and page.count("writtenBy([") == 1
