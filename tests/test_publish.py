"""The publishing path (ADR 0002, issue #125): build, database file, read API."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pytest

from ogl_publish.api import ROUTES, Api, openapi
from ogl_publish.build import Build, BuildFailed, Input, publish
from ogl_publish.steps import euacts, lawgraph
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


def document_file(dokid: str, title: str, header: str, body: str) -> str:
    return (f'<html lang="nb"><head><title>{title}</title></head><body><header class="documentHeader"><dl class="data-document-key-info">'
            f'<dt class="dokid">DokumentID</dt><dd class="dokid">{dokid}</dd><dt class="title">Tittel</dt><dd class="title">{title}</dd>{header}</dl></header>'
            f'<main class="documentBody" id="dokument">{body}</main></body></html>')


def legal_article(number: str, anchor: str, text: str) -> str:
    return (f'<article class="legalArticle" data-name="§{number}" id="{anchor}"><h2 class="legalArticleHeader">'
            f'<span class="legalArticleValue">§ {number}</span></h2><article class="legalP">{text}</article></article>')


LAW_FILE = document_file(
    "NL/lov/2001-01-01-1", "Lov om prøving",
    '<dt class="eeaReferences">EØS-henvisninger</dt><dd class="eeaReferences"><a href="avtale/avt-1992-05-02-1-v9">EØS-avtalen vedlegg IX</a> nr. 8 '
    '(direktiv <a href="eu/32009l0103">2009/103/EF</a> som endret ved direktiv <a href="eu/32021l2118">(EU) 2021/2118</a>).</dd>',
    legal_article("1", "paragraf-1", 'Med forbruker menes det samme som i direktiv <a href="eu/32011l0083*">2011/83/EU</a>.')
    + legal_article("2", "paragraf-2", "Tekst."))
REG_FILE = document_file(
    "SF/forskrift/2002-02-02-2", "Forskrift om prøving av barnehager",
    '<dt class="miscInformation">Annet</dt><dd class="miscInformation">Hjemmel: Fastsatt med hjemmel i lov 1. januar 2001 nr. 1 § 2. '
    'EØS-henvisninger: EØS-avtalen vedlegg II kap. XII nr. 54zzzzp (forordning <a href="eu/32008r1331">(EF) nr. 1331/2008</a>). '
    'Endret ved forskrift 3 mars 2020 nr. 1, som gjennomfører forordning <a href="eu/32019r1381">(EU) 2019/1381</a>.</dd>',
    legal_article("1", "paragraf-1",
                  'EØS-avtalen vedlegg II kapittel XII nr. 54zzzzp (forordning <a href="eu/32008r1331">(EF) nr. 1331/2008</a> som endret ved forordning '
                  '<a href="eu/32019r1381">(EU) 2019/1381</a>) og nr. 13i (forordning <a href="eu/32020r0691">(EU) 2020/691</a> med utfyllende bestemmelser til '
                  'forordning <a href="eu/32016r0429">(EU) 2016/429</a>) gjelder som forskrift med de tilpasninger som følger av vedlegg II, jf. '
                  'forordning <a href="eu/32002r0178">(EF) nr. 178/2002</a>.<sup class="footnote">Se <a href="eu/12016e/a288">TEUV art. 288</a>.</sup>'))


def pack(path: Path, files: dict[str, str]) -> Path:
    with tarfile.open(path, "w:bz2") as archive:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


def make_build(tmp_path: Path, graph: dict | None = None, **stated) -> Build:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(graph or small_graph()), "utf-8")
    lovdata = {**dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0"), **stated}
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": REG_FILE})), **lovdata)])
    lawgraph.run(build, {})
    euacts.run(build, {})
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
        path = route.path.replace("{id}", S1 if "/sections/" in route.path else LAW).replace("{act}", "32009l0103")
        body = get(api, path, queries.get(route.path, ""))
        assert set(body) >= {"data", "build", "provenance", "statements", "caveats"}, route.path
        assert body["build"]["id"] == api.manifest["build_id"]
        assert set(body["statements"]) >= {"link_class", "review_status"}
        if route.path != "/v1/build":
            assert body["provenance"], route.path
            for entry in body["provenance"]:
                assert entry["source"] == "lovdata" and entry["licence"] == "NLOD-2.0" and entry["licence_verified"] is True
                assert entry["input"] in ("law_graph", "laws_pack", "regulations_pack") and len(entry["sha256"]) == 64
    assert [e["input"] for e in get(api, f"/v1/sections/{S1}")["provenance"]] == ["law_graph"]
    assert [e["input"] for e in get(api, f"/v1/documents/{LAW}/eu-acts")["provenance"]] == ["laws_pack", "regulations_pack"]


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
    assert all(i["licence_verified"] is False for i in json.loads((not_verified / "build.json").read_text())["inputs"])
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


# --- EU acts (issue #118) -----------------------------------------------------------------------------------

def mentions(build: Build) -> dict[str, dict]:
    return {f"{r['document_id']} {r['act']} {r['stands_in'].split(':')[0]}": r for r in build.rows("eu_act_mention")}


def test_every_link_to_an_eu_act_is_a_row_with_the_act_as_written(tmp_path: Path):
    build = make_build(tmp_path)
    rows = build.rows("eu_act_mention")
    assert len(rows) == 11 and all(c["passed"] for c in build.checks)
    starred = next(r for r in rows if r["act"] == "32011l0083*")
    assert starred["starred"] and starred["act_well_formed"] and starred["section_id"] == S1 and starred["anchor"] == "paragraf-1"
    treaty = next(r for r in rows if r["act"] == "12016e")
    assert not treaty["act_well_formed"] and treaty["part"] == "a288" and treaty["href"] == "eu/12016e/a288"
    assert [r["ordinal"] for r in rows if r["document_id"] == REG] == list(range(1, 9))


def test_carries_out_is_said_in_two_places_only_and_only_of_the_act_itself(tmp_path: Path):
    found = {key: (r["relation"], r["basis"]) for key, r in mentions(make_build(tmp_path)).items()}
    assert found == {
        f"{LAW} 32009l0103 header": ("carries_out", "header_eea_reference"),
        f"{LAW} 32021l2118 header": ("names", "amending_act"),
        f"{LAW} 32011l0083* text": ("names", "text"),                       # named in a definition
        f"{REG} 32008r1331 header": ("carries_out", "header_eea_reference"),
        f"{REG} 32019r1381 header": ("names", "header_other"),              # in the list of changes, after the statement ended
        f"{REG} 32008r1331 text": ("carries_out", "incorporation_clause"),
        f"{REG} 32019r1381 text": ("names", "amending_act"),
        f"{REG} 32020r0691 text": ("carries_out", "incorporation_clause"),  # a new entry of the Agreement in the same clause
        f"{REG} 32016r0429 text": ("names", "other_act_in_statement"),      # "med utfyllende bestemmelser til …"
        f"{REG} 32002r0178 text": ("names", "text"),                        # after "gjelder som forskrift"
        f"{REG} 12016e text": ("names", "footnote"),
    }


def test_acts_per_document_and_documents_per_act_are_the_same_pairs(api: Api):
    by_document = {(r["act"], r["document_id"]) for doc in (LAW, REG) for r in get(api, f"/v1/documents/{doc}/eu-acts")["data"]}
    acts = [r["act"] for r in get(api, "/v1/eu-acts")["data"]]
    by_act = {(r["act"], r["document_id"]) for act in acts for r in get(api, f"/v1/eu-acts/{act.replace('*', '%2A')}")["data"]}
    assert by_document == by_act and len(by_document) == 9
    carried = get(api, f"/v1/documents/{REG}/eu-acts", "relation=carries_out")["data"]
    assert [r["act"] for r in carried] == ["32008r1331", "32020r0691"]
    both = next(r for r in get(api, f"/v1/documents/{REG}/eu-acts")["data"] if r["act"] == "32019r1381")
    assert (both["mentions"], both["carries_out"], both["names"]) == (2, 0, 2)
    assert get(api, "/v1/eu-acts/32008r1331")["data"][0]["title"].startswith("Forskrift om prøving")
    assert api.answer("GET", "/v1/eu-acts/39999r0001", "")[0] == 404


def test_mentions_come_in_the_order_of_the_file_and_say_what_they_are(api: Api):
    first = get(api, f"/v1/documents/{REG}/eu-act-mentions", "limit=3")
    assert [r["ordinal"] for r in first["data"]] == [1, 2, 3] and first["page"]["next_after"] == "3"
    rest = get(api, f"/v1/documents/{REG}/eu-act-mentions", "limit=200&after=3")
    assert [r["ordinal"] for r in rest["data"]] == [4, 5, 6, 7, 8] and rest["page"]["next_after"] is None
    assert any("not checked against the EEA Agreement" in c for c in first["caveats"])
    assert [r["basis"] for r in get(api, f"/v1/documents/{REG}/eu-act-mentions", "relation=carries_out")["data"]] == [
        "header_eea_reference", "incorporation_clause", "incorporation_clause"]
