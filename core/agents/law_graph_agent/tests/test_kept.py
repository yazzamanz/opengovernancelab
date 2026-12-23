"""What a reader found in each file, kept for the next build (issue #432): the same answers with a store as without."""

from __future__ import annotations

import io
import json
import sqlite3
import sys
import tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from law_graph_agent import kept
from law_graph_agent.kept import Kept

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import build_corpus_graph as corpus  # noqa: E402

FILES = [("a.xml", "en"), ("b.xml", "to"), ("c.xml", "tre æøå")]


def shout(item):
    return {"file": item[0], "words": item[1].upper()}


def answers(folder, files=FILES, reader=shout, rules=(), pool=None, forget=True):
    store = Kept(folder, "a-reader", rules)
    return list(store.each(files, reader, pool, forget)), store.found, store.read


def test_an_unchanged_file_is_taken_from_the_store_and_a_changed_one_is_read(tmp_path):
    first = answers(tmp_path)
    assert first == ([shout(f) for f in FILES], 0, 3) == (answers(None)[0], 0, 3)
    assert answers(tmp_path) == (first[0], 3, 0)
    changed = [FILES[0], ("b.xml", "endret"), FILES[2]]
    assert answers(tmp_path, changed) == ([shout(f) for f in changed], 2, 1)


def test_the_log_says_how_many_files_were_taken_from_the_store(tmp_path, capsys):
    answers(None)
    assert capsys.readouterr().err == ""
    answers(tmp_path)
    answers(tmp_path, [FILES[0], ("b.xml", "endret"), FILES[2]])
    assert capsys.readouterr().err.splitlines() == ["[store] a-reader: 0 of 3 files taken from the store", "[store] a-reader: 2 of 3 files taken from the store"]


def test_the_same_text_under_another_name_is_another_file(tmp_path):
    answers(tmp_path)
    assert answers(tmp_path, [("z.xml", "en")])[1:] == (0, 1)


def test_a_change_in_the_rules_reads_every_file_again(tmp_path):
    rules = tmp_path / "reader.py"
    rules.write_text("one", "utf-8")
    answers(tmp_path / "store", rules=[rules])
    assert answers(tmp_path / "store", rules=[rules])[1:] == (3, 0)
    rules.write_text("another", "utf-8")
    assert answers(tmp_path / "store", rules=[rules])[1:] == (0, 3)
    with sqlite3.connect(tmp_path / "store" / "a-reader.sqlite") as db:
        assert db.execute("SELECT COUNT(*) FROM kept").fetchone() == (3,)  # those by the old rules are gone


def test_the_rules_are_this_package_and_the_versions_of_what_it_reads_with(monkeypatch):
    now = kept.rules_sha256()
    assert now == kept.rules_sha256()
    monkeypatch.setattr(kept.importlib.metadata, "distributions", lambda: [])  # another set of packages
    assert kept.rules_sha256() != now


@pytest.mark.parametrize("damage", [
    lambda path: path.write_bytes(b"this is no database" * 100),
    lambda path: path.write_bytes(path.read_bytes()[:5000]),
    lambda path: path.unlink(),
])
def test_a_damaged_store_gives_the_same_answers_and_is_made_again(tmp_path, damage):
    before = answers(tmp_path)[0]
    damage(tmp_path / "a-reader.sqlite")
    assert answers(tmp_path)[0] == before
    assert answers(tmp_path) == (before, 3, 0)


def test_an_answer_that_was_changed_in_the_store_is_not_believed(tmp_path):
    before = answers(tmp_path)[0]
    with sqlite3.connect(tmp_path / "a-reader.sqlite") as db:
        db.execute("UPDATE kept SET answer = (SELECT answer FROM kept ORDER BY key LIMIT 1)")
    again, found, read = answers(tmp_path)
    assert again == before and (found, read) == (1, 2)


def test_a_store_that_cannot_be_made_is_no_store(tmp_path):
    (tmp_path / "taken").write_text("", "utf-8")
    assert answers(tmp_path / "taken" / "under")[0] == [shout(f) for f in FILES]


def test_answers_no_file_asked_for_are_dropped_unless_told_to_keep_them(tmp_path):
    answers(tmp_path)
    answers(tmp_path, FILES[:1], forget=False)
    assert answers(tmp_path)[1:] == (3, 0)
    answers(tmp_path, FILES[:1])
    assert answers(tmp_path)[1:] == (1, 2)


def test_in_several_processes_the_answers_come_in_the_order_of_the_files(tmp_path):
    files = [(f"{n}.xml", str(n)) for n in range(40)]
    answers(tmp_path, files[::3])
    with ProcessPoolExecutor(2) as pool:
        assert answers(tmp_path, files, pool=pool) == ([shout(f) for f in files], 14, 26)


# --- the law graph ----------------------------------------------------------------------------------------------------------

LAW = """<html lang="nb"><body><header class="documentHeader"><dl><dd class="dokid">NL/lov/2001-01-01-{n}</dd><dd class="legacyID">LOV-2001-01-01-{n}</dd><dd class="title">Lov om prøve {n}</dd></dl></header>
<main class="documentBody"><h1>Lov om prøve {n}</h1><article class="legalArticle" id="paragraf-1" data-name="§1">
<h2 class="legalArticleHeader"><span class="legalArticleValue">§ 1</span></h2><article class="legalP">{text} <a href="lov/2001-01-01-1/§1">lov 1 § 1</a></article></article></main></body></html>"""


def pack(path: Path, laws: dict[int, str]) -> Path:
    with tarfile.open(path, "w:bz2") as archive:
        for n, text in laws.items():
            data = LAW.format(n=n, text=text).encode("utf-8")
            entry = tarfile.TarInfo(f"nl/nl-20010101-{n:03d}.xml")
            entry.size, entry.mtime = len(data), 1_797_000_000
            archive.addfile(entry, io.BytesIO(data))
    return path


@pytest.mark.parametrize("workers", [1, 2])
def test_the_graph_is_the_same_byte_for_byte_with_a_store_and_without(tmp_path, monkeypatch, workers):
    monkeypatch.delenv(kept.ENVIRONMENT, raising=False)
    old = pack(tmp_path / "old.tar.bz2", {1: "Kommunen skal.", 2: "Staten skal.", 3: "Alle kan."})
    new = pack(tmp_path / "new.tar.bz2", {1: "Kommunen skal.", 2: "Staten kan.", 4: "Ny lov."})
    none = pack(tmp_path / "none.tar.bz2", {})

    def graph(laws):
        return json.dumps(corpus.build_corpus_graph(laws, none, workers=workers), ensure_ascii=False)

    wanted = graph(new)
    monkeypatch.setenv(kept.ENVIRONMENT, str(tmp_path / "store"))
    graph(old)
    assert graph(new) == wanted   # from the store of the pack before
    assert graph(new) == wanted   # and from its own
    assert "Staten kan" in wanted and "Ny lov" in wanted and "Alle kan" not in wanted and (tmp_path / "store" / "graph-laws.sqlite").exists()
