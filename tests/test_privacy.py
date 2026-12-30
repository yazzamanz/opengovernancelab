"""No person in a build or an exported file, no small count of readers, no protected trait (issue #258, failure mode F-17)."""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

import pytest

import test_publish
from ogl_publish import privacy
from ogl_publish.build import BuildFailed
from ogl_publish.export import ExportError, export
from ogl_publish.steps import kostraindicators
from ogl_publish.store import load
from ogl_publish.tables import Column, Table

from test_checklists_portal import READINGS, with_points
from test_form_previews import with_preview
from test_kommune_old_number import FYRESDAL
from test_kostra_indicators import number_of, records, tie, with_indicators
from test_publish import S1, make_build
from test_robek import with_register
from test_state_grants import with_grants

ROOT = Path(__file__).resolve().parents[1]


def synthetic_id() -> str:
    """Eleven digits with valid check digits and 80 added to the month, as in numbers made for testing: no person has it."""
    return next(n for n in (f"018190{i:05d}" for i in range(100_000)) if privacy.is_national_id(n))


def built_with(tmp_path: Path, name: str, columns: tuple[Column, ...], row: dict) -> Path:
    build = make_build(tmp_path)
    build.add(Table(name=name, description="made for the test", key=("id",), columns=(Column("id", nullable=False), *columns)), [{"id": "a", **row}])
    return build.write(tmp_path / "builds")


# --- the tables of a build ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("field", ["name", "last_name", "birth_date", "nationalId", "postal_address", "email", "phone", "message", "free_text", "submitted_by", "fødselsdato", "user_agent"])
def test_a_table_with_a_field_about_a_person_stops_the_build(tmp_path: Path, field: str):
    with pytest.raises(BuildFailed, match=f"'{field}' can be about a person"):
        built_with(tmp_path, "wish", (Column(field),), {field: "x"})


def test_a_field_about_a_person_inside_a_json_column_stops_the_build(tmp_path: Path):
    with pytest.raises(BuildFailed, match="'surname' can be about a person"):
        built_with(tmp_path, "wish", (Column("details", "json"),), {"details": [{"who": {"surname": "x"}}]})


def test_a_named_field_is_allowed_only_in_the_table_the_contract_names(tmp_path: Path):
    with pytest.raises(BuildFailed, match="table wish: the field 'owner_name'"):  # table form has it, and passes
        built_with(tmp_path, "wish", (Column("owner_name"),), {"owner_name": "x"})


def test_a_national_id_and_an_address_in_a_value_stop_the_build_and_are_not_repeated_in_the_log(tmp_path: Path):
    number = synthetic_id()
    with pytest.raises(BuildFailed) as failed:
        built_with(tmp_path, "wish", (Column("topic"),), {"topic": f"nr. {number[:6]} {number[6:]}, a.b@example.org"})
    assert "check digits of a national id" in str(failed.value) and "e-mail address" in str(failed.value)
    assert number[6:] not in str(failed.value) and "example.org" not in str(failed.value)


@pytest.mark.parametrize("field", ["nationality", "ethnicity", "health", "religion", "country_of_birth"])
def test_a_protected_trait_as_a_field_stops_the_build(tmp_path: Path, field: str):
    with pytest.raises(BuildFailed, match=f"'{field}' is a protected trait"):
        built_with(tmp_path, "score", (Column(field, "integer"),), {field: 40})


def test_the_only_traits_let_through_are_the_four_fields_of_the_demos_invented_cases():
    """The owner's decision of 28 December 2026. Each is used, and none is let through anywhere else, under another name or as a feature."""
    demos = "demo/*/tests.json"
    assert set(privacy.INVENTED_TRAITS) == {(demos, field) for field in ("health", "healthDoc", "healthEnd", "healthOpen")}
    contract = (ROOT / "docs/contract/CONTRACT.md").read_text("utf-8")
    assert "`health`, `healthDoc`, `healthEnd` and `healthOpen` in `demo/*/tests.json`" in contract
    written = "".join(p.read_text("utf-8") for p in (ROOT / "site/portal/demo").glob("*/tests.json"))
    for place, field in privacy.INVENTED_TRAITS:
        assert f'"{field}"' in written
        assert list(privacy.value_faults(place, {field: "x"})) == []
        assert any("protected trait" in fault for fault in privacy.value_faults("data/new.json", {field: "x"}))
        assert any("protected trait" in fault for fault in privacy.value_faults(place, {"features": [field]}))
    assert any("protected trait" in fault for fault in privacy.value_faults(demos, {"religion": "x", "healthNote": "x"}))


def test_a_protected_trait_among_a_models_features_stops_the_build(tmp_path: Path):
    with pytest.raises(BuildFailed, match="'applicant_nationality' is a protected trait and is listed under 'features'"):
        built_with(tmp_path, "score", (Column("features", "json"),), {"features": ["income", "applicant_nationality"]})


@pytest.mark.parametrize("table, field", [("telemetry_route", "opened"), ("route", "readers"), ("route", "views"), ("route", "visninger"), ("route", "sidevisninger"),
                                          ("route", "besøk"), ("route", "lesninger"), ("route", "sessions"), ("route", "hits"), ("usage", "n"), ("tilbakemelding", "n")])
def test_a_small_count_of_readers_stops_the_build_and_the_same_count_as_a_cell_does_not(tmp_path: Path, table: str, field: str):
    with pytest.raises(BuildFailed, match="a count from readers below 10"):
        built_with(tmp_path / "small", table, (Column(field, "integer"),), {field: 9})
    with pytest.raises(BuildFailed, match="a count from readers below 10"):  # nor as text
        built_with(tmp_path / "text", table, (Column(field),), {field: "9"})
    assert built_with(tmp_path / "cell", table, (Column(field),), {field: privacy.cell(9)}).is_dir()
    assert built_with(tmp_path / "large", table, (Column(field, "integer"),), {field: 10}).is_dir()


def test_a_table_made_from_readers_reports_is_known_by_its_input_and_cannot_hold_their_words(tmp_path: Path):
    table = Table(name="wish", description="made for the test", key=("id",), columns=(Column("id"), Column("topic")))
    faults = list(privacy.table_faults(table, [{"id": "a", "topic": "Jeg ønsker en ny oversikt"}], ["portal feedback"]))
    assert faults == ["table wish, topic: text from readers, not a count or a code"]
    assert list(privacy.table_faults(table, [{"id": "a", "topic": "Jeg ønsker en ny oversikt"}], ["lovdata"])) == []


def test_a_slug_that_is_a_key_in_the_notes_is_not_the_name_of_a_field(tmp_path: Path):
    """Helsedirektoratet's slugs are read every night; one with "helse" as a word of its own is no protected trait."""
    build = make_build(tmp_path)
    build.notes["rundskriv_comments"]["by_rundskriv"] = {"helse-og-omsorgstjenesteloven-med-kommentarer": 12}
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    fault = "data/build.json: the field 'helse' is a protected trait"
    assert list(privacy.value_faults("data/build.json", {"notes": {"helse": 12}})) == [fault]  # a name of a field still is
    assert fault in list(privacy.value_faults("data/build.json", {"by_rundskriv": {"a-slug": {"helse": 1}}}))  # and so is one under a slug


def test_a_fault_in_the_notes_stops_the_build_and_not_only_the_export(tmp_path: Path):
    build = make_build(tmp_path)
    build.notes["wishes"] = {"by_religion": 40}
    with pytest.raises(BuildFailed, match="'by_religion' is a protected trait"):
        build.write(tmp_path / "builds")


def test_every_map_by_a_value_in_the_notes_is_listed_as_keyed_by_data(tmp_path: Path):
    def maps(value):
        for key, inner in value.items() if isinstance(value, dict) else ():
            if key.startswith("by_") and isinstance(inner, dict):
                yield ("data/build.json", key)
            yield from maps(inner)
    found = set(maps(make_build(tmp_path).notes))
    assert len(found) >= 5 and found == privacy.KEYED_BY_DATA - privacy.TVILLING_MAPS


def test_the_maps_of_tvilling_open_for_their_own_keys_and_nothing_else():
    """A ministry's name and a figure's id are values of the data. The map's own name is judged, and so is what stands under each key, and every other file."""
    assert list(privacy.value_faults("tvilling/data.json", {"depadm": {"Helse- og omsorgsdepartementet": [1]}, "kom": {"m": {"people": {"0301": 1}}}})) == []
    assert len(list(privacy.value_faults("tvilling/data.json", {"m": {"people": {"religion": 1}}, "health": 1, "people": 1}))) == 3
    assert len(list(privacy.value_faults("tvilling/org.json", {"depadm": {"Helse- og omsorgsdepartementet": [1]}}))) == 1


def test_a_duty_sentence_may_hold_a_mailbox_and_the_european_union_is_no_trait():
    assert list(privacy._text_faults("table duty_candidate", "sendes til post@example.org")) == list(privacy._text_faults("data/duties.json", "post@example.org")) == []
    assert list(privacy.value_faults("data/new.json", {"european_union": 1})) == []
    assert list(privacy.value_faults("data/new.json", {"union_membership": 1, "sex": 1})) == [
        "data/new.json: the field 'union_membership' is a protected trait", "data/new.json: the field 'sex' can be about a person and the contract does not name it"]


# --- counts of readers -------------------------------------------------------------------------------------------


def test_a_cell_is_the_count_or_under_the_smallest_size():
    assert [privacy.cell(n) for n in (0, 1, 9, 10, 250)] == ["under 10", "under 10", "under 10", 10, 250]
    for wrong in (-1, True, 3.5):
        with pytest.raises(ValueError):
            privacy.cell(wrong)


def test_a_split_with_a_hidden_cell_gives_no_total_to_work_it_out_from():
    assert privacy.cells({"feil": 40, "ide": 12}) == {"cells": {"feil": 40, "ide": 12}, "total": 52}
    assert privacy.cells({"feil": 40, "ide": 3}) == {"cells": {"feil": 40, "ide": "under 10"}, "total": None}


# --- every file of the exported folder ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def database(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("privacy")
    fewest, kostraindicators.FEWEST_KOMMUNER = kostraindicators.FEWEST_KOMMUNER, 1   # the bound is for the country whole
    costs, test_publish.KOMMUNE_COSTS = test_publish.KOMMUNE_COSTS, [*test_publish.KOMMUNE_COSTS, FYRESDAL]   # a kommune with an old number, whose name is in the list
    try:
        build = with_register(with_indicators(folder, [tie("kostra_indicator:a", number_of(S1, folder), "X")], records()), folder)
        with_grants(build, folder)
    finally:
        kostraindicators.FEWEST_KOMMUNER, test_publish.KOMMUNE_COSTS = fewest, costs
    with (folder / "drafts.jsonl").open("a", encoding="utf-8") as drafts:
        drafts.writelines(json.dumps(line) + "\n" for line in READINGS)
    with_preview(build, folder)   # a form drawn from its definition: where it and the form are opened
    with_points(build, folder)   # the checklists, whose points and owners are in the list of names
    return load(build.write(folder / "builds"), folder / "served")


def test_the_export_reads_the_whole_folder_and_stops_on_a_fault_in_any_file_of_it(database: Path, tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<!doctype html><title>portal</title>", "utf-8")
    assert export(database, tmp_path / "good", site, "https://portal.example")["feeds"]
    (site / "llms.txt").write_text(f"A note about {synthetic_id()}", "utf-8")
    with pytest.raises(ExportError, match="llms.txt: holds a number with the check digits of a national id"):
        export(database, tmp_path / "bad", site)


@pytest.mark.parametrize("file, text, fault", [
    ("data/new.json", '[{"rows": [{"phone": 1}]}]', "data/new.json: the field 'phone' can be about a person"),
    ("data/doc/law-1.json", '{"document": {"email": "x"}}', "data/doc/*.json: the field 'email' can be about a person"),
    ("data/new.json", '{"by_religion": {"religion": 40}}', "'religion' is a protected trait"),
    ("data/new.json", '{"readers": {"front": 40, "lab": 2}}', "a count from readers below 10"),
    ("data/new.json", '{"readers": {"Kari ba om dette": 40}}', "text from readers as the name of a field"),
    ("data/telemetry.json", '[["front", 2]]', "a count from readers below 10"),
    ("data/documents.json", '[["law:1", "a.b@example.org"]]', "holds an e-mail address"),
    ("data/new.json", '[{"url": "https://ut.example.no/?data=05%7Ca.b%40example.org%7C1"}]', "holds an e-mail address"),
    ("data/new.json", '[{"url": "https://ut.example.no/?url=https%3A%2F%2Fa.no%2F%3Fd%3Da.b%2540example.org"}]', "holds an e-mail address"),
    ("data/search/w-ab.json", '{"abc": "a word file holds only numbers", "navn": "x"}', "'navn' can be about a person"),
    ("feed/new.xml", "<feed><entry><email>x</email></entry></feed>", "the field 'email' can be about a person"),
    ("picture.png", None, "is not text, so it cannot be checked"),
])
def test_each_kind_of_file_is_read(tmp_path: Path, file: str, text: str | None, fault: str):
    path = tmp_path / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\xff" if text is None else text.encode("utf-8"))
    assert any(fault in f for f in privacy.folder_faults(tmp_path)), privacy.folder_faults(tmp_path)


def _own_address_faults(own_address: dict[str, str], root: Path) -> list[str]:
    """What the privacy check finds, with ``own_address`` as its rows, in the two pages and in places the address may not stand."""
    own = own_address["tvilling/index.html"]
    page = f'<a href="mailto:{own}">{own}</a>'
    found = []
    for where in ("tvilling/index.html", "tvilling/en.html", "index.html", "en.html", "tvilling/en/index.html", "les/index.html"):
        path = root / where
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page, "utf-8")
        found += [(where, f) for f in privacy.folder_faults(root)]
        path.unlink()
    return found


def test_the_owners_address_stands_on_both_pages_of_tvilling_and_nowhere_else(tmp_path: Path, monkeypatch):
    """The owner gave it for the Norwegian page (28 December 2026) and for the English one (30 December 2026)."""
    assert sorted(privacy.OWN_ADDRESS) == ["tvilling/en.html", "tvilling/index.html"]
    assert len(set(privacy.OWN_ADDRESS.values())) == 1, "both pages have the same address"
    found = {where for where, _ in _own_address_faults(privacy.OWN_ADDRESS, tmp_path)}
    assert found == {"index.html", "en.html", "tvilling/en/index.html", "les/index.html"}, sorted(found)
    # A mutant without the English row: the check then refuses the English page, so the row is what lets it through.
    mutant = {"tvilling/index.html": privacy.OWN_ADDRESS["tvilling/index.html"]}
    monkeypatch.setattr(privacy, "OWN_ADDRESS", mutant)
    assert "tvilling/en.html" in {where for where, _ in _own_address_faults(mutant, tmp_path)}


@pytest.mark.parametrize("file", ["tvilling/index.html", "tvilling/en.html"])
def test_the_owners_own_address_stands_in_the_contact_window_and_nowhere_else(tmp_path: Path, file: str):
    """The owner chose to give it. The door is open for that address in those files, and for nothing beside it."""
    own = privacy.OWN_ADDRESS[file]

    def faults(where: str, text: str) -> list[str]:
        path = tmp_path / where
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")
        found = privacy.folder_faults(tmp_path)
        path.unlink()
        return found

    page = f'<a href="mailto:{own}">{own}</a>'
    assert faults(file, page) == []
    for other in ("kari@example.org", "x" + own, own + ".example.org", own.replace("@", "+a@"), "kari%40example.org"):
        assert any("holds an e-mail address" in f for f in faults(file, page + " " + other)), other
        assert any("holds an e-mail address" in f for f in faults(file, other)), other
    for elsewhere in ("index.html", "tvilling/data.json", "data/documents.json", "les/index.html"):
        text = f'["{own}"]' if elsewhere.endswith(".json") else page
        assert any("holds an e-mail address" in f for f in faults(elsewhere, text)), elsewhere


def test_a_markdown_twin_is_read_as_its_page_is_and_lets_through_only_what_its_page_may(tmp_path: Path):
    """The twins of /les/ (issue #1331): an address in one is refused, but in the twins of the pages that may quote an official text."""
    own = privacy.OWN_ADDRESS["tvilling/index.html"]

    def faults(where: str, text: str) -> list[str]:
        path = tmp_path / where
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")
        found = privacy.folder_faults(tmp_path)
        path.unlink()
        return found

    for where in ("les/index.md", "les/kommune/0301.md", "les/departement/x.md", "les/tjenester.md", "les/mulige-feil.md"):
        for text in ("Skriv til kari@example.org.", f"[{own}](mailto:{own})", "kari%40example.org"):
            assert any("holds an e-mail address" in f for f in faults(where, text)), (where, text)
    for where in ("les/dokument/law-2005-06-17-64.md", "les/tjeneste/x.md", "les/skjemaer/974760673.md", "les/utdaterte-henvisninger-forskrifter-2.md", "les/rapportering.md"):
        assert privacy.place_of(where) in privacy.ADDRESSES, where
        assert faults(where, "Søknaden sendes til postmottak@example.no.") == [], where
    assert any("national id" in f for f in faults("les/dokument/law-1.md", synthetic_id())), "a twin is read for national ids too"


def test_a_large_folder_is_read_whole_by_several_processes(tmp_path: Path, monkeypatch):
    for n in range(80):
        (tmp_path / f"{n}.json").write_text('{"first_name": "x"}' if n in (3, 70) else '{"id": 1}', "utf-8")
    alone = privacy.folder_faults(tmp_path)
    monkeypatch.setattr(privacy, "MANY_FILES", 50)
    monkeypatch.setattr(privacy.os, "cpu_count", lambda: 2)
    assert alone and privacy.folder_faults(tmp_path) == alone


def test_the_words_of_the_law_in_the_word_index_are_not_names_of_fields(tmp_path: Path):
    (tmp_path / "data/search").mkdir(parents=True)
    (tmp_path / "data/search/w-na.json").write_text('{"navn": [1, 4], "nasjonalitet": [2]}', "utf-8")
    index = tmp_path / "data/search/index.json"
    index.write_text('{"files": {"ip": "w-ip.json", "sex": "w-sex.json", "tr": null}}', "utf-8")
    assert privacy.folder_faults(tmp_path) == []
    index.write_text('{"files": {"ip": "10.0.0.1"}}', "utf-8")
    assert "data/search/index.json: the field 'ip'" in privacy.folder_faults(tmp_path)[0]


# --- the contract ------------------------------------------------------------------------------------------------


def test_the_contract_names_the_same_fields_places_and_size_as_the_code():
    contract = (ROOT / "docs/contract/CONTRACT.md").read_text("utf-8")
    part = contract[contract.index("### Fields that could be about a person"):contract.index("## 2. Identifiers")]
    fields = {(place, field): what for place, field, what in re.findall(r"^\| `([^`]+)` \| `([^`]+)` \| (.+) \|$", part, re.M)}
    places = {place: what for place, what in re.findall(r"^\| `([^`]+)` \| ([^`|]+) \|$", part, re.M)}
    assert fields == privacy.NAMED and places == privacy.ADDRESSES
    assert f"is published is {privacy.SMALLEST_CELL}." in part and f"`{privacy.SMALL}`" in part
    assert "No protected trait is a feature of any model the portal uses" in part


def test_every_exception_is_used_by_a_table_or_a_file(database: Path, tmp_path: Path):
    """An exception nothing needs is a door left open."""
    folder = tmp_path / "dist"
    kommune = {"code": "4032", "name": "Fyresdal"}
    lines = [{"read_on": "2026-12-26", "sources": [], "near_metres": 50, "kommuner": [kommune]}, {**kommune, "base": {"names": [[1, 1, 1, "Prøvebygda"]]}, "places": []}, {"coarse": {}}]
    (tmp_path / "hazard_map.jsonl.gz").write_bytes(gzip.compress("\n".join(map(json.dumps, lines)).encode()))
    export(database, folder, None, "https://portal.example", hazard_map=tmp_path / "hazard_map.jsonl.gz")
    manifest = json.loads(next((database.parent.parent / "builds").glob("b*/build.json")).read_text("utf-8"))
    there = {(f"table {t['table']}", c["name"]) for t in manifest["tables"] for c in t["columns"]}
    # A field can stand inside a json column too (regelide_service.authorities holds {"name": ...}); the build's check reads those.
    build_folder = next((database.parent.parent / "builds").glob("b*/build.json")).parent
    for t in manifest["tables"]:
        text = (build_folder / t["file"]).read_text("utf-8")
        there |= {(where, field) for (where, field) in privacy.NAMED if where == f"table {t['table']}" and f'"{field}":' in text}
    for path in folder.rglob("*"):
        if path.is_file():
            place, text = privacy.place_of(path.relative_to(folder).as_posix()), path.read_text("utf-8")
            there |= {(place, field) for (where, field) in privacy.NAMED if where == place and re.search(f'"{field}":|<{field}>', text)}
    for path in (Path(__file__).resolve().parents[1] / "site/portal/demo").glob("*/tests.json"):   # an export with a site copies these
        place, text = privacy.place_of(f"demo/{path.parent.name}/tests.json"), path.read_text("utf-8")
        there |= {(place, field) for (where, field) in privacy.NAMED if where == place and f'"{field}":' in text}
    # A small build has no /tvilling/ (issue #1153): its fields are looked for in the program that writes them.
    root = Path(__file__).resolve().parents[1]
    written = "".join(p.read_text("utf-8") for folder in ("core/publish/ogl_publish/tvilling", "core/connectors/tvilling_pack/tvilling_pack") for p in (root / folder).glob("*.py"))
    there |= {(where, field) for (where, field) in privacy.NAMED if where.startswith("tvilling/") and f'"{field}":' in written}
    assert set(privacy.NAMED) <= there
