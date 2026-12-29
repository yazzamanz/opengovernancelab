"""Several laws at once in Lovlab: rules that are written alike with different numbers are found, one try covers several laws, and one
pasted answer is shared out on the right sections.

The reckoning runs in node on sentences as they read in the law; the page is used in Chrome on a small exported build. No network."""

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

from test_portal_layout import CHROME, Quiet
from test_publish import LAW, R1, REG, S1, S2, make_build, small_graph

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
FIELD = "law:2001-01-01-1+forskrift:2002-02-02-2+law:1900-01-01-1"   # the last one is not in the build


@pytest.fixture(scope="module")
def told() -> dict:
    if NODE is None and not os.environ.get("CI"):
        pytest.skip("node is needed to run the page's reckoning")
    done = subprocess.run([NODE, str(ROOT / "tests" / "portal_lab_field_run.js")], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_a_number_is_read_as_a_figure_or_a_word_and_a_place_in_the_law_is_no_number(told):
    assert told["numbers"] == [[], ["2", "4,7", "22"], [], ["20"]]


def test_rules_that_are_written_alike_are_found_across_laws_and_a_difference_in_numbers_is_told(told):
    assert told["pairs"] == [["a1", "b1", True, True, ["10"], ["5"]], ["a1", "a2", False, False, ["10"], ["10"]], ["a2", "b1", True, True, ["10"], ["5"]]]


def test_a_rule_that_is_left_behind_is_told_apart_from_one_that_now_agrees(told):
    assert told["left_five"] == [{"at": "b1", "now": ["5"], "agrees": True}, {"at": "a2", "now": ["5"], "agrees": False}]
    assert told["left_other"] == []                                                    # another ledd was changed, not the one that is alike
    assert [x["at"] for x in told["left_gone"]] == ["b1", "a2"] and not any(x["agrees"] for x in told["left_gone"])
    assert [x["at"] for x in told["left_both"]] == ["b1"]                              # what is changed in the same try is not left behind


def test_a_word_is_found_in_every_law_and_two_words_must_stand_in_the_same_ledd(told):
    assert told["find"] == ["a1", "a2", "b1"] and told["find_two"] == ["b2"] and told["find_none"] == []


def test_the_change_is_written_with_one_part_for_each_law(told):
    assert told["one"].startswith("I lov A gjøres følgende endringer:\n\n§ a1 andre ledd skal lyde:") and told["none"] == ""
    assert told["two"].startswith("I\n\nI lov A gjøres") and told["two"].endswith("II\n\nI lov B gjøres følgende endringer:\n\n§ b1 oppheves.")


def test_the_package_has_every_section_the_goal_and_who_wrote_the_try(told):
    assert told["pack"] == {"goal": True, "mark": True, "all": True, "names": ["[K1] A a1", "[K2] A a2", "[K3] B b1", "[K4] B b2"]}


def test_one_answer_is_shared_out_on_several_sections(told):
    good = told["good"]
    assert [f["section"] for f in good["found"]] == ["b1"] and good["held"] == [] and good["missing"] == ["Antall saker"]
    assert [(c["section"], c["ledd"]) for c in good["ideas"][0]["changes"]] == [("a1", ["Nytt første.", "Nytt andre."]), ("b2", [])]


def test_a_quote_that_is_not_there_and_half_a_solution_are_held_outside_with_the_reason(told):
    bad = told["bad"]
    assert bad["found"] == [] and bad["ideas"] == [] and len(bad["held"]) == 8
    why = {h["what"]: h["why"] for h in bad["held"]}
    assert "sitatet står ikke i" in why["Oppdiktet"] and "ikke er i pakken" in why["Ukjent kilde"] and "for kort" in why["Kort"]
    assert "ikke er i pakken" in why["Halvt"] and "mangler ny ordlyd" in why["Uten tekst"] and "to ganger" in why["To ganger"] and "ingen paragraf" in why["Ingenting"]
    assert all(told["wrong"]) and "gjelder én paragraf" in told["wrong"][3]


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    if CHROME is None and not os.environ.get("CI"):
        pytest.skip("Chrome or Chromium is needed to use the page")
    tmp = tmp_path_factory.mktemp("field")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    law = json.loads((tmp / "dist" / "data" / "doc" / "law-2001-01-01-1.json").read_text("utf-8"))
    word = next(w for s in law["sections"] if s["text"] for w in re.findall(r"[^\W\d_]{5,}", s["text"]))
    page = (ROOT / "tests" / "portal_lab_field_run.html").read_text("utf-8").replace("#FIELD", "#lab/felt/" + FIELD.replace(":", "%3A").replace("+", "%2B")).replace('"WORD"', json.dumps(word))
    return in_chrome(tmp, page)


def in_chrome(tmp: Path, page: str) -> dict:
    """The script in `page` on the exported build in tmp/dist, and what it wrote."""
    (tmp / "dist" / "run.html").write_text(page, "utf-8")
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


def test_the_page_opens_with_the_laws_and_names_one_that_is_not_in_the_data(used):
    assert "2 lover og forskrifter samtidig" in used["fresh"] and "Vi fant ikke dette i dataene, så det er ikke med: law:1900-01-01-1" in used["fresh"]
    assert used["wide"] <= 375 and used["wide_after"] <= 375


def test_the_example_says_that_an_ai_picked_the_laws(used):
    assert "KI (Claude Opus 5.6, 26.12.2026) har valgt dem ut. Ikke validert" in used["start"] and "lab/felt" in " ".join(used["home"])


def test_the_examples_own_page_also_names_the_model_and_the_day(used):
    assert "KI (Claude Opus 5.6, 26.12.2026) har valgt ut disse seks. Det kan mangle noen. Ikke validert" in used["example"]


def test_the_page_claims_only_that_the_words_are_alike():
    """The program counts words. It does not know that two rules are about the same thing, or that they ought to be seen together."""
    said = "".join((ROOT / p).read_text("utf-8") for p in ("site/portal/src/lab_field.js", "core/publish/ogl_publish/plainpages.py"))
    assert not [w for w in ("sier nesten det samme", "om det samme", "bør ses sammen") if w in said]
    assert said.count("skrevet nesten likt, med ulike tall") >= 5


def test_a_change_is_followed_and_goes_with_the_package(used):
    assert "1 paragraf er endret" in used["edited"] and "Noe nytt." in used["wording"] and "FORSØKET MITT SÅ LANGT" in used["pack"] and "Noe nytt." in used["pack"]


def test_an_answer_is_shown_as_text_and_marked(used):
    assert used["injected"] == 0 and "<img" in used["ai"] and "Fra din KI" in used["ai"] and "Forslag fra KI" in used["ai"] and "«Oppdiktet.»: sitatet står ikke i" in used["ai"]


def test_an_ai_wording_keeps_its_mark_in_the_try_the_table_and_the_copy_also_after_a_person_changes_it(used):
    assert "Forslag fra KI, <b>Modell</b> 1" in used["tried"] and "Ikke validert" in used["tried"] and "Forslag fra KI" in used["compared"]
    assert "Forslag fra KI, <b>Modell</b> 1" in used["paper"] and "Endringen, foreslått av KI" in used["paper"] and "Et menneske har endret" not in used["paper"]
    assert "Du har endret ordlyden etterpå." in used["after"] and "Et menneske har endret ordlyden etterpå." in used["paper_after"]


def test_the_tries_are_there_when_the_reader_comes_back(used):
    assert used["kept"] == ["Forsøk 1", "Et forslag fra KI"]


@pytest.fixture(scope="module")
def linked(tmp_path_factory) -> dict:
    """§ 2 has two ledd, and a regulation names "andre ledd" of it in its words only. § 1 has fewer ledd in the source than lines in its text."""
    if CHROME is None and not os.environ.get("CI"):
        pytest.skip("Chrome or Chromium is needed to use the page")
    tmp, graph = tmp_path_factory.mktemp("field-links"), small_graph()
    next(n for n in graph["nodes"] if n["id"] == f"paragraph:{R1}:1")["text"] = "Kommunen samordner opptak til barnehager etter prøveloven § 2 andre ledd."
    next(e for e in graph["edges"] if e["id"] == "edge:HENVISER_TIL:2").update(to=S2, evidence="lov/2001-01-01-1/§2")
    graph["nodes"] += [{"id": f"paragraph:{S2}:{n}", "type": "paragraph", "kind": "ledd", "section_id": S2, "ordinal": n, "text": words} for n, words in ((1, "Loven gjelder barnehager."), (2, "Den gjelder også skoler."))]
    export(load(make_build(tmp, graph).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    page = (ROOT / "tests" / "portal_lab_field_links_run.html").read_text("utf-8").replace("#FIELD", "#lab/felt/" + f"{LAW}+{REG}".replace(":", "%3A").replace("+", "%2B"))
    return in_chrome(tmp, page.replace("DOCS.join", json.dumps([LAW, REG]) + ".join").replace("SECTIONS", json.dumps([S1, S2])))


NOT_COUNTED = "Vi kan ikke telle leddene i Prøveloven § 1 sikkert."


def test_the_copy_counts_the_links_that_may_be_affected_and_are_not_listed(linked):
    assert "6 koblinger kan være berørt og er ikke listet her." in linked["paper"] and "Ingen funnet." not in linked["paper"]


def test_ledd_that_are_not_counted_for_sure_are_said_on_the_page_and_in_both_copies(linked):
    assert all(NOT_COUNTED in linked[place] for place in ("effects", "above", "paper", "pack"))
    assert NOT_COUNTED not in linked["wording"]                                         # on the page it stands on its own line above the box, not in it
    assert "telle leddene i Prøveloven § 2 " not in linked["effects"] and linked["wide"] <= 375


def test_a_reference_that_names_the_ledd_in_words_only_is_judged(linked):
    assert "1 kobling må rettes" in linked["effects"] and "Viser til andre ledd, som er borte i forsøket." in linked["paper"]
    assert "Laben har ikke lest alle tekstene" not in linked["paper"]


def test_the_amending_text_names_the_law_by_its_own_number_and_never_writes_nr_0(told):
    fvl, bare, kommune, regulation, bad_date, other = told["named"]
    assert fvl == bare == {"formal": "lov 10. februar 1967 (forvaltningsloven)", "numbered": False, "dated": True}   # the packs give it no number
    assert kommune == {"formal": "lov 22. juni 2018 nr. 83 (kommuneloven)", "numbered": True, "dated": True}
    assert regulation["formal"] == "forskrift 15. desember 2006 nr. 1456 (byggesaksforskriften)" and regulation["numbered"]
    assert bad_date == {"formal": "Rar", "numbered": False, "dated": False} and other["formal"] == "Annet"
    assert told["amended_named"][0].startswith("I lov 10. februar 1967 (forvaltningsloven) gjøres følgende endringer:")
    assert told["amended_named"][2].startswith("I lov 22. juni 2018 nr. 83 (kommuneloven) gjøres følgende endringer:")
    assert not any(re.search(r"nr\. ?0\b", text) for text in told["amended_named"])
    assert "Vi har ikke lovnummeret til lov 10. februar 1967 (forvaltningsloven)" in told["no_number_note"] and "nr. 0" not in told["no_number_note"]


def test_lovlab_builds_the_law_name_from_the_model_and_nowhere_else():
    page = (ROOT / "site" / "portal" / "src" / "lab_field.js").read_text(encoding="utf-8")
    assert "F.lawName(id, name)" in page and not re.search(r'" nr\. " \+ Number\(', page)
