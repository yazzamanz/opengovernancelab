"""Stortinget connector and the tracker built on it. No network: the source is a fake."""

from __future__ import annotations

import json

import pytest

from ogl_ontology.storting import LawNames, budget_check, budget_year, chapters_in_text, tracker
from stortinget import api, records
from stortinget.__main__ import main, run

SESSION = "2025-2026"
BUDGET_MARKUP = """<div class='strtngt_vedtaks'><div class='strtngt_romertallseksjon'>
<p class='strtngt_a'>På statsbudsjettet for 2026 bevilges under:</p>
<div class='strtngt_tbl'><table><thead><tr><td><p><span>Kap.</span></p></td><td><p>Post</p></td><td>Formål</td><td></td>
<td>Kroner</td><td>Kroner</td></tr></thead><tbody>
<tr><td colspan='6'>Utgifter</td></tr>
<tr><td>954</td><td></td><td>Petoro\nAS</td><td></td><td></td><td></td></tr>
<tr><td></td><td>70</td><td>Tilskudd til administrasjon</td><td></td><td>471 303 000</td><td>471 303 000</td></tr>
<tr><td>1800</td><td></td><td>Energidepartementet</td><td></td><td></td><td></td></tr>
<tr><td></td><td>1</td><td>Driftsutgifter</td><td></td><td>250&nbsp;000</td><td></td></tr>
<tr><td></td><td>21</td><td>Spesielle driftsutgifter, kan overføres</td><td></td><td></td><td></td></tr>
<tr><td>4800</td><td></td><td>Energidepartementet</td><td></td><td></td><td></td></tr>
<tr><td></td><td>10</td><td>Refusjoner</td><td></td><td>700 000</td><td>700 000</td></tr>
</tbody></table></div></div>
<div class='strtngt_romertallseksjon'><p>Stortinget samtykker i at det kan gis tilsagn utover bevilgning under kap. 1800
post 21:</p><table><thead><tr><td>Kap.</td><td>Post</td><td>Betegnelse</td><td>Kroner</td></tr></thead>
<tbody><tr><td>1800</td><td>21</td><td>Ramme</td><td>5 000 000</td></tr></tbody></table></div></div>"""


def _decision(number, kind, text, case=1, title="Sak"):
    return {"id": number, "sak_id": case, "stortingsvedtak_nummer": number - 40000000, "stortingsvedtak_tittel": title,
            "stortingsvedtak_dato_tid": "/Date(1760392800000+0200)/", "stortingsvedtak_tekst": text,
            "stortingsvedtak_lenke_url": f"//www.stortinget.no/vedtak?did={number}",
            "stortingsvedtak_type": {"id": kind, "navn": kind.title()}}


def _case(number, kind, title, status=1):
    return {"id": number, "type": kind, "status": status, "dokumentgruppe": 1, "tittel": title, "korttittel": title,
            "henvisning": "Prop. 1 L (2025-2026)", "behandlet_sesjon_id": SESSION, "komite": {"id": "JUST", "navn": "Justis"},
            "emne_liste": [{"navn": "Rettsvesen"}], "forslagstiller_liste": [{"id": "ABC", "parti": {"id": "Sp"}}],
            "sist_oppdatert_dato": "/Date(1797594300000+0100)/"}


CASES = [_case(1, 2, "Trontaledebatt"), _case(2, 3, "Endringer i  straffeloven (spionasje)"),
         _case(3, 3, "Lov om særavgifter (særavgiftsloven)", status=2), _case(4, 1, "Statsbudsjettet 2026")]
DECISIONS = [
    _decision(40000001, "ANMOD", "<div><p>Stortinget ber regjeringen foreslå endringer\ni straffeloven § 306 og i "
                                 "plan-\nog bygningslova, og vurdere særavgiftslovens virkeområde.</p></div>"),
    _decision(40000002, "ANMOD", "<p>Stortinget ber regjeringen se på kap. 571 post 60 og kap. 2440/5440.</p>"),
    _decision(40000003, "BUDSJETT", BUDGET_MARKUP, case=4, title="Statsbudsjettet 2026 (energi)"),
    _decision(40000004, "ANNET", "<p>Dokument 1 vedlegges protokollen.</p>"),
]
LAWS = [
    {"id": "law:2005-05-20-28", "type": "law", "title": "Lov om straff (straffeloven)", "short_title": "Straffeloven – strl."},
    {"id": "law:2008-06-27-71", "type": "law", "title": "Lov om planlegging og byggesaksbehandling (plan- og bygningsloven)",
     "short_title": "Plan- og bygningsloven – pbl"},
    {"id": "law:1933-05-19-11", "type": "law", "title": "Lov om særavgifter", "short_title": "Særavgiftsloven"},
    {"id": "law:2026-06-19-41", "type": "law", "title": "Lov om særavgifter (særavgiftsloven)", "short_title": "Særavgiftsloven"},
    {"id": "law:2022-03-25-15", "type": "law", "title": "Lov om endringer i straffeloven",
     "short_title": "Endringslov til straffeloven"},
    {"id": "forskrift:2020-01-01-1", "type": "forskrift", "title": "Forskrift om lov", "short_title": "Prøveloven"},
]


def fake_get(address: str) -> bytes:
    key, rows = ("saker_liste", CASES) if "/saker?" in address else ("stortingsvedtak_liste", DECISIONS)
    assert f"sesjonid={SESSION}" in address and address.endswith("format=json")
    return b"\xef\xbb\xbf" + json.dumps({"versjon": "1.6", key: rows}).encode()


def built():
    return (records.build_cases(CASES, SESSION), records.build_decisions(DECISIONS, SESSION))


def test_dates_keep_the_offset_the_source_gives():
    assert api.parse_date("/Date(1760392800000+0200)/") == "2025-10-14T00:00:00+02:00"
    assert api.parse_date(None) is None
    with pytest.raises(ValueError):
        api.parse_date("2025-10-14")


def test_a_session_is_two_years_in_a_row():
    assert api.check_session("2026-2027") == "2026-2027"
    for bad in ("2026", "2026-2028", "26-27"):
        with pytest.raises(ValueError):
            api.check_session(bad)


def test_ids_come_from_stortingets_numbers_and_codes_get_their_names():
    cases, decisions = built()
    assert [c["id"] for c in cases] == ["storting:case:1", "storting:case:2", "storting:case:3", "storting:case:4"]
    assert cases[1]["case_type"] == "lovsak" and cases[2]["status"] == "til_behandling"
    assert cases[1]["title"] == "Endringer i straffeloven (spionasje)"
    first = decisions[0]
    assert first["id"] == "storting:decision:40000001" and first["case_id"] == "storting:case:1"
    assert first["kind"] == "request_to_government" and first["kind_code"] == "ANMOD"
    assert first["follow_up"] is None
    assert first["provenance"]["source_page"] == "https://www.stortinget.no/vedtak?did=40000001"
    assert "<" not in first["text"] and "plan- og bygningslova" in first["text"]


def test_an_unknown_code_is_kept_as_a_number_and_fails_the_run(tmp_path):
    odd = records.build_cases([_case(9, 7, "Ukjent")], SESSION)[0]
    assert odd["case_type"] is None and odd["case_type_code"] == 7

    def get(address):
        key, rows = ("saker_liste", [_case(9, 7, "Ukjent")]) if "/saker?" in address else ("stortingsvedtak_liste", [])
        return json.dumps({key: rows}).encode()

    manifest = run(tmp_path, SESSION, get=get, retrieved_at="2026-12-19T00:00:00Z")
    assert manifest["ok"] is False and manifest["failures"] == ["unknown_case_code"]
    assert manifest["unknown_case_codes"] == {"case_type:7": 1} and manifest["unknown_decision_kinds"] == {}


def test_values_of_older_sessions_have_names():
    """Issue #102: case status 6 and decision kind RO are in the sessions from 2013-2014 to 2024-2025."""
    from stortinget.api import CASE_STATUSES
    from stortinget.records import DECISION_KINDS

    assert CASE_STATUSES[6] == "bortfalt" and DECISION_KINDS["RO"] == "henstilling"
    assert DECISION_KINDS["ANMOD"] == "request_to_government"      # a henstilling is not counted as a request to the government


def test_only_tables_after_bevilges_under_are_read_and_the_first_kroner_column_is_the_amount():
    rows, other, without_amount = records.appropriations(BUDGET_MARKUP)
    assert other == 1 and without_amount == 1
    assert [(r["kapittel"], r["post"], r["amount"]) for r in rows] == [
        ("0954", "70", 471303000), ("1800", "01", 250000), ("4800", "10", 700000)]
    assert rows[0]["kapittel_name"] == "Petoro AS"
    assert records.appropriations("<p>ingen tabell</p>") == ([], 0, 0)


@pytest.mark.parametrize("last, found", [("-20 000 000", [("2470", "24", -20000000), ("2470", "45", 165037000)]), ("-19 000 000", [("2470", "45", 165037000)])])
def test_the_result_of_a_state_enterprise_is_read_under_its_row_when_the_parts_add_up(last, found):
    row = lambda *cells: "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    markup = "<p>På statsbudsjettet for 2027 bevilges under:</p><table>" + row("Kap.", "Post", "Formål", "", "Kroner", "Kroner") + row("2470", "", "Statens pensjonskasse", "", "", "") + row("", "24", "Driftsresultat:", "", "", "") \
        + row("", "", "1 Driftsinntekter", "-900 000 000", "", "") + row("", "", "2 Driftsutgifter", "880 000 000", last, "") + row("", "45", "Utstyr", "", "165 037 000", "") + "</table>"
    rows, _, without_amount = records.appropriations(markup)
    assert [(r["kapittel"], r["post"], r["amount"]) for r in rows] == found and without_amount == 2 - len(found)


def test_the_run_writes_both_files_and_a_manifest(tmp_path):
    manifest = run(tmp_path, SESSION, get=fake_get, retrieved_at="2026-12-19T00:00:00Z")
    assert manifest["ok"] is True and manifest["cases"] == 4 and manifest["decisions"] == 4
    assert manifest["decisions_by_kind"] == {"budget": 1, "general": 1, "request_to_government": 2}
    assert manifest["appropriation_rows"] == 3 and manifest["tables_not_read"] == 1
    assert manifest["post_rows_without_amount"] == 1
    assert manifest["licence"]["claimed"] == "NLOD"
    lines = (tmp_path / f"stortinget_decisions_{SESSION}.jsonl").read_text().splitlines()
    assert len(lines) == 4 and json.loads(lines[0])["provenance"]["retrieved_at"] == "2026-12-19T00:00:00Z"
    assert json.loads((tmp_path / f"stortinget_{SESSION}.manifest.json").read_text()) == manifest


def test_an_unreadable_answer_writes_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(api, "http_get", lambda address: b"<html>not json</html>")
    monkeypatch.setattr("stortinget.__main__.api.http_get", lambda address: b"<html>not json</html>")
    with pytest.raises(api.SourceError):
        run(tmp_path / "a", SESSION, get=lambda address: b"<html>not json</html>")
    assert not (tmp_path / "a").exists()
    with pytest.raises(SystemExit):
        main(["session", "2026", "--out", str(tmp_path / "b")])


def test_law_names_are_found_in_both_written_forms_and_amendment_acts_give_no_name():
    names = LawNames(LAWS)
    found = {m["name_in_text"].lower().replace("\n", " "): m for m in names.find(built()[1][0]["text"])}
    assert found["straffeloven"]["law"] == "law:2005-05-20-28" and found["straffeloven"]["match"] == "unique"
    assert found["plan- og bygningslova"]["law"] == "law:2008-06-27-71"
    assert "endringslov til straffeloven" not in names.by_name and "prøveloven" not in names.by_name
    assert names.find("Dette er en lovendring i straffelovene og ustraffeloven.") == []


def test_a_name_two_laws_share_is_reported_and_not_resolved():
    mention = LawNames(LAWS).find("virkeområdet til særavgiftslovens regler")[0]
    assert mention["match"] == "ambiguous" and mention["law"] is None
    assert [c["law"] for c in mention["candidates"]] == ["law:1933-05-19-11", "law:2026-06-19-41"]


def test_a_section_after_the_name_is_looked_up_and_one_that_is_missing_stays_unlinked():
    def sections(law, number):
        return ["section:x-306"] if (law, number) == ("law:2005-05-20-28", "306") else []

    names = LawNames(LAWS)
    assert names.find("i straffeloven § 306 som", sections)[0]["sections"] == [
        {"number": "306", "section": "section:x-306", "in_graph": True}]
    assert names.find("etter straffeloven §§ 200 a og 201", sections)[0]["sections"] == [
        {"number": "200 a", "section": None, "in_graph": False}]


def test_chapters_in_running_text():
    assert chapters_in_text("se på kap. 571 post 60 og kap. 2440/5440, og kapittel 5") == [
        {"kapittel": "0571", "post": "60"}, {"kapittel": "2440", "post": None}, {"kapittel": "5440", "post": None},
        {"kapittel": "0005", "post": None}]


def _line(chapter, post, adopted, side="expenditure", year="2026"):
    return {"id": f"budget:state:{year}:{chapter}:{post}", "year": year, "kapittel": chapter, "post": post,
            "adopted": adopted, "side": side}


def test_the_budget_check_compares_income_without_its_sign_and_names_what_differs():
    decisions = built()[1]
    assert budget_year(decisions[2]) == "2026"
    lines = [_line("0954", "70", 471303000), _line("1800", "01", 260000), _line("4800", "10", -700000, "income"),
             _line("0001", "01", 5), _line("0954", "70", 1, year="2025")]
    check = budget_check(decisions, lines, "2026")
    lines.append({**_line("0002", "01", 0), "adopted_rows": 0})
    check = budget_check(decisions, lines, "2026")
    assert check["posts_in_decisions"] == 3 and check["equal"] == 2 and check["dfo_posts_not_in_decisions"] == 1
    assert check["dfo_posts_added_during_the_year"] == 1 and check["post_rows_without_amount_in_decisions"] == 1
    assert check["differs"] == [{"kapittel": "1800", "post": "01", "budget_line": "budget:state:2026:1800:01",
                                 "stortinget": 250000, "dfo_adopted": 260000, "decisions": ["storting:decision:40000003"]}]
    other = budget_check(decisions, lines, "2025")
    assert other["posts_in_decisions"] == 0 and other["rows_for_other_years"] == {"2026": 3}
    missing = budget_check(decisions, [_line("0954", "70", 471303000)], "2026")
    assert [m["kapittel"] for m in missing["not_in_dfo"]] == ["1800", "4800"]


def test_the_tracker_groups_by_law_and_never_claims_a_follow_up():
    cases, decisions = built()
    view = tracker(cases, decisions, LawNames(LAWS), budget_lines=[_line("0954", "70", 471303000)], year="2026")
    assert [r["id"] for r in view["requests"]] == ["storting:decision:40000001", "storting:decision:40000002"]
    assert all(r["follow_up"] is None for r in view["requests"])
    assert view["requests"][1]["chapters_in_text"][0] == {"kapittel": "0571", "post": "60"}
    by_law = {s["law"]: s for s in view["by_law"]}
    assert by_law["law:2005-05-20-28"]["requests"] == ["storting:decision:40000001"]
    assert by_law["law:2005-05-20-28"]["law_cases"] == ["storting:case:2"]
    assert "law:1933-05-19-11" not in by_law and "law:2026-06-19-41" not in by_law
    summary = view["summary"]
    assert summary["requests"] == 2 and summary["requests_naming_a_law"] == 1
    assert summary["requests_with_an_ambiguous_name"] == 1 and summary["requests_with_follow_up_status"] == 0
    assert summary["law_cases"] == 2 and summary["law_cases_naming_a_law"] == 2
    assert summary["budget_check"]["equal"] == 1 and summary["budget_check"]["not_in_dfo"] == 2
    assert tracker(cases, decisions, LawNames(LAWS))["budget_check"] is None


def test_a_law_named_twice_in_one_title_is_counted_once():
    cases = records.build_cases([_case(5, 3, "Lov om straff (straffeloven)")], SESSION)
    view = tracker(cases, [], LawNames(LAWS))
    assert len(view["law_cases"][0]["law_mentions"]) == 2
    assert view["by_law"][0]["law_cases"] == ["storting:case:5"]


def test_a_case_listed_under_two_sessions_is_one_case():
    first = records.build_cases([_case(2, 3, "Endringer i straffeloven", status=2)], "2025-2026")
    second = records.build_cases([_case(2, 3, "Endringer i straffeloven", status=1), _case(6, 2, "Annet")], "2026-2027")
    view = tracker(first + second, [], LawNames(LAWS))
    assert view["case_rows"] == 3 and view["cases"] == 2 and view["cases_in_more_than_one_session"] == 1
    assert [(c["id"], c["status"], c["sessions"]) for c in view["law_cases"]] == [
        ("storting:case:2", "behandlet", ["2025-2026", "2026-2027"])]
    assert view["summary"]["law_cases"] == 1 and view["summary"]["law_cases_by_status"] == {"behandlet": 1}
    assert view["by_law"][0]["law_cases"] == ["storting:case:2"]


def test_names_lovdata_puts_in_brackets_after_a_title_are_read():
    names = LawNames([
        {"id": "law:a", "type": "law", "title": "Lov om pensjonstrygd for fiskere [fiskerpensjonsloven]",
         "short_title": "Fiskerpensjonsloven"},
        {"id": "law:b", "type": "law", "short_title": "Nav-loven",
         "title": "Lov om arbeids- og velferdsforvaltningen (arbeids- og velferdsforvaltningsloven) [Nav-loven]"}])
    assert names.find("Endringer i lov om pensjonstrygd for fiskere (lukking)")[0]["law"] == "law:a"
    assert names.find("Endringer i arbeids- og velferdsforvaltningsloven (ansvar)")[0]["law"] == "law:b"
    assert names.find("etter lov om arbeids- og velferdsforvaltningen og NAV-loven")[0]["law"] == "law:b"


def test_a_decision_kind_stortinget_has_not_used_fails_the_run(tmp_path):
    def get(address):
        if "/saker?" in address:
            return json.dumps({"saker_liste": CASES}).encode()
        return json.dumps({"stortingsvedtak_liste": [_decision(40000009, "LOV", "<p>x</p>")]}).encode()

    assert run(tmp_path, SESSION, get=get)["failures"] == ["unknown_decision_kind"]


def test_grunnloven_is_found_by_name_in_both_languages_whichever_file_the_graph_kept():
    request = ("Stortinget ber regjeringen utrede regler for å øke inndragning, innenfor rammene av Grunnloven, "
               "og se hen til Grunnlovens § 96.")
    for short_title in ("Grunnloven (bokmål) – Grl.", "Grunnlova (nynorsk) – Grl."):
        names = LawNames([{"id": "law:1814-05-17-0", "type": "law", "title": "Kongeriket Norges Grunnlov",
                           "short_title": short_title}])
        assert {name: laws for name, laws in names.by_name.items()} == {
            "grunnloven": ["law:1814-05-17-0"], "grunnlova": ["law:1814-05-17-0"], "grunnlovens": ["law:1814-05-17-0"]}
        mentions = names.find(request)
        assert {(m["name_in_text"].lower(), m["match"], m["law"]) for m in mentions} == {
            ("grunnloven", "unique", "law:1814-05-17-0"), ("grunnlovens", "unique", "law:1814-05-17-0")}
        assert names.find("Stortinget ber regjeringa følgje Grunnlova.")[0]["law"] == "law:1814-05-17-0"


def test_a_redirect_to_another_host_is_not_read_as_stortingets_answer(monkeypatch):
    from public_services.http import RedirectRefused
    asked = []

    def refused(request, timeout):
        asked.append(request.full_url)
        raise RedirectRefused("not fetched (redirect to https://elsewhere.org)")

    monkeypatch.setattr(api, "OPEN", refused)
    with pytest.raises(api.SourceError, match="elsewhere.org"):
        api.http_get(api.url("sesjoner"))
    assert len(asked) == 1   # and it is not asked again
