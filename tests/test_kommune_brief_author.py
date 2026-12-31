"""The program an agent writes the kommuner's summaries with (scripts/kommune_briefs/brief.py, issue #635). Nothing here asks the network."""

import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "kommune_briefs"))
import asking  # noqa: E402
import brief  # noqa: E402
import national_facts  # noqa: E402

DRAFTS = sorted((ROOT / "scripts" / "kommune_briefs" / "drafts").glob("*.json"))


def a_draft(**changed):
    said = {"kind": "analyse", "text": "Reserven er nesten brukt opp.", "facts": ["x"]}
    draft = {"rests_on": "council", "state": "unread", "headline": dict(said), "summary": [dict(said)] * 2,
             "changes": [{"title": "Ny skole", "when": "2027", "status": "vedtatt", "until": None, "fact": {**said, "kind": "fakta"}, "here": dict(said)}] * 2,
             "patterns": [{**said, "title": "Lite å gå på"}] * 2,
             "decisions": [{"title": "Hva skal bygges?", "when": "2027", "why": dict(said),
                            "options": [{"field": f, "title": "Vent", "gives": "Kan gi tid.", "costs": "Bygget blir eldre.", "facts": ["x"]} for f in ("Teknologi", "Økonomi")]}] * 2,
             "unsure": ["Vi har ikke lest vedtaket."], "own_facts": {}, "own_sources": {}}
    return {**draft, **changed}


def said_of(text):
    faults, look = brief.author_faults(a_draft(summary=[{"kind": "fakta", "text": text, "facts": ["x"]}] * 2), robek={})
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


def test_a_draft_without_an_alternative_with_technology_has_a_fault():
    """The repository's test of the published lines asks for one, so the author hears of it before the draft is added."""
    draft = a_draft()
    assert not any("Teknologi" in f for f in brief.author_faults(draft, robek={})[0])
    for decision in draft["decisions"]:
        decision["options"] = [{**o, "field": "Bygg"} for o in decision["options"]]
    assert any("Teknologi" in f for f in brief.author_faults(draft, robek={})[0])


READ = {"read": "formannskapets innstilling til budsjett for 2027", "dated": "2026-11-24"}


@pytest.mark.parametrize(("rests", "unread", "fault"), [("council", None, False), ("council", READ, True), ("proposal", None, True), ("proposal", READ, False),
                                                        ("proposal", {"read": None, "dated": None}, True), ("none", {"read": None, "dated": None}, False), (None, None, True)])
def test_a_text_that_does_not_rest_on_the_councils_decision_says_what_was_read(rests, unread, fault):
    faults, _ = brief.author_faults(a_draft(rests_on=rests, council_unread=unread), robek={})
    assert any("council_unread" in f or "rests_on" in f for f in faults) is fault


@pytest.mark.parametrize("unread", [READ, None])
def test_what_was_read_in_place_of_the_councils_decision_goes_into_the_line(monkeypatch, unread):
    monkeypatch.setattr(brief, "national", lambda *a: ({}, {}, {}))
    monkeypatch.setattr(brief, "pages", lambda code: {})
    line, faults = brief.line_of(a_draft(council_unread=unread), "1151", brief.Figures([], [], [], [], []), {"generated_by": {"model": "m", "version": "1"}})
    assert line.get("council_unread") == unread and not any("not known" in f for f in faults)


def test_every_draft_that_has_been_judged_says_what_it_rests_on():
    for path in DRAFTS:
        draft = json.loads(path.read_text("utf-8"))
        if draft["state"] != "unread":
            assert (draft["rests_on"] == "council") is (draft.get("council_unread") is None), path.stem


def test_a_kommune_in_robek_is_told_so():
    assert any("ROBEK" in f for f in brief.author_faults(a_draft(), robek={"listed": True, "as_of": "2026-10-09"})[0])
    named = a_draft(summary=[{"kind": "fakta", "text": "Dere står i ROBEK.", "facts": ["x"]}] * 2)
    assert any("9 October" not in x and "2027-03-01" in x for x in brief.author_faults(named, robek={"listed": False, "as_of": "2027-03-01"})[1])


def test_a_quote_is_found_as_the_source_writes_it_and_a_changed_word_is_not():
    page = "ADRESSE: https://x.no/a\n\nMeirforbruket må dekkjast\n inn | innan 2027 – seinast.\n"
    assert brief.find("Meirforbruket må dekkjast inn innan 2027 - seinast.", [page])[0] == "Meirforbruket må dekkjast inn innan 2027 – seinast."
    assert brief.find("Meirforbruket skal dekkjast inn innan 2027", [page]) is None


class Answer(io.BytesIO):
    """What a site sends."""


def site(monkeypatch, robots, asked):
    """A site whose robots.txt is these bytes, or an error with this code."""
    def answer(address, timeout, is_page):
        asked.append(address)
        if address.endswith("/robots.txt"):
            if isinstance(robots, int):
                raise urllib.error.HTTPError(address, robots, "no", {}, None)
            return Answer(robots)
        return Answer(b"<p>Budsjettet</p>")
    asking._rules.cache_clear()
    monkeypatch.setattr(asking, "_open", answer)


@pytest.mark.parametrize("url", ["https://lovdata.no/lov/2018-06-22-83", "https://www.regjeringen.no/no/id4/", "https://innsynpluss.onacos.no/x/moter", "https://prod01.elementscloud.no/x"])
def test_sites_that_refuse_programs_are_never_asked(url, monkeypatch):
    asked = []
    site(monkeypatch, b"", asked)
    assert brief.fetch("1151", url).startswith("NOT READ") and asked == []


@pytest.mark.parametrize("robots", [403, 503, b"User-agent: *\nDisallow: /", b"\xef\xbb\xbfUser-agent: *\nDisallow: /", b"User-agent: ClaudeBot\nDisallow: /budsjett"])
def test_a_site_that_closes_an_address_is_not_asked_for_it(robots, monkeypatch):
    asked = []
    site(monkeypatch, robots, asked)
    assert "Do not go around it" in brief.fetch("1151", "https://www.x.kommune.no/budsjett") and asked == ["https://www.x.kommune.no/robots.txt"]


@pytest.mark.parametrize("robots", [404, b"", b"User-agent: *\nDisallow: /innsyn"])
def test_an_open_address_is_read(robots, monkeypatch):
    site(monkeypatch, robots, [])
    assert asking.get("https://www.x.kommune.no/budsjett") == b"<p>Budsjettet</p>"


@pytest.mark.parametrize("to", ["https://www.regjeringen.no/no/id4/", "https://innsynpluss.onacos.no/x", "https://closed.no/a"])
def test_a_redirect_to_a_closed_site_is_not_followed(to, monkeypatch):
    site(monkeypatch, b"User-agent: *\nDisallow: /", [])
    with pytest.raises(asking.Refused):
        asking._Redirects(True).redirect_request(asking.urllib.request.Request("https://www.x.kommune.no/a"), None, 302, "", {}, to)


def test_the_facts_per_kommune_say_what_the_sources_numbers_say():
    assert national_facts.report("  1822  Leirfjord     6    -20,5 %    12,0 %   -3 %") == {"1822": (6, -20.5, 12.0)}
    assert "er ventet å vokse" in national_facts.tf("X", 6, -20.5, 12.0) and "mye mer enn" in national_facts.tf("X", 6, -20.5, -5.0)
    assert national_facts.sone("X", {"5"}) == "X er i sonen uten arbeidsgiveravgift i 2027." and national_facts.sone("X", {"1"}) is None
    assert national_facts.sone("X", {"1", "2"}).startswith("Deler av X")
    assert national_facts.dsb("X", "2024", "Nei", "Ja") == ("X svarer selv: helhetlig risiko- og sårbarhetsanalyse er fra 2024, siste øvelse var ikke holdt. "
                                                             "Har kommunen øvd på å nå innbyggerne på andre måter når strøm, telefon og nett er borte lenge? Ja.")


def test_a_fact_without_a_proof_is_a_fault_before_the_draft_is_added(monkeypatch):
    """The build stops on such a fact (issue #669), so the author hears of it first. The climate facts are given without one today."""
    monkeypatch.setattr(brief, "draft_of", lambda code: a_draft())
    monkeypatch.setattr(brief, "line_of", lambda *a: ({"facts": {"climate-temperature": {"source": "s", "statement": "Det blir varmere."}}}, []))
    monkeypatch.setattr(brief, "live", lambda code: {})
    monkeypatch.setattr(brief, "check", lambda *a: (None, []))
    assert "fact_without_proof: climate-temperature" in brief.judge("1151", None, {})[1]


def test_a_summary_no_third_reader_has_seen_is_not_added(monkeypatch, capsys):
    monkeypatch.setattr(brief, "draft_of", lambda code: a_draft())
    monkeypatch.setattr(brief, "judge", lambda *a: ({}, [], []))
    monkeypatch.setattr(brief, "figures_for", lambda codes: None)
    before = brief.LINES.read_text("utf-8")
    assert brief.add(["1151"], {}) == 1 and "NOT ADDED" in capsys.readouterr().out and brief.LINES.read_text("utf-8") == before


def test_a_whole_number_is_the_builds_and_not_the_exports():
    assert repr(brief.as_built(7.0)) == "7" and brief.as_built(3.9) == 3.9 and brief.as_built(None) is None


def test_a_pdf_is_kept_as_it_lies_and_column_by_column_so_that_a_quote_from_a_page_in_columns_is_found(monkeypatch, tmp_path):   # issue #779
    monkeypatch.setattr(brief, "WORK", tmp_path)
    monkeypatch.setattr(brief.asking, "refusal", lambda url: None)
    monkeypatch.setattr(brief.asking, "get", lambda url: b"%PDF-1.7")
    lies, columns = b"Kommunen skal    Andre ord\nspare penger.    her.", "Kommunen skal\nspare penger.\nAndre ord\nher.".encode()
    monkeypatch.setattr(brief.subprocess, "run", lambda how, **_: type("Ran", (), {"stdout": lies if "-layout" in how else columns})())
    brief.fetch("4032", "https://example.no/plan.pdf")
    texts = brief.pages("4032")[brief.address("https://example.no/plan.pdf")]
    assert len(texts) == 2 and brief.find("Kommunen skal spare penger.", texts) and brief.find("Kommunen skal Andre ord", texts)


def test_a_partys_own_budget_on_framsikt_is_read_in_a_browser(monkeypatch, tmp_path):
    """It has no chapters: the leader of a council's majority often puts its proposal there, and the page is drawn by a script."""
    monkeypatch.setattr(brief, "WORK", tmp_path)
    monkeypatch.setattr(brief.asking, "refusal", lambda url: None)
    monkeypatch.setattr(brief.asking, "get", lambda url: b"<html></html>")
    monkeypatch.setattr(brief.framsikt, "dump", lambda base, out: 0)
    monkeypatch.setattr(brief.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(brief.subprocess, "run", lambda how, **_: type("Ran", (), {"stdout": "Vi setter av mer til skolene."})())
    party, other = "https://pub.framsikt.net/2027/x/ps-2027-forslag#/polsim/politicalsimulation/1", "https://pub.framsikt.net/2027/x/bm-2027-feil"
    assert "--js" in brief.fetch("1106", party) and brief.pages("1106") == {}
    assert not brief.fetch("1106", party, drawn=True).startswith("NOT READ")
    assert brief.find("Vi setter av mer til skolene.", [t for texts in brief.pages("1106").values() for t in texts])
    assert brief.fetch("1106", other, drawn=True).startswith("NOT READ")


def test_what_the_kommune_answered_is_told_as_its_answer_and_a_question_without_one_is_left_out(monkeypatch):   # issue #733
    def asked(name: str, **figure: str | None) -> dict:
        return {"id": name, "asked": "Har kommunen øvd?", "basis": "self_reported", "publisher": "Direktoratet for samfunnssikkerhet og beredskap (DSB)", "figures": [{"period": "2026", "text": None, "mark": None, **figure}], "ties": []}
    monkeypatch.setattr(brief, "live", lambda code: {"outlook": [asked("dsb-ku-a", text="Nei"), asked("dsb-ku-b", mark="Ikke besvart"), {**asked("else", text="Ja"), "basis": "measured"}]})
    monkeypatch.setattr(brief, "_kostra", lambda table: {})
    facts = brief.national("4032", brief.listed())[0]
    assert facts["dsb-ku-a"]["statement"] == "Fyresdal svarte selv i 2026 på spørsmålet «Har kommunen øvd?»: Nei." and not {"dsb-ku-b", "else"} & set(facts)


def test_the_climate_is_told_in_words_and_only_which_way_the_figure_points(monkeypatch):   # issue #636
    def shown(name: str, *figures: dict) -> dict:
        return {"id": f"climate-{name}", "asked": "", "basis": "modelled", "publisher": "Norsk klimaservicesenter", "page": "https://klimaservicesenter.no/", "unit": "centimeter", "note": None, "ties": [],
                "figures": [{"period": "2100", "value": None, "text": None, "mark": None, "url": None, **f} for f in figures]}
    monkeypatch.setattr(brief, "live", lambda code: {"outlook": [
        shown("sea-level", {"value": -3}), shown("snow-season", {"text": "Kort eller ingen skisesong"}), shown("landslide", {"text": "Flere jord- og flomskred som følge av mer regn"}),
        shown("heavy-rain-days", {"period": "2071-2100", "text": "9–14 dager per år"}, {"period": "1991-2020", "value": 6}), shown("something-new", {"value": 1})]})
    told = {r["id"]: r for r in brief.climate("4032")}
    assert set(told) == {"climate-sea-level", "climate-landslide", "climate-heavy-rain-days"}
    assert "ikke stiger" in told["climate-sea-level"]["statement"] and told["climate-sea-level"]["behind"] == "2100: -3 centimeter"
    assert "flere døgn" in told["climate-heavy-rain-days"]["statement"] and told["climate-heavy-rain-days"]["behind"].startswith("1991-2020: 6")
    assert not any(ch.isdigit() for r in told.values() for ch in r["statement"].replace("2100", ""))


def test_no_summary_calls_a_lower_figure_a_saving():
    """AGENTS.md rule 5, as settled on #1438: the model says «kutt» or «lavere ramme». The source's own word may stand in «»."""
    briefs = [d for line in brief.LINES.read_text("utf-8").splitlines() if line.strip() and (d := json.loads(line))["kind"] == "kommune_brief"]
    said = {d["region_code"]: [w for text in [*(t for _, _, t, _ in brief.sentences(d)), *(f["statement"] for f in d["facts"].values())] for w in brief.called_saving(text)] for d in briefs}
    assert {code: words for code, words in said.items() if words} == {}


SUMMARIES = ("ministry_brief", "ministry_issues", "ministry_work", "role_brief", "country_brief", "perspective_brief")
QUOTED = ("passages", "sources", "findings", "url", "quote", "key", "english")   # the source's own words, addresses, keys in the data and EU titles in English


def model_text(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, inner in value.items():
            if key not in QUOTED:
                yield from model_text(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from model_text(inner)


def test_no_ministry_role_or_country_summary_calls_a_lower_figure_a_saving():
    """Rule 5 as for the kommuner, for the other summaries (issue #1486), and for the project's own words beside an issue's figures."""
    drafts = [json.loads(line) for line in brief.LINES.read_text("utf-8").splitlines() if line.strip()]
    assert {d["kind"] for d in drafts} >= set(SUMMARIES)
    assert {d["id"]: words for d in drafts if d["kind"] in SUMMARIES and (words := [w for text in model_text(d) for w in brief.called_saving(text)])} == {}
    facts = [json.loads(line) for line in (ROOT / "core" / "publish" / "sources" / "issue_facts.jsonl").read_text("utf-8").splitlines() if line.strip()]
    assert [f["id"] for f in facts if brief.called_saving(f["what"]) or brief.called_saving(f.get("note") or "")] == []


# The rows of model_drafts.jsonl that still use one of the words (issue #1491). The file was being changed by #1483, so they are reworded after it. Take a row out when it is.
LEFT_FOR_LATER = """build-basis-plass-i-sykehjem-choices build-basis-plass-i-sykehjem-insights build-basis-plass-i-sykehjem-terms build-basis-skjenkebevilling-insights lab-case-ferdige-boenheter
    lab-case-ferdige-boenheter-pbl27-1 omsorg-2040-4032 service-idea-barnehagebetaling service-idea-fakturakontroll service-idea-felles-laerer-pa-skjerm service-idea-felles-responssenter
    service-idea-klart-sprak service-idea-medisindispenser service-idea-svar-til-innbyggere service-prototype-sosialhjelp simulator-apen-kildekode simulator-dagens-kurs
    simulator-gulvet-prosjekt-pod-old simulator-gulvet-prosjekt-village simulator-hendelse-priser simulator-kart-hendelse-droner simulator-kart-hendelse-kontorfolk simulator-kart-hendelse-torke
    simulator-kart-tiltak-aitax simulator-kart-tiltak-carehours simulator-kart-tiltak-healthai simulator-kart-tiltak-office simulator-kart-tiltak-sameprice simulator-kart-tiltak-save10
    simulator-kart-tiltak-school simulator-kart-tiltak-wind simulator-kart-utfordring-ror simulator-kart-utfordring-strom simulator-ki-i-omsorg simulator-kontorarbeid simulator-norsk-ki
    simulator-plan-05-omsorg-ki simulator-plan-09-budsjett-olje simulator-plan-10-budsjett-kontor simulator-plan-13-klima-olje topic-ask-helsestasjon-low topic-way-omsorg-anew-what
    topic-way-skole-anew-against topic-way-skole-offer-against""".split()


def test_no_other_model_text_calls_a_lower_figure_a_saving():
    """Rule 5 for the simulator, state demands, service ideas, build basis, proposals, decision sheets and the other model text (issue #1491). No new row may use the words."""
    drafts = [json.loads(line) for line in brief.LINES.read_text("utf-8").splitlines() if line.strip()]
    said = {d["id"] for d in drafts if d["kind"] != "kommune_brief" and any(brief.called_saving(text) for text in model_text(d))}
    assert said - set(LEFT_FOR_LATER) == set()
    more = [json.loads(line) for line in brief.LINES.with_name("service_types.jsonl").read_text("utf-8").splitlines() if line.strip()]
    saved = {d["id"] for d in more if any(brief.called_saving(text) for text in model_text(d))}
    assert saved == {"state-more-sammenligning-av-banktjenester"}   # «sparing» there is money put aside in a bank, not a lower figure
    figures = json.loads((ROOT / "core" / "publish" / "sources" / "simulator_figures.json").read_text("utf-8"))
    assert [text for text in model_text(figures) if brief.called_saving(text)] == []


def test_what_the_state_wrote_about_money_is_shown_as_its_quote_with_the_link():
    """Its «innsparing» is the bill's own word, so it stands in «» beside the address."""
    assert '"«" + r.mq + "» ", r.ms[1] ? out(r.ms[1], r.ms[0])' in (ROOT / "site" / "tvilling" / "src" / "krav.js").read_text("utf-8")


@pytest.mark.parametrize(("text", "words"), [("Innsparingen kommer i 2028.", 1), ("Planen skal spare to millioner.", 1), ("Et sparetiltak er tatt ut.", 1), ("Det viktigste nå er om den neste sparepakken gir virkning i 2027.", 1), ("Den andre sparepakken skal virke", 1), ("Spar i administrasjonen", 1), ("Spar strøm i bygg vi allerede har", 0), ("En sparebank og en aksjesparekonto", 0),
                                             ("Planen dekker ikke hele sparebehovet.", 1), ("Lavangen har et stort sparefond og oppsparte midler.", 0), ("Kommunen kaller det «innsparing».", 0),
                                             ("Sparepengene er snart brukt opp.", 0), ("Budsjettet kutter fire millioner i 2027.", 0)])
def test_the_words_for_a_saving_are_found_outside_a_quote(text, words):
    assert len(brief.called_saving(text)) == words
