"""The reader of Norsk Lovtidend's origin lines. No network and no real pack: the pack is made up here."""

from __future__ import annotations

import io
import json
import re
import tarfile

import pytest

from lovtidend import origin, records
from lovtidend.__main__ import main, run
from ogl_ontology import ids

NEW = ("Prop. 42 L (2025–2026), Innst. 372 L (2025–2026), Lovvedtak 72 (2025–2026). Stortingets første og andre "
       "gangs behandling hhv. 4. og 8. juni 2026. Fremmet av Kunnskapsdepartementet.")
OLD = ("Ot.prp.nr.54 (1999–2000), Innst.O.nr.20 (2000–2001) og Besl.O.nr.15 (2000–2001). Odels- og lagtingsvedtak "
       "hhv. 24. og 30. november 2000. Fremmet av Justis- og politidepartementet.")


def kinds(text):
    return [(c["kind"], c["number"], c["letter"], c["session"]) for c in origin.read(text)["citations"]]


def test_the_line_of_a_law_from_one_chamber_is_read_into_its_documents():
    read = origin.read(NEW)
    assert kinds(NEW) == [("prop", 42, "L", "2025-2026"), ("innst", 372, "L", "2025-2026"), ("lovvedtak", 72, None, "2025-2026")]
    assert read["law_decisions"] == [{"kind": "lovvedtak", "number": 72, "session": "2025-2026", "session_inherited": False,
                                      "stortinget_publication_id": "vedtak-202526-072"}]
    assert read["proposed_by"] == "Kunnskapsdepartementet" and read["not_read"] == []
    assert read["handling_text"] == "Stortingets første og andre gangs behandling hhv. 4. og 8. juni 2026."


def test_the_line_of_a_law_from_the_two_chambers_is_read_too():
    read = origin.read(OLD)
    assert kinds(OLD) == [("ot_prp", 54, None, "1999-2000"), ("innst_o", 20, None, "2000-2001"), ("besl_o", 15, None, "2000-2001")]
    assert read["law_decisions"][0]["stortinget_publication_id"] == "beso-200001-015"
    assert read["proposed_by"] == "Justis- og politidepartementet"


@pytest.mark.parametrize("text, expected", [
    ("Prop.6 L (2018–2019), Innst.73 L (2018–2019), Lovvedtak 21 (2018–2019).",
     [("prop", 6, "L", "2018-2019"), ("innst", 73, "L", "2018-2019"), ("lovvedtak", 21, None, "2018-2019")]),
    ("Prop.10 L (2009–2010) jf. Ot.prp.nr.101 (2008–2009), Innst.55 L (2009–2010), Lovvedtak 32 (2009–2010).",
     [("prop", 10, "L", "2009-2010"), ("ot_prp", 101, None, "2008-2009"), ("innst", 55, "L", "2009-2010"),
      ("lovvedtak", 32, None, "2009-2010")]),
    ("Prop. 78 L (2025–2026), Innst. 310 L (2025–2026), Lovvedtak 47 (2025–2026), Lovanmerkning 1 (2025–2026).",
     [("prop", 78, "L", "2025-2026"), ("innst", 310, "L", "2025-2026"), ("lovvedtak", 47, None, "2025-2026"),
      ("lovanmerkning", 1, None, "2025-2026")]),
    ("Prop. 41 LS (2025–2026) og Dokument 8:249 S (2025–2026), Innst. 31 L (2026–2027), Lovvedtak 2 (2026–2027).",
     [("prop", 41, "LS", "2025-2026"), ("dokument_8", 249, "S", "2025-2026"), ("innst", 31, "L", "2026-2027"),
      ("lovvedtak", 2, None, "2026-2027")]),
    ("Dok.nr.8:99 (2001–2002), Innst.O.nr.72 (2001–2002) og Besl.O.nr.80 (2001–2002).",
     [("dokument_8", 99, None, "2001-2002"), ("innst_o", 72, None, "2001-2002"), ("besl_o", 80, None, "2001-2002")]),
    ("Prop. 1 LS (2021-2022), Innst. 4 L (2021-2022), Lovvedtak 12 (2021-2022).",  # a plain hyphen in the session
     [("prop", 1, "LS", "2021-2022"), ("innst", 4, "L", "2021-2022"), ("lovvedtak", 12, None, "2021-2022")]),
])
def test_the_ways_lovdata_has_written_the_list_over_the_years(text, expected):
    assert kinds(text) == expected and origin.read(text)["not_read"] == []


def test_a_supplement_to_a_proposition_is_part_of_the_citation():
    (first, *_), _ = origin.citations("Prop. 1 LS Tillegg 1 (2013–2014), Innst. 4 L (2013–2014), Lovvedtak 20 (2013–2014)")
    assert (first["kind"], first["number"], first["letter"], first["supplement"], first["session"]) == ("prop", 1, "LS", 1, "2013-2014")


def test_a_list_with_one_session_at_the_end_gives_it_to_every_document_and_says_so():
    text = ("Ot.prp.nr.1, Innst.O.nr.1, Besl.O.nr.9, Ot.meld.nr.1 og Ot.prp.nr.26 (2005–2006). Odels- og lagtingsvedtak "
            "hhv. 29. november og 8. desember 2005. Fremmet av Finansdepartementet.")
    read = origin.read(text)
    assert [(c["kind"], c["number"], c["session"], c["session_inherited"]) for c in read["citations"]] == [
        ("ot_prp", 1, "2005-2006", True), ("innst_o", 1, "2005-2006", True), ("besl_o", 9, "2005-2006", True),
        ("ot_meld", 1, "2005-2006", True), ("ot_prp", 26, "2005-2006", False)]
    assert read["law_decisions"][0] == {"kind": "besl_o", "number": 9, "session": "2005-2006", "session_inherited": True,
                                        "stortinget_publication_id": "beso-200506-009"}


def test_two_law_decisions_on_one_law_are_both_kept():
    text = "Ot.prp.nr.39 (2001–2002), Innst.O.nr.47 (2001–2002) og Besl.O.nr.53 (2001–2002), Besl.L.nr.3 (2001–2002), Besl.O.nr.91 (2001–2002). Odels- og lagtingsvedtak hhv. 4. og 13. juni 2002."
    assert [d["stortinget_publication_id"] for d in origin.read(text)["law_decisions"]] == ["beso-200102-053", "beso-200102-091"]


def test_what_the_reader_does_not_know_is_kept_as_text_and_nothing_is_made_of_it():
    read = origin.read("Prop. 1 LS (2021–2022) kapittel 10, Innst. 4 L (2021–2022), Lovvedtak 12 (2021–2022). Fremja av Finansdepartementet.")
    assert read["not_read"] == ["kapittel 10"] and len(read["citations"]) == 3 and read["proposed_by"] == "Finansdepartementet"
    ending = origin.read("Prop. 1 L (2020–2021), Innst. 2 L (2020–2021), Lovvedtak 3 (2020–2021). Fremmet av Justis- og beredskapsdepartementet")
    assert ending["proposed_by"] == "Justis- og beredskapsdepartementet"  # the line ends without a full stop
    odd = origin.read("Lovvedtak 12 (2021–2025).")  # the years are not one session
    assert odd["law_decisions"][0]["stortinget_publication_id"] is None and odd["not_read"] == ["Lovvedtak 12 (2021–2025)"]
    assert origin.read("Kunngjort uten henvisning.")["law_decisions"] == []


def test_sessions_and_publication_ids_follow_stortingets_numbering():
    assert origin.session_of("1999", "2000") == "1999-2000" and origin.session_of("1999", "00") == "1999-2000"
    assert origin.session_of("2025", "26") == "2025-2026" and origin.session_of("2021", "2025") is None
    assert origin.publication_id("lovvedtak", 2, "2026-2027") == "vedtak-202627-002"
    assert origin.publication_id("besl_o", 123, "1999-2000") == "beso-199900-123"
    assert origin.publication_id("lovanmerkning", 1, "2025-2026") is None  # not a law decision


def _law(legacy, dokid, title, line, changes=("lov/2003-07-04-84",)):
    listed = "".join(f"<li>{c}</li>" for c in changes)
    misc = f'<dd class="miscInformation">{line}</dd>' if line is not None else ""
    return (f'<html lang="nb"><body><header><dl><dd class="legacyID">{legacy}</dd><dd class="dokid">{dokid}</dd>'
            f'<dd class="title">{title}</dd><dd class="titleShort">Kort</dd><dd class="ministry">Departementet</dd>'
            f'<dd class="dateOfPublication">2026-06-19 12:05</dd><dd class="dateInForce">Kongen bestemmer</dd>'
            f'{misc}<dd class="changesToDocuments"><ul>{listed}</ul></dd></dl></header><main>…</main></body></html>')


def _pack(path, files):
    with tarfile.open(path, "w:bz2") as archive:
        for name, (text, when) in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name=name)
            info.size, info.mtime = len(data), when
            archive.addfile(info, io.BytesIO(data))
    return path


FILES = {
    "lti/2026/nl-20260619-058.xml": (_law("LOV-2026-06-19-58", "LTI/lov/2026-06-19-58", "Lov om endringer i privatskolelova", NEW), 1781000000),
    "lti/2001/nl-20010105-001.xml": (_law("LOV-2001-01-05-1", "LTI/lov/2001-01-05-1", "Lov om vaktvirksomhet.", OLD,
                                          ("lov/1988-05-13-29", "lov/1988-05-13-29", "forskrift/1994-03-25-225")), 1780000000),
    "lti/2022/nl-20221021-085.xml": (_law("FOR-2022-10-21-85", "LTI/forskrift/2022-10-21-85", "Lov om endringer i strømstønadsloven",
                                          "Prop.144 L (2021–2022), Innst.18 L (2022–2023), Lovvedtak 1 (2022–2023)."), 1779000000),
    "lti/2026/sf-20260619-1133.xml": ("<html><body>en forskrift</body></html>", 1799000000),
}


def test_a_pack_gives_one_record_per_law_file_and_one_link_per_law_decision(tmp_path):
    pack = _pack(tmp_path / "lovtidend-avd1-2026.tar.bz2", FILES)
    manifest = run(tmp_path / "out", [pack], retrieved_at="2026-12-19T00:00:00Z")
    laws = {r["id"]: r for r in map(json.loads, (tmp_path / "out" / "law_origin.jsonl").read_text().splitlines())}
    assert sorted(laws) == ["law_origin:2001-01-05-1", "law_origin:2022-10-21-85", "law_origin:2026-06-19-58"]
    one = laws["law_origin:2026-06-19-58"]
    assert one["law"] == "law:2026-06-19-58" == ids.law_graph_id("2026-06-19-58")  # the id the law graph gives the law
    assert one["changes_laws"] == ["law:2003-07-04-84"] and one["origin_text"] == NEW and one["ministry"] == "Departementet"
    assert one["provenance"]["pack_sha256"] == records.sha256_of(pack) and one["provenance"]["file"] == "lti/2026/nl-20260619-058.xml"
    assert one["provenance"]["field"] == "miscInformation" and one["provenance"]["licence"] == "NLOD 2.0"
    assert laws["law_origin:2001-01-05-1"]["changes_laws"] == ["law:1988-05-13-29"]  # once, and the regulation is not a law
    links = [json.loads(line) for line in (tmp_path / "out" / "law_decision_links.jsonl").read_text().splitlines()]
    assert [(l["from"], l["to"], l["link_class"], l["asserted_by"], l["confidence"]) for l in links] == [
        ("law:2001-01-05-1", "storting:publication:beso-200001-015", "asserted", "lovdata", None),
        ("law:2022-10-21-85", "storting:publication:vedtak-202223-001", "asserted", "lovdata", None),
        ("law:2026-06-19-58", "storting:publication:vedtak-202526-072", "asserted", "lovdata", None)]
    assert links[2]["evidence"] == NEW
    # the contract's rules for links: the kind in `type`, a hashed id, and the method of an asserted link
    assert {l["type"] for l in links} == {"HAR_LOVVEDTAK"} and {l["method"] for l in links} == {"source_asserted"}
    assert all(re.fullmatch(r"link:[0-9a-f]{20}", l["id"]) for l in links) and len({l["id"] for l in links}) == 3
    assert links[2]["id"] == records.link_id("law:2026-06-19-58", "storting:publication:vedtak-202526-072")
    assert all("relation" not in l for l in links)
    assert manifest["ok"] and manifest["laws"] == 3 and manifest["law_decision_links"] == 3
    assert manifest["packs"][0]["law_files"] == 3 and manifest["packs"][0]["newest_law_file"] == "2026-06-09T10:13:20Z"
    assert manifest["law_files_whose_header_id_says_regulation"] == ["law_origin:2022-10-21-85"]
    assert manifest["laws_by_year"]["2026"] == {"laws": 1, "with_innst": 1, "with_lovvedtak": 1, "with_prop": 1}
    assert manifest["licence"]["verified"] is False


def test_a_law_without_a_law_decision_fails_the_run_and_is_named(tmp_path):
    files = {**FILES,
             "lti/2026/nl-20260620-060.xml": (_law("LOV-2026-06-20-60", "LTI/lov/2026-06-20-60", "Lov uten vedtak", "Prop. 1 L (2025–2026)."), 1),
             "lti/2026/nl-20260620-061.xml": (_law("LOV-2026-06-20-61", "LTI/lov/2026-06-20-61", "Lov uten linje", None), 1),
             "lti/2026/nl-20260620-062.xml": (_law("LOV-2026-06-20-62", "LTI/lov/2026-06-20-62", "Lov med rar sesjon", "Lovvedtak 3 (2021–2025)."), 1)}
    manifest = run(tmp_path / "out", [_pack(tmp_path / "p.tar.bz2", files)], retrieved_at="2026-12-19T00:00:00Z")
    assert manifest["failures"] == ["law_without_origin_line", "law_without_law_decision", "law_decision_without_session"]
    assert manifest["laws_without_law_decision"] == ["law_origin:2026-06-20-60"]
    assert manifest["laws_without_origin_line"] == ["law_origin:2026-06-20-61"]
    assert manifest["law_decisions_without_session"] == ["law_origin:2026-06-20-62"] and not manifest["ok"]
    assert manifest["law_decision_links"] == 3  # no link is written for the decision without a session


def test_the_same_law_in_two_packs_fails_the_run(tmp_path):
    first, second = _pack(tmp_path / "a.tar.bz2", FILES), _pack(tmp_path / "b.tar.bz2", FILES)
    assert run(tmp_path / "out", [first, second], retrieved_at="x")["failures"] == ["duplicate_ids"]


def test_the_command_line_says_when_a_pack_cannot_be_read(tmp_path, capsys):
    broken = tmp_path / "broken.tar.bz2"
    broken.write_bytes(b"not a pack")
    assert main(["origin", "--pack", str(broken), "--out", str(tmp_path / "out")]) == 2
    assert "not a readable pack" in capsys.readouterr().err and not (tmp_path / "out").exists()
    assert main(["origin", "--pack", str(_pack(tmp_path / "ok.tar.bz2", FILES)), "--out", str(tmp_path / "out")]) == 0
