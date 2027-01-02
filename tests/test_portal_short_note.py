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

from node_script import run_node
from test_portal_kommune import needs_chrome
from test_portal_layout import CHROME, Quiet
from test_publish import make_build
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
PAGES = {"care": "service-area-kommune/service_area:proving/0301", "kommune": "kommune/0301", "kommuner": "kommune/alle", "area": "service-area/service_area:proving",
         "section": "section/section:2001-01-01-1:paragraf-1", "lab": "lab/section:2001-01-01-1:paragraf-1", "type": "service-type/service_type:proving",
         "duties": "duties-doc/law:2001-01-01-1", "forms": "forms", "departments": "departementer", "changes": "changes", "kinds": "duties", "decisions": "law-decisions", "form": "form/service:brreg:101", "role": "for/utreder"}


def run_in_chrome(tmp: Path, script: str, address: str = "", build=None) -> dict:
    """Export the build given, or the small one, open one of the run pages over it in Chrome and give back what it wrote."""
    export(load((build or make_build(tmp)).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / script, tmp / "dist" / "run.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}", "--virtual-time-budget=90000",
                               "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html{address}"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out["error"]
    return out


def copies(build, tmp: Path, pages: dict[str, str]) -> dict:
    """What the two buttons copy on each page of the build, by the page's name."""
    found = run_in_chrome(tmp, "portal_short_note_run.html", "#" + quote(json.dumps(pages)), build)
    return {name: found[name] for name in pages}   # and not the parts that the run page puts together itself


@pytest.fixture(scope="module")
def notes(tmp_path_factory) -> dict:
    return run_in_chrome(tmp_path_factory.mktemp("notes"), "portal_short_note_run.html", "#" + quote(json.dumps(PAGES)))


@pytest.fixture(scope="module")
def early(tmp_path_factory) -> dict:
    return run_in_chrome(tmp_path_factory.mktemp("early"), "portal_copy_early_run.html")


@needs_chrome
@pytest.mark.parametrize("held", ["/consequences", "/kommune-spending"])
@pytest.mark.parametrize("page", ["lab", "section"])
def test_a_copy_made_before_the_answer_has_come_says_so(early, page, held):
    """Issue #921: the note held «Henter hvem og hva …», or nothing at all while the figures were on their way."""
    before, after = early[f"{page} {held}"]["early"], early[f"{page} {held}"]["late"]
    missing = re.compile(r"Svaret på hvem og hva som bygger på § \S+, var ikke hentet da teksten ble kopiert\.")
    for way in ("short", "all", "brief"):
        note = before[way]
        assert len(missing.findall(note["text"])) == 1 and "Henter hvem" not in note["text"], way
        assert "var ikke hentet ennå og er ikke med. Vent litt og kopier på nytt" in note["said"], way
        assert not missing.search(after[way]["text"]) and "var ikke hentet ennå" not in after[way]["said"], way
        assert "Hvilke kommuner kan bli påvirket?" in after[way]["text"] and "Hvilke kommuner kan bli påvirket?" not in note["text"], way
    for way in ("short", "all"):
        assert missing.search(before[way]["html"]) and "Henter hvem" not in before[way]["html"], way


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
          "type": ["Det er KI som har valgt paragrafene og vurdert hva de handler om. Det er ikke noe loven eller en myndighet har sagt."],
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
    # The layers stand below what the short note has room for: it is filled by who and what rests on the section.
    assert "Hvilke kommuner kan bli påvirket?" in notes["lab"]["short"]
    noughts = [line for line in notes["lab"]["all"].split("\n") if line.startswith("- 0 ")]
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
@pytest.mark.parametrize("copy", ["short", "all"])
def test_a_list_of_facts_gives_one_line_for_each_with_its_name_apart(notes, copy):
    """Issue #1026: the kommune's status was drawn as «ØkonomienOverskudd på driften»."""
    facts = [line for line in notes["parts"]["fits"][copy].split("\n") if line.startswith("- ")]
    assert [re.split(r"[.;]", line)[0] for line in facts] == ["- Økonomien: Overskudd på driften", "- Innbyggerne: 100 innbyggere"]
    assert "Året før var det mindre." in facts[0]


@needs_chrome
def test_the_mark_of_an_ai_block_is_kept_or_cut_together_with_its_text(notes):
    """Issue #1026: the mark stands before the block's heading, so it stayed under SSB's figures when the block was cut."""
    mark = "Forslag fra KI Modell 1, 26.12.2026 [Ikke validert]"
    fits, cut = notes["parts"]["fits"]["short"], notes["parts"]["cut"]["short"]
    lines = [line for line in fits.split("\n") if line]
    at = lines.index("## Muligheter")
    assert lines[at + 1:at + 3] == [mark, "## Omsorg"] and lines[at + 3].startswith("En vei å gå.") and "Resten står på siden." not in fits
    assert "Tall fra SSB." in cut and "Resten står på siden." in cut
    assert "Forslag fra KI" not in cut and "Muligheter" not in cut and "Etter blokken." not in cut


@needs_chrome
def test_a_caveat_first_in_an_ai_block_is_kept_or_cut_with_the_first_proposal(notes):
    """Issue #1107: the caveat counted as the block's text, so the note kept the mark and the caveat and cut every proposal."""
    mark, caveat = "Forslag fra KI Modell 1, 26.12.2026 [Ikke validert]", "Rekkefølgen er ikke en rangering."
    lines = [line for line in notes["parts"]["caveat"]["short"].split("\n") if line]
    at = lines.index("## Veier videre")
    assert lines[at + 1:at + 4] == [mark, caveat, "## Omsorg"] and lines[at + 4].startswith("En vei å gå.")
    cut = notes["parts"]["caveatCut"]["short"]
    assert "Tall fra SSB." in cut and "Resten står på siden." in cut
    assert not any(words in cut for words in ("Forslag fra KI", "Veier videre", caveat, "En vei å gå.", "Etter blokken."))


@needs_chrome
def test_an_ai_block_with_all_its_text_closed_leaves_no_mark_in_the_note(notes):
    """Issue #1107: the closing line of the block is small print, and no text from AI."""
    closed = notes["parts"]["closed"]
    assert not any(words in closed["short"] for words in ("Forslag fra KI", "Veier videre", "rangering", "Ikke validert."))
    assert "Tall fra SSB." in closed["short"] and "Etter blokken." in closed["short"] and "En vei å gå." in closed["all"]


@needs_chrome
def test_a_heading_of_an_ai_block_without_text_in_the_note_gives_way_to_the_next(notes):
    """QA on PR 1077: a heading whose text is in a closed box stood empty in the note, before the next heading."""
    lines = [line for line in notes["parts"]["emptied"]["short"].split("\n") if line]
    at = lines.index("## Muligheter")
    assert lines[at + 1:at + 4] == ["Forslag fra KI Modell 1, 26.12.2026 [Ikke validert]", "## Sammenheng", "- En sak til: se paragrafen"]
    assert "## Valgene" not in lines and "Et valg." in notes["parts"]["emptied"]["all"]


@needs_chrome
def test_a_heading_in_a_part_of_its_own_does_not_take_the_page_out_of_the_note(notes):
    """Issue #1098: the whole part round the heading was left out, and the note held only the heading and the sources."""
    lines = [line for line in notes["parts"]["wrapped"]["short"].split("\n") if line]
    assert lines[:4] == ["# Tittel", "Ingressen.", "Under delen.", "Les dette først: Forbeholdet."] and "Over tittelen." not in lines


@needs_chrome
def test_a_note_with_nothing_from_the_page_does_not_say_it_holds_the_most_important(notes):
    bare = notes["parts"]["bare"]
    assert bare["short"].startswith("# Bare tittel\n\nKilde: SSB.")
    assert "det viktigste først" not in bare["said"] and "bare overskriften og kilden" in bare["said"]


def read_as(copy: str, said: str) -> list[str]:
    """The lines of a copy; of the formatted one, the text that is left when the tags are taken away."""
    return (html.unescape(re.sub(r"<[^>]+>", "", said.replace("</li>", "\n"))) if copy == "allHtml" else said).split("\n")


@needs_chrome
@pytest.mark.parametrize("copy", ["short", "all", "allHtml"])
def test_a_section_with_links_gives_each_number_its_words(notes, copy):
    """Issue #981: «Hva henger sammen» was copied as bare numbers, since the words of each stand in a button that leads down the page."""
    rows = notes["links"]["rows"]
    assert len(rows) > 2
    lines = read_as(copy, notes["links"]["short"] if copy == "short" else notes["section"][copy])
    for figure, words, *_ in rows:
        start = f"{figure} {words}" if copy == "allHtml" else f"- {figure} {words}"
        assert any(start in line for line in lines), (figure, words)


@needs_chrome
@pytest.mark.parametrize("copy", ["short", "all", "allHtml"])
def test_no_other_buttons_words_come_into_a_note(notes, copy):
    said = "\n".join(read_as(copy, notes["parts"]["jumps"][copy]))
    assert "7 skjemaer oppgir paragrafen" in said and "Vis mer" not in said and "Skjult" not in said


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
    stand_ins = """let BLOCK = "p", HOLDS_BLOCKS = "p", LEFT_OUT = "x", hereIs, plain, headingText, headOf; const notCome = () => [], number = n => String(n), h1 = { contains: () => false, compareDocumentPosition: () => 0 };
const view = { querySelector: s => s === "h1" ? h1 : null, querySelectorAll: () => [] };\n"""
    done = run_node(stand_ins + note.replace("const headOf", "headOf") + script, check=True)
    kept, last = json.loads(done.stdout)
    # A table alone with two lines after it is counted once.
    once = script.replace(".concat([0, 1, 2].map(i => row(nivaa, i)), [", ".concat([{ kind: \"p\", text: \"En.\" }, ").replace("lines.slice(-5)", "lines.filter(t => t.startsWith(\"Og \"))")
    done = run_node(stand_ins + note.replace("const headOf", "headOf") + once, check=True)
    assert len(json.loads(done.stdout)[1]) == 1
    assert last == [f"Og {900 - kept} til.", "Tabellen «Nivå» (3 rader) står på siden.", "Grensen.", "Resten står på siden.", "Kilde."]


@needs_chrome
def test_a_section_with_no_eu_act_leads_to_the_list_of_those_its_law_carries_out(tmp_path):
    """Issue #1029: on the section's page, in the workbench and in the lab; the link opens the law's page at the list."""
    found = run_in_chrome(tmp_path, "portal_whole_eu_run.html")
    says = "Loven sier selv at den gjennomfører 1 EU-rettsakt. Vi vet ikke om den har noe med paragrafen å gjøre."
    assert all(says in found["without"][page] for page in ("section", "arbeidsbenk/paragraf", "lab")), found["without"]
    assert not any("sier selv at den gjennomfører 1 EU-rettsakt. Vi vet ikke" in words for words in found["with"].values())
    assert found["links"] == {"section": "#document/law%3A2001-01-01-1/eu", "arbeidsbenk/paragraf": "#document/law%3A2001-01-01-1/eu"}
    assert found["focus"] == "liste-eu" and found["top"] < 200


@needs_chrome
def test_the_regulation_workbench_never_says_no_service_where_its_top_names_one(tmp_path):
    """Issue #1028: in the small build the service is tied to the regulation as a whole, not to its section."""
    section = "section:2002-02-02-2:paragraf-1"
    found = run_in_chrome(tmp_path, "portal_section_bench_run.html", "#" + quote(json.dumps([section])))[section]
    assert "1 tjeneste må sjekkes" in found["top"][3] and "ikke koblet noen tjeneste" not in found["all"]
    (layer,) = [words for words in found["layers"] if words.startswith("1 tjeneste KI har koblet til kapitlet eller forskriften")]
    assert "KI har koblet 1 tjeneste til hele forskriften, ikke til paragrafen selv: Prøving for barn." in layer
