"""DiBK's checklists for building permits in the build and on the portal (issue #637): the points, what each names, and the doubts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

import pytest

from ogl_ontology.checklists import POINTS_FILE
from ogl_publish import plainpages
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, Api
from ogl_publish.build import PUBLIC_STATEMENTS, Input
from ogl_publish.export import export
from ogl_publish.steps import buildingchecklists as step
from ogl_publish.steps import modeltext
from ogl_publish.store import load
from test_portal_reader import NODE, run_reader
from test_publish import LAW, REG, S1, S2, TIES, TYPE, get, make_build
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
DIBK = "974760223"
MADE = {"written_on": "2026-12-21", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed"}


def point(number: str, *bases: tuple[str, str | None], **change) -> dict:
    return {"owner": DIBK, "id": number, "name": f"Er punkt {number} i orden?", "theme": "Generelt", "categories": ["ET"], "updated": "2019-01-01",
            "basis": [{"as_written": w, "link": link} for w, link in bases], **change}


def reading(n: int, words: str, *cites: dict, links=(None,)) -> dict:
    return {"id": f"checklist-reading-{n}", "kind": "checklist_reading", "as_written": words, "links": list(links), "cites": list(cites), "link_names": None, **MADE}


def place(document: str, section: str, **more) -> dict:
    return {"what": "place", "document": document, "section": section, **more}


def doubt(**change) -> dict:
    return {"id": "checklist-doubt-1", "kind": "checklist_doubt", "owner": DIBK, "point": "1.1", "basis_as_written": "prøvl. § 1", "verdict": "other_place", "should_be": None,
            "why_nb": "Paragrafen handler om noe annet.", "quote": "", "checked_by": {"model": "Prøvemodell to", "version": "2"}, **MADE, **change}


POINTS = [point("1.1", ("prøvl. § 1", None)), point("1.2"), point("1.10", ("prøvl. § 99", None), ("KPA § 3", "https://example.no/plan")), point("1.9", ("prøvl. § 1", None), categories=["RS"]),
          point("1.9", categories=["IG"], updated="2020-02-02"), point("2.1", ("prøvl. § 1 niende ledd", None), owner="3205")]
READINGS = [reading(1, "prøvl. § 1", place(LAW, "1")), reading(2, "prøvl. § 99", place(LAW, "99")), reading(3, "KPA § 3", {"what": "local"}, links=["https://example.no/plan"]),
            reading(4, "prøvl. § 1 niende ledd", place(LAW, "1", ledd=[9]))]


def built(tmp_path: Path, points=POINTS, lines=None, doubts=()):
    lines = READINGS if lines is None else lines
    return with_points(make_build(tmp_path, drafts=[*TIES, *lines, *doubts]), tmp_path, points)


def with_points(build, tmp_path: Path, points=POINTS):
    path = tmp_path / "points.json"
    path.write_text(json.dumps({"read": "2026-12-21", "address": "https://example.no/api", "about": "https://example.no/om", "files": {}, "owners": {DIBK: "DiBK", "3205": "Lillestrøm kommune"}, "points": points}), "utf-8")
    build.inputs.append(Input(name=step.INPUT, path=str(path), source=step.SOURCE, licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution=step.ATTRIBUTION, retrieved_at="2026-12-21"))
    build.input_sha256[step.INPUT] = "0" * 64
    step.run(build, {})
    return build


def words_of(build, section: str) -> str:
    return next(s["text"] for s in build.rows("section") if s["id"] == section)


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_a_place_is_looked_up_and_what_was_found_is_said(tmp_path: Path):
    build = built(tmp_path)
    assert failed(build) == []
    rows = {(r["point_id"].rsplit(":", 1)[1], r["basis"]): r for r in build.rows("checklist_reading")}
    assert (rows["1.1", 1]["state"], rows["1.1", 1]["section_id"]) == ("in_build", S1)
    assert (rows["1.10", 1]["state"], rows["1.10", 1]["section_id"]) == ("not_in_build", None)
    assert rows["1.10", 2]["state"] == "local_plan" and rows["1.10", 2]["changed_after"] is None
    ledd = next(s["ledd"] for s in build.rows("section") if s["id"] == S1)
    assert rows["2.1", 1]["state"] == ("no_such_ledd" if ledd else "in_build")
    assert all(r["review_status"] == "unreviewed" and r["generated_by"]["model"] for r in rows.values())


def test_a_point_that_stands_twice_in_the_source_is_one_row_and_keeps_where_its_basis_stands(tmp_path: Path):
    [row] = [p for p in built(tmp_path).rows("checklist_point") if p["number"] == "1.9"]
    assert row["categories"] == ["IG", "RS"] and row["updated"] == "2020-02-02"
    assert row["basis"] == [{"as_written": "prøvl. § 1", "link": None, "categories": ["RS"], "updated": "2019-01-01"}]


def test_a_change_after_the_point_was_updated_is_told_for_a_law_and_not_known_for_a_regulation(tmp_path: Path):
    build = built(tmp_path, points=[point("1.1", ("prøvl. § 1", None), updated="1999-01-01"), point("1.2", ("prøveforskriften § 1", None))],
                  lines=[READINGS[0], reading(9, "prøveforskriften § 1", place(REG, "1"))])
    law, regulation = sorted(build.rows("checklist_reading"), key=lambda r: r["point_id"])
    noted = sorted({c["act_date"] for c in build.rows("section_change") if c["section_id"] == S1 and c["act_date"] and c["role"] != "commencement"})
    assert law["changed_after"] == noted and regulation["changed_after"] is None


@pytest.mark.parametrize("words", ["(ikke gitt)", "Opphevet ved lov 1 januar 2020 nr. 1.", None, " "])
def test_a_section_with_no_rule_in_it_is_told_as_empty(tmp_path: Path, words):
    build = built(tmp_path)
    build._rows["section"] = [dict(s, text=words) if s["id"] == S1 else s for s in build.rows("section")]
    assert step.Places(build, {LAW}).find(place(LAW, "1"))[0] == "no_text"


def test_a_law_is_read_by_the_name_it_has_in_the_build(tmp_path: Path):
    """Issue #1589: a law newer than the list in the repository is named in the build, and in no list."""
    build = built(tmp_path)
    build._rows["document"] = [dict(d, title="Lov om ny prøving (nyprøvingsloven)", short_title="Nyprøvingsloven") if d["id"] == LAW else d for d in build.rows("document")]
    assert step.Places(build, {LAW}).section_of("nyprøvingsloven § 1") == S1


def test_a_ledd_is_only_missed_where_the_ledd_are_counted(tmp_path: Path):
    build = built(tmp_path)
    for counted, state in ((0, "in_build"), (2, "no_such_ledd"), (3, "in_build")):
        build._rows["section"] = [dict(s, ledd=counted) if s["id"] == S1 else s for s in build.rows("section")]
        assert step.Places(build, {LAW}).find(place(LAW, "1", ledd=[1, 3]))[0] == state


def test_a_doubt_stands_only_while_its_quote_does(tmp_path: Path):
    words = words_of(make_build(tmp_path / "first"), S1).split("\n")[0]
    build = built(tmp_path / "second", doubts=[doubt(quote=words), doubt(id="checklist-doubt-2", quote="ord som ikke står der")])
    [row] = build.rows("checklist_doubt")
    assert row["section_id"] == S1 and row["quote"] == words and failed(build) == []
    assert build.notes[step.INPUT]["doubts_left_out_quote_not_in_the_section"] == ["checklist-doubt-2"]


@pytest.mark.parametrize(("lines", "doubts", "check"), [
    (READINGS[1:], (), "every wording of a legal basis has a reading"),
    ([*READINGS, reading(8, "ingen har skrevet dette", {"what": "outside"})], (), "every reading belongs to a point"),
    ([dict(READINGS[0], review_status="reviewed"), *READINGS[1:]], (), "is unreviewed and says which model wrote it"),
    (READINGS, [doubt(checked_by=None)], "is unreviewed and says which model wrote it"),
    (READINGS, [doubt(point="1.2")], "every doubt is about a legal basis its point has"),
    (READINGS, [doubt(verdict="wrong")], "says which of the two it is"),
])
def test_what_stops_the_build(tmp_path: Path, lines, doubts, check: str):
    assert any(check in name for name in failed(built(tmp_path, lines=lines, doubts=doubts)))


def test_without_readings_there_is_no_table(tmp_path: Path):
    build = make_build(tmp_path)
    step.run(build, {})
    assert "checklist_point" not in build.tables
    status, body = Api(load(build.write(tmp_path / "builds"), tmp_path / "served")).answer("GET", "/v1/building-checklists", "")
    assert status == 404 and "no checklists" in body["error"]["message"]


def test_the_routes_the_file_and_the_reader_give_the_same(tmp_path: Path):
    words = words_of(make_build(tmp_path / "first"), S1).split("\n")[0]
    build = built(tmp_path / "second", doubts=[doubt(quote=words, should_be="prøvl. § 1")])
    modeltext.guard(build, {})
    assert failed(build) == []
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    api = Api(database)
    whole, on_s1, on_s2 = get(api, "/v1/building-checklists"), get(api, f"/v1/sections/{S1}/checklist-points"), get(api, f"/v1/sections/{S2}/checklist-points")
    assert [p["number"] for p in whole["data"]["points"]] == ["1.1", "1.2", "1.9", "1.10", "2.1"]   # by number, and another owner's after DiBK's
    assert [p["number"] for p in on_s1["data"]] == ["1.1", "1.9", "2.1"] and on_s2["data"] == []
    assert on_s1["data"][0]["doubts"][0]["section"]["section_id"] == S1
    assert [p["input"] for p in whole["provenance"]] == ["building_checklists", "law_graph", "laws_pack", "model_drafts"]
    dibk = whole["provenance"][0]
    assert (dibk["licence"], dibk["licence_verified"], dibk["reuse_basis"], dibk["attribution"]) == (None, False, PUBLIC_STATEMENTS, "Kilde: Direktoratet for byggkvalitet (DiBK)")
    for caveat in whole["caveats"]:
        assert caveat in NORWEGIAN and len(NORWEGIAN_SHORT[caveat].split()) <= 20
    assert json.loads((tmp_path / "dist/data/building_checklists.json").read_text("utf-8")) == whole["data"]
    assert json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["checklist_documents"] == [LAW]
    if NODE is None:
        pytest.skip("node is not here: the reader is not run")
    answers, _ = run_reader(tmp_path / "dist", [("/building-checklists", {}), (f"/sections/{S1}/checklist-points", {}), (f"/sections/{S2}/checklist-points", {})])
    for answer, body in zip(answers, (whole, on_s1, on_s2)):
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements"))


def test_the_drafts_in_the_repository_fit_the_points():
    lines = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()]
    readings, doubts = ([d for d in lines if d["kind"] == kind] for kind in ("checklist_reading", "checklist_doubt"))
    source = json.loads(POINTS_FILE.read_text("utf-8"))
    points = {(p["owner"], p["number"]): p for p in step.points_of(source)}
    assert len(points) == 441 and len(readings) == 265 and len(doubts) == 57
    for d in doubts:
        assert d["basis_as_written"] in {b["as_written"] for b in points[d["owner"], d["point"]]["basis"]}
        assert d["generated_by"] != d["checked_by"] and d["review_status"] == "unreviewed" and d["quote"]
        assert "i dag" not in d["why_nb"] or d["quote"] == "(ikke gitt)", d["id"]   # nobody has compared with an earlier text


# --- the pages ---------------------------------------------------------------------------------------------------------------
def page_point(number: str = "1.1", **change) -> dict:
    return {"id": f"checklist_point:{DIBK}:{number}", "owner": DIBK, "owner_name": "DiBK", "number": number, "name": f"Er punkt {number} i orden?", "theme": "Generelt", "categories": ["ET"], "updated": "2019-01-01",
            "basis": [{"as_written": "prøvl. § 1", "link": "https://lovdata.no/lov/x/§1", "categories": ["ET"], "updated": "2019-01-01"}], "readings": [page_reading()], "doubts": [], **change}


def page_reading(**change) -> dict:
    return {"basis": 1, "place": 1, "as_written": "prøvl. § 1", "document_id": LAW, "section_number": "1", "chapter": None, "ledd": None, "section_id": S1, "state": "in_build", "changed_after": [], **MADE,
            "document_title": "Lov om prøver", "document_short_title": "Prøveloven – prøvl.", **change}


def page_doubt(**change) -> dict:
    at = {"section_id": S1, "section_number": "1", "section_title": "Formål", "document_id": LAW, "document_title": "Lov om prøver", "document_short_title": "Prøveloven – prøvl."}
    return {"id": "d", "basis_as_written": "prøvl. § 1", "verdict": "other_place", "section_id": S1, "should_be": "prøveloven § 2", "should_be_section_id": S2, "why_nb": "Paragrafen handler om formålet.", "quote": "Loven skal prøves",
            "checked_by": {"model": "Prøvemodell to", "version": "2"}, "section": at, "should_be_section": {**at, "section_id": S2, "section_number": "2", "section_title": "Virkeområde"}, **MADE, **change}


SERVICE, BEFORE = "service_type:byggesaksbehandling", "service_type:forhaandskonferanse-i-byggesak"
PAGE = [page_point("1.1", doubts=[page_doubt()]), page_point("1.2", basis=[], readings=[]), page_point("7.1", owner="3205", owner_name="Lillestrøm kommune", theme="Tomten", categories=["RS", "NV"])]


@needs_node
def test_the_page_opens_with_the_summary_and_names_whose_words_each_thing_is():
    node = render("checklistNode", {"__args": [{"points": PAGE}, SERVICE]})
    said = text(node)
    assert "(DiBK) har 2 punkter" in said and "Listene har også 1 punkt fra Lillestrøm kommune." in said and "2 av de 3 punktene oppgir en hjemmel" in said
    assert said.index("KI stiller spørsmål ved 1 hjemmel") < said.index("Hjemler KI stiller spørsmål ved (1)") < said.index("Alle sjekkpunktene (3)")
    [box] = [s for s in find(node, "section") if s["attrs"].get("class") == "ki"]
    words = text(box)
    assert "Analyse fra KI" in words and "Prøvemodell 1, 21.12.2026" in words and "Ikke validert" in words and "Prøvemodell to 2" in words
    assert "Punktet og hjemmelen er skrevet av DiBK. Hjemmelen er: prøvl. § 1." in words and "KI mener: Paragrafen handler om formålet." in words and "Står i loven: «Loven skal prøves» § 1 Formål i Prøveloven." in words and "KI foreslår: § 2 Virkeområde i Prøveloven." in words
    assert [a["attrs"]["href"] for a in find(box, "a")] == ["https://lovdata.no/lov/x/§1", "#section/" + quote(S1, safe=""), "#section/" + quote(S2, safe=""), "#feedback"]
    assert "feil hos DiBK" not in said and "Sjekklistene gjelder søknaden som kommer" not in said
    folds = [d for d in find(node, "details") if d["attrs"].get("class") == "lawtext"]
    assert [text(find(d, "summary")[0]) for d in folds] == ["Generelt (2)", "Tomten (1)"]
    assert "Punkt fra Lillestrøm kommune" in text(folds[1]) and "Punkt fra" not in text(folds[0]) and "Type søknad: Søknad om rammetillatelse, Nabovarsel." in text(folds[1])
    assert "DiBK oppgir ingen hjemmel." in text(folds[0]) and "KI stiller spørsmål ved hjemmelen" in text(folds[0]) and "Sist oppdatert 1.1.2019." in text(folds[0])
    assert {"https://sjekkliste-bygg.ft.dibk.no/", "https://lovdata.no/lov/x/§1"} <= {a["attrs"]["href"] for a in find(node, "a")}
    assert "Sjekklistene gjelder søknaden som kommer etter forhåndskonferansen" in text(render("checklistNode", {"__args": [{"points": PAGE}, BEFORE]}))


@needs_node
def test_a_proposal_of_another_part_of_the_same_section_names_the_part():
    same = page_doubt(verdict="other_part", basis_as_written="prøvl. § 1 andre ledd", should_be="prøvl. § 1 tredje ledd bokstav b", should_be_section=page_doubt()["section"], should_be_section_id=S1)
    assert "KI foreslår: § 1 Formål i Prøveloven (tredje ledd bokstav b)." in text(render("checklistNode", {"__args": [{"points": [page_point("1.1", doubts=[same])]}, SERVICE]}))


@needs_node
def test_ten_points_or_fewer_stand_open_and_more_are_folded():
    points = [page_point(f"1.{n}") for n in range(1, 12)]
    assert all("open" in d["attrs"] for d in find(render("checklistTable", {"__args": [points[:10]]}), "details"))
    assert not any("open" in d["attrs"] for d in find(render("checklistTable", {"__args": [points]}), "details"))


@needs_node
@pytest.mark.parametrize(("state", "words"), [("not_in_build", "Finnes ikke i teksten vi har"), ("no_text", "Paragrafen er tom i teksten vi har"), ("no_such_ledd", "Leddet finnes ikke i teksten vi har"),
                                              ("local_plan", "Kommunens egen plan"), ("outside", "Ikke i dataene våre")])
def test_a_place_that_was_not_found_says_so_and_is_never_called_repealed(state, words):
    said = text(render("checklistPlace", page_reading(state=state)))
    assert words in said and "opphevet" not in said.lower()
    assert "endret etter at punktet sist ble oppdatert: 18.6.2021 og 20.6.2025." in text(render("checklistPlace", page_reading(changed_after=["2021-06-18", "2025-06-20"])))


@needs_node
def test_the_filter_searches_words_type_and_what_ki_asks_about():
    def seen(**asked):
        return [li["children"][0] for li in render('((p, a) => el("ul", {}, checklistSeen(p, a).map(x => el("li", {}, x.number))))', {"__args": [PAGE, asked]})["children"]]
    assert seen() == ["1.1", "1.2", "7.1"] and seen(words="TOMTEN") == ["7.1"] and seen(words="prøvl. § 1") == ["1.1", "7.1"] and seen(type="RS") == ["7.1"] and seen(doubted=True) == ["1.1"]
    assert seen(words="tomten", type="ET") == []


@needs_node
def test_a_doubt_that_does_not_say_how_it_was_made_is_not_shown():
    said = text(render("checklistNode", {"__args": [{"points": [page_point("1.1", doubts=[page_doubt(generated_by=None)])]}, SERVICE]}))
    assert "stiller spørsmål ved hjemmelen" not in said and "KI mener" not in said


@needs_node
def test_a_sections_page_marks_the_tie_and_shows_only_the_doubts_about_that_section():
    body = {"data": [page_point("1.1", doubts=[page_doubt(), page_doubt(id="e", section_id=S2, why_nb="Dette gjelder en annen paragraf.")])], "caveats": ["x"], "caveats_nb": ["Forbeholdet."]}
    node = render("sectionChecklist", {"__args": [body, S1]})
    said = text(node)
    assert node["attrs"]["id"] == "liste-sjekkpunkter" and said.startswith("Sjekkpunkter for byggesak som viser til paragrafen (1)Ikke validert")
    assert "har KI lest (Prøvemodell 1, 21.12.2026)" in said and "Paragrafen handler om formålet." in said and "en annen paragraf" not in said and "Forbeholdet." in said


def test_the_plain_page_of_the_service_has_the_points_and_the_doubts_with_their_marks(tmp_path: Path, monkeypatch):
    words = words_of(built(tmp_path / "first"), S1).split(".")[0]
    linked = [{**x, "basis": [{**b, "link": "https://dibk.no/byggeregler/sak/2/6/6-4/"} if (x["id"], n) == ("1.1", 0) else b for n, b in enumerate(x["basis"])]} for x in POINTS]
    build = built(tmp_path / "second", points=linked, lines=[{**READINGS[0], "links": [None, "https://dibk.no/byggeregler/sak/2/6/6-4/"]}, *READINGS[1:]], doubts=[doubt(quote=words)])
    monkeypatch.setattr(plainpages, "CHECKLIST_SERVICES", (TYPE,))
    export(load(build.write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", None, "https://portal.example")
    page = (tmp_path / "dist/les/tjeneste/proving.html").read_text("utf-8")
    checks = page[page.index("<h2>Sjekklister for byggesak</h2>"):]
    assert "Hjemler KI stiller spørsmål ved" in checks and f"Analyse fra KI (Prøvemodell 1, 21.12.2026). {plainpages.DRAFT}" in checks
    assert words in checks and "KI har ikke funnet et sted som passer bedre." in checks
    assert "Punktet og hjemmelen er skrevet av DiBK, sist oppdatert " in checks and checks.count("Sist oppdatert ") >= 2 and 'Hjemmel: <a href="https://dibk.no/byggeregler/sak/2/6/6-4/"' in checks and "Lenken der går til SAK10 § 6-4." in checks
    assert "1.2 Er punkt 1.2 i orden?" in checks and "(punkt fra Lillestrøm kommune)" in checks and "DiBK, sjekklister for byggesak" in checks
    others = [p for p in (tmp_path / "dist/les/tjeneste").glob("*.html") if p.name != "proving.html"]
    assert others and all("Sjekklister for byggesak" not in p.read_text("utf-8") for p in others)


SAK, TEK, PBL = "https://dibk.no/byggeregler/sak/2/6/6-4/", "https://dibk.no/byggereglene/byggteknisk-forskrift-tek17/9/9-6/", "https://lovdata.no/lov/2008-06-27-71/§18-1"
LINKED = [("pbl. § 6-4 første ledd bokstav h", SAK, "SAK10 § 6-4"), ("jf. pbl. § 6-4 første ledd bokstav g", PBL, "pbl. § 18-1"), ("og TEK17 § 6-4 første ledd", SAK, "SAK10 § 6-4"), ("SAK10 § 6-4", SAK, None),
          ("SAK10 § 6-4", SAK.replace("byggeregler", "regelverk").rstrip("/") + "#panel3b", None), ("jf. § TEK17 9-6 første ledd", TEK, None), ("pbl. § 18.1", PBL, None), ("§ 18-1 tredje ledd", PBL.replace("§", "%C2%A7"), None),
          ("pbl. § 18-10", PBL, "pbl. § 18-1"), ("Kommuneplanen", "https://www.lillestrom.kommune.no/plan.pdf", None), ("pbl. § 6-4", None, None)]


@needs_node
@pytest.mark.parametrize(("words", "link", "goes_to"), LINKED)
def test_a_link_that_goes_to_another_place_than_the_words_name_is_told_beside_them(words: str, link: str | None, goes_to: str | None):
    """Issue #717: DiBK writes "pbl. § 6-4" and links to SAK10 § 6-4. It is DiBK's own link, and it is fair to show it."""
    basis = {"as_written": words, "link": link, "categories": ["ET"], "updated": "2019-01-01"}
    assert plainpages.linked_place(basis) == goes_to
    box = text(render("checklistNode", {"__args": [{"points": [page_point("1.1", basis=[basis], doubts=[page_doubt(basis_as_written=words)])]}, SERVICE]}))
    assert (f"Hjemmelen er: {words}. Lenken der går til {goes_to}." in box) if goes_to else (f"Hjemmelen er: {words}." in box and "Lenken der" not in box)


@needs_node
def test_two_places_that_are_not_there_are_told_in_the_plural_and_other_owners_after_the_number():
    lost, two = page_reading(state="not_in_build", section_id=None), "KOSTRA (Statistisk sentralbyrå)"
    said = [text(render("checklistNode", {"__args": [{"points": [page_point("1.1", readings=[lost] * n), *(page_point(f"2.{i}", owner="1", owner_name=two) for i in range(2)), page_point("3.1", owner="2", owner_name="Prøveby")]}, SERVICE]})) for n in (1, 2)]
    assert "1 sted de viser til, finnes ikke eller er tomt i teksten vi har." in said[0] and "2 steder de viser til, finnes ikke eller er tomme i teksten vi har." in said[1]
    assert f"Listene har også 2 punkter fra {two} og 1 fra Prøveby." in said[0]


def test_the_two_services_are_the_same_on_the_portal_and_on_the_plain_pages():
    code = (ROOT / "site/portal/src/checklists.js").read_text("utf-8")
    block = code[code.index("const CHECKLIST_SERVICES"):code.index("const PLACE_MARKS")]
    assert set(re.findall(r'"(service_type:[a-z-]+)"', block)) == set(plainpages.CHECKLIST_SERVICES)
    assert f'"{plainpages.DIBK_LISTS}"' in code
