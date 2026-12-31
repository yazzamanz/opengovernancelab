"""The journey (reise.js, reise-rom.js): what a paragraph points at is read out of its words, and every type gets its place around a node."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node
from ogl_publish.portal import served
from ogl_publish.tvilling.lifeevents import _event

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


MIX_END = "\n/* ----"


def _part(name: str, start: str, end: str) -> str:
    text = (SRC / name).read_text("utf-8")
    return text[text.index(start): text.index(end, text.index(start))]


def _events() -> str:
    """The page's list of events, filled as the page fills it: from the drafts of the build, in the shape of ``liv.json``."""
    lines = [json.loads(x) for x in (SRC.parents[2] / "core" / "publish" / "drafts" / "service_types.jsonl").read_text("utf-8").splitlines() if x.strip()]
    of = lambda kind, line: [x for x in lines if x["kind"] == kind and x["life_event"] == "life_event:" + line["id"].removeprefix("life-event-")]  # noqa: E731
    rows = sorted(({"id": "life_event:" + e["id"].removeprefix("life-event-"), "label": e["label_nb"], "short_label": e["short_nb"], "typical_age": e["typical_age"], "needs": e["needs_nb"], "question": e["question_nb"],
                    "priority_list": e["priority_list"], "count": None, "services": [{**s, "service_type_id": s["service_type"]} for s in of("life_event_service", e)],
                    "proposals": [{**p, "label": p["label_nb"], "what": p["what_nb"]} for p in of("simplification_proposal", e)]} for e in lines if e["kind"] == "life_event"), key=lambda e: (e["typical_age"], e["id"]))
    return "const asShown = (t) => t;\n" + (SRC / "liv-data.js").read_text("utf-8") + "\nreadEvents(" + json.dumps({"e": [_event(e) for e in rows]}) + ");\n"


def _run(program: str) -> object:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_the_paragraphs_a_paragraph_names_are_found_in_the_right_law():
    """Its own law when no other is named, the named one when only one law has the name, and none when more than one has it or it is not here."""
    program = """
const DATA = {docs: [["Barnehageloven – bhl", 0], ["Opplæringslova", 0], ["Tvillingloven", 0], ["Tvillingloven", 0]]}, RDOC = new Map(), lawN2 = (n) => n.split(" – ")[0];
""" + _part("reise.js", "let RNAME = null;", "const secAt") + """
const noOf = (s) => s?.no || [s?.[1] || "", s?.[2] || ""];
const said = (text) => { RDOC.set(0, {s: [["1", "", text]]}); return refsOf(0, 0).map((r) => r.join(":")); };
console.log(JSON.stringify([
  said("Se § 10 og § 17 a. "), said("jf. opplæringslova § 4-7."), said("etter tvillingloven § 3."), said("etter ukjentloven § 3."), said("etter § 5 i forskriften om noe."), said("etter § 6 i loven her."),
  said("lov 29. november 1996 nr. 68 om skatt til Svalbard § 3-2 fjerde ledd."), said("jf. opplæringslova § 4-7 og § 5-1. Se også § 8."), said("etter ukjentloven § 3 og § 4.")]));"""
    assert _run(program) == [["0:10", "0:17a"], ["1:4-7"], [], [], [], ["0:6"], [], ["1:4-7", "1:5-1", "0:8"], []]


def test_every_type_has_a_place_around_a_node_and_the_next_page_shows_others():
    program = """
const RTK = ["law", "svc", "kom"], RV = {page: 0}, nodeT = (id) => ({l: "law", s: "svc", k: "kom"})[id[0]];
""" + _part("reise-rom.js", "const groupT =", MIX_END) + """
const L = [...Array(50)].map((_, i) => ({id: "l" + i})).concat([{id: "s0"}], [...Array(9)].map((_, i) => ({id: "k" + i})));
const a = mixT(L, 10, 3).map((x) => x.id); RV.page = 1;
const b = mixT(L, 10, 3).map((x) => x.id);
console.log(JSON.stringify([a.length, [..."lsk"].map((t) => a.some((x) => x[0] === t)), b.some((x) => x[0] === "l" && a.includes(x))]));"""
    assert _run(program) == [10, [True, True, True], False]


def test_the_journey_is_a_choice_on_every_surface_with_rows_and_marks_what_ai_tied():
    pictures = (SRC / "flere-bilder.js").read_text("utf-8")
    assert 'if (u.id !== "simnorge" && u.id !== "borgerreisen") u.views.push(...RSTYLE.map(([k, w]) => [w, "reise", "", "life", k]));' in pictures
    rooms = (SRC / "reise-rom.js").read_text("utf-8")
    assert 'L.push("Stiplet: KI har koblet dem");' in rooms and "x.way ? [2, 7] : x.ki ? [9, 6] : []" in rooms and "hot.ki || hot.way ? [10, 6] : []" in rooms.replace("(hot.ki || hot.way)", "hot.ki || hot.way")
    assert '" KI har koblet dem. Ikke validert."' in rooms


def test_the_people_are_counted_by_part_of_life_and_a_group_nobody_can_part_is_left_out():
    people = (SRC / "reise-folk.js").read_text("utf-8")
    program = """
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), nf = String, RV = {yr: 0}, gone = async () => ({
  y: 2026, cuts: [0, 6, 16, 20, 40, 67, 80], m: [[1, 2, 3, 4, 5, 6, 7], [1, 2, 3, 4, 5, 6, 21]], k: [[1, 2, 3, 4, 5, 6, 7], [1, 2, 3, 4, 5, 6, 21]], lo: [], hi: []});
let getF = gone, RP = null;
const FOLK = {all: [[2, 4, 6, 8, 10, 12, 14]], k: {}, s: [{id: "home", ages: [[0, 66, 30], [67, 79, 6], [80, null, 7]], rate: [1, 1, 1, 1, 1, .5, .5]}]}, getFolk = async () => {};
""" + people[: people.index("/* Four columns, one for each")] + """
readPeople().then(() => console.log(JSON.stringify([folkN(2026, ""), segN(6, 2026, ""), segN(6, 2027, ""), segN(6, 2026.5, ""), useN(FOLK.s[0], 2027, "", 6), useN(FOLK.s[0], 2026, "", 4), useN(FOLK.s[0], 2026, ""), FOLK.s[0].rest])));"""
    assert _run(program) == [56, 14, 42, 28, 21, 0, 43, [[0, 66]]]


def test_a_life_has_the_seven_events_of_digdir_and_more_and_each_says_what_one_needs():
    """Every event has three needs, a question and services by their own names, and stands once. Digdir's seven are marked as theirs."""
    events = _run(_events() + "\nconsole.log(JSON.stringify(LIV));")
    assert {e["id"] for e in events if e.get("d")} == {"syktbarn", "ny", "barn", "ledig", "firma", "lag", "dod"}
    assert len(events) == len({e["id"] for e in events}) == 40
    assert [e["a"] for e in events] == sorted(e["a"] for e in events)
    for e in events:
        assert len(e["b"]) == 3 and e["q"].endswith("?") and e["s"] and len(set(e["s"])) == len(e["s"]), e["id"]


def test_the_twelve_hard_events_ssb_asks_people_about_each_have_an_event_here():
    """SSB's list in "Negative livshendelser - hvem rammes mest?" (2022). What a life here leaves out of it must be a choice, not an oversight."""
    asked = {
        "samlivsbrudd": "brudd", "mistet noen nære": "dod", "økonomiske problemer": "gjeld", "egen sykdom eller skade": "syk", "sykdom hos de nærmeste": "narmest",
        "eget barn med varig sykdom": "syktbarn", "omsorg for pleietrengende": "parorende", "fysisk vold": "vold", "trussel om vold": "vold",
        "seksuelle overgrep": "vold", "fornedret eller ydmyket": "vold", "arbeidsledig": "ledig",
    }
    assert len(asked) == 12
    events = {e["id"]: e for e in _run(_events() + "\nconsole.log(JSON.stringify(LIV));")}
    assert set(asked.values()) <= set(events)
    assert {"krisesenter", "overgrepsmottak"} <= set(events["vold"]["s"])


def test_the_parts_of_life_can_be_chosen_and_an_event_is_found_in_each_part_it_belongs_to():
    events = _run(_events() + _part("reise-folk.js", "const SEG = [", "  RAHEAD").rstrip().rstrip(",") + """;
const phaseOf = (e) => SEG.findIndex((s) => e.a >= s[2] && e.a < s[3] + 1);
console.log(JSON.stringify([SEG.length, LIV.map((e) => [e.id, phaseOf(e), e.f || [phaseOf(e)]])]));""")
    n, rows = events
    assert n == 7
    for name, stands, parts in rows:
        assert stands in parts and parts == sorted(set(parts)) and set(parts) <= set(range(7)), name
    assert {p for _, _, parts in rows for p in parts} == set(range(7))
    assert "(r.kk || [r.kind]).some((k) => S.kinds.has(k))" in (SRC / "tabell.js").read_text("utf-8")


def test_what_happens_in_a_life_is_counted_from_the_people_and_the_unknown_is_not_filled():
    """Births and deaths of a later year are read out of the projection, the others happen as often at each age as today, and what nobody has counted stays empty."""
    program = """
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), nf = String, FOLK = {s: [{id: "school", ages: [[6, 6, 10], [7, 15, 80]]}]}, useN = () => 90, WD = {}, ORG = {};
const year = (n, old) => Array.from({length: 106}, (_, a) => a === 0 ? n : a === 60 ? old : a === 61 ? old / 2 : a > 61 ? 0 : 100);
const LIFE = {y: 2026, pop: [year(50, 40), year(60, 40), year(90, 80), year(90, 80)], n: {fodt: 6, dod: 7, gift: 3}, birth: [], dead: [], move: [["20-24", 50]]};
""" + _part("liv.js", "/* ---- How many ---- */", "/* ---- Who one meets ---- */").replace("handsGrow = ", "handsGrow0 = ") + """
const E = [{by: "birth", n: "fodt"}, {by: "dead", n: "dod"}, {n: "gift"}, {by: "move", n: "flytt"}, {use: "school"}, {}];
console.log(JSON.stringify([E.map((e) => evN(e)), E.map((e) => evN(e, 2027)), evStay(E[4]), takt(525600 / 9)]));"""
    today, later, stay, beat = _run(program)
    assert today == [6, 7, 3, 50, 10, None]
    assert later == [9, 3.5, None, 50, 10, None]
    assert stay == 9 and beat == "én hvert 9. minutt"


def test_the_deaths_of_a_later_year_are_ssbs_own_and_without_them_the_page_says_it_is_kis_count():
    """Issue #1393: SSB 14742, the whole population, main alternative: 45 546 deaths in 2026 and 63 468 in 2056, +39 %. The page said 67 100 and +49 %."""
    program = """
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), nf = String, FOLK = {s: []}, useN = () => 90, WD = {}, ORG = {};
const year = (old) => Array.from({length: 106}, (_, a) => a < 60 ? 100 : a === 60 ? old : 0);
const LIFE = {y: 2026, pop: Array.from({length: 35}, (_, i) => year(1000 + 50 * i)), n: {dod: 45040}, birth: [], dead: [], move: [],
  dodf: Array.from({length: 35}, (_, i) => i === 30 ? 63468 : 45546 + i * 597), src: {dodf: ["SSB, tabell 14742", "https://www.ssb.no/statbank/table/14742", "2026–2060"]}};
""" + _part("liv.js", "/* ---- How many ---- */", "/* ---- Who one meets ---- */").replace("handsGrow = ", "handsGrow0 = ") + """
const dod = {by: "dead", n: "dod"}, was = [evN(dod), evN(dod, 2056), evGrow(dod, 2056), deadFrom()];
delete LIFE.dodf;
console.log(JSON.stringify([was, [evN(dod), evN(dod, 2056), deadFrom()]]));"""
    (today, later, grow, said), (today0, later0, said0) = _run(program)
    assert today == 45040, "this year's is the count"
    assert abs(later / 63468 - 1) < 0.01 and round(grow) == 39 and said == "SSBs framskriving av dødsfall, tabell 14742, 2026–2060", "the tip says which years"
    assert today0 == 45040 and later0 != 63468 and said0 == "KIs utregning fra SSBs folketall"
    assert 'Dødsfall: " + deadFrom()' in (SRC / "borger.js").read_text("utf-8")


def test_a_life_is_marked_as_thought_up_and_a_later_year_never_borrows_todays_count():
    code = (SRC / "liv.js").read_text("utf-8")
    assert "KI har diktet opp personen." in code and "Et tenkt menneske: " in (SRC / "liv-elv.js").read_text("utf-8")
    assert 'was = y === LIFE.y ? "" : ", i dag"' in code
    assert "Fra ett organ til det neste, på det meste." in (SRC / "borger.js").read_text("utf-8") and "Forslag fra KI. Loven må tillate at de deler." in code


def test_the_figures_on_the_square_are_the_whole_country():
    """Rounded one by one, the seven parts of life could be a figure or two more or fewer than the people there are. The numbers under them are of the same year."""
    program = _part("reise-folk.js", "const sharesOf = ", "function figuresAt(") + """
console.log(JSON.stringify([sharesOf([332, 630, 277, 1494, 1935, 675, 285], 25), sharesOf([10, 10, 10], 25), sharesOf([0, 50], 25)]));"""
    people, few, none = _run(program)
    assert sum(people) == round(5628 / 25) and all(abs(n - v / 25) < 1 for n, v in zip(people, [332, 630, 277, 1494, 1935, 675, 285]))
    assert sum(few) == 1 and none == [0, 2]
    house = (SRC / "reise-hus.js").read_text("utf-8")
    assert 'figuresAt(yNow(), "", FIGURE)' in house and 'many = segN(k, yNow(), "")' in house and "about(many)" in house


def test_every_service_of_a_life_says_what_it_asks_and_every_event_has_a_way_out():
    """The proposals and the prototype are made from two lists. A service that is not read, or an answer that starts something outside the event, would be a hole nobody sees."""
    told = _run(_events() + "\nconsole.log(JSON.stringify([LIV, ASKS, FIX, Object.keys(KNOWN), [...MOST]]));")
    events, asks, fix, known, most = told
    services = {s for e in events for s in e["s"]}
    assert services == set(asks) and set(fix) == {e["id"] for e in events}
    assert set(most) <= services and all(asks[s]["how"] == "s" for s in most) and all(set(e["s"]) & set(most) for e in events)
    for slug, ask in asks.items():
        assert ask["how"] in "satk" and set(ask["know"]) <= set(known), slug
        assert (ask["how"] == "s") == bool(ask["know"]), f"{slug}: only what is sent in asks for something"
    for e in events:
        name, what, questions = fix[e["id"]]
        assert name and what.endswith(".") and 1 <= len(questions) <= 3
        for question, answers in questions:
            assert question.endswith("?") and len(answers) > 1 and {s for _, starts in answers for s in starts} <= set(e["s"]), e["id"]


def test_what_most_must_send_in_is_of_each_event_and_not_of_every_event():
    """Issue #1392: AAP was usual for long illness, and so it was counted for every adult in psychiatric care as well. The yearly count now takes only the event's own marks."""
    program = _events() + "const WD = { tj: {} }, RG = { slug: new Map() }, bodiesOf = () => [];\n" + _part("liv-byrde.js", "const /* The middle time", "  /* The time so many forms").rstrip().rstrip(",") + """;
const at = (id) => LIV.findIndex((e) => e.at === id);
console.log(JSON.stringify([...["psykisk-helse-og-rus", "langvarig-sykdom"].map((id) => [LIV[at(id)].us, burden(at(id), 1).forms]), [...MOST],
  Object.fromEntries(LIV.map((e) => [e.at, e.u ?? null])), Object.fromEntries(Object.entries(EVD).map(([at, [, more]]) => [at, more?.u ?? null]))]));"""
    (psyk, psyk_forms), (ill, _), most, words, own = _run(program)
    aap = "stat-arbeidsavklaringspenger-aap"
    assert aap in ill and aap in most and aap not in psyk, "usual for long illness, and not for every adult in psychiatric care"
    assert 0 < psyk_forms <= len(psyk)
    # QA on #1415: the words after an event's figure (u, from EVD) stay as they were, and are never the list of services
    assert words == {at: own[at] for at in words}, "every event keeps the words the page gives it"
    assert len([w for w in words.values() if w]) >= 14 and all(w is None or isinstance(w, str) for w in words.values())
    assert words["psykisk-helse-og-rus"] == "pasienter i psykisk helsevern"


def test_a_yearly_count_of_what_most_do_is_never_called_the_most():
    """Issue #1392: the counts from burden(i, 1) are what KI thinks most people do. «opptil» and «på det meste» are for the most one person can meet."""
    for name in ("forbedring.js", "forbedring-sak.js"):
        for line in (SRC / name).read_text("utf-8").splitlines():
            if re.search(r"\b(r\.year|hrs|r\.hours|r\.over)\b", line) and '"' in line:
                assert "opptil" not in line and "på det meste" not in line, (name, line.strip())
    assert "hvis de fleste gjør det KI mener er vanlig" in (SRC / "forbedring.js").read_text("utf-8")
    assert '" hendelsene med tall, slik KI teller: det KI mener de fleste må gjøre, ganget med SSBs tall"' in (SRC / "borger.js").read_text("utf-8")


def test_the_burden_counts_what_is_instead_of_each_other_once():
    """Two forms that are instead of each other are one. What is said again and what is checked twice is counted from what the services ask for."""
    program = "const SIX = {skjema: [[0, 0, 0, 0, 10], [0, 0, 0, 0, 30], [0, 0, 0, 0, 20], [0, 0, 0, 0, null]]}, nf = String, KNOWN = {P: 1, I: 1}, A = (how, alt, ...know) => ({how, alt, know}), ASKS = {a: A('s', '1', 'P', 'I'), b: A('s', '1', 'P'), c: A('s', '', 'P'), d: A('s', '', 'P', 'I'), e: A('t', ''), f: A('k', '')};\n" + _part(
        "liv-byrde.js", "const /* The middle time", "  hostOf = ").rstrip().rstrip(",") + """;
const at = {a: 'Nav', b: 'Nav', c: 'Kommunen', d: 'Nav'};
console.log(JSON.stringify([formMin(), loadOf(['a', 'b', 'c', 'd', 'e', 'f'], (s) => at[s])]));"""
    middle, load = _run(program)
    assert middle == 20
    assert load == {"forms": 3, "again": 3, "twice": 1, "know": ["P", "I"]}
    code = (SRC / "liv-byrde.js").read_text("utf-8")
    assert "Ingen har målt det." in code and "som gjelder bedrifter" in code and '"Målet"' in code


def test_the_prototype_for_a_sick_child_follows_the_words_of_the_law():
    """Folketrygdloven §§ 9-2, 9-5, 9-6, 9-10, 9-11 and 9-16, and helse- og omsorgstjenesteloven §§ 7-1, 7-2 and 7-2 a, as they stand in the data on 29 December 2026."""
    code = (SRC / "liv-sykt.js").read_text("utf-8")
    program = _part("liv-full.js", "const ruleOf", "const FULL") + code[code.index("const FTRL"): code.index("FULL.syktbarn =")] + """
const at = (o) => Object.fromEntries(sykRules({...SYK0, sent: true, last: true, two: false, ...o}).map((r) => [r.id, [r.fit, r.gives]]));
console.log(JSON.stringify([at({}), at({other: 15}), at({other: 31}), at({other: 31, night: true}), at({age: 18}), at({alone: true, kids: 3}), at({last: null}), at({job: "ute"}), at({job: "ledig"}), at({sent: false}), at({age: 13, last: false}), at({coord: false})]));"""
    plain, part, much, night, grown, alone, unsure, out, jobless, unsent, teen, alone_wish = _run(program)
    assert plain["pleie"] == ["ja", "100 % pleiepenger"] and part["pleie"] == ["ja", "60 % pleiepenger"]
    assert much["pleie"][0] == "nei", "less than 20 per cent is not paid"
    assert night["pleie"] == ["ja", "100 % pleiepenger"], "the night makes an exception from the hours"
    assert grown["pleie"][0] == "vurder", "section 9-10, third paragraph: a person must see whether the age limit holds"
    assert grown["forh"][0] == "nei" and grown["omsorg"][0] == "vurder"
    assert plain["koord"] == ["ja", "Én barnekoordinator og én plan"]
    assert grown["koord"] == ["ja", "Én koordinator og én plan. Barnekoordinatoren gjelder til 18 år"], "only the child's own coordinator ends at 18"
    assert plain["omsorg"][1].startswith("20 dager") and alone["omsorg"][1].startswith("50 dager") and unsure["omsorg"][1].startswith("10 dager")
    assert unsure["koord"][0] == unsure["oppl"][0].replace("nei", "vurder") == "vurder" and out["pleie"][0] == "nei" and jobless["pleie"][0] == "vurder"
    assert unsent["pleie"][0] == "vurder" and teen["omsorg"][0] == "nei" and alone_wish["koord"][0] == "nei"
    assert plain["hjelp"][0] == "vurder", "what must be judged is never said to be met"
    assert "Barnet er tenkt, og ingenting blir sendt eller lagret." in code and "localStorage" not in code


def test_pleiepenger_at_18_quotes_the_paragraph_that_lifts_the_age_limit():
    """Issue #1396. The words are folketrygdloven § 9-10, third paragraph, in Lovdata's pack gjeldende-lover, read on 30 December 2026."""
    third = ("Til et medlem som har omsorg for en person med utviklingshemming som har behov for kontinuerlig tilsyn og pleie på grunn av "
             "en livstruende eller annen svært alvorlig sykdom eller skade, ytes det pleiepenger uten hensyn til aldersgrensen på 18 år.")
    code = (SRC / "liv-sykt.js").read_text("utf-8")
    program = _part("liv-full.js", "const ruleOf", "const FULL") + code[code.index("const FTRL"): code.index("FULL.syktbarn =")] + """
const at = (o) => sykRules({...SYK0, sent: true, last: true, two: false, ...o})[0];
console.log(JSON.stringify([at({age: 17}), at({age: 18}), at({age: 18, care: false})]));"""
    child, grown, no_care = _run(program)
    assert [child["fit"], grown["fit"], no_care["fit"]] == ["ja", "vurder", "nei"]
    assert child["cond"][0] == {"ok": True, "w": "Barnet er under 18 år", "l": "l1997-02-28-19", "p": "9-10"}
    age = grown["cond"][0]
    assert (age["ok"], age["l"], age["p"]) == (None, "l1997-02-28-19", "9-10") and "(tredje ledd)" in age["w"]
    quoted = re.findall(r"«([^»]+)»", age["w"])
    assert len(quoted) == 2 and all(q in third for q in quoted)


def test_borgerreisen_is_one_table_with_what_two_boards_had():
    """The owner on 29 December 2026: the two boards are one table, on a surface of its own."""
    code = (SRC / "borger.js").read_text("utf-8")
    heads = set(re.findall(r'(?:h: |num\(\s*|many\(\s*)"([^"]+)"', code))
    assert {"Alder", "I året, siste tall", "Kilde og år", "Skjemaer", "Koordineringer", "Oppgis på nytt", "Sjekkes dobbelt", "Byrde for én", "Byrde i året", "Timer i året", "Forslaget", "Prototype",
            "Takt", "I det nå", "Blir i, år", "Organer", "Overleveringer i året", "Tjenester", "Lover og forskrifter", "Feil funnet av KI", "Om 30 år"} <= heads
    assert '["Borgerreisen", ["borgerreisen"]],' in (SRC / "pyramide.js").read_text("utf-8")
    assert '(r.e.d ? "Digdir" : "KI, ikke validert")' in code, "who chose each event stands in words in its row"
    assert '"KI har valgt denne hendelsen. Ikke validert."' in (SRC / "liv.js").read_text("utf-8")


def test_the_journey_comes_when_it_is_opened_and_not_before():
    """It is a third of the code. The first page has none of it, and says so when a picture of it does not come."""
    front, later = served(SRC.parent)
    assert sorted(re.sub(r"-[0-9a-f]{10}", "", name) for name in later) == ["parts/forbedre.css", "parts/forbedre.js", "parts/page.css", "parts/reise.css", "parts/reise.js"]
    code = next(text for name, text in later.items() if name.endswith(".js") and "reise" in name)
    style = next(text for name, text in later.items() if name.startswith("parts/page-"))   # the page's own style, a file since issue #1330
    assert "function lifeSurface()" in code and "function lifeSurface()" not in front and "#reise {" not in front + style
    own = set(re.findall(r"^(?:async )?function (\w+)", code, re.M)) - {"step", "load", "reach"}   # names the front has inside functions of its own
    used = {name for name in own if re.search(rf"(?<![\w.$]){name}\(", front)}
    assert used == {"readLife", "lifeSurface", "lifeGo", "protoOpen", "protoShut", "reiseDraw", "lifeTick", "lkvDraw", "lkSide", "lkWin", "nodeN", "evFlow", "nodeId"}, "what the front uses of it is used only when it is here"
    wait = (SRC / "senere.js").read_text("utf-8")
    assert "jAsked = null;" in wait and '"Bildet kom ikke fram. Last siden på nytt."' in wait


def test_the_quality_of_life_leads_only_to_events_that_are_here_and_says_that_ai_tied_them():
    """The figures are SSB's; which events have to do with a side of life is AI's, and neither may be taken for the other, nor for a cause."""
    code = (SRC / "livskvalitet.js").read_text("utf-8")
    sides, groups, near = _run(_events() + "const " + _part("livskvalitet.js", "  LKS = {", "  LKT = {").strip().rstrip(",") + """;
const here = new Set(LIV.map((e) => e.id));
console.log(JSON.stringify([Object.values(LKS).map((s) => s[2]), Object.values(LKG).map((g) => g[2]).filter(Array.isArray), LKE].map((x) => JSON.parse(JSON.stringify(x))).concat([[...here]])));""")[:3]
    events = {e["id"] for e in _run(_events() + "\nconsole.log(JSON.stringify(LIV));")}
    assert len(sides) == 11 and {i for row in sides + groups for i in row} | set(near) <= events
    assert "At to ting henger sammen, betyr ikke at det ene er årsaken til det andre." in code and "kib(HOWQ, LDAY)" in code
    assert "SSB har ikke tall her" in code and "ikke bare til denne gruppen." in code


def test_the_quality_of_life_shows_ssbs_figures_alone_and_ranks_nobody():
    """QA on #1294: no test of our own, no number of people reckoned from a share, no group first because it is the worst off."""
    code = (SRC / "livskvalitet.js").read_text("utf-8")
    assert "1.96" not in code and "mennesker" not in code and "sikker endring" not in code
    others = code[code.index("others = Object.keys(LKG)"): code.index("close = (f)")]
    assert ".sort(" not in others
    assert 'LKN = "Svarte på spørsmålet om livet"' in code and code.count("nf(QOL.n[g])") == code.count("LKN, nf(QOL.n[g])") == 2


def test_every_screen_of_a_prototype_says_that_the_case_is_thought_up():
    words = (SRC / "liv-proto.js").read_text("utf-8")
    assert '"Et tenkt eksempel, ikke en ekte sak eller tjeneste. Ingenting blir sendt."' in words
    for name in ("liv-proto.js", "liv-full.js"):
        code = (SRC / name).read_text("utf-8")
        head = code[code.index('"header",', code.index("B.replaceChildren(")):]
        assert "protoTop(" in head[:200] and "notReal()" in head[:200], f"{name}: in the head, which stands on every screen"


def test_on_a_small_window_the_words_and_the_way_out_stay_while_the_prototype_rolls(tmp_path):
    """Issue #1395: after a press far down, neither «Et tenkt eksempel» nor «Lukk» was in the window. The page's own head and style, in a browser."""
    if not shutil.which("node") or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    style = next(text for name, text in served(SRC.parent)[1].items() if name.startswith("parts/reise") and name.endswith(".css"))
    page = next(text for name, text in served(SRC.parent)[1].items() if name.startswith("parts/page-"))
    html = tmp_path / "look.html"
    html.write_text(f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><style>{page}</style><style>{style}</style><body><div id=app><div style='height:300px'></div>"
                    "<div id=stage style='height:500px'><div id=views></div><section id=rpro></section></div><div style='height:900px'></div></div>", "utf-8")
    head = _part("liv-proto.js", "  notReal = ", "\nconst PRO = ").strip().rstrip(";")
    draw = """const el = (t, a, ...k) => { const n = document.createElement(t); for (const x in a) x.startsWith("on") ? (n[x] = a[x]) : n.setAttribute(x, a[x]); n.append(...k); return n; };
const protoShut = () => {}, """ + head + """;
const far = el("button", { id: "far", style: "margin-top:1800px" }, "Innvilg");
document.getElementById("rpro").append(el("header", {}, protoTop("Én melding når noen dør"), notReal()), el("div", { class: "ppb" }, far));"""
    said = _run("""const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), said = {};
  for (const [name, width, height] of [["phone", 390, 664], ["wide", 1440, 900]]) {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.goto(""" + json.dumps(html.as_uri()) + """);
    await page.evaluate(() => { document.body.style.visibility = "visible"; });
    await page.evaluate(""" + json.dumps(draw) + """);
    const seen = () => page.evaluate(() => Object.fromEntries([".shut", ".nrs", ".notreal", "h2"].map((q) => {
      const e = document.querySelector("#rpro " + q), r = e.getBoundingClientRect(), at = r.height && document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return [q, !!at && e.contains(at)]; })));
    const first = await seen();
    await page.click("#far");
    said[name] = [first, await seen(), await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)];
  }
  console.log(JSON.stringify(said));
  await browser.close();
})();""")
    first, rolled, fits = said["phone"]
    assert first == {".shut": True, ".nrs": True, ".notreal": True, "h2": True} and fits
    assert rolled == {".shut": True, ".nrs": True, ".notreal": False, "h2": True}, "the row stays, with the words in short"
    assert said["wide"][0] == {".shut": True, ".nrs": False, ".notreal": True, "h2": True}, "on a wide screen the whole sentence is there, once"


def test_a_person_is_called_thought_up_and_each_sum_says_which_ages_it_is_for():
    """Issue #1395: «Thomas, 51 år» stood as a person of flesh and blood, and SSB's income for 35 to 66 years as that of everyone of 51."""
    assert 'per: ["Tenkt person", "Tenkte personer", 4]' in (SRC / "reise.js").read_text("utf-8")
    code = (SRC / "liv.js").read_text("utf-8")
    ages = code[code.index("  okAge = "): code.index("  okN = ")].strip().rstrip(",")
    who = re.search(r"okWho = (.+?),\n", code)[1]
    assert _run(f"const {ages}; console.log(JSON.stringify([17, 34, 35, 51, 66, 67, 90].map((a) => {who})));") == ["17–34 år", "17–34 år", "35–66 år", "35–66 år", "35–66 år", "67 år og eldre", "67 år og eldre"]
    assert '["median inntekt, " + okWho, ' in code and '["gjeld i snitt, " + okWho, ' in code
    assert 'FP.advice ? el("p", { class: "tip" }, FP.advice)' in (SRC / "liv-full.js").read_text("utf-8") and 'advice: "Snakk med tingretten før dere velger på ordentlig."' in (SRC / "liv-dod.js").read_text("utf-8")


def test_a_page_that_does_not_open_the_service_for_the_reader_is_not_called_the_real_one():
    """QA on #1428 opened all 188 addresses: one was a court's report for 2024, one went straight to a login, and one was written for schools."""
    code = _part("liv-byrde.js", "const NOTREAL = ", "/* `all` in a prototype")
    no = ["https://www.statsforvalteren.no/nb/agder/privatperson/skolemiljo", "https://www.domstol.no/no/domstoler/tingrett/romerike-og-glamdal-tingrett/arsrapport/tidligere-arsrapporter/arsrapport-2024/saksavvikling-2024/skifte",
          "https://tjenester.helsenorge.no/kontaktinformasjon", "https://lanekassen.no/nb-NO/laresteder/veiledning/veilede-om-borteboerstipend", "https://info.altinn.no/skjemaoversikt/statsforvalteren/klage-pa-helsehjelp",
          "https://www.skatteetaten.no/kontakt/kontor/andre-kontorer/sekretariatet-for-skatteklagenemnda"]
    yes = ["https://www.statsforvalteren.no/nb/skolemiljo", "https://www.domstol.no/no/dodsfall-arv-og-skifte/forskjellige-former-for-skifte", "https://www.helsenorge.no/refusjon-og-stotteordninger/", "https://lanekassen.no/nb-NO/stipend-og-lan/sykdom",
           "https://www.altinn.no/", "https://www.skatteetaten.no/person/"]
    got = _run("const U = " + json.dumps([*no, *yes]) + """, RG = { slug: new Map(U.map((u, i) => [u, i])) }, WD = { tj: U.map((u) => ({ src: [["x", u, "own_page"]] })) };
""" + code + """
WD.tj.push({ src: [["x", U[1], "own_page"], ["x", U[7], "own_page"]] }); RG.slug.set("two", U.length);
console.log(JSON.stringify([...U, "two"].map(realOf)));""")
    assert got == [None] * len(no) + yes + [yes[1]], "the next address is used when a service has one that opens it"


def test_what_takes_time_is_unknown_without_the_register():
    code = _part("liv-byrde.js", "const /* The middle time", "  asks = ") + _part("liv-byrde.js", "  hm = ", "  HOWB =").rstrip().rstrip(",") + ";"
    assert _run("const nf = String, SIX = {};" + code + "console.log(JSON.stringify([formMin(), hm(3)]));") == [None, "ukjent"]
    assert _run("const nf = String, SIX = {skjema: [[0, 0, 0, 0, 25]]};" + code + "console.log(JSON.stringify([formMin(), hm(3)]));") == [25, "1 t 15 min"]


def test_the_burden_is_ranked_and_said_to_be_ais_counting():
    """The owner on 28 and 29 December 2026: the life events are ranked by what they ask of people, and it goes on the page as it is."""
    code = (SRC / "borger.js").read_text("utf-8")
    assert "sort: 7," in code and "KIs telling av hva tjenestene ber om, på det meste" in code and "slik KI teller" in code


def test_a_prototype_of_an_event_is_found_by_its_place_and_not_by_its_name():
    """QA on #1294: the solutions know an event by a slug, and it was read as a number. Every picture of the journey on Tvillingen stopped at it."""
    code = _part("reise.js", "function nodeId(r) {", "\n}\n") + "\n}\n"
    assert _run('const LIV = [{ at: "foedsel" }, { at: "doedsfall" }], RG = {};' + code
                + 'console.log(JSON.stringify(["doedsfall", "finnes-ikke"].map((v) => nodeId({ sol: { ref: "liv", v } }))));') == ["w1", None]


def test_the_front_reads_nothing_that_only_the_journey_has():
    """QA on #1294: the timeline asked for a name that came with the journey, and Livsreisen could not be chosen. A name of the later part may stand in the front only here."""
    front, later = served(SRC.parent)
    code = next(text for name, text in later.items() if name.endswith(".js"))
    bare = lambda text: re.sub(r'"(?:[^"\\\n]|\\.)*"', '""', re.sub(r"/\*.*?\*/|(?<![:\"'\w])//[^\n]*", "", text, flags=re.S))  # noqa: E731
    names = set(re.findall(r"^(?:let|const) (\w+)", bare(code), re.M))
    front = bare(front)
    used = {n for n in names if re.search(rf"(?<![\w.$]){n}(?![\w$:])", front) and not re.search(rf"(?:const|let|function|,)\s+{n}\s*[=(,;]", front)}
    assert used <= {"LIFE", "LIV", "PERS", "RV", "graph", "isLkv", "lkSide", "lkWin", "small", "SEG", "phasesOf"}, "each of these is read behind JOURNEY, or from code that the journey itself calls"
    assert re.search(r"^let RP = null;", (SRC / "senere.js").read_text("utf-8"), re.M)


def test_there_is_no_way_to_a_journey_that_has_no_data():
    lines = (SRC / "senere.js").read_text("utf-8")
    code = lines[lines.index("const hasJourney"): lines.index("const isJourney")]
    ask = lambda evf, missing: _run(f"const EVF = {evf}, ABOUT = {{ missing: {missing} }};" + code + "console.log(JSON.stringify(hasJourney()));")  # noqa: E731
    assert [ask("{}", "[]"), ask("null", "[]"), ask("{}", '[{ file: "life.json" }]')] == [True, False, False]
    assert "for (const u of hasJourney() ? U : [])" in (SRC / "flere-bilder.js").read_text("utf-8") and "if (!hasJourney())" in (SRC / "om.js").read_text("utf-8")
    assert 'if (!LIFE) throw new Error("life.json");' in lines, "and when the file does not come after all, the page says so"


def test_who_chose_each_event_stands_on_its_card_and_in_the_picture_on_every_screen():
    rooms, style = (SRC / "reise-rom.js").read_text("utf-8"), (SRC / "stil-reise.css").read_text("utf-8")
    assert '.d ? "Digdir" : "KI")' in rooms and 'class: "by"' in rooms
    assert "og de er ikke validert" in rooms and "(tight ? [WHOSE()] : L)" in rooms and "#reise:not(.whose) #rsay {" in style
    assert "nf(LIV.filter((e) => e.d).length)" in rooms, "how many Digdir has comes from the data"


def test_a_death_is_worked_out_from_the_words_of_the_inheritance_act():
    code = (SRC / "liv-dod.js").read_text("utf-8")
    program = _part("liv-full.js", "const ruleOf", "const FULL") + 'const FTRL = "f";' + code[code.index("const ARV"): code.index("FULL.dod =")] + """
const at = (o) => Object.fromEntries(dodRules({...DOD0, ...o}).map((r) => [r.id, r.fit]));
console.log(JSON.stringify([at({}), at({way: "selv", debt: false}), at({way: "uskifte", step: true}), at({way: "uskifte", step: true, okay: false}), at({who: "barn", way: "selv"}), at({way: "selv", day: 62}),
  at({way: "selv", dec: {attest: "innvilget"}}), at({young: true, kids: 1}), at({young: true}), dodDays({...DOD0, day: 2}).map((d) => d[4]), dodDays({...DOD0, day: 20, way: "selv", debt: false}).map((d) => d[4])]));"""
    first, alone, asked, refused, child, late, given, young, unsure, early, later = _run(program)
    assert {first[k] for k in ("attest", "uskifte", "retten", "proklama")} == {"vurder"}, "nothing is chosen for the family"
    assert alone["attest"] == alone["proklama"] == "ja" and alone["uskifte"] == alone["retten"] == "nei"
    assert asked["uskifte"] == "vurder" and refused["uskifte"] == "nei", "the children of the one who died must agree (section 15)"
    assert child["uskifte"] == child["omstill"] == "nei" and child["skatt"] == "vurder" and alone["skatt"] == "ja", "a spouse may look for 60 days without a paper (section 92)"
    assert late["attest"] == "vurder" and alone["bolig"] == "vurder" and given["bolig"] == "ja", "the home waits for the court's paper"
    assert young["omstill"] == young["barn"] == "ja" and unsure["omstill"] == "vurder" and first["omstill"] == "nei"
    assert early == ["12", "12", "22-13", "117"] and later == ["12", "22-13", "117", "102"]


def test_a_death_names_every_time_limit_and_that_uskifte_takes_over_the_debts():
    """Issue 1390: gravplassloven § 12, folketrygdloven § 22-13 and arveloven §§ 18, 20 and 35, read in Lovdata's open pack."""
    code = (SRC / "liv-dod.js").read_text("utf-8")
    program = _part("liv-full.js", "const ruleOf", "const FULL") + 'const FTRL = "f";' + code[code.index("const ARV"): code.index("FULL.dod =")] + """
const by = (o) => Object.fromEntries(dodRules({...DOD0, ...o}).map((r) => [r.id, r]));
console.log(JSON.stringify([dodDays({...DOD0, day: 2}), dodDays({...DOD0, day: 14, way: "uskifte", debt: false}), dodDays({...DOD0, day: 200}),
  by({way: "uskifte", debt: false}), by({who: "samboer", way: "uskifte", debt: false}), by({way: "uskifte", debt: true}), by({way: "retten", debt: false})]));"""
    early, fortnight, half, kept, cohab, known, court = _run(program)
    burial, urn, aid = early[0], early[1], early[2]
    assert burial[0] == "Begravelse eller kremasjon" and (burial[3], burial[4], burial[6]) == ("l1996-06-07-32", "12", "10") and "10 virkedager" in burial[2]
    assert urn[4] == "12" and "6 måneder" in urn[2] and (aid[3], aid[4]) == ("f", "22-13") and "gravferdsstønad" in aid[0]
    assert fortnight[0][2] == "Fristen er i disse dager", "ten working days have run out or nearly so at day 14"
    assert [d[4] for d in fortnight][-1] == "102", "the creditors' six weeks hold for uskifte too"
    assert [d[4] for d in half] == ["117"], "the six months are over"
    assert kept["proklama"]["fit"] == "ja" and kept["proklama"]["cond"][0]["p"] == "20" and cohab["proklama"]["cond"][0]["p"] == "35"
    assert known["proklama"]["fit"] == "nei" and court["proklama"]["fit"] == "nei"
    debt = [c for c in kept["uskifte"]["cond"] if "gjelden" in c["w"]]
    assert debt and debt[0]["p"] == "20" and debt[0]["ok"] is True
    assert [c["p"] for c in cohab["uskifte"]["cond"] if "gjelden" in c["w"]] == ["35"]
    assert any(c["p"] == "18" and c["ok"] is None for c in kept["uskifte"]["cond"]), "one's own debts can take the right away; a person must judge it"
    assert kept["uskifte"]["gives"] == "Du beholder felleseiet, og deler senere"
    page = code[code.index("FULL.dod ="):]
    assert "Vi passer på dagene" not in page and "Begravelsen har en frist. Resten kan vente litt." in page
    assert 's.way === "selv" || s.way === "uskifte"\n        ? pick(\n            "Vet dere hvor stor gjelden er?"' in page, "the debt is asked about for uskifte too"


def test_aids_follow_the_ages_the_law_sets():
    code = (SRC / "liv-hjelp.js").read_text("utf-8")
    program = _part("liv-full.js", "const ruleOf", "const FULL") + 'const FTRL = "f", HOL = "h", PBRL = "p";' + code[code.index("const HMF"): code.index("FULL.hjelpem =")] + """
const at = (o) => Object.fromEntries(hjelpRules({...HJM0, sent: true, ...o}).map((r) => [r.id, [r.fit, r.gives, r.cond.map((c) => c.p)]]));
console.log(JSON.stringify([at({}), at({want: ["ass"], hours: 32}), at({want: ["ass"], hours: 27}), at({want: ["ass"], hours: 20}), at({want: ["ass"], hours: 40, age: 68}), at({want: ["ass"], hours: 40, age: 68, had: true}),
  at({want: ["akt"], age: 20}), at({want: ["akt"], age: 30}), at({cost: ["reise"], age: 71}), at({cost: ["reise", "slit"], age: 71}), at({last: false}), at({want: ["hore"], hear: true, sent: false})]));"""
    plain, full, some, few, old, kept, youth, grown, trip, more, short, unseen = _run(program)
    assert [x["bpa"][0] for x in (full, some, few, old, kept)] == ["ja", "vurder", "nei", "nei", "ja"], "67 is the limit, but what one has is kept"
    assert "3" not in youth["akt"][2] and grown["akt"][0] == "vurder" and "10 prosent" in grown["akt"][1] and "10 prosent" not in youth["akt"][1]
    assert trip["grunn"][0] == "nei" and more["grunn"][0] == "vurder" and short["reise"][0] == short["stol"][0] == "nei"
    assert plain["stol"][0] == "vurder" and unseen["hore"][0] == "vurder", "what must be judged is never said to be met"


def test_every_full_prototype_says_what_it_is_and_uses_services_that_are_on_the_list():
    slugs = _run(_events() + "\nconsole.log(JSON.stringify(Object.keys(ASKS)));")
    for name in ("liv-sykt.js", "liv-dod.js", "liv-hjelp.js"):
        code = (SRC / name).read_text("utf-8")
        assert "KI har laget prototypen" in code and "ingenting blir sendt eller lagret" in code and "localStorage" not in code, name
        used = set(re.findall(r'ruleOf\(\s*"\w+",\s*"([\w-]+)"', code)) | set(re.findall(r'\bR\(\s*"\w+",\s*"([\w-]+)"', code))
        assert len(used) >= 12 and used <= set(slugs), (name, used - set(slugs))
    assert "kib(FP.how, LDAY, undefined, MADEUP)" in (SRC / "liv-full.js").read_text("utf-8")


def test_two_who_ask_for_the_graph_at_once_wait_for_the_same_one():
    """The first picture of the journey asked twice, and the second went on before the people were read: Livsreisen on Lovverk had no events on its banks."""
    code = _part("reise.js", "let GRAPH = null;", "async function makeGraph()")
    assert _run("let made = 0, fail = true; const makeGraph = async () => { made++; await 0; if (fail) throw 1; return made; };" + code + """
(async () => { const first = await graph().catch(() => "failed"); fail = false; const both = await Promise.all([graph(), graph()]); console.log(JSON.stringify([first, both, await graph()])); })();""") == ["failed", [2, 2], 2]


def test_there_are_two_ways_into_the_house():
    """The owner, 29 December 2026: a press on the building opens the Constitution, and a press on one of the people leads in as that person, with what is around them."""
    house, room, river, life = ((SRC / f).read_text("utf-8") for f in ("reise-hus.js", "reise-rom.js", "liv-elv.js", "liv.js"))
    assert 'startsWith("1814-05-17")' in house and 'onclick: () => ride("d" + CONST())' in room
    assert "Gå inn i Stortinget. Grunnloven åpnes" in room and 'RV.style !== "rom" || CONST() < 0' in room, "no button to a law the build does not have"
    assert 'title: "Et tenkt menneske: " + n + ", " + a + " år. Gå inn her"' in river and 'onclick: () => ride("q" + k)' in river
    assert '"aria-label": "Et tenkt menneske: " + n + ", " + a + " år. Gå inn her"' in river, "where the group is narrow, only a letter is seen"
    # one person for each part of life, in the same order as the groups they stand in front of
    ages = [int(a) for a in re.findall(r'^    \["[A-Z][a-z]+", (\d+), "', life[life.index("const PERS = ["):], re.M)]
    segs = re.search(r"SEG = \[(.*?)\n  ?\]", "".join((SRC / f).read_text("utf-8") for f in ("reise-folk.js", "senere.js", "folk.js", "reise.js")), re.S)[1]
    parts = [(int(a), int(b)) for a, b in re.findall(r'", (\d+), (\d+), ', segs)]
    assert len(ages) == len(parts) == 7 and all(lo <= age <= hi for age, (lo, hi) in zip(ages, parts))


def test_what_is_around_a_person_is_said_as_what_may_come():
    life = (SRC / "liv.js").read_text("utf-8")
    here = life[life.index('  if (id[0] === "q") {'):life.index('  if (id[0] === "g") {')]
    assert '"kan komme de neste årene"' in here and '"snart"' not in here
    for kind in ('add("s" + s', 'add("d" + d', 'add("n" + j', 'add("g" + k'):
        assert kind in here


def test_a_law_with_a_section_without_words_can_be_read_in_full():
    """662 of the texts have one: the whole law gave way at it."""
    code = (SRC / "reise.js").read_text("utf-8")
    assert 'prose = (t, s) => (t || "").split(' in code and 'const L = (t || "").split(' in code


def test_local_regulations_are_not_called_services_and_what_is_under_a_law_is_not_called_rules():
    code = (SRC / "reise.js").read_text("utf-8")
    assert code.count('"lokale forskrifter bygger på den"') == 2 and '"lokale forskrifter bygger på loven"' not in code, "a regulation has them too"
    assert "tjenester bygger på" not in code and '["dokumenter under",' in code and '"regler under"' not in code


def test_a_change_without_a_day_says_so():
    code = "const num = Number, say = (d) => 'dag ' + d;" + _part("reise.js", "const firstDay", "async function tell(")
    assert _run(code + "console.log(JSON.stringify([[[null]], [[null], ['20280101'], ['20270101']]].map(firstDay)));") == ["Dagen er ikke fastsatt.", "Den første fra dag 20270101."]


def test_the_first_press_on_a_step_opens_the_one_it_names():
    code = "let went = []; const setLev = (i) => went.push(['step', i]), ride = (...a) => went.push([a[0], a[3]]), RV = {id: null, hot: 0, nb: [{id: 'd1'}]};" + _part("reise-rom.js", "const levGo", "/* One step in")
    assert _run(code + "[1, 3, 4, 0].forEach(levGo); RV.id = 'd1'; levGo(3); console.log(JSON.stringify(went));") == [["d1", 1], ["d1", 3], ["d1", 4], ["step", 0], ["step", 3]]
    assert "onclick: () => levGo(i)" in (SRC / "reise-rom.js").read_text("utf-8")


def test_a_body_that_needs_no_statement_waits_for_the_hospital_until_one_says_yes():
    """Both sides of the prototype say the same. A yes is asked for first when there is a button for it."""
    code = "const FP = {unasked: ['Reise']}, FS = {dec: {}};" + _part("liv-full.js", "const fullSet", "  SWORD = ").rstrip().rstrip(",") + """;
const at = (sent, yes, body) => { Object.assign(FS, {sent, share: {Nav: yes, Reise: yes}}); return [fullStat({id: 'x', fit: 'ja', body}), fullHas(body)]; };
console.log(JSON.stringify([at(false, false, 'Reise'), at(false, true, 'Reise'), at(true, false, 'Reise'), at(false, true, 'Nav'), at(true, true, 'Nav')]));"""
    assert _run(code) == [["lege", False], ["ja", True], ["dele", False], ["lege", False], ["ja", True]]
    full = (SRC / "liv-full.js").read_text("utf-8")
    assert full.count("fullHas(k) ?") == 2 and '" trakk tilbake vedtaket: "' in full, "and a decision that is taken back is not logged as a new one"


def test_an_event_has_every_body_that_gives_its_services_and_says_where_the_appeal_is_not_known():
    """A service may name its body in another way than the list of bodies does. What is not known of one service is never covered by what is known of another."""
    code = """const asShown = (t) => t, times = (n, a, b) => n + ' ' + (n === 1 ? a : b), ORG = {o: [['Nav'], ['Helsedirektoratet'], ['Departementet']], s: [[[0, 'u']], [[2, 'a'], [1, 'u']]]}, orgAt = (n) => ORG.o.findIndex((o) => o[0] === n);
const RG = {slug: new Map([['a', 0], ['b', 1]]), err: new Map()}, LIV = [{s: ['a', 'b']}], docOf = () => null, surf = () => ({rows: [{base: []}, {base: []}]});
const WD = {tj: [{law: [], ro: {u: ['Nav'], kn: ['Statsforvalteren']}}, {law: [], ro: {u: ['Helsenorge (Helsedirektoratet)'], kn: ['Vet ikke']}}]};
""" + _part("liv.js", "const EVB", "  /* From one body to the next").rstrip().rstrip(",") + ";\nconst f = evFlow(0);\nconsole.log(JSON.stringify([[...orgsOf(f)].map(([o, K]) => [o, [...K]]), klSay(f), appealOf(1)]));"
    assert _run(code) == [[[0, [0]], [1, [1]]], "Statsforvalteren. Vi har ikke funnet hvem det er for 1 av 2 tjenester.", []]
    assert 'appealOf(RG.slug.get(s)).join(", ") || "Vet ikke"' in (SRC / "liv-proto.js").read_text("utf-8")


def test_a_paragraph_opens_over_the_prototype_and_no_answer_is_lost():
    """Issue #1398: a press on a section shut the prototype, and all that was answered was gone."""
    if not shutil.which("node"):
        pytest.skip("no node")
    full, steps, short = ((SRC / name).read_text("utf-8") for name in ("liv-full.js", "liv-byrde.js", "liv-proto.js"))
    to_law = full[full.index("async function toLaw("): full.index("const parB = ")]
    chain = steps[steps.index("const chainB = "): steps.index("const burdenFacts = ")]
    done = run_node("""const said = [], PRO = { i: 2, step: 3, ans: [1] }, LIV = [{}, {}, { w: "Hendelsen" }, { w: "En annen" }];
const el = (t, a, ...k) => ({ t, a, k: k.flat() }), fixAt = () => ["Forslag"], docOf = (l) => (l === "lov/ukjent" ? null : 7), readLaw = async () => ({ s: [["9-9", "", "", "a"], ["9-10", "", "", "b"]] }),
  secAt = (i, p) => ["9-9", "9-10"].indexOf(p), bigWin = (x) => said.push(["window", x]), ride = (id) => said.push(["ride", id]), protoOpen = (i) => said.push(["open", i]), protoShut = () => { said.push(["shut"]); PRO.i = null; };
""" + to_law + chain + """
(async () => {
  await toLaw("lov/1997-02-28-19", "9-10"); await toLaw("lov/1997-02-28-19", "99"); await toLaw("lov/ukjent", "1");
  const press = (i, n) => { const s = said.length; chainB(i, "w").k[n].a.onclick(); return said.slice(s); };
  const law = said.slice(), own = press(2, 2), other = press(3, 2), out = press(2, 0), again = press(2, 0);
  console.log(JSON.stringify([law, own, other, out, again]));
})();""", timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    law, own, other, out, again = json.loads(done.stdout)
    assert law == [["window", {"t": "law", "k": "lov/1997-02-28-19", "at": "b"}], ["window", {"t": "law", "k": "lov/1997-02-28-19"}]], "over the prototype, at the section, and nothing is shut"
    assert own == [] and other == [["open", 3]], "the stone one stands on does not start the prototype again"
    assert out == [["shut"], ["ride", "h2"]] and again == [["ride", "h2"]]
    assert "bigWin({ t: \"svc\", k: RG.slug.get(s) })" in short and "protoShut(), ride(" not in short, "a service opens in the window too"
    frame = (SRC / "vindu-ramme.js").read_text("utf-8")
    assert 'if ($("rpro")?.hidden === false) protoShut();' in frame[frame.index("function toSurf("):], "whoever goes on to another surface leaves the prototype"
    law = (SRC / "vindu-innhold.js").read_text("utf-8")
    assert law.index("e.style.scrollMarginTop = ") < law.index("e.scrollIntoView({ block"), "the heading is not left behind the search"


def test_every_count_of_an_event_says_what_is_counted_in_which_year_and_table():
    """Issue #1394: the build held it for each event, and the page threw it away. A divorce is no person, and a later year on the timeline is not the year of the count."""
    source = [55401, "barn født", "2025", "SSB, tabell 06913", "https://data.ssb.no/api/pxwebapi/v2/tables/06913/data", 1]
    data = _part("liv-data.js", "function readEvents(F) {", "\n}\n") + "\n}\n"
    code = _part("liv.js", "  USEW = {", "  inTime = ").strip().rstrip(",")
    say = _part("liv.js", "const cntSay = (e) => {", "const cntRow = ")
    got = _run("""const LIV = [], LORD = [], KNOWN = {}, ASKS = {}, HOW1 = {}, MOST = new Set(), FIX = {}, EVD = { foedsel: ["fodt", { n: "fodt" }], skolestart: ["skole", { use: "school" }], annet: ["annet", {}] };
const asShown = (t) => t, nf = String, el = (t, a, ...k) => k.flat().filter((x) => x != null), out = (u, w) => [u, w];
const FOLK = { s: [{ id: "school", links: [["SSB, tabell 12367", "x"], ["SSB, tabell 11980", "https://www.ssb.no/statbank/table/11980"]] }] };
const useV = (e) => (e.use ? FOLK.s.find((v) => v.id === e.use) : null), evN = (e) => (e.id === "fodt" ? 55401 : e.id === "skole" ? 60000 : null);
""" + data + "const " + code + ";\n" + say + """
const e = (id, n) => ({ id, w: id, k: id, a: 1, b: [], q: "", d: null, n, s: [], p: [{ w: "", t: "", q: [] }] });
readEvents({ e: [e("foedsel", """ + json.dumps(source) + """), e("skolestart", null), e("annet", null)] });
console.log(JSON.stringify(LIV.map((x) => [x.n || null, cntOf(x), cntWords(x), cntSay(x)?.flat()])));""")
    page = "https://www.ssb.no/statbank/table/"
    assert got[0] == ["fodt", ["barn født", "2025", "SSB, tabell 06913", page + "06913"], "barn født, 2025", ["55401 barn født, 2025. ", page + "06913", "SSB, tabell 06913"]], "the count's own source, and the page a person can read"
    assert got[1][1] == ["elever i grunnskolen, det største årskullet", None, "SSB, tabell 11980", page + "11980"] and "Året står ikke i dataene våre" in got[1][3][0], "no year is made up"
    assert got[2][1:] == [None, "", None]
    built = {e["id"]: e["n"] for e in _run(_events() + "\nconsole.log(JSON.stringify(LIV.map((e) => ({ id: e.id, n: e.cnt }))));")}
    assert len(built) == 40 and "cnt" in data


def test_no_count_of_events_is_called_people_and_the_table_says_it_does_not_follow_the_timeline():
    code = {name: (SRC / name).read_text("utf-8") for name in ("borger.js", "forbedring.js", "forbedring-sak.js", "liv.js")}
    assert not re.search(r"[Mm]ennesker i året|mennesker_i_aaret", code["forbedring.js"] + code["forbedring-sak.js"])
    assert 'h: "Antall i året"' in code["forbedring.js"] and code["forbedring.js"].count("cntWords(LIV[r.liv0])") == 2 and "cntOf(LIV[r.liv0])[0]" in code["forbedring.js"]
    assert "SSBOF" not in code["forbedring-sak.js"], "one list of tables, the build's: the page's own had another table for home sales"
    assert "også når tidslinjen står på et senere år" in code["borger.js"] and "Følger ikke tidslinjen." in code["borger.js"]
    card = code["liv.js"][code["liv.js"].index("function tellLiv("):]
    assert card.count("cntRow(e)") == 3 and '["Hvor mange", cntSay(r.e)]' in code["borger.js"], "on the card at each level, and in the window"


def test_what_grows_most_says_who_is_counted_and_not_the_verb_of_the_event():
    """Issue #1394: «+88 % flytter på sykehjem» was said of those who live there. Nobody has counted how many move in."""
    kpi = _part("borger.js", "              (distOf(G.e) ?", '              null,\n              "guide"')
    say = lambda dist, use: _run('const low = (w) => w[0].toLowerCase() + w.slice(1), inTime = () => 2056, USEW = { nursing_home: "på sykehjem" }, distOf = (e) => e.dist, useV = (e) => ({ id: e.use }),\n'  # noqa: E731
                                 f'G = {{ name: "Flytter på sykehjem", e: {{ dist: {dist}, use: "{use}" }} }};\nconsole.log(JSON.stringify({kpi.strip().rstrip(",")}));')
    assert say("null", "nursing_home") == "flere på sykehjem i 2056, hvis det er like vanlig på hver alder som i dag. Det vokser mest"
    assert say("[]", "x").startswith("flytter på sykehjem, fram til 2056, hvis")


def test_the_way_to_the_real_service_stands_in_the_window_and_at_the_end_of_a_prototype():
    """Issue #1397: the main button of nine events opened SSB's article, and nothing pointed to where one applies."""
    steps, full, short, table = ((SRC / name).read_text("utf-8") for name in ("liv-byrde.js", "liv-full.js", "liv-proto.js", "borger.js"))
    code = _part("liv-byrde.js", "const NOTREAL = ", "const burdenFacts = ")
    got = _run("""const el = (t, a, ...k) => ({ t, k: k.flat(3).filter((x) => x != null) }), out = (u, w) => [w, u], nf = String, hostOf = (s) => (s === "stat-dagpenger" ? "Nav" : "");
const names = ["Dagpenger", "Meldekort", "Separasjon", "Skjema", "Sosialhjelp", "Kurs", "A", "B", "C", "D"], slugs = ["stat-dagpenger", "stat-meldekort", "stat-separasjon", "stat-skjema", "sosialhjelp", "kurs", "stat-a", "stat-b", "stat-c", "stat-d"];
const own = (u) => ({ src: [["x", u, "own_page"]] }), nav = (p) => own("https://www.nav.no/" + p);
const DATA = { services: names.map((n) => [n]) }, RG = { slug: new Map(slugs.map((s, i) => [s, i])) }, WD = { tj: [
  { src: [["x", "https://example.org/katalog", "catalogue_service"], ["x", "https://www.nav.no/dagpenger", "own_page"]] }, nav("send-meldekort"), own("https://www.statsforvalteren.no/nb/agder/separasjon"),
  { src: [["x", "https://example.org/skjema", "form"]] }, { src: [["x", "https://example.org/liste", "regelide_kommune"]] }, { src: [] }, nav("a"), nav("b"), nav("c"), nav("d")] };
const LIV = [{ s: ["stat-meldekort", "stat-separasjon", "stat-skjema", "sosialhjelp", "kurs", "stat-a", "stat-b", "stat-c", "stat-d", "stat-dagpenger"], us: ["stat-dagpenger"] }, { s: ["stat-skjema"], us: [] }];
""" + code + """
const flat = (n) => (n && n.k ? n.k.map(flat).flat() : [n]).filter((x) => x !== " " && x !== "");
console.log(JSON.stringify([slugs.map(realOf), flat(realNow(0)), flat(realNow(0, 1)), realNow(1), realBox(1), realBox(0)[0].k]));""")
    page = "https://www.nav.no/"
    assert got[0] == [page + "dagpenger", page + "send-meldekort", None, None, None, None, page + "a", page + "b", page + "c", page + "d"], "only a body's own page, and not one county's"
    assert got[1][:3] == ["Dagpenger", page + "dagpenger", "Nav"], "what most people use stands first"
    assert "Og 1 til under «Tjenester man møter»." in got[1] and got[1][-3:] == ["Hos kommunen din:", "Sosialhjelp", "Kurs"]
    assert page + "d" in got[2] and not [x for x in got[2] if str(x).startswith("Og ")], "a prototype has no list to lead on to, so it shows them all"
    assert got[3] is None and got[4] == [] and got[5] == ["Er dette deg nå? Gå til de ekte tjenestene"]
    assert "[REALH, realNow(r.liv)]" in table and "...realBox(i)" in short and "...realBox(PRO.i)" in full and "realOf(r.slug) ?" in full
    assert "links: [null, null]" in table and 'out(NEGU, "SSB om hvor mange, "' in table and "NEGU : null" not in table, "SSB's article is a source, and no main button"
    assert "const REALH" in steps



def test_every_event_has_the_way_into_its_prototype_and_every_card_a_way_out():
    """The owner, 31 December 2026: the button for the prototype stood on some cards only, and nothing said how one gets out of an event."""
    life, steps, rooms = ((SRC / name).read_text("utf-8") for name in ("liv.js", "liv-byrde.js", "reise-rom.js"))
    event = life[life.index("function tellLiv("): life.index("const [name, a, txt] = PERS[n]")]
    cards = event.split("return [")[2:]  # the first is what is said when the figures did not come
    assert len(cards) == 3 and all(c.count("protoBtn(n)") == 1 for c in cards), "at each of the three steps of the wheel"
    assert all(c.index("protoBtn(n)") < c.index(first) for c, first in zip(cards, ("need,", "need,", "burdenFacts(n)"))), "before what must be scrolled to"
    fix = steps[steps.index("function tellFix("): steps.index("function fixTies(")]
    assert fix.count("protoBtn(i),") == 2 and "? protoBtn" not in fix
    head = rooms[rooms.index("function rcardNow("): rooms.index("const box = ", rooms.index("function rcardNow("))]
    assert 'class: "rshut", onclick: shutCard }, "Lukk")' in head
    program = """const said = [], RV = { id: "h3", trail: ["h1", "d2"] }, outside = () => { said.push("outside"); RV.id = null; }, R0 = () => ({ focus: () => said.push("focus") }), RKEY = {};
""" + _part("reise-rom.js", "const shutCard = ", "const goBack = ") + """
const press = (e) => { """ + _part("reise-rom.js", 'const f = e.key === "Escape"', "e.preventDefault();") + """ f(); };
press({ key: "Escape" }); press({ key: "Escape" });
console.log(JSON.stringify(said));"""
    assert _run(program) == ["outside", "focus"], "Escape closes the card, and is left to the page when no card is open"
