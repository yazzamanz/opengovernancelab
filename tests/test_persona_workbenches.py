"""The personas' workbenches: the list of requirements and the battery that walks them (`scripts/workbench_tasks.mjs`).

The list is held together, the judging of a copied text is run in node on texts made here, and the whole battery is run on a
small exported build with made-up figures: once on the page as it is, and on copies of it broken in one way each, so that it is
known that the battery finds the fault. Without node and Playwright the browser tests are skipped.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_ontology.services.compliance import fingerprint
from ogl_publish import api, factwords
from ogl_publish.build import Build, Input, sha256_of
from ogl_publish.decisionsheet import sections_fingerprint
from ogl_publish.export import export
from ogl_publish.plainpages import AUDIT_UNREAD
from ogl_publish.portal import page as portal_page
from ogl_publish.portal import served as portal_files
from ogl_publish.steps import decisionsheet, ministries, ministrybrief, ministryissue
from ogl_publish.store import load

import test_publish
from node_script import run_node
from test_accessibility_check import NODE, Quiet, needs_browser
from test_decision_sheet import sheet as decision_sheet
from test_kommune_brief import held, with_briefs
from test_meeting import on_small_build
from test_ministry import HOD, audit, brief, built, figures_of
from test_ministry_issues import FACTS, PROPOSALS, REQUESTS, TOPICS, draft as issue_draft, issue, words_read
from test_publish import S2, small_graph
from test_service_ideas import idea
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "workbench_tasks.mjs"
CODE = SCRIPT.read_text("utf-8")
PAGE = (ROOT / "site" / "portal" / "src" / "workbench.js").read_text("utf-8")
WAYS = re.search(r"const workbenchWays = .+?\n}\)\(\);\n", (ROOT / "site/portal/src" / "workbench_ways.js").read_text("utf-8"), re.S).group(0)
LIST = json.loads((ROOT / "core" / "ontology" / "lab" / "persona_workbenches" / "workbenches.json").read_text("utf-8"))
PERSONAS = LIST["personas"]
STEPS = {"issue", "analysis", "alternatives", "text"}


def test_every_persona_has_an_issue_a_decision_an_outcome_the_four_steps_and_its_cases():
    assert [p["issue_number"] for p in PERSONAS] == [160, 161, 162, 163, 163, 163, 163, 647, 753, 851, 851]
    needs = [r["id"] for r in LIST["requirements"]]
    assert needs == [f"W-{n:02}" for n in range(1, len(needs) + 1)] and {r["step"] for r in LIST["requirements"]} >= STEPS
    for p in PERSONAS:
        assert p["key_issue"] and p["decision"] and p["outcome"] and p["paste_into"] and p["evidence"], p["id"]
        assert set(p["steps"]) == STEPS and len(p["cases"]) >= 2, p["id"]
        assert all(set(c["proves"]) <= set(needs) and c["passes"] for c in p["cases"]), p["id"]
    ids = [c["id"] for p in PERSONAS for c in p["cases"]]
    assert len(ids) == len(set(ids))


def test_the_list_is_marked_as_an_unreviewed_draft_and_says_that_the_outcomes_are_assumed():
    assert LIST["review_status"] == "unreviewed" and LIST["reviewed_by"] is None and LIST["generated_by"]["model"]
    assert "No persona has been interviewed" in LIST["assumed"]


def test_a_workbench_is_called_built_only_when_every_case_of_it_is_walked_and_together_they_prove_every_requirement():
    walked = set(re.findall(r'async "(WB-[A-Z]\d)"', CODE))
    built = [p for p in PERSONAS if p["state"] == "built"]
    assert walked == {c["id"] for p in built for c in p["cases"]} and [p["id"] for p in built] == ["kommuneleder", "utreder", "horingsinstans", "stortingsradgiver", "naeringsradgiver", "kommunejurist", "skjemaeier", "departementsleder", "folkevalgt", "bedriftsledelse", "innbygger"]
    assert {w for c in built[0]["cases"] for w in c["proves"]} == {r["id"] for r in LIST["requirements"]}
    for p in PERSONAS:
        assert p["state"] == "built" or (p["state"] == "not built" and {g["step"] for g in p["ground"]} >= {"issue", "analysis", "alternatives"}), p["id"]


def test_the_battery_knows_the_labels_the_page_writes():
    on_page = re.search(r"const LABEL = \{(.+?)\};", WAYS).group(1)
    assert set(re.findall(r'"([^"]+)"', on_page)) == set(re.findall(r'"([^"]+)"', re.search(r"LABELS = \[(.+?)\]", CODE).group(1)))


GOOD = """SAKSFRAMLEGG (UTKAST)
SAKEN GJELDER
Analyse fra KI: Prøveanalyse. [1]
LOVKRAV
ALTERNATIVER
Forslag fra KI (prøve), for: Prøvegrunn. [2]
Vår tekst, mot: ikke fylt ut.
ØKONOMI
Fakta: Prøvetall. [1] [2]
INNSTILLING
USIKKERHET
KILDER
[1] Prøve: Tabell. https://example.no/a . Lest 22.12.2026.
[2] Prøve: Plan. https://example.no/b . Lest 22.12.2026."""


@needs_node
@pytest.mark.parametrize(("old", "new", "fault"), [
    ("", "", None),
    ("Prøveanalyse. [1]", "Prøveanalyse.", "W-06 every statement"),
    ("[2] Prøve: Plan. https://example.no/b . Lest 22.12.2026.", "", "W-06 every number"),
    ("[2] Prøve: Plan. https://example.no/b . Lest 22.12.2026.", "[2] Prøve: Plan. Lest 22.12.2026.", "W-06 every number"),
    ("ØKONOMI\n", "", "W-05"),
    ("Prøvegrunn.", "Det gir en besparelse.", "W-12"),
    ("Prøvetall.", "Kommunen bryter loven.", "W-12"),
])
def test_a_copied_text_is_judged_by_its_labels_sources_and_words(old: str, new: str, fault: str | None):
    text = GOOD.replace(old, new) if old else GOOD
    done = run_node(f"import {{ judge }} from {json.dumps(SCRIPT.as_uri())}; console.log(JSON.stringify(judge({json.dumps(text)}).checks))", "--input-type=module", timeout=30)
    assert done.returncode == 0, done.stderr
    failed = [c["name"] for c in json.loads(done.stdout) if c["verdict"] == "FAIL"]
    assert (not failed) if fault is None else failed and all(f.startswith(fault) for f in failed)


@needs_node
@pytest.mark.parametrize(("source", "own", "fails"), [
    ("http://127.0.0.1:8961/index.html#kommende-endringer", "http://127.0.0.1:8961", False),   # the build under test is served on this machine and links to itself
    ("http://127.0.0.1:8961/index.html#kommende-endringer", "https://portal.example", True), ("http://example.no/b", "http://127.0.0.1:8961", True), ("http://127.0.0.1:89610/b", "http://127.0.0.1:8961", True)])
def test_a_source_without_https_is_taken_only_when_it_is_the_address_under_test(source: str, own: str, fails: bool):
    """QA's gate on 30 December 2026: the page passed on the live site and failed on a local build, and nothing was wrong with it."""
    text = GOOD.replace("https://example.no/b", source)
    done = run_node(f"import {{ judge }} from {json.dumps(SCRIPT.as_uri())}; console.log(JSON.stringify(judge({json.dumps(text)}, {json.dumps(own)}).checks))", "--input-type=module", timeout=30)
    assert done.returncode == 0, done.stderr
    assert any(c["verdict"] == "FAIL" and c["name"].startswith("W-06 every number") for c in json.loads(done.stdout)) is fails


# One fault each, put into a copy of the page: what is changed, and the case and the check that must find it.
OWN_PARTS = "a folder with parts of its own"
FOLDED = "a folded group comes last"   # the duties AI has found stand under the program's, folded: here copies of the program's own, for the small build has none (issue #1514)
FOLDED_AI = ("m.aiDuties = m.duties ? aiRows(more, found, m.code) : [];", 'm.aiDuties = (m.duties || []).map(d => ({ ...d, section_id: d.section_id + "-ai", mark: "Prøve" }));')
FAULTS = {
    "an idea in the text that the reader has not taken in": ('ideasFor(m, s).filter(i => s.ideas.includes(i.id))', 'ideasFor(m, s)', "WB-K6", "W-04 none is in the text"),
    "an idea for one service in a case about another": ('all.filter(i => i.areas.some(a => near.includes(a)))', 'all.filter(i => !i.areas.includes("all"))', "WB-K6", "a case with no area chosen"),
    "an example that hides that nothing was measured": ('(e.measured || "Vi fant ikke at virkningen er målt.")', '(e.measured || "")', "WB-K6", "W-14 who has done it"),
    "a label lost on the way to the clipboard": ('(b.label ? b.label + ": " : "")', '""', "WB-K1", "W-05"),
    "a proposal chosen beforehand": ('r.checked = ui.s.choice === a.id', 'r.checked = true', "WB-K3", "W-04"),
    "the reader's words under AI's label": ('own: "Vår tekst",', 'own: "Forslag fra KI",', "WB-K3", "W-08"),
    "a kommune without AI text that says nothing of it": ('"Det er ikke skrevet alternativer fra KI for denne saken."', '"Ingen flere."', "WB-K4", "the text has no AI label"),
    "a draft that is not kept": ('keep.set(STORE + key, value);', '', "WB-K5", "W-10"),
    "a lost request told as nothing there": (".then(r => r.flat()).catch(notThere)", ".then(r => r.flat()).catch(() => null)", "WB-K5", "W-10 a law that could not be fetched"),
    "a consultation called over when the list was not fetched": ('if (!h && !body.data.ministry_consultations &&', 'if (false &&', "WB-H1", "where the ministries' list could not be fetched"),
    "what AI has retold outside AI's frame": ('inBox("summary", b, "fra andres sider",', 'el("section", {}, el("h3", {}, "Fakta"),', "WB-K1", "W-02 everything from AI on the page"),
    "a title AI proposed as the case's own": ('m.title + (m.decision ? PROPOSED : "")', 'm.title', "WB-K1", "W-02 a title and a time"),
    "a title AI proposed as the page's heading": ('decision ? "Sak foreslått av KI" : m.title)', 'm.title)', "WB-K1", "W-02 a title and a time"),
    "a time AI proposed told as a deadline": ('say({ label: LABEL.proposal, more: ", når saken bør avgjøres", text: m.when + ".", refs: of(m.why.facts) }, "saken");', 'p("Frist: " + m.when + ".", "saken");', "WB-K1", "W-02 a title and a time"),
    "a choice AI proposed without its mark": ('el("span", {}, a.title + (a.option || a.idea ? PROPOSED : ""))', 'el("span", {}, a.title)', "WB-K1", "W-02 a title and a time"),
    "a recommendation that hides that AI proposed it": ('"Vi anbefaler «" + chosen.title + "»" + (chosen.option || chosen.idea ? PROPOSED : "")', '"Vi anbefaler «" + chosen.title + "»"', "WB-K3", "W-02 a proposal of AI's that the reader recommends"),
    "a form said to be without a basis": ('"Oppgitt hjemmel finnes ikke i dataene: " + r.missing', '"Skjemaet mangler hjemmel: " + r.missing', "WB-F1", "W-12 no form is said to be without a basis"),
    "a basis not in the data called repealed": ('". Den finnes ikke i dataene, som har', '". Hjemmelen er opphevet. Den finnes ikke i dataene, som har', "WB-F2", "W-12 no basis is called repealed"),
    "a basis told by its name and not by the act the register leads to": ('"Registeret viser til " + actOf(l) + " for " + titled(l)', '"Vi fant ikke " + titled(l)', "WB-F2", "the message has the basis as stated"),
    "a way to solve it chosen beforehand": ('r.checked = a.id === ui.s.choice', 'r.checked = true', "WB-F2", "W-04"),
    "an alternative chosen beforehand": ('r.checked = a.id === picked', 'r.checked = true', "WB-U2", "W-04"),
    "what AI has read out of the section outside AI's frame": ('kiBlock("analysis", x.by, { about: lowerFirst(l.title) },', 'el("section", {},', "WB-U1", "W-02 everything AI has read out"),
    "a cost told as the section's own": ('if (l.note) p(l.note, at);', '', "WB-U1", "the text has what the kommuner spent"),
    "a list that is cut without a word": ('const rows = documents(all.filter(issuedUnder)), words', 'const rows = documents(all.filter(issuedUnder)).slice(1), words', "WB-U1", "the "),
    "a missing AI text that is not told of": ('om nettopp denne." : "KI har ikke skrevet hva som taler for og mot. Det må dere skrive."), el("p", {}, "Alle er med i teksten', 'om nettopp denne." : "Skriv for og mot."), el("p", {}, "Alle er med i teksten', "WB-U2", "W-13"),
    "a change without the decision behind it": ('if (o && o.law_decision_url) refs.push(', 'if (false) refs.push(', "WB-S1", "every act that has changed the section"),
    "a note with everything in it": ('const at = "l-" + l.id, whole = s.take.includes(l.id)', 'const at = "l-" + l.id, whole = true', "WB-S1", "what the reader ticks comes in whole"),
    "a question picked beforehand": ('all: false, take: [], ask: []', 'all: false, take: [], ask: ["cost"]', "WB-S2", "W-04 no question"),
    "a question without the reason for it": ('p("Grunnen til å spørre: " + q.text, at);', '', "WB-S2", "a question the reader picks"),
    "what is written for the section lost from the text": ('if (t && t.what) for (const c of t.what)', 'if (false) for (const c of t.what)', "WB-U2", "what AI has written for this section"),
    "words for one section told as the same for all": ('(m.texts.length ? " " + saidOf(m) : "")', '(m.texts.length ? " " + SAME_FOR_ALL : "")', "WB-U2", "what AI has written for this section"),
    "a party told what to do": ('p("Rekkefølgen er ikke en rangering." + (m.texts.length ? " " + SAME_FOR_ALL : ""), "alternativer");\n    sectionReport', 'p("Rekkefølgen er ikke en rangering. Venstre bør spørre.", "alternativer");\n    sectionReport', "WB-S2", "W-12 no party is advised"),
    "the day the act was made told as the day it applies": ('st.date ? el("span", { class: "tag" }, day(st.date)) : null, link(at + enc(r.section_id)', 'st.date ? el("span", { class: "tag" }, day(r.act_href.slice(4, 14))) : null, link(at + enc(r.section_id)', "WB-N1", "a day on the list"),
    "a notice that says what the client must do": ('p(agency ? "Lovdataene sier ikke hva', 'p("Du må sende inn skjemaet på nytt."); p(agency ? "Lovdataene sier ikke hva', "WB-N2", "nothing but the reader's own words"),
    "the reader's reasons sent to the client": ('if (filled(s.due)) mine(", når", s.due, "due");', 'if (filled(s.due)) mine(", når", s.due, "due"); mine("", s.why, "due");', "WB-N2", "why the reader chose this"),
    "a form left out without a word": ('if (m.forms && forms.length && forms.length < m.forms.length)', 'if (false)', "WB-N2", "a form that is taken out"),
    "another day told as the one the reader judged on": ('r => day(t.said.get(r.id).on)]', 'r => "1.1.2020"]', "WB-J1", "only what the reader marked"),
    "a list that has lost what is not judged": ('table(t.left, "left"', 'table(t.left.slice(1), "left"', "WB-J1", "W-04 nothing is chosen beforehand"),
    "the last change of the law left out": ("...news] };", "] };", "WB-J1", "what the last change of the law did"),
    "the reader's follow-up lost": ('[section, words, verdict, next, on, by, where]', '[section, words, verdict, on, by, where]', "WB-J1", "W-08 how a duty is followed up"),
    "a list of duties called complete": ('"Listen er ikke komplett. En plikt kan stå i en paragraf som ikke nevner kommunen."', '"Listen er komplett."', "WB-J2", "the list is never called complete"),
    "a copied row that does not say it is not validated": ('UNCHECKED = ", ikke validert"', 'UNCHECKED = ""', "WB-J2", "W-02 each row in the text says that the find is not validated"),
    "how much is found left out": ('    say(measured(m), null);', '', "WB-J2", "W-09 the page and the text say what share"),
    "a view given beforehand": ('view: "", gives', 'view: "for", gives', "WB-H2", "W-04"),
    "the figures lost from an answer": ('p("Tallene gjelder " + m.kommune + ".", "kostnad"); if (m.figures.cost) say(m.figures.cost, "kostnad"); else p(m.figures.none, "kostnad"); for (const g of m.figures.people) say(g, "kostnad"); if', 'p("Tallene gjelder " + m.kommune + ".", "kostnad"); if', "WB-H2", "the text has the kommune's own figures"),
    "a check that claims to have read the paper": ('const NOT_READ = "Forvaltningstvilling Norge har ikke sett sakspapirene. Svarene er dine egne.";', 'const NOT_READ = "Vi har gått gjennom sakspapirene.";', "WB-V2", "the page and the text say that nobody has seen the paper"),
    "an answer given beforehand": ('said: forEach("")', 'said: { ...forEach(""), ways: "no" }', "WB-V2", "W-04 none of the six"),
    "a question the reader marked lost from the text": ('ask = withVerdict(s, "no", "part")', 'ask = withVerdict(s, "part")', "WB-V2", "what is missing in the paper"),
    "a kommune without a matter that is not told so": ('"Vi har ingen ferdig sak for " + name + ". Bruk', '"Bruk', "WB-V2", "a kommune without a finished matter"),
    "a figure of the kommune changed on the way": ('plain(own1.value, f), groupOf', 'plain(own1.value + 1, f), groupOf', "WB-V3", "every figure the build has for the kommune"),
    "a status that does not say where it comes from": ('class: "fv-links" }, links.filter(Boolean)', 'class: "fv-links" }, []', "WB-V4", "each part of the status"),
    "a verdict on the paper": ('p("Teksten sier ikke om saken er godt nok utredet.', 'p("Saken er ikke godt nok utredet.', "WB-V2", "W-12 no score"),
    "the member's rights without the law's words": ('PROOF.law), ": ", quoted(x.quote)', 'PROOF.law), ": ", ""', "WB-V1", "what the member can do"),
    "a finding cut short": ('fact("Riksrevisjonen fant: " + words(c), at)', 'fact("Riksrevisjonen fant: " + words({ ...c, text: c.text.slice(3) }), at)', "WB-D1", "the finding, the criticism and the advice"),
    "an idea of AI's in the letter that the reader has not taken in": ('m.ideas.filter(x => s.ideas.includes(x.id))', 'm.ideas', "WB-D1", "W-04 no way is chosen beforehand"),
    "a letter that hides that we do not know what has been done": ('p("Dataene sier ikke hva departementet eller etaten har gjort etter rapporten. Kontroller det før teksten sendes.");', '', "WB-D1", "nothing says what the ministry has done"),
    "the reader's reasons sent to the agency": ('    if (!keep) { head("RAPPORTERING", "report");', '    mine("", s.why, "why"); if (!keep) { head("RAPPORTERING", "report");', "WB-D1", "W-08 what the reader wrote"),
    "an issue's sources told as proof that a way works": ('p(NOT_DONE); p(NOT_PROOF);', 'p(NOT_DONE);', "WB-D3", "the page and both texts say"),
    "every way in the note though the reader took none": ('.filter(a => a.on && (!a.way || s.take.includes(a.id) || s.choice === a.id))', '.filter(a => a.on)', "WB-D3", "W-04 no way is chosen"),
    "every point behind an issue's choice in the text at first": ('skip: m.facts.filter(f => f.topic).map(f => f.id)', 'skip: []', "WB-D3", "the points behind the choice start outside the text"),
    "an issue's title told as the ministry's own": ('s.title.trim() || m.title + AI', 's.title.trim() || m.title', "WB-D3", "what AI wrote stands in AI's frame"),
    "possible demands told as demands": ('p("Tallene er mulige krav, ikke validert. " + NOT_ALL, "lover");', 'p("Tallene er kravene. " + NOT_ALL, "lover");', "WB-D2", "W-02 possible demands"),
    "a list of demands called complete": ('const NOT_ALL = "Listen er ikke komplett.', 'const NOT_ALL = "Listen er komplett.', "WB-D2", "W-09 the page and the text say that the list"),
    "a demand called unnecessary": ('p("Teksten sier ikke at en lov eller et krav er unødvendig.', 'p("Kravene er unødvendige.', "WB-D2", "W-12 no law and no demand"),
    "a lost list told as no demands": ('everyRow("/reporting-duties").catch(notThere), everyRow("/supervision-powers").catch(notThere), everyRow("/more-duties", { kind: "law" })', 'everyRow("/reporting-duties").catch(() => null), everyRow("/supervision-powers").catch(notThere), everyRow("/more-duties", { kind: "law" })', "WB-D2", "a list that did not get through"),
    "a form for another industry told as one of theirs": ('if (f.industries.length && !own.length) return null;', '', "WB-B1", "the forms that name this kind of business"),
    "a form where the register does not say, told as a hit": ('f.organisation_forms.length || f.industries.length ? "named" : "unsaid"', '"named"', "WB-B1", "the forms that name this kind of business"),
    "a search that is silent on a form that is not shown": ('words.trim() ? all.others.filter(r => meets(r, words)) : []', '[]', "WB-B1", "a search that meets a form that is not shown"),
    "a plan that says it is a duty": ('p("Tillatelser, kommunens krav og plikter uten skjema er ikke med.', 'p("Dere må sende inn skjemaene."); p("Tillatelser, kommunens krav og plikter uten skjema er ikke med.', "WB-B2", "the plan never says"),
    "a form without anyone to do it, told as done": ('(who.get(f.id) || "").trim() || "ikke fylt ut"', '(who.get(f.id) || "").trim() || "Daglig leder"', "WB-B2", "a form nobody has taken on"),
    "a last day that is a week off": ('onDay(s.got, l.weeks * 7)', 'onDay(s.got, l.weeks * 7 + 7)', "WB-I1", "the last day is worked out"),
    "a calculation told as a fact": ('label: LABEL.sum, refs: [m.rules[d.rule]', 'label: LABEL.fact, refs: [m.rules[d.rule]', "WB-I1", "the last day is worked out"),
    "a complaint that says who is right": ('p("Teksten sier ikke at du har rett til tjenesten,', 'p("Du har rett til tjenesten."); p("Teksten sier ikke at du har rett til tjenesten,', "WB-I1", "nothing but the reader's own words"),
    "a month that ends on a day that is not there": ('Math.min(d, days)', 'd', "WB-I2", "the law's words on time"),
    "an empty field told of in an answer that is to be sent": ('if (wrote(words)) mine(more, words, at);', 'mine(more, words, at);', "WB-H2", "an answer with only a sender and a view"),
    "an answer with nowhere to send it": ('outside(m.url, "høringens egen side hos "', '("høringens egen side hos "', "WB-H2", "the way to answer is on the consultation's own page"),
    "a promise on the receiver's behalf": ('p("Hva forslaget vil koste, har', 'p("Departementet vil lytte. Hva forslaget vil koste, har', "WB-H2", "nothing says what the receiver will do"),
}


def alternatives() -> list[dict]:
    """The repository's own drafts on the alternatives and for the background note, resting on a section of the small build, so words quoted from their own section lose the quotation marks."""
    rows = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines() if '"id": "change-alternative-' in line or '"id": "background-' in line or '"id": "notice-' in line or '"id": "hazard-' in line or '"id": "assignment-' in line or '"id": "demand-' in line or '"id": "firm-' in line or '"id": "citizen-' in line]
    return [{**r, "claims": [{**c, "text": c["text"].replace("Kommuneloven", "Prøveloven").replace("kommuneloven", "prøveloven").replace("«uten ugrunnet opphold»", "uten ugrunnet opphold"), "citations": [{"citation": "Prøveloven § 1"}]} for c in r["claims"]]} for r in rows]


def for_one_section(kinds: tuple[str, ...] = ("change", "guidance")) -> list[dict]:
    """Two of the repository's own alternatives for one section, moved to § 2 of the small build, which has no text there."""
    rows = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines() if '"id": "section-way-' in line and '-2003-12-19-124-p-23"' in line]
    return [{**r, "id": r["id"].replace("2003-12-19-124-p-23", "2001-01-01-1-p-2"), "claims": [{**c, "citations": [{"section_id": S2, "text_version": fingerprint("")}]} for c in r["claims"]]}
            for r in rows if r["id"].split("-")[2] in kinds]


def with_a_ministry(folder: Path, *drafts: dict) -> Build:
    """The small build where both rules are one ministry's, with an audit of it, and a summary whose ideas rest on that audit."""
    of, report = built(folder / "figures"), {**audit(7, HOD), "id": "storting:audit:dok3-2025-2026-7"}   # the first only for the figures the summary is sealed with
    summary = brief(figures_of(of))
    summary["sources"]["rr"]["url"] = report["document_url"]
    issues = issue_draft(issue("koe", topics=TOPICS, requests=[REQUESTS[0]["id"]], priority=f"{HOD}:koe", chapters=["0710"]), issue("rapport", audits=[report["id"]], priority=f"{HOD}:koe"))
    build = with_briefs(folder, *drafts, summary, issues, graph=json.loads(json.dumps(with_forvaltningsloven(small_graph())).replace('"Kunnskapsdepartementet"', f'"{HOD}"')))
    for name in (ministries.BUDGET, ministries.DECISIONS, ministries.SSB, ministries.AUDITS):
        path = folder / "figures" / f"{name}.jsonl"
        if name == ministries.AUDITS:
            path.write_text(json.dumps(report) + "\n", "utf-8")
        build.inputs.append(Input(name=name, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve"))
        build.input_sha256[name] = sha256_of(path)
    ministries.run(build, {})
    ministrybrief.run(build, {})
    for name, rows in ((ministryissue.REQUESTS, REQUESTS), (ministryissue.PROPOSALS, PROPOSALS), (ministryissue.FACTS, FACTS), (factwords.INPUT, words_read())):
        path = folder / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        build.inputs.append(Input(name=name, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve"))
        build.input_sha256[name] = sha256_of(path)
    ministryissue.run(build, {})
    assert not build.notes[ministryissue.TABLE]["refused"]   # an issue that is refused is not on the page, and the case that walks it takes another one in silence
    return build


FVL = "law:1967-02-10-0"
FVL_TEXT = {   # the sentences the citizen's page quotes, under the ids the laws pack gives them
    "kapittel-3-paragraf-1": ("11", "Uavhengig av om sak pågår, plikter forvaltningsorganet innen sitt sakområde å gi veiledning som nevnt i annet ledd til en person som spør om sine rettigheter og plikter i et konkret forhold som har aktuell interesse for ham."),
    "kapittel-3-paragraf-2": ("11a", "Forvaltningsorganet skal forberede og avgjøre saken uten ugrunnet opphold. I saker som gjelder enkeltvedtak, skal det gis foreløpig svar etter annet ledd dersom en henvendelse ikke kan besvares i løpet av en måned etter at den er mottatt."),
    "kapittel-6-paragraf-2": ("29", "Fristen for å klage er 3 uker fra det tidspunkt underretning om vedtaket er kommet frem til vedkommende part."),
    "kapittel-6-paragraf-6": ("33", "Underinstansen skal foreta de undersøkelser klagen gir grunn til."),
}


def with_forvaltningsloven(graph: dict) -> dict:
    nodes = [{"id": FVL, "type": "law", "title": "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "short_title": "Forvaltningsloven", "eli": "https://lovdata.no/eli/lov/1967/02/10/0", "lov_id": "1967-02-10-0", "ministries": []},
             {"id": "chapter:1967-02-10-0:0", "type": "chapter", "law_id": FVL, "number": "0", "title": "Uten kapittel"}]
    for anchor, (number, said) in FVL_TEXT.items():
        section = f"section:1967-02-10-0:{anchor}"
        nodes += [{"id": section, "type": "section", "law_id": FVL, "chapter_id": "chapter:1967-02-10-0:0", "number": number, "title": "Prøve", "status": "in_force"},
                  {"id": f"paragraph:{section}:1", "type": "paragraph", "section_id": section, "ordinal": 1, "text": said}]
    return {**graph, "nodes": [*graph["nodes"], *nodes]}


def bench_duties(levels: list[str], code: str, then: str) -> object:
    """What the shared part of the workbenches makes of a law's rows, with the page's own functions (issue #1023)."""
    source = PAGE[PAGE.index("  const OSLO = "):PAGE.index("  // A text is a list of blocks")] + PAGE[PAGE.index("  function writer(m) {"):PAGE.index("  // The matter's title:")]
    rows = [{"section_id": f"section:x:{i}", "document_id": "law:x", "document_title": "Prøveloven", "levels": level} for i, level in enumerate(levels, 1)]
    program = f"""const number = String, docName = t => t, andList = l => l.join(" og "), lines = t => [], LABEL = {{}}, LOST = "", dutyOf = d => ({{ label: "Mulig plikt", text: d.section_id, refs: [] }});
      {source}
      const m = {{ lawSource: {{}}, ...split({json.dumps(rows)}, {json.dumps(code)}) }};
      const textWith = ids => {{ const w = writer(m); w.duties({{ duties: ids }}, lawNames(m), ""); return w.blocks.map(b => b.text); }};
      process.stdout.write(JSON.stringify({then}));"""
    return json.loads(run_node(program, check=True).stdout)


MIXED = ["kommune", "fylkeskommune", "kommune", "fylkeskommune+kommune"]


@needs_node
def test_a_section_for_the_fylkeskommune_alone_is_not_counted_listed_or_copied_as_the_kommunes():
    listed, lead, text_ = bench_duties(MIXED, "5037", '[m.duties.map(d => d.section_id), foundWords(m, lawNames(m)), textWith(["section:x:1", "section:x:2"])]')
    assert listed == ["section:x:1", "section:x:3", "section:x:4"]
    assert lead == "Et program har funnet 3 paragrafer i Prøveloven som kan legge en plikt på kommunen. 1 til ser ut til å gjelde bare fylkeskommunen, og er ikke med her."
    assert text_[0] == "section:x:1" and "section:x:2" not in text_   # a draft from before can still hold the one that is left out
    assert text_[1] == "Valgt er 1 av 3 paragrafer et program har funnet i Prøveloven. 1 til ser ut til å gjelde bare fylkeskommunen, og er ikke med her."
    # The list, its count and the lead are all drawn from what `split` gives.
    assert "split(found, m.code)" in PAGE and "total = m.duties.length" in PAGE and "foundWords(m, laws) +" in PAGE


@needs_node
def test_a_law_with_only_the_fylkeskommunes_sections_and_one_without_them_say_so():
    assert bench_duties(["fylkeskommune"] * 2, "5037", '[foundWords(m, lawNames(m)), textWith([])[0]]') == [
        "Et program har ikke funnet noen paragraf i Prøveloven som kan legge en plikt på kommunen. 2 paragrafer ser ut til å gjelde bare fylkeskommunen, og er ikke med her.",
        "Et program har ikke funnet mulige plikter for kommunen i Prøveloven. Det betyr ikke at det ikke finnes noen. 2 paragrafer ser ut til å gjelde bare fylkeskommunen, og er ikke med her."]
    assert bench_duties(["kommune"], "5037", "foundWords(m, lawNames(m))") == "Et program har funnet 1 paragraf i Prøveloven som kan legge en plikt på kommunen."


@needs_node
def test_oslo_is_a_fylkeskommune_too_so_every_section_stays_there():
    why = "ser ut til å gjelde bare fylkeskommunen, og er med her fordi Oslo er det eneste fylket som ikke er en fylkeskommune, etter kommuneloven § 3-1."
    found = "Et program har funnet 4 paragrafer i Prøveloven som kan legge en plikt på kommunen."
    assert bench_duties(MIXED, "0301", "[m.duties.length, m.county.length, foundWords(m, lawNames(m)), textWith([])[0]]") == [4, 0, f"{found} 1 av de 4 {why}",
        f"Ingen av de 4 mulige pliktene et program har funnet i Prøveloven, er valgt. Det betyr ikke at ingen av dem gjelder. 1 av de 4 {why}"]
    assert bench_duties(["kommune"] * 4, "0301", "foundWords(m, lawNames(m))") == found   # nothing to explain
    assert [bench_duties(["fylkeskommune"] * n, "0301", "countyWords(m)") for n in (1, 2)] == [f" Den {why}", f" Alle {why}"]
    # On the page the name of the section is the link to it, and a text without it is left as it is.
    linked = bench_duties(MIXED, "0301", "(() => { globalThis.link = (to, words) => ({ to, words }); globalThis.enc = String; return [ruleLinked(foundWords(m, lawNames(m))), ruleLinked('Uten.')]; })()")
    assert linked[0][1] == {"to": "section/section:2018-06-22-83:kapittel-1-kapittel-3-paragraf-1", "words": "kommuneloven § 3-1"} and linked[0][2] == "." and linked[1] == "Uten."
    assert "ruleLinked(foundWords(m, laws))" in PAGE


def firm_form(n: int, title: str, **content) -> dict:
    return {**test_publish.FORMS[0], "id": f"service:brreg:9{n}", "form_number": f"PR-{n}", "title": title, "uri": f"https://data.brreg.no/oppgaveregisteret/api/skjema/9{n}",
            "content": {"asks_for": ["Kontaktinformasjon"], "occasions": [{"kind": "Periodisk rapportering", "times_per_year": 1.0, "deadlines": ["03-01"]}], "minutes_electronic": 20, "submissions_per_year": 100 * n, **content}}


TRADE, OTHER = [{"code": "G", "title": "Varehandel"}], [{"code": "F", "title": "Bygge- og anleggsvirksomhet"}]
FIRM_FORMS = [firm_form(1, "Prøve for handelen", industries=TRADE), firm_form(2, "Prøve for aksjeselskaper", organisation_forms=["Aksjeselskap"]), firm_form(3, "Prøve for butikker med ansatte", industries=[*TRADE, {"code": "47.1", "title": "Butikkhandel"}], only_with_employees=True),
              firm_form(4, "Prøve for bygg", industries=OTHER), firm_form(5, "Prøve for stiftelser", organisation_forms=["Stiftelse"])]


def a_sheet() -> dict:
    """A matter for the council of the first kommune of the small build, resting on a section and a page, and on no figure."""
    said = "Loven skal sikre prøving."
    sheet = decision_sheet(id="proving-2030", region_code="0301", figures_sha256=None, sections_sha256=sections_fingerprint({"section:2001-01-01-1:paragraf-1": {"text": said + " Andre ledd."}}))
    sheet["headline"] = {"kind": "analyse", "text": "Kommunen mangler folk til prøvingen.", "facts": ["plan"]}
    sheet["facts"] = {"duty": {"from": "section", "statement": "Loven skal sikre prøving.", "citations": [{"citation": "Prøveloven § 1", "quote": said, "role": "must"}]}, "plan": sheet["facts"]["plan"]}
    return sheet


@pytest.fixture(scope="module")
def runs(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("workbench")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(test_publish, "FORMS", [*test_publish.FORMS, *FIRM_FORMS])
        build = with_a_ministry(tmp, held(), a_sheet(), *on_small_build(), *alternatives(), *for_one_section(), idea(id="service-idea-first"), idea(id="service-idea-second", title="Prøv hjelp på skjerm", way="digital", areas=["service_area:proving"]))
    decisionsheet.run(build, {})
    export(load(build.write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    page = portal_page(ROOT / "site" / "portal")   # whole, with the workbenches in it, so that a fault can be put anywhere (issue #1072)
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def run(name: str) -> tuple[int, str, dict]:
        folder = tmp / re.sub(r"\W+", "-", name)
        folder.mkdir()
        shutil.copy(tmp / "dist" / "reader.js", folder)
        old, new, only, _ = FAULTS.get(name, (*FOLDED_AI, "WB-K2", None) if name == FOLDED else ("", "", "WB-K1" if name == OWN_PARTS else None, None))
        assert not old or page.count(old) == 1, name
        (folder / "index.html").write_text(page.replace(old, new) if old else page, "utf-8")
        if name == OWN_PARTS:   # as `export` writes it, from a source where a workbench has changed: the address has no part of that name
            site = shutil.copytree(ROOT / "site" / "portal", folder / "site")
            with (site / "src" / "workbench_duties.js").open("a", encoding="utf-8") as source:
                source.write("// changed\n")
            split, parts = portal_files(site)
            assert [p for p in parts if not (tmp / "dist" / p).exists()] == [p for p in parts if p.startswith("parts/workbench-")] != []
            (folder / "index.html").write_text(split, "utf-8")
            (folder / "parts").mkdir()
            for path, text_ in parts.items():
                (folder / path).write_text(text_, "utf-8")
        done = subprocess.run([NODE, str(SCRIPT), f"http://127.0.0.1:{server.server_port}", "--page", str(folder), "--kommune", "0301", "--without", "1820", "--section", "Prøveloven § 2", "--changed", "Prøveloven § 1", "--json", str(folder / "out.json"),
                               *(["--only", only] if only else [])], capture_output=True, text=True, timeout=240, env=os.environ)
        assert (folder / "out.json").exists(), done.stdout[-1500:] + done.stderr[-1500:]
        return done.returncode, done.stdout, json.loads((folder / "out.json").read_text("utf-8"))

    names = ["as it is", OWN_PARTS, FOLDED, *FAULTS]
    try:
        with ThreadPoolExecutor(2) as pool:
            return dict(zip(names, pool.map(run, names)))
    finally:
        server.shutdown()
        server.server_close()


@needs_browser
def test_the_cases_of_those_that_are_built_pass_on_the_page_as_it_is(runs: dict):
    code, said, out = runs["as it is"]
    assert code == 0, said
    assert {r["id"]: r["verdict"] for r in out["results"] if r["id"][3] in "KUHJNSFVDBI"} == {case: "ok" for case in ("WB-B1", "WB-B2", "WB-I1", "WB-I2", "WB-K1", "WB-K2", "WB-K3", "WB-K4", "WB-K5", "WB-K6", "WB-U1", "WB-U2", "WB-H1", "WB-H2", "WB-J1", "WB-J2", "WB-N1", "WB-N2", "WB-S1", "WB-S2", "WB-F1", "WB-F2", "WB-V1", "WB-V2", "WB-V3", "WB-V4", "WB-D1", "WB-D2", "WB-D3")}


@needs_browser
def test_a_page_whose_parts_are_not_at_the_address_is_read_from_its_folder(runs: dict):
    code, said, out = runs[OWN_PARTS]
    assert code == 0 and [(r["id"], r["verdict"]) for r in out["results"]] == [("WB-K1", "ok")], said


@needs_browser
def test_the_case_on_duties_reads_one_the_reader_sees_when_a_folded_group_comes_last(runs: dict):
    code, said, out = runs[FOLDED]
    assert code == 0 and [(r["id"], r["verdict"]) for r in out["results"]] == [("WB-K2", "ok")], said


@pytest.mark.parametrize("name", ["workbench_tasks", "persona_tasks", "accessibility_check", "source_links"])
def test_every_check_that_takes_a_page_takes_its_parts_too(name: str):
    """One place says what --page gives (scripts/page_over.mjs), so that no check is left behind."""
    text_ = (ROOT / "scripts" / f"{name}.mjs").read_text("utf-8")
    assert "if (options.page) await pageOver(" in text_ and "options.page," not in text_ and "index.html, reader.js and parts/" in text_


@needs_browser
def test_the_count_says_what_a_pass_means(runs: dict):
    _, said, out = runs["as it is"]
    waits = [p for p in PERSONAS if p["state"] == "not built"]
    built, not_yet = sum(len(p["cases"]) for p in PERSONAS if p not in waits), sum(len(p["cases"]) for p in waits)
    assert {g["persona"] for g in out["grounds"]} == {p["name"] for p in waits if p.get("ground")}
    assert f"{built} of {built + not_yet} cases pass, 0 fail, 0 not judged, {not_yet} not built. A pass means that the task can be done, not that it helps a real reader." in said


@needs_browser
def test_a_workbench_that_is_not_built_is_never_a_pass(runs: dict, tmp_path: Path):
    """The program is run beside a list where one is not built."""
    beside = tmp_path / "core/ontology/lab/persona_workbenches/workbenches.json"
    beside.parent.mkdir(parents=True)
    (tmp_path / "scripts").mkdir()
    script = shutil.copy(SCRIPT, tmp_path / "scripts")
    shutil.copy(SCRIPT.with_name("page_over.mjs"), tmp_path / "scripts")
    beside.write_text(json.dumps({**LIST, "personas": [{**p, "state": "not built", "ground": [{"step": "alternatives", "route": None, "needs": None, "says": "prøve", "state": "missing"}]} for p in PERSONAS if p["id"] == "departementsleder"]}), "utf-8")
    done = subprocess.run([NODE, str(script), "http://127.0.0.1:9"], capture_output=True, text=True, timeout=60, env=os.environ)
    assert done.returncode == 0 and "0 of 3 cases pass, 0 fail, 0 not judged, 3 not built." in done.stdout and "alternatives: missing (prøve; missing)" in done.stdout, done.stdout + done.stderr


@needs_browser
@pytest.mark.parametrize("name", list(FAULTS))
def test_a_page_with_a_fault_fails_the_case_that_is_there_to_find_it(runs: dict, name: str):
    code, said, out = runs[name]
    failed = [c["name"] for r in out["results"] for c in r["checks"] if c["verdict"] == "FAIL"]
    assert code == 1 and any(f.startswith(FAULTS[name][3]) for f in failed), said


@needs_node
@pytest.mark.parametrize(("change", "heading", "says"), [
    ({"written": True, "start": None, "request_deadline": None}, "Frist", "Fristen for innspill er 8.1.2027 kl. 10.00."),
    ({}, "Frist for skriftlig innspill", "Fristen for skriftlig innspill er 8.1.2027 kl. 10.00."),
    ({"input_deadline": None}, "Høringen holdes", "Dagen for høringen er 12.1.2027."),
    ({"input_deadline": None, "start": "2026-12-12T00:00:00+01:00"}, "Høringen ble holdt", "Dagen for høringen var 12.12.2026."),
])
def test_the_day_an_oral_hearing_is_held_is_never_called_a_deadline(change: dict, heading: str, says: str):
    row = {"written": False, "cancelled": False, "input_deadline": "2027-01-08T10:00:00+01:00", "request_deadline": "2026-12-20T10:00:00+01:00", "start": "2027-01-12T00:00:00+01:00",
           "committee": "Prøvekomiteen", "url": "https://example.no", "cases": [{"title": "Prøvesak"}], "laws": [], **change}
    lines = (ROOT / "site/portal/src/workbench_hearing.js").read_text("utf-8"), (ROOT / "site/portal/src/hearings.js").read_text("utf-8")
    script = """const day = w => { const [y, m, d] = w.slice(0, 10).split("-").map(Number); return d + "." + m + "." + y; };
      const workbench = {}, lowerFirst = t => t.charAt(0).toLowerCase() + t.slice(1);""" + lines[1] + lines[0] + f"\nconst m = hearingAnswer.matterOf({json.dumps(row)}, Date.parse('2026-12-22T12:00:00+01:00')); console.log(JSON.stringify([m.whenIs, m.end.text, m.facts.map(f => f.text)]));"
    done = run_node(script)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout)[:2] == [heading, says]
    assert "Fristen for å be om å delta er" not in done.stdout   # it has passed


def answer_to(consultation: dict, fields: dict, matter: dict = {}) -> dict:
    """The plain text of an answer, what the page says is missing, and what stands by the copy button with its links."""
    part = {name: (ROOT / "site/portal/src" / f"{name}.js").read_text("utf-8") for name in ("workbench", "workbench_hearing", "hearings")}
    shared = WAYS + re.search(r"const workbench = .+?\n}\)\(\);\n", part["workbench"], re.S).group(0)
    script = """const day = w => { const [y, m, d] = w.slice(0, 10).split("-").map(Number); return d + "." + m + "." + y; }, number = String, linkNote = () => null, andList = l => l.join(" og "), docName = (t, s) => s || t, sectionHead = n => "§ " + n, sectionLabel = (n, t) => "§ " + n + " " + t, sectionOwnTitle = (n, t) => t, lowerFirst = t => t.charAt(0).toLowerCase() + t.slice(1);
      const el = (tag, attrs, ...kids) => ({ tag, attrs, kids: kids.flat(9).filter(Boolean) }), outside = (href, words) => el("a", { href }, words);
      const wordsOf = n => typeof n === "string" ? n : n.kids.map(wordsOf).join(""), linksOf = n => typeof n === "string" ? [] : [...(n.tag === "a" ? [n.attrs.href] : []), ...n.kids.flatMap(linksOf)];
      """ + part["hearings"] + shared + part["workbench_hearing"] + f"""
      const m = {{ ...hearingAnswer.matterOf({json.dumps(consultation)}, Date.parse('2026-12-28T12:00:00+01:00')), kommune: "", figures: null, duties: null, lawSource: {{}}, ...{json.dumps(matter)} }}, s = {{ ...hearingAnswer.empty(), ...{json.dumps(fields)} }}, by = hearingAnswer.besideOf(m, s);
      console.log(JSON.stringify({{ text: workbench.plainOf(hearingAnswer.textOf(m, s, "2026-12-28")), missing: hearingAnswer.missingOf(m, s), beside: by.map(wordsOf).join(" "), links: by.flatMap(linksOf) }}));"""
    done = run_node(script)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


FROM_MINISTRY = {"id": "regjeringen:consultation:1", "title": "Prøveforslag", "summary": "Prøve av et forslag.", "ministry": None, "published": "2026-12-01", "deadline": None, "url": "https://www.regjeringen.no/no/dokumenter/prove/id1/", "laws": []}
FROM_STORTINGET = {"id": "storting:hearing:1", "written": True, "cancelled": False, "input_deadline": "2027-01-08T10:00:00+01:00", "request_deadline": None, "start": None, "committee": "Prøvekomiteen", "url": "https://www.stortinget.no/prove/1", "cases": [{"title": "Prøvesak"}], "laws": []}
NOT_FOR_THE_RECEIVER = ("ikke fylt ut", "er ikke valgt", "før svaret sendes", "ikke lest")


@needs_node
@pytest.mark.parametrize(("consultation", "at"), [(FROM_MINISTRY, "regjeringen.no"), (FROM_STORTINGET, "Stortinget")])
def test_an_answer_with_only_a_sender_and_a_view_can_be_sent_as_it_is(consultation: dict, at: str):
    """Issue #1024: what is empty is left out of the text, and what is missing or must be checked stands on the page beside it."""
    got = answer_to(consultation, {"answer": "alone", "from": "Prøvelaget", "view": "for"})
    assert not [w for w in NOT_FOR_THE_RECEIVER if w in got["text"]], got["text"]
    assert [line for line in got["text"].splitlines() if line.isupper()] == ["HØRINGSSVAR (UTKAST)", "OM HØRINGEN", "VÅRT SYN", "KILDER"]
    assert "Vår tekst: Vi støtter forslaget." in got["text"] and "Fakta: " in got["text"] and "Prøvelaget. Laget 28.12.2026" in got["text"]
    assert got["links"] == [consultation["url"]] and f"høringens egen side hos {at} hvordan svaret sendes" in got["beside"] and "Selve høringsnotatet er ikke lest" in got["beside"] and "kontroller kildene" in got["beside"]


@needs_node
def test_what_is_left_out_of_an_answer_is_told_on_the_page():
    nothing = answer_to(FROM_MINISTRY, {})
    assert not [w for w in NOT_FOR_THE_RECEIVER if w in nothing["text"]] and "VÅRT SYN" not in nothing["text"]
    assert nothing["missing"] == ["Dere har ikke valgt om dere vil svare.", "Fristen er ikke fylt ut.", "Avsender er ikke fylt ut.", "Dere har ikke valgt hva dere mener."]
    half = answer_to(FROM_STORTINGET, {"answer": "with", "from": "Prøvelaget", "view": "changes"})
    assert half["missing"] == ["Dere har ikke skrevet hvem dere svarer sammen med.", "Dere har ikke skrevet hvilke endringer dere ber om."] and "ENDRINGER VI BER OM" not in half["text"]
    no = answer_to(FROM_STORTINGET, {"answer": "no", "from": "Prøvelaget"})
    assert no["missing"] == ["Dere har ikke skrevet hvorfor dere ikke svarer."] and "Vi svarer ikke på denne høringen." in no["text"] and "ikke fylt ut" not in no["text"] and no["links"] == []


@needs_node
def test_a_chapter_comes_into_the_answer_when_there_is_something_in_it():
    duty = {"section_id": "s1", "document_id": "d1", "document_title": "Prøveloven", "document_short_title": "Prøveloven", "section_number": "1", "section_title": "Prøve", "statements": [{"sentence": "Kommunen skal prøve."}]}
    matter = {"duties": [duty], "lawSource": {"d1": {"publisher": "Lovdata", "title": "Prøveloven", "url": "https://lovdata.no/eli/lov/2001/01/01/1", "date": "Prøve"}}}
    fields = {"answer": "alone", "from": "Prøvelaget", "view": "for", "gives": "Prøvegrunn"}
    none, one = answer_to(FROM_STORTINGET, fields, matter), answer_to(FROM_STORTINGET, {**fields, "duties": ["s1"]}, matter)
    assert "PLIKTER I LOVENE I DAG" not in none["text"] and "er ikke valgt" not in none["text"]
    assert "PLIKTER I LOVENE I DAG" in one["text"] and "Mulig plikt, ikke validert" in one["text"] and "Kommunen skal prøve." in one["text"] and "Listen er ikke komplett" in one["text"]
    assert "Vår tekst, for forslaget: Prøvegrunn" in one["text"] and "mot forslaget" not in one["text"] and "FAKTA VI BYGGER PÅ" not in one["text"]


def form_source() -> str:
    cited = re.search(r"function actWords\(.+?\n}\n", (ROOT / "site/portal/src/storting.js").read_text("utf-8"), re.S).group(0)
    cited += "".join(re.search(rf"function {name}\(.+?\n}}\n", (ROOT / "site/portal/src/lists.js").read_text("utf-8"), re.S).group(0) for name in ("statedAct", "repealSaid"))
    core = (ROOT / "site/portal/src/core.js").read_text("utf-8")
    cited += re.search(r"^const NOT_IN_LOVTIDEND_FILES = .+?;\n", core, re.M | re.S).group(0) + re.search(r"function announcedAt\(.+?\n}\n", core, re.S).group(0)
    cited += "".join(re.findall(r"^const (?:hoursWords|largeNumber|minutesWords) = .+\n", (ROOT / "site/portal/src/lists.js").read_text("utf-8"), re.M))
    cited += re.search(r"^const notBegun = .+\n", (ROOT / "site/portal/src/storting.js").read_text("utf-8"), re.M).group(0)
    shared = WAYS + re.search(r"const workbench = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench.js").read_text("utf-8"), re.S).group(0)
    return cited + shared + re.search(r"const formMessage = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_form.js").read_text("utf-8"), re.S).group(0)


def form_matter(links: list[dict], changed: list[dict] = [], then: str = "m", more: dict = {}):
    """What the skjemaeier's workbench makes of one form, from rows made here. `then` is what is asked of the matter `m`."""
    helpers = """const day = w => { const [y, m, d] = w.slice(0, 10).split("-").map(Number); return d + "." + m + "." + y; }, number = String, sectionHead = n => "§ " + n, docName = (t, s) => s || t;"""
    source = form_source()
    form = {"id": "f1", "title": "Prøveskjema", "number": "P-1", "owner_name": "PRØVEETATEN", "source_uri": "https://data.brreg.no/oppgaveregisteret/api/skjema/1", "hours_per_year": None, **more}
    base = {"form_id": "f1", "form_title": "Prøveskjema", "owner_name": "PRØVEETATEN", "title_as_written": None, "reference_as_written": None, "section_number": None, "to_id": None, "to_kind": None, "to_document_id": None, "to_document_title": None, "to_document_short_title": None, "target_status": "not_in_current_pack"}
    rows = [{**base, **link} for link in links]
    done = run_node(f"{helpers}\n{source}\nconst m = formMessage.matterOf({json.dumps(form)}, {json.dumps(rows)}, {json.dumps(changed)}, {{ register: '2026-12-16', laws: null, regulations: null }});\nconsole.log(JSON.stringify({then}))")
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


OLD = {"title_as_written": "Lov om noe gammelt", "to_document_id": "law:1994-06-03-15"}
PLACED = {"to_id": "s1", "to_kind": "section", "section_number": "2", "to_document_title": "Prøveloven", "target_status": "current"}


@needs_node
def test_a_forms_basis_is_told_as_the_register_states_it_and_as_the_data_holds_it():
    m = form_matter([{**OLD, "reference_as_written": "§ 3"}, {**OLD, "reference_as_written": "§ 4"}, {"title_as_written": "Uklar lov", "target_status": "unresolved"},
                     {"title_as_written": "Prøveloven", "reference_as_written": "§ 2", **PLACED}], [{"section_id": "s1", "kind": "law", "applies_from": "2021-01-01"}, {"section_id": "s9", "kind": "law", "applies_from": "2021-01-01"}])
    assert m["short"]["text"] == "Skjemaet oppgir 3 ulike hjemler. 1 av dem finnes ikke i dataene: lov 3.6.1994 nr. 15 («Lov om noe gammelt»). 1 av dem klarte vi ikke å lese: «Uklar lov»."
    assert [f["text"] for f in m["stated"]] == ["Registeret oppgir denne hjemmelen: «Lov om noe gammelt», «§ 3».", "Registeret oppgir denne hjemmelen: «Lov om noe gammelt», «§ 4».", "Registeret oppgir denne hjemmelen: «Uklar lov».", "Registeret oppgir denne hjemmelen: «Prøveloven», «§ 2»."]
    assert [f["text"] for f in m["found"]] == ["Registeret viser til lov 3.6.1994 nr. 15 for «Lov om noe gammelt». Den finnes ikke i dataene, som har gjeldende lover og sentrale forskrifter.", "Vi klarte ikke å lese hvilken lov eller forskrift registeret viser til for «Uklar lov».",
                                               "Oppgitt hjemmel finnes i dataene: § 2 i Prøveloven."]
    assert [f["text"] for f in m["news"]] == ["Den siste endringen av loven, i kraft 1.1.2021, nevner § 2 i Prøveloven. Vi vet ikke om endringen betyr noe for skjemaet."]
    (ahead,) = form_matter([{"title_as_written": "Prøveloven", "reference_as_written": "§ 2", **PLACED}], [{"section_id": "s1", "kind": "law", "applies_from": "2099-01-01"}])["news"]
    assert ahead["text"].startswith("Den siste endringen av loven, som trer i kraft 1.1.2099, nevner § 2 i Prøveloven.")
    (news,) = form_matter([{"title_as_written": "Prøveloven", "reference_as_written": "§ 2", **PLACED}], [{"section_id": "s1", "kind": "forskrift", "applies_from": None}])["news"]
    assert news["text"].startswith("Den siste endringen av forskriften nevner § 2 i Prøveloven.")   # a regulation is not called a law, and no day is made up
    assert m["stated"][0]["refs"][0]["url"] == "https://data.brreg.no/oppgaveregisteret/oppslag/skjema/1" and m["stated"][0]["refs"][0]["date"] == "Slik registeret sto 16.12.2026"


@needs_node
def test_an_act_of_today_with_the_same_name_is_never_said_to_be_missing():
    """The register leads to the act of 1994, while the act of 2025 has the same name and is in the data (QA on PR #555)."""
    today = {**PLACED, "form_id": "f2", "form_title": "Nabo", "to_id": "law:2025-06-20-105", "to_kind": "law", "section_number": None, "title_as_written": "Lov om noe gammelt", "to_document_id": "law:2025-06-20-105", "to_document_title": "Lov om noe gammelt"}
    m = form_matter([OLD, today])
    said = [m["short"]["text"], *(f["text"] for f in m["found"])]
    assert all("lov 3.6.1994 nr. 15" in t for t in said) and not any("fant ikke" in t for t in said) and m["shared"] == []
    # Two names for one act are one basis, and one name for two acts is two.
    assert len(form_matter([OLD, {**OLD, "title_as_written": "Gammelloven"}])["found"]) == 1
    assert [f["text"][:42] for f in form_matter([OLD, {**OLD, "to_document_id": "forskrift:1995-02-09-114"}])["found"]] == ["Registeret viser til lov 3.6.1994 nr. 15 f", "Registeret viser til forskrift 9.2.1995 nr"]


@needs_node
def test_the_time_a_form_takes_is_told_as_an_estimate_and_only_said_to_be_missing_when_it_is():
    asked = "formMessage.textOf(m, formMessage.empty(), '2026-12-24')"
    def said(more: dict) -> tuple[list[tuple], str]:
        blocks = form_matter([PLACED], then=asked, more=more)
        return [(b["label"], b["text"]) for b in blocks if b.get("label") and "innsending" in b["text"] or "til sammen" in b["text"]], " ".join(b["text"] for b in blocks)
    timed, text = said({"minutes_electronic": 90, "minutes_paper": 120, "submissions_per_year": 40, "hours_per_year": 60.4})
    assert timed == [("Fakta", "Etaten anslår i registeret at én innsending tar 1 time 30 min elektronisk og 2 timer på papir, og at det er 40 innsendinger i året."),
                     ("Regnestykke fra Forvaltningstvilling Norge", "Det blir omtrent 60 timer i året for alle som sender inn, til sammen. Det bygger på anslagene, ikke på målinger.")]
    assert "ikke tall for" not in text and "Om anslagene for tid i registeret stemmer i dag." in text
    assert said({"minutes_electronic": 2, "submissions_per_year": 1, "hours_per_year": 0.0})[0][1][1].startswith("Det blir under 1 time i året")   # rounded to 0 by the connector, but never no time
    timed, text = said({})
    assert timed == [] and text.count("ikke tall for") == 2 and "Anslagene for tid" not in text


@needs_node
def test_a_link_with_a_date_and_no_number_is_never_given_a_number_or_said_to_be_missing():
    """Such a link is stored as law:1993-06-11-0. The act may well be in the data, and the register's own words may give the number (QA on PR #555)."""
    bare = {"title_as_written": "Luftfartsloven", "reference_as_written": "LOV-1993-06-11-101", "to_document_id": "law:1993-06-11-0"}
    placed = {**PLACED, "form_id": "f2", "form_title": "Nabo", "to_document_id": "law:1993-06-11-101", "title_as_written": "luftfartsloven"}
    m = form_matter([bare, placed])
    assert m["short"]["text"] == "Skjemaet oppgir 1 hjemmel. Vi vet ikke om den finnes i dataene, fordi lenken i registeret mangler nummer: «Luftfartsloven»."
    assert [f["text"] for f in m["found"]] == ["Lenken i registeret viser til lov 11.6.1993 uten nummer for «Luftfartsloven». Vi vet derfor ikke om hjemmelen finnes i dataene."]
    assert m["shared"][0]["text"] == "1 annet skjema oppgir «Luftfartsloven». Det har samme eier."
    assert form_matter([bare, OLD])["short"]["text"] == "Skjemaet oppgir 2 ulike hjemler. 1 av dem finnes ikke i dataene: lov 3.6.1994 nr. 15 («Lov om noe gammelt»). Vi vet ikke om 1 av dem finnes i dataene, fordi lenken i registeret mangler nummer: «Luftfartsloven»."
    text = " ".join(b["text"] for b in form_matter([bare], then="formMessage.textOf(m, formMessage.empty(), '2026-12-23')"))
    assert "nr. 0" not in text and "finnes ikke i dataene" not in text and "lov 11.6.1993 uten nummer" in text


@needs_node
def test_the_message_says_what_a_missing_basis_does_not_mean_and_that_no_expert_has_checked_it():
    def said(links: list[dict]) -> list[str]:
        return [b["text"] for b in form_matter(links, then="formMessage.textOf(m, formMessage.empty(), '2026-12-23')")]
    meaning, checked = "betyr ikke at den er opphevet, eller at skjemaet er uten hjemmel.", "Hjemlene er sammenlignet med lovdataene av et program. Ingen fagperson har kontrollert resultatet."
    assert any(meaning in t and "En gjeldende lov eller forskrift kan ha samme navn." in t for t in said([OLD])) and checked in said([OLD])
    assert not any(meaning in t for t in said([PLACED])) and checked in said([PLACED])


# Form 17ZE in the register: matloven's title with personopplysningsloven's code (issue #1013).
CLASH = {**PLACED, "title_as_written": "Lov om matproduksjon og mattrygghet mv. (matloven)", "reference_as_written": "§§ 6 og 23", "section_number": "6",
         "to_document_title": "Lov om behandling av personopplysninger (personopplysningsloven)", "to_document_short_title": "Personopplysningsloven", "title_names_another_document": True}


@needs_node
def test_a_basis_whose_title_and_code_name_two_acts_is_never_said_to_be_in_the_data():
    m = form_matter([CLASH])
    either = "Registeret skriver «Lov om matproduksjon og mattrygghet mv. (matloven)», men koden viser til § 6 i Personopplysningsloven. Ett av dem kan være feil."
    assert m["short"]["text"] == "Skjemaet oppgir 1 hjemmel. " + either
    assert [(f["label"], f["text"]) for f in m["found"]] == [("Funnet av et program", either)]
    text = " ".join(b["text"] for b in form_matter([CLASH], then=ALL_TEXT))
    assert either in text and "finnes i dataene" not in text
    # Beside a basis that is sound, that one is still said to be in the data; a misspelt title is told the same way, and no error is claimed.
    both = form_matter([CLASH, {**PLACED, "to_id": "s2", "section_number": "3", "title_as_written": "Prøveloven"}])
    assert both["short"]["text"] == "Skjemaet oppgir 2 ulike hjemler. 1 av dem finnes i dataene. " + either
    assert [f["text"] for f in both["found"]] == [either, "Oppgitt hjemmel finnes i dataene: § 3 i Prøveloven."]
    # Form 17ZE writes §§ 6 og 23: two links, one sentence in the summary.
    two = form_matter([CLASH, {**CLASH, "to_id": "s23", "section_number": "23"}])
    assert two["short"]["text"] == "Skjemaet oppgir 2 ulike hjemler. Registeret skriver «Lov om matproduksjon og mattrygghet mv. (matloven)», men koden viser til § 6 og § 23 i Personopplysningsloven. Ett av dem kan være feil."
    assert len(two["found"]) == 2
    assert form_matter([{**CLASH, "title_names_another_document": False}])["short"]["text"] == "Skjemaet oppgir 1 hjemmel. Den finnes i dataene."
    assert "feil" not in form_matter([PLACED])["short"]["text"]


SECTION_22 = {"act_id": "law:2019-06-21-32", "act_title": "Lov om offisiell statistikk og Statistisk sentralbyrå (statistikkloven)", "act_short_title": "Statistikkloven", "act_in_build": True, "section_id": "section:2019-06-21-32:kapittel-6-paragraf-2",
              "section_number": "22", "lovdata_url": "https://lovdata.no/lov/2019-06-21-32/§22", "words": "Fra samme tid oppheves lov 16. juni 1989 nr. 54 om offisiell statistikk og Statistisk Sentralbyrå.", "act_in_force_on": None, "review_status": "unreviewed"}
STATISTICS = {"title_as_written": "Statistikkloven", "to_document_id": "law:1989-06-16-54", "repeal": SECTION_22}
LOCAL = {"title_as_written": "Forskrift om skogsdrift, Oslo mv", "to_document_id": "forskrift:1993-04-02-268", "repeal": None}
ALL_TEXT = "formMessage.textOf(m, formMessage.empty(), '2026-12-23')"


@needs_node
def test_a_basis_an_act_repeals_is_shown_with_the_acts_acts_own_words():
    """Statistikkloven § 22 repeals the act of 1989 that form NG states (issue #1014)."""
    m = form_matter([STATISTICS])
    assert m["short"]["text"] == "Skjemaet oppgir 1 hjemmel. Den finnes ikke i dataene: lov 16.6.1989 nr. 54 («Statistikkloven»). En nyere lov sier at den oppheves (ikke validert)."
    said = m["found"][1]
    assert said["label"] == "Funnet av et program" and said["text"] == "Om lov 16.6.1989 nr. 54: § 22 i Statistikkloven (lov 21.6.2019 nr. 32) sier: «" + SECTION_22["words"] + "» Vi vet ikke når opphevingen gjelder fra. Ikke validert."
    assert said["refs"] == [{"publisher": "Lovdata", "title": "Statistikkloven § 22", "url": SECTION_22["lovdata_url"], "date": "Vi vet ikke hvilken dag filene ble hentet"}]
    text = " ".join(b["text"] for b in form_matter([STATISTICS], then=ALL_TEXT))
    assert SECTION_22["words"] in text and "betyr ikke at den er opphevet" not in text and "At en hjemmel oppheves, betyr ikke at skjemaet er uten hjemmel." in text


@needs_node
def test_a_local_regulation_keeps_the_caution_and_no_word_of_repeal_is_added():
    m, text = form_matter([LOCAL]), " ".join(b["text"] for b in form_matter([LOCAL], then=ALL_TEXT))
    assert len(m["found"]) == 1 and "opphev" not in m["short"]["text"] + m["found"][0]["text"]
    assert m["means"] == "At en hjemmel ikke finnes i dataene, betyr ikke at den er opphevet, eller at skjemaet er uten hjemmel."
    assert text.count("opphev") == 1 and "Det kan være en lokal forskrift" in text


@needs_node
def test_a_form_with_both_says_which_basis_nothing_was_found_to_repeal():
    m = form_matter([STATISTICS, LOCAL])
    assert m["short"]["text"].endswith("Nyere lover eller forskrifter sier at 1 av disse oppheves (ikke validert).")
    assert m["means"].startswith("Vi fant ingen lov eller forskrift som opphever forskrift 2.4.1993 nr. 268. At en hjemmel ikke finnes i dataene, betyr ikke") and "At en hjemmel oppheves, betyr ikke" in m["means"]


@needs_node
def test_words_from_lovtidend_lead_to_the_announcement_and_the_acts_own_day_is_told():
    customs = {"title_as_written": "Tollforskriften", "to_document_id": "forskrift:2008-12-17-1502", "repeal": {**SECTION_22, "act_id": "forskrift:2022-12-13-2162", "act_title": "Forskrift om oppheving", "act_short_title": None, "act_in_build": False,
               "section_id": None, "section_number": None, "lovdata_url": None, "words": "Forskrift 17. desember 2008 nr. 1502 oppheves", "act_in_force_on": "2023-01-01"}}
    said = form_matter([customs])["found"][1]
    assert said["text"].endswith("Forskrift om oppheving (forskrift 13.12.2022 nr. 2162) i Norsk Lovtidend sier: «Forskrift 17. desember 2008 nr. 1502 oppheves». Forskriften trådte i kraft 1.1.2023. Ikke validert.")
    assert said["refs"][0]["url"] == "https://lovdata.no/dokument/LTI/forskrift/2022-12-13-2162" and said["refs"][0]["date"] == "Slik det sto i Norsk Lovtidend. Forskriften er fra 13.12.2022"


@needs_node
@pytest.mark.parametrize(("title", "shown"), [("Forskrift om levering av ligningsoppgaver til ligningsmyndighetene.", "Forskrift om levering av ligningsoppgaver til ligningsmyndighetene ("), ("Forskrift om eksport av luftfartøy mv.", "Forskrift om eksport av luftfartøy mv. (")])
def test_a_full_stop_after_a_title_is_left_out_but_not_that_of_an_abbreviation(title: str, shown: str):
    repeal = {**SECTION_22, "act_id": "forskrift:2003-12-22-1779", "act_title": title, "act_short_title": None, "section_id": None}
    assert shown in form_matter([{**STATISTICS, "repeal": repeal}])["found"][1]["text"]


@needs_node
def test_other_forms_with_the_same_basis_are_counted_and_those_of_another_owner_are_named():
    old = OLD
    others = [{"form_id": "f2", "form_title": "Søsken", **old}, {"form_id": "f3", "form_title": "Nabo", "owner_name": "NABOETATEN", **OLD, "title_as_written": "Gammelloven"}, {"form_id": "f4", "form_title": "Fremmed", "owner_name": "NABOETATEN", **PLACED}]
    assert [f["text"] for f in form_matter([old, *others])["shared"]] == ["2 andre skjemaer oppgir lov 3.6.1994 nr. 15. 1 av dem har en annen eier: «Nabo» (NABOETATEN)."]
    assert form_matter([old, others[1]])["shared"][0]["text"] == "1 annet skjema oppgir lov 3.6.1994 nr. 15. Det har en annen eier: «Nabo» (NABOETATEN)."
    assert form_matter([old, others[0]])["shared"][0]["text"] == "1 annet skjema oppgir lov 3.6.1994 nr. 15. Det har samme eier."
    assert form_matter([old, others[0]])["shared"][0]["away"] == 0 and form_matter([old])["shared"] == []


@needs_node
def test_a_form_that_states_a_whole_act_shares_it_with_the_forms_that_state_a_section_of_it():
    """Issue #1015: two forms on the act and one on a section of it are 2 others."""
    act = {"to_document_id": "law:2003-12-19-124", "to_document_title": "Prøveloven"}
    whole, section = {**act, "to_id": "law:2003-12-19-124", "to_kind": "law"}, {**PLACED, **act}
    rows = [whole, {"form_id": "f2", "form_title": "Søsken", **whole}, {"form_id": "f3", "form_title": "Nabo", "owner_name": "NABOETATEN", **section}, {"form_id": "f3", "form_title": "Nabo", "owner_name": "NABOETATEN", **section, "to_id": "s2"}]
    assert [f["text"] for f in form_matter(rows)["shared"]] == ["2 andre skjemaer oppgir Prøveloven eller en paragraf i loven. 1 av dem har en annen eier: «Nabo» (NABOETATEN)."]
    # A form that states a section shares that section, and not the rest of the act.
    assert [f["text"] for f in form_matter([section, *rows[1:3]])["shared"]] == ["1 annet skjema oppgir § 2 i Prøveloven. Det har en annen eier: «Nabo» (NABOETATEN)."]


@needs_node
@pytest.mark.parametrize(("links", "says"), [([PLACED], "Skjemaet oppgir 1 hjemmel. Den finnes i dataene."), ([OLD], "Skjemaet oppgir 1 hjemmel. Den finnes ikke i dataene: lov 3.6.1994 nr. 15 («Lov om noe gammelt»)."),
                                              ([{"title_as_written": "Uklar lov"}], "Skjemaet oppgir 1 hjemmel. Vi klarte ikke å lese hva registeret viser til: «Uklar lov»."),
                                              ([PLACED, {**PLACED, "to_id": "s2"}], "Skjemaet oppgir 2 ulike hjemler. Alle finnes i dataene.")])
def test_the_short_of_it_is_right_for_one_basis_and_for_several(links: list[dict], says: str):
    assert form_matter(links)["short"]["text"] == says


# From service_areas.json and service_area_forecasts.json on the portal (build b91180969adcbcf40, issue #1010).
NURSERY = {"id": "service_area:barnehage", "label": "Barnehage", "links": [{"group_id": "group:age:1-5", "basis": "age_in_law"}]}
CARE = {"id": "service_area:omsorgstjenester", "label": "Helse- og omsorgstjenester i hjemmet og i institusjon",
        "links": [{"group_id": "group:age:80+", "basis": "not_age_limited"}, {"group_id": "group:age:67+", "basis": "not_age_limited"}]}


def service_line(group: str, residents: int, net: int, *rows) -> dict:
    return {"group_id": "group:age:" + group, "residents_year": "2026", "residents": residents, "year": "2025", "net": net,
            "forecast": [{"alternative": alt, "year": year, "residents": people, "net_change": change} for alt, year, people, change in rows]}


def care_lines() -> list[dict]:
    return [service_line("80+", 337, net, ("MMMM", "2030", 414, first), ("MMMM", "2040", 620, last))
            for net, first, last in [(14831, 3389, 12455), (86535, 19772, 72669), (78659, 17973, 66055)]]


def kommune_texts(area: dict, lines: list[dict], name: str = "Tynset", *, omit_same: bool = False, read: str = "") -> list[str]:
    """The two texts as copied from the workbench, with the same area selected."""
    meeting = (ROOT / "site/portal/src/workbench_case.js").read_text("utf-8")
    node = render("((area, lines, name, out, read) => {" + PAGE + meeting + """
      const m = { name, title: area.label, areas: [area], options: [], steps: [], figures: workbench.figuresOf(area, lines, name, read) };
      const paper = { area: area.id, title: "", when: "", out, ideas: [], same: {}, own: { title: "" } };
      const check = { ...caseCheck.empty(), area: area.id };
      return [workbench.textOf(m, paper, "2026-12-27"), caseCheck.textOf(m, check, "2026-12-27")].map(workbench.plainOf);
    })""", {"__args": [area, lines, name, ["same"] if omit_same else [], read]})
    assert len(node["children"]) == 2
    return node["children"]


@needs_node
def test_the_case_and_meeting_texts_give_the_peak_in_the_four_year_plan():
    nursery = service_line("1-5", 294, 77863, ("MMMM", "2030", 343, 12977), ("MMMM", "2040", 299, 1324),
                           ("LLML", "2030", 321, 7151), ("HHMH", "2030", 360, 17479), ("LLML", "2040", 209, -22511), ("HHMH", "2040", 362, 18009))
    for words in kommune_texts(NURSERY, [nursery]):
        assert "294 i 2026" in words and "343 i 2030 (321 med lav vekst, 360 med høy) og 299 i 2040 (209 med lav vekst, 362 med høy)" in words
        assert "13 mill. kr høyere i 2030 og 1,3 mill. kr høyere i 2040" in words
        assert "ikke en budsjettprognose" in words and "også yngre mottar tjenestene" not in words


@needs_node
def test_the_care_costs_add_all_three_lines_and_keep_the_caution_beside_the_sum():
    paper, meeting = kommune_texts(CARE, care_lines())
    for words in (paper, meeting):
        assert words.count("Innbyggere 80 år og eldre") == 1 and "414 i 2030 og 620 i 2040" in words
        assert "41,1 mill. kr høyere i 2030 og 151,2 mill. kr høyere i 2040. Loven setter ingen aldersgrense" in words
        assert "80 år og eldre er prosjektets eget valg av planleggingsgruppe" in words
        assert "også yngre mottar tjenestene, og kostnaden gjelder brukere i alle aldre" in words
    assert "620 i 2040. Loven setter ingen aldersgrense" in paper   # the counts are in a different section
    assert meeting.count("også yngre mottar tjenestene") == 1   # the counts and costs stand together


@needs_node
def test_the_care_count_keeps_the_caution_when_the_reader_leaves_out_the_alternative():
    paper, _ = kommune_texts(CARE, care_lines(), omit_same=True)
    assert "Fortsette som i dag" not in paper and "Med samme beløp" not in paper
    assert "620 i 2040. Loven setter ingen aldersgrense" in paper and "også yngre mottar tjenestene" in paper


@needs_node
def test_the_care_count_keeps_the_caution_without_a_total_cost():
    lines = care_lines()
    lines[1]["net"] = None
    for words in kommune_texts(CARE, lines):
        assert "SSB har ikke et samlet tall" in words and "Med samme beløp" not in words
        assert "620 i 2040. Loven setter ingen aldersgrense" in words and words.count("også yngre mottar tjenestene") == 1


@needs_node
@pytest.mark.parametrize(("missing", "kept"), [("2030", "151,2 mill. kr høyere i 2040"), ("2040", "41,1 mill. kr høyere i 2030")])
def test_one_missing_care_amount_rules_out_the_total_for_that_year_only(missing: str, kept: str):
    lines = care_lines()
    if missing == "2030":
        lines[1]["forecast"].pop(0)
    else:
        lines[1]["forecast"][1]["net_change"] = None
    for words in kommune_texts(CARE, lines):
        assert "414 i 2030 og 620 i 2040" in words
        assert "er utgiften " + kept + ". Loven setter ingen aldersgrense" in words


@needs_node
def test_a_fall_in_2030_and_a_rise_in_2040_are_both_told():
    school = {"id": "service_area:grunnskole", "label": "Grunnskole", "links": [{"group_id": "group:age:6-15", "basis": "age_from_grade"}]}
    for words in kommune_texts(school, [service_line("6-15", 618, 116042, ("MMMM", "2030", 576, -7886), ("MMMM", "2040", 694, 14271))]):
        assert "7,9 mill. kr lavere i 2030 og 14,3 mill. kr høyere i 2040" in words and "ikke en innsparing" in words


@needs_node
def test_a_lower_net_amount_does_not_always_mean_fewer_residents():
    area = {"id": "service_area:helsestasjon-skolehelse", "label": "Helsestasjons- og skolehelsetjeneste", "links": [{"group_id": "group:age:0-20", "basis": "age_in_law"}]}
    line = service_line("0-20", 166, -820, ("MMMM", "2030", 192, -128), ("MMMM", "2040", 198, -158))
    for words in kommune_texts(area, [line], "Gamvik"):
        assert "166 i 2026" in words and "192 i 2030 og 198 i 2040" in words
        assert "0,1 mill. kr lavere i 2030 og 0,2 mill. kr lavere i 2040" in words
        assert "færre innbyggere" not in words and words.count("ikke en innsparing") == 1


@needs_node
def test_a_zero_change_is_not_a_missing_figure():
    for words in kommune_texts(NURSERY, [service_line("1-5", 632, 163453, ("MMMM", "2030", 632, 0), ("MMMM", "2040", 595, -9569))], "Vefsn"):
        assert "om lag den samme i 2030 og 9,6 mill. kr lavere i 2040" in words and "ikke en innsparing" in words


@needs_node
@pytest.mark.parametrize(("picked", "found", "says"), [
    (0, 0, "Et program har ikke funnet mulige plikter for kommunen i Prøveloven. Det betyr ikke at det ikke finnes noen."),
    (0, 1, "Den ene mulige plikten et program har funnet i Prøveloven, er ikke valgt. Det betyr ikke at den ikke gjelder."),
    (1, 1, "Den ene paragrafen et program har funnet i Prøveloven, er valgt."),
    (0, 3, "Ingen av de 3 mulige pliktene et program har funnet i Prøveloven, er valgt. Det betyr ikke at ingen av dem gjelder."),
    (1, 3, "Valgt er 1 av 3 paragrafer et program har funnet i Prøveloven."),
])
def test_the_text_counts_the_possible_duties_in_plain_words_also_when_there_is_one_or_none(picked: int, found: int, says: str):
    """QA's second review of PR #475: "Ingen av de 1 mulige pliktene"."""
    source = re.search(r"  function pickedOf\(.+?\n  }\n", (ROOT / "site/portal/src/workbench.js").read_text("utf-8"), re.S).group(0)
    done = run_node(f"const number = String; {source} process.stdout.write(pickedOf({picked}, {found}, 'Prøveloven'))", check=True)
    assert done.stdout == says


@needs_node
@pytest.mark.parametrize(("verdict", "status", "links", "says"), [
    (None, None, 1, ""),
    ("dead", 404, 0, " Lenken svarte 404 da vi sjekket den 22.12.2026."),
    ("moved_home", 200, 1, " Lenken førte til forsiden av et nettsted da vi sjekket den 22.12.2026."),
])
def test_a_dead_source_is_no_link_in_the_copied_text_and_the_text_says_what_it_answered(verdict: str | None, status: int | None, links: int, says: str):
    source = {"kind": "source", "n": 1, "text": "Prøve: Plan.", "url": "https://example.no/plan", "date": "Lest 22.12.2026."}
    noted = f"linksNoted.set({json.dumps(source['url'])}, {json.dumps({'verdict': verdict, 'http_status': status, 'checked_on': '2026-12-22'})});" if verdict else ""
    node = render(f"((b) => {{ {noted} {PAGE}\n return el('div', {{ plain: workbench.plainOf([b]) }}, workbench.drawn([b], false)); }})", source)
    plain = "[1] Prøve: Plan. https://example.no/plan . Lest 22.12.2026." + says
    assert node["attrs"]["plain"] == plain and text(node) == plain
    assert len(find(node, "a")) == links


# --- the utreder's workbench, on the plain functions ---------------------------------------------------------------------

CARRIES_OUT = "\n".join(re.search(rf"^const {name} = .+;$", (ROOT / "site/portal/src/core.js").read_text("utf-8"), re.M).group(0) for name in ("IT", "itOf", "documentCarriesOut"))


def section_report(then: str, **more):
    """What the utreder's workbench makes of one section, from rows made here. A layer that is not given is one the build does not have."""
    helpers = """const day = w => { const [y, m, d] = w.slice(0, 10).split("-").map(Number); return d + "." + m + "." + y; }, number = String, enc = encodeURIComponent, sectionHead = n => "§ " + n, sectionLabel = (n, t) => "§ " + n + " " + t, sectionOwnTitle = (n, t) => t === "§ " + n ? null : t, docName = (t, s) => s || t,
      lowerFirst = t => t.charAt(0).toLowerCase() + t.slice(1), citedAct = p => { const [, y, m, d, n] = p.match(/lov\\/(\\d+)-(\\d+)-(\\d+)-(\\d+)/); return "lov " + Number(d) + ". " + { "06": "juni" }[m] + " " + y + " nr. " + n; }, issuedUnder = r => r.type === "HJEMLER", basisInText = r => r.type === "HJEMMEL_IN_TEXT", lineName = l => l.label, kroner = n => n + " tusen kr", groupWords = g => g, PORTAL = "https://portal.example/";
      """ + CARRIES_OUT
    source = WAYS + "".join(re.search(rf"const {name} = .+?\n}}\)\(\);\n", (ROOT / "site/portal/src" / file).read_text("utf-8"), re.S).group(0) for name, file in (("workbench", "workbench.js"), ("sectionReport", "workbench_section.js")))
    d = {"section": {"id": "s1", "number": "2", "title": "Prøving", "text": "Kommunen skal prøve.", "lovdata_url": "https://lovdata.no/lov/x/§2", "document": {"id": "law:x", "title": "Prøveloven", "short_title": None}}, "asOf": {"laws": "2026-12-22T00:00:00Z", "regulations": "2026-12-21T00:00:00Z"}, "incoming": [], **more}
    done = run_node(f"{helpers}\n{source}\nconst m = sectionReport.matterOf({json.dumps(d)}), s = sectionReport.empty(), said = () => sectionReport.textOf(m, s, '2026-12-24').map(b => (b.label ? b.label + ': ' : '') + b.text), layer = id => m.layers.find(l => l.id === id);\nconsole.log(JSON.stringify({then}))")
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def under(n: int) -> dict:
    return {"type": "HJEMLER", "from_document_id": f"forskrift:{n}", "from_document_title": f"Forskrift {n}", "from_document_short_title": None, "from_section_id": None, "from_section_number": None}


@needs_node
def test_a_layer_the_build_lacks_is_not_told_as_nothing_found():
    lacking, empty = section_report("[layer('dommer').n, layer('dommer').none]"), section_report("[layer('dommer').n, layer('dommer').none]", rulings=[])
    assert lacking == [None, "Vi har ikke data om dette nå: dommer som omtaler paragrafen."] and empty == [0, "Vi fant ingen dommer som omtaler paragrafen. Bare noen dommer fra Høyesterett er med."]


@needs_node
def test_a_section_with_no_eu_act_says_what_its_whole_document_says_of_itself():
    """Issue #1029: avfallsforskriften § 9-4 was said to link to no EU act, and not that the regulation says that it carries out 28."""
    regulation = {"id": "s1", "number": "9-4", "title": "Prøving", "text": "Tekst.", "lovdata_url": "https://lovdata.no/x/§9-4", "document": {"id": "forskrift:x", "kind": "forskrift", "title": "Prøveforskriften", "short_title": None, "eli": "https://lovdata.no/x"}}
    says = "Forskriften sier selv at den gjennomfører 28 EU-rettsakter. Vi vet ikke hvilke av dem paragrafen gjelder."
    found = section_report("[layer('eos').n, layer('eos').none, layer('eos').ofWhole.says, said()]", section=regulation, acts=[], documentCarriesOut=28)
    assert found[0] == 0 and found[1].startswith("Paragrafen lenker ikke til noen EU-rettsakt.")
    assert (found[2]["label"], found[2]["text"], [(r["title"], r["url"]) for r in found[2]["refs"]]) == ("Fakta", says, [("Prøveforskriften", "https://lovdata.no/x")])
    assert sum(says in line for line in found[3]) == 1   # and in the draft the reader copies
    for none in ({"documentCarriesOut": 0}, {}):
        assert section_report("[layer('eos').ofWhole, said().join(' ')]", section=regulation, acts=[], **none)[0] is None
        assert "sier selv at den gjennomfører" not in section_report("said().join(' ')", section=regulation, acts=[], **none)
    own = [{"act": "32008r1331", "mentions": 1, "carries_out": 1, "names": 0}]
    assert says not in section_report("said().join(' ')", section=regulation, acts=own, documentCarriesOut=28)
    assert section_report("documentCarriesOut({ kind: 'law' }, 1)") == "Loven sier selv at den gjennomfører 1 EU-rettsakt. Vi vet ikke om den har noe med paragrafen å gjøre."


@needs_node
@pytest.mark.parametrize(("levels", "title", "one", "words"), [
    (["fylkeskommune"], "mulige plikter for fylkeskommunen i paragrafen", "mulig plikt for fylkeskommunen i paragrafen", "«fylkeskommunen skal»"),
    (["kommune"], "mulige plikter for kommunen i paragrafen", "mulig plikt for kommunen i paragrafen", "«kommunen skal»"),
    (["fylkeskommune+kommune"], "mulige plikter for kommunen i paragrafen", "mulig plikt for kommunen i paragrafen", "«kommunen skal»")])
def test_a_duty_of_the_fylkeskommune_alone_is_not_called_the_kommunes(levels: list[str], title: str, one: str, words: str):
    """What QA and the builder left from PR #1178 (issue #1023)."""
    rows = [{"levels": level, "statements": [{"sentence": "Fylkeskommunen skal prøve."}]} for level in levels]
    assert section_report("(l => [l.title, l.one, l.short[0].text])(layer('plikter'))", duties=rows) == [title, one, f"1 setning i paragrafen har ord som {words}."]


@needs_node
def test_a_long_list_of_regulations_says_how_many_are_not_named():
    said = section_report("layer('forskrifter').says.map(x => x.text)", incoming=[under(n) for n in range(33)] + [under(1)])
    assert said[0].startswith("33 forskrifter oppgir paragrafen som hjemmel: Forskrift 0; Forskrift 1;") and said[0].endswith("Forskrift 29; 3 til (hele listen: https://portal.example/#section/s1).")
    assert section_report("m.ground.change.map(x => x.text)", incoming=[under(1)]) == ["1 forskrift oppgir paragrafen som hjemmel."]


@needs_node
def test_the_spread_between_kommuner_is_half_of_them_and_is_not_worked_out_from_a_few():
    rows = [{"net_kroner_per_resident": 1000 * n} for n in range(1, 42)] + [{"net_kroner_per_resident": None}]
    assert section_report(f"sectionReport.middleHalf({json.dumps(rows)})") == {"of": 41, "low": 11000, "high": 31000}
    assert section_report(f"sectionReport.middleHalf({json.dumps(rows[:19])})") is None


@needs_node
def test_every_model_and_day_behind_the_text_is_named_once_and_only_when_its_words_are_in_the_text():
    service = lambda n, model: {"id": f"t{n}", "label": f"Tjeneste {n}", "recipients": None, "generated_by": {"model": model, "version": "1"}, "drafted": "2026-12-19"}  # noqa: E731
    services = [service(1, "A"), service(2, "A"), service(3, "B")]
    told = section_report("said()", services=services)
    assert "Tekst merket «fra KI» er skrevet av A 1, 19.12.2026; B 1, 19.12.2026. Ingen fagperson har validert den." in told
    assert "Analyse fra KI: KI har koblet 2 tjenester til paragrafen ut fra teksten i den: Tjeneste 1; Tjeneste 2." in told and "Analyse fra KI: KI har også koblet 1 tjeneste til paragrafen ut fra teksten i den: Tjeneste 3." in told
    assert not any("fra KI" in line for line in section_report("(s.skip = ['tjenester'], said())", services=services))


MAKER = {"generated_by": {"model": "A", "version": "1"}, "written_on": "2026-12-22"}
SHARED = [{"id": f"t{n}", "label": f"Tjeneste {n}", "recipients": None, "sections": [{"section_id": "s1", "by": by, **MAKER}]} for n, by in enumerate(("section", "duty", "place", "place", "place", "place"))]
TIES = [{"service_type_id": "t2", "via": "named"}, {"service_type_id": "t3", "via": "chapter", "chapter_title": "Byggesak"}, {"service_type_id": "t4", "via": "document"}]


@needs_node
def test_every_service_of_the_shared_answer_is_in_the_list_with_what_ai_tied_it_to():
    """Issue #1028: the top said one service must be checked, and the list and the copied text said that AI had tied none."""
    services = section_report(f"sectionReport.servicesOf({json.dumps(SHARED)}, {json.dumps(TIES)})")
    told = [line.removeprefix("Analyse fra KI: ") for line in section_report("said()", services=services) if "Tjeneste " in line]
    assert told == ["KI har koblet 1 tjeneste til paragrafen ut fra teksten i den: Tjeneste 0.", "KI har også koblet 1 tjeneste til paragrafen ut fra plikten i den: Tjeneste 1.",
                    "KI har også koblet 1 tjeneste til paragrafen ut fra overskriften: Tjeneste 2.", "KI har også koblet 1 tjeneste til kapitlet «Byggesak», ikke til paragrafen selv: Tjeneste 3.",
                    "KI har også koblet 1 tjeneste til hele loven, ikke til paragrafen selv: Tjeneste 4.", "KI har også koblet 1 tjeneste til kapitlet eller loven, ikke til paragrafen selv: Tjeneste 5."]
    title = "layer('tjenester').title"
    assert section_report(title, services=services) == "tjenester KI har koblet til paragrafen, kapitlet eller loven"
    assert section_report(title, services=services[3:]) == "tjenester KI har koblet til kapitlet eller loven" and section_report(title, services=services[:3]) == "tjenester KI har koblet til paragrafen"
    assert "KI har ikke koblet noen tjeneste til paragrafen. Listen over tjenester er ikke komplett." in section_report("said()", services=[])


COST = {"text": "Det er netto driftsutgifter i 2025.", "refs": [{"publisher": "SSB", "title": "Tabell 12367", "url": "https://www.ssb.no/statbank/table/12367", "date": "Tall for 2025"}], "functions": 2, "own": True, "amount": "658 tusen kr"}


@needs_node
def test_the_cost_of_the_shared_answer_stands_in_the_list_where_no_service_area_has_accounts():
    without, area = "Vi kan derfor ikke si hva kommunene bruker.", {"id": "a", "label": "Prøving", "cost_lines": []}
    line = {"id": "c", "label": "Prøving", "net": 5, "year": "2025", "kommuner": 3, "users": None, "group_id": None}
    for areas in (None, [], [area]):
        told = section_report("[layer('kostnad').lead, layer('kostnad').title, m.ground.same.map(x => x.text), said()]", areas=areas, cost=COST)
        assert told[:3] == ["658 tusen kr", "brukte kommunene netto på tjenestene", ["Kommunene brukte til sammen 658 tusen kr netto på KOSTRA-funksjonene til tjenestene i listen."]]
        assert "Regnestykke fra Forvaltningstvilling Norge: " + COST["text"] in told[3] and not any(without in line for line in told[3])
    assert section_report("layer('kostnad').title", areas=[], cost={**COST, "own": False}) == "brukte fylkeskommunene netto på tjenestene"
    assert section_report("layer('kostnad').lead", areas=[{**area, "cost_lines": [line]}], cost=COST) == "5 tusen kr"   # the service area says more
    assert any(without in line for line in section_report("said()", areas=[], cost=None))


@needs_node
def test_the_section_bench_gives_the_day_ssbs_figures_were_fetched_where_the_answer_has_it():
    """Issue #1506: the source list always said «Vi vet ikke hvilken dag tallet ble hentet», though the answer's own sources give the day."""
    line = {"id": "c", "label": "Prøving", "net": 5, "year": "2025", "kommuner": 3, "users": 7, "users_table": "ssb:11933", "users_label": "Brukere", "users_year": "2025", "group_id": None}
    areas, dates = [{"id": "a", "label": "Prøving", "cost_lines": [line]}], "[...layer('kostnad').says, ...m.ground.agreement].flatMap(b => b.refs).map(r => r.date)"   # the sum, SSB's count of users, and the count of kommuner beside «Avtale»
    spread = {"c": [{"net_kroner_per_resident": 100}]}
    known, unknown = section_report(dates, areas=areas, spread=spread, read="30.12.2026"), section_report(dates, areas=areas, spread=spread)
    assert len(known) == 3 and set(known) == {"Tall for 2025. Hentet fra SSB 30.12.2026"}
    assert len(unknown) == 3 and set(unknown) == {"Tall for 2025. Vi vet ikke hvilken dag tallet ble hentet"}
    assert "read: ssbDays(areas && areas.provenance)" in (ROOT / "site/portal/src/workbench_section.js").read_text("utf-8")


@needs_node
def test_without_ais_text_each_alternative_asks_the_reader_for_the_reasons_until_they_are_written():
    told = section_report("said()")
    assert told.count("Må fylles ut av dere: hva som taler for og mot.") == 6 and not any("det samme for alle paragrafer" in line for line in told)
    assert section_report("(s.ways.money.gives = 'Prøve', said())").count("Må fylles ut av dere: hva som taler for og mot.") == 5


def test_two_laws_with_one_name_are_told_apart_by_their_date_and_whether_they_are_in_force():
    """QA on PR #566: «forvaltningsloven § 28» gave two rows a reader could not tell apart."""
    code = (ROOT / "site" / "portal" / "src" / "workbench_ways.js").read_text("utf-8")
    row = code[code.index("Flere paragrafer passer"):]
    assert "madeOn(s), inForceTag(s.document_in_force_state" in row[:row.index(": said)")]


# --- the workbench for an adviser at Stortinget, on the plain functions --------------------------------------------------

def background(then: str, rows=(), **more):
    """What the background note is made of, from rows made here."""
    front = "\n".join(re.search(rf"^{start}.+?^}}$" if start.startswith("function") else rf"^{start}.+?;$", (ROOT / "site/portal/src" / file).read_text("utf-8"), re.S | re.M).group(0) for start, file in (
        ("const ORIGIN_FROM", "explorer.js"), ("const beforeOrigin", "explorer.js"), ("function actWords", "storting.js"), ("const changeWords", "storting.js"), ("const ROLE_WORDS", "storting.js"), ("const roleWords", "storting.js"),
        ("const sessionWords", "storting.js"), ("const NOT_IN_LOVTIDEND_FILES", "core.js"), ("function announcedAt", "core.js")))
    report = re.search(r"const backgroundReport = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_storting.js").read_text("utf-8"), re.S).group(0)
    d = {"changes": list(rows), "decisions": [], "sessions": ["2026-2027"], "read": "2026-12-22T04:00:00Z", "ministries": ["Prøvedepartementet"], "isLaw": True, "limits": "", "texts": None, **more}
    return section_report(f"(() => {{ {front}\n{report}\nconst n = backgroundReport.matterOf(m, {json.dumps(d)}), t = backgroundReport.empty(), note = () => backgroundReport.textOf(n, t, '2026-12-24').map(b => (b.label ? b.label + ': ' : '') + b.text); return {then}; }})()")


def act(number: int, role: str = "amending_act", **more) -> dict:
    return {"act_id": f"law:2010-05-0{number}-{number}", "act_href": f"lov/2010-05-0{number}-{number}", "act_date": f"2010-05-0{number}", "act_title": None, "act_short_title": None, "role": role, "marked_by_act": False, "origin": None, **more}


@needs_node
def test_only_acts_that_change_the_section_are_told_as_changes_and_each_stands_once():
    rows = [act(5, "commencement"), act(4), act(4), act(3, "reference"), act(2, "commencement", marked_by_act=True), act(1, "changed_the_amending_act")]
    assert background("n.changes.map(c => c.words)", rows) == ["lov 4.5.2010 nr. 4", "lov 2.5.2010 nr. 2"]


@needs_node
def test_an_act_from_before_the_open_files_is_not_said_to_lack_a_decision():
    old = act(1, act_id="law:1995-05-01-9", act_href="lov/1995-05-01-9", act_date="1995-05-01")
    assert background("n.changes[0].statement.text", [old]) == "Lov 1.5.1995 nr. 9. Den er fra før 2001, og vedtaket i Stortinget er ikke i dataene."
    assert background("n.changes[0].statement.text", [act(1)]) == "Lov 1.5.2010 nr. 1. Vi har ikke hvilket vedtak som står bak."


@needs_node
def test_a_day_that_lies_ahead_is_never_told_as_the_last_thing_that_happened_and_a_vote_without_a_count_is_not_zero():
    votes = [{"time": "2026-12-18T10:00:00", "topic": "Lovens overskrift.", "adopted": True, "votes_for": 88, "votes_against": 12}, {"time": None, "topic": None, "adopted": None, "votes_for": None, "votes_against": None}]
    case = {"title": "Prøvesak", "url": "https://www.stortinget.no/x", "finished": True, "events": [{"date": "2026-12-18", "step": "Vedtak"}, {"date": "2027-04-01", "step": "Lov"}], "vote_list": votes}
    stands, *told = background("[n.cases[0].stands.text, ...n.layers[0].says.map(x => x.text)]", [act(1)], decisions=[{"cases": [case]}])
    assert stands == "Saken «Prøvesak» er ferdig behandlet. Siste hendelse var 18.12.2026, «Vedtak»."
    assert told == ["Votering 18.12.2026, Lovens overskrift: vedtatt. For 88, mot 12.", "Votering, uten oppgitt tema: utfallet er ikke oppgitt. Stortinget oppgir ingen tall."]


@needs_node
def test_the_note_has_the_newest_changes_and_says_how_many_are_left():
    rows = [act(n) for n in (5, 4, 3, 2, 1)]
    told = background("note()", rows)
    assert sum(line.startswith("Fakta: Lov ") for line in told) == 3 and any(line.startswith("Dette er de nyeste. 2 eldre endringer er ikke tatt med her.") for line in told)
    assert sum(line.startswith("Fakta: Lov ") for line in background("(t.all = true, note())", rows)) == 5


@needs_node
def test_a_section_of_a_regulation_is_told_as_that_and_not_as_one_that_was_never_changed():
    told = background("note()", changes=None, isLaw=False)
    assert "Fakta: Paragrafen står i en forskrift, ikke i en lov." in told and "Endringer av paragrafer i forskrifter er ikke med her." in told


@needs_node
def test_a_question_comes_only_with_the_thing_the_data_does_not_say():
    assert background("n.questions.map(q => q.id)") == ["effect", "cost"]
    assert background("n.questions.every(q => q.asks === null && q.text.length > 0)") is True


@needs_node
def test_what_the_government_wrote_of_the_section_can_be_taken_into_both_texts():
    """The section's page had the remarks from the bills (#574), and the workbenches gathered them without showing them."""
    bill = {"url": "https://kudos.dfo.no/x", "file_url": "https://kudos.dfo.no/x.pdf", "page": 7, "act_id": "law:2010-05-01-1", "act_date": "2010-05-01", "act_title": "Prøveloven", "bill": "Prop. 1 L (2009–2010)", "ministry": "Prøvedepartementet"}
    code = (ROOT / "site/portal/src/workbench_section.js").read_text("utf-8")
    assert code.count('"lovforslag", "forarbeider", "dommer"]') == 2 and background("backgroundReport.LAYERS.includes('lovforslag')") is True
    told = [line for line in section_report("said()", bills=[bill]) if "Regjeringen forklarte paragrafen i Prop. 1 L" in line]
    assert len(told) == 1 and "Stortinget kan ha endret det regjeringen foreslo." in told[0]


# --- the workbench for one who advises businesses, on the plain functions ------------------------------------------------

def standing(note: str, href: str, today: str = "2026-12-24") -> list:
    """What the note says of when the act applies: its words, the day, and which group the change belongs to."""
    return notice(f"(() => {{ const st = clientNotice.standingOf({json.dumps(note)}, {json.dumps(href)}); return [st.words, st.date, clientNotice.groupOf(st, {json.dumps(today)}), clientNotice.whenOf(st, '2026-08-01', []).text]; }})()")


def notice(then: str, rows=(), **more):
    report = re.search(r"const clientNotice = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_notice.js").read_text("utf-8"), re.S).group(0)
    words = "\n".join(re.search(rf"^const {name} = .+?;$", (ROOT / "site/portal/src/lists.js").read_text("utf-8"), re.S | re.M).group(0) for name in ("minutesWords", "dayMonth", "timesWords", "siteOnly"))
    d = {"changes": list(rows), "forms": [], "head": None, "isLaw": True, "limits": "", "today": "2026-12-24", "texts": None, **more}
    return background(f"(() => {{ {words}\nconst linkNote = u => /dead/.test(u) ? {{ words: 'x' }} : null;\n{report}\nconst c = clientNotice.matterOf(m, {json.dumps(d)}), v = clientNotice.empty(), letter = () => clientNotice.textOf(c, v, '2026-12-24').map(b => (b.label ? b.label + ': ' : '') + b.text); return {then}; }})()")


def one_form(**more) -> dict:
    return {"id": "service:brreg:1", "title": "Prøveskjema", "number": "P-1", "owner_name": "PRØVEETATEN", "audience_note": None, "organisation_forms": [], "only_with_employees": False, "industries": [], "occasions": [], "minutes_electronic": None, "minutes_paper": None, "web_address": None, "register_page": None, **more}


@needs_node
def test_the_day_is_the_one_behind_the_act_in_the_note_and_not_the_one_of_the_law_or_of_another_act():
    note = "Endret ved lov 23 nov 2018 nr. 87 (ikr. 1 apr 2019 iflg. res. 15 feb 2019 nr. 125). Endres ved lov 19 juni 2026 nr. 40 (i kraft 1 jan 2027 iflg. res. 18 des 2026 nr. 2988)."
    assert standing(note, "lov/2026-06-19-40") == [["i kraft 1 jan 2027 iflg. res. 18 des 2026 nr. 2988"], "2027-01-01", "ahead", "Endringen gjelder fra 1.1.2027. Lovdata skriver: «i kraft 1 jan 2027 iflg. res. 18 des 2026 nr. 2988»."]
    assert standing(note, "lov/2018-11-23-87")[1:3] == ["2019-04-01", "now"]
    assert standing(note, "lov/2026-06-19-4")[:2] == [[], None]


@needs_node
def test_no_day_set_no_day_given_and_more_than_one_day_are_three_different_things():
    assert standing("Endres ved lov 20 juni 2025 nr. 106 (i kraft fra den tid Kongen bestemmer).", "lov/2025-06-20-106")[1:] == [None, "open", "Datoen er ikke satt. Lovdata skriver: «i kraft fra den tid Kongen bestemmer»."]
    assert standing("Endret ved lov 19 juni 2026 nr. 54.", "lov/2026-06-19-54") == [[], None, "now", "Lovdata oppgir ingen egen dato for denne paragrafen. Lovens siste endring gjelder fra 1.8.2026."]
    parts = "Endret ved lover 6 des 2019 nr. 77 (ikr. 1 jan 2020), 6 des 2019 nr. 77 (ikr. 1 jan 2021, gjelder annet ledd)."
    assert standing(parts, "lov/2019-12-06-77")[1:] == [None, "now", "Deler av endringen har ulik dato. Lovdata skriver: «ikr. 1 jan 2020» og «ikr. 1 jan 2021, gjelder annet ledd»."]
    assert standing(parts, "lov/2019-12-06-77", "2020-06-01")[2] == "ahead"


@needs_node
def test_the_notice_has_the_newest_change_and_the_older_ones_that_are_still_to_come():
    note = "Endres ved lover 1 mai 2010 nr. 1 (i kraft fra den tid Kongen bestemmer), 2 mai 2010 nr. 2 (i kraft 1 juli 2010), 3 mai 2010 nr. 3 (i kraft 1 juli 2010)."
    assert notice("c.told.map(x => x.id)", [act(n, note=note) for n in (3, 2, 1)]) == ["law:2010-05-03-3", "law:2010-05-01-1"]


@needs_node
def test_a_long_text_of_the_register_is_not_cut_and_a_dead_page_is_not_sent_to_a_client():
    told = notice("letter()", [act(1)], forms=[one_form(audience_note="Ord " * 100, web_address="https://dead.no/x")])
    assert "Fakta: Registeret har en lengre beskrivelse av hvem skjemaet gjelder. Den står i kilden." in told and not any("side hos etaten" in line or "Ord Ord" in line for line in told)
    told = notice("letter()", [act(1)], forms=[one_form(audience_note="Alle bønder", web_address="https://etat.no/x", only_with_employees=True)])
    assert "Fakta: Registeret skriver at skjemaet gjelder: «Alle bønder» Det gjelder bare dem som har ansatte." in told and "Fakta: Skjemaet har en side hos etaten." in told


@needs_node
def test_the_choice_decides_which_text_it_is():
    first = [notice(f"(v.choice = '{way}', letter()[0])", [act(1)], forms=[one_form()]) for way in ("", "warn", "wait", "ask", "simplify")]
    assert first == ["KUNDEVARSEL (UTKAST)"] * 3 + ["SPØRSMÅL TIL ETATEN (UTKAST)", "FORSLAG TIL ETATEN (UTKAST)"]


@needs_node
def test_missing_forms_and_missing_changes_are_told_as_what_they_are():
    assert "Vi har ikke data om skjemaene nå." in notice("letter()", [act(1)], forms=None)
    assert "Ingen skjemaer i Oppgaveregisteret oppgir paragrafen som hjemmel." in notice("letter()", [act(1)])
    assert "Endringer av paragrafer i forskrifter er ikke med her." in notice("letter()", changes=None, isLaw=False)


@needs_node
def test_a_form_without_an_estimate_is_not_told_to_the_client_as_sent_in_zero_times():
    known, unknown = (notice("(v.choice = \"simplify\", letter())", [act(1)], forms=[one_form(minutes_electronic=20, submissions_per_year=n)]) for n in (3, None))
    assert "og at det er 3 innsendinger i året." in str(known)
    assert "at én innsending tar" in str(unknown) and "innsendinger" not in str(unknown)



# --- coming changes on both workbenches (issue #1000) ----------------------------------------------------------------------

SEVEN_THREE = "Endret ved lov 18 des 2015 nr. 102 (ikr. 1 jan 2016). Endres ved lov 21 des 2026 nr. 93 (i kraft 1 jan 2027)."


def coming_part(act_id: str = "law:2026-12-21-93", date: str | None = "2027-01-01", **more) -> dict:
    """A part of the list of coming changes for the section, as `comingOn` gives it: the entry's act, title and day with the part."""
    return {"id": "cc-1", "section_id": "s1", "act_id": act_id, "act_title": "Lov om endringer i prøveloven", "date": date, "timing": "in_force" if date else "not_decided", "change": "change",
            "note": SEVEN_THREE, "wording_by": "mark", "wording_cut": False, "wording": [{"says": "§ 7-3 første ledd skal lyde:", "words": ["Egenandelen er 20 prosent av full stønad."]}], **more}


def seven_three(**more) -> dict:
    return act(1, **{"act_id": "law:2026-12-21-93", "act_href": "lov/2026-12-21-93", "act_date": "2026-12-21", "note": SEVEN_THREE, **more})


@needs_node
def test_a_change_still_to_come_gives_its_day_and_that_it_does_not_apply_yet_in_the_facts_and_in_the_note():
    old = act(1, act_id="law:2015-12-18-102", act_href="lov/2015-12-18-102", act_date="2015-12-18", note=SEVEN_THREE)
    first, note = background("[n.changes[0].statement.text, note()]", [seven_three(), old], today="2026-12-29")
    assert first == "Lov 21.12.2026 nr. 93. Den gjelder fra 1.1.2027, og gjelder ikke ennå. Vi har ikke hvilket vedtak som står bak."
    assert "Fakta: " + first in note and "Fakta: Lov 18.12.2015 nr. 102. Den gjelder fra 1.1.2016. Vi har ikke hvilket vedtak som står bak." in note
    # A day not set is not a day passed, and on the day itself the change applies.
    kongen = seven_three(note="Endres ved lov 21 des 2026 nr. 93 (i kraft fra den tid Kongen bestemmer).")
    assert "Datoen er ikke satt, så den gjelder ikke ennå." in background("n.changes[0].statement.text", [kongen], today="2026-12-29")
    assert "gjelder ikke ennå" not in background("n.changes[0].statement.text", [seven_three()], today="2027-01-01")


@needs_node
def test_the_note_has_the_acts_own_words_where_the_list_of_coming_changes_has_them_and_says_so_where_not():
    note = background("note()", [seven_three()], coming=[coming_part()], today="2026-12-29")
    assert "Fakta: Lov 21.12.2026 nr. 93 skriver: «§ 7-3 første ledd skal lyde: Egenandelen er 20 prosent av full stønad.»" in note
    assert not any("Dataene sier ikke hva" in line for line in note)
    bare = background("note()", [seven_three()], coming=[coming_part(wording=[])], today="2026-12-29")
    assert any(line.startswith("Dataene sier ikke hva hver endring gikk ut på.") for line in bare)
    # A long text is cut in the note, and the note says so; the page has it whole.
    long = coming_part(wording=[{"says": "§ 7-3 skal lyde:", "words": ["Ord " * 200]}])
    short, whole = background("[note().find(l => l.includes('skriver: «')), n.changes[0].wording[0].text]", [seven_three()], coming=[long], today="2026-12-29")
    assert "…». Teksten er kuttet her. Hele står i kilden." in short and len(short) < 520 and len(whole) > 800


@needs_node
def test_a_section_of_a_regulation_has_its_coming_changes_and_says_that_only_those_are_there():
    rule = coming_part(act_id="forskrift:2026-12-20-3000", date="2027-07-01", note="Endres ved forskrift 20 des 2026 nr. 3000 (i kraft 1 juli 2027).", wording_by="heading")
    note = background("note()", changes=None, isLaw=False, coming=[rule], today="2026-12-29")
    assert "Fakta: Forskrift 20.12.2026 nr. 3000, «Lov om endringer i prøveloven». Den gjelder fra 1.7.2027, og gjelder ikke ennå. Den står i listen over endringer som kommer." in note
    assert "Endringer av paragrafer i forskrifter er ikke med her." not in note and any("For paragrafer i forskrifter har vi bare endringer som ikke gjelder ennå." in line for line in note)
    assert any("Et program har koblet ordene til paragrafen" in line for line in note)


@needs_node
def test_the_notice_has_the_acts_own_words_and_asks_only_what_the_change_means_where_it_has_them():
    told = notice("letter()", [seven_three()], coming=[coming_part()], today="2026-12-29")
    assert "Fakta: Lov 21.12.2026 nr. 93 skriver: «§ 7-3 første ledd skal lyde: Egenandelen er 20 prosent av full stønad.»" in told
    assert "Må fylles ut av dere: hva endringen betyr for kunden, kort og med egne ord." in told and not any("Det sier ikke dataene" in line for line in told)
    assert notice("clientNotice.unsaid(c)", [seven_three()], coming=[coming_part()], today="2026-12-29") == "Ordene er fra endringen selv. Les hele kunngjøringen før du varsler."
    bare = notice("[letter(), clientNotice.unsaid(c)]", [seven_three()], coming=[coming_part(wording=[])], today="2026-12-29")
    assert "Må fylles ut av dere: hva endringen går ut på. Det sier ikke dataene." in bare[0] and bare[1].startswith("Dataene sier ikke hva endringen går ut på.")
    # A regulation: its coming change is told, with its day, and not that changes in regulations are not in the data.
    rule = coming_part(act_id="forskrift:2026-12-20-3000", date="2027-07-01", note="Endres ved forskrift 20 des 2026 nr. 3000 (i kraft 1 juli 2027).")
    told = notice("letter()", changes=None, isLaw=False, coming=[rule], today="2026-12-29")
    assert "Fakta: Endringen gjelder fra 1.7.2027. Lovdata skriver: «i kraft 1 juli 2027»." in told and "Endringer av paragrafer i forskrifter er ikke med her." not in told



@needs_node
def test_when_on_the_notice_bench_is_built_from_every_change_it_tells_and_not_only_the_newest():
    """QA on #1254: the newest act had no day, an older one 1.1.2027, and «Når» said only that the day was not set."""
    note = "Endres ved lover 6 feb 2026 nr. 3 (i kraft 1 jan 2027), 18 des 2026 nr. 81 (i kraft fra den tid Kongen bestemmer)."
    rows = [act(1, **{"act_id": "law:2026-12-18-81", "act_href": "lov/2026-12-18-81", "act_date": "2026-12-18", "note": note}), act(1, **{"act_id": "law:2026-02-06-3", "act_href": "lov/2026-02-06-3", "act_date": "2026-02-06", "note": note})]
    assert notice("clientNotice.whenLine(c.told)", rows, today="2026-12-29") == "Endringen ved lov 6.2.2026 nr. 3 gjelder fra 1.1.2027. For endringen ved lov 18.12.2026 nr. 81 er datoen ikke satt."
    assert notice("clientNotice.whenLine(c.told)", [seven_three()], today="2026-12-29") == "Endringen gjelder fra 1.1.2027."


@needs_node
def test_words_a_program_placed_are_its_finding_and_the_reader_is_asked_what_they_mean_for_the_client():
    placed = background("n.changes[0].wording.map(x => x.label)", [seven_three()], coming=[coming_part(wording_by="heading")], today="2026-12-29")
    assert placed == ["Funnet av et program"] and background("n.changes[0].wording.map(x => x.label)", [seven_three()], coming=[coming_part()], today="2026-12-29") == ["Fakta"]
    assert "Må fylles ut av dere: hva endringen betyr for kunden." in notice("clientNotice.missingOf(c, v)", [seven_three()], coming=[coming_part()], today="2026-12-29")

def notice_list(then: str, entries: list, links: list, changed: list, today: str = "2026-12-29"):
    found = re.search(r"const noticeList = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_notice.js").read_text("utf-8"), re.S).group(0)
    return background(f"(() => {{ {found}\nconst items = noticeList.comingItems({json.dumps(entries)}, {json.dumps(links)}, {json.dumps(today)}), all = noticeList.together(items, {json.dumps(changed)}); return {then}; }})()")


@needs_node
def test_a_section_changed_ahead_by_an_act_that_is_not_the_laws_last_is_on_the_notice_list_once():
    entry = lambda act_id, date, *ids: {"document_id": "law:x", "kind": "law", "title": "Prøveloven", "short_title": None, "date": date, "act_id": act_id, "act_title": None,
                                        "parts": [{"section_id": i, "number": i[1:], "section_title": None, "timing": "in_force" if date else "not_decided"} for i in ids]}
    entries = [entry("law:2026-06-19-40", "2027-01-01", "s82", "s84", "s9"), entry("law:2026-06-20-41", "2027-07-01", "s82"), entry("law:2026-06-21-42", None, "s10")]
    links = [{"to_id": i, "form_id": "f" + i, "form_title": "Skjema " + i, "owner_name": "PRØVEETATEN"} for i in ("s82", "s84", "s10", "s1")]
    changed = [{"r": {"section_id": "s1"}, "group": "now", "on": "2026-07-01"}, {"r": {"section_id": "s84"}, "group": "now", "on": "2026-07-01"}]
    said = notice_list("all.map(i => [i.r.section_id, i.group, i.on, i.words])", entries, links, changed)
    assert said == [["s82", "ahead", "2027-01-01", "lov 19.6.2026 nr. 40"], ["s84", "ahead", "2027-01-01", "lov 19.6.2026 nr. 40"], ["s10", "open", "", "lov 21.6.2026 nr. 42"], ["s1", "now", "2026-07-01", None]]

# --- the check of a case paper, on the plain functions ---------------------------------------------------------------------

def paper(then: str, **more):
    check = re.search(r"const caseCheck = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_case.js").read_text("utf-8"), re.S).group(0)
    d = {"name": "Prøveby", "steps": [], "duty": None, "asks": None, "figures": None, "duties": None, "code": "", "areas": [], "lawSource": {}, **more}
    return section_report(f"""(() => {{ const STEPS_FOR = "Prøve.", MEETING_WHEN = {{ before: "Før møtet" }}, kiMarked = r => !!r.mark; {check}
      const k = {json.dumps(d)}, a = caseCheck.empty(), words = () => caseCheck.textOf(k, a, "2026-12-26").map(b => (b.label ? b.label + ": " : "") + b.text); return {then}; }})()""")


@needs_node
def test_the_text_asks_only_about_what_the_reader_marked_and_says_what_is_not_looked_at():
    said = paper('(a.said.ways = "no", a.said.needs = "part", a.said.problem = "yes", a.notes.ways = "Hva med naboen?", words())')
    ask, done, left = said.index("DETTE SPØR JEG OM"), said.index("DETTE ER SVART PÅ"), said.index("DETTE ER IKKE SETT PÅ")
    assert [x for x in said[ask:done] if x.endswith("?")] == ["Hvilke valg er aktuelle?", "Vår tekst: Hva med naboen?", "Hva må være på plass for at det skal virke?"]
    assert said[done + 1] == "Hva er problemet, og hva vil vi oppnå?" and len([x for x in said[left:said.index("TALL FRA KOMMUNEN")] if x.endswith("?")]) == 3
    # The page names utredningsinstruksen punkt 2-1 as the source, so a question asks for nothing the instruction does not ask for.
    asked = paper("caseCheck.QUESTIONS.map(q => q[1])")
    assert asked == ["Hva er problemet, og hva vil vi oppnå?", "Hvilke valg er aktuelle?", "Hvilke prinsipielle spørsmål reiser valgene?", "Hva blir bedre, hva blir verre, for hvem, og hvor lenge?", "Hvilket valg anbefales, og hvorfor?", "Hva må være på plass for at det skal virke?"]
    assert not any(word in " ".join(asked) for word in ("rettigheter", "som i dag", "taler mot")) and any("Vi har skrevet dem med enklere ord." in x for x in said)
    assert paper("caseCheck.missingOf(k, a)") == ["Du har ikke skrevet hva saken gjelder.", "Du har ikke svart på 6 av de seks spørsmålene."]


@needs_node
def test_a_right_without_a_section_in_the_build_or_without_ais_mark_is_left_out():
    row = {"id": "before", "mark": "m", "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "steps": [
        {"text": "Med.", "sections": [{"section_id": s, "section_number": "1", "document_id": "law:x", "document_title": "Prøveloven", "document_short_title": None} for s in ("s1", "s1")]},
        {"text": "Uten.", "sections": [{"section_id": "s2", "section_number": "2", "document_id": "law:x", "document_title": "Prøveloven", "document_short_title": None}]}]}
    said = paper(f'caseCheck.stepsOf({json.dumps([row, {**row, "mark": None}])}, new Map([["s1", "https://lovdata.no/x"]]), () => "I dag").map(r => r.rows.map(x => [x.text, x.refs.length]))')
    assert said == [[["Med.", 1]]]


def test_a_phone_hides_the_number_of_a_step_from_the_eye_only():
    """The four steps share one line on a phone; their names, read aloud, keep the number."""
    source = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
    assert 'class: "wb-n" }, n), name)' in (source / "workbench.js").read_text(encoding="utf-8")
    phone = next(line for line in (source / "styles.css").read_text(encoding="utf-8").splitlines() if ".wb-steps .wb-n{" in line)
    rule = phone.split(".wb-steps .wb-n{")[1].split("}")[0]
    assert "max-width:30rem" in phone and "clip-path" in rule and "display:none" not in rule


# --- the workbench for a kommune's jurist, on the plain functions ----------------------------------------------------------

# The page holds a day against the reader's own; here that is the day of the issue, so that the test says the same next year.
ON_28_DEC_2026 = "const Real = Date; Date = class extends Real { constructor(...a) { super(...(a.length ? a : ['2026-12-28T12:00:00Z'])); } }; "


def duties(then: str, first=(), more=(), kind: str = "law"):
    report = re.search(r"const dutyList = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_duties.js").read_text("utf-8"), re.S).group(0)
    days = ON_28_DEC_2026 + re.search(r"const dayUnknown = .+?(?=const sectionWords)", (ROOT / "site/portal/src/storting.js").read_text("utf-8"), re.S).group(0)
    days += re.search(r"const NOT_IN_LOVTIDEND_FILES = .+?(?=const OUR_READING)", (ROOT / "site/portal/src/core.js").read_text("utf-8"), re.S).group(0)
    return section_report(f"""(() => {{ const changeWords = (kind, href) => href, moreWords = r => r.words, sentencesOf = list => list,  dutyRemarks = () => "", moreRemarks = () => "", byModel = r => r.found_by.includes("model"), otherBoards = () => null, UNNAMED = "som KI mener";
      {days}
      {report}
      const D = dutyList, d = {{ name: "Prøveloven", title: "Plikter i prøveloven", kind: {json.dumps(kind)}, rows: D.rowsOf({json.dumps(list(first))}, {json.dumps(list(more))}, "Prøveloven"), hasMore: true, address: r => "https://lovdata.no/lov/x/" + r.number, code: "", areas: [], facts: [] }};
      const s = D.empty(), mark = (id, verdict, words) => {{ s.marks = D.put(s.marks, id, verdict, "2026-12-24", D.markOf(words)); }};
      const table = heading => {{ const b = D.textOf(d, s, "2026-12-24"), i = b.findIndex(x => x.text === heading), rest = b.slice(i + 1), end = rest.findIndex(x => x.kind === "part"); return (rest.slice(0, end).find(x => x.kind === "table") || {{ rows: [] }}).rows; }}; return {then}; }})()""")


def possible(number: int, *words: str) -> dict:
    return {"section_id": f"section:x:{number}", "section_number": str(number), "section_title": "Prøving", "chapter_title": None, "ordinal": number, "statements": [{"sentence": w} for w in words], "levels": ["kommune"]}


def other(number: int, words: str, by: str = "words") -> dict:
    return {**possible(number), "words": [words], "found_by": [by], "generated_by": {"model": "Prøvemodell", "version": "1"}, "written_on": "2026-12-22"}


def change(number: int, *roles: str, applies: str | None = "2026-07-01", header: str = "2026-07-01", read: str = "note", others: tuple[str, ...] = ()) -> dict:
    """A row of /v1/documents/{id}/changed-sections, for an act whose day in the law's header is ``header``."""
    return {"act_id": "law:2026-06-19-35", "act_href": "lov/2026-06-19-35", "kind": "law", "section_id": f"section:x:{number}", "in_force": header, "applies_from": applies, "day_from": read if applies else None,
            "other_days": list(others), "roles": list(roles or ("amending_act",))}


@needs_node
def test_the_sections_left_out_and_those_on_the_list_are_all_the_sections_of_the_law():
    """Issue #1030: the page said that the list is not complete, and not which sections it lacks."""
    sections = [{"id": f"section:x:{n}", "number": str(n), "title": "Prøving", "status": "repealed" if n == 6 else None if n == 5 else "in_force"} for n in range(1, 7)]
    said = duties(f"[D.unlisted({json.dumps(sections)}, d.rows), d.rows.program.length + d.rows.ai.length]", first=[possible(1, "Kommunen skal prøve.")], more=[other(2, "skal"), other(3, "skal", by="model")])
    assert [s["id"] for s in said[0]["open"]] == ["section:x:4", "section:x:5"] and said[0]["repealed"] == 1 and said[1] + 2 + 1 == len(sections)


def last_change(*changes: dict, then: str = "news.map(c => c.text).join(' | ')"):
    return duties(f"((news, rows) => {then})(D.changesOf([...d.rows.program], {json.dumps(changes)}, []), d.rows.program)", first=[possible(n, "Kommunen skal prøve.") for n in range(1, 9)])


@needs_node
def test_the_last_change_of_the_law_is_told_with_the_sections_on_the_list_and_never_guessed():
    assert last_change() == ""
    assert last_change(change(2), change(99)) == "Loven ble sist endret ved lov/2026-06-19-35. Endringen gjelder 1 paragraf på listen. For § 2 gjelder endringen fra 1.7.2026."
    none = "Lovdatas merknader sier ikke at den endret noen av paragrafene på listen."
    assert last_change(change(2, "reference")) == "Loven ble sist endret ved lov/2026-06-19-35. " + none
    assert last_change(change(99, applies="2027-01-01")) == "Loven ble sist endret ved lov/2026-06-19-35. Endringen trer i kraft 1.1.2027. " + none
    assert last_change(change(98), change(99, applies="2027-01-01")) == "Loven ble sist endret ved lov/2026-06-19-35. " + none   # no one day for the whole act
    assert "For § 1, § 2, § 3, § 4, § 5 og 2 til gjelder" in last_change(*(change(n) for n in range(1, 8)))


@needs_node
def test_each_section_has_its_own_day_and_not_the_one_in_the_header():
    """Barnevernsloven on 28 Dec 2026 (issue #1089): the header's day has passed, five sections change on 1.1.2027, and one note gives no day."""
    changes = [change(1), change(2, applies="2027-01-01"), change(3, applies="2027-01-01"), change(4, applies=None)]
    days = ["For § 2 og § 3 trer endringen i kraft 1.1.2027.", "For § 1 gjelder endringen fra 1.7.2026.", "For § 4 er dagen ikke kjent. Noten oppgir ingen dato for når endringen gjelder fra."]
    assert last_change(*changes, then="news[0].days") == days   # what "Når" says
    assert last_change(*changes) == "Loven ble sist endret ved lov/2026-06-19-35. Endringen gjelder 4 paragrafer på listen. " + " ".join(days)
    assert last_change(*changes, then="[...news[0].of.values()]") == ["Endret ved lov/2026-06-19-35. Endringen gjelder fra 1.7.2026.", *["Endres ved lov/2026-06-19-35. Endringen trer i kraft 1.1.2027."] * 2,
                                                                     "Siste endring: lov/2026-06-19-35. Dagen er ikke kjent. Noten oppgir ingen dato for når endringen gjelder fra."]
    draft = last_change(*changes, then='(d.facts = news, D.textOf(d, s, "2026-12-28").map(b => b.text || "").join(" "))')
    assert all(x in draft for x in days)


@needs_node
def test_when_to_look_gives_the_coming_day_and_never_the_one_in_the_header():
    """QA on PR 1140: "Når" could be given the header's day and no test failed."""
    said = last_change(change(1, applies="2027-01-01"), change(2, applies="2027-01-01"), then='D.whenOf(news, "law")')
    assert said == "Se på de endrede paragrafene først. For § 1 og § 2 trer endringen i kraft 1.1.2027. Se på listen igjen neste gang loven endres."
    assert [last_change(then=f'D.whenOf(news, "{kind}")') for kind in ("law", "forskrift")] == ["Se på listen igjen når loven endres.", "Se på listen igjen når forskriften endres."]
    source = (ROOT / "site/portal/src/workbench_duties.js").read_text("utf-8")
    assert '"Når: "), D.whenOf(news, kind))' in source and "in_force" not in source   # what the page itself writes


@needs_node
def test_a_change_that_applies_in_parts_says_each_day_and_where_a_day_is_read():
    said = last_change(change(1, others=("2028-07-01",)), change(2, applies=None, others=("2027-01-01",)), change(3, read="header"), then="news[0].days")
    assert said == ["For § 1 gjelder endringen fra 1.7.2026. Deler av endringen trer i kraft 1.7.2028.", "For § 3 gjelder endringen fra 1.7.2026. Noten oppgir ingen dato, så datoen er fra hodet i loven.",
                    "For § 2 er dagen ikke kjent. En del av endringen er i kraft, men noten oppgir ingen dato for den. Andre deler av endringen trer i kraft 1.1.2027."]


@needs_node
def test_an_act_that_says_straks_is_quoted_with_the_day_it_was_announced_and_gives_no_day():
    """Barnevernsloven § 13-4 and § 5-1 (issue #1089)."""
    words = "Endringene i barnevernsloven § 5-1 første ledd bokstav e og § 13-4 trer i kraft straks."
    at_once = {"announced": "2026-06-19", "at_once": words}
    rows = [{**change(1, applies=None), **at_once}, {**change(2, applies=None, others=("2027-01-01",)), **at_once}]
    quoted = f"Endringen ble kunngjort 19.6.2026 med ordene «{words}»"
    assert last_change(*rows, then="news[0].days") == [
        f"For § 1 oppgir noten ingen dato. {quoted}",
        f"For § 2 er dagen ikke kjent. En del av endringen er i kraft, men noten oppgir ingen dato for den. {quoted} Andre deler av endringen trer i kraft 1.1.2027."]
    source = last_change(*rows, then="news[0].refs")
    assert source == [{"publisher": "Norsk Lovtidend, hos Lovdata", "title": "Lov/2026-06-19-35", "url": "https://lovdata.no/dokument/LTI/lov/2026-06-19-35", "date": "Kunngjort 19.6.2026"}]
    assert "gjelder endringen fra" not in last_change(*rows) and last_change(rows[0], then="[...news[0].of.values()]")[0].startswith("Endret ved ")


@needs_node
def test_a_change_whose_announcement_the_packs_lack_says_that_the_day_is_missing():
    (day,) = last_change({**change(1, applies=None), "announced": None, "at_once": None}, then="news[0].days")
    assert day == "For § 1 er dagen ikke kjent. Noten oppgir ingen dato for når endringen gjelder fra. Kunngjøringen er ikke i dataene våre, så datoen mangler."
    (said,) = last_change({**change(1, applies=None), "announced": "2026-06-19", "at_once": None}, then="news[0].days")   # announced, and the reader found no "straks" in it
    assert "Kunngjøringen" not in said and "kunngjort" not in said


@needs_node
def test_the_share_told_for_the_duties_is_the_one_the_contract_of_the_route_tells():
    found = re.search(r"first list has (\d+) per cent in laws and (\d+) per cent", api.MORE_DUTIES_MEASURED)
    more = re.search(r"second set of rules (\d+) and (\d+)", api.MORE_DUTIES_MEASURED)
    assert duties("[D.FOUND_IN_TEST.law, D.FOUND_IN_TEST.forskrift, D.WITH_MORE_WORDS.law, D.WITH_MORE_WORDS.forskrift]") == [int(n) for n in (*found.groups(), *more.groups())]
    register = re.search(r"the lists had about (\d+) per cent of the duties in laws, and about (\d+) per cent in the six regulations", api.MORE_DUTIES_MEASURED)
    assert duties("[D.IN_REGISTER.law, D.IN_REGISTER.forskrift]") == [int(n) for n in register.groups()]
    assert "79 av 100" in duties("D.checked(d).text") and "65 av 100 paragrafer med en plikt i de seks forskriftene" in duties("D.checked(d).text", kind="forskrift")
    assert "52 av 100" in duties("D.measured(d).text") and "45 av 100 paragrafer med en plikt i forskrifter" in duties("D.measured(d).text", kind="forskrift")


@needs_node
def test_a_section_whose_words_have_changed_since_the_verdict_is_told_and_keeps_the_verdict():
    rows = [possible(1, "Kommunen skal prøve."), possible(2, "Kommunen skal føre register.")]
    act = '(mark("section:x:1", "duty", ["Kommunen skal prøve litt."]), mark("section:x:2", "duty", ["Kommunen skal føre register."]), '
    assert [r[2] for r in duties(act + 'table("PLIKTER VI HAR BEKREFTET"))', rows)] == ["Plikt for oss (ordene er endret etterpå)", "Plikt for oss"]
    assert "Ordene er endret i 1 paragraf etter at du vurderte dem. Se på dem igjen." in duties(act + "D.missingOf(d, s))", rows)


@needs_node
def test_a_judged_section_that_is_gone_from_the_list_is_told():
    said = duties('(mark("section:x:9", "duty", ["Noe"]), [D.missingOf(d, s), table("PLIKTER VI HAR BEKREFTET")])', [possible(1, "Kommunen skal prøve.")])
    assert "1 paragraf du har vurdert, står ikke i listen lenger. De er ikke med i teksten." in said[0] and said[1] == []


@needs_node
def test_the_rows_stand_in_the_order_of_the_law_and_say_who_found_each():
    rows = duties('table("IKKE VURDERT")', [possible(3, "Kommunen skal prøve.")], [other(1, "Kommunen er ansvarlig."), other(2, "Kommunen har ansvar.", "model")])
    assert [r[0].split(" Prøving")[0] for r in rows] == ["Prøveloven § 1", "Prøveloven § 2", "Prøveloven § 3"]
    assert [re.split(r" \(|,", r[1])[0] for r in rows] == ["Et program", "KI", "Et program"] and "Prøvemodell" in rows[1][1]


@needs_node
def test_each_row_that_is_copied_says_that_the_find_is_not_validated():
    """The mark follows the row into the reader's own system, also after the reader has judged it (AGENTS.md, rule 4)."""
    first, more = [possible(1, "Kommunen skal prøve."), possible(2, "Kommunen skal føre register.")], [other(3, "Kommunen har ansvar.", "model")]
    judged = 'mark("section:x:1", "duty", ["Kommunen skal prøve."]), mark("section:x:3", "no", ["Kommunen har ansvar."])'
    blocks = duties(f'({judged}, D.textOf(d, s, "2026-12-24"))', first, more)
    found = [r[b["head"].index("Funnet av")] for b in blocks if b["kind"] == "table" for r in b["rows"]]
    assert len(found) == 3 and all(re.match(r"(KI \([^)]+\)|Et program), ikke validert", f) for f in found), found
    assert any("«Ikke validert» betyr at ingen fagperson har kontrollert funnet før dere." in b.get("text", "") for b in blocks)


@pytest.mark.parametrize("part", ["workbench_duties.js", "workbench_ministry.js"])
def test_a_bench_claims_no_deadline_that_no_source_shows(part):
    assert "setter ingen frist" not in (ROOT / "site/portal/src" / part).read_text("utf-8")


@pytest.mark.parametrize("part", ["workbench_section.js", "workbench_storting.js", "workbench_duties.js", "workbench_ministry.js"])
def test_a_bench_about_a_provision_has_the_shared_answer_and_makes_it_once(part):
    """Made inside `parts`, the answer would be fetched again, and closed, each time the reader writes a letter."""
    code = (ROOT / "site/portal/src" / part).read_text("utf-8")
    made = re.search(r"^  const affected = .*consequence\.(block|fold)\(", code, re.M)
    assert made and re.search(r"^  const parts = ui =>", code[made.end():], re.M)
    assert not re.search(r"consequence\.(block|fold)\(", re.sub(r"^  const affected = .+$", "", code, flags=re.M))


@needs_node
def test_a_section_that_never_names_the_kommune_says_so_in_the_text():
    rows = duties('table("IKKE VURDERT")', [], [{**other(1, "Skolen skal prøve.", "model"), "levels": None}, other(2, "Kommunen har ansvar.", "model")])
    assert rows[0][1].endswith("Merk: nevner verken kommunen eller fylkeskommunen") and "Merk" not in rows[1][1]
    assert "Der er det KI som mener at en av dem har plikten." in duties('D.textOf(d, s, "2026-12-24").map(b => b.text).join(" ")', [], [{**other(1, "Skolen skal prøve.", "model"), "levels": None}])


@needs_node
def test_the_jurists_list_marks_and_counts_apart_what_is_the_fylkeskommunes_alone():
    rows = [{**possible(n, "Ordene."), "levels": level} for n, level in enumerate(MIXED, 1)]
    found = [{**other(5, "Ordene.", "model"), "levels": "fylkeskommune"}]
    assert duties("D.foundWords(d.rows.program)", rows) == "Et program har funnet 3 paragrafer som kan legge en plikt på kommunen. 1 til ser ut til å gjelde bare fylkeskommunen."
    assert duties("D.foundWords(d.rows.program)", rows[1:2]) == "Et program har ikke funnet noen paragraf som kan legge en plikt på kommunen. 1 paragraf ser ut til å gjelde bare fylkeskommunen."
    assert duties("D.foundWords(d.rows.program, d.rows.ai)", rows[:1], found) == "Et program har funnet 1 paragraf som kan legge en plikt på kommunen. KI har funnet 1 til, og 1 av dem ser ut til å gjelde bare fylkeskommunen."
    marked = [r[0] for r in duties('table("IKKE VURDERT")', rows, found) if "bare fylkeskommunen" in r[1]]
    assert len(marked) == 2 and "2" in marked[0] and "5" in marked[1]
    told = 'D.textOf(d, s, "2026-12-24").map(b => b.text).join(" ")'
    assert "av 4 paragrafer som kan legge en plikt på kommunen eller fylkeskommunen." in duties(told, rows) and "kommunen eller fylkeskommunen" not in duties(told, rows[:1])
    assert duties("[[69, 48], [3, 3], [2, 0]].map(([candidates, naming_a_kommune]) => D.candidateWords({ candidates, naming_a_kommune }))") == [
        "48 mulige plikter, og 21 bare for fylkeskommunen", "3 mulige plikter", "2 mulige plikter bare for fylkeskommunen"]


@needs_node
def test_what_the_reader_writes_cannot_break_a_row_of_the_table():
    rows = duties('(mark("section:x:1", "duty", ["Kommunen skal prøve."]), s.follow = D.put(s.follow, "section:x:1", "role", "Leder\\tA\\nB"), table("PLIKTER VI HAR BEKREFTET"))', [possible(1, "Kommunen skal prøve.")])
    assert len(rows) == 1 and rows[0][3] == "En rolle som har ansvar: Leder A B"


# --- the workbench for one who leads a ministry, on the plain functions ----------------------------------------------------

FINDING = {"id": "storting:audit:dok3-2025-2026-7", "number": 7, "session": "2025-2026", "title": "Prøve", "yearly": False, "read": True, "ministries": [HOD], "overall": {"grade": "kritikkverdig", "passages": [{"text": "Samlet sett er dette kritikkverdig.", "items": []}], "responsible": "Departementet har ansvaret for køen."}, "conclusions": [{"text": "Køen er lang.", "items": []}, {"text": "Ingen har oversikt:", "items": ["over køen"]}],
           "graded_sentences": [{"text": "Det er kritikkverdig at", "items": ["køen er lang"]}], "other_graded_sentences": [], "advice": [{"kind": "paragraph", "text": "Vi anbefaler departementet å:", "items": []}, {"kind": "item", "text": "følge med", "items": []}, {"kind": "item", "text": "måle", "items": ["ventetiden"]}],
           "document_url": "https://www.stortinget.no/d", "case_url": "https://www.stortinget.no/s", "recommendation_url": "https://data.stortinget.no/i"}


def assignment(then: str, finding: dict = FINDING, **more):
    """What the ministry's workbench makes of one report. ``word(...)`` is the text for the choices ``s``."""
    task = re.search(r"const ministryTask = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_ministry.js").read_text("utf-8"), re.S).group(0)
    d = {"lines": [], "brief": None, "texts": [], "rule": None, **more}
    return section_report(f"""(() => {{ const ministry = {{ auditName: a => "Dokument 3:" + a.number, amountOf: (l, n) => String(n), UNREAD: {json.dumps(AUDIT_UNREAD)} }}; {task}
      const f = {{ ...ministryTask.findingOf({json.dumps(HOD)}, {json.dumps(finding)}, {json.dumps(d)}), code: "", areas: [], lawSource: {{}} }}, a = ministryTask.empty();
      const words = () => ministryTask.textOf(f, a, "2026-12-25").map(b => (b.label ? b.label + ": " : "") + b.text); return {then}; }})()""")


@needs_node
def test_the_draft_says_that_conclusions_could_not_be_read_and_not_that_there_are_none():   # issue #1020
    said = assignment("words()", finding={**FINDING, "conclusions": []})
    assert said[said.index("HVA RIKSREVISJONEN FANT") + 1] == AUDIT_UNREAD + " Åpne rapporten."
    assert not any(AUDIT_UNREAD in x for x in assignment("words()"))


@needs_node
def test_a_script_may_be_longer_than_one_argument_can_be():
    """The parts of the portal these tests paste together passed 128 KiB on 28 Dec 2026, and Linux refused the one argument they were in."""
    done = run_node("const pasted = '" + "ø" * 200_000 + "'; console.log(pasted.length)", check=True)
    assert done.stdout.strip() == "200000"


@needs_node
def test_a_script_that_fails_is_not_taken_for_one_that_ran():
    assert run_node("console.log(1); throw new Error('x')").returncode != 0
    with pytest.raises(subprocess.CalledProcessError):
        run_node("process.exit(2)", check=True)


@needs_node
def test_the_money_and_the_counts_behind_an_issue_are_the_builds_and_what_we_worked_out_says_so():
    listed, bench = (re.search(rf"const {name} = .+?\n}}\)\(\);\n", (ROOT / f"site/portal/src/{file}.js").read_text("utf-8"), re.S).group(0) for name, file in (("ministryIssues", "ministry_issues"), ("issueTask", "workbench_issue")))
    row = {**issue("koe"), "issue": "koe", "signs": ["money", "change"], "chapters": ["0732", "0733"], "lines": [{"id": "stays", "from_year": "2015", "year": "2025", "since": 12.0}], "findings": {}, "share": 61.5, "laws": [{"document_id": "law:2001-01-01-1", "title": "Prøveloven"}]}
    data = {"audits": [], "lines": [{"id": "stays", "title": "Opphold", "means": "opphold", "kind": "use", "year": "2025", "value": 200, "table": "10261", "url": "https://www.ssb.no/statbank/table/10261", "ahead": None}],
            "budget": {"year": 2027, "chapters": [{"chapter": c, "chapter_title": t, "now": n, "url": "https://statsbudsjettet.dfo.no/" + c} for c, t, n in (("0732", "Sykehus", 1000), ("0733", "Annet", 500), ("0734", "Ikke med", 9))]}}
    said = assignment(f"""(() => {{ const kroner = n => n * 1000 + " kroner", pct = n => n + " %", signed = (n, w) => "+" + w(n); {listed} {bench}
      const i = issueTask.issueOf({json.dumps(HOD)}, {json.dumps(row)}, {{ ...{json.dumps(data)}, dated: () => "I dag" }}); return {{ facts: i.facts.flatMap(f => f.says.map(x => x.label + ": " + x.text)), lacks: i.lacks, law: i.rules[0].url, bench: "laws" in i }}; }})()""")
    assert said["facts"][:3] == ["Fakta: Kapittel 732 Sykehus er på 1000 kroner i 2027.", "Fakta: Kapittel 733 Annet er på 500 kroner i 2027.", "Regnestykke fra Forvaltningstvilling Norge: Det er til sammen 61.5 % av departementets utgifter. Kapitlene betaler også for annet enn denne saken."]
    assert said["facts"][3:] == ["Fakta: Opphold: 200 opphold, 2025.", "Regnestykke fra Forvaltningstvilling Norge: Opphold: endringen fra 2015 til 2025 er +12 %."]
    assert said["lacks"] == ["et funn fra Riksrevisjonen", "et åpent vedtak fra Stortinget", "et mål i departementets budsjettforslag"] and said["law"] == "https://lovdata.no/lov/2001-01-01-1"
    assert said["bench"] is False   # the bench looks for possible duties of the kommune in a matter's own `laws`; a ministry's issue has none for it to look in
    source = {"id": "a", "what": "Antallet", "figure": None, "how": None, "passages": ["Det gjelder køen."], "no_proof": None, "retold": None, "note": None, "publisher": "Kilden", "title": "Rapport", "url": "https://example.org/r", "page": 3}
    row |= {"posts": {"0732": [{"chapter": "0732", "post": 70, "title": "Tilskudd", "amount": 400}], "0733": []}, "lines": [], "sources": [source], "share": 9}
    said = assignment(f"""(() => {{ const kroner = n => n * 1000 + " kroner", pct = n => n + " %"; {listed} {bench}
      return issueTask.issueOf({json.dumps(HOD)}, {json.dumps(row)}, {{ ...{json.dumps(data)}, dated: () => "I dag" }}).facts.flatMap(f => f.says.map(x => [x.label + ": " + x.text, x.refs.length])); }})()""")
    assert said == [["Fakta: Kapittel 732 Sykehus, post 70 Tilskudd, er på 400 kroner i 2027.", 1], ["Regnestykke fra Forvaltningstvilling Norge: Det er 9 % av departementets utgifter.", 1], ["Fakta: Kapittel 733 Annet er på 500 kroner i 2027.", 1],
                    ["Analyse fra KI: Kapittelet betaler mest for annet. KI fant ingen egen post for saken, så beløpet teller ikke her.", 1], ["Fakta: Antallet: «Det gjelder køen.»", 1]]


@needs_node
def test_a_point_on_the_bench_is_ais_and_its_figures_are_the_sources_or_our_sum():
    bench = re.search(r"const issueTask = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_issue.js").read_text("utf-8"), re.S).group(0)
    facts = [{"id": "a", "what": "Rammen", "figure": "24,3 milliarder kroner", "how": None, "passages": ["Vogner 24 253"], "no_proof": None, "retold": None, "note": "I millioner.", "publisher": "Kilden", "title": "Rapport", "url": "https://example.org/r", "page": 3},
             {"id": "b", "what": "Hver", "figure": "449,1 millioner kroner", "how": "24,3 milliarder kroner delt på 54", "passages": [], "no_proof": None, "retold": None, "note": None, "publisher": None, "title": None, "url": None, "page": None}]
    closed = {**facts[0], "id": "c", "what": "Forsøket", "figure": None, "passages": [], "no_proof": "refused", "retold": {"text": "Dronene er raske.", "generated_by": {"model": "Prøvemodell", "version": "1"}, "written_on": "2026-12-28", "review_status": "unreviewed"}, "note": None}
    unread = {"id": "r", "number": 7, "session": "2025-2026", "decided": "2026-11-01", "url": "https://www.stortinget.no/r", "passages": [], "no_proof": "not_read", "unfinished": None}
    row = {**issue("koe"), "issue": "koe", "signs": [], "findings": {}, "requests": [unread], "sources": [closed], "topics": [{"title": "Kostnad", "points": [{"text": "Vognene er bestilt.", "kind": "analyse", "facts": facts}, {"text": "Kjøp færre.", "kind": "forslag", "facts": facts[:1]}], "lacks": None}]}
    said = assignment(f"""(() => {{ const ministryIssues = {{ matterOf: r => "sak-" + r.issue, paid: () => ({{ counted: [], others: [], whole: 0 }}), lacksOf: () => [], wordsOf: s => s.passages.map(q => "«" + q + "»").join(" "), unread: () => "Kilden svarte ikke." }}, PROOF = {{ none: "Ikke vist med kildens ord" }}, kiMade = r => r.generated_by.model + " " + r.generated_by.version + ", " + r.written_on.split("-").reverse().join("."); {bench}
      const i = issueTask.issueOf({json.dumps(HOD)}, {json.dumps(row)}, {{ audits: [], lines: [], budget: null, dated: () => "I dag" }}); return {{ unproved: i.facts.slice(0, 2).map(f => [f.says[0].label, f.says[0].text]), proposed: i.facts[3].says[0].label, says: i.facts[2].says.map(x => [x.label, x.text, x.refs.map(r => r.title).join()]), refs: i.refs.length }}; }})()""")
    # What AI read where the build could not is told as AI's, never as a fact.
    assert said["unproved"] == [["Gjengitt av KI fra kilden", "Stortinget har bedt om dette. Ikke vist med kildens ord. Kilden svarte ikke."], ["Gjengitt av KI fra kilden", "Forsøket: Dronene er raske. (Prøvemodell 1, 28.12.2026. Ikke validert.) Ikke vist med kildens ord. Kilden svarte ikke."]]
    assert said["says"] == [["Analyse fra KI", "Vognene er bestilt.", "Rapport, side 3 i PDF-en"], ["Fakta", "Rammen: 24,3 milliarder kroner. «Vogner 24 253». I millioner.", "Rapport, side 3 i PDF-en"],
                            ["Regnestykke fra Forvaltningstvilling Norge", "Hver: 449,1 millioner kroner. Det er 24,3 milliarder kroner delt på 54.", "Rapport, side 3 i PDF-en"]]
    assert said["proposed"] == "Forslag fra KI"
    assert said["refs"] == 2   # the request and the closed source; a point has its own sources; they do not stand under every way


@needs_node
def test_the_points_behind_a_choice_start_outside_the_text_and_the_text_says_how_many():
    """Issue #1095: a case with nine topics started at 3,710 words. A draft holds what is left out, so one saved with nothing left out keeps every point."""
    bench = re.search(r"const issueTask = .+?\n}\)\(\);\n", (ROOT / "site/portal/src/workbench_issue.js").read_text("utf-8"), re.S).group(0)
    source = {"figure": None, "how": None, "no_proof": None, "retold": None, "note": None, "publisher": "Etaten", "title": "Rapport", "url": "https://example.org/r.pdf", "page": 3}
    fact = lambda id_: {**source, "id": id_, "what": f"Kilde {id_}", "passages": [f"Sitat {id_}"]}
    point = lambda text_, id_: {"text": text_, "kind": "analyse", "facts": [fact(id_)]}
    row = {**issue("koe"), "issue": "koe", "signs": [], "findings": {}, "requests": [], "audits": [], "priority": None, "laws": [], "sources": [fact("egen")],
           "topics": [{"title": "Kostnad", "points": [point("Vognene er bestilt.", "a"), point("Skipene er dyre.", "b")], "lacks": "Vi fant ingen pris."}, {"title": "Nytte", "points": [point("De kan lete.", "c")], "lacks": None}]}
    said = assignment(f"""(() => {{ const kiMade = () => "KI", ministryIssues = {{ matterOf: r => "sak-" + r.issue, paid: () => ({{ counted: [], others: [], whole: 0 }}), lacksOf: () => [], wordsOf: s => s.passages.map(q => "«" + q + "»").join(" ") }}; {bench}
      const i = {{ ...issueTask.issueOf({json.dumps(HOD)}, {json.dumps(row)}, {{ audits: [], lines: [], budget: null, dated: () => "I dag" }}), code: "", areas: [], lawSource: {{}} }}, start = issueTask.empty(i);
      const text = skip => issueTask.textOf(i, {{ ...start, skip }}, "2026-12-28").map(b => b.text); return {{ skip: start.skip, first: text(start.skip), one: text(["t-c"]), own: text(["s-egen"]), saved: text([]) }}; }})()""")
    points, left = ["Vognene er bestilt.", "Skipene er dyre.", "De kan lete."], "fra KI om grunnlaget for valget er ikke med i teksten."
    held = lambda text_: [x for x in points if x in text_]
    assert said["skip"] == ["t-a", "t-b", "t-c"]
    assert held(said["first"]) == [] and any("Sitat egen" in x for x in said["first"]) and f"3 punkter {left} Temaer: «Kostnad» og «Nytte»." in said["first"]
    assert any("Vi fant ingen pris." in x for x in said["first"])   # what was not found is still said
    assert held(said["one"]) == points[:2] and f"1 punkt {left} Temaer: «Nytte»." in said["one"]
    assert held(said["saved"]) == held(said["own"]) == points and not any(left in x for x in said["saved"] + said["own"])
    assert "Dere har tatt ut 1 opplysning." in said["own"] and not any("Dere har tatt ut" in x for x in said["first"])


@needs_node
def test_advice_and_criticism_with_items_are_quoted_piece_by_piece():
    said = assignment("words()")
    assert any("Riksrevisjonens anbefaling: «Vi anbefaler departementet å:» «følge med» «måle» «ventetiden»" in x for x in said)
    assert any("Riksrevisjonen fant: «Ingen har oversikt:» «over køen»" in x for x in said)
    assert any("Slik gjengir kontrollkomiteen kritikken: «Det er kritikkverdig at» «køen er lang»" in x for x in said)


@needs_node
def test_a_letter_that_goes_on_as_today_is_told_that_there_is_nothing_to_send():
    lacks = assignment('(a.choice = "keep", ministryTask.missingOf(f, a))')
    assert lacks == ["Dere har valgt å fortsette som i dag. Da trengs ikke noe oppdrag. Velg et notat hvis ledelsen skal vite hvorfor."]
    assert assignment('(a.choice = "keep", a.kind = "note", ministryTask.missingOf(f, a))') == ["Må fylles ut av dere: hvorfor dere velger dette."]
    assert len(assignment('(a.choice = "evaluate", ministryTask.missingOf(f, a))')) == 5 and assignment("ministryTask.missingOf(f, a)")[0] == "Dere har ikke valgt hvordan dere vil følge opp."


@needs_node
def test_only_ideas_that_rest_on_the_same_report_are_offered():
    fact = {"publisher": "Riksrevisjonen", "statement": "Prøve."}
    idea_on = {"what": "Prøve.", "gives": "Tid.", "needs": "Folk."}
    summary = {"facts": [{"id": "here", "url": FINDING["case_url"], **fact}, {"id": "else", "url": "https://www.stortinget.no/annen", **fact}], "patterns": [{"title": "Annet", "text": "x", "facts": ["else"]}],
               "ideas": [{"title": "Om denne", **idea_on, "facts": ["here", "else"]}, {"title": "Om en annen", **idea_on, "facts": ["else"]}], "decisions": []}
    assert assignment("[f.ideas.map(i => i.title), f.patterns.length]", brief=summary) == [["Om denne"], 0]


@needs_node
def test_the_figure_ahead_is_a_sum_of_ours_unless_ssb_has_projected_it():
    line = {"id": "x", "title": "Døgn", "table": "1", "url": "https://www.ssb.no/x", "year": "2025", "value": 60, "means": "døgn", "ahead": [{"alternative": "MMM", "year": "2035", "value": 80}]}
    ours, theirs = (assignment(f"ministryTask.figureOf({json.dumps({**line, 'kind': kind})}).facts.map(x => x.label + ': ' + x.text)") for kind in ("use", "right"))
    assert ours[1].startswith("Regnestykke fra Forvaltningstvilling Norge: ") and "ikke en prognose" in ours[1] and theirs[1].startswith("Fakta: SSB venter 80")


@needs_node
def test_a_list_the_build_lacks_is_told_and_never_counted_as_none():
    law = {"id": "law:2001-01-01-1", "kind": "law", "title": "Lov om prøving", "short_title": "Prøveloven", "duty_candidates": 2, "ministries": [HOD, "Kunnskapsdepartementet"]}
    said = assignment(f"""(() => {{ const d = ministryTask.demandsOf({json.dumps(HOD)}, {{ documents: {json.dumps([law, {**law, "id": "law:2", "duty_candidates": 0}])}, reporting: null, powers: [], more: null, texts: [] }}), c = ministryTask.emptyDemands(); c.laws = ["law:2001-01-01-1"];
      return {{ lacks: d.lacks, shared: d.rows.map(r => r.shared), row: ministryTask.demandsText({{ ...d, code: "", areas: [], lawSource: {{}} }}, c, "2026-12-25").find(b => b.kind === "table").rows }}; }})()""")
    assert said == {"lacks": ["flere mulige plikter, funnet med flere ordregler og av KI", "krav om rapportering"], "shared": [["Kunnskapsdepartementet"]], "row": [["Prøveloven", "2", "ikke data", "ikke data", "0", "https://lovdata.no/lov/2001-01-01-1"]]}


# --- alternatives written for one section, on the plain functions (issue #202) ----------------------------------------------

@needs_node
def test_what_is_written_for_the_section_stands_in_place_of_what_is_the_same_for_all():
    general, own = [{"id": k, "for": [], "against": []} for k in ("same", "change", "guidance")], [{"id": "change", "what": [], "for": [], "against": []}]
    assert section_report(f"sectionReport.withOwn({json.dumps(general)}, {json.dumps(own)}).map(t => [t.id, !!t.what])") == [["change", True], ["same", False], ["guidance", False]]
    said = f"sectionReport.saidOf({{ texts: sectionReport.withOwn({json.dumps(general)}, %s) }})"
    assert section_report(said % json.dumps(own)).startswith("Under «Endre regelen» har KI skrevet for nettopp denne paragrafen. Resten ")
    assert section_report(said % "[]") == "Det KI har skrevet om for og mot, er det samme for alle paragrafer, og er skrevet for regler som gjelder kommuner."


@needs_node
def test_a_later_law_with_the_same_name_is_told_and_no_more_than_that():
    told = section_report("m.facts.slice(1).map(f => f.text)", later={"id": "law:2025-06-20-81", "title": "Prøveloven", "short_title": None, "eli": None})
    assert told == ["En nyere lov har samme navn som loven paragrafen står i: lov 20. juni 2025 nr. 81. Den er vedtatt, men er ikke i kraft i dataene våre."] and section_report("[m.facts.length, m.next]") == [1, None]


@needs_node
def test_the_laws_and_the_regulations_are_two_sources_each_with_the_day_of_its_own_pack():
    def sources(as_of):
        return assignment(f"""(() => {{ const d = ministryTask.demandsOf({json.dumps(HOD)}, {{ documents: [], texts: [], asOf: {json.dumps(as_of)} }});
          const letter = ministryTask.demandsText({{ ...d, code: "", areas: [], lawSource: {{}} }}, ministryTask.emptyDemands(), "2026-12-27").filter(b => (b.text || "").includes("Lovdata oppgir"))[0].refs;
          return [d.size.refs.map(r => r.title + ": " + r.date), letter]; }})()""")
    assert sources({"laws": "2026-12-24T01:30:00Z", "regulations": "2026-12-27T01:30:00Z"}) == [
        ["Gjeldende lover: Slik tekstene sto 24.12.2026", "Gjeldende sentrale forskrifter: Slik tekstene sto 27.12.2026"], [1, 2]]
    assert sources({"laws": "2026-12-24T01:30:00Z"})[0][1] == "Gjeldende sentrale forskrifter: Vi vet ikke hvilken dag tekstene ble hentet"


def noted(act: str, note: str, role: str = "amending_act") -> dict:
    """A row of /v1/sections/{id}/changes: an act named in the note under a section, with the note's own words."""
    return {"act_id": "law:" + act, "act_href": "lov/" + act, "act_date": act[:10], "role": role, "note": note}


def last_year(notes: dict[int, list[dict]], then: str = "year.map(c => c.text).join(' | ')", told: tuple[str, ...] = ()):
    standing = re.search(r"const MONTHS = .+?(?=\n  // Whether the change applies yet)", (ROOT / "site/portal/src/workbench_storting.js").read_text("utf-8"), re.S).group(0)
    by_section = {f"section:x:{n}": rows for n, rows in notes.items()}
    return duties(f"""(() => {{ {standing}
      const year = D.lastYearOf([...d.rows.program], new Map(Object.entries({json.dumps(by_section)})), "2026-12-28", [], standingOf, new Set({json.dumps(list(told))})); return {then}; }})()""",
                  first=[possible(n, "Kommunen skal prøve.") for n in range(1, 9)])


@needs_node
def test_a_small_newest_act_and_a_larger_one_from_five_months_ago_are_both_named():
    """Issue #1001, barnehageloven on 27 Dec 2026: the header's last act changed one listed section, and an act in force since 1 August changed many more."""
    small = noted("2026-12-21-97", "Tilføyd ved lov 21 des 2026 nr. 97.")
    large = noted("2025-06-20-100", "Endret ved lover 14 juni 2024 nr. 35 (i kraft 1 jan 2025), 20 juni 2025 nr. 100 (i kraft 1 aug 2026 iflg. res. 20 juni 2025 nr. 1123).")
    old = noted("2024-06-14-35", large["note"])
    said = last_year({1: [small], **{n: [large, old] for n in range(2, 8)}, 8: [old]})
    assert said == ("Siden 28.12.2025 har endringer fra 2 lover begynt å gjelde for paragrafer på listen. Lov/2026-12-21-97 endret 1 paragraf på listen: § 1, og merknaden sier ikke fra hvilken dag. "
                    "Lov/2025-06-20-100 endret 6 paragrafer på listen: § 2, § 3, § 4, § 5, § 6 og 1 til fra 1.8.2026. Dagene står i Lovdatas merknad under hver paragraf.")
    assert last_year({1: [small], 2: [large]}, then="year[0].acts") == [{"id": "law:2026-12-21-97", "sections": 1}, {"id": "law:2025-06-20-100", "sections": 1}]   # the newest first


@needs_node
def test_an_act_the_page_has_told_already_is_in_the_list_and_not_said_again_under_when_or_on_the_card():
    small = noted("2026-12-21-97", "Tilføyd ved lov 21 des 2026 nr. 97.")
    large = noted("2025-06-20-100", "Endret ved lov 20 juni 2025 nr. 100 (i kraft 1 aug 2026).")
    notes = {1: [small], 2: [large], 3: [large]}
    assert last_year(notes, then="[year[0].days, [...year[0].of]]", told=("law:2026-12-21-97",)) == [
        ["For § 2 og § 3 gjelder endringen fra 1.8.2026 (lov/2025-06-20-100)."], [[f"section:x:{n}", "Endret ved lov/2025-06-20-100. Endringen gjelder fra 1.8.2026."] for n in (2, 3)]]
    assert "Lov/2026-12-21-97 endret 1 paragraf" in last_year(notes, told=("law:2026-12-21-97",))


@needs_node
def test_only_changes_that_began_to_apply_in_the_last_twelve_months_are_listed():
    """An act that is not in force yet, one whose day the King sets, one in force more than a year ago, and an act that only sets a day or is referred to, are left out."""
    ahead = noted("2026-06-19-59", "Endret ved lov 19 juni 2026 nr. 59 (i kraft 1 jan 2027).")
    open_day = noted("2026-06-12-22", "Endret ved lov 12 juni 2026 nr. 22 (i kraft fra den tid Kongen bestemmer).")
    before = noted("2025-06-20-39", "Endret ved lov 20 juni 2025 nr. 39 (i kraft 1 juli 2025).")
    other_role = noted("2026-06-19-60", "Endret ved lov 19 juni 2026 nr. 60 (i kraft 1 juli 2026).", role="commencement")
    assert last_year({1: [ahead], 2: [open_day], 3: [before], 4: [other_role]}, then="year") == []
    assert "D.lastYearOf(listed" in (ROOT / "site/portal/src/workbench_duties.js").read_text("utf-8")
# --- issue #1012: the amounts the source gives, and the day SSB's figures were fetched -------------------------------------------

PLAN_FACT = {"id": "o-inndekning", "from": "source", "publisher": "Prøve kommune", "title": "Budsjett og økonomiplan", "url": "https://example.no/plan", "read_on": "2026-12-25",
             "statement": "Forslaget setter av penger til det i 2028, mer i 2029 og mest i 2030.", "passages": ["Økonomiplan 2027 2028 2029 2030", "Dekning av tidl. års meirforbruk 21 109 0 15 000 30 000 41 400"]}
SSB_FACT = {"id": "key:free_reserve:2025", "from": "build", "publisher": "SSB", "title": "Tabell 12143", "url": "https://www.ssb.no/statbank/table/12143", "read_on": None,
            "statement": "Disposisjonsfond i 2025: 0,5 prosent av brutto driftsinntekter.", "passages": []}


def case_text(read: str | None) -> str:
    """The copied text of a case from a brief, with one fact from the kommune's own plan and one figure of SSB's."""
    node = render("((facts, read) => {" + PAGE + """
      const why = { kind: "analyse", text: "Prøveanalyse.", facts: facts.map(f => f.id) };
      const m = { name: "Prøve", title: "Hvordan skal dere sikre inndekningen?", decision: true, when: "", why, options: [], facts, areas: [], figures: null, duties: null, lawSource: {}, read };
      return workbench.plainOf(workbench.textOf(m, { v: 1, title: "", when: "", area: "", ai: true, out: [], ideas: [], duties: [], same: { gives: "", costs: "" }, own: { title: "", gives: "", costs: "" }, choice: "", why: "" }, "2026-12-27"));
    })""", {"__args": [[PLAN_FACT, SSB_FACT], read]})
    return text(node) if isinstance(node, dict) else node


@needs_node
def test_a_fact_of_the_brief_has_the_sources_own_words_with_the_amounts():
    """Ørsta on 27 Dec 2026: the case retold the plan without one amount, though the brief held the line with them."""
    said = case_text(None)
    assert "mest i 2030. Kilden sier: «Økonomiplan 2027 2028 2029 2030» «Dekning av tidl. års meirforbruk 21 109 0 15 000 30 000 41 400»" in said
    assert "0,5 prosent av brutto driftsinntekter. Kilden sier" not in said   # SSB's figure is the statement itself


@needs_node
def test_the_day_ssbs_figures_were_fetched_is_in_the_source_list_and_only_without_one_is_it_called_unknown():
    assert "Hentet fra SSB 30.12.2026" in case_text("30.12.2026") and "Vi vet ikke hvilken dag tallet ble hentet" not in case_text("30.12.2026")
    assert "Hentet da nettsiden ble bygget. Vi vet ikke hvilken dag tallet ble hentet" in case_text("") and "Hentet fra SSB" not in case_text("")
    assert "Lest 25.12.2026" in case_text("30.12.2026")   # the kommune's own page keeps the day it was read


@needs_node
def test_the_case_and_the_meeting_text_say_the_day_the_areas_figures_were_fetched():
    """Issue #1012, points 2 and 3: the page head gave the day while both texts said that it is unknown."""
    lines = [service_line("1-5", 294, 77863, ("MMMM", "2030", 343, 12977), ("MMMM", "2040", 299, 1324))]
    for words in kommune_texts(NURSERY, lines, read="27.12.2026"):
        assert "Tall for 2025. Hentet fra SSB 27.12.2026" in words and "Vi vet ikke hvilken dag tallet ble hentet" not in words
    for words in kommune_texts(NURSERY, lines):
        assert "Tall for 2025. Vi vet ikke hvilken dag tallet ble hentet" in words and "Hentet fra SSB" not in words
    days = re.search(r"const ssbDays = .+?\n", (ROOT / "site/portal/src/core.js").read_text("utf-8")).group(0)
    said = section_report(f"""(() => {{ const day = d => d.split("-").reverse().map(Number).join("."); {days}
      return [ssbDays([{{ source: "ssb-kostra", retrieved_at: "2026-12-27T03:00:00Z" }}, {{ source: "lovdata", retrieved_at: "2026-12-24" }}]), ssbDays([{{ source: "ssb-kostra", retrieved_at: null }}]), ssbDays(undefined)]; }})()""")
    assert said == ["27.12.2026", "", ""]
    assert "read: ssbDays(r.provenance)" in PAGE and "figuresOf(area, figures.lines, m.kommune, figures.read)" in PAGE and "read: ssbDays((sheet ? sheets : whole).provenance)" in PAGE


# From data/more_duties.json on the portal on 31 Dec 2026 (issue #1012, point 4): barnehageloven § 16, which AI has found and the program has not.
PLACE_16 = {"id": "more_duty:2005-06-17-64:kapittel-4-paragraf-6", "section_id": "section:2005-06-17-64:kapittel-4-paragraf-6", "section_number": "16", "section_title": "Rett til plass i barnehage",
            "document_id": "law:2005-06-17-64", "document_title": "Lov om barnehager (barnehageloven)", "document_short_title": "Barnehageloven", "found_by": ["model"], "levels": "kommune", "statements": [],
            "quote": "Barnet har rett til plass i barnehage i den kommunen der det er bosatt", "review_status": "unreviewed", "written_on": "2026-12-22", "generated_by": {"model": "Claude Opus", "version": "5.6"},
            "mark": "Funnet av KI: Claude Opus 5.6, 22.12.2026. Claude Fable 5.2 leste paragrafen for seg og er enig. Ikke validert av et menneske."}


def ai_duty_text(more: list[dict], program: list[dict], ticked: list[str], code: str = "3427") -> str:
    node = render("((more, program, ticked, code, area) => {" + PAGE + """
      const m = { name: "Prøve", title: area.label, areas: [area], options: [], facts: [], figures: workbench.figuresOf(area, [], "Prøve"), lawSource: {}, code, ...workbench.split(program, code), aiDuties: workbench.aiRows(more, program, code) };
      return workbench.plainOf(workbench.textOf(m, { v: 1, title: "", when: "", area: area.id, ai: true, out: [], ideas: [], duties: ticked, same: { gives: "", costs: "" }, own: { title: "", gives: "", costs: "" }, choice: "", why: "" }, "2026-12-31"));
    })""", {"__args": [more, program, ticked, code, NURSERY]})
    return text(node) if isinstance(node, dict) else node


@needs_node
def test_a_section_ai_has_found_can_be_ticked_and_carries_ais_mark_in_the_text():
    """Barnehageloven § 16 was not offered: the case asked only for the program's list."""
    said = ai_duty_text([PLACE_16], [], [PLACE_16["section_id"]])
    assert ("Mulig plikt, ikke validert: Barnehageloven § 16 Rett til plass i barnehage. «Barnet har rett til plass i barnehage i den kommunen der det er bosatt» "
            "Funnet av KI: Claude Opus 5.6, 22.12.2026. Claude Fable 5.2 leste paragrafen for seg og er enig. Ikke validert av et menneske.") in said
    assert "KI har funnet 1 til. 1 av dem er valgt." in said
    assert "KI har funnet 1 til. Ingen av dem er valgt." in ai_duty_text([PLACE_16], [], []) and "Funnet av KI: Claude" not in ai_duty_text([PLACE_16], [], [])


@needs_node
def test_only_rows_with_ais_mark_that_the_program_lacks_are_offered_as_ais():
    by_words = {**PLACE_16, "section_id": "section:x:1", "found_by": ["words"]}
    unmarked = {**PLACE_16, "section_id": "section:x:2", "mark": None}
    county = {**PLACE_16, "section_id": "section:x:3", "levels": "fylkeskommune"}
    known = {**PLACE_16, "statements": [{"sentence": "Kommunen skal tilby plass."}]}
    kept = section_report("(() => {" + PAGE + f" return [workbench.aiRows({json.dumps([PLACE_16, by_words, unmarked, county])}, [], '3427'), workbench.aiRows({json.dumps([PLACE_16])}, {json.dumps([known])}, '3427')].map(r => r.map(d => d.section_id)); }})()")
    assert kept == [[PLACE_16["section_id"]], []]
    assert 'everyRowOf("/duties"), everyRowOf("/more-duties")' in PAGE and 'el("summary", {}, "Funnet av KI ("' in PAGE and "aiSaid(d) + \"» \" : null, d.mark)" in PAGE
# --- issue #1002: a bill before Stortinget that names the law is told of, and never as being about the section ---

PENDING = {"title": "Endringer i prøveloven (tidsfrister)", "reference": "Prop. 35 L (2026–2027)", "url": "https://www.stortinget.no/sak/1", "step": "Komitebehandling", "read": "2026-12-27T04:00:00Z"}


@needs_node
def test_a_bill_that_names_the_law_is_told_of_and_the_note_says_it_may_not_be_about_the_section():
    told, note = background("[n.pending.map(f => [f.text, f.refs[0].url, f.refs[0].date]), note()]", [act(1)], bills=[PENDING])
    assert told == [["Til behandling i Stortinget: «Endringer i prøveloven (tidsfrister)» (Prop. 35 L (2026–2027)). Stortinget oppgir trinnet «Komitebehandling». Et program har funnet at saken nevner loven. "
                     "Det er ikke validert. Vi vet ikke om forslaget gjelder denne paragrafen.", "https://www.stortinget.no/sak/1", "Lest 27.12.2026"]]
    at = next(i for i, line in enumerate(note) if "Til behandling i Stortinget: «Endringer i prøveloven" in line)
    assert note.index("2. HVA HAR ENDRET PARAGRAFEN?") < at < note.index("3. HVA HENGER SAMMEN MED PARAGRAFEN?")
    assert any("Om lovforslaget i Stortinget gjelder denne paragrafen." in line for line in note) and not any("Om det ligger et forslag om paragrafen i Stortinget nå." in line for line in note)


@needs_node
@pytest.mark.parametrize("more", [{"bills": []}, {"bills": None}, {}])
def test_a_law_no_bill_names_keeps_the_sentence_that_the_data_does_not_say(more):
    pending, note = background("[n.pending, note()]", [act(1)], **more)
    assert pending == [] and any("Om det ligger et forslag om paragrafen i Stortinget nå." in line for line in note) and not any("Til behandling i Stortinget" in line for line in note)


def test_the_workbench_reads_the_bills_before_stortinget_that_name_the_law_without_the_members_names():
    code = (ROOT / "site" / "portal" / "src" / "workbench_storting.js").read_text("utf-8")
    assert 'api("/pending-bills").catch(notThere)' in code and 'b.state === "in_storting" && b.laws.some(l => l.document_id === d.id)' in code and "title: lawChanges.matter(b.title)" in code
