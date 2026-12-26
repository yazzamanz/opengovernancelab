"""The Nav connector (issue #152): which veiledere are listed, what a PDF says, and what the build makes of it. No network."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tracemalloc
import urllib.error
import urllib.request
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core/connectors/nav_no"))

from nav_no import __main__ as cli  # noqa: E402
from nav_no import guides, pdftext, statements  # noqa: E402

from ogl_publish.citedin import Linker  # noqa: E402
from ogl_publish.quoting import quotable  # noqa: E402
from ogl_publish.steps import rundskrivcomments  # noqa: E402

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
        packed[40 + i] = f"<</Subtype/Link/Rect[69 {757 - 14 * i} 300 {770 - 14 * i}]/A<</S/URI/URI({link})>>>>"   # round line i of page 1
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


def test_an_answer_that_is_too_large_is_not_read_whole(monkeypatch):
    import io

    class Answer(io.BytesIO):
        status = 200

    class Opener:
        def open(self, request, timeout):
            return Answer(b"x" * 50)

    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *handlers: Opener())
    assert cli.http_get(guides.LIST_PAGE) == (200, b"x" * 50)
    monkeypatch.setattr(cli, "MOST_BYTES", 49)
    with pytest.raises(cli.SourceError, match="more than 49 bytes"):
        cli.http_get(guides.LIST_PAGE)


def test_a_pdf_is_read_whole_with_its_footer_kept_apart_and_its_links():
    read = pdftext.read_pdf(pdf([["Økt råd – «her", "og nå»"], ["Side to"]], footer="Sist oppdatert november 2026", links=[r"https://lovdata.no/x\(1\)"]))
    assert [p.split() for p in read["pages"]] == [["Økt", "råd", "–", "«her", "og", "nå»"], ["Side", "to"]]
    assert "Sist oppdatert november 2026" in read["artifacts"][0] and read["links"] == [[{"href": "https://lovdata.no/x(1)", "text": "Økt råd – «her"}], []]


def test_a_pdf_of_another_kind_is_refused_and_no_letter_is_guessed():
    good = pdf([["abc"]])
    for bad in (b"<html>", pdf([["abc"]], filter_name="LZWDecode"), pdf([["abc"]], trailer="/Encrypt 9 0 R"), good[:len(good) // 2]):
        with pytest.raises(pdftext.NotReadable):
            pdftext.read_pdf(bad)
    with pytest.raises(pdftext.NotReadable, match="not in the font's table"):
        pdftext._letters(_Table({3: "a"}), {"Subtype": "Type0", "Encoding": "Identity-H", "ToUnicode": pdftext.Ref(5)})(b"\x00\x04")


def _raw(*objects: bytes) -> bytes:
    return b"%PDF-1.7\n" + b"\n".join(objects) + b"\ntrailer\n<</Root 1 0 R>>\n%%EOF"


# Each of these made the reader run for ever or fill the memory (QA on #387).
HOSTILE = {
    "a negative length": _raw(b"1 0 obj <</Length -40>> stream\nabc\nendstream endobj"),
    "a length past the end of the file": _raw(b"1 0 obj <</Length 99999999>> stream\nabc\nendstream endobj"),
    "a length too large for a number": _raw(b"1 0 obj <</Length " + b"9" * 400 + b">> stream\nabc\nendstream endobj"),
    "a stream with no end": _raw(b"1 0 obj <</Length 9 0 R>> stream\nabc"),
    "an object that points at itself": _raw(b"1 0 obj 1 0 R endobj"),
    "two objects that point at each other": _raw(b"1 0 obj 2 0 R endobj", b"2 0 obj 1 0 R endobj"),
    "a page tree that holds itself": _raw(b"1 0 obj <</Pages 2 0 R>> endobj", b"2 0 obj <</Type/Pages/Kids[2 0 R]>> endobj"),
}


@pytest.mark.parametrize("name", HOSTILE)
def test_a_broken_or_hostile_pdf_is_refused_and_never_hangs(name):
    code = "import sys; from nav_no import pdftext\ntry: pdftext.read_pdf(sys.stdin.buffer.read())\nexcept pdftext.NotReadable: print('refused')"
    done = subprocess.run([sys.executable, "-c", code], input=HOSTILE[name], capture_output=True, timeout=20, env={"PYTHONPATH": str(ROOT / "core/connectors/nav_no")})
    assert done.stdout.strip() == b"refused", done.stderr.decode()[-500:]


def _stream(number: int, body: bytes, extra: bytes = b"", packed: bool = True) -> bytes:
    data = zlib.compress(body) if packed else body
    return b"%d 0 obj <<%s%s/Length %d>> stream\n" % (number, b"/Filter/FlateDecode" if packed else b"", extra, len(data)) + data + b"\nendstream endobj"


def _page(contents: bytes, *more: bytes, page: bytes = b"", kids: int = 1) -> bytes:
    return _raw(b"1 0 obj <</Pages 2 0 R>> endobj", b"2 0 obj <</Type/Pages/Kids[" + b" ".join(b"%d 0 R" % (100 + n) for n in range(kids)) + b"]>> endobj",
                *(b"%d 0 obj <</Type/Page/Contents 4 0 R/Resources<</Font<</F 5 0 R>>>>%s>> endobj" % (100 + n, page) for n in range(kids)),
                contents, b"5 0 obj <</Subtype/Type0/Encoding/Identity-H/ToUnicode 6 0 R>> endobj", *more)


def _tree(levels: int, wide: int) -> bytes:
    """A page tree of few objects and very many paths: each level holds the next one many times."""
    return _raw(b"1 0 obj <</Pages 10 0 R>> endobj", *(b"%d 0 obj <</Type/Pages/Kids[%s]>> endobj" % (10 + n, b" ".join([b"%d 0 R" % (11 + n)] * wide)) for n in range(levels)),
                b"%d 0 obj <</Type/Page>> endobj" % (10 + levels))


def _long_text(links: int, *more: bytes, codes: int = 60_000) -> bytes:
    """One page that shows ``codes`` codes in one run and one in another, each standing for eight letters outside the first 65,536, and the object 8 as a link, ``links`` times."""
    return _page(_stream(4, b"BT /F 9 Tf <" + b"0003" * codes + b"> Tj <0003> Tj ET"), _stream(6, b"1 beginbfchar <0003> <" + b"D83DDE00" * 8 + b"> endbfchar"), *more,
                 page=b"/Annots[" + b"8 0 R " * links + b"]")


SHOW = _stream(4, b"BT /F 9 Tf <0003> Tj ET")
# Small files whose cost grows far faster than their size: the first two, and those with full ranges, empty tables and trailers, from QA on #387; the rest from reading the reader for more of the same.
COSTLY = {
    "a page tree with very many paths": lambda: _tree(5, 40),
    "ranges of very many letters": lambda: _page(SHOW, _stream(6, b"40 beginbfrange " + b"".join(b"<%02X000000> <%02X10FFFF> <0000> " % (n, n) for n in range(40)) + b"endbfrange")),
    "very many full ranges in one table": lambda: _page(SHOW, _stream(6, b"beginbfrange " + b"<0000> <FFFF> <0041> " * 3000 + b"endbfrange")),
    "a few full ranges read again for very many pages": lambda: _page(SHOW, _stream(6, b"beginbfrange " + b"<0000> <FFFF> <0041> " * 20 + b"endbfrange"), kids=2000),
    "a full table and very many empty ones": lambda: _page(SHOW, _stream(6, b"beginbfrange <0000> <FFFF> <0041> endbfrange " + b"beginbfchar endbfchar " * 50_000)),
    "trailers inside each other": lambda: _page(SHOW, _stream(6, b"")) + b"trailer <</A " * 20_000 + b">> " * 20_000,
    "one letter that is a very long text": lambda: _page(SHOW, _stream(6, b"1 beginbfrange <0000> <FFFF> <" + b"0041" * 500_000 + b"> endbfrange")),
    "a table that begins and never ends": lambda: _page(SHOW, _stream(6, b"beginbfchar " * 700_000)),
    "a stream that unpacks without end": lambda: _page(_stream(4, b" " * 300_000_000)),
    "one unpacked stream on very many pages": lambda: _page(_stream(4, b"0 " * 400_000, packed=False), kids=1500),
    "very many pages": lambda: _page(_stream(4, b""), kids=60_000),
    "an index that names one large value very often": lambda: _raw(b"1 0 obj <</Pages 2 0 R>> endobj", _stream(
        7, (index := b"".join(b"%d 0 " % (1000 + n) for n in range(60_000))) + b"[" + b"0 " * 200_000 + b"]", b"/Type/ObjStm/N 60000/First %d" % len(index))),
    "very many pictures that begin and never end": lambda: _page(_stream(4, b"BI " * 2_000_000)),
    "very many marks inside each other": lambda: _page(_stream(4, b"BT /F 9 Tf " + b"/P BMC " * 200_000 + b"<0003> Tj " * 200_000), _stream(6, b"1 beginbfchar <0003> <0041> endbfchar")),
    "very many links over very many words": lambda: _page(_stream(4, b"BT /F 9 Tf " + b"<0003> Tj " * 150_000), _stream(6, b"1 beginbfchar <0003> <0041> endbfchar"),
                                                         b"8 0 obj <</Rect[0 0 9 9]/A<</URI(x)>>>> endobj", page=b"/Annots[" + b"8 0 R " * 100_000 + b"]"),
    "a page-sized link laid many times over one long run": lambda: _long_text(1_000, b"8 0 obj <</Rect[-9 -9 9 9]/A<</URI(https://lovdata.no/x)>>>> endobj"),
    "one link with a very long address, many times": lambda: _page(SHOW, _stream(6, b"1 beginbfchar <0003> <0041> endbfchar"),
                                                                b"8 0 obj <</Rect[0 0 9 9]/A<</URI(" + b"x" * 1_000_000 + b")>>>> endobj", page=b"/Annots[" + b"8 0 R " * 2_000 + b"]"),
}


@pytest.mark.parametrize("name", COSTLY)
def test_a_file_that_costs_far_more_than_its_size_is_read_or_refused_in_little_time_and_memory(name, tmp_path):
    """With a fifth of the real limit, to be quick; at the real one each took under 11 s on 22 Dec 2026."""
    path = tmp_path / "costly.pdf"
    path.write_bytes(COSTLY[name]())
    code = ("import resource, sys; resource.setrlimit(resource.RLIMIT_AS, (1_000_000_000,) * 2)\nfrom nav_no import pdftext\npdftext.MOST_WORK = 4_000_000\n"
            "try: pdftext.read_pdf(open(sys.argv[1], 'rb').read()); print('read')\nexcept pdftext.NotReadable as error: print('memory' if 'MemoryError' in str(error) else 'refused')")
    done = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True, timeout=15, env={"PYTHONPATH": str(ROOT / "core/connectors/nav_no")})
    assert done.stdout.strip() in (b"read", b"refused"), done.stderr.decode()[-500:]


def test_a_file_from_the_net_is_read_in_a_process_that_is_stopped_at_its_limits(monkeypatch, tmp_path):
    good = pdf([["Økt råd"]], links=["https://lovdata.no/x"])
    assert pdftext.read_apart(good) == pdftext.read_pdf(good)
    with pytest.raises(pdftext.NotReadable, match="not a PDF"):
        pdftext.read_apart(b"<html>")
    monkeypatch.setattr(pdftext, "MOST_MEMORY", 60_000_000)                      # whatever the budget misses
    with pytest.raises(pdftext.NotReadable):
        pdftext.read_apart(COSTLY["one unpacked stream on very many pages"]())
    # A reader that does not end by itself: a quick one could be done before the timer here goes off (issue #848).
    (tmp_path / "reader.py").write_text("import time; time.sleep(60)", "utf-8")
    monkeypatch.setattr(pdftext, "__file__", str(tmp_path / "reader.py"))
    monkeypatch.setattr(pdftext, "MOST_SECONDS", 0.2)
    with pytest.raises(pdftext.NotReadable, match="took more than 0.2 seconds"):
        pdftext.read_apart(good)


def test_the_connector_holds_no_more_of_the_readers_answer_than_its_limit():
    """The reader's process has a limit on its memory; the connector's own has none, so it must stop reading by itself (#418)."""
    costly = _long_text(0, codes=200_000)                                        # within the budget; its answer is 38 MB
    assert len(costly) < 10_000
    tracemalloc.start()
    try:
        with pytest.raises(pdftext.NotReadable, match="answered with more than"):
            pdftext.read_apart(costly)
        assert tracemalloc.get_traced_memory()[1] < 3 * pdftext.MOST_ANSWER
    finally:
        tracemalloc.stop()


@pytest.mark.parametrize("answer", ["print('{\"pages\": [')", "print('[' * 200_000)", "import sys; sys.stdout.buffer.write(b'\\xff\\xfe\\x00')", "pass"])
def test_an_answer_that_is_not_json_is_refused(monkeypatch, tmp_path, answer):
    (tmp_path / "reader.py").write_text(answer, "utf-8")
    monkeypatch.setattr(pdftext, "__file__", str(tmp_path / "reader.py"))
    with pytest.raises(pdftext.NotReadable, match="answer"):
        pdftext.read_apart(b"%PDF-")


def test_a_reader_that_fills_its_error_stream_is_stopped_too(monkeypatch, tmp_path):
    (tmp_path / "reader.py").write_text("import sys\nwhile True: sys.stderr.write('x' * 100_000)", "utf-8")
    monkeypatch.setattr(pdftext, "__file__", str(tmp_path / "reader.py"))
    monkeypatch.setattr(pdftext, "MOST_SECONDS", 20)
    with pytest.raises(pdftext.NotReadable, match="answered with more than"):
        pdftext.read_apart(b"%PDF-")


def test_the_connector_reads_no_pdf_in_its_own_process(monkeypatch, tmp_path):
    monkeypatch.setattr(pdftext, "read_pdf", lambda data: pytest.fail("read in the connector's own process"))
    site = _site(pdf([["sotjl. § 41"]], footer="Sist oppdatert Januar 2026"))
    assert cli.run_guides(tmp_path, tmp_path / "c", cli.Fetcher(tmp_path / "c", http=site.__getitem__, sleep=lambda s: None))["records"] == 3


class _Table:
    """A file with one ToUnicode table."""

    def __init__(self, letters):
        self.tables = {}
        self.body = "1 beginbfchar " + " ".join(f"<{n:04X}> <{ord(c):04X}>" for n, c in letters.items()) + " endbfchar"

    def get(self, value):
        return value

    def stream(self, number):
        return self.body.encode()

    def spend(self, cost):
        pass


def test_the_dates_are_the_front_pages_own_and_no_day_is_made_up():
    assert guides.dates("Oslo 16.12.2022 \nSist oppdatert Januar 2026") == {"published": "2022-12-16", "last_changed": "2026-01"}
    assert guides.dates("02.02.2018 \nSist revidert: \nnovember 2026 ") == {"published": "2018-02-02", "last_changed": "2026-11"}
    assert guides.dates("Sist oppdatert 3. mars 2026") == {"published": None, "last_changed": "2026-03-03"}
    assert guides.dates("Veileder") == {"published": None, "last_changed": None}


def test_each_page_is_a_passage_with_navs_links_and_the_contents_come_last():
    link = {"href": "https://lovdata.no/pro/#document/NL/lov/2009-12-18-131/%C2%A712", "text": "Sosialtjenesteloven § 12"}
    found = guides.passages(["Forside", "Innhold \n3.2 Utmåling etter sosialtjenesteloven § 18 .... 8", "følger av Nav-\nloven § 13. \n• Sosialtjenesteloven § 12 \n", " "],
                            [[], [], [link, {"href": "https://www.nav.no/x", "text": "x"}], []])
    assert [p["anchor"] for p in found] == ["page=1", "page=3", "page=2"] and found[1]["heading"] == "Side 3 i PDF-en"
    assert found[1]["text"] == "følger av Nav-loven § 13. ; Sosialtjenesteloven § 12" and found[1]["links"] == [{**link, "href": "https://lovdata.no/dokument/NL/lov/2009-12-18-131/%C2%A712"}] and "links" not in found[0]


# --- in the build ----------------------------------------------------------------------------------------------

SOTJL, FVL, NEW_FVL, NAVL = "law:2009-12-18-131", "law:1967-02-10-0", "law:2025-06-20-81", "law:2006-06-16-20"


def _law(key: str, title: str, short: str, valid_from: str | None) -> dict:
    return {"id": key, "kind": "law", "lov_id": key.split(":")[1], "title": title, "short_title": short, "valid_from": valid_from,
            "in_force_state": "in_force" if valid_from else "not_in_force", "in_force_as_of": "2026-12-21", "date_in_force_raw": valid_from}


LAWS = [_law(SOTJL, "Lov om sosiale tjenester i arbeids- og velferdsforvaltningen (sosialtjenesteloven)", "Sosialtjenesteloven – sotjl", "2010-01-01"),
        _law(FVL, "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "Forvaltningsloven – fvl", "1970-01-01"),
        _law(NEW_FVL, "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)", "Forvaltningsloven", None),
        _law(NAVL, "Lov om arbeids- og velferdsforvaltningen (arbeids- og velferdsforvaltningsloven)", "NAV-loven", "2006-07-01")]
SECTIONS = [{"id": f"section:{law.split(':')[1]}:paragraf-{n}", "document_id": law, "number": n, "ordinal": i}
            for i, (law, n) in enumerate([(SOTJL, "12"), (SOTJL, "18"), (SOTJL, "19"), (SOTJL, "43"), (FVL, "11"), (FVL, "17"), (NEW_FVL, "11"), (NAVL, "13")])]


class _Build:
    """What the step asks of a build."""

    def __init__(self, path: Path, name: str = "nav_guides") -> None:
        self.path, self.name, self.notes, self.failed = path, name, {}, []

    def input(self, name: str):
        assert name == self.name
        return self

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.failed += [] if ok else [name]

    def check_none(self, name: str, found: list) -> None:
        self.check(name, not found)


def _rows(tmp_path: Path, pages: list[list[str]], links: list[str] = ()) -> tuple[list[dict], _Build]:
    site = _site(pdf(pages, footer="Sist oppdatert Januar 2026", links=links))
    site[guides.LIST_PAGE] = (200, LIST.encode())
    cli.run_guides(tmp_path, tmp_path / "cache", cli.Fetcher(tmp_path / "cache", http=site.__getitem__, sleep=lambda s: None))
    build = _Build(tmp_path / cli.RECORDS_FILE)
    rows = rundskrivcomments._pages(build, rundskrivcomments.NAV, Linker(LAWS, SECTIONS, []), {"fewest_guidance_rows": 1})
    return [r for r in rows if r["rundskriv_title"].startswith("Veileder om økonomisk")], build


def test_navs_own_link_to_a_section_ties_it_and_the_row_opens_the_pdf_at_the_page(tmp_path):
    law = "https://lovdata.no/pro/#document/NL/lov/"
    rows, build = _rows(tmp_path, [["Sosialtjenesteloven § 12", "Forvaltningsloven § 17"], ["annet"]], [law + "2009-12-18-131/%C2%A712", law + "1967-02-10/%C2%A717"])
    assert [(r["document_id"], r["link_basis"], r["cited_as"]) for r in rows] == [(SOTJL, "publisher_link", "Sosialtjenesteloven § 12"), (FVL, "publisher_link", "Forvaltningsloven § 17")]
    row = rows[0]
    assert row["id"] == "nav:veileder-om-okonomisk-stonad-etter-sosialtjenesteloven:2009-12-18-131:paragraf-12"
    assert row["section_url"] == "https://www.nav.no" + OKON + "#page=1" and row["heading"] == "Side 1 i PDF-en" and row["chapter_heading"] is None
    assert row["document_kind"] == "Veileder" and row["last_changed"] == "2026-01" and row["comment"] is None and row["issuer"] == "Arbeids- og velferdsdirektoratet"
    assert build.failed == [] and rundskrivcomments.NAV.licence is None and rundskrivcomments.NAV.licence_verified is False


def test_a_written_citation_that_names_its_law_ties_the_section_and_is_unreviewed(tmp_path):
    rows, build = _rows(tmp_path, [["økonomisk stønad etter sotjl. §§ 18 eller 19, men", "omtalt i merknadene til sotjl. § 43 og samtykke", "rollen etter Nav-", "loven § 13. Det er",
                                    "forvaltningsloven § 11 gjelder", "gi stønad etter § 12 dersom"]])
    assert [(r["document_id"], r["section_id"].rsplit("-", 1)[1]) for r in rows] == [(SOTJL, "18"), (SOTJL, "19"), (SOTJL, "43"), (NAVL, "13"), (FVL, "11")]
    assert {(r["link_basis"], r["link_class"], r["review_status"]) for r in rows} == {("cited_in_text", "suggested", "unreviewed")}
    assert build.notes["guidance"]["nav_guides"]["places_not_tied"]["no_law_named_beside_it"] == 1   # "etter § 12" names no law


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's code")
def test_the_page_shows_a_month_as_a_month_and_makes_up_no_day():
    source = (ROOT / "site/portal/src/front.js").read_text("utf-8")
    code = source[source.index("const MONTH_NAMES"):source.index("const REPO")] + 'console.log(["2026-11", "2026-01-05", "2026-11-3", null].map(day).join("|"))'
    assert subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout.strip() == "november 2026|5.1.2026|ukjent dato|ukjent dato"


def _site(third: bytes) -> dict[str, tuple[int, bytes]]:
    one = pdf([["Veileder"], ["vedtak etter sotjl. § 17"]], footer="Sist oppdatert november 2026")
    return {guides.LIST_PAGE: (200, LIST.encode()), "https://www.nav.no" + P17: (200, one), "https://www.nav.no" + EOS: (200, pdf([["Utlendingsloven § 117."]], footer="Sist revidert: november 2026")),
            "https://www.nav.no" + OKON: (200, third)}


def test_a_run_writes_one_record_per_veileder_and_asks_slowly(tmp_path):
    site, waits = _site(pdf([["Oslo 16.12.2022"], ["sotjl. § 41"]], footer="Sist oppdatert Januar 2026")), []
    manifest = cli.run_guides(tmp_path / "out", tmp_path / "cache", cli.Fetcher(tmp_path / "cache", http=site.__getitem__, sleep=waits.append), "2026-12-22T00:00:00Z")
    assert manifest["ok"] and manifest["licence_verified"] is False and waits == [3.0, 3.0, 3.0]
    rows = [json.loads(line) for line in (tmp_path / "out" / cli.RECORDS_FILE).read_text("utf-8").splitlines()]
    assert len(rows) == 3 and rows[0]["id"] == "nav:veileder-sosialtjenesteloven-17-om-opplysning-rad-og-veiledning"
    assert (rows[2]["published"], rows[2]["last_changed"], rows[2]["kind"], rows[2]["publisher_status"]) == ("2022-12-16", "2026-01", "Veileder", None)
    assert rows[2]["document_url"] == rows[2]["page_url"] == "https://www.nav.no" + OKON
    again = cli.Fetcher(tmp_path / "cache", http=site.__getitem__, sleep=waits.append)
    cli.run_guides(tmp_path / "out", tmp_path / "cache", again)
    assert again.requested == [guides.LIST_PAGE] and again.from_cache == 3


def test_a_veileder_without_a_date_or_a_short_list_fails_the_run(tmp_path):
    def run(name: str, site: dict) -> list[str]:
        return cli.run_guides(tmp_path / name, tmp_path / name / "c", cli.Fetcher(tmp_path / name / "c", http=site.__getitem__, sleep=lambda s: None))["failures"]

    assert run("a", _site(pdf([["Ingen dato"]]))) == ["a_veileder_with_no_date_of_change: nav:veileder-om-okonomisk-stonad-etter-sosialtjenesteloven"]
    site = _site(pdf([["x"]]))
    site[guides.LIST_PAGE] = (200, LIST.replace(OKON, "https://www.regjeringen.no/x.pdf").encode())
    assert run("b", site) == ["too_few_veiledere_on_the_list"]


def test_a_refusal_stops_the_run(tmp_path):
    with pytest.raises(cli.SourceError, match="403"):
        cli.run_guides(tmp_path / "out", tmp_path / "cache", cli.Fetcher(tmp_path / "cache", http=lambda a: (403, b""), sleep=lambda s: None))


# --- the tolkningsuttalelser -------------------------------------------------------------------------------------

def item(title: str, body: str) -> str:
    return (f'<div data-expanded="false" class="aksel-accordion__item T"><h4 class="x"><button type="button" class="aksel-accordion__header"><span><svg><title>Vis</title></svg></span>'
            f'<span class="aksel-heading">{title}</span></button></h4><div class="aksel-accordion__content">{body}</div></div>')


# The form of nav.no on 22 Dec 2026. The first letter's words are cut from it; [NAVN] stands where a letter could name someone.
STATEMENTS = LIST + '<h3 id="lovens-virkeomrade"><a href="#l">Lovens virkeområde</a></h3>' + item(
    "Om omvendt voldsalarm", "<p>Dato: 21.10.2026</p><p>Direktoratet viser til brev datert 06.10.2026, hvor dere spør om sosialtjenesteloven § 12.</p>"
    "<h4>Arbeids- og velferdsdirektoratets vurdering</h4><p>Kommunen skal foreta en vurdering, jf. sosialtjenesteloven § 18. Det er alt.</p>") + item(
    "Om slankemedisin – på hvit resept", "<p>9.januar 2025</p><p>Saken gjelder [NAVN]. Stønad gis etter sotjl. § 19. " + "Mer tekst. " * 10 + "</p>") + item(
    "Om presisering", "<p>Vi viser til henvendelse datert 02.05.25 om sotjl. § 43. " + "Mer tekst. " * 10 + "</p>") + item(
    "Se også", "<p>Se svar om depositum</p>") + '<h2 id="kontakt">Kontakt</h2>' + item("Ikke med", "<p>01.01.2020 sotjl. § 19" + " tekst" * 30 + "</p>")


def test_a_statement_keeps_its_title_date_and_the_directorates_sentences_that_cite():
    read = statements.read_statements(STATEMENTS)
    first, second, third = read["records"]
    assert (first["document_title"], first["published"], first["last_changed"], first["kind"]) == ("Om omvendt voldsalarm", "2026-10-21", "2026-10-21", "Tolkningsuttalelse")
    assert first["passages"] == [{"heading": "Lovens virkeområde", "anchor": None, "text": "Kommunen skal foreta en vurdering, jf. sosialtjenesteloven § 18."}]   # not the asker's § 12
    assert second["published"] == "2025-01-09" and [p["text"] for p in second["passages"]] == ["Stønad gis etter sotjl. § 19."]
    assert "[NAVN]" not in json.dumps(read, ensure_ascii=False)
    assert third["published"] is None                                                       # the date is the question's, not the letter's
    assert read["pointers"] == 1 and read["from_the_assessment_only"] == 1 and read["sentences"] == read["sentences_kept"] + read["sentences_dropped"]
    assert second["document_url"] == guides.LIST_PAGE + "#lovens-virkeomrade:~:text=Om%20slankemedisin%20%E2%80%93%20p%C3%A5%20hvit%20resept"


@pytest.mark.parametrize("title", ["Klage fra 010190 12345", "Svar til fru Prøve", "Med vennlig hilsen"])
def test_a_title_that_may_name_a_person_stops_the_run(title):
    with pytest.raises(guides.LayoutChanged, match="person"):
        statements.read_statements(STATEMENTS.replace("Om omvendt voldsalarm", title))


def test_a_page_of_another_form_stops_the_run_and_a_short_list_fails_it(tmp_path):
    with pytest.raises(guides.LayoutChanged):
        statements.read_statements(STATEMENTS.replace('id="uttalelser-og', 'id="andre-og'))
    manifest = cli.run_statements(tmp_path, tmp_path / "c", cli.Fetcher(tmp_path / "c", http=lambda a: (200, STATEMENTS.encode()), sleep=lambda s: None))
    assert manifest["failures"] == ["too_few_statements_on_the_page"] and manifest["without_a_date"] == ["Om presisering"] and manifest["requests"] == 1


def _built_statements(tmp_path: Path) -> tuple[list[dict], _Build]:
    letter = STATEMENTS.replace("Det er alt.", "Rundskrivet er ikke bindende for den som har søkt etter sosialtjenesteloven § 18.")
    cli.run_statements(tmp_path, tmp_path / "c", cli.Fetcher(tmp_path / "c", http=lambda a: (200, letter.encode()), sleep=lambda s: None))
    build = _Build(tmp_path / cli.STATEMENTS_FILE, "nav_statements")
    rows = rundskrivcomments._pages(build, rundskrivcomments.NAV_STATEMENTS, Linker(LAWS, SECTIONS, []), {"fewest_guidance_rows": 1, "fewest_guidance_pages": 1})
    return rows, build


def test_a_letters_sentence_is_in_the_table_only_as_a_quote_on_the_law_in_general(tmp_path):
    rows, build = _built_statements(tmp_path)
    kept = [p["text"] for line in build.path.read_text("utf-8").splitlines() for p in json.loads(line)["passages"]]
    assert any("ikke bindende" in sentence for sentence in kept)                              # the sentence is read ...
    assert rows and all(r["binding_words"] is None for r in rows)                             # ... and not published
    quotes = {r["quote"] for r in rows if r["quote"]}
    assert quotes and quotes <= set(kept) and all(quotable({"text": q}, letters=True) == [q] for q in quotes)
    without = json.dumps([[{**r, "quote": None} for r in rows], build.notes], ensure_ascii=False)
    assert not any(sentence in without for sentence in kept)
    assert build.notes["guidance"]["nav_statements"]["documents_that_say_whether_they_bind"] == [] and build.failed == []
    assert {r["rundskriv"] for r in rows} == {"tolkning-sosialtjenesteloven"}


@pytest.mark.parametrize("field, words", [("binding_words", "Rundskrivet er ikke bindende."), ("comment", "En setning."), ("quote", "Hun har søkt om stønad etter sosialtjenesteloven § 18 for seg og barna."), ("cited_as", "Saken gjelder [NAVN], som har søkt om stønad."),
                                          ("cited_as", "Saken gjelder [NAVN], som har søkt om stønad etter sosialtjenesteloven § 18")])
def test_a_hard_check_stops_a_build_that_would_publish_a_letters_words(tmp_path, field, words):
    rows, _ = _built_statements(tmp_path)
    assert rundskrivcomments.words_that_may_not_be_shown(rows) == []
    assert rundskrivcomments.words_that_may_not_be_shown([{**rows[0], field: words}]) == [rows[0]["id"]]
    assert rundskrivcomments.words_that_may_not_be_shown([{**rows[0], "input": "nav_guides", field: words}]) == []


def _statement_rows(count: int) -> dict:
    row = {"input": "nav_statements", "issuer": "Arbeids- og velferdsdirektoratet", "document_kind": "Tolkningsuttalelse", "comment_characters": 0, "comment": None, "link_basis": "cited_in_text",
           "cited_as": "sotjl. § 18", "section_id": "s", "section_number": "18", "section_title": "Stønad", "section_changed_since": None}
    rows = [{**row, "id": str(n), "rundskriv_title": f"Om sak {n}", "document_url": f"https://www.nav.no/x#{n}", "published": f"20{10 + n}-01-02"} for n in range(count)]
    rows[0]["section_changed_since"] = "2021-01-01"
    return {"data": rows, "caveats": [], "caveats_nb": [], "provenance": [{"input": "nav_statements", "attribution": "Kilde: Arbeids- og velferdsdirektoratet", "licence": None, "licence_verified": False}]}


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's code")
def test_the_section_lists_the_newest_statements_and_folds_the_older():
    from test_rundskriv_comments_portal import find, render, text

    shown = render("commentsBlock", _statement_rows(7))
    [block] = find(shown, "section")
    assert "Tolkningsuttalelser som nevner paragrafen (7)" in text(block) and "Ikke validert" in text(block) and "ikke bekreftet" not in text(block)
    assert [text(a) for a in find(block, "a")] == [f"Om sak {n}" for n in range(6, -1, -1)]
    [older] = find(block, "details")
    assert "Vis 2 eldre uttalelser" in text(older) and "Paragrafen er endret etter det (1.1.2021)" in text(older) and "Om sak 1 · 2.1.2011 · nevner «sotjl. § 18»" in text(older)
    assert not find(render("commentsBlock", _statement_rows(5)), "details")
    assert "Paragrafer som er nevnt i tolkningsuttalelser (1)" in text(render("commentedSections", _statement_rows(2)))
    words = text(render("typeNotIncluded", {"__args": [[{"document_id": SOTJL, "document_title": "x", "document_short_title": None}], False, _statement_rows(2)]}))
    assert words.endswith("Tolkningsuttalelser fra Arbeids- og velferdsdirektoratet står på siden til paragrafer de nevner. Andre rundskriv og veiledere er ikke lest inn.")
