"""Circulars and guides known by title, day and address (issue #497): the two lists in the repository, the step and the pyramid."""

import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest

from ogl_publish import pyramid
from ogl_publish.build import Build, Input
from ogl_publish.steps import publishedguidance as step

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("published_guidance", ROOT / "scripts" / "published_guidance.py")
script = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = script
spec.loader.exec_module(script)

ROWS = [r for path, _, _ in step.INPUTS.values() for r in step.rows_of(path)]
ROW = {"id": "regjeringen:id1", "title": "Om barnehageloven", "kind": "rundskriv", "issuers": ["Kunnskapsdepartementet"], "published": "2020-02-03", "ministries": ["Kunnskapsdepartementet"], "placed_by": "issuer",
       "url": "https://www.regjeringen.no/no/dokumenter/om/id1/", "publisher_url": None, "listed_in": "regjeringen.no", "read_on": "2026-12-25"}


def test_the_lists_in_the_repository_hold_and_name_no_person():
    assert len(ROWS) > 900 and step.faults(ROWS) == []
    assert min(r["published"] for r in ROWS) >= "2016" and not [r["title"] for r in ROWS if script.names_a_person(r["title"])]
    assert {r["listed_in"] for r in step.rows_of(step.INPUTS[step.CIRCULARS][0])} == {"regjeringen.no"} and {r["listed_in"] for r in step.rows_of(step.INPUTS[step.GUIDES][0])} == {"Kudos"}


# As DFØ's open file of the state budget for 2026 has them (statsregnskapet.no).
@pytest.mark.parametrize("body, ministry", [
    ("Miljødirektoratet", "Klima- og miljødepartementet"), ("Riksantikvaren", "Klima- og miljødepartementet"), ("Husbanken", "Kommunal- og distriktsdepartementet"), ("Kartverket", "Kommunal- og distriktsdepartementet"),
    ("Direktoratet for byggkvalitet", "Kommunal- og distriktsdepartementet"), ("Utdanningsdirektoratet", "Kunnskapsdepartementet"), ("Statped", "Kunnskapsdepartementet"),
    ("Likestillings- og diskrimineringsombudet", "Kultur- og likestillingsdepartementet"), ("Helsedirektoratet", "Helse- og omsorgsdepartementet"), ("Politiet", "Justis- og beredskapsdepartementet")])
def test_a_body_stands_with_the_ministry_whose_budget_it_is_in(body, ministry):
    assert script.BODIES[body] == ministry
    assert all(ministry in r["ministries"] for r in ROWS if r["placed_by"] == "budget" and body in r["issuers"])


def test_sivilombudet_stands_with_stortinget_and_not_because_of_the_budget():
    own = [r for r in ROWS if r["issuers"] == ["Sivilombudet"]]
    assert own and all(r["ministries"] == ["Stortinget"] and r["placed_by"] == "stortinget" for r in own)


def test_two_guides_on_one_list_page_are_two_and_the_same_guide_twice_is_one():
    guide = {**ROW, "id": "kudos:a", "listed_in": "Kudos", "publisher_url": "https://etat.example/dokumenter", "issuers": ["Etaten"], "title": "Veileder om snøskred"}
    rows = [guide, {**guide, "id": "kudos:b", "title": "Veileder om flom"}, {**guide, "id": "kudos:c", "title": "Veileder om  snøskred."}]
    kept, left = script.chosen(rows)
    assert {r["title"] for r in kept} >= {"Veileder om flom"} and len(kept) == 2 and left == {"twice": 1}
    # a circular in regjeringen.no's own list is known by its number there, whatever Kudos calls it
    circular = {**ROW, "publisher_url": ROW["url"]}
    kept, left = script.chosen([{**guide, "publisher_url": "https://www.regjeringen.no/no/id1/"}, circular])
    assert [r["id"] for r in kept] == ["regjeringen:id1"] and left == {"twice": 1}


@pytest.mark.parametrize("change", [{"title": ""}, {"ministries": []}, {"placed_by": "guess"}, {"published": "2020"}, {"url": "https://example.org/id1/"}, {"listed_in": "elsewhere"}])
def test_a_row_that_lacks_something_is_a_fault(change):
    assert step.faults([ROW]) == [] and step.faults([{**ROW, **change}])


def test_the_same_document_twice_is_a_fault():
    assert step.faults([ROW, ROW]) == ["regjeringen:id1 is there 2 times"]


def _built(tmp_path: Path, rows, documents=()) -> Build:
    inputs = [Input(name="law_graph", path=__file__, source="lovdata", licence=None, licence_verified=False, attribution="")]
    for name in step.INPUTS:
        path = tmp_path / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows if (r["listed_in"] == "Kudos") == (name == step.GUIDES)), "utf-8")
        inputs.append(Input(name=name, path=str(path), source="kudos", licence=None, licence_verified=False, attribution=""))
    build = Build(inputs)
    build._rows["document"] = list(documents)
    step.run(build, {})
    return build


def test_a_law_named_in_the_title_is_an_unreviewed_tie_and_a_title_without_one_has_no_mark(tmp_path: Path):
    law = {"id": "law:2005-06-17-64", "kind": "law", "lov_id": "2005-06-17-64", "title": "Lov om barnehager (barnehageloven)", "short_title": "Barnehageloven", "ministries": None, "eli": None}
    build = _built(tmp_path, [ROW, {**ROW, "id": "regjeringen:id2", "title": "Rapportering"}], [law])
    first, second = build.rows("published_guidance")
    assert first["laws"] == [law["id"]] and first["review_status"] == "unreviewed"
    assert second["laws"] == [] and second["review_status"] is None and all(c["passed"] for c in build.checks)


RULE = {"id": "forskrift:2009-12-18-1600", "kind": "forskrift", "lov_id": "2009-12-18-1600", "title": "Forskrift om sikkerhet ved vassdragsanlegg (damsikkerhetsforskriften)", "short_title": "Damsikkerhetsforskriften"}


def test_a_guide_is_tied_only_to_a_law_or_regulation_its_title_or_description_names(tmp_path: Path):
    law = {"id": "law:2005-06-17-64", "kind": "law", "lov_id": "2005-06-17-64", "title": "Lov om barnehager (barnehageloven)", "short_title": "Barnehageloven"}
    twin = {**RULE, "title": "Forskrift om gebyr", "short_title": "Forskrift om gebyr"}
    guide = {**ROW, "listed_in": "Kudos", "url": "https://kudos.dfo.no/dokument/x"}
    rows = [{**guide, "id": "kudos:a", "title": "Flom ved dammer", "names_in_description": ["damsikkerhetsforskriftens"]}, {**guide, "id": "kudos:b", "title": "Om barnehageloven", "names_in_description": ["barnehageloven"]},
            {**guide, "id": "kudos:c", "title": "Håndbok uten lov", "names_in_description": []}, {**guide, "id": "kudos:d", "title": "Om forskrift om gebyr", "names_in_description": []}]
    a, b, c, d = _built(tmp_path, rows, [law, RULE, {**twin, "id": "forskrift:1"}, {**twin, "id": "forskrift:2"}]).rows("published_guidance")
    assert (a["laws"], a["regulations"], a["named_in"], a["review_status"]) == ([], [RULE["id"]], ["description"], "unreviewed")
    assert (b["laws"], b["named_in"]) == ([law["id"]], ["title", "description"])
    assert (c["laws"], c["regulations"], c["named_in"], c["review_status"]) == ([], [], [], None)
    assert d["regulations"] == []   # two regulations have the name, so it says nothing of which is meant


def test_only_names_of_laws_and_regulations_are_kept_of_a_description():
    assert script.named("Kari Nordmann skrev veilederen. Den følger plan- og bygningsloven, forskrift om utførelse av arbeid § 2-1 og lovens krav.") == ["plan- og bygningsloven", "forskrift om utførelse av arbeid"]
    assert script.named("Tiltak etter forskrift om konsekvensutredninger skal vurderes nøye") == script.named("Se forskrift om konsekvensutredninger, oppdatert i 2021") == ["forskrift om konsekvensutredninger"]


@pytest.mark.parametrize("title, kind", [
    ("Vegnormal N100 Veg- og gateutforming", "normal"), ("Bruprosjektering [Håndbok N400]", "normal"), ("Vegbygging : normaler [Håndbok 018]", "normal"),
    ("Veileder til N200", "veileder"), ("N-V101 Kollektivanlegg", "veileder"), ("Rapportering [Håndbok R760]", "veileder"),
    ("Veg- og gateutforming : normal [Håndbok N100] : Sendt til Samferdselsdepartementet 22.12.2017", "veileder"), ("Retningslinjer og normaler for veger", "veileder")])
def test_a_normal_is_one_only_when_statens_vegvesen_says_so_in_the_title(title, kind):
    assert script.kind_of("Veileder", title, ["Statens vegvesen"]) == kind
    assert script.kind_of("Veileder", title, ["Politiet"]) == "veileder"


def test_the_normals_in_the_list_are_statens_vegvesens_own():
    normals = [r for r in ROWS if r["kind"] == "normal"]
    assert normals and all("Statens vegvesen" in r["issuers"] for r in normals)


def test_a_fault_stops_the_table_and_the_check_says_so(tmp_path: Path):
    build = _built(tmp_path, [{**ROW, "title": ""}])
    assert not build.checks[-1]["passed"] and "published_guidance" not in build.tables


def test_the_pyramid_draws_each_document_once_and_one_that_was_read_wins():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE rundskriv_comment (issuer, rundskriv, document_id, rundskriv_title, document_url, page_url, document_kind, link_basis, review_status)")
    db.execute("INSERT INTO rundskriv_comment VALUES ('Dep', 'A-1', 'law:1', 'Lest', 'https://www.regjeringen.no/no/dokumenter/annet-navn/id1/', NULL, 'rundskriv', 'names_the_section', NULL)")
    names = [c.name for c in step.PUBLISHED_GUIDANCE.columns]
    db.execute(f"CREATE TABLE published_guidance ({', '.join(names)})")
    for r in ({**ROW}, {**ROW, "id": "regjeringen:id12", "url": ROW["url"].replace("id1/", "id12/")}, {**ROW, "id": "kudos:x", "title": "LEST", "issuers": ["Dep"], "url": "https://kudos.dfo.no/dokument/x"}):
        row = {**r, "laws": ["law:1"] if r["id"].endswith("12") else [], "regulations": ["forskrift:1"] if r["id"].endswith("12") else [], "named_in": ["description"] if r["id"].endswith("12") else [], "review_status": None}
        db.execute(f"INSERT INTO published_guidance VALUES ({', '.join('?' * len(names))})", [json.dumps(row.get(n)) if isinstance(row.get(n), list) else row.get(n) for n in names])
    found = pyramid._guidance(db)
    assert set(found) == {"guidance:Dep:A-1", "guidance:regjeringen:id12"}
    new = found["guidance:regjeringen:id12"]
    assert new["ministries"] == ["Kunnskapsdepartementet"] and new["node"]["unreviewed"] is True and new["node"]["placed_by"] == "issuer"
    assert set(new["names"]) == {"law:1", "forskrift:1"} and new["node"]["named_in"] == ["description"]


def test_the_page_says_what_is_not_checked_and_where_a_document_is_placed():
    js = (ROOT / "site" / "portal" / "src" / "pyramid.js").read_text("utf-8")
    assert "Vi har ikke kontrollert om det fortsatt gjelder." in js and "ikke lest dokumentet" in js and "Det betyr ikke at den ikke finnes." in js
    assert "fordi det er departementet som har utgitt dokumentet." in js and "fordi utgiveren står der i statsbudsjettet for 2026." in js
    assert "`Veiledning, nyeste først (${count(guides.length)})`" in js   # a guide that names no law is found from its side, not only by its dot
    # one publisher with 251 documents has its own count, and the page makes no measure of it (issue #721)
    assert "byPublisher(guides)" in js and "Antallet sier ikke hvor mye veiledning noen gir" in js and "av dem er normaler" in js
    # the table that sets the ministries side by side says it too, right under the figures (issue #720)
    assert 'count(n))))))), guidanceWords(),' in js and "Det måler ikke hvor mye veiledning et departement gir" in js
    assert "Statens vegvesen skriver at vegnormalene er kravdokumenter" in js and "outside(NORMALS_PAGE," in js
    assert "taken = [key]" in js   # no name is drawn under the list of the layers
