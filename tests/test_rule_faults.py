"""The possible faults in the rules: what a line has to have, what the build says of it, the route and files, the portal's page and the script that keeps the list."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ogl_publish import plainpages, rulefaults
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, OUTDATED_FAULTS, RULE_FAULT_CAVEATS, Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.steps import modeltext, outdatedreferences
from ogl_publish.steps import rulefaults as step
from ogl_publish.store import load
from test_portal_kommune import needs_chrome
from test_portal_reader import NODE, ROOT, run_reader
from test_portal_short_note import copies, run_in_chrome
from test_publish import LAW, LOVTIDEND, S1, TIES, get, make_build, pack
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
    noted = render("faultCard", {"__args": [{**rows[0], "against_note_nb": "Funnet av noen (https://example.org/a?b=1&c=r:2) og lest her."}]})
    assert "https://example.org/a?b=1&c=r:2" in [a["attrs"].get("href") for a in find(noted, "a")] and "Funnet av noen (se kilden" in text(noted) and "https://example.org" not in text(noted)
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
    assert listed.count(f"{MARK} {row['wrong_nb']}") == listed.count(MARK.replace("Analyse", "Forslag") + " ") == listed.count("Skrevet av Prøvemodell 1 og kontrollert av Annenleser 2, 25.12.2026. Ikke validert.") == 2 and row["url"] in listed
    assert "Status: " not in listed
    closed = {"how": "not_a_fault", "on": "2026-12-27", "now": "Ordene.", "source": "https://example.org/kilde", "why_nb": "Teksten var ment slik."}
    listed = copied("faultsText", [{**row, "state": "not_a_fault", "closed": closed}, {**row, "state": "text_changed", "closed": None}], "")
    assert "Status: Ikke en feil likevel. Teksten var ment slik. (27.12.2026, https://example.org/kilde)" in listed and "Status: Teksten er endret. Vi har ikke lest den nye teksten ennå." in listed
    assert listed.index("Status: Ikke en feil likevel") < listed.index(MARK)
    script = (ROOT / "site/portal/src/faults.js").read_text("utf-8")
    assert re.findall(r'copyButton\("[^"]*"(?: \+ [^,]*)?, \(\) => (\w+)\(', script) == ["faultAmend", "faultsText", "faultAmends"] and script.count("copyButton(") == 4   # the three buttons and the function itself


# ---- the mark beside AI's words, on the page and in every copy (issue #975) ----

MARK = "Analyse fra KI (Prøvemodell 1, 25.12.2026). Ikke validert."


@needs_node
def test_each_analysis_has_the_model_the_day_and_not_validated_beside_it(served):
    rows = json.loads((served[1] / "data/rule_faults.json").read_text("utf-8"))
    serious, lesser = (next(r for r in rows if r["weight"] == w and r["state"] == "open") for w in (1, 2))
    line = lambda r: " ".join(text(find(render("faultLine", {"__args": [r]}), "summary")[0]).split())  # noqa: E731
    assert f"{MARK} Kan gi feil svar {serious['wrong_nb']}" in line(serious) and line(serious).count("Kan gi feil svar") == 1   # the weight is AI's too, so it stands after the mark
    assert f"{MARK} {lesser['wrong_nb']}" in line(lesser)
    parts = {text(find(d, "p")[0]) for d in find(render("faultCard", {"__args": [{**serious, "coming_nb": "Endres snart."}]}), "div") if d["attrs"].get("class") in ("fault-part fault-analyse", "fault-part fault-forslag")}
    assert parts == {f"{kind} fra KI Prøvemodell 1, 25.12.2026. Ikke validert." for kind in ("Analyse", "Forslag")}
    assert "Gjengitt av KI (Prøvemodell 1, 25.12.2026). Ikke validert. Endres snart." in text(render("faultCard", {"__args": [{**serious, "coming_nb": "Endres snart."}]}))


@needs_node
def test_a_mark_for_many_findings_names_every_model_with_its_first_and_last_day():
    said = lambda rows: text(render("(rows => el('p', {}, faultMarkAll(rows)))", {"__args": [rows]}))  # noqa: E731
    one, other = {"generated_by": AI["generated_by"]}, {"generated_by": AI["checked_by"]}
    assert said([{**one, "written_on": "2026-12-27"}, {**one, "written_on": "2026-12-25"}, {**other, "written_on": "2026-12-26"}]) == " Analyse fra KI (Prøvemodell 1, 25.12.2026 til 27.12.2026; Annenleser 2, 26.12.2026). Ikke validert."
    assert said([]) == ""


def test_the_analysis_is_put_on_the_page_only_together_with_its_mark():
    """Every place in the page's code that takes the analysis out of a row. A new one has to carry the mark, and is then added here."""
    src = ROOT / "site/portal/src"
    script = (src / "faults.js").read_text("utf-8")
    marked = ("FAULT_WEIGHTS[r.weight]), \" \"] : null, r.wrong_nb];", 'faultMark(r) + " " + r.wrong_nb', 'say("analyse", el("p", {}, r.wrong_nb)')   # faultSaid, which begins with the mark, the list as text, and the card's part, which has the mark at its head
    unshown = ("r.quote, r.wrong_nb, r.why_nb", "r.quote, r.wrong_nb, r.fix_nb")   # the spreadsheet, which has a column for who wrote it, and the words the search looks in
    assert all(script.count(place) == 1 for place in marked + unshown) and script.count("wrong_nb") == 5
    picture = (src / "faults_picture.js").read_text("utf-8")
    assert "wrong_nb" not in picture and "faultSaid(one)" in picture


@needs_chrome
def test_the_three_summaries_and_their_shortcuts_count_only_open_findings(tmp_path, words):
    rejected = finding(words, type="tall", closed={**CLOSED, "how": "not_a_fault"})
    build = built(tmp_path, finding(words), finding(words, type="ordlyd"), outside(words), rejected)
    page = run_in_chrome(tmp_path, "portal_fault_counts_run.html", build=build)
    assert (page["all"], page["rejected"], page["lead"]) == (4, 1, 3)
    assert page["sums"] == [page["lead"]] * 3
    for category, selected, shown, button, status, found in page["picks"]:
        assert selected == category
        assert button == ("Vis den i listen" if shown == 1 else f"Vis de {shown} i listen")
        assert (status, found) == ("open", shown)


@needs_chrome
def test_the_short_and_the_full_copy_of_the_page_keep_the_marks(tmp_path, words):
    alone = finding(words)
    pages = copies(built(tmp_path, alone, outside(words), finding(words, quote="Andre ord som er borte.", fix=None, closed=CLOSED)), tmp_path, {"list": "mulige-feil", "body": "mulige-feil/hos/Prøvedepartementet", "alone": "mulige-feil/" + alone["id"].removeprefix("rule-fault-")})
    for page, copy in pages.items():
        for way, said in copy.items():
            assert MARK in said, (page, way)
        for way in ("all", "allHtml"):
            said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", copy[way]))
            # Each analysis has its own mark right before it, with no more than the weight between.
            bare = re.sub(rf"(?:{re.escape(MARK)}|\[?Analyse fra KI\]? {re.escape(MARK.split('(')[1].replace(')', ''))}) (?:\[?(?:Kan gi feil svar|Sender leseren feil|Bør ryddes)\]? )?Teksten viser til feil sted\.", "", said)
            assert bare != said and "Teksten viser til feil sted." not in bare, (page, way)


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
    picture = (ROOT / "site/portal/src/faults_picture.js").read_text("utf-8")
    harms = dict(re.findall(r'(\w+): \["([^"]+)"', re.search(r"const FAULT_HARMS = \{(.*?)\};", picture, re.DOTALL)[1]))
    assert harms == plainpages.FAULT_HARM and tuple(harms) == rulefaults.HARMS
    # What a kind of harm means is said for every source, not only for a circular, and a dot says which rule it is when the mouse rests on it.
    assert "rundskriv" not in picture and "bli værende for lenge" in picture and 'svg("title", {}, faultPlace(d.row))' in picture


# ---- the picture at the top of the page (issue #941) ----

HARM = {"kind": "money", "sorted_on": "2026-12-27", "generated_by": {"model": "Prøvemodell", "version": "1"}}


def many(counts: dict[tuple[int, str], int], **more) -> list[dict]:
    """Rows as the page has them: so many of each weight and type."""
    return [{"id": f"rule-fault-{w}{t}{n}", "weight": w, "type": t, "basis": "text_shows", "state": "open", "source_kind": "law", "title": "Prøveloven", "place": f"§ {n}", "wrong_nb": "Galt.", "why_nb": "Derfor.", "mentions_kommune": n == 0, "harm": None, **more}
            for (w, t), size in counts.items() for n in range(size)]


@needs_node
@pytest.mark.parametrize("counts", [{(1, "henvisning"): 25, (1, "instruks"): 15, (2, "henvisning"): 300, (2, "navn"): 64, (3, "navn"): 300, (3, "ordlyd"): 252}, {(1, "tall"): 1}, {(3, "navn"): 5}, {(1, "tall"): 3, (3, "navn"): 2000}])
def test_the_triangle_has_one_dot_for_each_fault_none_on_top_of_another_and_the_serious_ones_highest(counts):
    rows = many(counts)
    drawn = json.loads(text(render("(rows => el('p', {}, JSON.stringify(faultDots(rows))))", {"__args": [rows]})))
    dots = drawn["dots"]
    assert sorted(d["row"]["id"] for d in dots) == sorted(r["id"] for r in rows) and len({(round(d["x"], 2), round(d["y"], 2)) for d in dots}) == len(rows)
    assert all(d["r"] <= d["x"] <= drawn["width"] - d["r"] and d["r"] <= d["y"] <= drawn["height"] for d in dots)
    heights = {w: [d["y"] for d in dots if d["row"]["weight"] == w] for w in (1, 2, 3)}
    present = [w for w in (1, 2, 3) if heights[w]]
    assert all(max(heights[a]) < min(heights[b]) for a, b in zip(present, present[1:])) and all(drawn["levels"][str(w)]["count"] == len(heights[w]) for w in (1, 2, 3))


@needs_node
def test_the_picture_gives_its_numbers_in_words_and_says_what_ai_has_judged():
    rows = [*many({(1, "tall"): 2}, harm=HARM), *many({(1, "logikk"): 1, (3, "navn"): 4})]
    picture = render("faultPicture", {"__args": [rows, None]})
    said, buttons = text(picture), [text(b) for b in find(picture, "button")]
    assert "7 mulige feil, én prikk for hver" in said and {"3Kan gi feil svar", "4Bør ryddes", "Tall 2", "Navn på organ 4", "2Feil beløp"} <= set(buttons) and not any("Sender leseren feil" in b for b in buttons)
    assert "1 er ikke sortert ennå." in said and "er vurdert av KI (Prøvemodell 1, 27.12.2026). Ikke validert" in said
    nobody = text(render("faultPicture", {"__args": [many({(1, "logikk"): 1}), None]}))
    assert "Hva kan gå galt" not in nobody and "Hvor alvorlig en feil er, er vurdert av KI. Ikke validert" in nobody
    assert find(picture, "svg")[0]["attrs"]["aria-label"].startswith("Trekant med én prikk")


@needs_node
def test_what_can_go_wrong_is_marked_as_ais_wherever_it_stands(tmp_path, words):
    build = built(tmp_path, finding(words, harm=HARM))
    (row,) = build.rows("rule_fault")
    assert failed(build) == [] and row["harm"] == HARM and build.notes["rule_fault"]["can_give_a_wrong_answer_and_not_sorted"] == []
    assert "Hva kan gå galt, sortert av KI (Prøvemodell 1, 27.12.2026): Feil beløp." in text(render("faultCard", {"__args": [row]}))
    export(load(build.write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", ROOT / "site" / "portal")
    assert "Hva kan gå galt, sortert av KI (Prøvemodell 1, 27.12.2026): Feil beløp." in (tmp_path / "dist/les/mulige-feil.html").read_text("utf-8")


def test_a_finding_nobody_has_sorted_never_stops_the_build(tmp_path, words):
    build = built(tmp_path, finding(words))
    assert failed(build) == [] and build.rows("rule_fault")[0]["harm"] is None and len(build.notes["rule_fault"]["can_give_a_wrong_answer_and_not_sorted"]) == 1


@pytest.mark.parametrize("change", [{"harm": {**HARM, "kind": "død"}}, {"harm": {**HARM, "generated_by": {}}}, {"harm": {**HARM, "sorted_on": "i går"}}, {"harm": HARM, "weight": 2}])
def test_what_can_go_wrong_without_its_marks_or_on_a_lesser_fault_is_not_let_in(words, change):
    assert rulefaults.shape_faults(finding(words, **change)) == ["harm"]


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


def test_words_in_an_annex_are_looked_for_in_the_whole_document_and_words_in_a_section_only_there(packs):
    annex = "<html><body><main><article class=\"legalArticle\" data-lovdata-url=\"SF/forskrift/2003-03-03-3/§1\">§ 1. Forbud.</article><section><h3>Vedlegg 1</h3><p>Unntaket utløper 31. juni 2027</p></section></main></body></html>"
    pack(packs / keeper.PACKS["forskrift"], {"sf/sf-20030303-0003.xml": annex})
    found = keeper.texts(packs, {"forskrift:2003-03-03-3"})
    assert keeper.stands(found, "forskrift:2003-03-03-3", "Vedlegg 1", "utløper 31. juni 2027")
    assert not keeper.stands(found, "forskrift:2003-03-03-3", "Vedlegg 1", "utløper 30. juni 2027")
    assert not keeper.stands(found, "forskrift:2003-03-03-3", "§ 1", "utløper 31. juni 2027")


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


def test_a_finding_in_a_repealed_text_is_closed_with_the_words_that_repeal_it(tmp_path, packs, capsys):
    kept, file = tmp_path / "list.jsonl", tmp_path / "finding.json"
    kept.write_text("", "utf-8")
    file.write_text(json.dumps(given()), "utf-8")
    assert keeper.main(["--list", str(kept), "add", str(file), "--packs", str(packs)]) == 0
    [line] = keeper.lines_of(kept)
    close = ["--list", str(kept), "close", line["id"], "--how", "fixed", "--now", "Lov 1. januar 2001 nr. 1 oppheves.", "--source", "https://lovdata.no/lov/2026-12-18-9", "--why", "Loven er opphevet.", "--on", "2027-01-04", "--packs", str(packs)]
    there = [*close, "--now-in", "law:2026-12-18-9"]
    assert keeper.main(there) == 1 and "still stand" in capsys.readouterr().err
    page = '<html><body><main><article class="legalArticle" data-lovdata-url="NL/lov/{0}/§1">{1}</article></main></body></html>'
    pack(packs / keeper.PACKS["law"], {"nl/nl-20010101-001.xml": page.format("2001-01-01-1", "Andre ord.")})
    assert keeper.main(there) == 1 and "still in the packs" in capsys.readouterr().err
    pack(packs / keeper.PACKS["law"], {"nl/nl-20020202-002.xml": page.format("2002-02-02-2", "En annen lov.")})
    assert keeper.main(close) == 1 and "do not stand in the document" in capsys.readouterr().err
    assert keeper.main(there) == 1 and "do not stand in law:2026-12-18-9" in capsys.readouterr().err  # Norsk Lovtidend is not there
    pack(packs / "lovtidend-avd1-2026.tar.bz2", {"lti/2026/nl-20261218-009.xml": "<html><body><main><p>Lov 1. januar 2001 nr. 1 oppheves.</p></main></body></html>"})
    assert keeper.main([*there[:-1], "law:2026-12-18-8"]) == 1 and keeper.lines_of(kept)[0]["closed"] is None
    assert keeper.main(there) == 0 and keeper.lines_of(kept)[0]["closed"]["now"] == "Lov 1. januar 2001 nr. 1 oppheves."


def test_a_source_outside_the_packs_is_listed_for_reading_by_hand_with_its_age(words):
    [row] = keeper.report([outside(words)], {}, keeper.date(2026, 12, 27))["to_open_by_hand"]["www.example.no"]
    assert row["days_since"] == 7 and row["quote"] == "Søknaden sendes fylkesmannen."


# --- the findings about a reference a program found (issue #554) ----------------------------------------------------

@pytest.mark.parametrize("quote, words, citation, same", [
    ("Søknaden følger loven § 3 og gebyret", "Søknaden følger loven § 3 og gebyret i forskriften.", "loven § 3", True),
    ("Først dette. Søknaden følger loven § 3", "Søknaden følger loven § 3 og gebyret", "loven § 3", True),        # each reaches further than the other
    ("Klagen følger loven § 3 og fristen", "Søknaden følger loven § 3 og gebyret i forskriften.", "loven § 3", False),   # the same provision, cited in another sentence
    ("loven § 3 ikke, men loven § 3 her", "Bruk loven § 3 ikke, men loven § 3 her.", "loven § 3", True),
    ("Unntaket i § 6 annet ledd og § 6 a gjelder", "Unntaket i § 6 annet ledd og § 6 a gjelder ikke.", "§ 6 a", True),     # "§ 6 a" begins in "§ 6 annet ledd" too
    ("reglene i § 6 a gjelder", "Unntaket i § 6 annet ledd og reglene i § 6 a gjelder ikke.", "§ 6 a", True),
    ("Søknaden følger loven", "Søknaden følger loven § 3 og gebyret", "loven § 3", False),
    ("Søknaden", "Søknaden", "", False),
])
def test_a_finding_is_about_a_reference_only_when_it_has_that_very_citation(quote, words, citation, same):
    assert rulefaults.is_about({"quote": quote, "fix": None, "wrong_nb": "Noe er galt."}, words, citation) is same


@pytest.mark.parametrize("citation, change, wrong, same", [
    ("forskrift av 27. november 1991 nr. 757", "§ 6-47-25", "Paragrafene fikk nye numre. § 6-47-25 handler nå om noe annet.", False),   # the quote holds it, and nothing is said of it
    ("§ 6-47-25", "§ 6-47-25", "Paragrafene fikk nye numre.", True),
    ("skatteloven § 6-47-25", "§ 6-47-25 første ledd", "Paragrafene fikk nye numre.", True),                      # the words to change reach further than the citation
    ("skatteloven § 6-47-25", "avtaler", "Dagens § 6-47-25 handler om noe annet.", True),                             # the analysis names the section
    ("skatteloven § 6-47-25", "avtaler", "Dagens § 6-47-2 handler om noe annet.", False),
])
def test_a_second_citation_in_the_quote_that_nothing_is_wrong_with_is_not_tied(citation, change, wrong, same):
    text = "For avtaler etter forskrift av 27. november 1991 nr. 757 gjelder skatteloven § 6-47-25 første ledd."
    assert rulefaults.is_about({"quote": text, "fix": {"from": change, "to": "x"}, "wrong_nb": wrong}, text, citation) is same


def test_the_same_number_in_another_act_later_in_the_sentence_is_not_tied():
    """From forskrift 2015-06-26-800 § 10: the row is about the act's § 5, and the finding about the regulation's own."""
    text = "Ved overtredelse av loven § 5, forskriften her § 2 annet ledd, § 4 og § 5 kan det gis gebyr."
    line = {"quote": "forskriften her § 2 annet ledd, § 4 og § 5", "fix": {"from": "§ 2 annet ledd, § 4 og § 5", "to": "§ 3"}, "wrong_nb": "Paragrafene fikk nye nummer. § 4 og § 5 er andre regler nå."}
    assert not rulefaults.is_about(line, text, "§ 5") and rulefaults.is_about(line, text, "§ 4")


def reference(said: dict, n: int, **change) -> dict:
    return {"id": "outdated:" + str(n) * 20, "document_id": LAW, "section_id": S1, "kind": "document_not_in_packs", "cited_document_id": "law:1983-03-04-3", "cited_section_id": None, "cited_paths": ["lov/1983-03-04-3"],
            "citation": " ".join(said["quote"].split()[:2]), "words": "Før det. " + said["quote"] + " og mer.", "links": 1, "evidence": None, "lovdata_footnotes": [], "set_aside": None, "mentions_kommune": False, "in_sample": False,
            "method": outdatedreferences.METHOD, "method_version": 1, "review_status": "unreviewed", **change}


@pytest.fixture(scope="module")
def tied(tmp_path_factory, words):
    tmp = tmp_path_factory.mktemp("tied")
    shut = finding(words, quote=" ".join(words["quote"].split()[:3]), fix=None, closed={**CLOSED, "how": "not_a_fault"})
    build = make_build(tmp, drafts=[*TIES, finding(words), finding(words, type="ordlyd"), shut])
    build.inputs.append(Input(name=outdatedreferences.INPUT, path=str(ROOT / "LICENSE"), **LOVTIDEND))
    build.input_sha256[outdatedreferences.INPUT] = "0" * 64
    build.add(outdatedreferences.OUTDATED_REFERENCE, [reference(words, 1), reference(words, 2, words="En annen setning med " + " ".join(words["quote"].split()[:2]) + " i.")])
    step.run(build, {})
    assert failed(build) == []
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return build, database, tmp / "dist", finding(words)["id"], shut["id"]


def test_a_reference_leads_to_the_findings_about_it_and_a_closed_one_is_kept_in_the_data_alone(tied):
    build, database, dist, open_one, shut = tied
    assert {(t["reference_id"][-1], t["fault_id"]) for t in build.rows("outdated_reference_fault")} == {("1", open_one), ("1", shut)}   # not the one about the wording, and not row 2
    assert build.notes["rule_fault"]["outdated_references"] == {"laws": {"on_the_list": 1, "not_on_the_list": 1}, "regulations": {"on_the_list": 0, "not_on_the_list": 0}}
    whole = get(Api(database), "/v1/outdated-references")
    assert {r["id"][-1]: r["faults"] for r in whole["data"]} == {"1": [open_one], "2": []} and whole["page"]["with_faults"] == 1 and OUTDATED_FAULTS in whole["caveats"]
    if NODE is not None:
        mine = run_reader(dist, [("/outdated-references", {"limit": 50})])[0][0]["body"]
        assert {k: mine[k] for k in ("data", "page", "caveats")} == json.loads(json.dumps({k: whole[k] for k in ("data", "page", "caveats")}))
    page = (dist / "les/utdaterte-henvisninger.html").read_text("utf-8")
    assert page.count("../#mulige-feil/" + open_one.removeprefix("rule-fault-")) == 1 and "For 1 av dem har KI skrevet" in page and "Det er ikke validert." in page


@needs_node
def test_the_page_says_that_ki_has_read_a_reference_and_leads_to_what_it_wrote(tied):
    rows = json.loads((tied[2] / "data/outdated_references.json").read_text("utf-8"))
    first, second = (r for r in find(render("outdatedTable", {"__args": [rows]}), "tr") if find(r, "td"))
    first, second = (first, second) if "KI har lest den" in text(first) else (second, first)
    assert "#mulige-feil/" + tied[3].removeprefix("rule-fault-") in [a["attrs"].get("href") for a in find(first, "a")] and "Ikke validert" in text(first)
    assert "KI har lest den" not in text(second)
    assert "For 1 av dem har KI skrevet hva den mener er galt" in text(render("outdatedProgress", {"__args": [rows]}))
    assert "har KI skrevet" not in text(render("outdatedProgress", {"__args": [[dict(r, faults=[]) for r in rows]]}))
