"""KOSTRA service users: connector fetch and the measures on kommune profiles (issue #43). No network."""

from __future__ import annotations

import json
from itertools import product
from urllib.parse import parse_qs, urlparse

import pytest

from ogl_ontology import groups
from ogl_ontology.groups import users as user_layer
from ssb_pxweb import production, topics, users
from ssb_pxweb.__main__ import USERS_FILE, USERS_MANIFEST, run_service_users

KOMMUNER = [{"code": "0301", "name": "Oslo - Oslove", "valid_from": "2026-01-01"},
            {"code": "3101", "name": "Halden", "valid_from": "2024-01-01"}]
REGIONS = ["0301", "3101", "0101", "EAK", "EAKUO"]
WITHHELD = ("12003", "3101", "KOKalder0000=F067-079")  # one cell SSB gives no figure for


def number(table, region, contents, others):
    return (int(table) % 97) * 1000 + REGIONS.index(users.NATIONAL if region == "0" else region) * 100 + sum(map(ord, contents + "".join(others))) % 89


class FakeSsb:
    def __init__(self, regions=REGIONS):
        self.regions = regions

    def __call__(self, url):
        parsed = urlparse(url)
        if "/klass/" in url and "codesAt" in url:
            return {"codes": [{"code": k["code"], "name": k["name"]} for k in KOMMUNER]}
        if "/klass/" in url and "changes.json" in url:
            return {"codeChanges": []}
        if "/klass/" in url:
            return {"codes": [{"code": k["code"], "name": k["name"], "validFromInRequestedRange": k["valid_from"],
                               "validToInRequestedRange": "2026-01-02"} for k in KOMMUNER]}
        table = parsed.path.split("/tables/")[1].split("/")[0]
        query = {k[len("valueCodes["):-1]: v[0] for k, v in parse_qs(parsed.query).items() if k.startswith("valueCodes[")}
        five = table in ("12143", "12051", "11906", "12905", *topics.TABLES)
        quarters = topics.QUARTERLY.get(table)   # a table by quarter answers with quarters
        assert query["Tid"] in ((f"top({quarters})",) if quarters else ("top(5)",) if five and table not in {*users.TABLES, *production.COUNTS} else ("top(5)", "top(1)") if five else ("top(1)",)) and "*" in (query.get(users.REGION), query.get("Region"))
        region = users.REGION if users.REGION in query else "Region"   # what the tables outside KOSTRA call it
        other_names = [n for n in query if n not in (region, "ContentsCode", "Tid")]
        dims = {region: [topics.region_of(table)[1] if r == users.NATIONAL else r for r in self.regions] if region == "Region" else self.regions, **{n: ["202", "373", "FGK9"] if query[n] == "*" else query[n].split(",") for n in other_names},
                "ContentsCode": query["ContentsCode"].split(","), "Tid": [f"{y}K{q}" for y in (2024, 2025, 2026) for q in (1, 2, 3, 4)][:-1] if quarters else ["2024", "2025"] if query["Tid"] == "top(5)" else ["2025"]}
        names = list(dims)
        values, status = [], {}
        for position, key in enumerate(product(*dims.values())):
            cell = dict(zip(names, key))
            others = [f"{n}={cell[n]}" for n in other_names]
            if (table, cell[region]) == WITHHELD[:2] and WITHHELD[2] in others and "KOKTenesteGrp0000=B" in others:
                values.append(None)
                status[str(position)] = ":"
            else:
                values.append(number(table, cell[region], cell["ContentsCode"], others))
        return {"class": "dataset", "label": f"{table}: test", "updated": "2026-06-15T06:00:00Z", "id": names,
                "size": [len(dims[n]) for n in names], "value": values, "status": status,
                "dimension": {n: {"category": {"index": {c: i for i, c in enumerate(dims[n])},
                                               "label": {c: f"label {c}" for c in dims[n]}}} for n in names}}


def test_build_writes_one_record_per_kommune_and_cell():
    records, facts = users.build(KOMMUNER, get=FakeSsb(), retrieved_at="2026-12-19T12:00:00Z")
    assert len(records) == 2 * (1 + 2 + 2 + 12)
    assert len({r["id"] for r in records}) == len(records)
    assert {r["region_code"] for r in records} == {"0301", "3101"}  # 0101 and EAK are not kommuner on the date
    one = next(r for r in records if r["id"] == "ssb:table:14522:KOSbhgbarn0000:"
               "KOKalder0000=F001-005;KOKeierforhold0000=0;KOKoppholdstid0000=0000:3101")
    assert one["years"] == {"2025": number("14522", "3101", "KOSbhgbarn0000",
                                           ["KOKalder0000=F001-005", "KOKeierforhold0000=0", "KOKoppholdstid0000=0000"])}
    assert one["status"] == {} and one["table"] == "ssb:table:14522" and one["region_valid_from"] == "2024-01-01"
    assert one["dimension_labels"]["KOKalder0000"] == "label F001-005"
    assert facts["tables"]["12003"]["cells_expected_per_kommune"] == 12
    assert facts["tables"]["14522"]["year"] == "2025"
    assert len(facts["tables"]["12275"]["national"]) == 2


def test_a_cell_without_a_figure_keeps_the_mark_and_no_value():
    records, facts = users.build(KOMMUNER, get=FakeSsb())
    held = [r for r in records if r["status"]]
    assert len(held) == 1
    assert held[0]["region_code"] == "3101" and held[0]["years"] == {"2025": None} and held[0]["status"] == {"2025": ":"}
    assert facts["tables"]["12003"]["cells_without_value"] == 1 and facts["tables"]["12003"]["marks"] == [":"]


def test_run_fails_when_a_kommune_is_missing(tmp_path):
    manifest = run_service_users(tmp_path, "2026-01-01", "2026-12-19T12:00:00Z", FakeSsb(regions=["0301", "EAK"]))
    assert not manifest["ok"] and manifest["failures"] == ["kommune_missing_in_table"]
    assert manifest["tables"]["11980"]["kommuner_not_in_table"] == ["3101"]


def test_run_writes_files(tmp_path):
    manifest = run_service_users(tmp_path, "2026-01-01", "2026-12-19T12:00:00Z", FakeSsb())
    assert manifest["ok"] and manifest["records"] == 34
    assert len((tmp_path / USERS_FILE).read_text(encoding="utf-8").splitlines()) == 34
    assert json.loads((tmp_path / USERS_MANIFEST).read_text())["klass_date"] == "2026-01-01"


def test_every_measure_names_cells_the_connector_fetches():
    for measure in user_layer.load_measures():
        spec = users.TABLES[measure["table"]]
        assert measure["contents_code"] in spec["contents"], measure["id"]
        for cell in measure["cells"]:
            for part in cell.split(";"):
                name, code = part.split("=")
                assert code in spec["select"][name], (measure["id"], part)
            assert len(cell.split(";")) == len(spec["select"]), measure["id"]


def test_measures_belong_to_a_curated_link():
    pairs = {(l["from"], l["to"]) for l in groups.group_links()}
    measures = user_layer.load_measures()
    assert len(measures) == 10
    assert all((m["service_area"], m["group_id"]) in pairs for m in measures)
    both = next(m for m in measures if m["id"] == "measure:omsorg:heimeteneste-67")
    assert both["cells"] == ["KOKTenesteGrp0000=A;KOKalder0000=F067-079", "KOKTenesteGrp0000=A;KOKalder0000=F080-120"]


def profiles_for(code, registered, projected):
    age_codes = [f"{a:03d}" for a in range(105)] + ["105+"]
    base = {"type": "population_by_age", "region_klass": 131, "region_code": code, "region_name": "Testvik",
            "region_valid_from": "2024-01-01", "age_codes": age_codes}
    return [
        {**base, "table": "ssb:table:07459", "series": "registered", "alternative": None, "years": {"2026": [registered] * 106}},
        {**base, "table": "ssb:table:14746", "series": "projected", "alternative": "MMMM",
         "years": {"2030": [projected] * 106, "2040": [projected] * 106, "2050": [registered] * 106}},
    ]


def test_users_rate_and_estimate_per_kommune():
    observations, _ = users.build(KOMMUNER, get=FakeSsb())
    population = profiles_for("0301", 10, 20) + profiles_for("3101", 100, 50)
    profiles = groups.kommune_profiles(population, groups.group_links())
    user_layer.add_users(profiles, observations)
    by_code = {p["region_code"]: p for p in profiles}

    def measure(code, group_id, measure_id):
        group = next(g for g in by_code[code]["groups"] if g["group_id"] == group_id)
        return next(m for a in group["service_areas"] for m in a["measures"] if m["measure_id"] == measure_id)

    oslo = measure("0301", "group:age:1-5", "measure:barnehage:barn")
    halden = measure("3101", "group:age:1-5", "measure:barnehage:barn")
    cells = ["KOKalder0000=F001-005", "KOKeierforhold0000=0", "KOKoppholdstid0000=0000"]
    assert oslo["users"] == number("14522", "0301", "KOSbhgbarn0000", cells)
    assert halden["users"] == number("14522", "3101", "KOSbhgbarn0000", cells) != oslo["users"]  # not shared between kommuner
    assert oslo["per_100_residents"] == round(100 * oslo["users"] / 50, 1)
    assert oslo["estimate"] == {"method": "constant_rate", "alternative": "MMMM", "is_ssb_figure": False,
                                "users": {"2030": round(oslo["users"] / 50 * 100), "2040": round(oslo["users"] / 50 * 100),
                                          "2050": oslo["users"]}}
    assert oslo["year"] == "2025" and oslo["residents_year"] == "2026" and oslo["table"] == "ssb:table:14522"

    summed = measure("0301", "group:age:67+", "measure:omsorg:institusjon-67")
    assert summed["users"] == sum(number("12003", "0301", "KOSomsorgantbruk0000", sorted([f"KOKalder0000={a}", "KOKTenesteGrp0000=B"], key=lambda s: s.split("=")[0] != "KOKalder0000"))
                                  for a in ("F067-079", "F080-120"))
    held = measure("3101", "group:age:67+", "measure:omsorg:institusjon-67")
    assert held["users"] is None and held["marks"] == [":"]
    assert held["per_100_residents"] is None and held["estimate"] is None
    assert measure("3101", "group:age:80+", "measure:omsorg:institusjon-80")["users"] is not None

    summary = user_layer.summarise_users(profiles)
    assert summary["measure:omsorg:institusjon-67"]["kommuner_with_figure"] == 1
    assert summary["measure:barnehage:barn"]["users_sum_of_kommuner"] == oslo["users"] + halden["users"]


def test_no_measures_when_the_connector_has_no_cell():
    profiles = groups.kommune_profiles(profiles_for("0301", 10, 20), groups.group_links())
    user_layer.add_users(profiles, [])
    assert all(a["measures"] == [] for g in profiles[0]["groups"] for a in g["service_areas"])


def test_measure_must_have_a_link(monkeypatch):
    rows = [{"id": "measure:x", "service_area": "service_area:barnehage", "group_id": "group:age:80+", "label_nb": "x",
             "table": "14522", "contents_code": "c", "selection": "a=1"}]
    monkeypatch.setattr(user_layer, "_rows", lambda name: rows)
    with pytest.raises(ValueError):
        user_layer.load_measures()


def test_source_details_give_a_reader_link_and_the_time_each_table_was_fetched():
    from ogl_ontology.groups import source_details
    records = [
        {"table": "ssb:table:14522", "table_updated": "2026-03-16T07:00:00Z", "provenance": {"retrieved_at": "2026-12-19T05:40:44Z"}},
        {"table": "ssb:table:14522", "table_updated": "later", "provenance": {"retrieved_at": "later"}},
        {"table": "ssb:table:07459", "provenance": {}}, None, {"no": "table"}]
    assert source_details(records) == [
        {"table": "ssb:table:07459", "link": "https://www.ssb.no/statbank/table/07459", "retrieved_at": None, "table_updated": None},
        {"table": "ssb:table:14522", "link": "https://www.ssb.no/statbank/table/14522",
         "retrieved_at": "2026-12-19T05:40:44Z", "table_updated": "2026-03-16T07:00:00Z"}]


def test_the_reading_address_is_lovdatas_own_document_path_and_nothing_is_guessed():
    from ogl_ontology.ids import document_url
    assert document_url("NL/lov/2005-06-17-64", "16") == "https://lovdata.no/dokument/NL/lov/2005-06-17-64/§16"
    assert document_url("SF/forskrift/2005-12-16-1477") == "https://lovdata.no/dokument/SF/forskrift/2005-12-16-1477"
    assert document_url("DEL/forskrift/2011-12-16-1253") == "https://lovdata.no/dokument/DEL/forskrift/2011-12-16-1253"
    assert document_url("NL/lov/1814-05-17") == "https://lovdata.no/dokument/NL/lov/1814-05-17"
    for odd in (None, "", "2005-12-16-1477", "forskrift:2005-12-16-1477", "SF/forskrift/../admin", "https://example.org/x"):
        assert document_url(odd) is None
