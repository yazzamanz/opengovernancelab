"""«Landet» on the front page (the owner, 31 December 2026): how it goes with the country, in SSB's figures, with AI's reading beside them and never among them."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node
from ogl_publish import english, privacy
from ogl_publish import perspectives as P
from ogl_publish.tvilling import country, marks
from ogl_publish.tvilling.common import Files
from ssb_pxweb.country_figures import FIGURES as ASKED
from test_ministry import SSB_FROM, ages

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
CODE = (SITE / "src" / "landet.js").read_text("utf-8")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="no node")


class Built:
    """What the package reads of an export: the three ways to see the country, with one law."""

    def __init__(self, ways) -> None:
        self.pyramid = {"perspectives": ways}


def ways() -> dict:
    records = ages() + [{"type": "country_figure", "line": name, "table": line["table"], "added_over": line.get("adds"), "years": {"2023": None, "2024": 1000, "2025": 2000}, "provenance": SSB_FROM} for name, line in ASKED.items()]
    rows: dict[str, list] = {}
    for r in P.figure_rows(records):
        rows.setdefault(r["theme"], []).append(r)
    order = {key: i for i, key in enumerate(P.THEMES)}
    brief = {"headline": "Mer strøm", "notice": ["a"], "ways": [{"what": "b", "gives": "c", "costs": "d"}], "mark": "Lest av KI", "review_status": "unreviewed"}
    return {"list": [{"id": p["id"], "name": p["name"], "short": p["short"], "asks": p["asks"], "brief": brief if p["id"] == "ressurser" else None,
                      "themes": [{"id": t["id"], "at": order[t["id"]], "name": t["name"], "says": t["says"], "gap": t["gap"], "figures": rows.get(t["id"], [])} for t in p["themes"]]} for p in P.PERSPECTIVES],
            "ties": [[order["handel"], 7, "section:1997-06-13-55:kapittel-1-paragraf-3", "1-3", "Ordene"], [999, 7, "section:x:y", "1", "Et tema som ikke er her"]]}


def written(folder: Path, given) -> dict | None:
    files = Files(folder)
    assert country.write(files, Built(given)) is (given is not None)
    return json.loads((folder / country.FILE).read_text("utf-8")) if given else None


def test_the_file_has_every_figure_with_its_theme_its_years_and_its_source(tmp_path: Path):
    made = written(tmp_path, ways())
    assert [f["id"] for f in made["f"]] == list(P.FIGURES) and all(f["y"] and f["url"].endswith(f["table"]) for f in made["f"])
    assert all(made["t"][f["t"]]["name"] == P.THEMES[next(k for k, (_, t) in P.THEMES.items() if any(x["id"] == f["id"] for x in t["figures"]))][1]["name"] for f in made["f"])
    [law] = made["laws"]
    assert made["t"][law[0]]["name"] == "Handel med andre land" and law[1:] == [7, "kapittel-1-paragraf-3", "1-3", "Ordene"]
    assert [bool(p["brief"]) for p in made["p"]] == [True, False, False] and made["p"][0]["brief"]["mark"] == "Lest av KI"
    old = next(f for f in made["f"] if f["id"] == "eldre")
    assert old["ahead"] and set(old["ahead"]) < set(old["y"]) and old["sum"] == 1, "the years SSB projects are told apart"


def test_the_file_passes_the_check_that_a_build_is_stopped_by(tmp_path: Path):
    """The whole folder is checked as before it is published, so a field that could be about a person stops here first."""
    written(tmp_path / "tvilling", ways())
    assert (tmp_path / "tvilling" / country.FILE).exists() and privacy.folder_faults(tmp_path) == []


def test_a_build_without_the_figures_has_no_file_and_no_tab(tmp_path: Path):
    written(tmp_path, None)
    assert not (tmp_path / country.FILE).exists()
    assert 'm.file === "landet.json")) for (const n of NAV)' in (SITE / "src" / "om.js").read_text("utf-8")


def test_what_ai_wrote_goes_where_om_json_says():
    assert marks.PLACES["pyramid.json", "/perspectives/list[]/brief"] == ("landet.json p.brief",) and marks.PLACES["pyramid.json", "/perspectives"] == ("landet.json laws",)
    assert "kib(" in CODE and "asShown(p.brief.mark)" in CODE and '"Forslag fra KI. "' in CODE and '"KIs lesning. "' in CODE


def test_those_of_an_age_are_counted_and_projected():
    rows = {r["id"]: r for r in P.figure_rows(ages())}
    assert rows["eldre"]["projected"] == rows["barn"]["projected"] == rows["yrkesaktive"]["projected"] and rows["eldre"]["projected"]
    assert set(rows["innbyggere"]["projected"]) == set()
    now = P.newest(rows["eldre"])
    raw = sum(r["years"][now] for r in ages() if r["status"] == "registered" and r["age"] >= 80)
    assert rows["eldre"]["years"][now] == round(raw * 1e-3, 4)


def run(js: str):
    """The page's own code for what a figure has done, with three figures."""
    part = CODE[CODE.index("const LAND ="): CODE.index("/* ---- The line of a figure.")]
    figures = """const store = {}, LOC = "nb-NO", asShown = (x) => x, A = {}, S = {}, nf = (n) => String(n);
let vis = [];
"""
    done = run_node(figures + part + js, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


@needs_node
def test_every_figure_is_explained_and_every_question_asks_for_figures_there_are():
    held, questions = run("console.log(JSON.stringify([LANDF, LANDQ]))")
    assert list(held) and set(held) == set(P.FIGURES) and all(d in (-1, 0, 1) and says.endswith(".") for d, says, _ in held.values())
    assert {q[0] for q in questions} == {"na", "fram", "prob", "valg"} and len({q[1] for q in questions}) == len(questions)
    for kind, _, figures, think in questions:
        assert think.endswith("?") and (figures in ("bad", "good", "ways") or set(figures) <= set(P.FIGURES)), kind
    fixed = {k for k, f in P.FIGURES.items() if "faste" in (f["note"] or "")}
    assert {k for k, f in P.FIGURES.items() if {"kr", "øre"} & set(f["unit"].split()) and held[k][0]} <= fixed, "kroner of the day rise with the prices, so more of them is never called better"


@needs_node
def test_every_figure_says_which_way_is_better_and_why():
    """AGENTS.md, rule 4: the reader can see AI's choice for each figure, and disagree."""
    held = run("console.log(JSON.stringify(LANDF))")
    starts = {1: r"(Høyere|Mer|Flere) er bedre, fordi ", -1: r"(Lavere|Mindre|Færre) er bedre, fordi ", 0: r"Det kommer an på: "}
    assert [k for k, (way, _, why) in held.items() if not re.match(starts[way] + r"\S.*\.$", why)] == []
    assert 'el("h4", {}, "Hva er bedre?"), el("p", { class: "lbet" }, LANDF[f.id][2])' in CODE, "in the figure that is open"
    assert '["Hva som er bedre, valgt av KI", LANDF[r.f.id][2]]' in CODE, "and beside the table"


@needs_node
def test_the_sentence_that_counts_better_and_worse_says_that_ai_chose():
    answer = CODE[CODE.index("/* What the figures say together"): CODE.index("/* One figure, large")]
    said = run(answer + """
const f = (id, a, b) => ({id, name: id, d: 1, unit: "%", ahead: [], y: {2020: a, 2025: b}}), L = [f("neet", 10, 8), f("vold", 5, 9), f("ensomhet", 5, 9), f("eldre", 5, 9)];
vis = L;
console.log(JSON.stringify([["na", "", ["x"]], ["prob", "", "bad"], ["valg", "", "good"]].map((q) => lAnswer(q, L)).concat(lAnswer(["na", "", ["x"]], [L[3]]))));""")
    chose = "KI har valgt hva som er bedre for hvert tall. Etter det valget er "
    assert said[0] == chose + "1 av 4 tall blitt bedre og 2 blitt dårligere de siste fem årene. For 1 av dem kommer det an på hvem du spør. Mest å se på: «vold»."
    assert said[1].startswith(chose + "4 av 4 tall blitt dårligere ") and said[2].startswith(chose + "4 av 4 tall blitt bedre ")
    assert said[3].startswith("Her har KI ikke valgt")


@needs_node
def test_which_way_a_figure_went_is_counted_from_the_right_year():
    got = run("""
const f = (id, y, more) => ({id, d: 1, unit: "%", ahead: [], y, ...more}),
  a = f("neet", {2016: 10, 2020: 8, 2024: 12, 2025: 9}), vote = f("valgdeltakelse", {2017: 78.2, 2021: 77.2, 2025: 80}),
  pay = f("reallonn", {2020: -1, 2025: 2}), same = f("neet", {2020: 10, 2025: 10.1}), old = f("eldre", {2020: 5, 2025: 6, 2040: 9}, {ahead: ["2040"]}), one = f("neet", {2025: 1});
console.log(JSON.stringify([[1, 5, 99].map((w) => [lMove(a, w).y0, lWay(a, lMove(a, w))]), [lMove(vote, 5).y0, lMove(vote, 1).y0], [lMove(pay, 5).part, lWay(pay, lMove(pay, 5))],
  lWay(same, lMove(same, 5)), [lMove(old, 5).y1, lWay(old, lMove(old, 5)), lAhead(old)], [lMove(one, 5), lWay(one)]]));""")
    assert got[0] == [["2024", "up"], ["2020", "down"], ["2016", "up"]]
    assert got[1] == ["2017", "2021"], "where not every year has a figure, the last one before counts"
    assert got[2] == [None, "up"], "a figure below nought has no part of itself to grow by"
    assert got[3] == "same" and got[4] == ["2025", None, "9,0\u00a0% i 2040"], "a projection is never the newest figure, and nobody is told that more old people is better or worse"
    assert got[5] == [None, None]


def test_the_view_has_a_name_no_other_picture_has():
    """«land» is the landscape of the people (folk.js); the two were mixed up once."""
    assert '["Arbeidsflate", "nasjon", ""]' in CODE and not re.search(r'\[1\] === "nasjon"', (SITE / "src" / "folk.js").read_text("utf-8"))


def test_the_figures_have_english_names():
    known = english.read(SITE)["shown"]
    assert [f["title"] for f in P.FIGURES.values() if f["title"] not in known] == [] and [f["note"] for f in P.FIGURES.values() if f["note"] and f["note"] not in known] == []
