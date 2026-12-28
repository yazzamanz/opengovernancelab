"""The portal names things as a reader names them, never by an internal id or a source's code (issue #224).

Three cases from a persona test of the live site: a regulation's chapters and appendices shown as "§ kapII" and
"§ vedlegg3", Stortinget's procedure name "KLovforslag fra Regjeringen" set in the text of a case, and Stortinget's
codes for the events of a case (REFS, BEH1LOV, …) shown as words. The label rule exists twice, in the API
(``ogl_publish.api.section_label``, for the Explore view and the feed) and in the page (``core.js``); both are run here
on the same cases, so the two cannot drift apart.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.api import section_head, section_label, section_own_title

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
CORE = (SRC / "core.js").read_text("utf-8")
STORTING = (SRC / "storting.js").read_text("utf-8")

# (number, title, what the reader sees). The first rows are the shapes the persona test found in the build.
CASES = [
    ("kapII", "II", "Kapittel II"),
    ("kapIII", "III", "Kapittel III"),
    ("kapIV", None, "Kapittel IV"),
    # issue #1076: one roman letter, and the title is that letter (forskrift 1964-07-16-3905 and lov 2013-12-13-110, chapter I)
    ("kapI", "I", "Kapittel I"), ("kapV", "V", "Kapittel V"), ("kapI", "I.", "Kapittel I."), ("kapI", None, "Kapittel"), ("kapR", "Råd", "Råd"),
    ("kap3", "3. Delegering av myndighet", "Kapittel 3. Delegering av myndighet"),
    ("vedlegg3", "Vedlegg 3 Skjema for melding", "Vedlegg 3 Skjema for melding"),
    ("vedlegg3", None, "Vedlegg 3"),
    # a title that does not carry the part's number is shown alone: the name may be made from the title, and a chapter
    # that does not exist is never made up (QA on PR 237: "Kapittel R Råd og utvalg")
    ("kapR", "Råd og utvalg", "Råd og utvalg"),
    ("kapI", "Rule I Jettison of Cargo", "Rule I Jettison of Cargo"),
    ("kapB", "Kapitel B.", "Kapitel B."),
    ("kapI", "a. I alminnelighet.", "a. I alminnelighet."),
    ("kap2", "Saksbehandling", "Saksbehandling"),
    ("kapII", "IIa", "IIa"),
    ("Delegering", "Delegering", "Delegering"),
    ("Vedlegg-til-punkt-11.-Instruks-f", "Vedlegg til punkt 11. Instruks for", "Vedlegg til punkt 11. Instruks for"),
    # issue #1114: instruks 2013-08-23-1023, three sub-chapters under "4.": the "I" is the preposition, not a chapter I
    ("kapI", "I akuttfasen av en hendelse", "I akuttfasen av en hendelse"), ("kapI", "I senfasen av en hendelse", "I senfasen av en hendelse"),
    ("kapI", "I det løpende beredskapsarbeidet", "I det løpende beredskapsarbeidet"),
    # a numeral I before a capital or a dash is still a numeral (forskrift 1974-03-15-4092 and 1975-03-04-1)
    ("kapI", "I Tjenestepensjonene er ikke opptjent til samme tid", "Kapittel I Tjenestepensjonene er ikke opptjent til samme tid"),
    ("kapI", "I – Innleiing.", "Kapittel I – Innleiing."), ("kapI", "I. Innledning", "Kapittel I. Innledning"),
    # issue #1116: the numeral glued to the first word, as in Lovdata's packs of 28 December 2026
    ("kap3", "3Delegering til Arbeids- og velferdsdirektoratet", "Kapittel 3 Delegering til Arbeids- og velferdsdirektoratet"),
    ("kapII", "IIIkraftsettelse", "Kapittel II Ikraftsettelse"), ("kapXI", "XIInkurieopprettinger", "Kapittel XI Inkurieopprettinger"),
    ("kapII", "IIDelegering til Integrerings- og mangfoldsdirektoratet", "Kapittel II Delegering til Integrerings- og mangfoldsdirektoratet"),
    ("kapI", "IDelegering til statsforvalteren", "Kapittel I Delegering til statsforvalteren"),
    ("kapV", "VIkrafttredelse. Overgangsregler.", "Kapittel V Ikrafttredelse. Overgangsregler."),
    # a word in capitals after the numeral is not a glued word: one capital and one more is not enough (QA on PR 1126)
    ("kapI", "IKT-sikkerhet", "IKT-sikkerhet"),
    # a part whose number is a bare figure, titled as a chapter: the title says what it is, with no "§" before it
    ("3", "Kapittel 3. Tilsyn", "Kapittel 3. Tilsyn"),
    # sections and articles are as before
    ("7", "Krav til næringsmidler", "§ 7 Krav til næringsmidler"),
    ("3-2", "§ 3-2. Vilkår", "§ 3-2"),
    ("14–91", None, "§ 14–91"),
    ("art-5", "Formål", "Art. 5 Formål"),
    ("7", "Kapitteloverskrift", "§ 7 Kapitteloverskrift"),
    ("4", "Kapittel 3. Feil kapittel", "§ 4 Kapittel 3. Feil kapittel"),
    # issue #241: one row of each shape of name in the build of 21 Dec 2026 that is not a section number, with its own title.
    # "§" stands only before a section number. An article in a named part ends in "-a" and its number; a rule of a
    # convention is "regel"; any other name is made from the title, and the title alone is shown.
    ("8A-1", "Verkeområdet", "§ 8A-1 Verkeområdet"), ("13a-1", "Opplysningsplikt", "§ 13a-1 Opplysningsplikt"),
    ("2-1-1", "Lønnsinntekt", "§ 2-1-1 Lønnsinntekt"), ("7-30b-1", "Definisjon av nærstående parter", "§ 7-30b-1 Definisjon av nærstående parter"),
    ("11A-1a", None, "§ 11A-1a"), ("21A", "§ 21A", "§ 21A"), ("25-11A", None, "§ 25-11A"),
    ("oas-a1", "§ oas-a1", "Art. 1"), ("pl1-a1", "Definisjoner", "Art. 1 Definisjoner"),
    ("oad-p1-a1", "Alminnelige bestemmelser", "Art. 1 Alminnelige bestemmelser"), ("v22b-a1", "Mål", "Art. 1 Mål"),
    ("ctt-aI", "Defined terms", "Art. I Defined terms"), ("ctt-a45bis", None, "Art. 45bis"), ("lk-p1-aIII", "§ lk-p1-aIII", "Art. III"),
    ("b1-k21-a15", "§ b1-k21-a15", "Art. 15"), ("oda-a25a", "§ oda-a25a", "Art. 25a"), ("sjøl1-a4a", "Lovpliktig forsikring", "Art. 4a Lovpliktig forsikring"),
    ("regel1", "Regel 1. Anvendelse", "Regel 1. Anvendelse"), ("regel53a", "Regel 53a.", "Regel 53a."), ("regelA", "Regel A", "Regel A"),
    ("Lover", "Lover", "Lover"), ("Fond", "Fond", "Fond"), ("Kjøleutstyr", "Kjøleutstyr", "Kjøleutstyr"), ("Beholderen.", "Beholderen.", "Beholderen."),
    ("Barn-og-barndom", "Barn og barndom", "Barn og barndom"), ("A1-lytte", "A1 lytte", "A1 lytte"), ("Rule-A", "Rule A", "Rule A"),
    ("Helse--og-omsorgsdepartementet", "Helse- og omsorgsdepartementet", "Helse- og omsorgsdepartementet"),
    ("Innsigelser,-klager-og-dispensas", "Innsigelser, klager og dispensasjon.", "Innsigelser, klager og dispensasjon."),
    ("Annex-1.-Definisjoner-og-standar", "Annex 1. Definisjoner og standardkrav", "Annex 1. Definisjoner og standardkrav"),
    ("Punkt-5-a.", "Punkt 5 a.", "Punkt 5 a."), ("(b)-Tanker-for-flytende-næringsm", "(b) Tanker for flytende næringsmiddel.", "(b) Tanker for flytende næringsmiddel."),
    ("Kategori-1:-Kommuner-i-regioner-", "Kategori 1: Kommuner i regioner med større byer", "Kategori 1: Kommuner i regioner med større byer"),
    # issue #248: a chapter named by dotted or hyphenated figures (490 sections in the build of 21 Dec 2026)
    ("kap5.1", None, "Kapittel 5.1"), ("kap3.4.3.3", None, "Kapittel 3.4.3.3"), ("kap2-1", None, "Kapittel 2-1"),
    ("kap5.1", "5.1 Tilskudd", "Kapittel 5.1 Tilskudd"), ("kap2.1", "Saksbehandling", "Saksbehandling"),
    # Lovdata's own text calls this "Art 1a. Vedlegg": an article titled "Vedlegg", not an annex, so it stays an article
    ("sjøl1-a1a", "Vedlegg", "Art. 1a Vedlegg"),
    ("Nivåbeskrivelse-A1", None, "Del av dokumentet"), ("Fond", "§ Fond", "Del av dokumentet"),
    # issue #262: a title that is only the section's own head is shown once. Grunnloven's real shape is number "100",
    # title "§ 100"; the law graph titles an untitled article "Art 5".
    ("100", "§ 100", "§ 100"), ("100", "100", "§ 100"), ("100", "§100", "§ 100"), ("100", "100.", "§ 100"), ("121", " § 121 ", "§ 121"),
    ("art-5", "Art 5", "Art. 5"), ("art-5", "art. 5", "Art. 5"), ("art-5", "ARTIKKEL 5", "Art. 5"), ("oas-a1", "Art 1", "Art. 1"),
    ("art-5", "Art 6", "Art. 5 Art 6"), ("100", "100 år", "§ 100 100 år"), ("100", "Artig", "§ 100 Artig"),
]


@pytest.mark.parametrize("number, title, expected", CASES)
def test_the_api_names_a_chapter_or_appendix_by_its_own_label(number, title, expected):
    assert section_label(number, title) == expected
    assert not re.search(r"§\s*(kap|vedlegg|del)", section_label(number, title), re.I)


# (number, the head without a title). The head names a chapter's number only when the name holds a figure or a roman
# numeral of two letters or more; a letter gets the word alone, and a slug made from a title names no part (QA on PR 237).
HEADS = [
    ("kapII", "Kapittel II"), ("kapIV", "Kapittel IV"), ("kap3", "Kapittel 3"), ("kap12a", "Kapittel 12a"), ("vedlegg3", "Vedlegg 3"),
    ("delIII", "Del III"),
    ("kap5.1", "Kapittel 5.1"), ("kap3.4.3.3", "Kapittel 3.4.3.3"), ("kap2-1", "Kapittel 2-1"), ("kap5.", "Del av dokumentet"), ("kap5.1.", "Del av dokumentet"),
    ("sjøl1-a1a", "Art. 1a"), ("kapR", "Kapittel"), ("kapN", "Kapittel"), ("kapB", "Kapittel"), ("kapI", "Kapittel"), ("vedlegg", "Vedlegg"),
    ("Delegering-til-Longyearbyen-loka", "Del av dokumentet"), ("Delegering", "Del av dokumentet"),
    ("Vedlegg-til-punkt-11.-Instruks-f", "Del av dokumentet"),
    ("7", "§ 7"), ("14–91", "§ 14–91"), ("art-5", "Art. 5"),
    # issue #241
    ("8A-1", "§ 8A-1"), ("2-1-1", "§ 2-1-1"), ("120a", "§ 120a"), ("oas-a1", "Art. 1"), ("lk-p1-aIII", "Art. III"), ("ctt-a45bis", "Art. 45bis"),
    ("regel1", "Regel 1"), ("regel53a", "Regel 53a"), ("regelA", "Regel"), ("Lover", "Del av dokumentet"), ("Rule-A", "Del av dokumentet"),
    ("A1-lytte", "Del av dokumentet"), ("Beholderen.", "Del av dokumentet"), ("", "Del av dokumentet"),
]


@pytest.mark.parametrize("number, expected", HEADS)
def test_the_head_alone_names_no_chapter_the_name_does_not_hold(number, expected):
    assert section_head(number) == expected


def _rule_from_core_js() -> str:
    start = CORE.index("const PART_WORDS")
    end = CORE.index("\n}\n", CORE.index("function sectionLabel")) + 3
    return CORE[start:end]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_page_uses_the_same_rule_as_the_api(tmp_path):
    script = tmp_path / "labels.js"
    script.write_text(_rule_from_core_js() + "\nconst cases = " + json.dumps(CASES, ensure_ascii=False) + ";\n"
                      "const heads = " + json.dumps(HEADS, ensure_ascii=False) + ";\n"
                      "process.stdout.write(JSON.stringify([cases.map(([n, t]) => sectionLabel(n, t)), heads.map(([n]) => sectionHead(n))]));\n", "utf-8")
    got = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout)
    labels, heads = got
    assert labels == [expected for _, _, expected in CASES]
    # the head alone, as the explorer's boxes and the links of a reference show it
    assert heads == [expected for _, expected in HEADS]


# (number, title, the title shown after the head): issue #262
OWN_TITLES = [
    ("100", "§ 100", ""), ("100", "100", ""), ("100", "§ 100.", ""), ("100", None, ""), ("art-5", "Art 5", ""), ("art-5", "Artikkel 5.", ""),
    ("3-2", "§ 3-2. Vilkår", ""), ("7", "Krav til næringsmidler", "Krav til næringsmidler"), ("100", "100 år", "100 år"), ("Fond", "Fond", "Fond"),
]


@pytest.mark.parametrize("number, title, expected", OWN_TITLES)
def test_a_title_that_is_only_the_head_is_not_shown_again(number, title, expected):
    assert section_own_title(number, title) == expected


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_page_drops_a_title_that_is_only_the_head_as_the_api_does(tmp_path):
    script = tmp_path / "own.js"
    script.write_text(_rule_from_core_js() + "\nconst cases = " + json.dumps(OWN_TITLES, ensure_ascii=False) + ";\n"
                      "process.stdout.write(JSON.stringify(cases.map(([n, t]) => sectionOwnTitle(n, t))));\n", "utf-8")
    got = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout)
    assert got == [expected for _, _, expected in OWN_TITLES]


def test_no_part_of_the_page_sets_a_sections_title_after_its_head_by_itself():
    # the citation hits ("Gå til Grunnloven § 100" and then "§ 100"), the services and the comment lists put a head and a
    # title side by side; the title goes through sectionOwnTitle, which drops a title that is only the head (issue #262)
    front = (SRC / "front.js").read_text("utf-8")
    assert 's.title ? el("span", { class: "soft" }, " " + s.title)' not in front
    assert "sectionOwnTitle(s.number, s.title)" in front
    for part in SRC.glob("*.js"):
        assert not re.search(r'title\.startsWith\("§"\)', part.read_text("utf-8")), part.name


def test_a_sections_own_page_names_a_part_by_its_title():
    # the trail and "Hva henger sammen med …" on the section's page and in the lab have the title, and use it
    explorer = (SRC / "explorer.js").read_text("utf-8")
    lab = (SRC / "lab.js").read_text("utf-8")
    assert "const sectionNameWithTitle = (number, title) => sectionPart(number) || sectionHead(number) === NO_PART_NAMED ? short(sectionLabel(number, title), 40) : sectionName(number);" in explorer
    assert "const name = sectionNameWithTitle(s.number, s.title)" in explorer and "name = sectionNameWithTitle(s.number, s.title)" in lab
    assert "name = sectionName(s.number)" not in explorer + lab


SECTION_NUMBER = re.compile(r"\d+[A-Za-z]*(?:[-–]\d+[A-Za-z]*)*")


def test_the_paragraph_sign_stands_only_before_a_section_number():
    for number, title, _ in CASES:
        for shown in (section_label(number, title), section_head(number)):
            assert not shown.startswith("§ ") or SECTION_NUMBER.fullmatch(number), (number, shown)


def _pack(name: str, default: str) -> Path:
    return Path(os.environ.get(name) or default)


def test_no_section_in_lovdatas_two_packs_has_the_paragraph_sign_before_a_name_that_is_not_a_section_number(tmp_path):
    """Issue #241: over every section the law graph makes of the two packs, in the API's rule and in the page's."""
    laws = _pack("NLOD_PACK", "/tmp/nlod/gjeldende-lover.tar.bz2")
    regulations = _pack("NLOD_FORSKRIFT_PACK", "/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")
    if not (laws.is_file() and regulations.is_file()):
        pytest.skip("NLOD packs not available")
    spec = importlib.util.spec_from_file_location("build_corpus_graph", ROOT / "core" / "agents" / "law_graph_agent" / "benchmarks" / "build_corpus_graph.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    graph = build.build_corpus_graph(laws, regulations, workers=os.cpu_count() or 1)
    sections = [(str(n.get("number") or ""), n.get("title") or "") for n in graph["nodes"] if n["type"] == "section"]
    assert len(sections) > 50_000
    shown = [(section_label(n, t), section_head(n)) for n, t in sections]
    wrong = [(n, label, head) for (n, _), (label, head) in zip(sections, shown)
             if (label.startswith("§ ") or head.startswith("§ ")) and not SECTION_NUMBER.fullmatch(n)]
    assert wrong == [], wrong[:20]
    if shutil.which("node"):
        (tmp_path / "sections.json").write_text(json.dumps(sections, ensure_ascii=False), "utf-8")
        script = tmp_path / "all.js"
        script.write_text(_rule_from_core_js() + "\nconst s = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));\n"
                          "process.stdout.write(JSON.stringify(s.map(([n, t]) => [sectionLabel(n, t), sectionHead(n)])));\n", "utf-8")
        page = json.loads(subprocess.run(["node", str(script), str(tmp_path / "sections.json")], capture_output=True, text=True, check=True).stdout)
        differ = [(sections[i], shown[i], tuple(page[i])) for i in range(len(sections)) if tuple(page[i]) != shown[i]]
        assert differ == [], differ[:20]


def test_no_part_of_the_page_puts_a_paragraph_sign_before_a_number_by_itself():
    # every "§ " + number goes through sectionHead or sectionLabel in core.js, which know a part from a section
    for part in SRC.glob("*.js"):
        text = part.read_text("utf-8")
        found = re.findall(r'"§ " \+ \w', text)
        assert found == ([] if part.name != "core.js" else ['"§ " + n']), (part.name, found)


def test_a_case_shows_no_procedure_name_and_no_event_code_as_text():
    # Stortinget's codes for the events stay in the data and in the tooltip of the line; they are not set as text
    assert 'el("code", {}, e.code)' not in STORTING
    assert 'title: e.code ? "Stortingets kode for hendelsen: " + e.code : null' in STORTING
    assert "Koden etter trinnet" not in STORTING
    # the procedure is kept as Stortinget names it, unchanged, in the tooltip of the case type; never in the line itself
    assert STORTING.count("c.procedure") == 2
    assert 'title: c.procedure ? "Saksgangen slik Stortinget navngir den: " + c.procedure : null' in STORTING
    assert "[c.case_type, c.procedure" not in STORTING


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_role_lists_name_a_chapter_by_its_title_and_its_numeral_once(tmp_path):
    """Issue #1076: with number and title at hand, a chapter is "Kapittel I", and never "Kapittel II II". An article stays "Art. 3"."""
    from test_role_briefs import STAND_IN
    api = "const api = async () => { throw"
    assert api in STAND_IN
    row = {"document_id": "forskrift:1964-07-16-3905", "kind": "forskrift", "title": "Forskrift om avkjørsler", "short_title": "Avkjørselsforskriften", "applies_from": "2020-01-01", "day_from": "note", "other_days": [], "forms": 1}
    rows = [{**row, "section_id": f"section:x:{n}", "number": number, "section_title": title} for n, (number, title) in enumerate((("kapI", "I"), ("kapII", "II"), ("art-3", "Formål")))]
    parts = "\n;\n".join((SRC / name).read_text("utf-8") for name in ("core.js", "ki.js", "lists.js", "decision.js", "brief.js", "explorer.js", "roles.js", "front.js", "history.js", "storting.js", "hearings.js"))
    run = STAND_IN.replace(api, "const api = async path => { if (path === '/changed-sections') return { data: ROWS, page: { next_after: null }, provenance: [] }; throw new Error('404'); throw").replace("ROWS", json.dumps(rows, ensure_ascii=False)) + parts + """
;(async () => {
  const out = {};
  for (const role of ["utreder", "jurist"]) { const p = rolePage.parts(role); await p.done; out[role] = text(p.nodes[p.nodes.length - 1]); }
  process.stdout.write(JSON.stringify(out));
})();"""
    (tmp_path / "run.js").write_text(run, "utf-8")
    done = subprocess.run(["node", str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-3000:]
    for role, said in json.loads(done.stdout).items():
        # "Kapittel I" must not be found inside "Kapittel II": without it the utreder's list passed with a bare "Kapittel"
        assert re.search(r"Avkjørselsforskriften Kapittel I(?!I)", said) and "Avkjørselsforskriften Kapittel II" in said, role
        assert "Kapittel II II" not in said and "Avkjørselsforskriften Art. 3" in said, role


def test_the_pages_that_have_a_sections_title_name_a_chapter_with_it():
    """QA on PR 1113: "Hvis Kapittel endres" stood right under the heading "Kapittel I"."""
    explorer, lab, consequence = ((SRC / name).read_text("utf-8") for name in ("explorer.js", "lab.js", "consequence.js"))
    assert "const sectionHeadWithTitle = (number, title) => sectionPart(number) ? short(sectionLabel(number, title), 40) : sectionHead(number);" in explorer
    assert "name: sectionHeadWithTitle(s.number, s.title)" in explorer and "name: sectionHeadWithTitle(s.number, s.title)" in lab
    assert consequence.count("sectionHeadWithTitle(body.data.number, body.data.title)") == 2 and "sectionHead(body.data.number)" not in consequence
    assert 'docName(r.title, r.short_title) + " " + sectionNameWithTitle(r.number, r.section_title)' in lab   # the changed paragraphs on a kommune's page


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_labs_centre_box_and_the_trail_name_a_chapter_as_the_heading_does(tmp_path):
    """QA on PR 1126: the box read "Kapittel II IIIkraftsettelse", and the trail "IIIkraftsettelse" over the right heading."""
    explorer = (SRC / "explorer.js").read_text("utf-8")
    helpers = "\n".join(re.search(rf"^const {name} = .*$", explorer, re.M).group(0) for name in ("short", "centreWords", "chapterWords"))
    boxes = [("kapI", "I akuttfasen av en hendelse", "Kapittel I"), ("kap3", "3Delegering til Arbeids- og velferdsdirektoratet", "Kapittel 3"), ("7", "Krav", "§ 7")]
    trail = [("kapII", "IIIkraftsettelse"), ("kapI", "I senfasen av en hendelse"), ("1", "1ste Kapitel. Lovens Virkekreds."), ("0", "Uten kapittel")]
    script = tmp_path / "words.js"
    script.write_text(_rule_from_core_js() + "\n" + helpers + "\nconst boxes = " + json.dumps(boxes) + ", trail = " + json.dumps(trail) + ";\n"
                      "process.stdout.write(JSON.stringify([boxes.map(([n, t, name]) => centreWords(n, t, name, \"Loven\")), trail.map(([number, title]) => chapterWords({ number, title }))]));\n", "utf-8")
    box, chapters = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout)
    assert box == [["I akuttfasen av en hendelse", ""], ["Kapittel 3 Delegering til Arbeids- og velferdsdirektoratet", ""], ["§ 7", "Krav"]]
    assert chapters == ["Kapittel II Ikraftsettelse", "I senfasen av en hendelse", "1ste Kapitel. Lovens Virkekreds.", "Uten kapittel"]
    assert 'chapterWords(c)' in explorer and "centreWords(s.number, s.title, name, law)" in (SRC / "lab_view.js").read_text("utf-8")
