"""The committees' recommendations on laws: which are listed, and which paragraphs are kept (issue #151). No network."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlparse

import pytest

from stortinget import api
from stortinget import recommendations as step
from stortinget.__main__ import run_recommendations

NEW = """<?xml version="1.0" encoding="utf-8"?><Innstilling Status="Komplett"><Startseksjon><Navn>Innst. 302 L</Navn></Startseksjon><Hovedseksjon>
<Kapittel><Tittel>Sammendrag</Tittel><Kapittel><Tittel>Formål</Tittel><A>Departementet foreslår at § 1 skal gjelde for alle som ber om prøving.</A><A>Et avsnitt uten henvisning.</A></Kapittel></Kapittel>
<Kapittel><Tittel>Komiteens merknader</Tittel><A><Uth>Komiteen</Uth> viser til prøveloven § 1 og støtter forslaget.</A><A>«I prøveloven gjøres følgende endring:</A><A>I § 1 står det nå at prøving er for alle.</A><A>slik at loven blir klar.»</A>
<A>Prøveloven § 2 skal lyde: Loven gjelder i hele landet fra nå av.</A></Kapittel>
<Kapittel><Tittel>Komiteens tilråding</Tittel><A>Komiteen viser til § 1 og rår Stortinget til å gjøre slikt vedtak som under.</A></Kapittel>
<VedtakTilLov><Paragraf><A>§ 1 Formålet med loven er at alle får prøving når de ber om det.</A></Paragraf></VedtakTilLov></Hovedseksjon></Innstilling>""".encode()
OLD = """<innstilling><kapittel><tit>Merknader til § 1</tit><a>Etter § 1 er formålet at innbyggerne skal få prøving, slik departementet ser det.</a></kapittel></innstilling>""".encode()


def test_the_paragraphs_that_name_a_section_are_kept_and_the_laws_own_words_are_not():
    assert [(p["heading"], p["text"][:30]) for p in step.passages(NEW)] == [
        ("Sammendrag › Formål", "Departementet foreslår at § 1 "), ("Komiteens merknader", "Komiteen viser til prøveloven ")]


def test_the_layout_from_before_2009_is_read_too_and_another_is_not_guessed_at():
    [only] = step.passages(OLD)
    assert only["heading"] == "Merknader til § 1" and only["text"].startswith("Etter § 1 er formålet")
    for body in (b"<sak/>", b"ikke xml"):
        with pytest.raises(step.NotRead):
            step.passages(body)


@pytest.mark.parametrize("title, found", [
    ("Innst. 302 L (2019–2020)", ("innst", 302, "2019-2020")), ("Innst. O. nr. 20 (2000-2001)", ("innst_o", 20, "2000-2001")),
    ("Innst. 302 S (2019–2020)", None), ("Innst. S. nr. 20 (2000-2001)", None), (None, None)])
def test_only_recommendations_on_laws_are_listed(title, found):
    row = step.listed({"id": "x", "tittel": title})
    assert (row and (row["kind"], row["number"], row["session"])) == found


def test_a_reader_is_sent_to_the_recommendations_own_page():
    assert step.address("inns-201920-302l", "innst", "2019-2020").endswith("/Innstillinger/Stortinget/2019-2020/inns-201920-302l/")
    assert step.address("inno-200001-020", "innst_o", "2000-2001").endswith("/Innstillinger/Odelstinget/2000-2001/inno-200001-020/")


def test_a_recommendation_read_before_is_not_asked_for_again(tmp_path, monkeypatch):
    monkeypatch.setattr("stortinget.__main__.FEWEST_RECOMMENDATIONS", 1)
    monkeypatch.setattr("stortinget.__main__.FIRST_RECOMMENDATIONS", 2019)
    asked = []

    def get(address, *_, **__):
        asked.append(address)
        query = parse_qs(urlparse(address).query)
        if "publikasjonid" in query:
            return NEW
        return json.dumps({"publikasjoner_liste": [{"id": f"inns-{n}", "tittel": f"Innst. {n} L (2019–2020)"} for n in (1, 2)]}).encode()

    first = run_recommendations(tmp_path / "a", newest=2019, get=get, pause=0, most=1)
    assert first["ok"] and first["left_for_the_next_run"] == 1 and first["records"] == 1
    before = [json.loads(line) for line in (tmp_path / "a" / "storting_recommendations.jsonl").read_text("utf-8").splitlines()]
    asked.clear()
    second = run_recommendations(tmp_path / "b", newest=2019, get=get, pause=0, before=before)
    assert second["records"] == 2 and [a for a in asked if "publikasjonid" in a] == [a for a in asked if a.endswith("=inns-2")]


NAMED = """<Innstilling><Kapittel><Tittel>Sammendrag</Tittel><A>Departementet viser til artikkel 6 nr. 1, jf. saken Testesen mot Frankrike (1/98), og til § 1.</A>
<A>Lovbestemmelsen i § 1 var tema i dom 1. juni 2012 i saken Testesen og andre mot Norge.</A><A>Forslaget om midlertidig lov i § 1 følger dommen i saken Testesen og andre mot Norge.</A>
<A>Etter § 2 gjelder loven også i saken A mot Norge, slik departementet ser det.</A></Kapittel>
<Kapittel><Tittel>Avgjørelsen i Rt. 2007 s. 1 (Testesen-saken)</Tittel><A>Etter § 3 kan vedtaket prøves av domstolene på vanlig måte.</A></Kapittel></Innstilling>""".encode()


def test_a_paragraph_that_names_a_private_party_is_left_out_when_it_is_read_and_when_it_was_stored(tmp_path, monkeypatch):
    """The forms of the three places QA found in Stortinget's recommendations, with made-up names, and a heading."""
    monkeypatch.setattr("stortinget.__main__.FEWEST_RECOMMENDATIONS", 1)
    monkeypatch.setattr("stortinget.__main__.FIRST_RECOMMENDATIONS", 2019)

    def get(address, *_, **__):
        if "/representanter?" in address:
            return json.dumps({"representanter_liste": [{"fornavn": "Siri", "etternavn": "Eksempelsen", "vara_representant": False}]}).encode()
        return NAMED if "publikasjonid" in address else json.dumps({"publikasjoner_liste": [{"id": "inns-1", "tittel": "Innst. 1 L (2019–2020)"}]}).encode()

    def run(folder, before=()):
        manifest = run_recommendations(tmp_path / folder, newest=2019, get=get, pause=0, before=before)
        text = (tmp_path / folder / "storting_recommendations.jsonl").read_text("utf-8")
        assert "Testesen" not in text and manifest["passages"] == 1 and manifest["passages_that_name_a_person"] == 4
        return json.loads(text)

    read = run("read")
    assert [p["text"][:9] for p in read["passages"]] == ["Etter § 2"] and read["page_url"].endswith("/inns-1/")
    stored = {**{k: v for k, v in read.items() if k != "passages_that_name_a_person"}, "passages": step.passages(NAMED)}  # as a run before this rule left it
    assert len(stored["passages"]) == 5
    assert run("stored", [stored]) == read == run("again", [read]), "and the count stands when nothing more is taken"


def test_a_member_of_stortinget_may_be_named_and_a_party_in_a_case_may_not(tmp_path, monkeypatch):
    """By Stortinget's own list for the period; a deputy only among the committee's members. The names are made up."""
    monkeypatch.setattr("stortinget.__main__.FEWEST_RECOMMENDATIONS", 1)
    monkeypatch.setattr("stortinget.__main__.FIRST_RECOMMENDATIONS", 2019)
    said = {"member": "Komiteen, medlemmene fra Arbeiderpartiet, Kari Testesen og lederen Ola Vara Prøvesen, viser til § 1 i loven.", "proposer": "Representanten Kari Testesen har foreslått å endre § 1 i loven.",
            "deputy elsewhere": "Et høringssvar fra Ola Vara Prøvesen gjelder § 1 i loven.", "someone else": "Komiteen, medlemmene fra Høyre, Kari Testesen, viser til brev fra Per Eksempelsen om § 1.",
            "party": "Etter § 1 gjelder dommen i saken Testesen mot Norge, slik departementet ser det.", "party with a member's name": "Etter § 1 gjelder dommen i saken Kari Testesen mot Norge."}
    body = f"<Innstilling><Kapittel><Tittel>Merknader</Tittel>{''.join(f'<A>{t}</A>' for t in said.values())}</Kapittel></Innstilling>".encode()
    people = [{"fornavn": "Kari ", "etternavn": "Testesen", "vara_representant": False}, {"fornavn": "Ola Vara", "etternavn": "Prøvesen", "vara_representant": True}]
    asked = []

    def get(address, *_, **__):
        asked.append(address)
        if "/representanter?" in address:
            return json.dumps({"representanter_liste": people}).encode()
        return body if "publikasjonid" in address else json.dumps({"publikasjoner_liste": [{"id": f"inns-{n}", "tittel": f"Innst. {n} L (2019–2020)"} for n in (1, 2)]}).encode()

    manifest = run_recommendations(tmp_path, newest=2019, get=get, pause=0)
    records = [json.loads(line) for line in (tmp_path / "storting_recommendations.jsonl").read_text("utf-8").splitlines()]
    assert [[p["text"] for p in r["passages"]] for r in records] == [[said["member"], said["proposer"]]] * 2 and manifest["passages_that_name_a_person"] == 8
    [lists] = [a for a in asked if "/representanter?" in a]
    assert "stortingsperiodeid=2017-2021" in lists, "asked for once"
    people.clear()
    with pytest.raises(api.SourceError, match="2017-2021"):
        run_recommendations(tmp_path, newest=2019, get=get, pause=0)


@pytest.mark.parametrize("session, found", [("2000-2001", "1997-2001"), ("2001-2002", "2001-2005"), ("2024-2025", "2021-2025"), ("2025-2026", "2025-2029")])
def test_the_period_a_session_is_in(session, found):
    assert step.period(session) == found


def test_a_recommendation_listed_without_its_letter_is_known_from_the_list_of_cases(tmp_path, monkeypatch):
    """From 2009-2010 to 2015-2016 Stortinget's list of publications says "Innst. 302 (2012-2013)" of every recommendation."""
    monkeypatch.setattr("stortinget.__main__.FEWEST_RECOMMENDATIONS", 1)
    monkeypatch.setattr("stortinget.__main__.FIRST_RECOMMENDATIONS", 2012)
    asked = []
    publications = {"2012-2013": [{"id": f"inns-201213-00{n}", "tittel": f"Innst. {n} (2012-2013)"} for n in (1, 2, 3)], "2013-2014": [{"id": "inns-201314-002", "tittel": "Innst. 2 (2013-2014)"}],
                    "2014-2015": [{"id": "inns-201415-001l", "tittel": "Innst. 1 L (2014–2015)"}]}
    cases = {"2012-2013": [{"henvisning": "Prop. 5 L (2011-2012), Innst. 1 L (2012-2013), Lovvedtak 3 (2012-2013)"}, {"henvisning": "Dokument 8:2 S (2012-2013), Innst. 2 S (2012-2013)"}, {"henvisning": None}],
             "2013-2014": [{"henvisning": "Prop. 9 L (2012–2013), Innst. 3 L (2012–2013)"}]}   # a case can stand in the list of another session

    def get(address, *_, **__):
        asked.append(address)
        query = {k: v[0] for k, v in parse_qs(urlparse(address).query).items()}
        if "publikasjonid" in query:
            return NEW
        return json.dumps({"saker_liste": cases[query["sesjonid"]]} if "/saker?" in address else {"publikasjoner_liste": publications[query["sesjonid"]]}).encode()

    run = run_recommendations(tmp_path, newest=2014, get=get, pause=0)
    records = [json.loads(line) for line in (tmp_path / "storting_recommendations.jsonl").read_text("utf-8").splitlines()]
    assert run["ok"] and [r["publication_id"] for r in records] == ["inns-201415-001l", "inns-201213-001", "inns-201213-003"]
    assert (records[1]["kind"], records[1]["number"], records[1]["session"]) == ("innst", 1, "2012-2013")
    assert sum("/saker?" in a for a in asked) == 2, "the cases are asked for only where the letter is missing"
