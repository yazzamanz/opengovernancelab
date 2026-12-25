"""The program an agent writes the kommuner's summaries with (scripts/kommune_briefs/brief.py, issue #635). Nothing here asks the network."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "kommune_briefs"))
import brief  # noqa: E402

DRAFTS = sorted((ROOT / "scripts" / "kommune_briefs" / "drafts").glob("*.json"))


def a_draft(**changed):
    said = {"kind": "analyse", "text": "Reserven er nesten brukt opp.", "facts": ["x"]}
    draft = {"rests_on": "council", "state": "unread", "headline": dict(said), "summary": [dict(said)] * 2,
             "changes": [{"title": "Ny skole", "when": "2027", "status": "vedtatt", "until": None, "fact": {**said, "kind": "fakta"}, "here": dict(said)}] * 2,
             "patterns": [{**said, "title": "Lite å gå på"}] * 2,
             "decisions": [{"title": "Hva skal bygges?", "when": "2027", "why": dict(said),
                            "options": [{"field": f, "title": "Vent", "gives": "Kan gi tid.", "costs": "Bygget blir eldre.", "facts": ["x"]} for f in ("Bygg", "Økonomi")]}] * 2,
             "unsure": ["Vi har ikke lest vedtaket."], "own_facts": {}, "own_sources": {}}
    return {**draft, **changed}


def said_of(text):
    faults, look = brief.author_faults(a_draft(summary=[{"kind": "fakta", "text": text, "facts": ["x"]}] * 2), robek=False)
    return " ".join(faults), " ".join(look)


def test_every_kommune_is_in_one_batch_or_done_or_left_to_another_session():
    listed = brief.listed()
    planned = [c for batch in listed["batches"] for c in batch]
    assert len(planned) == len(set(planned)) and not set(planned) & set(listed["left_to_others"])
    assert set(planned) | set(listed["left_to_others"]) | brief.done() == set(listed["kommuner"]) and len(listed["kommuner"]) == 357


def test_no_national_fact_rests_on_a_site_that_refuses_programs():
    assert not [s for s in brief.listed()["sources"].values() if "regjeringen.no" in s["url"] or "lovdata.no" in s["url"]]


def test_the_drafts_are_of_known_kommuner_say_how_far_they_are_checked_and_are_not_in_the_build_yet():
    codes = {p.stem for p in DRAFTS}
    assert codes <= set(brief.listed()["kommuner"]) and not codes & brief.done()
    for path in DRAFTS:
        draft = json.loads(path.read_text("utf-8"))
        assert draft["state"] in ("unread", "judged", "read") and draft["rests_on"] in (None, *brief.RESTS), path.stem


def test_a_projection_told_as_fact_is_a_fault_and_one_with_an_owner_is_not():
    assert "a projection told as fact" in said_of("Det blir {pop:80+:2040} eldre i 2040.")[0]
    assert "a projection told as fact" in said_of("Tallet på barn faller fram til 2035.")[0]
    assert "a projection told as fact" not in said_of("SSB venter {pop:80+:2040} eldre i 2040.")[0]


def test_the_reader_is_shown_words_that_often_go_further_than_the_source():
    look = said_of("Planen går opp bare hvis alle kutt virker.")[1]
    assert "«bare»" in look and "money from the state" not in look
    assert "money from the state" in said_of("Rammetilskuddet er lavere enn ventet.")[1]


@pytest.mark.parametrize(("rests", "unsure", "fault"), [("council", "Tallene er små.", False), ("proposal", "Tallene er små.", True),
                                                        ("proposal", "Vi har ikke lest kommunestyrets vedtak om budsjettet.", False), (None, "Tallene er små.", True)])
def test_a_text_that_does_not_rest_on_the_councils_decision_says_so(rests, unsure, fault):
    faults, _ = brief.author_faults(a_draft(rests_on=rests, unsure=[unsure]), robek=False)
    assert any("unsure must say" in f or "rests_on" in f for f in faults) is fault


def test_a_kommune_in_robek_is_told_so():
    assert any("ROBEK" in f for f in brief.author_faults(a_draft(), robek=True)[0])


def test_a_quote_is_found_as_the_source_writes_it_and_a_changed_word_is_not():
    page = "ADRESSE: https://x.no/a\n\nMeirforbruket må dekkjast\n inn | innan 2027 – seinast.\n"
    assert brief.find("Meirforbruket må dekkjast inn innan 2027 - seinast.", [page])[0] == "Meirforbruket må dekkjast inn innan 2027 – seinast."
    assert brief.find("Meirforbruket skal dekkjast inn innan 2027", [page]) is None


@pytest.mark.parametrize("url", ["https://lovdata.no/lov/2018-06-22-83", "https://www.regjeringen.no/no/id4/", "https://innsynpluss.onacos.no/x/moter", "https://prod01.elementscloud.no/x"])
def test_sites_that_refuse_programs_are_never_asked(url, monkeypatch):
    monkeypatch.setattr(brief.urllib.request, "urlopen", lambda *a, **k: pytest.fail("asked"))
    assert brief.fetch("1151", url).startswith("NOT READ")


def test_a_site_that_answers_a_program_with_no_is_left_alone(monkeypatch):
    asked = []

    def no(request, timeout):
        asked.append(request.full_url)
        raise brief.urllib.error.HTTPError(request.full_url, 403, "no", {}, None)

    monkeypatch.setattr(brief.urllib.request, "urlopen", no)
    assert "Do not go around it" in brief.fetch("1151", "https://www.x.kommune.no/budsjett") and asked == ["https://www.x.kommune.no/robots.txt"]


def test_a_summary_no_third_reader_has_seen_is_not_added(monkeypatch, capsys):
    monkeypatch.setattr(brief, "draft_of", lambda code: a_draft())
    monkeypatch.setattr(brief, "judge", lambda *a: ({}, [], []))
    monkeypatch.setattr(brief, "figures_for", lambda codes: None)
    before = brief.LINES.read_text("utf-8")
    assert brief.add(["1151"], {}) == 1 and "NOT ADDED" in capsys.readouterr().out and brief.LINES.read_text("utf-8") == before


def test_a_whole_number_is_the_builds_and_not_the_exports():
    assert repr(brief.as_built(7.0)) == "7" and brief.as_built(3.9) == 3.9 and brief.as_built(None) is None
