"""The method under test: which consultation a dated statement points to. Titles and ids are made up."""
from ogl_ontology.lawchain.consultation_dates import match_proposition, match_statement

INDEX = [
    {"page_id": "1", "sent": "2024-10-09", "deadline": "2024-12-15", "title": "Høring - endringer i universitetsloven"},
    {"page_id": "2", "sent": "2024-10-10", "deadline": "2024-12-15", "title": "Høring - nasjonalt studentombud i fagskoleloven"},
    {"page_id": "3", "sent": "2024-10-09", "deadline": "2025-01-09", "title": "Høring - frivillig retting av skatt"},
    {"page_id": "4", "sent": "2024-11-22", "deadline": "2025-01-10", "title": "Høring - stønad til tilbakevending"},
    {"page_id": "5", "sent": None, "deadline": None, "title": "Høring uten dato"},
]


def st(sent, deadline=None, passage=""):
    return {"sent_as_written": sent, "deadline_as_written": deadline, "passage": passage, "chapter": 2}


def test_deadline_and_sending_date_choose_one():
    got = match_statement(st("2024-10-09", "2025-01-09"), INDEX)
    assert (got["page_id"], got["rule"], got["days_between_stated_and_index"]) == ("3", "deadline_and_sending_date", 0)


def test_the_index_date_may_be_days_from_the_stated_one_when_the_deadline_agrees():
    assert match_statement(st("2024-11-30", "2025-01-10"), INDEX)["page_id"] == "4"
    assert match_statement(st("2024-12-05", "2025-01-10"), INDEX) is None


def test_same_deadline_twice_the_nearer_sending_date_wins():
    assert match_statement(st("2024-10-08", "2024-12-15"), INDEX)["page_id"] == "1"


def test_same_deadline_and_both_near_the_title_decides():
    got = match_statement(st("2024-10-09", "2024-12-15", "sendte på høring forslag om nasjonalt studentombud"), INDEX)
    assert (got["page_id"], got["rule"]) == ("2", "deadline_sending_date_and_title")
    assert match_statement(st("2024-10-09", "2024-12-15", "sendte et forslag på høring"), INDEX) is None


def test_without_a_deadline_a_shared_word_is_needed():
    assert match_statement(st("2024-10-09", None, "forslag om frivillig retting"), INDEX)["rule"] == "sending_date_and_title"
    assert match_statement(st("2024-10-09", None, "forslag om klimakvoter"), INDEX) is None
    assert match_statement(st("2024-11-22", None, "forslag om klimakvoter"), INDEX) is None  # one candidate, no shared word


def test_the_proposition_title_counts_as_words():
    assert match_statement(st("2024-11-22"), INDEX, "Endringer i utlendingsloven (stønad til tilbakevending)")["page_id"] == "4"


def test_common_words_do_not_decide():
    assert match_statement(st("2024-11-22", None, "departementet sendte forslag til endringer på høring"), INDEX) is None


def test_a_proposition_gets_each_page_once():
    record = {"statements": [st("2024-10-09", "2025-01-09"), st("2024-10-09", "2025-01-09"), st("2024-11-30", "2025-01-10"), st(None)]}
    assert [m["page_id"] for m in match_proposition(record, INDEX)] == ["3", "4"]


def test_the_count_script_counts_right_wrong_and_missed(tmp_path):
    import importlib.util
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "core" / "ontology" / "lab" / "run_consultation_date_test.py"
    spec = importlib.util.spec_from_file_location("run_consultation_date_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / "consultations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in INDEX))
    (tmp_path / "proposition_consultation_statements.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [
        {"cases": ["stortinget:sak:10"], "statements": [st("2024-10-09", "2025-01-09"), st("2024-11-30", "2025-01-10")]},
        {"cases": ["stortinget:sak:11"], "statements": []}]))
    label = {"consultation_pages": [], "mentioned_but_not_the_basis": [], "report_apart": False, "label": "x", "title": None}
    (tmp_path / "labels.json").write_text(json.dumps({"labels": [
        {**label, "n": 1, "case_id": 10, "proposition": "Prop. 1 L (2024-2025)", "readers": 2,
         "consultation_pages": [{"page_id": "3"}, {"page_id": "1"}], "mentioned_but_not_the_basis": [{"page_id": "4"}]},
        {**label, "n": 2, "case_id": 11, "proposition": "Prop. 2 L (2024–2025)", "readers": 1}]}))
    assert module.main(["--statements", str(tmp_path / "proposition_consultation_statements.jsonl"), "--index",
                        str(tmp_path / "consultations.jsonl"), "--labels", str(tmp_path / "labels.json"), "--out", str(tmp_path)]) == 0
    report = json.loads((tmp_path / "consultation_date_test.json").read_text())
    two = report["by_group"]["two_readers"]
    assert (two["right"], two["wrong"], two["missed"], two["wrong_but_referred_to_in_the_text"]) == (1, 1, 1, 1)
    assert two["precision"] == 0.5 and two["recall"] == 0.5 and two["precision_range"][0] < 0.5 < two["precision_range"][1]
    assert report["by_group"]["one_reader"]["propositions_with_exactly_the_label"] == 1
    assert set(report["by_session"]) == {"2024-2025"}
    assert "link" not in {r.get("type") for r in report["propositions"]}
    limits = " ".join(report["limits"])
    assert "fresh sample" in limits and "author of the method" in limits and "no variant was tried" in limits


def test_the_range_is_wide_for_few_cases():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "core" / "ontology" / "lab" / "run_consultation_date_test.py"
    spec = importlib.util.spec_from_file_location("run_consultation_date_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.interval(0, 0) is None and module.interval(2, 2) == [0.342, 1.0] and module.interval(31, 38) == [0.666, 0.908]
