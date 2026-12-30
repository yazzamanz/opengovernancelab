"""Life events (the owner, 29 December 2026): the lines in the drafts, SSB's counts, the tables, all an event reaches, the route and the file. No network."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pytest
from test_portal_reader import NODE, run_reader
from test_publish import TIES, TYPE, get, make_build

from ogl_publish.api import LIFE_EVENTS_ARE, NORWEGIAN, NORWEGIAN_SHORT, Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.steps import lifeevents, modeltext, prototypes
from ogl_publish.store import load

ROOT = Path(__file__).parents[1]
COMMITTED = [json.loads(line) for line in (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines() if '"life_event' in line or '"simplification_proposal"' in line]
MARKS = {"written_on": "2026-12-29", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed"}
EVENT = {"id": "life-event-prove", "kind": "life_event", **MARKS, "label_nb": "Noe skjer", "short_nb": "Skjer", "typical_age": 40, "needs_nb": ["Ro", "Tid", "Hjelp"], "question_nb": "Kan det bli enklere?",
         "priority_list": None, "count": "prove", "count_words": "mennesker det skjer med"}
SERVICE = {"id": "life-event-service-prove-1", "kind": "life_event_service", **MARKS, "life_event": "life_event:prove", "service_type": TYPE, "asks": "application", "instead_of_group": None,
           "information": ["health"], "usual": True}
PROPOSAL = {"id": "simplification-proposal-prove", "kind": "simplification_proposal", **MARKS, "life_event": "life_event:prove", "label_nb": "Én melding", "what_nb": "Meldingen går videre av seg selv.",
            "questions": [{"question_nb": "Vil du?", "answers": [{"answer_nb": "Ja", "service_types": [TYPE]}, {"answer_nb": "Nei", "service_types": []}]}], "prototypes": [{"title_nb": "Én melding", "stage": "outline"}]}
DEMO = {"id": "service-prototype-prove", "kind": "service_prototype", "service_type": TYPE, "path": "demo/prove/", "title_nb": "Prøvetjenesten", "first_built_on": "2026-12-22", "built_from": "build_basis",
        "first_run": {"passed": 9, "of": 10, "gaps": 2}, "now": {"passed": 10, "of": 10, "on": "2026-12-24"}, "gaps_nb": [], "open_nb": [], **MARKS}


def record(count: int | None) -> dict:
    return {"type": "life_event_count", "id": "ssb:life-event-count:prove", "table": "00000", "contents_code": "X", "contents_label": "Personer", "year": "2025", "parts": 1, "count": count, "mark": None,
            "provenance": {"source_url": "https://data.ssb.no/x", "table_updated": "2026-01-01", "retrieved_at": "2026-12-29T00:00:00Z"}}


def built(tmp_path: Path, *lines: dict, count: int | None = 1200, more: tuple[dict, ...] = ()):
    build = make_build(tmp_path, drafts=[*TIES, *lines])
    path = tmp_path / "function_totals.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in (record(count), *more)), "utf-8")
    build.inputs.append(Input(name=lifeevents.SSB, path=str(path), source="ssb", licence="CC BY 4.0", licence_verified=False, attribution="SSB"))
    build.input_sha256[lifeevents.SSB] = hashlib.sha256(path.read_bytes()).hexdigest()
    prototypes.run(build, {})
    lifeevents.run(build, {})
    return build


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_an_event_reaches_law_demo_and_proposal_through_its_service(tmp_path: Path):
    build = built(tmp_path, EVENT, SERVICE, PROPOSAL, DEMO)
    modeltext.guard(build, {})
    assert failed(build) == []
    links = {(r["to_kind"], r["to_id"]): r for r in build.rows("life_event_link")}
    kinds = Counter(kind for kind, _ in links)
    sections = {r["section_id"] for r in build.rows("service_type_basis") if r["service_type_id"] == TYPE and r["section_id"]}
    assert sections and {i for k, i in links if k == "section"} == sections and all(links["section", s]["through"] == [TYPE] for s in sections)
    assert kinds["service_type"] == kinds["service_prototype"] == kinds["simplification_proposal"] == 1 and links["service_type", TYPE]["through"] == []
    assert build.rows("simplification_proposal")[0]["prototypes"] == [{"title_nb": "Én melding", "stage": "outline"}], "a prototype keeps its proposal"
    [count] = build.rows("life_event_count")
    assert (count["life_event_id"], count["count"], count["year"], count["words"]) == ("life_event:prove", 1200, "2025", "mennesker det skjer med")


def test_a_figure_nobody_has_is_left_out_and_told_of(tmp_path: Path):
    build = built(tmp_path, EVENT, SERVICE, count=None)
    assert failed(build) == [] and "life_event_count" not in build.tables and build.notes["life_events"]["counts_read_without_a_figure"] == ["prove"]


@pytest.mark.parametrize("lines, check", [
    ([{**EVENT, "review_status": "reviewed"}, SERVICE], "every row of life_event is unreviewed"),
    ([EVENT, {**SERVICE, "generated_by": {"model": "X"}}], "every row of life_event_service is unreviewed"),
    ([{**EVENT, "needs_nb": ["Ro"]}, SERVICE], "fields of the contract"), ([{**EVENT, "count_words": None}, SERVICE], "fields of the contract"),
    ([EVENT, {**SERVICE, "asks": "automatic"}], "fields of the contract"), ([EVENT, {**SERVICE, "information": ["shoe_size"]}], "fields of the contract"),
    ([EVENT, SERVICE, {**PROPOSAL, "prototypes": [{"title_nb": "X", "stage": "done"}]}], "fields of the contract"),
    ([EVENT], "every event has a service"), ([EVENT, SERVICE, {**SERVICE, "id": "life-event-service-prove-2"}], "none twice"),
    ([EVENT, {**SERVICE, "service_type": "service_type:finnes-ikke"}], "is a service type of this build"),
    ([EVENT, SERVICE, {**PROPOSAL, "life_event": "life_event:annen"}], "is of an event on the list"),
])
def test_a_line_that_is_not_as_it_must_be_fails_a_check(tmp_path: Path, lines: list[dict], check: str):
    assert any(check in name for name in failed(built(tmp_path, *lines)))


@pytest.mark.parametrize("recipients, usual, passes", [(1000, True, False), (1000, False, True), (1200, True, True), (None, True, True)])
def test_a_service_is_not_usual_in_an_event_with_more_people_than_ssb_counts_as_its_new_recipients(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, recipients, usual, passes):
    """Issue #1392: 199 161 in psychiatric care were all taken to apply for AAP each year, when SSB counts 65 303 new recipients of it. A figure SSB lacks stops nothing."""
    monkeypatch.setattr(lifeevents, "RECIPIENTS", {"mottakere": TYPE})
    theirs = {**record(recipients), "id": "ssb:life-event-count:mottakere"}
    build = built(tmp_path, EVENT, {**SERVICE, "usual": usual}, more=(theirs,))
    assert (lifeevents.FEWER not in failed(build)) is passes and [c for c in build.checks if c["check"] == lifeevents.FEWER]


def test_every_count_of_recipients_is_read_and_its_service_is_on_the_list():
    from ssb_pxweb.life_events import COUNTS
    services = {x["service_type"] for x in COMMITTED if x["kind"] == "life_event_service"}
    assert set(lifeevents.RECIPIENTS) <= set(COUNTS) and set(lifeevents.RECIPIENTS.values()) <= services
    usual = [(x["life_event"], x["service_type"]) for x in COMMITTED if x["kind"] == "life_event_service" and x["usual"]]
    assert ("life_event:psykisk-helse-og-rus", "service_type:stat-arbeidsavklaringspenger-aap") not in usual


def test_the_route_the_file_and_the_reader_give_the_same(tmp_path: Path):
    uncounted = {**EVENT, "id": "life-event-uten", "typical_age": 50, "count": None, "count_words": None}   # nobody has counted it: 19 of the 40 real ones
    database = load(built(tmp_path, EVENT, SERVICE, PROPOSAL, uncounted, {**SERVICE, "id": "life-event-service-uten-1", "life_event": "life_event:uten"}).write(tmp_path / "builds"), tmp_path / "served")
    dist = tmp_path / "dist"
    export(database, dist)
    body = get(Api(database), "/v1/life-events")
    event, without = body["data"]
    assert without["id"] == "life_event:uten" and without["count"] is None, "no figure is not zero"
    assert event["count"]["count"] == 1200 and event["services"][0]["label"] and event["services"][0]["usual"] is True and event["proposals"][0]["prototypes"] and event["links"]["section"]
    assert body["caveats"] == [LIFE_EVENTS_ARE] and LIFE_EVENTS_ARE in NORWEGIAN and len(NORWEGIAN_SHORT[LIFE_EVENTS_ARE].split()) <= 20
    written = json.loads((dist / "data/life_events.json").read_text("utf-8"))
    assert written == body["data"] and written[1]["count"] is None
    assert body["statements"]["review_status"] == json.loads((dist / "data/build.json").read_text("utf-8"))["statements"]["life_events"]["review_status"] == "unreviewed"
    if NODE is None:
        pytest.skip("node is not here: the reader is not run")
    (answer,), _ = run_reader(dist, [("/life-events", {})])
    assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "caveats", "caveats_nb", "provenance", "statements"))


def test_every_table_the_counts_are_from_is_named_in_the_attribution():
    from ogl_publish.__main__ import SSB
    from ssb_pxweb.life_events import COUNTS
    assert {table for table, _, _ in COUNTS.values()} <= set(re.findall(r"\d{5}", SSB))


def test_a_build_without_life_events_says_so(tmp_path: Path):
    build = make_build(tmp_path)
    lifeevents.run(build, {})
    status, _ = Api(load(build.write(tmp_path / "builds"), tmp_path / "served")).answer("GET", "/v1/life-events", "")
    assert "life_event" not in build.tables and status == 404


def test_the_committed_events_are_whole():
    lines = {kind: [x for x in COMMITTED if x["kind"] == kind] for kind in lifeevents.KINDS}
    assert not [(x["id"], f) for x in COMMITTED if x["kind"] in lifeevents.KINDS and (f := [*lifeevents.marking_faults(x), *lifeevents.shape_faults(x)])]
    events = {lifeevents.event_id(x) for x in lines["life_event"]}
    assert len(events) >= 28 and {x["life_event"] for x in lines["life_event_service"]} == {x["life_event"] for x in lines["simplification_proposal"]} == events
    assert sum(x["priority_list"] is not None for x in lines["life_event"]) == 7, "Digdir's own list has seven"
    from ssb_pxweb.life_events import COUNTS
    assert {x["count"] for x in lines["life_event"] if x["count"]} == set(COUNTS), "every figure that is read has an event, and every event's figure is read"


def test_the_latest_whole_year_is_read_and_a_gap_is_never_zero():
    from ssb_pxweb import life_events

    def answer(values: list[int | None]):
        return lambda url: {"class": "dataset", "label": "07459: x", "id": ["Kjonn", "ContentsCode", "Tid"], "size": [2, 1, 2], "updated": "u", "value": values, "status": {str(i): ".." for i, v in enumerate(values) if v is None}, "extension": {"px": {"tableid": "07459"}},
                            "dimension": {"Kjonn": {"category": {"index": {"1": 0, "2": 1}, "label": {"1": "Menn", "2": "Kvinner"}}}, "ContentsCode": {"category": {"index": {"P": 0}, "label": {"P": "Personer"}}},
                                          "Tid": {"category": {"index": {"2025": 0, "2026": 1}, "label": {"2025": "2025", "2026": "2026"}}}}}

    read = lambda values: life_events.read("t", answer(values), {"x": ("07459", "P", {"Kjonn": ["1", "2"]})})[0]  # noqa: E731
    told = [(r["count"], r["year"], r["parts"], r["mark"]) for r in map(read, ([10, 11, 20, 21], [10, None, 20, 21], [None, None, 20, 21]))]
    assert told == [(32, "2026", 2, None), (30, "2025", 2, None), (None, "2026", 2, "..")]
