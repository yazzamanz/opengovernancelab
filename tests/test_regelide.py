"""Regel-IDE's open service catalogue (issue #209): the connector's reading of the pinned file, the build step that sets
each ELI address on a section, and the answers built on it."""

from __future__ import annotations

import copy
import io
import json
import re
from pathlib import Path

import pytest

from ogl_publish.api import REGELIDE_IS, Api
from ogl_publish.build import BuildFailed
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import regelide
from ogl_publish.store import load
from public_services.__main__ import run_regelide
from public_services.http import SourceError
from public_services.sources import regelide as source

from test_publish import LAW, R1, REG, REGELIDE_CATALOGUE, REGELIDE_COMMIT, S1, S2, get, make_build, write_regelide

ROOT = Path(__file__).resolve().parents[1]
AVLASTNING, PLEIEPENGER = "service:regelide:avlastning", "service:regelide:pleiepenger"


# --- the connector ---------------------------------------------------------------------------------------------

def test_the_connector_reads_the_catalogue_through_the_common_core(tmp_path: Path):
    path = tmp_path / "catalog-full.jsonld"
    path.write_text(json.dumps(REGELIDE_CATALOGUE), "utf-8")
    report = run_regelide(REGELIDE_COMMIT, tmp_path / "out", path, "2026-12-21T12:00:00Z")
    assert report["ok"] and report["failures"] == []
    assert (report["service_count"], report["services_in_file"], report["legal_link_count"]) == (2, 2, 5)
    assert report["commit"] == REGELIDE_COMMIT and report["file_sha256"] == source.file_sha256(path)
    assert report["source_url"] == f"https://raw.githubusercontent.com/FinnurO/regel-ide/{REGELIDE_COMMIT}/nettside/katalog/tjenester/catalog-full.jsonld"
    assert report["licence"] == {"claimed": "NLOD-2.0", "verified": True, "attribution": "Kilde: Regel-IDE, åpen tjenestekatalog",
                                 "evidence": report["licence"]["evidence"]} and "dct:license" in report["licence"]["evidence"]
    assert report["catalogue_statement"].endswith("ikke av et menneske.")   # its own words on how it was made, kept as written
    # The file goes through unchanged; a break of a CPSV-AP-NO rule is then the source's, and none is ours.
    assert report["shacl"]["connector_groups"] == []
    services = [json.loads(line) for line in (tmp_path / "out" / "regelide_services.jsonl").read_text("utf-8").splitlines()]
    assert [s["id"] for s in services] == [AVLASTNING, PLEIEPENGER]
    nav = next(s for s in services if s["id"] == PLEIEPENGER)["competent_authority"][0]
    assert (nav["id"], nav["id_scheme"]) == ("889640782", "no-orgnr")


@pytest.mark.parametrize("where, failure", [("catalogue", "catalogue_states_nlod"), ("service", "every_service_states_nlod")])
def test_a_catalogue_that_does_not_state_nlod_fails(tmp_path: Path, where: str, failure: str):
    catalogue = copy.deepcopy(REGELIDE_CATALOGUE)
    target = catalogue if where == "catalogue" else catalogue["dcatno:containsService"][1]
    target["dct:license"] = {"@id": "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"}
    path = tmp_path / "catalog-full.jsonld"
    path.write_text(json.dumps(catalogue), "utf-8")
    report = run_regelide(REGELIDE_COMMIT, tmp_path / "out", path, "2026-12-21T12:00:00Z", check_shapes=False)
    assert not report["ok"] and failure in report["failures"]


def test_only_a_full_commit_is_a_pin_and_only_one_file_is_asked_for(tmp_path: Path):
    with pytest.raises(SourceError, match="not a full commit"):
        source.raw_url("main")
    asked = []

    def opener(request, timeout):
        asked.append(request.full_url)
        return io.BytesIO(b"{}")

    source.fetch(REGELIDE_COMMIT, tmp_path / "f.jsonld", opener=opener)
    assert asked == [source.raw_url(REGELIDE_COMMIT)] and (tmp_path / "f.jsonld").read_bytes() == b"{}"


# --- the build step -------------------------------------------------------------------------------------------

def test_each_address_is_set_on_one_section_or_says_why_not(tmp_path: Path):
    build = make_build(tmp_path)
    bases = {(b["service_id"], b["eli"].rsplit("/", 1)[0].rsplit("/nor", 1)[0], b["section_number"]): b for b in build.rows("regelide_service_basis")}
    law, reg = "https://lovdata.no/eli/lov/2001/01/01/1", "https://lovdata.no/eli/forskrift/2002/02/02/2"
    assert (bases[(AVLASTNING, law, "1")]["section_id"], bases[(AVLASTNING, law, "1")]["document_id"]) == (S1, LAW)
    assert bases[(AVLASTNING, reg, "1")]["section_id"] == R1 and bases[(AVLASTNING, reg, "1")]["document_id"] == REG
    assert (bases[(AVLASTNING, law, "9")]["section_id"], bases[(AVLASTNING, law, "9")]["not_mapped"]) == (None, "section_not_in_document")
    nine_ten = bases[(PLEIEPENGER, "https://lovdata.no/eli/lov/1997/02/28/19", "9-10")]
    assert (nine_ten["document_id"], nine_ten["in_build"], nine_ten["not_mapped"]) == (None, False, "document_not_in_build")
    notes = build.notes["regelide"]
    assert (notes["services"], notes["legal_bases"], notes["distinct_addresses"], notes["addresses_mapped"], notes["addresses_not_mapped"]) == (2, 5, 4, 2, 2)
    assert notes["not_mapped_by_reason"] == {"document_not_in_build": 1, "section_not_in_document": 1}
    assert notes["commit"] == REGELIDE_COMMIT and len(notes["file_sha256"]) == 64
    assert all(c["passed"] for c in build.checks if c["check"].startswith("regelide:"))


def test_every_service_is_marked_as_a_machine_proposal_nobody_has_reviewed(tmp_path: Path):
    build = make_build(tmp_path)
    rows = {r["id"]: r for r in build.rows("regelide_service")}
    assert all((r["link_class"], r["review_status"]) == ("suggested", "unreviewed") for r in rows.values())
    assert all("checked by an AI" in r["generated_by"] and "does not name the model" in r["generated_by"] and "1.2.0" in r["generated_by"] for r in rows.values())
    assert rows[AVLASTNING]["authorities"] == [{"name": "Kommune (hver for sitt område)", "organisation_number": None}]
    assert rows[PLEIEPENGER]["authorities"] == [{"name": "Arbeids- og velferdsetaten", "organisation_number": "889640782"}]
    assert (rows[AVLASTNING]["legal_bases"], rows[AVLASTNING]["legal_bases_in_build"], rows[AVLASTNING]["life_events"]) == (3, 2, ["Alvorlig sykt barn"])
    assert build.input(regelide.INPUT).as_of == "2026-12-16"


def test_nothing_is_guessed():
    documents = {"https://lovdata.no/eli/lov/2001/01/01/1": LAW}
    sections = {(LAW, "1"): [S1], (LAW, "2"): [S2, "section:2001-01-01-1:vedlegg-1-paragraf-2"]}   # an annex starts again at § 2
    assert regelide.place("https://lovdata.no/eli/lov/2001/01/01/1/nor/%C2%A72", documents, sections)["not_mapped"] == "section_number_not_unique"
    assert regelide.place("https://lovdata.no/eli/lov/2001/01/01/1/nor", documents, sections)["not_mapped"] == "not_a_section_eli"
    assert regelide.place("https://lovdata.no/lov/2001-01-01-1/%C2%A71", documents, sections)["not_mapped"] == "not_a_section_eli"
    # the ELI is matched as Lovdata writes it for the document; a number written another way is not put right
    assert regelide.place("https://lovdata.no/eli/lov/2001/01/01/01/nor/%C2%A71", documents, sections)["not_mapped"] == "document_not_in_build"
    assert regelide.place("https://lovdata.no/eli/lov/2001/01/01/1/nor/%C2%A71", documents, sections)["section_id"] == S1


def test_a_connector_run_that_failed_stops_the_build(tmp_path: Path):
    catalogue = copy.deepcopy(REGELIDE_CATALOGUE)
    catalogue["dct:license"] = {"@id": "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"}
    build = make_build(tmp_path)
    write_regelide(tmp_path / "regelide", catalogue)   # the connector run again in the folder the build reads, this time on a catalogue that fails
    build.tables.pop("regelide_service"), build.tables.pop("regelide_service_basis")
    build.checks = []
    regelide.run(build, {})
    failed = {c["check"] for c in build.checks if not c["passed"]}
    assert failed == {"regelide: the connector's run passed its own checks", "regelide: the catalogue states NLOD 2.0 for itself and every service"}
    with pytest.raises(BuildFailed):
        build.write(tmp_path / "builds")


# --- what is answered -----------------------------------------------------------------------------------------

def test_the_api_says_what_the_services_are_and_where_they_stand(tmp_path: Path):
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    body = get(api, "/v1/regelide-services")
    assert [s["id"] for s in body["data"]] == [AVLASTNING, PLEIEPENGER]
    assert body["statements"]["review_status"] == "unreviewed" and body["statements"]["link_class"] == "suggested"
    assert REGELIDE_IS in body["caveats"] and "maskinelt forslag" in " ".join(body["caveats_nb"])
    assert [(e["input"], e["licence_verified"], e["as_of"]) for e in body["provenance"]] == [("regelide", True, "2026-12-16")]
    on_s1 = get(api, f"/v1/sections/{S1}/regelide-services")["data"]
    assert [s["id"] for s in on_s1] == [AVLASTNING, PLEIEPENGER]
    assert [b["section_id"] for b in on_s1[0]["legal_basis"] if b["in_build"]] == [R1, S1]
    assert get(api, f"/v1/sections/{S2}/regelide-services")["data"] == []


def test_the_page_says_ai_made_it_next_to_the_text():
    page = portal_page(ROOT / "site" / "portal")
    mark = page[page.index("function regelideMark"):page.index("function regelideItem")]
    assert "Forslag fra KI" in mark and "notReviewed()" in mark and "Katalogen oppgir ikke hvilken modell" in mark and "as_of" in mark
    item = page[page.index("function regelideItem"):page.index("async function regelideView")]
    assert "Forslag fra KI" in item   # on every service, beside its description


def _words(value):
    """Every string in an answer that is not an address. An address is where the data is read from and may hold the account."""
    if isinstance(value, dict):
        for item in value.values():
            yield from _words(item)
    elif isinstance(value, list):
        for item in value:
            yield from _words(item)
    elif isinstance(value, str) and not value.startswith(("http://", "https://")):
        yield value


def test_no_answer_or_page_text_names_the_person_behind_the_account(tmp_path: Path):
    """AGENTS.md rule 3 (QA on PR 228): the catalogue's publisher is "Regel-IDE"; the account name stays in addresses only."""
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    for path in ("/v1/regelide-services", f"/v1/sections/{S1}/regelide-services", "/v1/build", "/v1/openapi.json"):
        status, body = api.answer("GET", path, "")
        assert status == 200, path
        assert not [w for w in _words(body) if "finnuro" in w.lower()], path
    assert get(api, "/v1/regelide-services")["provenance"][0]["attribution"] == "Kilde: Regel-IDE, åpen tjenestekatalog"
    page = portal_page(ROOT / "site" / "portal")
    # Only the repository's own address may hold the account: it says where something is read from (accuracy.js links it, #315).
    # A link to the account's profile, another repository of it, or the name in a query string is still caught.
    assert "finnuro" not in re.sub(r"https://github\.com/finnuro/regel-ide(/[^\s\"'?#]*)?(?=[\s\"'])", "", page.lower())


def test_the_licence_the_build_command_states_is_the_steps_own():
    """main's AST check needs a literal licence in __main__.py; it must stay the step's own (QA on PR 228)."""
    text = (ROOT / "core" / "publish" / "ogl_publish" / "__main__.py").read_text("utf-8")
    assert regelide.LICENCE == "NLOD-2.0"
    assert re.search(r'name=regelide\.INPUT[^\n]*licence="NLOD-2\.0"', text)


def test_the_build_with_regelide_passes_the_model_text_guard(tmp_path: Path):
    """The nightly build runs modeltext.guard after every step (#256); the shared test build does not, so it is run here.
    regelide_service carries generated_by (rule 4) and passes only because the guard names it; another table still stops it."""
    from ogl_publish.steps import modeltext
    from ogl_publish.tables import Column, Table

    build = make_build(tmp_path)
    modeltext.guard(build, {})
    assert all(c["passed"] for c in build.checks if c["check"].startswith("model text:"))
    assert "regelide_service" in modeltext.NOT_THROUGH_THE_GATE
    other = Table(name="other_text", description="x", key=("id",), columns=(Column("id", nullable=False), Column("generated_by")))
    build.add(other, [{"id": "a", "generated_by": "a model"}])
    build.checks = [c for c in build.checks if not c["check"].startswith("model text:")]   # the guard also asks that each listed table's own check has passed
    modeltext.guard(build, {})
    assert [c["detail"] for c in build.checks if not c["passed"]] == ["1 offending, first: ['other_text']"]


def test_the_contract_lists_the_tables_the_model_text_guard_lets_through():
    from ogl_publish.steps import modeltext

    contract = (ROOT / "docs" / "contract" / "CONTRACT.md").read_text("utf-8")
    for name in modeltext.NOT_THROUGH_THE_GATE:
        assert f"`{name}` is named in `NOT_THROUGH_THE_GATE`" in contract, name
