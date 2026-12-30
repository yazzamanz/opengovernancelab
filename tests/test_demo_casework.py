"""The demos of whole cases (site/portal/demo/saksbehandling and the five beside it): every way through a case holds together, and every quote from Lovdata stands in its packs."""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import tarfile
from pathlib import Path
from urllib.parse import unquote

import pytest

from test_accessibility_check import CHROME, NO_BUILD, READER, SRC, join
from test_rundskriv_comments_portal import NODE, needs_node

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "site/portal/demo"
SHARED = DEMO / "saksbehandling"
SERVICES = sorted(p for p in DEMO.iterdir() if (p / "index.html").is_file() and "../saksbehandling/engine.js" in (p / "index.html").read_text("utf-8"))
PACKS = [Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2"), Path(os.environ.get("NLOD_FORSKRIFT_PACK") or "/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")]
KINDS = {"lov", "forskrift", "praksis", "valg"}   # an act, a regulation, an authority's guidance, our own choice
OWN_ADDRESS = re.compile(r"https://lovdata\.no/(?:lov|forskrift)/(\d{4})-(\d{2})-(\d{2})-(\d+)/§")
each_service = pytest.mark.parametrize("folder", SERVICES, ids=lambda p: p.name)


def walked(folder: Path) -> dict:
    done = subprocess.run([NODE, str(ROOT / "tests/demo_casework_run.mjs"), str(folder)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def flat(text: str) -> str:
    """Without any space: the packs break a line between points, and a quote does not."""
    return re.sub(r"\s+", "", text)


def test_the_overview_and_the_menu_have_every_service():
    assert len(SERVICES) == 5
    names = {p.name for p in SERVICES}
    assert set(re.findall(r'src="\.\./([a-z-]+)/engine\.js"', (SHARED / "index.html").read_text("utf-8"))) == names
    menu = re.search(r"const ALL = (\[\[.*?\]\]);", (SHARED / "app.js").read_text("utf-8"))
    assert {slug for slug, _ in json.loads(menu[1])} == names


@pytest.mark.parametrize("folder", [SHARED, *SERVICES], ids=lambda p: p.name)
def test_every_page_says_who_did_not_make_it_and_where_to_report_an_error(folder: Path):
    page = (folder / "index.html").read_text("utf-8")
    band = page[page.index('<aside class="demo-band"'):page.index("</aside>")]   # a landmark of its own (issue #1046)
    assert "laget av KI" in band and re.search(r"ikke av [^.]*(Nav|UDI|kommune)", band) and "Ingenting sendes" in band
    assert f'href="../../#feedback/demo/{folder.name}"' in band
    assert "Skrevet av KI (Claude Opus 5.6)" in page and "Ikke validert" in page


def test_every_analysis_point_on_the_overview_has_its_source_or_counts_the_cases_above():
    code = (SHARED / "app.js").read_text("utf-8")
    part = code[code.index("<h3>Analyse: tre ting"):code.index("<h3>Forslag: tre veier")]
    points = re.findall(r"<li>(.+?)</li>", part, re.S)
    assert len(points) == 3 and all("${L(" in point or "${all.length}" in point for point in points)


@needs_node
@each_service
def test_every_way_through_a_case_gives_a_whole_letter_and_rules_that_exist(folder: Path):
    assert walked(folder)["faults"] == []


@needs_node
@each_service
def test_every_rule_has_its_source_or_says_that_it_is_our_choice(folder: Path):
    for rule in walked(folder)["rules"]:
        assert rule["kind"] in KINDS and rule["title"] and rule["says"], rule["id"]
        if rule["kind"] != "valg":
            assert rule["quote"] and rule["ref"] and rule["url"].startswith("https://"), rule["id"]


@needs_node
def test_every_quote_from_lovdata_stands_in_the_packs():
    if not all(p.exists() for p in PACKS):
        pytest.skip("Lovdata's packs are not here")
    quoted: dict[str, list[tuple[str, str]]] = {}
    for folder in SERVICES:
        for rule in walked(folder)["rules"]:
            if at := OWN_ADDRESS.match(rule.get("url") or ""):
                year, month, day, number = at.groups()
                quoted.setdefault(f"{year}{month}{day}-{int(number)}", []).extend((f"{folder.name} {rule['id']}", flat(part)) for part in rule["quote"].split(" […] "))
    texts: dict[str, str] = {}
    for pack in PACKS:
        with tarfile.open(pack) as opened:
            for member in opened:
                if (at := re.search(r"(\d{8})-0*(\d+)\.xml$", member.name)) and (name := f"{at[1]}-{at[2]}") in quoted:
                    raw = opened.extractfile(member).read().decode("utf-8")
                    texts[name] = texts.get(name, "") + flat(html.unescape(re.sub(r"<[^>]+>", "", raw)))
    assert sum(map(len, quoted.values())) > 80
    assert [(where, words) for name, parts in quoted.items() for where, words in parts if words not in texts.get(name, "")] == []


@needs_node
def test_the_rates_for_2027_are_the_circulars_and_have_a_link_to_it():
    """QA on #1422: the rule named the rates for 2027 and linked only to the page that is quoted for 2026."""
    rows = [json.loads(line) for line in (ROOT / "core/publish/sources/ministry_circulars.jsonl").read_text("utf-8").splitlines()]
    circular = next(r for r in rows if r["rundskriv"] == "a-1-2026" and r["section_number"] == "18")
    rates = [tuple(int(re.sub(r"\s", "", n)) for n in pair) for pair in re.findall(r": kr (\d[\d\s]*?) \(kr (\d[\d\s]*?)\)", circular["comment"])]
    rule = next(r for r in walked(DEMO / "sosialhjelp")["rules"] if r["id"] == "R12")
    said = re.sub(r"(?<=\d)\s(?=\d{3})", "", rule["says"].split("Fra 1. januar 2027")[1])
    assert len(rates) == 6 and all(str(new) in said for new, _ in rates) and rule["also"]["url"] == circular["page_url"]
    source = (DEMO / "sosialhjelp/engine.js").read_text("utf-8")   # the made-up cases are from December 2026 and reckon with that year's
    assert [int(n) for n in re.findall(r": (\d{4,5})\b", re.search(r"const RATE = \{(.+?)\}", source)[1])] == [old for _, old in rates]
    assert "2026 og 2027" in rule["title"] and "r.also.url" in (SHARED / "app.js").read_text("utf-8")


FORM = """<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const out = {}, tries = ["demo/skoleskyss/r-ROAD", "demo/dagpenger", "demo/x%22y/r-ROAD", "demo/skoleskyss/%3Cb%3E"];
const seen = w => { const d = w.document, form = d.getElementById("feedback-form"); return { text: form.elements.message.value, kind: form.elements.kind.value, source: !form.elements.source.disabled, file: d.querySelector("#feedback-file a").getAttribute("href"), focus: d.activeElement.id }; };
const next = () => {
  const hash = tries.shift();
  if (!hash) { document.getElementById("out").textContent = encodeURIComponent(JSON.stringify(out)); return; }
  const frame = document.createElement("iframe"); frame.style.cssText = "width:375px;height:800px"; frame.src = "index.html?" + tries.length + "#feedback/" + hash; document.body.append(frame);
  frame.addEventListener("load", () => setTimeout(() => {
    const w = frame.contentWindow, box = w.document.getElementById("feedback-message"); out[hash] = seen(w);
    if (tries.length) { next(); return; }
    box.value = "Leserens egne ord"; w.location.hash = "feedback/demo/dagpenger"; setTimeout(() => { out.begun = seen(w); next(); }, 300);
  }, 500));
};
next();
</script>"""


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")
def test_a_link_from_a_demo_opens_the_form_about_that_place_and_asks_for_a_source(tmp_path: Path):
    (tmp_path / "index.html").write_text(join(SRC).replace(READER, NO_BUILD), "utf-8")
    (tmp_path / "run.html").write_text(FORM, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(unquote(found[1]))
    rule = out["demo/skoleskyss/r-ROAD"]
    assert rule["text"] == "Demoen «skoleskyss», regelen ROAD: " and rule["kind"] == "feil" and rule["source"] and rule["focus"] == "feedback-message"
    assert "template=feil.yml" in rule["file"] and unquote(rule["file"]).endswith("demo/skoleskyss/#r-ROAD")
    assert out["demo/dagpenger"]["text"] == "Demoen «dagpenger»: "
    assert out["demo/x%22y/r-ROAD"]["text"] == ""   # not the shape of a demo's name: nothing of it is put in the form
    assert out["demo/skoleskyss/%3Cb%3E"]["text"] == "Demoen «skoleskyss»: "
    assert out["begun"]["text"] == "Leserens egne ord"
