"""Altinn's resource registry: one record per resource, and the owner's level from Enhetsregisteret (issue #7). No network."""

from __future__ import annotations

import json

import pytest

from altinn_resources import resources
from altinn_resources.__main__ import NotFound, SourceError, run


def item(identifier, orgnr, orgcode="xx", kind="AltinnApp", **more):
    return {"identifier": identifier, "title": {"nb": f"Tittel {identifier}", "en": ""}, "resourceType": kind,
            "hasCompetentAuthority": {"organization": orgnr, "orgcode": orgcode, "name": {"nb": f"Eier {orgcode}"}}, "delegable": True, "visible": True, **more}


ITEMS = [
    item("app-kommune", "911111111", "kom", status="Completed", keywords=[{"word": "barnehage", "language": "nb"}],
         resourceReferences=[{"referenceSource": "Altinn3", "reference": "kom/app", "referenceType": "ApplicationId"}]),
    item("app-stat", "922222222", "sta"), item("post-fylke", "933333333", "fyl", kind="CorrespondenceService"),
    item("app-iks", "944444444", "iks"), item("app-foretak", "955555555", "kf"), item("api-privat", "966666666", "as", kind="MaskinportenSchema"),
    item("app-ukjent", "977777777", "ukj"), item("app-test", "", "ttd"),
]
UNITS = {
    "911111111": {"organisasjonsform": {"kode": "KOMM"}, "institusjonellSektorkode": {"kode": "6500"}},
    "922222222": {"organisasjonsform": {"kode": "ORGL"}, "institusjonellSektorkode": {"kode": "6100"}},
    "933333333": {"organisasjonsform": {"kode": "FYLK"}, "institusjonellSektorkode": {"kode": "6500"}},
    "944444444": {"organisasjonsform": {"kode": "IKS"}, "institusjonellSektorkode": {"kode": "6500"}},
    "955555555": {"organisasjonsform": {"kode": "KF"}, "institusjonellSektorkode": {"kode": "6500"}},
    "966666666": {"organisasjonsform": {"kode": "AS"}, "institusjonellSektorkode": {"kode": "2100"}},
}


def fake(items=ITEMS):
    asked = []

    def get(address):
        asked.append(address)
        if address == resources.API:
            return items
        orgnr = address.rsplit("/", 1)[1]
        if orgnr not in UNITS:
            raise NotFound(f"{address}: HTTP 404")
        return UNITS[orgnr]

    get.asked = asked
    return get


def test_level_is_read_from_form_then_sector_and_never_from_a_name():
    levels = {orgnr: resources.level_of(unit) for orgnr, unit in UNITS.items()}
    assert [(levels[o]["level"], levels[o]["basis"]) for o in sorted(levels)] == [
        ("kommune", "organisation_form"), ("stat", "sector_code"), ("fylkeskommune", "organisation_form"),
        ("interkommunalt", "organisation_form"), ("kommunal_sektor", "sector_code"), ("annet", "neither_form_nor_sector_says")]
    assert resources.level_of(None) == {"level": None, "basis": "not_found_in_enhetsregisteret", "organisation_form": None, "sector_code": None}
    assert resources.level_of({"navn": "STORE KOMMUNE AS", "organisasjonsform": {"kode": "AS"}})["level"] == "annet"


def test_run_writes_one_record_per_resource_and_asks_once_per_owner(tmp_path):
    get = fake()
    manifest = run(tmp_path, get, "2026-12-19T12:00:00Z", pause=0)
    assert manifest["ok"] and manifest["resources"] == 8 and manifest["owners_looked_up"] == 7
    assert len(get.asked) == 1 + 7 and get.asked[0] == resources.API
    assert manifest["by_level"] == {"None": 2, "annet": 1, "fylkeskommune": 1, "interkommunalt": 1, "kommunal_sektor": 1, "kommune": 1, "stat": 1}
    assert manifest["owners_not_found_in_enhetsregisteret"] == ["977777777"] and manifest["resources_without_a_level"] == 2
    assert manifest["resources_of_local_government"] == 4 and manifest["licence"]["verified"] is False and manifest["licence"]["claimed"] is None
    rows = {r["identifier"]: r for r in map(json.loads, (tmp_path / "altinn_resources.jsonl").read_text("utf-8").splitlines())}
    kommune = rows["app-kommune"]
    assert kommune["id"] == "altinn:resource:app-kommune" and kommune["type"] == "altinn_resource" and not kommune["id"].startswith("service:")
    assert (kommune["level"], kommune["level_basis"], kommune["owner_organisation_form"]) == ("kommune", "organisation_form", "KOMM")
    assert kommune["title"] == {"nb": "Tittel app-kommune"} and kommune["keywords"] == ["barnehage"] and kommune["status_as_written"] == "Completed"
    assert kommune["references"] == [{"source": "Altinn3", "type": "ApplicationId", "reference": "kom/app"}]
    assert kommune["uri_in_felles_datakatalog"] == "https://platform.altinn.no/resourceRegistry/app-kommune"
    assert (rows["app-test"]["level"], rows["app-test"]["level_basis"], rows["app-test"]["owner"]["id"]) == (None, "owner_has_no_organisation_number", None)
    assert (rows["app-ukjent"]["level"], rows["app-ukjent"]["level_basis"]) == (None, "not_found_in_enhetsregisteret")
    assert rows["app-stat"]["status_as_written"] is None


def test_the_registry_is_set_against_the_catalogue(tmp_path):
    fdk = tmp_path / "fdk_services.jsonl"
    fdk.write_text("".join(json.dumps({"uri": u}) + "\n" for u in (
        resources.FDK_URI + "app-kommune", resources.FDK_URI + "app-stat", resources.FDK_URI + "gone-from-registry",
        "https://data.brreg.no/oppgaveregisteret/api/skjema/103")), "utf-8")
    against = run(tmp_path / "out", fake(), "2026-12-19T12:00:00Z", fdk=fdk, pause=0)["against_felles_datakatalog"]
    assert (against["services_in_the_catalogue"], against["of_them_from_this_registry"], against["in_both"]) == (4, 3, 2)
    assert against["in_the_catalogue_and_not_in_the_registry"] == 1 and against["in_the_registry_and_not_in_the_catalogue"] == 6
    assert against["in_the_registry_and_not_in_the_catalogue_by_type"] == {"AltinnApp": 4, "CorrespondenceService": 1, "MaskinportenSchema": 1}


def test_hard_checks(tmp_path):
    twice = run(tmp_path / "a", fake(ITEMS + [item("app-stat", "922222222")]), "2026-12-19T12:00:00Z", pause=0)
    assert twice["ok"] is False and twice["failures"] == ["duplicate_ids"]
    nameless = run(tmp_path / "b", fake(ITEMS + [{"title": {"nb": "uten id"}}]), "2026-12-19T12:00:00Z", pause=0)
    assert nameless["failures"] == ["resources_without_an_identifier"] and nameless["resources"] == 8


def test_an_answer_that_is_not_a_list_writes_nothing(tmp_path):
    with pytest.raises(SourceError):
        run(tmp_path, lambda address: {"error": "x"}, "2026-12-19T12:00:00Z", pause=0)
    assert not (tmp_path / "altinn_resources.jsonl").exists()
