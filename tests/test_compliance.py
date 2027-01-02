"""The compliance log of a system and the report on it (issue #191): what a right record looks like, and that each wrong one is found."""

from __future__ import annotations

import copy
import json
from hashlib import sha256
from pathlib import Path

import pytest

from ogl_ontology.services import build_basis as bases
from ogl_ontology.services import compliance
from ogl_ontology.services.engines import calculate
from ogl_publish import buildbasis

SHIPPED = bases.bases_of(json.loads(line) for line in (Path(__file__).resolve().parents[1] / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines())
KINDERGARTEN, LICENCE = SHIPPED["service_type:redusert-foreldrebetaling-i-barnehage"], SHIPPED["service_type:skjenkebevilling"]
INTRODUCTION = SHIPPED["service_type:introduksjonsprogram"]


def whole(basis: dict) -> dict:
    """The basis as the exported file has it, with a stand-in for the text of each section it quotes."""
    places = sorted({(q["document_id"], q["section"]) for q in bases.quotes(basis)})
    return {"label": basis["service_type"], "basis": basis, "sections": [{"document_id": d, "number": n, "text_version": compliance.fingerprint(f"{d} {n}")} for d, n in places]}


def record_of(basis: dict, test: dict, day: str = "2027-01-15") -> dict:
    """A record a careful system would write for one test case: its rules are used, and the rest of the step does not apply."""
    versions = {(s["document_id"], s["number"]): s["text_version"] for s in whole(basis)["sections"]}
    documents = {s["id"]: bases.document_id(s["document"]) for s in basis["sources"] if s["kind"] in bases.LEGAL}
    step = next(s for s in basis["process"] if test["rules"][0] in s["rules"])
    stops = any(test["expect"].get(w) is False for w in compliance.STOPS)
    entries = []
    for rule in (r for r in basis["rules"] if r["id"] in {*step["rules"], *test["rules"]}):
        if rule["id"] not in test["rules"]:
            entries.append({"rule": rule["id"], "result": "not_relevant", "reason": "Gjelder ikke denne saken."})
            continue
        cited = [{**b, **({"text": versions[documents[b["source"]], b["section"]]} if b["source"] in documents else {})} for b in compliance.sources_of(basis, rule, day)]
        waits = compliance.for_a_person(test["expect"])
        entries.append({"rule": rule["id"], "result": "sent_to_person" if waits else "applied", "decided_by": rule["decided_by"], "basis": cited, "facts": ["opplysning"], "calculation": 0, "stopped": stops,
                        "evidence": {e: "2026-01-01" for e in rule["control"]["evidence"]}, **({"role": "saksbehandler", "reason": "Dokumentert."} if rule["decided_by"] == "person" else {})})
    return compliance.seal({"record_format": "1", "id": "SYNTETISK-SAK-1", "system": {"name": "Prøvesystemet", "version": "1"}, "service_type": basis["service_type"], "basis_version": compliance.fingerprint(basis),
                            "happened_on": day, "steps": [step["step"]], "rules": entries, "calculations": [{"kind": test["kind"], "given": test["given"], "result": test["expect"]}],
                            "facts": [{"name": "opplysning", "from": "Registeret", "fetched_on": "2027-01-14"}]}, None)


def test_of(basis: dict, rule: str) -> dict:
    return next(t for t in basis["tests"] if rule in t["rules"])


test_of.__test__ = False   # a helper, not a test


@pytest.mark.parametrize(("basis", "test"), [(b, t) for b in SHIPPED.values() for t in b["tests"]], ids=lambda v: v["service_type"][-3:] if "tests" in v else v["id"])
def test_a_careful_record_of_every_test_case_is_found_right(basis: dict, test: dict):
    assert compliance.check_record(whole(basis), record_of(basis, test)) == []


def _edit(change, reseal: bool = True, basis: dict = KINDERGARTEN, rule: str = "R05") -> list[dict]:
    record = copy.deepcopy(record_of(basis, test_of(basis, rule)))
    change(record)
    return compliance.check_record(whole(basis), compliance.seal(record, record.get("previous")) if reseal else record)


def used(record: dict) -> dict:
    return next(e for e in record["rules"] if e["result"] != "not_relevant")


def _late(record: dict) -> None:
    next(e for e in record["rules"] if e["rule"] == "R19")["evidence"]["done_on"] = "2027-03-01"


@pytest.mark.parametrize(("code", "found"), [
    ("altered", lambda: _edit(lambda r: r["calculations"][0].update(result={"per_month": [1.0], "handled_by": "system"}), reseal=False)),
    ("other_basis", lambda: _edit(lambda r: r.update(basis_version="0" * 64))),
    ("malformed", lambda: _edit(lambda r: r.pop("facts"))),
    ("malformed", lambda: _edit(lambda r: r.update(steps=[]))),
    ("malformed", lambda: _edit(lambda r: r.update(steps=["Noe helt annet"]))),
    ("personal_number", lambda: _edit(lambda r: r.update(id="Sak " + "1" * 11))),
    ("rule_left_out", lambda: _edit(lambda r: r["rules"].pop())),
    ("unknown_rule", lambda: _edit(lambda r: r["rules"].append({"rule": "R99", "result": "applied"}))),
    ("no_source", lambda: _edit(lambda r: used(r).update(basis=[]))),
    ("no_source", lambda: _edit(lambda r: used(r).update(basis=[{"source": "forvaltningsloven", "section": "29"}]))),
    ("not_in_force", lambda: _edit(lambda r: r["rules"].append({"rule": "R24", "result": "applied", "decided_by": "system", "basis": [{"source": "ny-forvaltningslov", "section": "13"}]}))),
    ("other_law_text", lambda: _edit(lambda r: used(r)["basis"][0].update(text="0" * 64))),
    ("wrong_sum", lambda: _edit(lambda r: r["calculations"][0].update(result={"per_month": [1.0], "handled_by": "system"}))),
    ("no_sum", lambda: _edit(lambda r: used(r).pop("calculation"))),
    ("no_sum", lambda: _edit(lambda r: r["calculations"][0].update(kind="finnes-ikke"))),
    ("system_judged", lambda: _edit(lambda r: next(e for e in r["rules"] if e["rule"] == "R09").update(decided_by="system", result="applied"), rule="R09")),
    ("no_role", lambda: _edit(lambda r: next(e for e in r["rules"] if e["rule"] == "R09").pop("role"), rule="R09")),
    ("no_reason", lambda: _edit(lambda r: next(e for e in r["rules"] if e["rule"] == "R09").pop("reason"), rule="R09")),
    ("no_reason", lambda: _edit(lambda r: next(e for e in r["rules"] if e["result"] == "not_relevant").pop("reason"))),
    ("no_evidence", lambda: _edit(lambda r: next(e for e in r["rules"] if e["rule"] == "R19").update(evidence={}), rule="R19")),
    ("fact_unexplained", lambda: _edit(lambda r: r["facts"][0].pop("from"))),
    ("fact_unexplained", lambda: _edit(lambda r: used(r).update(facts=["noe annet"]))),
    ("went_ahead", lambda: _edit(lambda r: used(r).update(stopped=False), basis=LICENCE, rule="R05")),
    ("too_late", lambda: _edit(_late, rule="R19")),
])
def test_each_kind_of_fault_is_found(code: str, found):
    assert code in {f["code"] for f in found()}


def test_every_finding_is_tried_above():
    marks = test_each_kind_of_fault_is_found.pytestmark[0].args[1]
    assert {code for code, _ in marks} | {"out_of_order"} == set(compliance.WHAT)


def test_a_system_that_finishes_a_case_the_rules_send_to_a_person_is_found():
    test = next(t for t in KINDERGARTEN["tests"] if t["expect"].get("handled_by") == "person" and "R05" not in t["rules"] and "R07" in t["rules"])
    record = record_of(KINDERGARTEN, test)
    next(e for e in record["rules"] if e["rule"] == "R07")["result"] = "applied"
    assert "system_judged" in {f["code"] for f in compliance.check_record(whole(KINDERGARTEN), compliance.seal(record, None))}


def test_an_answer_that_leaves_the_matter_to_a_person_is_not_the_systems_to_finish():
    test = next(t for t in INTRODUCTION["tests"] if t["kind"] == "benefit" and t["expect"].get("share") == "person_judges")
    record = record_of(INTRODUCTION, test)
    next(e for e in record["rules"] if e["rule"] == "R20")["result"] = "applied"
    assert "system_judged" in {f["code"] for f in compliance.check_record(whole(INTRODUCTION), compliance.seal(record, None))}


def test_a_law_counts_as_ground_only_from_the_day_it_applies():
    basis = copy.deepcopy(KINDERGARTEN)
    rule = next(r for r in basis["rules"] if any(b["source"] == "ny-forvaltningslov" for b in r["basis"]))
    named = lambda day: "ny-forvaltningslov" in {b["source"] for b in compliance.sources_of(basis, rule, day)}   # noqa: E731
    assert not named("2030-01-01")   # no day is set for it yet
    next(s for s in basis["sources"] if s["id"] == "ny-forvaltningslov")["in_force_from"] = "2028-01-01"
    assert not named("2027-12-31") and named("2028-01-01")


def test_whole_numbers_are_written_alike_in_every_language():
    assert compliance.fingerprint({"b": 1.0, "a": [2.5, "å"]}) == compliance.fingerprint({"a": [2.5, "å"], "b": 1})


def test_the_fingerprint_in_the_instructions_is_the_one_the_check_works_out():
    """Everyone who writes a log tries their code on this line, so it must be the same in any language: æ as it is, a decimal, and 37.0 as 37."""
    text = '{"navn":"Sæther","sum":147.62,"timer":37}'
    assert compliance.fingerprint(buildbasis.SIGNED) == sha256(text.encode()).hexdigest()


@pytest.mark.parametrize("basis", SHIPPED.values(), ids=SHIPPED)
def test_the_example_in_the_instructions_passes_the_check(basis: dict):
    data = {**whole(basis), "id": basis["service_type"], "basis_version": compliance.fingerprint(basis)}
    record = buildbasis.example_record(data)
    assert compliance.check_record(data, record) == []
    assert json.dumps(record, ensure_ascii=False, indent=1) in "\n".join(buildbasis._log(data))


def test_a_rule_can_point_to_several_calculations_and_each_is_checked():
    test = test_of(KINDERGARTEN, "R05")

    def check(calculation, second=None) -> set[str]:
        record = copy.deepcopy(record_of(KINDERGARTEN, test))
        record["calculations"].append({**copy.deepcopy(record["calculations"][0]), **(second or {})})
        used(record)["calculation"] = calculation
        return {f["code"] for f in compliance.check_record(whole(KINDERGARTEN), compliance.seal(record, None))}

    assert check([0, 1]) == set()
    assert check([0, 2]) == {"no_sum"} and check([]) == {"no_sum"}
    assert "no_sum" in check([0, 1], {"kind": "finnes-ikke"})
    assert "wrong_sum" in check([0, 1], {"result": {"per_month": [1.0]}})


def test_an_empty_list_is_an_answer_and_an_unknown_fact_is_one_only_when_the_calculation_says_so():
    test = next(t for t in INTRODUCTION["tests"] if t["kind"] == "before_plan" and t["expect"].get("stops") == [])
    record = record_of(INTRODUCTION, test)
    evidence = next(e for e in record["rules"] if e["rule"] == "R09")["evidence"]
    codes = lambda r: {f["code"] for f in compliance.check_record(whole(INTRODUCTION), compliance.seal(r, None))}   # noqa: E731
    evidence["stops"] = []
    assert codes(record) == set()
    evidence["stops"] = None   # the calculation has an answer, so this one is left out
    assert codes(record) == {"no_evidence"}
    unknown = record_of(INTRODUCTION, next(t for t in INTRODUCTION["tests"] if t["kind"] == "which_rules" and t["given"].get("arrived", "") is None))
    shown = next(e for e in unknown["rules"] if e["rule"] == "R01")["evidence"]
    shown["arrived"] = None
    assert codes(unknown) == set()
    shown["new_rules"] = None   # the calculation has an answer to this one
    assert codes(unknown) == {"no_evidence"}
    shown["new_rules"] = False
    del shown["arrived"]
    assert codes(unknown) == {"no_evidence"}


@pytest.mark.parametrize("word", compliance.STOPS)
def test_every_word_that_stops_a_step_is_an_answer_some_service_gives(word: str):
    assert any(word in t["expect"] for b in SHIPPED.values() for t in b["tests"])


@pytest.fixture
def log() -> list[dict]:
    first = record_of(KINDERGARTEN, test_of(KINDERGARTEN, "R05"))
    second = compliance.seal({**record_of(KINDERGARTEN, test_of(KINDERGARTEN, "R06")), "id": "SYNTETISK-SAK-2"}, first["hash"])
    return [first, second]


def test_the_report_counts_transactions_and_says_which_rules_were_never_used(log: list[dict]):
    system = compliance.report([whole(KINDERGARTEN)], log)["systems"][0]
    assert system["grades"] == {"shown": 2, "not_shown": 0, "breach": 0} and system["findings"] == {}
    use = {r["rule"]: r["used"] for r in system["rules"]}
    assert use["R06"] == 1 and use["R20"] == 0
    assert system["requirements"]["total"] == len(KINDERGARTEN["requirements"]) and all(r["tests"] or r["ask"] for r in system["rules"])


def test_a_rule_still_to_come_is_told_until_a_later_record_answers_it(log: list[dict]):
    first = copy.deepcopy(log[0])
    rule = next(e for e in first["rules"] if e["result"] == "not_relevant")
    rule.update(result="waiting", reason="Ikke gjort ennå.")
    first = compliance.seal(first, None)
    files = [whole(KINDERGARTEN)]
    open_ = compliance.report(files, [first])["systems"][0]
    assert open_["grades"] == {"shown": 1, "not_shown": 0, "breach": 0} and open_["waiting"] == [{"id": first["id"], "rule": rule["rule"]}]
    assert {r["rule"]: r["used"] for r in open_["rules"]}[rule["rule"]] == 0 and "Dette gjenstår" in compliance.as_html(compliance.report(files, [first]), files)
    unsaid = copy.deepcopy(first)
    next(e for e in unsaid["rules"] if e["result"] == "waiting").pop("reason")
    assert compliance.check_record(files[0], compliance.seal(unsaid, None))   # the reason is asked for
    later = lambda result: {"id": first["id"], "rules": [{"rule": rule["rule"], "result": result}]}   # noqa: E731
    assert compliance.still_waiting([first, later("not_relevant")]) and not compliance.still_waiting([first, later("applied")]) and not compliance.still_waiting([first, later("sent_to_person")])


def test_a_record_taken_out_of_the_log_is_seen(log: list[dict]):
    assert compliance.report([whole(KINDERGARTEN)], log[1:])["systems"][0]["findings"] == {"out_of_order": 1}


def test_the_page_says_it_is_no_proof_and_shows_no_figure_from_a_right_case(log: list[dict]):
    files = [whole(KINDERGARTEN)]
    page = compliance.as_html(compliance.report(files, log), files)
    assert "beviser ikke at loven er fulgt" in page and "ikke validert" in page and "2 av 2" in page and "<script" not in page
    assert "350000" not in page and "350 000" not in page


def test_the_command_fails_when_a_case_is_not_right(tmp_path, log: list[dict]):
    (tmp_path / "basis.json").write_text(json.dumps(whole(KINDERGARTEN)), "utf-8")
    call = [str(tmp_path / "log.jsonl"), "--basis", str(tmp_path / "basis.json"), "--html", str(tmp_path / "r.html"), "--json", str(tmp_path / "r.json")]
    (tmp_path / "log.jsonl").write_text("\n".join(map(json.dumps, log)), "utf-8")
    assert compliance.main(call) == 0 and json.loads((tmp_path / "r.json").read_text("utf-8"))["systems"]
    (tmp_path / "log.jsonl").write_text("\n".join(map(json.dumps, log[1:])), "utf-8")
    assert compliance.main(call) == 1


def test_our_own_code_is_what_the_sums_are_held_against():
    test = test_of(KINDERGARTEN, "R05")
    assert calculate(KINDERGARTEN, test["kind"], test["given"]) == test["expect"]
