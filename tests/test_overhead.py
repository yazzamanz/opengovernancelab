"""How much of what the public sector spends is administration (issue #1088): what is asked of SSB, the sorting by AI, the tables, the route and the view in the Twin."""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from ogl_publish import overhead as O
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, OVERHEAD_IS, OVERHEAD_SERVICES, OVERHEAD_SORTED, Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.portal import page
from ogl_publish.steps import overhead as step
from ogl_publish.store import load
from public_services.http import SourceError
from ssb_pxweb import public_work
from ssb_pxweb.__main__ import STATE_FILE, run_state_services
from test_accessibility_check import NODE
from test_kommune_brief import DRAFTS, with_briefs
from test_portal_layout import CHROME
from test_publish import get
from test_ssb_state_services import EVERY, YEARS, ssb

SRC = Path(__file__).resolve().parents[1] / "site/portal/src"
MARKS = {"written_on": "2026-12-27", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed"}
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
# SSB's codes with a figure each, in million kroner: the kinds add up to E. The state gives the kommuner 30, so the whole is 30 less than the parts.
SPENDING = {"C_OFF": {"E": 270, "B1": 95, "B2": 40, "B3": 20, "B4": 8, "B5": 12, "B6": 70, "B7": 10, "B8": 9, "B9": 1, "D": 5, "W1": 5},
            "6100": {"E": 200, "B1": 38, "B2": 20, "B3": 10, "B4": 4, "B5": 8, "B6": 65, "B7": 8, "B8": 36, "B812": 30, "B9": 4, "D": 7, "W1": 2},
            "6500": {"E": 100, "B1": 57, "B2": 20, "B3": 10, "B4": 4, "B5": 4, "B6": 5, "B7": 2, "B8": 3, "B9": 0, "D": -5, "W1": 3}}
# The occupation: how many and their average pay, in the state and in the kommuner. The last has no pay in the kommuner, and nobody works in it in the state.
JOBS = {"0-9": ((40, 50), (60, 50)), "2221": ((20, 40), (40, 50)), "2422": ((10, 60), (10, 50)), "1120": ((10, 60), (5, 60)), "0000": (None, (5, None))}
SORTED = {"2221": "folk", "2422": "sak", "1120": "ledelse"}


def record(line: str, cell: dict, value, labels: dict | None = None, before=1) -> dict:
    return {"type": "public_work", "id": line + str(sorted(cell.items())), "line": line, "table": public_work.LINES[line]["table"], "cell": cell, "labels": {k: v for k, v in cell.items()} | (labels or {}),
            "years": {"2024": before, "2025": value}, "provenance": {"source_url": "https://data.ssb.no/" + line}}


def records() -> list[dict]:
    rows = [record("spending", {"Art": art, "Sektor": who, "ContentsCode": "Belop"}, v) for who, kinds in SPENDING.items() for art, v in kinds.items()]
    rows += [record("wages", {"NACE": nace, "ContentsCode": what}, v) for nace, of in {"nr24_": {"LKostnader": 40, "Timeverk": 80}, "nr25_": {"LKostnader": 60, "Timeverk": 120}}.items() for what, v in of.items()]
    for code, sectors in JOBS.items():
        for who, of in zip(("6100", "6500"), sectors, strict=True):
            rows += [record("occupations", {"MaaleMetode": how, "Yrke": code, "Sektor": who, "ContentsCode": "Manedslonn"}, v, {"Yrke": "Yrke " + code}) for how, v in zip(("11", "02"), of or (), strict=False)]
    rows += [record("dental", {"KOKyrkesgrupper0000": code, "ContentsCode": "KOSavtalteaarsve0000"}, v, {"KOKyrkesgrupper0000": words}) for code, v, words in (("TOT", 100, "I alt"), ("06", 4, "Ledere"), ("99", 6, "Administrasjon og service"))]
    rows += [record("upper_secondary", {"ContentsCode": code}, v, {"ContentsCode": words}, before) for code, v, words, before in (("KOSarsvivgo0000", None, "Avtalte årsverk (antall)", 80), ("KOSarsvled0000", 9, "Avtalte årsverk ledere (antall)", 8))]
    return rows


def draft(code: str, group: str, **change) -> dict:
    return {"id": f"occupation-{code}", "kind": O.KIND, **MARKS, "code": code, "group_id": group, **change}


def built(folder: Path, *lines: dict, rows: list[dict] | None = None):
    build = with_briefs(folder, *(lines or [draft(*pair) for pair in SORTED.items()]))
    path = folder / "ssb.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in (records() if rows is None else rows)), "utf-8")
    build.inputs.append(Input(name=step.SSB, path=str(path), source="ssb", licence="CC-BY-4.0", licence_verified=False, attribution="Kilde: SSB"))
    build.input_sha256[step.SSB] = sha256_of(path)
    step.run(build, {})
    return build


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


# ---- SSB ----
@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setitem(EVERY, "Yrke", ["0-9", "2", "22", "2221", "2422", "0110"])
    monkeypatch.setitem(YEARS, "top(3)", ["2024", "2025"])


def test_every_cell_keeps_its_codes_and_ssbs_words_and_only_whole_occupations_are_kept(fake, tmp_path: Path):
    manifest = run_state_services(tmp_path, "2026-12-28T12:00:00Z", ssb)
    rows = [r for r in map(json.loads, (tmp_path / STATE_FILE).read_text("utf-8").splitlines()) if r["type"] == public_work.RECORD]
    assert manifest["public_work"] == len(rows) and manifest["public_work_failed"] is None and {r["line"] for r in rows} == set(public_work.LINES)
    assert {r["cell"]["Yrke"] for r in rows if r["line"] == "occupations"} == {"0-9", "2221", "2422", "0110"}
    dental = [r for r in rows if r["line"] == "dental"]
    assert [r["labels"]["KOKyrkesgrupper0000"] for r in dental] == ["navn TOT", "navn 06", "navn 99"] and all(set(r["years"]) == {"2024", "2025"} for r in dental)


def test_a_table_that_has_changed_takes_only_this_with_it(fake, tmp_path: Path):
    def changed(url: str) -> dict:
        if "/11418/" in url:
            raise SourceError("SSB table 11418: gone")
        return ssb(url)
    manifest = run_state_services(tmp_path, "2026-12-28T12:00:00Z", changed)
    assert manifest["ok"] and manifest["public_work"] == 0 and manifest["public_work_failed"] == "SSB table 11418: gone"
    with pytest.raises(SourceError, match="dental has no figure"):
        public_work.read("2026-12-28T12:00:00Z", lambda url: ssb(url, missing="14528"))


# ---- the build ----
def test_the_kinds_add_up_and_own_building_work_is_pay_and_not_investment():
    rows = {r["id"]: r for r in O.spending_rows(records(), "2025")}
    assert rows["all:wages"]["million_kroner"] == 95 + 5 and rows["all:invested"]["million_kroner"] == 20 + 5 - 5 and rows["all:sent_on"]["million_kroner"] == 9 + 1
    for who in ("all", "state", "local"):
        assert sum(rows[f"{who}:{kind}"]["million_kroner"] for kind in O.KINDS) == rows[f"{who}:total"]["million_kroner"]
    assert rows["state:to_local"]["million_kroner"] == 30 and "all:to_local" not in rows and "local:to_local" not in rows
    assert (rows["all:wages"]["million_hours"], rows["state:wages"]["million_hours"], rows["all:cash"]["million_hours"]) == (200, 80, None)


def test_the_pay_is_shared_by_number_and_pay_and_the_hours_by_number_only():
    rows = {r["id"]: r for r in O.occupation_rows(records(), {c: {"group_id": g} for c, g in SORTED.items()}, "2025")}
    assert set(rows) == {"0000", "1120", "2221", "2422"} and rows["0000"]["group_id"] == "ukjent"   # all occupations together is no occupation
    whole = 20 * 40 + 10 * 60 + 10 * 60
    assert rows["2221"]["state_million_kroner"] == round(40 * 800 / whole, 3) and rows["2221"]["state_million_hours"] == 80 * 20 / 40
    local = 40 * 50 + 10 * 50 + 5 * 60 + 5 * 50   # where SSB gives no pay, the average of the sector stands
    assert rows["0000"]["local_million_kroner"] == round(60 * 250 / local, 3) and rows["0000"]["state_full_time"] == 0
    groups = O.groups_of(rows.values())
    assert sum(g["million_kroner"] for g in groups["state"].values()) == pytest.approx(40, abs=0.2) and groups["local"]["sak"]["full_time"] == 10


def test_a_service_is_shown_for_the_newest_year_it_has_and_names_the_roles_counted():
    rows = {r["id"]: r for r in O.service_rows(records())}
    assert set(rows) == {"dental", "upper_secondary"}
    assert (rows["dental"]["year"], rows["dental"]["administration"], rows["dental"]["counted"]) == ("2025", 10, ["Ledere", "Administrasjon og service"])
    assert rows["upper_secondary"]["year"] == "2024" and rows["upper_secondary"]["counted"] == ["Avtalte årsverk ledere"]   # SSB has no figure for all of the staff in 2025


def test_the_route_and_the_file_have_the_figures_and_the_mark(tmp_path: Path):
    build = built(tmp_path)
    unsorted = "public work: hardly any of the pay is in occupations nobody has sorted"
    assert failed(build) == [unsorted]   # five of a hundred have an unknown occupation in this small example, and a page like that would mislead
    build.checks = [c for c in build.checks if c["passed"]]
    assert build.notes["overhead"]["not_sorted"] == ["0000"] and build.notes["overhead"]["services_without_figures"] == ["care", "child_welfare", "hospitals", "kindergartens"]
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/overhead")
    assert body["data"] == json.loads((tmp_path / "dist/data/overhead.json").read_text("utf-8"))
    data = body["data"]
    assert data["year"] == "2025" and data["million_kroner"]["all"]["total"] == 270 and data["million_hours"] == {"all": 200, "state": 80, "local": 120}
    assert data["mark"] == "Sortert av KI (Prøvemodell 1, 2026-12-27). Ikke validert." and data["review_status"] == "unreviewed" and body["statements"]["review_status"] == "unreviewed"
    assert [g["id"] for g in data["groups"] if g["administration"]] == ["sak", "ledelse", "stotte"] and len(data["occupations"]) == 4
    assert body["caveats"] == [OVERHEAD_IS, OVERHEAD_SORTED, OVERHEAD_SERVICES] and all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in body["caveats"])
    assert "not a possible saving" in OVERHEAD_SORTED and "ikke en mulig innsparing" in NORWEGIAN[OVERHEAD_SORTED]


@pytest.mark.parametrize("line, check", [
    (draft("2221", "folk", review_status="reviewed"), "names its model"), (draft("2221", "folk", generated_by={"model": "", "version": "1"}), "names its model"), (draft("2221", "helse"), "names a group there is")])
def test_a_line_without_its_marks_or_with_an_unknown_group_stops_the_build(tmp_path: Path, line: dict, check: str):
    assert any(check in name for name in failed(built(tmp_path, line, draft("2422", "sak"))))


def test_an_occupation_sorted_twice_and_kinds_that_do_not_add_up_stop_the_build(tmp_path: Path):
    assert any("sorted twice" in name for name in failed(built(tmp_path, draft("2221", "folk"), draft("2221", "sak", id="occupation-2221-b"))))
    rows = records()
    next(r for r in rows if r["cell"].get("Art") == "B6" and r["cell"]["Sektor"] == "C_OFF")["years"]["2025"] += 50
    (tmp_path / "b").mkdir()
    assert "public spending: the kinds add up to SSB's total" in failed(built(tmp_path / "b", rows=rows))


def test_without_ssbs_figures_or_the_sorting_there_is_no_picture_and_no_table(tmp_path: Path):
    for name, build in {"no figures": built(tmp_path, rows=[]), "a year is missing": built(tmp_path, rows=[r for r in records() if r["line"] != "wages"] + [record("wages", {"NACE": "nr24_", "ContentsCode": "Timeverk"}, None, before=None)])}.items():
        assert failed(build) == [] and O.OCCUPATION not in build.tables, name


def test_the_sorting_in_the_repository_is_marked_and_every_group_is_known():
    lines = [d for d in map(json.loads, DRAFTS.read_text("utf-8").splitlines()) if d["kind"] == O.KIND]
    assert len(lines) > 150 and {d["group_id"] for d in lines} == set(O.GROUPS) and all(d["review_status"] == "unreviewed" and d["generated_by"]["version"] for d in lines)
    assert {d["code"]: d["group_id"] for d in lines}.items() >= {"2221": "folk", "2422": "sak", "0000": "ukjent"}.items()
    assert not any(re.search(r"\d", d["group_id"]) for d in lines)


# ---- the page ----
DATA = {"year": "2025", "million_kroner": {"all": {"total": 2688000, "wages": 738000, "cash": 767000, "sent_on": 224000}, "state": {"total": 2197000, "wages": 324000, "sent_on": 559000, "to_local": 365000}, "local": {"total": 860000, "wages": 414000}},
        "groups": [{"id": g, "title": t, "administration": a} for g, (t, a) in O.GROUPS.items()],
        "work": {who: {g: {"million_kroner": k * 1000, "million_hours": h, "full_time": 10} for g, k, h in (("folk", folk, 260), ("fag", 20, 30), ("drift", 9, 18), ("ukjent", 1, 1), ("sak", 60, 100), ("ledelse", 28, 32), ("stotte", 29, 50))} for who, folk in (("state", 172), ("local", 299))},
        "occupations": [{"id": "2422", "title": "Høyere saksbehandlere", "group_id": "sak", "full_time": 10, "million_kroner": 60000}, {"id": "2221", "title": "Sykepleiere", "group_id": "folk", "full_time": 90, "million_kroner": 90000}, {"id": "1120", "title": "Ledere", "group_id": "ledelse", "full_time": 10, "million_kroner": 40000}],
        "mark": "Sortert av KI (Prøvemodell 1, 2026-12-27). Ikke validert.", "generated_by": MARKS["generated_by"], "written_on": "2026-12-27", "review_status": "unreviewed",
        "services": [{"id": "dental", "title": "Offentlig tannhelse", "year": "2025", "full_time": 100, "administration": 10, "counted": ["Ledere", "Administrasjon og service"], "note": None, "table": "14528", "url": "https://www.ssb.no/statbank/table/14528"}],
        "tables": [{"table": "14668", "url": "https://www.ssb.no/statbank/table/14668", "of": "hva pengene går til"}]}


@needs_node
def test_the_words_follow_the_choice_and_a_dot_of_administration_is_a_dot_of_the_pay():
    code = "const number = n => String(n);\n" + (SRC / "overhead.js").read_text("utf-8") + f"""
const D = {json.dumps(DATA)}, all = overheadView.model(D, "all"), state = overheadView.model(D, "state");
const dots = (m, step, hours) => overheadView.bunches(m, step, hours, false).map(b => [b.id, b.dots, b.core || 0]);
console.log(JSON.stringify({{ says: [0, 1, 2].map(s => overheadView.says(all, s, false)), hours: overheadView.says(all, 2, true), state: overheadView.says(state, 2, false), dots: [dots(all, 0), dots(all, 1), dots(all, 2)],
  sent: ["all", "state"].map(w => overheadView.bunches(overheadView.model(D, w), 1, false, false).find(b => b.id === "sent_on").note), one: overheadView.spoken(all, overheadView.bunches(all, 2, true, true)[0], 2, true) }}));"""
    out = json.loads(subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True).stdout)
    assert out["says"][0][0] == "2688 milliarder kroner" and out["says"][1][0] == "27 prosent er lønn" and out["says"][2][0] == "234 milliarder er administrasjon"
    assert out["says"][2][2] == "Dette er området vi kan lete i, ikke en mulig innsparing." == out["hours"][2] and out["hours"][0] == "364 millioner timer er administrasjon"
    assert out["state"][0] == "117 milliarder er administrasjon" and out["one"].startswith("200 millioner timer, ")
    assert out["dots"][0][:2] == [["admin", 234, 0], ["wages", 738 - 234, 0]] and out["dots"][1][0] == ["wages", 738, 234]
    assert [d[0] for d in out["dots"][2]] == ["sak", "ledelse", "stotte", "folk", "fag", "drift"] and sum(d[1] for d in out["dots"][2][:3]) == 234   # the same dots come first in every step
    assert out["sent"][1].startswith("365 milliarder av dette går til kommuner og fylker") and "kommuner" not in out["sent"][0]


RUN = """<!DOCTYPE html><meta charset="utf-8"><pre id="out"></pre><script>
const frame = document.createElement("iframe"); frame.style.cssText = "width:WIDEpx;height:900px"; frame.src = "index.html#utforsk/administrasjon"; document.body.append(frame);
const wait = ms => new Promise(done => setTimeout(done, ms));
frame.addEventListener("load", async () => {
  await wait(1200); const w = frame.contentWindow, d = frame.contentDocument, xp = d.getElementById("xp"), seen = s => { const n = d.querySelector(s); return !!n && n.getClientRects().length > 0; }, out = {};
  const now = () => ({ here: seen("#xp-overhead"), twin: seen("#xp-body"), at: [...d.querySelectorAll(".xviews a")].map(a => a.getAttribute("aria-current")), asked: w.eval("asked").slice(), title: d.title });
  const press = words => [...d.querySelectorAll("#xp-overhead .oh-bar button")].find(b => b.textContent === words).click(), says = () => d.querySelector(".oh-say").innerText;
  out.failed = [now(), d.querySelector("#xp-overhead").innerText]; w.eval("fails = false"); d.querySelector("#xp-overhead .notfetched button").click(); await wait(300);
  out.first = now(); out.text = d.querySelector("#xp-overhead").innerText; out.hidden = seen('.oh-set[aria-label="Kroner eller timer"]');
  press("Arbeidet"); await wait(200); out.work = says(); out.unit = seen('.oh-set[aria-label="Kroner eller timer"]'); press("Timer"); out.hours = says(); press("Staten"); out.state = [says(), d.querySelector(".oh-lead").innerText, d.querySelector('[aria-label="Forbehold"]').innerText];
  const canvas = d.querySelector(".oh-stage canvas"); canvas.dispatchEvent(new w.KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true })); out.picked = says(); out.wide = xp.scrollWidth - xp.clientWidth;
  w.location.hash = "utforsk"; await wait(700); out.away = now(); w.location.hash = "utforsk/administrasjon"; await wait(300); out.back = now();
  document.getElementById("out").textContent = JSON.stringify(out);
});
</script>
"""


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to open the page")
@pytest.mark.parametrize("wide", [1300, 375])
def test_the_view_stands_alone_in_the_twin_and_fetches_only_its_own(tmp_path: Path, wide: int):
    answers = {"/overhead": {"data": DATA, "build": {"id": "x", "law_data_as_of": {}}, "provenance": [], "caveats_nb": []}}
    stub = f"<script>let fails = true; const asked = [], answers = {json.dumps(answers)}, api = async path => {{ asked.push(path); if (fails || !answers[path]) throw Object.assign(new Error('x'), {{ failed: true }}); return answers[path]; }};</script>"
    (tmp_path / "index.html").write_text(page(SRC.parent).replace('<script src="reader.js"></script>', stub), "utf-8")
    (tmp_path / "run.html").write_text(RUN.replace("WIDE", str(wide)), "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found[1]))
    assert "Vi fikk ikke hentet tallene for administrasjon" in out["failed"][1] and out["failed"][0]["here"] and not out["failed"][0]["twin"]
    assert out["first"]["at"] == [None, "page"] and "/pyramid" not in out["first"]["asked"] and "administrasjon" in out["first"]["title"]
    assert "Sortert av KI (Prøvemodell 1, 2026-12-27). Ikke validert." in out["text"] and "Administrasjon er 234 av " in out["text"] and "ikke en mulig innsparing" in out["text"]
    assert "Administrasjon i én tjeneste" in out["text"] and "10 av 100 årsverk i 2025" in out["text"]
    assert "Yrket «Høyere saksbehandlere» er alene 60 prosent av administrasjonen" in out["text"] and "SSB tabell 14528" in out["text"]
    assert not out["hidden"] and out["unit"] and out["work"].startswith("234 milliarder") and out["hours"].startswith("364 millioner timer") and out["state"][0].startswith("182 millioner timer")
    assert "I staten er andelen 37 prosent, i kommuner og fylker 26." in out["text"] and "Administrasjon er 117 av " in out["state"][1] and "I staten er" not in out["state"][1] and "117 milliarder er ikke en mulig innsparing" in out["state"][2]   # every sum on the page is for the part that is chosen
    assert out["picked"].startswith("Saksbehandling og rådgivning") and out["wide"] <= 0
    assert out["away"]["twin"] and not out["away"]["here"] and out["away"]["at"] == ["page", None] and "/pyramid" in out["away"]["asked"]
    assert out["back"]["here"] and not out["back"]["twin"] and out["back"]["asked"].count("/overhead") == 2   # once lost, once read, and not again
