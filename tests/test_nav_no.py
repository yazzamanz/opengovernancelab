"""The Nav connector (issue #152): which veiledere are listed, what a PDF says, and which sections it cites. No network."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for part in ("core/connectors/nav_no", "core/ontology", "core/connectors/public_services"):
    sys.path.insert(0, str(ROOT / part))

from nav_no import __main__ as cli  # noqa: E402
from nav_no import guides, pdftext  # noqa: E402

P17 = "/_/attachment/inline/cb7cf144-4462-4df6-82cb-2fbff6919597:9ae20cf3725f9bf44c57ef48cbe428682f9bae02/veileder-sosialtjenesteloven-17-om-opplysning-rad-og-veiledning-oppdatert%20november%202026.pdf"
EOS = "/_/attachment/inline/80563c44-286a-42e1-8ec9-91db6d550fd5:dc395905a17d7b2151de9d960756d8e24f5d6d91/veileder-navkontoret-lovlig-opphold-eos.pdf"
OKON = "/_/attachment/inline/27abf543-9f27-4701-b4e2-03f0f92e681c:c1af9ee41f8007e955d49fd914bf55128860c38d/Veileder%20%C3%B8konomisk%20st%C3%B8nad%202022%20-%20oppdatert%20januar%202026.pdf"
# Cut from nav.no on 22 Dec 2026, classes shortened. The § 17 link closes before its bracket, as it does there.
LIST = f"""<h3 id="rundskriv-til-sosialtjenesteloven" class="h"><a href="#r">Rundskriv til sosialtjenesteloven</a></h3>
<p><a href="https://lovdata.no/nav/rundskriv/r35-00?q=rundskriv%20sosialtjenestelover">Rundskriv til Lov om sosiale tjenester i Nav (lovdata.no)</a></p>
<h3 id="veiledere-til-sosialtjenesteloven" tabindex="-1" class="h"><a href="#v">Veiledere til sosialtjenesteloven</a></h3>
<p>Se veiledere til sosialtjenesteloven: </p><ul>
<li><a class="aksel-link" data-link-ref="12ce04d0" href="{P17}">Veileder - sosialtjenesteloven § 17 om opplysning, råd og veiledning (pdf</a>)</li>
<li><a class="aksel-link" data-link-ref="7578f7f4" href="{EOS}">Veileder for Nav-kontoret ved vurdering av lovlig opphold for EØS-borgere (pdf)</a></li>
<li><a class="aksel-link" data-link-ref="2284e06e" href="{OKON}">Veileder om økonomisk stønad etter sosialtjenesteloven (pdf)</a></li></ul>
<h2 id="uttalelser-og-presiseringer-til-rundskrivet"><a href="#u">Uttalelser og presiseringer til rundskrivet</a></h2>
<a href="/_/attachment/inline/fe54804c-d924-4075-a690-da9d918f75ee:5ac532c1029b754c8a2d4c5c63b5cad4d22cedb6/Svar.pdf">Svar på henvendelse (pdf)</a>"""


def pdf(pages: list[list[str]], footer: str = "", links: list[str] = (), filter_name: str = "FlateDecode", trailer: str = "") -> bytes:
    """A small PDF built as Word builds them: packed streams, a WinAnsi font, a font with a ToUnicode table, an artifact, objects in a stream."""
    letters = sorted({c for page in pages for line in page for c in line})
    code = {c: n for n, c in enumerate(letters, start=3)}
    streams, packed = {}, {}
    table = "".join(f"<{n:04X}> <{c.encode('utf-16-be').hex()}>\n" for c, n in code.items())
    streams[5] = ("", f"/CIDInit begincmap {len(code)} beginbfchar\n{table}endbfchar endcmap".encode())
    for n, lines in enumerate(pages):
        body = "".join(f"BT /F2 11 Tf 1 0 0 1 70 {760 - 14 * i} Tm [<{''.join(f'{code[c]:04X}' for c in line)}>] TJ ET\n" for i, line in enumerate(lines))
        body = f"/P <</MCID 0>> BDC\n{body}EMC\n/Artifact <</Type/Pagination>> BDC BT /F1 9 Tf 1 0 0 1 70 30 Tm ({footer}) Tj ET EMC\n"
        streams[20 + n] = ("", body.encode("cp1252"))
        packed[10 + n] = f"<</Type/Page/Parent 2 0 R/Contents {20 + n} 0 R/Resources<</Font<</F1 3 0 R/F2 4 0 R>>>>" + ("/Annots[" + " ".join(
            f"{40 + i} 0 R" for i in range(len(links))) + "]" if links and n == 0 else "") + ">>"
    for i, link in enumerate(links):
        packed[40 + i] = f"<</Subtype/Link/A<</S/URI/URI({link})>>>>"
    packed[2] = f"<</Type/Pages/Kids[{' '.join(f'{10 + n} 0 R' for n in range(len(pages)))}]/Count {len(pages)}>>"
    packed[3] = "<</Type/Font/Subtype/TrueType/Encoding/WinAnsiEncoding>>"
    packed[4] = "<</Type/Font/Subtype/Type0/Encoding/Identity-H/ToUnicode 5 0 R>>"
    index, bodies = "", ""
    for number, text in packed.items():
        index += f"{number} {len(bodies)} "
        bodies += text + " "
    streams[60] = (f"/Type/ObjStm/N {len(packed)}/First {len(index)}", (index + bodies).encode("latin-1"))
    out = b"%PDF-1.7\n1 0 obj\n<</Type/Catalog/Pages 2 0 R>>\nendobj\n"
    for number, (extra, body) in streams.items():
        data = zlib.compress(body)
        out += f"{number} 0 obj\n<</Filter/{filter_name}{extra}/Length {len(data)}>>\nstream\r\n".encode() + data + b"\r\nendstream\nendobj\n"
    return out + f"trailer\n<</Root 1 0 R{trailer}>>\n%%EOF".encode()


def linked(result) -> dict[tuple[str, str], dict]:
    return {(r["document_id"], r["section_number"]): r for r in result["sections"]}


SOTJL, FVL = "law:2009-12-18-131", "law:1967-02-10-0"


def test_only_the_veiledere_under_their_own_heading_are_listed_with_navs_titles():
    found = guides.listed_guides(LIST)
    assert [g["title"] for g in found] == ["Veileder - sosialtjenesteloven § 17 om opplysning, råd og veiledning",
                                           "Veileder for Nav-kontoret ved vurdering av lovlig opphold for EØS-borgere",
                                           "Veileder om økonomisk stønad etter sosialtjenesteloven"]
    assert [g["address"] for g in found] == ["https://www.nav.no" + p for p in (P17, EOS, OKON)]
    with pytest.raises(guides.LayoutChanged):
        guides.listed_guides(LIST.replace('id="veiledere-til-sosialtjenesteloven"', 'id="annet"'))


@pytest.mark.parametrize("address", ["https://lovdata.no/nav/rundskriv/r35-00", "https://www.nav.no/sosiale-tjenester", "https://www.nav.no" + P17 + "?x=1",
                                     "https://www.nav.no.example.org" + P17, "http://www.nav.no" + P17])
def test_no_other_address_is_asked_for(address):
    with pytest.raises(guides.NotAllowed):
        guides.allowed(address)


def test_a_redirect_is_not_followed(monkeypatch):
    """An old address on nav.no leads to lovdata.no; the answer is the redirect itself, and the run stops."""
    handler = cli._NoRedirect()
    assert handler.redirect_request(urllib.request.Request(guides.LIST_PAGE), None, 302, "Found", {}, "https://lovdata.no/nav/") is None
    used = []

    class Opener:
        def open(self, request, timeout):
            raise urllib.error.HTTPError(request.full_url, 302, "Found", {}, None)

    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *handlers: used.extend(handlers) or Opener())
    assert cli.http_get(guides.LIST_PAGE) == (302, b"") and used == [cli._NoRedirect]


def test_a_pdf_is_read_whole_with_its_footer_kept_apart_and_its_links():
    read = pdftext.read_pdf(pdf([["Økt råd – «her", "og nå»"], ["Side to"]], footer="Sist oppdatert november 2026", links=[r"https://lovdata.no/x\(1\)"]))
    assert [p.split() for p in read["pages"]] == [["Økt", "råd", "–", "«her", "og", "nå»"], ["Side", "to"]]
    assert "Sist oppdatert november 2026" in read["artifacts"][0] and read["links"] == [["https://lovdata.no/x(1)"], []]


def test_a_pdf_of_another_kind_is_refused_and_no_letter_is_guessed():
    good = pdf([["abc"]])
    for bad in (b"<html>", pdf([["abc"]], filter_name="LZWDecode"), pdf([["abc"]], trailer="/Encrypt 9 0 R"), good[:len(good) // 2]):
        with pytest.raises(pdftext.NotReadable):
            pdftext.read_pdf(bad)
    with pytest.raises(pdftext.NotReadable, match="not in the font's table"):
        pdftext._letters(_Table({3: "a"}), {"Subtype": "Type0", "Encoding": "Identity-H", "ToUnicode": pdftext.Ref(5)})(b"\x00\x04")


class _Table:
    """A file with one ToUnicode table."""

    def __init__(self, letters):
        self.body = "1 beginbfchar " + " ".join(f"<{n:04X}> <{ord(c):04X}>" for n, c in letters.items()) + " endbfchar"

    def get(self, value):
        return value

    def stream(self, number):
        return self.body.encode()


def test_the_dates_are_the_front_pages_own_and_no_day_is_made_up():
    assert guides.dates("Oslo 16.12.2022 \nSist oppdatert Januar 2026") == {"published": "2022-12-16", "last_changed": "2026-01"}
    assert guides.dates("02.02.2018 \nSist revidert: \nnovember 2026 ") == {"published": "2018-02-02", "last_changed": "2026-11"}
    assert guides.dates("Sist oppdatert 3. mars 2026") == {"published": None, "last_changed": "2026-03-03"}
    assert guides.dates("Veileder") == {"published": None, "last_changed": None}


def test_a_citation_that_names_its_law_is_tied_to_the_section():
    # Sentences from the veiledere, with the line breaks of the PDFs.
    result = guides.citations(["skal ikke denne utgiften innvilges brukeren som økonomisk stønad etter sotjl. §§ 18 eller 19, men\n"
                               "Innhenting av opplysninger står omtalt i merknadene til sotjl. § 43 og samtykke i punkt 5.41.2.5 i\n"
                               "Se avsnitt 1.3 om skillet mellom sotjl. § 17 og fvl. §\n", "11.\nrollen etter Nav-\nloven § 13. Det er kommunen\n"
                               "• Utlendingsforskriften § 19-7\n"], [[], []])
    assert set(linked(result)) == {(SOTJL, "18"), (SOTJL, "19"), (SOTJL, "43"), (SOTJL, "17"), (FVL, "11"), ("law:2006-06-16-20", "13"),
                                   ("forskrift:2009-10-15-1286", "19-7")}
    assert linked(result)[(SOTJL, "18")]["cited_as"] == "sotjl. §§ 18 eller 19" and linked(result)[("law:2006-06-16-20", "13")]["cited_as"] == "Nav-loven § 13"
    assert linked(result)[(FVL, "11")]["page"] == 1                 # where the citation starts
    assert {r["link_basis"] for r in result["sections"]} == {"cited_in_text"} and result["not_linked"] == [] and result["citations_linked"] == 6


@pytest.mark.parametrize("text, reason", [
    ("vurdere å gi stønad etter § 19 dersom", "word_before_is_no_current_law_or_regulation"),
    ("Utl. § 108. En eventuell bot", "word_before_is_no_current_law_or_regulation"),
    ("Veiledningsplikten i forvaltningsloven § 11", "name_shared_by_two_laws"),
    ("Kapittel 2 §§ 2 til 7 i forskrift til fvl. (lovdata)", "no_law_named_right_before"),
    ("i forskrift til sosialtjenesteloven § 4 om", "no_law_named_right_before"),
    ("§ 17. Opplysning, råd og veiledning", "no_law_named_right_before"),
])
def test_a_citation_that_does_not_say_which_law_is_tied_to_nothing_and_listed(text, reason):
    result = guides.citations([text], [[]])
    assert result["sections"] == [] and [c["reason"] for c in result["not_linked"]] == [reason]


def test_the_publishers_own_link_ties_a_section_and_the_contents_page_is_not_where_it_is_cited():
    law = "https://lovdata.no/pro/#document/NL/lov/"
    result = guides.citations(["Innhold \n3.2 Utmåling av stønad etter sosialtjenesteloven § 18 ..... 8", "3.2 Utmåling etter sosialtjenesteloven § 18", "Nyttige kilder"],
                              [[], [], [law + "2009-12-18-131/%C2%A718", law + "1967-02-10/%C2%A717", law + "2009-12-18-131", "https://lovdata.no/pro/#document/NAV/rundskriv/r35-00/*"]])
    rows = linked(result)
    assert set(rows) == {(SOTJL, "18"), (FVL, "17")}
    assert rows[(SOTJL, "18")] == {"document_id": SOTJL, "section_number": "18", "link_basis": "publisher_link", "cited_as": "sosialtjenesteloven § 18", "page": 2}
    assert rows[(FVL, "17")]["cited_as"] is None and rows[(FVL, "17")]["page"] == 3


def _site(third: bytes) -> dict[str, tuple[int, bytes]]:
    one = pdf([["Veileder"], ["vedtak etter sotjl. § 17"]], footer="Sist oppdatert november 2026")
    return {guides.LIST_PAGE: (200, LIST.encode()), "https://www.nav.no" + P17: (200, one), "https://www.nav.no" + EOS: (200, pdf([["Utlendingsloven § 117."]])),
            "https://www.nav.no" + OKON: (200, third)}


def test_a_run_writes_one_record_per_veileder_and_section_and_asks_slowly(tmp_path):
    site, waits = _site(pdf([["Forvaltningsloven § 17 og sotjl. § 41"]])), []
    fetcher = cli.Fetcher(tmp_path / "cache", http=site.__getitem__, sleep=waits.append)
    manifest = cli.run_guides(tmp_path / "out", tmp_path / "cache", fetcher, "2026-12-22T00:00:00Z")
    assert manifest["ok"] and manifest["licence_verified"] is False and waits == [3.0, 3.0, 3.0]
    rows = [json.loads(line) for line in (tmp_path / "out" / cli.RECORDS_FILE).read_text("utf-8").splitlines()]
    assert [(r["document_id"], r["section_number"]) for r in rows] == [(SOTJL, "17"), ("law:2008-05-15-35", "117"), (SOTJL, "41")]
    first = rows[0]
    assert first["id"] == "nav:veileder-sosialtjenesteloven-17-om-opplysning-rad-og-veiledning:law:2009-12-18-131:17"
    assert first["document_kind"] == "Veileder" and first["comment"] is None and first["last_changed"] == "2026-11"
    assert first["section_url"] == "https://www.nav.no" + P17 + "#page=2"
    assert manifest["citations_linked"] == 3 and manifest["not_linked_by_reason"] == {"name_shared_by_two_laws": 1}
    again = cli.Fetcher(tmp_path / "cache", http=site.__getitem__, sleep=waits.append)
    cli.run_guides(tmp_path / "out", tmp_path / "cache", again)
    assert again.requested == [guides.LIST_PAGE] and again.from_cache == 3


def test_a_veileder_with_no_section_or_a_short_list_fails_the_run(tmp_path):
    site = _site(pdf([["Ingen paragrafer"]]))
    manifest = cli.run_guides(tmp_path / "a", tmp_path / "ca", cli.Fetcher(tmp_path / "ca", http=site.__getitem__, sleep=lambda s: None))
    assert not manifest["ok"] and manifest["failures"][0].startswith("a_veileder_with_no_section")
    site[guides.LIST_PAGE] = (200, LIST.replace(OKON, "https://www.regjeringen.no/x.pdf").encode())
    manifest = cli.run_guides(tmp_path / "b", tmp_path / "cb", cli.Fetcher(tmp_path / "cb", http=site.__getitem__, sleep=lambda s: None))
    assert manifest["failures"] == ["too_few_veiledere_on_the_list"]


def test_a_refusal_stops_the_run(tmp_path):
    with pytest.raises(cli.SourceError, match="403"):
        cli.run_guides(tmp_path / "out", tmp_path / "cache", cli.Fetcher(tmp_path / "cache", http=lambda a: (403, b""), sleep=lambda s: None))
