"""The reader of duties to report, document and keep a register, its table and its routes (issue #235). No packs, no network.

The sentences in ``READ`` and ``NOT_READ`` are from sections of current law and regulations, some cut short (Lovdata, NLOD 2.0).
The law in the graph is invented.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
import test_publish
from test_portal_reader import NODE, run_reader
from test_publish import DUTY, make_build, small_graph

from ogl_ontology.duties import duty_statements
from ogl_ontology.reporting import asked_for
from ogl_publish import api as api_module
from ogl_publish.api import Api
from ogl_publish.build import Build, BuildFailed
from ogl_publish.export import export
from ogl_publish.steps import reporting
from ogl_publish.store import load

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "core/ontology/lab"))
from labelled_counts import counts_in  # noqa: E402
import run_reporting_test  # noqa: E402
from run_reporting_test import MARKED, UNMARKED, figures, scaled_up  # noqa: E402

S1, S2 = "section:2001-01-01-1:paragraf-1", "section:2001-01-01-1:paragraf-2"

READ = [
    ("Husbanken", "Kommunene skal hvert år rapportere til Husbanken om hvordan boligene er blitt brukt.", [("report", "state", "Husbanken")]),
    ("present tense", "Fylkeskommunen rapporterer årlig til Utdanningsdirektoratet.", [("report", "state", "Utdanningsdirektoratet")]),
    ("kommuneloven § 25-2", "Kommunedirektøren skal rapportere til kommunestyret og fylkestinget om internkontroll minst én gang i året.", [("report", "own_council", "kommunestyret")]),
    ("a noun after sørge for", "Kommunen skal etter nærmere retningslinjer fra Miljødirektoratet sørge for rapportering av data til databasen Grunnforurensning.", [("report", "state", "Miljødirektoratet")]),
    ("a report that is made", "Kommunen skal utarbeide en årlig rapport over tilsynsvirksomheten.", [("report", None, None)]),
    ("a notice to the state", "Kommunen skal uten ugrunnet opphold melde kommunestyrets vedtak om fastsettelse av forskrift om overnattingsavgift etter § 2-1 til departementet.", [("report", "state", "departementet")]),
    ("brannvesenforskriften", "Kommunen skal dokumentere at kravene i forskriften er oppfylt.", [("document", None, None)]),
    ("selvkostforskriften § 9", "Kommunen eller fylkeskommunen skal ha dokumentasjon av hvordan beregningen av samlet selvkost er gjort.", [("document", None, None)]),
    ("eierseksjonsloven § 13", "Kommunen skal føre seksjonene inn i matrikkelen straks seksjoneringsvedtaket foreligger.", [("register", "state", "matrikkelen")]),
    ("integreringsloven § 43", "Kommunen har plikt til å registrere personopplysninger om personer i kommunen som omfattes av loven.", [("register", None, None)]),
]
NOT_READ = [
    ("telling a party", "Barnevernstjenesten skal orientere fosterforeldrene om at slike opplysninger er gitt og til hvem."),
    ("the state body is not the one told", "Kommuner og fylkeskommuner skal orientere avtaleparten om at vedtak om lån skal godkjennes av departementet."),
    ("sending on an application", "Fylkeskommunen skal, etter å ha kontrollert at søknaden er komplett etter § 13 , sende søknaden til Fiskeridirektoratet."),
    ("not", "Kommunen skal ikke matrikkelføre arealoverføringen dersom overdragelsen rammes av delingsforbudet."),
    ("another's report", "Kommunen skal bruke de private barnehagenes rapportering fra året før tilskuddsåret i utregningen av tilskuddet."),
    ("access to a register", "Kommunen skal også ha tilgang til opplysningene i registeret i forbindelse med utredning."),
    ("a condition", "Søknaden skal gi de opplysninger som er nødvendige for at kommunen skal kunne registrere tiltaket."),
    ("reporting by others", "Fylkeskommunen skal også fastsette frister for gjennomføring og rapportering i vedtaket."),
]


def read(sentence: str) -> list[dict]:
    return [a for s in duty_statements(sentence) for a in asked_for(s["sentence"], s["words"], s["form"])]


@pytest.mark.parametrize("where, sentence, expected", READ, ids=[r[0] for r in READ])
def test_sentences_of_current_law_that_are_read(where: str, sentence: str, expected: list):
    assert [(a["asks_for"], a["recipient"], a["recipient_as_written"]) for a in read(sentence)] == expected


@pytest.mark.parametrize("where, sentence", NOT_READ, ids=[r[0] for r in NOT_READ])
def test_sentences_of_current_law_that_are_not_read(where: str, sentence: str):
    assert duty_statements(sentence), "the duty reader must mark the sentence, or this shows nothing"
    assert read(sentence) == []


# --- the table and the routes --------------------------------------------------------------------------------

REPORT = "Kommunen skal rapportere til departementet og dokumentere arbeidet."


@pytest.fixture
def built(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Build:
    marked = [{**s, "paragraph": 1} for s in duty_statements(REPORT)]
    monkeypatch.setitem(DUTY, "statements", DUTY["statements"] + marked)
    return make_build(tmp_path, small_graph())


def test_a_section_has_one_row_with_all_it_asks_for(built: Build):
    row = next(r for r in built.rows("reporting_duty") if r["document_id"].startswith("law:"))
    assert (row["section_id"], row["asks_for"], row["recipients"], row["review_status"]) == (S2, ["report", "document"], ["state"], "unreviewed")
    assert [s["asked_with"] for s in row["statements"]] == ["rapportere", "dokumentere"] and {s["sentence"] for s in row["statements"]} == {REPORT}
    assert built.notes["reporting"]["asks_for"] == {"report": 1, "document": 1, "register": 1} and built.notes["reporting"]["reviewed"] == 0


@pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")
def test_the_routes_and_the_static_reader_give_the_same_and_say_what_was_measured(built: Build, tmp_path: Path):
    database = load(built.write(tmp_path / "builds"), tmp_path / "served")
    api = Api(database)
    export(database, tmp_path / "dist", ROOT / "site/portal")
    asked = [("/reporting-duties", {"limit": 200}), ("/reporting-duties", {"asks_for": "document"}), ("/reporting-duties", {"asks_for": "register"}),
             ("/reporting-duties", {"recipient": "state", "kind": "law"}), ("/reporting-duties", {"kind": "forskrift"}),
             (f"/sections/{S2}/reporting-duties", {}), (f"/sections/{S1}/reporting-duties", {})]
    answers, _ = run_reader(tmp_path / "dist", asked)
    found = []
    for (route, params), answer in zip(asked, answers):
        status, theirs = api.answer("GET", "/v1" + route, "&".join(f"{k}={v}" for k, v in params.items()))
        assert status == 200 and answer["ok"], (route, answer, theirs)
        assert all(answer["body"].get(k) == theirs.get(k) for k in ("data", "page", "caveats", "caveats_nb", "provenance", "statements")), (route, params)
        assert api_module.REPORTING_MEASURED in theirs["caveats"] and "Ingen rad er validert" in theirs["caveats_nb"][0]
        assert theirs["statements"]["review_status"] == "unreviewed"
        found.append(len(theirs["data"]))
    assert found == [2, 1, 1, 1, 1, 1, 0]   # the tests' regulation has a section that asks for a register
    assert api.answer("GET", "/v1/reporting-duties", "recipient=ssb")[0] == 400


def test_a_build_from_a_version_that_was_not_measured_is_stopped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setitem(DUTY, "statements", [{**s, "paragraph": 1} for s in duty_statements(REPORT)])
    monkeypatch.setattr(reporting, "MEASURED_VERSION", 2)
    with pytest.raises(BuildFailed, match="the version of the reader that was measured"):
        make_build(tmp_path, small_graph()).write(tmp_path / "builds")


def test_a_build_with_too_few_rows_is_stopped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    assert test_publish.reporting is reporting
    monkeypatch.setattr(reporting, "FEWEST_ROWS", 60)
    with pytest.raises(BuildFailed, match="1 rows; at least 60"):
        make_build(tmp_path, small_graph()).write(tmp_path / "builds")


# --- what is said of the reader is what was counted ----------------------------------------------------------

def test_what_the_api_says_was_measured_is_what_the_labels_say():
    folder = ROOT / "core/ontology/lab/reporting_test"
    sample, one, two = (json.loads((folder / name).read_text("utf-8")) for name in ("sample.json", "labels_builder.json", "labels.json"))
    yes = lambda labels, *groups: sum(bool(labels[s]["asks_for"]) for g in groups for s in sample[g])  # noqa: E731
    english, norwegian = api_module.REPORTING_MEASURED, api_module.NORWEGIAN[api_module.REPORTING_MEASURED]
    drawn = sum(len(sample[g]) for g in MARKED)
    assert drawn == sum(sample["_pool"][g] for g in MARKED) == 52                                       # every marked section in that half was read
    for said, all_marked, right, lacks in ((english, "All 52 marked", "51 and 52 ask", "13 and 17 ask"), (norwegian, "Alle de 52 merkede", "51 og 52 ber", "ber 13 og 17")):
        assert all_marked in said and right in said and lacks in said
    assert (yes(one, *MARKED), yes(two, *MARKED)) == (51, 52)
    assert (yes(one, "duty_not_marked"), yes(two, "duty_not_marked"), yes(one, "no_duty_marked"), yes(two, "no_duty_marked")) == (13, 17, 0, 0)
    lacks = [scaled_up(sample, labels, UNMARKED) for labels in (one, two)]                              # the range goes below 52, so "at least" would be too strong
    assert [round(l["estimate"]) for l in lacks] == [56, 73] and round(min(l["low"] for l in lacks)) == 35 < drawn and round(max(l["high"] for l in lacks)) == 196
    assert "about 56 or 73 sections" in english and "about 35 to 196" in english and "or more" in english and "at least" not in english
    assert "omtrent 56 eller 73" in norwegian and "omtrent 35 til 196" in norwegian and "eller flere" in norwegian and "minst" not in norwegian
    assert "the writer says" in english and "sier at reglene" in norwegian                               # its own account, and said to be

    newest = counts_in(folder / "counts.json")[-1]
    assert newest["method_version"] == reporting.MEASURED_VERSION and f"version {reporting.MEASURED_VERSION}" in api_module.REPORTING_SUGGESTED["method"]


def test_a_mark_of_the_wrong_kind_is_counted_as_wrong():
    sample = {"report": ["a"], "document_or_register": ["b"], "_pool": {}}
    marked = {"a": {"asks_for": ["report"], "recipients": ["state"]}, "b": {"asks_for": ["register"], "recipients": []}}
    labels = {"a": {"asks_for": ["report"], "recipients": []}, "b": {"asks_for": ["document"], "recipients": []}}
    kinds = figures(sample, labels, marked)["kinds"]
    assert kinds["report"] == {"marked": 1, "right": 1} and kinds["register"] == {"marked": 1, "right": 0} and kinds["recipient_state"] == {"marked": 1, "right": 0}


def test_the_draw_does_not_print_which_group_a_section_is_in(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture):
    text = {"law": {"title": "Lov om prøving"}, "section": {"number": "1", "title": "Prøving"}, "paragraphs": [(1, "", "Kommunen skal føre register.")]}
    ids = [f"section:2001-01-01-1:paragraf-{n}" for n in range(1, 41)]
    monkeypatch.setattr(run_reporting_test, "reporting_duties", lambda nodes: {"records": [], "duties": [{"section": s} for s in ids[:20]], "sections": dict.fromkeys(ids, text)})
    (tmp_path / "graph.json").write_text('{"nodes": []}', "utf-8")
    assert run_reporting_test.main(["draw", str(tmp_path / "graph.json"), "--out", str(tmp_path / "out")]) == 0
    printed = capsys.readouterr().out
    assert "section:" not in printed and json.loads(printed)["drawn"]["duty_not_marked"] > 0
    assert len((tmp_path / "out/reporting_sample.jsonl").read_text("utf-8").splitlines()) == sum(json.loads(printed)["drawn"].values())
