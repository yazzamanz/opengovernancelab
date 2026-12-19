"""Change rows of the state budget joined to Stortinget cases on document number and session (issue #11). Invented cases."""

from ogl_ontology.budget.decisions import LINK_TYPE, case_index, decision_links, read_label, session_of


def test_session_from_two_short_years():
    assert session_of("24", "25") == "2024-2025" and session_of("99", "00") == "1999-2000" and session_of("13", "14") == "2013-2014"
    assert session_of("24", "26") is None


def test_the_text_of_a_change_row():
    read = read_label("2025.06.20 Prp: p146/24-25 i540/24-25")
    assert read["reads_as"] == "documents" and read["text_as_written"] == "p146/24-25 i540/24-25"
    assert [(d["kind"], d["number"], d["session"], d["as_written"]) for d in read["documents"]] == [
        ("proposition", 146, "2024-2025", "p146/24-25"), ("recommendation", 540, "2024-2025", "i540/24-25")]
    late = read_label("2021.09.24 Prp: p244/20-21 i42S/21-22")["documents"]
    assert (late[1]["number"], late[1]["letters_as_written"], late[1]["session"]) == (42, "S", "2021-2022")
    assert read_label("2021.12.21 Prp: v332/21-22")["documents"][0]["kind"] == "decision"
    assert read_label("2020.11.01 Prp: lonnsoppg")["reads_as"] == "wage_settlement" and read_label("2014.10.15 Prp: lønnsoppg")["reads_as"] == "wage_settlement"
    assert read_label("2015.06.19 Prp: VedtakDok8") == {"text_as_written": "VedtakDok8", "reads_as": "other_text", "documents": []}


def case(number, reference, session="2024-2025"):
    return {"id": f"storting:case:{number}", "reference": reference, "session": session}


CASES = [
    case(1, "Prop. 146 S (2024-2025), Innst. 540 S (2024-2025)"),
    case(2, "Prop. 1 S (2024-2025), Innst. 5 S (2024-2025)"), case(3, "Prop. 1 S (2024-2025), Innst. 12 S (2024-2025)"),
    case(4, "Prop. 20 S (2024-2025), Innst. 99 S (2024-2025)"), case(5, "Dokument 8:15 S (2024-2025), Innst. 77 S (2024-2025)"),
    case(6, "Prop. 146 L (2023-2024), Innst. 540 L (2023-2024)", session="2023-2024"),
]


def line(labels, year=2025, post="0571:60"):
    return {"id": f"budget:state:{year}:{post}", "year": year,
            "decisions": [{"kind": "adopted", "label": f"{year}.01.01 Saldert budsjett {year}", "date": f"{year}-01-01", "amount": 1000}]
            + [{"kind": "change", "label": label, "date": "2025-06-20", "amount": 10 * (i + 1)} for i, label in enumerate(labels)]}


def rows(labels):
    return decision_links([line(labels)], CASES)["records"]


def test_case_index_reads_each_cases_own_reference():
    index, by_id, sessions = case_index(CASES)
    assert index[("proposition", 146, "2024-2025")] == ["storting:case:1"] and index[("proposition", 146, "2023-2024")] == ["storting:case:6"]
    assert index[("proposition", 1, "2024-2025")] == ["storting:case:2", "storting:case:3"]
    assert index[("recommendation", 77, "2024-2025")] == ["storting:case:5"] and sessions == {"2023-2024", "2024-2025"}


def test_a_row_is_linked_on_number_and_session_and_nothing_else():
    (row,) = rows(["2025.06.20 Prp: p146/24-25 i540/24-25"])
    assert (row["status"], row["cases"], row["notes"]) == ("one_case", ["storting:case:1"], [])
    (link,) = row["links"]
    assert (link["type"], link["link_class"], link["method"], link["from"], link["to"]) == (LINK_TYPE, "asserted", "source_asserted", "budget:state:2025:0571:60", "storting:case:1")
    assert link["confidence"] is None and link["case_reference_as_written"] == "Prop. 146 S (2024-2025), Innst. 540 S (2024-2025)"
    assert (link["row_status"], link["cases_the_row_is_linked_to"]) == ("one_case", 1)
    assert row["amount"] == 10 and row["budget_line"] == "budget:state:2025:0571:60"


def test_the_recommendation_picks_the_case_when_the_proposition_is_in_several():
    assert rows(["2024.12.15 Prp: p1/24-25 i12/24-25"])[0]["cases"] == ["storting:case:3"]
    several = rows(["2024.12.15 Prp: p1/24-25"])[0]
    assert (several["status"], several["cases"]) == ("several_cases", ["storting:case:2", "storting:case:3"]) and len(several["links"]) == 2
    assert all((link["row_status"], link["cases_the_row_is_linked_to"]) == ("several_cases", 2) for link in several["links"])
    assert rows(["2025.06.13 Prp: i77/24-25"])[0]["cases"] == ["storting:case:5"]


def test_rows_that_are_not_linked_say_why():
    different, missing, wage, other, old, decision_only = rows([
        "2025.06.20 Prp: p146/24-25 i99/24-25", "2025.06.20 Prp: p300/24-25 i600/24-25", "2025.11.01 Prp: lonnsoppg",
        "2025.06.19 Prp: VedtakDok8", "2025.06.20 Prp: p5/09-10", "2025.12.21 Prp: v332/24-25"])
    assert (different["status"], different["cases"]) == ("documents_in_different_cases", [])
    assert missing["status"] == "no_case_in_the_sessions_read" and missing["notes"] == ["no_case_names_proposition_p300/24-25", "no_case_names_recommendation_i600/24-25"]
    assert (wage["status"], wage["reads_as"]) == ("names_no_document", "wage_settlement") and other["status"] == "names_no_document"
    assert old["status"] == "session_not_read"
    assert (decision_only["status"], decision_only["notes"]) == ("names_no_document", ["names_only_a_decision_number"])
    assert all(r["links"] == [] for r in (different, missing, wage, other, old, decision_only))


def test_report_counts_the_share_of_rows_that_name_a_document():
    found = decision_links([line(["2025.06.20 Prp: p146/24-25 i540/24-25", "2025.06.20 Prp: p300/24-25", "2025.11.01 Prp: lonnsoppg"]),
                            line(["2025.06.20 Prp: p146/24-25 i540/24-25", "2025.06.20 Prp: p146/24-25 i540/24-25"], post="0572:60")], CASES)
    report = found["report"]
    assert report["change_rows"] == 5 and report["rows_naming_a_proposition_or_recommendation"] == 4
    assert report["linked_to_at_least_one_case"] == 3 and report["share_linked"] == 0.75
    assert report["by_status"] == {"one_case": 3, "no_case_in_the_sessions_read": 1, "names_no_document": 1}
    assert report["per_year"]["2025"]["share_linked"] == 0.75 and report["distinct_cases_linked"] == 1
    assert report["documents_in_most_rows_not_linked"] == [{"document": "p300/24-25", "rows": 1}]
    assert len({r["id"] for r in found["records"]}) == 5          # the same text twice on one post gets two ids
