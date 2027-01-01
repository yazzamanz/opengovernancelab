"""How people say they are doing, from SSB's survey of the quality of life (issue #1276). The fixture is six of SSB's own answers, read on 30 December 2026. No network."""

from __future__ import annotations

import json
import re
import sqlite3
from copy import deepcopy
from pathlib import Path

import pytest
from ogl_publish import api as api_module
from ogl_publish import qualityoflife as own
from ogl_publish.api import Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import ministries, modeltext
from ogl_publish.steps import qualityoflife as step
from ogl_publish.store import load
from public_services.http import SourceError
from ssb_pxweb import quality_of_life as connector

from test_bill_remarks import failed
from test_publish import get, make_build
from test_rundskriv_comments_portal import find, render, text

ROOT = Path(__file__).resolve().parents[1]
CUT = json.loads((ROOT / "tests" / "fixtures" / "quality_of_life_ssb.json").read_text("utf-8"))
AT = "2026-12-30T18:00:00Z"
TWO = {name: connector.DIVISIONS[name] for name in ("kjonn-alder", "okonomisk-status")}
AID, HOD = "Arbeids- og inkluderingsdepartementet", "Helse- og omsorgsdepartementet"
MADE = {"written_on": "2026-12-30", "generated_by": {"model": "Claude Opus", "version": "5.5"}, "review_status": "unreviewed"}
TIE = {"id": "quality-aid-okonomi", "kind": own.TIE, "ministry": AID, "measure": "okonomi", "groups": ["arbeidsledig", "arbeidsufor"],
       "why": "Departementet har ansvaret for trygdene og Nav.", **MADE}


def answers(changed=None):
    held = deepcopy(CUT["answers"])
    if changed:
        changed(held)

    def get(url):
        return held[url]
    return get


def records(get=None) -> list[dict]:
    return connector.read(AT, get or answers(), TWO)


def built(folder: Path, rows: list[dict], drafts: list[dict] | None = None):
    build = make_build(folder)
    path = folder / "state.jsonl"
    path.write_text("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows), "utf-8")
    build.inputs.append(Input(name=ministries.SSB, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve"))
    build.input_sha256[ministries.SSB] = sha256_of(path)
    if drafts is not None:
        lines = folder / "quality_drafts.jsonl"
        lines.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in drafts), "utf-8")
        build.inputs = [i for i in build.inputs if i.name != modeltext.INPUT]
        build.inputs.append(Input(name=modeltext.INPUT, path=str(lines), source="prøve", licence="Apache-2.0", licence_verified=False, attribution="Prøve"))
        build.input_sha256[modeltext.INPUT] = sha256_of(lines)
    step.run(build, {})
    return build


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    folder = tmp_path_factory.mktemp("quality")
    build = built(folder, records(), [TIE])
    assert failed(build) == [], failed(build)
    database = load(build.write(folder / "builds"), folder / "served")
    export(database, folder / "dist", ROOT / "site" / "portal")
    return folder / "dist", Api(database), database


# --- the connector -------------------------------------------------------------------------------------------------

def test_every_figure_is_ssbs_own_with_the_number_who_answered_and_its_table():
    found = {(r["measure"], r["group"], r["year"]): r for r in records()}
    life = found["livet", "hele", "2026"]
    assert (life["low"], life["mean"], life["answered"], life["table"]) == (24.3, 6.9, 16100, "13762")   # as SSB's own page shows them for 2026
    assert life["provenance"]["source_url"].startswith("https://data.ssb.no/api/pxwebapi/v2/tables/13762/data?")
    assert found["livet", "arbeidsledig", "2026"]["answered"] == 363 and found["ensomhet", "hele", "2026"]["low"] == 15.1
    assert {r["division"] for r in found.values()} == {"hele", "kjonn", "alder", "okonomisk-status"}


def test_a_cell_ssb_leaves_empty_stays_empty_with_ssbs_mark_and_is_never_zero():
    gone = next(r for r in records() if (r["measure"], r["group"], r["year"]) == ("optimisme", "alder-80-pluss", "2026"))
    assert (gone["low"], gone["mean"], gone["answered"]) == (None, None, None)
    assert gone["marks"] == {"low": "not_possible", "mean": "not_possible", "answered": "not_possible"}


def test_no_question_names_a_region_so_no_figure_is_for_a_kommune():
    for table, selection in connector.questions():
        assert not any("region" in v.lower() or "kommune" in v.lower() for v in selection), table
    assert len(connector.questions()) == 21


def test_ssb_without_the_whole_country_in_the_newest_year_gives_no_figures():
    def without(held):
        for url, dataset in held.items():
            if "/13762/" in url:
                dataset["value"] = [None] * len(dataset["value"][:-7]) + dataset["value"][-7:]   # the cells of 2026 for everyone are among them
                dataset["status"] = {}
    with pytest.raises(SourceError, match="no figure for the whole country"):
        records(answers(without))


# --- what the build keeps and works out ----------------------------------------------------------------------------

def test_the_margin_is_ours_and_says_how_it_was_reckoned():
    assert own.margin(24.3, 16100) == 0.7 and own.margin(54.5, 363) == 5.1 and own.margin(None, 100) is None and own.margin(20.0, None) is None
    same = own.compared({"low": 24.0, "answered": 16000}, {"low": 24.3, "answered": 16100})
    assert same["beyond_chance"] is False and same["points"] == 0.3 and same["reckoned"] == own.RECKONED
    assert own.compared({"low": 24.3, "answered": 16100}, {"low": 54.5, "answered": 363})["beyond_chance"] is True


def test_a_row_for_a_kommune_or_a_share_without_its_answers_is_refused(tmp_path):
    rows = records()
    kommune = {**rows[0], "id": "ssb:quality:livet:0301:2026", "group": "0301", "division": "hele"}
    unanswered = {**next(r for r in rows if r["low"] is not None), "answered": None}
    build = built(tmp_path, [kommune, unanswered, *rows[2:]])
    assert failed(build) == ["quality of life: every figure is a measure and group of SSB's survey, never a kommune, and a share has the number who answered"]


def test_a_tie_is_let_in_only_when_marked_and_its_reason_holds_no_figure(tmp_path):
    figure = {**TIE, "id": "quality-hod-livet", "ministry": HOD, "measure": "livet", "why": "Halvparten av de arbeidsledige er lite fornøyd: 54 prosent."}
    unknown = {**TIE, "id": "quality-x-livet", "ministry": "Stortinget", "measure": "livet"}
    build = built(tmp_path, records(), [TIE, figure, unknown])
    assert failed(build) == []
    [row] = build.rows(own.TIE)
    assert row["mark"] == "Forslag fra KI (Claude Opus 5.5, 2026-12-30). Ikke validert." and row["review_status"] == "unreviewed"
    assert {r["id"] for r in build.notes[own.TABLE]["refused"]} == {"quality-hod-livet", "quality-x-livet"}


def test_a_tie_without_its_mark_stops_the_build(tmp_path):
    build = built(tmp_path / "a", records(), [{**TIE, "review_status": "reviewed"}])
    assert f"{own.TIE}: every line names its model and version, its day and review_status unreviewed" in failed(build)


# --- what the pages are given --------------------------------------------------------------------------------------

def computed(node) -> list[dict]:
    """Every figure this project worked out, wherever it stands in an answer."""
    if isinstance(node, dict):
        return ([node] if "beyond_chance" in node else []) + [c for v in node.values() for c in computed(v)]
    return [c for v in node for c in computed(v)] if isinstance(node, list) else []


def test_the_country_has_every_measure_with_the_number_who_answered_and_a_reckoned_change(served):
    _, api, _ = served
    q = get(api, "/v1/country")["data"]["quality"]
    life = next(s for s in q["measures"] if s["measure"] == "livet")
    assert life["newest"] == {"year": 2026, "low": 24.3, "mean": 6.9, "answered": 16100, "margin": 0.7, "missing": []}
    assert life["table"] == "13762" and life["url"] == "https://www.ssb.no/statbank/table/13762" and life["since_first"]["from"] == 2020
    assert computed(q) and all(c["reckoned"] == own.RECKONED for c in computed(q))   # a figure we worked out never stands without saying so
    assert {g["group"] for g in q["differing"][0]["groups"]} >= {"arbeidsledig", "arbeidsufor"} and q["differing"][0]["measure"] == "livet" and all(g["against_whole"]["beyond_chance"] for d in q["differing"] for g in d["groups"])
    assert any("SSB weights" in c for c in get(api, "/v1/country")["caveats"])


def test_a_ministry_has_the_measures_ai_tied_to_it_beside_ssbs_figures(served):
    _, _, database = served
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        pages = api_module.ministry_pages(db)
    q = pages[AID]["quality"]
    [tie] = q["ties"]
    assert tie["mark"].startswith("Forslag fra KI") and tie["whole"]["group"] == "hele" and [g["group"] for g in tie["groups"]] == ["arbeidsledig", "arbeidsufor"]
    assert all(c["reckoned"] == own.RECKONED for c in computed(q)) and pages[HOD]["quality"] is None


def test_the_shared_table_has_a_row_for_each_measure_group_and_year_and_none_for_a_kommune(served):
    dist, _, _ = served
    shared = json.loads((dist / "data" / "quality_of_life.json").read_text("utf-8"))
    assert len(shared["rows"]) == len(records()) and shared["about"] == own.ABOUT
    assert all(r["table"] and r["url"] == "https://www.ssb.no/statbank/table/" + r["table"] for r in shared["rows"])
    assert {t["table"] for t in shared["tables"]} == {r["table"] for r in shared["rows"]} and all(t["read_on"] == "2026-12-30" and t["data_url"].startswith("https://data.ssb.no/") for t in shared["tables"])
    assert not any(re.fullmatch(r"\d{4}", r["group"]) for r in shared["rows"])


# --- the page ------------------------------------------------------------------------------------------------------

def test_the_country_part_says_what_is_fact_and_what_is_ours_and_names_its_limits(served):
    _, api, _ = served
    node = render("quality.countryPart", get(api, "/v1/country")["data"]["quality"])
    words = text(node).replace("\u00a0", " ")   # Norwegian numbers group thousands with a space that does not break
    assert "Fakta fra SSB" in words and "Regnet ut av oss" in words and "24,3 %" in words and "16 100" in words
    assert "Dette må du vite om tallene" in words and "SSB har ikke tall for hver kommune" in words and "SSB spør ikke folk som bor på institusjon." in words
    assert "https://www.ssb.no/statbank/table/13762" in [a["attrs"]["href"] for a in find(node, "a")]


def without_a_mean(node):
    """The same figures as SSB gives them for a question that has no mean from 0 to 10."""
    if isinstance(node, dict):
        return {k: (False if k == "has_mean" else without_a_mean(v)) for k, v in node.items()}
    return [without_a_mean(v) for v in node] if isinstance(node, list) else node


def test_every_table_has_as_many_headings_as_cells_also_for_a_question_without_a_mean(served):
    # Issue #1547: "Alle år" for a question without a mean had an empty heading too many, so «Antall svar» stood over nothing.
    _, api, _ = served
    quality = get(api, "/v1/country")["data"]["quality"]
    seen = set()
    for q in (quality, without_a_mean(quality)):
        for table in find(render("quality.countryPart", q), "table"):
            [head] = find(find(table, "thead")[0], "tr")
            heads = [text(th) for th in head["children"]]
            assert all(heads), heads
            for body in find(table, "tbody"):
                for row in find(body, "tr"):
                    assert len(row["children"]) == len(heads), (heads, text(row))
            seen.add(len(heads))
    assert {4, 5} <= seen   # the years of a question without a mean, and with one


def test_the_ministry_part_keeps_ais_proposal_in_its_box_and_ssbs_figures_outside(served):
    _, _, database = served
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        q = api_module.ministry_pages(db)[AID]["quality"]
    node = render("quality.ministryPart", q)
    [box] = [s for s in find(node, "section") if "ki" in s["attrs"].get("class", "").split()]
    assert "Forslag fra KI" in text(box) and "Ikke validert" in text(box) and TIE["why"] in text(box)
    assert not find(box, "table") and find(node, "table") and "Fakta fra SSB" in text(node)
    unmarked = {**q, "ties": [{**q["ties"][0], "review_status": "reviewed"}]}
    assert render("quality.ministryPart", unmarked) is None   # no proposal without its mark, and no figures chosen by it
