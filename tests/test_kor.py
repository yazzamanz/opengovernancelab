"""Kommunalt rapporteringsregister (KOR): the connector, the table and the routes (issue #235). Duties and bodies here are made up. No network."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from test_portal_reader import NODE, run_reader
from test_publish import KOR_DUTIES, LAW, S1, S2, make_build

from kor import duties
from kor.__main__ import LICENCE_QUERY, NLOD, NotFound, PUBLISHER, REGISTER_PAGE, SPARQL, UNIT, SourceError, http_json, run
from ogl_publish import api as api_module
from ogl_publish.api import Api
from ogl_publish.build import BuildFailed
from ogl_publish.export import export
from ogl_publish.steps import kor
from ogl_publish.store import load

ROOT = Path(__file__).parents[1]
ENTRY = {"dataset": "https://example.org/kor", "publisher": PUBLISHER, "licence": NLOD}


def item(uuid: str = "u-1", **extra) -> dict:
    return {"uuid": uuid, "navn": "Oppgave over  prøving", "nummer": "RA-1", "virksomhet": {"organisasjonsnummer": "999999999"}, "formaal": "Statistikk om prøving.",
            "godkjenningsdato": "2026-01-07T08:06:31.796627+01:00",
            "lovhjemler": [{"tittel": "Lov om prøving", "dato": "LOV-2001-01-01-1", "henvisning": "§ 2",
                            "forskrifter": [{"tittel": "Forskrift om prøving", "dato": "FOR-2002-02-02-2", "henvisning": ""}]}],
            "maalgruppe": {"organisasjonsformer": [{"kode": "KOMM", "antall": 357}, {"kode": "FYLK", "antall": 0}]},
            "rapporteringstyper": {"periodisk": {"rapporteringshyppighet": 1.0, "tidsfrister": []}}, "rapporteringsomraader": [{"kode": "VANN", "beskrivelse": "Vann og avløp"}],
            "belastningsestimat": {"manuell": 0, "elektronisk": 10, "andelPapir": 0, "innsendelserPrAar": 357}, "nettadresser": ["https://example.org/skjema"], **extra}


def source(items: list, entries: list | Exception = (ENTRY,)):
    """What the three addresses answer."""
    def get(address: str) -> dict:
        if address == duties.API:
            return {"_embedded": {"rapporteringsplikter": items}}
        if address.startswith(UNIT):
            return {"navn": "EKSEMPELTILSYNET"}
        assert address.startswith(SPARQL)
        if isinstance(entries, Exception):
            raise entries
        return {"results": {"bindings": [{k: {"value": v} for k, v in entry.items()} for entry in entries]}}
    return get


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


# --- the connector -------------------------------------------------------------------------------------------

def test_a_duty_keeps_what_the_register_says_and_gives_one_link_per_basis(tmp_path: Path):
    manifest = run(tmp_path, source([item()]))
    assert manifest["ok"] and manifest["owners"] == {"EKSEMPELTILSYNET": 1} and manifest["approved_last"] == "2026-01-07"
    [duty], links = lines(tmp_path / "kor_duties.jsonl"), lines(tmp_path / "kor_legal_links.jsonl")
    assert (duty["id"], duty["name"], duty["owner"]["name"], duty["how_it_comes"], duty["areas"]) == ("kor:u-1", "Oppgave over prøving", "EKSEMPELTILSYNET", ["periodic"], ["Vann og avløp"])
    assert (duty["minutes_electronic"], duty["submissions_per_year"], duty["organisation_forms"]) == (10, 357, {"KOMM": 357, "FYLK": 0})
    assert {l["target_url"] for l in links} == {"https://lovdata.no/lov/2001-01-01-1/§2", "https://lovdata.no/forskrift/2002-02-02-2"}
    assert all(l["service_id"] == "kor:u-1" and l["predicate"] == duties.PREDICATE and l["type"] == "service_legal_link" for l in links)


@pytest.mark.parametrize("entries, verified, claimed", [
    ([ENTRY], True, "NLOD-2.0"),
    ([{**ENTRY, "publisher": "https://organization-catalog.fellesdatakatalog.digdir.no/organizations/1"}], False, None),   # another body's word for it
    ([{**ENTRY, "licence": "http://publications.europa.eu/resource/authority/licence/CC0"}], False, None),
    ([ENTRY, {**ENTRY, "licence": "http://publications.europa.eu/resource/authority/licence/CC0"}], False, None),            # two licences: not settled
    ([], False, None),
    (SourceError("no answer"), False, "NLOD-2.0"),
])
def test_the_licence_is_verified_only_by_the_publishers_own_statement_in_the_same_run(tmp_path: Path, entries, verified: bool, claimed: str | None):
    manifest = run(tmp_path, source([item()], entries))
    assert manifest["ok"] and (manifest["licence"]["verified"], manifest["licence"]["claimed"]) == (verified, claimed)
    assert kor.licence_of(tmp_path / "kor_duties.jsonl") == (claimed, verified)
    assert REGISTER_PAGE in LICENCE_QUERY


def test_records_that_do_not_agree_on_the_licence_are_not_verified(tmp_path: Path):
    rows = [{"provenance": {"licence": "NLOD-2.0", "licence_verified": True}}, {"provenance": {"licence": "NLOD-2.0", "licence_verified": False}}]
    (tmp_path / "x.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    assert kor.licence_of(tmp_path / "x.jsonl") == (None, False)


def test_an_answer_that_is_not_the_register_stops_the_run(tmp_path: Path):
    with pytest.raises(SourceError):
        run(tmp_path, lambda address: {"message": "down"})
    assert not list(tmp_path.iterdir())
    assert run(tmp_path, source([item(), {"uuid": "u-2"}]))["failures"] == ["duties_without_id_or_name"]


def without(number: str, error: Exception):
    """The source, where Enhetsregisteret fails for one body."""
    whole = source([item(), item("u-2", virksomhet={"organisasjonsnummer": "888888888"})])

    def get(address: str) -> dict:
        if address == UNIT + number:
            raise error
        return whole(address)
    return get


def test_a_body_enhetsregisteret_does_not_have_keeps_its_number_and_does_not_stop_the_run(tmp_path: Path):
    manifest = run(tmp_path, without("888888888", NotFound("HTTP 404")))
    assert manifest["ok"] and manifest["owners_not_found_in_enhetsregisteret"] == ["888888888"] and manifest["owners"] == {"EKSEMPELTILSYNET": 1, "888888888": 1}
    assert [(d["owner"]["id"], d["owner"]["name"]) for d in lines(tmp_path / "kor_duties.jsonl")] == [("999999999", "EKSEMPELTILSYNET"), ("888888888", None)]


def test_a_register_of_bodies_that_does_not_answer_stops_the_run(tmp_path: Path):
    with pytest.raises(SourceError):
        run(tmp_path, without("888888888", SourceError("HTTP 503")))
    assert not list(tmp_path.iterdir())


def test_what_is_not_an_organisation_number_is_not_asked_for(tmp_path: Path):
    whole, asked = source([item(), item("u-2", virksomhet={"organisasjonsnummer": "../roller?x=1"})]), []
    manifest = run(tmp_path, lambda address: asked.append(address) or whole(address))
    assert [a for a in asked if a.startswith(UNIT)] == [UNIT + "999999999"] and manifest["owners_not_found_in_enhetsregisteret"] == ["../roller?x=1"]


def test_there_is_a_pause_before_each_body(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    waited: list[float] = []
    monkeypatch.setattr("kor.__main__.time.sleep", waited.append)
    run(tmp_path, source([item(), item("u-2", virksomhet={"organisasjonsnummer": "888888888"})]), pause=0.2)
    assert waited == [0.2, 0.2]


def test_finding_no_body_at_all_and_a_duty_with_no_owner_are_failures(tmp_path: Path):
    whole = source([item()])
    def nobody(address: str) -> dict:
        if address.startswith(UNIT):
            raise NotFound("HTTP 404")
        return whole(address)
    assert run(tmp_path, nobody)["failures"] == ["no_owner_found_in_enhetsregisteret"]
    assert run(tmp_path, source([item(), item("u-2", virksomhet={})]))["failures"] == ["duties_without_an_owner"]


@pytest.mark.parametrize("code, error", [(404, NotFound), (410, NotFound), (503, SourceError)])
def test_only_not_found_is_read_as_not_there(monkeypatch: pytest.MonkeyPatch, code: int, error: type):
    def answer(request, timeout):
        raise urllib.error.HTTPError(request.full_url, code, "no", {}, None)
    monkeypatch.setattr("public_services.http.same_site_opener", lambda site: answer)
    monkeypatch.setattr("public_services.http.WAITS", ())
    monkeypatch.setattr("public_services.http.time.sleep", lambda seconds: None)
    with pytest.raises(SourceError) as raised:
        http_json("https://example.org/1")
    assert type(raised.value) is error


# --- the table and the routes --------------------------------------------------------------------------------

def test_a_basis_is_set_beside_the_drafts_and_one_outside_the_packs_is_not_called_repealed(tmp_path: Path):
    build = make_build(tmp_path)
    rows = {r["id"]: r for r in build.rows("kor_link")}
    section, law, old = rows["link:kor-1"], rows["link:kor-2"], rows["link:kor-3"]
    assert (section["to_id"], section["on_the_duty_list"], section["on_the_reporting_list"]) == (S2, True, False)
    assert (law["to_id"], law["on_the_duty_list"]) == (LAW, None)
    assert (old["to_id"], old["target_status"], old["to_document_id"]) == (None, "not_in_current_pack", "law:1992-12-04-126")
    assert build.notes["kor"]["sections_on_the_duty_list"] == 1 and build.notes["kor"]["by_status"] == {"current": 2, "not_in_current_pack": 1}


@pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")
def test_the_routes_and_the_static_reader_give_the_same(tmp_path: Path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    api = Api(database)
    export(database, tmp_path / "dist", ROOT / "site/portal")
    asked = [("/kor-duties", {"limit": 200}), ("/kor-duties", {"limit": 1}), ("/kor-duties", {"limit": 1, "after": "1"}), (f"/sections/{S2}/kor-duties", {}),
             (f"/sections/{S1}/kor-duties", {}), (f"/documents/{LAW}/kor-duties", {})]
    answers, _ = run_reader(tmp_path / "dist", asked)
    found = []
    for (route, params), answer in zip(asked, answers):
        status, theirs = api.answer("GET", "/v1" + route, "&".join(f"{k}={v}" for k, v in params.items()))
        assert status == 200 and answer["ok"], (route, answer, theirs)
        assert all(answer["body"].get(k) == theirs.get(k) for k in ("data", "page", "caveats", "caveats_nb", "provenance", "statements")), (route, params)
        assert api_module.KOR_FIGURES in theirs["caveats"] and "må ikke ganges" in " ".join(theirs["caveats_nb"])
        assert all(p["licence_verified"] is True for p in theirs["provenance"] if p["source"] == "brreg-kor")
        found.append([r["id"] for r in theirs["data"]])
    first, second = [d["id"] for d in KOR_DUTIES]
    assert found == [[first, second], [first], [second], [first], [], [first]]


def test_a_duty_whose_body_has_no_name_is_in_the_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setitem(KOR_DUTIES[1]["owner"], "name", None)
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    _, body = api.answer("GET", "/v1/kor-duties", "")
    assert [(d["owner_name"], d["owner_organisation_number"]) for d in body["data"]] == [("EKSEMPELTILSYNET", "999999999"), (None, "999999999")]
    assert api.manifest["notes"]["kor"]["owners_not_in_enhetsregisteret"] == ["999999999"]


def test_a_register_that_was_not_read_whole_stops_the_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(kor, "FEWEST_DUTIES", 40)
    with pytest.raises(BuildFailed, match="2 duties; at least 40"):
        make_build(tmp_path).write(tmp_path / "builds")


@pytest.mark.parametrize("verified", [True, False])
def test_the_flag_says_so_when_the_licence_was_not_read_and_the_attribution_warns_of_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verified: bool):
    """The command line sets the inputs; the build is stopped as soon as it has them."""
    from ogl_publish import __main__ as cli
    seen: list = []

    def stop(inputs):
        seen.extend(inputs)
        raise KeyboardInterrupt
    make_build(tmp_path)
    if not verified:
        for name in kor.INPUTS[:1]:
            text = (tmp_path / f"{name}.jsonl").read_text("utf-8")
            (tmp_path / f"{name}.jsonl").write_text(text.replace('"licence_verified": true', '"licence_verified": false'), "utf-8")
    monkeypatch.setattr(cli, "Build", stop)
    given = {"--corpus-graph": "graph.json", "--laws": "laws.tar.bz2", "--forskrifter": "regs.tar.bz2", "--duties": "duties.jsonl", "--kor-duties": "kor_duties.jsonl", "--kor-links": "kor_links.jsonl"}
    with pytest.raises(KeyboardInterrupt):
        cli.main(["build", *(part for option, name in given.items() for part in (option, str(tmp_path / name))), "--out", str(tmp_path / "builds")])
    of_kor = [i for i in seen if i.name in kor.INPUTS]
    assert len(of_kor) == 2 and all(i.licence_verified is verified and "isens" not in i.attribution for i in of_kor)


def test_a_licence_flag_the_records_do_not_carry_stops_the_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    for duty in KOR_DUTIES:
        monkeypatch.setitem(duty["provenance"], "licence_verified", False)
    with pytest.raises(BuildFailed, match="kor: the licence is marked verified only when"):
        make_build(tmp_path).write(tmp_path / "builds")


def test_the_build_script_reads_the_register_before_the_build():
    script = (ROOT / "scripts/netlify_build.sh").read_text("utf-8")
    assert script.index("-m kor duties") < script.index("kor-links\" \"$PACKS") < script.index("-m ogl_publish build")


def test_deadlines_content_and_the_registers_own_words_are_kept(tmp_path: Path):
    run(tmp_path, source([item(
        rapporteringstyper={"periodisk": {"rapporteringshyppighet": 4.0, "tidsfrister": [{"maaned": 4, "dag": 22}, {"maaned": 1, "dag": 22}], "beskrivelse": "Kvartalsvis"}},
        rapporteringsinnhold={"innhold": [{"kode": "OKONOMI", "beskrivelse": "Økonomi"}], "annetInnhold": "Data om prøving"}, vedleggskrav="Rapport",
        datakilde={"_embedded": {"datakilder": [{"dataeier": "Kommunen", "datasett": "Regnskap"}, {"dataeier": "Kommunen"}]}},
        medium={"kode": "ELEKTRONISK", "beskrivelse": "Elektronisk"}, nettadresser=["example.org/skjema"])]))
    (duty,) = lines(tmp_path / "kor_duties.jsonl")
    assert (duty["deadlines"], duty["timing_as_written"], duty["asks_for"], duty["asks_for_as_written"]) == (["01-22", "04-22"], "Kvartalsvis", ["Økonomi"], "Data om prøving")
    assert (duty["attachments_as_written"], duty["reuses"], duty["medium"]) == ("Rapport", ["Regnskap", "Kommunen"], "Elektronisk")
    assert duty["web_addresses"] == ["https://example.org/skjema"] and duty["register_page"].endswith("/oppslag/rapporteringsplikter/u-1")
