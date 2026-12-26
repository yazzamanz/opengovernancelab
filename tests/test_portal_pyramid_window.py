"""The window over one point in the pyramid (issue #711): what it holds, AI's part marked, and never "none" when the answer did not come."""

import json
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import page
from test_accessibility_check import NODE
from test_rundskriv_comments_portal import find, render, text

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
JS, PYRAMID, EXPLORE = ((SRC / name).read_text("utf-8") for name in ("pyramid_window.js", "pyramid.js", "explore.js"))

# The part of the page's own code that is stood in for: every drawer gives its name, and el gives words in the order they stand.
STUB = """
const el = (tag, attrs, ...rest) => { const node = { words: rest.flat(9).filter(Boolean).map(x => x.words ?? String(x)).join(" "), replaceChildren(...now) { this.words = now.map(x => x.words).join(" "); } };
  if (tag !== "section" || !attrs["aria-labelledby"]) return node; const inner = rest.at(-1); return { get words() { return rest[0].words + " | " + inner.words; } }; };
const enc = encodeURIComponent, number = String, link = (to, words) => el("a", {}, words + "<" + to + ">"), outside = (to, words) => el("a", {}, words + "<" + to + ">");
const notReviewed = () => "Ikke validert", byModel = r => !!r.generated_by, moreWords = r => [r.quote], moreRemarks = () => "", modelsOf = r => r.generated_by.model + " " + r.written_on;
const sectionLabel = (n, t) => "§ " + n + " " + t, aiWrote = rows => rows.map(r => r.generated_by.model + " " + r.drafted).join("; "), readByModels = rows => rows[0].generated_by.model + " leste. ";
const askedSections = b => el("section", {}, "KRAV " + b.data.length), typeDescription = () => el("p", {}, "BESKRIVELSE"), reasoningBlock = () => el("p", {}, "BEGRUNNELSE"), notFetched = what => el("p", {}, "Vi fikk ikke hentet " + what);
const notThere = e => { if (e.failed) throw e; return null; };
const api = async path => { if (ANSWERS === "down") throw { failed: true }; if (!(path in ANSWERS)) throw {}; return { data: ANSWERS[path] }; }, all = api;
"""
LAW = {"id": "law:1", "t": "law", "name": "Loven"}
MODEL = {"model": "Modellen", "version": "1"}
ASKED = [{"section_id": "section:1", "section_number": "2", "section_title": "Ansvar", "circulars": [{"circular_id": "r1", "circular_number": "R-1", "publisher_url": "https://etat.example/r1"}], "generated_by": MODEL}]


def shown(n, answers, up=(), down=()) -> str:
    code = f"const ANSWERS = {json.dumps(answers)};{STUB}{JS}\nconst part = pyramidWindow.aiPart({json.dumps(n)}, {json.dumps(list(up))}, {json.dumps(list(down))}); setTimeout(() => console.log(part.words), 20);"
    return subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True).stdout


needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")


@needs_node
def test_a_law_shows_what_ai_found_with_its_marks_its_model_and_the_documents_that_were_read():
    duty = {"section_id": "section:3", "section_number": "3", "section_title": "Plan", "quote": "Kommunen lager en plan", "generated_by": MODEL, "written_on": "2026-12-22"}
    by_rules = {**duty, "quote": "Bare regler", "generated_by": None}
    service = {"id": "service_type:x", "t": "service", "name": "Tjenesten", "unreviewed": True, "generated_by": MODEL, "drafted": "2026-12-19"}
    said = shown(LAW, {"/documents/law%3A1/more-duties": [duty, by_rules], "/documents/law%3A1/circular-requirements": ASKED}, down=[service])
    assert "KRAV 1" in said and "R-1<https://etat.example/r1>" in said
    assert "«Kommunen lager en plan»" in said and "Funnet av KI" in said and "Modellen 2026-12-22" in said and "Bare regler" not in said   # what rules alone found is not AI's
    assert "Tjenesten<service-type/service_type%3Ax>" in said and "Utkast skrevet av KI (Modellen 2026-12-19)" in said and said.count("Ikke validert") >= 2


@needs_node
def test_a_service_and_a_circular_that_ai_read_show_their_own_part():
    said = shown({"id": "service_type:x", "t": "service"}, {"/service-types/service_type%3Ax": {"description": {}, "reasoning": {}}})
    assert "BESKRIVELSE" in said and "BEGRUNNELSE" in said
    circular = {"id": "guidance:Etat:r1", "t": "guidance", "tied_by_ai": True, "generated_by": MODEL}
    said = shown(circular, {"/documents/law%3A1/circular-requirements": [*ASKED, {**ASKED[0], "section_number": "9", "circulars": [{"circular_id": "r2"}]}]}, up=[LAW])
    assert "§ 2 Ansvar" in said and "§ 9" not in said and "Modellen leste." in said   # only the sections this circular asks something under


@needs_node
@pytest.mark.parametrize("kind, word", [("law", "loven"), ("forskrift", "forskriften"), ("guidance", "dokumentet"), ("form", "skjemaet")])
def test_a_point_without_ai_text_says_so(kind, word):
    assert f"Vi har ingen KI-analyse av {word} ennå." in shown({"id": "x", "t": kind}, {})


@needs_node
def test_an_answer_that_did_not_come_is_not_called_none():
    said = shown(LAW, "down")
    assert "Vi fikk ikke hentet KI-analysen" in said and "ingen KI-analyse" not in said


@needs_node
def test_the_window_over_a_document_with_pictures_says_that_they_are_left_out():
    """Issue #619: the same line as on the page of a section, with the way to Lovdata."""
    assert "n.pictures ? pictureNote({ kind: n.t, eli: n.eli }, n) : null" in PYRAMID
    drawn = render("pictureNote", {"__args": [{"kind": "forskrift", "eli": "https://lovdata.no/eli/forskrift/2013/04/08/391"}, {"pictures": 109}]})
    assert text(drawn) == "Her har forskriften 109 bilder eller figurer som ikke vises her. Se dem hos Lovdata" and find(drawn, "a")[0]["attrs"]["href"].endswith("/2013/04/08/391")


def test_the_window_opens_from_the_panel_the_picture_and_the_keyboard_and_gives_the_focus_back():
    assert PYRAMID.count('"data-pmore": "1"') == 2 and "i === chosen) details(i)" in PYRAMID and "Enter: () => { if (chosen >= 0) details(chosen); }" in PYRAMID
    assert 'el("h2", {}, "Kilder"), sourceOf(n), openableSources(sourcesOf(n))' in PYRAMID
    assert '$("app").inert = true' in EXPLORE and '$("app").inert = false; if (opener' in EXPLORE and '"aria-modal": "true"' in EXPLORE
    joined = page(ROOT / "site" / "portal")
    assert joined.index("const exploreView") < joined.index("const pyramidWindow") < joined.index("const pyramidView")
    assert "fetch(" not in JS and "innerHTML" not in JS


@needs_node
@pytest.mark.parametrize("many, hidden", [(5, None), (6, None), (7, "Vis de 2 andre")])
def test_a_list_never_hides_a_single_row(many, hidden):
    services = [{"id": f"service_type:{i}", "t": "service", "name": f"Nr{i}", "unreviewed": True, "generated_by": MODEL, "drafted": "2026-12-19"} for i in range(many)]
    said = shown(LAW, {}, down=services)
    assert (hidden in said if hidden else "andre" not in said) and all(f"Nr{i}<" in said for i in range(many))
