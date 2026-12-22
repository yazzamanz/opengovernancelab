"""The persona tasks from the reports as a browser battery (issue #405): `scripts/persona_tasks.mjs`.

The battery is run on two small pages made for the test: one where every pass mark's words are met, and one where each is
missed in the way the live portal missed it on 22 Dec 2026. That needs node with Playwright; without it the browser tests
are skipped, and the checks of the script's text still run. Nothing here is a law's text or a real figure.
"""

from __future__ import annotations

import functools
import json
import os
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from test_accessibility_check import NODE, Quiet, needs_browser

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "persona_tasks.mjs"
CODE = SCRIPT.read_text("utf-8")
NOTE = (ROOT / "docs" / "lab" / "2026-12-21-acceptance-tests-from-the-reports.md").read_text("utf-8")

# A page that shows one view per address, as the portal does. VIEWS is {address: html}.
PAGE = """<!doctype html><html lang="nb"><head><meta charset="utf-8"><title>Prøve</title></head><body><main id="view"></main><script>
const VIEWS = %s;
const show = () => { const at = decodeURIComponent(location.hash.slice(1)); document.getElementById("view").innerHTML = VIEWS[at] || '<h1>Det gikk ikke</h1><p role="alert">Ingen visning på ' + at + '</p>'; };
addEventListener("hashchange", show); show();
</script></body></html>"""
PASSING = {
    "kommune": '<h1>Kommune</h1><a href="#kommune/0000">Prøvekommune</a>',
    "kommune/0000": '<h1>Prøvekommune</h1><a href="#duties">Se pliktkandidatene</a>',
    "duties": '<h1>Plikter</h1><a href="#duties-doc/a">Helse- og omsorgstjenesteloven</a>',
    "duties-doc/a": '<h1>Loven</h1><p>Funnet av et program. Ingen er validert av en person.</p><table><tbody><tr><th><a href="#section/a32">§ 3-2 Ansvar</a></th><td><a href="https://lovdata.no/lov/0000-00-00-0/§3-2">Les hos Lovdata</a></td></tr></tbody></table>',
    "section/a32": '<h1>§ 3-2</h1><a href="#service-area/x">Prøveområde</a>',
    "search/section/helse- og omsorgstjenesteloven § 3-2": '<a href="#section/a32">Gå til Helse- og omsorgstjenesteloven § 3-2</a>',
    "search/section/plan- og bygningsloven § 25-1": '<a href="#section/b251">Gå til Plan- og bygningsloven § 25-1</a> Tilsynsplikt',
    "section/b251": "<h1>§ 25-1</h1><p>KOSTRA-tabell 13124, tall for 2024.</p>",
    "search/section/barnevernloven § 4-5": '<div class="cite"><p>Barnevernloven fra 1992 er avløst av en ny lov.</p><a href="#document/c">Barnevernsloven</a></div>',
    "search/section/forvaltningsloven § 28": '<a href="#section/d28">Gå til Forvaltningsloven § 28</a> (LOV-0000) <a href="#section/e28">Gå til Forvaltningsloven § 28</a> (ny)',
    "section/d28": '<h1>§ 28</h1><p>Steder i 135 dokumenter viser til paragrafen.</p><a href="#service-area/x">Prøveområde</a>',
    "service-types": '<h1>Tjenester</h1><a href="#service-type/t">Prøving</a>',
    "service-type/t": '<h1>Prøving</h1><span>Ikke validert</span><p>Begrunnelsen er skrevet av KI.</p>',
}
# Each miss is the one the live portal had when the battery was written.
FAILING = {**PASSING,
    "kommune/0000": "<h1>Prøvekommune</h1><p>Ingen vei videre.</p>",
    "duties-doc/a": '<h1>Loven</h1><p>Funnet av et program. Ingen er validert av en person.</p><table><tbody><tr><th><a href="#section/a32">§ 3-2 Ansvar</a></th></tr></tbody></table>',
    "section/a32": "<h1>§ 3-2</h1>",
    "section/b251": "<h1>§ 25-1</h1><p>Tilsynsplikt.</p>",
    # a hit that holds the word "opphevet", and a document whose name only ends in the new law's name: not the portal's answer
    "search/section/barnevernloven § 4-5": '<p>24 treff</p><p>Forskriften er opphevet.</p><a href="#document/f">Forskrift om politiattest etter barnevernsloven</a>',
    "section/d28": "<h1>§ 28</h1><p>Steder i 135 dokumenter viser til paragrafen.</p>",
    # only the box every page has speaks of KI: the program cannot tell whether a model wrote anything here
    "service-type/t": '<h1>Prøving</h1><div class="takeaway">Til KI-assistenten din</div><span>Ikke validert</span>',
}


def _run(folder: Path, views: dict, *more: str) -> tuple[subprocess.CompletedProcess, dict]:
    folder.mkdir()
    (folder / "index.html").write_text(PAGE % json.dumps(views, ensure_ascii=False), "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([NODE, str(SCRIPT), f"http://127.0.0.1:{server.server_port}/", "--json", str(folder / "out.json"), *more], capture_output=True, text=True, timeout=180, env=os.environ)
    finally:
        server.shutdown()
        server.server_close()
    assert (folder / "out.json").exists(), done.stdout[-1500:] + done.stderr[-1500:]
    return done, {r["id"]: r for r in json.loads((folder / "out.json").read_text("utf-8"))["results"]}


def test_the_battery_has_every_persona_task_of_the_note_with_the_need_it_tests():
    in_note = dict(re.findall(r"\*\*(P-\d) [^*]+\*\* \((R-\d\d(?:, R-\d\d)*)", NOTE))
    in_script = dict(re.findall(r'\{ id: "(P-\d)", who: "[^"]+", asks: "[^"]+", need: "([^"]+)"', CODE))
    assert in_note and in_script == {task: need for task, need in in_note.items()}


def test_the_battery_sends_nothing_and_claims_no_more_than_it_can_see():
    assert ".fill(" not in CODE and ".click(" not in CODE and "submit" not in CODE, "the battery only reads; the note says a sent form opens a public issue"
    assert "r.abort()" in CODE, "a request to another host is stopped"
    assert "a person still has to do the task" in CODE


@needs_browser
def test_a_page_that_meets_every_pass_mark_passes(tmp_path: Path):
    done, out = _run(tmp_path / "passing", PASSING)
    assert done.returncode == 0, done.stdout
    assert {task: r["verdict"] for task, r in out.items()} == {"P-1": "ok", "P-2": "ok", "P-3": "ok", "P-4": "ok", "P-5": "ok"}
    assert "5 of 5 tasks pass, 0 fail, 0 not judged" in done.stdout
    assert all("lovdata.no" not in line for line in done.stderr.splitlines()), "the link to Lovdata is read, never followed"


@needs_browser
def test_each_miss_the_live_portal_had_is_found_and_said_in_words(tmp_path: Path):
    done, out = _run(tmp_path / "failing", FAILING)
    assert done.returncode == 1
    said = {task: [(c["verdict"], c["name"], c["saw"]) for c in r["checks"]] for task, r in out.items()}
    assert {task: r["verdict"] for task, r in out.items()} == {"P-1": "FAIL", "P-2": "FAIL", "P-3": "FAIL", "P-4": "FAIL", "P-5": "not judged"}
    assert ("FAIL", "one kommune's page links to the duty candidates (the list for the law is then opened from #duties, not through that link)", "no link to the duty candidates on #kommune/0000") in said["P-1"]
    assert ("FAIL", "the sections lead on to the law at Lovdata", "no link to lovdata.no on the list or on the section's page") in said["P-1"]
    assert ("ok", "§ 3-2 is on the list", "«§ 3-2 Ansvar»") in said["P-1"], "what holds is still said"
    assert ("FAIL", "the KOSTRA table number is on the section's page", "KOSTRA is not named on the page") in said["P-2"]
    assert said["P-3"][0][0] == "FAIL" and said["P-3"][0][2].startswith("neither in the search's answer to the citation; the page opens with: 24 treff")
    assert ("FAIL", "a section in a sector leads to its service area, where the kommune cost tables are", "helse- og omsorgstjenesteloven § 3-2: no link to a service area") in said["P-4"]
    assert ("ok", "the laws and regulations that refer to forvaltningsloven § 28 are counted on its page", "135 dokumenter viser til paragrafen") in said["P-4"]
    assert ("FAIL", "a section the data ties to no service area says so, or leads to the areas it is tied to", "forvaltningsloven § 28: no link to a service area, and no words that there is none") in said["P-4"]
    assert said["P-5"][0][0] == "not judged" and "cannot tell whether a model wrote" in said["P-5"][0][2]
    assert "0 of 5 tasks pass, 4 fail, 1 not judged" in done.stdout


@needs_browser
def test_a_section_tied_to_no_service_area_passes_when_the_page_says_so_in_plain_words(tmp_path: Path):
    """The pass mark of P-4 as changed on 22 Dec 2026: no cost table is asked of a section the data ties to no service area."""
    views = {**PASSING, "section/d28": "<h1>§ 28</h1><p>Steder i 135 dokumenter viser til paragrafen.</p><p>Paragrafen er ikke koblet til noe tjenesteområde i dataene, så det står ingen kostnadstall her.</p>"}
    done, out = _run(tmp_path / "none", views, "--only", "P-4")
    assert done.returncode == 0 and out["P-4"]["verdict"] == "ok"
    assert out["P-4"]["checks"][-1]["saw"].startswith("«Paragrafen er ikke koblet til noe tjenesteområde i dataene")
    # a link to the list of all service areas is no way to this section's cost: without the words it is a miss
    listed = {**PASSING, "section/d28": '<h1>§ 28</h1><p>Steder i 135 dokumenter viser til paragrafen.</p><a href="#service-areas">Se tjenesteområdene som har tall</a>'}
    done, out = _run(tmp_path / "listed", listed, "--only", "P-4")
    assert done.returncode == 1 and out["P-4"]["verdict"] == "FAIL"


@needs_browser
def test_a_link_to_the_whole_law_passes_and_the_battery_says_which_link_it_was(tmp_path: Path):
    """The pass mark of P-1 as changed on 22 Dec 2026: the section leads on to the law at Lovdata. The battery says whether
    the link stood beside the section, on the list, or on the section's page, so a reader sees what the pass rests on."""
    on_section = {**PASSING, "duties-doc/a": FAILING["duties-doc/a"], "section/a32": '<h1>§ 3-2</h1><a href="#service-area/x">Prøveområde</a><a href="https://lovdata.no/eli/lov/0000/00/00/0">Les hele loven hos Lovdata</a>'}
    done, out = _run(tmp_path / "whole", on_section, "--only", "P-1")
    assert out["P-1"]["verdict"] == "ok"
    assert out["P-1"]["checks"][-1]["saw"] == "the whole law, linked on the section's page: https://lovdata.no/eli/lov/0000/00/00/0"
    own = {**on_section, "section/a32": '<h1>§ 3-2</h1><a href="https://lovdata.no/lov/0000-00-00-0/§3-2">Les paragrafen hos Lovdata</a> <a href="https://lovdata.no/eli/lov/0000/00/00/0">Les hele loven hos Lovdata</a>'}
    done, out = _run(tmp_path / "own", own, "--only", "P-1")
    assert out["P-1"]["checks"][-1]["saw"] == "the section itself, linked on the section's page: https://lovdata.no/lov/0000-00-00-0/§3-2"
    done, out = _run(tmp_path / "beside", PASSING, "--only", "P-1")
    assert out["P-1"]["checks"][-1]["saw"].startswith("beside the section on the list: https://lovdata.no/")
    done, out = _run(tmp_path / "none", {**PASSING, "duties-doc/a": FAILING["duties-doc/a"], "section/a32": "<h1>§ 3-2</h1>"}, "--only", "P-1")
    assert out["P-1"]["verdict"] == "FAIL" and out["P-1"]["checks"][-1]["saw"] == "no link to lovdata.no on the list or on the section's page"
    assert "another host" not in done.stdout, "the link is read and never followed"


@needs_browser
def test_a_number_that_is_no_table_and_words_in_a_search_hit_do_not_pass(tmp_path: Path):
    """QA on PR 406: any five digits near "KOSTRA" passed P-2, and the words of P-3 anywhere in the view."""
    views = {**PASSING, "section/b251": "<h1>§ 25-1</h1><p>KOSTRA: 35700 innbyggere i 2024.</p>",
             "search/section/barnevernloven § 4-5": '<ul class="list"><li>En forskrift der det står at noe er ikke i datagrunnlaget.</li></ul>'}
    done, out = _run(tmp_path / "soft", views, "--only", "P-2,P-3")
    assert {task: r["verdict"] for task, r in out.items()} == {"P-2": "FAIL", "P-3": "FAIL"}
    named = {**PASSING, "section/b251": "<h1>§ 25-1</h1><p>Tilsyn: SSB tabell 14522, tall for 2025.</p>"}
    done, out = _run(tmp_path / "successor", named, "--only", "P-2")
    assert out["P-2"]["verdict"] == "ok", "a successor is a number the page itself gives as a table"


@needs_browser
def test_a_view_that_could_not_be_made_is_not_judged_and_never_a_pass(tmp_path: Path):
    done, out = _run(tmp_path / "broken", {k: v for k, v in PASSING.items() if k != "duties"}, "--only", "P-1")
    assert done.returncode == 1 and out["P-1"]["verdict"] == "not judged"
    assert out["P-1"]["checks"][-1]["saw"].startswith("the view #duties could not be made")


@needs_browser
def test_a_wrong_call_and_an_address_that_does_not_answer_say_so():
    wrong = subprocess.run([NODE, str(SCRIPT), "http://127.0.0.1:1", "--only", "P-9"], capture_output=True, text=True, timeout=60)
    assert wrong.returncode == 2 and "no such task: P-9" in wrong.stderr
    away = subprocess.run([NODE, str(SCRIPT), "http://127.0.0.1:1", "--only", "P-3"], capture_output=True, text=True, timeout=120)
    assert away.returncode == 1 and "P-3 not judged" in away.stdout
