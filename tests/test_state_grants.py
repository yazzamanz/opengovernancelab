"""What the state gives each kommune next year: the ministry's annex kept in the repository, the checks that hold it, and the pages. No network."""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import zipfile
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import OPEN_DOCUMENTS, Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import stategrants
from ogl_publish.steps.stategrants import AMOUNTS, CHANGES, faults, rows_of
from ogl_publish.store import load

from test_portal_reader import ROOT
from test_publish import get, make_build
from test_rundskriv_comments_portal import needs_node, render, text

SOURCE = json.loads(stategrants.FILE.read_text("utf-8"))
ROWS = [["1820", "Alstahaug", 300_000, 310_000, -40, 1_050, 700, 500, -60, 400, 250, 2_800, 302_800, 312_800],
        ["1115", "Vestre", 100_000, 100_000, 40, 500, 300, 0, -20, 0, 80, 900, 100_900, 100_900]]
SMALL = {**SOURCE, "about": {**SOURCE["about"], "count": 2}, "kommuner": ROWS, "all": [a + b for a, b in zip(ROWS[0][2:], ROWS[1][2:])]}


def built(folder: Path, source: dict = SMALL):
    return with_grants(make_build(folder), folder, source)


def with_grants(build, folder: Path, source: dict = SMALL):
    path = folder / "state_grant.json"
    path.write_text(json.dumps(source), "utf-8")
    build.inputs.append(Input(name=stategrants.INPUT, path=str(path), source=stategrants.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=stategrants.ATTRIBUTION))
    build.input_sha256[stategrants.INPUT] = sha256_of(path)
    stategrants.run(build, {"fewest_state_grants": 2})
    return build


def test_the_file_in_the_repository_is_the_whole_annex():
    assert faults(SOURCE) == [] and len(SOURCE["kommuner"]) == 357
    oslo = rows_of(SOURCE)[0]
    assert (oslo["region_code"], oslo["proposed"], oslo["correction"], oslo["change"], oslo["rammetilskudd"]) == ("0301", 22_587_682, -20_713, 220_161, 22_807_843)
    assert all(r["correction"] for r in rows_of(SOURCE))   # the error touched every kommune, so the proposal is nobody's grant


@pytest.mark.parametrize("change", [
    lambda s: s["about"].update(count=3), lambda s: s["about"].update(dated="desember"), lambda s: s["about"].update(annex_url="https://example.no/"), lambda s: s["kommuner"][1].__setitem__(0, "1820"),
    lambda s: s["kommuner"][0].__setitem__(4, -140), lambda s: s["kommuner"][0].__setitem__(13, 310_000), lambda s: s["all"].__setitem__(1, 1), lambda s: s["columns"].reverse()])
def test_a_table_that_does_not_add_up_stops_the_build(tmp_path: Path, change):
    source = copy.deepcopy(SMALL)
    change(source)
    build = built(tmp_path, source)
    assert [c["check"].split(":")[0] for c in build.checks if not c["passed"]] == ["state grant"] and "state_grant_year" not in build.tables


def test_the_grant_is_the_corrected_one_on_every_surface(tmp_path: Path):
    served = load(built(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    body = get(Api(served), "/v1/kommuner/1820")
    found = body["data"]["state_grants"]
    assert (found["year"], found["rammetilskudd"], found["proposed"], found["correction"], found["all_kommuner"]["rammetilskudd"]) == (2027, 312_800, 310_000, -40, 413_700)
    assert len(body["caveats"]) == len(body["caveats_nb"]) and "rettelsen står på en egen linje" in " ".join(body["caveats_nb"]) and stategrants.INPUT in {p["input"] for p in body["provenance"]}
    export(served, tmp_path / "dist", ROOT / "site" / "portal")
    assert json.loads((tmp_path / "dist/data/kommune/1820.json").read_text("utf-8"))["state_grants"] == found
    page = " ".join(re.sub(r"<[^>]+>", " ", (tmp_path / "dist/les/kommune/1820.html").read_text("utf-8")).split())
    assert "Alstahaug får 312,8 millioner kroner i rammetilskudd i 2027. Det er 2,8 millioner kroner mer enn i regjeringens forslag fra oktober." in page and "Av endringene er 1,6 millioner kroner" in page
    assert set(CHANGES) < set(AMOUNTS)


def workbook(path: Path, words: dict[int, str] | None = None) -> Path:
    tool = _tool()
    key = [f"{said} (1000 kr)." for _, said in tool.KEY]
    for number, text in (words or {}).items():
        key[number - 1] = text
    rows = [[f"Kol.{n}:" if n != 1 else "Kol. 1:", text] for n, text in enumerate(key, 1)] + [["1820 Alstahaug", *map(str, ROWS[0][2:])], ["Sum ekskl. fordelt gjennom året", *map(str, ROWS[0][2:])], ["Sum ", "9"]]
    shared = [cell for row in rows for cell in row]
    cells, n = [], 0
    for r, row in enumerate(rows, 1):
        cells.append(f'<row r="{r}">' + "".join(f'<c r="{chr(65 + c)}{r}" t="s"><v>{n + c}</v></c>' for c in range(len(row))) + "</row>")
        n += len(row)
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with zipfile.ZipFile(path, "w") as book:
        book.writestr("xl/sharedStrings.xml", f"<sst {ns}>" + "".join(f"<si><t>{s}</t></si>" for s in shared) + "</sst>")
        book.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>{''.join(cells)}</sheetData></worksheet>")
    return path


def _tool():
    spec = importlib.util.spec_from_file_location("state_grant_from_annex", ROOT / "scripts" / "state_grant_from_annex.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


def test_the_annex_is_read_by_its_own_key_and_a_new_layout_is_refused(tmp_path: Path):
    found = _tool().read(workbook(tmp_path / "a.xlsx"))
    assert found["kommuner"] == [ROWS[0]] and found["all"] == ROWS[0][2:] and tuple(found["columns"][2:]) == AMOUNTS and faults(found, 1) == []
    with pytest.raises(ValueError, match="column 3"):
        _tool().read(workbook(tmp_path / "b.xlsx", {3: "Noe annet (1000 kr)."}))


@needs_node
@pytest.mark.parametrize(("row", "words"), [
    (ROWS[0], ["Alstahaug får 313 millioner kroner i rammetilskudd. Det er 2,8 millioner kroner mer enn regjeringen foreslo", "for lavt i budsjettet", "Rettelsen gir Alstahaug 40 000 kroner mindre.", "−40"]),
    ([*ROWS[0][:4], -4_840, *ROWS[0][5:11], -2_000, 300_800, 308_000], ["2,0 millioner kroner mindre enn regjeringen foreslo", "for høyt i budsjettet"])])
def test_the_page_says_which_way_the_grant_went(tmp_path: Path, row, words):
    whole = {"state_grants": {**SOURCE["about"], **dict(zip(AMOUNTS, row[2:]))}}
    said = " ".join(text(render("statePart", {"__args": [whole, "Alstahaug"]})).replace("\xa0", " ").split())
    assert [w for w in words if w not in said] == [], said
