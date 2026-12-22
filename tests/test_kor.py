"""Kommunalt rapporteringsregister (KOR): the connector, the table and the routes (issue #235). Duties and bodies here are made up. No network."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from test_portal_reader import NODE, run_reader
from test_publish import KOR_DUTIES, LAW, S1, S2, make_build

from kor import duties
from kor.__main__ import LICENCE_QUERY, NLOD, PUBLISHER, REGISTER_PAGE, SPARQL, UNIT, SourceError, run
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


def test_a_register_that_was_not_read_whole_stops_the_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(kor, "FEWEST_DUTIES", 40)
    with pytest.raises(BuildFailed, match="2 duties; at least 40"):
        make_build(tmp_path).write(tmp_path / "builds")


def test_a_licence_flag_the_records_do_not_carry_stops_the_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    for duty in KOR_DUTIES:
        monkeypatch.setitem(duty["provenance"], "licence_verified", False)
    with pytest.raises(BuildFailed, match="kor: the licence is marked verified only when"):
        make_build(tmp_path).write(tmp_path / "builds")


def test_the_build_script_reads_the_register_before_the_build():
    script = (ROOT / "scripts/netlify_build.sh").read_text("utf-8")
    assert script.index("-m kor duties") < script.index("kor-links\" \"$PACKS") < script.index("-m ogl_publish build")
