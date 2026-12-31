"""A law that is passed and not yet in force is said to be so, in the data and on the page (issue #255).

Lovdata's pack of current laws (19 Dec 2026) holds both the forvaltningslov of 1967 and the one of 2025, whose field
"I kraft fra" says only "Kongen bestemmer". The build reads that field against the day of the pack; the API, the static
reader and the portal carry what it gives, and the new law's own words that it repeals the old one are shown on both.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from urllib.parse import urlencode

import pytest

from ogl_publish import inforce
from ogl_publish.api import CURRENT_LAW_ONLY, Api
from ogl_publish.export import export
from ogl_publish.steps import origin
from ogl_publish.store import load

from test_citation_search import links, text, view
from test_portal_reader import run_reader
from test_publish import make_build, small_graph

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")

PACK_DAY = "2026-12-19"


# The shapes of the field in the pack of 19 Dec 2026, each with the law it is from.
@pytest.mark.parametrize("raw, state, next_date", [
    ("Kongen bestemmer", "not_in_force", None),                                           # LOV-2025-06-20-81, the new forvaltningslov
    ("Ikkje i kraft", "not_in_force", None),                                              # LOV-1999-06-18-40
    ("Departementet bestemmer", "not_in_force", None),                                    # FOR-2016-09-30-1137
    ("2027-01-01", "not_in_force", "2027-01-01"),                                         # a law of 18 Dec 2026
    ("2027-01-01, Kongen bestemmer", "not_in_force", "2027-01-01"),
    ("2027-01-01, med virkning fra og med første hele premieuke i 2027", "not_in_force", "2027-01-01"),  # FOR-2026-12-04-2640
    ("1970-01-01", "in_force", None),                                                     # LOV-1967-02-10, the forvaltningslov of 1967
    ("2026-12-19", "in_force", None),                                                     # the day of the pack itself counts as in force
    ("1994-01-01 samtidig med EØS-avtalen", "in_force", None),                            # LOV-1992-11-27-109
    ("1966-05-06 med virkning fra 1963-01-01", "in_force", None),                         # a date of effect back in time is not a start
    ("2026-07-01 – 2028-07-01", "in_force", None),                                        # LOV-2026-06-12-22: the date after the dash is the end
    ("2025-07-01, 2025-08-01, 2025-09-01, 2027-03-15", "in_force_in_part", "2027-03-15"),  # LOV-2025-06-20-84
    ("2026-01-01, 2026-07-01, Kongen bestemmer", "in_force_open", None),                  # LOV-2025-06-20-105
    ("Kongen fastset, 2013-06-14,", "in_force_open", None),                               # LOV-2013-06-14-44
    ("1971-01-01, departementet bestemmer", "in_force_open", None),                       # LOV-1970-06-05-35
    ("Inntektsåret 1998", "not_read", None),                                              # LOV-1996-12-13-87
    ("Budsjettåret 2026, departementet bestemmer", "not_read", None),                     # FOR-2025-12-18-2760: a year in words may be in force
    ("Når endringer i overenskomst trer i kraft", "not_read", None),                      # LOV-2023-06-20-81
    (None, "not_read", None),                                                             # LOV-1814-05-17, the Constitution: no field
])
def test_the_field_is_read_against_the_day_of_the_pack(raw, state, next_date):
    assert inforce.read(raw, PACK_DAY) == {"state": state, "next": next_date}
    assert state in inforce.STATES


def test_no_day_gives_no_state():
    assert inforce.read("Kongen bestemmer", None) == {"state": None, "next": None}


OLD, NEW = "law:1967-02-10-0", "law:2025-06-20-81"
OLD28, NEW28, NEW99 = "section:1967-02-10-0:kapittel-6-paragraf-1", "section:2025-06-20-81:kapittel-4-paragraf-4", "section:2025-06-20-81:kapittel-14-paragraf-1"


def graph(swap: bool = False) -> dict:
    """The two forvaltningslover as the pack of 19 Dec 2026 has them, with the new law's § 99 saying the old one is repealed."""
    out = small_graph()
    out["meta"]["pack_dates"] = {"laws": PACK_DAY + "T02:31:33Z", "regulations": PACK_DAY + "T02:31:47Z"}
    old_raw, new_raw = ("Kongen bestemmer", "1970-01-01") if swap else ("1970-01-01", "Kongen bestemmer")
    out["nodes"] += [
        {"id": OLD, "type": "law", "title": "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "short_title": "Forvaltningsloven – fvl",
         "eli": "https://lovdata.no/eli/lov/1967/02/10/0", "lov_id": "1967-02-10-0", "date_in_force_raw": old_raw, "valid_from": None},
        {"id": NEW, "type": "law", "title": "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)", "short_title": "Forvaltningsloven",
         "eli": "https://lovdata.no/eli/lov/2025/06/20/81", "lov_id": "2025-06-20-81", "date_in_force_raw": new_raw, "valid_from": None},
        {"id": "chapter:1967-02-10-0:kapittel-6", "type": "chapter", "law_id": OLD, "number": "VI", "title": "Om klage og omgjøring"},
        {"id": "chapter:2025-06-20-81:kapittel-4", "type": "chapter", "law_id": NEW, "number": "4", "title": "Habilitet"},
        {"id": "chapter:2025-06-20-81:kapittel-14", "type": "chapter", "law_id": NEW, "number": "14", "title": "Avsluttende bestemmelser"},
        {"id": OLD28, "type": "section", "law_id": OLD, "chapter_id": "chapter:1967-02-10-0:kapittel-6", "number": "28",
         "title": "(vedtak som kan påklages, klageinstans).", "status": "in_force"},
        {"id": NEW28, "type": "section", "law_id": NEW, "chapter_id": "chapter:2025-06-20-81:kapittel-4", "number": "28",
         "title": "Behandling av saken til tross for inhabilitet", "status": "in_force"},
        {"id": NEW99, "type": "section", "law_id": NEW, "chapter_id": "chapter:2025-06-20-81:kapittel-14", "number": "99", "title": "Ikrafttredelse", "status": "in_force"},
        {"id": f"paragraph:{NEW99}:2", "type": "paragraph", "section_id": NEW99, "ordinal": 2,
         "text": "Fra den tiden loven trer i kraft, oppheves lov 10. februar 1967 om behandlingsmåten i forvaltningssaker."},
    ]
    out["edges"].append({"id": "edge:OPPHEVER:1", "type": "OPPHEVER", "from": NEW99, "to": OLD, "evidence": "oppheves"})
    return out


def written(tmp: Path, graph: dict) -> Path:
    # The tests' Lovtidend rows are for the law of test_publish; the bound on how many laws of 2001 on have one is for the packs whole.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(origin, "SMALLEST_SHARE", 0)
        return make_build(tmp, graph).write(tmp / "builds")


@pytest.fixture(scope="module")
def both(tmp_path_factory) -> tuple[Path, Api]:
    tmp = tmp_path_factory.mktemp("inforce")
    database = load(written(tmp, graph()), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


def get(api: Api, route: str, **params) -> dict:
    status, body = api.answer("GET", "/v1" + route, urlencode(params))
    assert status == 200, (route, body)
    return body


def test_the_document_rows_say_which_forvaltningslov_is_in_force(both):
    api = both[1]
    new, old = get(api, f"/documents/{NEW}")["data"], get(api, f"/documents/{OLD}")["data"]
    assert (new["date_in_force_raw"], new["in_force_as_of"], new["in_force_state"], new["in_force_next"]) == ("Kongen bestemmer", PACK_DAY, "not_in_force", None)
    assert (old["date_in_force_raw"], old["in_force_state"]) == ("1970-01-01", "in_force")
    assert new["will_repeal"] == [{"id": OLD, "title": "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "short_title": "Forvaltningsloven – fvl"}]
    assert old["will_be_repealed_by"] == [{"id": NEW, "title": "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)",
                                           "short_title": "Forvaltningsloven", "in_force_next": None}]
    assert old["will_repeal"] is None and new["will_be_repealed_by"] is None
    # A section of the law not in force carries its law's state, as the section page shows it.
    assert get(api, f"/sections/{NEW28}")["data"]["document"]["in_force_state"] == "not_in_force"
    notes = get(api, "/build")["data"]["notes"]["law_graph"]
    assert notes["not_in_force"] == [NEW] and notes["in_force_states"]["law"]["not_in_force"] == 1


def test_only_a_law_not_in_force_is_said_to_repeal_another(tmp_path):
    # With the dates swapped the act of 2025 is in force, and its reference to the old act is not news of a law to come:
    # nothing is set on either.
    rows = {r["id"]: r for r in make_build(tmp_path, graph(swap=True)).rows("document")}
    assert rows[OLD]["in_force_state"] == "not_in_force" and rows[NEW]["in_force_state"] == "in_force"
    assert all(r["will_repeal"] is None and r["will_be_repealed_by"] is None for r in rows.values())


def test_a_citation_puts_the_law_in_force_first_and_says_the_other_is_not(both, tmp_path):
    body = get(both[1], "/cite", q="forvaltningsloven § 28")
    assert [s["id"] for s in body["data"]["sections"]] == [OLD28, NEW28]
    assert [(d["id"], d["in_force_state"]) for d in body["data"]["documents"]] == [(OLD, "in_force"), (NEW, "not_in_force")]
    assert [s["document_in_force_state"] for s in body["data"]["sections"]] == ["in_force", "not_in_force"]
    # The order is by state before id: with the two dates swapped, the act of 2025 is the one in force and comes first.
    swapped = Api(load(written(tmp_path, graph(swap=True)), tmp_path / "served"))
    assert [d["id"] for d in get(swapped, "/cite", q="forvaltningsloven § 28")["data"]["documents"]] == [NEW, OLD]


def test_search_rows_carry_the_state_and_the_caveat_no_longer_says_every_law_is_in_force(both):
    api = both[1]
    titles = get(api, "/search", q="forvaltningsloven", **{"in": "document"})["data"]
    assert {r["id"]: r["in_force_state"] for r in titles} == {OLD: "in_force", NEW: "not_in_force"}
    sections = get(api, "/search", q="inhabilitet")["data"]
    assert [(r["id"], r["document_in_force_state"]) for r in sections] == [(NEW28, "not_in_force")]
    assert "Only laws and central regulations in force are covered" not in CURRENT_LAW_ONLY and "not yet in force" in CURRENT_LAW_ONLY


@needs_node
def test_the_static_reader_answers_as_the_api_does(both):
    folder, api = both
    requests = [("/cite", {"q": "forvaltningsloven § 28"}), ("/cite", {"q": "fvl § 28"}), ("/search", {"q": "forvaltningsloven", "in": "document"}),
                (f"/documents/{NEW}", {}), (f"/sections/{OLD28}", {})]
    answers, outside = run_reader(folder, requests)
    assert outside == [] and all(a["ok"] for a in answers), answers
    assert answers[0]["body"]["data"] == get(api, "/cite", q="forvaltningsloven § 28")["data"]
    assert answers[1]["body"]["data"] == get(api, "/cite", q="fvl § 28")["data"]
    assert [(r["id"], r["in_force_state"]) for r in answers[2]["body"]["data"]] == [(r["id"], r["in_force_state"]) for r in
                                                                                    get(api, "/search", q="forvaltningsloven", **{"in": "document"})["data"]]
    assert answers[3]["body"]["data"]["in_force_state"] == "not_in_force" and answers[3]["body"]["data"]["will_repeal"][0]["id"] == OLD
    assert answers[4]["body"]["data"]["document"]["will_be_repealed_by"][0]["id"] == NEW
    (brief,), _ = run_reader(folder, [(f"/documents/{NEW}", {"brief": 1})])
    assert (brief["body"]["data"]["in_force_state"], brief["body"]["data"]["in_force_next"]) == ("not_in_force", None)


@needs_node
def test_the_page_says_the_new_law_is_passed_and_not_in_force(both):
    api = both[1]
    new = get(api, f"/documents/{NEW}")["data"]
    note = text(view("inForceNote", new))
    assert note.startswith("Loven er vedtatt, men var ikke i kraft per 19.12.2026.")
    assert "Dataene har ingen dato for når loven trer i kraft." in note and "«I kraft fra: Kongen bestemmer»" in note
    assert "ikke gjeldende rett" in note
    repeals = view("repealNotes", new)
    assert "Når loven trer i kraft, opphever den etter sin egen tekst" in text(repeals)
    assert links(repeals) == [("#document/" + OLD.replace(":", "%3A"), "Forvaltningsloven (LOV-1967-02-10)")]


@needs_node
def test_the_old_law_says_a_new_one_is_passed_and_that_it_is_the_one_in_force(both):
    old = get(both[1], f"/documents/{OLD}")["data"]
    page = view("repealNotes", old)
    assert "En ny lov som etter sin egen tekst opphever denne, er vedtatt, men ikke i kraft" in text(page)
    assert "Til da er det denne loven som er i kraft, ifølge Lovdatas data per 19.12.2026." in text(page)
    assert links(page) == [("#document/" + NEW.replace(":", "%3A"), "Forvaltningsloven (LOV-2025-06-20-81)")]
    assert "opphevet" not in text(page).replace("opphever", "")   # the old law is never called repealed
    assert text(view("inForceNote", old)) == "Lovdata oppgir «I kraft fra: 1970-01-01»."   # a law in force gets the field alone, no warning


@needs_node
def test_a_citation_marks_the_law_not_in_force_and_says_which_is(both):
    page = view("citationBlock", get(both[1], "/cite", q="forvaltningsloven § 28")["data"])
    words = text(page)
    assert "Vedtatt, ikke i kraft" in words and words.index("LOV-1967-02-10") < words.index("Vedtatt, ikke i kraft")
    assert "Av dokumentene med dette navnet er LOV-2025-06-20-81 vedtatt, men ikke i kraft ifølge Lovdatas data. Treffet i det som er i kraft, står først." in words
    assert [href for href, _ in links(page)] == ["#section/" + OLD28.replace(":", "%3A"), "#section/" + NEW28.replace(":", "%3A")]


@needs_node
@pytest.mark.parametrize("q", ["forvaltningsloven kapittel 4", "forvaltningsloven § 99"])
def test_a_citation_does_not_say_the_hit_in_force_stands_first_when_no_hit_is_in_force(both, q):
    # Issue #349: the act of 1967 has Roman chapter numbers and no § 99, so every hit is in the act of 2025, which is not in force.
    cite = get(both[1], "/cite", q=q)["data"]
    hits = cite["sections"] + cite.get("chapters", [])
    assert hits and {row["document_id"] for row in hits} == {NEW} and len(cite["documents"]) == 2
    words = text(view("citationBlock", cite))
    assert "Av dokumentene med dette navnet er LOV-2025-06-20-81 vedtatt, men ikke i kraft ifølge Lovdatas data." in words   # still true, and still said
    assert "står først" not in words


@needs_node
def test_a_dated_and_a_partial_state_are_said_with_their_dates():
    regulation = {"kind": "forskrift", "date_in_force_raw": "2027-01-01, 2027-08-01", "in_force_as_of": PACK_DAY, "in_force_state": "not_in_force",
                  "in_force_next": "2027-01-01"}   # FOR-2026-10-26-2162, the new fagskoleforskrift
    assert text(view("inForceNote", regulation)).startswith("Forskriften er fastsatt, men var ikke i kraft per 19.12.2026. Forskriften trer i kraft 1.1.2027.")
    part = {"kind": "law", "date_in_force_raw": "2025-07-01, 2025-08-01, 2025-09-01, 2027-03-15", "in_force_as_of": PACK_DAY, "in_force_state": "in_force_in_part",
            "in_force_next": "2027-03-15"}   # LOV-2025-06-20-84
    words = text(view("inForceNote", part))
    assert words.startswith("Bare deler av loven var i kraft per 19.12.2026. Neste del trer i kraft 15.3.2027.") and "sier ikke hvilke paragrafer" in words
    tag = text(view("inForceTag", {"__args": ["not_in_force", "2027-01-01", "law"]}))
    assert tag == "Vedtatt, ikke i kraft før 1.1.2027"


def test_the_views_show_the_state_where_a_law_is_read():
    src = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
    explorer, front = (src / "explorer.js").read_text("utf-8"), (src / "front.js").read_text("utf-8")
    assert "inForceNote(d), repealNotes(d)" in explorer                                  # the document's page
    assert 'includes(d.in_force_state) ? inForceNote(d) : null, d.will_be_repealed_by ? repealNotes(d)' in explorer   # the section's page
    assert front.count("inForceTag(") >= 3                                               # citation, section hits, title hits
