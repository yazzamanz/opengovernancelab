"""Impact query from a law or section (issue #18, without cost). Small hand-made inputs, no packs."""

from __future__ import annotations

import json

from ogl_ontology import groups
from ogl_ontology.groups import users as user_layer
from ogl_ontology.impact import impact
from ogl_ontology.impact.__main__ import main
from ogl_ontology.links import BasedOnIndex

HOL = "2011-06-24-30"
LAWS = {HOL: "https://lovdata.no/eli/lov/2011/06/24/30", "2005-06-17-64": None, "2023-06-09-30": None,
        "2021-06-18-97": None, "1997-06-13-44": None}
BASED_ON = [
    {"from_id": "forskrift:2010-11-12-1426", "href": f"lov/{HOL}/§3-2", "edge_id": "e1"},
    {"from_id": "forskrift:2010-11-12-1426", "href": f"lov/{HOL}/§3-1", "edge_id": "e2"},
    {"from_id": "forskrift:2016-10-28-1250", "href": f"lov/{HOL}/§3-1", "edge_id": "e3"},
    {"from_id": "forskrift:2005-12-16-1478", "href": "lov/2005-06-17-64/§2", "edge_id": "e4"},
]
REGULATIONS = {
    "forskrift:2010-11-12-1426": {"id": "forskrift:2010-11-12-1426", "title": "Lang tittel", "short_title": "Verdighetsgarantiforskriften", "eli": "https://lovdata.no/eli/forskrift/2010/11/12/1426"},
    "forskrift:2016-10-28-1250": {"id": "forskrift:2016-10-28-1250", "title": "Forskrift om ledelse", "short_title": None, "eli": None},
}
SERVICE_LINKS = [
    {"id": "link:a", "from": "service:x:1", "service_uri": "https://example.org/1", "link_class": "asserted",
     "target_url": f"https://lovdata.no/dokument/NL/lov/{HOL}/§3-2"},
    {"id": "link:b", "from": "service:x:1", "service_uri": "https://example.org/1", "link_class": "asserted",
     "target_url": f"https://lovdata.no/dokument/NL/lov/{HOL}"},
    {"id": "link:c", "from": "service:x:2", "service_uri": "https://example.org/2", "link_class": "asserted",
     "target_url": f"https://lovdata.no/dokument/NL/lov/{HOL}/§4-1"},
    {"id": "link:d", "from": "service:x:3", "service_uri": "https://example.org/3", "link_class": "asserted",
     "target_url": "https://lovdata.no/dokument/NL/lov/1997-06-13-44/§12-2"},
]
AGE_CODES = [f"{a:03d}" for a in range(105)] + ["105+"]


def population(code, each):
    base = {"type": "population_by_age", "region_klass": 131, "region_code": code, "region_name": f"K{code}",
            "region_valid_from": "2024-01-01", "age_codes": AGE_CODES}
    return [{**base, "table": "ssb:table:07459", "series": "registered", "alternative": None, "years": {"2026": [each] * 106}},
            {**base, "table": "ssb:table:14746", "series": "projected", "alternative": "MMMM",
             "years": {"2030": [each * 2] * 106, "2040": [each * 2] * 106, "2050": [each * 3] * 106}}]


def observation(code, users):
    return {"table": "ssb:table:12003", "contents_code": "KOSomsorgantbruk0000", "region_code": code,
            "dimensions": {"KOKalder0000": "F080-120", "KOKTenesteGrp0000": "A"}, "years": {"2025": users},
            "status": {} if users is not None else {"2025": ":"}}


def inputs():
    links = groups.group_links(laws=LAWS)
    profiles = groups.kommune_profiles(population("0301", 10) + population("3101", 1), links)
    user_layer.add_users(profiles, [observation("0301", 52), observation("3101", None)])
    return {"based_on": BasedOnIndex(BASED_ON, LAWS), "regulations": REGULATIONS, "service_links": SERVICE_LINKS,
            "group_links": links, "profiles": profiles, "laws": LAWS}


def test_section_query_follows_every_link():
    record = impact(f"LOV-{HOL} § 3-2", **inputs())
    assert record["type"] == "impact_query"
    assert record["query"]["document"] == f"law:{HOL}" and record["query"]["section_number"] == "3-2"
    assert record["query"]["status"] == "ok" and record["query"]["section"] is None  # no section index given
    assert [(r["id"], r["match"], r["based_on_sections"]) for r in record["regulations"]] == [
        ("forskrift:2010-11-12-1426", "section", ["3-1", "3-2"]), ("forskrift:2016-10-28-1250", "same_law", ["3-1"])]
    assert record["regulations"][0]["title"] == "Verdighetsgarantiforskriften"
    assert record["regulations"][1]["title"] == "Forskrift om ledelse"
    assert [(s["id"], s["match"], s["links"]) for s in record["services"]] == [
        ("service:x:1", "section", ["link:a", "link:b"]), ("service:x:2", "same_law", ["link:c"])]
    assert [(a["id"], a["match"]) for a in record["service_areas"]] == [
        ("service_area:helsestasjon-skolehelse", "section"), ("service_area:omsorgstjenester", "section")]
    assert record["groups"] == ["group:age:0-20", "group:age:67+", "group:age:80+"]
    assert record["totals"]["kommuner_with_people_figures"] == 2
    assert record["totals"]["regulations_matching_the_query"] == 1 and record["totals"]["regulations"] == 2
    assert record["query"]["scope"] == "section" and record["people"]["status"] == "ok"
    assert record["not_answered"] and "cost" in record["not_answered"][0]


def test_kommune_rows_and_totals():
    record = impact(f"LOV-{HOL} § 3-2", **inputs())
    oslo, halden = record["kommuner"]
    assert oslo["region_id"] == "region:131:0301@2024-01-01"
    old = next(g for g in oslo["groups"] if g["group_id"] == "group:age:80+")
    assert old["registered"] == 26 * 10 and old["projected"] == {"2030": 520, "2040": 520, "2050": 780}
    (measure,) = old["measures"]
    assert measure["measure_id"] == "measure:omsorg:heimeteneste-80" and measure["users"] == 52
    assert measure["per_100_residents"] == 20.0
    assert measure["estimate"] == {"method": "constant_rate", "alternative": "MMMM", "is_ssb_figure": False,
                                   "users": {"2030": 104, "2040": 104, "2050": 156}}
    assert old["service_areas"] == ["service_area:omsorgstjenester"]
    held = next(g for g in halden["groups"] if g["group_id"] == "group:age:80+")["measures"][0]
    assert held["users"] is None and held["estimate"] is None
    total = record["totals"]["groups"]["group:age:80+"]
    assert total["registered"] == 26 * 11 and total["projected"]["2050"] == 26 * 33 and total["kommuner"] == 2
    assert total["measures"]["measure:omsorg:heimeteneste-80"] == {
        "label": "Brukere av heimeteneste 80 år og over", "service_area": "service_area:omsorgstjenester",
        "year": "2025", "users": 52, "kommuner_with_figure": 1,
        "estimate": {"method": "constant_rate", "alternative": "MMMM", "is_ssb_figure": False,
                     "users": {"2030": 104, "2040": 104, "2050": 156}}}
    assert total["service_areas"] == ["service_area:omsorgstjenester"]
    assert "group:age:1-5" not in record["totals"]["groups"]


def test_whole_law_query_matches_everything_under_the_law():
    record = impact(f"LOV-{HOL}", **inputs())
    assert record["query"]["scope"] == "law"
    assert {r["match"] for r in record["regulations"]} == {"law"}
    assert {s["match"] for s in record["services"]} == {"law"}
    assert {a["match"] for a in record["service_areas"]} == {"law"}
    assert record["totals"]["regulations_matching_the_query"] == record["totals"]["regulations"] == 2
    assert record["people"]["status"] == "ok" and len(record["kommuner"]) == 2  # asked for the law: its areas count


def test_other_section_of_the_same_law_is_a_law_match():
    record = impact(f"LOV-{HOL} § 4-1", **inputs())
    assert [(s["id"], s["match"]) for s in record["services"]] == [("service:x:1", "same_law"), ("service:x:2", "section")]
    assert {a["match"] for a in record["service_areas"]} == {"same_law"}
    # the service areas rest on § 3-2, not § 4-1: they are listed, but give no people figures
    assert record["kommuner"] == [] and record["groups"] == [] and record["totals"]["groups"] == {}
    assert record["people"]["status"] == "no_service_area_rests_on_this"
    assert "does not mean" in record["people"]["explanation"]


def test_section_index_is_used():
    class Index:
        def sections(self, lov_id):
            return {"3-2": ["section:2011-06-24-30:kapittel-3-paragraf-2"]}

    found = impact(f"LOV-{HOL} § 3-2", **inputs(), section_index=Index())
    assert found["query"]["section"] == "section:2011-06-24-30:kapittel-3-paragraf-2"
    missing = impact(f"LOV-{HOL} § 99", **inputs(), section_index=Index())
    assert missing["query"]["status"] == "section_not_found_in_law_graph" and missing["query"]["section"] is None
    assert missing["kommuner"] == [] and missing["totals"]["groups"] == {}


def test_a_law_with_a_service_but_no_service_area_has_no_kommuner():
    record = impact("https://lovdata.no/dokument/NL/lov/1997-06-13-44/§12-2", **inputs())
    assert [s["id"] for s in record["services"]] == ["service:x:3"]
    assert record["kommuner"] == [] and record["service_areas"] == []
    assert record["totals"]["kommuner_with_people_figures"] == 0
    assert record["people"]["status"] == "no_service_area_rests_on_this"


def test_what_is_not_a_law_is_refused():
    for ref in ("FOR-2010-11-12-1426", "noe helt annet"):
        record = impact(ref, **inputs())
        assert record["query"]["status"] == "not_a_law_reference"
        assert record["regulations"] == [] and record["kommuner"] == []
    gone = impact("LOV-1970-01-16-1", **inputs())
    assert gone["query"]["status"] == "law_not_in_current_pack"


def test_cli_prints_a_summary_and_writes_the_record(tmp_path, capsys, monkeypatch):
    data = inputs()
    reg = tmp_path / "reg"
    reg.mkdir()
    write = lambda path, rows: path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
    write(reg / "based_on.jsonl", BASED_ON)
    write(reg / "regulations.jsonl", REGULATIONS.values())
    write(tmp_path / "links.jsonl", SERVICE_LINKS)
    write(tmp_path / "groups.jsonl", data["group_links"])
    write(tmp_path / "profiles.jsonl", data["profiles"])
    code = main([f"LOV-{HOL} § 3-2", "--regulations", str(reg), "--service-links", str(tmp_path / "links.jsonl"),
                 "--group-links", str(tmp_path / "groups.jsonl"), "--profiles", str(tmp_path / "profiles.jsonl"),
                 "--kommune", "0301", "--out", str(tmp_path / "out.json")])
    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    assert "kommuner" not in summary and summary["kommune"]["region_code"] == "0301"
    assert [r["id"] for r in summary["regulations"]] == ["forskrift:2010-11-12-1426"]  # not the same_law hit
    assert summary["totals"]["regulations"] == 2
    assert len(json.loads((tmp_path / "out.json").read_text("utf-8"))["kommuner"]) == 2


def test_cli_lists_every_regulation_for_a_whole_law(tmp_path, capsys):
    data = inputs()
    reg = tmp_path / "reg"
    reg.mkdir()
    write = lambda path, rows: path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
    write(reg / "based_on.jsonl", BASED_ON)
    write(reg / "regulations.jsonl", REGULATIONS.values())
    for name, rows in (("links", SERVICE_LINKS), ("groups", data["group_links"]), ("profiles", data["profiles"])):
        write(tmp_path / f"{name}.jsonl", rows)
    main([f"LOV-{HOL}", "--regulations", str(reg), "--service-links", str(tmp_path / "links.jsonl"),
          "--group-links", str(tmp_path / "groups.jsonl"), "--profiles", str(tmp_path / "profiles.jsonl")])
    assert len(json.loads(capsys.readouterr().out)["regulations"]) == 2


def test_section_query_takes_people_only_from_areas_on_that_section():
    """opplæringslova § 2-1 is grunnskole; SFO (§ 4-5) and vgo (§ 5-1) are the same law and must not add people."""
    data = inputs()
    record = impact("LOV-2023-06-09-30 § 2-1", **data)
    assert {(a["id"], a["match"]) for a in record["service_areas"]} == {
        ("service_area:grunnskole", "section"), ("service_area:skolefritidsordning", "same_law"),
        ("service_area:vidaregaande-opplaering", "same_law")}
    assert record["groups"] == ["group:age:6-15"] and list(record["totals"]["groups"]) == ["group:age:6-15"]
    assert all([g["group_id"] for g in k["groups"]] == ["group:age:6-15"] for k in record["kommuner"])
