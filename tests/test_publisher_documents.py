"""The stored copy of the publishers' documents: what it holds, when the one from before is kept, and how the build reads it (issue #152).

No network but a server on this machine.
"""

from __future__ import annotations

import dataclasses
import http.server
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from ogl_publish import eunames
from ogl_publish.citedin import Linker, binding_words
from ogl_publish.steps import eutexts, legalsources, rundskrivcomments

from test_citedin import CHANGES, DOCUMENTS, SECTIONS

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "netlify_build.sh"
_spec = importlib.util.spec_from_file_location("publisher_documents", ROOT / "scripts" / "publisher_documents.py")
pd = importlib.util.module_from_spec(_spec)
sys.modules["publisher_documents"] = pd  # a dataclass with postponed annotations looks its module up
_spec.loader.exec_module(pd)

LONG = "Barnehagen skal gi barna gode muligheter for utvikling, og kommunen skal vurdere hver sak for seg før den tar stilling til hva som er rett. "


# --- what the copy holds --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("citation", [
    "Det følger av barnehageloven § 30 at kommunen skal ha tilsyn.",
    "Reglene står i opplæringslova § 4-1 andre ledd bokstav a og § 12-4, og gjelder alle.",
    "Barnehageloven §§ 30, 31 og 32 til 34 gjelder.",
    "Etter §§ 31 til 33 i lov om barnehager kan kommunen gi pålegg.",
    "Det går fram av § 9-16 i forskrift om grunnskoleopplæringa og den vidaregåande opplæringa.",
    "Se forskrift til opplæringslova § 4-1 om dette.",
    "Kommunen har ansvaret etter § 14. Dette står i lova.",
    "Forvaltningsloven § 28 gjelder (jf. barnehageloven § 14 a) for vedtaket.",
    "Lov om barnehager (barnehageloven) § 16 har reglene.",
    "Barnehageloven §§ 30 første og annet ledd, 31 og 32 gjelder.",
])
def test_the_words_of_a_citation_are_tied_as_the_whole_text_is(citation: str):
    whole = LONG + citation + " " + LONG + LONG + citation + " " + LONG
    cut = pd.excerpt(whole)
    seen = []
    for text in (whole, cut):
        linker = Linker(DOCUMENTS, SECTIONS, CHANGES)
        seen.append((linker.tie([{"text": text, "heading": "H", "anchor": "h"}], "2026-10-01"), linker.not_tied))
    assert seen[0] == seen[1]
    assert seen[0][0] or seen[0][1]  # each example is a citation the reader does something with
    assert len(cut) < len(whole) / 2 and "gode muligheter" not in cut


@pytest.mark.parametrize(("sentence", "kept"), [
    ("Dette følger av helse- og omsorgstjenesteloven § 3-1.", "helse- og omsorgstjenesteloven § 3-1"),
    ("Dette følger av helse og omsorgstjenesteloven § 3-1.", "helse og omsorgstjenesteloven § 3-1"),
    ("Søkeren har rett til hjelp fra loven til alle som bor her, jf. sosialtjenesteloven § 3 første ledd.", "sosialtjenesteloven § 3 første ledd"),
    ("Hun er syk og har søkt, se § 32.", "§ 32"),
    ("Vilkårene i folketrygdloven § 10-5 (stønad til bedring av evnen) er oppfylt.", "folketrygdloven § 10-5 (…)"),
    ("Kravet i folketrygdloven § 10-5 b) er oppfylt for kvinnen.", "folketrygdloven § 10-5 b)"),
    ("Hun viser til taushetsplikten i forvaltningsloven (§ 13), som gjelder.", "forvaltningsloven (§ 13"),
    ("Dette følger av Lov om barnehager (barnehageloven) § 16 for barnet.", "Lov om barnehager (barnehageloven) § 16"),
    ("Kravene i § 19 i barnehageloven og flere av dem gjelder barnet.", "§ 19 i barnehageloven"),
    ("Det følger av § 5 i forskrift om fosterhjem at jenta skal bo hos tanten.", "§ 5 i forskrift om fosterhjem"),
    ("Etter § 5 i forskrift om rettigheter i institusjon (rettighetsforskriften) for gutten på 14.", "§ 5 i forskrift om rettigheter i institusjon (rettighetsforskriften)"),
    ("Rutinene i barnehageloven § 10 a-e er fulgt.", "barnehageloven § 10 a-e"),
    ("Kommunen avslo etter § 4 i forskriften fordi mannen ikke bodde der.", "§ 4 i forskriften"),
])
def test_a_letters_sentence_about_a_case_is_not_kept(sentence: str, kept: str):
    assert pd.excerpt(sentence) == kept


def test_a_passage_that_cites_nothing_is_not_in_the_copy_and_the_binding_sentence_is():
    record = {"id": "x", "document_url": "u", "provenance": {"retrieved_at": "2026-12-22T00:00:00Z"}, "passages": [
        {"heading": "A", "anchor": "a", "text": LONG}, {"heading": "B", "anchor": "b", "text": "Rundskrivet er ikke rettslig bindende. " + LONG},
        {"heading": "C", "anchor": "c", "text": "Les loven.", "links": [{"href": "https://lovdata.no/lov/2005-06-17-64/§30", "text": "loven"}]}]}
    kept = pd.stored_record(record)
    assert kept["binding_words"] == binding_words(record["passages"]) == "Rundskrivet er ikke rettslig bindende."
    assert kept["passages"] == [{"heading": "C", "anchor": "c", "text": "", "links": record["passages"][2]["links"]}]
    assert "muligheter" not in json.dumps(kept)
    assert pd.stored_record(record, letters=True)["binding_words"] is None   # the build publishes none from a letter


def test_a_page_that_was_not_read_is_kept_whole_and_not_counted():
    line = {"id": "bufdir:x:y", "document_url": "u", "document_title": None, "left_out": "no_answer"}
    assert pd.stored_record(line) == line and pd.counts([line]) == {"records": 0, "documents": 0, "section_signs": 0}


def test_a_connector_that_writes_two_sources_is_run_once_also_when_it_fails():
    asked, runs = pd.Asked(), []

    def refuse():
        runs.append(1)
        raise pd.Refused("403")
    for _ in range(2):
        with pytest.raises(pd.Refused):
            asked.once("bufdir", refuse)
    assert runs == [1]


# --- when the copy from before is kept --------------------------------------------------------------------------------

def records(count: int, documents: int | None = None) -> list[dict]:
    return [{"id": f"r{n}", "document_url": f"https://www.udir.no/d{n % (documents or count)}/", "document_title": "T", "provenance": {"retrieved_at": "2026-12-22T01:00:00Z"},
             "passages": [{"heading": "H", "anchor": None, "text": "Se barnehageloven § 30."}]} for n in range(count)]


def source(name: str, rows: list[dict] | Exception, ok: bool = True, day: str = "2026-12-27"):
    def read(out: Path, cache: Path, asked) -> dict:
        if isinstance(rows, Exception):
            raise rows
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        return {"ok": ok, "failures": [] if ok else ["a_check"], "retrieved_at": day + "T01:00:00Z", "connector": "udir", "connector_version": "1", "attribution": "Kilde: U"}
    return pd.Source(name, "https://www.udir.no", read)


def run(tmp: Path, before: bytes | None, *sources, accept: str = ""):
    copy, not_read = pd.fetch(before, tmp, "2026-12-27", sources=sources, asked=object(), accept=accept)
    return copy, not_read, (pd.unpack(copy)[0]["sources"] if copy else {})


@pytest.fixture()
def before(tmp_path: Path) -> bytes:
    return run(tmp_path / "before", None, source("udir_guidance", records(230, 30), day="2026-12-20"), source("nav_statements", records(233), day="2026-12-20"))[0]


@pytest.mark.parametrize(("rows", "ok", "why"), [
    (pd.Refused("https://www.udir.no/x answered 403"), True, "403"),
    (records(230, 30), False, "a_check"),
    (records(170, 30), True, "170 records, 230 before"),
    (records(230, 20), True, "20 documents, 30 before"),
    ([dict(r, passages=[]) for r in records(230, 30)], True, "0 section signs, 230 before"),
    (AttributeError("a page of a new form"), True, "AttributeError"),
])
def test_a_refusal_a_failed_check_or_a_short_list_keeps_the_copy_from_before(tmp_path, before, rows, ok, why):
    copy, not_read, now = run(tmp_path / "now", before, source("udir_guidance", rows, ok), source("nav_statements", records(233)))
    assert why in not_read["udir_guidance"] and list(not_read) == ["udir_guidance"]
    assert (now["udir_guidance"]["fetched_on"], now["udir_guidance"]["counts"]["records"]) == ("2026-12-20", 230)
    assert now["nav_statements"]["fetched_on"] == "2026-12-27"  # the other source is read anew all the same
    assert pd.unpack(copy)[1]["udir_guidance.jsonl"] == pd.unpack(before)[1]["udir_guidance.jsonl"]


def test_a_list_a_little_shorter_is_taken_and_a_person_can_let_a_short_one_through(tmp_path, before):
    assert run(tmp_path / "a", before, source("udir_guidance", records(200, 28)))[1] == {}
    short = source("udir_guidance", records(170, 20))
    assert "udir_guidance" in run(tmp_path / "b", before, short)[1]
    assert run(tmp_path / "c", before, short, accept="nav_statements")[1]
    assert run(tmp_path / "d", before, short, accept="udir_guidance")[2]["udir_guidance"]["counts"]["records"] == 170


def test_a_list_the_build_would_stop_at_is_never_kept_not_even_the_first_time(tmp_path):
    copy, not_read, _ = run(tmp_path, None, source("udir_guidance", records(rundskrivcomments.UDIR.fewest_pages - 1)), accept="udir_guidance")
    assert copy is None and "the build needs at least 150" in not_read["udir_guidance"]


def test_every_source_is_an_input_of_the_build():
    assert {s.input for s in pd.SOURCES} == {p.input for p in rundskrivcomments.DOCUMENTS} | set(legalsources.INPUTS) | set(eutexts.INPUTS)
    assert {s.input for s in pd.SOURCES} <= set(pd.FEWEST)   # the ministries' circulars travel with the code and are read by no program


def test_a_source_kept_whole_is_given_what_was_read_before_and_stands_as_the_connector_wrote_it(tmp_path):
    seen = []

    def read(out, cache, asked, before):
        seen.append(before)
        rows = [{"id": str(n), "page_url": f"https://x/{n}", "document_url": f"https://x/{n}", "summary": ["Domstolens egne ord."], "passages": [], "published": "2026-01-01", "provenance": {"retrieved_at": "2026-12-22T00:00:00Z"}}
                for n in range(120)]
        out.mkdir(parents=True, exist_ok=True)
        (out / "court_decisions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        return {"ok": True, "failures": [], "retrieved_at": "2026-12-22T00:00:00Z", "connector": "domstol", "connector_version": "0", "attribution": "Kilde: Høyesterett, domstol.no."}

    whole = pd.Source("court_decisions", "https://www.domstol.no", read, whole=True)
    first = run(tmp_path / "a", None, whole)[0]
    run(tmp_path / "b", first, whole)
    assert seen[0] == [] and len(seen[1]) == 120 and seen[1][0]["summary"] == ["Domstolens egne ord."]


def test_a_damaged_copy_from_before_stops_the_run_and_does_not_count_as_none(tmp_path, before):
    with pytest.raises(pd.NotWhole):
        run(tmp_path / "now", before[: len(before) // 2], source("udir_guidance", records(230, 30)))


# --- only what changed is asked for (issue #432) ----------------------------------------------------------------------------

def delta_source(rows: list[dict], unchanged: tuple[str, ...] = (), day: str = "2026-12-27", told: list | None = None):
    """A connector that can be told what is known. ``unchanged`` are the pages it gives back as it was told them."""
    plain = source("udir_guidance", rows, day=day)

    def read(out: Path, cache: Path, asked, known) -> dict:
        if told is not None:
            told.append(known)
        manifest = plain.read(out, cache, asked)
        kept = [known[r["page_url"]]["record"] if r["page_url"] in unchanged else r for r in rows]
        (out / "udir_guidance.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kept), "utf-8")
        return {**manifest, "pages_unchanged": list(unchanged), "page_facts": {r["page_url"]: {"listed_change": "T1", "listed_under": "u", "chapters": []} for r in rows}}
    return pd.Source("udir_guidance", "https://www.udir.no", read, delta=("udir.guidance",))


def pages(day: str, text: str = "Kommunen må se barnehageloven § 30 først.") -> list[dict]:
    return [dict(r, page_url=f"https://www.udir.no/p{n}/", provenance={"retrieved_at": day + "T01:00:00Z"}, passages=[{"heading": "H", "anchor": None, "text": text}])
            for n, r in enumerate(records(230, 30))]


def test_the_connector_is_told_what_is_known_and_an_unchanged_page_keeps_its_record_and_its_day(tmp_path):
    told: list = []
    first = pd.fetch(None, tmp_path / "1", "2026-12-20", (delta_source(pages("2026-12-20"), day="2026-12-20", told=told),), object())[0]
    now = pages("2026-12-27")
    now[1]["passages"][0]["text"] = "Se barnehageloven § 31."
    unchanged = tuple(r["page_url"] for r in now[2:])
    second = pd.fetch(first, tmp_path / "2", "2026-12-27", (delta_source(now, unchanged, told=told),), object())[0]
    assert told[0] == {} and len(told[1]) == 230 and told[1]["https://www.udir.no/p5/"]["listed_change"] == "T1"
    (index, files), old = pd.unpack(second), pd.unpack(first)[1]["udir_guidance.jsonl"].splitlines()
    entry, lines = index["sources"]["udir_guidance"], files["udir_guidance.jsonl"].splitlines()
    assert lines[2:] == old[2:] and "§ 31" in lines[1].decode("utf-8")
    day = {n: (entry["pages"][f"https://www.udir.no/p{n}/"]["fetched_on"], entry["pages"][f"https://www.udir.no/p{n}/"]["changed_on"]) for n in range(3)}
    assert day == {0: ("2026-12-27", "2026-12-20"), 1: ("2026-12-27", "2026-12-27"), 2: ("2026-12-20", "2026-12-20")}
    assert entry["pages_not_asked_for"] == 228 and entry["full_read_on"] == "2026-12-20" and entry["fetched_on"] == "2026-12-27"
    assert "228 pages had not changed" in pd.report(index, "2026-12-27")[0]


@pytest.mark.parametrize("today, rules, known", [("2027-01-10", None, 230), ("2027-01-17", None, 0), ("2026-12-27", "a line of the reader changed", 0)])
def test_every_page_is_read_every_fourth_week_and_when_the_reader_has_changed(tmp_path, monkeypatch, today, rules, known):
    told: list = []
    first = pd.fetch(None, tmp_path / "1", "2026-12-20", (delta_source(pages("2026-12-20"), day="2026-12-20"),), object())[0]
    if rules:
        monkeypatch.setattr(pd, "rules_sha256", lambda modules: rules)
    copy = pd.fetch(first, tmp_path / "2", today, (delta_source(pages(today), day=today, told=told),), object())[0]
    assert len(told[0]) == known and pd.unpack(copy)[0]["sources"]["udir_guidance"]["full_read_on"] == today


def test_a_copy_from_before_this_was_kept_page_by_page_is_read_and_every_page_is_asked_for(tmp_path, before):
    told: list = []
    copy, not_read = pd.fetch(before, tmp_path / "now", "2026-12-27", (delta_source(pages("2026-12-27"), told=told),), object())
    assert told == [{}] and not_read == {} and copy is not None


def test_a_page_that_was_listed_and_not_read_has_no_day_and_does_not_stop_the_run(tmp_path):
    """Bufdir's connector writes such a record, with ``left_out`` and no word on when it was fetched: it was not."""
    not_read = {"id": "bufdir:x", "list": "veileder", "document_url": "https://www.bufdir.no/x/", "document_title": None, "left_out": "no_answer"}
    copy, why, now = run(tmp_path, None, source("bufdir_documents", [*records(230), not_read]), source("nav_statements", records(233)))
    assert why == {} and set(now) == {"bufdir_documents", "nav_statements"}
    assert len(now["bufdir_documents"]["pages"]) == 230 and not_read["document_url"] not in now["bufdir_documents"]["pages"]
    assert json.loads(pd.unpack(copy)[1]["bufdir_documents.jsonl"].splitlines()[-1]) == not_read


def test_a_source_whose_pages_cannot_be_dated_is_kept_from_before_and_the_others_are_read(tmp_path, before):
    undated = [{k: v for k, v in r.items() if k != "provenance"} for r in records(230, 30)]
    _, why, now = run(tmp_path / "now", before, source("udir_guidance", undated), source("nav_statements", records(233)))
    assert "KeyError" in why["udir_guidance"] and now["udir_guidance"]["fetched_on"] == "2026-12-20" and now["nav_statements"]["fetched_on"] == "2026-12-27"


def test_the_rules_are_the_connectors_and_the_cut_that_follows_it(tmp_path, monkeypatch):
    now = pd.rules_sha256(("udir.guidance",))
    assert now != pd.rules_sha256(("udir.guidance", "udir.__main__"))
    other = tmp_path / "citedin.py"
    other.write_text("another reader", "utf-8")
    monkeypatch.setattr(pd.citedin, "__file__", str(other))
    assert pd.rules_sha256(("udir.guidance",)) != now


def test_the_rules_are_also_what_may_be_quoted_so_that_a_change_there_reads_every_page_anew(tmp_path, monkeypatch):
    """A page kept from before has the quotes of the day it was read; without this a changed rule would not reach it for weeks (issue #456)."""
    now = pd.rules_sha256(("udir.guidance",))
    with monkeypatch.context() as patch:
        other = tmp_path / "quoting.py"
        other.write_text("other rules", "utf-8")
        patch.setattr(pd.quoting, "__file__", str(other))
        assert pd.rules_sha256(("udir.guidance",)) != now
    assert pd.rules_sha256(("udir.guidance",)) == now
    for flag in ("letters", "from_pdf", "paragraphs"):
        with monkeypatch.context() as patch:
            udir = pd.PUBLISHERS["udir_guidance"]
            patch.setitem(pd.PUBLISHERS, "udir_guidance", dataclasses.replace(udir, **{flag: not getattr(udir, flag)}))
            assert pd.rules_sha256(("udir.guidance",)) != now, flag


class _Connector:
    PAUSE_SECONDS = 3.0

    class Fetcher:
        def __init__(self, cache, pause, http):
            self.pause, self.http = pause, http


def test_robots_txt_is_asked_once_and_held_to(tmp_path):
    asked_for = []

    def get(address, agent):
        asked_for.append(address)
        return 200, "User-agent: *\nCrawl-delay: 10\nDisallow: /api/\n"
    waits = []
    asked = pd.Asked(get, sleep=waits.append)
    for _ in range(2):
        fetcher = asked.fetcher(_Connector, "opengovernancelab-x", "https://www.udir.no", tmp_path, lambda address: "page")
    assert asked_for == ["https://www.udir.no/robots.txt"] and fetcher.pause == 10
    assert waits == [10, 10]  # after robots.txt, and between two runs of connectors on one site
    assert fetcher.http("https://www.udir.no/regelverk/") == "page"
    with pytest.raises(pd.Refused, match="disallows"):
        fetcher.http("https://www.udir.no/api/x")


def test_a_site_without_robots_txt_has_no_rule_and_one_that_refuses_it_is_not_read(tmp_path):
    fetcher = pd.Asked(lambda address, agent: (404, ""), sleep=lambda seconds: None).fetcher(_Connector, "a", "https://www.nav.no", tmp_path, lambda address: "page")
    assert (fetcher.http("https://www.nav.no/x"), fetcher.pause) == ("page", 3.0)
    with pytest.raises(pd.Refused, match="403"):
        pd.Asked(lambda address, agent: (403, "")).fetcher(_Connector, "a", "https://www.nav.no", tmp_path, lambda address: "page")


def test_robots_txt_is_not_followed_to_another_address(server, no_wait):
    folder, address = server
    (folder / "elsewhere").mkdir()   # the server answers 301 to the same address with a slash
    assert pd._robots_txt(address.replace(pd.COPY, "elsewhere"), "a") == (301, "")
    with pytest.raises(pd.Refused, match="301"):
        pd.Asked(lambda address, agent: (301, "")).rules_of("https://www.nav.no", "a")


# --- how the build reads it -------------------------------------------------------------------------------------------

@pytest.fixture()
def server(tmp_path: Path):
    folder = tmp_path / "release"
    folder.mkdir()

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args):
            super().__init__(*args, directory=str(folder))

        def log_message(self, *args):
            pass

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet) as running:
        threading.Thread(target=running.serve_forever, daemon=True).start()
        yield folder, f"http://127.0.0.1:{running.server_address[1]}/{pd.COPY}"
        running.shutdown()


@pytest.fixture()
def no_wait(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(pd.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(pd.download, "__defaults__", (3, 0.0, lambda seconds: None))


def test_a_whole_copy_is_unpacked_and_the_log_says_how_old_it_is(server, before, tmp_path, capsys, no_wait):
    folder, address = server
    (folder / pd.COPY).write_bytes(before)
    assert pd.main(["read", "--out", str(tmp_path / "out"), "--address", address]) == 0
    said = capsys.readouterr().out
    assert "udir_guidance: 230 records, fetched 2026-12-20" in said and "nav_guides: NOT IN THE COPY; the build is made without it" in said
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["nav_statements.jsonl", "udir_guidance.jsonl"]


@pytest.mark.parametrize("optional", [None, "0", "1"])
def test_a_copy_that_is_not_there_stops_the_build_unless_it_is_told_to_go_on(server, tmp_path, capsys, no_wait, monkeypatch, optional):
    monkeypatch.delenv("OGL_PUBLISHERS_OPTIONAL", raising=False)
    if optional:
        monkeypatch.setenv("OGL_PUBLISHERS_OPTIONAL", optional)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "udir_guidance.jsonl").write_text("{}\n", "utf-8")
    goes_on = optional == "1"
    assert pd.main(["read", "--out", str(tmp_path / "out"), "--address", server[1]]) == (0 if goes_on else 1)
    said = capsys.readouterr()
    assert "NO STORED COPY" in (said.out if goes_on else said.err)
    assert not list((tmp_path / "out").iterdir())   # nothing from an earlier build is used


@pytest.mark.parametrize("damage", ["cut short", "another file", "a changed line"])
def test_a_copy_that_is_not_whole_stops_the_build(server, before, tmp_path, capsys, no_wait, damage):
    folder, address = server
    index, files = pd.unpack(before)
    changed = {**files, "udir_guidance.jsonl": files["udir_guidance.jsonl"].replace(b"\xc2\xa7 30", b"\xc2\xa7 31", 1)}
    (folder / pd.COPY).write_bytes({"cut short": before[:-200], "another file": b"<html>not found</html>", "a changed line": pd.pack(index, changed)}[damage])
    assert pd.main(["read", "--out", str(tmp_path / "out"), "--address", address]) == 1
    assert "could not be read" in capsys.readouterr().err and not list((tmp_path / "out").iterdir())


def test_an_old_source_is_called_old_and_a_kept_one_says_why(tmp_path, before):
    index = pd.unpack(run(tmp_path / "now", before, source("udir_guidance", pd.Refused("answered 403")))[0])[0]
    line = next(x for x in pd.report(index, "2027-01-11") if x.startswith("udir_guidance"))
    assert "22 days ago; OLD: more than 21 days; the last run kept it from before (Refused: answered 403)" in line
    assert "OLD" not in next(x for x in pd.report(index, "2027-01-10") if x.startswith("udir_guidance"))


def test_the_same_content_gives_the_same_file(before):
    assert pd.pack(*pd.unpack(before)) == before


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize(("stored", "optional"), [(True, ""), (False, ""), (False, "1")])
def test_the_step_of_the_build_script_passes_on_what_is_in_the_copy_and_nothing_else(server, before, tmp_path, stored, optional):
    """The step itself, cut out of the script and run with a real Python against a server on this machine."""
    folder, address = server
    if stored:
        (folder / pd.COPY).write_bytes(before)
    script = SCRIPT.read_text("utf-8")
    step = script[script.index('step "the documents of Udir, Nav and Bufdir (the stored copy)"'):script.index("# What the outside links answered")]
    # A 404 is asked again after a wait; the test does not wait.
    step = step.replace("scripts/publisher_documents.py read", "-c 'import sys, time; time.sleep = lambda s: None; sys.path.insert(0, \"scripts\"); import publisher_documents as p; "
                        "p.download.__defaults__ = (2, 0.0, lambda s: None); raise SystemExit(p.main(sys.argv[1:]))' read")
    env = {**os.environ, "PYTHON": sys.executable, "WORK": str(tmp_path / "work"), "OGL_PUBLISHERS_ADDRESS": address, "no_proxy": "127.0.0.1",
           "OGL_PUBLISHERS_OPTIONAL": optional, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    env.pop("OGL_PUBLISHERS_DIR", None)
    done = subprocess.run(["bash", "-c", 'set -euo pipefail\nstep() { echo "== $1"; }\n' + step + '\nprintf "ARG %s\\n" ${publishers[@]+"${publishers[@]}"}'],
                          cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    if not stored and not optional:
        assert done.returncode == 1 and "NO STORED COPY" in done.stderr and "sources go into the build" not in done.stdout
        return
    assert done.returncode == 0, done.stderr
    given = re.findall(r"^ARG (--\S+)", done.stdout, re.MULTILINE)
    assert given == (["--udir-guidance", "--nav-statements"] if stored else [])
    assert (f"{2 if stored else 0} of {len(pd.SOURCES)} sources go into the build") in done.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("there", [(), ("eu_acts",), ("eu_acts", "eea_decisions")])
def test_the_eu_texts_are_passed_on_when_they_are_in_the_copy_and_the_build_is_as_today_when_not(tmp_path, there):
    """Issue #577: each flag follows its own file, and a flag the script passes is one the build knows."""
    for name in ("court_decisions", *there):
        (tmp_path / f"{name}.jsonl").write_text("{}\n", "utf-8")
    script = SCRIPT.read_text("utf-8")
    step = script[script.index('step "the documents of Udir, Nav and Bufdir (the stored copy)"'):script.index("# What the outside links answered")]
    done = subprocess.run(["bash", "-c", 'set -euo pipefail\nstep() { echo "== $1"; }\n' + step + '\nprintf "ARG %s\\n" ${publishers[@]+"${publishers[@]}"}'], cwd=ROOT,
                          env={**os.environ, "PYTHON": "false", "WORK": str(tmp_path), "OGL_PUBLISHERS_DIR": str(tmp_path)}, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    flags = {"eu_acts": "--eu-act-texts", "eea_decisions": "--eea-decisions"}
    wanted = [("--court-decisions", "court_decisions"), *((flags[name], name) for name in there)]
    assert re.findall(r"^ARG (.*)$", done.stdout, re.MULTILINE) == [part for flag, name in wanted for part in (flag, str(tmp_path / f"{name}.jsonl"))]
    assert f"{len(wanted)} of {len(pd.SOURCES)} sources go into the build" in done.stdout
    known = subprocess.run([sys.executable, "-m", "ogl_publish", "build", "--help"], capture_output=True, text=True, cwd=ROOT,
                           env={**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}).stdout
    assert all(flag in known for flag, _ in wanted)


def test_the_acts_asked_for_are_those_in_the_packs_and_the_publications_office_is_asked_as_robots_txt_allows(tmp_path, monkeypatch):
    """Every act linked is asked for; the text of those a law links or a document says it carries out. The office's robots.txt stands at op.europa.eu."""
    from eurlex import __main__ as connector
    from test_publish import make_build

    build, told = make_build(tmp_path / "build"), {}
    packs = {"gjeldende-lover": "laws_pack", "gjeldende-sentrale-forskrifter": "regulations_pack"}
    monkeypatch.setattr(pd, "_pack", lambda name, folder: Path(build.input(packs[name]).path))

    def run_acts(out, cache, wanted, fetcher, before, most):
        told.update(wanted=dict(wanted), before=before, most=most, http=fetcher.http)
        return {}

    monkeypatch.setattr(connector, "run_acts", run_acts)
    monkeypatch.setattr(connector, "http_send", lambda *a: (200, b"asked"))
    asked = []
    pd._eu_acts(tmp_path / "out", tmp_path / "cache" / "publications.europa.eu", pd.Asked(
        lambda address, agent: asked.append((address, agent)) or (200, "User-agent: *\nDisallow: /closed/")), [{"celex": "x"}])
    assert asked == [("https://op.europa.eu/robots.txt", "opengovernancelab-eurlex")]
    assert set(told["wanted"]) == {eunames.base(r["act"]).upper() for r in build.rows("eu_act_mention")}
    assert told["wanted"]["32009L0103"] and told["wanted"]["32011L0083"] and told["wanted"]["32020R0691"] and not told["wanted"]["32002R0178"]
    assert told["before"] == [{"celex": "x"}] and told["most"] == pd.MOST_ACTS
    assert told["http"]("https://publications.europa.eu/resource/celex/32016R0679", None, {}) == (200, b"asked")
    with pytest.raises(pd.Refused):
        told["http"]("https://publications.europa.eu/closed/1", None, {})


def test_the_build_script_never_asks_a_publisher():
    script = SCRIPT.read_text("utf-8")
    assert not re.search(r"-m\s+(?:udir|nav_no|bufdir|eurlex)\b|(?:udir|nav|bufdir)\.no\b", script)
    assert script.index("publisher_documents.py read") < script.index("-m ogl_publish build")
    assert "publisher_documents.py fetch" not in script
