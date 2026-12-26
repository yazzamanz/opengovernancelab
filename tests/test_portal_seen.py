"""'Sist sett' (issue #299, part 2): the reader's last pages stand on the start page, from their own browser, and the
history trail no longer stands above every page. The project's own milestone names are not on the pages."""

from __future__ import annotations

import json
import re
import subprocess

import pytest

from test_portal_start import NODE, SRC, STAND_IN

RUN = """
;foot = () => {};   // no footer and no data in this test
(async () => {
  const out = {};
  const page = async () => { await home(); const root = { nodeType: 1, tag: "root", children: shown.filter(Boolean) };
    const box = all(root, "section").find(s => s.className === "block seen");
    return box ? { before: shown.filter(Boolean).findIndex(n => n === box) < shown.filter(Boolean).findIndex(n => n.attrs && n.attrs.id === "bruk"), heading: all(box, "h2").map(text), links: all(box, "a").map(a => [a.attrs.href, text(a)]), words: all(box, "p").map(text).join(" "), buttons: all(box, "button").map(text) } : null; };
  out.none = await page();
  out.bar = trailBar();
  for (const [hash, label] of [["#section/a", "§ 1 Første lov"], ["#document/b", "Andre lov"], ["#section/a", "§ 1 Første lov"], ["#kommune/c", "Oppgaver: Tredje"]]) { location.hash = hash; visit(label); }
  out.barAfter = trailBar();
  out.some = await page();
  location.hash = ""; visit("Forsiden"); location.hash = "#x"; visit("");
  out.kept = JSON.parse(store["lovgraf.sist"]).length;
  for (let i = 0; i < 12; i++) { location.hash = "#document/n" + i; visit("Lov " + i); }
  out.most = (await page()).links.length;
  store["lovgraf.sist"] = JSON.stringify([{ hash: "javascript:alert(1)", label: "ond" }, { hash: "https://example.org/", label: "ute" }, { hash: "#document/b", label: "Andre lov" }, { hash: "#x", label: 7 }, null, "tekst"]);
  out.foreign = (await page()).links;
  store["lovgraf.sist"] = "{not json";
  out.broken = await page();
  store["lovgraf.sist"] = JSON.stringify({ hash: "#a", label: "ikke en liste" });
  out.notList = await page();
  location.hash = "#document/b"; visit("Andre lov"); await home();
  { const box = shown.filter(Boolean).find(n => n.className === "block seen"), button = all(box, "button")[0];
    button.click(); out.pressed = { words: text(box), status: all(box, "p").map(p => [p.attrs.role, p.attrs.tabindex, p.focused === true]), links: all(box, "a").length, kept: "lovgraf.sist" in store }; }
  out.emptied = [await page(), "lovgraf.sist" in store];
  process.stdout.write(JSON.stringify(out));
})();
"""


@pytest.fixture(scope="module")
def seen(tmp_path_factory) -> dict:
    if NODE is None:
        pytest.skip("node is not installed")
    tmp = tmp_path_factory.mktemp("seen")
    script = "\n;\n".join((SRC / part).read_text("utf-8") for part in ("core.js", "explorer.js", "front.js", "history.js", "hearings.js"))
    (tmp / "run.js").write_text(STAND_IN + "const suggestFor = () => {};\n" + script + RUN, "utf-8")
    done = subprocess.run([NODE, str(tmp / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout)


def test_a_reader_who_has_seen_nothing_gets_no_empty_box(seen: dict):
    assert seen["none"] is None


def test_the_last_pages_stand_newest_first_and_a_page_seen_twice_stands_once(seen: dict):
    box = seen["some"]
    assert box["heading"] == ["Sist sett"]
    assert box["links"] == [["#kommune/c", "Oppgaver: Tredje"], ["#section/a", "§ 1 Første lov"], ["#document/b", "Andre lov"]]


def test_the_box_says_where_the_list_is_kept_and_lets_the_reader_empty_it(seen: dict):
    assert "bare i nettleseren din" in seen["some"]["words"] and "sendes ingen steder" in seen["some"]["words"]
    assert seen["some"]["buttons"] == ["Tøm listen"]
    assert seen["emptied"] == [None, False]


def test_emptying_the_list_says_so_and_keeps_the_keyboard_in_the_box(seen: dict):
    """The box does not vanish under the reader: it says the list is emptied, and that line has the focus."""
    pressed = seen["pressed"]
    assert pressed["words"] == "Sist settListen er tømt." and pressed["links"] == 0 and pressed["kept"] is False
    assert pressed["status"] == [["status", "-1", True]]


def test_the_list_stands_straight_after_the_search_and_before_the_tasks(seen: dict):
    assert seen["some"]["before"] is True


def test_the_words_say_pages_looked_at_and_not_every_page_opened(seen: dict):
    """Only views that have a name of their own are kept, so the page does not say "the pages you last opened"."""
    assert "Sider du har sett på, nyeste først." in seen["some"]["words"] and "sist åpnet" not in seen["some"]["words"]


def test_no_page_text_points_to_a_trail_that_is_not_there():
    for path in sorted(SRC.glob("*.js")) + [SRC / "page.html"]:
        words = path.read_text("utf-8")
        assert not re.search(r"\b[Ss]tien\b|Din sti|veien du har gått", words), path.name


def test_the_list_is_short_and_the_front_page_and_a_page_without_a_name_are_not_in_it(seen: dict):
    assert seen["kept"] == 3 and seen["most"] == 8


def test_only_addresses_inside_the_page_are_shown_whatever_the_browser_holds(seen: dict):
    """What is kept in the browser can have been changed by something else. Only an address that starts with # and a
    name that is words become a link; anything else, and a value that is not a list, is left out."""
    assert seen["foreign"] == [["#document/b", "Andre lov"]]
    assert seen["broken"] is None and seen["notList"] is None


def test_the_history_no_longer_stands_above_the_pages(seen: dict):
    assert seen["bar"] is None and seen["barAfter"] is None
    assert "Din sti" not in "".join(path.read_text("utf-8") for path in SRC.glob("*.js"))
    assert ".trail {" not in (SRC / "styles.css").read_text("utf-8")


def test_no_page_carries_the_projects_own_milestone_name():
    for path in sorted(SRC.glob("*.js")) + [SRC / "page.html"]:
        assert not re.search(r"Verdieksempel", path.read_text("utf-8")), path.name
