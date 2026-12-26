"""The address of exactly one figure at SSB (issue #582): what it selects, what it says, and that SSB answers with our figure."""

from __future__ import annotations

import json
import sys
import urllib.error
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from ogl_publish import ssbexact
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import exact_figures  # noqa: E402

LINE = {"id": "cost:hjemme", "group_id": "group:age:80+", "functions": ["257", "258"], "year": "2025", "residents_year": "2026"}
TODAY = {"region_code": "1508", "cost_id": "cost:hjemme", "net": 998473, "gross": 1100000, "residents": 2925, "users": 900}
AHEAD = {"region_code": "1508", "cost_id": "cost:hjemme", "alternative": "MMMM", "year": "2030", "residents": 3547, "net_change": 212325}


def asked(part: dict) -> tuple[str, dict[str, str]]:
    address = urlsplit(part["url"])
    return address.path.split("/")[-2], {k: v[0] for k, v in parse_qs(address.query).items()}


def test_the_oldest_are_one_row_and_not_one_for_each_age():
    part = ssbexact.residents("1508", "80+", "2026", 2925)
    table, query = asked(part)
    assert table == "07459" and query["valueCodes[Region]"] == "1508" and query["valueCodes[Tid]"] == "2026" and query["valueCodes[ContentsCode]"] == "Personer1"
    assert (query["codelist[Alder]"], query["outputValues[Alder]"], query["valueCodes[Alder]"]) == ("agg_Funksjonell5", "aggregated", "F6")
    assert part["label"] == "Innbyggere 80 år og eldre, 2026" and part["value"] == 2925


@pytest.mark.parametrize("alternative, contents, words", [("MMMM", "Personer", "hovedalternativet"), ("LLML", "Personer1", "lav vekst"), ("HHMH", "Personer2", "høy vekst")])
def test_each_of_ssbs_alternatives_has_its_own_address_and_words(alternative, contents, words):
    part = ssbexact.residents("1508", "6-15", "2040", 1, alternative)
    assert asked(part)[0] == "14746" and asked(part)[1]["valueCodes[ContentsCode]"] == contents and part["label"].endswith(", 2040, " + words)


def test_a_group_ssb_does_not_have_is_asked_age_by_age_and_the_label_says_so():
    part = ssbexact.residents("1508", "19-66", "2026", 1)
    ages = asked(part)[1]["valueCodes[Alder]"].split(",")
    assert ages[0] == "019" and ages[-1] == "066" and len(ages) == 48 and "alder for alder" in part["label"]
    assert asked(ssbexact.residents("1508", "67+", "2026", 1))[1]["valueCodes[Alder]"].endswith(",104,105+")


def test_everyone_and_both_sexes_are_ssbs_own_sum():
    query = asked(ssbexact.residents("1508", "all", "2026", 1))[1]
    assert not [k for k in query if "Alder" in k or "Kjonn" in k]


def test_a_sum_of_ours_gives_the_parts_it_is_made_of_and_not_the_sum():
    parts = ssbexact.parts_of("service_area_forecast_kommune", "net_change", AHEAD, LINE, TODAY)
    assert [(asked(p)[0], p["value"]) for p in parts] == [("12367", 998473), ("07459", 2925), ("14746", 3547)]
    assert parts[0]["label"] == "Netto utgift, 2025, 2 rader som legges sammen" and asked(parts[0])[1]["valueCodes[KOKfunksjon0000]"] == "257,258"


@pytest.mark.parametrize("table, column, row, tables", [
    ("service_area_forecast_kommune", "residents", AHEAD, ["14746"]), ("service_area_cost_kommune", "residents", TODAY, ["07459"]),
    ("service_area_cost_kommune", "gross", TODAY, ["12367"]), ("service_area_cost_kommune", "users", TODAY, []), ("service_area_cost_kommune", "net_kroner_per_user", TODAY, [])])
def test_a_figure_gets_only_what_there_is_an_address_for(table, column, row, tables):
    assert [asked(p)[0] for p in ssbexact.parts_of(table, column, row, LINE, TODAY)] == tables


# --- the page ---------------------------------------------------------------------------------------------------------

FACT = {"url": "https://www.ssb.no/statbank/table/07459", "publisher": "SSB", "title": "Tabell 07459", "statement": "2 925.", "exact": [ssbexact.residents("1508", "80+", "2026", 2925)]}


@needs_node
def test_the_number_opens_on_the_one_figure_and_a_sum_on_its_table():
    assert render("((f) => kiSource(f, 1))", {"__args": [FACT]})["attrs"]["href"] == FACT["exact"][0]["url"]
    for fact in ({**FACT, "exact": FACT["exact"] * 2}, {**FACT, "exact": []}, {k: v for k, v in FACT.items() if k != "exact"}):
        assert render("((f) => kiSource(f, 1))", {"__args": [fact]})["attrs"]["href"] == FACT["url"]


@needs_node
def test_the_list_of_sources_names_every_part():
    two = {**FACT, "exact": ssbexact.parts_of("service_area_forecast_kommune", "residents", AHEAD, LINE, TODAY) + FACT["exact"]}
    drawn = render("((f) => kiExact(f))", {"__args": [two]})
    assert text(drawn) == " Se akkurat disse tallene hos SSB: Innbyggere 80 år og eldre, 2030, hovedalternativet · Innbyggere 80 år og eldre, 2026." and len(find(drawn, "a")) == 2
    assert render('((f) => kiExact(f) || document.createElement("nothing"))', {"__args": [{**FACT, "exact": []}]})["tag"] == "nothing"


# --- the check against SSB --------------------------------------------------------------------------------------------

def test_the_check_adds_the_rows_and_takes_no_gap_for_a_nought():
    part = {"url": ssbexact.BASE + "x", "value": 5}
    assert exact_figures.differs(part, lambda _: b'"a","b"\r\n"1",2\r\n"2",3\r\n') is None
    for answer in (b'"a","b"\r\n"1",2\r\n', b'"a","b"\r\n"1",5\r\n"2",.\r\n', b'"a","b"\r\n'):
        assert exact_figures.differs(part, lambda _, a=answer: a)
    assert exact_figures.differs({**part, "url": "https://example.test/"}, lambda _: b"") == "the address is not SSB's"


def test_the_check_finds_the_parts_in_a_folder_and_stops_on_one_that_differs(tmp_path, monkeypatch):
    (tmp_path / "data" / "kommune").mkdir(parents=True)
    (tmp_path / "data" / "decision_sheets.json").write_text(json.dumps({"sheets": [{"region_code": "1508", "facts": [FACT]}]}), "utf-8")
    (tmp_path / "data" / "kommune" / "1508.json").write_text(json.dumps({"brief": {"facts": [FACT]}}), "utf-8")
    monkeypatch.setattr(exact_figures, "PAUSE", 0)
    monkeypatch.setattr(exact_figures, "fetch", lambda _: b'"a","b"\r\n"1",2925\r\n')
    assert exact_figures.main([str(tmp_path)]) == 0
    monkeypatch.setattr(exact_figures, "fetch", lambda _: b'"a","b"\r\n"1",2924\r\n')
    assert exact_figures.main([str(tmp_path)]) == 1


# Figures SSB has closed: a year of registered residents, and accounts for a year before the last.
CLOSED = [ssbexact.residents("1508", "80+", "2026", 2925), ssbexact.spending("1508", ["257", "258"], "net", "2024", 457404 + 463768), ssbexact.key_figure("EAK", "free_reserve", "2024", 11.3)]


@pytest.mark.parametrize("part", CLOSED, ids=lambda p: p["label"])
def test_ssb_answers_with_our_figure(part):
    try:
        assert exact_figures.differs(part, exact_figures.fetch) is None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        pytest.skip(f"SSB cannot be reached: {error}")


# --- figures a sentence tells in words, and users (issue #668) -----------------------------------------------------------------

LOOK, PAGE = {"contents": ["KOSaarsgebyravlo0000"], "regions": ["1508", "EAK"], "years": ["2024", "2025"]}, "https://www.ssb.no/statbank/table/11789"


def test_the_users_of_a_line_have_the_row_the_connector_reads():
    from ssb_pxweb.users import TABLES
    [part] = ssbexact.parts_of("service_area_cost_kommune", "users", {"region_code": "3336", "cost_id": "cost:barnehage", "users": 56}, {**LINE, "users_year": "2025"}, {})
    table, said = asked(part)
    spec = TABLES[table]
    assert part["value"] == 56 and part["label"] == "Barn i barnehage, 2025" and said["valueCodes[ContentsCode]"] in spec["contents"] and said["valueCodes[KOKkommuneregion0000]"] == "3336"
    assert {k: [said[f"valueCodes[{k}]"]] for k in spec["select"]} == spec["select"]
    assert ssbexact.parts_of("service_area_cost_kommune", "users", TODAY, {**LINE, "users_year": "2025"}, TODAY) == []   # a count we have no single row for keeps the whole table


def test_figures_told_in_words_open_on_one_page_and_show_no_figure_of_ours():
    part = ssbexact.looked_at(LOOK, PAGE)
    table, said = asked(part)
    assert (table, said["valueCodes[KOKkommuneregion0000]"], said["valueCodes[Tid]"]) == ("11789", "1508,EAK", "2024,2025")
    assert part["value"] is None and part["rows"] == 4 and part["label"] == "kommunen og landet, 2024 og 2025"


@pytest.mark.parametrize("look, url", [
    ({**LOOK, "value": [6087]}, PAGE), ({k: v for k, v in LOOK.items() if k != "years"}, PAGE), ({**LOOK, "years": []}, PAGE), ({**LOOK, "years": ["6087 kr"]}, PAGE),
    ({**LOOK, "regions": ["1508&x=1"]}, PAGE), ({**LOOK, "contents": ["Personer"]}, PAGE), ({**LOOK, "regions": ["1507", "EAK"]}, PAGE), ("KOS", PAGE), (LOOK, "https://example.org/11789")])
def test_a_choice_that_is_not_of_the_form_is_refused(look, url):
    assert ssbexact.is_look(LOOK, PAGE, "1508") and not ssbexact.is_look(look, url, "1508")


def test_the_drafts_choices_are_of_the_kommune_they_are_about():
    drafts = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()]
    found = [(d, f, f.get("url") or d["sources"][f["source"]]["url"]) for d in drafts if d["kind"] in ("kommune_brief", "decision_sheet") for f in d["facts"].values() if "ssb" in f]
    assert len(found) >= 14 and all(ssbexact.is_look(f["ssb"], url, d["region_code"]) and f["ssb"]["regions"] == [d["region_code"], "EAK"] for d, f, url in found)
    left = [f["statement"] for d in drafts if d["kind"] in ("kommune_brief", "decision_sheet") for f in d["facts"].values()
            if (f.get("url") or (d.get("sources") or {}).get(f.get("source"), {}).get("url") or "").startswith("https://www.ssb.no/statbank/") and "ssb" not in f and not f.get("passages")]
    assert left == []   # every fact from a table of SSB's opens on its figures


@needs_node
def test_a_sentence_ai_wrote_from_a_table_is_called_that_and_leads_to_the_figures():
    fact = {"id": "g", "from": "source", "statement": "Årsgebyr: lavere enn landet.", "publisher": "SSB", "title": "Tabell 11789", "url": PAGE, "read_on": "2026-12-24", "sections": [], "figure": None, "passages": [], "exact": [ssbexact.looked_at(LOOK, PAGE)]}
    proof, note = render("(f => kiProof(f))", {"__args": [fact]}), text(render("(f => el('p', {}, kiExact(f)))", {"__args": [fact]}))
    assert text(proof).startswith("Gjengitt av KI: Årsgebyr: lavere enn landet. Se akkurat disse tallene hos SSB") and "Vi mangler avsnittet" not in text(proof)
    assert [a["attrs"]["href"] for a in find(proof, "a")] == [fact["exact"][0]["url"], PAGE] and "Se akkurat disse tallene hos SSB: kommunen og landet, 2024 og 2025" in note


def test_the_check_of_a_sentence_told_in_words_asks_only_that_there_are_figures():
    part = ssbexact.looked_at(LOOK, PAGE)
    assert exact_figures.differs(part, lambda address: b'"region","2024","2025"\n"1508","5277","6087"\n') is None
    assert exact_figures.differs(part, lambda address: b'"region","2024","2025"\n"1508","5277",".."\n') == "SSB gives no figure there"


def test_a_topics_figure_is_asked_for_in_the_last_five_years_ssb_has():
    of = lambda *years: ssbexact.topic_figure("5026", "14019", "KOSantbu180000", {}, years)  # noqa: E731
    assert of("2025", "2022", "2024", "2023")["url"].endswith("=2022,2023,2024,2025") and of("2023", "2022")["rows"] == 2
    assert of(*(str(y) for y in range(2015, 2026)))["url"].endswith("=2021,2022,2023,2024,2025")
    assert of("2025")["label"] == "Tallet for 2025" and of("2024", "2025")["label"] == "Tallet de siste årene, til 2025"


def test_a_topics_figure_outside_kostra_and_a_share_of_two_figures_ask_with_the_tables_own_names():
    part = ssbexact.topic_figure("1103", "13472", "SysselEtterArbste", {"NACE2007": ["00-99"], "Sektor": ["A+B+D+E.0-1+9", "ALLE"]}, ["2025"])
    assert "valueCodes%5BRegion%5D=1103&" in part["url"] and "A%2BB%2BD%2BE.0-1%2B9,ALLE" in part["url"] and part["rows"] == 2
    assert ssbexact.topic_country("SysselEtterArbste") == "0" and ssbexact.topic_country("KOSandelA0000") == "EAK"
