"""The window of a form names every legal basis and writes its deadlines in words (issue #1306).

A basis whose document is not in the build stood as an empty row or a bare section number, though the register's own name for it, the address its code
gives at Lovdata and what an act says of a repeal are all in ``form_links.json``. A deadline stood as the register's code, "03-01", which a Norwegian
reads as 3 January; it is 1 March. The rows below are the register's own, as ``data/form_links.json`` had them on 30 December 2026.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish import english
from ogl_publish.tvilling import marks
from ogl_publish.tvilling.common import Source
from ogl_publish.tvilling.lists import _forms

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
FORM = "service:brreg:SKD"
WORDS = "(2) Fra den tid loven trer i kraft, oppheves lov 7. desember 1956 nr. 1 om tilsynet med finansforetak mv."
REPEAL = {"act_id": "law:2024-06-21-41", "act_in_build": True, "act_in_force_on": "2025-04-01", "act_short_title": "Finanstilsynsloven", "act_title": "Lov om Finanstilsynet (finanstilsynsloven)",
          "lovdata_url": "https://lovdata.no/lov/2024-06-21-41/§7-1", "review_status": "unreviewed", "section_id": "section:2024-06-21-41:kapittel-7-paragraf-1", "section_number": "7-1", "words": WORDS}


def _link(**given: Any) -> dict[str, Any]:
    return {"form_id": FORM, "to_document_id": "law:1956-12-07-1", "to_document_short_title": None, "to_document_title": None, "to_id": None, "to_kind": "law", "section_number": None,
            "title_as_written": "Finanstilsynsloven", "target_url": "https://lovdata.no/lov/1956-12-07-1", "target_status": "not_in_current_pack", "repeal": None, **given}


IN_THE_BUILD = _link(to_document_id="law:2005-06-17-62", to_document_short_title="Arbeidsmiljøloven – aml", to_document_title="Lov om arbeidsmiljø, arbeidstid og stillingsvern mv. (arbeidsmiljøloven)",
                     to_id="section:2005-06-17-62:kapittel-2-paragraf-1", to_kind="section", section_number="2-1", title_as_written="Arbeidsmiljøloven", target_status="current", target_url=None)
REPEALED = _link(section_number="4", target_url="https://lovdata.no/lov/1956-12-07-1/§4", repeal=REPEAL)
ANNOUNCED = _link(to_document_id="forskrift:2018-10-31-1660", to_kind="forskrift", title_as_written="Forskrift om forebyggelse av anslag mot sikkerheten i luftfarten mv.",
                  target_url="https://lovdata.no/forskrift/2018-10-31-1660")


def _laws(tmp_path: Path, links: list[dict[str, Any]]) -> list[list[Any]]:
    form = {"id": FORM, "number": "KRT-1121", "asks_for": [], "asks_for_as_written": [], "attachments": [], "attachments_as_written": [], "audience_note": None, "organisation_forms": [],
            "industries": [], "languages": [], "minutes_paper": None, "occasions": [], "reuses": [], "units_stated": None, "purposes": [], "source_uri": None}
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "forms.json").write_text(json.dumps([form]), "utf-8")
    (tmp_path / "data" / "form_links.json").write_text(json.dumps(links), "utf-8")
    return _forms(Source(tmp_path), {})[0]["law"]


def test_a_basis_in_the_build_is_written_as_before(tmp_path: Path):
    assert _laws(tmp_path, [IN_THE_BUILD]) == [["l2005-06-17-62", "2-1", None, "kapittel-2-paragraf-1", "Arbeidsmiljøloven – aml", None]]


def test_a_basis_that_is_not_in_the_build_has_the_registers_name_its_address_and_the_repeal(tmp_path: Path):
    repealed, announced = _laws(tmp_path, [REPEALED, ANNOUNCED])
    assert repealed == ["l1956-12-07-1", "4", None, None, "Finanstilsynsloven",  None,
                        ["https://lovdata.no/lov/1956-12-07-1/§4", ["Finanstilsynsloven", "law:2024-06-21-41", "7-1", WORDS, "2025-04-01", "https://lovdata.no/lov/2024-06-21-41/§7-1"]]]
    assert announced == ["f2018-10-31-1660", None, None, None, "Forskrift om forebyggelse av anslag mot sikkerheten i luftfarten mv.", None, ["https://lovdata.no/forskrift/2018-10-31-1660", None]]


def test_no_basis_has_an_empty_name(tmp_path: Path):
    assert all(row[4] for row in _laws(tmp_path, [IN_THE_BUILD, REPEALED, ANNOUNCED]))


def test_a_repeal_announced_without_a_section_carries_neither_a_section_nor_its_address(tmp_path: Path):
    """The act's own address is then made on the page, from Norsk Lovtidend where it is there."""
    said = {**REPEAL, "section_id": None, "section_number": None, "lovdata_url": None, "act_in_force_on": None}
    assert _laws(tmp_path, [_link(repeal=said)])[0][6][1] == ["Finanstilsynsloven", "law:2024-06-21-41", None, WORDS, None, None]


def test_the_page_is_told_who_found_the_repeal():
    assert marks.PLACES["form_links.json", "[]/repeal"] == ("win.json forms.law",)


def _run(expression: str, texts: dict[str, str] | None = None) -> Any:
    """The window's own words, run in Node: the part of ``vindu.js`` from ``ldUrl`` to the helpers of the page's parts, and ``goneBox`` drawn as plain text."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = (SRC / "vindu.js").read_text("utf-8")
    words, box = code[code.index("const ldUrl ="): code.index("const linesOf =")], code[code.index("function goneBox("): code.index("/* A reference to a section:")]
    stubs = """const EN = false, T0 = Date.UTC(2014, 0, 1), num = (s) => Math.round((Date.parse(s) - T0) / 864e5), TODAY = num("2026-12-30"),
      M = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"],
      say = (d) => { const x = new Date(T0 + d * 864e5); return x.getUTCDate() + ". " + M[x.getUTCMonth()] + " " + x.getUTCFullYear(); },
      nf = (n) => n.toLocaleString("nb-NO"),
      el = (t, a = {}, ...k) => ({ t, a, k: k.flat(3).filter((x) => x != null && x !== false) }),
      out = (u, w) => el("a", { href: u }, w),
      text = (e) => (typeof e === "string" ? e : e.k.map(text).join("")),
      links = (e) => (typeof e === "string" ? [] : [...(e.t === "a" ? [e.a.href] : []), ...e.k.flatMap(links)]);"""
    if texts:   # the English page is the same code with its texts changed when it is built
        words = english.script(words, texts)
    done = run_node(f"{stubs}\n{words}\n{box}\nconsole.log(JSON.stringify({expression}))", timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_a_deadline_is_written_as_day_and_month_in_words():
    assert _run('["03-01", "01-05", "12-31", "06-01"].map(dayMonth)') == ["1. mars", "5. januar", "31. desember", "1. juni"]


def test_a_deadline_that_is_not_the_registers_code_stands_as_it_is():
    assert _run('["innen tre uker", "13-01", ""].map(dayMonth)') == ["innen tre uker", "13-01", ""]


def test_once_a_year_is_said_in_words():
    assert _run("[1, 12, 4].map(timesAYear)") == ["én gang i året", "12 ganger i året", "4 ganger i året"]


def test_less_than_once_a_year_is_said_as_every_so_many_years():
    """Issue #1505: 0.2 was written «0,2 ganger i året». The older pages say «omtrent hvert 5. år» (``timesWords`` in ``site/portal/src/lists.js``), with the same rounding."""
    assert _run("[0.2, 0.5, 1, 12].map(timesAYear)") == ["omtrent hvert 5. år", "omtrent hvert 2. år", "én gang i året", "12 ganger i året"]
    assert _run("[0.3, 0.25, 0.1].map(timesAYear)") == ["omtrent hvert 3. år", "omtrent hvert 4. år", "omtrent hvert 10. år"]


def test_how_often_begins_with_a_capital_after_a_full_stop_and_is_as_before_after_the_heading():
    """Issue #1537: «Rapporteres etter hvert kvartal. én gang i året.» The register's own text ended the sentence before it."""
    assert _run('[["Rapporteres etter hvert kvartal.", 1], ["Sendes ved behov. ", 0.2], ["Når noe endres!", 12]].map(([own, t]) => howOften(own, t))') == [
        " Én gang i året.", " Omtrent hvert 5. år.", " 12 ganger i året."]
    # With no text of its own the sentence follows the heading («Årlig: Virksomheter»), and after a text that does not end a sentence it goes on in it.
    assert _run('[["", 1], [null, 0.2], ["Ved oppstart", 1], ["Hvert år:", 4]].map(([own, t]) => howOften(own, t))') == [
        " én gang i året.", " omtrent hvert 5. år.", " én gang i året.", " 4 ganger i året."]


def test_the_english_page_does_the_same():
    text = json.loads((SRC.parent / "en" / "words.json").read_text("utf-8"))["text"]
    assert _run('[["Reported each quarter.", 1], ["Sent when needed.", 0.2], ["", 1], ["", 0.2]].map(([own, t]) => howOften(own, t))', text) == [
        " Once a year.", " About every 5 years.", " once a year.", " about every 5 years."]


def test_every_so_many_years_has_an_english_text():
    text = json.loads((SRC.parent / "en" / "words.json").read_text("utf-8"))["text"]
    assert text["omtrent hvert "] == "about every " and text[". år"] == " years"


def test_the_box_of_a_basis_not_in_the_data_names_it_and_says_what_the_repealing_act_says(tmp_path: Path):
    repealed, announced = _laws(tmp_path, [REPEALED, ANNOUNCED])
    said, addresses = _run(f"(() => {{ const b = goneBox({json.dumps(repealed)}); return [text(b), links(b)]; }})()")
    assert said.startswith("Finanstilsynsloven § 4 ikke i dataene våre")
    assert "Funnet av et program. Ikke validert. § 7-1 i Finanstilsynsloven (lov 21. juni 2024 nr. 41) sier: «" + WORDS + "» Loven trådte i kraft 1. april 2025." in said
    assert addresses == ["https://lovdata.no/lov/2024-06-21-41/§7-1", "https://lovdata.no/lov/1956-12-07-1/§4"]
    said, addresses = _run(f"(() => {{ const b = goneBox({json.dumps(announced)}); return [text(b), links(b)]; }})()")
    assert said.startswith("Forskrift om forebyggelse av anslag mot sikkerheten i luftfarten mv. ikke i dataene våre") and "Ikke validert" not in said and "opphev" not in said
    assert addresses == ["https://lovdata.no/forskrift/2018-10-31-1660"]


def test_a_repeal_without_a_day_says_that_the_day_is_not_known_and_one_to_come_is_not_said_to_have_come():
    row = ["Finanstilsynsloven", "law:2024-06-21-41", None, WORDS, None, None]
    assert _run(f"goneSaid({json.dumps(row)})").endswith("i Norsk Lovtidend sier: «" + WORDS + "» Vi vet ikke når opphevingen gjelder fra.")
    assert _run(f"goneUrl({json.dumps(row)})") == "https://lovdata.no/dokument/LTI/lov/2024-06-21-41"
    assert _run(f"goneSaid({json.dumps([*row[:4], '2027-07-01', None])})").endswith("Loven trer i kraft 1. juli 2027.")


def test_the_window_uses_them():
    code = (SRC / "vindu-innhold.js").read_text("utf-8")
    assert "l[6] ? goneBox(l, i < 1) : refBox(l, null, i < 1)" in code and "o[5].map(dayMonth).join" in code and "howOften(o[2], o[4])" in code
