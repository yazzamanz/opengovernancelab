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
