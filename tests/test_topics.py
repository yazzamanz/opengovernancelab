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


def test_the_figures_go_with_the_kommune_and_accounts_from_before_have_none():
    base = {"region_code": "3101", "region_klass": 131, "region_valid_from": "2024-01-01", "region_name": "Testvik", "provenance": {"retrieved_at": "x"}, "dimensions": {}, "years": {}}
    accounts = [{**base, "type": "table_observation", "table": costs.ACCOUNTS_TABLE, "contents_code": "KOSbelop0000", "dimensions": {"KOKfunksjon0000": "FGK9", "KOKart0000": a, "KOKregnskapsomfa0000": "A"}, "years": {"2025": 1}} for a in ("AGD10", "AGD2")]
    (kommune,) = costs.kommune_costs([*accounts, {**base, "type": costs.TOPIC_FIGURES, "figures": {LOSS: {"2025": 3.0}}, "country": {}, "tables_updated": {}}])
    assert kommune["topics"]["figures"] == {LOSS: {"2025": 3.0}}
    assert "topics" not in costs.kommune_costs(accounts)[0]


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
    assert [w["id"] for w in water["ways"]] == ["anew", "together", "money"] and all(w["what"] and w["for"] and w["against"] for w in water["ways"])
    assert [k["region_code"] for k in bodies[1]["data"]["kommuner"]] == sorted(k["region_code"] for k in bodies[1]["data"]["kommuner"])   # in the order of the number, never of a figure
    assert bodies[2]["data"]["figures"]["lekkasje"]["place"] == "highest"
    for path in ("/v1/topics/ukjent/kommuner", "/v1/kommuner/9999/topics"):
        assert api.answer("GET", path, "")[0] == 404
    if NODE is not None:
        answers, _ = run_reader(folder, [(p, {}) for p in paths])
        assert all(a["ok"] and all(a["body"][k] == b[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements")) for a, b in zip(answers, bodies))


@pytest.fixture(scope="module")
def pages(served) -> dict[str, str]:
    """The text of each page as a browser draws it."""
    if CHROME is None:
        pytest.skip("Chrome or Chromium is needed to draw the page")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(served[0])))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        out = {}
        for at in ("folkevalgt/0301/vann-og-avfall", "folkevalgt/1807/vann-og-avfall", "folkevalgt/1806/skole", "folkevalgt/1805/skole", "folkevalgt/0301", "folkevalgt/landet/vann-og-avfall", "folkevalgt", "folkevalgt/9999/skole", "for/folkevalgt", "folkevalgt/0301/brann-og-beredskap"):
            done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--virtual-time-budget=20000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/#{at}"], capture_output=True, text=True, timeout=120)
            out[at] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", re.search(r'<main.*?</main>', re.sub(r"<(script|style)\b.*?</\1>", "", done.stdout, flags=re.S), re.S).group(0)))
        return out
    finally:
        server.shutdown()
        server.server_close()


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
