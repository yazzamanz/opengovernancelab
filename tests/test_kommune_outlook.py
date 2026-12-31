"""What a kommune should see coming, in the build and on its page: an answer beside the sentence of law it is tied to (issue #636)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ogl_publish import api
from ogl_publish.build import OPEN_DOCUMENTS, Input, sha256_of
from ogl_publish.steps import kommuneoutlook as step
from ogl_publish.store import load, open_readonly

from node_script import run_node
from test_publish import make_build
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]


def measure(name: str, *ties: dict, **more) -> dict:
    return {"id": name, "topic": "preparedness", "label": name.title(), "asked": f"Har kommunen {name}?", "basis": "self_reported", "publisher": "Prøveorganet",
            "page": "https://example.no/undersokelse", "unit": None, "note": None, "covers": None, "ties": list(ties), **more}


def law(quote: str, *answers: str, section: str = "1") -> dict:
    return {"kind": "law", "quote": quote, "document": "LOV-2001-01-01-1", "section": section, "url": None, "answers": list(answers)}


ADVICE = {"kind": "advice", "quote": "Vi anbefaler et råd.", "document": None, "section": None, "url": "https://example.no/rad", "answers": ["Nei"]}
WHOLE = {
    "source": "prove", "retrieved_at": "2026-12-24T01:02:03Z", "ok": True, "failures": [],
    "licence": {"claimed": None, "verified": False, "evidence": "", "attribution": "Kilde: Prøveorganet"},
    "measures": [measure("plan", law("Loven skal sikre prøving.", "Nei")), measure("råd", ADVICE), measure("øvelse", law("Denne setningen står ikke i loven.", "Nei"))],
    "rows": [{"measure": m, "region_code": code, "period": "2026", **given} for m, code, given in (
        ("plan", "0301", {"text": "Nei"}), ("plan", "1820", {"text": "Ja"}), ("råd", "0301", {"text": "Nei"}), ("råd", "1820", {"mark": "Svarte ikke"}),
        ("øvelse", "0301", {"text": "Nei"}), ("øvelse", "1820", {"text": "Nei"}), ("plan", "9999", {"text": "Ja"}))],
}


def build_with(tmp: Path, whole: dict):
    build, path = make_build(tmp / "make"), tmp / "outlook_prove.json"
    path.write_text(json.dumps(whole), "utf-8")
    build.inputs.append(Input(name="kommune_outlook_prove", path=str(path), source="kommune-outlook-prove", licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution="Kilde: Prøveorganet"))
    build.input_sha256["kommune_outlook_prove"] = sha256_of(path)
    step.run(build, {})
    return build


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("outlook")
    build = build_with(tmp, WHOLE)
    return build, api.kommuner_of(open_readonly(load(build.write(tmp / "builds"), tmp / "served")))


def test_an_answer_stands_beside_the_sentence_and_the_count_of_the_same_answer(served):
    build, kommuner = served
    plan, council, _ = kommuner["0301"]["outlook"]
    assert plan["figures"] == [{"period": "2026", "value": None, "text": "Nei", "mark": None, "url": None}] and plan["answers"] == {"Ja": 1, "Nei": 1}
    assert [(t["section_id"], t["quote"], t["answers"], t["review_status"]) for t in plan["ties"]] == [("section:2001-01-01-1:paragraf-1", "Loven skal sikre prøving.", ["Nei"], "unreviewed")]
    assert council["ties"][0]["url"] == "https://example.no/rad"
    assert kommuner["1820"]["outlook"][1]["figures"][0]["mark"] == "Svarte ikke", "no answer is a mark"
    assert build.notes["kommune_outlook"]["kommuner_not_in_the_build"] == ["9999"]


def test_a_sentence_that_is_not_in_tonights_law_is_left_out_and_named(served):
    build, kommuner = served
    assert kommuner["0301"]["outlook"][2]["ties"] == []
    assert build.notes["kommune_outlook"]["sentences_not_in_tonights_law"] == ["øvelse: LOV-2001-01-01-1 § 1"]


def test_a_space_lovdata_leaves_before_a_comma_does_not_part_a_sentence_from_the_law():
    assert step.closed_up("bokstav a og § 28-1, samt") in step.closed_up("bestemt i\nbokstav a og § 28-1 , samt ved")


def test_a_row_with_two_answers_and_a_file_that_failed_stop_the_build(tmp_path: Path):
    rows = [{**r, "mark": "også et merke"} for r in WHOLE["rows"]]
    build = build_with(tmp_path, {**WHOLE, "rows": rows, "ok": False, "failures": ["noe"]})
    failed = [c["check"] for c in build.checks if not c["passed"]]
    assert len(failed) == 2 and all(name.startswith("kommune outlook") for name in failed)


def test_the_checksum_leaves_out_the_time_of_fetching(tmp_path: Path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(WHOLE), "utf-8")
    b.write_text(json.dumps({**WHOLE, "retrieved_at": "2026-12-25T00:00:00Z"}), "utf-8")
    assert step.records_sha256(a) == step.records_sha256(b)


def test_every_source_has_a_page_a_reader_can_open():
    for text in ((ROOT / "site/portal/src/core.js").read_text("utf-8"), (ROOT / "core/publish/ogl_publish/plainpages.py").read_text("utf-8")):
        assert all(f'"{name}", ' in text for name in step.SOURCES.values())


SHOWN = """
const el = (tag, attrs, ...children) => ({ tag, attrs, children }), link = (to, words) => words, outside = (to, words) => words + "<" + to + ">", enc = x => x, number = n => String(n);
const docName = (title, short) => short || title, sectionHead = n => "§ " + n, notReviewed = () => "[Ikke validert]";
const flat = n => n === null || n === undefined ? "" : Array.isArray(n) ? n.map(flat).join("") : typeof n === "object" ? flat(n.children) + "\\n" : String(n);
const said = (outlook, name) => { const n = preparednessOf(outlook, name); return n && flat(n); };
"""


@needs_node
def test_the_page_says_first_what_to_look_at_and_never_that_the_law_is_broken(served):
    _, kommuner = served
    part = (ROOT / "site/portal/src/prepared.js").read_text("utf-8")
    given = json.dumps({code: k["outlook"] for code, k in kommuner.items()})
    silent = json.dumps([{**m, "figures": [{**m["figures"][0], "text": None, "mark": "Svarte ikke"}]} for m in kommuner["0301"]["outlook"]])
    advised = [m for m in kommuner["0301"]["outlook"] if any(t["kind"] == "advice" and m["figures"][-1]["text"] in t["answers"] for t in m["ties"])]
    twice = json.dumps(advised[:1] * 2)
    code = (SHOWN + part + f"\nconst k = {given}; console.log(JSON.stringify([said(k['0301'], 'Oslo'), said(k['1820'], 'Alstahaug'), said({silent}, 'Oslo'), said([], 'Oslo'), said({twice}, 'Oslo')]));")
    out = run_node(code, check=True, timeout=30).stdout
    oslo, alstahaug, no_answer, nothing, only_advice = json.loads(out)
    assert "2 svar bør dere se nærmere på." in oslo and "Ett svar gjelder noe loven ber om, og ett gjelder råd fra DSB" in oslo
    assert re.search(r"§ 1 i .* sier: «Loven skal sikre prøving.»", oslo) and "1 av 2 kommuner svarte det samme" in oslo and oslo.index("[Ikke validert]") < oslo.index("§ 1 i")
    assert "Ingen av svarene fra Alstahaug" in alstahaug and "ikke bevis på at loven er brutt" in alstahaug and "Svarte ikke" in alstahaug
    assert "Oslo svarte ikke på" in no_answer and "Ingen av svarene" not in no_answer and nothing is None
    assert "Begge gjelder råd fra DSB." in only_advice
