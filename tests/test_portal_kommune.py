"""The kommune page: the choice first and remembered, the accounts as a table, and a field that finds a service (issue #303).

A small build is exported and used in Chrome (``portal_kommune_run.html``); what a reader's words find is run in node. No network.
"""

from __future__ import annotations

import functools
import html
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_kommune_brief import held, with_briefs
from test_portal_layout import CHROME, Quiet
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "site" / "portal" / "src" / "lab.js"
needs_chrome = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to use the page")


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("kommune")
    export(load(with_briefs(tmp, held()).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_kommune_run.html", tmp / "dist" / "run.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}",
                               "--virtual-time-budget=60000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out["error"]
    return out


@needs_chrome
def test_the_choice_of_kommune_stands_first_and_the_groups_are_folded(used: dict):
    start = used["start"]
    assert start["first"] and start["names"] == ["Alstahaug", "Oslo"] and start["h1"].startswith("Hva må en kommune levere")
    assert start["hash"] == "#kommune" and not start["banner"]   # no role is chosen, so no role's banner
    assert start["groups"] == [{"head": "Prøving (1)", "open": False, "shown": ["Prøving for barn"]}, {"head": "Andre tjenester (1)", "open": False, "shown": ["Eldre prøving"]}]


@needs_chrome
def test_the_tile_for_the_services_is_in_plain_words_and_still_says_it_is_a_draft(used: dict):
    """The owner's rule: no project jargon. "Lest ut av" says how the list was made, and "pålegger" claims more than an
    unvalidated list can carry (AGENTS.md rule 5)."""
    (tile,) = [t for t in used["start"]["tiles"] if t.startswith("Tjenester")]
    assert tile.startswith("Tjenester knyttet til lovene") and "utkast, ikke validert" in tile
    assert "lest ut av" not in tile.lower() and "pålegger" not in tile.lower()


@needs_chrome
def test_a_kommune_is_found_by_the_start_of_its_name_and_an_unknown_name_is_said(used: dict):
    assert used["unknown"] == "Fant ikke én kommune med det navnet. Velg et navn fra listen."
    assert used["oslo"]["hash"] == "#kommune/0301"


@needs_chrome
def test_an_unknown_number_says_so_and_shows_no_figures(used: dict):
    found = used["notFound"]
    assert found["h1"] == "Vi fant ingen kommune med nummer 9999" and found["choose"] and found["tables"] == 0
    assert "tjenester prosjektet har" not in found["text"]
    # the field and its button work on this page too, and do not only load it again
    assert found["says"] == "Fant ikke én kommune med det navnet. Velg et navn fra listen." and found["then"] == "#kommune/1820"


@needs_chrome
def test_the_accounts_are_one_table_with_a_row_for_each_line_and_a_dash_for_what_is_not_given(used: dict):
    assert used["together"]["heads"] == ["Tjenesteområde", "Netto", "Brukere", "Se mer"] and len(used["together"]["rows"]) == 2


@needs_chrome
def test_a_kommunes_own_page_sets_cost_people_and_the_laws_marks_side_by_side(used: dict):
    oslo = used["oslo"]
    assert oslo["sections"][1:9] == ["Vær oppmerksom på", "Hvor godt rustet er dere i dag?", "Tjenesteområdene", "Holder dere byggene i stand?", "Samme framtid", "Årene framover", "Høringer som kan angå alle kommuner", "Endringer i paragrafer som tjenestene bygger på"] and oslo["sections"][-1] == "Dette vet siden ikke"
    assert oslo["heads"] == ["Tjenesteområde", "Netto utgift", "Aldersgruppen", "Mulige plikter", "Rapportering", "Tilsyn og sanksjon", "Endret"]
    (row,) = oslo["rows"]   # the area's two lines of cost are one figure, and the link leads to the parts
    assert row[1] == "0,9 mill. kr29,4 % av kommunens netto" and row[2] == "1–5 år: 45 nå, 54 i 2030, 45 i 2040"
    assert oslo["links"][0] == "#service-area-kommune/service_area%3Aproving/0301" and oslo["links"][1:] == [f"#krav/service_area%3Aproving/{part}/0301" for part in ("plikter", "rapportering", "tilsyn")]
    assert oslo["folded"]


@needs_chrome
def test_the_economy_stands_beside_the_countrys_and_a_missing_year_is_said(used: dict):
    assert used["oslo"]["economy"][0].startswith("Går driften i pluss?Nei, minus i 2025") and "Netto driftsresultat −0,4 % (2025). Landet: 2,3 %." in used["oslo"]["economy"][0]
    assert "Disposisjonsfond 6,1 %" in used["other"]["economy"][1]
    assert used["oslo"]["noWay"] == "SSB mangler tall for å tegne veien videre for Oslo." and "Driften gikk i minus" in used["oslo"]["warned"][0]   # this small build has no such services, and the accounts still warn
    assert "SSB har ikke tall for Alstahaug i 2024" in used["other"]["gap"] and "0,0 %" not in used["other"]["gap"]


@needs_chrome
def test_the_years_ahead_give_people_with_the_range_and_the_projects_own_sum(used: dict):
    people, money = used["oslo"]["tables"]
    assert people[0] == ["Alle", "900", "901899–903", "902898–904"] and [r[0] for r in people] == ["Alle", "1–5 år", "80 år og eldre"]
    assert money == [["Prøving, med lokaler", "0,9", "+0,2", "0,0"]]   # one line has an age group, so there is no sum row


@needs_chrome
def test_the_kommune_the_reader_chose_is_kept_and_a_link_to_another_does_not_replace_it(used: dict):
    assert used["remembered"] == "#kommune/0301"   # opened from the menu, with no kommune in the address
    assert used["other"]["kept"] == "0301" and used["stillMine"] == "0301"
    assert used["other"]["note"].startswith("Du ser på Alstahaug. Din kommune er Oslo.") and used["open"] == "Åpne Oslo"
    assert used["forgotten"] == [None, None, None]


@needs_chrome
def test_the_first_choice_is_said_to_be_kept_and_a_look_at_a_neighbour_is_only_a_look(used: dict):
    assert "Oslo er lagret som din kommune i denne nettleseren." in used["saved"]
    assert used["other"]["kept"] == "0301"   # Alstahaug was picked in the field for changing kommune, and Oslo is still the reader's own


@needs_chrome
def test_the_note_is_the_figures_with_their_limits_and_not_the_controls(used: dict):
    note = used["note"]
    assert "Netto driftsresultat" in note and "[Ikke validert]" in note and "Dette vet siden ikke" in note and "Kilde: Lovgraf Norge" in note
    for control in ("Bytt kommune", "Posisjonen brukes", "Alle kommuner samlet", "er lagret som din", "Se årene bak", "Alle tjenestene og paragrafene bak"):
        assert control not in note, control


@needs_chrome
def test_an_area_can_be_followed_and_the_page_says_that_no_notice_is_sent(used: dict):
    assert used["follow"]["pressed"] == "true" and json.loads(used["follow"]["kept"]) == ["service_area:proving"] and "du får ikke varsel" in used["follow"]["says"]
    assert used["other"]["filter"] in (False, None)   # following orders the areas; it never hides a change by itself
    assert used["other"]["followed"]   # the areas followed are the reader's, whichever kommune is shown


@needs_chrome
def test_what_the_laws_behind_an_area_ask_for_is_one_page(used: dict):
    assert used["demands"]["h2"] and {h.split(" (")[0] for h in used["demands"]["h3"]} == {"Rapportering og dokumentasjon", "Tilsyn, pålegg og sanksjon"} and used["demands"]["duties"]


@needs_chrome
def test_the_field_opens_the_groups_with_a_hit_and_says_when_there_is_none(used: dict):
    assert used["byName"] == {"groups": [{"head": "Andre tjenester (1)", "open": True, "shown": ["Eldre prøving"]}], "says": "1 av 2 tjenester"}
    assert [g["shown"] for g in used["bySection"]] == [["Prøving for barn"]]
    assert used["none"] == {"groups": [], "says": "0 av 2 tjenester", "link": "#search/section/romferd"}
    assert used["emptied"] == used["start"]["groups"]


@needs_chrome
def test_the_banner_is_the_kommuneleders_own(used: dict):
    assert used["banner"] == "Kommuneleder · din kommune"


@needs_chrome
def test_the_roles_are_buttons_on_the_start_page_and_the_same_choice_as_in_the_header(used: dict):
    """The owner did not find the roles on a phone, where "Vis som" lies behind "Meny" (22 Dec 2026)."""
    roles = used["roles"]
    assert roles["names"] == ["Alle", "Kommuneleder", "Folkevalgt", "Departementsleder", "Utreder", "Høringsinstans", "Stortingsrådgiver", "Næringsrådgiver", "Kommunejurist", "Skjemaeier"] and roles["before"]
    assert roles["start"]["pressed"] == ["Alle"] and roles["start"]["header"] == "" and roles["start"]["banner"] is None
    assert roles["chosen"] == {"pressed": ["Kommuneleder"], "header": "kommuneleder", "focus": "rolle-kommuneleder", "banner": "Kommuneleder · arbeidsflate"}


@needs_chrome
def test_an_areas_kommuner_are_the_shared_table_ordered_by_name(used: dict):
    area = used["area"]
    assert area["heads"][:3] == ["Kommune", "Netto", "Andel av netto driftsutgifter"] and [r[0] for r in area["rows"]] == ["Alstahaug", "Oslo"]
    assert area["rows"][0][3:5] == ["–", "–"] and area["rows"][1][3] == "30"   # SSB gives no users for Alstahaug, and that is not a zero
    assert area["link"] == "#service-area-kommune/service_area%3Aproving/1820"


BASIS = {"in_build": 1, "document_short_title": "Barnevernsloven – bvl.", "document_title": "Lov om barnevern"}
CARE = {"label": "Barneverntjeneste", "recipients": "Barn under 18 år", "area_label": "Barnevern",
        "legal_basis": [{**BASIS, "section_number": "1-6"}, {**BASIS, "section_number": "15-2"}, {"in_build": 1, "document_title": "Lov om noe annet", "document_short_title": None, "section_number": "16"}]}


@needs_node
def test_words_find_a_service_by_its_name_or_by_one_section_it_is_read_from(tmp_path: Path):
    source = LAB.read_text("utf-8")
    helpers = source[source.index("function serviceFinds"):source.index("// Without a code the page opens")]
    asked = {"barnevern": True, "barn 18": True, "barnevernsloven § 1-6": True, "bvl. § 15-2": True, "barnevernsloven § 15": True, "§ 1": True,
             "barnevernsloven § 16": False, "§ 5": False, "barnevernsloven 1-5": False, "barnehage": False, "": True}
    kommuner = [{"code": "1", "name": "Os"}, {"code": "2", "name": "Oslo"}, {"code": "3", "name": "Osen"}, {"code": "4", "name": "Våler (Østfold)"}, {"code": "5", "name": "Våler (Innlandet)"}]
    named = {"os": "1", "OSLO ": "2", "ose": "3", "o": None, "våler": None, "våler (ø": "4", "": None}
    script = (f"{helpers}\nconst t = {json.dumps(CARE)}, k = {json.dumps(kommuner)};\n"
              f"process.stdout.write(JSON.stringify([{json.dumps(list(asked))}.map(w => serviceFinds(t, w)), {json.dumps(list(named))}.map(w => (kommuneNamed(k, w) || {{ code: null }}).code)]));")
    (tmp_path / "run.js").write_text(script, "utf-8")
    done = subprocess.run([shutil.which("node"), str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    found, codes = json.loads(done.stdout)
    assert dict(zip(asked, found)) == asked and dict(zip(named, codes)) == named


@needs_node
def test_a_place_gives_its_kommune_and_the_neighbours_when_it_is_near_a_boundary(tmp_path: Path):
    source = (LAB.parent / "kommune.js").read_text("utf-8")
    helper = source[source.index("function kommunerAt"):source.index("const BORDER_MARGIN")]
    # two squares side by side at 60 degrees north, meeting at 10 degrees east; the second has a hole that is the third
    borders = {"0001": [[90000, 600000, 100000, 600000, 100000, 610000, 90000, 610000]], "0002": [[100000, 600000, 110000, 600000, 110000, 610000, 100000, 610000], [104000, 604000, 106000, 604000, 106000, 606000, 104000, 606000]],
               "0003": [[104000, 604000, 106000, 604000, 106000, 606000, 104000, 606000]]}
    asked = [([60.5, 9.5], ["0001"]), ([60.5, 10.2], ["0002"]), ([60.5, 10.5], ["0003"]), ([60.5, 10.002], ["0002", "0001"]), ([60.5, 9.998], ["0001", "0002"]), ([55.0, 10.0], [])]
    script = f"{helper}\nconst b = {json.dumps(borders)};\nprocess.stdout.write(JSON.stringify({json.dumps([p for p, _ in asked])}.map(p => kommunerAt(b, p[0], p[1], 300))));"
    (tmp_path / "run.js").write_text(script, "utf-8")
    done = subprocess.run([shutil.which("node"), str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    assert json.loads(done.stdout) == [codes for _, codes in asked]


@needs_node
def test_any_official_name_finds_a_kommune_and_a_shared_name_gives_a_choice(tmp_path: Path):
    source = (LAB).read_text("utf-8")
    helper = source[source.index("function kommunerNamed"):source.index("// Without a code the page opens")]
    known = [{"code": "5612", "name": "Guovdageaidnu - Kautokeino"}, {"code": "3114", "name": "Våler (Østfold)"}, {"code": "3419", "name": "Våler (Innlandet)"}, {"code": "0301", "name": "Oslo - Oslove"}]
    script = f"{helper}\nconst k = {json.dumps(known)};\nprocess.stdout.write(JSON.stringify(['kautokeino', 'våler', 'oslo', 'x', ''].map(n => [kommunerNamed(k, n).map(x => x.code), (kommuneNamed(k, n) || {{}}).code || null])));"
    (tmp_path / "run.js").write_text(script, "utf-8")
    done = subprocess.run([shutil.which("node"), str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    assert json.loads(done.stdout) == [[["5612"], "5612"], [["3114", "3419"], None], [["0301"], "0301"], [[], None], [[], None]]


def test_the_place_is_never_sent_kept_or_asked_for_when_the_page_opens():
    source = (LAB.parent / "kommune.js").read_text("utf-8")
    assert source.count("getCurrentPosition") == 1 and "watchPosition" not in source
    assert set(re.findall(r"https?://[^/\"]+", source)) == {"https://kartkatalog.geonorge.no", "https://www.ssb.no", "https://rif.no"}   # links to the dataset, the tables and a report; nothing is asked there
    assert set(re.findall(r'fetch\("([^"]+)"', source)) == {"data/kommunegrenser.json"}
    assert not re.search(r"keep\.set\([^)]*(coords|latitude|longitude)", source)


def test_a_lower_figure_is_never_called_a_saving_and_nothing_is_ranked():
    view = LAB.read_text("utf-8")
    view = view[view.index("async function kommuneView"):].lower() + (LAB.parent / "kommune.js").read_text("utf-8").lower().replace("ikke en innsparing noen har funnet", "")
    for word in ("innspar", "besparelse", "billigst", "dyrest", "rangert"):
        assert word not in view


@needs_chrome
def test_a_dead_source_is_no_link_and_is_said_to_be_dead(used: dict):
    dead = used["deadSource"]
    assert dead["links"] == 0 and "Lenken svarte 404 da vi sjekket den 22.12.2026." in dead["said"]
    assert dead["marks"] and all("Lenken svarte 404" in title for title in dead["marks"])


@needs_chrome
def test_the_short_note_keeps_who_wrote_it_what_kind_it_is_and_the_source(used: dict):
    lines = [line for line in used["shortNote"].split("\n") if line.startswith("- ")]
    assert lines[0].startswith("- Oppsummert av KI, Prøvemodell 1, 22.12.2026. [Ikke validert]")
    said, decisions = [line for line in lines if "(Kilde: " in line], [line for line in lines if "Dette må dere ta stilling til" in line]
    assert len(said) == 3 and all(re.match(r"- \[(Gjengitt av KI|Analyse fra KI|Forslag fra KI)\] ", line) for line in said + decisions)
    assert decisions == ["- [Forslag fra KI] Dette må dere ta stilling til: Skal bygget bygges nå? (2027)"] and not re.search(r"\[\d+\]", used["shortNote"])


@needs_chrome
def test_what_ai_wrote_stands_first_says_so_and_leads_to_its_sources(used: dict):
    ki = used["ki"]
    assert ki["head"] == "Oppsummert av KI Prøvemodell 1, 22.12.2026 Ikke validert" and ki["foot"].endswith("Ikke validert.") and ki["first"]
    assert ki["kinds"] == ["Gjengitt av KI", "Analyse fra KI"] and ki["options"] == ["Forslag fra KI Økonomi: Vent [2]", "Forslag fra KI Omsorg: Bygg [1]"]
    figure = ki["links"][0]   # opens on the one figure at SSB, not on the front of its table (issue #582)
    assert figure.startswith("https://data.ssb.no/api/pxwebapi/v2/tables/14746/data?") and "=0301&" in figure and figure.endswith("=2040")
    assert ki["links"][1] == "https://example.no/budsjett" and not ki["unlinked"] and ki["buttons"] == 0
    assert ki["folds"] == ["Skal bygget bygges nå?2027", "Nytt kommunestyre13. september 2027 · vedtatt", "Bygget kommer før de eldre", "Dette er KI usikker på", "Kildene (6)"]
    # what each claim rests on: one press away in the summary, open inside a part the reader has unfolded (issue #583)
    assert ki["grounds"][0].startswith("Se grunnlaget (2)") and "Står i kilden: Innbyggere 80 år og eldre i 2026: 90. Se tallet hos SSB." in ki["grounds"][0] and not ki["firstOpen"]
    assert re.match("Gjengitt av KI|Står i kilden|Regnet ut av oss", ki["inside"])
    assert "[Gjengitt av KI] Det er 90 innbyggere over 80 år" in used["note"] and "[Forslag fra KI]" in used["note"] and "Oppsummert av KI (Prøvemodell 1, 2026-12-22)" in used["note"]
    assert used["other"]["ki"] is False   # Alstahaug has no brief, and the page says what is missing instead


@needs_chrome
def test_the_short_note_of_a_kommune_without_a_summary_holds_its_own_figures_and_not_the_hearings(used: dict):
    assert not used["other"]["ki"]
    assert "Høringer som kan angå alle kommuner" in used["otherNote"] and "Høringer som kan angå alle kommuner" not in used["otherShort"]
    assert "## Hvor godt rustet er dere i dag?" in used["otherShort"]


@needs_chrome
def test_a_kommunes_own_sections_stand_before_the_hearings_that_are_the_same_for_all(used: dict):
    heads = used["other"]["sections"]
    at = heads.index("Høringer som kan angå alle kommuner")
    assert not used["other"]["ki"] and {"Vær oppmerksom på", "Hvor godt rustet er dere i dag?", "Tjenesteområdene", "Samme framtid"} <= set(heads[:at])


@needs_chrome
def test_nothing_about_the_hearings_stands_above_the_kommunes_own_picture(used: dict):
    day = used["openDay"]
    assert day["hearings"].startswith("Høringer som kan angå alle kommuner") and "1 høring med åpen frist" in day["hearings"] and day["button"] == "Høringer (1)"
    assert "Alstahaug" in day["above"] and not re.search(r"\d+ høring|Se høringene|kan angå", day["above"])   # the line of sources names the feed


@needs_node
def test_a_kommune_without_a_summary_says_so_first_and_leads_on():
    """Most kommuner have no summary from AI (issue #635). One line says so, and a request that failed is not told as that."""
    line = render('((name, code) => { const workbench = { address: c => "arbeidsbenk/" + c }; return eval("(" + noSummary.toString() + ")")(name, code); })', {"__args": ["Prøvestad", "9999"]})
    assert text(line) == "Siden har ikke en oppsummering fra KI for Prøvestad nå. Du kan se hvordan det står til i alle kommuner eller lage en sak med tallene for kommunen."
    assert [a["attrs"]["href"] for a in find(line, "a")] == ["#landet", "#arbeidsbenk/9999"]
    held_back = render('((name, code) => { const workbench = { address: c => "arbeidsbenk/" + c }; return eval("(" + noSummary.toString() + ")")(name, code); })', {"__args": ["Prøvestad", "5026"]})
    assert "nå. Vi fikk ikke lest kommunestyrets eget vedtak om budsjettet for 2027. Du kan" in text(held_back)
    view = LAB.read_text("utf-8")
    assert "said || (whole ? noSummary(chosen.name, chosen.code) : null)" in view and view.index("said || (whole") < view.index("decisionsFor(sheets, chosen.code")


def test_no_kommune_has_both_a_summary_and_the_line_that_says_why_it_has_none():   # issue #635: the list is kept by hand
    root = Path(__file__).resolve().parents[1]
    listed = json.loads(re.search(r"const COUNCIL_UNREAD = (\[[^\]]*\]);", (root / "site/portal/src/kommune.js").read_text("utf-8"))[1])
    drafts = map(json.loads, (root / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines())
    assert len(set(listed)) == len(listed) and not set(listed) & {d["region_code"] for d in drafts if d["kind"] == "kommune_brief"}
