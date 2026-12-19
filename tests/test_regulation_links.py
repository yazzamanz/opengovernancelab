"""Stated links to regulations, looked up in the pack of central regulations (issue #89)."""

from __future__ import annotations

import io
import tarfile

from ogl_ontology.links.asserted import PackRegulationIndex, resolve_asserted_link, resolve_asserted_links, summarise

LAWS = {"2011-06-24-30": "https://lovdata.no/eli/lov/2011/06/24/30"}
REG = "1995-02-09-114"


class FakeIndex:
    def __init__(self, documents):
        self.documents = documents  # id -> (folder, title, {number: [section ids]} or None)

    def folder(self, lov_id):
        return self.documents[lov_id][0] if lov_id in self.documents else None

    def title(self, lov_id):
        return self.documents[lov_id][1] if lov_id in self.documents else None

    def sections(self, lov_id):
        return self.documents[lov_id][2] if lov_id in self.documents else None


LAW_INDEX = FakeIndex({"2011-06-24-30": ("nl", "Lov om kommunale helse- og omsorgstjenester", {"3-1": ["section:2011-06-24-30:p1"]})})
REGULATIONS = FakeIndex({
    REG: ("sf", "Forskrift om registrering av juridiske personer m.m. i Enhetsregisteret", {"3": [f"section:{REG}:p3"], "9": [f"section:{REG}:a", f"section:{REG}:b"]}),
    "2003-01-01-5": ("del", "Delegering av myndighet etter en oppdiktet lov", {}),
    "2010-04-29-611": ("sf", "Forskrift om oppdiktet fangst", {"1": ["section:2010-04-29-611:p1"]}),
})


def link(target_url, title=None, n=1):
    return {"id": f"link:{n:020x}", "type": "service_legal_link", "service_id": "service:brreg:101",
            "service_uri": "https://data.brreg.no/oppgaveregisteret/api/skjema/101", "pattern": "date_code_and_reference",
            "predicate": "https://data.brreg.no/oppgaveregisteret#lovhjemmel", "target_url": target_url, "title_as_written": title,
            "asserted_by": "source", "provenance": {"source": "oppgaveregisteret"}}


def resolve(url, title=None, regulations=REGULATIONS):
    return resolve_asserted_link(link(url, title), LAW_INDEX, LAWS, regulations)


def test_without_the_regulations_pack_a_regulation_is_unverified_as_before():
    got = resolve(f"https://lovdata.no/forskrift/{REG}/§3", regulations=None)
    assert (got["target_status"], got["to"], got["target_collection"]) == ("unverified", f"forskrift:{REG}", None)
    assert got["resolution_notes"] == ["regulation_not_checked_against_pack", "regulation_section_not_looked_up"]


def test_a_regulation_in_the_pack_is_current_and_its_section_is_looked_up():
    got = resolve(f"https://lovdata.no/forskrift/{REG}/§3", "Forskrift om registrering i Enhetsregisteret")
    assert (got["target_status"], got["target_granularity"], got["to"]) == ("current", "section", f"section:{REG}:p3")
    assert got["to_document"] == f"forskrift:{REG}" and got["target_collection"] == "sf"
    assert got["title_as_written_names_another_document"] is False and got["resolution_notes"] == []
    assert got["link_class"] == "asserted" and got["confidence"] is None


def test_a_section_the_regulation_does_not_have_stays_at_the_regulation():
    got = resolve(f"https://lovdata.no/forskrift/{REG}/§77")
    assert (got["target_status"], got["target_granularity"], got["to"]) == ("current", "forskrift", f"forskrift:{REG}")
    assert got["resolution_notes"] == ["section_not_found_in_regulation"]
    twice = resolve(f"https://lovdata.no/forskrift/{REG}/§9")
    assert twice["resolution_notes"] == ["section_number_ambiguous_in_regulation"] and len(twice["section_candidates"]) == 2


def test_a_regulation_not_in_the_pack_is_marked_and_never_called_repealed():
    got = resolve("https://lovdata.no/forskrift/1999-09-09-999/§2")
    assert (got["target_status"], got["to"], got["target_granularity"]) == ("not_in_current_pack", "forskrift:1999-09-09-999", "forskrift")
    assert got["resolution_notes"] == ["regulation_not_in_central_pack", "section_not_looked_up_regulation_not_in_pack"]
    assert "repeal" not in str(got).lower() and "opphev" not in str(got).lower()


def test_the_folder_is_told_and_a_title_that_names_another_regulation_is_marked_not_corrected():
    got = resolve("https://lovdata.no/forskrift/2003-01-01-5", "Forskrift om skipsmåling")
    assert (got["target_status"], got["target_collection"], got["to"]) == ("current", "del", "forskrift:2003-01-01-5")
    assert got["title_as_written_names_another_document"] is True
    assert got["resolution_notes"] == ["title_as_written_names_another_regulation"]


def test_a_code_that_says_law_with_a_number_a_regulation_has_is_marked_and_still_points_at_the_law_code():
    got = resolve("https://lovdata.no/lov/2010-04-29-611")
    assert (got["to"], got["to_document"], got["target_status"]) == ("law:2010-04-29-611", "law:2010-04-29-611", "not_in_current_pack")
    assert got["regulation_with_the_same_number"] == {"id": "forskrift:2010-04-29-611", "collection": "sf", "title": "Forskrift om oppdiktet fangst"}
    assert got["resolution_notes"] == ["law_not_in_current_pack", "code_says_law_and_a_regulation_has_this_number"]
    other = resolve("https://lovdata.no/lov/1950-01-01-1")
    assert other["regulation_with_the_same_number"] is None and other["resolution_notes"] == ["law_not_in_current_pack"]
    unchecked = resolve("https://lovdata.no/lov/2010-04-29-611", regulations=None)
    assert unchecked["regulation_with_the_same_number"] is None


def test_summary_counts_regulations_apart():
    links = [link(f"https://lovdata.no/forskrift/{REG}/§3", n=1), link("https://lovdata.no/forskrift/1999-09-09-999", n=2),
             link("https://lovdata.no/forskrift/2003-01-01-5", "Forskrift om skipsmåling", n=3), link("https://lovdata.no/lov/2010-04-29-611", n=4),
             link("https://lovdata.no/lov/2011-06-24-30/§3-1", n=5)]
    records = resolve_asserted_links(links, LAW_INDEX, LAWS, REGULATIONS)
    assert len(records) == 5
    summary = summarise(records)
    assert summary["regulation_links"] == {
        "links": 3, "regulations": 3, "in_the_central_pack": 2, "not_in_the_central_pack": 1, "not_checked": 0,
        "by_collection": {"del": 1, "sf": 1}, "with_a_stated_section": 1, "resolved_to_section_node": 1,
        "regulations_not_in_the_central_pack": ["forskrift:1999-09-09-999"]}
    assert summary["code_says_law_and_a_regulation_has_this_number"] == ["law:2010-04-29-611"]
    assert summary["title_as_written_names_another_regulation"] == 1 and summary["title_as_written_names_another_law"] == 0
    assert summary["target_status"] == {"current": 3, "not_in_current_pack": 2}


def test_pack_index_reads_the_file_names_of_the_regulations_pack(tmp_path):
    pack = tmp_path / "regs.tar.bz2"
    with tarfile.open(pack, "w:bz2") as archive:
        for name in ("sf/sf-19950209-0114.xml", "del/sf-20030101-0005.xml", "sf/readme.txt"):
            info = tarfile.TarInfo(name)
            info.size = 3
            archive.addfile(info, io.BytesIO(b"<x>"))
    index = PackRegulationIndex(pack)
    assert index.folder("1995-02-09-114") == "sf" and index.folder("2003-01-01-5") == "del" and index.folder("1999-09-09-999") is None
    assert index.member("1995-02-09-114") == "sf/sf-19950209-0114.xml"


def test_a_number_written_after_a_double_section_sign_is_not_looked_up():
    """"§§ 3-9" can be section 3-9 or sections 3 to 9. Where a section 3-9 exists the link would land on it."""
    index = FakeIndex({REG: ("sf", "Forskrift om registrering", {"3-9": [f"section:{REG}:p39"], "3": [f"section:{REG}:p3"]})})
    span = {**link(f"https://lovdata.no/forskrift/{REG}/§3-9"), "reference_as_written": "§§ 3-9", "reference_may_be_a_span": True}
    got = resolve_asserted_link(span, LAW_INDEX, LAWS, index)
    assert (got["to"], got["target_granularity"], got["target_status"]) == (f"forskrift:{REG}", "forskrift", "current")
    assert got["resolution_notes"] == ["section_not_looked_up_number_may_be_a_span"]
    # the same number without the double sign is looked up, and so is another section of a reference that holds a span elsewhere
    plain = {**link(f"https://lovdata.no/forskrift/{REG}/§3-9"), "reference_as_written": "§ 3-9", "reference_may_be_a_span": False}
    assert resolve_asserted_link(plain, LAW_INDEX, LAWS, index)["to"] == f"section:{REG}:p39"
    for written in ("Kapittel 3, §§ 3-9 flg", "§§ 3-9 til 3-12", "§§ 3-9, 3-10", "§§ 3-9 og 3-10", "§§ 3-9 - 3-12"):   # the first of several: looked up
        first = {**link(f"https://lovdata.no/forskrift/{REG}/§3-9"), "reference_as_written": written, "reference_may_be_a_span": True}
        assert resolve_asserted_link(first, LAW_INDEX, LAWS, index)["to"] == f"section:{REG}:p39", written
    other = {**link(f"https://lovdata.no/forskrift/{REG}/§3"), "reference_as_written": "§ 3, §§ 11-2 til 11-5", "reference_may_be_a_span": True}
    assert resolve_asserted_link(other, LAW_INDEX, LAWS, index)["to"] == f"section:{REG}:p3"


def test_a_number_that_is_a_heading_over_a_group_of_sections_lands_on_no_single_section():
    """Skatteforvaltningsforskriften: "§ 7-6" is a heading over §§ 7-6-1 to 7-6-7. There is no section 7-6."""
    class WithGroups(FakeIndex):
        def groups(self, lov_id):
            return {"7-6": [{"anchor": "kapittel-6-kapittel-4", "chapter": f"chapter:{REG}:kapittel-6-kapittel-4"}]} if lov_id == REG else {}

    index = WithGroups({REG: ("sf", "Forskrift om registrering", {"7-6-1": [f"section:{REG}:a"], "7-6-2": [f"section:{REG}:b"]})})
    got = resolve_asserted_link(link(f"https://lovdata.no/forskrift/{REG}/§7-6"), LAW_INDEX, LAWS, index)
    assert (got["to"], got["target_granularity"], got["target_status"]) == (f"forskrift:{REG}", "forskrift", "current")
    assert got["resolution_notes"] == ["number_names_a_group_of_sections"] and got["section_group"] == [{"anchor": "kapittel-6-kapittel-4", "chapter": f"chapter:{REG}:kapittel-6-kapittel-4"}]
    inside = resolve_asserted_link(link(f"https://lovdata.no/forskrift/{REG}/§7-6-1"), LAW_INDEX, LAWS, index)
    assert inside["to"] == f"section:{REG}:a" and inside["section_group"] is None
    missing = resolve_asserted_link(link(f"https://lovdata.no/forskrift/{REG}/§7-9"), LAW_INDEX, LAWS, index)
    assert missing["resolution_notes"] == ["section_not_found_in_regulation"] and missing["section_group"] is None


def test_group_elements_are_found_in_the_packs_own_markup():
    from ogl_ontology.links.asserted import _ATTRIBUTE_RE, _GROUP_ELEMENT_RE
    page = ('<section class="section" data-name="§7-6" id="kapittel-6-kapittel-4" data-lovdata-URL="x"><h3>§ 7-6. Oppdragstakere</h3>'
            '<article class="legalArticle" data-name="§7-6-1" id="p1"></article></section>'
            '<section class="section" data-name="kapA" id="kapittel-6-kapittel-8-kapittel-1"></section>')
    found = [(_ATTRIBUTE_RE["data-name"].search(m.group(0)).group(1), _ATTRIBUTE_RE["id"].search(m.group(0)).group(1)) for m in _GROUP_ELEMENT_RE.finditer(page)]
    assert found == [("§7-6", "kapittel-6-kapittel-4")]            # an article is a section, not a group; "kapA" carries no section sign
