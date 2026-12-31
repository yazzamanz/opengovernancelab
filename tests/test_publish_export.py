"""A build written out as plain files for a static host (ADR 0003)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish import export as module, outsidelinks
from ogl_publish.api import Api
from ogl_publish.export import ExportError, export
from ogl_publish.store import load

from test_publish import LAW, R1, REG, S1, S2, get, make_build


@pytest.fixture
def exported(tmp_path: Path) -> tuple[Path, Api, dict]:
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<!doctype html><title>portal</title>", "utf-8")
    report = export(database, tmp_path / "dist", site)
    return tmp_path / "dist", Api(database), report


def read(folder: Path, name: str):
    return json.loads((folder / "data" / name).read_text("utf-8"))


def test_the_folder_holds_the_page_the_headers_and_the_build(exported):
    folder, api, report = exported
    assert (folder / "index.html").read_text("utf-8").startswith("<!doctype html>")
    assert "/data/*" in (folder / "_headers").read_text("utf-8")
    build = read(folder, "build.json")
    assert build["build"]["id"] == api.manifest["build_id"] == report["build"]
    assert [p["input"] for p in build["provenance"]["eu_acts"]] == ["laws_pack", "regulations_pack"]
    assert all(p["licence"] == "NLOD-2.0" and p["licence_verified"] is True for p in build["provenance"]["law_graph"])
    assert any("not legal advice" in c for c in build["caveats"]["section"])
    assert any("has not been measured" in c for c in build["caveats"]["eu_acts"])
    assert {k: len(v) for k, v in build["caveats_nb"].items()} == {k: len(v) for k, v in build["caveats"].items()}
    assert all(nb != en for kind in build["caveats"] for nb, en in zip(build["caveats_nb"][kind], build["caveats"][kind]))
    assert {k: len(v) for k, v in build["caveats_nb_short"].items()} == {k: len(v) for k, v in build["caveats"].items()}
    assert all(short != en and 0 < len(short.split()) <= 20 for kind in build["caveats"] for short, en in zip(build["caveats_nb_short"][kind], build["caveats"][kind]))
    written = [p for p in (folder / "data").rglob("*") if p.suffix in (".json", ".md")]   # .md: the brief of a service, for an AI agent (issue #191)
    assert report["files"] == len(written)


def test_a_document_file_says_what_the_api_says(exported):
    folder, api, _ = exported
    law = read(folder, "doc/law-2001-01-01-1.json")
    assert law["document"] == get(api, f"/v1/documents/{LAW}")["data"]
    sections = {s["id"]: s for s in law["sections"]}
    full = get(api, f"/v1/sections/{S1}")["data"]
    assert {k: sections[S1][k] for k in ("number", "title", "status", "text", "referred_by", "lovdata_url", "lovdata_url_built_by")} == {k: full[k] for k in ("number", "title", "status", "text", "referred_by", "lovdata_url", "lovdata_url_built_by")}
    by_api = sorted((r["type"], r["from_document_id"], r["from_section_id"], r["to_id"]) for r in get(api, f"/v1/documents/{LAW}/referred-by")["data"])
    assert sorted((r[0], r[1], r[2], r[4]) for r in law["referred_by"]) == by_api and len(by_api) == 3
    assert [[r["act"], r["mentions"], r["carries_out"], r["names"]] for r in get(api, f"/v1/documents/{LAW}/eu-acts")["data"]] == law["eu_acts"]
    regulation = read(folder, "doc/forskrift-2002-02-02-2.json")
    out = get(api, f"/v1/sections/{R1}/refers-to")["data"]
    assert sorted((r[0], r[2] or "", r[6] or "") for r in regulation["refers_to"] if r[1] == R1) == sorted((r["type"], r["to_id"] or "", r["citation"] or "") for r in out)


def test_the_list_of_documents_and_of_eu_acts(exported):
    folder, api, _ = exported
    documents = read(folder, "documents.json")
    assert [d[0] for d in documents] == [REG, LAW] and documents[1][3] == "Lov om prøving"
    acts = read(folder, "eu_acts.json")
    pairs = {(act, documents[i][0]): (mentions, carried) for act, rows in acts.items() for i, mentions, carried in rows}
    by_api = {(r["act"], r["document_id"]): (r["mentions"], r["carries_out"]) for doc in (LAW, REG) for r in get(api, f"/v1/documents/{doc}/eu-acts")["data"]}
    assert pairs == by_api and len(pairs) == 9


def sections_with(folder: Path, word: str) -> list[str]:
    index = read(folder, "search/index.json")
    name = index["files"].get(module.word_key(word, 2))
    found, number = [], 0
    for step in (read(folder, "search/" + name) if name else {}).get(word, []):
        number += step
        found.append(read(folder, f"search/s-{number // index['sections_per_file']}.json")[number % index["sections_per_file"]][0])
    return found


def test_the_word_index_finds_the_sections_the_api_finds(exported):
    folder, api, _ = exported
    for word in ("barnehager", "prøving", "loven", "ledd", "1"):
        assert sorted(sections_with(folder, word)) == sorted(r["id"] for r in get(api, "/v1/search", f"q={word}")["data"]), word
    assert sections_with(folder, "barnehage") == [] and sections_with(folder, "virkeområde") == [S2]
    assert read(folder, "search/index.json")["too_common"] == []


def test_a_word_in_too_many_sections_is_left_out_and_named(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(module, "TOO_COMMON", 1)
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    index = read(tmp_path / "dist", "search/index.json")
    assert index["too_common"] == ["loven"] and sections_with(tmp_path / "dist", "loven") == []
    assert sections_with(tmp_path / "dist", "barnehager") == [R1]
    build = read(tmp_path / "dist", "build.json")  # the words left out are named before anyone searches for them
    assert any(c.startswith("A word that stands in more than 1 sections is not searched for: loven.") for c in build["caveats"]["search"])
    assert any(c.startswith("Et ord som står i mer enn 1 paragrafer, søkes det ikke etter: loven.") for c in build["caveats_nb"]["search"])


def test_the_search_says_how_bokmal_and_nynorsk_are_searched(exported):
    """Issue #124: the search answer says that every file is searched alike, that a word is found only in the form the text
    has it, and that the Constitution is searched in bokmål only. What it says of æ, ø and å holds for both the API and the files."""
    from ogl_publish.api import NORWEGIAN, SEARCH_LANGUAGE

    folder, api, _ = exported
    build = read(folder, "build.json")
    assert SEARCH_LANGUAGE in build["caveats"]["search"] and NORWEGIAN[SEARCH_LANGUAGE] in build["caveats_nb"]["search"]
    assert "only Norwegian" in SEARCH_LANGUAGE and "Constitution is searched in bokmål only" in SEARCH_LANGUAGE
    assert any(c.endswith("; no word in this build does.") for c in build["caveats"]["search"])
    for where in ("section", "document"):
        body = get(api, "/v1/search", f"q=pr%C3%B8ving&in={where}")
        assert SEARCH_LANGUAGE in body["caveats"] and NORWEGIAN[SEARCH_LANGUAGE] in body["caveats_nb"]
    assert sections_with(folder, "prøving") and get(api, "/v1/search", "q=pr%C3%B8ving")["data"]
    for other in ("proving", "proeving"):  # ø is not matched with o or oe
        assert sections_with(folder, other) == [] and get(api, "/v1/search", f"q={other}")["data"] == []


def test_a_large_file_of_words_is_split_by_the_third_letter(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(module, "SPLIT_WORD_FILE_AT", 1)
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    index = read(tmp_path / "dist", "search/index.json")
    assert index["files"]["ba"] is None and index["files"]["bar"] == "w-bar.json"
    assert "barnehager" in read(tmp_path / "dist", "search/w-bar.json")


def test_the_export_stops_when_the_folder_would_not_fit_a_host(tmp_path: Path, monkeypatch):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    monkeypatch.setattr(module, "MAX_FILES", 3)
    with pytest.raises(ExportError, match="more than 3 files"):
        export(database, tmp_path / "a")
    monkeypatch.setattr(module, "MAX_FILES", 30_000)
    monkeypatch.setattr(module, "MAX_FILE_BYTES", 100)
    with pytest.raises(ExportError, match="the limit is 100"):
        export(database, tmp_path / "b")


def test_no_file_of_the_folder_is_larger_than_the_limit_and_the_sites_own_files_are_held_to_it_too(exported, tmp_path: Path, monkeypatch):
    """A larger file stops the export, and then nothing can be deployed, as on 22 December 2026."""
    folder, _, _ = exported
    assert module.MAX_FILE_BYTES == 15 * 1024 * 1024 and max(p.stat().st_size for p in folder.rglob("*") if p.is_file()) <= module.MAX_FILE_BYTES
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    (tmp_path / "own").mkdir()
    (tmp_path / "own" / "index.html").write_text("<!doctype html>", "utf-8")
    (tmp_path / "own" / "stor.txt").write_text("x" * 400_000, "utf-8")
    monkeypatch.setattr(module, "MAX_FILE_BYTES", 380_000)   # above build.json, which lists every route, and below stor.txt
    with pytest.raises(ExportError, match="stor.txt is 400000 bytes"):
        export(database, tmp_path / "too-large", tmp_path / "own")


def test_a_folder_that_is_not_empty_is_not_written_into(tmp_path: Path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "old.txt").write_text("x")
    with pytest.raises(ExportError, match="not empty"):
        export(database, tmp_path / "dist")


def test_the_page_reads_plain_files_when_they_are_there():
    reader = (Path(__file__).resolve().parents[1] / "site" / "portal" / "reader.js").read_text("utf-8")
    assert 'request("data/build.json"' in reader and "async function staticApi(" in reader and "async function serverApi(" in reader


def test_the_sections_in_a_document_file_come_in_the_order_of_the_source(tmp_path: Path):
    from test_publish import small_graph

    graph = small_graph()
    graph["nodes"].append({"id": "section:2001-01-01-1:paragraf-0", "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1",
                           "number": "0", "title": "Sist i kilden", "status": "in_force"})
    database = load(make_build(tmp_path, graph).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    assert [s["number"] for s in read(tmp_path / "dist", "doc/law-2001-01-01-1.json")["sections"]] == ["1", "2", "0"]


def test_the_kommune_boundaries_are_copied_as_they_are_and_only_when_given(exported, tmp_path: Path):
    folder, api, _ = exported
    assert not (folder / "data" / "kommunegrenser.json").exists()
    borders = tmp_path / "kommunegrenser.json"
    borders.write_text(json.dumps({"licence": "CC-BY-4.0", "attribution": "© Kartverket", "kommuner": {"0301": [[104000, 598000, 109000, 598000, 109000, 601000]]}}), "utf-8")
    export(next((tmp_path / "served").glob("*.sqlite")), tmp_path / "with", None, kommune_borders=borders)
    assert (tmp_path / "with" / "data" / "kommunegrenser.json").read_bytes() == borders.read_bytes()


def test_the_folder_lists_the_outside_links_it_carries_and_nothing_was_asked(exported):
    """What the link check asks for (issue #424): each address once, with where it stands."""
    folder, _, summary = exported
    said = read(folder, "outside_links.json")
    assert [p["file"] for p in said["parts"]] == ["data/outside_links/1.json"]
    links = {row["url"]: row for row in read(folder, "outside_links/1.json")}
    assert said["links"] == len(links)
    assert summary["outside_links"] == len(links) and list(links) == sorted(links)
    form = links["https://www.brreg.no/skjema"]
    assert form["carried_by"][0]["file"] == "data/forms.json" and form["carried_by"][0]["page"].startswith("#form/") and form["forms"]
    # A section's own address at Lovdata is not in it (one for nearly every section); what a source outside gives there is (issue #505).
    at_lovdata = {url: row for url, row in links.items() if outsidelinks.is_lovdata(url)}
    assert at_lovdata and not any(place["field"] == "lovdata_url" for row in at_lovdata.values() for place in row["carried_by"])
    assert all(row["carried_by"] for row in at_lovdata.values()) and any(place["file"] == "data/regelide_services.json" for row in at_lovdata.values() for place in row["carried_by"])
    # What they were held against stands in a file of its own and in the build notes; nothing was asked.
    checked = read(folder, "lovdata_addresses.json")
    assert checked["counts"] == read(folder, "build.json")["notes"]["lovdata_addresses"] and checked["counts"]["asked"] == 0
    assert checked["counts"]["addresses"] == len(at_lovdata) and checked["counts"]["do_not_fit"] == len(checked["do_not_fit"])
    assert "ikke dermed feil" in checked["about"] and "ikke dermed opphevet" in checked["about"]


def test_a_build_whose_links_pass_the_limit_of_one_file_is_exported(tmp_path: Path, monkeypatch):
    """Issue #1049: the list was one file and would have stopped the publish. Here the links alone are over the limit."""
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<!doctype html><title>portal</title>", "utf-8")
    urls = [f"https://lang.example.no/{n:05}/{'a' * 900}" for n in range(16_000)]
    for part in range(2):  # the pages that carry them are within the limit
        (site / f"lenker{part}.js").write_text("\n".join(f'"{url}"' for url in urls[part::2]), "utf-8")
    report = export(database, tmp_path / "dist", site)
    listed = tmp_path / "dist" / outsidelinks.FILE
    assert len(json.dumps(outsidelinks.rows(outsidelinks.read(listed)))) > module.MAX_FILE_BYTES
    sizes = [p.stat().st_size for p in (tmp_path / "dist" / outsidelinks.PARTS).iterdir()]
    assert len(sizes) > 3 and max(sizes) <= outsidelinks.PART_BYTES < module.MAX_FILE_BYTES / 3
    links = outsidelinks.read(listed)
    assert set(urls) <= set(links) and report["outside_links"] == len(links) and links == outsidelinks.collect(tmp_path / "dist")
