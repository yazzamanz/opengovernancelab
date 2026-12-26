"""Demos of services (issue #638): the lines in the drafts, the route, the file and the folders the export copies."""

from __future__ import annotations

import json
import threading
import urllib.request
from pathlib import Path

import pytest

from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, PROTOTYPES_ARE, Api
from ogl_publish.export import ExportError, export
from ogl_publish.steps import modeltext, prototypes
from ogl_publish.store import load
from test_portal_reader import NODE, run_reader
from test_publish import TIES, TYPE, get, make_build
from test_rundskriv_comments_portal import find, needs_node, render, text


def demo(**change) -> dict:
    return {"id": "service-prototype-prove", "kind": "service_prototype", "service_type": TYPE, "path": "demo/prove/", "title_nb": "Prøvetjenesten", "first_built_on": "2026-12-22",
            "built_from": "build_basis", "first_run": {"passed": 9, "of": 10, "gaps": 2}, "now": {"passed": 10, "of": 10, "on": "2026-12-24"}, "gaps_nb": ["Satsen manglet."],
            "open_nb": ["Hvem vurderer unntak?"], "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed", **change}


def built(tmp_path: Path, *lines: dict):
    build = make_build(tmp_path, drafts=[*TIES, *lines])
    prototypes.run(build, {})
    return build


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def site_with(tmp_path: Path, slug: str = "prove") -> Path:
    folder = tmp_path / "site" / "demo" / slug
    folder.mkdir(parents=True)
    (tmp_path / "site/index.html").write_text("<!doctype html><title>portal</title>", "utf-8")
    (folder / "index.html").write_text('<!doctype html><title>Demo: Prøve</title><a href="https://www.example.no/veileder">Veileder</a>', "utf-8")
    (folder / "engine.js").write_text("const Engine = {};", "utf-8")
    (folder / "tests.json").write_text("[]", "utf-8")
    (folder / "notes.md").write_text("Not for the site.", "utf-8")
    return tmp_path / "site"


def test_the_route_the_file_and_the_reader_give_the_same_and_the_folder_is_copied(tmp_path: Path):
    build = built(tmp_path, demo())
    modeltext.guard(build, {})
    assert failed(build) == []
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    dist = tmp_path / "dist"
    export(database, dist, site_with(tmp_path), "https://portal.example")
    body = get(Api(database), "/v1/service-prototypes")
    [row] = body["data"]
    assert row["service_type_id"] == TYPE and row["service_type_label"] and row["now"] == {"passed": 10, "of": 10, "on": "2026-12-24"} and row["gaps_nb"] == ["Satsen manglet."]
    assert row["review_status"] == body["statements"]["review_status"] == "unreviewed" and row["generated_by"] == {"model": "Prøvemodell", "version": "1"}
    assert body["caveats"] == [PROTOTYPES_ARE] and PROTOTYPES_ARE in NORWEGIAN and len(NORWEGIAN_SHORT[PROTOTYPES_ARE].split()) <= 20
    assert json.loads((dist / "data/service_prototypes.json").read_text("utf-8")) == body["data"]
    assert sorted(p.name for p in (dist / "demo/prove").iterdir()) == ["engine.js", "index.html", "tests.json"]
    links = {r["url"]: r for r in json.loads((dist / "data/outside_links.json").read_text("utf-8"))}
    assert links["https://www.example.no/veileder"]["carried_by"][0]["file"] == "demo/prove/index.html"
    assert "Disallow: /demo/" in (dist / "robots.txt").read_text("utf-8") and "/demo/" not in (dist / "sitemap.xml").read_text("utf-8")
    if NODE is None:
        pytest.skip("node is not here: the reader is not run")
    (answer,), _ = run_reader(dist, [("/service-prototypes", {})])
    assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_the_export_stops_when_a_named_demo_is_not_there(tmp_path: Path):
    database = load(built(tmp_path, demo(path="demo/en-annen/")).write(tmp_path / "builds"), tmp_path / "served")
    with pytest.raises(ExportError, match="demo/en-annen/"):
        export(database, tmp_path / "dist", site_with(tmp_path))
    assert export(database, tmp_path / "without-a-site")["files"]


def test_a_build_without_demos_says_so(tmp_path: Path):
    build = built(tmp_path)
    assert "service_prototype" not in build.tables
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    status, body = Api(database).answer("GET", "/v1/service-prototypes", "")
    assert status == 404 and "no demos" in body["error"]["message"]
    export(database, tmp_path / "dist")
    assert json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_service_prototypes"] is False


@pytest.mark.parametrize(("change", "check"), [
    ({"review_status": "reviewed"}, "unreviewed and says which model"),
    ({"generated_by": {"model": "Prøvemodell"}}, "unreviewed and says which model"),
    ({"service_type": "service_type:finnes-ikke"}, "service type of this build"),
    ({"path": "demo/../data/"}, "folder under demo/"), ({"path": "https://example.no/"}, "folder under demo/"), ({"path": "demo/Prove/"}, "folder under demo/"),
    ({"now": {"passed": 11, "of": 10, "on": "2026-12-24"}}, "more test cases than there are"),
    ({"now": {"passed": None, "of": 10, "on": "2026-12-24"}}, "fields of the contract"),
    ({"built_from": "guess"}, "fields of the contract"), ({"gaps_nb": "Satsen manglet."}, "fields of the contract"), ({"first_run": None}, "fields of the contract"),
])
def test_what_stops_the_build(tmp_path: Path, change: dict, check: str):
    assert any(check in name for name in failed(built(tmp_path, demo(**change))))


def test_a_first_run_nobody_counted_is_let_in_and_a_demo_twice_is_not(tmp_path: Path):
    assert failed(built(tmp_path / "a", demo(first_run={"passed": None, "of": None, "gaps": None}))) == []
    assert any("twice" in name for name in failed(built(tmp_path / "b", demo(), demo(id="another"))))


def test_the_server_for_a_desk_serves_a_folders_page(tmp_path: Path, monkeypatch):
    from wsgiref import simple_server

    from ogl_publish.__main__ import main

    database, made = load(built(tmp_path, demo()).write(tmp_path / "builds"), tmp_path / "served"), []
    real = simple_server.make_server
    monkeypatch.setattr(simple_server, "make_server", lambda *args, **more: made.append(real(*args, **more)) or made[-1])
    thread = threading.Thread(target=main, args=(["serve", str(database), "--site", str(site_with(tmp_path)), "--port", "0"],), daemon=True)
    thread.start()
    while not made:
        thread.join(0.02)
    address = f"http://127.0.0.1:{made[0].server_port}/"
    try:
        assert "Demo: Prøve" in urllib.request.urlopen(address + "demo/prove/").read().decode("utf-8")
        assert urllib.request.urlopen(address + "demo/prove/tests.json").headers["Content-Type"].startswith("application/json")
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(address + "demo/")
    finally:
        made[0].shutdown()


# --- the pages ---------------------------------------------------------------------------------------------------------------
def page_demo(**change) -> dict:
    line = demo(**change)
    return {**{k: v for k, v in line.items() if k not in ("kind", "service_type")}, "service_type_id": TYPE, "service_type_label": "Prøving"}


@needs_node
def test_the_block_says_that_it_is_a_demo_and_who_built_it_before_the_link():
    node = render("demoNode", {"__args": [page_demo(), "h3"]})
    said = text(node)
    order = ["Prøv en demo: Prøvetjenesten", "Demo med oppdiktede saker. Ingen fagperson har kontrollert reglene.", "Ikke validert", "Bygd av KI (Prøvemodell 1, 22.12.2026) fra byggegrunnlaget",
             "Demoen består 10 av 10 testtilfeller, sist prøvd 24.12.2026. Første gang besto den 9 av 10 testtilfeller. KI-en meldte om 2 hull", "Noen av hullene KI-en møtte (1 av 2)Satsen manglet.",
             "Dette må en fagperson avgjøre (1)Hvem vurderer unntak?", "Åpne demoen"]
    assert [said.index(words) for words in order] == sorted(said.index(words) for words in order)
    [link] = find(node, "a")
    assert link["attrs"]["href"] == "demo/prove/"


@needs_node
def test_a_count_nobody_made_is_said_and_a_demo_without_its_marks_or_with_another_address_is_not_shown():
    assert "Hvor mange den besto første gang, er ikke talt." in text(render("demoNode", {"__args": [page_demo(first_run={"passed": None, "of": None, "gaps": None}), "h3"]}))
    for change in ({"generated_by": None}, {"review_status": "reviewed"}, {"path": "https://example.no/"}, {"path": "demo/../data/"}):
        assert render("demoNode", {"__args": [{**page_demo(), **change}, "h3"]}) is None, change


@needs_node
def test_the_page_of_build_bases_has_a_line_for_each_service_with_a_demo():
    node = render("demoLines", {"__args": [[page_demo()]]})
    assert "Tjenester med en demo (1)" in text(node) and "Demoer med oppdiktede saker." in text(node) and "Demoen består 10 av 10 testtilfeller." in text(node)
    assert [a["attrs"]["href"] for a in find(node, "a")] == ["#service-type/service_type%3Aproving", "demo/prove/"]
    assert render("demoLines", {"__args": [[]]}) is None
