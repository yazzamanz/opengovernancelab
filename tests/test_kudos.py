"""The government's bills at Kudos: which are read, and what is kept of one (issue #574). No network. The bills are made
up and set in two columns as the real ones are; one page is a real one."""

from __future__ import annotations

import gzip
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from kudos import bills, people, remarks
from kudos.__main__ import Fetcher, Site, SourceError, run_bills
from kudos.pdf import NotRead, lines
from ogl_publish.steps.legalsources import held_back
from stortinget import recommendations

UUID = "00000000-0000-4000-8000-{:012d}"
HEADS = ("uuid", "type", "title", "abstract", "language", "external_public_url", "publish_date", "file_urls", "publishers", "owners")


def pdf(*pages: list[tuple[int, int, str, int, str]]) -> bytes:
    """A PDF with lines set in the order given: (x, y, font, size, text). Font B is the text's, H the headings', I italic."""
    fonts = {"B": "CenturyOldStyle-Regular", "H": "MyriadPro-Bold", "I": "CenturyOldStyle-Italic"}
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    names = {}
    for key, name in fonts.items():
        objects.append(f"<< /Type /Font /Subtype /Type1 /BaseFont /{name} /Encoding /WinAnsiEncoding >>".encode())
        names[key] = len(objects)
    resources = " ".join(f"/{k} {n} 0 R" for k, n in names.items())
    kids = []
    for page in pages:
        body = b"\n".join(f"BT /{font} {size} Tf {x} {y} Td (".encode() + text.replace("(", r"\(").replace(")", r"\)").encode("cp1252") + b") Tj ET" for x, y, font, size, text in page)
        objects.append(b"<< /Length %d >>\nstream\n" % len(body) + body + b"\nendstream")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << {resources} >> >> /Contents {len(objects)} 0 R >>".encode())
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    out, places = b"%PDF-1.4\n", []
    for n, body in enumerate(objects, start=1):
        places.append(len(out))
        out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    table = b"".join(b"%010d 00000 n \n" % at for at in places)
    return out + b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1) + table + b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, len(out))


def column(x: int, top: int, *said: tuple[str, str]) -> list[tuple[int, int, str, int, str]]:
    return [(x, top - 13 * n, font, (16 if text[1:2] == " " else 14) if font == "H" else 11, text) for n, (font, text) in enumerate(said)]


REMARKS = [
    (60, 800, "H", 9, "26 Prop. 7 L 2024–2025"),
    *column(60, 760, ("H", "9 Merknader til de enkelte bestemmelsene"), ("H", "9.1 Endringer i prøveloven"), ("I", "Til § 4"), ("B", "Paragrafen gir kommunen en plikt til å prøve saken på"),
            ("B", "nytt. Det følger av § 5 at fristen er fire uker etter vedta-"), ("B", "ket.")),
    *column(310, 760, ("I", "Til § 5 første ledd ny bokstav d"), ("B", "Bokstaven er ny og gjelder dem som har klaget før de"), ("B", "fikk svar fra kommunen om saken sin."), ("I", "Til § 6"), ("I", "Til § 7"),
            ("B", "Se Kari Testesen sin artikkel om emnet i tidsskriftet."), ("B", "Justis- og prøvedepartementet"), ("B", "t i l r å r :")),
]
LAW = column(60, 760, ("H", "Forslag til lov om endringer i prøveloven"), ("I", "§ 4 Plikt til ny prøving"), ("B", "Kommunen skal prøve saken på nytt innen fire uker."), ("B", "§ 5 første ledd ny bokstav d skal lyde:"), ("B", "d) den som har klaget"))
CONSULTED = column(60, 760, ("H", "5 Høringsinstansenes syn"), ("I", "§ 4 Plikt til ny prøving"), ("B", "Mange av dem som svarte, var enige i forslaget om dette."), ("B", "Noen mente at fristen burde være lengre enn fire uker."))
BILL = pdf(CONSULTED, REMARKS, LAW)


def test_the_two_columns_are_read_one_after_the_other_and_each_text_stands_under_its_own_heading():
    record = bills.read({"id": "x"}, BILL)
    found = {p["heading"]: p for p in record["passages"]}
    assert list(found) == ["Til § 4", "Til § 5 første ledd ny bokstav d", "Til § 6", "Til § 7"]
    assert found["Til § 4"]["text"] == "Paragrafen gir kommunen en plikt til å prøve saken på nytt. Det følger av § 5 at fristen er fire uker etter vedtaket."
    assert found["Til § 4"]["under"] == ["9 Merknader til de enkelte bestemmelsene", "9.1 Endringer i prøveloven"] and found["Til § 4"]["page"] == 2
    assert found["Til § 5 første ledd ny bokstav d"]["text"].startswith("Bokstaven er ny") and found["Til § 6"]["text"] == "", "a heading with no text does not get the next one's"


def test_a_page_of_a_real_bill_gives_each_section_its_own_text():
    """Page 26 of Prop. 126 L (2018–2019), where Kudos' plain text sets "Til § 4" right before the text of § 5 in the other column."""
    record = bills.read({"id": "x"}, (Path(__file__).parent / "fixtures" / "prop_126_l_2018_2019_page_26.pdf").read_bytes())
    assert [(p["under"][-1], p["heading"], p["text"][:60]) for p in record["passages"]] == [
        ("6.1 Til passloven", "Til § 4", "Endringene i første ledd første punktum er kun språklige end"),
        ("6.1 Til passloven", "Til § 5 første ledd ny bokstav d", "Endringen innebærer at pass skal nektes utstedt til personer"),
        ("6.1 Til passloven", "Til § 5 tredje ledd ny bokstav g", "Etter bestemmelsen kan pass til en mindreårig nektes utstedt"),
        ("6.1 Til passloven", "Til ny § 7 a", "Bestemmelsen innebærer at passmyndigheten av eget tiltak ska"),
        ("6.2 Til ID-kortloven", "Til § 4", "Det vises til merknadene til passloven § 4 første ledd tredj"),
        ("6.2 Til ID-kortloven", "Til § 5 første ledd ny bokstav d", "Det vises til merknadene til passloven § 5 første ledd ny bo"),
        ("6.2 Til ID-kortloven", "Til § 5 tredje ledd", "Ved lov 21. april 2017 nr. 16 om endringer i passloven og ID")]


def test_words_set_piece_by_piece_are_kept_apart_as_on_the_page():
    """As in Prop. 57 L (2022–2023): "Første", a space and "ledd" are three pieces, in two fonts. In others the pen is moved after a "§"."""
    page = [(60, 700, "I", 11, "Første"), (92, 700, "B", 11, " "), (95, 700, "I", 11, "ledd"), (118, 700, "B", 11, " "), (121, 700, "I", 11, "første punktum"), (200, 700, "B", 11, " viser til §12.")]
    assert [line.text for line in lines(pdf(page))] == ["Første ledd første punktum viser til § 12."]


def test_a_heading_of_another_law_or_chapter_in_the_texts_own_typeface_ends_the_remark():
    """As in Prop. 107 L (2017–2018): what is said of the next law is not said of the last section of this one. "Til tredje ledd" is a part of the section."""
    page = column(60, 760, ("H", "9 Merknader til de enkelte bestemmelsene"), ("H", "9.1 Endringer i prøveloven"), ("I", "Til § 4"), ("B", "Paragrafen gir kommunen en plikt til å prøve saken."))
    page += [(60, 690, "I", 11, "Til tredje ledd"), (60, 677, "B", 11, "Leddet er nytt."), (60, 640, "I", 11, "Til nr. 22 (endringer i lov om skjønn"), (60, 627, "I", 11, "og takst)"), (60, 614, "B", 11, "Bare en retting."),
             (60, 580, "I", 11, "Til § 9"), (60, 567, "B", 11, "Ny paragraf.")]
    found = {p["heading"]: p for p in bills.read({"id": "x"}, pdf(page))["passages"]}
    assert found["Til § 4"]["text"] == "Paragrafen gir kommunen en plikt til å prøve saken.\n\nTil tredje ledd Leddet er nytt."
    assert found["Til § 9"]["under"][-1] == "Til nr. 22 (endringer i lov om skjønn og takst)" and found["Til § 9"]["text"] == "Ny paragraf."


def test_a_heading_in_small_letters_with_no_space_is_a_heading():
    """As in the scanned Ot.prp. nr. 2 (2002–2003)."""
    page = [*column(60, 760, ("H", "9 Merknader til de enkelte bestemmelsene"), ("I", "Til § 6"), ("B", "Paragrafen er ny og sier hvor lang fristen er.")), (60, 700, "I", 9, "Til§ 7 Design"), (60, 687, "B", 11, "Paragrafen er ny og sier hva designen er.")]
    assert [(p["heading"], p["text"]) for p in bills.read({"id": "x"}, pdf(page))["passages"]] == [("Til § 6", "Paragrafen er ny og sier hvor lang fristen er."), ("Til § 7 Design", "Paragrafen er ny og sier hva designen er.")]


def test_a_line_that_starts_with_a_small_figure_is_not_a_footnote():
    page = column(60, 760, ("H", "9 Merknader til de enkelte bestemmelsene"), ("I", "Til § 4"), ("B", "Paragrafen gjelder utslipp av CO"))
    page += [(60, 721, "B", 6, "2"), (64, 721, "B", 11, "-utslipp fra denne bedriften."), (60, 100, "B", 8, "1 En fotnote.")]
    assert "utslipp fra denne bedriften" in (said := bills.read({"id": "x"}, pdf(page))["passages"][0]["text"]) and "fotnote" not in said


def test_what_a_body_heard_said_of_a_section_is_no_remark_and_the_proposed_law_gives_only_numbers_and_titles():
    record = bills.read({"id": "x"}, BILL)
    assert record["headings_elsewhere"] == 1 and "Mange av dem" not in json.dumps(record, ensure_ascii=False)
    assert record["proposed"] == [["4", "Plikt til ny prøving"]] and "innen fire uker" not in json.dumps(record, ensure_ascii=False)


def test_a_paragraph_that_names_a_person_is_left_out_and_counted_and_the_ministry_does_not_sign_a_remark():
    last = bills.read({"id": "x"}, BILL)["passages"][-1]
    assert last["paragraphs_left_out"] == 1 and last["text"] == ""


@pytest.mark.parametrize("text, person", [
    ("Se Kari Testesen sin artikkel.", True), ("Etter en dom mot Ola N. Testesen ble regelen endret.", True), ("Statens vegvesen og Oslo kommune støtter forslaget.", False),
    ("Loven gjelder på Jan Mayen og Svalbard.", False), ("Hans Majestet Kongen gir forskrift.", False), ("Bergen Tingrett har sagt det samme.", False),
    ("Det følger av Testesen mot Norge, 1. mai 2001.", True), ("I klagen Zzara Testesen i 1997 fremmet mot Norge ble det sagt.", True), ("Se sak C-1/02, Kommisjonen mot Tyskland.", False),
    ("Etterretningsaktivitet mot Norge er straffbar.", False), ("Avtalen går ikke mot Norge.", False)])
def test_who_is_a_person(text, person):
    assert people.names_a_person(text) is person


# The forms QA found on the portal after #670. The names are made up: a test names no private person either (AGENTS.md, rule 3).
@pytest.mark.parametrize("text", [
    "Jf. EU-domstolens sak 145/86 (Testesen mot Prøvesen) og Rt. 2010 side 134.", "Testesen mot staten ble avgjort i 2001.", "Kommisjonen mot Testesen.",
    "Vitnet kunne spørres, jf. Testesen v. Estonia para 59 og 62.", "Se Testesen and others v. Belgium (1984).", "Se Testesen vs. the United Kingdom.",
    "Jf. sak C 273/00 Testesen 12. desember 2002.", "EU-domstolens dom i sak C-533/11 Testesen, der det ble slått fast.", "Viste til sak C-20/12 Testesen m.fl., og skrev videre.",
    "Se blant annet C-679/16 Finland, C-160/96 Testesen og C-1/02 Philips.", "Forente saker C-502/01 og C-31/02 Testesen-Prøvesen og Eksempelsen.", "Se for eksempel sak C-159/90 Testesen premiss 17.",
    "Forutsetning i sak C -9/02 (Testesen) om omgåelse.", "Dommen 1. mai 2003 i sak C 1/02 2. juni 2003 Testesen.", "Forenede saker 286/82 og 26/83 Testesen and Carbone.", "Jf. Testesen 33/89 og Philips C-1/89.",
    "Dette heter det i Testesen-dommen.", "I Testesen-saken uttales det (avsnitt 559).", "Den såkalte «Testesen»-saken.", "Den såkalte Testesen-paragrafen.", "Rettens dom i Testesensaken avsnitt 510.",
    "7. NOU 1996: 15 Testesensaken", "Etter artikkel 6, jf. saken Testesen mot Frankrike (1/98).", "I saken mot Testesen m.fl. ble to dømt.", "Rwandadomstolens dom mot Testesen og andre.",
    "That was held in the Testesen case.", "See, inter alia, the Testesen judgement of 24 April 1990.", "It was held in the case of Testesen.", "EMDs dom 12. juni 2012 i saken Testesen og andre mot Norge.",
    "Jf. Rt. 2001 s. 1 (Testesen).", "Jf. Rt 2001 s 1 (Testesen).", "Jf. Rt. 2001 side 1 (Testesen), der retten sa det samme.", "Se HR-2020-1-A (Testesen) avsnitt 5.", "Se HR-2020-1-A («Testesen»).", "Se Rt-2001-1 (Testesen).",
    "Se Rt. 2001 s. 1 (Testesen mot Prøvesen).", "Se Rt. 2001 s. 1 (Henkel) og Rt. 2002 s. 2 (Testesen)."])
def test_a_private_party_in_a_case_is_a_person_in_each_form_a_case_is_cited_in(text):
    assert people.names_a_person(text)


@pytest.mark.parametrize("text", [
    "Jf. sak C 144/06 P Henkel v. OHIM og sak C 238/06 P Develey v. OHIM.", "Dom 8. april 2003 i forente saker C 53/01 og 55/01 Linde.", "Jf. EF-domstolens dom i sak 244/00 Van Doren 8. april 2003.",
    "Jf. sak C 251/95 Sabel 11. november 1997 og C 39/97 Canon.", "Avgjørelse i sak C-19/13 (Fastweb).", "EU-domstolens avgjørelse i C-290/21 (AKM) er nærliggende.", "Sak C-131/01 Commission vs. Italy.",
    "Jf. Shell-dommen og Canal Digital-saken.", "Dommen fra 2016 (Bremangerdommen) og Fusa-dommen.", "Saka Tre Traktörer mot Sverige.", "Sak E-9/00 EFTAs overvåkingsorgan mot Kongeriket Norge.",
    "Jf. saken A mot Norge.", "I.M. mot Frankrike og M.S.S.-dommen.", "Sak C-20/12, Departementet mener.", "Dom C-49/11 av 5. juli 2012.", "Se sak C-215/01. I denne saken var det et foretak.",
    "Direktiv 2005/36/EF og Rådsdirektiv 98/30/EF.", "Rådsforordning 384/96 av 22. desember 1995.", "Se retningslinjer 2002/C 165/03 Markedsanalyser.", "Rundskriv T-2/09 kapittel 2.3.", "Uttrykket «Eiendommen kan bare deles» er nytt.",
    "Regler for Finnmarkseiendommen.", "Når saken er avgjort, og Voldgiftsdommen foreligger.", "I saken mot én aktør kan det komme frem.", "Søksmål i saken mellom Datatilsynet og Statens vegvesen.",
    "In this case, the Court finds that it is so.",
    "Jf. Rt. 2001 s. 1 (Skattedirektoratet).", "Jf. Rt. 2001 side 1 (Staten).", "Se HR-2020-1-A (Danske Bank).", "Se Rt-2001-1 (Henkel).", "Se Rt. 2001 s. 1 (Fusa-dommen).", "Se Rt. 2001 s. 1 (A).",
    "Se Rt. 2001 s. 1 (dissens 3–2).", "Se Rt. 2001 s. 1 (se omtalen i kapittel 5)."])
def test_a_body_a_company_a_mark_a_place_or_a_letter_in_a_case_is_no_person(text):
    assert not people.names_a_person(text)


def test_the_official_title_of_a_statute_stays_and_the_name_in_it_goes_anywhere_else():
    """Law 2023-06-09-26. The title is read from the repository's list of laws, so that no name is written here."""
    title = json.loads((Path(__file__).parents[1] / "core/connectors/public_services/public_services/reference/no_current_laws.json").read_text("utf-8"))
    [title] = [found["2023-06-09-26"]["title"] for found in title.values() if isinstance(found, dict) and isinstance(found.get("2023-06-09-26"), dict)]
    name = title.split("straffesaken mot ")[1].split(" i Baneheia-saken")[0]
    assert not people.names_a_person(title) and not people.names_a_person(f"Endres ved {title}, i kraft straks.") and not people.parties(title)
    assert people.names_a_person(f"{title} Se {name}.") and people.names_a_person(f"Saken mot {name}.") and people.names_a_person(f"{title} Se Kari Testesen.")


def test_a_case_with_a_private_party_goes_from_a_bill_kept_from_before_too():
    kept = {"heading": "Til § 4", "under": [], "page": 1, "text": "Første avsnitt.\n\nJf. sak C-1/02 Testesen.\n\nJf. sak C-2/02 Henkel.", "paragraphs_left_out": 1}
    [only] = bills.cleaned({"id": "x", "passages": [kept], "headings_that_name_a_person": 0})["passages"]
    assert only["text"] == "Første avsnitt.\n\nJf. sak C-2/02 Henkel." and only["paragraphs_left_out"] == 2


def test_a_file_that_is_no_pdf_or_holds_no_text_is_not_read():
    for body in (b"<html>", pdf([])):
        with pytest.raises(NotRead):
            lines(body)


def locked(password: str, copying: bool) -> bytes:
    from pypdf import PdfReader, PdfWriter
    from pypdf.constants import UserAccessPermissions as May

    out, writer = io.BytesIO(), PdfWriter(clone_from=PdfReader(io.BytesIO(BILL)))
    writer.encrypt(user_password=password, owner_password="eier", permissions_flag=May.all() if copying else May.all() & ~May.EXTRACT, algorithm="AES-256")
    writer.write(out)
    return out.getvalue()


def test_an_encrypted_file_is_read_only_when_it_opens_without_a_password_and_allows_copying(tmp_path):
    assert lines(locked("", copying=True)) == lines(BILL)
    with pytest.raises(NotRead, match="does not allow copying"):
        lines(locked("", copying=False))
    with pytest.raises(NotRead, match="has a password"):
        lines(locked("hemmelig", copying=True))
    manifest, records = run(tmp_path, server(ROWS[:1], locked("", copying=False))[0])
    assert manifest["files_not_read"] == ["Prop. 7 L (2024–2025)"] and "does not allow copying" in records[0]["left_out"] and records[0]["passages"] == []


def test_only_the_reading_of_a_file_imports_the_pdf_package():
    """Not the build, the export or the portal, and not the connector or the script of the stored copy before a file is read."""
    root = Path(__file__).resolve().parents[1]
    code = ("import sys, pkgutil, importlib; sys.path.insert(0, 'scripts'); import ogl_publish, ogl_publish.steps, publisher_documents, kudos.__main__\n"
            "for package in (ogl_publish, ogl_publish.steps):\n"
            "    for m in pkgutil.iter_modules(package.__path__, package.__name__ + '.'):\n"
            "        if not m.name.endswith('__main__'): importlib.import_module(m.name)\n"
            "importlib.import_module('ogl_publish.__main__')\n"
            "assert 'pypdf' not in sys.modules; print(sum(n.startswith('ogl_publish.') for n in sys.modules))")
    done = subprocess.run([sys.executable, "-c", code], cwd=root, env={"PYTHONPATH": ":".join(p for p in sys.path if p)}, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0 and int(done.stdout) > 30, done.stderr
    users = [p for top in ("core", "scripts", "site") for p in (root / top).rglob("*.py") if "import pypdf" in (t := p.read_text("utf-8")) or "from pypdf" in t]
    assert users == [root / "core" / "connectors" / "kudos" / "kudos" / "pdf.py"]


def test_a_word_cut_at_the_end_of_a_line_is_made_whole_and_a_compound_is_not():
    assert remarks.add("etter vedta-", "ket.") == "etter vedtaket."
    assert remarks.add("helse-", "og omsorgstjenester") == "helse- og omsorgstjenester"
    assert remarks.add("etter EØS-", "avtalen") == "etter EØS-avtalen"


# --- the list ------------------------------------------------------------------------------------------------------------


def row(n: int, title: str, **more) -> dict[str, str]:
    uuid = UUID.format(n)
    return {**dict.fromkeys(HEADS, ""), "uuid": uuid, "type": bills.KIND, "title": title, "abstract": "Skrevet av noen; vi vet ikke hvem.", "language": "nb", "publish_date": "2025-01-01",
            "external_public_url": f"https://www.regjeringen.no/no/dokumenter/{n}/", "file_urls": f"{bills.SITE}/dokument/{uuid}/filer/{uuid}.pdf", "owners": "Prøvedepartementet", **more}


def csv_of(*rows: dict[str, str]) -> str:
    return "\n".join(";".join(f'"{value}"' for value in line) for line in [HEADS, *[[r[h] for h in HEADS] for r in rows]])


def test_a_supplement_is_not_the_bill_it_adds_to():
    assert bills.key_of("Prop. 1 LS (2013–2014)") == ("prop", 1, "LS", "2013-2014") and bills.key_of("Prop. 1 LS Tillegg 1 (2013–2014)") is None


def test_only_bills_with_law_text_are_picked_each_once_in_norwegian_with_an_address():
    english, bare = row(2, "Prop. 7 L (2024–2025)", language="en"), row(3, "Prop. 7 L (2024–2025)", external_public_url="")
    found = bills.listed(csv_of(bare, row(1, "Prop. 7 L (2024–2025)"), english, row(4, "Prop. 8 S (2024–2025)"), row(5, "Ot.prp. nr. 41 (2008-2009)"), row(6, "Prop. 1 LS (2024–2025)"),
                                row(7, "Ot.prp. nr. 3 (1997-98)"), row(8, "Prop. 9 L (2024–2025)", type="Årsrapport"), row(9, "Prop. 10 L (2024–2025)", file_urls="https://annet.no/a.pdf")))
    assert [(b["series"], b["number"], b["letters"], b["session"]) for b in found] == [("prop", 7, "L", "2024-2025"), ("prop", 1, "LS", "2024-2025"), ("ot_prp", 41, "", "2008-2009")]
    assert found[0]["id"] == "kudos:" + UUID.format(1) and "abstract" not in found[0] and "vi vet ikke hvem" not in json.dumps(found)


# --- a run ---------------------------------------------------------------------------------------------------------------


def server(rows, body=BILL, fail=()):
    asked = []

    def http(address):
        asked.append(address)
        if address in fail:
            raise SourceError("reset")
        return 200, gzip.compress(csv_of(*rows).encode()) if address == bills.LIST else body
    return http, asked


@pytest.fixture(autouse=True)
def few(monkeypatch):
    monkeypatch.setattr("kudos.__main__.FEWEST_LISTED", 1)


def run(out: Path, http, **more):
    manifest = run_bills(out, Fetcher(http=http, sleep=lambda _: None), "2026-12-27T01:00:00Z", **more)
    return manifest, [json.loads(line) for line in (out / "bill_remarks.jsonl").read_text("utf-8").splitlines()]


ROWS = [row(1, "Prop. 7 L (2024–2025)"), row(2, "Prop. 6 L (2024–2025)"), row(3, "Prop. 5 L (2024–2025)")]


def test_a_run_is_bounded_and_the_next_asks_only_for_the_rest(tmp_path):
    http, asked = server(ROWS)
    manifest, first = run(tmp_path / "a", http, most=2)
    assert manifest["ok"] and manifest["left_for_the_next_run"] == 1 and [r["number"] for r in first] == [7, 6] and len(asked) == 3
    http, asked = server(ROWS)
    manifest, second = run(tmp_path / "b", http, before=first)
    assert [r["number"] for r in second] == [7, 6, 5] and asked == [bills.LIST, ROWS[2]["file_urls"]] and manifest["kept_from_before"] == 0 + 2 * (first[0]["provenance"]["retrieved_at"] != manifest["retrieved_at"])
    assert manifest["licence_verified"] is False and manifest["remarks"] == 12


def test_a_new_file_and_a_new_reader_are_read_again_after_the_bills_never_read(tmp_path, monkeypatch):
    _, first = run(tmp_path / "a", server(ROWS[:2])[0])
    monkeypatch.setattr(bills, "READER", bills.READER + 1)
    http, asked = server(ROWS)
    _, second = run(tmp_path / "b", http, before=first, most=1)
    assert asked[1:] == [ROWS[2]["file_urls"]] and len(second) == 3, "what an older reader found is kept until its turn"


def test_a_file_without_text_is_listed_as_not_read_and_a_file_not_given_is_asked_for_next_time(tmp_path):
    manifest, records = run(tmp_path / "a", server(ROWS[:1], pdf([]))[0])
    assert manifest["ok"] and manifest["files_not_read"] == ["Prop. 7 L (2024–2025)"] and "has no text" in records[0]["left_out"] and manifest["read"] == 0
    http, asked = server(ROWS, fail={ROWS[0]["file_urls"]})
    manifest, records = run(tmp_path / "b", http)
    assert len(records) == 2 and [f["address"] for f in manifest["files_not_fetched"]] == [ROWS[0]["file_urls"]] and asked.count(ROWS[0]["file_urls"]) == 5


def test_a_refusal_is_not_asked_again_and_only_the_list_and_the_files_are_asked_for():
    asked = []
    fetcher = Fetcher(http=lambda a: asked.append(a) or (403, b""), sleep=lambda _: None)
    with pytest.raises(SourceError):
        fetcher.get(bills.LIST)
    for address in (f"{bills.SITE}/dokumenter?q=x", "https://www.regjeringen.no/x.pdf"):
        with pytest.raises(SourceError):
            fetcher.get(address)
    assert asked == [bills.LIST]


def test_the_list_is_asked_for_at_most_twice_a_minute_apart():
    """kudos.dfo.no/apne-data allows two calls a minute and ten an hour for the list."""
    asked, waited = [], []
    fetcher = Fetcher(http=lambda a: asked.append(a) or (503, b""), sleep=waited.append)
    assert fetcher.get(bills.LIST)[0] == 503
    assert asked == [bills.LIST] * 2 and sum(waited) >= 60


def test_an_answer_that_is_no_pdf_is_asked_for_again_next_time(tmp_path):
    manifest, records = run(tmp_path / "a", server(ROWS[:1], b"<!doctype html><title>Feil</title>")[0])
    assert records == [] and [f["reason"] for f in manifest["files_not_fetched"]] == ["the answer is no PDF"]
    assert len(run(tmp_path / "b", server(ROWS[:1])[0], before=records)[1]) == 1


class Answers:
    """Stands for the connections to Kudos: how many were made, and the answers they give in turn. An error is raised."""

    def __init__(self, monkeypatch, *answers):
        self.made, self.asked, self.answers = 0, [], list(answers)
        monkeypatch.setattr("kudos.__main__.Site._connect", self.connect)

    def connect(self, *_):
        self.made += 1
        return self

    def request(self, _method, path, headers):
        self.asked.append(path)

    def getresponse(self):
        found = self.answers.pop(0)
        if isinstance(found, Exception):
            raise found
        self.status, body, self.headers = found
        self.read = io.BytesIO(body).read
        return self

    def close(self):
        pass


def test_the_files_are_fetched_over_one_connection_and_a_reset_makes_a_new_one(monkeypatch):
    site, there = Site(), Answers(monkeypatch, (200, b"1", {}), (302, b"", {}), ConnectionResetError(104, "reset"), (200, b"22", {"Content-Length": "2"}))
    assert site(f"{bills.SITE}/a") == (200, b"1") and site(f"{bills.SITE}/b") == (302, b"") and there.made == 1
    with pytest.raises(SourceError, match="ConnectionResetError"):
        site(f"{bills.SITE}/c")
    assert site(f"{bills.SITE}/c") == (200, b"22") and there.made == 2 and there.asked == ["/a", "/b", "/c", "/c"]
    with pytest.raises(SourceError, match="is not at"):
        site("https://example.org/a")


def test_what_an_earlier_run_kept_is_held_to_the_rule_for_names_of_today(tmp_path):
    _, records = run(tmp_path / "a", server(ROWS[:1])[0])
    first = records[0]["passages"][0]
    first["text"] += "\n\nDet følger av Testesen mot Norge."
    records[0]["passages"].append({**first, "heading": "Til § 9 (Testesen mot Norge)", "text": "Om dette."})
    manifest, after = run(tmp_path / "b", server(ROWS[:1])[0], before=records)
    assert "Testesen" not in json.dumps(after, ensure_ascii=False) and manifest["requests"] == 1 and manifest["headings_that_name_a_person"] == 1
    assert after[0]["passages"][0]["paragraphs_left_out"] == first["paragraphs_left_out"] + 1 and len(after[0]["passages"]) == len(records[0]["passages"]) - 1


def test_a_file_that_is_cut_short_is_not_taken_for_whole(monkeypatch):
    Answers(monkeypatch, (200, b"%PDF-1.4 bare begynnelsen", {"Content-Length": "500"}))
    with pytest.raises(SourceError, match="cut short"):
        Site()(f"{bills.SITE}/x")


# --- why a record has no remark (issue #694) ------------------------------------------------------------------------------


@pytest.mark.parametrize("more, why", [
    ({"passages": [{"text": "T"}]}, None),
    ({"left_out": "the file was not read: the file has no text"}, "file_not_read"),
    ({"headings_that_name_a_person": 1, "headings_elsewhere": 2}, "headings_name_a_person"),
    ({"headings_elsewhere": 2}, "section_headings_elsewhere"),
    ({}, "no_section_headings")])
def test_why_a_record_has_no_remark(more, why):
    record = {"passages": [], "headings_that_name_a_person": 0, "headings_elsewhere": 0, **more}
    assert bills.why_empty(record) == why and (why is None or why in bills.NO_REMARKS)


def test_every_record_without_a_remark_says_why_also_one_kept_from_before_and_the_run_counts_them(tmp_path):
    manifest, records = run(tmp_path / "a", server(ROWS[:1], pdf([]))[0])
    assert [r["no_remarks"] for r in records] == ["file_not_read"] and manifest["without_remarks"] == {"file_not_read": 1}
    _, whole = run(tmp_path / "b", server(ROWS[:1])[0])
    before = [{**whole[0], "passages": [], "headings_elsewhere": 0, "headings_that_name_a_person": 0}]  # as the copy of 25 Dec 2026 holds it
    manifest, records = run(tmp_path / "c", server(ROWS[:1])[0], before=before)
    assert [r["no_remarks"] for r in records] == ["no_section_headings"] and manifest["without_remarks"] == {"no_section_headings": 1}


# An author cited by surname alone (issue #656). The names are made up, but for those on the list of allowed names.
@pytest.mark.parametrize("text", [
    "Se Testesen (2010) s. 400.", "Jf. Testesen og Prøvesen: Arverett (2017) side 400.", "Jf. Testesen: Tilbakekall (2009) side 100.", "Se Testesen: Personretten (Oslo, 1959) side 69.",
    "Jf. Testesen, Obligasjonsrett, 2. utgave på side 350.", "Jf. Testesen s. 111.", "Se Testesen mfl. s. 795.", "Jf. Testesen/Prøvesen, Kjøpsloven 1988, 1995, s. 97.",
    "Se Testesen «Konkurs» 2009 side 231.", "Se Testesen og Prøvesen Adopsjonsloven med kommentarer s. 348.", "Se Testesen m.fl. Inkassoloven Kommentarutgave.", "Jf. Testesen: Personretten.",
    "Professorene Testesen (DN, 12. mai 2016) hevder dette.", "Jf. Lødrup og Testesen: Arverett (2017) side 400."])
def test_a_surname_with_a_year_or_a_work_is_held_back_until_someone_has_read_it(text):
    assert people.authors(text) and people.names_a_person(text)


@pytest.mark.parametrize("text", [
    "Jf. Utvalget (2010) og Departementet (2012).", "Se Losloven (2014) og Ot.prp. nr. 90 (2003-2004) side 432.", "Avgjørelsen i Rt. 1985 side 475 viser det.", "Jf. NOU 2001: 32 Bind A s. 579.",
    "Av meldingen på s. 387 fremgår det.", "Kystverket (2009) har sagt det.", "Jf. Lundutvalget side 98.", "Jf. Straffelovkommentaren I side 396.",
    "Veileder: Hvordan kommunene kan bygge boliger (2026)", "Modell: Tilgjengelige boliger for eldre (2022)"])
def test_a_law_a_report_a_body_or_an_opening_word_is_no_author(text):
    assert not people.authors(text) and not people.names_a_person(text)


# The three remarks of issue #656 (Prop. 107 L (2017–2018), pages 290, 298 and 304), as far as the citations go.
PROP_107 = {"series": "prop", "number": 107, "letters": "L", "session": "2017-2018"}


@pytest.mark.parametrize("text, names", [
    ("jf. blant annet Lødrup og Asland: Arverett (2017) side 400.", {"Lødrup", "Asland"}),
    ("jf. Hambro: Tilbakekall (2009) side 100.", {"Hambro"}),
    ("Se om dette blant annet Lødrup og Asland: Arverett (2017) side 231–235.", {"Lødrup", "Asland"})])
def test_the_authors_a_bill_cites_that_someone_has_read_stand_in_that_bill(text, names):
    assert people.authors(text) == names and not people.names_a_person(text, document=people.document_of(PROP_107))
    kept = {"heading": "Til § 24", "under": [], "page": 1, "text": text, "paragraphs_left_out": 0}
    [only] = bills.cleaned({"id": "x", **PROP_107, "passages": [kept], "headings_that_name_a_person": 0})["passages"]
    assert only["text"] == text and only["paragraphs_left_out"] == 0


def test_another_author_with_a_surname_read_elsewhere_is_held_back_until_read():
    """Issue #656, point 3: a line opens for the document it was read in, so a new author with the same surname does not get through."""
    second = "Jf. Hambro: Arbeidsretten (2024) side 7."
    assert people.names_a_person(second) and people.names_a_person(second, document="prop:1 L (2024-2025)")
    kept = {"heading": "Til § 1", "under": [], "page": 1, "text": second, "paragraphs_left_out": 0}
    [only] = bills.cleaned({"id": "x", "series": "prop", "number": 1, "letters": "L", "session": "2024-2025", "passages": [kept], "headings_that_name_a_person": 0})["passages"]
    assert only["text"] == "" and only["paragraphs_left_out"] == 1


def test_an_author_with_no_year_is_held_back_where_nobody_has_read_the_name():
    text = "Aarbakke m.fl.: Aksjeloven og allmennaksjeloven."
    assert people.names_a_person(text) and not people.names_a_person(text, document="ot_prp:55 (2005-2006)")


def test_a_recommendation_has_its_own_line():
    innst = {"kind": "innst", "number": 270, "session": "2018-2019", "passages": [{"heading": None, "text": "Se Bergsåker, Kjøp av fast eiendom, 5. utgave 2013 side 84."}]}
    assert recommendations.cleaned(innst, None)["passages"] == innst["passages"]
    assert not held_back(innst["passages"][0], people.document_of(innst)) and held_back(innst["passages"][0], "innst:1 (2018-2019)")


def test_a_read_name_does_not_open_for_another_form_of_it():
    here = people.document_of(PROP_107)
    assert people.names_a_person("Jf. saken Hambro mot Norge.", document=here) and people.names_a_person("Se Kari Hambro (2009).", document=here)


def test_a_name_that_is_allowed_is_not_asked_for_as_an_author():
    assert not people.names_a_person("Se Testesen (2010).", re.compile("Testesen"))
