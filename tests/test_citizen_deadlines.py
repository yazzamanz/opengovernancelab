"""The citizen's workbench: the last day to complain (issue #994) and the services with rules of their own (issue #995).
The page's own code is run in node, with the law's sentences given here. Nothing is fetched."""

from __future__ import annotations

import datetime
import json
import os
import re
import tarfile
from pathlib import Path

import pytest

from ogl_ontology.services.fees import deadline

from node_script import run_node
from test_portal_reader import NODE, ROOT

pytestmark = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's code")
SRC = ROOT / "site/portal/src"
PAGE = (SRC / "workbench_citizen.js").read_text("utf-8")
CHOICE = re.search(r"const CITIZEN_ELSEWHERE = .+?const citizenDraftLink = [^\n]+\n", (SRC / "services.js").read_text("utf-8"), re.S).group(0)   # which services the workbench has a draft for
FOLKETRYGDLOVEN, AMENDING_ACT = "1997-02-28-19", "nl/nl-20250620-038.xml"
WAYS = re.search(r"const workbenchWays = .+?\n}\)\(\);\n", (SRC / "workbench_ways.js").read_text("utf-8"), re.S).group(0)
QUOTED = re.search(r"async function quotedRule.+?\n}\n", (SRC / "workbench_ways.js").read_text("utf-8"), re.S).group(0)
HEALTH, SOCIAL, CHILD = "law:1999-07-02-63", "law:2009-12-18-131", "law:2021-06-18-97"
NATIONAL, CHILD_BENEFIT, SHORT_STAY = "law:1997-02-28-19", "law:2002-03-08-4", "law:2005-04-29-21"
STUBS = """const day = w => { const [y, m, d] = w.split("-").map(Number); return d + "." + m + "." + y; }, number = String, docName = (t, s) => s || t, sectionHead = n => "§ " + n, andList = w => w.length < 2 ? w.join("") : w.slice(0, -1).join(", ") + " og " + w[w.length - 1], sectionReport = { filled: t => !!String(t || "").trim() };
const enc = encodeURIComponent; var lowerFirst = t => t, tag = t => t, short = t => t;
"""


def run(then: str, rights: list[str | tuple[str, str]] = (), service: bool | str = True):
    """What `then` gives, with `L` the page's letter, `m` a matter resting on `rights`, and `s(got, law)` what the reader has filled in."""
    shared = WAYS + re.search(r"const workbench = .+?\n}\)\(\);\n", (SRC / "workbench.js").read_text("utf-8"), re.S).group(0)
    script = STUBS + shared + QUOTED + CHOICE + PAGE + f"""
      const L = citizenLetter, rules = Object.fromEntries(Object.entries(L.RULES).map(([k, all]) => [k, all.map(([id, words, lead]) => ({{ label: "Fakta", text: lead + "«" + [words].flat()[0] + "»", refs: [{{ publisher: "Lovdata", title: id, url: "https://lovdata.no/" + id, date: "24.12.2026" }}] }}))]));
      const m = {{ service: {json.dumps({"label": "Prøvetjeneste", "id": f"service_type:{service}"} if service else None)}, limits: L.limitsFor({json.dumps([dict(zip(("document_id", "section_number"), (r, "2-1") if isinstance(r, str) else r)) for r in rights])}), rules, texts: [], right: null }};
      const s = (got, law = "") => ({{ ...L.empty(), stand: "no", choice: "complain", what: "Prøvesak", got, law }});
      (async () => console.log(JSON.stringify(await ({then}))))();"""
    done = run_node(script)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


@pytest.mark.parametrize(("got", "weeks", "last"), [
    ("2026-12-03", 3, "2026-12-24"),   # a Thursday: the eve is a working day
    ("2026-12-04", 3, "2026-12-28"),   # Christmas Day, 26 December and a Sunday
    ("2026-12-05", 3, "2026-12-28"),
    ("2026-12-10", 3, "2026-12-31"),   # New Year's Eve is a working day
    ("2026-12-11", 3, "2027-01-04"),   # New Year's Day is a Friday, and a weekend follows
    ("2026-12-12", 3, "2027-01-04"),
    ("2026-11-27", 4, "2026-12-28"),
    ("2026-12-03", 4, "2026-12-31"),
    ("2026-12-04", 4, "2027-01-04"),
    ("2027-03-04", 3, "2027-03-30"),   # Maundy Thursday to Easter Monday
    ("2027-04-10", 3, "2027-05-03"),   # 1 May, a Saturday
    ("2027-04-15", 3, "2027-05-07"),   # Ascension Day
    ("2027-04-24", 3, "2027-05-18"),   # a Saturday, then Whit Sunday, and Whit Monday that is 17 May
    ("2028-04-26", 3, "2028-05-18"),   # 17 May on a Wednesday
    ("2026-06-01", 3, "2026-06-22"),
    ("2026-11-30", 6, "2027-01-11"),   # dagpenger and the like (issue #1084)
    ("2026-11-20", 6, "2027-01-04"),   # New Year's Day, and a weekend follows
])
def test_a_time_limit_that_ends_on_a_day_off_runs_to_the_next_working_day(got: str, weeks: int, last: str):
    found = run(f"L.lastDay(m, s('{got}'), '{got}').days", [{3: SOCIAL, 4: HEALTH, 6: NATIONAL}[weeks]])
    assert [(d["weeks"], d["last"]) for d in found] == [(weeks, last)]


def test_every_day_of_twelve_years_is_moved_as_the_other_reader_of_the_same_rule_moves_it():
    days = [(datetime.date(2024, 1, 1) + datetime.timedelta(days=n)).isoformat() for n in range(12 * 365)]
    assert run(f"Array.from({{ length: {len(days)} }}, (_, n) => new Date(Date.UTC(2024, 0, 1 + n)).toISOString().slice(0, 10)).map(g => L.lastDay(m, s(g), g).days[0].last)", [SOCIAL]) == [deadline("complaint", d)["by"] for d in days]


def test_the_day_is_past_only_after_the_moved_day():
    assert run("['2026-12-27', '2026-12-28', '2026-12-29'].map(t => L.lastDay(m, s('2026-12-04'), t).state)", [SOCIAL]) == ["open", "open", "past"]
    assert run("[L.pastOf(m, s('2026-12-04'), L.lastDay(m, s('2026-12-04'), '2026-12-27')), L.pastOf(m, s('2026-12-03'), L.lastDay(m, s('2026-12-03'), '2026-12-27'))]", [SOCIAL]) == \
        ["", "Fristen vi har regnet ut, er gått ut. Spør den som traff vedtaket, om klagen likevel kan behandles."]


def test_a_moved_day_says_so_with_both_sections_and_a_day_that_is_not_moved_says_nothing_of_it():
    moved, plain, health = (run(f"L.limitOf(m, s('{got}'), '2026-12-27')", [law]) for got, law in (("2026-12-04", SOCIAL), ("2026-12-03", SOCIAL), ("2026-11-27", HEALTH)))
    assert moved["sums"][0]["text"] == "Fikk du vedtaket 4.12.2026, er siste dag 28.12.2026. Det er tre uker etter, flyttet fra fredag 25.12.2026 fordi fristen ikke kan ende på en lørdag, søndag eller helligdag."
    assert "§ 30 sier" in moved["moved"][0]["text"] and "§ 149 sier" in moved["moved"][1]["text"] and len(moved["moved"]) == 2 and len(moved["sums"][0]["refs"]) == 3
    assert plain["sums"][0]["text"] == "Fikk du vedtaket 3.12.2026, er siste dag 24.12.2026. Det er tre uker etter." and not plain["moved"] and len(plain["sums"][0]["refs"]) == 1
    assert "§ 7-7 sier" in health["moved"][2]["text"] and len(health["sums"][0]["refs"]) == 4   # why the rule holds for a health service too


def test_where_two_time_limits_are_possible_both_are_shown_until_the_reader_has_said_which():
    """24 days after the decision, three weeks have passed and four have not."""
    def said(law: str, today: str = "2026-12-27"):
        return run(f"[L.limitOf(m, s('2026-12-03', '{law}'), '{today}').sums.map(x => x.text), L.pastOf(m, s('2026-12-03', '{law}'), L.lastDay(m, s('2026-12-03', '{law}'), '{today}'))]", [SOCIAL, CHILD, HEALTH])
    sums, past = said("")
    assert len(sums) == 2 and "siste dag 31.12.2026" in sums[0] and "siste dag 24.12.2026" in sums[1]
    assert past == "Fristen på tre uker er gått ut. Gjelder vedtaket en helse- eller omsorgstjeneste, er fristen fire uker, og siste dag er 31.12.2026."
    assert said("health") == [["Fikk du vedtaket 3.12.2026, er siste dag 31.12.2026. Det er fire uker etter."], ""]
    sums, past = said("other")
    assert len(sums) == 1 and "24.12.2026" in sums[0] and past == "Fristen på tre uker er gått ut. Men helse- og omsorgstjenester har fire uker. Spør den som traff vedtaket, om klagen likevel kan behandles."
    assert said("", "2027-01-20")[1].startswith("Alle fristene er gått ut, også den på fire uker.")


def test_a_decision_on_dagpenger_has_six_weeks_and_is_not_told_as_too_late_after_three():
    """Folketrygdloven § 21-12 (issue #1084). Any other decision has three possible days, and the reader is asked which it is."""
    def said(law: str, today: str = "2026-12-28"):
        return run(f"[L.lastDay(m, s('2026-11-30', '{law}'), '{today}').state, L.limitOf(m, s('2026-11-30', '{law}'), '{today}').sums.map(x => x.text), L.pastOf(m, s('2026-11-30', '{law}'), L.lastDay(m, s('2026-11-30', '{law}'), '{today}'))]", service=False)
    assert said("nav") == ["open", ["Fikk du vedtaket 30.11.2026, er siste dag 11.1.2027. Det er seks uker etter."], ""]
    state, sums, past = said("", "2026-12-29")
    assert state == "part" and [x.split("siste dag ")[1].split(". ")[0] for x in sums] == ["28.12.2026", "11.1.2027", "21.12.2026"]
    assert past == "Fristen på tre og fire uker er gått ut. Gjelder vedtaket en ytelse etter folketrygdloven, barnetrygdloven eller loven om supplerende stønad, er fristen seks uker, og siste dag er 11.1.2027."
    assert said("other")[2].startswith("Fristen på tre uker er gått ut. Men helse- og omsorgstjenester har fire uker og ytelser etter folketrygdloven, barnetrygdloven og loven om supplerende stønad har seks uker. Noen lover har en annen frist.")
    assert said("nav", "2027-01-12")[2].startswith("Fristen vi har regnet ut, er gått ut.") and "også den på seks uker" in said("", "2027-01-12")[2]


def test_the_choice_with_three_weeks_does_not_name_nav_and_the_one_with_six_does_not_promise_it_for_all_of_nav():
    titles = run("Object.fromEntries(m.limits.map(l => [l.kind, l.title]))", service=False)
    assert "Nav" not in titles["other"] and "økonomisk sosialhjelp" in titles["other"] and "kontantstøtte" in titles["other"]
    assert titles["nav"].startswith("En ytelse etter folketrygdloven, barnetrygdloven eller loven om supplerende stønad") and "Nav" not in titles["nav"]


def test_a_complaint_to_nav_can_be_spoken_and_is_sent_where_the_letter_says():
    nav, other, open_ = (run(f"L.textOf(m, s('2026-11-20', '{law}'), '2026-12-27').map(b => b.text).join('\\n')", service=False) for law in ("nav", "other", ""))
    assert "Til: den enheten som står i brevet du fikk." in nav and "skriftlig eller muntlig" in nav and "undertegnet" not in nav and "følg den tidligste" not in nav
    assert "Folketrygdloven § 21-12 sier: «Fristen for klage og anke er seks uker»" in nav and "Barnetrygdloven § 15 sier" in nav and "§ 21-1 sier" in nav and "§ 29 sier" not in nav   # and why the day is moved
    for text in (other, open_):
        assert "Til: den som traff vedtaket." in text and "undertegnet" in text and "følg den tidligste" in text and "muntlig" not in text


SECTION_21_12 = "section:1997-02-28-19:kapittel-7-kapittel-1-paragraf-19"
BEFORE = "Klage eller anke settes fram skriftlig eller muntlig for den enheten som Arbeids- og velferdsdirektoratet bestemmer.\nFristen for klage og anke er seks uker, også i saker som nevnt i fjerde ledd."
AFTER = "Klage settes fram skriftlig eller muntlig for den enheten som Arbeids- og velferdsdirektoratet bestemmer. Klage over vedtak etter kapittel 5 settes fram for det forvaltningsorgan som har truffet vedtaket, med mindre Helsedirektoratet bestemmer noe annet.\nFristen for klage er seks uker, også i saker som nevnt i fjerde ledd."


@pytest.mark.parametrize(("says", "limit", "how"), [(BEFORE, "Fristen for klage og anke er seks uker", "Klage eller anke settes fram"), (AFTER, "Fristen for klage er seks uker", "Klage settes fram")])
def test_the_words_of_folketrygdloven_are_found_before_and_after_they_change_on_1_january_2027(says: str, limit: str, how: str):
    """Lov 20.6.2025 nr. 38 (issue #1297): both texts are the act's own, as the build has them today and as the amending act writes them."""
    found = run(f"""(async () => {{ globalThis.notThere = () => null; globalThis.api = async () => ({{ data: {{ text: {json.dumps(says)}, number: "21-12", document: {{ id: "{NATIONAL}", title: "Folketrygdloven" }} }} }});
      return Promise.all(["weeks6", "spoken"].map(k => quotedRule(L.RULES[k].find(r => r[0] === "{SECTION_21_12}"), () => "1.1.2027"))); }})()""")
    assert f"«{limit}»" in found[0]["text"] and f"«{how} skriftlig eller muntlig" in found[1]["text"]


def test_the_appeal_rules_of_the_service_pages_have_both_wordings_too():
    line = next(x for x in map(json.loads, (ROOT / "core/publish/drafts/appeal_rules.jsonl").read_text("utf-8").splitlines()) if x["document"] == "LOV-1997-02-28-19")
    passages = [p for r in line["rules"] for part in ("deadline", "send_to") for p in r[part]["passages"]]
    assert len(passages) == 4 and all("coming_quote" in p and "anke" not in p["coming_quote"] and p["coming_quote"] != p["quote"] for p in passages)
    assert all(p["coming_quote"] in AFTER for p in passages)


def one_line(text: str) -> str:
    """Whitespace as the page's quote check folds it: quotedRule looks the words up with replace(/\\s+/g, " ")."""
    return " ".join(text.split())


def pack_member(lov_id: str) -> str:
    date, number = lov_id.rsplit("-", 1)
    year, month, day = date.split("-")
    return f"nl/nl-{year}{month}{day}-{int(number):03d}.xml"


def letter_rules() -> dict:
    """citizenLetter.RULES from the page's own source, not a copy of the sentences."""
    block = re.search(r"const RULES = \{.*?\n  \};", PAGE, re.S)
    assert block, "citizenLetter.RULES is not in the page"
    done = run_node(block.group(0) + "\nconsole.log(JSON.stringify(RULES));")
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


def section_texts(pack: Path, section_ids: set[str]) -> dict[str, str]:
    """The text of each named section, as the build joins the paragraphs of the pack."""
    from law_graph_agent.parser import parse_law_html
    from ogl_publish.steps.lawgraph import _line

    wanted: dict[str, set[str]] = {}
    for section_id in section_ids:
        wanted.setdefault(section_id.split(":")[1], set()).add(section_id)
    found: dict[str, str] = {}
    with tarfile.open(pack) as archive:
        for lov_id, ids in wanted.items():
            html = archive.extractfile(pack_member(lov_id)).read().decode("utf-8")
            graph = parse_law_html(html, source=pack_member(lov_id), validate=False)
            paragraphs: dict[str, list[tuple[int, str]]] = {section_id: [] for section_id in ids}
            for node in graph["nodes"]:
                if node["type"] == "paragraph" and node["section_id"] in paragraphs and node.get("text"):
                    if line := _line(node):
                        paragraphs[node["section_id"]].append((int(node.get("ordinal") or 0), line))
            for section_id, lines in paragraphs.items():
                found[section_id] = "\n".join(text for _, text in sorted(lines))
    return found


def coming_wording_of_21_12(pack: Path) -> str:
    """Lov 20.6.2025 nr. 38 part II: the amending act's own words for folketrygdloven § 21-12, as comingchanges reads them."""
    from ogl_publish.steps.comingchanges import read_file

    with tarfile.open(pack) as archive:
        markup = archive.extractfile(AMENDING_ACT).read().decode("utf-8")
    found = read_file((AMENDING_ACT, markup))
    assert found and found["document"] == "law:2025-06-20-38"
    words = [line for change in found["changes"] if any(path.startswith(f"lov/{FOLKETRYGDLOVEN}/§21-12") for path in change["paths"]) for line in change["words"]]
    assert words, "the pinned pack has no wording for folketrygdloven § 21-12 in lov 20.6.2025 nr. 38"
    return "\n".join(words)


def coming_quotes() -> list[tuple[str, str, str]]:
    """Every coming wording in the appeal rules, with the act and the section it is for."""
    quotes = []
    for line in map(json.loads, (ROOT / "core/publish/drafts/appeal_rules.jsonl").read_text("utf-8").splitlines()):
        for rule in line["rules"]:
            for part in ("body", "deadline", "send_to", "no_appeal", "instead", "also"):
                if part in rule:
                    quotes.extend((p["document"], p["section"], p["coming_quote"]) for p in rule[part]["passages"] if "coming_quote" in p)
    return quotes


def test_the_quoted_rules_and_coming_wordings_stand_in_the_pinned_pack():
    """QA on PR 1329: the quotes are held against Lovdata's pinned pack, not against a copy of the same sentences."""
    pack = Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")
    if not pack.exists():
        pytest.skip("Lovdata's pack of laws is not here")
    rules = letter_rules()
    current, coming = [], []
    for rows in rules.values():
        for section_id, wordings, _lead in rows:
            first, *rest = [wordings] if isinstance(wordings, str) else wordings
            current.append((section_id, first))
            coming.extend((section_id, words) for words in rest)
    quotes = coming_quotes()
    # Pinned, so that a rule the reader above misses, or one that is taken away, is seen. Change the numbers with the rules.
    assert (len(current), len(coming), len(quotes)) == (30, 2, 4)
    # The amending act is read for § 21-12 only: a coming wording for another section needs its own act read here.
    assert {section_id for section_id, _ in coming} == {SECTION_21_12}
    assert {(document, section) for document, section, _ in quotes} == {(f"LOV-{FOLKETRYGDLOVEN}", "21-12")}
    texts = section_texts(pack, {section_id for section_id, _ in current})
    missing = [(section_id, words) for section_id, words in current if one_line(words) not in one_line(texts.get(section_id) or "")]
    assert missing == [], missing
    wording = coming_wording_of_21_12(pack)
    gone = [words for *_, words in (*coming, *quotes) if one_line(words) not in one_line(wording)]
    assert gone == [], gone


def test_the_reader_is_told_when_the_words_on_the_time_limit_are_gone():
    gone = "(() => {{ m.rules.weeks6 = m.rules.weeks6.slice(1); return [L.changed(m, s('2026-12-04', '{0}')), L.textOf(m, s('2026-12-04', '{0}'), '2026-12-27').some(b => b.text === L.CHANGED)]; }})()"
    assert [run(gone.format(law), service=False) for law in ("nav", "other")] == [[True, True], [False, False]] and run("L.changed(m, s('2026-12-04', 'nav'))", service=False) is False


def test_supplerende_stoenad_has_six_weeks_through_folketrygdloven():
    text = run("L.textOf(m, s('2026-12-01', ''), '2026-12-29').map(b => b.text).join('\\n')", [SHORT_STAY], "supplerende")
    assert "er siste dag 12.1.2027. Det er seks uker etter." in text and "Lov om supplerande stønad § 22 sier: «Reglane i folketrygdlova § 21-12 gjeld tilsvarande så langt dei høver.»" in text


def test_a_service_with_one_time_limit_asks_nothing():
    assert [run("m.limits.map(l => l.weeks)", rights) for rights in ([HEALTH], [SOCIAL], [SOCIAL, CHILD], [NATIONAL], [CHILD_BENEFIT], [SHORT_STAY])] == [[4], [3], [3], [6], [6], [6]]


def test_the_letter_has_the_moved_day_with_its_sections_and_only_the_time_limit_the_reader_chose():
    letter = "L.textOf(m, s('2026-12-04', '%s'), '2026-12-27').map(b => b.text).join('\\n')"
    health, both = run(letter % "health", service=False), run(letter % "", service=False)
    assert "er siste dag 4.1.2027" in health and "§ 149 sier" in health and "§ 7-5 sier" in health and "§ 29 sier" not in health
    assert "er siste dag 4.1.2027" in both and "er siste dag 28.12.2026" in both
    assert "Du har ikke valgt hva slags tjeneste vedtaket gjelder. Teksten har alle fristene." in run("L.missingOf(m, s('2026-12-04'))", service=False)


def quoted(way: str, service: bool | str, rights: list, law: str = "") -> tuple[str, str]:
    """The letter's text for one way, before and after the part the reader deletes."""
    text = run(f"L.textOf(m, {{ ...s('2026-12-04', '{law}'), choice: '{way}' }}, '2026-12-27').map(b => b.text).join('\\n')", rights, service)
    return tuple(text.split("FØR DU SENDER"))


def test_a_health_service_is_not_given_the_rules_on_reasons_and_access_that_its_act_sets_aside():
    """Pasient- og brukerrettighetsloven § 2-7 (issue #1034)."""
    for service in ("fastlege", "fysioterapi-og-ergoterapi", "habilitering-og-rehabilitering"):
        (reasons, after), (access, _), (complaint, _) = (quoted(way, service, [HEALTH]) for way in ("reasons", "access", "complain"))
        assert "Forvaltningsloven § 2" not in reasons and "§ 18 sier" not in access and "§ 5-1 sier" in access and after.count("§ 2-7 sier") == 2, service
        assert "Forvaltningsloven § 33 sier" in complaint and run("L.rulesOf(m, s('2026-12-04'), 'told')", [HEALTH], service) == []   # the chapter on complaints holds through § 7-7
    reasons, after = quoted("reasons", "plass-i-sykehjem", [HEALTH])
    assert "Forvaltningsloven § 24 sier" in reasons and after.count("§ 2-7 sier") == 1 and "lenger enn to uker" in after
    assert "§ 2-7" not in "".join(quoted("reasons", "oekonomisk-stoenad", [SOCIAL]))


@pytest.mark.parametrize(("service", "right"), [("klage-paa-kommunal-tjeneste", "7-2"), ("lindrende-behandling", "2-1"), ("tjenester-til-personer-med-rusmiddelproblemer", "2-1"), ("helsetjeneste-for-flyktninger", "2-1"), ("en-ny-helsetjeneste", "2-1")])
def test_where_the_act_does_not_settle_it_the_rules_stand_with_the_exception_beside_them(service: str, right: str):
    """These can be home care or a nursing home, for which § 2-7 keeps the rules, or rest on another chapter than the one § 2-7 speaks of (QA on PR 1119)."""
    reasons, after = quoted("reasons", service, [(HEALTH, right)])
    assert "Forvaltningsloven § 24 sier" in reasons and after.count("§ 2-7 sier") == 2 and run("L.rulesOf(m, s('2026-12-04'), 'told').length", [(HEALTH, right)], service) == 1


def test_an_individual_plan_and_any_other_decision_follow_what_the_reader_chose():
    plan = [(HEALTH, "2-5"), (SOCIAL, "28"), (CHILD, "15-9")]
    of = lambda law, service="individuell-plan-og-koordinator", rights=plan: run(f"L.general(m, s('2026-12-04', '{law}'))", rights, service)  # noqa: E731
    assert [of(law) for law in ("", "health", "other")] == ["some", "none", "all"]
    assert [of(law, False, []) for law in ("", "health", "nav", "other")] == ["some", "some", "all", "all"]   # "health" can be a nursing home, where the rules hold
    reasons, after = quoted("reasons", False, [], "health")
    assert "Forvaltningsloven § 24 sier" in reasons and after.count("§ 2-7 sier") == 2


def test_the_services_the_rules_are_kept_for_are_those_of_the_block_on_complaints():
    lines = map(json.loads, (ROOT / "core/publish/drafts/appeal_rules.jsonl").read_text("utf-8").splitlines())
    (health,) = (x for x in lines if x["document"] == "LOV-1999-07-02-63")
    assert sorted(run("L.KEPT")) == sorted(service for r in health["rules"] if "also" in r for service in r["services"])


def test_the_time_limit_for_helsestasjon_is_shown_as_unsettled_with_the_shorter_day():
    rights, name = [(HEALTH, "6-1")], "helsestasjon-og-skolehelsetjeneste"
    said = run("[m.limits.map(l => l.weeks), L.limitOf(m, s('2026-12-03'), '2026-12-27'), L.pastOf(m, s('2026-12-03'), L.lastDay(m, s('2026-12-03'), '2026-12-27'))]", rights, name)
    assert said[0] == [3] and "siste dag 24.12.2026" in said[1]["sums"][0]["text"] and [("§ 29 sier" in said[1]["rules"][0]["text"]), ("§ 7-5 sier" in said[1]["rules"][1]["text"])] == [True, True]
    assert said[2].startswith("Fristen på tre uker er gått ut. Er fristen fire uker, er siste dag senere.")
    assert "Det er uklart om klagefristen for denne tjenesten er tre eller fire uker." in quoted("complain", name, rights)[1] and "uklart" not in quoted("complain", "fastlege", [HEALTH])[1]


def test_no_rule_quoted_for_a_service_with_its_own_rules_is_forvaltningslovens():
    """Barnehageloven § 17 sets chapters IV to VI of forvaltningsloven aside, and tannhelsetjenesteloven § 2-1 the whole act."""
    own = run("Object.entries(CITIZEN_OWN_RULES).map(([id, x]) => [id, CITIZEN_ELSEWHERE.includes(id), x.rules.map(r => r[0])])")
    assert {i for i, _, _ in own} == {"service_type:barnehageplass", "service_type:tannhelsetjeneste"}
    for name, elsewhere, sections in own:
        assert elsewhere and len(sections) >= 3 and not any("1967-02-10-0" in x for x in sections), name


def test_an_individual_plan_rests_on_the_health_act_as_well():
    rows = [json.loads(line) for line in (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines() if '"service-type-individuell-plan-og-koordinator"' in line]
    assert {b["ref"] for b in rows[0]["legal_basis"] if b["role"] == "right"} == {"LOV-1999-07-02-63 § 2-5", "LOV-2009-12-18-131 § 28", "LOV-2021-06-18-97 § 15-9"}


HOME = """(async () => {
  const seen = {}, on = {}, node = (t, a, ...c) => ({ t, a: a || {}, c: c.flat(9).filter(x => x !== null && x !== false && x !== undefined), value: "", addEventListener(e, f) { on[e] = f; }, replaceChildren(...n) { this.c = n; }, set textContent(x) { this.c = [x]; } });
  const words = n => typeof n === "string" ? n : n.c.map(words).join(" "), links = n => typeof n === "string" ? [] : [...(n.a.href ? [n.a.href] : []), ...n.c.flatMap(links)];
  globalThis.el = node; globalThis.link = (h, t) => node("a", { href: h }, t); globalThis.visit = () => {}; globalThis.foot = () => {}; globalThis.pageWatch = () => () => false; globalThis.draftList = () => null; globalThis.ofState = () => false;
  globalThis.localStorage = { length: 0 }; workbench.drafts = () => []; sectionReport.count = (n, a, b) => n + " " + (n === 1 ? a : b);
  let input, list; globalThis.show = (...n) => { const all = x => typeof x === "string" ? [] : [x, ...x.c.flatMap(all)], every = n.flat(9).filter(Boolean).flatMap(all); input = every.find(x => x.a.id === "wb-tjeneste"); list = every.find(x => x.a.class === "list"); };
  const right = [{ role: "right", in_build: true, document_title: "Prøveloven", section_number: "1" }], row = ([id, label]) => ({ id: "service_type:" + id, label, recipients: "alle", legal_basis: right });
  globalThis.everyRow = async () => ({ data: %s.map(row) });
  await citizenHome();
  for (const q of %s) { input.value = q; on.input(); seen[q] = links(list); }
  console.log("FOUND" + JSON.stringify(seen));
})()"""


def test_the_finder_finds_the_services_the_main_search_finds_and_leads_a_barnehage_to_its_own_rules():
    services = [["plass-i-sykehjem", "Plass i sykehjem"], ["hjemmet", "Helsetjenester i hjemmet og praktisk bistand"], ["barnehageplass", "Plass i barnehage"], ["stoettekontakt", "Støttekontakt"]]
    script = STUBS + (SRC / "words.js").read_text("utf-8") + (SRC / "find.js").read_text("utf-8") + WAYS + re.search(r"const workbench = .+?\n}\)\(\);\n", (SRC / "workbench.js").read_text("utf-8"), re.S).group(0) + CHOICE + PAGE + HOME % (json.dumps(services), json.dumps(["sykehjemsplass", "hjemmehjelp", "barnehageplass", "tøtte", "finnesikke"]))
    done = run_node(script)
    assert done.returncode == 0, done.stderr[-1500:]
    at = "arbeidsbenk/innbygger/service_type%3A"
    assert json.loads(done.stdout.split("FOUND")[1]) == {"sykehjemsplass": [at + "plass-i-sykehjem"], "hjemmehjelp": [at + "hjemmet"], "barnehageplass": [at + "barnehageplass"], "tøtte": [at + "stoettekontakt"], "finnesikke": []}


def test_a_service_that_does_not_say_whom_it_is_for_stands_on_the_list():
    """Services read from the kommuner's own pages have no such words. One of them stopped the whole list on 28 December 2026."""
    home = HOME.replace('recipients: "alle"', "recipients: null").replace("seen[q] = links(list);", "seen[q] = [links(list), words(list)];")
    assert home.count("recipients: null") == 1 and "words(list)" in home
    lower = "lowerFirst = t => t.charAt(0).toLowerCase() + t.slice(1);\n"
    script = STUBS + lower + (SRC / "words.js").read_text("utf-8") + (SRC / "find.js").read_text("utf-8") + WAYS + re.search(r"const workbench = .+?\n}\)\(\);\n", (SRC / "workbench.js").read_text("utf-8"), re.S).group(0) + CHOICE + PAGE + home % (json.dumps([["badeplass", "Kommunal badeplass"]]), json.dumps(["", "badeplass", "null"]))
    done = run_node(script)
    assert done.returncode == 0, done.stderr[-1500:]
    seen = json.loads(done.stdout.split("FOUND")[1])
    for asked in ("", "badeplass"):
        links, words = seen[asked]
        assert links == ["arbeidsbenk/innbygger/service_type%3Abadeplass"] and "Prøveloven § 1" in words and "For:" not in words and "null" not in words
    assert seen["null"][0] == []


def test_no_page_changes_the_first_letter_of_words_a_service_may_lack():
    for path in sorted(SRC.glob("*.js")):
        for line in path.read_text("utf-8").splitlines():
            for at in re.finditer(r"lowerFirst\((\w+)\.recipients\)", line):
                assert f"{at[1]}.recipients ?" in line[: at.start()], f"{path.name}: a service without recipients stops this page"


def test_the_workbench_says_that_asking_for_reasons_stops_the_deadline_for_a_place_in_barnehage():
    """Forskrift 2005-12-16-1477 § 9: «Krav om begrunnelse etter § 4 avbryter fristen.» (issue #1216)."""
    rules = run("CITIZEN_OWN_RULES['service_type:barnehageplass'].rules")
    (stop,) = [r for r in rules if "avbryter fristen" in r[1]]
    assert stop[0] == "section:2005-12-16-1477:paragraf-10" and stop[1].endswith("Ny frist løper fra det tidspunkt søkeren har mottatt begrunnelsen.") and stop[2].startswith("Ber du om begrunnelse, stopper fristen.")


# --- one who writes for another person (issue #997) ---------------------------------------------------------------------------

def letter(state: str, rights=()) -> str:
    return run(f"L.textOf(m, {{ ...s('2026-12-03'), want: 'Plass', because: 'Behovet', {state} }}, '2026-12-10').map(b => (b.label ? b.label + ': ' : '') + b.text).join('\\n')", rights)


def test_a_letter_written_for_another_person_is_in_the_representatives_voice():
    """The letter says whom it is for, has the fullmakt, and never the line of one who only has a helper."""
    said = letter("forOther: true, helper: true", [SOCIAL])
    assert "Jeg klager på vegne av [navn på den saken gjelder] på vedtaket om «Prøvetjeneste»." in said
    assert "Jeg har fullmakt fra [navn på den saken gjelder]. Fullmakten ligger ved." in said
    assert "Jeg har en som hjelper meg" not in said and "Jeg klager på vedtaket om" not in said and "når jeg fikk vedtaket" not in said
    assert "«Fullmektig som ikke er advokat, skal legge frem skriftlig fullmakt.»" in said and "«være undertegnet av klageren eller hans fullmektig»" in said
    assert "skriv under med ditt eget navn. Legg ved skriftlig fullmakt hvis du ikke er advokat." in said
    plain = letter("helper: true", [SOCIAL])   # without the choice the letter is as before
    assert "Jeg har en som hjelper meg i saken." in plain and "Jeg klager på vedtaket om «Prøvetjeneste»." in plain and "på vegne av" not in plain and "§ 32" not in plain


def test_a_health_service_has_the_third_paragraph_of_7_2_word_for_word_and_nothing_on_who_may_decide():
    quote = ("«Pasientens eller brukerens representant etter første ledd er den som har fullmakt til å klage på pasientens eller brukerens vegne, "
             "eller som har beslutningskompetanse på pasientens eller brukerens vegne etter kapittel 4»")
    said = letter("forOther: true", [HEALTH])
    assert "pasient- og brukerrettighetsloven § 7-2 tredje ledd: " + quote in said
    assert said.count("beslutningskompetanse") == 1 and "pårørende" not in said.lower()   # only the law's own words
    assert "Den sier ikke hvem som kan klage for en annen uten fullmakt." in said
    assert "§ 7-2 tredje ledd" not in letter("forOther: true", [SOCIAL]) and "§ 7-2 tredje ledd" not in letter("helper: true", [HEALTH])


@pytest.mark.parametrize(("way", "words"), [("ask", "Jeg ber på vegne av [navn på den saken gjelder] om veiledning"), ("when", "Jeg skriver på vegne av [navn på den saken gjelder], som venter på svar"),
                                           ("reasons", "Jeg ber på vegne av [navn på den saken gjelder] om å få begrunnelsen"), ("access", "Jeg ber på vegne av [navn på den saken gjelder] om å få se dokumentene")])
def test_every_kind_of_letter_can_be_written_for_another_person(way: str, words: str):
    said = letter(f"forOther: true, choice: {json.dumps(way)}", [SOCIAL])
    assert words in said and "saken min" not in said and "Fullmakten ligger ved." in said and "§ 32" not in said


def test_the_page_offers_the_choice_and_keeps_it_with_the_rest_of_what_the_reader_filled_in():
    assert 'tick("Jeg skriver for en annen og har fullmakt. Skriv teksten slik", () => ui.s.forOther' in PAGE and "forOther: false" in PAGE


def test_a_service_page_links_to_the_draft_only_where_the_workbench_has_one():
    """Issue #1628: a reader who found the service by search was never told that the portal can draft a complaint."""
    right = {"role": "right", "in_build": True}
    services = {
        "plass-i-sykehjem": {"level": "kommune", "legal_basis": [right]},
        "oekonomisk-stoenad": {"level": "kommune", "legal_basis": [{"role": "responsibility", "in_build": True}, right]},
        "uten-rett": {"level": "kommune", "legal_basis": [{"role": "responsibility", "in_build": True}]},
        "rett-som-mangler-i-bygget": {"level": "kommune", "legal_basis": [{"role": "right", "in_build": False}]},
        "dagpenger": {"level": "stat", "legal_basis": [right]},
        "barnehageplass": {"level": "kommune", "legal_basis": [right]}}
    given = json.dumps([{"id": f"service_type:{name}", **s} for name, s in services.items()])
    of_state = re.search(r'ofState = (t => t\.level === "stat")', (SRC / "services.js").read_text("utf-8")).group(1)
    got = run(f"""(() => {{ globalThis.ofState = {of_state}; globalThis.el = (tag, a, ...c) => c.flat(); globalThis.link = (to, words) => to + " | " + words;
      return {given}.map(t => citizenDraftLink(t)); }})()""")
    words = "Fikk du nei? Få et utkast til et spørsmål eller en klage"
    assert got == [[f"arbeidsbenk/innbygger/service_type%3A{name} | {words}"] for name in ("plass-i-sykehjem", "oekonomisk-stoenad")] + [None] * 4
    assert "    citizenDraftLink(t)," in (SRC / "services.js").read_text("utf-8"), "the service page shows it"
