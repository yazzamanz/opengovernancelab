"""Norsk klimaservicesenter's climate profiles: the real answers of 24 December 2026, cut to a few kommuner and to the parts that are read."""

from __future__ import annotations

import copy
import http.client
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from kommune_outlook import climate, common

from node_script import run_node
from test_kommune_outlook import SHOWN
from test_rundskriv_comments_portal import needs_node

ANSWERS = json.loads((Path(__file__).parent / "fixtures/kommune_outlook/climate.json").read_text("utf-8"))


@pytest.fixture(autouse=True)
def few(monkeypatch):
    monkeypatch.setattr(common, "KOMMUNER", len(ANSWERS["list"]))


def read(answers=ANSWERS):
    return climate.read(lambda address: answers["list"] if address == climate.API else answers["profiles"][address.rsplit("/", 1)[1]])


def given(found, kommune):
    return {(r.measure.removeprefix("climate-"), r.period): r.text if r.value is None else r.value for r in found.rows if r.region_code == kommune}


def test_the_figures_are_those_on_the_kommunes_own_page():
    found = read()
    assert given(found, "4032") == {
        ("rain-allowance", climate.CENTURY): "30 eller 40 %", ("flood-allowance", climate.CENTURY): "20 eller 40 %",
        ("temperature", "2071-2100"): 3.0, ("precipitation", "2071-2100"): 11,
        ("heavy-rain-days", "1991-2020"): 10, ("heavy-rain-days", "2071-2100"): "12–16 dager per år",
        ("landslide", climate.CENTURY): "Flere jord- og flomskred som følge av mer regn, og flere sørpeskred, særlig i høyereliggende områder",
        ("drought", climate.CENTURY): "Tørkeperiodene kan bli lengre", ("snow-season", "2071-2100"): "1–3 måneder"}
    bergen, oslo = given(found, "4601"), given(found, "0301")
    assert (bergen["sea-level", "2100"], bergen["storm-surge-200", "2100"], bergen["storm-surge-upper", "2100"]) == (60, "210–230 cm", "270–290 cm")
    assert (oslo["sea-level", "2100"], oslo["sea-level-span", "2100"], oslo["storm-surge-200", "2100"]) == (30, "mellom 0 og 50 cm", "240 cm") and found.notes["sea_level_models_span"]["0301"] == "0–50 cm"
    assert given(found, "5610")["flood-allowance", climate.CENTURY] == "0, 20 eller 40 %"
    assert climate.NO_SNOW in {r.text for r in found.rows} and "Ingen endring i tørkeperioder" in {r.text for r in found.rows}


def test_only_the_coast_has_the_sea_and_the_checks_accept_it_all():
    found = read()
    assert {r.region_code for r in found.rows if r.measure == climate.SEA}.isdisjoint({"4032", "5610"})
    document = common.document(found, "2026-12-24T00:00:00Z")
    assert [f for f in document["failures"] if "no word of why" not in f] == []   # the few kommuner here are fewer than 300
    assert all(m.covers for m in found.measures if m.id in (climate.SEA, climate.SEA_SPAN, climate.SURGE_200, climate.SURGE_UPPER))
    assert not found.licence_verified


def test_each_figure_links_to_its_place_on_the_kommunes_page():
    urls = {(r.region_code, r.measure): r.url for r in read().rows}
    at = "https://klimaservicesenter.no/kss/klimaprofiler/kommune/"
    assert urls["5610", climate.FLOOD] == at + "karasjohka/flom" and urls["1508", climate.RAIN] == at + "alesund/overvann"
    assert urls["1515", climate.SEA] == at + "heroy-i-more-og-romsdal/havniva" and urls["1818", climate.SEA] == at + "heroy-i-nordland/havniva"
    assert urls["4032", climate.SLIDES] == at + "fyresdal"


@pytest.mark.parametrize(("old", "new"), [
    ("klimaprofil-v1", "klimaprofil-v2"), ("20 eller 40 %", "30 eller 50 %"), ("(2071–2100)", "(2041–2070)"),
    ("(17- og 83-persentiler)", "(5- og 95-persentiler)"), ("høyt utslippsscenario", "lavt utslippsscenario"), ("+50\u00a0cm", "+70\u00a0cm"), ("Minst 20 mm", "Minst 30 mm"), ("Økning i årlig nedbørmengde", "Økning i nedbør om vinteren"),
    ("Sikkerhetsklasse F2", "Sikkerhetsklasse F4"), ("Tørkeperiodene kan bli lengre.", "Noe annet"), ("Skisesongen forkortes med", "Skisesongen forlenges med"),
    ("3–24 timer", "3–48 timer"), ('"id": "landslide"', '"id": "slides"')])
def test_an_answer_that_has_changed_stops_the_run(old, new):
    whole = json.dumps(ANSWERS, ensure_ascii=False)
    assert old in whole
    with pytest.raises(common.SourceError):
        read(json.loads(whole.replace(old, new)))


def test_a_kommune_too_few_or_another_ones_profile_stops_the_run():
    fewer, wrong = copy.deepcopy(ANSWERS), copy.deepcopy(ANSWERS)
    fewer["list"].pop()
    wrong["profiles"]["4032"] = wrong["profiles"]["0301"]
    for answers in (fewer, wrong):
        with pytest.raises(common.SourceError):
            read(answers)


def test_what_the_states_guidelines_ask_bears_on_every_kommune():
    ties = [t for m in read().measures for t in m.ties]
    assert [(t.kind, t.document, t.section, t.answers) for t in ties] == [("law", "FOR-2024-12-20-3359", "kap5.3", ())] * 2


def test_a_source_that_fails_says_why_on_a_line_the_builds_log_keeps(tmp_path, monkeypatch, capsys):
    from kommune_outlook import __main__ as command

    def down():
        raise common.SourceError("no answer")

    monkeypatch.setattr(climate, "read", down)
    assert command.main(["climate", "--out", str(tmp_path)]) == 1
    assert capsys.readouterr().out == "[outlook] climate could not be read: SourceError: no answer\n" and not list(tmp_path.iterdir())


@needs_node
def test_the_page_says_what_to_plan_for_and_that_it_is_computed():
    found = read()
    measures = [{**vars(m), "ties": [{**vars(t), "document_title": "Retningslinjer", "document_short_title": None, "section_id": "s", "section_number": t.section} for t in m.ties]} for m in found.measures]
    outlook = lambda code: [{**m, "figures": f} for m in measures if (f := [vars(r) for r in found.rows if (r.region_code, r.measure) == (code, m["id"])])]  # noqa: E731
    parts = "".join((Path(__file__).resolve().parents[1] / "site/portal/src" / name).read_text("utf-8") for name in ("prepared.js", "climate.js"))
    code = SHOWN + "const day = d => d;" + parts + f"\nconsole.log(JSON.stringify([{json.dumps(outlook('4601'))}, {json.dumps(outlook('4032'))}, []].map(o => {{ const n = climateOf(o, 'Kommunen', [{{source: 'klimaservicesenter', retrieved_at: '2026-12-26'}}]); return n && flat(n); }})));"
    coast, inland, nothing = json.loads(run_node(code, check=True, timeout=30).stdout)
    assert "Mot slutten av århundret kan det bli 3 grader varmere i Kommunen, og falle 11 prosent mer nedbør i året." in inland and "Havet" not in inland.split("Alle klimatallene")[0]
    assert "Havet kan stige 60 centimeter fram mot 2100. To av tre beregninger ligger mellom 30 og 90 centimeter." in coast and "SSP3-7.0" in inland and "210–230 cm" in coast
    for text in (coast, inland):
        assert ", hentet 2026-12-26. De er" in text and "De er ikke målt" in text and "beregnet for høye utslipp" in text and "skal høye alternativer" in text and "[Ikke validert]" in text and "undefined" not in text
    assert nothing is None


def test_the_figures_are_kept_for_seven_days_and_used_with_their_date_when_the_source_is_down(tmp_path, monkeypatch, capsys):
    from kommune_outlook import __main__ as command

    asked, answer = [], read()
    monkeypatch.setattr(common, "failures", lambda found: [])   # the few kommuner here are fewer than the checks ask for
    monkeypatch.setattr(climate, "read", lambda: asked.append(1) or answer)
    monkeypatch.setenv("OGL_KEPT_DIR", str(tmp_path / "kept"))
    ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    out, store = tmp_path / "out", tmp_path / "kept/kommune_outlook/outlook_climate.json"
    written = lambda: json.loads((out / "outlook_climate.json").read_text("utf-8"))["retrieved_at"]  # noqa: E731

    command.run("climate", out, ago(6))
    command.run("climate", out)
    assert len(asked) == 1 and written()[:10] == ago(6)[:10] and "not asked" in capsys.readouterr().out
    held = json.loads(store.read_text("utf-8"))
    store.write_text(json.dumps({**held, "found": {**held["found"], "retrieved_at": ago(8)}}), "utf-8")

    def down():
        raise common.SourceError("no answer")

    monkeypatch.setattr(climate, "read", down)
    command.run("climate", out)
    assert written()[:10] == ago(8)[:10] and "could not be read, the figures fetched" in capsys.readouterr().out
    for damaged in ("{", json.dumps({**held, "rules": "other code"})):   # neither is used, and then the fault is the source's own
        store.write_text(damaged, "utf-8")
        with pytest.raises(common.SourceError):
            command.run("climate", out)
        assert not (out / "outlook_climate.json").exists()
    monkeypatch.setattr(climate, "read", lambda: asked.append(1) or answer)
    command.run("climate", out)
    assert len(asked) == 2 and written()[:10] == ago(0)[:10] and json.loads(store.read_text("utf-8"))["found"]["retrieved_at"] == written()
    monkeypatch.delenv("OGL_KEPT_DIR")
    command.run("climate", out)
    assert len(asked) == 3


def test_an_answer_that_breaks_off_half_way_does_not_take_the_sources_after_it_along(tmp_path, monkeypatch, capsys):
    """31 December 2026: the build's log named no source after dsb, and climate, hazard, public health and meetings were gone for every kommune."""
    from kommune_outlook import __main__ as command

    def broken():
        raise http.client.IncompleteRead(b"{")

    monkeypatch.delenv("OGL_KEPT_DIR", raising=False)
    monkeypatch.setattr(common, "failures", lambda found: [])
    monkeypatch.setattr(command, "SOURCES", ("hazard", "climate"))
    monkeypatch.setattr("kommune_outlook.hazard.read", broken)
    monkeypatch.setattr(climate, "read", lambda found=read(): found)
    assert command.main(["all", "--out", str(tmp_path)]) == 1
    assert "[outlook] hazard could not be read: IncompleteRead" in capsys.readouterr().out and [f.name for f in tmp_path.iterdir()] == ["outlook_climate.json"]


def test_an_answer_that_breaks_off_half_way_is_asked_for_again(monkeypatch):
    class Answer:
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def read(self): return next(answers)()

    def half():
        raise http.client.IncompleteRead(b"{")

    monkeypatch.setattr(common.time, "sleep", lambda _: None)
    monkeypatch.setattr(common.urllib.request, "urlopen", lambda *_, **__: Answer())
    answers = iter([half, lambda: b'{"a": 1}'])
    assert common.http_json("https://example.org/") == {"a": 1}
    answers = iter([half] * common.TRIES)
    with pytest.raises(common.SourceError, match="IncompleteRead"):
        common.http_json("https://example.org/")


def test_a_source_that_is_asked_every_time_keeps_its_last_answer_too(tmp_path, monkeypatch, capsys):
    from kommune_outlook import __main__ as command

    asked, answer = [], read()
    answer.source = "dsb"
    monkeypatch.setattr(common, "failures", lambda found: [])
    monkeypatch.setenv("OGL_KEPT_DIR", str(tmp_path / "kept"))
    monkeypatch.setattr("kommune_outlook.dsb.read", lambda: asked.append(1) or answer)
    command.run("dsb", tmp_path / "out", "2026-12-30T10:00:00Z")
    command.run("dsb", tmp_path / "out", "2026-12-31T10:00:00Z")
    assert len(asked) == 2

    def down():
        raise http.client.RemoteDisconnected("gone")

    monkeypatch.setattr("kommune_outlook.dsb.read", down)
    assert command.run("dsb", tmp_path / "out")["retrieved_at"] == "2026-12-31T10:00:00Z" and "the figures fetched 2026-12-31 are used" in capsys.readouterr().out
