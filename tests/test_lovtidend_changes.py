"""The change markings in amending acts, and the links to sections of the law graph. Made-up pack, no network."""

from __future__ import annotations

import io
import json
import tarfile

import pytest

from lovtidend import changes
from lovtidend.__main__ import main, run_changes
from ogl_ontology.lawchain import change_links

LAW = "lov/1997-02-28-19"


@pytest.mark.parametrize("path, unit_kind, unit, steps, heading", [
    (LAW, None, None, [], False),
    (f"{LAW}/§22-9", "section", "22-9", [], False),
    (f"{LAW}/§23a", "section", "23a", [], False),
    (f"{LAW}/§4A-5", "section", "4A-5", [], False),
    (f"{LAW}/§22-9/ledd/2/setning/1", "section", "22-9", [("ledd", "2"), ("setning", "1")], False),
    (f"{LAW}/§3/ledd/1/nummer/4", "section", "3", [("ledd", "1"), ("nummer", "4")], False),
    (f"{LAW}/§3/ledd/1/bokstav/c", "section", "3", [("ledd", "1"), ("bokstav", "c")], False),
    (f"{LAW}/§3/setning/2", "section", "3", [("setning", "2")], False),
    (f"{LAW}/kap5A", "chapter", "5A", [], False),
    (f"{LAW}/kapXIV", "chapter", "XIV", [], False),
    (f"{LAW}/KAPITTEL_5-1", "chapter", "5-1", [], False),
    (f"{LAW}/del2", "part", "2", [], False),
    (f"{LAW}/§3/overskrift", "section", "3", [], True),
    (f"{LAW}/kap2/avsnitt/II", "chapter", "2", [("avsnitt", "II")], False),
])
def test_the_shapes_of_path_the_reader_knows(path, unit_kind, unit, steps, heading):
    read = changes.read_path(path)
    assert read["document"] == "law:1997-02-28-19" and read["path"] == path
    assert (read["unit_kind"], read["unit"], [(s["kind"], s["value"]) for s in read["steps"]], read["heading"]) == (unit_kind, unit, steps, heading)


@pytest.mark.parametrize("path", [
    "KAPITTEL_5-1-3", "", "4", "endrer=lov/2004-12-17-99/§16", f"{LAW}/§226{LAW}/§227", f"{LAW}/aIII", f"{LAW}/86a",
    f"{LAW}/§1/ledd/", f"{LAW}/§13//ledd/1", f"{LAW}/§15/ledd1/nummer/4", f"{LAW}/kap/vii/ledd/5", f"{LAW}/§6-80/KAPITTEL_7-7",
    f"{LAW}/§3/overskrift/ledd/1", f"{LAW}/§3/bokstav/ab", f"{LAW}/§4/ledd/4::{LAW}/§4/ledd/5", "traktat/1950-11-04-1/§1",
])
def test_a_path_of_another_shape_is_not_read_and_nothing_is_made_of_it(path):
    assert changes.read_path(path) is None


def test_a_regulation_or_a_law_without_a_number_keeps_the_id_the_graph_uses():
    assert changes.read_path("forskrift/2006-12-15-1456/§5")["document"] == "forskrift:2006-12-15-1456"
    assert changes.read_path("lov/1967-02-10/§11")["document"] == "law:1967-02-10-0"


def test_one_attribute_can_hold_several_paths_and_each_is_its_own_change():
    read, not_read = changes.read_attribute("repeal", f" {LAW}/§218 {LAW}/§219  {LAW}/§220/ledd/2")
    assert [(c["change"], c["unit"], c["moved_to"]) for c in read] == [("repeal", "218", None), ("repeal", "219", None), ("repeal", "220", None)]
    assert not_read == []
    read, not_read = changes.read_attribute("add-new", f"{LAW}/§5b {LAW}/86a")
    assert [c["change"] for c in read] == ["add"] and not_read == [f"{LAW}/86a"]


def test_a_move_keeps_both_ends_and_a_move_without_both_is_not_read():
    read, not_read = changes.read_attribute("move", f"{LAW}/§27/ledd/2;;{LAW}/§27/ledd/3 {LAW}/§7;;{LAW}/§6")
    assert [(c["change"], c["path"], c["moved_to"]["path"]) for c in read] == [
        ("move", f"{LAW}/§27/ledd/2", f"{LAW}/§27/ledd/3"), ("move", f"{LAW}/§7", f"{LAW}/§6")]
    for broken in (f"{LAW}/§8/ledd/2;;", f"{LAW}/§8/ledd/3", f"{LAW}/§55a/ledd/5;;4", ""):
        assert changes.read_attribute("move", broken) == ([], [broken])
    # ";;" under an attribute that is not a move is not a shape the reader knows
    assert changes.read_attribute("change", f"{LAW}/§106/ledd/1/bokstav/c;;{LAW}/§106/ledd/1")[0] == []


def _act(legacy, listed, body):
    items = "".join(f"<li>{d}</li>" for d in listed)
    return (f'<html lang="nb"><body><header><dl><dd class="legacyID">{legacy}</dd><dd class="title">Lov om endringer</dd>'
            f'<dd class="miscInformation">Prop. 1 L (2025–2026), Innst. 2 L (2025–2026), Lovvedtak 3 (2025–2026).</dd>'
            f'<dd class="changesToDocuments"><ul>{items}</ul></dd></dl></header><main>{body}</main></body></html>')


def _mark(kind, value):
    return f'<article class="change" data-{kind}-part="{value}"><p>…</p></article>'


BODY = (_mark("change", f"{LAW}/§22-9/ledd/2") + _mark("change", f"{LAW}/§22-9/ledd/3") + _mark("add-new", f"{LAW}/§22-10 {LAW}/§99")
        + _mark("move", f"{LAW}/§3/ledd/2;;{LAW}/§3/ledd/3") + _mark("repeal", f" {LAW}/§4") + _mark("change", "KAPITTEL_5-1-3")
        + _mark("change", f"{LAW}/kap5") + _mark("change", "lov/2005-05-20-28/§16") + _mark("change", "lov/1814-05-17/§100")
        + _mark("change", f"{LAW}/§22-9/ledd/2"))
FILES = {
    "lti/2026/nl-20260619-058.xml": _act("LOV-2026-06-19-58", [LAW, "lov/1814-05-17"], BODY),
    "lti/2019/nl-20190621-030.xml": _act("LOV-2019-06-21-30", [LAW], "<p>I lov … gjøres følgende endringer: § 3 skal lyde</p>"),
    "lti/2026/sf-20260619-1133.xml": _mark("change", "lov/1999-01-01-1/§1"),
}


def _pack(path, files):
    with tarfile.open(path, "w:bz2") as archive:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


@pytest.fixture
def out(tmp_path):
    manifest = run_changes(tmp_path / "out", [_pack(tmp_path / "lovtidend-avd1-2026.tar.bz2", FILES)], "2026-12-19T00:00:00Z")
    return manifest, [json.loads(line) for line in (tmp_path / "out" / "law_changes.jsonl").read_text().splitlines()]


def test_every_readable_item_is_one_record_and_the_manifest_says_how_it_counts(out):
    manifest, rows = out
    assert manifest["attributes"] == 10 and manifest["items"] == 11 and manifest["changes"] == 10
    assert manifest["changes_by_kind"] == {"add": 2, "change": 6, "move": 1, "repeal": 1}
    assert manifest["changes_by_unit"] == {"chapter": 1, "section": 9} and manifest["acts_with_changes"] == 1
    assert "one item and one record" in manifest["how_it_is_counted"]
    assert {r["act"] for r in rows} == {"law:2026-06-19-58"} and len({r["id"] for r in rows}) == 10  # the path named twice is two records
    assert all(r["type"] == "law_change" and r["provenance"]["file"] == "lti/2026/nl-20260619-058.xml" for r in rows)
    assert manifest["ok"] and manifest["failures"] == []


def test_what_cannot_be_read_and_what_the_act_does_not_list_is_named_in_the_manifest(out):
    manifest, rows = out
    assert manifest["items_not_read"] == [{"file": "lti/2026/nl-20260619-058.xml", "attribute": "data-change-part", "value": "KAPITTEL_5-1-3"}]
    assert manifest["values_with_surrounding_space"] == [{"file": "lti/2026/nl-20260619-058.xml", "value": f" {LAW}/§4"}]
    assert [(c["act"], c["path"]) for c in manifest["changes_to_a_document_the_act_does_not_list"]] == [("law:2026-06-19-58", "lov/2005-05-20-28/§16")]
    assert sum(not r["document_in_the_acts_list"] for r in rows) == 1


def test_the_manifest_gives_coverage_by_year_and_says_that_no_marking_is_not_no_change(out):
    manifest, _ = out
    assert manifest["by_year"] == {
        "2019": {"changes_read": 0, "laws": 1, "laws_that_list_documents_they_change": 1, "laws_with_change_markings": 0},
        "2026": {"changes_read": 10, "laws": 1, "laws_that_list_documents_they_change": 1, "laws_with_change_markings": 1}}
    assert manifest["first_year_with_markings"] == "2026" and "not the absence of a change" in manifest["coverage_note"]


def test_the_command_line_runs_and_says_when_a_pack_cannot_be_read(tmp_path, capsys):
    assert main(["changes", "--pack", str(_pack(tmp_path / "p.tar.bz2", FILES)), "--out", str(tmp_path / "out")]) == 0
    broken = tmp_path / "broken.tar.bz2"
    broken.write_bytes(b"no")
    assert main(["changes", "--pack", str(broken), "--out", str(tmp_path / "x")]) == 2
    assert "not a readable pack" in capsys.readouterr().err


def _change(act, kind, path, moved_to=None):
    read = changes.read_path(path)
    return {"id": f"law_change:{act}:{kind}:{path}", "act": act, "change": kind, **read,
            "moved_to": changes.read_path(moved_to) if moved_to else None, "document_in_the_acts_list": True,
            "provenance": {}}


def _find(document, number):
    return [f"section:{document.split(':')[1]}:p{number}"]


def test_a_change_to_a_number_that_a_later_act_moves_gets_no_link():
    law = "lov/2002-06-21-45"
    rows = [_change("law:2024-03-15-10", "change", f"{law}/§9d"),            # the earlier act changes § 9 d
            _change("law:2024-03-15-10", "change", f"{law}/§5"),             # a number nothing moves
            _change("law:2025-06-20-111", "move", f"{law}/§9c", f"{law}/§9d"),  # a later act moves § 9 c to § 9 d
            _change("law:2025-06-20-111", "move", f"{law}/§9d", f"{law}/§9e"),
            _change("law:2026-01-01-1", "change", f"{law}/§9d")]            # after the move, § 9 d is what it is today
    links, summary = change_links(rows, {"law:2002-06-21-45"}, _find)
    assert summary["by_status"] == {"section_in_graph": 2, "section_number_changed_since": 3}
    assert [(l["from"], l["to"].rsplit(":", 1)[-1]) for l in links] == [("law:2024-03-15-10", "p5"), ("law:2026-01-01-1", "p9d")]
    assert summary["whole_section_moves"] == 2 and summary["laws_with_a_whole_section_move"] == 1
    assert "may mean another section today" in summary["section_lookup_note"]


def test_a_change_to_a_number_the_same_act_renumbers_gets_no_link():
    law = "lov/2010-06-25-28"
    rows = [_change("law:2024-04-12-14", "move", f"{law}/§7", f"{law}/§6"), _change("law:2024-04-12-14", "move", f"{law}/§6", f"{law}/§15"),
            _change("law:2024-04-12-14", "change", f"{law}/§6"), _change("law:2024-04-12-14", "change", f"{law}/§7/ledd/2"),
            _change("law:2024-04-12-14", "change", f"{law}/§3"),
            _change("law:2024-04-12-14", "move", f"{law}/§3/ledd/2", f"{law}/§3/ledd/3")]  # a move inside a section renumbers no section
    links, summary = change_links(rows, {"law:2010-06-25-28"}, _find)
    assert summary["by_status"] == {"section_in_graph": 2, "section_number_changed_since": 4}
    assert sorted((l["to"].rsplit(":", 1)[-1], l["change"]) for l in links) == [("p3", "change"), ("p3", "move")]


def test_a_link_is_written_only_where_the_section_is_found_in_the_graph(out):
    _, rows = out
    sections = {("law:1997-02-28-19", "22-9"): ["section:1997-02-28-19:p22-9"], ("law:1997-02-28-19", "3"): ["section:1997-02-28-19:p3"],
                ("law:1997-02-28-19", "4"): ["section:1997-02-28-19:p4a", "section:1997-02-28-19:p4b"]}
    links, summary = change_links(rows, {"law:1997-02-28-19"}, lambda document, number: sections.get((document, number), []))
    assert summary["by_status"] == {"document_not_in_graph": 1, "document_not_listed_by_the_act": 1, "not_a_section": 1,
                                    "section_in_graph": 4, "section_not_in_graph": 2, "section_number_ambiguous": 1}
    assert [(l["from"], l["to"], l["change"], len(l["changes"]), l["paths"]) for l in links] == [
        ("law:2026-06-19-58", "section:1997-02-28-19:p22-9", "change", 3, [f"{LAW}/§22-9/ledd/2", f"{LAW}/§22-9/ledd/3"]),
        ("law:2026-06-19-58", "section:1997-02-28-19:p3", "move", 1, [f"{LAW}/§3/ledd/2"])]
    first = links[0]
    assert first["type"] == "ENDRER_DEL" and first["link_class"] == "asserted" and first["method"] == "source_asserted"
    assert first["asserted_by"] == "lovdata" and first["confidence"] is None and len(first["id"]) == 25
    assert not any("p22-10" in l["to"] or "p99" in l["to"] for l in links)  # no node is made up for a section the graph lacks
    assert summary["links"] == 2 and summary["sections"] == 2 and "not a statement that the act changed nothing" in summary["coverage_note"]


def test_every_act_marks_its_changes_from_the_first_year_with_no_gap_after_it():
    from ogl_ontology.lawchain import every_act_marked_from
    year = lambda listing, marked: {"laws_that_list_documents_they_change": listing, "laws_with_change_markings": marked}
    assert every_act_marked_from({"2022": year(117, 1), "2023": year(112, 34), "2024": year(93, 93), "2025": year(126, 126)}) == "2024"
    assert every_act_marked_from({"2023": year(5, 5), "2024": year(9, 8), "2025": year(4, 4)}) == "2025"  # a gap starts it again
    assert every_act_marked_from({"2025": year(4, 4), "2026": year(3, 2)}) is None  # the last year read is not covered
    assert every_act_marked_from({"2024": year(2, 2), "2025": year(0, 0)}) == "2024"  # a year with no amending act counts neither way


def test_the_check_counts_per_act_and_section_whether_the_note_names_the_act():
    from ogl_ontology.lawchain import notes_against_markings
    s1, s2 = "section:1997-02-28-19:p3", "section:1997-02-28-19:p4"
    notes = [{"from": s1, "to": "law:2024-03-15-10"}, {"from": s2, "to": "law:1998-07-17-61"}]
    marks = [{"from": "law:2024-03-15-10", "to": s1, "change": "change"}, {"from": "law:2024-03-15-10", "to": s1, "change": "add"},
             {"from": "law:2024-03-15-10", "to": s2, "change": "repeal"}, {"from": "law:2025-06-20-88", "to": s1, "change": "change"}]
    by_year = {"2024": {"laws_that_list_documents_they_change": 1, "laws_with_change_markings": 1}}
    check = notes_against_markings(notes, marks, by_year)
    assert check["every_act_marked_from"] == "2024"
    assert check["by_year_of_the_act"] == {"2024": {"marked": 2, "named_in_the_note": 1, "not_named_in_the_note": 1},
                                           "2025": {"marked": 1, "named_in_the_note": 0, "not_named_in_the_note": 1}}
    assert check["not_named_in_the_note"] == [{"act": "law:2024-03-15-10", "section": s2, "changes": ["repeal"]},
                                              {"act": "law:2025-06-20-88", "section": s1, "changes": ["change"]}]
    assert "reason" in check["is_not"]
