"""/tvilling/ says which services have a basis to build from, and links to it in the portal (issue #1421).

The five services come from ``has_basis`` in ``data/build_basis.json``; nothing in the code names them. The basis is an AI draft, so the window marks it
as AI's with the model and the day from ``om.json``, and says «Ikke validert».
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ogl_publish.tvilling import marks
from ogl_publish.tvilling.common import Source
from ogl_publish.tvilling.lists import _service, with_basis

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
OPUS = {"model": "Claude Opus", "version": "5.6"}


def _row(slug: str, has: bool) -> dict[str, Any]:
    return {"id": f"service_type:{slug}", "label": slug, "has_basis": has, "parts": [], "generated_by": OPUS if has else None, "written_on": "2026-12-22" if has else None,
            "review_status": "unreviewed"}


def _data(tmp_path: Path) -> Source:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "build_basis.json").write_text(json.dumps({"services": [_row("plass-i-sykehjem", True), _row("fastlege", False), {**_row("tolk", False), "has_basis": None}],
                                                           "solutions": [], "shared_parts": [], "catalogues": []}), "utf-8")
    return Source(tmp_path)


def test_only_a_service_the_data_marks_has_a_basis(tmp_path: Path):
    assert with_basis(_data(tmp_path)) == {"service_type:plass-i-sykehjem"}


def test_the_window_is_told_which_service_has_a_basis():
    class _Nothing:
        def has(self, name: str) -> bool:
            return False

    service = {"id": "service_type:plass-i-sykehjem", "description": None, "legal_basis": [], "kommuner_with_a_form": None, "registered_services": [], "drafted": None, "sources": []}
    assert [_service(service, _Nothing(), {}, {}, [], None, {}, has)["bb"] for has in (True, False)] == [1, 0]
    assert _service(service, _Nothing(), {}, {}, [], None, {})["bb"] == 0


def test_om_json_says_who_wrote_the_basis_and_that_nobody_has_reviewed_it(tmp_path: Path):
    rows = [r for r in marks.of(_data(tmp_path)) if r["from"] == "data/build_basis.json/services[]"]
    assert rows == [{"file": "win.json", "part": "tj.bb", "from": "data/build_basis.json/services[]", "generated_by": [OPUS], "written_on": "2026-12-22", "review_status": "unreviewed"}]


def test_the_window_shows_the_line_only_with_a_basis_marks_it_as_ais_and_links_the_service_page():
    code = (SRC / "vindu-innhold.js").read_text("utf-8")
    block = code[code.index("t.bb\n"): code.index(": null,", code.index("t.bb\n"))]
    assert '"Grunnlag for å bygge løsningen"' in block and "kib(" in block and 'madeBy("win.json tj.bb"' in block
    assert 'out(P + "service-type/" + encodeURIComponent("service_type:" + t.id)' in block


def test_tjenester_links_to_the_build_basis_page_once():
    flater, state = (SRC / "flater.js").read_text("utf-8"), (SRC / "tilstand.js").read_text("utf-8")
    tjenester = flater[flater.index('id: "tjenester"'): flater.index('id: "administrasjon"')]
    assert tjenester.count('P + "build-basis"') == 1 and flater.count('P + "build-basis"') == 1
    assert '$("ago").replaceChildren(...(A.go ? [out(A.go[1], A.go[0])] : []));' in state and '<p id="ago" hidden></p>' in (SRC / "page.html").read_text("utf-8")


def test_the_english_page_has_the_new_words():
    words = json.loads((SRC.parent / "en" / "words.json").read_text("utf-8"))["text"]
    assert {"Grunnlag for å bygge løsningen", "Se grunnlaget i portalen", "Hvilke tjenester kan bygges fra det vi har?"} <= words.keys()
