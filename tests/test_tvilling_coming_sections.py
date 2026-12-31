"""The list of what is coming on /tvilling/ says which sections change and by which act (issue #1365). Two rows of the same law and day that are not
the same change no longer look the same."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish.tvilling import rules
from ogl_publish.tvilling.common import Source, day

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
NODES = [{"id": "law:2015-04-10-17", "t": "law", "name": "Finansforetaksloven"}, {"id": "forskrift:2026-12-18-3110", "t": "forskrift", "name": "Forskrift om noe nytt"}]
ACT = "Lov om endringer i finansforetaksloven mv. (gjennomføring av endringer i kapitalkravsdirektivet, taushetsplikt, overtredelsesgebyr mv.)"


def part(name: str | None, stands_under: str = "section", change: str = "change", title: str | None = None) -> dict[str, Any]:
    return {"id": f"c:{name}", "part": name, "stands_under": stands_under, "change": change, "section_title": title, "number": None}


def build(tmp_path: Path, rows: list[dict[str, Any]]) -> Source:
    data = tmp_path / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "pyramid.json").write_text(json.dumps({"nodes": NODES, "links": []}), "utf-8")
    (data / "coming_changes.json").write_text(json.dumps({"rows": rows}), "utf-8")
    return Source(tmp_path)


def row(act_id: str | None, act_title: str | None, parts: list[dict[str, Any]], document_id: str = "law:2015-04-10-17") -> dict[str, Any]:
    return {"document_id": document_id, "act_id": act_id, "act_title": act_title, "date": "2027-01-01", "parts": parts}


def test_each_row_ends_with_the_title_of_the_act_and_the_parts_in_lovdatas_words(tmp_path: Path):
    got = rules.coming(build(tmp_path, [
        row("law:2026-06-19-40", ACT, [part("§ 5-4", title="Virksomhet i filial"), part("§ 14-2", title="Beregningsgrunnlag"), part("§ 14-2", change="add", title="Beregningsgrunnlag")]),
        row("law:2026-06-19-41", None, [part("§ 43", title="§ 43"), part("II. Felles regler", stands_under="chapter", title="Ikke en paragraf")]),
    ]))
    assert got[0] == [day("2027-01-01"), 0, "law:2026-06-19-40", ["add", "change"], "2027-01-01", ACT,
                      [["§ 5-4", "Virksomhet i filial", ["change"]], ["§ 14-2", "Beregningsgrunnlag", ["add", "change"]]], []]
    assert got[0][:5] == [day("2027-01-01"), 0, "law:2026-06-19-40", ["add", "change"], "2027-01-01"], "the first five fields are as before, so the page reads them as before"
    assert got[1][5:] == ["", [["§ 43", None, ["change"]], ["II. Felles regler", None, ["change"]]], []], "no title is made up: a section named by its number alone, and a chapter, have none"
    assert got[0][6] != got[1][6]


def test_a_header_that_names_no_part_has_an_empty_list_and_nothing_guessed(tmp_path: Path):
    got = rules.coming(build(tmp_path, [row(None, None, [part(None, stands_under="header", change="starts")], document_id="forskrift:2026-12-18-3110")]))
    assert got == [[day("2027-01-01"), 1, "", ["starts"], "2027-01-01", "", [], []]]


def _run(script: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _between(name: str, start: str, end: str) -> str:
    code = (SRC / name).read_text("utf-8")
    return code[code.index(start): code.index(end, code.index(start))]


SECS = _between("flater.js", "  const secsShort = ", "  const evRows = [")


def test_the_page_shows_the_sections_in_a_column_and_all_of_them_with_titles_in_the_details():
    got = _run("const nf = (n) => String(n);\n" + SECS + """
const many = { secs: [["§ 1", "Formål"], ["§ 2", null], ["§ 3", null], ["§ 4", null], ["§ 5", null]] }, none = { secs: [] }, past = { secs: null };
console.log(JSON.stringify([secsShort(many), secsLong(many), secsShort(none), secsLong(none), secsShort(past)]));
""")
    assert got == ["§ 1, § 2, § 3 og 2 til", "§ 1 Formål; § 2; § 3; § 4; § 5", "Ikke oppgitt", "Ingen paragraf er nevnt", "–"]
    code = (SRC / "flater.js").read_text("utf-8")
    assert '{ h: "Paragrafer", wd: 170, v: (r) => secsShort(r) }' in code
    assert ('["Tittel på endringen", r.actTitle || (r.act ? "Ikke i dataene våre: endringen er ikke i Lovdatas åpne filer vi leser" : "Ikke oppgitt")], '
            '["Paragrafer", secsLong(r)]') in code, "an act without a title is one the packs do not hold; Lovdata's note is not said to leave it out"
    assert "Ikke oppgitt i Lovdatas notat" not in code
    assert '"Paragrafer"' in _between("sporsmal.js", 't: "Hva begynner å gjelde 1. januar?"', "act: [")


def test_a_row_says_how_lovdata_writes_of_the_day(tmp_path: Path):
    got = rules.coming(build(tmp_path, [row("forskrift:2026-12-21-3194", None, [{**part("§ 5-3-2"), "timing": "effect"}, {**part("§ 8-10-1"), "timing": "effect"}])]))
    assert got[0][7] == ["effect"]


NEXT = _between("vindu.js", "  // An act as Lovdata writes it", "  dn = (s)").strip().rstrip(",") + ";\n"


def test_the_day_of_the_next_change_says_what_changes_and_where_lovdata_has_it():
    """The owner on 30 December 2026: a column of days alone was read as the days we changed something here."""
    got = _run("const nf = String, M = ['januar'], lawN2 = (n) => n, hrefs = (d) => [null, 'https://lovdata.no/dokument/NL/lov/' + d[4]];\nlet DATA;\nconst " + NEXT.split("\n", 1)[1]
               + _between("kommune.js", "function nextOf(", "const nextSay = ") + """
const docs = [["Domstolloven", 0, 0, 0, "1915-08-13-5"], ["Fiskeforskriften", 1, 0, 0, "2025-12-08-2458"], ["Veglova", 0, 0, 0, "1963-06-21-23"]],
  act = "law:2026-06-19-48", one = (doc, kinds, parts, how = ["in_force"], by = act) => [9, doc, by, kinds, "2027-01-01", by && "Lov om endringer", parts.map((p) => [p, null]), how],
  say = (coming, L, own, only) => { DATA = { docs, coming }; const w = nextOf(L, 9, own, only); return w && [w.name, w.what, w.url, w.from]; };
console.log(JSON.stringify([
  say([one(0, ["change"], ["Kapittel 3", "§ 70", "§ 71"])], [0], 1),
  say([one(1, ["ends"], [], ["in_force"], "")], [1], 1),
  say([one(0, ["repeal"], ["§ 70"]), one(2, ["change"], ["§ 52"])], [0, 2]),
  say([one(0, ["add", "change"], ["§ 70"], ["effect"])], [0], 1),
  say([one(0, ["change"], ["§ 1"]), one(0, ["add"], ["§ 2"], ["in_force"], "law:2026-06-19-41")], [0], 1, "law:2026-06-19-41"),
  say([one(0, ["ends"], ["§ 9"])], [0], 1),
  say([one(0, ["change"], ["§ 1"])], [2], 1),
]));
""")
    lti = "https://lovdata.no/dokument/LTI/lov/2026-06-19-48"
    assert got == [
        ["", "§ 70, § 71 og 1 til endres", lti, "Lov om endringer"],
        ["", "Siste dag den gjelder", "https://lovdata.no/dokument/NL/lov/2025-12-08-2458", ""],
        ["Domstolloven", "§ 70 oppheves, og 1 regel til", lti, "Lov om endringer"],
        ["", "§ 70 får virkning", lti, "Lov om endringer"],
        ["", "§ 2 kommer til", "https://lovdata.no/dokument/LTI/lov/2026-06-19-41", "Lov om endringer"],
        ["", "Siste dag for § 9", lti, "Lov om endringer"],
        None,
    ]


def test_both_tables_show_what_changes_under_the_day():
    for name in ("rader.js", "samme-tid.js"):
        code = (SRC / name).read_text("utf-8")
        assert "tip: NEXTTIP," in code and "nextWhat: (r) => r.nextWhat?.()," in code and code.count("return nextOf(") == 3, name
