"""Finland: a JSON source mapped to the same record shape."""

from __future__ import annotations

import pytest

from conftest import RETRIEVED_AT, SHA
from public_services import __main__ as cli
from public_services import model as m
from public_services import vocab as v
from public_services.http import NotFound, SourceError
from public_services.model import uri
from public_services.sources import ptv

PTV_ID = "c4b4694d-c758-4a84-9088-a5bfe9bac2e1"
PTV_ORG = "97b5355c-1d74-407b-9508-452b376be153"
PIN = "2026-12-18T12:00:00"


def ptv_service(**changes):
    service = {
        "id": PTV_ID,
        "modified": "2025-09-09T11:42:26.350858",
        "generalDescriptionId": "e4315af5-abcb-45a0-ab00-688e7ecd5313",
        "areaType": "LimitedType",
        "serviceNames": [
            {"language": "fi", "value": "Varhaiskasvatus", "type": "Name"},
            {"language": "fi", "value": "Päivähoito", "type": "AlternativeName"},
        ],
        "serviceDescriptions": [
            {"language": "fi", "value": "Lyhyt", "type": "Summary"},
            {"language": "fi", "value": "Pitkä kuvaus", "type": "Description"},
        ],
        "keywords": [{"value": "päivähoito", "language": "fi"}],
        "organizations": [
            {"organization": {"id": PTV_ORG, "name": "Pyhtään kunta"}, "roleType": "Responsible"},
            {"organization": {"id": "00000000-0000-0000-0000-000000000000", "name": "Tuottaja"}, "roleType": "Producer"},
            {"organization": None, "roleType": "Responsible"},
        ],
        "targetGroups": [{"name": [{"value": "Children and families", "language": "en"}], "uri": "http://old/kr", "newUri": "http://uri.suomi.fi/codelist/ptv/ptvkohderyhmat/code/KR1.2"}],
        "lifeEvents": [{"name": [{"value": "Having a child", "language": "en"}], "code": "KE1", "uri": "http://urn.fi/URN:NBN:fi:au:ptvl:v3001", "newUri": None}],
        "serviceClasses": [{"name": [{"value": "Early childhood education", "language": "en"}], "newUri": "http://uri.suomi.fi/codelist/ptv/ptvserclass2/code/P3.4"}],
        "ontologyTerms": [{"name": [{"value": "daghem", "language": "sv"}], "uri": "http://www.yso.fi/onto/koko/p69458"}],
        "areas": [{"type": "Municipality", "municipalities": [{"code": "624", "name": [{"value": "Pyhtää", "language": "fi"}]}]}],
        "legislation": [{"names": [{"value": "Varhaiskasvatuslaki", "language": "fi"}], "webPages": [{"url": "https://www.finlex.fi/fi/laki/ajantasa/2018/20180540", "language": "fi"}]}],
    }
    service.update(changes)
    return service


def build(services):
    return m.build_records(ptv.rows_for(services), ptv.PROFILE, RETRIEVED_AT, SHA)


def test_ptv_service_maps_to_the_same_record_shape():
    services, links = build([ptv_service()])
    (s,) = services
    assert s["id"] == f"service:ptv:{PTV_ID}" and s["jurisdiction"] == "FI"
    assert s["title"] == {"fi": "Varhaiskasvatus"} and s["description"] == {"fi": "Pitkä kuvaus"}
    assert s["keywords"] == [{"lang": "fi", "value": "päivähoito"}]
    assert [(a["id"], a["id_scheme"], a["name"]) for a in s["competent_authority"]] == [
        (PTV_ORG, "fi-ptv-organization", {"und": "Pyhtään kunta"})
    ]
    assert s["audiences"] == [{"uri": "http://uri.suomi.fi/codelist/ptv/ptvkohderyhmat/code/KR1.2", "label": {"en": "Children and families"}}]
    assert s["events"] == [{"uri": "http://urn.fi/URN:NBN:fi:au:ptvl:v3001", "kind": "life_event", "label": {"en": "Having a child"}}]
    assert s["thematic_areas"][0]["label"] == {"en": "Early childhood education"}
    assert s["classifications"][0]["uri"] == "http://www.yso.fi/onto/koko/p69458"
    assert s["spatial"] == [{"uri": "urn:ogl:fi:municipality:624", "label": {"fi": "Pyhtää"}}]
    assert s["other_predicates"] == [ptv.DCT_IS_VERSION_OF]
    assert s["provenance"]["licence"] == "CC0-1.0" and s["provenance"]["licence_verified"] is False
    assert "avoindata.fi/data/en/dataset/palvelutietovaranto" in ptv.PROFILE.licence_evidence
    assert ptv.PROFILE.licence_evidence.endswith("written confirmation requested from Digdir / DVV")
    (link,) = links
    assert link["pattern"] == "legal_resource" and link["predicate"] == v.CV_HAS_LEGAL_RESOURCE
    assert link["legal_resource_title"] == {"fi": "Varhaiskasvatuslaki"}
    assert link["target_url"] == "https://www.finlex.fi/fi/laki/ajantasa/2018/20180540"
    assert link["target_eli"] is None and link["target_in_current_law"] is None  # no Finnish law reference yet
    assert m.validate(services, links, 1, ptv.PROFILE)["ok"] is True


def test_ptv_events_carry_the_types_and_identifier_the_eu_rules_need():
    rows = ptv.to_rows(ptv_service())
    event = "http://urn.fi/URN:NBN:fi:au:ptvl:v3001"
    assert (event, v.RDF_TYPE, uri(v.CV_EVENT)) in rows and (event, v.RDF_TYPE, uri(v.CV_LIFE_EVENT)) in rows
    assert (event, v.DCT_IDENTIFIER, m.lit("KE1")) in rows


def test_ptv_nationwide_service_and_summary_fallback():
    service = ptv_service(areaType="Nationwide", areas=[], serviceDescriptions=[{"language": "fi", "value": "Lyhyt", "type": "Summary"}])
    (s,), _ = build([service])
    assert s["spatial"] == [{"uri": ptv.COUNTRY_FI, "label": {}}]
    assert s["description"] == {"fi": "Lyhyt"}
    assert (ptv.COUNTRY_FI, v.RDF_TYPE, uri(v.DCT_LOCATION)) in ptv.to_rows(service)


# ------------------------------------------------------------------- fetching


class FakePtv:
    def __init__(self, ids, gone=(), late=(), modified=None, page_size=100):
        self.ids, self.gone, self.late, self.modified = ids, set(gone), set(late), modified or {}
        self.page_size, self.calls = page_size, []

    def _service(self, i):
        return ptv_service(id=i, modified=self.modified.get(i, "2025-01-01T00:00:00.000"))

    def __call__(self, url):
        self.calls.append(url)
        if "/Service?page=" in url:
            page = int(url.split("page=")[1].split("&")[0])
            chunk = self.ids[(page - 1) * self.page_size : page * self.page_size]
            return {"pageCount": -(-len(self.ids) // self.page_size), "itemList": [{"id": i} for i in chunk]}
        if "guids=" in url:
            wanted = [i for i in url.split("guids=")[1].split(",") if i not in self.gone and i not in self.late]
            if not wanted:
                raise NotFound(url)
            return [self._service(i) for i in wanted]
        single = url.rsplit("/", 1)[1]
        if single in self.gone:
            raise NotFound(url)
        return self._service(single)


def make_ids(n):
    return [f"{i:08d}-0000-0000-0000-000000000000" for i in range(n)]


def test_ptv_run_reads_ids_in_batches_with_a_pinned_listing(tmp_path):
    fake = FakePtv(make_ids(250))
    report = cli.run_ptv(tmp_path, None, RETRIEVED_AT, fake)
    assert report["ok"] is True and report["service_count"] == 250
    assert report["listing_pinned_before"] == PIN
    listing = [c for c in fake.calls if "/Service?page=" in c]
    assert len(listing) == 3 and all(c.endswith(f"&dateBefore={PIN}") for c in listing)
    assert sum("/Service/list" in c for c in fake.calls) == 3
    assert cli.run_ptv(tmp_path / "limited", 120, RETRIEVED_AT, FakePtv(make_ids(250)))["service_count"] == 120


def test_ptv_ids_listed_but_not_served_are_explained_not_dropped(tmp_path):
    ids = make_ids(205)
    gone = {ids[3], ids[150]} | set(ids[200:])  # the last batch holds only IDs that are gone
    report = cli.run_ptv(tmp_path, None, RETRIEVED_AT, FakePtv(ids, gone=gone, late=[ids[7]]))
    assert report["ok"] is True
    assert report["listed_ids"] == 205 and report["service_count"] == 198
    assert sorted(report["listed_but_not_served"]) == sorted(gone)


def test_ptv_services_modified_after_the_pin_are_left_out_and_reported(tmp_path):
    ids = make_ids(10)
    changed = {ids[2]: "2026-12-18T12:00:01.000", ids[5]: "2026-12-19T08:00:00"}
    untouched = {ids[6]: "2026-12-18T12:00:00.000"}  # exactly at the pin: kept
    report = cli.run_ptv(tmp_path, None, RETRIEVED_AT, FakePtv(ids, modified=changed | untouched))
    assert report["ok"] is True and report["service_count"] == 8
    assert sorted(report["left_out_modified_after_pin"]) == [ids[2], ids[5]]


def test_ptv_other_errors_are_not_swallowed(tmp_path):
    def fetch(url):
        if "/Service?page=" in url:
            return {"pageCount": 1, "itemList": [{"id": PTV_ID}]}
        raise SourceError("gave up after 5 attempts; last problem: HTTP 503")

    with pytest.raises(SourceError, match="HTTP 503"):
        cli.run_ptv(tmp_path, None, RETRIEVED_AT, fetch)


@pytest.mark.parametrize("answer", [[], {"itemList": []}, {"pageCount": 1}, {"pageCount": 1, "itemList": "x"}, None])
def test_ptv_malformed_listing_stops_the_run(tmp_path, answer):
    with pytest.raises(SourceError, match="PTV listing"):
        cli.run_ptv(tmp_path, None, RETRIEVED_AT, lambda url: answer)


def test_ptv_malformed_batch_stops_the_run(tmp_path):
    def fetch(url):
        return {"pageCount": 1, "itemList": [{"id": PTV_ID}]} if "page=" in url else {"error": "x"}

    with pytest.raises(SourceError, match="not a list"):
        cli.run_ptv(tmp_path, None, RETRIEVED_AT, fetch)


def test_pin_uses_the_only_date_format_the_api_accepts():
    assert ptv.pin_from("2026-12-18T14:56:08Z") == "2026-12-18T14:56:08"
