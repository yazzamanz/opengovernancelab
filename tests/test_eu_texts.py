"""The EU's own texts beside the Norwegian law that links them, and what the EEA Joint Committee decided (issue #577): the step, the
routes and the plain files. No network. The words of the acts are short cuts from the acts themselves."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from ogl_publish import eunames, privacy
from ogl_publish.__main__ import EU_OFFICE
from ogl_publish.api import EU_TEXT_CAVEATS, Api
from ogl_publish.build import BuildFailed, Input
from ogl_publish.export import export
from ogl_publish.steps import eutexts
from ogl_publish.store import load

from test_portal_reader import ROOT, run_reader
from test_publish import LAW, REG, S1, get, make_build
from test_rundskriv_comments_portal import needs_node

R1 = "section:2002-02-02-2:paragraf-1"
CLP = ("Regulation (EC) No 1331/2008 of the European Parliament and of the Council of 16 December 2008 establishing a common authorisation procedure "
       "for food additives, food enzymes and food flavourings (Text with EEA relevance)")
HEALTH = ("Regulation (EU) 2016/429 of the European Parliament and of the Council of 9 March 2016 on transmissible animal diseases and amending and repealing "
          "certain acts in the area of animal health (‘Animal Health Law’) (Text with EEA relevance)")
WHEN = {"retrieved_at": "2026-12-24T17:00:00Z"}


def act_record(celex: str, title: str | None, kind: str = "regulation", articles=(), recitals=(), **more) -> dict:
    return {"id": f"celex:{celex}", "celex": celex, "document_url": eutexts._eur_lex(celex), "document_title": title, "kind": kind, "adopted": "2008-12-16", "in_force_in_eu": True,
            "end_of_validity": None, "eea_relevance": True, "eli": None, "consolidated": None, "text_read": bool(articles or recitals), "layout": "oj" if articles else None,
            "recitals": [{"number": str(n), "text": t} for n, t in enumerate(recitals, 1)],
            "articles": [{"number": str(n), "heading": "CHAPTER I", "title": title_, "text": t} for n, (title_, t) in enumerate(articles, 1)],
            "annexes": [], "parts_not_read": 0, "passages": [], "provenance": WHEN, **more}


def decision(celex: str, number: str | None, day: str, takes_in: list[tuple[str, str, str | None]], **more) -> dict:
    return {"id": f"celex:{celex}", "celex": celex, "document_url": eutexts._eur_lex(celex), "document_title": f"Decision of the EEA Joint Committee No {number}", "number": number,
            "decided": day, "in_force_from": day, "conditional": False, "annexes": ["II"], "takes_in": [{"celex": c, "as": how, "point": p} for c, how, p in takes_in],
            "text_read": True, "original_agreement": number is None, "passages": [], "provenance": WHEN, **more}


ACTS = [act_record("32008R1331", CLP, articles=[("Subject matter and scope", "1. This Regulation lays down a common procedure.\n2. It shall not apply to smoke flavourings."), ("Community list", "The list shall be public.")],
                   recitals=["The free movement of safe and wholesome food is an essential aspect of the internal market.", "The register gives Kari Nordmann, date of birth: 1 January 1970."],
                   consolidated="02008R1331-20210327", annexes=["ANNEX I"], parts_not_read=2),
        act_record("32016R0429", HEALTH, in_force_in_eu=False, end_of_validity="2026-01-01"),
        act_record("32011L0083", None, kind="directive", in_force_in_eu=None),
        act_record("39999R0001", CLP)]   # no document links it
DECISIONS = [decision("22011D0121", "121/2011", "2011-10-21", [("32008R1331", "amendment", "54zz"), ("32008R1331", "act", "54zzzz"), ("39999R0001", "act", "1")], conditional=True, in_force_from=None),
             decision("21994A0103(51)", None, "1992-05-02", [("32008R1331", "act", "1")], in_force_from="1995-05-01"),
             decision("22099D0001", "1/2099", "2099-01-01", [], text_read=False, conditional=None)]


def built(tmp: Path, acts=ACTS, decisions=DECISIONS):
    build = make_build(tmp)
    for name, records in ((eutexts.ACTS, acts), (eutexts.DECISIONS, decisions)):
        if records is None:
            continue
        path = tmp / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), "utf-8")
        build.input_sha256[name] = eutexts.records_sha256(path)
        build.inputs.append(Input(name=name, path=str(path), source="eurlex", licence=eutexts.LICENCE, licence_verified=True, attribution=EU_OFFICE, retrieved_at=eutexts.fetched_on(path),
                                  content_sha256=eutexts.records_sha256(path), sha256_covers=eutexts.COVERS))
    eutexts.run(build, {})
    return build


@pytest.fixture(autouse=True)
def few(monkeypatch):
    monkeypatch.setattr(eutexts, "FEWEST", dict.fromkeys(eutexts.INPUTS, 1))   # the bounds are for the sources whole


@pytest.fixture(scope="module")
def both(tmp_path_factory) -> tuple[Path, Api, Path]:
    tmp = tmp_path_factory.mktemp("eu")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(eutexts, "FEWEST", dict.fromkeys(eutexts.INPUTS, 1))
        database = load(built(tmp).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database), database


def test_only_acts_the_law_links_are_rows_and_a_star_leads_to_the_same_record(tmp_path):
    build = built(tmp_path)
    acts = {r["act"]: r for r in build.rows("eu_act")}
    assert sorted(acts) == ["32008r1331", "32011l0083", "32016r0429"]
    one = acts["32008r1331"]
    assert (one["designation_no"], one["eea_status"], one["eea_decisions"], one["articles"], one["recitals"]) == ("Forordning (EF) nr. 1331/2008", "taken_in", 2, 2, 2)
    assert one["subject"] == "establishing a common authorisation procedure for food additives, food enzymes and food flavourings"
    assert one["consolidated_url"].endswith("CELEX:02008R1331-20210327") and one["fetched_on"] == "2026-12-24"
    assert (acts["32016r0429"]["short_name"], acts["32016r0429"]["designation_no"], acts["32016r0429"]["eea_status"]) == ("Animal Health Law", "Forordning (EU) 2016/429", "no_decision_found")
    assert (acts["32011l0083"]["designation_no"], acts["32011l0083"]["subject"]) == (None, None)   # no title, so nothing is made up


def test_a_private_person_is_held_back_and_the_row_says_so(tmp_path):
    rows = built(tmp_path).rows("eu_act_text")
    assert [(r["part"], r["number"], r["withheld"]) for r in rows] == [("recital", "1", None), ("recital", "2", "private_persons"), ("article", "1", None), ("article", "2", None)]
    assert rows[1]["text"] is None and not any("Nordmann" in str(r) for r in rows)


def test_a_decision_that_names_an_act_twice_is_one_row_and_an_annex_of_the_agreement_is_told_apart(tmp_path):
    rows = {r["decision_celex"]: r for r in built(tmp_path).rows("eu_act_eea_decision")}
    assert set(rows) == {"22011D0121", "21994A0103(51)"}
    assert (rows["22011D0121"]["taken_in_as"], rows["22011D0121"]["point"], rows["22011D0121"]["conditional"], rows["22011D0121"]["original_agreement"]) == ("act", "54zz, 54zzzz", True, False)
    old = rows["21994A0103(51)"]
    assert old["original_agreement"] and old["number"] is None and old["in_force_from"] is None


def test_without_decisions_the_status_is_empty_and_never_not_found(tmp_path):
    build = built(tmp_path, decisions=None)
    assert {r["eea_status"] for r in build.rows("eu_act")} == {None} and "eu_act_eea_decision" not in build.tables
    build.write(tmp_path / "builds")


@pytest.mark.parametrize(("change", "words"), [
    (lambda r: r.append(dict(r[0])), "two rows have the key"), (lambda r: r[0].update(text_read=False), "has recitals or articles when its text was read"),
    (lambda r: r[0].update(document_url="https://example.org/x"), "the act's page at EUR-Lex"), (lambda r: r[0].update(kind="treaty"), "a kind the build knows"),
    (lambda r: r[0]["articles"][1].update(text=" "), "has its words"), (lambda r: r[0]["articles"][1].update(text="The list.\nDone at Brussels, 16 December 2008."), "those who signed")])
def test_a_fault_in_the_records_stops_the_build(tmp_path, change, words):
    records = json.loads(json.dumps(ACTS))
    change(records)
    with pytest.raises((BuildFailed, ValueError), match=words):
        built(tmp_path, acts=records).write(tmp_path / "builds")


def test_a_list_of_far_too_few_stops_the_build(tmp_path, monkeypatch):
    monkeypatch.setattr(eutexts, "FEWEST", {eutexts.ACTS: 500, eutexts.DECISIONS: 200})
    with pytest.raises(BuildFailed, match="at least 500"):
        built(tmp_path).write(tmp_path / "builds")


@pytest.mark.parametrize(("title", "celex", "number"), [
    ("Commission Implementing Regulation (EU) 2019/723 of 2 May 2019 laying down rules", "32019R0723", "Gjennomføringsforordning (EU) 2019/723"),
    ("Council Directive 93/13/EEC of 5 April 1993 on unfair terms in consumer contracts", "31993L0013", "Direktiv 93/13/EØF"),
    ("2010/227/: Commission Decision of 19 April 2010 on the European Databank", "32010D0227", None),
    ("Council Directive 93/13/EEC of 5 April 1993 on unfair terms in consumer contracts", "31993L0014", None)])   # another act's number
def test_the_number_is_made_only_from_a_title_that_has_the_acts_own(title, celex, number):
    assert eutexts.designation(title, celex) == number


@pytest.mark.parametrize(("title", "kind", "short"), [
    ("Regulation (EU) 2016/679 of 27 April 2016 on the protection of natural persons and repealing Directive 95/46/EC (General Data Protection Regulation) (Text with EEA relevance)", "regulation", "General Data Protection Regulation"),
    ("Regulation (EU) No 154/2012 of 15 February 2012 amending Regulation (EC) No 810/2009 establishing a Community Code on Visas (Visa Code)", "regulation", None),
    ("Commission Implementing Regulation (EU) 2016/165 of 5 February 2016 laying down technical information in accordance with Directive 2009/138/EC of the European Parliament and of the Council (Solvency II)", "regulation", None),
    ("Directive 2009/138/EC of 25 November 2009 on the taking-up and pursuit of the business of Insurance and Reinsurance (Solvency II) (recast)", "directive", "Solvency II")])
def test_a_name_in_the_title_is_the_acts_own_and_not_that_of_an_act_it_changes(title, kind, short):
    assert eutexts.names(title, kind)[0] == short


def test_the_routes_answer_with_names_status_and_text(both):
    _, api, _ = both
    rows = {r["act"]: r for r in get(api, f"/v1/documents/{REG}/eu-acts")["data"]}
    assert rows["32016r0429"]["short_name"] == "Animal Health Law" and rows["32016r0429"]["in_force_in_eu"] is False
    assert rows["12016e"]["parts"] == ["a288"] and rows["12016e"]["designation_no"] is None and rows["12016e"]["eea_status"] is None
    starred = get(api, f"/v1/sections/{S1}/eu-acts")
    assert starred["data"][0]["act"] == "32011l0083*" and starred["data"][0]["eea_status"] == "no_decision_found"
    assert "eurlex" in {p["source"] for p in starred["provenance"]}
    listed = get(api, "/v1/eu-acts", "relation=carries_out")["data"]
    assert [r["act"] for r in listed] == ["32008r1331", "32009l0103", "32020r0691"]
    assert listed[0]["adopted"] == "2008-12-16" and listed[1]["adopted"] is None and [r["documents_with_kommune_duties"] for r in listed] == [1, 1, 1]
    about = get(api, "/v1/eu-acts/32008r1331/about")
    assert (about["data"]["carried_out_by"], about["data"]["named_by"], about["data"]["annexes"]) == (1, 0, ["ANNEX I"])
    assert [d["decided"] for d in about["data"]["decisions"]] == ["1992-05-02", "2011-10-21"] and tuple(about["caveats"]) == EU_TEXT_CAVEATS
    assert all(nb != en and short != en and len(short.split()) <= 20 for en, nb, short in zip(about["caveats"], about["caveats_nb"], about["caveats_nb_short"]))
    assert get(api, "/v1/eu-acts/32011l0083%2A/about")["data"]["act"] == "32011l0083" and get(api, "/v1/eu-acts/32011l0083%2A/text")["data"] == []
    first = get(api, "/v1/eu-acts/32008r1331/text", "limit=3")
    rest = get(api, "/v1/eu-acts/32008r1331/text", f"limit=3&after={first['page']['next_after']}")
    assert [r["ordinal"] for r in first["data"] + rest["data"]] == [1, 2, 3, 4] and rest["page"]["next_after"] is None
    assert [r["title"] for r in get(api, "/v1/eu-acts/32008r1331/text", "part=article")["data"]] == ["Subject matter and scope", "Community list"]
    assert api.answer("GET", "/v1/eu-acts/32009l0103/about", "")[0] == 404 and api.answer("GET", "/v1/eu-acts/32008r1331/text", "part=annex")[0] == 400


ROUTES = [(f"/documents/{REG}/eu-acts", {"limit": 200}), (f"/documents/{REG}/eu-acts", {"limit": 200, "relation": "carries_out"}), (f"/documents/{LAW}/eu-acts", {"limit": 200}), (f"/sections/{S1}/eu-acts", {}),
          (f"/sections/{R1}/eu-acts", {}), ("/eu-acts", {"relation": "carries_out", "limit": 200}), ("/eu-acts", {"relation": "carries_out", "limit": 1}), ]
TEXTS = [("/eu-acts/32008r1331/about", {}), ("/eu-acts/32011l0083*/about", {}), ("/eu-acts/32008r1331/text", {"limit": 200}), ("/eu-acts/32008r1331/text", {"part": "article", "limit": 1}),
         ("/eu-acts/32011l0083*/text", {})]


def same(folder: Path, api: Api, requests: list) -> None:
    answers, _ = run_reader(folder, requests)
    for (route, params), answer in zip(requests, answers):
        assert answer["ok"], (route, answer)
        theirs = get(api, "/v1" + route.replace("*", "%2A"), "&".join(f"{k}={v}" for k, v in params.items()))
        for key in ("data", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements"):
            assert answer["body"][key] == theirs[key], (route, params, key)


@needs_node
def test_the_plain_files_answer_as_the_api_does(both):
    folder, api, _ = both
    same(folder, api, ROUTES + TEXTS)
    missing, _ = run_reader(folder, [("/eu-acts/32009l0103/about", {}), ("/eu-acts/39999r0009/text", {})])
    assert all(not a["ok"] and "ingen opplysninger" in a["error"] for a in missing)


@needs_node
def test_a_build_without_the_eu_texts_answers_with_the_names_empty(tmp_path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    folder, api = tmp_path / "dist", Api(database)
    same(folder, api, ROUTES)
    row = get(api, f"/v1/documents/{REG}/eu-acts")["data"][0]
    assert {row[k] for k in eunames.NAMES} == {None} and api.answer("GET", "/v1/eu-acts/32008r1331/about", "")[0] == 404
    assert not (folder / "data" / "eu_text").exists() and json.loads((folder / "data" / "build.json").read_text("utf-8"))["has_eu_texts"] is False
    assert not run_reader(folder, [("/eu-acts/32008r1331/about", {})])[0][0]["ok"]
    assert "eurlex" not in {p["source"] for p in get(api, f"/v1/documents/{REG}/eu-acts")["provenance"]}


@needs_node
def test_the_browser_finds_an_act_in_the_same_file(tmp_path):
    acts = ["32016r0679", "32019r0628*", "32004r0854r(01)", "31993l0013", "12016e", "E2006C0001"]
    source = (ROOT / "site" / "portal" / "reader.js").read_text("utf-8")
    lines = "\n".join(line for line in source.splitlines() if line.startswith(("const euBase", "const euShard")))
    script = tmp_path / "shard.js"
    script.write_text(lines + f"\nconsole.log(JSON.stringify({json.dumps(acts)}.map(a => [euBase(a), euShard(a)])));", "utf-8")
    done = subprocess.run(["node", str(script)], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [[eunames.base(a), eunames.shard(a)] for a in acts]


def test_the_name_of_an_act_is_the_only_field_that_needs_an_exception(both, monkeypatch):
    folder, api, _ = both
    assert privacy.folder_faults(folder) == [] and any(c["name"] == "short_name" for t in api.manifest["tables"] if t["table"] == "eu_act" for c in t["columns"])
    monkeypatch.setattr(privacy, "NAMED", {k: v for k, v in privacy.NAMED.items() if "eu_text" not in k[0]})
    assert privacy.folder_faults(folder) and all("short_name" in fault for fault in privacy.folder_faults(folder))


def test_the_files_hold_each_act_once_and_its_links_are_not_asked_every_week(both):
    folder, _, _ = both
    held = {act: path.name for path in (folder / "data" / "eu_text").iterdir() for act in json.loads(path.read_text("utf-8"))["acts"]}
    assert held == {act: eunames.shard(act) + ".json" for act in ("32008r1331", "32011l0083", "32016r0429")}
    assert "eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32008R1331" not in (folder / "data" / "outside_links.json").read_text("utf-8")
    kept = json.loads(next((folder / "data" / "doc").glob("*2002-02-02-2.json")).read_text("utf-8"))
    assert set(kept["eu_act_names"]) == {"32008r1331", "32016r0429"} and kept["eu_act_parts"][""] == {"12016e": ["a288"]}


def test_the_decisions_need_the_acts():
    from ogl_publish.__main__ import main
    assert main(["build", "--corpus-graph", "x", "--laws", "x", "--forskrifter", "x", "--eea-decisions", "x", "--out", "x"]) == 2
