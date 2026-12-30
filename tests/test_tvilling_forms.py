"""The window of a form on /tvilling/: the rules it states, and its deadlines (issue #1306)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish.tvilling import lists
from ogl_publish.tvilling.common import Source

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
FORM = {"id": "service:brreg:1", **dict.fromkeys(("number", "asks_for", "asks_for_as_written", "attachments", "attachments_as_written", "audience_note", "organisation_forms", "languages", "minutes_paper", "reuses", "units_stated", "purposes", "source_uri")),
        "industries": [], "occasions": [{"kind": "Periodisk rapportering", "application": None, "event": None, "note": None, "gives": None, "times_per_year": 1.0, "deadlines": ["03-01"]}]}
LINK = {"form_id": "service:brreg:1", "to_document_id": "law:2000-01-01-1", "to_document_short_title": "Noeloven", "to_document_title": "Lov om noe", "to_id": "section:2000-01-01-1:paragraf-1", "to_kind": "section", "section_number": "1",
        "title_as_written": "Loven om noe", "reference_as_written": "§ 1", "target_url": "https://lovdata.no/lov/2000-01-01-1/§1", "repeal": None}
AWAY = {**LINK, "to_document_id": "law:1956-12-07-1", "to_document_short_title": None, "to_document_title": None, "to_id": None, "to_kind": None, "title_as_written": "Finanstilsynsloven", "target_url": "https://lovdata.no/lov/1956-12-07-1/§4", "section_number": "4"}
REPEAL = {"act_id": "law:2024-06-21-41", "act_in_force_on": "2025-04-01", "act_short_title": None, "act_title": "Lov om Finanstilsynet.", "lovdata_url": None, "words": "Fra den tid oppheves lov 7. desember 1956 nr. 1."}


def _law(tmp_path: Path, links: list[dict[str, Any]]) -> list[Any]:
    for name, value in (("forms.json", [FORM]), ("form_links.json", links)):
        (tmp_path / "data").mkdir(exist_ok=True)
        (tmp_path / "data" / name).write_text(json.dumps(value), "utf-8")
    return lists._forms(Source(tmp_path), {})[0]["law"]


def test_a_rule_that_is_not_in_the_data_has_the_name_the_register_writes(tmp_path: Path):
    """331 of 2,283 stood without a name, 149 of them as an empty row."""
    ours, away, repealed, unread, kept = _law(tmp_path, [LINK, AWAY, {**AWAY, "repeal": REPEAL}, {**AWAY, "to_document_id": None, "title_as_written": "Lov om revisjon", "target_url": None, "section_number": None}, {**AWAY, "repeal": {**REPEAL, "act_title": "Forskrift om gebyr mv."}}])
    assert ours == ["l2000-01-01-1", "1", None, "paragraf-1", "Noeloven", None]
    assert away == ["l1956-12-07-1", "4", None, None, "Finanstilsynsloven", "https://lovdata.no/lov/1956-12-07-1/§4", None], "nothing is said of a repeal when none was found"
    assert repealed[6] == ["Lov om Finanstilsynet", "lov/2024-06-21-41", "Fra den tid oppheves lov 7. desember 1956 nr. 1.", "2025-04-01", None]
    assert unread[0] is None and unread[4] == "Lov om revisjon" and kept[6][0] == "Forskrift om gebyr mv."


def test_a_deadline_is_a_day_and_a_month_in_words():
    """The register writes 03-01, and a Norwegian reads it as 3 January."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = (SRC / "vindu.js").read_text("utf-8")
    part = code[code.index("const dayMonth = "): code.index("const linesOf = ")]
    done = run_node("const nf = String, EN = false, M = ['januar', 'februar', 'mars', 'april', 'mai', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'desember'];\n" + part
                    + 'console.log(JSON.stringify([["03-01", "12-31", "13-01", "Fortløpende"].map(dayMonth), [1, 12, 0.2, 0.33].map(oftenW)]));', timeout=30)
    assert done.returncode == 0, done.stderr[-500:]
    assert json.loads(done.stdout) == [["1. mars", "31. desember", "13-01", "Fortløpende"], ["Én gang i året", "12 ganger i året", "Omtrent én gang på 5 år", "Omtrent én gang på 3 år"]]
    window = re.sub(r"\s+", " ", (SRC / "vindu-innhold.js").read_text("utf-8"))
    assert 'o[5].map(dayMonth).join(", ")' in window and "oftenW(o[4])" in window


def test_a_repeal_a_program_found_says_so_where_it_stands():
    box = re.sub(r"\s+", " ", (SRC / "vindu.js").read_text("utf-8"))
    box = box[box.index("function refBox("): box.index("const wbtn = ")]
    assert box.index("Teksten er ikke i dataene våre. Navnet er slik registeret skriver det.") < box.index("gone ?") < box.index('"Funnet av et program, ikke validert: "') < box.index("gone[2]")
    assert '"Vi vet ikke når opphevingen gjelder fra. "' in box and 'num(gone[3]) > TODAY ? "Den begynner å gjelde "' in box
