"""The shared table and the forms it shows (issue #302).

The table is pressed in Chrome on the joined page; what a form states is put together by ``formRows``, run in node.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

from portal_no_build import NO_BUILD, READER

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)
NODE = shutil.which("node")


@pytest.fixture(scope="module")
def pressed(tmp_path_factory) -> dict:
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to press the table")
        pytest.skip("Chrome or Chromium is needed to press the table")
    tmp = tmp_path_factory.mktemp("table")
    (tmp / "index.html").write_text(join(SRC).replace(READER, NO_BUILD), "utf-8")
    shutil.copy(ROOT / "tests" / "portal_table_run.html", tmp / "run.html")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))


def test_the_table_shows_fifty_rows_at_a_time_and_says_how_many_there_are(pressed: dict):
    assert pressed["start"] == {"count": "120 av 120 rader", "shown": 50, "first": "Rad 001A1", "sorts": ["none", "none", "none"], "pager": "Forrige Side 1 av 3 Neste"}


def test_the_table_is_coded_as_a_table_a_screen_reader_can_read(pressed: dict):
    assert pressed["shape"] == {"caption": "Prøvetabell", "scopes": ["col", "col", "col"], "rowHead": "row", "label": True, "status": "status"}


def test_a_press_on_a_number_column_puts_the_largest_first_and_a_second_press_the_smallest(pressed: dict):
    assert pressed["byNumber"]["first"] == "Rad 120B120" and pressed["byNumber"]["sorts"] == ["none", "none", "descending"]
    assert pressed["byNumberUp"]["first"] == "Rad 001A1" and pressed["byNumberUp"]["sorts"] == ["none", "none", "ascending"]


def test_a_row_without_the_value_comes_last_and_shows_a_dash_not_a_zero(pressed: dict):
    assert pressed["lastPage"]["pager"] == "Forrige Side 3 av 3 Neste" and pressed["lastPage"]["shown"] == 20
    assert pressed["lastRow"] == "Rad 007A–"


def test_the_field_narrows_on_what_the_columns_say_and_says_so_when_nothing_is_left(pressed: dict):
    assert pressed["narrowed"]["count"] == "10 av 120 rader" and pressed["narrowed"]["pager"] == ""
    assert pressed["none"]["count"] == "0 av 120 rader" and pressed["none"]["first"] == "Ingen rader her."


def test_a_choice_outside_the_field_narrows_too(pressed: dict):
    assert pressed["kept"]["count"] == "40 av 120 rader"


def test_a_part_of_a_list_is_counted_against_the_whole_list(pressed: dict):
    assert pressed["part"] == "0 av 120 rader"


def test_the_view_narrowed_to_one_document_has_its_own_name_in_the_trail():
    view = (SRC / "lists.js").read_text("utf-8")
    assert 'visit(onDocument ? "Skjemaer: " + documentName : outside' in view and "of: all.length" in view


FORMS = [{"id": "f1", "title": "Melding", "owner_name": "ETAT A", "legal_bases": 3}, {"id": "f2", "title": "Oppgave", "owner_name": "ETAT B", "legal_bases": 0}]
LINKS = [
    {"form_id": "f1", "title_as_written": "Skatteforvaltningsloven", "reference_as_written": "§ 7-1", "in_build": 1, "to_document_id": "law:2016-05-27-14", "target_status": "current"},
    {"form_id": "f1", "title_as_written": "Skatteforvaltningsloven", "reference_as_written": "§ 7-2", "in_build": 1, "to_document_id": "law:2016-05-27-14", "target_status": "current"},
    {"form_id": "f1", "title_as_written": "Lov om noe som er avløst", "reference_as_written": None, "in_build": 0, "to_document_id": "law:1985-06-21-78", "target_status": "not_in_current_pack"},
    {"form_id": "f1", "title_as_written": None, "reference_as_written": "se rundskriv", "in_build": 0, "to_document_id": None, "target_status": "unresolved"},
    {"form_id": "f1", "title_as_written": "Luftfartsloven", "reference_as_written": "LOV-1993-06-11", "in_build": 0, "to_document_id": "law:1993-06-11-0", "target_status": "not_in_current_pack"},   # the link has a date and no number
    # Form 17ZE: the register writes matloven with the code of personopplysningsloven (issue #1013).
    {"form_id": "f2", "title_as_written": "Lov om matproduksjon og mattrygghet mv. (matloven)", "reference_as_written": "§§ 6 og 23", "in_build": 1, "to_id": "section:2018-06-15-38:kapittel-6-paragraf-4",
     "to_document_id": "law:2018-06-15-38", "to_document_title": "Lov om behandling av personopplysninger (personopplysningsloven)", "to_document_short_title": "Personopplysningsloven",
     "target_status": "current", "title_names_another_document": True},
]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_what_a_form_states_is_named_once_and_split_on_whether_it_is_in_the_data(tmp_path: Path):
    script = "\n;\n".join((SRC / part).read_text("utf-8") for part in ("core.js", "front.js", "lists.js", "storting.js"))
    stand_in = ("const document = { getElementById: () => ({ addEventListener() {}, append() {}, children: [], setAttribute() {} }), createElement: () => ({ setAttribute() {}, append() {}, addEventListener() {} }),"
                " createTextNode: t => t, querySelector: () => null, documentElement: { dataset: {} } }; const window = {}; const location = { hash: '' }; const localStorage = { getItem: () => null };\n")
    (tmp_path / "run.js").write_text(stand_in + script + f"\n;\nconst rows = formRows({json.dumps(FORMS)}, {json.dumps(LINKS)});\n"
                                     "process.stdout.write(JSON.stringify(rows.map(r => ({ id: r.id, found: r.found, missing: r.missing, unsure: r.unsure, clash: r.clash, documents: [...r.documents].sort() }))));\n", "utf-8")
    done = subprocess.run([NODE, str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    one, two = json.loads(done.stdout)
    assert one == {"id": "f1", "found": "Skatteforvaltningsloven", "missing": "Lov om noe som er avløst, lov 21.6.1985 nr. 78", "unsure": "Luftfartsloven, lov 11.6.1993 uten nummer; se rundskriv (vi klarte ikke å lese henvisningen)", "clash": "", "documents": ["law:1985-06-21-78", "law:1993-06-11-0", "law:2016-05-27-14"]}
    assert two["found"] == "Lov om matproduksjon og mattrygghet mv. (matloven)" and two["missing"] == "" and two["documents"] == ["law:2018-06-15-38"]
    assert two["clash"] == "Registeret skriver «Lov om matproduksjon og mattrygghet mv. (matloven)», men koden viser til Personopplysningsloven"


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_the_page_of_the_role_counts_the_forms_to_look_at_as_the_workbench_does(tmp_path: Path):
    """Issue #1030: a basis that could not be looked up counted on the workbench and not on the page of the role, so one agency had 46 forms on one and 47 on the other."""
    roles, bench = (SRC / "roles.js").read_text("utf-8"), (SRC / "workbench_form.js").read_text("utf-8")
    ready = roles[roles.index("skjemaeier: async get =>") + len("skjemaeier: "):roles.index("    // The register's own estimate")].rstrip().rstrip(",")
    lacks = re.search(r"lacks = own\.filter\((\w+)\)", bench).group(1)
    of = lambda form, **more: {"id": form, "title": form, "owner_name": "ETAT", "owner_organisation_number": "1", **more}  # noqa: E731
    forms = [of("missing"), of("unsure"), of("clash"), of("found"), of("none"), of("other", owner_name="ANNEN", owner_organisation_number="2")]
    links = [{**LINKS[2], "form_id": "missing"}, {**LINKS[3], "form_id": "unsure"}, {**LINKS[5], "form_id": "clash"}, {**LINKS[0], "form_id": "found"}, {**LINKS[0], "form_id": "other"}]
    script = "\n;\n".join((SRC / part).read_text("utf-8") for part in ("core.js", "front.js", "lists.js", "storting.js"))
    stand_in = ("const document = { getElementById: () => ({ addEventListener() {}, append() {}, children: [], setAttribute() {} }), createElement: () => ({ setAttribute() {}, append() {}, addEventListener() {} }),"
                " createTextNode: t => t, querySelector: () => null, documentElement: { dataset: {} } }; const window = {}; const location = { hash: '' }; const localStorage = { getItem: () => null };\n")
    (tmp_path / "run.js").write_text(stand_in + script + f"\n;\nconst FORMS = {json.dumps(forms)}, LINKS = {json.dumps(links)};\n"
                                     "((el, row, several) => (" + ready + ")(async path => ({ data: { '/forms': FORMS, '/form-links': LINKS }[path] })))"
                                     "((tag, at, ...of) => of.flat(9).join(' '), (to, name, under) => name + ': ' + under, (n, one, many) => n + ' ' + (n === 1 ? one : many))"
                                     f".then(said => process.stdout.write(JSON.stringify([said.lead, said.more, formRows(FORMS, LINKS).filter({lacks}).map(r => r.id)])));\n", "utf-8")
    done = subprocess.run([NODE, str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    lead, listed, bench_rows = json.loads(done.stdout)
    assert lead.startswith("1 etat har skjemaer med en hjemmel vi ikke fant") and listed.endswith("ETAT: 3 skjemaer") and bench_rows == ["missing", "unsure", "clash"]


def test_the_forms_view_never_says_a_basis_is_repealed_or_missing_in_law():
    view = (SRC / "lists.js").read_text("utf-8")
    forms = view[view.index("async function formsView"):view.index("// ---- duty candidates")]
    assert "opphevet" not in forms and "mangler hjemmel" not in forms and "som vi ikke har" in forms
    assert "Ingen skjemaer oppgir dette i dataene. Det sier ikke at ingen skjemaer hviler på loven" in forms
    assert "caveats(links)" in forms
