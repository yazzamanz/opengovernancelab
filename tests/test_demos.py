"""Every demo under site/portal/demo (issue #638): it says that it is one, takes in no real case, loads and sends nothing, and gives the answers its test cases have."""

from __future__ import annotations

import json
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import NODE, needs_node

ROOT = Path(__file__).resolve().parents[1]
DEMOS = sorted(p for p in (ROOT / "site/portal/demo").glob("*") if p.is_dir())
SERVICES = [p for p in DEMOS if (p / "tests.json").exists()]   # the others are an overview of demos: the same marks, but no case of their own
DRAFTS = ROOT / "core/publish/drafts/model_drafts.jsonl"
BAND = "Demo med oppdiktede saker."
NOT_CHECKED = "Ingen fagperson har kontrollert reglene."
FREE_TEXT = {"text", "search", "email", "tel", "file", "url", "password"}
SENDS_OR_KEEPS = re.compile(r"\bfetch\s*\(|XMLHttpRequest|sendBeacon|WebSocket|EventSource|\bimport\s*\(|localStorage|sessionStorage|indexedDB|document\.cookie|formaction|\.action\s*=")
RUN = """
const path = process.argv[1], Engine = require(path + "/engine.js"), { tests } = JSON.parse(require("fs").readFileSync(path + "/tests.json", "utf8"));
console.log(JSON.stringify(tests.map(t => { try { return { id: t.id, answer: Engine.answer(t.kind, t.given) }; } catch (error) { return { id: t.id, error: String(error) }; } })));
"""
each_demo = pytest.mark.parametrize("folder", DEMOS, ids=lambda p: p.name)
each_service = pytest.mark.parametrize("folder", SERVICES, ids=lambda p: p.name)


class Markup(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def markup(folder: Path) -> tuple[str, list[tuple[str, dict[str, str | None]]]]:
    page = (folder / "index.html").read_text("utf-8")
    return page, Markup(page).tags


def same(got, expected) -> bool:
    """Deep equal, with numbers within 0.01; true is not 1."""
    if isinstance(expected, bool) or isinstance(got, bool) or expected is None or got is None:
        return got is expected
    if isinstance(expected, (int, float)) and isinstance(got, (int, float)):
        return abs(got - expected) <= 0.01
    if isinstance(expected, dict) and isinstance(got, dict):
        return got.keys() == expected.keys() and all(same(got[k], v) for k, v in expected.items())
    if isinstance(expected, list) and isinstance(got, list):
        return len(got) == len(expected) and all(map(same, got, expected))
    return got == expected


def ran(folder: Path) -> list[tuple[str, bool, object]]:
    done = subprocess.run([NODE, "-e", RUN, str(folder)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    cases = json.loads((folder / "tests.json").read_text("utf-8"))["tests"]
    return [(t["id"], "answer" in r and same(r["answer"], t["expect"]), r) for t, r in zip(cases, json.loads(done.stdout), strict=True)]


def test_there_are_demos():
    assert SERVICES
    # An overview has no cases to run, so it has to lead to demos that have.
    for folder in set(DEMOS) - set(SERVICES):
        page = (folder / "index.html").read_text("utf-8")
        assert set(re.findall(r'src="\.\./([a-z0-9-]+)/engine\.js"', page)) & {p.name for p in SERVICES}, folder.name


@each_demo
def test_the_page_says_first_and_without_script_that_it_is_a_demo(folder: Path):
    page, tags = markup(folder)
    after = page[page.index("<body"):]
    first = Markup(after).tags[1]
    # A landmark of its own, so that no text on the page lies outside one (issue #1046).
    assert first[0] == "aside" and "demo-band" in (first[1].get("class") or "").split() and first[1].get("aria-label") == "Dette er en demo"
    words = " ".join(re.sub(r"<[^>]+>", " ", after[:after.index("</aside>")]).split())
    assert BAND in words and NOT_CHECKED in words
    assert re.search(r"<title>Demo: \S", page) and ("html", {"lang": "nb"}) in tags
    assert any(tag == "meta" and a.get("name") == "robots" and "noindex" in (a.get("content") or "") for tag, a in tags)


@each_demo
def test_no_real_case_can_be_typed_in(folder: Path):
    code = {p.name: p.read_text("utf-8") for p in sorted(folder.glob("*.js"))}
    _, tags = markup(folder)
    made = [(name, tag) for name, text in code.items() for tag in Markup(text).tags]   # markup written inside the scripts' strings
    for where, (tag, attrs) in [("index.html", t) for t in tags] + made:
        assert tag != "textarea" and "contenteditable" not in attrs, where
        assert tag != "input" or (attrs.get("type") or "text").lower() not in FREE_TEXT, (where, attrs)
    for name, text in code.items():
        assert not re.search(r"textarea|contenteditable|contentEditable", text), name
        kinds = re.findall(r"""\btype\b["']?\s*[:=,]\s*["']([a-z-]+)["']""", text)
        assert not FREE_TEXT & set(kinds), name
        for made_input in re.finditer(r"""(?:createElement|\bel|\bh)\(\s*["']input["']""", text):   # an input made by script says its type right there
            assert "type" in text[made_input.start():made_input.start() + 300], (name, text[made_input.start():made_input.start() + 120])


@each_demo
def test_nothing_is_loaded_from_another_site_sent_or_kept(folder: Path):
    page, tags = markup(folder)
    assert {".html", ".js"} <= {p.suffix for p in folder.iterdir()} <= {".html", ".js", ".json", ".css"}
    for tag, attrs in tags:
        assert "action" not in attrs and "formaction" not in attrs, tag
        for name in ("src", "srcset", "data", "poster", "href", "xlink:href"):
            if name in attrs and not (tag == "a" and name == "href"):
                assert not re.match(r"\s*(?:[a-z]+:)?//", attrs[name] or "", re.I), (tag, attrs)
    for path in (folder / "index.html", *folder.glob("*.js"), *folder.glob("*.css")):
        text = path.read_text("utf-8")
        assert not SENDS_OR_KEEPS.search(text), (path.name, SENDS_OR_KEEPS.search(text))
        assert not re.search(r"@import|url\(\s*[\"']?(?:https?:)?//", text), path.name


@needs_node
@each_service
def test_the_engine_gives_the_answer_of_every_test_case(folder: Path):
    results = ran(folder)
    assert results and [(name, got) for name, ok, got in results if not ok] == []


@needs_node
def test_the_drafts_say_what_the_run_gave():
    lines = {line["path"]: line for line in map(json.loads, DRAFTS.read_text("utf-8").splitlines()) if line["kind"] == "service_prototype"}
    if not lines:
        pytest.skip("no line of kind service_prototype in the drafts yet: no page leads to the demos, and there is no count to hold to the run")
    assert set(lines) == {f"demo/{p.name}/" for p in SERVICES}
    for folder in SERVICES:
        results, now = ran(folder), lines[f"demo/{folder.name}/"]["now"]
        assert (now["passed"], now["of"]) == (sum(ok for _, ok, _ in results), len(results)), folder.name


def test_the_comparison_is_strict_about_shape_and_lenient_about_small_change():
    assert same({"a": [1.004, None]}, {"a": [1, None]}) and not same({"a": 1.02}, {"a": 1})
    assert not same(True, 1) and not same({"a": 1, "b": 2}, {"a": 1}) and not same([1], [1, 2]) and not same(None, 0) and same("x", "x")
