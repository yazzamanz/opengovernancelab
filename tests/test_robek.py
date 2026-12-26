"""ROBEK, the state's register of kommuner with an economy out of balance: the file, the step, the answers and what the pages say. No network."""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import OPEN_DOCUMENTS, Input, sha256_of
from ogl_publish.country import robek_of
from ogl_publish.export import export
from ogl_publish.steps import robek
from ogl_publish.store import load

import test_publish
from test_publish import get, make_build, small_graph

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
SOURCE = json.loads(robek.FILE.read_text("utf-8"))
NOTICE = {"grounds": ["c", "d"], "dated": "2026-08-25", "publisher": "Statsforvalteren", "url": "https://example.no/brev"}
SMALL = {"register": {**SOURCE["register"], "count": 1}, "kommuner": [{"region_code": "1820", "region_name": "Alstahaug", "notice": NOTICE}]}
LIMIT = "Balanseregnskapet til kommunekassen viser et oppsamlet merforbruk fra driftsregnskapet som er større enn tre prosent av driftsinntektene."
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")


def with_law(words: str = LIMIT) -> dict:
    graph = small_graph()
    graph["nodes"] += [{"id": robek.LAW, "type": "law", "title": "Lov om kommuner", "short_title": "Kommuneloven", "eli": "https://lovdata.no/eli/lov/2018/06/22/83", "lov_id": "2018-06-22-83", "ministries": []},
                       {"id": "chapter:2018-06-22-83:28", "type": "chapter", "law_id": robek.LAW, "number": "28", "title": "Kontroll"}]
    for number in robek.SECTIONS.values():
        section = f"section:2018-06-22-83:paragraf-{number}"
        graph["nodes"] += [{"id": section, "type": "section", "law_id": robek.LAW, "chapter_id": "chapter:2018-06-22-83:28", "number": number, "title": "Kontroll", "status": "in_force"},
                           {"id": f"paragraph:{section}:1", "type": "paragraph", "section_id": section, "ordinal": 1, "text": words}]
    return graph


def built(folder: Path, source: dict = SMALL, graph: dict | None = None):
    return with_register(make_build(folder, graph), folder, source)


def with_register(build, folder: Path, source: dict = SMALL):
    path = folder / "robek.json"
    path.write_text(json.dumps(source), "utf-8")
    build.inputs.append(Input(name=robek.INPUT, path=str(path), source=robek.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=robek.ATTRIBUTION))
    build.input_sha256[robek.INPUT] = sha256_of(path)
    robek.run(build, {})
    return build


def test_the_file_in_the_repository_is_one_whole_edition():
    assert robek.faults(SOURCE) == [] and len(SOURCE["kommuner"]) == 35
    assert [k["region_code"] for k in SOURCE["kommuner"]] == sorted(k["region_code"] for k in SOURCE["kommuner"])


@pytest.mark.parametrize("change", [
    lambda s: s["register"].update(count=2), lambda s: s["register"].update(as_of="oktober"), lambda s: s["register"].update(read_from_url="kommuneradar"), lambda s: s["kommuner"][0].update(region_code="18"),
    lambda s: s["kommuner"][0]["notice"].update(grounds=["h"]), lambda s: s["kommuner"][0]["notice"].update(dated="2027-01-01"), lambda s: (s["kommuner"].append(s["kommuner"][0]), s["register"].update(count=2))])
def test_a_file_with_a_fault_stops_the_build(tmp_path: Path, change):
    source = copy.deepcopy(SMALL)
    change(source)
    build = built(tmp_path, source)
    assert [c["check"].split(":")[0] for c in build.checks if not c["passed"]] == ["ROBEK"] and "robek_register" not in build.tables


def test_the_limit_is_told_only_while_the_law_states_it(tmp_path: Path):
    (row,) = built(tmp_path / "a", graph=with_law()).rows("robek_register")
    assert row["limit_pct"] == 3.0 and row["conditions_section_id"] == "section:2018-06-22-83:paragraf-28-1"
    (row,) = built(tmp_path / "b", graph=with_law(LIMIT.replace("tre", "fem"))).rows("robek_register")
    assert row["limit_pct"] is None
    (row,) = built(tmp_path / "c").rows("robek_register")   # a build without kommuneloven
    assert row["limit_pct"] is None and row["plan_section_id"] is None


def test_a_kommune_in_the_register_and_one_outside_both_carry_the_day(tmp_path: Path, monkeypatch):
    first = test_publish.ORIGINS[0]   # the build wants a row of origin for every act from 2001 on
    citations = [(c["kind"], c["number"], c["letter"], c["session"], c["text"]) for c in first["citations"]]
    monkeypatch.setattr(test_publish, "ORIGINS", [*test_publish.ORIGINS, test_publish.origin_record(robek.LAW, first["origin_text"], citations, [("lovvedtak", 132, "2019-2020", "vedtak-201920-132")])])
    served = load(built(tmp_path, graph=with_law()).write(tmp_path / "builds"), tmp_path / "served")
    api = Api(served)
    body = get(api, "/v1/kommuner/1820")
    assert body["data"]["robek"]["listed"] is True and body["data"]["robek"]["notice"]["grounds"] == ["c", "d"] and body["data"]["robek"]["as_of"] == SOURCE["register"]["as_of"]
    assert len(body["caveats"]) == len(body["caveats_nb"]) == 2 and body["caveats_nb"][1].startswith("ROBEK er") and "robek" in [p["input"] for p in body["provenance"]]
    outside = get(api, "/v1/kommuner/0301")["data"]["robek"]
    assert outside["listed"] is False and outside["notice"] is None and outside["as_of"] == SOURCE["register"]["as_of"]
    assert get(api, "/v1/country")["data"]["robek"]["kommuner"] == ["1820"]
    export(served, tmp_path / "dist", ROOT / "site" / "portal")
    assert json.loads((tmp_path / "dist/data/kommune/1820.json").read_text("utf-8"))["robek"] == body["data"]["robek"]
    page = re.sub(r"<[^>]+>", "", (tmp_path / "dist/les/kommune/1820.html").read_text("utf-8"))
    assert "Alstahaug sto i ROBEK 9.10.2026" in page and "kopien hos KommuneRadar" in page
    assert "Oslo sto ikke i ROBEK 9.10.2026" in re.sub(r"<[^>]+>", "", (tmp_path / "dist/les/kommune/0301.html").read_text("utf-8"))


def test_a_build_without_the_register_says_nothing_of_it(tmp_path: Path):
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    assert get(api, "/v1/kommuner/1820")["data"]["robek"] is None and robek_of(lambda name: None) is None


@needs_node
def test_the_deadline_for_the_plan_follows_the_letters_and_is_open_when_they_are_not_known(tmp_path: Path):
    source = (SRC / "kommune.js").read_text("utf-8")
    code = source[source.index("function planDeadline"):source.index("function robekPart")]
    (tmp_path / "run.js").write_text(code + "\nconsole.log(JSON.stringify([['c','d'],['f'],['a'],['a','d'],null].map(planDeadline)));", "utf-8")
    said = json.loads(subprocess.run([shutil.which("node"), str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert said[:3] == ["Fristen er 31. desember.", "Fristen er 31. desember.", "Fristen er 30. juni."] and "noen av grunnene" in said[3] and "30. juni eller 31. desember" in said[4]


@needs_node
def test_the_section_is_for_kommuner_in_the_register_and_silent_for_the_rest(tmp_path: Path):
    """The owner, 26 Dec 2026: no space is used to say that a kommune is not in it. A list we lack is another case, and is said."""
    source = (SRC / "kommune.js").read_text("utf-8")
    code = source[source.index("const robekSource"):source.index("function robekPart")] + source[source.index("function robekPart"):].split("\n}\n")[0] + "\n}\n"
    register = {"as_of": "2026-10-09", "listed_kommuner": 35, "limit_pct": 3.0, "notice": None}
    figure = lambda value: [{"figure": "uncovered_overspending", "year": "2025", "value": value}]
    cases = [{"robek": robek_, "key_figures": figures, "population": []} for robek_, figures in [
        ({**register, "listed": True}, []), ({**register, "listed": False}, []), ({**register, "listed": False}, figure(-.4)), ({**register, "listed": False}, figure(-6.4)), (None, figure(-6.4))]]
    stubs = """const ROBEK_NEAR = 1, words = x => Array.isArray(x) ? x.map(words).join("") : x === null || x === undefined ? "" : String(x), el = (tag, has, ...rest) => words(rest), outside = (a, w) => w, lawAt = (a, n) => "§ " + n, day = x => x, number = String, oneDecimal = String;
const figuresOf = (rows, name) => rows.filter(r => r.figure === name);
"""
    (tmp_path / "run.js").write_text(stubs + code + f"\nconsole.log(JSON.stringify({json.dumps(cases)}.map(c => robekPart(c, 'Prøve'))));", "utf-8")
    inside, outside, little, much, missing = json.loads(subprocess.run([shutil.which("node"), str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert inside.startswith("Prøve sto i ROBEK 2026-10-09") and "kopien hos" in inside
    assert outside is None and little is None
    assert much.startswith("Merforbruk som ikke er dekket inn") and "§ 28-1" in much and "sto ikke" not in much and "ikke blant" not in much
    assert missing.startswith("Vi mangler listen")


@needs_node
def test_the_page_warns_of_the_register_first_and_of_overspending_outside_it(tmp_path: Path):
    from test_portal_outlook import kommune

    def case(listed: bool, value: float | None, limit: float | None = 3.0) -> dict:
        made = kommune(figures={"uncovered_overspending": (value, -.4)})
        made["whole"]["robek"] = {"listed": listed, "limit_pct": limit, "as_of": "2026-10-09"}
        return made
    cases = [case(True, -8.0), case(True, 0), case(False, -2.8), case(False, -.9), case(False, None), case(False, -2.8, None)]
    script = ("const node = () => ({ append() {}, setAttribute() {}, addEventListener() {}, style: {} }), el = node, svg = node, enc = x => x, link = node, day = x => x;\n" + (SRC / "outlook.js").read_text("utf-8")
              + f"\nprocess.stdout.write(JSON.stringify({json.dumps(cases)}.map(c => outlook.watchOf(outlook.modelOf(c.whole, c.lines, 'Prøve')).map(w => [w.title, w.text, !!w.mini]))));")
    (tmp_path / "run.js").write_text(script, "utf-8")
    found = json.loads(subprocess.run([shutil.which("node"), str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60, check=True).stdout)
    outside = found[2][0]   # SSB counts more than the law does: the card says so, and does not draw the figure against the law's limit
    assert "loven teller bare kommunekassen" in outside[1] and "avgjør ikke" in outside[1] and outside[2] is False
    found = [[title for title, *_ in cards] for cards in found]
    assert found == [["Kommunen sto i ROBEK 2026-10-09"], ["Kommunen sto i ROBEK 2026-10-09"], ["Merforbruk på 2,8 prosent som ikke er dekket inn"], [], [], []]


def test_a_warning_without_a_picture_can_be_drawn():
    source = (SRC / "outlook.js").read_text("utf-8")
    assert source.count("miniOf(") == 2 and "w.mini ? miniOf(w.mini) : null" in source   # its definition, and the one place that calls it


def test_the_country_page_describes_the_list_outside_the_register_and_predicts_nothing():
    source = (SRC / "country.js").read_text("utf-8")
    assert "Kommuner utenfor ROBEK med merforbruk i SSBs tall" in source and "de neste?" not in source and 'prosent er vår."' in source
