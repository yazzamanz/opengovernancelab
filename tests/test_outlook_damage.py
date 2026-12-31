"""Slides from NVE and the fire service's assignments from DSB: the real answers of 24 December 2026, cut to a few kommuner. A 0 is never "nothing happened"."""

from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path

import pytest

from kommune_outlook import common, damage

from node_script import run_node
from test_kommune_outlook import SHOWN
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
ANSWERS = json.loads((ROOT / "tests/fixtures/kommune_outlook/damage.json").read_text("utf-8"))


def read(answers=ANSWERS):
    def get(address, data=None, headers=None):
        asked = json.loads(data) if data else {}
        if "/classifications/131/" in address:
            part = "codes" if "/codesAt" in address else "changes"
        elif address.startswith(damage.NVE):
            part = "slides_ever" if "1%3D1" in address else "slides"
        elif address.endswith("/revisedMissionTypes"):
            part = "types"
        else:
            part = {(): "missions", tuple(damage.EVENTS): "nature", tuple(damage.WILDFIRES): "wildfires"}[tuple(asked["revisedMissionTypes"]["ids"])]
        return json.dumps(answers[part]).encode()
    return damage.read(get, date(2026, 12, 24))


@pytest.fixture(scope="module")
def found():
    return read()


def row(found, measure, kommune):
    one, = (r for r in found.rows if (r.measure, r.region_code) == (measure, kommune))
    return one


def test_the_figures_are_the_publishers(found):
    fyresdal = {m.id: row(found, m.id, "4032") for m in found.measures}
    assert {k: r.value for k, r in fyresdal.items()} == {"nve-skredhendelser": 105, "dsb-bris-naturhendelser": 0, "dsb-bris-utmarksbranner": 4}
    assert fyresdal["nve-skredhendelser"].period == "2016-01-01/2025-12-31" and "kommunenummer%3D%274032%27" in fyresdal["nve-skredhendelser"].url
    assert [t.section for m in found.measures for t in m.ties] == ["2"] and common.failures(found) == []


@pytest.mark.parametrize("kommune", ["1508", "1580"])
def test_a_split_kommune_has_a_mark(found, kommune):
    assert {row(found, m, kommune).mark for m in ("dsb-bris-naturhendelser", "dsb-bris-utmarksbranner")} == {damage.SPLIT}
    assert row(found, "nve-skredhendelser", kommune).value > 0  # NVE places a slide where it went


def _strange_slides(a):
    a["slides_ever"]["features"][0]["attributes"]["kommunenummer"] = "0101"


def _slides_cut(a):
    a["slides"]["exceededTransferLimit"] = True


def _renamed_mission(a):
    a["types"]["revisedMissionTypes"][0]["name"] = "Noe annet"


def _wrong_total(a):
    a["nature"]["result"][0]["total"] += 1


@pytest.mark.parametrize("spoil", [_strange_slides, _slides_cut, _renamed_mission, _wrong_total])
def test_an_answer_in_another_shape_is_refused(spoil):
    answers = copy.deepcopy(ANSWERS)
    spoil(answers)
    with pytest.raises(common.SourceError):
        read(answers)


@needs_node
def test_the_page_says_that_a_zero_is_nobody_registered_it_and_why_a_split_kommune_has_no_figure(found):
    measures = [{**vars(m), "ties": [{**vars(t), "document_title": "Forskriften", "document_short_title": None, "section_id": "s", "section_number": t.section} for t in m.ties]} for m in found.measures]
    given = json.dumps([[{**m, "figures": [vars(row(found, m["id"], code))]} for m in measures] for code in ("4032", "1508")] + [[]])
    parts = "".join((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("prepared.js", "hazard.js"))
    draw = "happenedOf(o, 'Kommunen', m => '', m => m.ties.map(sentenceOf))"
    fyresdal, alesund, nothing = json.loads(run_node(SHOWN + parts + f"\nconsole.log(JSON.stringify({given}.map(o => {{ const n = {draw}; return n && flat(n); }})));", check=True, timeout=30).stdout)
    flat = " ".join(fyresdal.split())
    assert "105 skred er registrert i Kommunen i årene 2016–2025" in flat and "rykket ut 0 ganger til storm" in flat and "rykket ut 4 ganger til brann i skog" in flat
    assert "Forskriften sier: «Kommunen skal gjennomføre en helhetlig risiko- og sårbarhetsanalyse" in flat
    assert damage.SPLIT in alesund and "rykket ut" not in alesund
    for text in (fyresdal, alesund):
        assert "Null betyr at ingen har registrert noe, ikke at ingenting har skjedd." in text and "null " not in text and "undefined" not in text
    assert nothing is None
