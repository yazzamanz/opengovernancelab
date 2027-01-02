"""A kommune, a topic or both, for a member of a kommunestyre (issue #753): the figures from SSB to the page. No network."""

from __future__ import annotations

import functools
import json
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_ontology.groups import costs
from ogl_ontology.groups.topics import load_figures, load_topics
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, TOPIC_TEXTS_ARE, TOPICS_ARE, Api
from ogl_publish.build import Build
from ogl_publish.export import export
from ogl_publish.steps import modeltext, servicecosts, topics
from ogl_publish.store import load
from public_services.http import Refused, SourceError
from ssb_pxweb import pxweb
from ssb_pxweb import topics as connector

from test_kommune_brief import with_briefs
from test_portal_layout import CHROME, Quiet
from test_portal_reader import NODE, run_reader
from test_publish import get, kommune_costs
from test_ssb_service_users import KOMMUNER, FakeSsb

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = [d for d in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if str(d.get("id")).startswith("topic-")]
LOSS, READ, PUPILS = "11791:KOSVREGLekkVann0000", "12255:KOSandles080000", "11975:KOSandsfo69kp0000"


def record(n: int, **figures) -> dict:
    """Kommune number ``n`` of thirteen as small as each other: it loses n per cent of its water, and one more than the year before."""
    given = {LOSS: {"2024": n + 1.0, "2025": float(n)}, READ: {"2024": 60.0, "2025": 0.0 if n == 5 else 60.0}, PUPILS: {"2025": 112.0 if n == 6 else 50.0 + n}, "14019:KOSsosantkliente0000": {"2024": 9, "2025": 9}, **figures}
    return {**kommune_costs("0301" if n == 13 else f"{1800 + n}", f"Prøve {n}", 1000, 900, 30, 45), "functions": {**{f: {"net": 90, "gross": 100} for t in load_topics() for f in t.functions}, "202": {"net": 90 * n, "gross": 100 * n}, **{f: {"net": 0, "gross": 0} for t in load_topics() if t.id == "skole" for f in t.functions if f != "202"}},
            "topics": {"figures": given, "country": {LOSS: {"2024": 30.0, "2025": 29.7}, "14019:KOSsosantkliente0000": {"2025": 117}}, "tables_updated": {"11791": "2026-06-15T06:00:00Z"}, "retrieved_at": "2026-12-26T00:00:00Z"}}


def on_small_build(*ids: str) -> list[dict]:
    return [{**d, "claims": [{**c, "citations": [{"citation": "Prøveloven § 1"}]} for c in d["claims"]]} for d in DRAFTS if not ids or d["id"] in ids]


def made(folder: Path, *drafts: dict, records: list[dict] | None = None) -> Build:
    build = with_briefs(folder, *drafts)
    for table in (*topics.TABLES, *servicecosts.TABLES, servicecosts.KOMMUNE_BUILDINGS, servicecosts.KOMMUNE_FUNCTION_SPENDING):
        build.tables.pop(table.name, None)
    Path(build.input(servicecosts.COSTS).path).write_text("".join(json.dumps(r) + "\n" for r in records or [record(n) for n in range(1, 14)]), "utf-8")
    servicecosts.run(build, {})
    topics.run(build, {})
    return build


@pytest.fixture(scope="module")
def build(tmp_path_factory) -> Build:
    return made(tmp_path_factory.mktemp("topics"), *on_small_build())


@pytest.fixture(scope="module")
def served(tmp_path_factory, build) -> tuple[Path, Api]:
    tmp = tmp_path_factory.mktemp("served")
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return tmp / "dist", Api(database)


# --- from SSB ----------------------------------------------------------------------------------------------------

def test_the_connector_asks_for_exactly_the_figures_the_topics_use():
    used = {cell for f in load_figures() for cell in (f.cell, f.share_of) if cell}
    assert used <= connector.expected() and {tuple(c.split(":")[:2]) for c in used} == {tuple(c.split(":")[:2]) for c in connector.expected()}
    assert {f.topic for f in load_figures()} == {t.id for t in load_topics()} and len({f.id for f in load_figures()}) == len(load_figures())


def test_one_record_per_kommune_with_the_country_beside_and_no_kommune_of_another_year():
    records, not_read = connector.read(KOMMUNER, FakeSsb(), "2026-12-26T00:00:00Z")
    assert not_read == [] and [r["region_code"] for r in records] == ["0301", "3101"]
    assert all(set(r["figures"]) == connector.expected() for r in records) and set(records[0]["country"]) == connector.expected()


def test_a_table_that_cannot_be_read_is_named_and_the_others_stand_but_a_refusal_is_not_passed_over():
    ssb = FakeSsb()

    def broken(error):
        def ask(url):
            if "/tables/12255/" in url:
                raise error("no")
            return ssb(url)
        return ask
    records, not_read = connector.read(KOMMUNER, broken(SourceError), "2026-12-26T00:00:00Z")
    assert not_read == ["12255"] and READ not in records[0]["figures"] and LOSS in records[0]["figures"]
    with pytest.raises(Refused):
        connector.read(KOMMUNER, broken(Refused), "2026-12-26T00:00:00Z")


HALDEN = [{"code": "0101", "name": "Halden", "changed_on": "2025-01-01", "how": "new_number"}]
JOBS = "06445:Sysselsatte:15-74:0"


class InUse(FakeSsb):
    """SSB as it answers for 3101 and 0101 when the first took over in 2025: a KOSTRA table has a mark for a number not in use, table 06445 has 0."""

    def __call__(self, url):
        answer = super().__call__(url)
        table = url.split("/tables/")[1].split("/")[0]
        region, _ = connector.region_of(table)
        for position, (codes, _) in enumerate(pxweb.cells(answer)):
            cell = dict(zip(answer["id"], codes))
            if (cell[region], cell["Tid"][:4]) in (("3101", "2024"), ("0101", "2025")):   # a quarter, 2024K3, is of its year
                answer["value"][position] = 0 if table == "06445" else None
        return answer


def test_the_years_before_a_new_number_are_read_under_the_old_one_and_a_zero_for_a_number_not_in_use_is_no_figure():
    """Issue #891."""
    raw = {r["region_code"]: r for r in connector.read([*KOMMUNER, {"code": "0101", "name": "Halden", "valid_from": "x"}], InUse(), "x")[0]}
    assert raw["3101"]["figures"][JOBS]["2024"] == 0 and "2024" not in raw["3101"]["figures"][LOSS]   # what SSB gives
    oslo, halden = connector.read(KOMMUNER, InUse(), "x", {"3101": HALDEN})[0]
    for cell in (LOSS, JOBS):
        assert halden["figures"][cell] == {"2024": raw["0101"]["figures"][cell]["2024"], "2025": raw["3101"]["figures"][cell]["2025"]} and halden["read_under"][cell] == {"2024": "0101"}
    assert halden["earlier_numbers"] == HALDEN and "read_under" not in oslo and "earlier_numbers" not in oslo and oslo == raw["0301"]


@pytest.mark.parametrize("how", ["split", "merger"])
def test_a_kommune_that_came_of_a_split_or_a_merger_has_no_figure_from_before_and_no_zero(how: str):
    _, halden = connector.read(KOMMUNER, InUse(), "x", {"3101": [{**HALDEN[0], "how": how}]})[0]
    assert halden["read_under"] == {} and all(min(years) >= "2025" for years in halden["figures"].values()) and set(halden["figures"]) == connector.expected()


def test_a_real_zero_under_the_number_in_use_is_kept():
    found = {"3101": {"a": {"2024": 0, "2025": 0}}, "0101": {"a": {"2023": 0, "2024": 0, "2025": 0}}}
    assert connector.joined("3101", HALDEN, found) == ({"a": {"2023": 0, "2024": 0, "2025": 0}}, {"a": {"2023": "0101", "2024": "0101"}})


def test_the_figures_go_with_the_kommune_and_accounts_from_before_have_none():
    base = {"region_code": "3101", "region_klass": 131, "region_valid_from": "2024-01-01", "region_name": "Testvik", "provenance": {"retrieved_at": "x"}, "dimensions": {}, "years": {}}
    accounts = [{**base, "type": "table_observation", "table": costs.ACCOUNTS_TABLE, "contents_code": "KOSbelop0000", "dimensions": {"KOKfunksjon0000": "FGK9", "KOKart0000": a, "KOKregnskapsomfa0000": "A"}, "years": {"2025": 1}} for a in ("AGD10", "AGD2")]
    (kommune,) = costs.kommune_costs([*accounts, {**base, "type": costs.TOPIC_FIGURES, "figures": {LOSS: {"2025": 3.0}}, "country": {}, "tables_updated": {}}])
    assert kommune["topics"]["figures"] == {LOSS: {"2025": 3.0}}
    assert "topics" not in costs.kommune_costs(accounts)[0]
    (renumbered,) = costs.kommune_costs([*accounts, {**base, "type": costs.TOPIC_FIGURES, "figures": {LOSS: {"2024": 4.0}}, "country": {}, "tables_updated": {}, "earlier_numbers": HALDEN, "read_under": {LOSS: {"2024": "0101"}}}])
    assert renumbered["topics"]["read_under"] == {LOSS: {"2024": "0101"}} and renumbered["earlier_numbers"] == HALDEN and "read_under" not in kommune["topics"]


# --- the step ----------------------------------------------------------------------------------------------------

def rows(build: Build, figure: str) -> dict[str, dict]:
    return {r["region_name"]: r for r in build.rows("topic_figure_kommune") if r["figure_id"] == figure}


def test_a_place_is_among_kommuner_of_the_size_and_says_where_it_was_the_year_before(build: Build):
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    loss = rows(build, "lekkasje")
    assert [loss[f"Prøve {n}"]["place"] for n in (1, 3, 7, 11, 13)] == ["lowest", "low", "middle", "high", "highest"]
    assert loss["Prøve 13"]["place_before"] == "highest" and loss["Prøve 13"]["years"] == {"2024": 14.0, "2025": 13.0}
    group = next(r for r in build.rows("topic_figure_size") if r["figure_id"] == "lekkasje" and r["size"] == 0)
    assert group["kommuner"] == 13 and group["median"] == 7.0


def test_a_figure_that_cannot_be_right_is_kept_and_compared_with_nothing_and_a_zero_that_cannot_be_is_no_figure(build: Build):
    sfo, reading = rows(build, "sfo"), rows(build, "lesing")
    assert sfo["Prøve 6"]["value"] == 112.0 and sfo["Prøve 6"]["doubtful"] and sfo["Prøve 6"]["place"] is None
    assert next(r for r in build.rows("topic_figure") if r["id"] == "sfo")["kommuner"] == 12
    assert reading["Prøve 5"]["value"] is None and reading["Prøve 5"]["years"] == {"2024": 60.0}


def test_a_few_kommuner_are_not_compared_and_a_build_without_the_figures_says_why(tmp_path: Path):
    few = made(tmp_path, records=[record(n) for n in range(1, 5)])
    assert {r["place"] for r in few.rows("topic_figure_kommune")} == {None} and {r["median"] for r in few.rows("topic_figure_size")} == {None}
    (tmp_path / "none").mkdir()
    none = made(tmp_path / "none", records=[{k: v for k, v in record(n).items() if k != "topics"} for n in range(1, 5)])
    assert "topic_figure" not in none.tables and none.notes["topics"]["why"]
    assert Api(load(none.write(tmp_path / "b"), tmp_path / "s")).answer("GET", "/v1/topics", "")[0] == 404


def test_what_the_project_divides_by_the_residents_says_so_and_what_fees_pay_for_is_left_out(build: Build):
    figures = {r["id"]: r for r in build.rows("topic_figure")}
    people = {r["region_code"]: r["residents"] for r in build.rows("kommune_population") if r["group_id"] == "group:age:all" and r["series"] == "registered"}
    assert rows(build, "brukt-skole")["Prøve 2"]["value"] == round(180 * 1000 / people["1802"]) and figures["brukt-skole"]["own_arithmetic"] and not figures["lekkasje"]["own_arithmetic"]
    assert rows(build, "sosialhjelp")["Prøve 2"]["value"] == round(9 / people["1802"] * 1000, 1) and figures["sosialhjelp"]["country"] == round(117 / sum(people.values()) * 1000, 1)
    assert "brukt-vann-og-avfall" not in figures


# --- the texts ---------------------------------------------------------------------------------------------------

def test_a_kommune_without_a_net_figure_on_one_function_gets_no_sum_and_no_zero(tmp_path: Path):
    records = [record(n) for n in range(1, 14)]
    records[1]["functions"]["215"]["net"] = None   # Prøve 2, one of the functions of the schools
    without = rows(made(tmp_path, records=records), "brukt-skole")
    assert without.get("Prøve 2", {"value": None})["value"] is None and without["Prøve 3"]["value"]


def test_every_topic_has_what_is_decided_and_ways_with_both_sides_and_no_text_has_a_figure(build: Build):
    ids = {d["id"] for d in DRAFTS}
    for topic in load_topics():
        assert f"topic-decides-{topic.id}" in ids and sum(i.startswith(f"topic-way-{topic.id}-") and i.endswith("-what") for i in ids) >= 2, topic.id
        assert any(f"topic-ask-{f.id}-{side}" in ids for f in load_figures() if f.topic == topic.id for side in ("high", "low"))
    assert not [d["id"] for d in DRAFTS for c in d["claims"] if re.search(r"\d", c["text"])]
    assert not [d["id"] for d in DRAFTS for c in d["claims"] if re.search(r"spare penger|innsparing|ulovlig|best kommune|som virker|svake? resultat|flinke", c["text"])]


@pytest.mark.parametrize("change", [{"id": "topic-way-ukjent-money-what"}, {"id": "topic-way-skole-ukjent-what"}, {"id": "topic-decides-skole", "kind": "summary"}])
def test_a_text_the_pages_would_never_show_stops_the_build(tmp_path: Path, change: dict):
    (draft,) = on_small_build("topic-decides-skole")
    build = with_briefs(tmp_path, {**draft, **change})
    assert [c["check"] for c in build.checks if not c["passed"]] == ["model text: every draft on a topic is for a topic or a figure the pages have, and is marked as a proposal"]


def test_a_question_is_one_question_and_then_what_can_lie_behind(tmp_path: Path):
    (draft,) = on_small_build("topic-ask-lekkasje-high")
    build = with_briefs(tmp_path, {**draft, "claims": draft["claims"][::-1]})
    assert [c["check"] for c in build.checks if not c["passed"]] == ["model text: a question beside a figure is one question, and then what can lie behind the figure"]


# --- the routes, the files and the page --------------------------------------------------------------------------

def test_the_routes_and_the_files_give_the_same(served):
    folder, api = served
    paths = ["/topics", "/topics/vann-og-avfall/kommuner", "/kommuner/0301/topics"]
    bodies = [get(api, "/v1" + p) for p in paths]
    whole = bodies[0]["data"]
    assert [t["id"] for t in whole["topics"]] == [t.id for t in load_topics()] and bodies[0]["caveats"] == [TOPICS_ARE, TOPIC_TEXTS_ARE]
    assert all(c in NORWEGIAN and c in NORWEGIAN_SHORT for c in (TOPICS_ARE, TOPIC_TEXTS_ARE))
    water = next(t for t in whole["topics"] if t["id"] == "vann-og-avfall")
    loss = next(f for f in water["figures"] if f["id"] == "lekkasje")
    assert loss["exact"].count("{code}") == 1 and loss["exact"].endswith("=2024,2025") and loss["ask"]["high"]["review_status"] == "unreviewed" and "low" not in loss["ask"]
    # SSB answers 400 to a year the table does not have (#801), so the link asks for no year the build has no figure for.
    assert all(set(f["exact"].rsplit("=", 1)[1].split(",")) <= {"2024", "2025"} for t in whole["topics"] for f in t["figures"])
    assert [w["id"] for w in water["ways"]] == ["anew", "together", "offer", "money"] and all(w["what"] and w["for"] and w["against"] for w in water["ways"])
    assert [k["region_code"] for k in bodies[1]["data"]["kommuner"]] == sorted(k["region_code"] for k in bodies[1]["data"]["kommuner"])   # in the order of the number, never of a figure
    assert bodies[2]["data"]["figures"]["lekkasje"]["place"] == "highest"
    for path in ("/v1/topics/ukjent/kommuner", "/v1/kommuner/9999/topics"):
        assert api.answer("GET", path, "")[0] == 404
    if NODE is not None:
        answers, _ = run_reader(folder, [(p, {}) for p in paths])
        assert all(a["ok"] and all(a["body"][k] == b[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements")) for a, b in zip(answers, bodies))


def drawn(folder: Path, *addresses: str) -> dict[str, str]:
    """The page at each address as a browser draws it, with its tags."""
    if CHROME is None:
        pytest.skip("Chrome or Chromium is needed to draw the page")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        out = {}
        for at in addresses:
            done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--virtual-time-budget=20000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/#{at}"], capture_output=True, text=True, timeout=120)
            out[at] = re.search(r'<main.*?</main>', re.sub(r"<(script|style)\b.*?</\1>", "", done.stdout, flags=re.S), re.S).group(0)
        return out
    finally:
        server.shutdown()
        server.server_close()


def text_of(page: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", page))


@pytest.fixture(scope="module")
def pages(served) -> dict[str, str]:
    """The text of each page as a browser draws it."""
    return {at: text_of(page) for at, page in drawn(served[0], "folkevalgt/0301/vann-og-avfall", "folkevalgt/1807/vann-og-avfall", "folkevalgt/1806/skole", "folkevalgt/1805/skole", "folkevalgt/0301", "folkevalgt/landet/vann-og-avfall", "folkevalgt", "folkevalgt/9999/skole", "for/folkevalgt", "folkevalgt/0301/brann-og-beredskap").items()}


# --- the old number (issue #891) ---------------------------------------------------------------------------------

FYRESDAL, ALESUND = [{"code": "3823", "name": "Fyresdal", "changed_on": "2024-01-01", "how": "new_number"}], [{"code": "1507", "name": "Ålesund", "changed_on": "2024-01-01", "how": "split"}]
LOW_INCOME = "08764:EUskala60"


def renumbered() -> list[dict]:
    """The thirteen, with Fyresdal and Ålesund among them: SSB's own figures for the two, as read on 27 December 2026."""
    records = [record(n) for n in range(1, 14)]
    for r in records:
        r["topics"]["figures"][LOW_INCOME] = {"2023": 9.0, "2024": 9.0}
        r["topics"]["country"] = {**r["topics"]["country"], LOSS: {"2023": 30.0, "2024": 30.0, "2025": 29.7}, LOW_INCOME: {"2023": 10.0, "2024": 10.0}}
    for r, code, name, changes, figures, under in (
            (records[11], "4032", "Fyresdal", FYRESDAL, {LOSS: {"2021": 15, "2022": 15, "2023": 15, "2024": 15, "2025": 15}, LOW_INCOME: {"2022": 17, "2023": 15.2, "2024": 19.1}}, {LOSS: {y: "3823" for y in ("2021", "2022", "2023")}, LOW_INCOME: {y: "3823" for y in ("2022", "2023")}}),
            (records[10], "1508", "Ålesund", ALESUND, {LOSS: {"2024": 36.2, "2025": 30}, LOW_INCOME: {"2024": 7.8}}, {})):
        r.update(region_code=code, region_name=name, earlier_numbers=changes)
        r["topics"].update(figures={**r["topics"]["figures"], **figures}, read_under=under)
    return records


@pytest.fixture(scope="module")
def old_numbers(tmp_path_factory) -> tuple[Path, Api]:
    tmp = tmp_path_factory.mktemp("old")
    build = made(tmp, records=renumbered())
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return tmp / "dist", Api(database)


def test_the_answer_names_the_old_number_and_says_that_a_kommune_was_split(old_numbers):
    fyresdal, alesund, kept = (get(old_numbers[1], f"/v1/kommuner/{code}/topics")["data"] for code in ("4032", "1508", "0301"))
    assert fyresdal["figures"]["lekkasje"]["years"]["2021"] == 15 and fyresdal["figures"]["lekkasje"]["numbers_then"] == {"2021": "3823", "2022": "3823", "2023": "3823"}
    assert fyresdal["earlier_numbers"] == [{"old_code": "3823", "old_name": "Fyresdal", "changed_on": "2024-01-01", "how": "new_number"}]
    assert alesund["earlier_numbers"][0]["how"] == "split" and set(alesund["figures"]["lekkasje"]["years"]) == {"2024", "2025"} and alesund["figures"]["lekkasje"]["numbers_then"] == {}
    assert kept["earlier_numbers"] == [] and all(f["numbers_then"] == {} for f in kept["figures"].values())
    low = fyresdal["figures"]["lavinntekt-barn"]
    assert (low["place"], low["place_before"]) == ("highest", "highest")   # 2023 is compared too, now that it is there


@pytest.mark.parametrize("wrong", [("1508", "2023", "1507"), ("4032", "2024", "3823")])
def test_a_figure_from_a_number_that_was_another_area_or_from_after_the_change_stops_the_build(tmp_path: Path, wrong: tuple):
    records, (code, year, number) = renumbered(), wrong
    own = next(r for r in records if r["region_code"] == code)["topics"]
    own["figures"][LOSS][year], own["read_under"] = 20.0, {LOSS: {year: number}}
    (failed,) = [c for c in made(tmp_path, records=records).checks if not c["passed"]]
    assert failed["check"].startswith("topics: a figure from an old number is from before the change") and f"lekkasje {code} {year}" in str(failed)


def test_the_page_names_the_old_number_where_the_years_are_shown_and_says_why_a_split_kommune_has_none(old_numbers):
    pages = drawn(old_numbers[0], "folkevalgt/4032/vann-og-avfall", "folkevalgt/1508/vann-og-avfall", "folkevalgt/4032/befolkning-og-levekar", "folkevalgt/4032", "folkevalgt/0301/vann-og-avfall")
    fyresdal, alesund, people, whole, kept = map(text_of, pages.values())
    assert "2021: 15,0 (nr. 3823) · 2022: 15,0 (nr. 3823) · 2023: 15,0 (nr. 3823) · 2024: 15,0 · 2025: 15,0" in fyresdal
    assert "Tallene for 2021, 2022 og 2023 har SSB under kommunens gamle nummer, 3823." in fyresdal and "ble delt" not in fyresdal
    assert "KOKkommuneregion0000%5D=3823,4032&" in pages["folkevalgt/4032/vann-og-avfall"]   # the link opens both numbers
    assert "2024: 36,2 · 2025: 30,0" in alesund and "gamle nummer," not in alesund and "=1508&" in pages["folkevalgt/1508/vann-og-avfall"]
    assert "Kommunen fikk nytt nummer i 2024, da Ålesund (nummer 1507) ble delt. SSBs tall fra før det gjelder hele den gamle kommunen. Derfor viser vi dem ikke her." in alesund
    assert "I 2023 var tallet 15,2 (da kommunen hadde nummer 3823)" in people and "Slik var det også året før (da kommunen hadde nummer 3823)." in whole
    assert "nummer 3823" not in kept and "Kommunen fikk nytt nummer" not in kept and not any(re.search(r"undefined|NaN|\[object", p) for p in (fyresdal, alesund, people, whole))


def test_both_gives_what_stands_out_a_question_what_is_decided_and_ways_to_go(pages):
    page = pages["folkevalgt/0301/vann-og-avfall"]
    assert "Vann, avløp og avfall i Prøve 13" in page and "Høyere enn i ni av ti kommuner på samme størrelseDrikkevann som lekker ut før det når kranen: 13,0 prosent" in page
    assert "Hvor lekker det mest, og når skal rørene være byttet?" in page and "Dette kan kommunestyret bestemme eller be om" in page and "Samarbeid med andre kommuner" in page
    assert page.index("Kort sagt") < page.index("Dette skiller seg ut") < page.rindex("Spørsmål du kan stille") < page.rindex("Veier videre") < page.index("Alle tallene") < page.index("Lovene på området")
    assert "Høyt eller lavt er verken bra eller dårlig i seg selv" in page and page.count("Ikke validert") >= 3
    assert not re.search(r"best i landet|verst|innsparing|undefined|NaN|\[object", page)


def test_a_kommune_in_the_middle_gets_no_question_and_is_told_that_nothing_stands_out(pages):
    page = pages["folkevalgt/1807/vann-og-avfall"]
    assert "skiller seg klart ut" in page and "Spørsmål du kan stille" not in page and "Veier videre" in page


def test_a_figure_that_cannot_be_right_and_one_that_is_missing_are_told_as_what_they_are(pages):
    assert "Tallet kan ikke stemme, og er ikke sammenlignet med noe." in pages["folkevalgt/1806/skole"]
    page = pages["folkevalgt/1805/skole"]
    assert "SSB har ikke tall for Prøve 5 om:" in page and "Det betyr ikke at tallet er null." in page


def test_a_kommune_alone_a_topic_alone_and_no_choice_each_have_a_page(pages):
    assert "Slik står det til i Prøve 13" in pages["folkevalgt/0301"] and "Høyt: drikkevann som lekker ut" in pages["folkevalgt/0301"] and "Slik brukte kommunen pengene i 2025" in pages["folkevalgt/0301"]
    country = pages["folkevalgt/landet/vann-og-avfall"]
    assert "Vann, avløp og avfall i hele landet" in country and "Landet og kommuner på hver størrelse" in country and "13 av 13 rader" in country and "Prøve 7" in country
    assert "Temaene i hele landet" in pages["folkevalgt"] and "Velg kommune, tema eller begge" in pages["for/folkevalgt"]
    assert "Vi fant ingen kommune med nummer 9999" in pages["folkevalgt/9999/skole"]


def test_a_kommune_opens_with_status_then_what_to_look_into_then_what_it_can_do(pages):
    page = pages["folkevalgt/0301"]
    assert page.index("Status nå") < page.rindex("Dette bør du se på") < page.rindex("Spørsmål du kan stille") < page.rindex("Muligheter") < page.index("Tema for tema") < page.index("Slik brukte kommunen pengene")
    look = page[page.rindex("Dette bør du se på"):page.rindex("Spørsmål du kan stille")]
    assert "vann, avløp og avfall: drikkevann som lekker ut" in look.lower() and "Høyere" not in look.split("Slik er de valgt")[0] and "høyere enn i ni av ti kommuner" in look and "Regelen vet ikke hva som er viktigst hos dere" in look
    assert "Slik var det også året før" in look   # the same place the year before is not told as news
    assert not re.search(r"undefined|NaN|\[object|innsparing", page)


def test_a_topic_that_stands_out_is_on_the_list_also_where_no_question_is_written_and_the_rule_on_the_page_says_so(pages):
    page = pages["folkevalgt/0301"]
    look = page[page.rindex("Dette bør du se på"):page.rindex("Spørsmål du kan stille")]
    assert "Skole og SFO: barn 6 til 9 år som går i SFO" in look and "topic-ask-sfo-high" not in {d["id"] for d in DRAFTS} and "Et tall uten spørsmål kommer også med." in look
    assert "tar vi et tall KI har skrevet et spørsmål til, når det finnes" in look
    source = (ROOT / "site/portal/src/status.js").read_text("utf-8")
    assert "from = asked.length ? asked : out;" in source and "tar vi et tall KI har skrevet et spørsmål til" in source


def test_the_row_on_preparedness_says_that_ai_tied_the_answers_to_the_law_and_the_advice():
    source = (ROOT / "site/portal/src/status.js").read_text("utf-8")
    row = source[source.index('rows.push(["Beredskapen"'):source.index("const weather")]
    assert "KI har koblet svarene til paragrafene og rådene" in row and "notReviewed()" in row and "answered.length ? [" in row


def test_the_page_on_preparedness_brings_in_hazards_and_crises_and_a_missing_map_is_no_safe_place(pages):
    page = pages["folkevalgt/0301/brann-og-beredskap"]
    assert "Beredskap og brann i Prøve 13" in page and "Vi har ikke laget farekartet for Prøve 13 ennå. Det betyr ikke at det er trygt overalt." in page
    assert "Hvilke av disse kan ramme oss" in page and "Kvikkleireskred i by" in page and "ikke varsler" in page


def test_every_crisis_is_one_of_dsbs_twenty_five_and_stands_once():
    source = (ROOT / "site/portal/src/status.js").read_text("utf-8")
    listed = re.findall(r'\["([^"\[]+)", (\d+)\]', source.split("const SCENARIOS")[1].split("const crises")[0])
    assert len(listed) == 25 == len({name for name, _ in listed}) == len({page for _, page in listed})


def test_a_share_is_one_figure_of_the_table_divided_by_another_for_the_years_both_have():
    assert topics.share({"2024": 50, "2025": 91148, "2026": 3}, {"2024": 0, "2025": 79635}, 0) == {"2025": 114}
    jobs = next(f for f in load_figures() if f.id == "arbeidsplasser")
    assert jobs.contents == ["SysselEtterArbste", "SysselEtterBoste"] and jobs.choices == {"NACE2007": ["00-99"], "Sektor": ["ALLE"]} and jobs.cell == "13472:SysselEtterArbste:00-99:ALLE"


def test_no_space_is_used_to_say_that_a_kommune_is_not_in_the_register():
    source = (ROOT / "site/portal/src/status.js").read_text("utf-8")
    assert "sto i ROBEK" in source and "ikke i ROBEK" not in source and "page.robek.listed ? page.robek : null" in source


def test_no_theme_is_said_to_have_the_most_when_others_have_as_many():
    """Issue #1030: «Flest gjelder skole og SFO (1), barnehage (1) og eldre og omsorg (1)», with one in each of ten themes."""
    source = (ROOT / "site/portal/src/status.js").read_text("utf-8")
    code = source[source.index("  function mostWords(rows) {"): source.index("  const jumpTo = ")]
    from node_script import run_node
    done = run_node("const number = String, lower = w => w.toLowerCase(), listed = w => w.length < 2 ? w.join('') : w.slice(0, -1).join(', ') + ' og ' + w[w.length - 1];\n" + code
                    + "const at = (...n) => mostWords(n.map((n, i) => ({ t: { label: 'T' + i }, n })));\nconsole.log(JSON.stringify([at(), at(2, 1), at(1, 1, 1, 1), at(3, 2, 1, 1), at(5, 4, 3, 1), at(3, 3, 1, 1, 1)]));")
    assert done.returncode == 0, done.stderr[-500:]
    assert json.loads(done.stdout) == ["", "Det gjelder t0 (2) og t1 (1). ", "De er spredt på 4 temaer. ", "Flest gjelder t0 (3) og t1 (2). ", "Flest gjelder t0 (5), t1 (4) og t2 (3). ", "Flest gjelder t0 (3) og t1 (3). "]


# --- sick leave, by quarter (issue #1525) ------------------------------------------------------------------------

SICK = "12451:Sykefraversprosent:0"
EIGHT = [f"{y}K{q}" for y in (2023, 2024, 2025) for q in (1, 2, 3, 4)][3:11]   # 2023K4 to 2025K3


def test_the_four_quarters_of_a_year_end_in_the_last_quarter_ssb_has_and_are_said_in_words():
    assert topics.windows("2026K3", 2) == {"2025": ["2024K4", "2025K1", "2025K2", "2025K3"], "2026": ["2025K4", "2026K1", "2026K2", "2026K3"]}
    assert topics.windows("2026K4", 1) == {"2026": ["2026K1", "2026K2", "2026K3", "2026K4"]}
    assert topics.in_words(["2025K4", "2026K1", "2026K2", "2026K3"]) == "4. kvartal 2025 til 3. kvartal 2026"
    assert topics.in_words(["2026K1", "2026K2", "2026K3", "2026K4"]) == "1. til 4. kvartal 2026"


def test_an_average_needs_all_four_quarters_and_is_never_made_of_three():
    quarters = topics.windows("2025K3", 2)
    given = {q: 5.0 + i for i, q in enumerate(EIGHT)}
    assert topics.averaged(given, quarters, 1) == {"2024": 6.5, "2025": 10.5}
    assert topics.averaged({**given, "2025K2": None}, quarters, 1) == {"2024": 6.5} == topics.averaged({q: v for q, v in given.items() if q != "2025K2"}, quarters, 1)


def sick_records(without: dict[int, str] | None = None) -> list[dict]:
    """The thirteen, each with sick leave for eight quarters: kommune n has n per cent in each. ``without`` takes one quarter from a kommune."""
    records = [record(n) for n in range(1, 14)]
    for n, r in enumerate(records, 1):
        r["topics"]["figures"][SICK] = {q: float(n) for q in EIGHT if (without or {}).get(n) != q}
    return records


def test_sick_leave_is_the_average_of_four_quarters_said_in_words_and_a_kommune_without_one_of_them_has_none(tmp_path: Path):
    build = made(tmp_path, records=sick_records({4: "2025K2"}))
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    figure = next(f for f in build.rows("topic_figure") if f["id"] == "sykefravaer")
    assert (figure["year"], figure["quarters"], figure["period"]) == ("2025", ["2024K4", "2025K1", "2025K2", "2025K3"], "4. kvartal 2024 til 3. kvartal 2025")
    assert figure["own_arithmetic"] and figure["country"] is None and figure["kommuner"] == 12
    sick = rows(build, "sykefravaer")
    assert sick["Prøve 7"]["value"] == 7.0 and sick["Prøve 7"]["years"] == {"2024": 7.0, "2025": 7.0}
    assert sick["Prøve 4"]["value"] is None and sick["Prøve 4"]["years"] == {"2024": 4.0} and sick["Prøve 4"]["place"] is None   # empty, never nought
    assert all(f["quarters"] == [] and f["period"] is None for f in build.rows("topic_figure") if f["id"] != "sykefravaer")


@pytest.mark.parametrize("quarter, passes", [("2023K4", True), ("2024K1", False)])
def test_a_quarter_read_under_an_old_number_is_named_by_the_quarter_and_one_after_the_change_stops_the_build(tmp_path: Path, quarter: str, passes: bool):
    """Fyresdal got its number on 1 January 2024: 2023K4 may be read under the old one, 2024K1 may not."""
    records = renumbered()
    for r in records:
        r["topics"]["figures"][SICK] = {q: 6.0 for q in EIGHT}
    next(r for r in records if r["region_code"] == "4032")["topics"]["read_under"][SICK] = {quarter: "3823"}
    build = made(tmp_path, records=records)
    failed = [c for c in build.checks if not c["passed"]]
    if passes:
        assert failed == [] and next(r for r in build.rows("topic_figure_kommune") if r["figure_id"] == "sykefravaer" and r["region_code"] == "4032")["numbers_then"] == {quarter: "3823"}
    else:
        assert [c["check"] for c in failed] == ["topics: a figure from an old number is from before the change, and the kommune only changed its number"] and f"sykefravaer 4032 {quarter}" in str(failed)


def test_the_link_to_ssb_asks_for_the_four_quarters_and_analyser_says_which_they_are():
    from ogl_publish import ssbexact
    from ogl_publish.tvilling.topics import quarters_note

    quarters = ["2025K4", "2026K1", "2026K2", "2026K3"]
    link = ssbexact.topic_figure("3101", "12451", "Sykefraversprosent", {"Kjonn": ["0"]}, quarters)
    assert link["label"] == "De fire kvartalene 2025K4 til 2026K3" and link["rows"] == 4 and link["url"].endswith("valueCodes%5BTid%5D=2025K4,2026K1,2026K2,2026K3")
    assert ssbexact.topic_figure("3101", "11791", "KOSVREGLekkVann0000", {}, ["2024", "2025"])["label"] == "Tallet de siste årene, til 2025"
    note = quarters_note({"year": "2026", "quarters": quarters, "period": "4. kvartal 2025 til 3. kvartal 2026"})
    assert note.startswith("Snittet av fire kvartaler") and "2026: 4. kvartal 2025 til 3. kvartal 2026." in note and "til og med 3. kvartal det året" in note
    assert quarters_note({"year": "2025", "quarters": [], "period": None}) is None
