"""The combined graph of both packs: what is left out is listed, and no document is a mix of two files."""

from __future__ import annotations

import importlib.util
import io
import os
import tarfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "benchmarks" / "build_corpus_graph.py"
spec = importlib.util.spec_from_file_location("build_corpus_graph", SCRIPT)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def _document(dokid: str, legacy: str, title: str, short: str, language: str = "nb", sections: tuple[str, ...] = ("1",)) -> str:
    articles = "".join(
        f'<article class="legalArticle" id="paragraf-{n}"><h2 class="legalArticleHeader">'
        f'<span class="legalArticleValue">§ {n}</span></h2>'
        f'<article class="legalP" id="paragraf-{n}-ledd-1">Tekst i {short} § {n}.</article></article>' for n in sections)
    return (f'<html lang="{language}"><head><title>{title}</title></head><body><header class="documentHeader">'
            f'<dl class="data-document-key-info"><dd class="dokid">{dokid}</dd><dd class="legacyID">{legacy}</dd>'
            f'<dd class="title">{title}</dd><dd class="titleShort">{short}</dd></dl></header>'
            f'<main class="documentBody" id="dokument">{articles or "<p>Ingen paragrafer.</p>"}</main></body></html>')


def _pack(path: Path, files: dict[str, str]) -> Path:
    with tarfile.open(path, "w:bz2") as archive:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


@pytest.fixture
def graph(tmp_path):
    laws = _pack(tmp_path / "laws.tar.bz2", {
        "nl/nl-18140517-000-nn.xml": _document("NL/lov/1814-05-17", "LOV-1814-05-17", "Kongeriket Noregs grunnlov",
                                               "Grunnlova (nynorsk) – Grl.", "nn", ("1", "2", "3")),
        "nl/nl-18140517-000.xml": _document("NL/lov/1814-05-17", "LOV-1814-05-17", "Kongeriket Norges Grunnlov",
                                            "Grunnloven (bokmål) – Grl.", "nb", ("1", "2")),
        "nl/nl-17410217-000.xml": _document("NL/lov/1741-02-17", "LOV-1741-02-17", "Forbud paa Vimpel-Føring",
                                            "Forbud paa Vimpel-føring", sections=()),
        "nl/nl-20010101-001.xml": _document("NL/lov/2001-01-01-1", "LOV-2001-01-01-1", "Lov om prøving", "Prøveloven"),
    })
    regulations = _pack(tmp_path / "regulations.tar.bz2", {
        "sf/sf-20020202-0002.xml": _document("SF/forskrift/2002-02-02-2", "FOR-2002-02-02-2", "Forskrift om prøving",
                                             "Prøveforskriften"),
        "sf/sf-20030303-0003.xml": _document("SF/forskrift/2003-03-03-3", "FOR-2003-03-03-3", "Tom forskrift",
                                             "Tom forskrift", sections=()),
    })
    return build.build_corpus_graph(laws, regulations)


def test_a_law_without_sections_is_listed_as_left_out_and_a_regulation_without_sections_is_a_bare_document(graph):
    meta = graph["meta"]
    assert meta["files"] == {"laws": 4, "regulations": 2}
    assert [(f["file"], f["pack"]) for f in meta["files_left_out"]] == [("nl/nl-17410217-000.xml", "laws")]
    assert "no sections extracted" in meta["files_left_out"][0]["reason"] and meta["files_left_out_count"] == 1
    documents = sorted(n["id"] for n in graph["nodes"] if n["type"] in {"law", "forskrift"})
    assert documents == ["forskrift:2002-02-02-2", "forskrift:2003-03-03-3", "law:1814-05-17-0", "law:2001-01-01-1"]
    assert meta["documents_without_sections"] == 1  # the regulation with a heading only
    assert sum(meta["files"].values()) == meta["documents"] + meta["files_left_out_count"] + meta["files_left_out_for_same_document_id"]


def test_two_files_with_one_document_id_give_one_document_from_one_file(graph):
    assert graph["meta"]["same_document_id"] == [{
        "id": "law:1814-05-17-0", "kept": {"file": "nl/nl-18140517-000.xml", "language": "nb"},
        "left_out": [{"file": "nl/nl-18140517-000-nn.xml", "language": "nn"}]}]
    law = next(n for n in graph["nodes"] if n["id"] == "law:1814-05-17-0")
    assert law["title"] == "Kongeriket Norges Grunnlov" and law["short_title"] == "Grunnloven (bokmål) – Grl."
    sections = sorted(n["id"] for n in graph["nodes"] if n["type"] == "section" and n["law_id"] == "law:1814-05-17-0")
    assert sections == ["section:1814-05-17-0:paragraf-1", "section:1814-05-17-0:paragraf-2"]  # § 3 is in the other file only
    assert not any("paragraf-3" in str(e["from"]) + str(e["to"]) for e in graph["edges"])


def test_a_regulation_the_parser_refuses_is_listed_too(tmp_path, monkeypatch):
    from law_graph_agent.errors import InputError

    laws = _pack(tmp_path / "laws.tar.bz2", {})
    regulations = _pack(tmp_path / "regulations.tar.bz2", {"sf/sf-20020202-0002.xml": "not a document"})
    real = build.parse_law_html

    def refuse(html, **kwargs):
        if html == "not a document":
            raise InputError("empty document")
        return real(html, **kwargs)

    monkeypatch.setattr(build, "parse_law_html", refuse)
    meta = build.build_corpus_graph(laws, regulations)["meta"]
    assert meta["files_left_out"] == [{"file": "sf/sf-20020202-0002.xml", "pack": "regulations", "reason": "empty document"}]


def test_an_error_other_than_an_unreadable_document_stops_the_build(tmp_path, monkeypatch):
    laws = _pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": _document("NL/lov/2001-01-01-1", "LOV-2001-01-01-1",
                                                                                "Lov om prøving", "Prøveloven")})
    empty = _pack(tmp_path / "regulations.tar.bz2", {})

    def broken(*args, **kwargs):
        raise RuntimeError("a fault in the parser")

    monkeypatch.setattr(build, "parse_law_html", broken)
    with pytest.raises(RuntimeError):
        build.build_corpus_graph(laws, empty)


def test_every_file_in_the_pinned_packs_is_a_document_or_is_listed():
    laws = Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")
    regulations = Path(os.environ.get("NLOD_FORSKRIFT_PACK") or "/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")
    if not laws.is_file() or not regulations.is_file():
        pytest.skip("NLOD packs not available")
    graph = build.build_corpus_graph(laws, regulations)
    meta = graph["meta"]
    documents = [n for n in graph["nodes"] if n["type"] in {"law", "forskrift"}]
    assert meta["documents"] == len(documents) == len({n["id"] for n in documents})
    assert sum(meta["files"].values()) == len(documents) + meta["files_left_out_count"] + meta["files_left_out_for_same_document_id"]
    assert {f["pack"] for f in meta["files_left_out"]} <= {"laws", "regulations"}
    assert [s["id"] for s in meta["same_document_id"]] == ["law:1814-05-17-0"]
    constitution = next(n for n in documents if n["id"] == "law:1814-05-17-0")
    assert constitution["title"] == "Kongeriket Norges Grunnlov"


def test_the_pack_date_is_the_time_of_the_newest_file_in_the_pack(tmp_path):
    from law_graph_agent.packs import pack_date

    path = tmp_path / "pack.tar.bz2"
    with tarfile.open(path, "w:bz2") as archive:
        for name, when in (("nl/a.xml", 1792463491), ("nl/b.xml", 1787535081), ("nl", 1799999999)):
            info = tarfile.TarInfo(name=name)
            info.mtime = when
            if name == "nl":
                info.type = tarfile.DIRTYPE  # a folder's time is not a document's
            archive.addfile(info, io.BytesIO(b"") if name != "nl" else None)
    assert pack_date(path) == datetime.fromtimestamp(1792463491, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert pack_date(path).endswith("Z") and len(pack_date(path)) == 20
    empty = tmp_path / "empty.tar.bz2"
    tarfile.open(empty, "w:bz2").close()
    assert pack_date(empty) is None


def test_the_combined_graph_records_the_date_of_each_pack(graph):
    dates = graph["meta"]["pack_dates"]
    assert set(dates) == {"laws", "regulations"} and all(d.endswith("Z") and len(d) == 20 for d in dates.values())
