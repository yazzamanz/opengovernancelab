"""Where to complain about a decision on a service, the time limit and who decides (issue #571): read from the acts, held against the acts, and never guessed."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import test_publish
from ogl_publish import api as api_module
from ogl_publish.api import Api
from ogl_publish.build import BuildFailed
from ogl_publish.export import export
from ogl_publish.steps import appealrules
from ogl_publish.store import load
from test_publish import LAW, MADE, S1, SOURCE_LINES, TYPE, TYPE_GONE, get, make_build, small_graph
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
COMMITTED = ROOT / "core/publish/drafts/appeal_rules.jsonl"
FVL, NEW = "law:1967-02-10-0", "law:1999-12-31-1"   # the second stands for the new law on administration, which is passed and not in force
SAYS = {"27": "I underretningen skal videre gis opplysning om klageadgang, klagefrist, klageinstans og den nærmere fremgangsmåte ved klage.", "28": "Klageinstansen er kommunestyret.", "29": "Fristen er 3 uker.", "32": "Klagen sendes til den som traff vedtaket."}
LEGAT = "service_type:legat"   # on the list with no section of this build


def graph(complaint: str = "Kommunens vedtak kan påklages til statsforvalteren.", more: str = "") -> dict:
    made = small_graph()
    made["nodes"] += [
        {"id": FVL, "type": "law", "title": "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "short_title": "Forvaltningsloven – fvl", "eli": "https://lovdata.no/eli/lov/1967/02/10", "lov_id": "1967-02-10-0", "ministries": [], "date_in_force_raw": "1970-01-01"},
        {"id": NEW, "type": "law", "title": "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)", "short_title": None, "eli": "https://lovdata.no/eli/lov/1999/12/31/1", "lov_id": "1999-12-31-1", "ministries": [], "date_in_force_raw": "Kongen bestemmer"},
        {"id": "chapter:1967-02-10-0:0", "type": "chapter", "law_id": FVL, "number": "0", "title": "Uten kapittel"}]
    sections = [(FVL, "chapter:1967-02-10-0:0", n, words) for n, words in SAYS.items()] + [(LAW, "chapter:2001-01-01-1:kapittel-1", "3", complaint), *([(LAW, "chapter:2001-01-01-1:kapittel-1", "4", more)] if more else [])]
    for law, chapter, n, words in sections:
        key = f"section:{law.removeprefix('law:')}:paragraf-{n}"
        made["nodes"] += [{"id": key, "type": "section", "law_id": law, "chapter_id": chapter, "number": n, "title": "Klage", "status": "in_force"}, {"id": f"paragraph:{key}:1", "type": "paragraph", "section_id": key, "ordinal": 1, "text": words}]
    return made


def says(answer: str, section: str | None, quote: str, document: str = "LOV-1967-02-10") -> dict:
    return {"answer_nb": answer, "passages": [{"document": document, "section": section, "quote": quote}]}


def general(level: str) -> dict:
    return {"id": f"appeal-general-{level}", "kind": "appeal_rule", **MADE, "document": "LOV-1967-02-10", "general": level, "read_sections": [],
            "rules": [{"levels": [level], "body": says("Kommunestyret.", "28", SAYS["28"]), "deadline": says("3 uker.", "29", SAYS["29"]), "send_to": says("Til den som gjorde vedtaket.", "32", SAYS["32"])}]}


BODY = says("Statsforvalteren.", "3", "Kommunens vedtak kan påklages  til statsforvalteren.", "LOV-2001-01-01-1")
LINE = {"id": "appeal-lov-2001-01-01-1", "kind": "appeal_rule", **MADE, "document": "LOV-2001-01-01-1", "general": None, "read_sections": ["3"], "rules": [{"levels": ["kommune"], "body": BODY}]}
LINES = (general("kommune"), general("stat"), LINE)


def built(tmp: Path, lines=LINES, law: dict | None = None):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(test_publish, "SOURCE_LINES", (*SOURCE_LINES, *lines))
        return make_build(tmp, law or graph())


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Api, Path]:
    tmp = tmp_path_factory.mktemp("appeals")
    database = load(built(tmp).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return Api(database), tmp / "dist"


def appeal(api: Api, service: str) -> dict:
    return get(api, f"/v1/service-types/{service}/appeal")["data"]


def test_the_act_comes_first_and_the_general_rule_is_said_to_be_that(served):
    (rule,) = appeal(served[0], TYPE)["rules"]
    assert [d["document_id"] for d in rule["documents"]] == [LAW] and rule["review_status"] == "unreviewed" and rule["generated_by"] == MADE["generated_by"]
    assert (rule["body"]["state"], rule["body"]["text"]) == ("own", "Statsforvalteren.") and rule["body"]["passages"][0]["section_number"] == "3" and rule["body"]["passages"][0]["document_id"] == LAW
    assert [(rule[k]["state"], rule[k]["passages"][0]["section_number"], rule[k]["passages"][0]["document_id"]) for k in ("deadline", "send_to")] == [("general", "29", FVL), ("general", "32", FVL)]


def test_the_answer_says_in_norwegian_that_ai_read_it_and_where_the_words_are_from(served):
    body = get(served[0], f"/v1/service-types/{TYPE}/appeal")
    assert {p["input"] for p in body["provenance"]} >= {"model_drafts", "law_graph"} and all(nb != c for c, nb in zip(body["caveats"], body["caveats_nb"], strict=True)) and "Ingen har kontrollert svarene" in body["caveats_nb"][0]


def test_every_service_has_an_answer_and_one_without_a_section_is_told_as_not_known(served):
    api, dist = served
    kept = json.loads((dist / "data" / "service_appeals.json").read_text("utf-8"))
    assert set(kept) == {t["id"] for t in get(api, "/v1/service-types")["data"]} and kept[TYPE] == appeal(api, TYPE)
    for service in (TYPE_GONE, LEGAT):
        (rule,) = kept[service]["rules"]
        assert rule["documents"] == [] and {rule[k]["reason"] for k in appealrules.PARTS} == {"no_section"} and not any(rule[k]["text"] for k in appealrules.PARTS)


def test_the_letter_and_the_law_that_is_not_in_force_are_named(served, monkeypatch):
    assert appeal(served[0], TYPE)["coming_law"] is None   # a law this build does not have is not named
    monkeypatch.setattr(api_module, "COMING_GENERAL_LAW", NEW)
    said = appeal(served[0], TYPE)
    assert said["letter"]["section_number"] == "27" and [s["section_number"] for s in said["general"]] == ["28", "29", "32"]
    assert said["coming_law"]["document_id"] == NEW


def test_the_ordinary_page_has_the_same_answers(served):
    page = (served[1] / "les" / "tjeneste" / "proving.html").read_text("utf-8")
    assert "Slik klager du på et vedtak" in page and "<strong>Hvem avgjør klagen?</strong> Statsforvalteren. Står i" in page and "Dette er den vanlige regelen" in page and "Oppsummert av KI (testmodell 1" in page
    assert "Vi vet ikke hvilke klageregler som gjelder" in (served[1] / "les" / "tjeneste" / "legat.html").read_text("utf-8")


def rule_of(build, service: str = TYPE) -> dict:
    return next(r for r in build.rows("service_type_appeal") if r["service_type_id"] == service)


def test_an_answer_whose_words_are_gone_from_the_act_is_not_shown(tmp_path: Path):
    build = built(tmp_path, law=graph("Kommunens vedtak kan påklages til departementet."))
    body = rule_of(build)["body"]
    assert (body["state"], body["text"], body["reason"]) == ("unread", None, "words_changed") and [(p["section_id"], p["quote"]) for p in body["passages"]] == [("section:2001-01-01-1:paragraf-3", None)]
    assert build.notes["appeal_rules"]["words_gone"] == ["LOV-2001-01-01-1 3"]


def test_the_general_rule_is_not_given_when_the_act_has_a_section_on_complaints_nobody_has_read(tmp_path: Path):
    rule = rule_of(built(tmp_path, law=graph(more="Klagefristen er én uke.")))
    assert rule["body"]["state"] == "own" and (rule["deadline"]["state"], rule["deadline"]["reason"]) == ("unread", "section_not_read") and rule["deadline"]["passages"][0]["section_id"].endswith("paragraf-4")


def test_an_act_that_has_not_been_read_gives_no_answer(tmp_path: Path):
    build = built(tmp_path, LINES[:2])
    assert rule_of(build)["document_ids"] == [LAW] and {rule_of(build)[k]["reason"] for k in appealrules.PARTS} == {"not_read"}
    state_only = built(tmp_path / "state", (*LINES[:2], {**LINE, "rules": [{"levels": ["stat"], "body": BODY}]}))   # read for the state is not read for a kommune
    assert rule_of(state_only)["body"]["reason"] == "not_read"


def test_words_that_cite_law_that_is_gone_are_not_shown():
    law = object.__new__(appealrules._Law)
    law.at = appealrules.Sources.of([{"id": LAW, "kind": "law", "lov_id": "2001-01-01-1", "title": "Lov om prøving", "short_title": None, "in_force_state": "in_force"}],
                                    [{"id": S1, "document_id": LAW, "ordinal": 1, "number": "1", "title": "Klage", "text": "Vedtak kan påklages etter gamleloven § 9. Fristen er én uke.", "status": "in_force"}])
    law.gone, law.failed, law.whole = {S1: ["gamleloven § 9"]}, set(), {}
    old = law.answer(says("Nemnda.", "1", "Vedtak kan påklages etter gamleloven § 9.", "LOV-2001-01-01-1"))
    assert (old["state"], old["reason"], old["text"]) == ("unread", "outdated_reference", None)
    assert law.answer(says("1 uke.", "1", "Fristen er én uke.", "LOV-2001-01-01-1"))["state"] == "own"


def test_the_words_of_an_act_without_sections_are_read_from_the_pack(tmp_path: Path, monkeypatch):
    made = graph()
    decision = "forskrift:2017-10-25-2463"
    made["nodes"].append({"id": decision, "type": "forskrift", "title": "Delegering av kompetanse", "short_title": None, "eli": "https://lovdata.no/eli/forskrift/2017/10/25/2463", "lov_id": "2017-10-25-2463", "ministries": [],
                          "date_in_force_raw": "2018-01-01", "source_path": "sf/sf-20171025-2463.xml"})
    monkeypatch.setattr(appealrules, "_members", lambda path: [("sf/sf-20171025-2463.xml", "<html><body><main><p>Myndigheten etter <a>loven § 3</a> delegeres til statsforvalterne.</p></main></body></html>")])
    told = says("Statsforvalteren.", None, "Myndigheten etter loven § 3 delegeres til statsforvalterne.", "FOR-2017-10-25-2463")
    body = rule_of(built(tmp_path, (*LINES[:2], {**LINE, "rules": [{"levels": ["kommune"], "body": told}]}), made))["body"]
    assert body["state"] == "own" and body["passages"] == [{"document_id": decision, "section_id": None, "quote": told["passages"][0]["quote"]}]


def test_a_rule_for_some_sections_a_named_service_or_beside_the_rest():
    first, rest, beside, named = ({"levels": ["kommune"], "sections": ["5-*", "2"]}, {"levels": ["kommune"]}, {"levels": ["kommune"], "sections": ["7"], "adds": True}, {"levels": ["kommune"], "services": ["service_type:a"]})
    line = {"rules": [first, rest, beside, named]}
    of = lambda *numbers, service="service_type:b", level="kommune": appealrules.rules_for(line, level, service, numbers)  # noqa: E731
    assert of("5-1") == [first] and of("2", "3") == [first, rest] and of("7") == [rest, beside] and of("50-1") == [rest]
    assert of("5-1", service="service_type:a") == [named] and of("5-1", level="stat") == []


@pytest.mark.parametrize("change, fault", [
    ({"review_status": "accepted"}, "the line is not made or marked as it must be"),
    ({"document": "Prøveloven"}, "the line is not made or marked as it must be"),
    ({"rules": [{"body": BODY}]}, "a rule has a field that is not known, or does not say whether it is for the kommuner or the state"),
    ({"rules": [{"levels": ["kommune"], "body": {**BODY, "passages": []}}]}, "an answer has no sentence, or not the words it rests on"),
    ({"rules": [{"levels": ["kommune"], "body": BODY, "no_appeal": BODY}]}, "a rule says both that one cannot complain and how to do it"),
    ({"general": "stat"}, "the general rule must be one rule in forvaltningsloven with all three answers"),
])
def test_a_line_that_says_too_little_is_a_fault(change, fault):
    assert appealrules.line_faults(LINES) == [] and fault in {f for _, f in appealrules.line_faults([*LINES[:2], {**LINE, **change}])}


def test_two_lines_for_one_act_or_no_general_rule_stop_the_build(tmp_path: Path):
    assert ("stat", "the general rule is not there") in appealrules.line_faults([LINES[0], LINE])
    with pytest.raises(BuildFailed, match="appeal rules: every line is marked, stands once"):
        built(tmp_path, (*LINES, LINE)).write(tmp_path / "builds")


def test_a_build_with_no_lines_has_no_table_and_no_file(tmp_path: Path):
    build = make_build(tmp_path)
    assert "service_type_appeal" not in build.tables
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    assert not (tmp_path / "dist" / "data" / "service_appeals.json").exists() and Api(database).answer("GET", f"/v1/service-types/{TYPE}/appeal", "")[0] == 404


UDIR = {"publisher": "Utdanningsdirektoratet", "title": "Hvem er klageinstanser?", "url": "https://www.udir.no/klage/", "last_changed": "2025-06-26", "read_on": "2026-12-27"}


def test_a_public_bodys_page_stands_beside_the_act_with_its_name_and_never_alone(tmp_path: Path):
    page = {"source": UDIR, "quote": "Departementet har delegert ansvaret."}
    both = {**BODY, "passages": [*BODY["passages"], page]}
    of = lambda body: {**LINE, "rules": [{"levels": ["kommune"], "body": body}]}  # noqa: E731
    assert rule_of(built(tmp_path, (*LINES[:2], of(both))))["body"]["passages"][1]["source"] == UDIR
    for wrong in ({**BODY, "passages": [page]}, {**BODY, "passages": [*BODY["passages"], {**page, "source": {**UDIR, "read_on": ""}}]}):
        assert "an answer has no sentence, or not the words it rests on" in {f for _, f in appealrules.line_faults([*LINES[:2], of(wrong)])}


def test_the_ordinary_page_names_a_public_bodys_page_and_gives_a_rule_its_own_words_in_place_of_the_letter(tmp_path: Path):
    body = {**BODY, "passages": [*BODY["passages"], {"source": UDIR, "quote": "Departementet har delegert ansvaret."}]}
    lines = (*LINES[:2], {**LINE, "rules": [{"levels": ["kommune"], "body": body, "instead": says("Du trenger ikke et vedtak.", "3", BODY["passages"][0]["quote"], "LOV-2001-01-01-1")}]})
    export(load(built(tmp_path, lines).write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist")
    page = (tmp_path / "dist" / "les" / "tjeneste" / "proving.html").read_text("utf-8")
    assert f'href="{UDIR["url"]}"' in page and "Utdanningsdirektoratet: " in page and "(lest 27.12.2026)" in page
    assert "Du trenger ikke et vedtak." in page and "Det gjelder når du har fått et enkeltvedtak" not in page and "skal si hvordan du klager" not in page
    assert "Er vedtaket et enkeltvedtak etter forvaltningsloven, skal brevet si" in (tmp_path / "dist" / "les" / "tjeneste" / "legat.html").read_text("utf-8")


def committed() -> dict[str, dict]:
    return {x["id"]: x for x in map(json.loads, COMMITTED.read_text("utf-8").splitlines())}


def test_one_can_complain_about_a_place_in_barnehage():
    """Barnehageloven § 17 hands the matter to a regulation with rules of its own (QA on PR 984)."""
    (rule,) = appealrules.rules_for(committed()["appeal-lov-2005-06-17-64"], "kommune", "service_type:barnehageplass", ["16", "17", "10"])
    assert "no_appeal" not in rule and [(rule[k]["passages"][0]["document"], rule[k]["passages"][0]["section"]) for k in appealrules.PARTS] == [("FOR-2005-12-16-1477", n) for n in ("8", "9", "7")]
    # § 17 takes forvaltningsloven's chapters IV to VI out, so its § 27 on the letter is not named: the regulation says what one is told (§ 3) and who may complain (§ 6)
    assert [p["section"] for p in rule["instead"]["passages"]] == ["6", "3"] and "enkeltvedtak" not in rule["instead"]["answer_nb"]
    assert rule["body"]["answer_nb"] == "Kommunens klageorgan." and rule["deadline"]["answer_nb"].startswith("3 uker")


LONG = {f"service_type:{x}" for x in ("brukerstyrt-personlig-assistanse", "helse-og-omsorgstjenester-i-hjemmet", "korttidsopphold-i-institusjon", "stoette-til-paaroerende", "stoettekontakt", "plass-i-sykehjem", "omsorgsbolig")}


def test_the_letter_holds_for_the_health_services_the_law_keeps_it_for_and_for_what_one_pays():
    """Pasient- og brukerrettighetsloven § 2-7 takes chapters IV and V of forvaltningsloven out, and keeps them for some services (QA on PR 984)."""
    lines = committed()
    for name in ("appeal-lov-2011-06-24-30", "appeal-lov-1999-07-02-63"):
        for service in LONG:
            (rule,) = appealrules.rules_for(lines[name], "kommune", service, ["3-2", "2-1"])
            assert "instead" not in rule and "3-2 a ." in rule["also"]["passages"][0]["quote"] and rule["deadline"]["answer_nb"].startswith("4 uker")
        (rest,) = appealrules.rules_for(lines[name], "kommune", "service_type:fastlege", ["3-2", "2-1c"])
        assert "also" not in rest and rest["instead"]["passages"][-1]["quote"].endswith("§ 3-2 a .")
    (paid,) = lines["appeal-for-2011-12-16-1349"]["rules"]
    assert "instead" not in paid and paid["also"]["passages"][0]["section"] == "2"


def test_a_complaint_on_an_urgent_decision_in_child_welfare_goes_to_nemnda_and_the_rest_to_statsforvalteren():
    """Barnevernsloven § 12-9 third paragraph sends the cases in § 14-23 to nemnda, and § 5-5 a decision to move the child (issue #1085)."""
    line = committed()["appeal-lov-2021-06-18-97"]
    of = lambda service, *numbers: appealrules.rules_for(line, "kommune", f"service_type:{service}", numbers)  # noqa: E731
    urgent, moved, rest = of("barnevernstiltak", "1-6", "15-2")
    assert [r["body"]["answer_nb"] for r in (urgent, moved, rest)] == ["Barneverns- og helsenemnda.", "Barneverns- og helsenemnda.", "Statsforvalteren."]
    assert all(n in urgent["about_nb"] for n in ("4-2 til 4-6", "7-7")) and "4-1" not in urgent["about_nb"] and "§ 4-1" in rest["about_nb"]
    assert urgent["send_to"]["answer_nb"] == "Rett til nemnda." and moved["send_to"]["answer_nb"].startswith("Til barnevernstjenesten")   # the kommune prepares it (§ 14-8)
    assert "nevner ingen frist" in urgent["deadline"]["answer_nb"] and urgent["deadline"]["passages"][-1]["document"] == "LOV-1967-02-10"   # the three weeks are not told as this act's own
    assert "tingretten" in rest["also"]["answer_nb"] and [p["section"] for p in rest["also"]["passages"]] == ["5-1", "14-25", "14-25"]
    # a service that rests on the sections themselves
    assert [r["body"]["answer_nb"] for r in of("x", "4-1")] == ["Statsforvalteren."] and "also" not in of("x", "4-1")[0]
    assert {r["body"]["answer_nb"] for n in ("4-2", "4-3", "4-4", "4-5", "4-6", "7-7", "5-5") for r in of("x", n)} == {"Barneverns- og helsenemnda."}


def rows_of(line: dict, service: str, numbers: list[str]) -> list[dict]:
    """The rules of one line for a service, as the check on the table sees them."""
    return [{"service_type_id": service, "document_ids": [line["document"]], "about": r.get("about_nb")} for r in appealrules.rules_for(line, "kommune", service, numbers)]


CONTROL = "service_type:kontroll-med-salg-og-skjenking-av-alkohol"


def test_a_withdrawn_licence_goes_to_statsforvalteren_and_penalty_points_follow_the_general_rule():
    """Alkoholloven § 1-16 names § 1-8 on withdrawal, and alkoholforskriften § 10-5 sends points to forvaltningsloven (issue #1086)."""
    law, regulation = (committed()[f"appeal-{x}"] for x in ("lov-1989-06-02-27", "for-2005-06-08-538"))
    withdrawn, points = appealrules.rules_for(law, "kommune", CONTROL, ["1-9"])
    assert appealrules.rules_for(regulation, "kommune", CONTROL, ["9-1"]) == [withdrawn, points]   # the same words, so the page has them once
    assert withdrawn["about_nb"] == "Når kommunen inndrar bevillingen" and withdrawn["body"]["answer_nb"] == "Statsforvalteren, som bare kan vurdere om vedtaket er lovlig."
    assert [p["section"] for p in withdrawn["body"]["passages"]] == ["1-16", "1-16"] and "§ 1-8" in withdrawn["body"]["passages"][0]["quote"]
    assert [p["section"] for p in withdrawn["also"]["passages"]] == ["10-5"] and "senere vedtak om inndragning" in withdrawn["also"]["passages"][0]["quote"]
    assert points["about_nb"] == "Når kommunen gir prikker" and points["body"]["answer_nb"].startswith("Kommunestyret, eller en klagenemnd")
    for part in appealrules.PARTS:   # each has the act's own words, so the page never says that there was no rule for the points
        assert {p["document"] for p in points[part]["passages"]} == {"FOR-2005-06-08-538", "LOV-1967-02-10"}
        assert "Vedtak etter annet ledd kan påklages etter forvaltningslovens regler." in {p["quote"] for p in points[part]["passages"]}


def test_the_test_of_knowledge_keeps_the_general_rule_and_the_licences_statsforvalteren():
    line = committed()["appeal-lov-1989-06-02-27"]
    of = lambda service, *numbers: [(r.get("about_nb"), r.get("body", {}).get("answer_nb", "")[:16]) for r in appealrules.rules_for(line, "kommune", f"service_type:{service}", numbers)]  # noqa: E731
    assert of("kunnskapsproeven-etter-alkoholloven", "1-7c") == [(None, "")] and of("skjenkebevilling", "1-7", "4-2", "4-5", "7-1") == [(None, "Statsforvalteren")]
    manager, owner, premises = of("endring-av-bevilling", "1-7c", "1-10")
    assert "skjenkelokalet eller skjenketiden (kapittel 4)" in premises[0] and premises[1] == "Statsforvalteren"
    named = [r for r in line["rules"] if r.get("about_nb") == premises[0]]
    assert [p["section"] for p in named[0]["body"]["passages"]] == ["1-16", "1-16", "4-2", "4-4"]
    assert "styrer" in manager[0] and manager[1] == "" and "eierskifte" in owner[0] and owner[1] == "Statsforvalteren"


@pytest.mark.parametrize("service", ["service_type:tilsyn-med-barnehager", "service_type:klage-paa-barnehagetilbudet"])
def test_supervision_of_barnehager_has_one_answer_and_the_check_stops_two_that_look_alike(service: str):
    """Barnehageloven § 12 names § 53, where the kommune gives orders after supervision, and does not name § 10 (issue #1086)."""
    line = committed()["appeal-lov-2005-06-17-64"]
    (rule,) = appealrules.rules_for(line, "kommune", service, ["10", "53"])
    assert rule["body"]["answer_nb"] == "Statsforvalteren." and rule["body"]["passages"][0]["section"] == "12" and "§ 53" in rule["body"]["passages"][0]["quote"]
    assert rule["about_nb"].endswith("(§ 53)") and appealrules.not_told_apart(rows_of(line, service, ["10", "53"])) == []
    assert not any("10" in r.get("sections", ()) for r in line["rules"])
    before = {**line, "rules": [r for r in line["rules"] if service not in r.get("services", ())]}   # as the line was
    assert appealrules.not_told_apart(rows_of(before, service, ["10", "53"])) == [(service, line["document"], "")]


def test_a_rule_written_later_has_its_own_day_and_the_rest_of_the_line_keeps_the_lines(tmp_path: Path):
    lines = committed()
    for name in ("appeal-lov-1989-06-02-27", "appeal-for-2005-06-08-538", "appeal-lov-2005-06-17-64"):
        assert lines[name]["written_on"] == "2026-12-27" and {r["written_on"] for r in lines[name]["rules"] if "written_on" in r} == {"2026-12-28"}
    later = "2026-12-30"
    of = lambda day: (*LINES[:2], {**LINE, "rules": [{"levels": ["kommune"], "body": BODY}, {"levels": ["kommune"], "body": BODY, "about_nb": "Gebyr", "written_on": day}]})  # noqa: E731
    rows = [r for r in built(tmp_path, of(later)).rows("service_type_appeal") if r["service_type_id"] == TYPE]
    assert {r["about"]: r["written_on"] for r in rows} == {None: MADE["written_on"], "Gebyr": later}
    assert "a rule has a day that is not a day" in {f for _, f in appealrules.line_faults(of("i går"))}


def test_two_rules_of_one_act_that_nothing_tells_apart_stop_the_build(tmp_path: Path):
    other = says("Kommunen.", "3", BODY["passages"][0]["quote"], "LOV-2001-01-01-1")
    of = lambda **more: (*LINES[:2], {**LINE, "rules": [{"levels": ["kommune"], "body": BODY}, {"levels": ["kommune"], "body": other, **more}]})  # noqa: E731
    with pytest.raises(BuildFailed, match="two rules of one act for a service each say which decisions they are for"):
        built(tmp_path, of()).write(tmp_path / "builds")
    named = built(tmp_path, of(about_nb="Når det gjelder gebyr"))
    named.write(tmp_path / "named")
    assert sorted(r["about"] or "" for r in named.rows("service_type_appeal") if r["service_type_id"] == TYPE) == ["", "Når det gjelder gebyr"]


def test_the_ministry_is_not_given_as_the_one_who_decides_under_opplaeringslova():
    bodies = [r["body"] for name in ("appeal-lov-2023-06-09-30", "appeal-for-2024-06-03-900") for r in committed()[name]["rules"] if "har gitt oppgaven videre" in r["body"]["answer_nb"]]
    assert len(bodies) == 2 and all(any(p.get("source", {}).get("publisher") == "Utdanningsdirektoratet" for p in b["passages"]) for b in bodies)
    assert not any(r["body"]["answer_nb"].startswith("Departementet") for x in committed().values() for r in x["rules"] if "body" in r)


def test_the_committed_lines_hold():
    lines = list(committed().values())
    assert appealrules.line_faults(lines) == [] and len(lines) >= 97 and {x["kind"] for x in lines} == {"appeal_rule"}


# --- the page ---
PLACE = {"section_id": "section:x:3", "section_number": "3", "section_title": "Klage", "document_id": "law:x", "document_title": "Lov om prøving", "document_short_title": "Prøveloven", "quote": "Vedtaket kan påklages til statsforvalteren."}
USUAL = {**PLACE, "section_id": "section:f:29", "section_number": "29", "document_id": "law:f", "document_short_title": "Forvaltningsloven – fvl", "quote": "Fristen er 3 uker."}
ACT = {"document_id": "law:x", "document_title": "Lov om prøving", "document_short_title": "Prøveloven"}
UNREAD = {"state": "unread", "text": None, "reason": "not_read", "passages": []}
RULE = {"documents": [ACT], "about": None, "no_appeal": None, "instead": None, "also": None, "body": {"state": "own", "text": "Statsforvalteren.", "reason": None, "passages": [PLACE]}, "deadline": {"state": "general", "text": "3 uker.", "reason": None, "passages": [USUAL]},
        "send_to": {**UNREAD, "reason": "section_not_read", "passages": [{**PLACE, "quote": None}]}, **MADE}
DATA = {"rules": [RULE], "general": [USUAL], "letter": USUAL, "coming_law": {"document_id": "law:ny", "document_title": "Ny", "document_short_title": None}}


@needs_node
def test_the_block_tells_the_acts_own_rule_the_general_one_and_what_is_not_known_apart():
    block = render("appealNode", DATA)
    own, usual, unknown = map(text, find(block, "dd"))
    assert block["attrs"]["class"] == "ki" and block["attrs"]["id"] == "klage" and text(block).startswith("Oppsummert av KI testmodell 1, 22.12.2026 Ikke validert")
    assert own == "Statsforvalteren.Står i Prøveloven § 3." and usual == "3 uker.Den vanlige regelen. KI fant ingen egen regel i Prøveloven. Se Forvaltningsloven § 29."
    assert unknown == "Vet ikke. Det er kommet en paragraf om klage som KI ikke har lest ennå. Se Prøveloven § 3." and "Loven bak tjenesten kan ha egne regler." in text(block)
    assert "«Vedtaket kan påklages til statsforvalteren.»" in text(find(block, "details")[0]) and "Den gjelder ikke ennå" in text(block) and "#section/section%3Ax%3A3" in {a["attrs"]["href"] for a in find(block, "a")}


@needs_node
def test_a_public_bodys_page_is_named_with_a_link_and_the_day_it_was_read():
    rule = {**RULE, "body": {**RULE["body"], "passages": [PLACE, {"source": UDIR, "quote": "Departementet har delegert ansvaret."}]}}
    block = render("appealNode", {**DATA, "rules": [rule]})
    assert "Utdanningsdirektoratet: Hvem er klageinstanser?" in text(find(block, "dd")[0]) and "(lest 27.12.2026)" in text(find(block, "dd")[0]) and UDIR["url"] in {a["attrs"]["href"] for a in find(block, "a")} and "Se ordene i kildene" in text(block)


@needs_node
def test_the_letter_and_the_words_on_a_decision_stand_only_where_forvaltningsloven_holds():
    own = {**RULE, "about": "Opptak", "instead": {**RULE["body"], "text": "Du trenger ikke et vedtak."}}
    alone, both, unread = (text(render("appealNode", {**DATA, "rules": rules})) for rules in ([own], [own, RULE], [{**RULE, "body": UNREAD, "deadline": UNREAD, "send_to": UNREAD}]))
    assert "Du trenger ikke et vedtak." in alone and "enkeltvedtak" not in alone and "skal si hvordan" not in alone and "forvaltningslov." not in alone
    assert "Brevet med et vedtak etter Prøveloven skal si hvordan du klager" in both and "Dette gjelder når du har fått" not in both
    assert "Er vedtaket et enkeltvedtak etter forvaltningsloven, skal brevet si" in unread and "Dette gjelder når du har fått" not in unread
    longer = text(render("appealNode", {**DATA, "rules": [{**RULE, "also": {**RULE["body"], "text": "Reglene gjelder etter to uker."}}]}))
    assert "Reglene gjelder etter to uker." in longer and "Dette gjelder når du har fått et enkeltvedtak" in longer and "Brevet med vedtaket skal si hvordan" in longer
    usual = text(render("appealNode", DATA))
    assert "Dette gjelder når du har fått et enkeltvedtak" in usual and "Brevet med vedtaket skal si hvordan" in usual


@needs_node
def test_an_act_nobody_has_read_is_told_once_and_a_service_without_a_section_has_no_text_from_ai():
    unread = render("appealNode", {**DATA, "rules": [{**RULE, "body": UNREAD, "deadline": UNREAD, "send_to": UNREAD}]})
    assert find(unread, "dd") == [] and text(unread).count("KI har ikke lest hva Prøveloven sier om klage ennå.") == 1
    none = render("appealNode", {**DATA, "rules": [{**RULE, "documents": [], "body": UNREAD, "deadline": UNREAD, "send_to": UNREAD}]})
    assert none["attrs"]["class"] == "group" and "Vi vet ikke hvilke klageregler som gjelder" in text(none) and "Statsforvalteren" not in text(none) and "Oppsummert av KI" not in text(none)


@needs_node
def test_a_decision_nobody_can_complain_about_says_only_that_and_two_acts_have_a_heading_each():
    no = {**RULE, "about": "Kommuneplanen", "no_appeal": {**RULE["body"], "text": "Du kan ikke klage."}, "body": None, "deadline": None, "send_to": None}
    block = render("appealNode", {**DATA, "rules": [no, RULE]})
    assert [text(h) for h in find(block, "h3")] == ["Kommuneplanen", "Andre vedtak etter Prøveloven"] and len(find(block, "dd")) == 3 and "Du kan ikke klage." in text(block)
