"""Lovtidend's decrees on entry into force, read and set beside Lovdata's field (issue #283).

On 19 December 2026 the pack of current laws said "Kongen bestemmer" of LOV-2026-12-18-91 while FOR-2026-12-18-2989 set
parts of it in force from 1 January 2027. No network: the titles and fields below are those of real files in Lovdata's
packs of Norsk Lovtidend avd. I, put in small packs here. The one decree on the forvaltningslov of 2025 is not real,
since none has been made; it stands only in these tests, and says so where it is written.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from lovtidend import inforce
from lovtidend.__main__ import main, run_in_force
from ogl_publish.api import DECREES_ARE, Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.steps import inforcedecrees, origin
from ogl_publish.store import load

from test_citation_search import text, view
from test_in_force import NEW, NEW28, OLD, OLD28, get, graph
from test_lovtidend import _pack
from test_portal_reader import run_reader
from test_publish import LOVTIDEND, make_build

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")


# --- the connector -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("title, kind, laws", [
    ("Delt ikraftsetting av lov 18. desember 2026 nr. 91 om endringer i åndsverkloven mv.", ("decree", True), ["law:2026-12-18-91"]),   # FOR-2026-12-18-2989
    ("Ikraftsetting av lov 18. desember 2026 nr. 87 om endringer i skatteloven", ("decree", False), ["law:2026-12-18-87"]),
    ("Ikrafttsetting av lov 19. juni 2026 nr. 43 om endringar i brukerromsloven", ("decree", False), ["law:2026-06-19-43"]),            # as Lovdata spells it
    ("Delvis ikraftsetjing av lov 17. juni 2005 nr. 101 om eigedomsregistrering.", ("decree", True), ["law:2005-06-17-101"]),
    ("Meddelelse om ikrafttredelse av lov 15. juni 2018 nr. 38 om behandling av personopplysninger (personopplysningsloven)", ("decree", False), ["law:2018-06-15-38"]),
    ("Forskrift om ikrafttredelse og overgangsregler til lov 7. mai 2026 nr. 16 om endringer i foretakspensjonsloven", ("decree", False), ["law:2026-05-07-16"]),
    ("Ikrafttredelse av lov av 20. juni 2003 nr. 44 om endringer i lov 24. mai 1985 nr. 28", ("decree", False), ["law:2003-06-20-44"]),  # the law amended is not the one set in force
    ("Delt ikraftsetting av lov 22. juni 2018 nr. 76 om endringer i alkoholloven, lov 21. juni 2019 nr. 42 om endringer i folkehelseloven", ("decree", True),
     ["law:2018-06-22-76", "law:2019-06-21-42"]),
    ("Endring av delt ikraftsetting av lov 10. juni 2025 nr. 30 om endringer i folketrygdloven", ("change", True), ["law:2025-06-10-30"]),  # FOR-2026-11-27-2509
    ("Utsatt ikrafttredelse av lov 28. mai 2010 nr. 16 om behandling av opplysninger i politiet", ("change", False), ["law:2010-05-28-16"]),
    ("Fremskynding av ikrafttredelsestidspunkt for lov 12. april 2024 nr. 14 om endringer i lov om avtalefestet pensjon", ("change", False), ["law:2024-04-12-14"]),
    ("Delegering av Kongens myndighet til å vedta ikrafttredelse av lov 27. mars 2020 nr. 14 om statlig garantiordning", None, ["law:2020-03-27-14"]),
    ("Forskrift om endring i diverse forskrifter som følge av ikrafttredelsen av lov av 5. september 2003 nr. 92", None, ["law:2003-09-05-92"]),
    ("Overgangsbestemmelser for delt ikrafttredelse 1. mars 2023 av lov 12. juni 2020 nr. 67", None, ["law:2020-06-12-67"]),
    ("Ikraftsetting av forskrift 27. mars 2026 nr. 497 om endringer i utlendingsforskriften", None, []),
])
def test_the_title_says_whether_it_is_a_decree_and_on_which_law(title, kind, laws):
    assert inforce.kind_of(title) == kind and inforce.laws_in_title(title) == laws


@pytest.mark.parametrize("raw, dates, conditions", [
    ("2027-01-01", ["2027-01-01"], []),
    ("2026-07-01, 2027-01-01, 2030-01-01", ["2026-07-01", "2027-01-01", "2030-01-01"], []),
    ("2026-06-12 kl. 15.00", ["2026-06-12"], []),
    ("2026-10-01, med virkning fra 2026-01-01", ["2026-10-01"], []),                                # a date of effect is not a start
    ("2026-07-01, fra den tid LOV-2025-06-20-40 trer i kraft, fra den tid LOV-2022-12-20-120 trer i kraft", ["2026-07-01"],   # FOR-2026-06-19-1146
     ["fra den tid LOV-2025-06-20-40 trer i kraft", "fra den tid LOV-2022-12-20-120 trer i kraft"]),  # the number of a law is not a date
    ("2025-07-01, for Longyearbyen og Ny-Ålesund", ["2025-07-01"], ["for Longyearbyen og Ny-Ålesund"]),
    ("2025-06-20-40", [], ["2025-06-20-40"]),
    ("Når personvernforordningen trer i kraft", [], ["Når personvernforordningen trer i kraft"]),
    (None, [], []),
])
def test_only_what_begins_with_a_date_is_read_as_one(raw, dates, conditions):
    assert inforce.dates_of(raw) == (dates, conditions)


def regulation(legacy: str, title: str, basis: str, in_force: str, body: str = "Loven trer i kraft.") -> str:
    return (f'<html><body><header><dl><dd class="legacyID">{legacy}</dd><dd class="title">{title}</dd><dd class="dateInForce">{in_force}</dd>'
            f'<dd class="basedOn"><ul><li>{basis}</li></ul></dd><dd class="dateOfPublication">{legacy[4:14]} 13:05</dd></dl></header><main>{body}</main></body></html>')


FILES = {
    "lti/2026/sf-20261218-2989.xml": (regulation("FOR-2026-12-18-2989", "Delt ikraftsetting av lov 18. desember 2026 nr. 91 om endringer i åndsverkloven mv.",
                                                 "lov/2026-12-18-91", "2027-01-01"), 1),
    "lti/2026/sf-20260619-1143.xml": (regulation("FOR-2026-06-19-1143", "Ikraftsetting av lov 25. juni 2024 nr. 69 om endringer i bærekraftige produkter-loven", "lov/2026-06-19-55",
                                                 "2027-01-01", "Forskriften utgår pga. feil henvisning i tittelen. Se ny kunngjøring ved forskrift 19. juni 2026 nr. 1150."), 1),
    "lti/2024/sf-20241220-3306.xml": (regulation("FOR-2024-12-20-3306", "Delt ikraftsetting av lov 16. desember 2024 nr. 95 om endringer i matloven mv.", "lov/2024-12-20-95", "2025-01-01"), 1),
    "lti/2025/sf-20250509-0754.xml": (regulation("FOR-2025-05-09-754", "Ikraftsetting av lov 9. mai 2025 om endringar i kulturlova", "lov/2025-05-09-15", "2025-05-09"), 1),
    "lti/2026/sf-20260101-0001.xml": (regulation("FOR-2026-01-01-1", "Forskrift om noe annet", "lov/2024-12-20-95", "2025-01-01"), 1),
    "lti/2026/nl-20261218-091.xml": ("<html><body>en lov</body></html>", 1),
}


def test_a_pack_gives_a_record_per_decree_and_lists_what_it_left_out(tmp_path):
    pack = _pack(tmp_path / "lovtidend-avd1-2026.tar.bz2", FILES)
    manifest = run_in_force(tmp_path / "out", [pack], "2026-12-21T00:00:00Z")
    (one,) = [json.loads(line) for line in (tmp_path / "out" / "in_force_decrees.jsonl").read_text("utf-8").splitlines()]
    assert (one["decree"], one["laws"], one["dates"], one["in_part"], one["published"]) == ("forskrift:2026-12-18-2989", ["law:2026-12-18-91"], ["2027-01-01"], True, "2026-12-18 13:05")
    assert one["provenance"]["file"] == "lti/2026/sf-20261218-2989.xml" and one["provenance"]["pack_sha256"]
    assert {x["file"][9:]: x["reason"] for x in manifest["left_out"]} == {
        "sf-20260619-1143.xml": "withdrawn", "sf-20241220-3306.xml": "title_and_legal_basis_name_no_common_law", "sf-20250509-0754.xml": "title_names_no_law_by_date_and_number"}
    assert manifest["ok"] and manifest["packs"][0]["regulation_files"] == 5 and manifest["licence"]["verified"] is False


def test_the_command_line_runs_and_a_pack_with_no_decree_is_a_failure(tmp_path):
    assert main(["in-force", "--pack", str(_pack(tmp_path / "p.tar.bz2", FILES)), "--out", str(tmp_path / "out")]) == 0
    none = {"lti/2026/sf-20260101-0001.xml": FILES["lti/2026/sf-20260101-0001.xml"]}
    assert main(["in-force", "--pack", str(_pack(tmp_path / "q.tar.bz2", none)), "--out", str(tmp_path / "x")]) == 1


# --- what the dates say on the day of the pack ----------------------------------------------------------------------

def decree(number: str, dates: list[str], kind: str = "decree", in_part: bool = False, laws=(NEW,), title: str | None = None) -> dict:
    """A decree on the forvaltningslov of 2025, made for these tests: none has been announced."""
    return {"type": "in_force_decree", "id": f"in_force_decree:{number}", "decree": f"forskrift:{number}", "legacy_id": f"FOR-{number}",
            "title": title or ("Delt i" if in_part else "I") + "kraftsetting av lov 20. juni 2025 nr. 81 om saksbehandlingen i offentlig forvaltning (forvaltningsloven)",
            "kind": kind, "in_part": in_part, "laws": list(laws), "published": number[:10] + " 13:05", "date_in_force_raw": ", ".join(dates), "dates": dates, "conditions": [],
            "provenance": {"file": f"lti/{number}.xml", "pack_sha256": "a", "retrieved_at": "2026-12-19T00:00:00Z"}}


DAY = "2026-12-19"


@pytest.mark.parametrize("decrees, said", [
    ([decree("2026-10-01-1", ["2026-12-19"])], ("set", "2026-12-19", False)),                                            # the day itself counts
    ([decree("2026-10-01-1", ["2027-01-01"])], ("ahead", "2027-01-01", False)),
    ([decree("2026-10-01-1", ["2026-11-01", "2027-07-01"])], ("set", "2026-11-01", True)),                               # a date still ahead: a part
    ([decree("2026-10-01-1", ["2026-11-01"], in_part=True)], ("set", "2026-11-01", True)),
    ([decree("2026-10-01-1", ["2026-11-01"]), decree("2026-10-20-2", ["2026-10-20"], "change")], (None, None, False)),   # put off: neither date is used
    ([decree("2026-10-01-1", ["2026-11-01"]), decree("2026-10-20-2", ["2026-10-20"], "change"), decree("2026-12-01-3", ["2027-02-01"])], ("ahead", "2027-02-01", False)),
    ([decree("2026-10-01-1", [])], (None, None, False)),
])
def test_what_the_decrees_say_on_the_day(decrees, said):
    assert tuple(inforcedecrees.read(decrees, DAY)[k] for k in ("state", "date", "in_part")) == said


# --- the build, the API, the static reader and the page -----------------------------------------------------------------

def served(tmp: Path, *decrees: dict) -> tuple[Path, Api]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(origin, "SMALLEST_SHARE", 0)
        build = make_build(tmp, graph())
    path = tmp / "in_force_decrees.jsonl"
    path.write_text("".join(json.dumps(d) + "\n" for d in decrees), "utf-8")
    build.inputs.append(Input(name=inforcedecrees.INPUT, path=str(path), **LOVTIDEND, content_sha256=inforcedecrees.records_sha256(path), sha256_covers=inforcedecrees.COVERS))
    build.input_sha256[inforcedecrees.INPUT] = build.inputs[-1].content_sha256
    inforcedecrees.run(build, {"fewest_in_force_decrees": 1})
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


@pytest.fixture(scope="module")
def in_force_now(tmp_path_factory):
    return served(tmp_path_factory.mktemp("set"), decree("2026-10-01-1", ["2026-12-01"]), decree("2026-10-01-2", ["1970-01-01"], laws=(OLD,)))


@pytest.fixture(scope="module")
def ahead(tmp_path_factory):
    return served(tmp_path_factory.mktemp("ahead"), decree("2026-12-18-1", ["2027-01-01"], in_part=True))


def test_the_document_carries_the_decrees_and_the_fields_own_state_is_kept(in_force_now):
    api = in_force_now[1]
    body = get(api, f"/documents/{NEW}")
    new = body["data"]
    assert (new["in_force_state"], new["date_in_force_raw"]) == ("not_in_force", "Kongen bestemmer")
    assert {k: new["in_force_decrees"][k] for k in ("state", "date", "in_part")} == {"state": "set", "date": "2026-12-01", "in_part": False}
    assert [d["legacy_id"] for d in new["in_force_decrees"]["decrees"]] == ["FOR-2026-10-01-1"]
    # The answer names Lovtidend as a source, with its licence as it stands, and says what the decrees are.
    assert {p["input"]: p["licence_verified"] for p in body["provenance"]} == {"law_graph": True, "in_force_decrees": False} and DECREES_ARE in body["caveats"]
    # A law in force by the field gets no row, and an answer without a decree does not name the source.
    old = get(api, f"/documents/{OLD}")["data"]
    assert old["in_force_decrees"] is None and old["will_be_repealed_by"][0]["in_force_decree"]["state"] == "set"
    assert [p["input"] for p in get(api, "/documents/law:2001-01-01-1")["provenance"]] == ["law_graph"]
    assert get(api, "/build")["data"]["notes"]["in_force_decrees"]["set_in_force_by_a_decree_the_field_lacks"] == [NEW]


def test_a_citation_does_not_put_a_law_set_in_force_by_decree_last(in_force_now, ahead):
    now, later = (get(api, "/cite", q="forvaltningsloven § 28")["data"] for _, api in (in_force_now, ahead))
    assert [d["in_force_decree"] and d["in_force_decree"]["state"] for d in now["documents"]] == [None, "set"]
    assert [s["id"] for s in now["sections"]] == [OLD28, NEW28] == [s["id"] for s in later["sections"]]
    (chapter,) = get(in_force_now[1], "/cite", q="forvaltningsloven kapittel 4")["data"]["chapters"]  # a chapter carries its law's decree as a section does
    assert chapter["document_in_force_decree"] == {"state": "set", "date": "2026-12-01", "in_part": False}
    assert later["sections"][1]["document_in_force_decree"] == {"state": "ahead", "date": "2027-01-01", "in_part": True}


@needs_node
@pytest.mark.parametrize("which", ["in_force_now", "ahead"])
def test_the_static_reader_answers_as_the_api_does(which, request):
    folder, api = request.getfixturevalue(which)
    requests = [("/cite", {"q": "forvaltningsloven § 28"}), ("/cite", {"q": "forvaltningsloven kapittel 4"}), (f"/documents/{NEW}", {}), (f"/documents/{OLD}", {}), (f"/sections/{NEW28}", {}), ("/documents/law:2001-01-01-1", {})]
    answers, outside = run_reader(folder, requests)
    assert outside == [] and all(a["ok"] for a in answers), answers
    for (route, params), answer in zip(requests, answers):
        theirs = get(api, route, **params)
        mine, theirs_data = answer["body"]["data"], theirs["data"]
        if route.startswith("/sections"):  # what a section answers beside its law is compared elsewhere; the decree stands on the law
            mine, theirs_data = mine["document"], theirs_data["document"]
        assert mine == theirs_data and answer["body"]["provenance"] == theirs["provenance"], route
        assert (DECREES_ARE in answer["body"]["caveats"]) == (DECREES_ARE in theirs["caveats"]) == (len(theirs["provenance"]) > 1), route
        if not route.startswith("/documents"):  # the folder's reader has one caveat more on a document than the API, with or without decrees
            assert answer["body"]["caveats"] == theirs["caveats"] and answer["body"]["caveats_nb"] == theirs["caveats_nb"], route
    (titles, words), _ = run_reader(folder, [("/search", {"q": "forvaltningsloven", "in": "document"}), ("/search", {"q": "inhabilitet"})])
    of = {r["id"]: r["in_force_decree"] for r in get(api, "/search", q="forvaltningsloven", **{"in": "document"})["data"]}
    assert {r["id"]: r["in_force_decree"] for r in titles["body"]["data"]} == of and of[NEW]
    assert words["body"]["data"][0]["document_in_force_decree"] == of[NEW]


@needs_node
def test_a_law_a_decree_has_set_in_force_is_not_shown_as_not_in_force(in_force_now):
    api = in_force_now[1]
    new, old, cite = get(api, f"/documents/{NEW}")["data"], get(api, f"/documents/{OLD}")["data"], get(api, "/cite", q="forvaltningsloven § 28")["data"]
    note = text(view("inForceNote", new))
    assert note.startswith("Loven, eller deler av den, er satt i kraft ved forskrift fra 1.12.2026. Lovdatas felt har ikke fått med dette per 19.12.2026.")
    assert "FOR-2026-10-01-1" in note and "«I kraft fra: Kongen bestemmer»" in note and "sier hvilke deler av loven" in note
    assert "ikke i kraft" not in note and "ikke gjeldende rett" not in note
    tag = text(view("inForceTag", {"__args": [new["in_force_state"], new["in_force_next"], "law", new["in_force_decrees"]]}))
    assert tag == "Helt eller delvis satt i kraft ved forskrift fra 1.12.2026"  # the title does not say "Delt", and that is no word on the whole law
    words = text(view("citationBlock", cite))
    assert tag in words and "ikke i kraft" not in words
    repeals = text(view("repealNotes", old))
    assert "helt eller delvis satt i kraft: Forvaltningsloven (LOV-2025-06-20-81) (ved forskrift fra 1.12.2026)" in repeals and "ikke i kraft" not in repeals and "Til da" not in repeals
    repeals = text(view("repealNotes", new))   # which part is in force is not read, so neither is whether the old law is repealed
    assert "Dataene sier ikke om den bestemmelsen er satt i kraft, og den står fortsatt i Lovdatas data" in repeals and "Når loven trer i kraft" not in repeals


@needs_node
def test_a_date_ahead_from_a_decree_is_said_where_the_field_has_none(ahead):
    api = ahead[1]
    new, old = get(api, f"/documents/{NEW}")["data"], get(api, f"/documents/{OLD}")["data"]
    note = text(view("inForceNote", new))
    assert note.startswith("Loven er vedtatt, men var ikke i kraft per 19.12.2026. Deler av loven trer i kraft 1.1.2027 ved forskrift.")
    assert "Dataene har ingen dato" not in note and "Delt ikraftsetting av lov 20. juni 2025 nr. 81" in note
    assert text(view("inForceTag", {"__args": ["not_in_force", None, "law", new["in_force_decrees"]]})) == "Vedtatt, ikke i kraft før 1.1.2027"
    assert "deler av den trer i kraft 1.1.2027 ved forskrift" in text(view("repealNotes", old))


def test_the_checks_stop_a_file_that_was_cut_short_or_holds_a_decree_twice(tmp_path):
    from ogl_publish.build import BuildFailed
    with pytest.raises(BuildFailed, match="no decree is there twice"):
        served(tmp_path, decree("2026-10-01-1", ["2026-12-01"]), decree("2026-10-01-1", ["2026-12-01"]))
    assert inforcedecrees.FEWEST_DECREES > 1000
