"""Smoke tests for the deterministic regulations export (issue #23)."""

from __future__ import annotations

import json
import os
import tarfile
from pathlib import Path

import pytest

from law_graph_agent.export_regulations import (
    LICENSE,
    classify_based_on,
    export_regulations,
)


def _pack_or_skip(env: str, default: str) -> Path:
    path = Path(os.environ.get(env) or default)
    if not path.is_file() or path.stat().st_size == 0:
        pytest.skip(f"{env} pack not available at {path}")
    return path


def _mini_pack(src: Path, members: list[str], dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(src, "r:bz2") as src_tar, tarfile.open(dest, "w:bz2") as out_tar:
        for name in members:
            member = src_tar.getmember(name)
            extracted = src_tar.extractfile(member)
            assert extracted is not None
            info = tarfile.TarInfo(name=name)
            data = extracted.read()
            info.size = len(data)
            import io

            out_tar.addfile(info, io.BytesIO(data))
    return dest


def test_classify_based_on_never_emits_repealed():
    row = classify_based_on(
        "lov/1999-07-02-63/§2-1",
        law_lov_ids={"1999-07-02-63"},
        section_index={("1999-07-02-63", "2-1"): "section:1999-07-02-63:2-1"},
        doc_id_by_key={"law:1999-07-02-63": "law:1999-07-02-63"},
    )
    assert row["resolution_status"] == "resolved_section"
    assert row["resolution_status"] != "repealed"
    missing = classify_based_on(
        "lov/1900-01-01-1",
        law_lov_ids=set(),
        section_index={},
        doc_id_by_key={},
    )
    assert missing["resolution_status"] == "missing_from_packs"
    assert LICENSE == "NLOD 2.0"


def test_export_regulations_mini_pack(tmp_path: Path):
    laws_src = _pack_or_skip("NLOD_PACK", "/tmp/nlod/gjeldende-lover.tar.bz2")
    regs_src = _pack_or_skip(
        "NLOD_FORSKRIFT_PACK", "/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2"
    )
    laws = _mini_pack(
        laws_src,
        ["nl/nl-20110624-030.xml", "nl/nl-19990702-063.xml"],
        tmp_path / "laws-mini.tar.bz2",
    )
    regs = _mini_pack(
        regs_src,
        ["sf/sf-20111216-1256.xml", "sf/sf-18960626-9805.xml"],
        tmp_path / "regs-mini.tar.bz2",
    )
    out = tmp_path / "regulations_export"
    manifest = export_regulations(laws_pack=laws, forskrift_pack=regs, out_dir=out)
    assert manifest["license"] == "NLOD 2.0"
    assert manifest["regulation_count"] == 2
    assert manifest["based_on_edge_count"] >= 1
    first = json.loads((out / "regulations.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert first["id"].startswith("forskrift:")
    assert first.get("eli")
    assert first.get("dokid")
    edge = json.loads((out / "based_on.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert "href" in edge and "resolution_status" in edge
    assert "target_eli" in edge
    assert edge["resolution_status"] != "repealed"
    assert (out / "manifest.json").is_file()


def test_target_eli_is_the_document_eli_and_never_carries_the_section():
    """Issue #39: the number has two digits as Lovdata writes it, and a section stands in its own field."""
    kwargs = dict(law_lov_ids={"1888-06-23-3", "1925-07-15-0"}, section_index={("1888-06-23-3", "9"): "section:1888-06-23-3:p9"},
                  doc_id_by_key={"law:1888-06-23-3": "law:1888-06-23-3", "law:1925-07-15-0": "law:1925-07-15-0"})
    row = classify_based_on("lov/1888-06-23-3/§9", **kwargs)
    assert row["target_eli"] == "https://lovdata.no/eli/lov/1888/06/23/03" and row["target_eli_source"] == "rule"
    assert row["section"] == "9" and row["resolution_status"] == "resolved_section"
    assert classify_based_on("lov/1925-07-15/§3", **kwargs)["target_eli"] == "https://lovdata.no/eli/lov/1925/07/15/0"
    assert classify_based_on("forskrift/2008-12-12-1355", **kwargs)["target_eli"] == "https://lovdata.no/eli/forskrift/2008/12/12/1355"
    unparsable = classify_based_on("eu/32016r0679", **kwargs)
    assert unparsable["target_eli"] is None and unparsable["target_eli_source"] is None


def test_target_eli_is_the_one_the_pack_states_when_the_document_is_in_a_pack():
    row = classify_based_on("lov/1888-06-23-3/§9", law_lov_ids={"1888-06-23-3"}, section_index={},
                            doc_id_by_key={"law:1888-06-23-3": "law:1888-06-23-3"},
                            eli_by_doc_id={"law:1888-06-23-3": "https://lovdata.no/eli/lov/1888/06/23/03"})
    assert row["target_eli"] == "https://lovdata.no/eli/lov/1888/06/23/03" and row["target_eli_source"] == "pack"


def test_punctuation_after_the_section_number_is_not_part_of_it():
    """Issue #39: href ``lov/1925-07-17-11/§4.`` is section 4."""
    kwargs = dict(law_lov_ids={"1925-07-17-11"}, section_index={("1925-07-17-11", "4"): "section:1925-07-17-11:p4"},
                  doc_id_by_key={"law:1925-07-17-11": "law:1925-07-17-11"})
    for href in ("lov/1925-07-17-11/§4.", "lov/1925-07-17-11/§4,", "lov/1925-07-17-11/§4"):
        row = classify_based_on(href, **kwargs)
        assert (row["section"], row["resolution_status"], row["resolved_node_id"]) == ("4", "resolved_section", "section:1925-07-17-11:p4"), href
        assert row["href"] == href  # the href is kept as written
    assert classify_based_on("lov/1925-07-17-11/§4-2.", **kwargs)["resolution_status"] == "missing_section"


def test_a_basis_that_names_a_number_two_sections_share_picks_neither():
    """Issue #114."""
    from law_graph_agent.export_regulations import SHARED_NUMBER

    row = classify_based_on("lov/1888-06-23-3/§9", law_lov_ids={"1888-06-23-3"}, section_index={("1888-06-23-3", "9"): SHARED_NUMBER},
                            doc_id_by_key={"law:1888-06-23-3": "law:1888-06-23-3"})
    assert row["resolution_status"] == "section_number_shared" and row["resolved_node_id"] is None
