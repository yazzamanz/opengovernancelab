"""What circulars ask of a kommune, and whether the law asks for the same: the readings, the step, the routes, the export and
the page (issue #152). The readings in the repository are held to their form; the ones in the small build are made up."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ogl_publish import api as api_module
from ogl_publish import privacy
from ogl_publish.api import Api
from ogl_publish.build import PUBLIC_STATEMENTS, Input
from ogl_publish.export import export
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import circularrequirements as step
from ogl_publish.steps import modeltext
from ogl_publish.store import load

from test_portal_reader import ROOT, run_reader
from test_publish import LAW, S1, S2, get, make_build
from test_rundskriv_comments_portal import find, needs_node, render, text

DRAFTS = ROOT / "core" / "publish" / "drafts" / "circular_requirements.jsonl"
READINGS = step.readings(DRAFTS)
DAY = "2026-12-22"
FABLE, OPUS = {"model": "Claude", "version": "Fable 5.2"}, {"model": "Claude", "version": "Opus 5.6"}


def reading(number: int, stands: str, second: str | None = None, law: tuple[str, str] | None = None, about: str = S1, **more) -> dict:
    return {"id": f"h-2-14:{number}:1", "document": "h-2-14", "under": "2.1 Frister", "pdf_page": 3, "section_id": about, "quote": f"Kommunen skal gjøre ting nummer {number}.",
            "asks": f"Gjøre ting nummer {number}.", "strength": "skal", "stands_in": stands, "second_reading": second or stands, "law_section_id": law and law[0], "law_quote": law and law[1],
            "elsewhere": None, "difference": None if stands == "law" else "Rundskrivet setter en frist.", "settled_by": None, "raised_by_ks": None,
            "kind": step.KIND, "written_on": DAY, "generated_by": FABLE, "checked_by": OPUS, "review_status": "unreviewed", **more}


def built_with(tmp_path: Path, monkeypatch, records) -> object:
    monkeypatch.setattr(step, "FEWEST", 1)
    build, path = make_build(tmp_path), tmp_path / "readings.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), "utf-8")
    build.inputs.append(Input(name=step.INPUT, path=str(path), source="circulars_read", licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution="Kilde: prøve", retrieved_at=DAY))
    build.input_sha256[step.INPUT] = "0" * 64
    step.run(build, {})
    modeltext.guard(build, {})
    return build


def words_of(build, section: str) -> str:
    return " ".join(next(s for s in build.rows("section") if s["id"] == section)["text"].split()[:4])


@pytest.fixture
def records(tmp_path):
    law = (S1, words_of(make_build(tmp_path / "x"), S1))
    return [reading(1, "law", law=law), reading(2, "sharper", law=law), reading(3, "sharper", law=law, raised_by_ks={"code": "A3", "pdf_page": 95, "proposes": "remove"}),
            reading(4, "circular"), reading(5, "sharper", second="circular", law=law), reading(6, "elsewhere", about=S2, elsewhere="en annen lov")]


@pytest.mark.parametrize("more", [{"review_status": "reviewed"}, {"generated_by": None}, {"checked_by": FABLE}, {"checked_by": None}, {"written_on": "i går"}])
def test_a_line_that_is_not_marked_as_ai_stops_the_build(tmp_path, monkeypatch, records, more):
    build = built_with(tmp_path, monkeypatch, [*records, reading(9, "circular", **more)])
    assert any("names both models and its day" in c for c in failed(build)) and len(build.rows("circular_requirement")) == 6


def test_the_file_is_told_from_a_file_of_texts_by_its_lines(tmp_path):
    texts = tmp_path / "texts.jsonl"
    texts.write_text('\n{"id": "a", "kind": "answer"}\n', "utf-8")
    assert step.holds(DRAFTS) and not step.holds(texts)
    both = tmp_path / "both.jsonl"   # a file can hold other kinds of draft too
    both.write_text(texts.read_text("utf-8") + DRAFTS.read_text("utf-8"), "utf-8")
    assert step.holds(both) and step.readings(both) == READINGS
    assert not any(step.badly_marked(r) for r in READINGS)


@pytest.fixture
def site(tmp_path, monkeypatch, records):
    build = built_with(tmp_path, monkeypatch, records)
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    return tmp_path / "dist", Api(database)


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_the_pyramid_marks_guidance_that_ai_tied_as_unreviewed_and_names_the_models(site):
    dist, served = site
    for data in (get(served, "/v1/pyramid")["data"], json.loads((dist / "data" / "pyramid.json").read_text("utf-8"))):
        tied = [n for n in data["nodes"] if n.get("tied_by_ai")]
        assert len(tied) == 1 and tied[0]["unreviewed"] is True and (tied[0]["generated_by"], tied[0]["checked_by"], tied[0]["read_on"]) == (FABLE, OPUS, DAY)


# --- the readings in the repository ------------------------------------------------------------------------------


def test_every_reading_has_a_quote_a_place_and_an_answer_from_both_models():
    assert len(READINGS) >= step.FEWEST and len({r["id"] for r in READINGS}) == len(READINGS)
    assert step.READ_ON == max(r["written_on"] for r in READINGS)   # the day the provenance gives
    for r in READINGS:
        assert r["document"] in step.DOCUMENTS and r["section_id"].startswith("section:") and r["strength"] in step.STRENGTHS, r["id"]
        assert (r["pdf_page"] or 0) > 0 or r["page_url"].startswith(step.DOCUMENTS[r["document"]]["read_from"]) and re.search(r"#kapittel-|#KAPITTEL_\d|#paragraf-\d|#id-|#:~:text=[\w%]", r["page_url"]), r["id"]
        assert 4 <= len(r["quote"].split()) <= 70 and len(r["asks"].split()) <= 28, r["id"]
        assert r["stands_in"] in step.STANDS_IN and r["second_reading"] in step.STANDS_IN, r["id"]
        assert (r["stands_in"] in ("law", "sharper")) == bool(r["law_section_id"] and r["law_quote"]), r["id"]
        assert r["stands_in"] not in ("sharper", "circular") or r["difference"], r["id"]
        assert r.get("law_today") in step.LAW_TODAY and (r.get("law_today") in ("changed", "models_differ")) == bool(r.get("law_today_why")), r["id"]


def test_no_reading_says_that_a_requirement_is_unlawful():
    said = [r["id"] for r in READINGS if re.search(r"ulovlig krav|lovstridig|mangler hjemmel|uten hjemmel|ugyldig krav", " ".join((r["asks"], r["difference"] or "")), re.IGNORECASE)]
    assert said == []


def test_what_ks_has_raised_points_at_a_page_and_says_what_it_proposes():
    raised = [r["raised_by_ks"] for r in READINGS if r["raised_by_ks"]]
    assert len(raised) == 11 and {r["proposes"] for r in raised} == {"remove", "should_not_must", "name_the_basis"} and all(re.fullmatch(r"[ABC]\d", r["code"]) and r["pdf_page"] for r in raised)


# --- the step ----------------------------------------------------------------------------------------------------


def test_the_two_readers_must_agree_before_a_row_says_where_a_requirement_stands(tmp_path, monkeypatch, records):
    build = built_with(tmp_path, monkeypatch, records)
    rows = {r["id"].split(":")[1]: r for r in build.rows("circular_requirement")}
    assert {k: r["stands_in"] for k, r in rows.items()} == {"1": "law", "2": "sharper", "3": "sharper", "4": "circular", "5": "models_differ", "6": "elsewhere"} and failed(build) == []
    assert (rows["5"]["first_reading"], rows["5"]["second_reading"]) == ("sharper", "circular")
    assert all(r["review_status"] == "unreviewed" and r["generated_by"] == FABLE and r["checked_by"] == OPUS and "#page=3" in r["read_from"] for r in rows.values())
    assert build.notes["circular_requirements"]["the_two_models_agree"] == 5


def test_a_later_reading_decides_the_row_and_the_two_models_answers_stay(tmp_path, monkeypatch, records):
    law = {k: records[0][k] for k in ("law_section_id", "law_quote")}
    later = {"stands_in": "law", **law, "generated_by": OPUS, "read_on": "2026-12-25"}
    records += [reading(7, "sharper", law=(S1, "ord fra et sted leseren så først"), later_reading=later), reading(8, "sharper", second="circular", law=(law["law_section_id"], law["law_quote"]), later_reading=later)]
    build = built_with(tmp_path, monkeypatch, records)
    rows = {r["id"].split(":")[1]: r for r in build.rows("circular_requirement")}
    assert failed(build) == [] and [(rows[n]["stands_in"], rows[n]["first_reading"], rows[n]["second_reading"], rows[n]["difference"]) for n in "78"] == [("law", "sharper", "sharper", None), ("law", "sharper", "circular", None)]
    assert rows["7"]["law_quote"] == law["law_quote"] and rows["7"]["later_reading"] == {"stands_in": "law", "generated_by": OPUS, "read_on": "2026-12-25"} and rows["1"]["later_reading"] is None


@pytest.mark.parametrize("wrong", [{"generated_by": None}, {"read_on": None}, {"read_on": "2026-12-01"}, {"law_quote": None}, {"stands_in": "sharper"}])
def test_a_later_reading_without_its_model_its_day_or_the_laws_words_stops_the_build(tmp_path, monkeypatch, records, wrong):
    later = {"stands_in": "law", **{k: records[0][k] for k in ("law_section_id", "law_quote")}, "generated_by": OPUS, "read_on": "2026-12-25"}
    build = built_with(tmp_path, monkeypatch, [*records, reading(7, "circular", later_reading={**later, **wrong})])
    assert failed(build) == ["circular requirements: a later reading names its model and its day, and has the law's own words"]


def test_the_five_rows_read_again_keep_what_the_two_models_answered():
    again = {r["id"].split(":", 1)[1]: (r["stands_in"], r["second_reading"]) for r in READINGS if r.get("later_reading")}
    assert again == {"384:2": ("sharper", "sharper"), "504:1": ("sharper", "sharper"), "572:1": ("sharper", "sharper"), "605:1": ("sharper", "law"), "608:1": ("sharper", "law")}


@needs_node
def test_the_page_says_that_a_requirement_was_read_again_by_whom_and_what_was_answered_before(tmp_path, monkeypatch, records):
    later = {"stands_in": "law", **{k: records[0][k] for k in ("law_section_id", "law_quote")}, "generated_by": OPUS, "read_on": "2026-12-25"}
    build = built_with(tmp_path, monkeypatch, [reading(7, "sharper", law=(later["law_section_id"], later["law_quote"]), later_reading=later)])
    asked = get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), f"/v1/sections/{S1}/circular-requirements")
    assert asked["data"][0]["later_reading"]["generated_by"] == OPUS
    assert "Lest på nytt av Claude Opus 5.6 25.12.2026, mot mer av loven: står også i loven. Før det svarte første modell: går lenger enn loven, og andre modell: går lenger enn loven." in text(render("requirementsBlock", asked))


def test_a_requirement_is_left_out_when_the_law_has_got_other_words_or_the_section_is_gone(tmp_path, monkeypatch, records):
    records += [reading(7, "law", law=(S1, "ord som ikke står i loven lenger")), reading(8, "circular", about="section:1900-01-01-1:paragraf-1")]
    build = built_with(tmp_path, monkeypatch, records)
    assert len(build.rows("circular_requirement")) == 6 and failed(build) == []
    notes = build.notes["circular_requirements"]
    assert notes["left_out_since_the_law_has_other_words"] == ["h-2-14:7:1"] and notes["left_out_since_the_section_is_gone"] == ["h-2-14:8:1"]


def test_the_laws_words_are_known_with_and_without_the_marks_of_a_list():
    law = "Kommunen skal tilby\n1. tjenester, herunder:\na. hjelp i skoler og\nb. helsestasjon\n2. legevakt"
    assert step._says(law, "hjelp i skoler og helsestasjon") and step._says(law, "a. hjelp i skoler og b. helsestasjon") and not step._says(law, "hjelp i skoler og legevakt")


@pytest.mark.parametrize("bad, check", [
    (reading(9, "maybe"), "every reading and strength"), (reading(9, "sharper"), "the law's own words"), (reading(4, "circular"), "is there twice")])
def test_a_reading_that_is_not_whole_stops_the_build(tmp_path, monkeypatch, records, bad, check):
    assert any(check in c for c in failed(built_with(tmp_path, monkeypatch, [*records, bad])))


@pytest.mark.parametrize("more", [{"review_status": "reviewed"}, {"quote": ""}, {"generated_by": {"model": "Claude"}}, {"checked_by": FABLE}, {"read_from": "https://x"}])
def test_a_row_that_hides_who_read_it_is_known(tmp_path, monkeypatch, records, more):
    row = built_with(tmp_path, monkeypatch, records).rows("circular_requirement")[0]
    assert step.says_who_read_it(row) and not step.says_who_read_it({**row, **more})


def test_the_table_is_stopped_when_its_marks_were_not_checked_or_did_not_hold(tmp_path, monkeypatch, records):
    build = built_with(tmp_path / "a", monkeypatch, records)
    assert failed(build) == []
    build.checks[:] = [c for c in build.checks if c["check"] != step.MARKING]
    modeltext.guard(build, {})
    assert any("goes past the gate" in c for c in failed(build))
    monkeypatch.setattr(step, "says_who_read_it", lambda row: False)
    bad = failed(built_with(tmp_path / "b", monkeypatch, records))
    assert step.MARKING in bad and any("goes past the gate" in c for c in bad)


def test_a_requirement_from_a_web_page_leads_to_its_section_there_and_one_with_no_place_stops_the_build(tmp_path, monkeypatch, records):
    page = step.DOCUMENTS["hol-kommentarer-2026"]["read_from"] + "/formal-og-virkeomrade"
    web = reading(9, "circular", document="hol-kommentarer-2026", pdf_page=None, page_url=page + "#kapittel-1-paragraf-3")
    build = built_with(tmp_path / "a", monkeypatch, [*records, web])
    assert failed(build) == [] and next(r for r in build.rows("circular_requirement") if r["id"] == web["id"])["read_from"] == page + "#kapittel-1-paragraf-3"
    for address in (page, "https://example.no/#kapittel-1-paragraf-3"):
        assert any("its place in the document" in c for c in failed(built_with(tmp_path / address[-9:].strip("/#"), monkeypatch, [*records, {**web, "page_url": address}])))


# --- the routes and the export -----------------------------------------------------------------------------------


def test_the_section_gives_what_is_not_in_the_law_first_and_says_it_is_no_duty(site):
    body = get(site[1], f"/v1/sections/{S1}/circular-requirements")
    assert [r["id"].split(":")[1] for r in body["data"]] == ["4", "3", "2", "5", "1"]   # not in the law, then sharper with the one KS raised first
    assert "not a duty" in body["caveats"][0] and "ikke en plikt" in body["caveats_nb"][0] and body["statements"]["review_status"] == "unreviewed"
    assert body["data"][1]["raised_by_ks"]["url"].endswith("#page=95")


def test_the_law_counts_them_by_section(site):
    rows = get(site[1], f"/v1/documents/{LAW}/circular-requirements")["data"]
    assert [(r["section_id"], r["requirements"], r["law"], r["sharper"], r["circular"], r["models_differ"], r["elsewhere"], r["raised_by_ks"]) for r in rows] == [(S1, 5, 1, 2, 1, 1, 0, 1), (S2, 1, 0, 0, 0, 0, 1, 0)]


@needs_node
def test_the_pages_reader_gives_what_the_api_gives(site):
    folder, api = site
    requests = [(f"/sections/{S1}/circular-requirements", {}), (f"/sections/{S2}/circular-requirements", {}), (f"/documents/{LAW}/circular-requirements", {})]
    answers, outside = run_reader(folder, requests)
    assert outside == []
    for (route, _), answer in zip(requests, answers, strict=True):
        theirs = get(api, "/v1" + route)
        assert answer["ok"], answer
        assert {k: answer["body"][k] for k in ("data", "caveats", "caveats_nb", "provenance", "statements")} == {k: theirs[k] for k in ("data", "caveats", "caveats_nb", "provenance", "statements")}


@needs_node
def test_two_requirements_of_one_circular_read_on_different_days_keep_their_own_day(tmp_path, monkeypatch, records):
    """Found by the whole build when R-35 was brought up to today's edition: the export said the day once for the whole circular."""
    build = built_with(tmp_path, monkeypatch, [reading(1, "circular"), reading(2, "circular", written_on="2026-12-23")])
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    route = f"/sections/{S1}/circular-requirements"
    answers, _ = run_reader(tmp_path / "dist", [(route, {})])
    assert [r["read_on"] for r in answers[0]["body"]["data"]] == ["2026-12-22", "2026-12-23"] and answers[0]["body"]["data"] == get(Api(database), "/v1" + route)["data"]


def test_a_build_without_them_answers_404(tmp_path):
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    assert {api.answer("GET", f"/v1/{of}/circular-requirements", "")[0] for of in (f"sections/{S1}", f"documents/{LAW}")} == {404}


# --- the page ----------------------------------------------------------------------------------------------------


@needs_node
def test_the_page_keeps_the_three_voices_apart(site):
    said = render("requirementsBlock", get(site[1], f"/v1/sections/{S1}/circular-requirements"))
    words = text(said)
    assert "Krav til kommunen som står i rundskriv (5)" in words and "Ikke validert" in words and "ikke en plikt i lov eller forskrift" in words
    assert "2 krav går lenger enn lovens ord, ifølge KI. 1 krav fant KI ikke i loven. 1 krav står også i loven, ifølge KI. Om 1 krav er KI-modellene uenige. En KS-rapport ber om endring av 1 krav." in words
    assert "Claude Fable 5.2 leste dokumentet, og Claude Opus 5.6 vurderte hvert krav på nytt, sist 22.12.2026." in words and "fant vi" not in words   # rule 4: the models and the day, and whose finding it is
    assert "H-2/14 sier: Kommunen skal gjøre ting nummer 3." in words and "Loven sier: " in words and "KI om forskjellen: Rundskrivet setter en frist." in words and "Skrevet av KI" in words
    assert "Første modell: går lenger enn loven. Andre modell: ikke funnet i loven." in words and "Forslag fra KI" in words
    assert any(a["attrs"]["href"].startswith(step.KS_REPORT) for a in find(said, "a")) and "KS-rapport foreslår at kravet fjernes (punkt A3)" in words


def test_where_the_law_is_another_today_the_row_says_what_is_different(tmp_path, monkeypatch, records):
    """Circulars from 1996 and 2007 are still marked "Gyldig" at the ministry: the mark alone does not show that they fit the law of today."""
    more = [reading(7, "circular", law_today="changed", law_today_why="§ 35 lar nå kommunen merke selv."), reading(8, "circular", law_today="models_differ", law_today_why="Regelen er flyttet."), reading(9, "circular", law_today="holds")]
    build = built_with(tmp_path / "a", monkeypatch, [*records, *more])
    assert failed(build) == [] and build.notes["circular_requirements"]["the_law_is_another_today"] == 1
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    assert [r["law_changed"] for r in get(api, f"/v1/documents/{LAW}/circular-requirements")["data"]] == [1, 0]
    for n, bad in enumerate(({"law_today": "changed"}, {"law_today": "holds", "law_today_why": "Noe."}, {"law_today": "gone"})):
        assert any("what is different" in c for c in failed(built_with(tmp_path / f"b{n}", monkeypatch, [*records, reading(7, "circular", **bad)])))


@needs_node
def test_the_page_says_where_the_law_is_another_today_and_whose_reading_it_is(tmp_path, monkeypatch, records):
    more = [reading(7, "elsewhere", elsewhere="en lov", law_today="changed", law_today_why="§ 35 lar nå kommunen merke selv."), reading(8, "circular", law_today="models_differ", law_today_why="Regelen er flyttet.")]
    api = Api(load(built_with(tmp_path, monkeypatch, [*records, *more]).write(tmp_path / "builds"), tmp_path / "served"))
    said = render("requirementsBlock", get(api, f"/v1/sections/{S1}/circular-requirements"))
    words = text(said)
    assert next(d for d in find(said, "details") if text(d).startswith("Bygger på en annen lov"))["attrs"].get("open") is not None   # never folded away
    assert "For 1 krav sier loven noe annet i dag enn det rundskrivet bygger på, ifølge KI." in words and "Loven sier noe annet i dag, ifølge KI § 35 lar nå kommunen merke selv." in words
    assert "KI-modellene er uenige om loven fortsatt sier det rundskrivet bygger på. Den ene skriver: Regelen er flyttet." in words
    assert "For 1 krav sier loven noe annet i dag" in text(render("askedSections", get(api, f"/v1/documents/{LAW}/circular-requirements")))
    untold = text(render("requirementsBlock", get(Api(load(built_with(tmp_path / "x", monkeypatch, records).write(tmp_path / "x" / "builds"), tmp_path / "x" / "served")), f"/v1/sections/{S1}/circular-requirements")))
    assert "noe annet i dag" not in untold


@needs_node
def test_an_older_edition_and_the_copy_it_was_read_in_are_named_where_the_quote_stands(tmp_path, monkeypatch, records):
    """The owner, 23 Dec 2026: read all external sources. A copy published by somebody else is then named, with its edition."""
    old = {**step.DOCUMENTS["r35-2026"], "edition": "2020-07-01", "edition_is": "older", "read_from": "https://pvi.no/r35.pdf"}
    monkeypatch.setattr(step, "DOCUMENTS", {**step.DOCUMENTS, "r35-2020": old})
    build = built_with(tmp_path, monkeypatch, [reading(1, "circular", document="r35-2020"), reading(2, "circular")])
    said = render("requirementsBlock", get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), f"/v1/sections/{S1}/circular-requirements"))
    words, links = text(said), [a["attrs"]["href"] for a in find(said, "a")]
    assert "R35-00 (utgaven fra 2020) sier: " in words and "H-2/14 sier: " in words
    assert "Dette er en eldre utgave enn den som gjelder. Kravene kan være endret. Vi leste en kopi på pvi.no." in words and "Vi leste en kopi på rodoy.kommune.no." in words
    assert {old["read_from"], old["read_from"] + "#page=3", old["publisher_url"]} <= set(links)


@needs_node
def test_a_page_a_person_saved_says_what_ai_read_in_the_file_and_what_in_an_older_edition(tmp_path, monkeypatch, records):
    """QA on PR 561: a requirement read before the page was saved must not be said to be read from the saved file."""
    of, place = step.DOCUMENTS["r35-2026"], step.DOCUMENTS["r35-2026"]["read_from"] + "#KAPITTEL_5-1-2-4"
    r35 = {"document": "r35-2026", "pdf_page": None, "page_url": place}
    build = built_with(tmp_path, monkeypatch, [reading(1, "circular", **r35), reading(2, "circular", **r35), reading(3, "circular", written_on=of["saved_on"], **r35)])
    assert [r["models_read_edition"] for r in build.rows("circular_requirement")] == ["2020-07-01", "2020-07-01", None] and failed(build) == []
    body = get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), f"/v1/sections/{S1}/circular-requirements")
    said = render("requirementsBlock", body)
    words, links = text(said), [a["attrs"]["href"] for a in find(said, "a")]
    assert "utgaven fra 8.12.2026. Et menneske lagret nettsiden 23.12.2026. KI leste 1 krav i den lagrede filen. KI leste 2 krav i utgaven fra 1.7.2020, i en kopi på pvi.no" in words
    assert "Et program fant de samme ordene i den lagrede filen." in words and words.count("KI leste kravet i utgaven fra 2020.") == 2
    assert {place, of["read_before_in"]["url"]} <= set(links)
    only_new = text(render("requirementsBlock", {**body, "data": [r for r in body["data"] if not r["models_read_edition"]]}))
    assert "KI leste 1 krav i den lagrede filen." in only_new and "1.7.2020" not in only_new and "KI leste kravet i utgaven fra 2020." not in only_new
    only_old = text(render("requirementsBlock", {**body, "data": [r for r in body["data"] if r["models_read_edition"]]}))
    assert "KI leste 2 krav i utgaven fra 1.7.2020" in only_old and "krav i den lagrede filen" not in only_old


def test_no_reading_points_at_a_number_only_the_readers_had():
    """The models read files with numbered paragraphs; a reader of the portal has no such numbers."""
    assert [r["id"] for r in READINGS if re.search(r"avsnitt \d|lovfil", " ".join((r["asks"], r["difference"] or "", r["elsewhere"] or "")))] == []


@needs_node
def test_the_laws_page_puts_the_sections_with_most_beyond_the_law_first(site):
    body = get(site[1], f"/v1/documents/{LAW}/circular-requirements")
    words = text(render("askedSections", body))
    assert "stiller 6 krav under 2 paragrafer her. 2 går lenger enn lovens ord ifølge KI, 1 fant KI ikke i loven, 1 står ifølge KI også i loven, 1 bygger ifølge KI på en annen lov eller forskrift, og om 1 er KI-modellene uenige." in words and "5 krav, 3 ut over lovens ord ifølge KI" in words
    assert "Claude Fable 5.2 leste dokumentet, og Claude Opus 5.6 vurderte hvert krav på nytt, sist 22.12.2026." in words and "slik KI leser dem, står først" in words   # rule 4: the models and the day
    assert "ikke plikter i lov" in words
    # A kind there are none of is left out, and what stands still adds up (#766).
    none = dict.fromkeys(("sharper", "circular", "law", "elsewhere", "models_differ"), 0)
    few = text(render("askedSections", {**body, "data": [{**body["data"][0], **none, "requirements": 6, "sharper": 4, "law": 2}]}))
    assert "her. 4 går lenger enn lovens ord ifølge KI, og 2 står ifølge KI også i loven." in few
    one = text(render("askedSections", {**body, "data": [{**body["data"][0], **none, "requirements": 1, "models_differ": 1}]}))
    assert "her. Om 1 er KI-modellene uenige." in one


def test_the_section_page_has_the_requirements_apart_from_the_duties():
    page = portal_page(ROOT / "site" / "portal")
    assert page.index("commented ? commentsBlock(commented)") < page.index("requirementsBlock(asked)") < page.index("rulingsBlock(rulings)") < page.index('id: "liste-plikt"')
    assert page.count('"/circular-requirements")') == page.count('"/circular-requirements").catch(notThere)') == 3 and '"circular-requirements", "bill-remarks"].map(of => api("/sections/" + enc(id) + "/" + of).catch(notThere)' in page   # a failed fetch is never "not there" (issue #449): the law's page, and the window in the pyramid for a law and for a circular (issue #711)
    around = page[page.index("  const around = ["):page.index("  const jumpTo = ")]
    assert 'target: "liste-rundskrivkrav", mark: notReviewed' in around and "funnet av KI" in around   # the overview at the top leads down to them
    assert page.count("circularsOf(asked));") == 2   # the line of sources under the heading, for a section and for a law, names them
    assert '["circulars_read", "Rundskriv og veiledere' in page and "Fable 5.2" in api_module.FOUND_BY_TWO_MODELS["method"].replace("_", " ").replace("fable 5 2", "Fable 5.2")


def test_no_documents_name_is_one_the_privacy_check_takes_for_a_field_about_a_person():
    """The names are keys in the export and in the build's notes, where the check reads every key as a field."""
    assert not [d for d in step.DOCUMENTS if privacy._TRAIT.search(privacy._spaced(d)) or privacy._PERSON.search(privacy._spaced(d))]
