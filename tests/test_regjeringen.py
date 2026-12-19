"""The reader of the government's report on requests, and the join in the tracker. No network: the pages are fakes."""

from __future__ import annotations

import json

import pytest

from ogl_ontology.storting import LawNames, tracker, wording
from regjeringen import report
from regjeringen.__main__ import main, run

ADDRESS = "https://www.regjeringen.no/no/dokumenter/meld.-st.-4-20262027/id1/"
FRAME = "<html><body><h1>Meld. St. 4</h1><div class='x' data-longdoc-content><div id='k'>{}</div></div><p>Footer</p></body></html>"
INTRO = FRAME.format("""<h1 class="K-DEL-KAPITTEL">1 Innledning</h1><p>Om meldingen.</p>
<div class="K-TBL"><p class="K-TITLE">Tabell 1.1 Antall</p><table><thead><tr><th><p>Stortingssesjon</p></th>
<th><p>Antall vedtak</p></th><th><p>Vedtakspunkter1</p></th><th><p>Vedtak der rapporteringen ikke kan avsluttes</p></th></tr></thead>
<tbody><tr><td><p>2025–2026</p></td><td><p>6</p></td><td><p>6</p></td><td><p>3</p></td></tr>
<tr><td><p>2021–2022</p></td><td><p>1 203</p></td><td><p>261</p></td><td><p>2</p></td></tr></tbody></table></div>""")
MINISTRY = FRAME.format("""<h1 class="K-DEL-KAPITTEL">2 Digitaliseringsdepartementet</h1><p>Nedanfor er ei oversikt.</p>
<div class="K-TBL"><p class="K-TITLE">Tabell 2.1 Oversikt</p><table class="K-TABLE"><thead><tr><th><p>Sesjon</p></th>
<th><p>Vedtak nr.</p></th><th><p>Stikkord</p></th><th><p>Rapporteringa blir  avslutta (Ja/Nei)</p></th></tr></thead><tbody>
<tr><td><p>2025–2026</p></td><td><p>81</p></td><td><p>Datasenter</p></td><td><p>Nei</p></td></tr>
<tr><td><p>2025−2026</p></td><td><p>82</p></td><td><p>eID-lov</p></td><td><p>Ja</p></td></tr>
<tr><td><p>2025–2026</p></td><td><p>83</p></td><td><p>Utan omtale</p></td><td><p></p></td></tr>
<tr><td><p>2025–2026</p></td><td><p>84</p></td><td><p>Lista</p></td><td><p>nei</p></td></tr>
<tr><td><p>2021–-2022</p></td><td><p>35-31</p></td><td><p>NOKUS</p></td><td><p>Nei</p></td></tr>
<tr><td><p>2021–2022</p></td><td><p>35.36</p></td><td><p>LLR</p></td><td><p>Nei</p></td></tr>
<tr><td><p>2022–2025</p></td><td><p>81</p></td><td><p>Feil sesjon i tabellen</p></td><td><p>Ja</p></td></tr>
</tbody></table></div></div>
<div id="k2"><h2 class="K-DEL-SEKSJON">2.1 Stortingssesjon (2025–2026)</h2>
<h2 class="K-TIT-MTIT">Datasenter</h2><h2 class="K-TIT-MUTIT">Vedtak nr. 81, 5. desember 2025</h2>
<blockquote><i>«Stortinget ber regjeringen sende et forslag på høring som vil hindre datasenter for kryptovaluta.»</i></blockquote>
<p>Dokumenta som ligg til grunn, er Innst. 2 S (2025–2026).</p>
<blockquote><i>«Komiteens flertall viser til at kryptoutvinning er kraftkrevende.»</i></blockquote><p>Regjeringa er i gang.</p>
<h2 class="K-TIT-MUTIT2">Vidare arbeid</h2><p>Departementet vil kome tilbake.</p>
<h2 class="K-TIT-UNDERTIT">Vedtak under digitaliseringsministeren</h2>
<h2 class="K-TIT-MUTIT">eID</h2><h2 class="K-TIT-MUTIT">Vedtak 82, 16.12.2025</h2>
<blockquote><p>«Stortinget ber regjeringa ta omsyn til sårbare grupper i ny eID-lov.»</p></blockquote><p>Følgt opp i Prop. 9 L.</p>
<h2 class="K-TIT-MTIT">Lista</h2><h2 class="K-TIT-MUTIT">Vedtak nr. 84, 12. juni 2026</h2>
<blockquote><i>«Stortinget ber regjeringen komme tilbake til Stortinget i forbindelse med statsbudsjettet med forslag til:</i></blockquote>
<ul><li><p><i>1.\tNye modeller.</i></p><ul><li><p><i>og dialog.</i></p></li></ul></li></ul><p>Regjeringa kjem tilbake.</p>
<h2 class="K-DEL-SEKSJON">2.2 Stortingssesjon 2021–2022</h2>
<h2 class="K-TIT-MTIT">NOKUS</h2><h2 class="K-TIT-MUTIT">Vedtak nr. 35-31, 2. desember 2021</h2><p>Punkt 31 er til vurdering.</p>
<h2 class="K-DEL-SEKSJON">2.3 Stortingssesjon 2022–2023</h2>
<h2 class="K-TIT-MTIT">Gammalt</h2><h2 class="K-TIT-MUTIT">Vedtak nr. 81, 19. januar 2023</h2>
<blockquote>«Stortinget ber regjeringen om noko anna.»</blockquote><p>Avslutta.</p>
<h2 class="K-DEL-FOTNOTER">Fotnoter</h2><p>1 Ein fotnote.</p>""")
END = FRAME.format('<h1 class="K-DEL-TILRSTAD">Tilråding</h1><p>Statsministerens kontor tilrår.</p>')
PAGES = {1: INTRO, 2: MINISTRY, 3: END}


def _get(pages=PAGES):
    def get(address):
        assert address.startswith(ADDRESS + "?ch=")
        page = pages.get(int(address.rsplit("=", 1)[1]))
        return None if page is None else page.encode()
    return get


def _records(tmp_path, pages=PAGES):
    manifest = run(tmp_path, "2026-2027", ADDRESS, "Meld. St. 4 (2026–2027)", get=_get(pages), pause=0,
                   retrieved_at="2026-12-19T00:00:00Z")
    lines = (tmp_path / "government_follow_up_2026-2027.jsonl").read_text().splitlines()
    return manifest, {r["id"]: r for r in map(json.loads, lines)}


def test_sessions_are_read_through_the_dashes_the_report_uses_and_refused_when_the_years_are_not_one_session():
    assert report.session_in("Stortingssesjon (2025–2026)") == "2025-2026"
    assert report.session_in("2025−2026") == "2025-2026" and report.session_in("2024–-2025") == "2024-2025"
    assert report.session_in("2022–2025") is None and report.session_in("Stikkord") is None
    with pytest.raises(ValueError):
        report.check_session("2026")


def test_a_row_and_its_text_become_one_record_with_the_ministrys_own_status(tmp_path):
    manifest, records = _records(tmp_path)
    one = records["regjeringen:follow_up:2026-2027:2:2025-2026:81"]
    assert one["ministry"] == "Digitaliseringsdepartementet" and one["chapter"] == 2 and one["number"] == 81
    assert one["reporting_ends"] is False and one["status_as_written"] == "Nei"
    assert one["status_heading"] == "Rapporteringa blir avslutta (Ja/Nei)"
    assert one["title"] == "Datasenter" and one["heading"] == "Vedtak nr. 81, 5. desember 2025"
    assert one["request_text_in_report"].startswith("«Stortinget ber regjeringen sende")
    assert one["request_text_in_report"].endswith("for kryptovaluta.»")  # the committee's remark is not the request
    assert one["follow_up_text"].split("\n") == [
        "Dokumenta som ligg til grunn, er Innst. 2 S (2025–2026).",
        "«Komiteens flertall viser til at kryptoutvinning er kraftkrevende.»",
        "Regjeringa er i gang.", "Vidare arbeid", "Departementet vil kome tilbake."]
    assert one["provenance"]["source_url"] == ADDRESS + "?ch=2" and one["provenance"]["licence"] == "no licence stated"
    two = records["regjeringen:follow_up:2026-2027:2:2025-2026:82"]
    assert two["reporting_ends"] is True and two["title"] == "eID" and two["follow_up_text"] == "Følgt opp i Prop. 9 L."
    assert manifest["ok"] and manifest["records"] == 7 and manifest["rows_in_tables"] == 7
    assert manifest["licence"]["verified"] is False


def test_a_list_after_the_quote_is_kept_as_text_and_a_footnote_is_not(tmp_path):
    _, records = _records(tmp_path)
    listed = records["regjeringen:follow_up:2026-2027:2:2025-2026:84"]
    assert listed["request_text_in_report"].endswith("med forslag til:") and listed["reporting_ends"] is False
    assert listed["follow_up_text"] == "1. Nye modeller.\nog dialog.\nRegjeringa kjem tilbake."
    assert not any("fotnote" in (r["follow_up_text"] or "") for r in records.values())


def test_what_the_report_leaves_out_or_gets_wrong_is_listed_not_guessed(tmp_path):
    manifest, records = _records(tmp_path)
    assert manifest["rows_without_status"] == ["regjeringen:follow_up:2026-2027:2:2025-2026:83"]
    assert set(manifest["rows_without_text"]) == {"regjeringen:follow_up:2026-2027:2:2025-2026:83",
                                                  "regjeringen:follow_up:2026-2027:2:2021-2022:35.36"}
    point = records["regjeringen:follow_up:2026-2027:2:2021-2022:35.31"]
    assert point["number"] == 35 and point["point"] == 31 and point["follow_up_text"] == "Punkt 31 er til vurdering."
    old = records["regjeringen:follow_up:2026-2027:2:2022-2023:81"]  # the table says 2022–2025; the section is used
    assert old["session_as_written"] == "2022–2025" and old["request_text_in_report"].endswith("noko anna.»")
    assert manifest["rows_without_a_session_in_the_table"] == [old["id"]] and manifest["texts_without_row"] == []


def test_the_tables_are_set_against_the_reports_own_totals(tmp_path):
    manifest, _ = _records(tmp_path)
    assert manifest["session_listed_in_full"] == "2025-2026"
    assert manifest["against_the_reports_own_totals"] == {
        "2025-2026": {"report_says": {"requests": 6, "reporting_not_ended": 3},
                      "tables_give": {"requests": 4, "reporting_not_ended": 2}},
        "2021-2022": {"report_says": {"reporting_not_ended": 2}, "tables_give": {"reporting_not_ended": 2}}}
    assert manifest["by_ministry"] == {"Digitaliseringsdepartementet": {
        "ministry_ends_reporting": 2, "no_status": 1, "reporting_continues": 4}}
    assert [c["records"] for c in manifest["chapters"]] == [0, 7, 0]


def test_a_status_that_is_neither_yes_nor_no_fails_the_run_and_is_not_made_a_record(tmp_path):
    manifest, records = _records(tmp_path, {**PAGES, 2: MINISTRY.replace("<p>nei</p>", "<p>Delvis</p>")})
    assert manifest["failures"] == ["rows_not_read"] and not manifest["ok"]
    assert manifest["problems"][0]["cells"][1] == "84" and manifest["problems"][0]["chapter"] == 2
    assert records["regjeringen:follow_up:2026-2027:2:2025-2026:84"]["in_table"] is False


def test_the_command_line_needs_an_address_for_a_report_it_does_not_know_and_says_so(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["requests", "2019-2020", "--out", str(tmp_path)])
    assert "give --url and --name" in capsys.readouterr().err
    with pytest.raises(report.SourceError):
        run(tmp_path, "2026-2027", ADDRESS, "x", get=lambda address: None, pause=0)


def test_wording_is_compared_on_letters_and_digits():
    said = "Stortinget ber regjeringen sende et forslag på høring som vil hindre datasenter for kryptovaluta."
    assert wording(said, "«" + said + "»")["wording"] == "same"
    assert wording(said, None)["wording"] == "no_text_in_report"
    assert wording(said + "\n1. Nye modeller", "«" + said + "»")["wording"] == "same_start"
    assert wording(said, said.replace("regjeringen", "regjeringa").replace("hindre", "hindra"))["wording"] == "close"
    assert wording(said, "«Stortinget ber regjeringen styrke avhopperprogrammer for unge lovbrytere.»")["wording"] == "differs"


def _request(number, text, session="2025-2026"):
    return {"id": f"storting:decision:{session}:{number}", "kind": "request_to_government", "number": number, "session": session,
            "decided": None, "text": text, "case_id": "storting:case:1", "title": "Sak", "appropriations": []}


def test_the_tracker_puts_the_status_on_the_request_by_session_and_number(tmp_path):
    _, records = _records(tmp_path)
    decisions = [
        _request(81, "Stortinget ber regjeringen sende et forslag på høring som vil hindre datasenter for kryptovaluta."),
        _request(82, "Stortinget ber regjeringen styrke avhopperprogrammer for unge lovbrytere."),
        _request(83, "Stortinget ber regjeringen om en ting uten status."),
        _request(90, "Stortinget ber regjeringen om noe meldingen ikke nevner."),
        _request(81, "Stortinget ber regjeringen om noe nytt.", "2026-2027"),
        {**_request(5, "Budsjett"), "kind": "budget"}]
    view = tracker([], decisions, LawNames([]), follow_up=records.values())
    by_number = {(r["session"], r["number"]): r for r in view["requests"]}
    first = by_number[("2025-2026", 81)]
    assert first["follow_up_status"] == "reporting_continues" and len(first["follow_up"]) == 1
    assert first["follow_up"][0]["wording"] == "same" and first["follow_up"][0]["ministry"] == "Digitaliseringsdepartementet"
    assert first["follow_up"][0]["source_url"] == ADDRESS + "?ch=2"
    swapped = by_number[("2025-2026", 82)]  # the report has another request under this number
    assert swapped["follow_up_status"] == "wording_differs" and swapped["follow_up"][0]["reporting_ends"] is True
    assert by_number[("2025-2026", 83)]["follow_up_status"] == "in_report_without_status"
    assert by_number[("2025-2026", 90)]["follow_up_status"] == "not_in_report"
    assert by_number[("2026-2027", 81)]["follow_up_status"] == "after_the_report"  # not the 81 of the session before
    found = view["follow_up_report"]
    assert found["by_status"] == {"after_the_report": 1, "in_report_without_status": 1, "not_in_report": 1,
                                  "reporting_continues": 1, "wording_differs": 1}
    assert found["wording"] == {"differs": 1, "no_text_in_report": 1, "same": 1}
    assert [d["number"] for d in found["wording_differs"]] == [82]
    assert found["report_rows"] == 7 and found["report_rows_for_sessions_not_read"] == 3
    assert found["report_rows_without_a_request"] == ["regjeringen:follow_up:2026-2027:2:2025-2026:84"]
    assert found["by_ministry"] == [{"ministry": "Digitaliseringsdepartementet", "requests": 3, "no_status": 1,
                                     "reporting_continues": 1, "wording_differs": 1}]
    assert view["summary"]["requests_with_follow_up_status"] == 1 and "control committee" in view["follow_up_note"]
    assert found["wording_differs_but_reviewed_as_the_same_request"] == []
    # a reviewer has read the entry under number 82 as the same request in other words: it gets its status back
    entry = swapped["follow_up"][0]["id"]
    review = {entry: {"follow_up": entry, "finding": "same_request_reworded", "reviewed_on": "2026-12-19", "reviewed_by": "a test"}}
    again = tracker([], [dict(d, follow_up=None) for d in decisions], LawNames([]), follow_up=records.values(), reviewed=review)
    back = {(r["session"], r["number"]): r for r in again["requests"]}[("2025-2026", 82)]
    assert back["follow_up_status"] == "ministry_ends_reporting"
    assert back["follow_up"][0]["wording"] == "differs" and back["follow_up"][0]["wording_reviewed"]["reviewed_by"] == "a test"
    assert again["follow_up_report"]["wording_differs"] == []
    assert again["follow_up_report"]["wording_differs_but_reviewed_as_the_same_request"] == [entry]


def test_the_reviewed_list_names_report_records_and_who_read_them():
    from ogl_ontology.storting import reviewed_wording
    listed = reviewed_wording()
    assert set(listed) == {"regjeringen:follow_up:2026-2027:15:2025-2026:58", "regjeringen:follow_up:2026-2027:15:2025-2026:437"}
    assert all(item["reviewed_on"] and item["reviewed_by"] and item["note"] for item in listed.values())


def test_a_request_worded_the_same_in_both_sources_keeps_the_ministrys_status(tmp_path):
    _, records = _records(tmp_path)
    view = tracker([], [_request(82, "Stortinget ber regjeringa ta omsyn til sårbare grupper i ny eID-lov.")], LawNames([]),
                   follow_up=records.values())
    assert view["requests"][0]["follow_up_status"] == "ministry_ends_reporting"


def _lab(tmp_path, ok):
    import importlib.util
    from pathlib import Path
    script = Path(__file__).resolve().parents[1] / "core/ontology/lab/run_storting_tracker.py"
    spec = importlib.util.spec_from_file_location("run_storting_tracker", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _records(tmp_path)
    manifest = tmp_path / "government_follow_up_2026-2027.manifest.json"
    if ok is None:
        manifest.unlink()
    else:
        manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "ok": ok}))
    request = _request(81, "Stortinget ber regjeringen sende et forslag på høring som vil hindre datasenter for kryptovaluta.")
    (tmp_path / "stortinget_cases_2025-2026.jsonl").write_text("")
    (tmp_path / "stortinget_decisions_2025-2026.jsonl").write_text(json.dumps(request) + "\n")
    (tmp_path / "graph.json").write_text(json.dumps({"nodes": [], "edges": []}))
    return module.main(["--stortinget", str(tmp_path), "--session", "2025-2026", "--graph", str(tmp_path / "graph.json"),
                        "--follow-up", str(tmp_path / "government_follow_up_2026-2027.jsonl"), "--out", str(tmp_path / "out")])


def test_the_lab_script_refuses_records_from_a_run_that_failed_its_checks(tmp_path, capsys):
    assert _lab(tmp_path, False) == 1
    assert "failed its checks" in capsys.readouterr().err and not (tmp_path / "out").exists()


def test_the_lab_script_joins_a_passed_run_and_warns_when_there_is_no_manifest(tmp_path, capsys):
    assert _lab(tmp_path, True) == 0
    view = json.loads((tmp_path / "out" / "storting_tracker.json").read_text())
    assert view["follow_up_report"]["files"] == [{"file": "government_follow_up_2026-2027.jsonl", "manifest_ok": True}]
    assert view["requests"][0]["follow_up_status"] == "reporting_continues" and "warning" not in capsys.readouterr().err
    assert _lab(tmp_path, None) == 0 and "no manifest next to" in capsys.readouterr().err


def test_points_of_one_request_are_all_listed_and_one_still_open_keeps_it_open(tmp_path):
    _, records = _records(tmp_path)
    view = tracker([], [_request(35, "Stortinget ber regjeringen om mange punkter.", "2021-2022")], LawNames([]),
                   follow_up=records.values())
    request = view["requests"][0]
    assert [e["point"] for e in request["follow_up"]] == [31, 36] and request["follow_up_status"] == "reporting_continues"
    assert {e["wording"] for e in request["follow_up"]} == {"one_point_of_the_request"}


def test_without_a_report_no_status_is_given():
    view = tracker([], [_request(81, "Stortinget ber regjeringen om noe.")], LawNames([]))
    assert view["requests"][0]["follow_up"] is None and view["requests"][0]["follow_up_status"] is None
    assert view["follow_up_report"] is None and view["summary"]["follow_up"] is None
    assert view["summary"]["requests_with_follow_up_status"] == 0
