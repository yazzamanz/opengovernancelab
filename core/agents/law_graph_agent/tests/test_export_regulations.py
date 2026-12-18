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
