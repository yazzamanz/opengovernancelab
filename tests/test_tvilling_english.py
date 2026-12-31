"""The page in English (issue #1285): put together when it is built, from one list of texts."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from ogl_publish import english, portal, privacy

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
NODE = shutil.which("node")


def _page(change=None) -> str:
    return portal.join(SITE / "src", change)


def test_strings_templates_and_names_are_told_from_comments_and_regular_expressions():
    js = 'const a = "Lov"; // "ikke"\nconst r = /"en"[/]/g, b = `x ${a + "og" + `inni ${1}`} y`; let c = 4 / 2 / 1; f("a\\"b", \'\\u00e5\'); /* `nei` */'
    assert [(t.kind, t.text) for t in english.texts(js) if t.kind != "name" and t.text] == [
        ("string", "Lov"), ("piece", "x "), ("string", "og"), ("piece", "inni "), ("piece", " y"), ("string", 'a"b'), ("string", "å")]


def test_a_text_is_changed_and_a_text_the_code_looks_for_is_not():
    js = 'say("Lov og rett"); if (n.startsWith("Lov og rett")) go(`Lov og rett`);'
    assert english.script(js, {"Lov og rett": 'Law "and" `right`'}) == 'say("Law \\"and\\" `right`"); if (n.startsWith("Lov og rett")) go(`Law "and" \\`right\\``);'


def test_the_words_say_that_ai_made_them_and_that_nobody_has_checked(tmp_path):
    assert english.read(SITE)["review_status"] == "unreviewed"
    (tmp_path / "en").mkdir()
    (tmp_path / "en" / "words.json").write_text(json.dumps({"text": {}, "shown": {}, "generated_by": "x", "review_status": "reviewed"}), "utf-8")
    with pytest.raises(ValueError):
        english.read(tmp_path)


def test_a_piece_keeps_its_places_and_the_spaces_at_its_ends():
    for no, en in english.read(SITE)["text"].items():
        assert sorted(re.findall(r"\{[^}]*\}", no)) == sorted(re.findall(r"\{[^}]*\}", en)), no
        assert no[-1:].isspace() == en[-1:].isspace(), no
        assert no[:1].isspace() == en[:1].isspace() or no.startswith((" %", ". dag", ". time", ". minutt", ". år")), no


def test_the_english_page_says_so_all_the_time_and_leads_back():
    page = _page(english.change(SITE))
    assert '<html lang="en">' in page and "const EN = true," in page and "const EN = false" not in page
    assert "Unofficial translation by AI" in page and "The Norwegian text applies." in page
    assert 'href: EN ? "./" : "en.html"' in page
    assert '<html lang="nb">' in _page() and "const EN = false," in _page()


def test_a_text_without_english_is_reported_and_fails_nothing(tmp_path):
    """The owner on 30 December 2026: a missing English text never stops a merge or a publish. ``scripts/english_gaps.py`` counts and lists them."""
    (tmp_path / "en").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "en" / "words.json").write_text(json.dumps({"text": {}, "shown": {}, "generated_by": "x", "review_status": "unreviewed"}), "utf-8")
    (tmp_path / "src" / "a.js").write_text('say("Lov og rett");', "utf-8")
    script = Path(__file__).resolve().parents[1] / "scripts" / "english_gaps.py"
    done = subprocess.run([sys.executable, str(script), str(tmp_path)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr[-1500:]
    assert done.stdout.splitlines() == ["1 texts have no English one", "a.js: 'Lov og rett'"]


def test_the_code_in_both_languages_finds_the_same_names():
    """Only what stands in quotes is changed: the code around it is the same, name for name."""
    def names(page: str) -> list[str]:
        return [t.text for t in english.texts(page[page.index("<script>") + 8 : page.rindex("</script>")]) if t.kind == "name"]

    no, en = names(_page()), names(_page(english.change(SITE)))
    switch = en.index("EN") + 1
    assert (no[switch], en[switch]) == ("false", "true")
    assert no[:switch] + no[switch + 1 :] == en[:switch] + en[switch + 1 :]


def test_the_surface_opens_on_a_column_that_is_there_in_english_too():
    """The questions name columns and pictures: both sides have to be changed the same way."""
    words = english.read(SITE)["text"]
    code = (SITE / "src" / "sporsmal.js").read_text("utf-8")
    views = {t.text for p in (SITE / "src").glob("*.js") if p.name != "sporsmal.js" for t in english.texts(p.read_text("utf-8")) if t.kind == "string"}
    changed = {words.get(v, v) for v in views}
    for view in set(re.findall(r'view: "([^"]+)"', code)):
        assert words.get(view, view) in changed, view


def test_the_export_writes_both_pages():
    code = (Path(english.__file__).parent / "tvilling" / "__init__.py").read_text("utf-8")
    assert 'files.put("en.html"' in code
    page, later = portal.split(SITE / "src", english.change(SITE))
    assert all(name in page for name in later) and "const LATER = {};" not in page
    norwegian = portal.split(SITE / "src")[1]
    assert all(later[n] == norwegian[n] for n in set(later) & set(norwegian)), "one name, one content: neither page takes the other's part"


def test_a_law_in_english_keeps_the_words_that_apply():
    """The English words are put over the Norwegian, which stand in ``no``: they can be read under each section, and what the page reads in a law, it reads there."""
    code = {n: (SITE / "src" / n).read_text("utf-8") for n in ("vindu.js", "reise.js", "vindu-innhold.js", "sprak.js")}
    assert "await (L.en ||= inEnglish(L, k, n))" in code["vindu.js"], "asked for once, else the Norwegian is lost"
    assert '"The Norwegian text, the one that applies"' in code["vindu.js"] and '"The Norwegian text, the one that applies"' in code["reise.js"]
    # One warning in one place is enough (the owner, 29 December 2026), and it says who, when and that nobody has checked it
    said = " ".join(code.values())
    assert said.count("Unofficial translation by AI\"") == 1 and "(Claude Opus 5.6, December 2026). Not validated" in code["sprak.js"] and "Translated by AI" not in said
    assert "t = noOf(L?.s[j])[1]" in code["reise.js"] and "/formål/i.test(noOf(s)[0]" in code["reise.js"]


def test_a_draft_is_found_by_the_norwegian_words_and_never_shown_for_other_words():
    law = {"s": [["1", "Formål", "Loven gjelder."], ["2", None, "Loven er endret."], ["3", None, None]], "c": [["1", "Om loven"]]}
    drafts = {"generated_by": "x", "review_status": "unreviewed", "beside": {"Feil": "Error"}, "law": {
        english.mark_of("Formål", "Loven gjelder."): ["Purpose", "The Act applies."], english.mark_of(None, "Om loven"): ["", "On the Act"], english.mark_of(None, "Loven var før."): ["", "Old"]}}
    put: dict = {}
    assert english.write_laws(put.__setitem__, {"l1": law, "f1": law}, {"l1": 1, "f1": 0}, drafts) == (1, 2)
    assert put == {"e-0.json": {}, "e-1.json": {"l1": {"s": {0: ["Purpose", "The Act applies."]}, "c": {0: "On the Act"}}}, "e-data.json": [["Feil", "Error"]]}
    assert english.write_laws(put.__setitem__, {}, {}, None) is None
    with pytest.raises(ValueError):
        english.write_laws(put.__setitem__, {}, {}, {**drafts, "review_status": "reviewed"})


def test_the_warning_is_in_sight_while_a_law_is_read():
    """An open window covered the line on a phone: it begins under it, and what lies behind is dimmed, but not the line."""
    style, code = (SITE / "src" / "stil-sprak.css").read_text("utf-8"), (SITE / "src" / "sprak.js").read_text("utf-8")
    assert 'setProperty("--un", $("unoff").offsetHeight + "px")' in code
    assert re.search(r'dialog::backdrop \{\s*inset: var\(--un, 26px\) 0 0;', style) and "margin-top: calc(var(--un, 26px) + 6px);" in style
    phone = style[style.index("@media (max-width: 760px)"):]
    assert re.search(r"#unoff \{[^}]*position: sticky;", phone), "it does not scroll away"


def test_a_letter_alone_is_a_letter():
    """The "I" of Ida, one of the people in front of Stortinget, was read as the Norwegian for "in"."""
    assert not [word for word in english.read(SITE)["shown"] if len(word) == 1]


# As much of a browser as a law needs to be drawn: elements, texts and the ones who watch them.
DOM = """
class N { append(...k) { for (const x of k) { const n = typeof x === "object" ? x : new T(String(x)); n.parentElement = this; this.childNodes.push(n); } } }
class T { constructor(d) { this.nodeType = 3; this.data = d; } get textContent() { return this.data; } }
class E extends N {
  constructor(t) { super(); this.nodeType = 1; this.tagName = t.toUpperCase(); this.childNodes = []; this.at = {}; this.style = { setProperty() {} }; this.offsetHeight = 26; }
  get lang() { return this.at.lang || ""; } get textContent() { return this.childNodes.map((n) => n.textContent).join(""); }
  setAttribute(k, v) { this.at[k] = String(v); } getAttribute(k) { return this.at[k] ?? null; } addEventListener() {}
  prepend(x) { x.parentElement = this; this.childNodes.unshift(x); }
  closest() { let e = this; while (e && !e.lang) e = e.parentElement; return e; }
  all(t) { return this.childNodes.flatMap((n) => (n.nodeType === 1 ? [...(n.tagName === t ? [n] : []), ...n.all(t)] : [])); }
}
E.prototype.replaceChildren = function (...k) { this.childNodes = []; this.append(...k); }; globalThis.Element = E;
const html = new E("html"), body = new E("body"); html.at.lang = "en"; html.append(body);
globalThis.document = { createElement: (t) => new E(t), getElementById: () => body.childNodes[0], addEventListener() {}, documentElement: html, body };
globalThis.ResizeObserver = class { observe() {} };
let seen; globalThis.MutationObserver = class { constructor(f) { seen = (n) => f([{ type: "childList", addedNodes: [n] }]); } observe() {} };
globalThis.CanvasRenderingContext2D = class {}; globalThis.matchMedia = () => ({ matches: false }); globalThis.location = { hash: "" };
globalThis.fetch = async () => ({ ok: false }); let A = null;
"""


@pytest.mark.skipif(NODE is None, reason="node is needed")
def test_the_words_of_a_law_stand_untouched_on_the_english_page(monkeypatch):
    """Single words inside the Norwegian text of a law were changed to English. A law is shown as it is, or in a draft of the whole section, never in between."""
    # Words of the test's own, so that the check does not hang on which texts have an English one
    known = ["Alfaord", "Betaord", "Gammaord", "Deltaord", "Epsilonord", "Zetaord", "Etaord", "Thetaord"]
    held = {**english.read(SITE), "shown": {w: f"{w} in English" for w in known}}
    monkeypatch.setattr(english, "read", lambda site: held)
    change = english.change(SITE)
    code = "\n".join(change(n, (SITE / "src" / n).read_text("utf-8")) for n in ("grunn.js", "vindu.js", "sprak.js"))
    lines = [", ".join(known[:3]), f"{known[3]}: 2 {known[4]} (særlige regler)", *known, f"Loven gjelder {known[5].lower()}, 10 {known[6]}"]
    law = {"d": "NL/lov/2005-06-17-64", "c": [], "s": [["1", known[0], "\n".join(lines), "a", None, 0, [known[1], f"Endret ved lov, 1 {known[2]}"], 0]]}
    run = f"""{DOM}{code}
    {{ const L = {json.dumps(law)}, s = L.s[0], own = el("p", {{}}, {json.dumps(known[0])}), box = el("div", {{}}, parBox(L, s, ""), parBox(L, s, {json.dumps(known[7][:4])}), own);
    body.append(box); seen(box);
    const P = box.childNodes.slice(0, 2).map((b) => b.childNodes.filter((n) => n.tagName === "P").map((n) => n.textContent));
    console.log(JSON.stringify([...P, box.childNodes[0].all("SPAN")[0].textContent, box.childNodes[0].all("DETAILS")[0].all("P").map((n) => n.textContent), own.textContent])); }}"""
    done = subprocess.run([NODE, "-"], input=run, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-1500:]
    plain, searched, heading, notes, own = json.loads(done.stdout)
    assert plain == lines and searched == lines, "each paragraph is the law's own, also when a word is searched for"
    assert heading == f"§ 1 {known[0]}" and notes == law["s"][0][6]
    assert own == held["shown"][known[0]], "what is the page's own, is in English"


def test_every_place_that_shows_a_law_says_which_language_it_is_in():
    code = {n: (SITE / "src" / n).read_text("utf-8") for n in ("vindu.js", "vindu-innhold.js", "reise.js", "strommer.js", "flere-valg.js", "forbedring.js", "forbedring-sak.js")}
    for name, text in code.items():
        assert not re.search(r'el\("(?:blockquote|q|del|ins)", \{\}, (?!start3)', text), f"a quote without its language in {name}"
        assert not re.search(r'el\("(?:p|h3|h4|b|li)", \{\}, (?:L\.t\b|[FL]\.c\[|s\[[126]\])', text), f"a text of a law without its language in {name}"
    assert "ASIS.has(t) &&" in (SITE / "src" / "grunn.js").read_text("utf-8") and "ASIS.add(n2)" in code["reise.js"], "nor is it changed in the pictures"


def test_both_pages_pass_the_privacy_check_of_the_export(tmp_path):
    """The owner's address stands on both pages since 30 December 2026, and the privacy check lets it through on each."""
    folder, [own] = tmp_path / "tvilling", set(privacy.OWN_ADDRESS.values())
    for name, change in (("index.html", None), ("en.html", english.change(SITE))):
        page, later = portal.split(SITE / "src", change)
        for file, text in {name: page, **later}.items():
            (folder / file).parent.mkdir(parents=True, exist_ok=True)
            (folder / file).write_text(text, "utf-8")
    assert privacy.folder_faults(tmp_path) == []
    assert own in (folder / "index.html").read_text("utf-8")
    english_page = (folder / "en.html").read_text("utf-8")
    # Compared before the assert, so that a failure does not print the address in the log.
    shown = own in english_page and '"mailto:" + OMAIL' in english_page and "The address is on the Norwegian page" not in english_page
    assert shown, "the English page has the owner's address in its contact window"


def test_each_text_stands_once():
    """Issue #1536: JSON keeps the last of two, so the first is dead text and nobody is told."""
    twice: list[str] = []

    def held(pairs):
        twice.extend(name for name, n in Counter(name for name, _ in pairs).items() if n > 1)
        return dict(pairs)

    json.loads((SITE / "en" / "words.json").read_text("utf-8"), object_pairs_hook=held)
    assert not twice, f"these texts stand twice in en/words.json: {twice}"
