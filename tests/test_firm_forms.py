"""The workbench for a business (issue #1018): a search tells of the forms that are not shown, the table points to a deadline the register
gives only in words, and two ways to send one report are asked about. The page's own code is run in node on forms with the register's words."""

from __future__ import annotations

import json
import re
import subprocess

import pytest

from test_portal_reader import NODE, ROOT

pytestmark = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's code")
SRC = ROOT / "site/portal/src"
PLAN = re.search(r"const firmPlan = .+?\n}\)\(\);\n", (SRC / "workbench_firm.js").read_text("utf-8"), re.S).group(0)
LISTS = (SRC / "lists.js").read_text("utf-8")
HELPERS = "\n".join(re.search(rf"^const {name} = .+$", LISTS, re.M).group(0) for name in ("minutesWords", "dayMonth", "timesWords"))
STUBS = """const number = String, enc = encodeURIComponent, lowerFirst = t => t, sectionHead = n => "§ " + n, docName = (t, s) => s || t;
const fact = text => ({ text }), clientNotice = { formOf: f => ({ comes: fact(f.owner_name), who: null, often: null, time: null }) };
const joined = w => w.length < 2 ? w.join("") : w.slice(0, -1).join(", ") + " og " + w[w.length - 1];
const sectionReport = { filled: t => !!String(t || "").trim(), joined, count: (n, one, many) => n + " " + (n === 1 ? one : many) };
const workbench = { LABEL: { fact: "Fakta", retold: "Gjengitt av KI fra kilden", sum: "Regnestykke", found: "Funnet av et program" } };
"""
STUBS += (SRC / "words.js").read_text("utf-8")   # the filter reads the list of everyday words for forms (issue #1008)
POINTER, IN_SOURCE = " (se det registeret skriver om innsendingen, under)", " (se registerets beskrivelse i kilden, under)"
VAT = "Leveringsfrist for skattemeldingen er en måned og ti dager etter utløpet av hver skattleggingsperiode eller fra tidspunktet for virksomhetens opphør."
PORTAL, SYSTEM = "service:brreg:XZ", "service:brreg:Y1"


def occasion(times: float | None = None, deadlines: tuple[str, ...] = (), note: str | None = None) -> dict:
    return {"kind": "Periodisk rapportering", "times_per_year": times, "deadlines": list(deadlines), "note": note}


def form(id_: str, title: str, owner: str = "SKATTEETATEN", occasions: tuple[dict, ...] = (), industries: tuple[str, ...] = (), **more) -> dict:
    return {"id": id_, "title": title, "number": None, "owner_name": owner, "occasions": list(occasions), "industries": [{"code": c, "title": c} for c in industries],
            "organisation_forms": [], "only_with_employees": False, "minutes_electronic": None, "minutes_paper": None, "submissions_per_year": 1, "asks_for": [], "register_page": None, **more}


NEW_FOOD = form("service:brreg:1814", "Ny næringsmiddelvirksomhet", "MATTILSYNET", industries=("10", "11", "52"))
CHANGED_FOOD = form("service:brreg:1812", "Endre informasjon om næringsmiddelvirksomhet", "MATTILSYNET", industries=("10", "11", "52", "56"))
STAFF = form("service:brreg:s", "Skjema om ansatte", only_with_employees=True)
A_MELDING = [form(PORTAL, "A-melding direkte levering", occasions=(occasion(12.0),), minutes_electronic=15, audience_note="som skal levere via portal"), form(SYSTEM, "A-Melding innsendelse fra system", occasions=(occasion(12.0),), minutes_electronic=5, audience_note="som leverer via systemløsninger")]
FORMS = [NEW_FOOD, CHANGED_FOOD, STAFF, *A_MELDING]


def run(then: str):
    """What `then` gives, with `P` the page's plan, `m` the register's forms and `s(more)` a restaurant with employees."""
    script = STUBS + HELPERS + PLAN + f"""
      const P = firmPlan, m = {{ forms: {json.dumps(FORMS)}, links: [], industries: [], register: {{ publisher: "Brønnøysundregistrene", url: "https://data.brreg.no", date: "" }} }};
      const s = (more = {{}}) => ({{ ...P.empty(), kind: "Aksjeselskap", staff: "yes", industry: "I", ...more }});
      console.log(JSON.stringify({then}));"""
    done = subprocess.run([NODE, "-"], input=script, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


@pytest.mark.parametrize(("words", "found"), [
    ("ny næringsmiddelvirksomhet", ["service:brreg:1814"]), ("  NY Næringsmiddelvirksomhet ", ["service:brreg:1814"]), ("mattilsynet", ["service:brreg:1814"]),
    ("endre informasjon", []),   # that one names industry 56 and is shown
    ("finnes ikke", []), ("", []), ("  ", []),   # with no words nothing is told of the others but how many they are
])
def test_a_search_says_which_of_the_forms_that_are_not_shown_it_met(words: str, found: list[str]):
    assert run(f"P.hiddenHits(P.fits(m, s()), {json.dumps(words)}).map(r => r.f.id)") == found


def test_every_form_is_in_one_of_the_three_lists():
    for staff in ("yes", "no"):
        rows = run(f"Object.values(P.fits(m, s({{ staff: '{staff}' }}))).map(l => l.map(r => r.f.id))")
        assert sorted(i for part in rows for i in part) == sorted(f["id"] for f in FORMS)
        assert ("service:brreg:s" in rows[2]) == (staff == "no")


def test_nobody_is_told_of_forms_for_those_with_employees_when_they_have_some():
    assert run("[P.othersWords(s()), P.othersWords(s({ staff: 'no' }))]") == ["bare andre foretaksformer eller næringer.", "bare andre foretaksformer eller næringer, eller bare dem som har ansatte."]


@pytest.mark.parametrize(("occasions", "said"), [
    ([occasion(6.0, note=VAT)], "6 ganger i året" + POINTER),   # RF-0002
    ([occasion(note="Meld fra straks")], "Når noe skjer, eller når dere søker" + POINTER),
    ([occasion(6.0)], "6 ganger i året"), ([occasion()], "Når noe skjer, eller når dere søker"), ([occasion(note="  \n ")], "Når noe skjer, eller når dere søker"),
    ([occasion(1.0, ("05-31",), note=VAT)], "én gang i året, frist 31. mai"),   # the day stands there: no pointer
    ([occasion(None, ("04-01", "10-01"))], "Når noe skjer, eller når dere søker, frist 1. april og 1. oktober"),   # a day the register gives for a form nobody sends every year
    ([occasion(1.0, note="a" * 301)], "én gang i året" + IN_SOURCE),   # too long to stand in the plan
    ([], "Registeret sier ikke når"),
])
def test_the_table_points_to_what_the_register_writes_when_it_gives_no_day(occasions: list[dict], said: str):
    f = form("service:brreg:x", "Prøve", occasions=tuple(occasions))
    when, note = run(f"[P.whenOf({json.dumps(f)}), (P.factsOf(m, {json.dumps(f)}).note || {{}}).text || '']")
    assert when == said
    if POINTER in said:   # what it points to is there
        assert note == "Registeret skriver om innsendingen: «" + occasions[0]["note"] + "»"
    if IN_SOURCE in said:
        assert note == "Registeret har en lengre beskrivelse av når skjemaet skal sendes inn. Den står i kilden."


def test_both_forms_for_the_a_melding_give_a_question_and_one_does_not():
    ask = "Dette ser ut til å være to måter å levere a-meldingen på. Velg den dere bruker."
    both, one, other, lacks, time = run(f"[P.twoWaysOf(m, s({{ forms: ['{SYSTEM}', '{PORTAL}'] }})), P.twoWaysOf(m, s({{ forms: ['{PORTAL}', 'service:brreg:1812'] }})), P.twoWaysOf(m, s({{ forms: ['{SYSTEM}'] }})), "
                                       f"['{PORTAL}', '{PORTAL},{SYSTEM}'].map(ids => P.missingOf(m, s({{ forms: ids.split(',') }}))), P.timeOf(m, s({{ forms: ['{SYSTEM}', '{PORTAL}'] }})).text]")
    assert one == other == [] and len(both) == 1 and both[0]["text"].endswith(": " + ask)
    assert both[0]["says"]["label"] == "Fakta" and "«som skal levere via portal»" in both[0]["says"]["text"] and "«som leverer via systemløsninger»" in both[0]["says"]["text"] and len(both[0]["says"]["refs"]) == 2
    assert [any(ask in line for line in told) for told in lacks] == [False, True]
    assert "4 timer" in time, "the sum is left to the reader"


# --- issue #1008: everyday words for a form, in both filters, and said where they gave a row ---

VAT_FORM = form("service:brreg:mva", "Skattemelding for merverdiavgift – alminnelig næring")
SICK = form("service:brreg:syk", "Inntektsopplysninger for sykmeldt arbeidstaker", "ARBEIDS- OG VELFERDSETATEN")


def plain(code: str):
    done = subprocess.run([NODE, "-"], input=STUBS + HELPERS + PLAN + f"\nconsole.log(JSON.stringify({code}))", capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


@pytest.mark.parametrize("typed, kept", [("mva", ["mva"]), ("moms", ["mva"]), ("MVA ", ["mva"]), ("sykemeldt", ["syk"]), ("merverdiavgift", ["mva"]), ("for mva", ["mva"]), ("", ["mva", "syk"]), ("tollavgift", [])])
def test_the_workbench_keeps_the_vat_form_for_the_everyday_words(typed, kept):
    """bedrift-1: «mva» and «moms» gave no hit although the VAT return is in the list."""
    rows = json.dumps([{"f": VAT_FORM}, {"f": SICK}], ensure_ascii=False)
    assert plain(f"{rows}.filter(r => firmPlan.meets(r, {json.dumps(typed)})).map(r => r.f.id.split(':').pop())") == kept


def test_the_workbench_says_that_the_list_was_used_only_when_it_gave_a_row():
    rows = json.dumps([{"f": VAT_FORM}, {"f": form("x", "Kompensasjon for mva til kommuner")}], ensure_ascii=False)
    said, own, none = plain(f"[['moms', {rows}], ['merverdiavgift', {rows}], ['mva', {rows}.slice(1)]].map(([q, rows]) => {{ const also = firmPlan.byList(rows, q); return also && formWordsSaid(also); }})")
    assert said == "Søket leste «moms» som «merverdiavgift», etter en liste over hverdagsord laget av KI (Claude Fable 5.2, 31.12.2026). Ikke validert."
    assert own is None and none is None   # the word's own letters found the rows: the list gave nothing, and nothing is said of it
    page = (SRC / "workbench_firm.js").read_text("utf-8")
    assert '...(also ? [el("p", { class: "soft", role: "status" }, formWordsSaid(also))] : [])' in page


def test_the_list_of_everyday_words_for_forms_is_marked_as_an_unreviewed_draft_by_ai():
    assert plain("[FORM_WORDS.review_status, Boolean(FORM_WORDS.generated_by), FORM_WORDS.written_on, SAME_FORM_WORD, formWords('årsregnskap')]") == [
        "unreviewed", True, "2026-12-31", {"mva": "merverdiavgift", "moms": "merverdiavgift", "sykemeldt": "sykmeldt"}, None]


def test_an_ssb_form_says_that_ssb_tells_those_who_are_to_answer_and_a_form_from_skatteetaten_does_not():
    # Issue #1512: SSB's surveys stand with only «Virksomheter», and many go to a sample. The line holds for a sample and a full count alike.
    survey = form("service:brreg:ra", "Egenmeldt sykefravær", "STATISTISK SENTRALBYRÅ", owner_organisation_number="971526920")
    tax = form("service:brreg:rf", "Skattemelding for merverdiavgift", owner_organisation_number="974761076")
    told, none, unsaid = run(f"[{json.dumps(survey)}, {json.dumps(tax)}, {json.dumps(NEW_FOOD)}].map(f => P.factsOf(m, f).told)")
    assert none is None and unsaid is None
    assert told["text"] == "SSB sier fra til dem som skal svare. Har dere ikke fått beskjed, spør SSB." and told["label"] == "Gjengitt av KI fra kilden"
    [ref] = told["refs"]
    assert ref["publisher"] == "Statistisk sentralbyrå" and ref["url"].startswith("https://www.ssb.no/innrapportering-fellesinnhold/") and ref["date"] == "Lest av KI 1.1.2027"
    assert "utvalg" not in told["text"]   # which surveys are samples is not said: the register does not say it


def test_the_line_is_shown_under_the_form_and_goes_into_the_text_that_is_copied_out():
    code = (SRC / "workbench_firm.js").read_text("utf-8")
    assert "[x.who, x.told, x.often, x.note, x.time, x.law].filter(Boolean).map(s => ui.statement(s))" in code   # «Se hva registeret sier»
    assert "asks ? [x.comes, x.told, x.often, x.time, x.law] : [x.comes, x.told, x.often, x.note, x.time, x.law]" in code   # the plan and the question
