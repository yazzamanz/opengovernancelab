"""Previews of forms from their open definitions in Altinn: the reader, the build step, the route, the files, and what the page draws."""

from __future__ import annotations

import functools
import html
import json
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

from altinn_resources import definitions, forms
from ogl_publish import people, privacy
from ogl_publish.api import ASSERTED, FORM_PREVIEWS_ARE, NORWEGIAN, NORWEGIAN_SHORT, Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.steps import formpreviews
from ogl_publish.store import load
from test_portal_kommune import needs_chrome
from test_portal_layout import CHROME, Quiet
from test_portal_reader import NODE, run_reader
from test_publish import CATALOGUE, FORM, OPEN_DOCUMENTS, get, make_build
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
APP, BASE = "nfk/klage", "https://nfk.apps.altinn.no/nfk/klage/"
TEXTS = {"resources": [{"id": i, "value": v} for i, v in {
    "one": "Hvem klager?", "who": "**Navn**", "who.help": "Skriv til <a href='mailto:post@example.no'>post@example.no</a>", "why": "Hva klager du på?", "a": "Vedtaket", "b": "Tiden {0} dager",
    "child": "Barn", "extra": "Mer om saken", "gone": "Skal ikke vises", "done": "Kvittering"}.items()]}
LAYOUTS = {
    "two": {"data": {"layout": [{"id": "g", "type": "RepeatingGroup", "children": ["c"], "textResourceBindings": {"title": "child"}}, {"id": "c", "type": "PersonLookup", "textResourceBindings": {"title": "child"}},
                                {"id": "n", "type": "NavigationButtons"}, {"id": "u", "type": "BrandNew", "textResourceBindings": {"title": "extra"}}]}},
    "one": {"data": {"layout": [
        {"id": "h", "type": "Header", "textResourceBindings": {"title": "one"}},
        {"id": "w", "type": "Input", "required": True, "textResourceBindings": {"title": "who", "description": "who.help"}},
        {"id": "y", "type": "RadioButtons", "optionsId": "reasons", "textResourceBindings": {"title": "why"}},
        {"id": "m", "type": "Dropdown", "optionsId": "own", "hidden": ["equals", 1, 1], "textResourceBindings": {"title": "extra"}},
        {"id": "x", "type": "Input", "hidden": True, "textResourceBindings": {"title": "gone"}}]}}}
ANSWERS = {"api/v1/applicationmetadata": {"title": {"nb": "Klage på vedtak"}}, "api/layoutsets": json.dumps({"sets": [{"id": "receipt"}, {"id": "form"}]}),   # a JSON string that holds JSON, as newer apps answer
           "api/layouts/receipt": {"r": {"data": {"layout": [{"id": "p", "type": "Paragraph", "textResourceBindings": {"title": "done"}}]}}}, "api/layouts/form": LAYOUTS,
           "api/layoutsettings/form": {"pages": {"order": ["one", "two"]}}, "api/v1/texts/nb": TEXTS, "api/options/reasons": [{"value": "1", "label": "a"}, {"value": "2", "label": "b"}]}


def answer(address: str) -> bytes | None:
    found = ANSWERS.get(address.removeprefix(BASE)) if address.startswith(BASE) else None
    return None if found is None else json.dumps(found).encode()


def service(identifier: str, form: str = "KOMM") -> dict:
    return {"id": identifier, "competent_authority": [{"organisation_form": form}]}


def read(tmp_path: Path) -> tuple[dict, list[dict]]:
    (tmp_path / "in").mkdir(parents=True)
    services = [service("service:altinn:app_nfk_klage"), service("service:altinn:app_nfk_stoppet"), service("service:altinn:app_skd_stat", "STAT"), {**service("service:other"), "title": "a line\u2028inside"}]
    (tmp_path / "in/s.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in services), "utf-8")
    (tmp_path / "in/r.jsonl").write_text(json.dumps({"id": FORM, "web_addresses": [BASE + "#/start"]}) + "\n" + json.dumps({"id": "x", "web_addresses": ["https://www.example.no/skjema"]}) + "\n", "utf-8")
    manifest = forms.run(tmp_path / "in/s.jsonl", tmp_path / "in/r.jsonl", tmp_path / "out", answer, "2026-12-27T09:00:00Z")
    return manifest, [json.loads(line) for line in (tmp_path / "out" / forms.OUT).read_text("utf-8").split("\n") if line]


def test_a_definition_becomes_pages_with_the_forms_own_words(tmp_path: Path):
    manifest, [record] = read(tmp_path)
    assert manifest["ok"] and (manifest["apps_asked"], manifest["definitions"], manifest["without_a_definition"]) == (2, 1, ["nfk/stoppet"])   # the state's app is not asked for
    assert record["id"] == "altinn-app:nfk:klage" and record["title"] == "Klage på vedtak" and record["definition_address"] == BASE + "api/layouts/form"
    assert record["services"] == ["service:altinn:app_nfk_klage"] and record["forms"] == [FORM] and record["fields"] == 5
    first, second = record["pages"]   # in the order the form's settings give
    heading, who, why, more = first["fields"]   # the field that is always hidden is not there
    assert heading == {"kind": "heading", "label": "Hvem klager?", "help": None}
    assert who == {"kind": "short", "label": "Navn", "help": "Skriv til " + definitions.NO_EMAIL, "required": True}
    assert why["options"] == ["Vedtaket", "Tiden … dager"]
    assert more["sometimes"] is True and more["options"] is None   # the list is for the one who is signed in
    assert [f["kind"] for f in second["fields"]] == ["repeated", "other"] and second["fields"][0]["fields"][0]["kind"] == "person"


@pytest.mark.parametrize(("address", "app"), [
    (BASE, APP), ("https://nfk.apps.altinn.no/NFK/klage?x=1", APP), ("https://skd.apps.altinn.no/nfk/klage", None), ("http://nfk.apps.altinn.no/nfk/klage", None),
    ("https://nfk.apps.altinn.no.example.com/nfk/klage", None), (None, None)])
def test_only_an_app_at_its_owners_own_address_is_read(address, app):
    assert definitions.app_of_address(address) == app


def test_a_run_that_finds_almost_nothing_says_that_it_failed(tmp_path: Path):
    (tmp_path / "s.jsonl").write_text(json.dumps(service("service:altinn:app_nfk_klage")) + "\n", "utf-8")
    assert forms.run(tmp_path / "s.jsonl", None, tmp_path / "out", lambda address: None, "2026-12-27T09:00:00Z")["failures"] == ["too_few_definitions"]


def test_a_form_of_the_register_is_found_in_altinn_by_its_number_or_its_exact_name_and_never_by_a_likeness():
    def form(i, number, title, owner="1"): return {"id": i, "form_number": number, "title": title, "owner": {"id": owner}}
    def app(i, title, owner="1", kind="AltinnApp"): return {"identifier": i, "resourceType": kind, "title": {"nb": title}, "hasCompetentAuthority": {"organization": owner}}
    register = [form("number", "RA-0801", "Omsetning"), form("name", None, "Melding om hest"), form("like", None, "Melding om hester"), form("letter", "KRT-1100", "Solvens"), form("other body", "RA-0900", "Noe"),
                form("shared a", "RA-1000", "Avfall"), form("shared b", "RA 1000", "Salg"), form("tested", "RA-0700", "Prøve")]
    registry = [app("app_ssb_ra0801-01", "Månedlig omsetning (RA-0801)"), app("app_ssb_ra0801-02", "Månedlig omsetning (RA-0801)"), app("app_ssb_hest", "Melding om hest."), app("app_krt_b", "KRT-1100b Solvens"),
                app("app_ssb_ra0900", "RA-0900", owner="2"), app("app_ssb_ra1000", "Vedleggsskjema (RA-1000)"), app("app_ssb_ra0700", "RA-0700 test"), app("app_ssb_box", "RA-0801", kind="CorrespondenceService")]
    assert forms.ties(register, registry) == {"number": ("ssb/ra0801-02", "number"), "name": ("ssb/hest", "name")}
    apps = forms.wanted([], [{**register[0], "web_addresses": [BASE]}, register[1]], registry)
    assert apps["nfk/klage"]["forms_tied_by"] == {"number": "address"} and apps["ssb/hest"]["forms_tied_by"] == {"name": "name"} and len(apps) == 2   # the address the register gives comes first


def test_one_app_with_a_malformed_definition_does_not_cost_the_others_theirs(tmp_path: Path, monkeypatch):
    def broken(app, get):
        if app == "nfk/broken":
            raise TypeError("a list where an object belongs")
        return {"id": app, "app": app, "fields": 1, "pages": []}
    monkeypatch.setattr(forms, "read_app", broken)
    monkeypatch.setattr(forms, "wanted", lambda services, register, registry: {app: {"forms_tied_by": {}} for app in ("nfk/broken", "nfk/klage")})
    (tmp_path / "s.jsonl").write_text("", "utf-8")
    manifest = forms.run(tmp_path / "s.jsonl", None, tmp_path / "out", answer, "2026-12-27T09:00:00Z")
    assert manifest["ok"] and manifest["not_answering"] == ["nfk/broken"] and manifest["definitions"] == 1


def test_when_the_time_is_up_what_has_come_is_kept(tmp_path: Path, monkeypatch):
    clock = iter([0.0, 1.0, 2.0, 200.0, 200.0, 200.0])   # the start, two apps in time, one too late, and the manifest
    monkeypatch.setattr(forms.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(forms, "WORKERS", 1)
    monkeypatch.setattr(forms, "read_app", lambda app, get: {"id": app, "app": app, "fields": 1, "pages": []})
    monkeypatch.setattr(forms, "wanted", lambda services, register, registry: {app: {"forms_tied_by": {}} for app in ("a/one", "a/three", "a/two")})
    (tmp_path / "s.jsonl").write_text("", "utf-8")
    manifest = forms.run(tmp_path / "s.jsonl", None, tmp_path / "out", answer, "2026-12-27T09:00:00Z")
    assert manifest["ok"] and manifest["definitions"] == 2 and manifest["not_answering"] == ["a/two"] and manifest["time_ran_out"]
    monkeypatch.setattr(forms.time, "monotonic", lambda: 200.0)
    with pytest.raises(TimeoutError):   # nothing is asked: the address leads nowhere, and that is another fault
        forms.fetch("http://127.0.0.1:9/", until=100.0)


def test_one_answer_is_waited_for_ten_seconds_and_never_past_the_end_of_the_run(monkeypatch):
    waited = []

    def hangs(request, timeout):
        waited.append(timeout)
        raise TimeoutError

    monkeypatch.setattr(forms.urllib.request, "urlopen", hangs)
    monkeypatch.setattr(forms.time, "monotonic", lambda: 50.0)
    for until in (None, 100.0, 54.0):
        with pytest.raises(TimeoutError):
            forms.fetch("https://example.org/", tries=1, until=until)
    assert waited == [10, 10, 4.0]


def with_preview(build, folder: Path, record: dict | None = None):
    """The build with one form drawn from its definition."""
    path = folder / "forms_in_altinn.jsonl"
    path.write_text(json.dumps(record or read(folder / "altinn")[1][0], ensure_ascii=False) + "\n", "utf-8")
    given = Input(name=formpreviews.INPUT, path=str(path), source=formpreviews.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=formpreviews.ATTRIBUTION,
                  retrieved_at=formpreviews.read_on(path), content_sha256=formpreviews.records_sha256(path), sha256_covers=formpreviews.COVERS)
    build.inputs.append(given)
    build.input_sha256[given.name] = given.content_sha256
    formpreviews.run(build, {})
    return build


def built(tmp_path: Path, **change):
    _, [record] = read(tmp_path)
    return with_preview(make_build(tmp_path), tmp_path, {**record, "services": [CATALOGUE[0]["id"], "service:gone"], **change})


def test_the_route_the_files_and_the_reader_give_the_same(tmp_path: Path):
    build = built(tmp_path)
    assert [c["check"] for c in build.checks if not c["passed"]] == [] and build.notes["form_previews"]["fields"] == 5
    database, dist = load(build.write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist"
    api = Api(database)
    export(database, dist)
    listed, one = get(api, "/v1/form-previews"), get(api, "/v1/form-previews/altinn-app:nfk:klage")
    [row] = listed["data"]
    assert row["services"] == [CATALOGUE[0]["id"]] and row["forms"] == [FORM] and "pages" not in row   # a service the build does not have is not named
    assert (row["page_count"], row["field_count"]) == (2, 5) and one["data"]["pages"][0]["fields"][1]["label"] == "Navn"
    assert listed["caveats"] == one["caveats"] == [FORM_PREVIEWS_ARE] and listed["statements"] == ASSERTED
    assert FORM_PREVIEWS_ARE in NORWEGIAN and len(NORWEGIAN_SHORT[FORM_PREVIEWS_ARE].split()) <= 20
    assert json.loads((dist / "data/form_previews.json").read_text("utf-8")) == listed["data"]
    assert json.loads((dist / "data/form_preview/altinn-app-nfk-klage.json").read_text("utf-8")) == one["data"]
    assert json.loads((dist / "data/build.json").read_text("utf-8"))["has_form_previews"] is True
    assert "X-Frame-Options: SAMEORIGIN" in (dist / "_headers").read_text("utf-8")   # the pop-up shows a demo of this site in a frame, and no other site may
    [policy] = [line for line in (dist / "_headers").read_text("utf-8").splitlines() if line.startswith("  Content-Security-Policy: ")]
    assert "script-src 'self' 'unsafe-inline';" in policy and "object-src 'none'" in policy and "*" not in policy   # no script from, and no request to, a site nobody has named
    assert api.answer("GET", "/v1/form-previews/altinn-app:nfk:annen", "")[0] == 404
    if NODE is None:
        pytest.skip("node is not here: the reader is not run")
    answers, _ = run_reader(dist, [("/form-previews", {}), ("/form-previews/altinn-app:nfk:klage", {}), ("/form-previews/altinn-app:nfk:annen", {})])
    for got, theirs in zip(answers, (listed, one)):
        assert got["ok"] and all(got["body"][k] == theirs[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))
    assert not answers[2]["ok"]


@pytest.mark.parametrize(("change", "check"), [({"web_address": "https://example.no/"}, "own address"), ({"pages": [{"title": None, "fields": [{"kind": "guess", "label": "x"}]}]}, "kind the page can draw"),
                                               ({"pages": [{"title": None, "fields": [{"kind": "text", "label": "x"}]}]}, "something to fill in")])
def test_what_stops_the_build(tmp_path: Path, change: dict, check: str):
    assert any(check in c["check"] for c in built(tmp_path, **change).checks if not c["passed"])


# --- the page ----------------------------------------------------------------------------------------------------------------
@needs_node
def test_a_field_is_drawn_and_can_not_be_filled_in():
    node = render("formField", {"kind": "one", "label": "Hva klager du på?", "help": "Velg én", "required": True, "sometimes": True, "options": ["Vedtaket", "Tiden"]})
    assert text(node) == "Hva klager du på?Må fylles utVises bare ved visse svarVelg énVedtaketTiden"
    assert not any(find(node, tag) for tag in ("input", "select", "textarea", "button"))
    assert "henter valgene selv" in text(render("formField", {"kind": "list", "label": "Barn", "help": None, "options": None}))
    group = render("formField", {"kind": "repeated", "label": "Barn", "help": None, "fields": [{"kind": "date", "label": "Født", "help": None}]})
    assert "Kan fylles ut flere ganger" in text(group) and "FødtDato" in text(group)
    assert "vi ikke kan tegne" in text(render("formField", {"kind": "new kind", "label": "x", "help": None}))


@needs_node
def test_a_solution_with_a_preview_is_a_button_and_one_without_is_a_link_that_says_so():
    groups = render("solutionGroups", {"__args": [[{"type": "form", "title": "Klage", "by": "Brønnøy kommune", "open": None, "page": "https://data.norge.no/2"},
                                                  *({"type": "system", "title": f"S{i}", "by": "KS", "open": True} for i in range(5))]]})
    assert "Ingen forhåndsvisning" in text(groups) and [a["attrs"]["href"] for a in find(groups, "a")] == ["https://data.norge.no/2"]
    assert len(find(groups, "button")) == 5 and "Systemer (5)" in text(groups) and "Vis 2 til" in text(groups)


@needs_node
def test_a_copied_note_keeps_the_name_of_a_solution_and_who_it_is_from():
    chip = render("solutionChip", {"type": "form", "title": "Klage", "by": "Brønnøy kommune", "open": True})
    assert text(chip).replace(" ,", ",").split() == ["Klage,", "Brønnøy", "kommune"]
    share = (Path(__file__).resolve().parents[1] / "site/portal/src/share.js").read_text("utf-8")
    assert 'const KEPT_BUTTONS = "thead th button, .openline, .chip, button.jump:not([hidden])";' in share   # a button is left out of a note, but not these
    assert share.count("(KEPT_BUTTONS)") == 2   # in the plain text and in the formatted copy


@needs_node
def test_a_line_of_the_catalogue_has_one_place_for_each_type_and_says_where_none_is_found():
    form = {"type": "form", "title": "Klage", "by": "Brønnøy kommune", "open": True}
    cells = [text(render("solutionCell", {"__args": [[form], kind]})) for kind in ("prototype", "form", "system")]
    assert "Klage" in cells[1] and "Ingen funnet" not in cells[1]
    assert "Prototype" in cells[0] and "Ingen funnet" in cells[0] and "System" in cells[2] and "Ingen funnet" in cells[2]


def in_chrome(dist: Path, profile: Path, given: dict) -> dict:
    """What run.html in the exported folder writes when Chrome has opened it with `given`."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(dist)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={profile}", "--virtual-time-budget=90000",
                               "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html#{quote(json.dumps(given))}"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(html.unescape(found.group(1)))


@needs_chrome
def test_the_demos_own_link_back_opens_the_service_and_not_the_list(tmp_path: Path):
    """QA on PR 911: closing the pop-up stepped back in the history, and that step could come after the service's page had opened."""
    export(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_demo_popup_run.html", tmp_path / "dist" / "run.html")
    demo = {"path": "demo/skjenkebevilling/", "title_nb": "Skjenkebevilling", "service_type_id": "service_type:skjenkebevilling", "generated_by": {"model": "Claude Opus", "version": "5.6"}, "review_status": "unreviewed",
            "first_built_on": "2026-12-22", "written_on": "2026-12-25", "built_from": "build_basis"}
    found = in_chrome(tmp_path / "dist", tmp_path / "profile", demo)
    there = ["#service-type/service_type:skjenkebevilling", False]   # where the reader is, and whether the pop-up still had a step of its own when it closed
    assert found == {"./": there, "index.html": there}


LISTED = {"id": FORM, "title": "Utbetaling fra skogfond", "number": "Ldir-909", "owner_name": "LANDBRUKSDIREKTORATET", "asks_for": ["Kontaktinformasjon", "Andre opplysninger"], "asks_for_as_written": "Areal i dekar",
          "attachments": ["Annet krav til vedlegg"], "attachments_as_written": "Faktura", "register_page": "https://data.brreg.no/x", "web_address": "https://www.example.no/skjema"}


@needs_node
def test_a_form_without_an_open_definition_is_drawn_from_the_register_and_says_that_the_drawing_is_ours():
    drawn = render("drawnFromRegister", LISTED)
    assert all(words in text(drawn) for words in ("Kontaktinformasjon", "Areal i dekar", "Faktura")) and "Andre opplysninger" not in text(drawn) and not find(drawn, "input")
    nothing = render("drawnFromRegister", {**LISTED, "asks_for": [], "asks_for_as_written": None, "attachments": [], "attachments_as_written": None})
    assert "Registeret oppgir ikke hva skjemaet spør om." in text(nothing) and "Skjemaet spør om" not in text(nothing)
    page = (ROOT / "site/portal/src/formpreview.js").read_text("utf-8")
    assert 'NOT_THE_FORM = "Vår tegning, ikke etatens skjema"' in page and page.count("NOT_THE_FORM") == 3   # said under the small one and first in the large one
    small = render("smallForm", {"__args": [None, "Se tegningen større", "Vår tegning", None]})
    assert [b["attrs"]["aria-haspopup"] for b in find(small, "button")] == ["dialog"] and "not-in-note" in small["attrs"]["class"]


@needs_chrome
def test_the_page_of_a_form_shows_it_in_small_and_opens_it_with_a_link_to_the_source(tmp_path: Path):
    for name, build in (("own", built(tmp_path / "own")), ("ours", make_build(tmp_path / "ours"))):
        dist = tmp_path / name / "dist"
        export(load(build.write(tmp_path / name / "builds"), tmp_path / name / "served"), dist, ROOT / "site" / "portal")
        shutil.copy(ROOT / "tests" / "portal_small_form_run.html", dist / "run.html")
        said = in_chrome(dist, tmp_path / name / "profile", {"form": FORM})
        assert "error" not in said, said
        if name == "own":
            assert "egen definisjon i Altinn" in said["small"] and "Vår tegning" not in said["small"] and BASE in said["links"] and "Forhåndsvisning, ikke det ekte skjemaet" in said["large"]
        else:
            assert "Vår tegning, ikke etatens skjema" in said["small"] and "Vår tegning, ikke etatens skjema" in said["large"] and "Skjemaets side hos etaten" in said["large"] and said["links"]   # the sample form has no page in the register


# --- no private person (issue #1160). Every name here is made up. ---------------------------------------------------
PERSONAL = {"saksbehandler": "Navn Plassholder", "kontaktperson": {"navn": "Navn Plassholder", "epost": "plassholder"}, "behandletAv": "Navn Plassholder", "behandlet av": "Navn Plassholder", "telefon": "99999999", "ukjent": "Navn Plassholder"}


def keys_of(value):
    if isinstance(value, dict):
        yield from value
    for inner in value.values() if isinstance(value, dict) else value if isinstance(value, list) else ():
        yield from keys_of(inner)


def test_a_person_in_a_forms_metadata_or_words_is_in_no_file_of_the_export(tmp_path: Path):
    _, [record] = read(tmp_path)
    field = {"kind": "short", "label": "Navn", "help": "Ring oss.\nKontakt vår saksbehandler: Navn Plassholder på 99 99 99 99.", **PERSONAL}
    group = {"kind": "group", "label": "Kari Plassholder svarer", "help": None, "fields": [field, {"kind": "one", "label": "Hvem?", "help": None, "options": ["Kari Plassholder", "Andre"], **PERSONAL}], **PERSONAL}
    build = with_preview(make_build(tmp_path), tmp_path, {**record, **PERSONAL, "title": "Søknad til Kari Plassholder", "pages": [{"title": "Kari Plassholder", "fields": [group], **PERSONAL}]})
    assert [c["check"] for c in build.checks if not c["passed"]] == []
    dist = tmp_path / "dist"
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, dist)
    assert b"Plassholder" not in database.read_bytes() and "Plassholder" not in json.dumps(get(Api(database), "/v1/form-previews/altinn-app:nfk:klage"), ensure_ascii=False)
    files = [dist / "data/form_previews.json", *(dist / "data/form_preview").glob("*.json")]
    assert len(files) == 2
    for path in files:
        value = json.loads(path.read_text("utf-8"))
        assert not set(PERSONAL) & set(keys_of(value)) and not re.search("99 ?99 ?99 ?99", path.read_text("utf-8"))
        for row in value if isinstance(value, list) else [value]:
            assert row["title"] == "Søknad til [navn utelatt]"
    assert not [p for p in dist.rglob("*") if p.is_file() and re.search("Plassholder", p.read_text("utf-8"))]
    [page] = value["pages"]
    assert page["title"] == "[navn utelatt]" and page["fields"][0]["label"] == "[navn utelatt] svarer"
    first, second = page["fields"][0]["fields"]
    assert first == {"kind": "short", "label": "Navn", "help": "Ring oss.\nKontakt vår saksbehandler: [navn utelatt] på (telefonnummer utelatt)."} and second["options"] == ["[navn utelatt]", "Andre"]


@pytest.mark.parametrize("text", [
    "Saksbehandlers navn", "Informasjon om kontaktperson", "Kontaktperson: Nordre Follo kommune", "behandlet av Statens vegvesen", "Mottak og koordinering, telefon 90 00 00 00", "Er saken behandlet av styret?", "Kontakt Nibio Gårdskart", "Ta kontakt med Nordre Follo kommune", "Kontakt Statens Vegvesen", "Kontakt Eiendomsregisteret", "Jan Mayen", "", None])
def test_words_that_name_nobody_stay_as_the_form_has_them(text):
    assert formpreviews.without_people(text) == text


@pytest.mark.parametrize("before", ["ta kontakt med vår saksbehandler: ", "Kontaktperson er ", "Seniorrådgiver ", "Ta kontakt med ", "Kontakt ", "Oslo v/", "Behandlet av: "])
def test_a_made_up_name_after_the_word_for_a_role_is_left_out_and_the_check_stops_it(before, tmp_path: Path):
    text = f"Spørsmål om skjemaet kan rettes til oss, eller {before}Plassholdine K. Oppdiktet på (e-postadresse utelatt)."
    cleaned = formpreviews.without_people(text)
    assert cleaned == f"Spørsmål om skjemaet kan rettes til oss, eller {before}[navn utelatt] på (e-postadresse utelatt)."
    path = tmp_path / "one.json"
    for words, faults in ((text, ["data/form_preview/*.json: the text of 'help' names a person"]), (cleaned, [])):
        path.write_text(json.dumps({"pages": [{"fields": [{"kind": "notice", "help": words}]}]}), "utf-8")
        assert list(privacy.file_faults(path, "data/form_preview/one.json")) == faults


# Issue #1196: other shapes a form can give a name in. Every name is made up here, or is one first name alone, picked in the test from the
# repository's own list, so that no person is named.
_FIRST = next(g for g in people._GIVEN if g.lower() not in people._EVERYDAY)


@pytest.mark.parametrize(("text", "cleaned"), [
    (f"saksbehandler: {_FIRST}", "saksbehandler: [navn utelatt]"),   # one first name alone
    (f"Saksbehandler: {_FIRST}.", "Saksbehandler: [navn utelatt]."),
    (f"Saksbehandler: {_FIRST.lower()} oppdiktet på 99 99 99 99", "Saksbehandler: [navn utelatt] på (telefonnummer utelatt)"),   # lower case
    (f"kontaktperson: {_FIRST.lower()}", "kontaktperson: [navn utelatt]"),
    ("Kontakt – Plassholdine Oppdiktet", "Kontakt – [navn utelatt]"),   # a dash for the colon
    ("Behandlet av — Plassholdine Oppdiktet", "Behandlet av — [navn utelatt]"),
    (f"Saksbehandler - {_FIRST}", "Saksbehandler - [navn utelatt]"),
    ("Saksbehandler:\nPlassholdine Oppdiktet, 99 99 99 99", "Saksbehandler:\n[navn utelatt], (telefonnummer utelatt)"),   # a line break after the colon
    (f"Kontaktperson:\n {_FIRST}", "Kontaktperson:\n [navn utelatt]"),
    ("Saksbehandler: Plassholdine von Oppdiktet", "Saksbehandler: [navn utelatt]"),   # "von" and the like
    ("Kontakt: Plassholdine K. de la Oppdiktet", "Kontakt: [navn utelatt]"),
    ("Kontaktperson i kommunen: Plassholdine Oppdiktet", "Kontaktperson i kommunen: [navn utelatt]"),   # other words for a role
    (f"Kontaktperson i kommunen: {_FIRST}", "Kontaktperson i kommunen: [navn utelatt]"),
    ("Spesialrådgiver Plassholdine Oppdiktet svarer", "Spesialrådgiver [navn utelatt] svarer"),
    ("Fagansvarlig: Plassholdine Oppdiktet", "Fagansvarlig: [navn utelatt]"),
])
def test_a_made_up_name_in_another_shape_is_left_out_and_the_check_stops_it(text, cleaned, tmp_path: Path):
    assert formpreviews.without_people(text) == cleaned
    path = tmp_path / "one.json"
    path.write_text(json.dumps({"pages": [{"fields": [{"kind": "notice", "help": text}]}]}), "utf-8")
    assert list(privacy.file_faults(path, "data/form_preview/one.json")) == ["data/form_preview/*.json: the text of 'help' names a person"]


@pytest.mark.parametrize("text", [
    # a public body after the words QA proposed on #1161
    "Kontaktperson: Oslo Havn KF", "Kontakt: Akershus Universitetssykehus", "Kontakt: Sykehuset Innlandet", "Behandlet av: Oslo Tingrett", "Behandlet av: Borgarting Lagmannsrett",
    "Kontaktperson: Den Norske Kirke", "Kontakt: Statistisk Sentralbyrå", "Kontaktperson: Undervisningsbygg Oslo KF", "Kontakt: Sykehusinnkjøp SF", "Kontakt – Nordre Follo kommune",
    # words a form puts after the word for a role, which are no name
    "saksbehandler: Navn", "Kontaktperson: Navn og telefon", "Kontaktperson: Kommunen", "Kontaktperson: per telefon", "Kontaktperson 1", "Kontaktperson for søknaden",
    "Kontakt med SSB.", "Saksbehandler: Fylkesmannen", "Kontakt: Lånekassen", "Kontaktperson: Styreleder", "Kontaktperson: Rektor", "Kontakt: Kommuneoverlegen", "Saksbehandler: Byggesak", "Saksbehandler: Plassholdine.", "Saksbehandleren vurderer forklaringen.", "Ta kontakt med kommunen eller sjekk kommunens nettside.", "Kontaktpersonen for dette skjemaet.\nDersom opplysningene er feil",
])
def test_a_body_or_a_word_of_the_form_after_the_word_for_a_role_stays(text):
    assert formpreviews.without_people(text) == text


def test_the_check_of_the_whole_export_stops_a_field_that_names_a_case_worker(tmp_path: Path):
    path = tmp_path / "one.json"
    for key in ("saksbehandler", "kontaktperson", "behandletAv", "behandlet av"):
        path.write_text(json.dumps({"pages": [{key: "x"}]}), "utf-8")
        assert len(list(privacy.file_faults(path, "data/form_preview/one.json"))) == 1, key
    path.write_text(json.dumps({"figures": {"barn-per-saksbehandler": ["KOSTRA", 17.2]}}), "utf-8")   # one of KOSTRA's figures: about nobody
    assert list(privacy.file_faults(path, "data/topics/one.json")) == []
