"""The connector tvilling_pack (issue #1153): shapes, what each source's answer is read as, and a pack that is whole or is not used. No test asks a site."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import tarfile
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

import pytest
import yaml

from ogl_publish.tvilling.common import Files, Source
from ogl_publish.tvilling.pack import FILES, PARTS, Pack
from tvilling_pack import __main__ as program
from tvilling_pack import energy, ks, nature, places, shape, statistics
from tvilling_pack.web import SourceError, Web, blocks

TODAY = date(2026, 12, 28)
ROOT = Path(__file__).resolve().parents[1]


class Answers(Web):
    """Gives what a test has written down, by a part of the address."""

    def __init__(self, answers: dict[str, Any]) -> None:
        super().__init__(None)
        self.answers = answers

    def bytes(self, address: str, timeout: float = 120.0, headers: dict[str, str] | None = None) -> bytes:
        found = next((answer for part, answer in self.answers.items() if part in address), None)
        if found is None:
            raise SourceError(f"no answer for {address}")
        return found if isinstance(found, bytes) else json.dumps(found).encode()


# --- shapes

def points(numbers: list[int]) -> list[tuple[int, int]]:
    x, y = numbers[:2]
    out = [(x, y)]
    for dx, dy in zip(numbers[2::2], numbers[3::2]):
        x, y = x + dx, y + dy
        out.append((x, y))
    return out


def test_a_ring_is_closed_and_a_small_one_is_left_out():
    square = [(0, 0), (100, 0), (100, 100), (0, 100), (0, 0)]
    assert points(shape.ring(square, 5)) == square and shape.ring(square, 5, least=20_000) is None


def test_a_narrow_area_is_not_thinned_away():
    """On a map a place that is gone looks like a place that never was."""
    assert shape.ring([(0, 0), (1000, 0), (1000, 90), (0, 90), (0, 0)], 260, least=30_000) is not None


def test_the_side_two_areas_share_is_no_border():
    left, right = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)], [(10, 0), (20, 0), (20, 10), (10, 10), (10, 0)]
    (border,) = shape.outline([left, right])
    assert set(border) == {(0, 0), (10, 0), (20, 0), (20, 10), (10, 10), (0, 10)} and not any({a, b} == {(10, 0), (10, 10)} for a, b in zip(border, border[1:]))


def test_pieces_of_a_road_are_joined_and_a_crossing_is_not_passed():
    assert shape.joined([[(0, 0), (1, 0)], [(2, 0), (1, 0)]]) == [[(0, 0), (1, 0), (2, 0)]]
    assert len(shape.joined([[(0, 0), (1, 0)], [(1, 0), (2, 0)], [(1, 0), (1, 5)]])) == 3


def test_neighbours_still_meet_after_thinning():
    bend = [(10, y) if y % 2 else (11, y) for y in range(1, 10)]
    left = [[(0, 0), (10, 0), *bend, (10, 10), (0, 10), (0, 0)]]
    right = [[(10, 0), (20, 0), (20, 10), (10, 10), *bend[::-1], (10, 0)]]
    above = [[(0, 10), (10, 10), (20, 10), (20, 20), (0, 20), (0, 10)]]
    below = [[(0, -9), (20, -9), (20, 0), (10, 0), (0, 0), (0, -9)]]
    thin = shape.thin_together([left, right, above, below], 3)
    assert set(thin[0][0]) & set(thin[1][0]) == {(10, 0), (10, 10)} and not set(bend) & (set(thin[0][0]) | set(thin[1][0]))


# --- sources

def ssb(table: str, **axes: list[str]) -> dict[str, Any]:
    size = [len(codes) for codes in axes.values()]
    count = 1
    for n in size:
        count *= n
    return {"class": "dataset", "label": f"{table}: x", "id": list(axes), "size": size, "value": list(range(count)), "dimension": {name: {"category": {"index": {c: i for i, c in enumerate(codes)}, "label": {}}} for name, codes in axes.items()}}


def test_money_by_age_has_the_edges_of_ssb():
    web = Answers({"10942": ssb("10942", HovedLikning=["25", "31"], Alder=["17+", "17-24", "80+"], ContentsCode=["GjAlle"], Tid=["2025"])})
    assert statistics.money_by_age(web) == {"tax": {"year": 2025, "ages": [[17, 24, 1], [80, None, 2]]}, "pen": {"year": 2025, "ages": [[17, 24, 4], [80, None, 5]]}}


def test_the_money_of_the_bydeler_says_which_years_it_is_for():
    """The page puts no year on it by itself: a year SSB has not published yet would get another year's name."""
    kinds = ["MedianBtoInnt", "MedianGjeld", "MedianBtoFormue"]
    web = Answers({"10826/metadata": {"dimension": {"Region": {"category": {"label": {"030101a": "Gamle Oslo"}}}}},
                   "10826": ssb("10826", Region=["030101a"], Alder=["010", "085"], ContentsCode=["Personer"], Tid=["2016", "2017"]),
                   "05854": ssb("05854", Region=["030101a"], Alder=["999D"], ContentsCode=kinds, Tid=["2015", "2016"])})
    _, money = statistics.bydeler(web, {"030101": [[0, 0]]}, 2017)
    assert money == {"years": ["2015", "2016"], "of": {"030101a": [[0, 1], [2, 3], [4, 5]]}}


def test_the_electricity_says_which_month_it_begins_with_and_which_year_a_share_is_from():
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    seconds = [start + 900 * i for i in range(2 * energy.QUARTERS_A_WEEK)]
    empty = {"unix_seconds": [], "countries": []}
    web = Answers({"start=2026-01-01": {"unix_seconds": seconds, "countries": [{"name": link["api"], "data": [-1.0] * len(seconds)} for link in energy.LINKS]}, "cbpf": empty})
    said = energy.cables(web, date(2026, 1, 14))
    months = said["links"][0]["m"]
    assert said["m0"] == "2015-01" and len(months) == 12 * 12 and months.index([1344.0 / 4, 0.0]) == 11 * 12  # January 2026, eleven years after the first month
    assert all((link["av"] is None) == (link["av_y"] is None) for link in said["links"])


def test_a_kostra_grouping_without_its_kommuner_is_passed_over():
    """SSB published the groups of 2026 before the table of which kommuner they hold."""
    table = {"name": "KOSTRA - kommunegruppering 2020 - Kommuneinndeling 2026", "_links": {"self": {"href": "https://ssb/correspondencetables/9"}}}
    web = Answers({"classifications/112": {"versions": [{"id": 1, "validFrom": "2020-01-01"}, {"id": 2, "validFrom": "2026-01-01"}]},
                   "versions/2": {"name": "ny", "correspondenceTables": [], "classificationItems": []},
                   "versions/1": {"name": "gammel", "correspondenceTables": [table], "classificationItems": [{"code": "EKG12", "name": "Gruppe 12", "notes": "Store\n"}]},
                   "correspondencetables/9": {"correspondenceMaps": [{"sourceCode": "EKG12", "targetCode": "1103"}]}})
    assert statistics.kostra_groups(web, 2026) == {"version": "gammel, kommuner i 2026", "of": {"1103": 12}, "names": {12: "Store"}}


def test_an_old_name_leads_to_the_kommuner_of_today_through_every_change():
    changes = [{"oldCode": "1624", "oldName": "Rissa", "newCode": "5023"}, {"oldCode": "5023", "oldName": "Rissa", "newCode": "5054"}, {"oldCode": "9", "oldName": "Borte", "newCode": "8"}]
    assert statistics.earlier_names(Answers({"changes": {"codeChanges": changes}}), ["5054"], 2026) == {"Rissa": ["5054"]}


def kindergarten(name: str, kind: str = "OrdinærBarnehage") -> list[Any]:
    fields = {"barnehagenavn": name, "barnehagetype": kind, "kommunenummer": "0301", "antallBarn": "4", "antallAnsatte": "1", "eierforhold": "Privat"}
    return places._kindergarten("".join(f"<app:{k}>{v}</app:{k}>" for k, v in fields.items()), 1234, 5678)


@pytest.mark.parametrize("row", [kindergarten("Kari Hansens familiebarnehage", "Familiebarnehage"), kindergarten("Solstua v/ Kari Hansen"), kindergarten("Kari Hansen ENK")])
def test_somebodys_home_has_no_name_and_no_count_and_no_exact_place(row: list[Any]):
    assert row == ["Familiebarnehage", 1200, 5700, "0301", None, None, "Familiebarnehage", "Privat"]


def test_an_ordinary_barnehage_keeps_its_name():
    assert kindergarten("Barnas Have V/ Færder kommune")[:6] == ["Barnas Have V/ Færder kommune", 1234, 5678, "0301", 4, 1]


def test_the_species_are_read_however_the_field_is_spelled():
    row = {"art_norsk_1": "615 BRISLING", "tidsstart_1": "AUG", "tidsstopp_1": "DES", "art_norsk2": "1022 TORSK", "tidsstart2": "JAN", "tidsslutt2": None}
    assert nature._species(row) == [("Brisling", "AUG", "DES"), ("Torsk", "JAN", None)]


def test_a_fact_sheet_without_a_place_is_left_out_and_tonnes_are_read():
    about = {"name": "Kolsvik", "raastoffbetydning": "ikkeVurdert", "websub_ntext": "Gull", "okey": "2182"}
    page = "<p>Grader øst 12.6</p><p>Grader nord 65.1</p><p>Kommune Bindal (1811)</p><p>Aktivitet Prøvedrift</p><p>Gjenværende ressurs 850 kilotonn</p>"
    assert nature._sheet(page, about, 0)[3:] == [0, 0, "Gull", "Bindal", "Prøvedrift", 850, None, 2182] and nature._sheet("<p>Kommune Bindal (1811)</p>", about, 0) is None


def test_ngu_is_not_asked_when_its_robots_txt_cannot_be_read_or_says_no():
    with pytest.raises(SourceError):
        nature.critical_minerals(Answers({"mapserver": b"<kml/>"}))
    with pytest.raises(SourceError, match="closes"):
        nature.critical_minerals(Answers({"robots.txt": b"User-agent: *\nDisallow: /mapserver", "mapserver": b"<kml/>"}))


def test_oil_series_stops_at_the_last_year_that_is_over():
    made = {str(year): [0, 0, 0, 0, year - 2000.0] for year in range(2020, 2027)}
    said = energy.oil_series(made, 2026)
    assert (said["y"], said["last"], said["v"][-1]) == (2020, 2025, 25.0)
    with pytest.raises(SourceError, match="without a figure"):
        energy.oil_series({k: v for k, v in made.items() if k != "2022"}, 2026)


def workbook(rows: list[list[Any]]) -> bytes:
    text = sorted({c for row in rows for c in row if isinstance(c, str)})
    cell = lambda c, r, v: "" if v is None else f'<c r="{chr(65 + c)}{r}" t="s"><v>{text.index(v)}</v></c>' if isinstance(v, str) else f'<c r="{chr(65 + c)}{r}"><v>{v}</v></c>'  # noqa: E731
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as book:
        book.writestr("xl/workbook.xml", f'<workbook {main} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="A" r:id="r1"/></sheets></workbook>')
        book.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
        book.writestr("xl/sharedStrings.xml", f"<sst {main}>" + "".join(f"<si><t>{t}</t></si>" for t in text) + "</sst>")
        book.writestr("xl/worksheets/sheet1.xml", f"<worksheet {main}><sheetData>" + "".join(f'<row r="{r}">' + "".join(cell(c, r, v) for c, v in enumerate(row)) + "</row>" for r, row in enumerate(rows, 1)) + "</sheetData></worksheet>")
    return out.getvalue()


HEAD = ["Kommune-nummer", "Barnehage", "SFO/AKS", "Egenandel praktisk bistand", "Egenandel langtidsopphold institusjon", "Formuesgrunnlag for eiendomsskatt"]


def test_what_a_kommune_has_told_ks_is_read_by_the_heading():
    how = [None, *["Påkoblingsmåte"] * 5]
    web = Answers({"Oversikt": workbook([HEAD, [None], how, [301.0, "Visma Flyt Barnehage", "IST", None, "KS Fiks", "noe annet"], ["1103", "Vigilo", None, None, None, None], ["Sum", "Vigilo"]])})
    said = {row["title"]: (row["kommuner"], row["for"]) for row in ks.systems(web)}
    assert said == {"Visma Flyt Barnehage": (["0301"], ["barnehage"]), "IST Barnehage": (["0301"], ["SFO"]), "Vigilo": (["1103"], ["barnehage"]), "Fiks skatte- og inntektsopplysninger": (["0301"], ["sykehjem"])}


def test_an_overview_with_other_columns_is_not_guessed_at():
    with pytest.raises(SourceError, match="other columns"):
        ks.systems(Answers({"Oversikt": workbook([["Kommune-nummer", "Skole"], [None], [None, "Påkoblingsmåte"]])}))


def test_a_description_that_is_cut_ends_with_a_whole_sentence():
    assert ks._whole_sentences("Fiks", "Fiks gir innsyn. Tjenesten er lag…") == "Fiks gir innsyn."
    assert ks._whole_sentences("Fiks", "En lang setning uten slutt…").endswith(" …")


def test_blocks_reads_each_feature_of_a_name():
    text = '<app:Bane gml:id="a"><app:x>1</app:x></app:Bane><app:Banen gml:id="b"></app:Banen><app:Bane gml:id="c"></app:Bane>'
    assert len(list(blocks(text.encode(), "Bane"))) == 2


# --- the pack

def jobs(monkeypatch: pytest.MonkeyPatch, **made: Any) -> None:
    def of(content: Any) -> Any:
        def run() -> Any:
            if isinstance(content, Exception):
                raise content
            return content
        return run
    monkeypatch.setattr(program, "jobs", lambda web, today: {name: of(content) for name, content in made.items()})


def test_every_source_brings_only_what_the_page_reads_and_together_they_bring_all():
    names = set(program.jobs(Web(), TODAY))
    assert names == set(program.SOURCES) and set(program.MARKS) <= names


def test_a_pack_is_made_and_read_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    jobs(monkeypatch, oil=({"oil.json": {"f": []}}, {}), groups=({}, {"kostra_groups": {"of": {}}}), ks=({}, {"ks": {"catalogue": []}}))
    assert program.make(tmp_path / "a", None, Web(), TODAY) == 0
    packed = (tmp_path / "a" / program.FILE).read_bytes()
    assert program.read("x", tmp_path / "b", TODAY, lambda address: packed) == 0
    pack = Pack(tmp_path / "b")
    assert pack.names == ["oil.json"] and set(pack.parts) == {"kostra_groups", "ks"} and pack.read_on == "2026-12-28"
    assert {source["publisher"] for source in pack.sources} == {"Sokkeldirektoratet", "SSB", "KS Digital"} and all(source["url"] and source["read_on"] for source in pack.sources)
    assert [(mark["review_status"], bool(mark["generated_by"])) for mark in pack.ai] == [("unreviewed", True)]


def test_a_source_that_fails_is_missing_the_first_time_and_kept_with_its_day_after_that(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    jobs(monkeypatch, oil=({"oil.json": {"f": [1]}}, {}), groups=SourceError("down"))
    assert program.make(tmp_path / "a", None, Web(), date(2026, 11, 28)) == 0
    before = tmp_path / "a" / "unpacked"
    assert [row["job"] for row in json.loads((before / "pack.json").read_text())["not_read"]] == ["groups"]
    jobs(monkeypatch, oil=SourceError("down"), groups=({}, {"kostra_groups": {}}))
    assert program.make(tmp_path / "b", before, Web(), TODAY) == 0
    said = json.loads((tmp_path / "b" / "unpacked" / "pack.json").read_text())
    assert said["jobs"]["oil"]["read_on"] == "2026-11-28" and {s["publisher"]: s["read_on"] for s in said["sources"]}["Sokkeldirektoratet"] == "2026-11-28"
    pack = Pack(tmp_path / "b" / "unpacked")
    assert said["read_on"] == "2026-12-28" and pack.read_on == "2026-11-28" and pack.file_days == {"oil.json": "2026-11-28"}  # no figure looks newer than it is
    assert program.make(tmp_path / "c", before, Web(), date(2027, 6, 1)) == 0  # then it is too old to be used again
    assert "oil" not in json.loads((tmp_path / "c" / "unpacked" / "pack.json").read_text())["jobs"]


def test_nothing_is_written_when_no_source_answers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    jobs(monkeypatch, oil=SourceError("down"))
    assert program.make(tmp_path / "a", None, Web(), TODAY) == 1 and not (tmp_path / "a").exists()


def archive(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data))
    return out.getvalue()


@pytest.mark.parametrize("files", [
    {"../out.json": b"{}"}, {"a/b.json": b"{}"}, {"script.js": b""}, {"oil.json": b"{}"},
    {"pack.json": json.dumps({"read_on": "2026-12-28", "checksums": {"oil.json": "0"}}).encode(), "oil.json": b"{}"},
])
def test_a_pack_that_is_not_what_it_should_be_is_not_unpacked(tmp_path: Path, files: dict[str, bytes]):
    assert program.read("x", tmp_path / "b", TODAY, lambda address: archive(files)) == 1
    assert not list(tmp_path.rglob("*.js*"))


def test_an_old_pack_and_one_that_is_not_made_yet_are_no_error_and_leave_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    jobs(monkeypatch, oil=({"oil.json": {}}, {}))
    program.make(tmp_path / "a", None, Web(), date(2026, 1, 1))
    packed = (tmp_path / "a" / program.FILE).read_bytes()
    assert program.read("x", tmp_path / "b", TODAY, lambda address: packed) == 0 and "TOO OLD" in capsys.readouterr().out and not list((tmp_path / "b").glob("*"))

    def gone(address: str) -> bytes:
        raise SourceError("gone") from HTTPError(address, 404, "Not Found", None, None)  # type: ignore[arg-type]
    assert program.read("x", tmp_path / "c", TODAY, gone) == 0 and "NO PACK YET" in capsys.readouterr().out


def test_the_export_adds_what_the_build_has(tmp_path: Path):
    (tmp_path / "pack").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "pack" / "pack.json").write_text("{}")
    (tmp_path / "pack" / "oil.json").write_text('{"f":[]}')
    (tmp_path / "pack" / "lag-ref.json").write_text('{"oil":{"y":2024,"v":[1,2],"last":2025},"farm":{"y":1976,"v":[]}}')
    (tmp_path / "data" / "state_budget.json").write_text('{"balance":[{"year":2027,"petroleum_income":603606900000}]}')
    (tmp_path / "data" / "simulator.json").write_text('{"base_year":2026,"oil":{"forecast":[3,4]}}')
    Pack(tmp_path / "pack").copy(Files(tmp_path / "t"), Source(tmp_path))
    assert json.loads((tmp_path / "t" / "oil.json").read_text()) == {"f": [], "money": {"2027": 603.6}}
    assert json.loads((tmp_path / "t" / "lag-ref.json").read_text())["oil"]["v"] == [1, 2, 3, 4]


def test_what_a_full_run_brings_is_what_the_page_lists():
    """The jobs name their files here, so that a new one is not forgotten in the list the page reads its words from."""
    brought = {"base.json", "krets-*.json", "bydel2.json", "oil.json", *(f"lag-{name}.json" for name in ("kabel", "ref", "hydro", "wind", "grid", "zone", "farm", "area", "fish", "gear", "spawn", "dep", "min", "right", "skole", "bhg", "brann", "tilf"))}
    assert brought == set(FILES) and set(PARTS) == {"ages", "money_by_age", "administration", "bydeler", "kostra_groups", "earlier_names", "ks"}


# --- the build script

def test_a_night_without_the_pack_still_publishes(tmp_path: Path):
    script = (ROOT / "scripts/netlify_build.sh").read_text("utf-8")
    part = script[script.index('step "the pack for /tvilling/ from the monthly job"'):script.index("# Has the new build quietly lost something")]
    run = 'set -euo pipefail\nstep() { :; }\n' + part + 'echo "ARGS" ${surfaces[@]+"${surfaces[@]}"}\n'
    env = {"PATH": os.environ["PATH"], "WORK": str(tmp_path), "PYTHON": "false"}
    without = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert without.returncode == 0 and without.stdout.splitlines() == ["NO PACK FOR /tvilling/ in this build.", "ARGS"]
    (tmp_path / "tvilling-pack").mkdir()
    (tmp_path / "tvilling-pack" / "pack.json").write_text("{}", "utf-8")
    given = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert given.returncode == 0 and given.stdout.splitlines() == [f"ARGS --tvilling-pack {tmp_path}/tvilling-pack"]
    (export,) = [line for line in script.splitlines() if "-m ogl_publish export" in line]
    assert '${surfaces[@]+"${surfaces[@]}"}' in export


def test_the_workflow_reads_other_sites_without_a_token_that_can_write():
    flow = yaml.safe_load((ROOT / ".github/workflows/tvilling-pack.yml").read_text("utf-8"))
    make, keep = flow["jobs"]["make"], flow["jobs"]["keep"]
    assert flow["permissions"] == {"contents": "read"} and "permissions" not in make and "env" not in make and keep["permissions"] == {"contents": "write"}
    assert "default_branch" in make["if"] and keep["needs"] == "make" and not any("actions/checkout" in s.get("uses", "") for s in keep["steps"])
    assert all(re.search(r"@[0-9a-f]{40}$", s["uses"]) for s in make["steps"] + keep["steps"] if "uses" in s)
    assert keep["env"]["TAG"] == "tvilling-pack" and program.STORED.endswith(f"/tvilling-pack/{program.FILE}") and flow[True]["schedule"] == [{"cron": "41 3 3 * *"}]
