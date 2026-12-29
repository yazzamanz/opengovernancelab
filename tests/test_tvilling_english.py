"""The page in English (issue #1285): put together when it is built, from one list of texts."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from ogl_publish import english, portal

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
        assert no[:1].isspace() == en[:1].isspace() or no.startswith((" %", ". dag", ". time", ". minutt")), no


def test_the_english_page_says_so_all_the_time_and_leads_back():
    page = _page(english.change(SITE))
    assert '<html lang="en">' in page and "const EN = true," in page and "const EN = false" not in page
    assert "Unofficial translation by AI" in page and "The Norwegian text applies." in page
    assert 'href: EN ? "./" : "en.html"' in page
    assert '<html lang="nb">' in _page() and "const EN = false," in _page()


def test_nearly_every_text_of_the_page_has_an_english_one():
    """A new text may come in Norwegian first; the page says that some are. Many must not. ``python -m ogl_publish.english`` lists them."""
    left = english.missing(SITE)
    assert len(left) < 150, left[:20]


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
    assert not set(later) & set(portal.split(SITE / "src")[1]) or all(n.endswith(".css") for n in set(later) & set(portal.split(SITE / "src")[1]))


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
    assert put == {"e-0.json": {}, "e-1.json": {"l1": {"s": {0: ["Purpose", "The Act applies."]}, "c": {0: "On the Act"}}}, "e-data.json": {"Feil": "Error"}}
    assert english.write_laws(put.__setitem__, {}, {}, None) is None
    with pytest.raises(ValueError):
        english.write_laws(put.__setitem__, {}, {}, {**drafts, "review_status": "reviewed"})


def test_every_file_of_drafts_says_itself_that_ai_made_it(tmp_path):
    assert english.read_laws(tmp_path) is None
    folder = tmp_path / "en" / "law"
    folder.mkdir(parents=True)
    marks = {"generated_by": "x", "review_status": "unreviewed"}
    (folder / "1.json").write_text(json.dumps({**marks, "law": {"a": ["", "One"]}}), "utf-8")
    (folder / "2.json").write_text(json.dumps({**marks, "law": {"b": ["", "Two"]}, "beside": {"Feil": "Error"}}), "utf-8")
    held = english.read_laws(tmp_path)
    assert held and held["law"] == {"a": ["", "One"], "b": ["", "Two"]} and held["beside"] == {"Feil": "Error"} and held["review_status"] == "unreviewed"
    (folder / "3.json").write_text(json.dumps({"generated_by": "x", "law": {}}), "utf-8")
    with pytest.raises(ValueError, match="3.json"):
        english.read_laws(tmp_path)


def test_the_drafts_that_are_here_carry_their_marks():
    english.read_laws(SITE)


def test_the_warning_is_in_sight_while_a_law_is_read():
    """An open window covered the line on a phone: it begins under it, and what lies behind is dimmed, but not the line."""
    style, code = (SITE / "src" / "stil-sprak.css").read_text("utf-8"), (SITE / "src" / "sprak.js").read_text("utf-8")
    assert 'setProperty("--un", $("unoff").offsetHeight + "px")' in code
    assert re.search(r'dialog::backdrop \{\s*inset: var\(--un, 26px\) 0 0;', style) and "margin-top: calc(var(--un, 26px) + 6px);" in style
    phone = style[style.index("@media (max-width: 760px)"):]
    assert re.search(r"#unoff \{[^}]*position: sticky;", phone), "it does not scroll away"
