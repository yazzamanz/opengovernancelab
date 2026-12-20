"""The publishing path (ADR 0002, issue #125): build, database file, read API."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish.api import ROUTES, Api, openapi
from ogl_publish.build import Build, BuildFailed, Input, publish
from ogl_publish.steps import lawgraph
from ogl_publish.store import load, open_readonly
from ogl_publish.tables import Column, Table, TableError, write_table

LAW, REG = "law:2001-01-01-1", "forskrift:2002-02-02-2"
S1, S2, R1 = "section:2001-01-01-1:paragraf-1", "section:2001-01-01-1:paragraf-2", "section:2002-02-02-2:paragraf-1"


def small_graph() -> dict:
    nodes = [
        {"id": LAW, "type": "law", "title": "Lov om prøving", "short_title": "Prøveloven", "eli": "https://lovdata.no/eli/lov/2001/01/01/1", "lov_id": "2001-01-01-1"},
        {"id": REG, "type": "forskrift", "title": "Forskrift om prøving av barnehager", "eli": "https://lovdata.no/eli/forskrift/2002/02/02/2", "lov_id": "2002-02-02-2"},
        {"id": "chapter:2001-01-01-1:kapittel-1", "type": "chapter", "law_id": LAW, "number": "1", "title": "Innledning"},
        {"id": "chapter:2002-02-02-2:0", "type": "chapter", "law_id": REG, "number": "0", "title": "Uten kapittel"},
        {"id": S1, "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": "1", "title": "Formål", "status": "in_force"},
        {"id": S2, "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": "2", "title": "Virkeområde", "status": "in_force"},
        {"id": R1, "type": "section", "law_id": REG, "chapter_id": "chapter:2002-02-02-2:0", "number": "1", "title": "Opptak", "status": "in_force"},
        {"id": f"paragraph:{S1}:2", "type": "paragraph", "section_id": S1, "ordinal": 2, "text": "Andre ledd."},
        {"id": f"paragraph:{S1}:1", "type": "paragraph", "section_id": S1, "ordinal": 1, "text": "Loven skal sikre prøving."},
        {"id": f"paragraph:{R1}:1", "type": "paragraph", "section_id": R1, "ordinal": 1, "text": "Kommunen samordner opptak til barnehager, jf. loven § 1."},
        {"id": f"{REG}|reference:lov-1999", "type": "reference", "citation": "lov 1. januar 1999 nr. 1", "href": "lov/1999-01-01-1", "target_law": "1999-01-01-1"},
    ]
    edges = [
        {"id": "edge:CONTAINS:a:b:1", "type": "CONTAINS", "from": LAW, "to": S1},
        {"id": "edge:HJEMLER:1", "type": "HJEMLER", "from": REG, "to": S2, "evidence": "metadata basedOn"},
        {"id": "edge:HENVISER_TIL:2", "type": "HENVISER_TIL", "from": f"paragraph:{R1}:1", "to": S1, "evidence": "lov/2001-01-01-1/§1"},
        {"id": "edge:HENVISER_TIL:3", "type": "HENVISER_TIL", "from": S2, "to": S1, "evidence": "bare section citation"},
        {"id": "edge:HENVISER_TIL:4", "type": "HENVISER_TIL", "from": R1, "to": f"{REG}|reference:lov-1999", "evidence": "lov/1999-01-01-1"},
    ]
    return {"meta": {"schema_version": "1.3.0", "pack_dates": {"laws": "2026-12-16T02:31:31Z", "regulations": "2026-12-18T02:31:43Z"}},
            "nodes": nodes, "edges": edges}


def make_build(tmp_path: Path, graph: dict | None = None, **stated) -> Build:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(graph or small_graph()), "utf-8")
    terms = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **{**terms, **stated})])
    lawgraph.run(build, {})
    return build


@pytest.fixture
def api(tmp_path: Path) -> Api:
    folder = make_build(tmp_path).write(tmp_path / "builds")
    return Api(load(folder, tmp_path / "served"))


def get(api: Api, path: str, query: str = "") -> dict:
    status, body = api.answer("GET", path, query)
    assert status == 200, body
    return body


# --- tables and build ---------------------------------------------------------------------------------------

def test_the_same_rows_in_another_order_give_the_same_bytes(tmp_path: Path):
    table = Table("t", "test", (Column("id", nullable=False), Column("n", "integer")), key=("id",))
    first = write_table(table, [{"id": "b", "n": 2}, {"id": "a", "n": 1}], tmp_path / "x")
    second = write_table(table, [{"id": "a", "n": 1}, {"id": "b", "n": 2}], tmp_path / "y")
    assert first["sha256"] == second["sha256"] and first["rows"] == 2


@pytest.mark.parametrize("rows", [
    [{"id": "a", "other": 1}],            # a field that is not a column
    [{"n": 1}],                           # the key is missing
    [{"id": "a", "n": "1"}],              # wrong type
    [{"id": "a"}, {"id": "a"}],           # the same key twice
])
def test_a_row_that_does_not_fit_stops_the_build(tmp_path: Path, rows):
    table = Table("t", "test", (Column("id", nullable=False), Column("n", "integer")), key=("id",))
    with pytest.raises(TableError):
        write_table(table, rows, tmp_path)


def test_a_build_is_named_by_what_went_in_and_what_came_out(tmp_path: Path):
    first = make_build(tmp_path / "a").write(tmp_path / "builds")
    again = make_build(tmp_path / "b").write(tmp_path / "builds")
    assert first == again and (first / "build.json").exists()
    changed = small_graph()
    changed["nodes"][4]["title"] = "Formålet"
    assert make_build(tmp_path / "c", changed).write(tmp_path / "builds") != first


def test_a_build_that_fails_a_check_is_written_and_not_published(tmp_path: Path):
    root = tmp_path / "builds"
    good = make_build(tmp_path / "a").write(root)
    publish(root, good)
    broken = small_graph()
    broken["nodes"][6]["law_id"] = "forskrift:missing"  # a section in a document that is not there
    bad = make_build(tmp_path / "b", broken)
    with pytest.raises(BuildFailed, match="every section stands in a document"):
        bad.write(root)
    failed = [p for p in root.iterdir() if p.is_dir() and p != good]
    assert len(failed) == 1 and json.loads((failed[0] / "build.json").read_text())["passed"] is False
    with pytest.raises(BuildFailed):
        publish(root, failed[0])
    assert json.loads((root / "current.json").read_text())["build_id"] == good.name  # the last good build stays up
    with pytest.raises(ValueError, match="did not pass"):
        load(failed[0], tmp_path / "served")


def test_the_law_graph_step_keeps_every_reference(tmp_path: Path):
    build = make_build(tmp_path)
    references = {r["evidence"]: r for r in build.rows("reference")}
    assert len(references) == 4 and all(c["passed"] for c in build.checks)
    from_paragraph = references["lov/2001-01-01-1/§1"]
    assert (from_paragraph["from_kind"], from_paragraph["from_section_id"], from_paragraph["from_document_id"]) == ("paragraph", R1, REG)
    not_placed = references["lov/1999-01-01-1"]
    assert not_placed["to_id"] is None and not_placed["to_kind"] == "not_placed" and not_placed["href"] == "lov/1999-01-01-1"
    sections = {r["id"]: r for r in build.rows("section")}
    assert sections[S1]["text"] == "Loven skal sikre prøving.\nAndre ledd." and sections[S1]["referred_by"] == 2
    assert sections[S2]["text"] is None and sections[S2]["referred_by"] == 1


# --- database file ------------------------------------------------------------------------------------------

def test_the_database_file_is_named_by_the_build_and_cannot_be_written(tmp_path: Path):
    folder = make_build(tmp_path).write(tmp_path / "builds")
    path = load(folder, tmp_path / "served")
    assert path.name == f"{folder.name}.sqlite" and load(folder, tmp_path / "served") == path
    db = open_readonly(path)
    assert db.execute("SELECT COUNT(*) FROM section").fetchone()[0] == 3
    with pytest.raises(Exception):
        db.execute("DELETE FROM section")


# --- API ----------------------------------------------------------------------------------------------------

def test_every_route_answers_with_the_envelope(api: Api):
    queries = {"/v1/lookup": f"document={LAW}&number=1", "/v1/search": "q=prøving"}
    for route in ROUTES:
        path = route.path.replace("{id}", S1 if "/sections/" in route.path else LAW)
        body = get(api, path, queries.get(route.path, ""))
        assert set(body) >= {"data", "build", "provenance", "statements", "caveats"}, route.path
        assert body["build"]["id"] == api.manifest["build_id"]
        assert set(body["statements"]) >= {"link_class", "review_status"}
        if route.path != "/v1/build":
            assert body["provenance"] == [{"source": "lovdata", "licence": "NLOD-2.0", "licence_verified": True,
                                           "attribution": "Lovdata, NLOD 2.0", "retrieved_at": None,
                                           "as_of": "laws 2026-12-16T02:31:31Z; regulations 2026-12-18T02:31:43Z"}], route.path


def test_what_refers_to_a_section(api: Api):
    body = get(api, f"/v1/sections/{S1}/referred-by")
    assert [(r["from_document_id"], r["type"]) for r in sorted(body["data"], key=lambda r: r["from_document_id"])] == [
        (REG, "HENVISER_TIL"), (LAW, "HENVISER_TIL")]
    assert body["page"]["total_by_type"] == {"HENVISER_TIL": 2} and body["statements"]["link_class"] == "asserted"
    assert any("Circulars" in caveat for caveat in body["caveats"])
    assert get(api, f"/v1/sections/{S2}/referred-by", "type=HJEMLER")["data"][0]["from_id"] == REG
    whole_law = get(api, f"/v1/documents/{LAW}/referred-by")
    assert whole_law["page"]["total_by_type"] == {"HENVISER_TIL": 2, "HJEMLER": 1}


def test_pages_follow_each_other_and_miss_nothing(api: Api):
    seen, after = [], ""
    while True:
        body = get(api, f"/v1/documents/{LAW}/referred-by", f"limit=1{after}")
        seen += [r["id"] for r in body["data"]]
        if body["page"]["next_after"] is None:
            break
        after = f"&after={body['page']['next_after']}"
    assert len(seen) == 3 and seen == sorted(set(seen))


def test_a_section_comes_with_its_text_document_and_headings(api: Api):
    data = get(api, f"/v1/sections/{S1}")["data"]
    assert data["text"].startswith("Loven skal sikre") and data["document"]["short_title"] == "Prøveloven"
    assert [c["title"] for c in data["chapters"]] == ["Innledning"]


def test_lookup_by_number_gives_a_list(api: Api):
    assert [r["id"] for r in get(api, "/v1/lookup", f"document={LAW}&number=2")["data"]] == [S2]
    assert get(api, "/v1/lookup", f"document={LAW}&number=99")["data"] == []


def test_word_search_finds_words_as_written_and_by_their_beginning(api: Api):
    hit = get(api, "/v1/search", "q=barnehager")["data"]
    assert [r["id"] for r in hit] == [R1] and "[barnehager]" in hit[0]["snippet"]
    assert get(api, "/v1/search", "q=barnehage")["data"] == []
    assert [r["id"] for r in get(api, "/v1/search", "q=barnehage*")["data"]] == [R1]
    assert {r["id"] for r in get(api, "/v1/search", "q=prøving&in=document")["data"]} == {REG, LAW}
    # what the reader types is never read as a search operator
    assert get(api, "/v1/search", 'q=opptak" OR "x')["data"] == []


@pytest.mark.parametrize(("path", "query", "status"), [
    ("/v1/sections/nope", "", 404), ("/v1/nowhere", "", 404), ("/v1/search", "", 400), ("/v1/search", "q=%22", 400),
    ("/v1/documents", "kind=book", 400), ("/v1/documents", "limit=0", 400), ("/v1/documents", "limit=9999", 400),
    ("/v1/documents", "colour=red", 400), (f"/v1/sections/{S1}/referred-by", "type=LIKER", 400),
])
def test_a_wrong_request_gets_one_sentence_and_no_guess(api: Api, path, query, status):
    got, body = api.answer("GET", path, query)
    assert got == status and set(body) == {"error", "build"} and body["error"]["message"]


def test_only_get_is_answered(api: Api):
    assert api.answer("POST", "/v1/documents", "")[0] == 405


def test_the_same_request_gives_the_same_bytes_and_a_cache_can_keep_them(api: Api):
    def call(extra: dict | None = None) -> tuple[str, dict, bytes]:
        seen: dict = {}
        environ = {"REQUEST_METHOD": "GET", "PATH_INFO": f"/v1/sections/{S1}/referred-by", "QUERY_STRING": "", **(extra or {})}
        body = b"".join(api(environ, lambda status, headers: seen.update(status=status, headers=dict(headers))))
        return seen["status"], seen["headers"], body
    status, headers, body = call()
    assert status.startswith("200") and call()[2] == body and headers["X-Build-Id"] == api.manifest["build_id"]
    assert "max-age" in headers["Cache-Control"]
    assert call({"HTTP_IF_NONE_MATCH": headers["ETag"]})[0].startswith("304")


def test_the_api_document_lists_every_route(api: Api):
    document = openapi()
    assert set(document["paths"]) == {route.path for route in ROUTES}
    assert api.answer("GET", "/v1/openapi.json", "")[1] == document


# --- QA on PR 128 -------------------------------------------------------------------------------------------

def test_many_threads_on_one_api_get_the_same_answers_as_one(api: Api):
    import threading

    requests = [(f"/v1/sections/{S1}", ""), (f"/v1/sections/{S1}/referred-by", ""), (f"/v1/documents/{LAW}/referred-by", "limit=2"),
                ("/v1/search", "q=prøving"), ("/v1/lookup", f"document={LAW}&number=2"), (f"/v1/sections/{S2}/refers-to", "")]
    expected = [json.dumps(api.answer("GET", path, query), sort_keys=True) for path, query in requests]
    wrong: list[str] = []

    def work() -> None:
        for _ in range(150):
            for (path, query), right in zip(requests, expected):
                try:
                    got = json.dumps(api.answer("GET", path, query), sort_keys=True)
                except Exception as error:  # noqa: BLE001 - any fault in a thread is a wrong answer here
                    got = repr(error)
                if got != right:
                    wrong.append(f"{path}: {got[:120]}")

    threads = [threading.Thread(target=work) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert wrong == []


def test_the_build_id_covers_what_the_build_says_about_its_inputs(tmp_path: Path):
    root = tmp_path / "builds"
    verified = make_build(tmp_path / "a").write(root)
    not_verified = make_build(tmp_path / "b", licence_verified=False).write(root)
    other_date = make_build(tmp_path / "c", retrieved_at="2026-12-19").write(root)
    assert len({verified, not_verified, other_date}) == 3
    assert json.loads((not_verified / "build.json").read_text())["inputs"][0]["licence_verified"] is False
    assert json.loads((other_date / "build.json").read_text())["inputs"][0]["retrieved_at"] == "2026-12-19"


def test_a_build_folder_that_was_changed_is_not_written_over(tmp_path: Path):
    root = tmp_path / "builds"
    folder = make_build(tmp_path / "a").write(root)
    manifest = json.loads((folder / "build.json").read_text())
    manifest["inputs"][0]["licence_verified"] = False
    (folder / "build.json").write_text(json.dumps(manifest))
    with pytest.raises(BuildFailed, match="left as it is"):
        make_build(tmp_path / "b").write(root)
    assert json.loads((folder / "build.json").read_text())["inputs"][0]["licence_verified"] is False


def test_the_date_of_the_law_data_is_read_from_the_graph(api: Api):
    entry = get(api, f"/v1/sections/{S1}")["provenance"][0]
    assert entry["as_of"] == "laws 2026-12-16T02:31:31Z; regulations 2026-12-18T02:31:43Z"


def test_a_failed_check_says_what_failed(tmp_path: Path):
    broken = small_graph()
    broken["nodes"][6]["law_id"] = "forskrift:missing"
    with pytest.raises(BuildFailed, match=r"every section stands in a document that is a row: 1 offending, first: \['section:2002-02-02-2:paragraf-1'\]"):
        make_build(tmp_path, broken).write(tmp_path / "builds")


def test_a_fault_of_the_server_is_answered_in_one_sentence(api: Api, monkeypatch, capsys):
    import ogl_publish.api as module

    def broken(request):
        raise RuntimeError("secret detail")
    route = next(r for r in module.ROUTES if r.path == "/v1/documents/{id}")
    monkeypatch.setattr(api, "routes", [(route.pattern, module.Route(route.path, route.summary, broken))])
    status, body = api.answer("GET", f"/v1/documents/{LAW}", "")
    assert status == 500 and set(body) == {"error", "build"} and "secret" not in json.dumps(body)
    assert "secret detail" in capsys.readouterr().err


def test_the_sign_for_section_is_not_a_search_word(api: Api):
    body = get(api, "/v1/search", "q=§ 1")
    assert any("/v1/lookup" in caveat for caveat in body["caveats"])
    assert api.answer("GET", "/v1/search", "q=§")[0] == 400
