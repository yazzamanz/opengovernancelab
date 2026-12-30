"""Law cases in full from Stortinget, and the join from a law to its case. No network: the source is a fake."""

from __future__ import annotations

import json

import pytest

from ogl_ontology.lawchain import law_chain
from stortinget import api, lawcases
from stortinget.__main__ import main, run_law_cases

SESSION = "2025-2026"
STAMP = "/Date(1797684202072+0100)/"


def _event(code, date, order, reference=None):
    return {"id": code, "dato": f"{date} 00:00:00", "sorterings_nummer": order, "publikasjonsReferanse": reference,
            "stegnummer": "1", "respons_dato_tid": STAMP}


def _case(case_id=200251, decision="vedtak-202526-072", proposition="PRP202520260042000DDDEPIS"):
    return {
        "id": case_id, "type": 3, "status": 1, "sak_sesjon": SESSION, "sak_nummer": 42,
        "tittel": "Endringer i privatskolelova", "henvisning": "Prop. 42 L (2025-2026), Innst. 372 L (2025-2026), Lovvedtak 72 (2025-2026)",
        "ferdigbehandlet": True, "kortvedtak": "Stortinget har vedtatt en endring.",
        "komite": {"id": "KUF", "navn": "Utdannings- og forskningskomiteen", "respons_dato_tid": STAMP, "versjon": "1.6"},
        "saksordfoerer_liste": [{"id": "XY", "fornavn": "En", "etternavn": "Ordfører", "parti": {"id": "A"}}],
        "publikasjon_referanse_liste": [
            {"eksport_id": None, "lenke_tekst": "Prop. 42 L (2025-2026)", "type": 1, "undertype": "proposisjon",
             "lenke_url": f"http://www.regjeringen.no/id/{proposition}"},
            {"eksport_id": "inns-202526-372l", "lenke_tekst": "Innst. 372 L (2025-2026)", "type": 6, "undertype": "storting",
             "lenke_url": "//www.stortinget.no/no/Saker-og-publikasjoner/Publikasjoner/Innstillinger/Stortinget/2025-2026/inns-202526-372l/"},
            {"eksport_id": decision, "lenke_tekst": "Lovvedtak 72 (2025-2026)", "type": 8, "undertype": None,
             "lenke_url": f"//www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Beslutninger/Lovvedtak/2025-2026/{decision}/"},
            {"eksport_id": "refs-202526-06-04", "lenke_tekst": "Stortingsreferat 04.06.2026", "type": 10, "undertype": "storting",
             "lenke_url": "//www.stortinget.no/refs"},
        ],
        "saksgang": {"id": "KPRPLOV", "navn": "KLovforslag fra Regjeringen", "saksgang_steg_liste": [
            {"steg_nummer": 5, "id": "LOV", "navn": "Lov", "uaktuell": False, "saksgang_hendelse_liste": [
                _event("LOVVEDT", "19.06.2026", 90000, "http://www.stortinget.no/bess/bess-202526-072.html"),
                _event("LOVIKRAFT", "19.06.2026", 91000)]},
            {"steg_nummer": 1, "id": "SAK", "navn": "Lovforslag", "uaktuell": False, "saksgang_hendelse_liste": [
                _event("FRADEP", "01.01.0001", 10000), _event("FREMMET", "27.03.2026", 30000)]},
            {"steg_nummer": 3, "id": "DEBATT", "navn": "Første behandling", "uaktuell": False, "saksgang_hendelse_liste": [
                _event("BEH1LOV", "04.06.2026", 70000)]},
        ]},
    }


def _vote(vote_id, adopted, alternative=-1):
    return {"votering_id": vote_id, "votering_tid": "/Date(1780578307477+0200)/", "votering_tema": "Loven i sin helhet",
            "vedtatt": adopted, "antall_for": 53, "antall_mot": 48, "antall_ikke_tilstede": 68,
            "alternativ_votering_id": alternative, "president": {"fornavn": "En", "etternavn": "Person", "id": "EP"}}


class Source:
    def __init__(self, cases=None, votes=None, decisions=("vedtak-202526-072", "vedtak-202526-099")):
        self.cases = cases or {200251: _case()}
        self.votes = votes if votes is not None else {200251: [_vote(27973, True), _vote(27971, False, 27972)]}
        self.decisions, self.asked = decisions, []

    def __call__(self, address):
        self.asked.append(address)
        assert address.endswith("format=json")
        if "/saker?" in address:
            rows = [{"id": i, "type": c["type"], "henvisning": c.get("henvisning")} for i, c in self.cases.items()]
            rows += [{"id": 9, "type": 2, "henvisning": "Dokument 8:1 S (2025-2026), Innst. 5 S (2025-2026)"},
                     {"id": 8, "type": 1, "henvisning": None}]
            payload = {"saker_liste": rows}
        elif "/sak?" in address:
            payload = self.cases[int(address.split("sakid=")[1].split("&")[0])]
        elif "/voteringer?" in address:
            payload = {"sak_votering_liste": self.votes.get(int(address.split("sakid=")[1].split("&")[0]), [])}
        elif "publikasjontype=lovvedtak" in address:
            payload = {"publikasjoner_liste": [{"id": d, "type": 8, "tittel": d, "tilgjengelig_dato": "/Date(1764773111000+0100)/",
                                                "publikasjonformat_liste": ["HTML", "XML"]} for d in self.decisions]}
        else:
            assert "publikasjontype=lovanmerkning" in address
            payload = {"publikasjoner_liste": [{"id": "anmerk-202526-001", "type": 9, "tittel": "Lovanmerkning 1"}]}
        return b"\xef\xbb\xbf" + json.dumps(payload).encode()


def _run(tmp_path, source=None):
    source = source or Source()
    manifest = run_law_cases(tmp_path, SESSION, get=source, retrieved_at="2026-12-19T00:00:00Z", pause=0)
    read = lambda name: [json.loads(line) for line in (tmp_path / name).read_text().splitlines()]
    return manifest, read(f"stortinget_law_cases_{SESSION}.jsonl"), read(f"stortinget_publications_{SESSION}.jsonl"), source


def test_only_law_cases_are_asked_for_one_by_one_with_their_votes(tmp_path):
    manifest, cases, _, source = _run(tmp_path)
    assert manifest["calls"] == len(source.asked) == 5  # the list, the case, its votes, and two lists of publications
    assert [c["id"] for c in cases] == ["storting:case:200251"] and manifest["law_cases"] == 1
    assert not any("sakid=9" in a or "sakid=8" in a for a in source.asked)


def test_the_documents_of_a_case_keep_stortingets_ids_and_the_proposition_keeps_the_governments(tmp_path):
    _, (case,), _, _ = _run(tmp_path)
    assert case["type"] == "storting_law_case" and case["reference"].startswith("Prop. 42 L")
    assert [(p["publication_id"], p["proposition_id"], p["type_code"]) for p in case["publications"]] == [
        (None, "regjeringen:document:PRP202520260042000DDDEPIS", 1),
        ("storting:publication:inns-202526-372l", None, 6),
        ("storting:publication:vedtak-202526-072", None, 8),
        ("storting:publication:refs-202526-06-04", None, 10)]
    assert case["proposition_ids"] == ["regjeringen:document:PRP202520260042000DDDEPIS"]
    assert case["law_decision_ids"] == ["storting:publication:vedtak-202526-072"]  # not the recommendation, not the minutes
    assert case["publications"][2]["url"].startswith("https://www.stortinget.no/")
    assert case["provenance"]["source_url"].endswith("sak?sakid=200251&format=json")
    assert case["provenance"]["votes_source_url"].endswith("voteringer?sakid=200251&format=json")


def test_the_committee_is_kept_by_id_and_name_and_its_rapporteur_is_not(tmp_path):
    other = _case(200252)
    del other["komite"]
    _, cases, _, _ = _run(tmp_path, Source(cases={200251: _case(), 200252: other}, votes={}))
    assert [c["committee"] for c in cases] == [{"id": "KUF", "name": "Utdannings- og forskningskomiteen"}, None]
    said = json.dumps(cases, ensure_ascii=False)
    assert "Ordfører" not in said and "saksordfoerer" not in said and '"XY"' not in said


def test_events_keep_their_codes_in_stortingets_order_and_an_event_without_a_date_has_none(tmp_path):
    manifest, (case,), _, _ = _run(tmp_path)
    assert [(e["code"], e["date"], e["step_name"]) for e in case["events"]] == [
        ("FRADEP", None, "Lovforslag"), ("FREMMET", "2026-03-27", "Lovforslag"), ("BEH1LOV", "2026-06-04", "Første behandling"),
        ("LOVVEDT", "2026-06-19", "Lov"), ("LOVIKRAFT", "2026-06-19", "Lov")]
    assert case["procedure"] == {"code": "KPRPLOV", "name": "KLovforslag fra Regjeringen"}
    assert manifest["events_by_code"] == {"BEH1LOV": 1, "FRADEP": 1, "FREMMET": 1, "LOVIKRAFT": 1, "LOVVEDT": 1}
    assert manifest["events_without_a_date"] == 1 and "no meaning is added" in manifest["event_codes_note"]


def test_votes_are_counts_and_ids_and_no_person_is_stored(tmp_path):
    _, (case,), _, _ = _run(tmp_path)
    assert [(v["id"], v["adopted"], v["for"], v["against"], v["absent"], v["alternative_to"]) for v in case["votes"]] == [
        ("storting:vote:27971", False, 53, 48, 68, "storting:vote:27972"), ("storting:vote:27973", True, 53, 48, 68, None)]
    assert "Person" not in json.dumps(case) and "president" not in json.dumps(case)


def test_the_sessions_law_decisions_are_listed_and_set_against_the_cases(tmp_path):
    manifest, _, publications, _ = _run(tmp_path)
    assert [(p["id"], p["publication_type"]) for p in publications] == [
        ("storting:publication:vedtak-202526-072", "lovvedtak"), ("storting:publication:vedtak-202526-099", "lovvedtak"),
        ("storting:publication:anmerk-202526-001", "lovanmerkning")]
    assert manifest["law_decisions_listed"] == 2 and manifest["law_decisions_referred_to_by_a_case_of_this_session"] == 1
    assert manifest["law_decisions_listed_without_a_case_of_this_session"] == ["storting:publication:vedtak-202526-099"]
    assert manifest["law_decisions_referred_to_but_not_in_this_sessions_list"] == [] and manifest["ok"]


def test_a_case_that_cannot_be_read_stops_the_run_and_nothing_is_written(tmp_path, capsys):
    broken = Source(cases={200251: {**_case(), "id": 999}})
    with pytest.raises(api.SourceError):
        run_law_cases(tmp_path / "a", SESSION, get=broken, pause=0)
    assert not (tmp_path / "a").exists()
    with pytest.raises(SystemExit):
        main(["law-cases", "2025", "--out", str(tmp_path / "b")])
    assert "a session is written like" in capsys.readouterr().err


def test_a_range_in_the_reference_gives_one_id_per_number_and_both_dashes_are_read():
    read = lawcases.in_reference
    assert read("Prop. 1 LS (2024-2025), Innst. 4 L (2024-2025), Lovvedtak 91-96 (2024-2025)")["law_decisions"] == [
        f"storting:publication:vedtak-202425-{n:03d}" for n in range(91, 97)]
    assert read("Lovvedtak 47 (2025–2026), Lovanmerkning 1 (2025–2026)") == {
        "law_decisions": ["storting:publication:vedtak-202526-047"], "law_remarks": ["storting:publication:anmerk-202526-001"],
        "not_read": []}
    assert read("Besl. O. nr. 15 (2000-2001)")["law_decisions"] == ["storting:publication:beso-200001-015"]
    for nothing in (None, "", "Prop. 42 L (2025-2026), Innst. 372 L (2025-2026)"):
        assert read(nothing) == {"law_decisions": [], "law_remarks": [], "not_read": []}
    for odd in ("Lovvedtak 5 (2021-2025)", "Lovvedtak 9-3 (2024-2025)"):
        assert read(odd) == {"law_decisions": [], "law_remarks": [], "not_read": [odd]}


def test_what_the_reference_names_is_kept_apart_from_what_the_publication_list_holds(tmp_path):
    case = {**_case(), "henvisning": "Prop. 42 L (2025-2026), Innst. 372 L (2025-2026), Lovvedtak 72-73 (2025-2026), Lovanmerkning 1 (2025-2026)"}
    manifest, (built,), _, _ = _run(tmp_path, Source(cases={200251: case}))
    assert built["law_decision_ids"] == ["storting:publication:vedtak-202526-072"]
    assert built["law_decision_ids_in_reference"] == ["storting:publication:vedtak-202526-072", "storting:publication:vedtak-202526-073"]
    assert built["law_remark_ids_in_reference"] == ["storting:publication:anmerk-202526-001"]
    assert manifest["cases_whose_reference_names_a_law_decision_the_publication_list_lacks"] == ["storting:case:200251"]
    assert manifest["cases_whose_reference_names_a_law_remark"] == 1 and manifest["ok"]


def test_a_publication_type_code_without_a_name_fails_the_run_and_is_kept(tmp_path):
    case = _case()
    case["publikasjon_referanse_liste"].append({"eksport_id": "x-1", "lenke_tekst": "Noe nytt", "type": 77, "undertype": None, "lenke_url": None})
    manifest, (built,), _, _ = _run(tmp_path, Source(cases={200251: case}))
    assert manifest["failures"] == ["unknown_publication_type"] and manifest["unknown_publication_type_codes"] == ["77"]
    assert built["publications"][-1]["type_code"] == 77 and built["publications"][-1]["type_name"] is None
    assert [p["type_name"] for p in built["publications"][:4]] == ["regjering", "innstilling", "lovvedtak", "referat"]


def test_a_case_of_another_type_that_names_a_law_decision_is_read_and_the_law_then_has_two_cases(tmp_path):
    other = {**_case(200197), "type": 2, "tittel": "Representantforslag om det samme",
             "henvisning": "Dokument 8:249 S (2025-2026), Innst. 372 L (2025-2026), Lovvedtak 72 (2025-2026)",
             "publikasjon_referanse_liste": [p for p in _case()["publikasjon_referanse_liste"] if p["type"] != 1]}
    source = Source(cases={200251: _case(), 200197: other}, votes={})
    manifest, cases, publications, _ = _run(tmp_path, source)
    assert [(c["id"], c["case_type_code"], c["case_type"]) for c in cases] == [
        ("storting:case:200197", 2, "alminneligsak"), ("storting:case:200251", 3, "lovsak")]
    assert manifest["law_cases"] == 1 and manifest["cases_read"] == 2 and manifest["cases_in_the_sessions_list"] == 4
    assert [c["case"] for c in manifest["cases_of_another_type_that_name_a_law_decision"]] == ["storting:case:200197"]
    assert any("sakid=200197" in a for a in source.asked) and not any("sakid=9&" in a for a in source.asked)
    row = law_chain([_link("law:2026-06-19-58", "vedtak-202526-072")], cases, publications)["rows"][0]
    assert row["status"] == "more_than_one_case" and [c["id"] for c in row["cases"]] == ["storting:case:200197", "storting:case:200251"]


def test_a_part_of_the_reference_that_cannot_be_a_range_is_counted_with_its_text(tmp_path):
    case = {**_case(), "henvisning": "Innst. 372 L (2025-2026), Lovvedtak 72 (2025-2026), Lovvedtak 9-3 (2025-2026), Lovvedtak 5 (2021-2025), Lovvedtak 1-900 (2025-2026)"}
    manifest, (built,), _, _ = _run(tmp_path, Source(cases={200251: case}))
    assert built["reference_parts_not_read"] == ["Lovvedtak 9-3 (2025-2026)", "Lovvedtak 5 (2021-2025)", "Lovvedtak 1-900 (2025-2026)"]
    assert manifest["reference_parts_not_read"] == [{"case": "storting:case:200251", "text": t} for t in built["reference_parts_not_read"]]
    assert built["law_decision_ids_in_reference"] == ["storting:publication:vedtak-202526-072"] and manifest["ok"]


def test_proposition_ids_come_only_from_the_resolver_address():
    assert lawcases.proposition_id("http://www.regjeringen.no/id/PRP202520260042000DDDEPIS") == "regjeringen:document:PRP202520260042000DDDEPIS"
    for other in (None, "", "https://www.regjeringen.no/no/dokumenter/prop.-42-l-20252026/id3150000/", "//www.stortinget.no/x"):
        assert lawcases.proposition_id(other) is None


def _link(law, decision, text="Prop. 42 L (2025–2026), Innst. 372 L (2025–2026), Lovvedtak 72 (2025–2026)."):
    return {"from": law, "to": f"storting:publication:{decision}", "evidence": text}


def test_a_law_meets_its_case_through_the_law_decision_both_sources_name(tmp_path):
    _, cases, publications, _ = _run(tmp_path)
    links = [_link("law:2026-06-19-58", "vedtak-202526-072"), _link("law:2026-06-19-59", "vedtak-202526-099"),
             _link("law:2026-06-19-60", "vedtak-202526-100"), _link("law:2001-01-05-1", "beso-200001-015")]
    view = law_chain(links, cases, publications, [{"law": "law:2026-06-19-58", "short_title": "Endringslov til privatskolelova"}])
    by_law = {r["law"]: r for r in view["rows"]}
    one = by_law["law:2026-06-19-58"]
    assert one["status"] == "one_case" and one["in_stortingets_list"] is True and one["law_title"] == "Endringslov til privatskolelova"
    assert one["cases"][0]["id"] == "storting:case:200251" and one["cases"][0]["votes"] == 2
    assert one["cases"][0]["named_in"] == ["publications", "reference"]
    assert one["cases"][0]["proposition_ids"] == ["regjeringen:document:PRP202520260042000DDDEPIS"]
    assert one["cases"][0]["first_dated_event"] == "2026-03-27" and one["cases"][0]["events_on_the_laws_date"] == ["LOVIKRAFT", "LOVVEDT"]
    assert by_law["law:2026-06-19-59"]["status"] == "no_case_found" and by_law["law:2026-06-19-59"]["in_stortingets_list"] is True
    assert by_law["law:2026-06-19-60"]["in_stortingets_list"] is False  # Lovdata names a decision Stortinget's list does not have
    assert "law:2001-01-05-1" not in by_law  # its session was not read from Stortinget: nothing is said about it
    summary = view["summary"]
    assert summary["links_in_the_sessions_read"] == 3 and summary["links_from_other_sessions"] == 1
    assert summary["by_status"] == {"no_case_found": 2, "one_case": 1}
    assert summary["law_decisions_in_stortingets_list_that_no_law_names"] == []
    fewer = law_chain(links[:1], cases, publications)["summary"]
    assert fewer["law_decisions_in_stortingets_list_that_no_law_names"] == ["storting:publication:vedtak-202526-099"]
    assert summary["event_codes_on_the_laws_date"] == {"LOVIKRAFT": {"cases": 1, "of_cases_with_that_event_dated": 1},
                                                       "LOVVEDT": {"cases": 1, "of_cases_with_that_event_dated": 1}}
    assert "do not say what the event is" in summary["event_codes_note"]


def test_a_case_read_under_two_sessions_is_one_case(tmp_path):
    _, cases, publications, _ = _run(tmp_path)
    again = [{**cases[0], "session": "2026-2027"}]
    view = law_chain([_link("law:2026-06-19-58", "vedtak-202526-072")], cases + again, publications)
    assert view["rows"][0]["status"] == "one_case" and view["sessions_read_from_stortinget"] == ["2025-2026", "2026-2027"]


def test_the_history_of_a_section_lists_the_acts_its_note_names_with_the_origin_of_each():
    from ogl_ontology.lawchain import amendment_coverage, section_history
    part = "section:2003-07-04-84:kapittel-2-paragraf-1"
    links = [{"from": part, "to": "law:2026-06-19-58", "note_starts": "Endra ved", "evidence": "Endra ved lover …"},
             {"from": part, "to": "law:1998-07-17-61", "note_starts": "Endra ved", "evidence": "Endra ved lover …"},
             {"from": "section:x", "to": "law:2026-06-19-58", "note_starts": "Tilføyd ved", "evidence": "…"}]
    origins = {"law:2026-06-19-58": {"short_title": "Endringslov til privatskolelova", "origin_text": "Prop. 42 L (2025–2026), …",
                                     "citations": [{"kind": "prop", "text": "Prop. 42 L (2025–2026)"}, {"kind": "innst", "text": "Innst. 372 L (2025–2026)"}],
                                     "law_decisions": [{"stortinget_publication_id": "vedtak-202526-072"}]}}
    history = section_history(part, links, origins)
    assert [(a["act"], a["origin"], a["law_decisions"], a["propositions"]) for a in history["acts"]] == [
        ("law:1998-07-17-61", "not_in_lovtidend_packs", [], []),
        ("law:2026-06-19-58", "found", ["storting:publication:vedtak-202526-072"], ["Prop. 42 L (2025–2026)"])]
    assert "complete list" in history["is_not"] and history["evidence"] == "Endra ved lover …"
    coverage = amendment_coverage(links, origins)
    assert coverage["amendment_links"] == 3 and coverage["parts"] == 2 and coverage["amending_acts"] == 2
    assert coverage["amending_acts_with_an_origin"] == 1 and coverage["amendment_links_whose_act_has_an_origin"] == 2
    assert coverage["amending_acts_before_2001"] == 1 and coverage["amending_acts_from_2001_on_without_an_origin"] == []


def test_calls_are_begun_a_pause_apart_and_the_time_of_an_answer_is_part_of_it():
    """The service allows 100 calls a minute. Sleeping after each answer made the calls much rarer than that (issue #432)."""
    from stortinget.__main__ import PAUSE_SECONDS, Paced

    now, began, slept = [100.0], [], []
    takes = iter([0.5, 0.1, 2.0, 0.0, 0.0])

    def get(address):
        began.append(now[0])
        now[0] += next(takes)
        return b""

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    paced = Paced(get, PAUSE_SECONDS, clock=lambda: now[0], sleep=sleep)
    for _ in range(5):
        paced("https://data.stortinget.no/eksport/sak")
    gaps = [b - a for a, b in zip(began, began[1:])]
    assert gaps == pytest.approx([0.7, 0.7, 2.0, 0.7]) and slept == pytest.approx([0.2, 0.6, 0.7])
    assert paced.calls == 5 and 60 / PAUSE_SECONDS < 100
