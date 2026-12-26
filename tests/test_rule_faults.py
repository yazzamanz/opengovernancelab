"""The possible faults in the rules: what a line has to have, what the build says of it, the route and files, the portal's page and the script that keeps the list."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ogl_publish import plainpages, rulefaults
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, RULE_FAULT_CAVEATS, Api
from ogl_publish.export import export
from ogl_publish.steps import modeltext
from ogl_publish.steps import rulefaults as step
from ogl_publish.store import load
from test_portal_reader import NODE, ROOT, run_reader
from test_publish import LAW, S1, TIES, get, make_build, pack
from test_rundskriv_comments_portal import find, needs_node, render, text

import scripts.rule_faults as keeper

COMMITTED = ROOT / "core/publish/drafts/rule_faults.jsonl"
AI = {"generated_by": {"model": "Prøvemodell", "version": "1"}, "checked_by": {"model": "Annenleser", "version": "2"}}


@pytest.fixture(scope="module")
def words(tmp_path_factory) -> dict:
    """A section of the small law: its document, its place and some of its words."""
    build = make_build(tmp_path_factory.mktemp("words"))
    section = next(s for s in build.rows("section") if s["id"] == S1)
    return {"document_id": LAW, "place": "§ " + section["number"], "quote": " ".join(section["text"].split()[:4])}


def finding(words: dict, **change) -> dict:
    line = {"id": "", "kind": "rule_fault", "type": "henvisning", "weight": 1, "basis": "text_shows", "mentions_kommune": True, "where": {k: words[k] for k in ("document_id", "place")}, "quote": words["quote"],
            "wrong_nb": "Teksten viser til feil sted.", "why_nb": "Leseren finner ikke regelen.", "against": [dict(words)], "against_note_nb": None, "fix": {"from": words["quote"].split()[0], "to": "Nye"},
            "fix_nb": "Bytt ordet.", "coming_nb": None, "written_on": "2026-12-25", **AI, "review_status": "unreviewed", "closed": None, **change}
    return {**line, "id": rulefaults.line_id(line)}


def outside(words: dict, **change) -> dict:
    return finding(words, where={"title": "Rundskriv X-1/20", "publisher": "Prøvedepartementet", "responsible": "Prøvedepartementet", "url": "https://www.example.no/x-1", "place": "side 4", "read_on": "2026-12-20"},
                   quote="Søknaden sendes fylkesmannen.", fix=None, type="instruks", basis="models_agree", weight=2, **change)


def built(tmp_path: Path, *lines: dict):
    build = make_build(tmp_path, drafts=[*TIES, *lines])
    step.run(build, {})
    return build


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


CLOSED = {"how": "fixed", "on": "2027-01-04", "now": "De nye ordene.", "source": "https://lovdata.no/lov/x", "why_nb": "Endret ved ny forskrift."}


def test_what_is_known_of_a_finding_follows_the_words_and_never_a_guess(tmp_path, words):
    gone = finding(words, quote="Ord som ikke står der.", fix=None)
    fixed = finding(words, quote="Andre ord som er borte.", fix=None, closed=CLOSED)
    back = finding(words, type="ordlyd", closed=CLOSED)   # called fixed, but the words stand
    wrong = finding(words, type="tall", closed={**CLOSED, "how": "not_a_fault"})
    build = built(tmp_path, finding(words), gone, fixed, back, wrong, outside(words))
    modeltext.guard(build, {})
    assert failed(build) == []
    rows = {r["id"]: r for r in build.rows("rule_fault")}
    assert {rows[x["id"]]["state"] for x in (finding(words), back, outside(words))} == {"open"}
    assert [rows[x["id"]]["state"] for x in (gone, fixed, wrong)] == ["text_changed", "fixed", "not_a_fault"]
    assert build.notes["rule_fault"]["words_changed_and_not_read_again"] == [gone["id"]]
    law, other = rows[finding(words)["id"]], rows[outside(words)["id"]]
    assert law["section_id"] == S1 and law["against"][0]["stands"] and law["held_on"] and law["responsible"]
    assert other["responsible"] == ["Prøvedepartementet"] and other["held_on"] == "2026-12-20" and other["amendment_nb"] is None


def test_the_correction_can_be_copied_as_one_sentence(words):
    said = rulefaults.amendment(finding(words), "Lov om prøving (prøveloven)")
    assert said.startswith("I lov ") and " om prøving (prøveloven) § " in said and f"«{words['quote']}»" in said and said.endswith("til «Nye».")
    circular = finding(words, where={"title": "Rundskriv X-1/20", "publisher": "P", "responsible": "P", "url": "https://www.example.no/x-1", "place": "side 4", "read_on": "2026-12-20"})
    assert rulefaults.amendment(circular, None).startswith("I «Rundskriv X-1/20», side 4, der det står «")
    assert rulefaults.act("law:2008-06-27-71", "Lov om planlegging og byggesaksbehandling (plan- og bygningsloven)") == "lov 27. juni 2008 nr. 71 om planlegging og byggesaksbehandling (plan- og bygningsloven)"
    assert rulefaults.act("law:1967-02-10-0", "Lov om behandlingsmåten i forvaltningssaker") == "lov 10. februar 1967 om behandlingsmåten i forvaltningssaker"
    assert rulefaults.act("forskrift:2010-03-26-488", "Byggesaksforskriften") == "forskrift 26. mars 2010 nr. 488 «Byggesaksforskriften»"


@pytest.mark.parametrize("change", [{"quote": ""}, {"basis": "sure"}, {"weight": 4}, {"checked_by": None, "basis": "models_agree"}, {"review_status": "reviewed"}, {"generated_by": {"model": "X"}}, {"fix": {"from": "ord som ikke er i sitatet", "to": "x"}},
                                    {"against": [{"document_id": "law:2001-01-01-1", "place": "§ 1", "quote": None}]}, {"closed": {**CLOSED, "now": ""}}, {"where": {"document_id": "lov/2001-01-01-1", "place": "§ 1"}}, {"why_nb": None}])
def test_a_finding_without_its_proof_or_its_marks_stops_the_build(tmp_path, words, change):
    line = {**finding(words), **change}
    line["id"] = rulefaults.line_id(line)
    assert rulefaults.shape_faults(line)
    assert failed(built(tmp_path, line))


def test_the_same_finding_twice_stops_the_build(tmp_path, words):
    assert failed(built(tmp_path, finding(words), finding(words))) == ["rule faults: no finding is there twice"]


@pytest.fixture(scope="module")
def served(tmp_path_factory, words):
    tmp = tmp_path_factory.mktemp("faults")
    build = built(tmp, finding(words), outside(words), finding(words, quote="Andre ord som er borte.", fix=None, closed=CLOSED))
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return database, tmp / "dist"


def test_the_route_the_file_and_the_reader_give_the_same(served):
    database, dist = served
    whole = get(Api(database), "/v1/rule-faults")
    assert [r["state"] for r in whole["data"]] == ["open", "open", "fixed"] and whole["page"]["rows"] == 3 and whole["caveats"] == list(RULE_FAULT_CAVEATS)
    assert json.loads((dist / "data/rule_faults.json").read_text("utf-8")) == whole["data"]
    assert whole["statements"]["review_status"] == "unreviewed" and all(c in NORWEGIAN and len(NORWEGIAN_SHORT[c].split()) <= 20 for c in RULE_FAULT_CAVEATS)
    assert Api(database).answer("GET", "/v1/rule-faults", "state=ukjent")[0] == 400
    if NODE is None:
        return
    asks = [("/rule-faults", {"limit": 200}), ("/rule-faults", {"limit": 1, "after": "1"}), ("/rule-faults", {"responsible": "Prøvedepartementet"}), ("/rule-faults", {"state": "fixed"})]
    for (path, params), mine in zip(asks, run_reader(dist, asks)[0]):
        theirs = json.loads(json.dumps(Api(database).answer("GET", "/v1" + path, "&".join(f"{k}={v}" for k, v in params.items()))[1]))
        assert {k: mine["body"][k] for k in ("data", "page", "caveats", "statements")} == {k: theirs[k] for k in ("data", "page", "caveats", "statements")}


def test_a_build_without_the_list_has_no_route_and_no_file(tmp_path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    assert Api(database).answer("GET", "/v1/rule-faults", "")[0] == 404


def test_the_ordinary_pages_keep_fact_analysis_and_proposal_apart_and_have_one_page_for_each_body(served):
    page = (served[1] / "les/mulige-feil.html").read_text("utf-8")
    assert "Analyse fra KI: Teksten viser til feil sted." in page and "Forslag fra KI: Bytt ordet." in page and "Fra kilden: «" in page and "[Ikke validert]" in page and "Rettet. Kilden sa dette 4.1.2027" in page
    own = (served[1] / "les/mulige-feil-provedepartementet.html").read_text("utf-8")
    assert "Søknaden sendes fylkesmannen." in own and "https://www.example.no/x-1" in own and "Teksten viser til feil sted." in own


@needs_node
def test_a_finding_on_the_portal_shows_the_words_the_analysis_the_proposal_and_who_can_correct_it(served):
    rows = json.loads((served[1] / "data/rule_faults.json").read_text("utf-8"))
    card = render("faultCard", {"__args": [rows[0]]})
    said = text(card)
    for words in ("Fra kildene", "Analyse fra KI", "Forslag fra KI", "Hvem kan rette det", "Teksten viser det", "Prøvemodell 1 og kontrollert av Annenleser 2", "Ikke validert"):
        assert words in said
    assert said.index("Fra kildene") < said.index("Analyse fra KI") < said.index("Forslag fra KI")
    assert text(find(card, "mark")[0]) == rows[0]["fix"]["from"] and rows[0]["amendment_nb"] in said
    assert "Rettet. Kilden sa dette 4.1.2027: «De nye ordene.»" in text(render("faultCard", {"__args": [rows[2]]}))
    changed = text(render("faultCard", {"__args": [{**rows[0], "state": "text_changed"}]}))
    assert "vi vet ikke om feilen er rettet" in changed


@needs_node
def test_every_text_a_button_copies_says_that_ai_wrote_it_and_that_nobody_has_validated_it(served):
    row = next(r for r in json.loads((served[1] / "data/rule_faults.json").read_text("utf-8")) if r["amendment_nb"])
    copied = lambda made, *args: text(render(f"((...given) => el('p', {{}}, {made}(...given)))", {"__args": list(args)}))  # noqa: E731
    mark = "(Forslag fra KI, Prøvemodell 1, 25.12.2026. Ikke validert.)"
    assert copied("faultAmend", row) == f"{row['amendment_nb']} {mark}"
    whole = copied("faultAmends", [row, row], "Prøvedepartementet")
    assert whole.count(mark) == 2 and whole.startswith("Forslag fra KI til endringstekster, Prøvedepartementet. Ikke validert")
    listed = copied("faultsText", [row, row], "")
    assert listed.count("Analyse fra KI: ") == listed.count("Forslag fra KI: ") == listed.count("Skrevet av Prøvemodell 1 og kontrollert av Annenleser 2, 25.12.2026. Ikke validert.") == 2 and row["url"] in listed
    script = (ROOT / "site/portal/src/faults.js").read_text("utf-8")
    assert re.findall(r'copyButton\("[^"]*"(?: \+ [^,]*)?, \(\) => (\w+)\(', script) == ["faultAmend", "faultsText", "faultAmends"] and script.count("copyButton(") == 4   # the three buttons and the function itself


@needs_node
def test_a_spreadsheet_cell_is_never_a_formula(served):
    rows = json.loads((served[1] / "data/rule_faults.json").read_text("utf-8"))
    csv = render("(rows => el('p', {}, faultsCsv(rows)))", {"__args": [[{**rows[0], "quote": '=HYPERLINK("x")'}]]})
    assert "\"'=HYPERLINK(\"\"x\"\")\"" in text(csv)


def test_each_place_that_calls_the_list_faults_in_the_law_says_there_that_they_are_only_possible(served):
    are = "Dette er mulige feil, ikke bekreftede feil."
    for page in ("mulige-feil.html", "mulige-feil-provedepartementet.html"):
        written = (served[1] / "les" / page).read_text("utf-8")
        assert "Feil i lovverket" in re.search(r"<h1[^>]*>(.*?)</h1>", written)[1] and written.index("</h1>") < written.index(are) < written.index("Fra kilden: «")
    script, front = ((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("faults.js", "front.js"))
    assert f'const FAULTS_ARE_POSSIBLE = "{are}";' in script and script.count('"Feil i lovverket"), faultsPossible(), ') == 1 and script.count("name), faultsPossible(), ") == 1
    assert "Dette er en mulig feil, ikke en bekreftet feil." in script and re.search(r'title: "Feil i lovverket"[^\n]*\n\s*limits: "' + re.escape(are), front)
    assert '["Feil i lovverket" + (name ? ", " + name : ""), FAULTS_ARE_POSSIBLE' in script   # the list as it is copied


def test_the_page_and_the_ordinary_pages_use_the_same_words():
    script = (ROOT / "site/portal/src/faults.js").read_text("utf-8")
    first = lambda name: re.search(rf"const {name} = \{{(.*?)\}};", script, re.DOTALL)[1]  # noqa: E731
    assert dict(re.findall(r'(\w+): \["([^"]+)"', first("FAULT_TYPES"))) == plainpages.FAULT_TYPE and set(plainpages.FAULT_TYPE) == set(rulefaults.TYPES)
    for name, words in (("FAULT_WEIGHTS", {str(k): v for k, v in plainpages.FAULT_WEIGHT.items()}), ("FAULT_BASES", plainpages.FAULT_BASIS), ("FAULT_STATES", plainpages.FAULT_STATE)):
        assert dict(re.findall(r'(\w+): "([^"]+)"', first(name))) == words


# ---- the list itself, and the script that keeps it ----

def committed() -> list[dict]:
    return keeper.lines_of(COMMITTED)


def test_every_line_of_the_list_is_as_the_contract_has_it():
    lines = committed()
    assert len(lines) > 900 and [(x["id"], faults) for x in lines if (faults := rulefaults.shape_faults(x))] == [] and len({x["id"] for x in lines}) == len(lines)


def test_the_list_never_calls_a_law_repealed_on_a_guess_and_names_no_kommune_as_the_one_at_fault():
    assert not [x["id"] for x in committed() if re.search(r"\bkommune$", x["where"].get("responsible", ""))]


@pytest.fixture()
def packs(tmp_path) -> Path:
    file = '<html><body><main><article class="legalArticle" data-lovdata-url="NL/lov/2001-01-01-1/§1 a"><h3>§ 1 a. Søknad</h3><article class="legalP">Søknad sendes<sup class="footnotereference">1</sup> fylkesmannen.</article>' \
           '<article class="changesToParent">Endret ved lov.</article></article></main></body></html>'
    pack(tmp_path / keeper.PACKS["law"], {"nl/nl-20010101-001.xml": file})
    pack(tmp_path / keeper.PACKS["forskrift"], {"sf/sf-20020202-0002.xml": "<html><body><main></main></body></html>"})
    return tmp_path


def given(**change) -> dict:
    return {"type": "navn", "weight": 2, "basis": "text_shows", "mentions_kommune": False, "where": {"document_id": "law:2001-01-01-1", "place": "§ 1 a"}, "quote": "Søknad sendes fylkesmannen.", "wrong_nb": "Navnet er gammelt.",
            "why_nb": "Leseren finner ikke mottakeren.", "fix": {"from": "fylkesmannen", "to": "statsforvalteren"}, "fix_nb": "Bytt navnet.", "generated_by": AI["generated_by"], **change}


def test_a_finding_is_added_only_with_words_that_stand_in_the_packs(tmp_path, packs, capsys):
    kept, file = tmp_path / "list.jsonl", tmp_path / "finding.json"
    kept.write_text("", "utf-8")
    run = lambda *more: keeper.main(["--list", str(kept), *more])  # noqa: E731
    file.write_text(json.dumps(given(quote="Søknad sendes ministeren.", fix=None)), "utf-8")
    assert run("add", str(file), "--packs", str(packs)) == 1 and "does not stand" in capsys.readouterr().err
    file.write_text(json.dumps(given()), "utf-8")
    assert run("add", str(file)) == 1 and "--packs" in capsys.readouterr().err
    assert run("add", str(file), "--packs", str(packs)) == 0 and rulefaults.shape_faults(keeper.lines_of(kept)[0]) == []
    assert run("add", str(file), "--packs", str(packs)) == 1 and "already" in capsys.readouterr().err


def test_a_finding_is_closed_as_fixed_only_when_the_new_words_have_been_read(tmp_path, packs, capsys):
    kept, file = tmp_path / "list.jsonl", tmp_path / "finding.json"
    kept.write_text("", "utf-8")
    file.write_text(json.dumps(given()), "utf-8")
    assert keeper.main(["--list", str(kept), "add", str(file), "--packs", str(packs)]) == 0
    [line] = keeper.lines_of(kept)
    close = ["--list", str(kept), "close", line["id"], "--how", "fixed", "--now", "Søknad sendes statsforvalteren.", "--source", "https://lovdata.no/lov/2001-01-01-1", "--why", "Navnet er byttet.", "--on", "2027-01-04", "--packs", str(packs)]
    assert keeper.report([line], keeper.texts(packs, {"law:2001-01-01-1"}), keeper.date(2027, 1, 4))["words_changed"] == []
    assert keeper.main(close) == 1 and "still stand" in capsys.readouterr().err
    pack(packs / keeper.PACKS["law"], {"nl/nl-20010101-001.xml": '<html><body><main><article class="legalArticle" data-lovdata-url="NL/lov/2001-01-01-1/§1a">Søknad sendes statsforvalteren.</article></main></body></html>'})
    [changed] = keeper.report([line], keeper.texts(packs, {"law:2001-01-01-1"}), keeper.date(2027, 1, 4))["words_changed"]
    assert changed["corrected_as_proposed"] and changed["text_now"] == "Søknad sendes statsforvalteren."
    assert keeper.main(close) == 0 and keeper.lines_of(kept)[0]["closed"]["now"] == "Søknad sendes statsforvalteren."


def test_a_source_outside_the_packs_is_listed_for_reading_by_hand_with_its_age(words):
    [row] = keeper.report([outside(words)], {}, keeper.date(2026, 12, 27))["to_open_by_hand"]["www.example.no"]
    assert row["days_since"] == 7 and row["quote"] == "Søknaden sendes fylkesmannen."
