"""The brief of a role (issue #159): the gate, what it stops, the route and the file, and the page #for/<role>."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, ROLE_BRIEFS_ARE, Api
from ogl_publish.export import export
from ogl_publish.kommunebrief import fingerprint
from ogl_publish.rolebrief import KIND, ROLES
from ogl_publish.steps import rolebrief as step
from ogl_publish.steps.modeltext import MARKS_HELD_BY
from ogl_publish.store import load
from test_kommune_brief import with_briefs
from test_portal_start import STAND_IN
from test_publish import get, make_build

ROOT = Path(__file__).resolve().parents[1]
BRIEFS = [d for d in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if d["kind"] == KIND]


def law(tmp: Path) -> dict:
    """A section of the small build, to quote."""
    build = make_build(tmp)
    return next(s for s in build.rows("section") if s["status"] in (None, "in_force") and (s["text"] or "").strip())


def brief(section: dict, **change) -> dict:
    said = lambda kind, *facts: {"kind": kind, "text": "Noe skjer.", "facts": list(facts)}  # noqa: E731
    option = lambda field: {"field": field, "title": "Gjør noe", "gives": "Bra.", "costs": "Tar tid.", "facts": ["lov"]}  # noqa: E731
    return {"id": "role_brief-utreder", "kind": KIND, "role": "utreder", "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
            "headline": said("analyse", "lov"), "summary": [said("fakta", "lov", "side")], "changes": [{"title": "Ny regel", "when": "2027", "status": "vedtatt", "until": None, "fact": said("fakta", "side"), "here": said("analyse", "side")}],
            "patterns": [{"title": "To ting", **said("analyse", "lov", "side")}], "decisions": [{"title": "Hva nå?", "when": "Nå", "why": said("analyse", "lov"), "options": [option("Jus"), option("Teknologi")]}], "unsure": ["Mye."],
            "facts": {"lov": {"section_id": section["id"], "statement": "Loven sier noe.", "passages": [" ".join(section["text"].split()[:4])]}, "side": {"source": "s", "statement": "Siden sier noe.", "passages": ["Siden sier noe om saken."]}},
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
    assert quoted["publisher"] == "Lovdata" and quoted["url"].startswith("https://") and quoted["sections"][0]["section_id"] == section["id"] and page["sections"] == [] and page["passages"] == ["Siden sier noe om saken."]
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


def test_a_brief_may_propose_to_move_money_between_budgets(tmp_path: Path, section: dict):
    """The owner on 25 Dec 2026 took back the "no" to such proposals."""
    made = brief(section)
    made["decisions"][0]["options"][0]["title"] = "Flytt penger fra skolen til omsorgen"
    build = held(tmp_path, made)
    assert build.notes[KIND]["refused"] == [] and len(build.rows(KIND)) == 1


def test_a_brief_without_its_mark_stops_the_build(tmp_path: Path, section: dict):
    build = held(tmp_path, brief(section, review_status="reviewed"))
    assert [c["check"] for c in build.checks if not c["passed"]] == ["role brief: every brief names its model and version, its day and review_status unreviewed"]


def test_every_role_but_the_kommuneleder_has_one_brief_and_a_page():
    assert sorted(b["role"] for b in BRIEFS) == sorted(ROLES)
    front, page = (ROOT / "site/portal/src/front.js").read_text("utf-8"), (ROOT / "site/portal/src/roles.js").read_text("utf-8")
    assert set(re.findall(r'^  (\w+): \{ letter: "\w"', front, re.M)) == {*ROLES, "kommuneleder"}
    for role in ROLES:
        assert re.search(rf'\b{role}: \["', page) and re.search(rf"^    {role}: ", page, re.M), role


def test_the_briefs_offer_ways_across_fields():
    for b in BRIEFS:
        assert len(b["decisions"]) >= 2 and all(len({o["field"] for o in d["options"]}) >= 3 for d in b["decisions"]), b["role"]
        assert any(re.search("intelligens|Digital|Data", o["field"]) for d in b["decisions"] for o in d["options"]), b["role"]   # the owner, 24 Dec 2026: show how AI and digital tools can help


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_page_draws_the_brief_with_its_mark_and_a_lost_request_is_not_told_as_nothing_there(tmp_path: Path, section: dict):
    build = held(tmp_path, brief(section))
    body = get(Api(load(build.write(tmp_path / "builds"), tmp_path / "served")), "/v1/role-briefs")
    parts = "\n;\n".join((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("core.js", "ki.js", "lists.js", "decision.js", "brief.js", "roles.js", "front.js"))
    api = "const api = async () => { throw"
    assert api in STAND_IN
    run = STAND_IN.replace(api, "let answer = null; const api = async path => { if (answer && answer[path]) return answer[path]; throw answer ? new Error('404') : Object.assign(new Error('502'), { failed: true }); throw") + parts + """
;(async () => {
  const page = async role => { const p = rolePage.parts(role); await p.done; return p.nodes.map(text); };
  const out = { lost: await page("utreder"), none: rolePage.parts("kommuneleder") };
  answer = { "/role-briefs": BODY }; out.drawn = await page("utreder"); out.other = await page("jurist");
  process.stdout.write(JSON.stringify(out));
})();""".replace("BODY", json.dumps(body))
    (tmp_path / "run.js").write_text(run, "utf-8")
    done = subprocess.run(["node", str(tmp_path / "run.js")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-3000:]
    out = json.loads(done.stdout)
    assert out["none"] is None and all("Vi fikk ikke hentet" in part and "Det betyr ikke at noe mangler" in part for part in out["lost"])
    drawn = out["drawn"][0]
    for words in ("Prøvemodell", "Ikke validert", "Hva nå?", "Gjør noe", "Bra.", "Tar tid.", "Loven sier noe.", "Etaten"):
        assert words in drawn, words
    assert out["other"][0] == "Dette bygget har ingen oppsummering for denne rollen."


def test_the_first_decision_stands_open_and_not_the_ground_under_a_claim():
    """The claims and the ground under each are the first column of the box, and the decisions the last (#583 put folds in the first)."""
    drawn = (ROOT / "site/portal/src/brief.js").read_text("utf-8").split('class: "ki-top"', 1)[1]
    assert drawn.index("b.summary.map") < drawn.index("Dette må dere ta stilling til")
    assert 'box.querySelector(".ki-top > :last-child details")' in (ROOT / "site/portal/src/roles.js").read_text("utf-8")
