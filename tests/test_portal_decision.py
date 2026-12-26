"""The decision sheet on the page: as today first, the same points for every course, what is not assessed said in words, no best
course, and fact, analysis and proposal told apart (issues #464, #465, #473). The words here are made up for the test."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from ogl_publish import ssbexact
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
        named = "KI" in text(find(row, "th")[0])
        for cell in find(row, "td"):
            assert named or "Ikke vurdert" in text(cell) or "KI" in text(cell), text(cell)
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


# --- the ground beside the claim (issue #583) ---------------------------------------------------------------------------

EXACT = [{"label": "Innbyggere i alt, 2026", "url": "https://data.ssb.no/api/pxwebapi/v2/tables/07459/data?x=1", "value": 2925, "rows": 1}, {"label": "Netto utgift, 2025", "url": "https://data.ssb.no/api/pxwebapi/v2/tables/12367/data?x=1", "value": 998473, "rows": 2}]
TOLD = {"id": "plan", "from": "source", "statement": "Kommunen mangler folk.", "publisher": "Prøveby", "title": "Plan", "url": "https://example.org/plan", "read_on": "2026-12-24", "sections": [], "figure": None, "exact": [], "passages": []}


def proof(fact: dict, href: str | None = None) -> str:
    return " ".join(text(render("((f, h) => kiProof(f, h))", {"__args": [fact, href]})).split())


@needs_node
def test_each_ground_says_in_words_which_of_four_things_it_is():
    law, figure = SHEET["facts"][1], {**SHEET["facts"][0], "figure": {"value": 2925, "column": "residents"}, "exact": EXACT[:1]}
    assert proof(law, "#section/x") == "Står i loven: «… skal prøve …» Prøveloven § 1."
    assert proof({**TOLD, "passages": ["Vi mangler folk.", "Det blir verre."]}) == "Står i kilden: «Vi mangler folk.» «Det blir verre.» Prøveby, Plan (lest 24.12.2026)."
    assert proof(figure) == "Står i kilden: Prøver: 30. Se tallet hos SSB."
    assert proof(TOLD) == "Gjengitt av KI: Kommunen mangler folk. Vi mangler avsnittet fra kilden her. Åpne kilden og se selv. Prøveby, Plan (lest 24.12.2026)."


@needs_node
def test_words_from_a_table_have_the_plain_sentence_first_and_the_figures_a_press_away():   # issue #727: a run of figures without columns cannot be read
    rows = ["Beløp i 1000 2027 2028", "Renter 26 032 31 026 50 271 60 550"]
    drawn = render("(f => kiProof(f))", {"__args": [{**TOLD, "passages": rows}]})
    assert text(drawn).startswith("Gjengitt av KI: Kommunen mangler folk. ") and "Står i kilden" not in text(drawn) and "Prøveby, Plan" in text(drawn)
    fold, = find(drawn, "details")
    assert [text(p) for p in find(fold, "p")] == ["«" + r + "»" for r in rows]   # every word quoted is still there to check
    prose = "Gjeldsgraden synker fra 110,6% i 2026 til 105,6% ved utgangen av 2030."
    assert proof({**TOLD, "passages": [prose]}) == "Står i kilden: «" + prose + "» Prøveby, Plan (lest 24.12.2026)."


@needs_node
def test_a_sum_of_ours_is_never_said_to_stand_in_the_source_and_shows_its_parts():
    worked = {**SHEET["facts"][0], "statement": "Trenger 212 mill. kr mer.", "figure": {"value": 212, "column": "net_change"}, "exact": EXACT}
    assert proof(worked).startswith("Regnet ut av oss: Trenger 212 mill. kr mer. Bygger på: Innbyggere i alt, 2026: 2 925 · Netto utgift, 2025: 998,5 mill. kr.")
    assert proof({**worked, "exact": EXACT[:1]}).startswith("Regnet ut av oss") and proof({**worked, "exact": []}).startswith("Regnet ut av oss")


@needs_node
def test_a_sum_of_several_rows_at_ssb_is_ours_although_it_has_one_address():   # QA on #615: SSB prints 484 581 and 513 892, not their sum
    parts = [ssbexact.spending("1508", ["257", "258"], "net", "2025", 998473)]
    fact = {**SHEET["facts"][0], "statement": "Hjemmetjenester, netto driftsutgifter: 998,5 millioner kroner.", "figure": {"value": 998473, "column": "net"}, "exact": parts}
    assert proof(fact) == ("Regnet ut av oss: Hjemmetjenester, netto driftsutgifter: 998,5 millioner kroner. Bygger på: Netto utgift, 2025, 2 rader som legges sammen: 998,5 mill. kr. SSB, Tabell 1.")
    assert proof({**fact, "exact": [ssbexact.spending("1508", ["232"], "net", "2025", 5)]}).startswith("Står i kilden")
    assert proof({**fact, "figure": {"value": 1, "column": "residents"}, "exact": [ssbexact.residents("1508", "19-66", "2026", 1)]}).startswith("Regnet ut av oss")


@needs_node
def test_the_ground_is_open_under_why_now_and_one_press_away_in_the_table():
    block = drawn(sheet())
    closed = [d for d in find(block, "details") if text(d).startswith("Se grunnlaget")]
    assert closed and all("not-in-note" in d["attrs"]["class"] for d in closed) and "Se grunnlaget (1)" in text(find(block, "tbody")[0])
    now = next(ul for ul in find(block, "ul") if ul["attrs"].get("class") == "ki-points")
    assert not find(now, "details") and "Står i loven: «… skal prøve …»" in text(now)
    assert "Et sitat viser hva kilden sier, ikke at KI har forstått den riktig." in text(block)
    assert not [w for w in ("✓", "✔", "% sikker") if w in text(block)]


@needs_node
def test_the_note_carries_the_sources_own_words():
    note = text(render('(s => el("p", {}, decisionNote(s)))', {"__args": [sheet(facts=[*copy.deepcopy(SHEET["facts"]), {**TOLD, "passages": ["Vi mangler folk."]}])]}))
    assert "[3] Kommunen mangler folk. Prøveby, Plan. https://example.org/plan Kilden sier: «Vi mangler folk.»" in note
    assert "Et sitat viser hva kilden sier, ikke at KI har forstått den riktig." in note


def test_a_closed_fold_is_not_printed_as_an_empty_line():
    assert "@media print{.proof-fold{display:none}}" in (SRC / "styles.css").read_text("utf-8")


# --- the way on to the workbench (issue #584) -----------------------------------------------------------------------------

BENCH = (SRC / "workbench.js").read_text("utf-8")


def draft_of(s: dict, **chosen) -> str:
    """The text the workbench makes of a sheet, before and after the reader's own choices."""
    empty = {"title": "", "when": "", "area": "", "ai": True, "out": [], "duties": [], "same": {"gives": "", "costs": ""}, "own": {"title": "", "gives": "", "costs": ""}, "choice": "", "why": "", **chosen}
    return text(render(f"((sheet, s) => {{ {BENCH}\n const m = {{ code: '0301', name: 'Prøveby', kommune: 'Prøveby', decision: true, areas: [], figures: null, duties: null, lawSource: {{}}, made: 'Prøvemodell 1, 22.12.2026',"
                       " ...workbench.sheetMatter(sheet) }; return el('p', {}, workbench.plainOf(workbench.textOf(m, s, '2026-12-24'))); })", {"__args": [s, empty]}))


def every_word(s: dict) -> list[str]:
    courses = [s["as_today"], *s["options"]]
    return [x["text"] for x in (s["headline"], s["who_decides"], *(c[k] for c in courses for k in ("what", "against")), *(p for c in courses for p in c["points"].values() if p))]


@needs_node
def test_the_text_has_the_same_question_and_the_same_words_for_every_course_as_the_decision_page():
    note, page = draft_of(sheet()), text(drawn(sheet()))
    assert SHEET["question"] + " (forslag fra KI)" in note
    for words in every_word(sheet()):
        assert words in note and words in page, words
    assert note.index("\nSom i dag\n") < note.index("\nFlytt (forslag fra KI)\n") < note.index("\nDel (forslag fra KI)\n")
    assert "Fortsette som i dag" not in note and "Vi har ikke tall for hva dette vil koste framover." not in note


@needs_node
def test_the_text_says_what_nobody_has_assessed_who_decides_and_what_is_not_known():
    note = draft_of(sheet())
    assert note.count("Ikke vurdert: ") == 3 and "Ikke vurdert: hva det koster og hva det betyr for ansatte." in note
    assert "Gjengitt av KI fra kilden, hvem som avgjør: Kommunestyret. [" in note and "Analyse fra KI, det vi ikke vet: Hvor mange som slutter. Kan endre: Om det går." in note
    assert "Tekst merket «fra KI» eller «av KI» er skrevet av Prøvemodell 1, 22.12.2026. Ingen fagperson har validert den." in note


@needs_node
def test_every_ground_goes_with_the_text_and_no_word_of_kis_is_called_a_fact():
    facts = [{**SHEET["facts"][0], "statement": "Regnestykke: 5 millioner kroner mer.", "figure": {"value": 5, "column": "net_change"}, "exact": EXACT}, SHEET["facts"][1], {**TOLD, "passages": ["Vi mangler folk."]}]
    own = {**SHEET["facts"][0], "id": "eget", "statement": "Prøver i dag: 7.", "figure": {"value": 7, "column": "net"}}   # SSB's own figure, in a sentence AI wrote (QA's review of PR #624)
    s = sheet(facts=copy.deepcopy([*facts, own]))
    s["headline"]["facts"] = ["tall", "lov", "plan", "eget"]
    note = draft_of(s)
    assert "Tall fra SSB, gjengitt av KI: Prøver i dag: 7. [" in note
    assert "Regnestykke fra Forvaltningstvilling Norge, gjengitt av KI: 5 millioner kroner mer. [" in note and "Regnestykke: 5" not in note
    assert "Gjengitt av KI fra kilden: Kommunen skal prøve. Loven sier: «… skal prøve …» [" in note and "Gjengitt av KI fra kilden: Kommunen mangler folk. Kilden sier: «Vi mangler folk.» [" in note
    assert "Fakta" not in note
    assert 'm.sheet ? inBox("summary", b, "om tallene saken bygger på"' in BENCH   # on the page they stand in AI's own frame


@needs_node
def test_what_the_reader_takes_out_and_chooses_is_followed():
    note = draft_of(sheet(), out=["flytt"], choice="del", why="Det er best for oss.")
    assert "Gjør Flytt" not in note and "Vår tekst: Vi anbefaler «Del» (forslag fra KI)." in note and "Vår tekst, begrunnelse: Det er best for oss." in note
    assert "Innstillingen er ikke fylt ut." in draft_of(sheet())


def test_the_decision_page_and_the_workbench_lead_to_each_other():
    page = (SRC / "decision.js").read_text("utf-8")
    assert '"#" + workbench.address(sheet.region_code, sheet.id) }, "Lag saken")' in page
    assert 'link("decision/" + enc(sheet.id), "Sammenlign valgene side om side")' in BENCH and "x.id === matter && x.region_code === code && kiMarked(x)" in BENCH


# --- one list of matters (issue #584) -------------------------------------------------------------------------------------

DRAFTS = [json.loads(line) for line in (Path(__file__).resolve().parents[1] / "core" / "publish" / "drafts" / "model_drafts.jsonl").read_text("utf-8").splitlines()]


@needs_node
def test_a_matter_the_two_have_in_common_stands_once_with_the_comparison_first():
    decisions = [{"title": "Skal vi flytte?", "when": "2027"}, {"title": "Skal vi låne?", "when": "2028"}]
    listed = lambda same: text(render('((d, s) => el("p", {}, mattersOf(d, s).map(m => (m.sheet ? "side om side: " : "") + m.title).join(" | ")))', {"__args": [decisions, [sheet(instead_of=same)]]}))  # noqa: E731
    assert listed("Skal vi flytte?") == "side om side: Hvordan skal Prøveby prøve? | Skal vi låne?"
    assert listed(None) == "side om side: Hvordan skal Prøveby prøve? | Skal vi flytte? | Skal vi låne?"


@needs_node
def test_the_decisions_are_not_shown_a_second_time_under_the_summary():
    under = lambda listed: text(render('((b, c, l) => el("div", {}, decisionsFor(b, c, l)))', {"__args": [{"data": [sheet()], "page": {"left_out": []}}, "0301", listed]}))  # noqa: E731
    assert SHEET["question"] in under(False) and under(True) == ""


@needs_node
def test_a_reader_sees_the_way_to_a_comparison_without_opening_anything():
    """Three presses from the front page: Kommune, which one, and the comparison (issue #667)."""
    row = {"headline": {"kind": "fakta", "text": "Det blir flere.", "facts": ["kilde"]}, "summary": [], "decisions": [], "changes": [], "patterns": [], "unsure": [], "written_on": "2026-12-23",
           "generated_by": SHEET["generated_by"], "review_status": "unreviewed", "mark": SHEET["mark"], "region_code": "0301",
           "facts": [{"id": "kilde", "statement": "Det blir flere.", "from": "source", "publisher": "Prøveetaten", "title": "Side", "url": "https://eksempel.test/side", "read_on": "2026-12-23", "exact": [], "passages": []}]}   # a summary with no source is not drawn at all
    block = render(f"((b, s) => {{ {BENCH}\n globalThis.workbench = workbench; return brief.draw(b, 'Prøvestad', '2026-12-25', null, [s]); }})", {"__args": [row, sheet()]})
    folded = [text(a) for d in find(block, "details") for a in find(d, "a")]
    assert "Sammenlign 3 valg" in [text(a) for a in find(block, "a")] and "Sammenlign 3 valg" not in folded and "Lag saken" not in folded


def test_what_a_sheet_stands_instead_of_is_a_matter_in_its_own_kommunes_summary():
    briefs = {d["region_code"]: [x["title"] for x in d["decisions"]] for d in DRAFTS if d["kind"] == "kommune_brief"}
    named = {d["region_code"]: d["instead_of"] for d in DRAFTS if d["kind"] == "decision_sheet"}
    assert all(title is None or title in briefs[code] for code, title in named.items()) and any(named.values())


@needs_node
def test_the_way_goes_from_the_kommunes_list_by_its_own_links_to_a_finished_text():
    s = sheet(instead_of="Skal vi flytte?")
    listed = render(f"((d, all) => {{ {BENCH}\n globalThis.workbench = workbench; return el('div', {{}}, mattersOf(d, sheetsOf(all, '0301')).map(m => m.sheet ? [sheetMatterIn(m.sheet), sheetWays(m.sheet)] : workbench.way('0301', m.decision))); }})",
                    {"__args": [[{"title": "Skal vi flytte?", "when": "2027"}, {"title": "Skal vi låne?", "when": "2028"}], {"data": [s]}]})
    ways = [(text(a), a["attrs"]["href"]) for a in find(listed, "a")]
    assert [words for words, _ in ways] == ["Sammenlign 3 valg", "Lag saken", "Før møtet", "Lag en sak av dette"]
    assert ways[0][1] == "#decision/" + s["id"] and ways[1][1] == "#arbeidsbenk/0301/" + s["id"] and ways[2][1] == "#formotet/" + s["id"]
    matter = ways[1][1].rsplit("/", 1)[1]   # the workbench finds the sheet by the id in the address
    note = draft_of(next(x for x in [s] if x["id"] == matter), choice="del", why="Det er best for oss.")
    assert s["question"] in note and "Vår tekst: Vi anbefaler «Del» (forslag fra KI)." in note and "Vår tekst, begrunnelse: Det er best for oss." in note


@needs_node
def test_no_sentence_of_ais_is_called_a_fact_on_the_page_or_in_its_note():
    """QA settled it on 24 Dec 2026: the comparison and the page before the meeting use the same labels."""
    for words in (text(drawn(sheet())), text(render('(s => el("p", {}, decisionNote(s)))', {"__args": [sheet()]}))):
        assert "Fakta er" not in words and "[Fakta]" not in words and "FaktaKommunestyret" not in words and "Fakta Kommunestyret" not in words and "Gjengitt av KI" in words


def test_the_workbench_names_the_sources_of_all_it_shows():
    """The ideas and the comparison are answers of their own, so their sources stand in the foot too (QA's note on #630)."""
    assert "bodies: [whole, all, others, sheet ? sheets : null].filter(Boolean)" in BENCH
