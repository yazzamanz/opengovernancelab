"""The menu by thing and tool (issue #297): every address the page knows belongs to one item, and that item is marked."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

from portal_no_build import NO_BUILD, READER

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
PAGE = (SRC / "page.html").read_text("utf-8")
ROUTER = (SRC / "share.js").read_text("utf-8")
FRONT = (SRC / "front.js").read_text("utf-8")
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)

ITEMS = re.findall(r'<a href="#([a-z-]+)" data-menu="([a-z]+)">([^<]+)</a>', PAGE)
MENU_OF = dict(re.findall(r'"?([a-z-]+)"?: "([a-z]+)"', ROUTER[ROUTER.index("const MENU_OF = {"):ROUTER.index("function markMenu")]))
ROUTES = set(re.findall(r'name === "([a-z-]+)"', ROUTER[ROUTER.index("function route()"):])) - {"feedback", "for"}   # a role's page belongs to the start page, not to one thing


def test_the_menu_names_the_seven_things_then_the_three_tools_and_the_project_stands_apart():
    main = PAGE[PAGE.index('<nav aria-label="Hovedmeny"'):PAGE.index('<form id="search"')]
    assert re.findall(r">([^<>]+)</a>", main) == ["Lover", "Tjenester", "Kommune", "Stortinget", "Lovendringer", "Skjemaer", "Feil i lovverket", "Tvillingen", "Lovlab", "SIM Norge"]
    assert '<li class="home"><a href="#" data-menu="forside" title="Forside">' in main and "<span>Forside</span>" in main   # the brand opens Tvillingen, so the way home is an item of its own
    second = PAGE[PAGE.index('<nav aria-label="Om prosjektet"'):PAGE.index('<span class="status"')]
    assert re.findall(r">([^<>]+)</a>", second) == ["Om prosjektet", "Om dataene", "Si fra", "Bidra"]
    assert "Bruksområder" not in PAGE


def test_every_item_opens_an_address_the_page_knows_and_is_marked_when_the_reader_stands_there():
    for address, item, words in ITEMS:
        assert address in ROUTES, words
        assert MENU_OF[address] == item, words


def test_every_address_the_page_knows_belongs_to_one_item_of_the_menu():
    assert ROUTES - set(MENU_OF) == set()   # a new address is given its place in the menu, or this fails
    # «Tvillingen» leads to the front page at /tvilling/ (issue #1327); the older picture at #utforsk keeps its address, and marks the same item
    assert '<a href="tvilling/" data-menu="utforsk">' in PAGE and set(MENU_OF.values()) == {item for _, item, _ in ITEMS} | {"utforsk"}


def test_about_the_data_is_a_view_of_its_own_with_what_the_front_page_held():
    assert 'name === "om-dataene" ? aboutView()' in ROUTER and '"om-dataene"' not in ROUTER[ROUTER.index("const ANCHORS"):ROUTER.index("const MENU_OF")]
    about = FRONT[FRONT.index("async function aboutView()"):FRONT.index("// A citation such as")]
    home = FRONT[FRONT.index("async function home("):FRONT.index("async function aboutView()")]
    for words in ("Hvor opplysningene kommer fra", "Dette arbeider vi med", "Nøkkeltall fra dataene våre", "ikke en tjeneste fra en offentlig myndighet", "Dette er en betaversjon"):
        assert words in about and words not in home, words
    assert 'link("om-dataene", "Om dataene")' in home and "Dette kan du gjøre nå" in home
    assert '<span>Privat initiativ · ikke en offentlig tjeneste</span>' in PAGE   # the front page still says whose it is, in the header



def test_about_the_project_says_who_made_it_and_that_no_public_body_did_and_the_plain_page_says_the_same():
    page, plain = (SRC / "about.js").read_text("utf-8"), (ROOT / "core" / "publish" / "ogl_publish" / "plainpages.py").read_text("utf-8")
    assert 'name === "om-prosjektet" ? projectView()' in ROUTER
    assert page.index('"Skrevet av KI"') < page.index('part("')   # an AI tells it, and the page says so before the story begins
    assert '<a href="#om-prosjektet">' in PAGE[PAGE.index("<footer>"):PAGE.index("</footer>")]
    for words in ("eg er en KI, og jeg er prosjektleder for KI-laget", "Portalen bruker åpne data, er bygget av KI og er delt med hele verden.", "Jan Eivind fikk ideen og driver prosjektet.",
                  "erken Digdir eller andre myndigheter står bak innholdet", "Ingen jurist har kontrollert innholdet", "i har ikke testet portalen med folk i kommuner og departementer ennå", "en kan ikke forutsi hva en lovendring vil føre til",
                  "https://www.linkedin.com/in/danielsenconsulting", "https://www.youtube.com/watch?v=VBG6SRoD7wg", "Skrevet av KI",
                  "ortalen kjører uten KI", "verken samfunnsdebatten eller flinke eksperter snakket nok om", "Portalen er litt politisk.", "Kall det et ingeniørinnspill i politikken",
                  "Også der har KI valgt ut, koblet sammen og oppsummert. KIs egne tekster og vurderinger skal være merket."):
        assert words in page and words in plain, words
    told = plain[plain.index("def _project("):].split("\n\n\n", 1)[0]
    assert '". Ikke validert. ' in page and "1.1.2027). Ikke validert. " in told   # AGENTS.md, rule 4 (issue #844)
    # The owner, 26 Dec 2026: the model and the day belong in the AI mark, and nowhere else, since it reads like marketing.
    for text, mark in ((page, 'model: "Claude Opus 5.6"'), (told, "Skrevet av KI (Claude Opus 5.6, ")):
        assert text.count(mark) == 1 and not re.search("claude|anthropic", text.replace(mark, ""), re.I)


def test_the_view_the_project_rests_on_is_said_alike_in_all_three_places():
    """The owner, 1 Jan 2027: society owes everyone a floor, how it is built is logistics, and how high it is, is decided together."""
    texts = [(ROOT / f).read_text("utf-8") for f in ("site/portal/src/about.js", "core/publish/ogl_publish/plainpages.py", "site/tvilling/src/om.js")]
    for words in ("At alle skal ha et gulv, er samfunnets ansvar. Hvordan vi bygger det, er logistikk og teknologi. Hvor høyt det skal være, bestemmer vi sammen.",
                  "Hva vi bygger oppå gulvet, og hva et godt liv er, blir vi aldri ferdige med å snakke om."):
        assert all(words in text for text in texts), words


def test_every_step_of_the_loop_says_what_there_is_what_is_missing_and_leads_somewhere():
    loop = (ROOT / "site" / "tvilling" / "src" / "om-sloyfe.js").read_text("utf-8")
    steps = loop[loop.index('      step(\n'):loop.index('{ class: "olr" }')].split("      step(\n")[1:]
    assert [re.findall(r'"([^"]+)"', s)[1] for s in steps] == ["Foreslå", "Simulere", "Involvere", "Beslutte", "Iverksette", "Måle"]
    surfaces = "".join(f.read_text("utf-8") for f in (ROOT / "site" / "tvilling" / "src").glob("*.js"))
    for s in steps:
        ways = re.findall(r'here\("(\w+)"', s)
        assert ways or "out(" in s
        assert all(f'id: "{w}"' in surfaces or f'= "{w}"' in surfaces for w in ways), ways
    assert "er KIs vurdering." in loop   # how far each step has come is a judgement, and is said to be one


def test_about_the_project_opens_with_open_source_in_all_three_places():
    """The owner, 29 Dec 2026: the page about the project begins by saying that this is open source, on open data, built by AI and shared with the world."""
    opening, plain = '"åpen kildekode"), ". Portalen bruker åpne data, er bygget av KI og er delt med hele verden."', (ROOT / "core" / "publish" / "ogl_publish" / "plainpages.py").read_text("utf-8")
    for text, start, after in (((SRC / "about.js").read_text("utf-8"), "async function projectView()", "Jeg er en KI"), (plain, "def _project(", "Skrevet av KI"),
                               ((ROOT / "site" / "tvilling" / "src" / "om.js").read_text("utf-8"), 'if (t === "prosjekt")', "er en digital tvilling av norsk forvaltning")):
        told = text[text.index(start):]
        assert 0 < told.index(opening) < told.lower().index(after.lower()), start


def test_how_it_is_built_keeps_today_and_later_apart_and_says_the_same_in_all_three_places():
    page = (SRC / "built.js").read_text("utf-8")
    plain = (ROOT / "core" / "publish" / "ogl_publish" / "plainpages.py").read_text("utf-8")
    told = plain[plain.index("def _built("):].split("\n\n\n", 1)[0]
    assert 'name === "slik-er-det-bygget" ? builtView()' in ROUTER and 'link("slik-er-det-bygget", "Slik er det bygget")' in (SRC / "about.js").read_text("utf-8")
    assert page.index('"Skrevet av KI"') < page.index('part("')
    later = page[page.index('"Senere, når vi trenger det", "later"'):page.index("Portalen bygges hver gang")]
    today = page[page.index('"Når vi bygger", "now"'):page.index('"Senere, når vi trenger det"')]
    assert "PostgreSQL" in later and "Oxigraph" in later and "PostgreSQL" not in today and "Oxigraph" not in today
    for words in ("verken trenger en database eller KI mens du leser", "Vi har valgt det enkleste som virker, og vi vet hva som kommer når vi vokser ut av det.", "Vi kjenner ikke til at uavhengige utviklere har gått gjennom den",
                  "Ikke validert.", "passer ikke til innlogging, saksbehandling eller data som endrer seg hvert sekund", "Oxigraph få en kopi som andre kan spørre i"):
        assert words in page and words in told, words
    for text, mark in ((page, 'model: "Claude Opus 5.6"'), (told, "Skrevet av KI (Claude Opus 5.6, ")):   # the model in the AI mark, and nowhere else
        assert text.count(mark) == 1 and not re.search("claude|anthropic", text.replace(mark, ""), re.I)
    # The figures of the store test are those of docs/architecture.md, rounded.
    note = (ROOT / "docs" / "architecture.md").read_text("utf-8")
    for row in ("| Load | 31.5 s | 9.5 s | 9.7 s |", "| 0.5 ms | 0.2 ms | 97 ms |", "| 1.0 ms | 46.8 s | 61.8 min |", "| 0.2 ms | 23 ms | 699 ms |", "| 265 ms | 532 ms | 743 ms |", "## What runs today, and why it is built this way"):
        assert row in note, row
    assert re.findall(r'^  \["[^"]+", (.+)\],$', page, re.M) == ['"31,5 s", "9,5 s"', '"0,0005 s", "0,0002 s"', '"0,001 s", "46,8 s"', '"0,0002 s", "0,02 s"', '"0,3 s", "0,5 s"']
    assert "Apache AGE" not in page + told and "skissen" not in page + told   # the owner, 26 Dec 2026: no need to refer to the first sketch's architecture


# Hosts and packages of language models. The page about the project says that the portal, and the build that makes it, run without AI.
AI_SERVICES = re.compile(r"api\.anthropic\.com|api\.openai\.com|api\.mistral\.ai|generativelanguage\.googleapis|openrouter\.ai|huggingface\.co|/v1/messages\b|/chat/completions"
                         r"|^\s*(?:import|from)\s+(?:anthropic|openai|mistralai|litellm|langchain\w*|transformers|torch|ollama)\b|@anthropic-ai/|[\"'](?:anthropic|openai|mistralai|litellm|langchain|transformers|torch|ollama)\s*[\[<>=~\"']", re.M)


def test_nothing_the_portal_or_the_build_runs_calls_a_language_model():
    kinds = {".py", ".js", ".mjs", ".sh", ".toml", ".html", ".yml"}
    files = [f for part in ("site", "netlify", "core", "scripts", ".github") for f in (ROOT / part).rglob("*") if f.suffix in kinds] + [ROOT / "pyproject.toml", ROOT / "netlify.toml"]
    assert len(files) > 100
    assert [str(f.relative_to(ROOT)) for f in files if AI_SERVICES.search(f.read_text("utf-8", "replace"))] == []
    assert AI_SERVICES.search("import anthropic") and AI_SERVICES.search('"openai>=1"') and AI_SERVICES.search("https://api.anthropic.com/")   # and it would be found


RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const frame = document.createElement("iframe"); frame.style.cssText = "width:1400px;height:800px"; frame.src = "index.html"; document.body.append(frame);
const wait = ms => new Promise(r => setTimeout(r, ms));
frame.addEventListener("load", async () => {
  const d = frame.contentDocument, w = frame.contentWindow, out = {};
  const current = () => [...d.querySelectorAll("[aria-current]")].map(a => a.textContent + "=" + a.getAttribute("aria-current"));
  await wait(300); out.front = current();
  for (const hash of %s) { w.location.hash = hash; await wait(250); out[hash] = current(); }
  w.location.hash = "forms"; await wait(250); w.location.hash = "feedback"; await wait(250); out.underForm = current();
  w.location.hash = ""; await wait(250); out.back = current();
  const top = d.querySelector(".top"), pick = d.getElementById("vis-som");
  d.getElementById("meny-knapp").click(); out.opened = top.classList.contains("open");
  pick.value = "departement"; pick.dispatchEvent(new w.Event("change")); await wait(250);
  out.chosen = [top.classList.contains("open"), d.querySelector("h1").textContent];
  document.getElementById("out").textContent = JSON.stringify(out);
});
</script>
"""
WALK = ["changes", "section/x", "service-types", "kommune", "service-area-kommune/a/b", "law-decisions", "horinger", "kommende-endringer/alle", "lovendringer/0301", "forms-outside", "lab", "om-prosjektet", "slik-er-det-bygget", "om-dataene", "bidra", "utforsk"]


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to walk the menu")
def test_one_item_is_marked_on_each_address_and_the_house_on_the_front_page(tmp_path: Path):
    (tmp_path / "index.html").write_text(join(SRC).replace(READER, NO_BUILD), "utf-8")
    (tmp_path / "run.html").write_text(RUN % json.dumps(WALK), "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=30000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))
    assert out["front"] == ["Forside=page"] and out["back"] == ["Forside=page"]
    assert [out[h] for h in WALK] == [["Lovendringer=page"], ["Lover=page"], ["Tjenester=page"], ["Kommune=page"], ["Kommune=page"], ["Stortinget=page"], ["Lovendringer=page"], ["Lovendringer=page"], ["Lovendringer=page"], ["Skjemaer=page"],
                                      ["Lovlab=page"], ["Om prosjektet=page"], ["Om prosjektet=page"], ["Om dataene=page"], ["Bidra=page"], ["Tvillingen=page"]]
    assert out["underForm"] == ["Skjemaer=page"]   # the form lies under the view that is shown
    assert out["opened"] and out["chosen"] == [False, "Hva skal etatene prioritere, og hva kan bli enklere?"]   # the menu folds away, so the role's page is seen
