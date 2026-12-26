"""The note a reader copies: short first, with the figures, the marks and the source, and the whole page as a second choice
(issue #463). A small build is exported and the two buttons are pressed in Chrome. No network.
"""

from __future__ import annotations

import functools
import html
import json
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_portal_kommune import needs_chrome
from test_portal_layout import CHROME, Quiet
from test_publish import make_build
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
PAGES = {"care": "service-area-kommune/service_area:proving/0301", "kommune": "kommune/0301", "kommuner": "kommune/alle", "area": "service-area/service_area:proving",
         "section": "section/section:2001-01-01-1:paragraf-1", "lab": "lab/section:2001-01-01-1:paragraf-1", "type": "service-type/service_type:proving",
         "duties": "duties-doc/law:2001-01-01-1", "forms": "forms", "changes": "changes", "kinds": "duties", "decisions": "law-decisions", "form": "form/service:brreg:101", "role": "for/utreder"}


@pytest.fixture(scope="module")
def notes(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("notes")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_short_note_run.html", tmp / "dist" / "run.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}", "--virtual-time-budget=90000",
                               "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html#{quote(json.dumps(PAGES))}"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out["error"]
    return out


@needs_chrome
@pytest.mark.parametrize("page", PAGES)
def test_the_short_note_is_short_and_carries_its_heading_and_source(notes, page):
    short = notes[page]["short"]
    answer = re.split(r"\n\n(?:Tallene sier ikke hva loven krever|Les dette først:|Kilder?: )", short)[0]
    assert len(answer) <= 1500 and len(short) <= 2600 and short.startswith("# ")
    assert "Forvaltningstvilling Norge, et privat initiativ: http" in short and "ikke en juridisk vurdering" in short
    assert "Kjenner du fagfeltet" not in short and "undefined" not in short


@needs_chrome
@pytest.mark.parametrize("page", ["care", "kommune", "kommuner", "type", "duties"])
def test_a_page_marked_as_a_draft_gives_a_note_with_the_marks_once_under_the_heading(notes, page):
    lines = [line for line in notes[page]["short"].split("\n") if line]
    assert lines[1].startswith("[Første utkast]") and not lines[2].startswith("[Første utkast]")


@needs_chrome
def test_the_care_note_begins_with_the_figures_and_keeps_what_they_do_not_say(notes):
    short = notes["care"]["short"]
    first = next(line for line in short.split("\n") if line.startswith("- "))
    assert re.search(r"\d+ i 20\d\d", first) and "SSBs hovedalternativ" in first
    assert "netto" in short and "[utregning, ikke budsjettprognose]" in short
    assert "Tallene sier ikke hva loven krever." in short and "ikke en innsparing noen har funnet" in short and "2025-kroner" in short


# What a list, a table or a count needs said about it. The list may be cut; these words may not (QA on PR 480).
LIMITS = {"kommuner": ["Tallene gjelder hele tjenesteområdet, ikke en enkelt paragraf."],
          "type": ["Det er prosjektet som har vurdert hva hver paragraf handler om. Det er ikke noe loven eller en myndighet har sagt."],
          "kinds": ["«Riktig type i stikkprøve» er", "KI-lesere"], "decisions": ["Sesjonene som er lest fra Stortinget:"], "form": ["Det betyr ikke at loven eller forskriften er opphevet."]}


@needs_chrome
@pytest.mark.parametrize("page", LIMITS)
def test_a_limit_goes_with_what_it_limits(notes, page):
    for limit in LIMITS[page]:
        assert limit in notes[page]["all"] and limit in notes[page]["short"], limit


@needs_chrome
def test_a_build_basis_gives_the_short_note_its_summary_and_who_wrote_it(notes):
    short, whole = notes["type"]["short"], notes["type"]["all"]
    assert "Skrevet av KI (" in short and "Ingen fagperson eller jurist har lest det." in short
    assert "Det KI ser på tvers av kildene" in whole and "Det KI ser på tvers av kildene" not in short


@needs_chrome
def test_a_roles_note_has_one_line_of_sources_and_not_the_list_they_stand_in(notes):
    """QA on PR 651: the wrapper round the list had the class of the source line, so the whole list came along as the source."""
    lines = re.findall(r"^Kilder?: .+$", notes["role"]["short"], re.M)
    assert len(lines) == 1 and len(lines[0].split(". Hentet via ")[0]) < 80 and "Lovdata" in lines[0]
    assert "Se alle endrede paragrafer" not in lines[0] and "Klart til å arbeide med" not in lines[0]


@needs_chrome
def test_the_line_of_sources_ends_with_one_full_stop(notes):
    """QA on PR 724: SSB's line ends with a full stop of its own, and the note put a second one after it."""
    assert not [name for name, note in notes.items() if isinstance(note, dict) and ".. Hentet via" in note.get("short", "")]
    assert re.search(r'oneLine\(from\)\.replace\(/\\\.\$/, ""\)', (ROOT / "site/portal/src/note.js").read_text("utf-8"))


@needs_chrome
def test_a_nought_keeps_the_sentence_that_says_what_it_means(notes):
    noughts = [line for line in notes["lab"]["short"].split("\n") if line.startswith("- 0 ")]
    assert noughts and all(line.replace(" [Ikke validert]", "").count(".") >= 2 for line in noughts)


@needs_chrome
@pytest.mark.parametrize("page", PAGES)
def test_the_box_with_the_caveats_gives_its_line_when_the_page_has_one(notes, page):
    assert ("\nLes dette først\n" in notes[page]["all"]) <= ("Les dette først: " in notes[page]["short"] or "forbehold" in notes[page]["short"])


@needs_chrome
def test_a_chart_goes_into_the_whole_note_with_its_values(notes):
    whole = notes["care"]["all"]
    charts = [line for line in whole.split("\n") if line.endswith("nasjonal vekst i parentes.")]
    assert charts and all(re.search(r"20\d\d: \d", line) for line in charts)
    assert "Linjen er SSBs hovedalternativ" not in whole and charts[0] in notes["care"]["allHtml"].replace("\xa0", " ").replace("&nbsp;", " ")


@needs_chrome
def test_a_table_keeps_its_column_names_and_a_cut_is_told(notes):
    assert "Tjenesteområde | Netto | Brukere" in notes["kommuner"]["short"]
    assert "<th>Netto</th>" in notes["kommuner"]["shortHtml"].replace(' xmlns="http://www.w3.org/1999/xhtml"', "")
    assert not any("Følg |" in notes[page]["short"] for page in PAGES)
    assert "Skjema | Etat" in notes["forms"]["all"]   # the heads that sort are buttons, and still names
    for page in PAGES:
        if "\nOg " in notes[page]["short"]:
            assert re.search(r"\nOg (?:\d+ til|flere)\.\n", notes[page]["short"]) and "Resten står på siden." in notes[page]["short"]


@needs_chrome
def test_the_whole_page_is_still_there_as_the_second_choice(notes):
    assert all(len(notes[page]["all"]) > len(notes[page]["short"]) for page in PAGES)
    assert "Om dataene:" in notes["care"]["all"] and "data-short" not in notes["care"]["allHtml"]


@needs_chrome
@pytest.mark.parametrize("page, plain", [("care", "kommune/0301"), ("kommune", "kommune/0301"), ("area", "tjenesteomrade/proving"), ("type", "tjeneste/proving"),
                                         ("section", "dokument/law-2001-01-01-1"), ("lab", "dokument/law-2001-01-01-1"), ("forms", "skjemaer"), ("form", "skjemaer"),
                                         ("decisions", "stortinget"), ("changes", "endringer"), ("kinds", "plikter")])
def test_a_note_names_an_ordinary_page_an_assistant_can_open(notes, page, plain):
    """The portal's own address has its content after #, which never reaches a server; test_plain_pages.py holds that these pages are written."""
    assert re.search(rf"For en KI-assistent: http://127\.0\.0\.1:\d+/les/{re.escape(plain)}\.html ", notes[page]["short"])


@needs_node
def test_what_is_cut_is_counted_table_by_table_and_from_the_whole_table():
    note = (ROOT / "site" / "portal" / "src" / "note.js").read_text("utf-8")
    script = """
const row = (of, i) => ({ kind: "row", item: true, of, head: false, cells: [], text: of.name + " " + i + " " + "x".repeat(80) });
const slag = { name: "Slag", rows: 900 }, nivaa = { name: "Nivå", rows: 0 };
shortGroups = () => ({ always: [], groups: [{ lines: [...Array(50).keys()].map(i => row(slag, i)).concat([0, 1, 2].map(i => row(nivaa, i)), [{ kind: "p", text: "Grensen." }]) }] });
shortSource = () => "Kilde."; headingText = () => "Tittel"; headOf = () => h1;
const lines = shortLines().map(l => l.text), kept = lines.filter(t => t.startsWith("Slag ")).length;
console.log(JSON.stringify([kept, lines.slice(-5)]));"""
    stand_ins = """let BLOCK = "p", HOLDS_BLOCKS = "p", LEFT_OUT = "x", hereIs, plain, headingText, headOf; const number = n => String(n), h1 = { contains: () => false, compareDocumentPosition: () => 0 };
const view = { querySelector: s => s === "h1" ? h1 : null, querySelectorAll: () => [] };\n"""
    done = subprocess.run(["node", "-e", stand_ins + note.replace("const headOf", "headOf") + script], capture_output=True, text=True, check=True)
    kept, last = json.loads(done.stdout)
    # A table alone with two lines after it is counted once.
    once = script.replace(".concat([0, 1, 2].map(i => row(nivaa, i)), [", ".concat([{ kind: \"p\", text: \"En.\" }, ").replace("lines.slice(-5)", "lines.filter(t => t.startsWith(\"Og \"))")
    done = subprocess.run(["node", "-e", stand_ins + note.replace("const headOf", "headOf") + once], capture_output=True, text=True, check=True)
    assert len(json.loads(done.stdout)[1]) == 1
    assert last == [f"Og {900 - kept} til.", "Tabellen «Nivå» (3 rader) står på siden.", "Grensen.", "Resten står på siden.", "Kilde."]
