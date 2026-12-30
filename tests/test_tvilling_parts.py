"""The parts of the new surfaces (issue #1153). They come in over several pull requests and are joined by the last of them;
until then nothing reads them, and nothing is published. What holds for every part is held here from the first one."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node
from ogl_publish.privacy import OWN_ADDRESS

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
PARTS = {p.name: p.read_text("utf-8") for p in sorted(SRC.iterdir())}
FRAMES = {"vindu-innhold.js": ['iframe", { class: "demo", title: d.t, srcdoc: h.h, sandbox: "allow-scripts allow-popups allow-forms allow-modals" })']}
TAGS = {"vindu.js": {"h"}}  # a heading, h3 or h4
CALLS = ("fetch", "import", "Worker", "EventSource", "WebSocket", "sendBeacon", "importScripts")


def test_no_part_asks_another_service():
    for name, text in PARTS.items():
        for call in CALLS:
            assert not re.search(rf"\b{call}\(\s*[\"'`](?:\w+:)?//", text), f"{call} to another service in {name}"
        assert not re.search(r"\.src\s*=\s*[\"'`](?:https?:)?//|@import|url\(\s*[\"']?(?:https?:)?//", text), name
        assert "claude.ai" not in text and "googleapis" not in text, name


def test_what_a_part_fetches_is_named_where_it_is_fetched():
    """An address in a variable, or a picture from elsewhere, would pass the test above. So each fetch begins with a file of our own in quotation
    marks, and nothing is drawn from an address. ``askFile`` (grunn.js) and ``getF`` (vindu.js) are the ones that take a name, and their callers are held to the same."""
    for name in (n for n in PARTS if n.endswith(".js")):
        code = _squeezed(_code(name))
        for call, first in re.findall(r"\b(fetch|askFile|getF)\( ?([^\s,)]+)", code):
            ours = re.match(r'"(?!\w+:|//)[\w./-]+"?', first)
            assert ours or (name, call, first) in {("grunn.js", "askFile", "name"), ("grunn.js", "fetch", "name"), ("vindu.js", "askFile", "n"), ("vindu.js", "getF", "n"), ("samme-tid.js", "getF", "f")}, f"{name}: {call}({first}"
        if name == "senere.js":   # the page's own parts, by the names the build wrote; no other name comes in there
            code = code.replace('el("link", { rel: "stylesheet", href: at }) : el("script", { src: at })', "")
        assert not re.search(r"\.src ?=(?!=)|new (?:Image|Audio|Worker|XMLHttpRequest|EventSource|WebSocket)\b|\bel\( ?[\"'`](?:img|script|link|object|embed|video|audio|source|frame)[\"'`]", code, re.I), name
        # A demo stands in a frame with its own text, never with an address. The one frame there is stands here word for word.
        assert [m[0] for m in re.finditer(r"iframe[^}]*(?:\}\))?", code.replace('"INPUT", "IFRAME", "svg"].includes(', ""), re.I)] == FRAMES.get(name, []), name
        # A tag is named whole, in quotation marks, so that the search above sees it.
        assert {tag for tag in re.findall(r"(?<!\w )\bel\( ?([^,)]+?) ?[,)]", code) if not re.fullmatch(r'"[\w-]+"', tag)} <= TAGS.get(name, set()), name
        # Everything drawn goes through ``el``: a tag made in another way, or HTML read from a text, would pass what is said above.
        assert set(re.findall(r"createElement\( ?([^)]*?) ?\)", code)) <= {'"canvas"', '"template"', '"div"'} | ({"t"} if name == "grunn.js" else set()), name
        assert len(re.findall(r"(?:inner|outer)HTML|insertAdjacentHTML|document\.write|DOMParser|createContextualFragment", code)) == {"reise.js": 1, "sprak.js": 1, "tabell.js": 1, "tidslinje.js": 2}.get(name, 0), name
        assert not re.search(r"\[ ?[\"'`](?:src|srcset)[\"'`] ?\]|[\"'`](?:src|srcset)[\"'`] ?:", code), name
        assert not re.search(r'setAttribute\( ?"(?:src|href)",(?! ?"#)', code), name


def test_a_lower_figure_is_never_called_a_saving():
    for name, text in PARTS.items():
        for found in re.finditer(r"besparelse|innsparing|sparer (?:penger|\d)", text, re.I):
            assert text[max(0, found.start() - 17) : found.end()].endswith("ikke en mulig innsparing"), name


def test_a_part_can_be_read_in_one_sitting():
    """No part is minified or a bundle."""
    for name, text in PARTS.items():
        lines = text.splitlines()
        assert len(lines) < 3000 and sum(map(len, lines)) / len(lines) < 80, name


def _code(name: str) -> str:
    """The part without its comments, so that words in a comment prove nothing."""
    return re.sub(r"/\*.*?\*/|(?<![:\"'\w])//[^\n]*", "", PARTS[name], flags=re.S)


def _squeezed(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def test_what_ai_made_says_so_in_words_with_the_model_and_the_date():
    """Rule 4. The sign is drawn in three places only: by ``kib``, which always gives the words beside it; in a table row, whose words stand
    under the table; and in those words. That they are seen on the page is for the browser tests that come with the page itself."""
    code = {name: _squeezed(_code(name)) for name in PARTS if name.endswith(".js")}
    marks, table = code["forslag.js"], code["tabell.js"]
    assert 'kiWords = (when = "28. desember 2026", model = OPUS) => "Laget av KI (" + model + ", " + when + "). Ikke validert"' in marks
    kib = 'kib = (what, when, model, from) => el("span", { class: "kig" }, kiSign(what, when, model, from), el("small", { class: "kiw" }, kiWords(when, model))),'
    assert marks.count(kib) == 1
    assert 'el("div", { class: "aih" }, kib(null, L[0]?.when), el("h2", {}, on ? "Hva nå? KI foreslår" : "KI-hypoteser"))' in marks, "the suggestions begin with the mark"
    assert sum(text.count("kiSign") for text in code.values()) == 2, "kiSign is defined once and used once, in kib"
    # The drawing itself: in kiSign, and in the table in a heading, in a row and in the words under it.
    drawn = {name: len(re.findall(r"\bkim\(", text)) for name, text in code.items() if re.search(r"\bkim\(", text)}
    # and in the words of a surface that is AI's, of a column that says itself who found it (issue #1264), and of a search the AI word list helped (issue #1302)
    assert drawn == {"forslag.js": 1, "tabell.js": 7}
    assert 'el("small", { class: "nbt" }, kim(), r.nb, el("span", {}, r.nbm))' in table, "and beside a Norwegian working title, with its mark in the same place (issue #1366)"
    assert [name for name, text in code.items() if '"#kim"' in text or "#kim'" in text] == ["forslag.js"]
    # The words under the table are there whenever a heading or a row has the sign, and name the columns.
    assert "c?.ki ? kim() : null" in table and "r.ai && !A.mark ? kim() : " in table
    assert "kis = I.map((i) => A.cols[i]).filter((c) => c.ki === 1 && !c.kw)" in table and "air = !A.mark && T.some((r) => r.ai);" in table
    assert "own = I.map((i) => A.cols[i]).filter((c) => c.ki === 2)" in table
    assert "kws = I.map((i) => A.cols[i]).filter((c) => c.ki === 1 && c.kw)" in table and '...kws.flatMap((c) => ["Merket ", kim(), ": " + c.h + ", " + c.kw() + " "]),' in table
    assert table.count('$("kin").hidden') == 1 and '$("kin").hidden = !(kis.length || prs.length || air || own.length || kws.length || said.length);' in table
    linked = '" Søket koblet " + said.map((w) => "«" + w + "»").join(" og ") + " til rader som heter noe annet, med en liste over hverdagsord laget av KI i " + ' \
        'new Date(WORD_LISTS.written_on).toLocaleDateString("nb-NO", { month: "long", year: "numeric" }) + ". Ikke validert.",'
    assert linked in table, "the words the AI word list linked, with the mark (issue #1302)"
    assert '". Laget eller koblet av KI (" + MIXED + ", " + WHEN + "). Ikke validert. "' in table
    assert '": funnet av et program. Ikke validert."' in table
    assert not [name for name, text in code.items() if name != "tabell.js" and '"kin"' in text]


def test_a_column_ai_filled_keeps_its_mark_on_every_surface():
    """A column is copied to other surfaces with what it says of itself. One whose explanation says that AI or a program made it, has the mark."""
    for name in (n for n in PARTS if n.endswith(".js")):
        code = _squeezed(_code(name))
        assert not re.search(r"\b(?:ki|pr): (?:undefined|null|0|false)\b", code), name
        for tip in re.finditer(r'tip: (?:"[^"]*"|[\w.()=>!]+(?: [\w.()=>!]+)*)(?: \+ (?:"[^"]*"|[\w.()=>!]+(?: [\w.()=>!]+)*))*', code):
            words = tip[0]
            mark = "ki: 1" if re.search(r"\bKIs?\b", words) else "pr: 1" if re.search(r"\b[Ee]t program\b", words) else ""
            # The mark stands in the same braces as the explanation.
            own = code[code.rfind("{", 0, tip.start()) : code.find("}", tip.end())]
            assert mark in own or mark == "ki: 1" and "ki: 2" in own, f"{name}: {tip[0][:90]}"


def test_no_amount_or_count_is_written_into_a_sentence():
    """A figure from a source comes from the data. What is left are limits the page itself sets, such as "minst 100"."""
    for name in (n for n in PARTS if n.endswith(".js") and n != "sim_model.js"):
        for text in re.findall(r'"((?:[^"\\]|\\.)*)"', _code(name)):
            assert not re.search(r"\d ?(?:mrd|milliarder|millioner|TWh)|\b(?:elleve|seksten|halvparten er)\b|\bstørste enkelt|noen annen", text, re.I), f"{name}: {text[:90]}"


def test_no_day_of_today_is_written_into_the_code():
    """What is "today" and "the last year" follows the build (``setToday``), and the day a source was read comes from ``om.json`` or is said to be missing."""
    for name in (n for n in PARTS if n.endswith(".js")):
        code = _code(name)
        assert not re.search(r'num\("202[67]-(?!12-31|01-01"\);)|span: \[\s*"\d{4}|Hentet \d|per \d+\. \w+ 20\d\d', code), name
    assert "setToday(new Date().toISOString().slice(0, 10));" in _code("grunn.js")


def test_what_is_kept_in_the_browser_can_be_deleted_from_the_privacy_page():
    """The button there takes every name that begins with "lovgraf"."""
    constants = dict(re.findall(r'\b([A-Z]+) ?= ?"(lovgraf[^"]*)"', "\n".join(PARTS.values())))
    for name, text in PARTS.items():
        for word, constant in re.findall(r'(?:local|session)Storage\.setItem\(\s*(?:"([^"]+)"|(\w+))', text):
            assert (word or constants[constant]).startswith("lovgraf."), name


def test_the_owners_address_is_the_only_one_in_the_parts():
    """The owner has chosen to be named (rule 3), with the address the privacy check knows. No other address stands here."""
    # Compared before the assert, so that a failure does not print the address in the log.
    found = [(name, address) for name, text in PARTS.items() for address in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text)]
    right = found == ([("rader.js", OWN_ADDRESS["tvilling/index.html"])] if "rader.js" in PARTS else [])
    assert right, f"{len(found)} addresses in {sorted({name for name, _ in found})}"


def test_what_is_said_of_the_smallest_areas_and_of_the_sources_is_so():
    if "kart-filter.js" not in PARTS:
        return
    code, sources = _squeezed(_code("kart-filter.js")), _squeezed(_code("rader.js"))
    # A share is not coloured where fewer than 30 live. How many live there is, whatever the number.
    assert 'krV = (q, k) => (!q[2] ? null : k === "kpop" ? q[2][0] : q[2][0] < 30 ? null : ' in code
    assert code.count("Kretser med under 30") == 1 and '(k === "kpop" ? "" : " Kretser med under 30 innbyggere har ikke farge.")' in code
    assert '["Helsedirektoratet", "https://statistikk.fhi.no/nokkel", "Folkehelse i kommunene, fra Folkehelsestatistikk"]' in sources
    assert not [name for name, text in PARTS.items() if re.search(r"[Dd]e fleste er små", text)]


def _run(script: str) -> list:
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _from(name: str, begins: str, ends: str) -> str:
    text = PARTS[name]
    at = text.index(begins)
    return text[at : text.index(ends, at)]


def test_a_law_leads_to_a_newer_one_with_its_name_that_is_not_in_force():
    """Found on 29 December 2026: the old law said that nothing was coming, though the new one stood in the same table."""
    got = _run("""
const TODAY = 100, DATA = {
  docs: [["Loven", 0, 0, 1, "1967-02-10-0"], ["Loven", 0, 0, null, "2025-06-20-81"], ["Lova", 0, 0, 1, "1981-04-08-7"], ["Lova", 0, 0, 1, "2020-01-01-1"], ["Regel", 1, 0, 1, "1990-01-01-1"], ["Regel", 1, 0, 1, "2026-01-01-1"]],
  coming: [[null, 1, "", ["starts"], null], [null, 0, "", ["change"], null], [90, 3, "", ["starts"], null], [200, 5, "", ["starts"], null]] };
%s
console.log(JSON.stringify([nextLaw(0), nextLaw(1), nextLaw(2), nextLaw(4), nextLaw(null)]));
""" % _from("flater.js", "const notYet =", "function surfaces()"))
    assert got == [[1, None], None, None, None, None], "only a law, only a newer one, and only while it is not in force"
    assert "com.length || nl" in _squeezed(PARTS["vindu-innhold.js"])


def test_the_ministry_of_an_eu_rule_says_that_it_is_a_guess_only_where_one_is_shown():
    got = _run("""
%s
%s
const eu = { guess: 1 }, law = {}, c = { h: "Departement", ...DEPG };
console.log(JSON.stringify([headW(c, [law, eu]), headW(c, [law]), headW({ h: "Endrer", pr: 1 }, [law])]));
""" % (_from("flater.js", "const DEPG =", "/* A law or regulation that"), _from("pyramide.js", "const BYAI =", "/* The address of a row")))
    said = " (funnet av et program, ikke validert)"
    assert got == ["Departement" + said, "Departement", "Endrer" + said]
    assert "filter((c) => prOn(c, T) && !(c.ki && c.kw))" in _code("tabell.js"), "the words under the table follow the same rule"


def test_show_all_again_keeps_to_the_kinds_the_question_is_about():
    """'Vis alt igjen' on the adopted changes brought in 435 EU rules and 21 bills that are not adopted."""
    got = _run("""
const A = { kinds: [["Lov"], ["Forskrift"], ["Nye EU-regler"], ["Forslag i Stortinget"]] }, S = {}, rail = () => {}, bar = rail, apply = rail, ctx0 = rail, carry = rail, playOut = rail, innerWidth = 1440;
let q = { kinds: ["Lov", "Forskrift"] }, shown, playing, CTX;
const qOf = () => q, say = [];
%s
follow([{ id: "a" }]); say.push([...S.kinds]);
follow([]); say.push([...S.kinds]);
q = {}; S.kinds = new Set([2]); follow([]); say.push([...S.kinds]);
console.log(JSON.stringify(say));
""" % PARTS["forslag.js"][PARTS["forslag.js"].index("function follow(list)"):])
    assert got == [[0, 1, 2, 3], [0, 1], [2]]
    changes = _squeezed(_from("sporsmal.js", "  lovendringer: [", "  skjemaer: ["))
    for name in ("kommer", "ti"):
        assert 'kinds: ["Lov", "Forskrift"]' in changes[changes.index(f'id: "{name}"'):].split("cols:")[0], name


def test_the_steps_of_a_bill_have_one_list_of_names():
    """Two steps on one day had the same name in the window, for the name was looked up by the day."""
    assert [name for name in PARTS if re.search(r"\bHOERFRIST: ", PARTS[name])] == ["rader.js"]
    assert "EV[e[0]] || e[2]" in PARTS["vindu-innhold.js"] and "EV[e[0]] || e[2]" in PARTS["strommer.js"]


def test_what_the_model_works_out_is_not_called_a_fact():
    assert 'a.model ? "Modellens framskriving" : "Fakta"' in PARTS["forslag.js"]
    assert re.search(r'id: "omsorg",\s+idea: 1,\s+model: 1,', _code("strommer.js"))


def test_a_law_says_that_an_adopted_one_repeals_it():
    """Issue #1303: særavgiftsloven of 1933 is repealed three days later by the new one, and its window said that nothing was coming."""
    act = {"short_title": "Særavgiftsloven", "title": "Lov om særavgifter (særavgiftsloven)", "in_force_next": None, "in_force_decree": None}
    rows = [{**act, "id": "law:2026-06-19-41", "in_force_next": "2027-01-01", "in_force_decree": {"date": "2027-01-01", "in_part": False, "state": "ahead"}},
            {**act, "id": "forskrift:2026-12-04-2872", "short_title": None}, {**act, "id": "law:2026-1-2", "in_force_decree": {"date": "2027-07-01", "in_part": True, "state": "ahead"}},
            {**act, "id": "law:2025-1-3", "in_force_next": "2026-01-01", "in_force_decree": {"date": "2026-01-01", "in_part": False, "state": "set"}}]
    got = _run("const dn = (d) => 'dag ' + d;\n" + _from("vindu.js", "const repealers =", "/* One section of a law: its words") + f"console.log(JSON.stringify([repealers({{ rp: {json.dumps(rows)} }}), repealers({{ rp: null }})]));")
    first, second, third, fourth = got[0]
    assert first == ["l2026-06-19-41", "Særavgiftsloven", True, "Loven begynner å gjelde dag 2027-01-01.", "Særavgiftsloven av 2026, som begynner å gjelde dag 2027-01-01"] and got[1] == []
    assert second == ["f2026-12-04-2872", "Lov om særavgifter (særavgiftsloven)", False, "Dagen den begynner å gjelde, er ikke fastsatt.", "Lov om særavgifter (særavgiftsloven) av 2026, dagen er ikke fastsatt"], "a day that is not known is not guessed"
    assert third[3:] == ["Deler av den begynner å gjelde dag 2027-07-01, etter en egen forskrift.", "Særavgiftsloven av 2026"]
    assert fourth[3:] == ["Loven er helt eller delvis satt i kraft, ved en egen forskrift fra dag 2026-01-01.", "Særavgiftsloven av 2025"], "it is not said to be ahead when it is in force"
    window = _squeezed(PARTS["vindu-innhold.js"])
    assert "L.k.length + rep.length + (nl ? 1 : 0), com.length || nl || rep.length ?" in window, "the tab counts it, and does not say that nothing was found"
    assert '...rep.map((x) => ["Oppheves av",' in window
