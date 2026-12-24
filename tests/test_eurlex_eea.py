"""The decisions of the EEA Joint Committee: which acts they take in, and what is not claimed of them (issue #577). No network.

The pages are put together after the layouts the Publications Office has; the acts' numbers follow real ones, and no text is anyone's.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("lxml")

from eurlex import eea  # noqa: E402

LAST = "This Decision shall enter into force on 7 July 2018, provided that all the notifications under Article 103(1) of the EEA Agreement have been made"


def page(articles: str, recital: str = "", note: str = "No constitutional requirements indicated.", title: str = "No 154/2018 of 6 July 2018 amending Annex XI to the EEA Agreement") -> bytes:
    """As the Official Journal's pages are since 1998 or so: a paragraph or a table cell for each piece."""
    return (f'<?xml version="1.0" encoding="UTF-8"?><html xmlns="http://www.w3.org/1999/xhtml"><body><p class="oj-doc-ti">DECISION OF THE EEA JOINT COMMITTEE</p><p>{title}</p>'
            f'<p>THE EEA JOINT COMMITTEE,</p><p>{recital}</p><p class="oj-normal">HAS ADOPTED THIS DECISION:</p><p>Article 1</p>{articles}<p>Article 3</p><p>{LAST} (<a href="#1">*1</a>).</p>'
            f'<p>Done at Brussels, 6 July 2018.</p><p>For the EEA Joint Committee</p><p>Some Person</p><p class="oj-note">(*1) {note}</p></body></html>').encode()


def cells(mark: str, code: str, rest: str) -> str:
    return f'<table><tbody><tr><td><p>{mark}</p></td><td><p><span class="oj-bold">{code}</span>: {rest}</p></td></tr></tbody></table>'


def taken(operative: str) -> list[tuple[str, str, str | None]]:
    return [(t["celex"], t["as"], t["point"]) for t in eea.acts_taken_in(operative)]


@pytest.mark.parametrize(("code", "after", "celex"), [
    ("394 L 0056", ": Council Directive 94/56/EC", "31994L0056"), ("32016 R 0679", ": Regulation (EU) 2016/679", "32016R0679"), ("396D 0737", ": Council Decision", "31996D0737"),
    ("395 Y 0722(02)", ": Council resolution", "31995Y0722(02)"), ("391 Y 0208 (01)", ": Council Resolution", "31991Y0208(01)"), ("394 D 00 11", ": Council Decision", "31994D0011"),
    ("395 X 0144", ": Council recommendation 95/144/EC", "31995H0144"), ("495 Y 1110(02)", ": Resolution", "41995Y1110(02)"), ("52000 DC 0466", ": Communication", "52000DC0466"),
    ("3200 L 0038", ": Directive 2001/38/EC of the European Parliament", "32001L0038"),
])
def test_a_code_becomes_a_celex_number(code: str, after: str, celex: str) -> None:
    found = eea._CODE.search(code + after)
    assert found and eea.celex_of_code(found, after) == celex


def test_a_point_replaced_is_an_act_of_its_own() -> None:
    record = eea.read_decision("22018D1022", page("<p>The text of point 5e (Directive 95/46/EC) of Annex XI to the EEA Agreement shall be replaced by the following:</p>"
                                                 "<p>‘<span>32016 R 0679</span>: Regulation (EU) 2016/679 of 27 April 2016 (OJ L 119, 4.5.2016, p. 1).</p><p>In Article 5, the words “32001 R 0045” shall not apply.’</p>"))
    assert record["takes_in"] == [{"celex": "32016R0679", "as": "act", "point": "5e"}]
    assert (record["number"], record["annexes"], record["conditional"], record["constitutional_requirements"]) == ("154/2018", ["XI"], True, False)
    assert record["in_force_planned"] == "2018-07-07" and "Person" not in json.dumps(record)


def test_points_indents_and_what_stands_under_a_new_point() -> None:
    text = eea.text_of(page("<p>Annex XI to the EEA Agreement shall be amended as follows:</p><p>1. The following indent shall be added in point 21 (Council Regulation (EEC) No 3821/85):</p>" + cells("‘—", "395 R 2479", "Commission Regulation (EC) No 2479/95 (OJ L 256, p. 8).’")
                            + "<p>2. The following points shall be inserted after point 26b (Council resolution 94/C 379/04):</p>" + cells("‘26c.", "32001 D 0001", "Commission Decision 2001/1/EC (OJ L 1, p. 1), as amended by:")
                            + cells("—", "32002 D 0002", "Commission Decision 2002/2/EC (OJ L 2, p. 2).") + cells("26d.", "32003 D 0003", "Commission Decision 2003/3/EC (OJ L 3, p. 3).’")))
    assert taken(eea.operative_part(text)) == [("31995R2479", "amendment", "21"), ("32001D0001", "act", "26c"), ("32002D0002", "amendment", "26c"), ("32003D0003", "act", "26d")]


def test_plain_pages_with_quotes_and_dashes_on_one_line() -> None:
    assert taken('Article 1 The following point shall be inserted after point 56c (Council Regulation (EC) No 3051/95) in Annex XIII to the Agreement: "56d 396 L 0098: Council Directive 96/98/EC (OJ L 46, p. 25)."\n'
                 'Article 2\nThe following shall be added in point 9 (Council Directive 76/491/EEC): ", as amended by:\n- 397 L 0050: Directive 97/50/EC (OJ L 291, p. 35)."') == [("31996L0098", "act", "56d"), ("31997L0050", "amendment", "9")]


def test_an_act_in_a_protocols_own_list_has_no_point() -> None:
    assert taken("The following indent shall be added in Article 5(8) of Protocol 31 to the Agreement:\n‘—\n32004 D 0100: Council Decision 2004/100/EC (OJ L 30, p. 6), as amended by:\n—\n32005 D 0001: Council Decision 2005/1/EC (OJ L 1, p. 1).\n"
                 "—\n32006 D 0002: Council Decision 2006/2/EC (OJ L 2, p. 2).’") == [("32004D0100", "act", None), ("32005D0001", "amendment", None), ("32006D0002", "act", None)]


@pytest.mark.parametrize("operative", [
    "The text of point 5 (Council Directive 95/46/EC) shall be deleted.", "The following indents in point 5 (Council Directive 95/46/EC) shall be deleted:\n—\n32009 R 0123: Commission Regulation (EC) No 123/2009",
    "The indent (32009 R 0123) in point 5 (Council Directive 95/46/EC) shall be replaced.", "The adaptations in point 1 (362 L 2645: Council Directive of 23 October 1962) shall be amended.",
    "In point 5 the words ‘32009 R 0123: Commission Regulation (EC) No 123/2009’ shall be replaced by ‘the Regulation’.",
])
def test_what_is_deleted_or_only_named_is_not_taken_in(operative: str) -> None:
    assert taken(operative) == []


def test_an_act_in_a_recital_is_not_taken_in_and_a_page_without_the_formula_is_not_read() -> None:
    record = eea.read_decision("22018D0001", page("<p>The text of adaptation (d) in point 23 (Council Regulation (EEC) No 571/88) shall be deleted.</p>", recital="32016 R 0679: Regulation (EU) 2016/679 is to be incorporated."))
    assert record["takes_in"] == [] and record["text_read"] is True
    assert eea.read_decision("22018D0002", b"<html><body><p>Values of thresholds</p></body></html>")["text_read"] is False
    assert eea.operative_part("It has decided that a committee is needed.\nHAS DECIDED AS FOLLOWS:\nArticle 1") == " AS FOLLOWS:\nArticle 1"


def test_a_title_that_disagrees_with_the_code_is_said_and_not_settled() -> None:
    assert eea.acts_taken_in("The following point shall be inserted after point 1 (X):\n‘2.\n32003 R 0374: Commission Regulation (EC) No 347/2003 of 30 December 2002") == [{"celex": "32003R0374", "as": "act", "point": "2", "title_says": "32003R0347"}]


def test_a_corrigendum_gives_an_act_its_right_number() -> None:
    changes = eea.corrections("On page 19 under new point 31a:\nfor: '- 392 L 0018: . . .`,\nread: '- 392 L 0118: . . .`.\nOn page 40:\nfor: ‘96/C 224/03’, read: ‘96/C 224/02’")
    assert changes == [("31992L0018", "31992L0118")]
    record = eea.read_decision("21994D0628(01)", page(cells("‘31a.", "392 L 0018", "Council Directive 92/118/EEC’")), corrected=changes)
    assert [t["celex"] for t in record["takes_in"]] == ["31992L0118"]


@pytest.mark.parametrize(("required", "office", "notice", "day", "basis"), [
    (False, ["2018-07-07"], None, "2018-07-07", "office"), (True, ["2018-07-07"], None, None, None), (True, [], None, None, None),
    (True, ["2018-07-07"], "2019-02-01", "2019-02-01", "notice"), (True, ["2019-02-01"], None, "2019-02-01", "office"), (None, ["1995-01-01", "1995-05-01"], None, "1995-05-01", "office"),
])
def test_the_day_a_decision_hoped_for_is_not_given_as_its_entry_into_force(required: bool | None, office: list[str], notice: str | None, day: str | None, basis: str | None) -> None:
    record = {**eea.NOTHING_READ, "constitutional_requirements": required, "in_force_planned": "2018-07-07"}
    dated = eea.with_dates(record, {"decided": "2018-07-06", "in_force": office}, notice)
    assert (dated["in_force_from"], dated["in_force_basis"]) == (day, basis)


def test_a_notice_gives_the_days_and_a_title_the_annexes() -> None:
    assert eea.notified_dates("Date of entry into force\n66/2000\n2.8.2000\nOJ L 250, 5.10.2000, p. 48\nDirective 1999/93/EC\n1.3.2001\n87/2000\n27.10.2000\nOJ L 7, 11.1.2001, p. 3\nDirective 2000/5/EC\n1.4.2001") == {"66/2000": "2001-03-01", "87/2000": "2001-04-01"}
    assert eea.parts_amended("amending Annexes I (Veterinary matters), II (Technical regulations (part I)) and XX and Protocol 37 (containing the list provided for in Article 101)") == ["I", "II", "XX", "Protocol 37"]


class Source:
    """Stands in for the Publications Office."""

    def __init__(self, pages: dict[str, bytes], rows: list[dict[str, str]]):
        self.pages, self.rows, self.requested, self.from_cache, self.asked = pages, rows, [], 0, []

    def ask(self, query: str) -> list[dict[str, str]]:
        self.requested.append("sparql")
        return self.rows if "OFFSET 0" in query else [{"celex": eea.ORIGINAL[0], "title": "Agreement on the European Economic Area - Annex I - Veterinary matters", "decided": "1992-05-02", "in_force": d} for d in ("1994-01-01", "1995-05-01")] if "VALUES" in query else []

    def stored(self, celex: str) -> Path:
        return Path("/nowhere") / celex

    def page(self, celex: str) -> SimpleNamespace:
        self.asked.append(celex)
        return SimpleNamespace(status=200 if celex in self.pages else 404, body=self.pages.get(celex, b""), fetched_at="2026-12-24T00:00:00Z")


def test_a_run_reads_once_and_reads_again_when_a_corrigendum_comes(tmp_path: Path) -> None:
    title = "Decision of the EEA Joint Committee No {} of 6 July 2018 amending Annex XI to the EEA Agreement"
    rows = [{"celex": "22018D1022", "title": title.format("154/2018"), "decided": "2018-07-06", "in_force": "2018-07-07"}, {"celex": "22018D1023", "title": title.format("155/2018"), "decided": "2018-07-06"},
            {"celex": "22018D1231(01)", "title": "Decisions of the EEA Joint Committee for which the constitutional requirements under Article 103 have been fulfilled", "decided": "2018-12-31"}]
    pages = {"22018D1022": page(cells("‘5e.", "32016 R 0697", "Regulation of 27 April 2016’"), note="Constitutional requirements indicated."),
             eea.ORIGINAL[0]: "<html><body><p>1. 364 L 0432: Council Directive 64/432/EEC of 26 June 1964, as amended by:</p><p>- 366 L 0600: Council Directive 66/600/EEC</p></body></html>".encode()}
    manifest = eea.run_decisions(tmp_path, tmp_path, Source(pages, rows), "2026-12-24T00:00:00Z")
    records = {r["celex"]: r for r in map(json.loads, (tmp_path / eea.RECORDS_FILE).read_text("utf-8").splitlines())}
    assert manifest["failures"] == ["too_few_decisions_listed: 2"] and manifest["records"] == 3 and [n["celex"] for n in manifest["no_english_page"]] == ["22018D1231(01)", "22018D1023"]
    assert records["22018D1022"]["in_force_from"] is None and records["22018D1022"]["in_force_planned"] == "2018-07-07"
    assert (records["22018D1023"]["text_read"], records["22018D1023"]["number"], records["22018D1023"]["takes_in"]) == (False, "155/2018", [])
    first = records[eea.ORIGINAL[0]]
    assert (first["original_agreement"], first["number"], first["decided"], first["in_force_from"], first["annexes"]) == (True, None, "1992-05-02", "1994-01-01", ["I"])
    assert [(t["celex"], t["as"], t["point"]) for t in first["takes_in"]] == [("31964L0432", "act", "1"), ("31966L0600", "amendment", "1")]

    again = Source(pages, rows)
    eea.run_decisions(tmp_path, tmp_path, again, "2026-12-25T00:00:00Z", before=records.values())
    assert "22018D1022" not in again.asked and eea.ORIGINAL[0] not in again.asked
    corrected = Source({**pages, "22018D1022R(01)": "<html><body><p>for:</p><p>‘32016 R 0697’,</p><p>read:</p><p>‘32016 R 0679’.</p></body></html>".encode()}, [*rows, {"celex": "22018D1022R(01)", "title": "Corrigendum"}])
    eea.run_decisions(tmp_path, tmp_path, corrected, "2026-12-25T00:00:00Z", before=records.values())
    assert "22018D1022" in corrected.asked


def test_a_run_asks_for_no_more_pages_than_it_may(tmp_path: Path) -> None:
    source = Source({}, [{"celex": "22018D1022", "title": "Decision of the EEA Joint Committee No 1/2018 of 6 July 2018 amending Annex XI to the EEA Agreement", "decided": "2018-07-06"}])
    assert eea.run_decisions(tmp_path, tmp_path, source, most=0)["left_for_the_next_run"] == 2 and source.asked == []
