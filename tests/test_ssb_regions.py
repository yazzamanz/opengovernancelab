"""Region codes with validity dates and changes, from SSB Klass (issue #5). No network; invented kommuner."""

from __future__ import annotations

import json

import pytest

from ogl_ontology.ids.builders import region_id as contract_region_id
from public_services.http import SourceError
from ssb_pxweb import regions
from ssb_pxweb.__main__ import REGION_CHANGES_FILE, REGIONS_FILE, REGIONS_MANIFEST, run_regions

TO = "2026-12-19"
END = "2026-12-20"
# code, name, first day, first day no longer valid (END: still open)
PERIODS = {
    131: [("0101", "Gammelby", "1838-01-01", "2020-01-01"), ("0102", "Nabobygd", "1838-01-01", "2020-01-01"),
          ("3001", "Storby", "2020-01-01", "2024-01-01"), ("3001", "Storby - Stuorra", "2024-01-01", END),
          ("0301", "Hovedstad", "1838-01-01", END), ("9999", "Uoppgitt", "1838-01-01", END)],
    104: [("01", "Gammelfylke", "1838-01-01", "2020-01-01"), ("30", "Nyfylke", "2020-01-01", END)],
    127: [("0100", "Gammelfylke fylkeskommune", "1972-01-01", "2020-01-01"), ("3000", "Nyfylke fylkeskommune", "2020-01-01", END)],
    103: [("120101", "Bydel A", "2000-01-01", "2020-01-01"), ("460101", "Bydel A", "2020-01-01", END)],
}
CHANGES = {
    131: [("0101", "Gammelby", "3001", "Storby", "2020-01-01"), ("0102", "Nabobygd", "3001", "Storby", "2020-01-01"),
          ("3001", "Storby", "3001", "Storby - Stuorra", "2024-01-01")],
    104: [("01", "Gammelfylke", "30", "Nyfylke", "2020-01-01")],
    127: [("0100", "Gammelfylke fylkeskommune", "3000", "Nyfylke fylkeskommune", "2020-01-01")],
    103: [],
}


class FakeKlass:
    def __init__(self, periods=PERIODS, changes=CHANGES, refuse_full_history=(127,), codes_at_extra=()):
        self.periods, self.changes, self.refuse, self.extra = periods, changes, refuse_full_history, codes_at_extra
        self.asked: list[str] = []

    def __call__(self, url):
        self.asked.append(url)
        if "/tables/12367/metadata" in url:
            return {"dimension": {regions.KOSTRA_REGION: {"category": {"index": ["0101", "3001", "0301", "2111", "EAK", "0"]}}}}
        klass = int(url.split("/classifications/")[1].split("/")[0])
        if "/changes.json" in url:
            if klass in self.refuse and f"from={regions.FIRST_DAY}" in url:
                raise SourceError(f"HTTP 404 from {url}")
            return {"codeChanges": [{"oldCode": a, "oldName": b, "newCode": c, "newName": d, "changeOccurred": e} for a, b, c, d, e in self.changes[klass]]}
        if "/codesAt.json" in url:
            day = url.split("date=")[1]
            return {"codes": [{"code": c, "name": n} for c, n, start, stop in self.periods[klass] if start <= day < stop] + [{"code": c} for c in self.extra]}
        return {"codes": [{"code": c, "name": n, "validFromInRequestedRange": start, "validToInRequestedRange": stop} for c, n, start, stop in self.periods[klass]]}


def test_one_record_per_period_and_the_id_is_the_contracts():
    records = regions.periods(131, TO, FakeKlass())
    by_id = {r["id"]: r for r in records}
    assert len(records) == 6
    old = by_id["region:131:0101@1838-01-01"]
    assert (old["valid_to"], old["valid_from_is_first_day_in_klass"], old["level"], old["unspecified"]) == ("2020-01-01", True, "kommune", False)
    assert by_id["region:131:3001@2020-01-01"]["valid_to"] == "2024-01-01"
    renamed = by_id["region:131:3001@2024-01-01"]
    assert renamed["name"] == "Storby - Stuorra" and renamed["valid_to"] is None       # a name change starts a new period; this one is open
    assert by_id["region:131:9999@1838-01-01"]["unspecified"] is True
    assert all(r["id"] == contract_region_id(r["klass"], r["code"], r["valid_from"]) for r in records)
    assert [r["code"] for r in regions.valid_on(records, "2019-06-01")] == ["0101", "0102", "0301", "9999"]
    assert [r["code"] for r in regions.valid_on(records, "2020-01-01")] == ["0301", "3001", "9999"]


def test_changes_are_klass_rows_tied_to_the_periods_on_each_side():
    get = FakeKlass()
    records = regions.periods(131, TO, get)
    moved = regions.changes(131, TO, records, get)
    assert [(c["kind"], c["old_code"], c["new_code"], c["old_region"], c["new_region"]) for c in moved] == [
        ("code", "0101", "3001", "region:131:0101@1838-01-01", "region:131:3001@2020-01-01"),
        ("code", "0102", "3001", "region:131:0102@1838-01-01", "region:131:3001@2020-01-01"),       # a merger: two rows, one new code
        ("name", "3001", "3001", "region:131:3001@2020-01-01", "region:131:3001@2024-01-01")]
    assert moved[0]["id"] == "region_change:131:0101>3001@2020-01-01"


def test_run_writes_files_and_passes_its_checks(tmp_path):
    manifest = run_regions(tmp_path, TO, "2026-12-19T12:00:00Z", FakeKlass())
    assert manifest["ok"] and manifest["failures"] == [] and manifest["records"] == 12 and manifest["changes"] == 5
    kommune = manifest["classifications"]["131"]
    assert kommune["regions_on"] == {"2019-06-01": 3, "2020-06-01": 2, "2024-06-01": 2, "2026-06-01": 2}        # without "Uoppgitt"
    assert kommune["codes_gone_between_first_and_last_check_date"] == 2 and kommune["codes_gone_without_a_change_row"] == []
    assert manifest["classifications"]["127"]["changes_cover_from"] == "2003-01-01" and len(manifest["classifications"]["127"]["changes_refused_from"]) == 1
    assert manifest["classifications"]["131"]["changes_cover_from"] == regions.FIRST_DAY
    assert manifest["kostra_table"] == {"table": "12367", "four_digit_region_codes": 4, "with_a_kommune_period": 3, "not_a_kommune_code_in_klass": ["2111"]}
    assert manifest["licence"]["verified"] is False
    rows = [json.loads(line) for line in (tmp_path / REGIONS_FILE).read_text("utf-8").splitlines()]
    assert len(rows) == 12 and rows[0]["provenance"]["source"] == "ssb_klass" and rows[0]["provenance"]["licence_verified"] is False
    assert len((tmp_path / REGION_CHANGES_FILE).read_text("utf-8").splitlines()) == 5
    assert json.loads((tmp_path / REGIONS_MANIFEST).read_text("utf-8"))["outputs"][REGIONS_FILE]["records"] == 12


def test_a_bydel_code_gone_without_a_row_of_change_is_said_and_does_not_fail(tmp_path):
    manifest = run_regions(tmp_path, TO, "2026-12-19T12:00:00Z", FakeKlass())
    assert manifest["classifications"]["103"]["codes_gone_without_a_change_row"] == ["120101"] and manifest["ok"]


def test_a_kommune_code_gone_without_a_row_of_change_fails(tmp_path):
    changes = {**CHANGES, 131: CHANGES[131][1:]}
    manifest = run_regions(tmp_path, TO, "2026-12-19T12:00:00Z", FakeKlass(changes=changes))
    assert manifest["ok"] is False and manifest["failures"] == ["code_gone_without_a_change_row"]
    assert manifest["classifications"]["131"]["codes_gone_without_a_change_row"] == ["0101"]


def test_periods_that_differ_from_codes_at_fail(tmp_path):
    manifest = run_regions(tmp_path, TO, "2026-12-19T12:00:00Z", FakeKlass(codes_at_extra=("7777",)))
    assert manifest["ok"] is False and "periods_differ_from_codes_at" in manifest["failures"]
    assert manifest["classifications"]["131"]["differs_from_codes_at"][0]["only_in_codes_at"] == ["7777"]


class _TimesOut(FakeKlass):
    def __call__(self, url):
        if "/changes.json" in url and "/131/" in url:
            raise SourceError(f"{url} could not be read: TimeoutError")
        return super().__call__(url)


def test_only_a_404_makes_the_list_of_changes_start_later(tmp_path):
    """A timeout on the kommune list must not give an ok run that covers from 2003."""
    with pytest.raises(SourceError):
        regions.build(TO, _TimesOut())
    # and where Klass answers 404 for kommuner too, the run is written and fails its check
    manifest = run_regions(tmp_path, TO, "2026-12-19T12:00:00Z", FakeKlass(refuse_full_history=(127, 131)))
    assert manifest["ok"] is False and manifest["failures"] == ["changes_of_kommune_or_fylke_not_from_the_first_day"]
    assert manifest["classifications"]["131"]["changes_cover_from"] == "2003-01-01"


class _AlwaysRefuse(FakeKlass):
    def __call__(self, url):
        if "/changes.json" in url:
            raise SourceError(f"HTTP 404 from {url}")
        return super().__call__(url)


def test_no_list_of_changes_at_all_is_a_source_error():
    with pytest.raises(SourceError):
        regions.build(TO, _AlwaysRefuse())
