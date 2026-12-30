"""An adopted change that does not apply yet is never called "Endret" on /tvilling/, and a change that stands on the day it was adopted says so
(issue #1304). The notes and rows are the real ones of politiloven (law:1995-08-04-53) and plan- og bygningsloven (law:2008-06-27-71) in the export of
29 December 2026."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish.tvilling import rules
from ogl_publish.tvilling.common import Source, day, key
from ogl_publish.tvilling.texts import Documents

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
POLITILOVEN = "law:1995-08-04-53"
NOTES = {
    "17f": "Tilføyd ved lov 17 juni 2005 nr. 87 (ikr. 5 aug 2005 iflg. res. 5 aug 2005 nr. 849), endret ved lover 19 juni 2015 nr. 65 (ikr. 1 okt 2015), 16 juni 2017 nr. 59 (ikr. 16 juni 2017 iflg. res. 16 juni 2017 nr. 783). Endres ved lov 19 juni 2026 nr. 46 (i kraft 1 jan 2027 iflg. res. 18 des 2026 nr. 3000). Endres ved lov 15 apr 2011 nr. 11 (ikr. fra den tid Kongen bestemmer).",
    "20": "Endret ved lover 25 feb 2000 nr. 12 (ikr. 25 feb 2000 iflg. res. 25 feb 2000 nr. 109), 2 juli 2004 nr. 60 (ikr. 2 juli 2004 iflg. res. 2 juli 2004 nr. 1066), 15 juni 2001 nr. 52 (ikr. 5 aug 2005 iflg. res. 5 aug 2005 nr. 853), 25 juni 2004 nr. 53 (ikr. 1 jan 2006 iflg. res. 19 aug 2005 nr. 901), 24 apr 2009 nr. 21, 20 juni 2014 nr. 47 (ikr. 1 juli 2014 iflg. res. 20 juni 2014 nr. 792), 4 sep 2015 nr. 86 (ikr. 1 des 2015 iflg. res. 27 nov 2015 nr. 1361), 20 apr 2018 nr. 8 (i kraft 1 mai 2022 iflg. res. 29 april 2022 nr. 638), 18 juni 2021 nr. 123 (i kraft 1 sep 2022 iflg. res. 12 aug 2022 nr. 1443).",
    "20a": "Tilføyd ved lov 16 juli 1999 nr. 67 (ikr. 27 apr 2001 iflg. res. 27 apr 2001 nr. 418), endret ved lover 4 juli 2003 nr. 78 (ikr. 21 nov 2003 iflg. res. 21 nov 2003 nr. 1358), 22 juni 2012 nr. 52 (ikr. 1 jan 2013 iflg. res. 14 des 2012 nr. 1208), 19 juni 2026 nr. 45 (i kraft 1 juli 2026 iflg. res. 19 juni 2026 nr. 1146).",
    "24": "Endret ved lover 21 mars 2003 nr. 18 (ikr. 1 apr 2003 iflg. res. 21 mars 2003 nr. 358), 20 des 2002 nr. 107 (ikr. 1 jan 2004 iflg. res. 19 des 2003 nr. 1613), 21 juni 2013 nr. 82 (ikr. 1 juli 2014 iflg. res. 27 sep 2013 nr. 1132 som endret ved res. 13 des 2013 nr. 1449), 18 juni 2021 nr. 127 (ikr. 1 juli 2021 iflg. res. 18 juni 2021 nr. 2026).",
}
PLACE = {number: place for place, number in enumerate(NOTES)}
# [adopted, act, short title, places of the sections it changed], as data/doc/ gives them, newest first
ACTS = [
    ["2013-06-21", "lov/2013-06-21-82", None, [PLACE["24"]]],
    ["2012-06-22", "lov/2012-06-22-52", None, [PLACE["20a"]]],
    ["2011-04-15", "lov/2011-04-15-11", "Endringslov om datalagringsdirektivet", [PLACE["17f"]]],
    ["2009-04-24", "lov/2009-04-24-21", None, [PLACE["20"]]],
]


def _earlier(tmp_path: Path) -> list[list[Any]]:
    data = tmp_path / "data"
    data.mkdir()
    (data / "pyramid.json").write_text(json.dumps({"nodes": [{"id": POLITILOVEN, "t": "law", "name": "Politiloven"}], "links": []}), "utf-8")
    (data / "twin_time.json").write_text(json.dumps({"documents": [], "acts": [], "changes": []}), "utf-8")
    texts = Documents()
    texts.texts[key(POLITILOVEN)] = {"h": ACTS, "s": [[number, None, "", number, None, 0, [note], 0] for number, note in NOTES.items()]}
    return rules.changes(Source(tmp_path), texts)


def test_an_act_whose_day_is_not_decided_has_changed_nothing(tmp_path: Path):
    """The fault the testers found: politiloven stood as "Endret" on 15 April 2011 by an act that waits for Kongen."""
    assert "law:2011-04-15-11" not in [row[2] for row in _earlier(tmp_path)]


def test_the_day_is_the_one_the_note_gives_and_the_day_of_adoption_only_where_none_does(tmp_path: Path):
    assert _earlier(tmp_path) == [
        [day("2009-04-24"), 0, "law:2009-04-24-21", 0, rules.ADOPTED],  # "24 apr 2009 nr. 21," with no bracket
        [day("2013-01-01"), 0, "law:2012-06-22-52", 0, rules.NOTE],  # "(ikr. 1 jan 2013 …)", not the day it was adopted
    ], "the act of 2013 applies from 1 July 2014, so it belongs to the rows from 2014 and not here"


def test_the_places_are_those_of_the_build():
    from ogl_publish.api import SINCE_READ

    assert SINCE_READ[rules.NOTE] == "note" and SINCE_READ[rules.ADOPTED] == "adopted"
    assert "const ADOPTED = " + str(rules.ADOPTED) + "," in (SRC / "flater.js").read_text("utf-8")


def _node(code: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(code)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _window(script: str) -> Any:
    code = (SRC / "vindu-innhold.js").read_text("utf-8")
    words = code[code.index("const sameAct =") : code.index("/* Each kind gives:")]
    stubs = ('const num = (s) => Math.round((Date.parse(s) - Date.parse("2014-01-01")) / 864e5), TODAY = num("2026-12-30"),'
             ' parN = (n) => "§ " + n, dn = (s) => s;\n')
    return _node(stubs + words + script)


PBL_ACT = "lov/2026-06-19-53"
PBL_SECTIONS = ["11-9", "11-7", "12-5", "12-7", "16-2"]
PBL_COMING = [[None, "change", "§ " + n, "Endres ved lov 19 juni 2026 nr. 53 (i kraft fra den tid Kongen bestemmer)", [], "law/2026-06-19-53", "Motorferdselloven"]
              for n in ["11-7", "11-9", "12-5", "12-7", "16-2"]]
PBL_REPEAL = [["2028-07-01", "repeal", "§ 20-9", "Oppheves ved lov 12 juni 2026 nr. 22 (i kraft 1 juli 2028)", [], "law/2026-06-12-22", "Lov om midlertidige endringer"]]


def _history(coming: list[list[Any]], act: list[Any]) -> Any:
    L = {"s": [[n, None, "", n] for n in PBL_SECTIONS], "k": coming}
    return _window(f"const L = {json.dumps(L)}, w = waitsFor(L, {json.dumps(act)});"
                   f"console.log(JSON.stringify({{at: w.at, rest: w.rest, when: whenIn(w, {json.dumps(act[4] if len(act) > 4 else None)})}}))")


def test_an_act_adopted_and_not_in_force_is_not_called_changed():
    """plan- og bygningsloven: «Endret 5 paragrafer» under 19 June 2026, while all five wait for motorferdselloven, whose day is not decided."""
    said = _history(PBL_COMING + PBL_REPEAL, ["2026-06-19", PBL_ACT, "Motorferdselloven", [0, 1, 2, 3, 4]])
    assert said == {"at": [0, 1, 2, 3, 4], "rest": [], "when": "Dagen er ikke fastsatt."}
    code = (SRC / "vindu-innhold.js").read_text("utf-8")
    assert 'secs(w.rest, "Endret ")' in code and '"Vedtatt, gjelder ikke ennå: "' in code


def test_an_act_partly_waiting_tells_the_two_apart_and_one_with_a_day_gives_it():
    one_waits = [r for r in PBL_COMING if r[2] == "§ 12-5"]
    assert _history(one_waits, ["2026-06-19", PBL_ACT, None, [0, 1, 2, 3, 4]]) == {"at": [2], "rest": [0, 1, 3, 4], "when": "Dagen er ikke fastsatt."}
    dated = [["2027-07-01", *r[1:]] for r in PBL_COMING]
    assert _history(dated, ["2026-06-19", PBL_ACT, None, [0, 1, 2, 3, 4]])["when"] == "Gjelder fra 2027-07-01."
    days = [dated[0], *PBL_COMING[1:]]
    assert _history(days, ["2026-06-19", PBL_ACT, None, [0, 1, 2, 3, 4]])["when"] == "Dagene er ulike, se «Det som kommer»."


def test_an_act_in_force_is_changed_as_before_with_the_day_the_header_gives():
    """No coming row from this act: nothing waits. A row of another act, or one whose day has passed, does not make it wait."""
    passed = [["2026-07-01", *r[1:]] for r in PBL_COMING]
    assert _history(PBL_REPEAL + passed, ["2026-06-19", PBL_ACT, None, [0, 1], "2026-07-01"]) == {"at": [], "rest": [0, 1], "when": "Gjelder fra 2026-07-01."}
    assert _history([], ["2025-06-20", "lov/2025-06-20-93", None, [1]])["when"] == ""


def test_the_history_says_that_the_heading_is_the_day_of_adoption():
    assert "Datoen over hver endring er dagen den ble vedtatt." in (SRC / "vindu-innhold.js").read_text("utf-8")


def test_the_list_says_which_rows_stand_on_the_day_of_adoption():
    code = (SRC / "flater.js").read_text("utf-8")
    words = code[code.index("const ADOPTED = ") : code.index("/* What is coming, in words")]
    said = _node("const nf = (n) => String(n);\n" + words + 'console.log(JSON.stringify([adoptedOnly([[0, 0, "", 0, 3], [0, 0, "", 0, 1]]), adoptedOnly([[0, 0, "", 0, 1]]), adoptedOnly([[0,0,"",0,3],[0,0,"",0,3]])]))')
    assert said == [
        " 1 endring står på dagen den ble vedtatt, fordi ingen note sier når den begynte å gjelde.",
        "",
        " 2 endringer står på dagen de ble vedtatt, fordi ingen note sier når de begynte å gjelde.",
    ]
    assert "say(r.changed) + (r.byAdoption ? ADOPTED_DAY" in code and "c[4] === ADOPTED" in code
