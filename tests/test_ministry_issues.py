"""The issues a ministry should look at first: the rule that counts and orders them, the gate, the answer, the plain page and the view. No network.

The figures are the small made-up ones of test_ministry.py; the last tests read the drafts and the source files in the repository.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from ogl_publish import plainpages
from ogl_publish.api import Api
from ogl_publish.build import Build, Input, sha256_of
from ogl_publish import factwords
from ogl_publish.export import export
from ogl_publish.issuefacts import WHY_TYPED_IN, Facts, row_faults
from ogl_publish.kommunebrief import loose_digits, marking_faults
from ogl_publish.ministry import LINES, MINISTRIES
from ogl_publish.ministrybrief import grade_faults
from ogl_publish.ministryissue import FEWEST, KIND, MOST, SIGNS, Evidence, order, proof_faults, proofs, rows_of
from ogl_publish.ministrywork import KIND as WORK
from ogl_publish.steps import ministryissue as step, modeltext
from ogl_publish.store import load

from test_ministry import DRAFTS, FIN, HOD, ROOT, built, failed
from test_plain_pages import ki_lines_without_a_source
from test_publish import AI_DRAFT, REASONS, get
from test_rundskriv_comments_portal import find, needs_node, render, text

OLD, NEW = "storting:decision:1", "storting:decision:2"
MADE = {"model": "Prøvemodell", "version": "1"}
WAY = {"gives": "Mer tid.", "costs": "Mer arbeid."}
PROPOSAL = {"page": 14, "title": "Prop. 1 S", "url": step.KUDOS + "prove"}


READ: dict[str, list[str]] = {}   # what scripts/fact_words.py would have found, by place


def at(row: dict, words: str) -> dict:
    """The row, saying where its words stand and not what they are."""
    row = {**row, "find": [{"words": [words]}]}
    READ[factwords.key(factwords.asked_at(row), row["find"][0])] = [words]
    return row


def words_read() -> list[dict]:
    return [{"key": k, "url": "", "words": w, "read_on": "2026-12-28", "why": None} for k, w in READ.items()]


def words(**sections: str) -> factwords.Words:
    held = {"section": [{"id": f"section:{k}", "document_id": "law:x", "number": "4", "text": t} for k, t in sections.items()], "document": [{"id": "law:x", "title": "Prøveloven", "eli": "https://lovdata.no/x", "in_force_state": "in_force"}]}
    return factwords.Words(words_read(), lambda name: held.get(name, []))


def request(id_: str, session: str) -> dict:
    return at({"id": id_, "session": session, "number": 7, "decided": "2026-11-01", "case_title": "Sak", "url": step.STORTINGET + id_, "read_on": "2026-12-27"}, f"Stortinget ber om noe ({session}).")


REQUESTS = [request(OLD, "2025-2026"), request(NEW, "2026-2027")]
PROPOSALS = [at({"type": "priority", "id": f"{HOD}:koe", "ministry": HOD, "read_on": "2026-12-27", **PROPOSAL}, "Køene skal ned."),
             at({"type": "priority", "id": f"{FIN}:skatt", "ministry": FIN, "read_on": "2026-12-27", **PROPOSAL}, "Skatten skal være enkel."),
             at({"type": "unfinished", "id": f"{HOD}:{OLD}", "request": OLD, "session": "2025-2026", "number": 7, "ministry": HOD, "read_on": "2026-12-27", **PROPOSAL}, "2025–2026 7 Køene Nei")]


def issue(id_: str, **ties) -> dict:
    return {"id": id_, "type": "utfordring", "title": f"Sak om {id_}", "why": "Køen er lang.", "audits": [], "requests": [], "chapters": [], "lines": [], "priority": None, "laws": [],
            "ways": [{"field": "Teknologi", "what": "Følg opp hjemme.", **WAY}, {"field": "Regler", "what": "Gjør henvisningen enklere.", **WAY}], **ties}


SAID = {"publisher": "Prøvekilde", "title": "Prøverapport", "url": "https://example.org/r", "page": 3, "read_on": "2026-12-27", "note": None}
FACTS = [at({"id": "ramme", "what": "Rammen", "value": 24.253, "unit": "milliarder kroner", **SAID}, "Stridsvogner 24 253 4 641"), at({"id": "stoette", "what": "Støtten", "value": 4.253, "unit": "milliarder kroner", **SAID}, "Støtte 4 253"),
         at({"id": "antall", "what": "Antallet", **SAID}, "Det gjelder 54 stridsvogner."),
         {"id": "hver", "what": "Rammen delt på antallet", "reckon": {"op": "each", "of": ["ramme"], "by": 54, "by_in": "antall"}, "unit": "millioner kroner", "note": "Ikke en pris."},
         {"id": "resten", "what": "Resten", "reckon": {"op": "minus", "of": ["ramme", "stoette"]}, "unit": "milliarder kroner", "note": None},
         {"id": "loven", "what": "Forbudet", "find": [{"section_id": "section:prove", "words": ["Det er forbudt å"], "in_force_state": "any"}], **SAID, "page": None}]
TOPICS = [{"title": "Hva det koster", "points": [{"text": "Vognene er bestilt.", "facts": ["ramme", "stoette", "antall", "hver", "resten"]}], "lacks": "Vi har ikke funnet prisen i drift."}]


def draft(*issues: dict, **changed) -> dict:
    return {"id": f"{KIND}-{HOD}", "kind": KIND, "ministry": HOD, "written_on": "2026-12-27", "budget_year": 2027, "generated_by": MADE, "review_status": "unreviewed", "issues": list(issues), **changed}


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    return built(tmp_path_factory.mktemp("issues"))


@pytest.fixture(scope="module")
def held(base) -> Evidence:
    return Evidence(base.rows, base.rows("document"), REQUESTS, PROPOSALS, Facts((), words()))


def shown(held: Evidence, *issues: dict, **changed) -> dict[str, dict]:
    rows, refused = rows_of([draft(*issues, **changed)], held)
    assert refused == []
    return {r["issue"]: r for r in rows}


def why_not(held: Evidence, *issues: dict, **changed) -> list[str]:
    rows, refused = rows_of([draft(*issues, **changed)], held)
    assert rows == []
    return refused[0]["reasons"]


# --- the signs and the order ----------------------------------------------------------------------------------------

def test_each_sign_is_counted_from_what_the_build_holds(held):
    budget = held.page(HOD)["budget"]
    chapter = next(c for c in budget["chapters"] if c["now"] >= 0.05 * budget["now"])
    rows = shown(held, issue("alle", audits=["storting:audit:7"], requests=[OLD, NEW], chapters=[chapter["chapter"]], lines=[{"id": "liggedoegn", "since": _went(held)[0], "ahead": _went(held)[1]}], priority=f"{HOD}:koe"),
                 issue("ingen"))
    row = rows["alle"]
    assert row["signs"] == list(SIGNS) and row["listed"] and row["position"] == 1 and row["amount"] == chapter["now"] and row["task"] == "7"
    assert [r["unfinished"] and r["unfinished"]["ministry"] for r in row["requests"]] == [HOD, None] and row["priority"]["passages"] == ["Køene skal ned."]
    assert rows["ingen"]["signs"] == [] and not rows["ingen"]["listed"] and rows["ingen"]["task"] is None


def _went(held: Evidence) -> tuple[str | None, str | None]:
    from ogl_publish.ministryissue import _way, movement
    move = movement(next(x for x in held.page(HOD)["lines"] if x["id"] == "liggedoegn"))
    return _way(move["since"]), _way(move["until"])


def _posts(held: Evidence) -> tuple[Evidence, dict, dict]:
    """A chapter that is more than 5 per cent of the spending, with one post about the issue and one about something else, and an older year's post."""
    budget = held.page(HOD)["budget"]
    chapter = next(c for c in budget["chapters"] if c["now"] >= 0.05 * budget["now"])
    row = {"chapter": chapter["chapter"], "side": "spending", "post_group": "drift", "year": budget["year"]}
    posts = [{**row, "post": 70, "post_title": "Tilskudd til køen, kan overføres, kan nyttes under post 1", "amount": 1}, {**row, "post": 1, "post_title": "Driftsutgifter", "amount": chapter["now"] - 1}, {**row, "post": 71, "post_title": "Gammel post", "amount": 5, "year": budget["year"] - 1}]
    return Evidence(lambda name: posts if name == "state_budget_post" else held.rows(name), held.documents.values(), REQUESTS, PROPOSALS, Facts(FACTS, words(prove="Det er lov å dele."))), chapter, budget


def test_only_the_posts_about_the_issue_count_where_a_chapter_pays_mostly_for_other_things(held):
    own, chapter, _ = _posts(held)
    c = chapter["chapter"]
    rows = shown(own, issue("hele", chapters=[c]), issue("drift", chapters=[c], posts={c: [1, 70]}), issue("en-post", chapters=[c], posts={c: [70]}), issue("ingen-post", chapters=[c], posts={c: []}))
    assert [(rows[i]["amount"], rows[i]["signs"]) for i in ("hele", "drift", "en-post", "ingen-post")] == [(chapter["now"], ["money"]), (chapter["now"], ["money"]), (1, []), (0, [])]
    assert rows["en-post"]["posts"] == {c: [{"chapter": c, "post": 70, "title": "Tilskudd til køen", "amount": 1}]} and rows["ingen-post"]["posts"] == {c: []} and rows["hele"]["posts"] == {}
    assert f"unknown_post: {c}-71" in why_not(own, issue("gammel", chapters=[c], posts={c: [71]}))
    assert f"posts_of_a_chapter_not_named: {c}" in why_not(own, issue("uten", posts={c: [70]}))


def test_the_sources_behind_the_text_are_shown_give_no_sign_and_must_stand(held):
    own, *_ = _posts(held)
    row = shown(own, issue("koe", sources=["antall"]))["koe"]
    assert row["signs"] == [] and row["sources"][0]["passages"] == ["Det gjelder 54 stridsvogner."] and shown(own, issue("koe"))["koe"]["sources"] == []
    assert "unknown_fact: finnes-ikke" in why_not(own, issue("koe", sources=["finnes-ikke"]))
    assert "words_not_in_law: loven" in why_not(own, issue("koe", sources=["loven"]))


def test_an_audit_with_several_findings_gives_the_one_that_is_about_the_issue(base):
    audits = [{**r, "conclusions": [{"text": "Noe annet.", "items": []}, {"text": "Køen", "items": ["vokser."]}]} if r["id"] == "storting:audit:7" else r for r in base.rows("ministry_audit")]
    held = Evidence(lambda name: audits if name == "ministry_audit" else base.rows(name), base.rows("document"), REQUESTS, PROPOSALS)
    assert shown(held, issue("sak", audits=["storting:audit:7"], findings={"storting:audit:7": "Køen"}))["sak"]["findings"] == {"storting:audit:7": 1}


def test_most_signs_first_then_most_money_then_the_name_and_a_sign_can_be_left_out():
    rows = [{"issue": i, "signs": s, "amount": n} for i, s, n in (("b", ["audit", "money"], 5), ("a", ["audit", "money"], 5), ("c", ["storting", "priority"], 9), ("d", ["audit", "storting", "priority"], 0))]
    assert [r["issue"] for r in order(rows)] == ["d", "c", "a", "b"]
    assert [r["issue"] for r in order(rows, ["audit", "money"])] == ["a", "b", "d", "c"]


def test_the_list_stops_at_ten_and_has_no_issue_with_fewer_than_two_signs(held):
    two = {"audits": ["storting:audit:7"], "priority": f"{HOD}:koe"}
    rows = shown(held, *({**issue(f"sak-{n:02}", **two), "title": "Sak"} for n in range(MOST + 2)), issue("en", audits=["storting:audit:7"]))
    assert sum(r["listed"] for r in rows.values()) == MOST and len(rows["en"]["signs"]) == FEWEST - 1 and not rows["en"]["listed"]
    assert sorted(r["position"] for r in rows.values()) == list(range(1, MOST + 4))


# --- what is left out -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("ties, reason", [
    ({"audits": ["storting:audit:99"]}, "unknown_audit: storting:audit:99"),
    ({"audits": ["storting:audit:7"], "findings": {"storting:audit:7": "Noe annet"}}, "finding_not_in_audit: storting:audit:7"),
    ({"requests": ["storting:decision:9"]}, "unknown_request: storting:decision:9"),
    ({"chapters": ["9999"]}, "unknown_chapter: 9999"),
    ({"lines": [{"id": "finnes-ikke", "since": "opp", "ahead": None}]}, "unknown_line: finnes-ikke"),
    ({"laws": ["law:1800-01-01-1"]}, "unknown_law: law:1800-01-01-1"),
    ({"priority": f"{FIN}:skatt"}, f"priority_of_another_ministry: {FIN}:skatt"),
    ({"task": "noe"}, "unknown_task: noe"),
    ({"type": "problem"}, "unknown_type: problem"),
    ({"why": "Køen er på 40 dager."}, "digits_in_text: Køen er på 40 dager."),
    ({"why": "Riksrevisjonen sier det er kritikkverdig."}, "grade_told_of_ministry"),
    ({"ways": [{"field": "Regler", "what": "En.", **WAY}, {"field": "Regler", "what": "To.", **WAY}]}, "fewer_than_two_ways_from_different_fields"),
])
def test_an_issue_that_rests_on_something_not_held_is_left_out_with_the_reason(held, ties: dict, reason: str):
    assert [r for r in why_not(held, issue("sak", **ties)) if r.startswith(reason)]


def test_an_issue_waits_when_a_count_has_turned_since_the_text_was_written(held):
    since, ahead = _went(held)
    turned = {"opp": "ned", "ned": "opp", "likt": "opp"}[since]
    assert why_not(held, issue("sak", lines=[{"id": "liggedoegn", "since": turned, "ahead": ahead}])) == ["figures_changed: liggedoegn"]


def test_a_request_from_an_earlier_session_counts_only_when_a_ministry_says_it_is_not_done(base):
    held = Evidence(base.rows, base.rows("document"), REQUESTS, [r for r in PROPOSALS if r["type"] == "priority"])
    assert why_not(held, issue("sak", requests=[OLD])) == [f"request_not_said_to_be_open: {OLD}"] and shown(held, issue("sak", requests=[NEW]))["sak"]["signs"] == ["storting"]


def test_all_wait_when_the_budget_is_of_another_year_or_a_part_was_not_fetched(held):
    assert why_not(held, issue("sak"), budget_year=2026) == ["budget_is_of_another_year: 2027"]
    assert why_not(Evidence(lambda name: None, [], REQUESTS, PROPOSALS), issue("sak")) == [f"not_in_build: {part}" for part in ("audits", "budget", "lines")]


# --- a choice between plans: the figures and quotes behind it ------------------------------------------------------------

def test_a_sum_is_worked_out_from_rows_with_a_source_and_says_how():
    facts = Facts(FACTS, words(prove="Det er forbudt å dele. Annet."))
    assert facts.faults(r["id"] for r in FACTS) == []
    each, rest, frame = (facts.shown(i) for i in ("hver", "resten", "ramme"))
    law = facts.shown("loven")
    assert law["passages"] == ["Det er forbudt å dele."] and [p["title"] for p in law["also"]] == ["Prøveloven § 4"]
    assert Facts([{**FACTS[-1], "url": "https://lovdata.no/x"}], words(prove="Det er forbudt å dele.")).shown("loven")["also"] == []   # the address the row has already
    assert (each["figure"], each["how"], each["passages"], each["proof"]) == ("449,1 millioner kroner", "24,3 milliarder kroner delt på 54", [], "worked_out")
    assert (rest["figure"], rest["how"]) == ("20 milliarder kroner", "24,3 milliarder kroner minus 4,3 milliarder kroner") and (frame["figure"], frame["how"]) == ("24,3 milliarder kroner", None)


def test_how_many_of_one_the_price_of_another_gives_at_todays_prices():
    index = {"unit": "(2025 = 100)", "table": "14700", "data_url": "https://data.ssb.no/api/pxwebapi/v2/tables/14700/data?lang=no&valueCodes%5BContentsCode%5D=KpiIndMnd&valueCodes%5BTid%5D=2025M11&outputFormat=csv", **SAID}
    rows = [*FACTS, {"id": "nu", "what": "Indeks nå", "value": 120.0, **index}, {"id": "da", "what": "Indeks da", "value": 60.0, **index},
            {"id": "i-dag", "what": "I dag", "reckon": {"op": "indexed", "of": ["hver", "nu", "da"]}, "unit": "millioner kroner"}, {"id": "antall-for", "what": "Hvor mange", "reckon": {"op": "how_many", "of": ["ramme", "i-dag"]}, "unit": "vogner"}]
    facts = Facts(rows)
    assert facts.faults(["ramme", "antall", "hver", "nu", "da", "i-dag", "antall-for"]) == []
    assert facts.shown("i-dag")["figure"] == "898,3 millioner kroner" and facts.shown("i-dag")["how"] == "449,1 millioner kroner ganget med prisveksten, 120 (2025 = 100) delt på 60 (2025 = 100)"
    assert facts.shown("antall-for")["figure"] == "27 vogner" and facts.shown("nu")["passages"] == []
    abroad = Facts([{"id": "pris", "what": "Pris", "value": 5000, "unit": "dollar", "quote": "$3,000 to $5,000", **SAID}, {"id": "kurs", "what": "Kurs", "value": 9.9504, "decimals": 2, **index, "unit": "kroner"},
                    {"id": "kroner", "what": "I kroner", "reckon": {"op": "exchanged", "of": ["pris", "kurs"]}, "unit": "kroner"}, FACTS[0], FACTS[2], FACTS[3], {"id": "saa-mange", "what": "Antall", "reckon": {"op": "how_many", "of": ["hver", "kroner"]}, "unit": "droner"}])
    assert [(abroad.shown(i)["figure"], abroad.shown(i)["how"]) for i in ("kroner", "saa-mange")] == [("49 752 kroner", "5 000 dollar ganget med 9,95 kroner"), ("9 027 droner", "449,1 millioner kroner delt på 49 752 kroner")]
    rough = Facts([{"id": "avtale", "what": "Avtale", "value": 10, "unit": "milliarder pund", "quote": "worth £10 billion", **SAID}, {"id": "kurs", "what": "Kurs", "value": 12.6987, "decimals": 2, **index, "unit": "kroner"},
                   {"id": "norsk", "what": "I kroner", "reckon": {"op": "exchanged", "of": ["avtale", "kurs"]}, "unit": "milliarder kroner"}, FACTS[0], FACTS[2], FACTS[3], {"id": "omtrent", "what": "Antall", "reckon": {"op": "how_many", "of": ["norsk", "hver"], "round_to": 100}, "unit": "vogner"}])
    assert (rough.shown("norsk")["figure"], rough.shown("norsk")["how"]) == ("127 milliarder kroner", "10 milliarder pund ganget med 12,7 kroner")
    assert (rough.shown("omtrent")["figure"], rough.shown("omtrent")["how"]) == ("rundt 300 vogner", "127 milliarder kroner delt på 449,1 millioner kroner, rundet av til nærmeste 100")
    with pytest.raises(ValueError):
        Facts([*rows, {"id": "feil", "what": "Feil", "reckon": {"op": "minus", "of": ["ramme", "nu"]}, "unit": "milliarder kroner"}]).value("feil")


@pytest.mark.parametrize("row, fault", [({"unit": None}, "figure_not_in_quote"), ({"find": []}, "fact_without_proof"), ({"quote": "Noe."}, "words_typed_in"), ({"find": [{"words": ["n"]}]}, "place_not_read"), ({"url": None}, "lacks_address"), ({"publisher": None}, "lacks_publisher")])
def test_a_figure_that_is_not_in_its_quote_or_has_no_source_is_found(row: dict, fault: str):
    assert row_faults(FACTS[0]) == [] and fault in row_faults({**FACTS[0], **row})


@pytest.mark.parametrize("facts, fault", [([], "point_without_a_source: Vognene er bestilt."), (["borte"], "unknown_fact: borte"), (["hver", "ramme"], "sum_without_what_it_rests_on: hver"), (["loven"], "words_not_in_law: loven")])
def test_an_issue_is_left_out_when_a_point_does_not_stand_on_its_sources(held, facts: list[str], fault: str):
    own = Evidence(held.rows, held.documents.values(), REQUESTS, PROPOSALS, Facts(FACTS, words(prove="Forbudet er tatt bort.")))
    assert fault in why_not(own, issue("koe", topics=[{"title": "Hva det koster", "points": [{"text": "Vognene er bestilt.", "facts": facts}]}]))


def test_a_figure_typed_into_a_point_is_found_and_the_topics_give_no_sign(held):
    own = Evidence(held.rows, held.documents.values(), REQUESTS, PROPOSALS, Facts(FACTS, words()))
    row = shown(own, issue("koe", topics=TOPICS))["koe"]
    assert row["signs"] == [] and [f["id"] for f in row["topics"][0]["points"][0]["facts"]] == TOPICS[0]["points"][0]["facts"]
    assert row["topics"][0]["points"][0]["kind"] == "analyse"
    proposed, unknown = ([{**TOPICS[0], "points": [{**TOPICS[0]["points"][0], "kind": kind}]}] for kind in ("forslag", "fakta"))
    assert shown(own, issue("koe", topics=proposed))["koe"]["topics"][0]["points"][0]["kind"] == "forslag" and "unknown_kind_of_point: fakta" in why_not(own, issue("koe", topics=unknown))
    assert "digits_in_text: Det er 54 vogner." in why_not(own, issue("koe", topics=[{**TOPICS[0], "lacks": "Det er 54 vogner."}]))


# --- proof beside every tie (issue #1103) ---------------------------------------------------------------------------------

def test_a_tie_shows_the_words_found_when_the_build_ran_or_says_why_not(held):
    own = Evidence(held.rows, held.documents.values(), REQUESTS, PROPOSALS, Facts([*FACTS, CLOSED], words()))
    row = shown(own, issue("koe", requests=[OLD], priority=f"{HOD}:koe", sources=["antall", "stengt"], audits=["storting:audit:7"]))["koe"]
    assert row["requests"][0]["passages"] == ["Stortinget ber om noe (2025-2026)."] and row["requests"][0]["read_on"] == "2026-12-28" and row["requests"][0]["unfinished"]["passages"] == ["2025–2026 7 Køene Nei"]
    assert (row["sources"][1]["passages"], row["sources"][1]["no_proof"], row["sources"][1]["retold"]) == ([], "refused", {"text": "Dronene er raske.", "generated_by": MADE, "written_on": "2026-12-28", "review_status": "unreviewed"})
    assert [(n, p, w) for n, p, w in proofs(row) if not p] == [("stengt", None, "refused")] and len(list(proofs(row))) == 6
    unread = Evidence(held.rows, held.documents.values(), REQUESTS, PROPOSALS, Facts(FACTS))   # no file of words was given to the build
    row = shown(unread, issue("koe", requests=[NEW], priority=f"{HOD}:koe"))["koe"]
    assert [(p, w) for _, p, w in proofs(row)] == [(None, "not_read")] * 2 and row["signs"] == ["storting", "priority"]


CLOSED = {"id": "stengt", "what": "Forsøket", "no_proof": "refused", "retold": "Dronene er raske.", "generated_by": MADE, "written_on": "2026-12-28", "review_status": "unreviewed", **SAID}
AT_THE_MINISTRY = {**SAID, "url": "https://www.regjeringen.no/notat.pdf"}   # the program that reads the pages asks nothing there


@pytest.mark.parametrize("change, faults", [
    ({}, []), ({"retold": None}, ["lacks_retold"]), ({"generated_by": None}, ["retold_generated_by"]), ({"generated_by": {"model": "Prøvemodell"}}, ["retold_generated_by"]),
    ({"written_on": None}, ["retold_written_on"]), ({"review_status": "reviewed"}, ["retold_review_status"]),
])
def test_what_ai_read_in_a_closed_source_carries_its_own_mark(change: dict, faults: list[str]):
    assert row_faults({**CLOSED, **change}) == faults


def test_words_may_be_typed_in_only_from_the_site_we_never_ask_and_the_row_says_so():
    typed = {"id": "notat", "what": "Forslaget", "quote": "Det kan bli forbudt.", "typed_in": "not_asked", **AT_THE_MINISTRY}
    assert row_faults(typed) == [] and row_faults({**typed, **SAID}) == ["typed_in_without_need"] and row_faults({**typed, "typed_in": "noe"}) == ["typed_in_without_need"]
    line = draft(issue("koe", sources=["notat"]))
    def wrong(row: dict) -> list[str]:
        return proof_faults(line, Evidence(lambda name: [], [], [], [], Facts([row])))
    assert wrong(typed) == [] and wrong({k: v for k, v in typed.items() if k != "typed_in"}) == ["koe: fact_without_proof: notat"]
    seen = Facts([typed]).shown("notat")
    assert (seen["proof"], seen["passages"], seen["typed_in"], seen["read_on"]) == ("words", ["Det kan bli forbudt."], "not_asked", "2026-12-27")


def test_the_price_of_a_currency_is_worked_out_from_two_rates_for_the_euro():
    rates = [at({"id": i, "what": "Én euro", "value": v, "decimals": 4, "unit": u, **SAID}, f"{u} {v}") for i, v, u in (("nok", 10.625, "kroner"), ("usd", 1.0678, "dollar"))]
    held_ = Facts([*rates, {"id": "dollar", "what": "Dollarkursen", "reckon": {"op": "rate", "of": ["nok", "usd"]}, "decimals": 2, "unit": "kroner"}], words())
    seen = held_.shown("dollar")
    assert held_.faults(["nok", "usd", "dollar"]) == [] and (seen["figure"], seen["how"], seen["proof"]) == ("9,95 kroner", "10,625 kroner delt på 1,0678 dollar", "worked_out")


@pytest.mark.parametrize("change, wrong", [
    ({"facts": {"id": "antall", "what": "Antallet", "quote": "Det gjelder 54 stridsvogner.", **SAID}}, "koe: fact_without_proof: antall"),   # typed in, and nobody looks it up
    ({"facts": {"id": "antall", "what": "Antallet", "value": 4, "unit": "vogner", "table": "x", "data_url": "https://example.org/csv", **SAID}}, "koe: fact_without_proof: antall"),
    ({"requests": {**REQUESTS[0], "find": []}}, f"koe: fact_without_proof: {OLD}"),
    ({"requests": {**REQUESTS[0], "text": "Stortinget ber om noe."}}, f"koe: words_typed_in: {OLD}"),
    ({"proposals": {**PROPOSALS[0], "find": []}}, f"koe: fact_without_proof: {HOD}:koe"),
    ({"proposals": {**PROPOSALS[2], "find": []}}, f"koe: fact_without_proof: {OLD}"),
])
def test_a_tie_with_neither_proof_nor_a_reason_is_named(held, change: dict, wrong: str):
    line = draft(issue("koe", requests=[OLD], priority=f"{HOD}:koe", sources=["antall"]))
    parts = {"requests": REQUESTS, "proposals": PROPOSALS, "facts": FACTS}
    def evidence(p: dict) -> Evidence:
        return Evidence(held.rows, held.documents.values(), p["requests"], p["proposals"], Facts(p["facts"], words()))
    assert proof_faults(line, evidence(parts)) == []
    (part, row), = change.items()
    assert proof_faults(line, evidence({**parts, part: [row if r["id"] == row["id"] else r for r in parts[part]]})) == [wrong]


def test_an_issue_tied_to_nothing_and_an_audit_with_no_finding_are_not_shown(held, base):
    assert proof_faults(draft(issue("tom")), held) == ["tom: issue_without_proof"]
    audits = [{**r, "conclusions": []} if r["id"] == "storting:audit:7" else r for r in base.rows("ministry_audit")]
    assert why_not(Evidence(lambda name: audits if name == "ministry_audit" else base.rows(name), base.rows("document"), REQUESTS, PROPOSALS), issue("sak", audits=["storting:audit:7"])) == ["audit_without_a_finding: storting:audit:7"]


def test_a_figure_must_stand_in_the_words_that_were_found(held):
    wrong = at({"id": "feil", "what": "Rammen", "value": 25.253, "unit": "milliarder kroner", **SAID}, "Stridsvogner 24 253 4 641")
    assert "figure_not_in_words: feil" in why_not(Evidence(held.rows, held.documents.values(), REQUESTS, PROPOSALS, Facts([wrong], words())), issue("koe", sources=["feil"]))


def test_a_count_has_the_address_of_exactly_its_figures_at_ssb():
    from ogl_publish.ministryissue import movement
    asked = "https://data.ssb.no/api/pxwebapi/v2/tables/07459/data?valueCodes%5BRegion%5D=0&valueCodes%5BContentsCode%5D=Personer1&valueCodes%5BTid%5D=%2A"
    line = {"id": "stroem", "title": "Forbruk", "kind": "other", "years": {"2015": 100, "2025": 120}, "year": "2025", "value": 120, "ahead": None, "bands": [], "data_url": asked}
    assert [(p["label"], p["value"]) for p in movement(line)["exact"]] == [("Forbruk, 2015", 100), ("Forbruk, 2025", 120)]
    cell = {"id": "pris", "what": "Prisen", "value": 104.2, "unit": "", "table": "14700", "data_url": asked.replace("%2A", "2026M11"), **SAID}
    seen = Facts([cell]).shown("pris")
    assert seen["proof"] == "ssb" and "valueCodes%5BTid%5D=2026M11" in seen["exact"][0]["url"] and seen["exact"][0]["value"] == 104.2


# --- the build, the answer, the export, the plain page and the view ----------------------------------------------------

LISTED, NAMED = issue("koe", audits=["storting:audit:7"], requests=[OLD], priority=f"{HOD}:koe", topics=TOPICS, sources=["antall"]), issue("bare-en", priority=f"{HOD}:koe")


def with_issues(folder: Path, line: dict, facts: list[dict] = FACTS):
    build = built(folder)
    for name, rows in ((factwords.INPUT, words_read()), (step.REQUESTS, REQUESTS), (step.PROPOSALS, PROPOSALS), (step.FACTS, facts), (modeltext.INPUT, [AI_DRAFT, *REASONS, line])):
        path = folder / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        build.inputs[:] = [i for i in build.inputs if i.name != name] + [Input(name=name, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve")]
        build.input_sha256[name] = sha256_of(path)
    step.run(build, {})
    return build


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Path, Api]:
    folder = tmp_path_factory.mktemp("served-issues")
    build = with_issues(folder, draft(NAMED, LISTED))
    assert failed(build) == [] and build.notes["ministry_issue"]["shown"] == 1 and build.notes["ministry_issue"]["also_looked_at"] == 1
    database = load(build.write(folder / "builds"), folder / "served")
    export(database, folder / "dist", ROOT / "site" / "portal")
    return folder / "dist", Api(database)


def answer(api: Api, name: str) -> dict:
    from urllib.parse import quote
    return get(api, "/v1/ministries/" + quote(name))


def test_the_answer_and_the_file_have_the_issues_in_order_with_their_marks(served):
    dist, api = served
    body = answer(api, HOD)
    assert [(r["issue"], r["listed"]) for r in body["data"]["issues"]] == [("koe", True), ("bare-en", False)] and any("chosen by a language model" in c for c in body["caveats"])
    assert all(r["review_status"] == "unreviewed" and r["generated_by"] == MADE and r["mark"].endswith("Ikke validert.") for r in body["data"]["issues"])
    assert all(json.loads(f.read_text("utf-8"))["issues"] is None for f in (dist / "data" / "ministry").glob("*") if not f.name.startswith("helse"))
    assert json.loads(next((dist / "data" / "ministry").glob("helse*")).read_text("utf-8"))["issues"] == body["data"]["issues"]


def test_what_ai_retold_from_a_closed_source_is_in_the_export_with_its_mark(tmp_path: Path):
    """The only export in the tests that has the field, so that ``conftest.py`` can look for its line in ogl_publish/tvilling/marks.py."""
    build = with_issues(tmp_path, draft(issue("koe", priority=f"{HOD}:koe", topics=[{**TOPICS[0], "points": [{"text": "Dronene er raske.", "facts": ["stengt"]}]}])), [*FACTS, CLOSED])
    assert failed(build) == []
    export(load(build.write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist")
    (row,) = json.loads(next((tmp_path / "dist" / "data" / "ministry").glob("helse*")).read_text("utf-8"))["issues"]
    assert row["topics"][0]["points"][0]["facts"][0]["retold"] == {"text": "Dronene er raske.", "generated_by": MADE, "written_on": "2026-12-28", "review_status": "unreviewed"}


def test_a_line_without_its_mark_stops_the_build(tmp_path: Path):
    assert "ministry issues: every line names its model and version, its day and review_status unreviewed" in failed(with_issues(tmp_path, draft(LISTED, review_status="reviewed")))


def test_a_tie_without_proof_stops_the_build_and_the_note_counts_the_rest(tmp_path: Path, monkeypatch):
    said = "ministry issues: every tie to a source has the source's own words, an exact address at SSB or a reason why not"
    build = with_issues(tmp_path / "held", draft(LISTED))
    assert failed(build) == [] and build.notes["ministry_issue"]["proof"] == {"ties": 10, "words": 8, "ssb": 0, "worked_out": 2, "without": [], "typed_in": [], "typed_in_why": WHY_TYPED_IN, "laws_without_a_source": 0}
    monkeypatch.setitem(REQUESTS[0], "find", [])
    assert said in failed(with_issues(tmp_path / "none", draft(LISTED)))


def test_a_fragment_that_has_never_fitted_stops_the_build_and_one_whose_source_changed_is_listed(tmp_path: Path, monkeypatch):
    """Issue #1287: a typo in ``find`` stood on the page as «not found». Now it stops the build with the row, the fragment and the address. A page
    that someone else has edited since the fragment fitted must not hold the build: it stays «not found» and the notes list it. Nor does a source that did not answer."""
    typo = {**FACTS[2], "find": [{"words": ["Det gjelder 45 stridsvogner."]}]}
    wanted, said = factwords.key(factwords.asked_at(typo), typo["find"][0]), "antall: «Det gjelder 45 stridsvogner.» fits no place, or more than one, in https://example.org/r"
    original = words_read
    def build_with(name: str, **line) -> Build:
        monkeypatch.setitem(READ, wanted, None)
        lines = [{**r, "missing": ["Det gjelder 45 stridsvogner."], **line} if r["key"] == wanted else r for r in original()]
        monkeypatch.setattr(sys.modules[__name__], "words_read", lambda: lines)
        return with_issues(tmp_path / name, draft(LISTED), [*FACTS[:2], typo, *FACTS[3:]])
    stop = next(c for c in build_with("typo", why=factwords.NOT_FOUND, new=True).checks if c["check"] == step.UNMATCHED)
    assert not stop["passed"] and said in stop["detail"]
    for name, line in (("changed", {"why": factwords.NOT_FOUND, "new": False}), ("unknown", {"why": factwords.NOT_FOUND}), ("silent", {"why": factwords.NOT_READ})):
        build = build_with(name, **line)
        assert step.UNMATCHED not in failed(build), name
        assert build.notes["ministry_issue"]["words_gone_from_source"] == ([] if name == "silent" else [said]), name


def test_the_words_found_say_which_fragments_fit_no_place_and_only_for_a_source_that_was_read():
    place = {"words": ["vedtar"]}
    lines = [{"key": factwords.key("https://example.org/a", place), "url": "https://example.org/a", "words": None, "read_on": None, "why": factwords.NOT_FOUND, "missing": ["vedtar"]},
             {"key": factwords.key("https://example.org/b", place), "url": "https://example.org/b", "words": None, "read_on": None, "why": factwords.NOT_READ}]
    found, a = factwords.Words(lines), ["«vedtar» fits no place, or more than one, in https://example.org/a"]
    assert found.unmatched({"find": [place]}, "https://example.org/a") == [] and found.unmatched({"find": [place]}, "https://example.org/a", new=False) == a, "nobody can tell whether it fitted before"
    lines[0]["new"] = True
    assert found.unmatched({"find": [place]}, "https://example.org/a") == a and found.unmatched({"find": [place]}, "https://example.org/a", new=False) == []
    assert all(found.unmatched({"find": [place]}, f"https://example.org/{u}", new) == [] for u in "bc" for new in (True, False))
    assert step.unmatched(found, [{"id": "a", "url": "https://example.org/a", "find": [place]}, {"id": "q", "url": "https://example.org/a", "quote": "vedtar"}]) == [f"a: {a[0]}"]


def test_a_row_shown_with_neither_proof_nor_reason_stops_the_build_whatever_let_it_in(tmp_path: Path, monkeypatch):
    said = "ministry issues: everything a source is said to say has its proof beside it, or says why there is none"
    monkeypatch.setattr(Evidence, "said", lambda self, row: {"passages": [], "no_proof": None, "read_on": None})
    build = with_issues(tmp_path, draft(LISTED))
    assert failed(build) == [said]


def test_the_plain_page_has_the_sources_own_words_and_a_mark_on_every_line_ai_wrote(served):
    page = (served[0] / "les" / plainpages.ministry_file(HOD)).read_text("utf-8")
    own = page[page.index('<h2 id="saker">'):page.index("KI-oppsummeringen er ikke med")] if "KI-oppsummeringen er ikke med" in page else page[page.index('<h2 id="saker">'):page.index('<h2 id="ki">')]
    assert "viktigst" not in own.lower() and "Saker å se på først" in own   # the count says who has pointed at an issue, not how much it matters
    assert "Prøvemodell 1, 27.12.2026" in own and "[Ikke validert]" in own and "1. Sak om koe" in own and "bare-en" not in own
    assert "«Ventetiden er for lang.»" in own and "«Køene skal ned.»" in own and "Stortinget ber om noe (2025-2026)." in own and "skriver at rapporteringen om vedtaket ikke er avsluttet: «2025–2026 7 Køene Nei»" in own and "3 av 5 tegn" in own
    assert own.count("[Forslag fra KI]") == 2 and own.count("[Analyse fra KI]") == 3 and ki_lines_without_a_source(own) == []
    assert "449,1 millioner kroner. Vårt regnestykke: 24,3 milliarder kroner delt på 54. Ikke en pris." in own and "«Det gjelder 54 stridsvogner.»" in own and "Dette fant vi ikke: Vi har ikke funnet prisen i drift." in own


@needs_node
def test_the_box_says_what_ai_chose_what_was_counted_and_what_each_source_says(served):
    data = answer(served[1], HOD)["data"]
    box = render("ministryIssues.draw", {"__args": [HOD, data]})
    words = text(box)
    assert "viktigst" not in words.lower() and "Saken å se på først" in words
    assert "Prøvemodell" in words and "Ikke validert" in words and "KI har valgt sakene, koblet kildene til dem" in words and "Rekkefølgen er en telling" in words
    assert "3 av 5 tegn: Riksrevisjonen, Stortinget, Eget mål" in words and "«Ventetiden er for lang.»" in words and "side 14 i PDF-en" in words and "Listen har færre enn ti saker" in words
    assert "Dette har vi ikke funnet for saken: budsjettkapitler eller poster som til sammen er minst 5 prosent av departementets utgifter og et tall fra SSB som har endret seg minst 5 prosent, eller ventes å gjøre det til 2035." in words
    assert "Sak om bare-en (1 av 5 tegn)" in words and len(find(box, "input")) == len(SIGNS)
    links = [a["attrs"]["href"] for a in find(box, "a")]
    assert f"#arbeidsbenk/departement/{'Helse-%20og%20omsorgsdepartementet'}/sak-koe" in links and step.KUDOS + "prove" in links and step.STORTINGET + OLD in links


@needs_node
def test_the_page_says_which_posts_count_and_which_chapter_does_not(served):
    data = answer(served[1], HOD)["data"]
    first, second, third = data["budget"]["chapters"][:3]
    post = {"chapter": first["chapter"], "post": 70, "title": "Tilskudd til køen", "amount": 2_000_000}
    row = {**data["issues"][0], "chapters": [first["chapter"], second["chapter"]], "posts": {first["chapter"]: [post], second["chapter"]: []}, "share": 7}
    words = text(render("ministryIssues.draw", {"__args": [HOD, {**data, "issues": [row]}]}))
    none = "Kapittelet betaler mest for annet. KI fant ingen egen post for saken, så beløpet teller ikke her."
    assert first["chapter_title"] + ", post 70 Tilskudd til køen" in words and "Det er 7,0 % av departementets utgifter." in words and none in words and "betaler også for annet" not in words
    assert "Flere kilder bak teksten" in words and "«Det gjelder 54 stridsvogner.»" in words
    short = {**data, "issues": [row], "budget": {**data["budget"], "chapters": [{**c, "chapter_title": "Tiltak mv."} for c in data["budget"]["chapters"]]}}
    assert "Tiltak mv. " + none in text(render("ministryIssues.draw", {"__args": [HOD, short]}))
    whole = {**row, "chapters": [first["chapter"], third["chapter"]], "posts": {first["chapter"]: [post]}}
    assert "Kapittelet uten post betaler også for annet." in text(render("ministryIssues.draw", {"__args": [HOD, {**data, "issues": [whole]}]}))


@needs_node
def test_there_is_no_box_without_a_mark_or_without_a_listed_issue(served):
    data = answer(served[1], HOD)["data"]
    unmarked = copy.deepcopy(data)
    for r in unmarked["issues"]:
        r["generated_by"] = None
    for m in (unmarked, {**data, "issues": None}, {**data, "issues": data["issues"][1:]}):
        assert render("ministryIssues.draw", {"__args": [HOD, m]}) is None


@needs_node
@pytest.mark.parametrize("signs", [list(SIGNS), ["audit", "money"], ["storting"], ["change", "priority", "storting"]])
def test_the_page_orders_by_the_same_rule_as_the_build(signs: list[str]):
    rows = [{"issue": f"s{n:02}", "signs": [s for k, s in enumerate(SIGNS) if n >> k & 1], "amount": n * 7 % 5} for n in range(32)]
    said = render("((rows, on) => el('p', {}, ministryIssues.order(rows, on).map(r => r.issue).join(' ')))", {"__args": [rows, signs]})
    assert text(said).split() == [r["issue"] for r in order(rows, signs)]


def test_the_plain_page_marks_what_ai_read_and_what_was_typed_in():
    class Pages:
        def web(self, url: str, words_: str) -> str:
            return words_
    read, typed = (Facts([r]).shown(r["id"]) for r in (CLOSED, {"id": "notat", "what": "Forslaget", "quote": "Det kan bli forbudt.", "typed_in": "not_asked", **AT_THE_MINISTRY}))
    assert plainpages._fact_told(Pages(), read).startswith("Forsøket: [Gjengitt av KI] Dronene er raske. (Prøvemodell 1, 28.12.2026) [Ikke validert] Ikke vist med kildens ord. Nettstedet slipper ikke programmet vårt inn")
    assert plainpages._fact_told(Pages(), typed) == "Forslaget: «Det kan bli forbudt.» (Prøvekilde, Prøverapport, side 3). KI leste ordene der. Programmet som henter kildenes ord, spør ikke regjeringen.no, så ordene er ikke hentet på nytt."


@needs_node
def test_the_page_says_in_words_what_it_could_not_show_and_marks_what_ai_read_there(served):
    data = answer(served[1], HOD)["data"]
    row = {**data["issues"][0], "laws": [{"document_id": "law:2001-01-01-1", "title": "Prøveloven"}], "topics": [], "sources": [{**data["issues"][0]["sources"][0], "passages": [], "no_proof": "refused", "retold": {"text": "Dronene er raske.", "generated_by": MADE, "written_on": "2026-12-28", "review_status": "unreviewed"}},
                                                                                                       {**data["issues"][0]["sources"][0], "typed_in": "not_asked"}]}
    row["requests"] = [{**row["requests"][0], "passages": [], "no_proof": "not_found"}]
    words_ = text(render("ministryIssues.draw", {"__args": [HOD, {**data, "issues": [row]}]}))
    assert "Gjengitt av KI Dronene er raske. Prøvemodell 1, 28.12.2026 Ikke validert Ikke vist med kildens ord. Nettstedet slipper ikke programmet vårt inn" in words_ and "KI leste ordene der. Programmet som henter kildenes ord, spør ikke regjeringen.no, så ordene er ikke hentet på nytt." in words_
    assert "Stortinget har bedt om: Ikke vist med kildens ord. Vi fant ikke igjen ordene i kilden da siden ble laget." in words_ and "(lest 28.12.2026)" in words_
    assert "Prøveloven. KI har valgt lovene. Vi viser ikke hvilken paragraf valget bygger på." in words_


# --- what is in the repository -------------------------------------------------------------------------------------------

def lines_of(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def test_the_issues_in_the_repository_are_marked_and_tied_to_what_the_source_files_hold():
    drafts = [d for d in lines_of(DRAFTS) if d["kind"] == KIND]
    requests, proposals = {r["id"]: r for r in lines_of(step.REQUESTS_FILE)}, lines_of(step.PROPOSALS_FILE)
    priorities, unfinished = {r["id"]: r for r in proposals if r["type"] == "priority"}, {r["request"] for r in proposals if r["type"] == "unfinished"}
    newest, counts = max(r["session"] for r in requests.values()), {x["id"] for x in LINES}
    assert sorted(d["ministry"] for d in drafts) == sorted(MINISTRIES)
    for d in drafts:
        assert marking_faults(d) == [] and len({i["id"] for i in d["issues"]}) == len(d["issues"]), d["ministry"]
        for i in d["issues"]:
            words = [i["title"], i["why"], *(w[k] for w in i["ways"] for k in ("field", "what", "gives", "costs"))]
            assert [t for t in words if loose_digits(t)] == [] and grade_faults(i) == [] and len({w["field"] for w in i["ways"]}) >= 2, (d["ministry"], i["id"])
            assert all(r in requests and (requests[r]["session"] == newest or r in unfinished) for r in i["requests"]), (d["ministry"], i["id"])
            assert i["priority"] is None or priorities[i["priority"]]["ministry"] == d["ministry"], (d["ministry"], i["id"])
            assert {x["id"] for x in i["lines"]} <= counts, (d["ministry"], i["id"])


def test_every_point_in_the_repository_rests_on_rows_that_hold_and_every_row_is_used():
    rows, used = lines_of(step.FACTS_FILE), []
    facts = Facts(rows)   # nothing is read here: whether the words stand there, the build finds out
    assert [(r["id"], f) for r in rows for f in row_faults(r)] == [] and len({r["id"] for r in rows}) == len(rows)
    for i in (i for d in lines_of(DRAFTS) if d["kind"] == KIND for i in d["issues"] if i.get("topics")):
        points = [p for t in i["topics"] for p in t["points"]]
        ids = [f for p in points for f in p["facts"]]
        assert facts.faults(ids) == [] and all(p["facts"] for p in points) and len({p["facts"][0] for p in points}) == len(points), i["id"]   # the workbench names a point by its first row
        used += ids
    behind = [i["sources"] for d in lines_of(DRAFTS) if d["kind"] == KIND for i in d["issues"] if i.get("sources")]
    assert [f for ids in behind for f in facts.faults(ids)] == []
    used += [f for ids in behind for f in ids]
    for d in (d for d in lines_of(DRAFTS) if d["kind"] == WORK):
        used += [*d["assumed"]["facts"], *(f for w in d["work"] for f in w["facts"])]
    assert sorted(set(used)) == sorted(r["id"] for r in rows)


def test_every_tie_in_the_repository_says_where_its_words_stand_and_two_sources_are_closed():
    """What the build holds hard, seen before a build. The closed ones are NRK and Naval News. Two quotes from regjeringen.no are typed in, since the program that reads the words asks nothing there."""
    rows = lines_of(step.FACTS_FILE)
    held = Evidence(lambda name: [], [], lines_of(step.REQUESTS_FILE), lines_of(step.PROPOSALS_FILE), Facts(rows))
    drafts = [d for d in lines_of(DRAFTS) if d["kind"] == KIND]
    assert [f for d in drafts for f in proof_faults(d, held)] == []
    assert sorted(r["id"] for r in rows if r.get("no_proof")) == ["drone-response", "nato-taskforce"]
    assert sorted(r["id"] for r in rows if r.get("typed_in")) == ["kilde-kdd-korttidsutleie-2", "kilde-kdd-korttidsutleie-3"]


def test_the_script_says_which_sentence_and_which_request_no_longer_stand_on_their_page():
    spec = importlib.util.spec_from_file_location("ministry_priorities", ROOT / "scripts" / "ministry_priorities.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    rows = [r for r in PROPOSALS if r["ministry"] == HOD]
    assert script.faults_of(rows, {14: "Vedtak 7 Nei. Kø-\nene skal", 15: "ned."}) == []
    assert script.faults_of(rows, {14: "Vedtak 17 Nei.", 15: "Køene skal ned."}) == [f"{HOD}:{OLD}: request 7 is not on page 14"]
    assert script.faults_of(rows, {13: "Køene skal ned. 7"}) == [f"{HOD}:koe: the sentence is not on page 14", f"{HOD}:{OLD}: request 7 is not on page 14"]
    quotes = [{"id": "a", "find": [{"words": ["Kø-ene er", "er lange"]}], "page": 2}, {"id": "b", "quote": "Ett ord", "page": None}]
    assert script.quote_faults(quotes, {2: "Køene er", 3: "lange"}) == ["b: the quote is not there"]
    assert script.quote_faults(quotes[1:], script.pages_of(b"<script>x</script><p>Ett <b>ord</b></p>")) == []
