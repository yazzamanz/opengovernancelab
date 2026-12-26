"""DSB's survey: a kommune's own words come through, a kommune that did not answer is never a "Nei", and private columns stay unread."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core/connectors/kommune_outlook"))

from kommune_outlook import common, dsb  # noqa: E402

# Cut from the real workbook: every heading, 15 kommuner, with the e-mail and free-text cells left out.
BOOK = (ROOT / "tests/fixtures/kommune_outlook/dsb_ku26.xlsx").read_bytes()
SHEET = "xl/worksheets/sheet1.xml"


def changed(part: str, old: str, new: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(BOOK)) as book, zipfile.ZipFile(out, "w") as copy:
        for name in book.namelist():
            body = book.read(name).decode()
            if name == part:
                assert old in body
                body = body.replace(old, new, 1)
            copy.writestr(name, body)
    return out.getvalue()


@pytest.fixture
def read(monkeypatch):
    monkeypatch.setattr(dsb, "KOMMUNER", zipfile.ZipFile(io.BytesIO(BOOK)).read(SHEET).count(b"<row ") - 1)
    return lambda body=BOOK: dsb.read(get=lambda address: body)


def answers(found: common.Found, code: str) -> dict[str, common.Row]:
    return {r.measure.removeprefix("dsb-ku-"): r for r in found.rows if r.region_code == code}


def test_the_answers_are_the_publishers_own_words(read):
    found = read()
    assert [f for f in common.failures(found) if "no word of why" not in f] == []  # the cut has only 15 kommuner
    fyresdal = {k: r.text for k, r in answers(found, "4032").items()}
    assert fyresdal["ros-year"] == "2025" and fyresdal["exercise"] == "2024" and fyresdal["outage-exercise"] == "Nei"
    assert fyresdal["outage-meeting-point"] == "Krysset av"
    assert answers(found, "0301")["outage-exercise"].text == "Ja, men uten å inkludere innbyggere"  # written 301 in the workbook
    assert answers(found, "5610")["ros-year"].text == "2021 eller tidligere"


def test_no_answer_is_a_mark_and_never_a_no(read):
    found = read()
    assert {r.mark for r in answers(found, "3216").values()} == {dsb.NOT_ANSWERED}  # Vestby: sent, not answered
    some = answers(found, "5618")  # Måsøy: some answers
    assert some["ros-year"].text and some["plan"].mark == dsb.NOT_THIS
    no_plan = answers(found, "1832")  # Hemnes: no plan, so nothing on what is in it
    assert no_plan["plan"].text == "Nei" and "«Nei»" in no_plan["evacuation"].mark
    assert answers(found, "4026")["evacuation"].mark == dsb.NOT_THIS  # Tinn: left the question on the plan blank
    assert all(sum(r.measure == m.id for r in found.rows) == dsb.KOMMUNER for m in found.measures)


def test_columns_are_found_by_heading_and_a_changed_one_stops_the_run(read):
    heading = "Er helhetlig ROS forankret i kommunestyret?"
    with pytest.raises(common.SourceError, match="not in the workbook"):
        read(changed("xl/sharedStrings.xml", heading, "Er ROS forankret?"))
    with pytest.raises(common.SourceError, match="did not offer") as error:
        read(changed("xl/sharedStrings.xml", ">Ikke sikker<", ">ring ola@example.no<"))
    assert "@" not in str(error.value)


def test_e_mail_and_free_text_are_never_read(read):
    body = changed(SHEET, '<row r="2">', '<row r="2"><c r="E2" t="inlineStr"><is><t>noen@example.no</t></is></c><c r="O2" t="inlineStr"><is><t>fritekst</t></is></c>')
    assert read(body) == read()
    private = ("E-post", "kommentar", "skrive det her")
    assert not [q.header for q in dsb.QUESTIONS.values() if any(p.lower() in q.header.lower() for p in private)]


def test_a_kommune_missing_from_the_workbook_stops_the_run():
    with pytest.raises(common.SourceError, match="not 357"):
        dsb.read(get=lambda address: BOOK)
    with pytest.raises(common.SourceError, match="could not be opened"):
        dsb.read(get=lambda address: b"<html>")


def test_every_measure_has_its_ties_to_the_law_or_says_there_are_none():
    assert dsb.LAW.keys() == dsb.QUESTIONS.keys() and dsb.ADVICE.keys() <= dsb.LAW.keys()
    assert all(tie.keys() == {"document", "section", "quote"} and tie["quote"] for ties in dsb.LAW.values() for tie in ties)


def test_a_sentence_speaks_only_to_answers_the_survey_offered_and_never_to_not_sure():
    assert dsb.SPEAKS_TO_LAW.keys() == {m for m, found in dsb.LAW.items() if found} and dsb.SPEAKS_TO_ADVICE.keys() == dsb.ADVICE.keys()
    for measure, question in dsb.QUESTIONS.items():
        offered = {dsb.TICKED.get(a, a) for a in question.answers} - {"Ikke sikker", "Ja", "2026", "2025"}
        spoken_to = [a for t in dsb.ties(measure) for a in t.answers]
        assert set(spoken_to) <= offered and len(set(spoken_to)) == len(spoken_to), measure
