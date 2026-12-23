"""The decision sheet on the page: as today first, the same points for every course, what is not assessed said in words, no best
course, and fact, analysis and proposal told apart (issues #464, #465, #473). The words here are made up for the test."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from test_rundskriv_comments_portal import find, needs_node, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
S = "section:2001-01-01-1:paragraf-1"


def said(words: str, kind: str = "analyse", *facts: str) -> dict:
    return {"kind": kind, "text": words, "facts": list(facts or ("lov",))}


def course(title: str, field: str | None, cost: dict | None) -> dict:
    return {"title": title, "field": field, "what": said("Gjør " + title, "forslag" if field else "analyse"), "against": said("Mot " + title),
            "points": {"law": said("Loven om " + title), "cost": cost, "staff": None, "who_gains_who_loses": said("Vinner"), "risk": said("Risiko"), "can_be_undone": said("Ja")},
            "weakest_point": {"point": "staff", "why": None}}


SHEET = {"id": "prove-0301", "region_code": "0301", "service_area_id": None, "written_on": "2026-12-22", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
         "mark": "Forslag fra KI (Prøvemodell 1, 2026-12-22). Ikke validert.", "question": "Hvordan skal Prøveby prøve?", "headline": said("Prøveby har 30 prøver.", "analyse", "tall"),
         "who_decides": said("Kommunestyret.", "fakta"), "decide_by": None, "why_now": [said("Tallet er 30.", "fakta", "tall"), said("Loven gjelder.", "fakta")],
         "as_today": course("Som i dag", None, said("Koster 5.", "fakta", "tall")), "options": [course("Flytt", "Helse", said("Koster 6.", "analyse", "tall")), course("Del", "Samarbeid", None)],
         "unknowns": [{"unknown": "Hvor mange som slutter.", "would_change": "Om det går."}],
         "facts": [{"id": "tall", "from": "build", "statement": "Prøver: 30.", "publisher": "SSB", "title": "Tabell 1", "url": "https://www.ssb.no/statbank/table/1", "read_on": None, "sections": [], "figure": {"value": 30}},
                   {"id": "lov", "from": "section", "statement": "Kommunen skal prøve.", "publisher": "Lovdata", "title": "Prøveloven § 1", "url": "https://lovdata.no/x", "read_on": None, "figure": None,
                    "sections": [{"section_id": S, "document_id": "law:2001-01-01-1", "number": "1", "quote": "skal prøve", "in_force_state": "in_force", "in_force_note": None, "role": "must"}]}]}


def sheet(**changes) -> dict:
    return {**copy.deepcopy(SHEET), **changes}


def drawn(s: dict, today: str = "2026-12-23"):
    return render("decisionSheet", {"__args": [s, today]})


@needs_node
def test_as_today_stands_first_and_every_course_is_set_against_the_same_points():
    [table] = [t for t in find(drawn(sheet()), "table")]
    head = [text(th) for th in find(find(table, "thead")[0], "th")]
    assert head[0] == "Punkt" and head[1].endswith("Som i dag") and head[2].endswith("Flytt") and head[3].endswith("Del")
    rows = find(find(table, "tbody")[0], "tr")
    assert len(rows) == 9 and all(len(find(row, "td")) == 3 for row in rows)


@needs_node
def test_what_nobody_has_assessed_is_said_in_the_cell_and_for_all_the_courses():
    block = drawn(sheet())
    rows = {text(find(row, "th")[0]): row for row in find(find(block, "tbody")[0], "tr")}
    cost = next(row for name, row in rows.items() if name.startswith("Hva det koster"))
    assert text(find(cost, "td")[2]).endswith("Ikke vurdert")
    assert "Dette er ikke vurdert for et eneste valg: hva det betyr for ansatte." in text(block)
    assert text(block).count("Ingen har vurdert hva det betyr for ansatte.") == len(find(block, "tr")[-1]["children"]) - 1   # the weakest ground, for each course
    assert text(find(block, "tr")[-1]["children"][0]) == "Det svakeste grunnlagetAnalyse fra KI"
    assert "Analyse fra KI Dette mener KI mangler" in text(block)


@needs_node
def test_every_statement_says_what_kind_it_is():
    block = drawn(sheet())
    for row in find(find(block, "tbody")[0], "tr")[:-1]:
        named = "KI" in text(find(row, "th")[0]) or "Fakta" in text(find(row, "th")[0])
        for cell in find(row, "td"):
            assert named or "Ikke vurdert" in text(cell) or "KI" in text(cell) or "Fakta" in text(cell), text(cell)
    assert text(block).startswith("Forslag fra KI Prøvemodell 1, 22.12.2026") and SHEET["mark"] in text(block)


@needs_node
def test_no_course_is_called_the_best():
    words = text(drawn(sheet())).lower() + (SRC / "decision.js").read_text("utf-8").split("const POINTS")[1].lower()
    assert not [w for w in ("anbefal", "beste valg", "poeng", "score", "rangering") if w in words]


@needs_node
def test_the_law_is_grouped_by_what_it_demands_and_the_page_does_not_say_what_is_lawful():
    block = drawn(sheet())
    assert "Må" in [text(h) for h in find(block, "h3")] and "Kan" not in [text(h) for h in find(block, "h3")]
    assert "Siden sier ikke at et valg er lovlig eller ulovlig." in text(block) and "«… skal prøve …»" in text(block)
    links = [a["attrs"].get("href") for a in find(block, "a")]
    assert f"#section/{S.replace(':', '%3A')}" in links and "https://www.ssb.no/statbank/table/1" in links and "https://lovdata.no/x" not in links


@needs_node
def test_what_the_sources_do_not_say_is_said():
    assert "Ingen av kildene oppgir en frist." in text(drawn(sheet())) and "Vi vet ikke hvem som avgjør." in text(drawn(sheet(who_decides=None)))
    with_date = text(drawn(sheet(decide_by={"date": "2027-01-15", "statement": said("Fristen er satt.", "fakta")})))
    assert "Innen 15.1.2027." in with_date


@needs_node
def test_an_old_sheet_says_that_it_is_old_and_one_without_its_marks_is_not_drawn():
    assert "mer enn tre måneder gammelt" in text(drawn(sheet(), "2027-06-01")) and "tre måneder" not in text(drawn(sheet()))
    for broken in (sheet(review_status="reviewed"), sheet(generated_by=None), sheet(written_on="")):
        assert drawn(broken) is None
        assert text(render('((b, code) => el("div", {}, decisionsFor(b, code)))', {"__args": [{"data": [broken]}, "0301"]})) == ""


@needs_node
def test_the_note_has_the_order_of_a_case_paper_and_leaves_the_decision_to_the_person():
    note = text(render('(s => el("p", {}, decisionNote(s)))', {"__args": [sheet()]}))
    heads = [line[3:] for line in note.split("\n") if line.startswith("## ")]
    assert heads[:2] == ["Bakgrunn", "Alternativer"] and heads[-3:] == ["Det vi ikke vet", "Kilder", "Forslag til vedtak"]
    assert note.endswith("## Forslag til vedtak\n(Skrives av den som har saken.)")
    assert "[Analyse fra KI] Hvor mange som slutter. Kan endre: " in note
    assert "Del: Ikke vurdert." in note and "[Forslag fra KI] Gjør Flytt [2]" in note and "[2] Kommunen skal prøve. Lovdata, Prøveloven § 1. https://lovdata.no/x" in note


@needs_node
def test_a_kommunes_page_leads_to_its_own_decisions_and_no_others():
    show = lambda code: render('((b, code) => el("div", {}, decisionsFor(b, code)))', {"__args": [{"data": [sheet()]}, code]})
    assert SHEET["question"] in text(show("0301")) and "#decision/prove-0301" in json.dumps(show("0301")) and "Ikke validert" in text(show("0301"))
    assert text(show("4032")) == ""
    lost = render('((b, code) => el("div", {}, decisionsFor(b, code)))', {"__args": [{"failed": True}, "0301"]})
    assert "Vi fikk ikke hentet forslagene til beslutninger akkurat nå." in text(lost) and "Prøv igjen" in text(lost)


@needs_node
def test_a_sheet_that_was_taken_out_is_told_with_the_reason():
    body = {"data": [], "page": {"left_out": [{"id": "x", "region_code": "0301", "service_area_id": None, "reasons": ["figures_changed: abc"]}]}}
    show = lambda b, code: text(render('((b, code) => el("div", {}, decisionsFor(b, code)))', {"__args": [b, code]}))
    assert show(body, "0301") == "Et forslag fra KI til en beslutning her er tatt bort, fordi et tall det bygger på, er endret eller mangler i dataene nå." and show(body, "4032") == ""
    body["page"]["left_out"][0]["reasons"] = ["sections_changed: § 1", "figures_changed: abc"]
    assert "en paragraf det bygger på og et tall det bygger på, er endret eller mangler" in show(body, "0301")


def test_a_sheet_that_is_not_there_is_said_plainly_and_a_lost_request_is_not_called_missing():
    view = (SRC / "decision.js").read_text("utf-8").split("async function decisionView")[1]
    assert 'api("/decision-sheets").catch(notThere)' in view and "Ingen forslag er skrevet ennå" in view and "Vi fant ikke dette forslaget" in view


def test_the_view_has_an_address_a_place_in_the_menu_and_a_task_for_the_assistant():
    share = (SRC / "share.js").read_text("utf-8")
    assert 'name === "decision" ? decisionView(args[0])' in share and share.count('decision: "kommune"') == 2 and 'decision: ["Skriv et utkast til saksframlegg' in share
