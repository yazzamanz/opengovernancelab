"""The whole country on one page: what is added up, the gate in front of the summary, the route, and the page. No network and no model."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import Build, Input, sha256_of
from ogl_publish.country import country_of, size_of
from ogl_publish.countrybrief import CountryFigures, as_read
from ogl_publish.kommunebrief import CARE, KEY, Figure, check, fact_ids, marking_faults
from ogl_publish.steps import countrybrief as step
from ogl_publish.steps import modeltext
from ogl_publish.store import load

from test_kommune_brief import DRAFTS, a
from test_publish import AI_DRAFT, REASONS, get, make_build
from test_rundskriv_comments_portal import find, render, text


def person(code: str, group: str, series: str, year: str, residents: int) -> dict:
    return {"region_code": code, "region_name": {"0301": "Oslo", "1820": "Alstahaug"}[code], "group_id": f"group:age:{group}", "series": series, "year": year, "residents": residents}


def result(code: str, year: str, value: float | None, country: float) -> dict:
    return {"region_code": code, "region_name": code, "figure": "net_operating_result", "year": year, "value": value, "country": country}


def duty(document: str, section: str) -> dict:
    return {"document_id": document, "section_id": section}


TABLES = {
    "document": [{"id": "law:a", "kind": "law", "title": "Lov A", "short_title": None, "ministries": ["Ett", "To"]}, {"id": "law:b", "kind": "law", "title": "Lov B", "short_title": None, "ministries": None},
                 {"id": "forskrift:c", "kind": "forskrift", "title": "Forskrift C", "short_title": None, "ministries": ["To"]}, {"id": "law:d", "kind": "law", "title": "Lov D", "short_title": None, "ministries": ["Tre"]}],
    "duty_candidate": [duty("law:a", "a1"), duty("law:a", "a2"), duty("forskrift:c", "c1")],
    "more_duty": [duty("law:a", "a2"), duty("law:b", "b1")],   # a2 is found by both and counts once
    "reporting_duty": [duty("law:a", "a1")],
    "circular_requirement": [{"id": f"r{i}", "circular_id": "x", "circular_title": "Rundskriv X", "circular_number": "X-1", "issuer": "Etat", "edition": "2026-01-01", "edition_is": "publishers_own",
                              "publisher_url": "https://example.no/x", "section_document_id": "law:a", "stands_in": s, "law_today": "changed" if s == "circular" else None} for i, s in enumerate(["law", "sharper", "circular", "elsewhere", "models_differ"])],
    "section_change": [{"section_id": "a1", "role": "amending_act", "act_date": "2025-06-20", "act_id": "x"}, {"section_id": "a2", "role": "amending_act", "act_date": "2025-06-20", "act_id": "x"},
                       {"section_id": "c1", "role": "amending_act", "act_date": "2025-06-20", "act_id": "x"}, {"section_id": "a1", "role": "in_force", "act_date": "2024-01-01", "act_id": "y"}],
    "kommune_key_figure": [result("0301", "2024", -1.0, -0.4), result("0301", "2025", 3.0, 2.3), result("1820", "2024", None, -0.4), result("1820", "2025", -2.0, 2.3)],
    "kommune_population": [person(c, g, s, y, n) for c, g, s, y, n in [
        ("0301", "all", "registered", "2026", 700_000), ("1820", "all", "registered", "2026", 2_999), ("0301", "19-66", "registered", "2026", 100), ("0301", "19-66", "MMMM", "2040", 120),
        ("1820", "19-66", "registered", "2026", 50), ("1820", "19-66", "MMMM", "2040", 40), ("0301", "80+", "registered", "2026", 10), ("0301", "80+", "MMMM", "2040", 15), ("1820", "80+", "registered", "2026", 5), ("1820", "80+", "MMMM", "2040", 5)]],
}


def country(**changed) -> dict:
    return country_of(lambda name: {**TABLES, **changed}.get(name))


def test_a_section_is_counted_once_and_a_document_under_each_of_its_ministries():
    rules = country()["rules"]
    assert (rules["total"]["duty_sections_law"], rules["total"]["duty_sections_regulation"], rules["found_later"]) == (3, 1, 1)
    assert {m["ministry"]: (m["duty_sections_law"], m["duty_sections_regulation"], m["laws"], m["circular_requirements"]) for m in rules["ministries"]} == {"Ett": (2, 0, 1, 5), "To": (2, 1, 1, 5)}
    assert rules["ministries_without"] == 1 and rules["laws_with_duties"] == 2 and rules["regulations_with_duties"] == 1
    assert rules["top_laws"][0]["document_id"] == "law:a"


def test_what_circulars_ask_is_kept_apart_from_duties_and_says_what_the_law_does_not():
    rules = country()["rules"]
    assert (rules["total"]["circular_requirements"], rules["total"]["circular_beyond_law"]) == (5, 2)
    assert rules["circulars"][0]["requirements"] == 5 and rules["circulars"][0]["sharper"] == 1 and (rules["circulars"][0]["law_changed"], rules["circulars"][0]["document_id"]) == (1, "law:a")
    assert [(l["document_id"], l["requirements"]) for l in rules["circulars"][0]["laws"]] == [("law:a", 5)]


def test_a_change_counts_sections_of_law_with_a_duty_and_each_act_once():
    assert country()["rules"]["changes"] == [{"year": "2025", "sections": 2, "acts": 1}]


def test_what_the_build_does_not_have_is_none_and_not_zero():
    found = country(circular_requirement=None, reporting_duty=None, section_change=None, kommune_population=None)
    assert found["economy"] is None and found["rules"]["changes"] is None and found["rules"]["circulars"] is None
    assert found["rules"]["total"]["circular_requirements"] is None and found["rules"]["total"]["reporting_sections"] is None


def test_the_economy_counts_only_the_kommuner_with_a_figure_and_ranks_none():
    economy = country()["economy"]
    at = {k["year"]: k for k in economy["key_figures"]}
    assert (at["2024"]["kommuner"], at["2024"]["below_zero"], at["2025"]["kommuner"], at["2025"]["below_zero"], at["2025"]["country"]) == (1, 1, 2, 1, 2.3)
    assert [k["region_code"] for k in economy["kommuner"]] == ["0301", "1820"]
    assert [(s["kommuner"], s["below_zero"], s["fewer_working"]) for s in economy["sizes"]] == [(1, 1, 1), (0, 0, 0), (0, 0, 0), (0, 0, 0), (1, 0, 0)]
    assert next(r for r in economy["residents"] if (r["group_id"], r["series"], r["year"]) == ("group:age:80+", "MMMM", "2040"))["residents"] == 20


def service(name: str, functions: list[str], level: str = "kommune") -> dict:
    return {"id": name, "label": name.capitalize(), "level": level, "kostra_functions": functions, "generated_by": {"model": "Prøvemodell", "version": "1"}, "drafted": "2026-12-20" if name == "leksehjelp" else "2026-12-19"}


def rests_on(name: str, document: str, section: str | None, role: str) -> dict:
    return {"service_type_id": name, "document_id": document, "section_id": section, "role": role, "ref": f"LOV § {section}"}


def spent(code: str, function: str, net: int, gross: int) -> dict:
    return {"region_code": code, "function": function, "year": "2025", "net": net, "gross": gross}


SERVICES = {
    "service_type": [service("skole", ["202", "222"]), service("leksehjelp", ["202"]), service("kino", ["373"]), service("vei", ["332"], "fylkeskommune"), service("uten", ["381"])],
    "service_type_basis": [rests_on("skole", "law:a", "a1", "duty"), rests_on("leksehjelp", "law:a", "a9", "right"), rests_on("leksehjelp", "forskrift:c", "c1", "responsibility"),
                           rests_on("kino", "law:b", "b1", "may"), rests_on("vei", "law:d", "d1", "duty"), rests_on("uten", "law:x", None, "duty")],
    "kostra_function": [{"code": c, "label": f"Område {c}", "kind": "group" if c.startswith("F") else "function", "net_operating_expenditure": n, "gross_operating_expenditure": g}
                        for c, n, g in [("202", 90, 100), ("222", 40, 50), ("373", 5, 9), ("332", 7, 7), ("381", 6, 8), ("173", -30, -30), ("254", None, None), ("FGK8b", 130, 150)]],
    "kommune_function_spending": [spent("0301", "202", 60, 70), spent("1820", "202", 30, 30), spent("0301", "222", 40, 50), spent("0301", "373", 5, 9), spent("1820", "332", 7, 7), spent("1820", "381", 6, 8), spent("0301", "173", -30, -30)],
}


def test_a_service_is_counted_once_however_many_sections_require_it():
    s = country(**SERVICES)["services"]
    assert s["required"] == {"net": 130, "gross": 150} and s["all"] == s["ssb_all"] == {"net": 148, "gross": 174} and s["pension"] == {"net": -30, "gross": -30}
    at = {f["code"]: f for f in s["functions"]}
    assert set(at) == {"202", "222", "373", "332", "381"} and [c for c, f in at.items() if f["required"]] == ["202", "222"]   # "may", the fylkeskommune's own and a section not in the build require nothing
    assert [(l["document_id"], [p["number"] for p in l["sections"]]) for l in at["202"]["laws"]] == [("forskrift:c", ["c1"]), ("law:a", ["a1", "a9"])]
    assert (s["services"], s["sections"], s["sections_listed"]) == (2, 3, 2)
    assert {m["ministry"]: (m["functions"], m["gross"]) for m in s["ministries"]} == {"Ett": (2, 150), "To": (2, 150)}


def test_a_figure_for_the_country_opens_on_ssbs_own_figure_and_a_count_of_ours_has_no_such_address():
    figures = CountryFigures({"rules": {"total": {"duty_sections_law": 1, "duty_sections_regulation": 1}, "laws_with_duties": 1, "regulations_with_duties": 1, "ministries": [], "circulars": None}, "services": None, "economy": {
        "now": "2026", "year": "2025", "key_figures": [{"figure": "free_reserve", "year": "2025", "country": 11.3, "below_zero": 0, "kommuner": 2}],
        "residents": [{"group_id": "group:age:80+", "year": y, "series": s, "residents": n, "kommuner": 2} for y, s, n in (("2026", "registered", 284939), ("2040", "MMMM", 462112))],
        "lines": [{"cost_id": i, "group_id": "group:age:80+", "functions": [f], "residents_year": "2026", "year": "2025", "net": n, "ahead": [{"alternative": "MMMM", "year": "2040", "net_change": 5}]}
                  for i, f, n in zip(CARE, ("253", "254", "255", "256"), (1, 2, 3, 4))]}})
    parts = {name: [(p["url"].split("/")[7], p["value"]) for p in figures.of(name).exact] for name in ("diff:80+:2026:2040", "land:free_reserve:2025", "omsorg:add:2040", "below:free_reserve:2025", "rules:ministries")}
    assert parts == {"diff:80+:2026:2040": [("07459", 284939), ("14746", 462112)], "land:free_reserve:2025": [("12143", 11.3)],
                     "omsorg:add:2040": [("12367", sum(range(1, len(CARE) + 1))), ("07459", 284939), ("14746", 462112)], "below:free_reserve:2025": [], "rules:ministries": []}
    figures.lines[CARE[0]]["group_id"] = "group:age:6-9"
    assert [p["url"].split("/")[7] for p in figures.of("omsorg:add:2040").exact] == ["12367", "07459", "14746"]   # a group that is not added up takes nothing else away
    assert "valueCodes%5BRegion%5D=0&" in figures.of("pop:80+:2026").exact[0]["url"] and "=EAK&" in figures.of("omsorg:add:2040").exact[0]["url"]


def test_sections_stand_in_the_order_of_the_law():
    basis = [rests_on("skole", "law:a", n, "duty") for n in ("11-13", "2-6", "11-4", "3 b", "3 a")]
    [law] = country(**{**SERVICES, "service_type_basis": basis})["services"]["functions"][0]["laws"]
    assert [p["number"] for p in law["sections"]] == ["2-6", "3 a", "3 b", "11-4", "11-13"]


def marks(node) -> int:
    return text(node).count("Ikke validert Koblet til krav av KI (Prøvemodell 1, 19.12.2026; Prøvemodell 1, 20.12.2026).")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_every_sum_that_rests_on_the_ties_says_who_made_them_and_that_nobody_has_checked():
    whole = country(**SERVICES)
    s = whole["services"]
    assert [(t["generated_by"]["model"], t["drafted"]) for t in s["ties_by"]] == [("Prøvemodell", "2026-12-19"), ("Prøvemodell", "2026-12-20")] and s["review_status"] == "unreviewed"
    page = render("country.servicesPart", {"__args": [s]})
    bars, tables = [u for u in find(page, "ul") if (u["attrs"].get("class") or "") == "l-bars"], find(page, "caption")
    assert len(bars) == 3 and len(tables) == 2 and [marks(c) for c in tables] == [1, 1] and marks(page) == len(bars) + len(tables)
    [caption] = find(render("country.kommunerPart", {"__args": [whole["economy"], s]}), "caption")
    assert marks(caption) == 1
    [plain] = find(render("country.kommunerPart", {"__args": [whole["economy"], None]}), "caption")
    assert "Koblet" not in text(plain) and "koblet" not in text(plain)


def test_the_kommuner_add_up_to_the_country():
    s = country(**SERVICES)["services"]
    assert [(k["region_code"], k["gross"], k["all_gross"]) for k in s["kommuner"]] == [("0301", 120, 129), ("1820", 30, 45)]
    for f in ("net", "gross"):
        assert sum(k[f] for k in s["kommuner"]) == s["required"][f] and sum(k["all_" + f] for k in s["kommuner"]) == s["all"][f]


@pytest.mark.parametrize("table", sorted(SERVICES))
def test_without_one_of_its_tables_there_is_no_sum(table: str):
    assert country(**{**SERVICES, table: None})["services"] is None


def test_the_figure_of_the_services_says_it_is_not_what_the_rules_cost():
    figures = CountryFigures(country(**SERVICES))
    share = figures.of("services:share")
    assert share.value == 86 and share.text == "86" and "ikke det reglene koster" in share.statement and "ikke validert" in share.statement and share.url == "#landet/tjenestene"
    assert figures.of("services:gross").value == 150 and figures.of("services:weight") is None and CountryFigures(country()).of("services:share") is None


@pytest.mark.parametrize("residents, group", [(0, 0), (2_999, 0), (3_000, 1), (9_999, 1), (10_000, 2), (20_000, 3), (50_000, 4), (700_000, 4)])
def test_the_limits_of_the_groups_of_size(residents: int, group: int):
    assert size_of(residents) == group


@pytest.mark.parametrize("name, value, words", [
    ("diff:80+:2026:2040", 5, "15 i 2026 og 20 i 2040"), ("per80:2040", 8.0, "160 delt på 20"), ("below:net_operating_result:2025", 1, "1 av 2 kommuner"), ("with:net_operating_result:2025", 2, "1 av 2 kommuner"),
    ("land:net_operating_result:2025", 2.3, "landet: 2,3 prosent"), ("size:below:0", 1, "1 av 1"), ("fewer:19-66:2040", 1, "1 av 2 kommuner"),
    ("rules:duty_sections", 4, "ikke validert"), ("rules:circular_beyond_law", 2, "ikke validert")])
def test_each_figure_says_what_it_is_a_figure_of(name: str, value: float, words: str):
    figure = CountryFigures(country()).of(name)
    assert figure.value == value and words in figure.statement


@pytest.mark.parametrize("name", ["pop:80+:2041", "rules:weight", "size:median:0", "fewer:80+:2040", "omsorg:add:2040", "nonsense"])
def test_a_figure_the_build_does_not_hold_is_none(name: str):
    assert CountryFigures(country()).of(name) is None


def test_the_country_has_no_figure_under_another_code():
    assert CountryFigures(country()).of("rules:duty_sections", "0301") is None


def held(figures: CountryFigures) -> dict:
    brief = {
        "id": "country_brief-EAK", "kind": "country_brief", "region_code": "EAK", "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
        "headline": a("Mange krav", "rules:duty_sections"), "summary": [a("{rules:duty_sections} paragrafer er funnet.", "rules:duty_sections", kind="fakta")], "changes": [],
        "patterns": [{"title": "Krav og oversikt", **a("Ingen ser summen.", "rules:duty_sections", "rr")}],
        "decisions": [{"title": "Hvem holder oversikt?", "when": "2027", "why": a("Ingen gjør det.", "rr"),
                       "options": [{"field": "Styring", "title": "Be om en oversikt", "gives": "Alle ser det samme.", "costs": "Mer arbeid.", "facts": ["rr"]},
                                   {"field": "Teknologi", "title": "Lag et register", "gives": "Det kan oppdateres.", "costs": "Noen må eie det.", "facts": ["rr"]}]}],
        "unsure": ["Listen er ikke fullstendig."], "facts": {"rr": {"source": "rr", "statement": "Ingen har oversikt."}},
        "sources": {"rr": {"publisher": "Prøve", "title": "Rapport", "url": "https://example.no/rapport", "read_on": "2026-12-24"}}, "figures_sha256": "0" * 64}
    brief["figures_sha256"] = next(r for r in check(brief, figures)[1] if r.startswith("figures_changed")).split(": ")[1]
    return brief


def test_two_counts_of_our_own_are_one_source():
    figures = CountryFigures(country())
    brief = held(figures)
    assert check(brief, figures)[1] == []
    brief["patterns"][0]["facts"] = ["rules:duty_sections", "rules:laws_with_duties"]
    assert "pattern_from_one_source" in check(brief, figures)[1]


def built(folder: Path, *changed: dict) -> Build:
    build = make_build(folder)
    figures = CountryFigures(country_of(lambda name: build.rows(name) if name in build.tables else None))
    path = folder / "drafts.jsonl"
    path.write_text("".join(json.dumps(b) + "\n" for b in (AI_DRAFT, *REASONS, *({**held(figures), **c} for c in changed))), "utf-8")
    if not any(i.name == modeltext.INPUT for i in build.inputs):
        build.inputs.append(Input(name=modeltext.INPUT, path=str(path), source="prøve", licence="Apache-2.0", licence_verified=False, attribution="Prøve"))
    build.input_sha256[modeltext.INPUT] = sha256_of(path)
    modeltext.run(build, {})
    step.run(build, {})
    modeltext.guard(build, {})
    return build


def test_the_answer_has_the_summary_and_the_sums_and_a_build_without_the_summary_has_the_sums(tmp_path: Path):
    build = built(tmp_path / "with", {})
    assert [c["check"] for c in build.checks if not c["passed"]] == [] and build.notes["country_brief"]["shown"] == 1
    body = get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), "/v1/country")
    data = body["data"]
    assert data["brief"]["review_status"] == "unreviewed" and str(data["rules"]["total"]["duty_sections_law"] + data["rules"]["total"]["duty_sections_regulation"]) in data["brief"]["summary"][0]["text"]
    assert [f["url"] for f in data["brief"]["facts"]] == ["#landet/regler", "https://example.no/rapport"]
    assert len(body["caveats_nb"]) == len(body["caveats"]) == len(body["caveats_nb_short"]) and "law_graph" in [p["input"] for p in body["provenance"]]
    plain = built(tmp_path / "without")
    assert get(Api(load(plain.write(tmp_path / "builds2"), tmp_path / "served2")), "/v1/country")["data"]["brief"] is None


@pytest.mark.parametrize("name, was, now, same", [("rules:duty_sections", 3068, 3099, True), ("rules:duty_sections", 3068, 3100, False), ("rules:circular_requirements", 1005, 1850, False),
                                                  ("rules:laws_with_duties", 145, 149, True), ("rules:circulars", 22, 24, True), ("rules:circulars", 22, 30, False), ("rules:circulars", 0, 9, True),
                                                  ("pop:80+:2040", 462112, 462113, False), ("services:share", 88, 89, False)])
def test_our_own_counts_are_held_to_their_first_digits_and_ssbs_figures_exactly(name: str, was: float, now: float, same: bool):
    assert (as_read(name, was) == as_read(name, now)) is same


def test_the_text_keeps_the_exact_count_when_a_small_change_leaves_the_summary_in():
    figures = CountryFigures(country())
    figures.rules["duty_sections"] = 11
    brief = held(figures)
    figures.rules["duty_sections"] = 19
    row, reasons = check(brief, figures)
    assert reasons == [] and row["summary"][0]["text"].startswith("19 paragrafer")
    figures.rules["duty_sections"] = 20
    assert check(brief, figures)[1][0].startswith("figures_changed")


def test_the_answer_says_that_the_summary_is_left_out_and_the_note_has_its_figures(tmp_path: Path):
    lost = built(tmp_path / "lost", {"figures_sha256": "1" * 64})
    data = get(Api(load(lost.write(tmp_path / "builds"), tmp_path / "served")), "/v1/country")["data"]
    assert data["brief"] is None and data["brief_left_out"] is True
    assert set(lost.notes["country_brief"]["figures"]) == {"rules:duty_sections"} and lost.notes["country_brief"]["figures"]["rules:duty_sections"] > 0
    for name, changed in (("shown", ({},)), ("none", ())):
        assert get(Api(load(built(tmp_path / name, *changed).write(tmp_path / (name + "b")), tmp_path / (name + "s"))), "/v1/country")["data"]["brief_left_out"] is False


def test_a_summary_whose_figures_changed_goes_out_and_one_without_its_mark_stops_the_build(tmp_path: Path):
    build = built(tmp_path / "a", {"figures_sha256": "1" * 64})
    assert build.rows("country_brief") == [] and build.notes["country_brief"]["refused"][0]["reasons"][0].startswith("figures_changed")
    assert [c for c in build.checks if not c["passed"]] == []
    build = built(tmp_path / "b", {"review_status": "reviewed"})
    assert [c["check"] for c in build.checks if not c["passed"]] == ["country brief: every brief names its model and version, its day and review_status unreviewed"]


def test_the_summary_in_the_repository_keeps_to_the_rules_that_need_no_figures():
    class Any:
        def of(self, name: str, code: str) -> Figure:
            return Figure(0, "0", "", "rules" if name.startswith("rules:") else "services" if name.startswith("services:") else "14746", "")

    briefs = [d for d in map(json.loads, DRAFTS.read_text("utf-8").splitlines()) if d["kind"] == "country_brief"]
    assert len(briefs) == 1 and marking_faults(briefs[0]) == [] and len(briefs[0]["decisions"]) >= 2
    assert [r for r in check(briefs[0], Any())[1] if not r.startswith("figures_changed")] == []
    assert set(briefs[0]["facts"]) <= set(fact_ids(briefs[0])) and {f["source"] for f in briefs[0]["facts"].values()} == set(briefs[0]["sources"])
    assert set(KEY) >= {n.split(":")[1] for n in fact_ids(briefs[0]) if n.startswith(("land:", "below:"))}


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_a_count_of_our_own_leads_to_the_portal_and_a_source_outside_leads_out():
    fact = {"publisher": "Forvaltningstvilling Norge", "title": "Regler", "statement": "Tall.", "url": "#landet/regler"}
    assert [n["attrs"]["href"] for n in find(render("kiSource", {"__args": [fact, 1]}), "a")] == ["#landet/regler"]
    outside = render("kiSource", {"__args": [{**fact, "url": "https://example.no/rapport"}, 2]})
    assert [n["attrs"]["href"] for n in find(outside, "a")] == ["https://example.no/rapport"] and text(outside) == "[2]"
