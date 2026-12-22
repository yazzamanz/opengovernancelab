"""The reader of state supervision and sanctions a kommune can meet, its table and its routes (issue #234). No packs, no network.

The sentences in ``READ`` and ``NOT_READ`` are from sections of current law, some cut short (Lovdata, NLOD 2.0). The law in the graph is invented.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from test_portal_reader import NODE, run_reader
from test_publish import make_build, small_graph

from ogl_ontology.supervision import statements
from ogl_publish import api as api_module
from ogl_publish.api import Api
from ogl_publish.build import Build, BuildFailed
from ogl_publish.export import export
from ogl_publish.steps import supervision
from ogl_publish.store import load

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "core/ontology/lab"))
from run_supervision_test import GENERAL, UNMARKED, figures, scaled_up  # noqa: E402

LAW = "law:2001-01-01-1"
S1, S2, S3, S4 = (f"section:2001-01-01-1:paragraf-{n}" for n in (1, 2, 3, 4))

READ = [
    ("krisesenterlova § 9", "Statsforvaltaren skal føre tilsyn med at kommunen oppfyller pliktene pålagde etter §§ 2 , 3 og 4 .", [("supervision", "kommune", "supervises")]),
    ("brannloven § 31a", "Departementet bestemmer hvem som skal føre tilsyn med kommunenes gjennomføring av plikter pålagt etter §§ 9 til 16 .", [("supervision", "kommune", "appoints")]),
    ("matrikkellova § 28", "Reglane i kommunelova kapittel 30 gjeld for tilsyn med kommunane.", [("supervision", "kommune", "chapter_30")]),
    ("aml § 18-1", "(1) Arbeidstilsynet fører tilsyn med at bestemmelsene i og i medhold av denne lov blir overholdt.", [("supervision", "law", "supervises")]),
    ("popplyl § 20", "Datatilsynet er tilsynsmyndighet etter personvernforordningen artikkel 51 .", [("supervision", "law", "is_authority")]),
    ("produktkontrolloven § 8", "Kongen bestemmer hvem som skal føre tilsyn med gjennomføringen av denne lov.", [("supervision", "law", "appoints")]),
    ("bvl § 17-6", "Dersom en kommune ikke overholder fristen, kan statsforvalteren ilegge kommunen mulkt.", [("sanction", "kommune", "fine")]),
    ("kommuneloven § 30-4", "Statsforvalteren kan gi pålegg til kommunen eller fylkeskommunen om å rette forhold som er i strid med loven.", [("sanction", "kommune", "order")]),
    ("aml § 18-10", "(1) Arbeidstilsynet kan ilegge en virksomhet overtredelsesgebyr dersom noen har overtrådt bestemmelser.", [("sanction", "law", "penalty")]),
]
NOT_READ = [
    ("barnehageloven § 53", "Kommunen fører tilsyn med at barnehagene drives i samsvar med denne loven med forskrifter."),        # the kommune's own task
    ("barnehageloven § 55", "Statsforvalteren kan i særlige tilfeller føre tilsyn med at barnehagene drives i samsvar med denne loven."),   # over others
    ("AIF-loven § 9-1, cut short", "Finanstilsynet fører tilsyn med overholdelse av denne lovs bestemmelser."),                                       # firms only
    ("matrikkellova § 48", "Kommunen eller sentral matrikkelstyresmakt kan gjere vedtak om å påleggje tvangsmulkt for å få gjennomført vedtak."),
    ("vass- og avløpsanleggslova § 16", "For å sikre at føresegnene blir følgde, kan kommunen gjere vedtak om tvangsmulkt til kommunen."),   # given by the kommune
    ("kommuneloven § 30-7", "Før det vedtas pålegg om retting med vesentlige virkninger for kommunen, skal tilsynsmyndigheten ha dialog med kommunen."),
    ("popplyl § 28", "Adgangen til å ilegge overtredelsesgebyr foreldes fem år etter overtredelsen er opphørt."),
]


@pytest.mark.parametrize("where, sentence, expected", READ, ids=[r[0] for r in READ])
def test_sentences_of_current_law_that_are_read(where: str, sentence: str, expected: list):
    assert [(s["power"], s["over"], s["form"]) for s in statements(sentence)] == expected


@pytest.mark.parametrize("where, sentence", NOT_READ, ids=[r[0] for r in NOT_READ])
def test_sentences_of_current_law_that_are_not_read(where: str, sentence: str):
    assert statements(sentence) == []


# --- the table and the routes --------------------------------------------------------------------------------

def graph() -> dict:
    made = small_graph()
    next(n for n in made["nodes"] if n["id"] == LAW)["dokid"] = "NL/lov/2001-01-01-1"
    texts = {S3: "Statsforvalteren skal føre tilsyn med at kommunen oppfyller plikter etter § 2 . Reglene i kommuneloven kapittel 30 gjelder for tilsynet.",
             S4: "Tilsynsmyndigheten kan ilegge en virksomhet tvangsmulkt."}
    for number, (section, text) in enumerate(texts.items(), 3):
        made["nodes"] += [{"id": section, "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": str(number), "title": "Tilsyn", "status": "in_force"},
                          {"id": f"paragraph:{section}:1", "type": "paragraph", "section_id": section, "ordinal": 1, "text": text}]
    made["edges"].append({"from": S3, "to": S2, "type": "HENVISER_TIL"})
    return made


@pytest.fixture
def built(tmp_path: Path) -> Build:
    return make_build(tmp_path, graph())


def test_a_supervision_is_set_beside_the_duties_its_section_refers_to(built: Build):
    rows = {r["section_id"]: r for r in built.rows("supervision_power")}
    assert set(rows) == {S3, S4}
    assert (rows[S3]["duty_kind"], rows[S3]["chapter_30_applies"], rows[S3]["duty_sections_referred_to"], rows[S3]["duty_candidates_in_law"]) == ("kommuneplikt", True, [S2], 1)
    assert (rows[S4]["power"], rows[S4]["duty_kind"], rows[S4]["duty_sections_referred_to"]) == ("sanction", "aktorplikt", None)
    assert all(r["review_status"] == "unreviewed" for r in rows.values()) and built.notes["supervision"]["reviewed"] == 0


@pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")
def test_the_routes_and_the_static_reader_give_the_same_and_say_what_was_measured(built: Build, tmp_path: Path):
    database = load(built.write(tmp_path / "builds"), tmp_path / "served")
    api = Api(database)
    export(database, tmp_path / "dist", ROOT / "site/portal")
    asked = [("/supervision-powers", {"limit": 200}), ("/supervision-powers", {"over": "kommune"}), ("/supervision-powers", {"power": "sanction"}),
             ("/supervision-powers", {"limit": 1, "after": "1"}), (f"/sections/{S3}/supervision-powers", {}), (f"/sections/{S1}/supervision-powers", {})]
    answers, _ = run_reader(tmp_path / "dist", asked)
    found = []
    for (route, params), answer in zip(asked, answers):
        status, theirs = api.answer("GET", "/v1" + route, "&".join(f"{k}={v}" for k, v in params.items()))
        assert status == 200 and answer["ok"], (route, answer, theirs)
        assert all(answer["body"].get(k) == theirs.get(k) for k in ("data", "page", "caveats", "caveats_nb", "provenance", "statements")), (route, params)
        assert api_module.SUPERVISION_MEASURED in theirs["caveats"] and "Ingen rad er validert" in theirs["caveats_nb"][0]
        assert theirs["statements"]["review_status"] == "unreviewed"
        found.append([r["section_id"] for r in theirs["data"]])
    assert found == [[S3, S4], [S3], [S4], [S4], [S3], []]
    assert api.answer("GET", "/v1/supervision-powers", "over=stat")[0] == 400


@pytest.mark.parametrize("change, check", [
    ({"review_status": "approved"}, "every row is unreviewed"),
    ({"method_version": 2}, "the version of the reader that was measured"),
    ({"duty_kind": "aktorplikt"}, "the kind of duty follows"),
    ({"law": "law:1999-01-01-1"}, "every row is a section of this build"),
    ({"statements": []}, "every row has a marked sentence"),
])
def test_a_row_that_is_not_an_unreviewed_candidate_from_the_measured_reader_stops_the_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: dict, check: str):
    real = supervision.supervision_powers
    monkeypatch.setattr(supervision, "supervision_powers", lambda nodes: {"records": [{**r, **change} for r in real(nodes)["records"] if r["over"] == "kommune"]})
    build = make_build(tmp_path, graph())
    assert any(check in c["check"] for c in build.checks if not c["passed"])
    with pytest.raises(BuildFailed):
        build.write(tmp_path / "builds")


def test_a_build_where_the_reader_was_not_run_on_the_laws_whole_is_stopped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(supervision, "FEWEST_OVER_A_KOMMUNE", 15)
    with pytest.raises(BuildFailed, match="1 over a kommune; at least 15"):
        make_build(tmp_path, graph()).write(tmp_path / "builds")


# --- what is said of the reader is what was counted ----------------------------------------------------------

def test_what_the_api_says_was_measured_is_what_the_labels_say():
    folder = ROOT / "core/ontology/lab/supervision_test"
    sample, one, two = (json.loads((folder / name).read_text("utf-8")) for name in ("sample.json", "labels_builder.json", "labels.json"))
    a, b, said = figures(sample, one), figures(sample, two), api_module.SUPERVISION_MEASURED
    can = lambda f, *groups: sum(f[g]["read"] - f[g]["neither"] for g in groups)  # noqa: E731
    assert a["over_a_kommune"]["kommuneplikt"] == b["over_a_kommune"]["kommuneplikt"] == a["over_a_kommune"]["read"] == 26 and "all 26 sections" in said
    assert f"{can(a, 'law_supervision')} and {can(b, 'law_supervision')} give a power" in said and f"{can(a, 'law_sanction')} and {can(b, 'law_sanction')}; the rest" in said
    assert can(a, *UNMARKED) == can(b, *UNMARKED) == 7 and "both found 7 that" in said and sum(f[g]["kommuneplikt"] for f in (a, b) for g in UNMARKED) == 0
    assert "a duty a kommune may have" in api_module.SUPERVISION_IS and "en plikt en kommune kan ha" in api_module.NORWEGIAN[api_module.SUPERVISION_IS]
    for labels in (one, two):                                                                            # the order of size, scaled up by the pools
        missing, low, high = scaled_up(sample, labels, UNMARKED)
        held, _, _ = scaled_up(sample, labels, GENERAL)
        assert (round(missing, -2), round(low, -1), round(high, -1)) == (300, 130, 720) and 80 < held < 100 < missing
    assert "some 300 such sections" in said and "about 130 to 720" in said and "hold about 90" in said
    counts = json.loads((folder / "counts.json").read_text("utf-8"))["counts"][-1]
    assert counts["method_version"] == supervision.MEASURED_VERSION and f"version {supervision.MEASURED_VERSION}" in api_module.SUPERVISION_SUGGESTED["method"]
