"""The start page (issue #299, part 1): the search first, then every task under the thing it is about; and a start for Lover."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
FRONT = (SRC / "front.js").read_text("utf-8")
ROUTER = (SRC / "share.js").read_text("utf-8")
NODE = shutil.which("node")

NOW = FRONT[FRONT.index("const NOW = ["):FRONT.index("const ON_THE_WAY = {")]
HOME = FRONT[FRONT.index("const taskItem"):FRONT.index("// ---- about the data")]


def test_every_task_names_the_thing_it_is_about_and_none_carries_the_projects_own_milestone_name():
    things = re.findall(r'\{ thing: "([a-z]+)", title: "', NOW)
    assert len(things) == NOW.count("title:") == 19 and set(things) == {"lover", "tjenester", "kommune", "stortinget", "horinger", "skjemaer", "verktoy"}
    assert "Verdieksempel" not in NOW and "Verdieksempel" not in HOME and "over:" not in NOW


def test_the_groups_are_the_menus_six_things_then_the_tools_and_each_leads_to_its_start():
    groups = re.findall(r'\["([a-z]+)", "([^"]+)", ("[a-z-]+"|null)\]', HOME)
    assert groups == [("lover", "Lover", '"lover"'), ("tjenester", "Tjenester", '"service-types"'), ("kommune", "Kommune", '"kommune"'),
                      ("stortinget", "Stortinget", '"law-decisions"'), ("horinger", "Høringer", '"horinger"'), ("skjemaer", "Skjemaer", '"forms"'), ("verktoy", "Verktøy", "null")]
    page = (SRC / "page.html").read_text("utf-8")
    for key, _, start in groups[:6]:   # the same address as the menu's item
        assert f'<a href="#{start.strip(chr(34))}" data-menu="{key}">' in page, key


def test_lover_has_a_start_of_its_own_and_the_list_of_changes_keeps_its_address():
    assert 'name === "lover" ? lawsView()' in ROUTER and 'name === "changes" ? changesView()' in ROUTER and 'lover: "lover"' in ROUTER
    laws = FRONT[FRONT.index("async function lawsView()"):FRONT.index("// ---- about the data")]
    assert 'NOW.filter(c => c.thing === "lover").map(taskItem)' in laws and "startSearch(" in laws and "ikke dermed opphevet" in laws


STAND_IN = """
class Element { constructor(tag) { this.tag = tag; this.attrs = {}; this.children = []; this.nodeType = 1; this.className = ""; this.value = ""; }
  setAttribute(k, v) { this.attrs[k] = String(v); } append(...n) { this.children.push(...n); } replaceChildren(...n) { this.children = n; } get firstChild() { return this.children[0] || null; } querySelector() { return null; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; } querySelectorAll(tag) { return this.children.flatMap(c => all(c, tag)); }   // by tag name only
  addEventListener(kind, run) { (this.on = this.on || {})[kind] = run; } click() { if (this.on && this.on.click) this.on.click({ preventDefault() {} }); } focus() { this.focused = true; } }
const shown = [];
const document = { createElement: t => new Element(t), createTextNode: t => ({ nodeType: 3, text: String(t) }), querySelector: () => null, querySelectorAll: () => [], documentElement: { dataset: {} }, addEventListener() {}, title: "",
  getElementById: id => id === "view" ? { replaceChildren: (...n) => { shown.length = 0; shown.push(...n); }, querySelector: () => null, setAttribute() {}, removeAttribute() {}, focus() {} } : new Element("div") };
const window = { addEventListener() {} }, location = { hash: "" };
const api = async () => { throw new Error("no data in this test"); };
const store = {}; const localStorage = { getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v; }, removeItem: k => { delete store[k]; } };
const text = n => typeof n === "string" ? n : n.nodeType === 3 ? n.text : n.children.map(text).join("");
const all = (n, tag, out = []) => { if (n && n.nodeType === 1) { if (n.tag === tag) out.push(n); n.children.forEach(c => all(c, tag, out)); } return out; };
"""
RUN = """
;foot = () => {};   // no footer and no data in this test
(async () => {
  const out = {};
  for (const role of ["", "kommuneleder", "naering"]) {
    if (role) localStorage.setItem("lovgraf.rolle", role); else localStorage.removeItem("lovgraf.rolle");
    await home();
    const root = { nodeType: 1, tag: "root", children: shown.filter(Boolean) };
    out[role || "alle"] = { h1: all(root, "h1").map(text), groups: all(root, "h3").map(text), tasks: all(root, "h4").map(h => text(h).replace(/ (Kan brukes|Første utkast)$/, "")),
      tags: all(root, "h4").map(h => text(h).match(/(Kan brukes|Første utkast)$/)[1]), limits: all(root, "li").filter(l => l.className === "task").map(l => text(l.children[2])).filter(Boolean).length,
      cards: all(root, "ul").filter(u => u.className === "rolecards").flatMap(u => u.children.map(text)), change: all(root, "summary").filter(s => s.attrs.id === "rolle-bytt").length,
      search: all(root, "form").length, forms: all(root, "form").map(f => f.attrs.role) };
  }
  process.stdout.write(JSON.stringify(out));
})();
"""


@pytest.fixture(scope="module")
def pages(tmp_path_factory) -> dict:
    if NODE is None:
        pytest.skip("node is not installed")
    tmp = tmp_path_factory.mktemp("start")
    script = "\n;\n".join((SRC / part).read_text("utf-8") for part in ("core.js", "explorer.js", "brief.js", "roles.js", "front.js", "history.js", "hearings.js"))
    (tmp / "run.js").write_text(STAND_IN + script + RUN, "utf-8")
    done = subprocess.run([NODE, str(tmp / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout)


TITLES = re.findall(r'thing: "[a-z]+", title: "([^"]+)"', NOW)


def test_with_no_role_the_page_is_the_heading_the_search_and_seven_groups_holding_every_task_once(pages: dict):
    page = pages["alle"]
    assert page["h1"] == ["Se hva som er på vei, og hva du må ta stilling til."] and page["forms"] == ["search"]
    assert page["groups"] == ["Lover", "Tjenester", "Kommune", "Stortinget", "Høringer", "Skjemaer", "Verktøy"]
    assert sorted(page["tasks"]) == sorted(TITLES + ["Si fra om feil, og kom med ideer"])


def test_before_a_role_is_chosen_every_persona_stands_with_its_challenge_and_what_it_has_to_decide(pages: dict):
    """The owner on 24 Dec 2026: "I don't see any of the personas, their challenges, and the foundation for the decision space"."""
    roles = re.findall(r'^  ([a-z]+): \{ letter: "[A-Z]", name: "([^"]+)"', FRONT[FRONT.index("const ROLES = {"):], re.M)
    assert len(roles) == 9 and len(pages["alle"]["cards"]) == 9
    for (_, name), card in zip(roles, pages["alle"]["cards"]):
        if name == "Folkevalgt":   # no challenge is written yet: the card asks the role's question and leads to the page before the meeting
            assert card == "FolkevalgtHva skal avgjøres, og hva bør jeg spørre om?Gjør deg klar til møtet"
            continue
        challenge, choice = card[len(name):].split("Du må velge: ")
        assert card.startswith(name) and len(challenge.split()) > 6 and len(choice.split()) > 4, card
    assert pages["naering"]["cards"] == [] and pages["naering"]["change"] == 1   # a chosen role opens with its own page, the others one press away


def test_every_task_keeps_its_mark_and_its_limits_on_the_start_page(pages: dict):
    page = pages["alle"]
    assert len(page["tags"]) == page["limits"] == 20 and set(page["tags"]) == {"Kan brukes", "Første utkast"}
    assert page["tags"].count("Første utkast") == NOW.count("draft: true") + 1


ROLE_OF = {title: re.findall(r'"([a-z]+)"', roles or "") for title, roles in re.findall(r'title: "([^"]+)",(?: roles: \[([^\]]*)\],)?', NOW)}


@pytest.mark.parametrize("role", ["kommuneleder", "naering"])
def test_a_role_puts_its_tasks_first_and_hides_nothing(pages: dict, role: str):
    page, mine = pages[role], [title for title in TITLES if role in ROLE_OF[title]]
    assert mine and page["tasks"][:len(mine)] == mine   # the role's own tasks, in the order of the list, before the groups
    assert sorted(page["tasks"]) == sorted(TITLES + ["Si fra om feil, og kom med ideer"])   # with the groups they are every task, once
    assert set(page["groups"]) <= {"Lover", "Tjenester", "Kommune", "Stortinget", "Høringer", "Skjemaer", "Verktøy"} and "Verktøy" in page["groups"]
    assert len(page["h1"]) == 1 and page["forms"] == ["search"]


def test_a_roles_thing_stands_first_among_the_groups_when_tasks_are_left_in_it():
    assert "[...THINGS].sort((x, y) => (y[0] === first) - (x[0] === first))" in HOME and 'key === first ? " first" : ""' in HOME
    assert re.search(r"FIRST_THING = \{ kommuneleder: \"kommune\", folkevalgt: \"kommune\", departement: \"stortinget\", utreder: \"lover\"", HOME)


def test_the_start_search_is_wired_through_the_page_and_no_part_hands_el_a_handler_it_does_not_wire():
    """``el`` wires ``onclick`` only; any other ``on…`` would become a dead attribute and the form would leave the page."""
    assert 'form.addEventListener("submit", event => { event.preventDefault();' in HOME
    for part in SRC.glob("*.js"):
        assert not re.findall(r"\bon(?!click\b)[a-z]+: (?:event|\(\)|async|[a-z]+ =>)", part.read_text("utf-8")), part.name


def test_the_start_pages_boxes_are_styled_only_inside_the_start_pages_grid():
    """"section.group" is also the lists on a section page, the KOSTRA view and Lovlab. A rule on the bare
    class would box those too, so every rule for the start page's groups starts from ".groups"."""
    css = (SRC / "styles.css").read_text("utf-8")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    selectors = [s.strip() for block in re.findall(r"([^{}]+)\{", css) for s in block.split(",")]
    bare = [s for s in selectors if re.search(r"(?<![\w-])\.group(?![\w-])", s) and ".groups " not in s and s != "section.group:focus"]
    assert bare == [], bare
    for other in ("explorer.js", "kostra.js", "lab.js"):
        assert 'class: "group"' in (SRC / other).read_text("utf-8"), other + " no longer uses the name; the note in styles.css is out of date"


def test_the_count_on_the_laws_page_is_not_called_in_force():
    """The build's count of documents holds those that are passed and not in force, so the page does not
    put "gjeldende" on the figure, and it says what is counted."""
    view = FRONT[FRONT.index("async function lawsView()"):FRONT.index("\n}\n", FRONT.index("async function lawsView()"))]
    line = next(row for row in view.splitlines() if "number(rows.document)" in row)
    assert "gjeldende" not in line and "også de som er vedtatt og ikke trådt i kraft" in line


def test_the_pages_search_field_has_a_name_of_its_own():
    """The header's field and the page's field stand on one screen and do not work alike, so they are not
    given one name."""
    header = re.search(r'<label for="q">([^<]+)</label>', (SRC / "page.html").read_text("utf-8")).group(1)
    page = re.search(r'el\("label", \{ for: id \}, "([^"]+)"\)', FRONT).group(1)
    assert page != header and page == "Finn en lov, en paragraf eller et ord"
