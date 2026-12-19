"""DFØ appropriations connector and the state budget view (issues #10 and #12, first part). No network."""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from dfo_statsregnskap import appropriations
from dfo_statsregnskap.__main__ import LINES_FILE, MANIFEST_FILE, SourceError, main, run
from ogl_ontology import budget, groups
from ogl_ontology.ids.builders import budget_id_from_post_id

TYPE = {p: name for low, high, _, name in appropriations.POST_GROUPS for p in range(low, high + 1)}


def row(year, post_id, label, granted="0", name="Post", kapittel_name="Kapittel", post_type=None, carried="0"):
    return {"År": str(year), "Periode": f"{year}01", "Tildelings_periode": f"{year}01", "Programområde_id": "07",
            "Programområde": "Kunnskap", "Programkategori_id": "0730", "Programkategori": "Barnehager",
            "Fagdepartement_id": "02", "Fagdepartement": "Kunnskapsdepartementet", "Kapittel_id": post_id[:4],
            "Kapittel": kapittel_name, "Post_id": post_id, "Post": name,
            "Post_type": post_type or TYPE[int(post_id[4:])], "Bevilgning_beløp": f"{granted},000",
            "Bevilgning_overføres_beløp": ",000", "Bevilgning_overført_beløp": f"{carried},000", "Bevilgning": label}


ROWS = [
    row(2026, "023121", "2026.01.01 Saldert budsjett 2026", "700", kapittel_name="Barnehager"),
    row(2026, "023160", "2026.01.01 Saldert budsjett 2026", "500", kapittel_name="Barnehager"),
    row(2026, "023160", "2026.01.01 Saldert budsjett 2026", "300", kapittel_name="Barnehager"),
    row(2026, "023160", "2026.05.12 Prp: p1/25-26 i2/25-26", "-100", kapittel_name="Barnehager"),
    row(2026, "023160", "Overført fra 2025", carried="40", kapittel_name="Barnehager"),
    row(2026, "023161", "2026.01.01 Saldert budsjett 2026", "200", kapittel_name="Barnehager"),
    row(2026, "057160", "2026.01.01 Saldert budsjett 2026", "9000", kapittel_name="Rammetilskudd til kommuner"),
    row(2026, "057121", "2026.01.01 Saldert budsjett 2026", "24", kapittel_name="Rammetilskudd til kommuner"),
    row(2026, "084570", "2026.01.01 Saldert budsjett 2026", "2120", kapittel_name="Barnetrygd"),
    row(2026, "084550", "2026.01.01 Saldert budsjett 2026", "11", kapittel_name="Barnetrygd"),
    row(2026, "384501", "2026.01.01 Saldert budsjett 2026", "-5", kapittel_name="Inntekter"),
    row(2025, "084570", "2025.01.01 Saldert budsjett 2025", "2000", kapittel_name="Barnetrygd"),
]


def zipped(rows, columns=appropriations.COLUMNS):
    text = ";".join(columns) + "\n" + "".join(";".join(r[c] for c in appropriations.COLUMNS) + "\n" for r in rows)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("bevilgninger_full_historikk.csv", text.encode("iso-8859-1"))
    return buffer.getvalue()


def lines_2026():
    records, _ = appropriations.build(ROWS)
    return records


def test_amounts_are_whole_kroner():
    assert appropriations.amount("1234567,000") == 1234567
    assert appropriations.amount(",000") == 0 and appropriations.amount("-5,000") == -5
    for bad in ("12,500", "12", "tolv,000"):
        with pytest.raises(appropriations.FormatError):
            appropriations.amount(bad)


def test_post_number_decides_the_group():
    assert [appropriations.post_group(p)[0] for p in (1, 29, 30, 50, 59, 60, 69, 70, 89, 90)] == [
        "operations", "operations", "investment", "transfers_within_state", "transfers_within_state",
        "transfers_to_kommuner", "transfers_to_kommuner", "transfers_to_others", "transfers_to_others", "loans_and_capital"]
    with pytest.raises(appropriations.FormatError):
        appropriations.post_group(0)


def test_decisions_are_read_from_the_label():
    assert appropriations.decision("2026.01.01 Saldert budsjett 2026") == {
        "date": "2026-01-01", "kind": "adopted", "label": "2026.01.01 Saldert budsjett 2026"}
    assert appropriations.decision("2025.11.21 Prp: p11/25-26 i75/25-26")["kind"] == "change"
    assert appropriations.decision("Overført fra 2025") == {"date": None, "kind": "carried_in", "label": "Overført fra 2025"}
    assert appropriations.decision("Overføres til 2027")["kind"] == "carried_out"
    assert appropriations.decision("noe annet")["kind"] == "other"


def test_lines_sum_the_decisions_per_year_and_post():
    records, facts = appropriations.build(appropriations.read_rows(zipped(ROWS)), {"source": "dfo"})
    assert facts["rows"] == len(ROWS) and facts["lines"] == len(records) == 9
    assert len({r["id"] for r in records}) == 9
    line = next(r for r in records if r["id"] == "budget:state:2026:0231:60")
    assert line["id"] == budget_id_from_post_id(2026, "023160")  # the same id the ontology builds
    assert (line["adopted"], line["adopted_rows"], line["changes"], line["appropriation"], line["carried_in"]) == (800, 2, -100, 700, 40)
    assert line["post_group"] == "transfers_to_kommuner" and line["side"] == "expenditure" and line["year"] == 2026
    assert [d["kind"] for d in line["decisions"]] == ["adopted", "adopted", "change", "carried_in"]
    assert line["provenance"] == {"source": "dfo"}
    assert next(r for r in records if r["kapittel"] == "3845")["side"] == "income"
    year = facts["years"]["2026"]
    assert year["lines"] == 8 and year["lines_with_several_adopted_rows"] == 1
    assert year["adopted_expenditure"] == 700 + 800 + 200 + 9000 + 24 + 2120 + 11 and year["adopted_income"] == -5
    assert year["adopted_expenditure_by_post_group"]["transfers_to_kommuner"] == 10000
    assert facts["years"]["2025"]["adopted_expenditure"] == 2000


def test_a_post_type_that_disagrees_with_the_number_fails_the_run(tmp_path):
    rows = ROWS + [row(2026, "090001", "2026.01.01 Saldert budsjett 2026", "1", post_type="Overføringer til andre")]
    manifest = run(tmp_path, zipped(rows), "file", "2026-12-19T12:00:00Z")
    assert not manifest["ok"] and manifest["failures"] == ["post_type_disagrees_with_post_number"]
    assert manifest["type_mismatches"] == ["2026:090001"]


def test_run_writes_lines_and_manifest(tmp_path):
    manifest = run(tmp_path, zipped(ROWS), "file", "2026-12-19T12:00:00Z")
    assert manifest["ok"] and manifest["lines"] == 9 and manifest["unit"] == "NOK"
    assert manifest["licence"]["verified"] is False and manifest["licence"]["claimed"] is None
    first = json.loads((tmp_path / LINES_FILE).read_text("utf-8").splitlines()[0])
    assert first["provenance"]["source_sha256"] == manifest["source_sha256"] and len(manifest["source_sha256"]) == 64
    assert json.loads((tmp_path / MANIFEST_FILE).read_text("utf-8"))["years"]["2026"]["lines"] == 8


def test_another_file_is_refused(tmp_path):
    with pytest.raises(SourceError):
        run(tmp_path, zipped(ROWS, columns=["År", "Noe"] + appropriations.COLUMNS[2:]), "file")
    assert not (tmp_path / LINES_FILE).exists()
    bad = tmp_path / "x.zip"
    bad.write_bytes(b"not a zip")
    assert main(["appropriations", "--out", str(tmp_path / "o"), "--zip", str(bad)]) == 2


def test_curated_links_load_and_are_checked(monkeypatch):
    rows = budget.load_links()
    assert len(rows) == 11 and {r["kind"] for r in rows} == set(budget.KINDS)
    assert all(not r["target"] for r in rows if r["kind"] == "general_grant")
    child = next(r for r in rows if r["id"] == "budget-link:barnetrygd")
    assert child["group_id"] == "group:age:0-17" and child["basis"] == "age_in_law"
    assert next(r for r in rows if r["id"] == "budget-link:kontantstotte")["group_id"] == ""


@pytest.mark.parametrize("change", [
    {"kind": "guess"}, {"level": "bydel"}, {"posts": "60", "post_group": "operations"}, {"posts": "", "post_group": ""},
    {"post_group": "everything"}, {"basis": "age_in_law", "group_id": ""}, {"basis": "", "group_id": "group:age:0-17"},
    {"group_id": "group:age:nope", "basis": "age_in_law"}, {"kind": "general_grant", "target": "service_area:barnehage"},
    {"kind": "household_benefit", "target": "service_area:barnehage"}, {"target": "service_area:nope"},
])
def test_a_bad_link_row_is_refused(monkeypatch, change):
    row_ = {"id": "budget-link:x", "kind": "earmarked_grant", "target": "service_area:barnehage", "level": "kommune",
            "kapittel": "0231", "posts": "", "post_group": "transfers_to_kommuner", "group_id": "", "basis": "",
            "legal_basis": "", "label_nb": "x", "evidence": "x", **change}
    monkeypatch.setattr(budget, "_rows", lambda: [dict(row_)])
    with pytest.raises(ValueError):
        budget.load_links()


def profiles(code, each):
    age_codes = [f"{a:03d}" for a in range(105)] + ["105+"]
    series = {"type": "population_by_age", "region_klass": 131, "region_code": code, "region_name": "T",
              "region_valid_from": "2024-01-01", "age_codes": age_codes, "table": "ssb:table:07459",
              "series": "registered", "alternative": None, "years": {"2026": [each] * 106}}
    return groups.kommune_profiles([series], groups.group_links())


def test_split_and_links_for_one_year():
    costs = [{"year": "2025", "financing": {"general_grant": 8}}, {"year": "2025", "financing": {"general_grant": None}}]
    record = budget.view(lines_2026(), 2026, profiles("0301", 5) + profiles("3101", 5), costs)
    split = record["split"]
    assert split["adopted_expenditure"] == 12855 and split["expenditure_lines"] == 7  # income and 2025 are left out
    assert split["by_post_group"]["transfers_to_kommuner"] == {"adopted": 10000, "share_pct": 77.8}
    assert split["operations_and_investment"] == 724 and split["transfers_to_kommuner_and_others"] == 12120
    assert split["transfers_to_others_includes_state_owned_bodies"] is True
    assert split["moved_inside_the_state_or_lent"] == 11
    by = {l["source_row"]: l for l in record["links"]}
    grant = by["budget-link:rammetilskudd-kommuner"]
    assert grant["type"] == "OVERFOERES_TIL" and grant["to"] == "level:kommune"
    assert grant["from"] == ["budget:state:2026:0571:60"] and grant["adopted"] == 9000  # post 21 is not a transfer
    area = by["budget-link:barnehage-tilskudd"]
    assert area["type"] == "FINANSIERES_AV" and area["from"] == "service_area:barnehage"
    assert area["to"] == ["budget:state:2026:0231:60", "budget:state:2026:0231:61"]
    assert (area["adopted"], area["appropriation"]) == (1000, 900) and area["kapittel_names"] == ["Barnehager"]
    assert by["budget-link:barnehage-stat"]["adopted"] == 700
    assert "3855" in by["budget-link:barnevern-statlig"]["evidence"] and "legges ikke sammen" in by["budget-link:barnevern-statlig"]["evidence"]
    child = by["budget-link:barnetrygd"]
    assert child["adopted"] == 2120 and child["from"] == "benefit:barnetrygd"  # post 50 is not paid to households
    assert child["per_resident_in_group"] == {"residents": 180, "residents_year": "2026", "adopted_kroner": 12,
                                              "is_what_a_recipient_gets": False}
    assert child["legal_basis"]["document"] == "law:2002-03-08-4" and child["legal_basis"]["section_number"] == "2"
    missing = by["budget-link:sfo-gratis-halvdagsplass"]
    assert missing["adopted"] is None and missing["posts_not_in_budget"] == ["62"] and missing["per_resident_in_group"] is None
    assert {(l["link_class"], l["review_status"], l["confidence"]) for l in record["links"]} == {("curated", "unreviewed", None)}
    assert len({l["id"] for l in record["links"]}) == 11
    twice = record["general_grant_seen_twice"]
    assert twice["state_budget_adopted_general_grant_to_kommuner"] == 9000 and twice["kommune_accounts_general_grant"] == 8000
    assert "Never add" in twice["note"] and twice["kommune_accounts_year"] == "2025"
    summary = budget.summarise(record)
    assert "budget-link:sfo-gratis-halvdagsplass" in summary["links_without_a_budget_line"]
    assert summary["adopted_by_kind"]["general_grant"] == 9000
    assert summary["linked_share_of_adopted_expenditure_pct"] == round(100 * (9000 + 1000 + 700 + 2120) / 12855, 1)


def test_view_without_profiles_or_accounts():
    record = budget.view(lines_2026(), 2025)
    assert record["split"]["adopted_expenditure"] == 2000 and record["general_grant_seen_twice"] is None
    assert all(l["per_resident_in_group"] is None for l in record["links"])
    assert "tax deductions (skatteutgifter)" in record["not_covered"]
