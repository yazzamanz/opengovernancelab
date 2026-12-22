"""Brønnøysund's Oppgaveregisteret: forms and the legal basis each states. Forms and bodies here are made up."""

from __future__ import annotations

import json
import re

import pytest

from oppgaveregisteret import forms, links_check
from oppgaveregisteret.__main__ import SourceError, fetch, run
from ogl_ontology.links.asserted import resolve_asserted_links

LAWS = {"2022-05-12-28": "Eksempelloven", "1999-03-26-14": "Eldreloven", "2018-06-15-38": "x"}


class Sections:
    def title(self, lov_id):
        return {"2022-05-12-28": "Lov om eksempler og prøver (eksempelloven) Eksempelloven",
                "2018-06-15-38": "Lov om behandling av personopplysninger (personopplysningsloven) Personopplysningsloven – popplyl"}.get(lov_id)

    def sections(self, lov_id):
        if lov_id == "2018-06-15-38":
            return {"6": ["section:2018-06-15-38:paragraf-6"]}
        return {"42": ["section:2022-05-12-28:paragraf-42"], "3-2b": ["section:2022-05-12-28:kapittel-3-paragraf-2b"]} if lov_id == "2022-05-12-28" else {}


def item(guid="2BD", laws=None, **extra):
    return {"guid": guid, "navn": "Egenerklæring om  noe", "nummer": "RF-1", "statustype": "PUBLISERT",
            "godkjenningsdato": "23.10.2025 08:29:50",
            "eier": {"organisasjonsnummer": 999999999, "etatsnavn": "EKSEMPELTILSYNET"},
            "formaal": {"fritekst": "Kontroll av noe", "kategorier": [{"kode": "KONTROLL_TILSYN", "verdi": "Kontroll og tilsyn"}]},
            "maalgruppe": {"antall": 4619, "gjelderKunVedAnsatte": False,
                           "naeringsgrupper": [{"organisasjonsformer": [], "naeringskoder": [{"verdi": "69.1", "navn": "Juridisk tjenesteyting"}]}]},
            "rapporteringsformer": [{"kode": "NAERING_STAT", "verdi": "næring"}], "nettadresser": ["https://example.org/skjema"],
            "lovhjemler": laws if laws is not None else [
                {"tittel": "Eksempelloven", "henvisning": "§ 42", "dato": "LOV-2022-05-12-28", "forskrifter": []}], **extra}


@pytest.mark.parametrize("reference, numbers", [
    ("§ 11", ["11"]), ("§ 9 og 11", ["9", "11"]), ("§ 7-5 femte ledd", ["7-5"]), ("§10 Opplysningsplikt", ["10"]),
    ("§ 8-20, § 8-21 jfr. § 23-6 bokstav a, § 8-36 jfr. § 23-6 bokstav b", ["8-20", "8-21", "23-6", "8-36"]),
    ("§§ 3-2b, 8-2", ["3-2b", "8-2"]), ("§2-2 og §2-3", ["2-2", "2-3"]), ("§§ 78, 107 og 107d", ["78", "107", "107d"]),
    ("§§ 3-1 (4), 3-5, 8-9, 8-14", ["3-1", "3-5", "8-9", "8-14"]), ("§ 4-11. Deklareringsplikt ved utførsel", ["4-11"]),
    ("§ 7-5 åttende og niende ledd", ["7-5"]), ("§ 10. Opplysningsplikt og § 20. Tvangsmulkt", ["10", "20"]),
    ("§ 5 første ledd nr. 2 og 3", ["5"]), ("§ 10 nr.1, § 12", ["10", "12"]), ("Kapittel 3, § 10.Opplysningsplikt", ["10"]),
    ("§ 2 A-1", ["2 A-1"]), ("§§ 32-41", ["32-41"]),
    # a reference that is numbers with a hyphen and nothing else (issue #314); "1-3" can be one section or three
    ("9-3", ["9-3"]), ("18-9", ["18-9"]), ("2-2 og 2-3", ["2-2", "2-3"]), ("6-7, 10-1, 10-2, 11-4", ["6-7", "10-1", "10-2", "11-4"]),
    ("1-3", []), ("2019-06-21", []), ("kap. 9-3", []), ("22, 23, 24", []),
    # "1-ledd" is the first ledd and not section 1 (issue #314)
    ("§ 8-16, 1-ledd", ["8-16"]), ("§ 8-16, 1. ledd", ["8-16"]), ("§ 5 ledd 2", ["5"]),
    # nothing is read where no § sign stands before the number, or where the number is not a section number
    ("19", []), ("kap. 6", []), ("§7.10", []), ("", []), (None, []),
    # a section of another document named later in the reference is not this document's section
    ("§ 10 jf. forskrift 12. juni 2010 nr. 815 § 3", ["10"]), ("§ 10 jf. merverdiavgiftsloven § 3", ["10"]),
    ("§ 4, jf. lov av 17. juni 2005 nr. 62 § 5", ["4"]), ("statistikkloven § 10", ["10"]),
    # a year is not a section
    ("§ 8-2, 2024", ["8-2"]), ("§ 3 og 1999", ["3"]),
    # a span gives every section from the first to the last, however the signs are written (issue #314)
    ("§ 7-10-34 til § 7-10-37", ["7-10-34", "7-10-35", "7-10-36", "7-10-37"]), ("§ 7-5-10 til § 7-5-12", ["7-5-10", "7-5-11", "7-5-12"]),
    ("§§ 4-1 til 4-3", ["4-1", "4-2", "4-3"]), ("§§ 8-2-1 til 8-2-3", ["8-2-1", "8-2-2", "8-2-3"]), ("§§ 3 - 6", ["3", "4", "5", "6"]),
    ("§§ 22-1 - 22-3", ["22-1", "22-2", "22-3"]), ("§ 12 til og med 14", ["12", "13", "14"]), ("§14-11 - §14-13", ["14-11", "14-12", "14-13"]),
    ("§§ 4-1 til 4-3, 5-1 og 6", ["4-1", "4-2", "4-3", "5-1", "6"]),
    # a letter after a space stays with its number, and what follows it is read (issue #341); the packs say what it is
    ("§ 6 b. Meldeplikt", ["6 b"]), ("§ 27 a. Plikt til å betale LUA-avgift", ["27 a"]), ("§ 2-1 b", ["2-1 b"]), ("§ 11 k", ["11 k"]),
    ("§ 3-8, § 8-2 a, § 8-7", ["3-8", "8-2 a", "8-7"]), ("§§ 45 j, 71, 75", ["45 j", "71", "75"]), ("§ 6-1 a, b, c", ["6-1 a"]),
    ("§ 14 a,c", ["14 a"]), ("§§ 3 a til 3 c", ["3 a", "3 c"]),
    # but not a letter that is a point by its bracket, or a word
    ("§ 16 h)", ["16"]), ("§ 4 i loven", ["4"]), ("§ 4 å melde", ["4"]), ("19 a", []),
    # "$" for "§", and the sign written in words (issue #341)
    ("$10", ["10"]), ("$ 10", ["10"]), ("$4-3 og $10-6", ["4-3", "10-6"]), ("§ 10 og $20", ["10", "20"]), ("paragraf 18", ["18"]),
    ("paragraf 21 1. ledd, 1. punktum", ["21"]), ("Meldeplikt-paragrafene", []), ("$", []),
    # a span that cannot be counted gives its two ends
    ("§§ 3a til 3c", ["3a", "3c"]), ("§§ 4-1 til 5-3", ["4-1", "5-3"]),
])
def test_the_sections_a_reference_states(reference, numbers):
    assert forms.sections_in(reference) == numbers


def test_the_lovdata_address_comes_from_the_date_code():
    assert forms.lovdata_url("LOV-2022-05-12-28") == "https://lovdata.no/lov/2022-05-12-28"
    assert forms.lovdata_url("LOV-1915-08-13-5") == "https://lovdata.no/lov/1915-08-13-5"
    assert forms.lovdata_url("FOR-1996-12-20-1161") == "https://lovdata.no/forskrift/1996-12-20-1161"
    assert forms.lovdata_url("LOV-1915-08-13") == "https://lovdata.no/lov/1915-08-13"
    assert forms.lovdata_url("LOV-1933-05-19-11-1") is None and forms.lovdata_url(None) is None and forms.lovdata_url("§ 4") is None


def test_one_link_per_law_section_and_regulation_with_what_the_source_wrote():
    form, links = forms.build_form(item(laws=[
        {"tittel": "Eksempelloven", "henvisning": "§§ 3-2b, 42 første ledd", "dato": "LOV-2022-05-12-28",
         "forskrifter": [{"tittel": "Eksempelforskriften", "henvisning": None, "dato": "FOR-2023-01-02-3"}]},
        {"tittel": "Eldreloven", "henvisning": None, "dato": "LOV-1999-03-26-14", "forskrifter": []}]), "2026-12-19T00:00:00Z", "NLOD 2.0")
    assert form["id"] == "service:brreg:2BD" and form["type"] == "reporting_form" and form["title"] == "Egenerklæring om noe"
    assert form["owner"] == {"id": "999999999", "id_scheme": "no-orgnr", "name": "EKSEMPELTILSYNET"}
    assert form["target_group"]["industry_codes"] == ["69.1"] and form["legal_link_count"] == 4
    assert [l["target_url"] for l in links] == [
        "https://lovdata.no/lov/2022-05-12-28/§3-2b", "https://lovdata.no/lov/2022-05-12-28/§42",
        "https://lovdata.no/forskrift/2023-01-02-3", "https://lovdata.no/lov/1999-03-26-14"]
    assert [l["target_kind_as_stated"] for l in links] == ["law", "law", "regulation", "law"]
    first = links[0]
    assert first["type"] == "service_legal_link" and first["asserted_by"] == "source" and first["service_id"] == form["id"]
    assert first["reference_as_written"] == "§§ 3-2b, 42 første ledd" and first["date_code_as_written"] == "LOV-2022-05-12-28"
    assert links[2]["under_law_date_code"] == "LOV-2022-05-12-28"
    assert len({l["id"] for l in links}) == 4 and all(l["id"].startswith("link:") for l in links)


def test_a_reference_without_a_section_sign_gives_a_link_to_the_law_only():
    _, links = forms.build_form(item(laws=[{"tittel": "Eksempelloven", "henvisning": "19", "dato": "LOV-2022-05-12-28", "forskrifter": []}]), "t", "x")
    assert [l["target_url"] for l in links] == ["https://lovdata.no/lov/2022-05-12-28"]
    assert links[0]["reference_without_a_section_sign"] is True and links[0]["sections_read_from_reference"] == []


def test_a_section_written_without_a_sign_gets_its_link_and_the_mark():
    """Energilovforskriften, as a form in the register states it (issue #314)."""
    _, links = forms.build_form(item(laws=[{"tittel": "Energiloven", "henvisning": None, "dato": "LOV-1990-06-29-50", "forskrifter": [
        {"tittel": "Energilovforskriften", "henvisning": "9-3", "dato": "FOR-1990-12-07-959"}]}]), "t", "x")
    assert links[1]["target_url"] == "https://lovdata.no/forskrift/1990-12-07-959/§9-3"
    assert links[1]["reference_without_a_section_sign"] is True and links[1]["reference_may_be_a_span"] is False


def test_a_number_that_can_be_one_section_or_a_span_stays_on_the_document():
    _, links = forms.build_form(item(laws=[{"tittel": "Eksempelloven", "henvisning": "1-3", "dato": "LOV-2022-05-12-28", "forskrifter": []}]), "t", "x")
    assert [(l["target_url"], l["reference_may_be_a_span"]) for l in links] == [("https://lovdata.no/lov/2022-05-12-28", True)]


class Pack:
    """The sections of three documents in the packs of 19 December 2026 that begin with the number the form states."""
    HAS = {"1976-06-11-79": {"6": ["section:1976-06-11-79:paragraf-12"], "6a": ["section:1976-06-11-79:paragraf-13"],
                             "6b": ["section:1976-06-11-79:paragraf-14"]},
           "2014-06-20-43": {"11": ["section:2014-06-20-43:kapittel-2-paragraf-6"]},
           "1993-12-21-1219": {"27": ["section:1993-12-21-1219:kapittel-6-paragraf-2"], "27a": ["section:1993-12-21-1219:kapittel-6-paragraf-3"]}}

    def sections(self, lov_id):
        return self.HAS.get(lov_id)

    def folder(self, lov_id):
        return "sf" if lov_id in self.HAS else None

    def title(self, lov_id):
        return None


@pytest.mark.parametrize("code, reference, address, lands_on, note", [
    # the pack has § 6 b and § 27 a: the link goes there, and not to § 6 and § 27
    ("LOV-1976-06-11-79", "§ 6 b. Meldeplikt", "lov/1976-06-11-79/§6b", "section:1976-06-11-79:paragraf-14", "read_as_a_part_of_the_number"),
    ("FOR-1993-12-21-1219", "§ 27 a. Plikt til å betale LUA-avgift", "forskrift/1993-12-21-1219/§27a",
     "section:1993-12-21-1219:kapittel-6-paragraf-3", "read_as_a_part_of_the_number"),
    # helseregisterloven has no § 11 k: it is point k in § 11
    ("LOV-2014-06-20-43", "§ 11 k", "lov/2014-06-20-43/§11", "section:2014-06-20-43:kapittel-2-paragraf-6", "is_no_section_in_the_pack"),
    # merkevareloven of 1956 and a regulation that are not in the packs: not known, so nothing is moved
    ("LOV-1956-12-07-1", "§ 4 c", "lov/1956-12-07-1/§4", "law:1956-12-07-1", "not_looked_up"),
    ("FOR-2016-09-05-1035", "§ 4 c", "forskrift/2016-09-05-1035/§4", "forskrift:2016-09-05-1035", "not_looked_up"),
])
def test_a_letter_after_a_space_is_looked_up_before_the_link_moves(code, reference, address, lands_on, note):
    """Statements as the register's forms write them (issue #341)."""
    stated = {"tittel": None, "henvisning": reference, "dato": code}
    _, links = forms.build_form(item(laws=[{**stated, "forskrifter": []}]), "t", "x")
    plain = address.rstrip("abk")
    assert [l["target_url"] for l in links] == [f"https://lovdata.no/{plain}"] and links[0]["section_with_the_letter_after_a_space"]
    got = resolve_asserted_links(links, Pack(), {"1976-06-11-79": None, "2014-06-20-43": None}, Pack())[0]
    assert (got["target_url"], got["to"]) == (f"https://lovdata.no/{address}", lands_on)
    assert got["section_number"] == address.split("§")[1] and got["reference_as_written"] == reference
    assert [n for n in got["resolution_notes"] if n.startswith("letter_after_a_space")] == [f"letter_after_a_space_{note}"]


def test_two_letters_on_one_number_are_two_links():
    _, links = forms.build_form(item(laws=[{"tittel": None, "henvisning": "§ 6, § 6 a og § 6 b", "dato": "LOV-1976-06-11-79", "forskrifter": []}]), "t", "x")
    assert [l["section_with_the_letter_after_a_space"] for l in links] == [None, "6a", "6b"] and len({l["id"] for l in links}) == 3
    got = resolve_asserted_links(links, Pack(), {"1976-06-11-79": None})
    assert [r["section_number"] for r in got] == ["6", "6a", "6b"]


def test_an_address_the_source_wrote_out_is_used_as_it_is():
    _, links = forms.build_form(item(laws=[{"tittel": "Eksempelloven", "henvisning": "https://lovdata.no/lov/2022-05-12-28/§42.",
                                            "dato": "LOV-2022-05-12-28", "forskrifter": []}]), "t", "x")
    assert [(l["target_url"], l["pattern"]) for l in links] == [("https://lovdata.no/lov/2022-05-12-28/§42", "address_in_reference")]


def test_a_date_code_that_cannot_be_read_gives_a_link_without_a_target():
    _, links = forms.build_form(item(laws=[{"tittel": "Noe", "henvisning": "§ 1", "dato": "LOV-1933-05-19-11-1", "forskrifter": []}]), "t", "x")
    assert links[0]["target_url"] is None and links[0]["pattern"] == "no_readable_target" and links[0]["date_code_as_written"] == "LOV-1933-05-19-11-1"


@pytest.mark.parametrize("reference, spans", [
    ("§ 7-10-34 til § 7-10-37", ["7-10-34 til § 7-10-37"]), ("§§ 3a til 3c", ["3a til 3c"]),
    ("§§ 4-1 til 4-3", ["4-1 til 4-3"]), ("§§ 7-10-9 til 7-10-12", ["7-10-9 til 7-10-12"]), ("§§ 11-2 til 11-5", ["11-2 til 11-5"]),
    ("§§ 3 - 6", ["3 - 6"]), ("§§ 8 - 9", ["8 - 9"]), ("§§ 22-1 - 22-5", ["22-1 - 22-5"]), ("§§ 7-3-3 til 7-3-5", ["7-3-3 til 7-3-5"]),
    ("§§ 4-1 til 4-3, 5-1 og 6", ["4-1 til 4-3"]), ("§ 4 og 5", []), ("§§ 32-41", []),
])
def test_spans_are_kept_as_written_and_each_section_gets_a_link(reference, spans):
    assert forms.read_reference(reference)["spans"] == spans
    _, links = forms.build_form(item(laws=[{"tittel": "Eksempelloven", "henvisning": reference, "dato": "LOV-2022-05-12-28", "forskrifter": []}]), "t", "x")
    if spans:
        assert all(l["spans_as_written"] == spans and "/§" in l["target_url"] for l in links)
        assert all(l["reference_may_be_a_span"] == (reference == "§§ 3a til 3c") for l in links)  # only what is not counted out
        # a link says when the reference does not write its section's number
        for l in links:
            assert l["section_between_the_ends_of_a_span"] == (l["target_url"].split("/§")[1] not in re.findall(r"[\w-]+", reference))
    resolved = resolve_asserted_links(links, Sections(), LAWS)
    assert [r["reference_may_be_a_span"] for r in resolved] == [l["reference_may_be_a_span"] for l in links]
    assert all(r["reference_as_written"] == reference for r in resolved)


def test_a_reference_with_several_addresses_gives_one_link_per_address():
    reference = "https://lovdata.no/lov/2003-12-19-124/§18 og https://lovdata.no/lov/2003-12-19-124/§19"
    _, links = forms.build_form(item(laws=[{"tittel": "Matloven", "henvisning": reference, "dato": "LOV-2003-12-19-124", "forskrifter": []}]), "t", "x")
    assert [l["target_url"] for l in links] == ["https://lovdata.no/lov/2003-12-19-124/§18", "https://lovdata.no/lov/2003-12-19-124/§19"]
    assert all(l["pattern"] == "address_in_reference" and l["target_url_built_by"] is None for l in links)


def test_a_built_address_names_no_folder_of_lovdatas_site():
    _, links = forms.build_form(item(laws=[{"tittel": "Eksempelloven", "henvisning": "§ 42", "dato": "LOV-2022-05-12-28", "forskrifter": [
        {"tittel": "Lokal forskrift", "henvisning": "§ 11", "dato": "FOR-2016-09-05-1035"}]}]), "t", "x")
    assert [l["target_url"] for l in links] == ["https://lovdata.no/lov/2022-05-12-28/§42", "https://lovdata.no/forskrift/2016-09-05-1035/§11"]
    assert all(l["target_url_built_by"] == "connector" for l in links)
    assert not any(folder in l["target_url"] for l in links for folder in ("/SF/", "/NL/", "/dokument/", "/DEL/"))


def test_a_span_written_with_two_section_signs_is_kept_as_written_and_marked():
    _, links = forms.build_form(item(laws=[{"tittel": "Eksempelloven", "henvisning": "§§ 32-41", "dato": "LOV-2022-05-12-28", "forskrifter": []}]), "t", "x")
    assert links[0]["target_url"].endswith("/§32-41") and links[0]["reference_may_be_a_span"] is True


def test_the_existing_resolver_reads_the_links_and_infers_nothing():
    _, links = forms.build_form(item(laws=[
        {"tittel": "Eksempelloven", "henvisning": "§ 42 og § 99", "dato": "LOV-2022-05-12-28", "forskrifter": [
            {"tittel": "Eksempelforskriften", "henvisning": None, "dato": "FOR-2023-01-02-3"}]},
        {"tittel": "Opphevet lov", "henvisning": "§ 4", "dato": "LOV-1970-01-16-1", "forskrifter": []}]), "t", "x")
    resolved = resolve_asserted_links(links, Sections(), LAWS)
    assert len(resolved) == len(links) == 4
    by_url = {r["target_url"].split("lovdata.no/")[1]: r for r in resolved}
    found = by_url["lov/2022-05-12-28/§42"]
    assert (found["to"], found["target_granularity"], found["target_status"]) == ("section:2022-05-12-28:paragraf-42", "section", "current")
    assert found["type"] == "HAR_LOVHJEMMEL" and found["link_class"] == "asserted" and found["confidence"] is None
    missing = by_url["lov/2022-05-12-28/§99"]
    assert missing["target_granularity"] == "law" and "section_not_found_in_law_graph" in missing["resolution_notes"]
    assert by_url["lov/1970-01-16-1/§4"]["target_status"] == "not_in_current_pack"
    assert by_url["forskrift/2023-01-02-3"]["target_status"] == "unverified"


class Api:
    def __init__(self, items, stated=None):
        self.items, self.stated, self.asked = items, stated, []

    def __call__(self, address):
        self.asked.append(address)
        start = int(address.split("start=")[1].split("&")[0])
        count = int(address.split("antall=")[1])
        return {"start": start, "antall": len(self.items[start:start + count]),
                "maxAntall": self.stated if self.stated is not None else len(self.items), "skjema": self.items[start:start + count]}


def test_run_reads_every_page_and_writes_forms_links_and_a_manifest(tmp_path):
    api = Api([item(guid=f"G{n}") for n in range(1203)])
    manifest = run(tmp_path, get=api, retrieved_at="2026-12-19T00:00:00Z")
    assert len(api.asked) == 3 and all(a.startswith(forms.API + "?start=") for a in api.asked)
    assert manifest["ok"] and manifest["forms"] == manifest["forms_stated_by_the_source"] == 1203
    assert manifest["legal_links"] == 1203 and manifest["law_links_with_a_section"] == 1203 and manifest["licence"]["verified"] is False
    lines = (tmp_path / "oppgaveregisteret_legal_links.jsonl").read_text().splitlines()
    assert len(lines) == 1203 and json.loads(lines[0])["type"] == "service_legal_link"
    body = (tmp_path / "oppgaveregisteret_forms.jsonl").read_bytes()
    assert manifest["outputs"]["oppgaveregisteret_forms.jsonl"]["bytes"] == len(body)


def test_run_fails_its_checks_on_a_short_count_a_duplicate_and_a_form_without_owner(tmp_path):
    no_owner = item(guid="B"); no_owner["eier"] = {}
    manifest = run(tmp_path, get=Api([item(guid="A"), item(guid="A"), no_owner, {"guid": None, "navn": "x"}], stated=9), retrieved_at="t")
    assert manifest["ok"] is False
    assert set(manifest["failures"]) == {"count_differs_from_what_the_source_states", "forms_without_id_or_name", "duplicate_ids",
                                         "duplicate_link_ids", "forms_without_an_owner"}


def test_an_answer_that_is_not_a_list_of_forms_stops_the_run():
    with pytest.raises(SourceError):
        fetch(lambda address: {"feil": "x"})


def test_no_field_for_a_person_is_read():
    extra = item(kontaktperson={"navn": "Kari Eksempel"}, saksbehandler="Ola Eksempel")
    form, links = forms.build_form(extra, "t", "x")
    assert "Eksempel" not in json.dumps([form, links], ensure_ascii=False).replace("Eksempelloven", "").replace("EKSEMPELTILSYNET", "")


def test_a_title_that_names_another_law_than_the_code_is_marked_and_the_target_is_not_corrected():
    from ogl_ontology.links.asserted import summarise, title_names_another_document
    # as in the register: the form writes matloven, and the date code is that of personopplysningsloven
    _, links = forms.build_form(item(laws=[
        {"tittel": "Lov om matproduksjon og mattrygghet mv. (matloven)", "henvisning": "§ 6", "dato": "LOV-2018-06-15-38", "forskrifter": []},
        {"tittel": "Eksempellova", "henvisning": "§ 42", "dato": "LOV-2022-05-12-28", "forskrifter": []}]), "t", "x")
    wrong, right = resolve_asserted_links(links, Sections(), LAWS)
    assert wrong["to"] == "section:2018-06-15-38:paragraf-6" and wrong["target_status"] == "current"  # follows the code, as stated
    assert wrong["title_as_written_names_another_document"] is True and "title_as_written_names_another_law" in wrong["resolution_notes"]
    assert wrong["title_as_written"].startswith("Lov om matproduksjon") and "personopplysninger" in wrong["title_of_target"]
    assert right["title_as_written_names_another_document"] is False and "title_as_written_names_another_law" not in right["resolution_notes"]
    counted = summarise([wrong, right])
    assert counted["title_as_written_names_another_law"] == 1 and counted["titles_compared"] == 2
    assert title_names_another_document("Statistikkloven", "Lov om folkeregistrering (folkeregisterloven)") is True
    assert title_names_another_document("Lov om folkeregistrering", "Lov om folkeregistrering (folkeregisterloven)") is False
    assert title_names_another_document(None, "Lov om noe") is None and title_names_another_document("Lov om", "Lov om noe") is None


def test_links_from_a_source_without_titles_are_not_compared():
    link = {"id": "link:1", "service_id": "service:x:1", "service_uri": "u", "target_url": "https://lovdata.no/lov/2022-05-12-28/§42"}
    got = resolve_asserted_links([link], Sections(), LAWS)[0]
    assert got["title_as_written_names_another_document"] is None and got["title_of_target"] is None


# --- what the form asks for, how long it takes, and its web address ----------------------------------------------

RICH = dict(
    tidsbruk={"elektronisk": 5, "papir": 10, "antallPrAar": 882, "prosentandelPapir": 34},
    skjemainnhold=[{"kode": "KONTAKTINFO", "verdi": "Kontaktinformasjon"}, {"kode": "REGNSKAP", "verdi": "Regnskapsopplysninger"}],
    skjemainnholdAndreOpplysninger="- Areal\r\n-  Kart", vedleggskrav={"fritekst": "Faktura.", "kategorier": [{"kode": "ANNET", "verdi": "Annet krav til vedlegg"}]},
    datakilder=[{"navn": "Enhetsregisteret", "eier": {"etatsnavn": "X"}}], medium={"kode": "BEGGEDELER", "verdi": "Både elektronisk og på papir"},
    bruksomraader=[{"navn": "Periodisk rapportering", "antallPerioderPrAar": 1.0, "tidsfrister": [{"date": "01", "month": "02"}], "soknadstype": {"kode": "", "verdi": ""}}])


def test_what_the_register_says_of_a_form_is_lifted_out_in_its_own_words():
    content = forms.build_form(item(**RICH), "t", "x")[0]["content"]
    assert content["asks_for"] == ["Kontaktinformasjon", "Regnskapsopplysninger"] and content["asks_for_as_written"] == "- Areal\n- Kart"
    assert content["attachments_as_written"] == "Faktura." and content["reuses"] == ["Enhetsregisteret"] and content["purposes"] == ["Kontroll og tilsyn"]
    (occasion,) = content["occasions"]
    assert (occasion["kind"], occasion["times_per_year"], occasion["deadlines"], occasion["application"]) == ("Periodisk rapportering", 1.0, ["02-01"], None)
    assert content["industries"] == [{"code": "69.1", "title": "Juridisk tjenesteyting"}]


@pytest.mark.parametrize("electronic, paper, submissions, share, hours", [
    (5, 10, 882, 34, 98.5), (60, None, 10, 0, 10.0), (None, 30, 10, 100, 5.0), (60, 0, 10, 50, 10.0), (None, None, 10, 0, None), (0, None, 10, 0, None), (5, None, None, 0, None)])
def test_the_hours_are_the_registers_minutes_times_its_submissions(electronic, paper, submissions, share, hours):
    assert forms.hours_per_year(electronic, paper, submissions, share) == hours


def test_a_form_without_the_new_fields_says_nothing_of_them():
    content = forms.build_form(item(), "t", "x")[0]["content"]
    assert content["hours_per_year"] is None and content["asks_for"] == content["occasions"] == content["reuses"] == []


def test_an_address_gets_its_scheme_and_a_dead_one_is_named_with_the_day():
    checked = {"checked_on": "2026-12-22", "not_found": ["https://example.org/borte"]}
    form, _ = forms.build_form(item(nettadresser=["https://example.org/borte", "www.altinn.no", " "]), "t", "x", checked)
    assert form["web_addresses"] == ["https://example.org/borte", "https://www.altinn.no"]
    assert form["web_addresses_not_found"] == ["https://example.org/borte"] and form["web_addresses_checked_on"] == "2026-12-22"


def test_only_not_found_and_gone_count_as_dead_and_lovdata_is_never_asked():
    answers = {"https://a.no/1": 404, "https://a.no/2": 200, "https://b.no/": 403, "https://c.no/": None, "https://d.no/": 410}
    asked = []
    found = links_check.check([*answers, "https://a.no/1", "https://lovdata.no/lov/1", "https://www.lovdata.no/x"], "2026-12-22", lambda a: asked.append(a) or answers[a], pause=0)
    assert found == {"checked_on": "2026-12-22", "addresses_asked": 5, "not_found": ["https://a.no/1", "https://d.no/"]} and sorted(asked) == sorted(answers)


def test_the_kept_list_of_dead_addresses_can_be_read():
    kept = links_check.kept()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", kept["checked_on"]) and 0 < len(kept["not_found"]) < kept["addresses_asked"]
    assert all("://" in a for a in kept["not_found"]) and kept["not_found"] == sorted(set(kept["not_found"]))
