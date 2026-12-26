"""Three ways to see the country in the pyramid (the owner, 26 December 2026): the figures, the laws, the AI analysis and what the page shows."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from ogl_publish import perspectives as P
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, PERSPECTIVES_ARE, Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import perspectives as step
from ogl_publish.store import load
from ssb_pxweb.country_figures import FIGURES as ASKED
from test_accessibility_check import NODE
from test_kommune_brief import DRAFTS, with_briefs
from test_ministry import SSB_FROM, ages
from test_portal_reader import run_reader
from test_publish import LAW, R1, S1, get

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site/portal/src/pyramid_perspectives.js").read_text("utf-8")
WORDS = "Loven skal sikre prøving."
MARKS = {"written_on": "2026-12-26", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed"}
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")


def ssb_records() -> list[dict]:
    """Every line SSB is asked for: 1000 the first year, 2000 the next, and a year without a figure."""
    return ages() + [{"type": "country_figure", "line": name, "table": line["table"], "added_over": line.get("adds"), "years": {"2023": None, "2024": 1000, "2025": 2000}, "provenance": SSB_FROM} for name, line in ASKED.items()]


def tie(**change) -> dict:
    return {"id": "perspective-tie-prove", "kind": P.TIE, **MARKS, "about": LAW, "theme": "folk", "section_id": S1, "quote": WORDS, **change}


def brief(**change) -> dict:
    way = {"what": "Bygge mer", "gives": "Flere får bolig", "costs": "Det tar natur"}
    return {"id": "perspective-brief-prove", "kind": P.BRIEF, **MARKS, "perspective": "ressurser", "read_with": {"kraft-laget": "2025"}, "moved": [["kraft-laget", "2024", "2025", "up"]],
            "headline": "Mer strøm", "notice": ["Vi laget {kraft-laget}, mot {kraft-laget@2024} året før."], "ways": [way, {**way, "what": "Bygge om"}], **change}


def built(folder: Path, *lines: dict, records: list[dict] | None = None):
    build = with_briefs(folder, *lines)
    path = folder / "ssb.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in (ssb_records() if records is None else records)), "utf-8")
    build.inputs.append(Input(name=step.SSB, path=str(path), source="ssb", licence="CC-BY-4.0", licence_verified=False, attribution="Kilde: SSB"))
    build.input_sha256[step.SSB] = sha256_of(path)
    step.run(build, {})
    return build


def refused(build) -> list[str]:
    return [reason for r in build.notes["perspectives"]["refused"] for reason in r["reasons"]]


def test_the_route_and_the_file_carry_the_figures_the_laws_and_the_marked_analysis(tmp_path: Path):
    build = built(tmp_path, tie(), brief())
    passed = {c["check"]: c["passed"] for c in build.checks}
    assert passed[step.MARKING_TIES] and passed[step.MARKING_BRIEFS] and passed["perspective figures: every figure is there"] and not refused(build)
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/pyramid")
    found = body["data"]["perspectives"]
    assert [p["id"] for p in found["list"]] == ["ressurser", "helse", "verdier"]
    themes = [t for p in found["list"] for t in p["themes"]]
    assert [t["at"] for t in themes] == list(range(len(themes))) and all(t["figures"] for t in themes)
    folk, power = themes[0]["figures"][0], next(f for t in themes for f in t["figures"] if f["id"] == "kraft-laget")
    assert folk["years"] == {"2025": round(1060e-6, 4), "2026": round(1060e-6, 4)} and folk["summed"], "ten of every age from 0 to 105, in millions"
    assert power["years"] == {"2024": 1, "2025": 2} and power["url"].endswith("/08307") and not power["summed"], "a year without a figure is left out and is not nought"
    assert found["list"][0]["brief"]["notice"] == ["Vi laget 2\u00a0TWh, mot 1\u00a0TWh året før."] and "Prøvemodell 1, 2026-12-26" in found["list"][0]["brief"]["mark"]
    assert found["list"][1]["brief"] is None and found["review_status"] == "unreviewed"
    (one,) = found["ties"]
    assert body["data"]["nodes"][one[1]]["id"] == LAW and [one[0], *one[2:]] == [0, S1, "1", WORDS]
    assert PERSPECTIVES_ARE in body["caveats"] and PERSPECTIVES_ARE in NORWEGIAN and PERSPECTIVES_ARE in NORWEGIAN_SHORT
    assert json.loads((tmp_path / "dist/data/pyramid.json").read_text("utf-8"))["perspectives"] == found
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/pyramid", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "caveats", "caveats_nb", "provenance", "statements"))


def test_a_file_from_before_the_figures_were_asked_for_gives_no_perspectives(tmp_path: Path):
    build = built(tmp_path, tie(), brief(), records=ages())
    assert all(c["passed"] for c in build.checks) and P.FIGURE not in build.tables
    body = get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), "/v1/pyramid")
    assert body["data"]["perspectives"] is None and PERSPECTIVES_ARE not in body["caveats"]


def test_a_figure_that_is_missing_among_the_others_stops_the_build(tmp_path: Path):
    build = built(tmp_path, records=[r for r in ssb_records() if r.get("line") != "neet"])
    assert [c["check"] for c in build.checks if not c["passed"]] == ["perspective figures: every figure is there"]


@pytest.mark.parametrize("change,reason", [({"quote": "Ordene står ikke der."}, "words_not_there"), ({"section_id": R1}, "section_not_in_the_law"), ({"theme": "finnes-ikke"}, "theme_not_known"), ({"about": "law:finnes-ikke"}, "not_in_build")])
def test_a_law_whose_words_are_not_there_is_left_out(tmp_path: Path, change: dict, reason: str):
    build = built(tmp_path, tie(**change))
    assert reason in refused(build) and not build.rows(P.TIE)


@pytest.mark.parametrize("change,reason", [
    ({"notice": ["Vi laget 160 TWh."]}, "a_figure_is_written_in_the_text"), ({"read_with": {"kraft-laget": "2024"}}, "newer_figure"), ({"moved": [["kraft-laget", "2024", "2025", "down"]]}, "moved_another_way"),
    ({"notice": ["Vi laget {kraft-laget@2010}."]}, "year_not_there"), ({"notice": ["Vi høstet {korn}."]}, "figure_without_the_year_it_was_read_with"), ({"notice": ["Se {finnes-ikke}."]}, "figure_not_in_build"), ({"ways": []}, "brief_not_read"),
])
def test_an_analysis_that_no_longer_fits_the_figures_is_left_out(tmp_path: Path, change: dict, reason: str):
    build = built(tmp_path, brief(**change))
    assert reason in refused(build) and not build.rows(P.BRIEF)


@pytest.mark.parametrize("line", [tie, brief])
@pytest.mark.parametrize("change", [{"review_status": "reviewed"}, {"generated_by": {"model": "", "version": "1"}}])
def test_a_line_without_its_mark_stops_the_build(tmp_path: Path, line, change: dict):
    assert any(not c["passed"] and c["check"].startswith("perspective") for c in built(tmp_path, line(**change)).checks)


def test_what_the_repository_holds_is_whole():
    lines = [json.loads(line) for line in DRAFTS.read_text("utf-8").splitlines() if '"perspective_' in line]
    ties, briefs = ([r for r in lines if r["kind"] == kind] for kind in (P.TIE, P.BRIEF))
    assert all(set(t) == P.TIE_FIELDS for t in ties) and {t["theme"] for t in ties} == set(P.THEMES), "every theme has a law"
    assert len({r["id"] for r in lines}) == len(lines) and {b["perspective"] for b in briefs} == {p["id"] for p in P.PERSPECTIVES}
    for b in briefs:
        assert set(b) == P.BRIEF_FIELDS and set(b["read_with"]) <= set(P.FIGURES) and len(b["ways"]) >= 2
        assert not any(P._NUMBER.search(P._SLOT.sub("", text)) for text in P.texts_of(b)), "the figures are SSB's and are put in by the build"
    assert set(ASKED) == {f for f, line in P.FIGURES.items() if not line["ages"]}, "SSB is asked for what is shown and nothing more"


@needs_node
def test_the_page_says_a_figure_with_its_years_and_places_the_themes_beside_the_pyramid():
    figure = {"id": "a", "title": "Strøm", "unit": "TWh", "decimals": 1, "note": None, "years": {"2024": 1000, "2025": 1500.5, "2040": 900}, "projected": ["2040"], "summed": True, "table": "1", "url": "https://www.ssb.no/x"}
    theme = lambda i: {"id": f"t{i}", "at": i, "name": f"Tema {i}", "says": "ord", "gap": None, "figures": [figure]}  # noqa: E731
    data = {"list": [{"id": "x", "name": "X", "short": "X", "asks": "?", "brief": None, "themes": [theme(i) for i in range(3)]}], "ties": [[1, 0, "s", "1", "ord"]], "marks": ["Lest av KI."]}
    code = """const flat = kids => kids.flat(9).filter(k => k !== null && k !== undefined).map(k => typeof k === "object" ? k.text : String(k)).join("");
const el = (tag, given, ...kids) => ({ text: flat(kids) }), outside = (url, words) => ({ text: words }), kiTag = k => ({ text: "[KI " + k + "]" }), notReviewed = () => ({ text: "Ikke validert" }), enc = x => x, sectionLabel = n => "§ " + n;
const document = { createElementNS: () => ({ setAttribute() {}, append() {}, text: "" }) };
""" + JS + f"""
const P = pyramidPerspectives; P.read({json.dumps(data)}, [{{ name: "Loven" }}]);
const spots = P.layout({{ W: 1000, small: false, outline: [[[300, 600], [500, 100], [700, 600], [300, 600]]], from: 100, to: 600, view: 0 }});
console.log(JSON.stringify({{ panel: P.panel(0).map(n => n && n.text).join("\\n"), theme: P.themePanel(1, () => 0, () => "Prøvedepartementet").flat().map(n => n && n.text).join("\\n"),
  sides: spots.map(s => [s.left, s.left ? s.x < 500 : s.x > 500]), nodes: [[...P.nodesOf(0, -1)], [...P.nodesOf(0, 0)]] }}));"""
    said = json.loads(subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True).stdout)
    text = said["panel"].replace("\u00a0", " ")
    assert "1 000,0 TWh i 2024, 1 500,5 TWh i 2025, 900,0 TWh i 2040 (framskriving)." in text and "Lagt sammen av oss." in text and "SSB, tabell 1" in text
    assert "KI-analysen vises ikke nå" in text and "ikke ved null" in text
    assert "Ikke validert" in said["theme"] and "«ord»" in said["theme"] and "Listen er ikke komplett" in said["theme"]
    assert said["sides"] == [[True, True], [True, True], [False, True]] and said["nodes"] == [[0], []]


def test_each_perspective_has_an_address_and_a_button():
    pyramid, explore = ((ROOT / f"site/portal/src/{name}.js").read_text("utf-8") for name in ("pyramid", "explore"))
    assert "pyramidView.perspective(picture)" in explore and re.search(r"dataset\.pv|data-pv", pyramid)
