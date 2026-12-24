"""The brief of a role (issue #159): the gate, what it stops, the route and the file, and the page #for/<role>."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, ROLE_BRIEFS_ARE, Api
from ogl_publish.export import export
from ogl_publish.kommunebrief import MOVES_MONEY, fingerprint
from ogl_publish.rolebrief import KIND, ROLES
from ogl_publish.steps import rolebrief as step
from ogl_publish.steps.modeltext import MARKS_HELD_BY
from ogl_publish.store import load
from test_kommune_brief import with_briefs
from test_publish import get, make_build

ROOT = Path(__file__).resolve().parents[1]
BRIEFS = [d for d in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if d["kind"] == KIND]


def law(tmp: Path) -> dict:
    """A section in force of the small build, to quote."""
    build = make_build(tmp)
    state = {d["id"]: d["in_force_state"] for d in build.rows("document")}
    return next(s for s in build.rows("section") if state[s["document_id"]] == "in_force" and s["status"] in (None, "in_force") and (s["text"] or "").strip())


def brief(section: dict, **change) -> dict:
    said = lambda kind, *facts: {"kind": kind, "text": "Noe skjer.", "facts": list(facts)}  # noqa: E731
    option = lambda field: {"field": field, "title": "Gjør noe", "gives": "Bra.", "costs": "Tar tid.", "facts": ["lov"]}  # noqa: E731
    return {"id": "role_brief-utreder", "kind": KIND, "role": "utreder", "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
            "headline": said("analyse", "lov"), "summary": [said("fakta", "lov", "side")], "changes": [{"title": "Ny regel", "when": "2027", "status": "vedtatt", "until": None, "fact": said("fakta", "side"), "here": said("analyse", "side")}],
            "patterns": [{"title": "To ting", **said("analyse", "lov", "side")}], "decisions": [{"title": "Hva nå?", "when": "Nå", "why": said("analyse", "lov"), "options": [option("Jus"), option("Teknologi")]}], "unsure": ["Mye."],
            "facts": {"lov": {"section_id": section["id"], "statement": "Loven sier noe.", "passages": [" ".join(section["text"].split()[:4])]}, "side": {"source": "s", "statement": "Siden sier noe.", "passages": ["Noe."]}},
            "sources": {"s": {"publisher": "Etaten", "title": "Siden", "url": "https://example.no/s", "read_on": "2026-12-24"}}, "figures_sha256": fingerprint({}), **change}


def held(tmp: Path, *briefs: dict):
    build = with_briefs(tmp, *briefs)
    step.run(build, {})
    return build


@pytest.fixture(scope="module")
def section(tmp_path_factory) -> dict:
    return law(tmp_path_factory.mktemp("law"))


def test_the_route_and_the_file_give_the_same_with_the_law_quoted(tmp_path: Path, section: dict):
    build = held(tmp_path, brief(section))
    assert build.notes[KIND]["refused"] == [] and {c["check"]: c["passed"] for c in build.checks}[MARKS_HELD_BY[KIND]] is True
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/role-briefs")
    (row,) = body["data"]
    assert row["role"] == "utreder" and row["review_status"] == body["statements"]["review_status"] == "unreviewed" and row["mark"] == "Oppsummert av KI (Prøvemodell 1, 2026-12-24). Ikke validert."
    quoted, page = row["facts"]
    assert quoted["publisher"] == "Lovdata" and quoted["url"].startswith("https://") and quoted["sections"][0]["section_id"] == section["id"] and page["sections"] == [] and page["passages"] == ["Noe."]
    assert json.loads((tmp_path / "dist/data/role_briefs.json").read_text("utf-8")) == body["data"] and json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_role_briefs"] is True
    assert NORWEGIAN[ROLE_BRIEFS_ARE] and NORWEGIAN_SHORT[ROLE_BRIEFS_ARE]


def test_what_the_gate_stops(tmp_path: Path, section: dict):
    def facts(**lov):
        return {**brief(section)["facts"], "lov": {**brief(section)["facts"]["lov"], **lov}}

    cases = {"quote_not_in_law: lov": {"facts": facts(passages=["Ord loven ikke har"])}, "section_not_in_build: lov": {"facts": facts(section_id="section:0")}, "fact_without_quote: lov": {"facts": facts(passages=[])},
             "law_in_another_state: lov": {"facts": facts(in_force_state="not_in_force")}, "role_not_known: kommuneleder": {"role": "kommuneleder"}, "pattern_from_one_source": {"patterns": [{"title": "Én", "kind": "analyse", "text": "Ja.", "facts": ["lov"]}]}}
    for n, (reason, change) in enumerate(cases.items()):
        build = held(tmp_path / str(n), brief(section, **change))
        assert not build.rows(KIND) and build.notes[KIND]["refused"][0]["reasons"] == [reason]


def test_a_brief_without_its_mark_stops_the_build(tmp_path: Path, section: dict):
    build = held(tmp_path, brief(section, review_status="reviewed"))
    assert [c["check"] for c in build.checks if not c["passed"]] == ["role brief: every brief names its model and version, its day and review_status unreviewed"]


def test_every_role_but_the_kommuneleder_has_one_brief_and_a_page():
    assert sorted(b["role"] for b in BRIEFS) == sorted(ROLES)
    front, page = (ROOT / "site/portal/src/front.js").read_text("utf-8"), (ROOT / "site/portal/src/roles.js").read_text("utf-8")
    assert set(re.findall(r'^  (\w+): \{ letter: "\w"', front, re.M)) == {*ROLES, "kommuneleder"}
    for role in ROLES:
        assert re.search(rf'\b{role}: \["', page) and re.search(rf"^    {role}: ", page, re.M), role


def test_the_briefs_offer_ways_across_fields_and_move_no_money():
    for b in BRIEFS:
        assert len(b["decisions"]) >= 2 and all(len({o["field"] for o in d["options"]}) >= 3 for d in b["decisions"]), b["role"]
        assert any(re.search("intelligens|Digital|Data", o["field"]) for d in b["decisions"] for o in d["options"]), b["role"]   # the owner, 24 Dec 2026: show how AI and digital tools can help
        assert not MOVES_MONEY.search(json.dumps(b, ensure_ascii=False)), b["role"]
