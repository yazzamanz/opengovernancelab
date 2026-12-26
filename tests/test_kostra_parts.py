"""One KOSTRA function taken apart: what is read from SSB, what the build keeps, the route, the export file, the reader and the page. No network."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from itertools import product
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.build import OPEN_DOCUMENTS, Input
from ogl_publish.export import export
from ogl_publish.steps import kostrafunctions, kostraparts
from ogl_publish.store import load
from ssb_pxweb import breakdown

from test_portal_reader import NODE, ROOT, run_reader
from test_publish import SSB, get, make_build

sys.path.insert(0, str(ROOT / "scripts"))
import kostra_guide  # noqa: E402

# 1000 kroner. 222 is a building, and FGK8b is the area SSB sums 202 and 222 into; the other functions of the area have no figure here.
USE = {
    "202": {"AGD10": 1000, "AGD4": 900, "AG16": 800, "AGD50": 90, "A590": 10, "AGD51": 60, "A370": 40, "AG2": 20, "AG34": 30},
    "222": {"AGD10": 520, "AGD4": 510, "AG16": 200, "AGD50": 210, "A590": 100, "AGD51": 15, "A370": 15, "AG34": 0},
    "FGK8b": {"AGD10": 1520, "AGD4": 1410, "AG16": 1000, "AGD50": 300, "A590": 110, "AGD51": 75, "A370": 55, "AG2": 20, "AG34": 30},
}
NET = {"202": 950, "222": 500, "FGK8b": 1450}
LABELS = {"202": "Grunnskole", "222": "Skolelokaler", "FGK8b": "Grunnskole"}
OTHER = {
    "building": {"222": {"AG1": 60, "AGD36": 50, "AGD38": 120, "AGD39": 300}}, "rent": {"222": {"A190": 60}},
    "teaching-hours": {"202": {"KOStund0000": 750, "KOStspesukp0000": 250}}, "institution-days": {"202": {"KOSinstoppholdsd0000": 100, "KOSliggedogntids0000": 20}},
}


def spending(use=USE, net=NET):
    return [{"id": f"ssb:12367:EAK:2025:{c}", "table": "12367", "region": "EAK", "scope": "A", "year": "2025", "function": c, "function_label": LABELS[c], "unit": "1000 kr", "marks": {},
             "net_operating_expenditure": net[c], "gross_operating_expenditure": use[c]["AGD10"], "provenance": {"source_url": "https://data.ssb.no/x", "retrieved_at": "2026-12-26T12:00:00Z"}} for c in use]


def parts(use=USE, other=OTHER):
    return [{"type": "function_breakdown", "id": f"ssb:breakdown:{read}:{c}", "read": read, "table": breakdown.READS[read][0], "function": c, "year": "2025", "parts": values, "names": {k: f"SSBs navn på {k}" for k in values},
             "provenance": {"source_url": "https://data.ssb.no/x", "retrieved_at": "2026-12-26T12:00:00Z"}} for read, rows in {"use": use, **other}.items() for c, values in rows.items()]


def build_of(tmp_path: Path, records: list[dict]):
    build = make_build(tmp_path)
    path = tmp_path / "totals.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), "utf-8")
    build.inputs += [Input(name=kostrafunctions.INPUT, path=str(path), **SSB, content_sha256=kostrafunctions.records_sha256(path), sha256_covers=kostrafunctions.COVERS),
                     Input(name=kostraparts.GUIDE, path=str(kostraparts.GUIDE_FILE), source="kdd-kostra-veileder", licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=kostraparts.GUIDE_ATTRIBUTION)]
    build.input_sha256[kostrafunctions.INPUT] = kostrafunctions.records_sha256(path)
    build.input_sha256[kostraparts.GUIDE] = "0" * 64
    kostrafunctions.run(build, {})
    kostraparts.run(build, {})
    return build


@pytest.fixture(autouse=True, scope="module")
def small_table():
    fewest, kostrafunctions.FEWEST_ROWS = kostrafunctions.FEWEST_ROWS, 3
    yield
    kostrafunctions.FEWEST_ROWS = fewest


@pytest.fixture(scope="module")
def built(tmp_path_factory, small_table):
    tmp = tmp_path_factory.mktemp("parts")
    build = build_of(tmp, spending() + parts())
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database), build


def test_the_connector_keeps_ssbs_codes_and_names_and_leaves_an_empty_cell_out():
    def answer(url):
        table, asked = urlsplit(url).path.split("/")[-2], parse_qs(urlsplit(url).query)
        codes = {k[len("valueCodes["):-1]: v[0].split(",") for k, v in asked.items() if k.startswith("valueCodes[")}
        codes = {k: ["202", "222"] if v == ["*"] else ["2025"] if k == "Tid" else v for k, v in codes.items()}
        cells = list(product(*codes.values()))
        return {"class": "dataset", "label": f"{table}: Tall", "updated": "2026-06-15T06:00:00Z", "id": list(codes), "size": [len(v) for v in codes.values()],
                "dimension": {k: {"category": {"index": {c: n for n, c in enumerate(v)}, "label": {c: "Navn " + c for c in v}}} for k, v in codes.items()},
                "value": [None if "AG3" in cell else n for n, cell in enumerate(cells)]}

    records = {r["id"]: r for r in breakdown.read("2026-12-26T12:00:00Z", answer)}
    school = records["ssb:breakdown:use:202"]
    assert (school["table"], school["year"], school["names"]["AG16"]) == ("12367", "2025", "Navn AG16")
    assert "AG3" not in school["parts"] and set(school["parts"]) == set(breakdown.READS["use"][1]["KOKart0000"]) - {"AG3"}
    # a table that does not name the function gives its figures to the functions they belong to
    assert records["ssb:breakdown:home-hours:257"]["parts"] == records["ssb:breakdown:home-hours:258"]["parts"]
    assert set(records["ssb:breakdown:doctors:241"]["parts"]) == {"privatfastlege", "ansattkommunal", "turnusl", "utenavtale"}
    assert len(records) == len(breakdown.READS) + 1 + 1 + 2 * (len(breakdown.BUILDINGS) - 1)   # two functions in "use", two for the hours at home, six buildings in two tables


def test_every_figure_that_is_read_has_a_place_and_words():
    used = {code for parts_ in (kostraparts.USE, kostraparts.BUILDING, kostraparts.ROADS) for _, code, _, _ in parts_} | {"AGD10", "AGD4", kostraparts.DAYS}
    for read, (_, selection, part_of, _) in breakdown.READS.items():
        assert set(selection[part_of]) <= used | set(kostraparts.COUNTS.get(read, {"parts": {}})["parts"]), read


def test_the_parts_add_up_and_what_is_left_over_is_a_row_of_its_own(built):
    _, api, _ = built
    school = get(api, "/v1/kostra-functions/202")["data"]
    amounts = {p["part"]: p["amount"] for p in school["parts"]}
    assert amounts == {"wages": 800, "purchases": 90, "depreciation": 10, "bought": 60, "bought_private": 40, "bought_public": 20, "transfers": 30, "rest": 10}
    assert sum(p["amount"] for p in school["parts"] if not p["inside"]) == school["function"]["gross_operating_expenditure"] == 1000
    # a building: the same money split by the work, and the running that is neither cleaning nor energy
    rooms = [p for p in get(api, "/v1/kostra-functions/222")["data"]["parts"] if p["split"] == "building"]
    assert {p["part"]: p["amount"] for p in rooms} == {"running": 300, "cleaning": 120, "energy": 60, "running_rest": 120, "maintenance": 50, "depreciation": 100, "rent": 60}
    assert {p["part"]: p["ssb_table"] for p in rooms if p["part"] in ("depreciation", "rent", "energy")} == {"depreciation": "12367", "rent": "12559", "energy": "12905"}


def test_an_area_has_its_functions_the_largest_first_and_each_function_its_area(built):
    _, api, _ = built
    area = get(api, "/v1/kostra-functions/FGK8b")["data"]
    assert [f["code"] for f in area["areas"][0]["functions"]] == ["202", "222"] and area["areas"][0]["gross_operating_expenditure"] == 1520
    assert [a["code"] for a in get(api, "/v1/kostra-functions/222")["data"]["areas"]] == ["FGK8b"]


def test_a_count_stays_a_count(built):
    _, api, _ = built
    hours, days = get(api, "/v1/kostra-functions/202")["data"]["counts"]
    assert [(p["label"], p["value"]) for p in hours["parts"]] == [("Vanlig undervisning", 750), ("Individuelt tilrettelagt opplæring (spesialundervisning)", 250)] and hours["unit"] == "timer"
    assert "kan timene ikke gjøres om til kroner" in hours["note"]
    # the long stays are the whole less the short ones, and carry no name of SSB's
    assert [(p["part"], p["value"], p["ssb_label"] is None) for p in days["parts"]] == [("long", 80, True), ("KOSliggedogntids0000", 20, False)]


@pytest.mark.parametrize("change, left_out, gone", [
    (lambda use, net, other: use["FGK8b"].update(AGD10=1600), "area FGK8b", ("kostra_area_function", "area")),
    (lambda use, net, other: use["202"].update(A370=40_000), "use 202", ("kostra_function_part", "use")),
    (lambda use, net, other: other["building"]["222"].update(AGD39=30_000), "building 222", ("kostra_function_part", "building")),
])
def test_what_no_longer_adds_up_is_left_out_and_does_not_stop_the_build(tmp_path, change, left_out, gone):
    use, net, other = json.loads(json.dumps((USE, NET, OTHER)))
    change(use, net, other)
    build = build_of(tmp_path, spending(use, net) + parts(use, other))
    assert build.notes["kostra_parts"]["left_out_because_it_did_not_add_up"] == [left_out]
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    table, split = gone
    assert not [r for r in build.rows(table) if split == "area" or (r["split"], r["function"]) == (split, left_out.split()[1])]


@pytest.mark.parametrize("code", ["170", "FGK1c"])
def test_pension_entries_are_no_spending_on_a_service_and_get_no_page(tmp_path, monkeypatch, code):
    monkeypatch.setitem(LABELS, code, "Pensjon")
    use = {**USE, code: {"AGD10": -900, "AGD4": -900, "AG16": -900}}
    build = build_of(tmp_path, spending(use, {**NET, code: -900}) + parts(use))
    assert code in {r["code"] for r in build.rows("kostra_function")}
    assert {r["function"] for r in build.rows("kostra_function_part")} == set(USE)


def test_an_older_copy_of_the_figures_gives_no_such_tables(tmp_path):
    build = build_of(tmp_path, spending())
    assert "kostra_function" in build.tables and not {t.name for t in kostraparts.TABLES} & set(build.tables)


def test_a_function_that_is_not_there_is_a_404_with_words(built):
    _, api, _ = built
    status, body = api.answer("GET", "/v1/kostra-functions/999", "")
    assert status == 404 and "999" in json.dumps(body)


def test_every_caveat_has_its_norwegian_sentence(built):
    _, api, _ = built
    body = get(api, "/v1/kostra-functions/202")
    assert all(c in NORWEGIAN for c in body["caveats"]) and any("aldri gjort om til kroner" in c for c in body["caveats_nb"])


# --- the guide ------------------------------------------------------------------------------------------------

def test_the_guide_in_the_repository_names_its_edition_and_has_the_ministrys_words():
    guide = json.loads(kostraparts.GUIDE_FILE.read_text("utf-8"))
    said = {f["function"]: f for f in guide["functions"]}
    assert guide["url"].startswith("https://www.regjeringen.no/") and guide["edition"] == "2025" and re.fullmatch(r"\d{4}-\d{2}-\d{2}", guide["read_on"])
    assert len(said) == len(guide["functions"]) >= kostra_guide.FEWEST and said["202"]["paragraphs"][0]["text"].startswith("Undervisning i grunnskolen")
    assert all(p["text"].strip() and p["level"] in (1, 2) for f in guide["functions"] for p in f["paragraphs"])


def test_the_guides_struck_and_deleted_words_are_left_out():
    def p(style, *runs):
        return f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr>' + "".join(runs) + "</w:p>"
    run = "<w:r><w:t>{}</w:t></w:r>".format
    struck, deleted = "<w:r><w:rPr><w:strike/></w:rPr><w:t>gammelt </w:t></w:r>", '<w:del w:id="1"><w:r><w:t>slettet</w:t></w:r></w:del>'
    document = p("friliste", run("100 Politisk styring")) + p("Nummerertliste", run("Møter &amp; valg"), struck, deleted) + p("alfaliste2", run("godtgjørelse")) + p("friliste", run("110Kontroll")) + p("friliste", run("400 Fylkets"))
    assert kostra_guide.functions(kostra_guide.paragraphs(document)) == [
        {"function": "100", "label": "Politisk styring", "paragraphs": [{"level": 1, "text": "Møter & valg"}, {"level": 2, "text": "godtgjørelse"}]}, {"function": "110", "label": "Kontroll", "paragraphs": []}]


# --- the portal ----------------------------------------------------------------------------------------------

@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_the_reader_gives_what_the_route_gives(built):
    folder, api, _ = built
    answers, outside = run_reader(folder, [("/kostra-functions/202", {}), ("/kostra-functions/FGK8b", {})])
    assert not outside
    for answer, code in zip(answers, ("202", "FGK8b")):
        theirs = get(api, f"/v1/kostra-functions/{code}")
        assert answer["ok"] and all(answer["body"][k] == theirs[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements")), code


def words(node) -> str:
    return node if isinstance(node, str) else "".join(words(c) for c in node["children"]) + ("\n" if node["tag"] in ("p", "li", "h1", "h2", "h3") else "")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_the_page_says_what_the_money_went_to_and_never_puts_kroner_on_a_count(built, tmp_path):
    _, api, _ = built
    (tmp_path / "a.json").write_text(json.dumps(get(api, "/v1/kostra-functions/202")), "utf-8")
    done = subprocess.run([shutil.which("node"), str(ROOT / "tests" / "portal_view_run.js"), str(ROOT / "site" / "portal" / "src"), "kostraParts.page", str(tmp_path / "a.json")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-1500:]
    text = words(json.loads(done.stdout)).replace("\u00a0", " ")
    assert "80 % gikk til lønn, og 9 % til varer og tjenester til egen drift." in text and "Alt på denne siden er før inntektene er trukket fra." in text
    counted = text[text.index("Hva teller SSB i tjenesten?"):text.index("Hva er med i tjenesten?")]
    assert "Vanlig undervisning750 timer, 75 %" in counted and not re.search(r"\d kr\b|mill\. kr|mrd\. kr", counted)
    assert "SSB oppgir ikke hva hver del koster" in counted and "Undervisning i grunnskolen (all undervisning" in text and "Dette vet vi ikke" in text


def test_the_chart_for_the_whole_country_leads_to_each_service():
    country = (ROOT / "site" / "portal" / "src" / "country.js").read_text("utf-8")
    assert 'link("kostra-functions/" + enc(f.code), f.label)' in country and country.count("cell: apart") == 2 and "name: apart(f)" in country
    assert "kostraParts.has(shown)" in (ROOT / "site" / "portal" / "src" / "kostra.js").read_text("utf-8")
