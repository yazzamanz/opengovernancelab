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
                      [["§ 5-4", "Virksomhet i filial", ["change"]], ["§ 14-2", "Beregningsgrunnlag", ["add", "change"]]]]
    assert got[0][:5] == [day("2027-01-01"), 0, "law:2026-06-19-40", ["add", "change"], "2027-01-01"], "the first five fields are as before, so the page reads them as before"
    assert got[1][5:] == ["", [["§ 43", None, ["change"]], ["II. Felles regler", None, ["change"]]]], "no title is made up: a section named by its number alone, and a chapter, have none"
    assert got[0][6] != got[1][6]


def test_a_header_that_names_no_part_has_an_empty_list_and_nothing_guessed(tmp_path: Path):
    got = rules.coming(build(tmp_path, [row(None, None, [part(None, stands_under="header", change="starts")], document_id="forskrift:2026-12-18-3110")]))
    assert got == [[day("2027-01-01"), 1, "", ["starts"], "2027-01-01", "", []]]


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
