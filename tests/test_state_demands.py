"""What the state asks of kommuner (issue #1356): the lines in the drafts, the ministry's table, the step, the route, and the surface «Krav fra staten» with its table filled before anyone presses. No network."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pytest
from test_publish import LAW, get, make_build

from ogl_publish.api import STATE_DEMANDS_ARE, Api
from ogl_publish.build import PUBLIC_STATEMENTS, Input
from ogl_publish.steps import modeltext, statedemands
from ogl_publish.store import load

ROOT = Path(__file__).parents[1]
SRC = ROOT / "site" / "tvilling" / "src"
COMMITTED = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines() if '"state_demand"' in line]
CHANGES = json.loads(statedemands.FILE.read_text("utf-8"))


def built(tmp_path: Path, *lines: dict):
    build = make_build(tmp_path, drafts=list(lines))
    build.inputs.append(Input(name=statedemands.CHANGES, path=str(statedemands.FILE), source=statedemands.SOURCE, licence=None, licence_verified=False, reuse_basis=PUBLIC_STATEMENTS, attribution=statedemands.ATTRIBUTION))
    build.input_sha256[statedemands.CHANGES] = hashlib.sha256(statedemands.FILE.read_bytes()).hexdigest()
    statedemands.run(build, {})
    return build


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_every_committed_line_is_whole_marked_and_there_once():
    assert len(COMMITTED) == len({r["id"] for r in COMMITTED}) == 182
    assert {r["id"]: f for r in COMMITTED if (f := statedemands.shape_faults(r))} == {}
    assert {r["review_status"] for r in COMMITTED} == {"unreviewed"}
    count = Counter(r["effect"] in statedemands.MORE for r in COMMITTED)
    assert count == {True: 142, False: 40}
    assert all(r["money"]["quote"] is None for r in COMMITTED if r["money"]["says"] == "silent")


@pytest.mark.parametrize(("change", "says"), [({"effect": "worse"}, "effect"), ({"document_id": "LOV-2025-06-20-81"}, "document_id"), ({"quote": " "}, "words"), ({"section": "§ 7"}, "section"), ({"section": "10-4 first para"}, "section"), ({"section": "tidligere § 5"}, "section"), ({"force": {"state": "dated", "from": None}}, "force"),
                                              ({"money": {"says": "paid", "quote": None, "source": "Prop. 1 S", "url": "https://example.org"}}, "money")])
def test_a_line_that_says_more_than_it_shows_is_named(change: dict, says: str):
    assert statedemands.shape_faults({**COMMITTED[0], **change}) == [says]


def test_the_ministrys_table_adds_up_to_its_own_sums():
    assert statedemands.grant_faults(CHANGES) == []
    wrong = copy.deepcopy(CHANGES)
    wrong["rows"][0][1] = (wrong["rows"][0][1] or 0) + 1
    assert "the ministry says" in statedemands.grant_faults(wrong)[0]


def test_a_row_is_kept_when_its_section_is_not_in_the_build_and_says_so(tmp_path: Path):
    build = built(tmp_path, COMMITTED[0])
    assert failed(build) == []
    row, = build.rows("state_demand")
    assert row["section_id"] is None and row["words_stand"] is False and row["mark"].endswith("Ikke validert.") and row["act_url"].endswith(COMMITTED[0]["act"])
    assert sum(r["kommuner"] or 0 for r in build.rows("state_grant_change")) == CHANGES["about"]["kommuner"]
    modeltext.guard(build, {})
    assert failed(build) == []


def test_a_part_of_a_section_leads_to_the_section_and_a_section_of_the_old_law_to_none(tmp_path: Path):
    line = {**COMMITTED[0], "document_id": LAW, "quote": "står ikke der"}
    build = built(tmp_path, {**line, "id": "a", "section": "1 første ledd"}, {**line, "id": "b", "section": "1 i den gamle loven"}, {**line, "id": "c", "section": "1"})
    assert {r["id"]: bool(r["section_id"]) for r in build.rows("state_demand")} == {"a": True, "b": False, "c": True}


def test_the_page_says_no_more_about_the_money_than_the_state_does():
    """``silent`` is that the proposition does not mention it: money can still come through the general grant."""
    code = _krav() + (ROOT / "site/tvilling/en/words.json").read_text("utf-8")
    assert "uten penger" not in code and "ikke dekket" not in code and "without money" not in code


def test_a_line_nobody_marked_as_unreviewed_stops_the_build(tmp_path: Path):
    assert statedemands.MARKING in failed(built(tmp_path, {**COMMITTED[0], "review_status": "reviewed"}))


def test_the_route_gives_the_changes_and_the_table_and_says_what_they_are(tmp_path: Path):
    body = get(Api(load(built(tmp_path, *COMMITTED[:2]).write(tmp_path / "builds"), tmp_path / "served")), "/v1/state-demands")
    assert len(body["data"]["demands"]) == 2 and body["data"]["grant_changes"][0]["year"] == 2027
    assert STATE_DEMANDS_ARE in json.dumps(body, ensure_ascii=False)


def _krav() -> str:
    return (SRC / "krav.js").read_text("utf-8")


def test_kommune_opens_on_what_the_state_asks_with_the_table_filled():
    """The owner on 29 December 2026: the table already populated, pre-filtered, and a picture that shows it on the landing page."""
    code = _krav()
    assert '[...(KRAV ? ["krav"] : []), ...ids]' in code, "first, and gone in a build without the list"
    for name, n in (("samme-tid.js", 2), ("kart-filter.js", 1)):
        assert (SRC / name).read_text("utf-8").count("...KOMN(") == n, name
    questions = code[code.index("QS.krav = ["): code.index("const krOwnCol")]
    assert re.findall(r'^    id: "(\w+)"', questions, re.M) == ["sum", "penger", "rom", "rapport", "alt"]
    assert questions.count('view: "Oversikt"') == 5 and questions.count("kinds: [") == 4
    assert "Penger: { in: KRBARE }" in questions and "KRBARE = [KRM.extra_cost, KRM.within_budget, KRM.silent]" in code


def test_every_column_a_question_asks_for_is_there():
    code = _krav()
    there = set(re.findall(r'\bh: "([^"]+)"', code)) | {"Kilde"}
    asked = {h for block in re.findall(r"get cols\(\) \{\s*return \[(.*?)\];", code, re.S) for h in re.findall(r'"([^"]+)"', block)}
    assert asked and asked <= there
    assert set(re.findall(r'^    sort: "([^"]+)"', code, re.M)) <= there


def test_the_words_of_every_sorting_are_on_the_page():
    code = _krav()
    block = lambda name: set(re.findall(r"(\w+): \"", re.search(rf"\b{name} = \{{(.*?)\}}", code, re.S).group(1)))  # noqa: E731
    assert block("KRM") == set(statedemands.SAYS)
    assert block("KRE") == set(statedemands.EFFECTS)
    assert block("KRH") == set(statedemands.REACH)
    assert block("KRW") == set(statedemands.WORK)


def test_the_picture_says_what_it_does_not_know():
    code = _krav()
    for words in ("Forskrifter er ikke talt.", "Tre år er for lite til å si om det går opp eller ned.", "Tabellene for 2025 og 2026 er ikke med", "Regjeringens forslag:", "Ikke validert.", "Forslag fra KI"):
        assert words in code, words
    assert "spare" not in code.lower(), "a lower figure is never called a saving"


def test_a_duty_a_program_found_says_so_where_it_stands():
    """Rule 4: rows of data/duties.json in krav.json p have no generated_by, and the page says a program found them and nobody has reviewed them."""
    code = _krav()
    assert "prog: !ai," in code[code.index("...KRAV.p.map("): code.index("...KRAV.c.map(")]
    assert '["Funnet av", r.prog ? "et program. Ikke validert" : null]' in code
    assert "Paragrafer der et program eller KI har funnet en mulig plikt for kommunen. Ikke validert." in code


# What a row of the ministry's table is about (issue #1269): a model's ties, one line for every row, in a file of their own.
TIES = [json.loads(line) for line in (ROOT / "core/publish/drafts/grant_change_ties.jsonl").read_text("utf-8").splitlines()]
WORDS = {(CHANGES["about"]["year"], n): r[0] for n, r in enumerate(CHANGES["rows"], 1)}


def test_every_row_of_the_table_has_one_tie_line_marked_and_without_an_amount():
    assert {(t["year"], t["ordinal"]) for t in TIES} == set(WORDS) and len(TIES) == len(WORDS) == len({t["id"] for t in TIES})
    assert {t["id"]: f for t in TIES if (f := statedemands.tie_faults(t, WORDS))} == {}
    assert {t["review_status"] for t in TIES} == {"unreviewed"} and all(t["generated_by"]["model"] and t["generated_by"]["version"] for t in TIES)
    assert Counter(t["tie"] for t in TIES) == {"none": 20, "section": 5, "act": 1, "law": 1}
    assert not any("kommuner" in t or "fylkeskommuner" in t or re.search(r"kroner|million|\d+ ?000", t["why_nb"]) for t in TIES), "the amounts come from the ministry's table, never from a draft"


@pytest.mark.parametrize(("change", "says"), [({"words": "Plikt til å dele personopplysningar ved skulebytte"}, "row"), ({"ordinal": 99}, "row"), ({"tie": "maybe"}, "tie"), ({"quote": None}, "fields"), ({"act": "2026-06-19-59"}, "fields"),
                                              ({"named_nb": "står ikke i raden"}, "named_nb"), ({"why_nb": "En innsparing for kommunene."}, "why_nb"), ({"section": "§ 25-1"}, "section")])
def test_a_tie_that_says_more_than_its_row_is_named(change: dict, says: str):
    section = next(t for t in TIES if t["tie"] == "section")
    assert statedemands.tie_faults({**section, **change}, WORDS) == [says]
    assert statedemands.tie_faults({**section, "kommuner": 3028}, WORDS) == ["fields: kommuner"]


def test_a_row_with_no_words_for_a_duty_has_no_tie_and_says_why():
    untied = [t for t in TIES if t["tie"] == "none"]
    assert untied and all(t["why_nb"].strip() and t["document_id"] is t["named_nb"] is t["quote"] is None for t in untied)
    assert statedemands.tie_faults({**untied[0], "named_nb": untied[0]["words"]}, WORDS) == ["named_nb"]


def test_the_ties_are_built_beside_the_table_and_find_the_section_and_the_demand(tmp_path: Path):
    tie = {**next(t for t in TIES if t["ordinal"] == 3), "document_id": LAW, "law": "Testloven", "section": "1", "quote": "Loven skal sikre prøving."}
    demand = {**COMMITTED[0], "document_id": LAW, "section": "1 første ledd"}
    build = built(tmp_path, demand, *[tie if t["ordinal"] == 3 else t for t in TIES])
    assert failed(build) == []
    rows = {r["ordinal"]: r for r in build.rows("state_grant_change_tie")}
    assert len(rows) == len(TIES) and rows[3]["section_id"] and rows[3]["words_stand"] is True and rows[3]["demand_ids"] == [demand["id"]]
    assert all(r["mark"].startswith("Koblet av KI (Claude Opus") and r["mark"].endswith("Ikke validert.") for r in rows.values())
    assert rows[1]["tie"] == "none" and rows[1]["section_id"] is None
    modeltext.guard(build, {})
    assert failed(build) == []


@pytest.mark.parametrize("lines", [TIES[1:], [*TIES, {**TIES[0], "id": "grant-change-tie-again"}]])
def test_a_row_without_a_tie_or_with_two_stops_the_build(tmp_path: Path, lines: list):
    build = built(tmp_path, COMMITTED[0], *lines)
    assert "state grant change ties: every row of the table has one line, tied or not" in failed(build)


def test_a_tie_nobody_marked_as_unreviewed_stops_the_build(tmp_path: Path):
    build = built(tmp_path, COMMITTED[0], {**TIES[0], "review_status": "reviewed"}, *TIES[1:])
    assert statedemands.TIE_MARKING in failed(build) and "state_grant_change_tie" not in build.tables


def test_the_route_gives_each_grant_change_its_tie_with_the_mark(tmp_path: Path):
    body = get(Api(load(built(tmp_path, COMMITTED[0], *TIES).write(tmp_path / "builds"), tmp_path / "served")), "/v1/state-demands")
    changes = body["data"]["grant_changes"]
    assert [c["ordinal"] for c in changes] == list(range(1, len(TIES) + 1)) and all(c["tie"]["review_status"] == "unreviewed" and "Ikke validert" in c["tie"]["mark"] for c in changes)
    third = changes[2]
    assert third["kommuner"] == 3028 and third["tie"]["tie"] == "section" and third["tie"]["section_number"] == "25-1" and "kommuner" not in third["tie"]
    assert "Stortinget may have changed them" in json.dumps(body, ensure_ascii=False)


def test_the_page_says_the_amounts_are_a_proposal_and_the_ties_are_ais():
    code = _krav()
    for words in ("Stortinget kan ha endret beløpene da budsjettet ble vedtatt.", "Et beløp er ikke det et krav koster.", '"KI: ikke koblet. "', '"KI kobler til: "', 'madeBy("krav.json g.r"'):
        assert words in code, words
    assert "grant = ([w, v, t])" in code
