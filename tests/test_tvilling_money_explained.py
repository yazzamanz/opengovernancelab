"""The kroner on a law are explained, and a fall in tax carries the note that explains it (issue #1309).

The amount on a law in /tvilling/ is the posts of the state budget that AI has tied to it, not what the law costs. For opplæringslova it is one post, support
for SFO in deprived areas. The tie's own words say what the post does not pay, and they were dropped; so was the note on why the state's tax from people falls.
The rows below are the build's own, as ``data/budget_ties.json`` and ``data/state_budget.json`` had them on 30 December 2026.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish.tvilling import marks, money
from ogl_publish.tvilling.common import Source

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
LAW = "law:2023-06-09-30"  # opplæringslova
WHY = "Posten går til SFO i områder med levekårsutfordringer. Den betaler ikke de gratis timene i paragrafen. De pengene ligger i rammetilskuddet til kommunene."
MARK = "Laget av KI (Claude Opus 5.6, 26. desember 2026). Ikke validert"
BY = {"generated_by": {"model": "Claude Opus", "version": "5.6"}, "review_status": "unreviewed", "written_on": "2026-12-26"}
TIE = {"id": "budget-tie-sfo-levekar", "side": "spending", "document_id": LAW, "budget_chapter": "0225", "chapter_title": "Tiltak i grunnopplæringen", "section_number": "4-5",
       "posts": [{"post": 62, "title": "Tilskudd til SFO i levekårsutsatte områder"}], "why": WHY, "mark": "Koblet av KI (Claude Opus 5.6, 26.12.2026). Ikke validert.", **BY}
LINE = {"chapter": "0225", "chapter_title": "Tiltak i grunnopplæringen", "post": 62, "post_title": "Tilskudd til SFO i levekårsutsatte områder", "before": 142_000_000, "now": 103_303_000}
OTHER = {**LINE, "post": 1, "post_title": "Driftsutgifter", "before": 20_000_000, "now": 21_000_000}
TEXT = ("Nedgangen betyr ikke at skattesatsen for folk går ned like mye. Staten tar 5,75 prosent av alminnelig inntekt i 2027, mot 8,25 prosent i 2026. Samtidig øker den høyeste satsen "
        "for kommunene fra 11,35 til 13,40 prosent, og for fylkeskommunene fra 2,40 til 2,85 prosent. Til sammen er det 22 prosent begge år. I deler av Nord-Troms og i Finnmark er statens sats lavere.")
LINKS = [{"url": "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did=40037541&p=200450", "words": "Skattevedtaket for 2027"},
         {"url": "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did=40035790&p=104911", "words": "Skattevedtaket for 2026"}]
NOTE = [TEXT, [[link["url"], link["words"]] for link in LINKS], "Claude Opus 5.6", "2026-12-26", 2027]


def _source(tmp_path: Path, ties: list[dict[str, Any]]) -> Source:
    data = tmp_path / "data"
    data.mkdir()
    income = [{"id": "tax_people", "title": "Skatt fra folk", "what": "Statens del av skatten.", "note": {"text": TEXT, "links": LINKS, **BY}}, {"id": "vat", "title": "Merverdiavgift", "what": "Avgift på varer."}]
    files = {"state_budget.json": {"year": 2027, "year_before": 2026, "spending_lines": [LINE, OTHER], "income_lines": [], "income": income, "receivers": [{"id": "schools", "title": "Skoler", "what": "Skoler."}]},
             "pyramid.json": {"nodes": [{"id": LAW, "t": "law"}]}, "budget_ties.json": ties,
             "twin_time.json": {"budgets": {"years": [2026, 2027], "income": [{"id": "tax_people", "amounts": [364_329_750_000, 322_711_404_000]}], "receivers": []}}}
    for name, value in files.items():
        (data / name).write_text(json.dumps(value), "utf-8")
    return Source(tmp_path)


def test_the_sum_on_a_law_says_which_post_it_is_and_why_ai_tied_it(tmp_path: Path):
    paid = money.paid_by_law(_source(tmp_path, [TIE]))
    assert paid == {0: [[0.142, 0.103], [0, 0], [[0, "0225", "Tiltak i grunnopplæringen", [[62, "Tilskudd til SFO i levekårsutsatte områder"]], 142.0, 103.3, WHY, "Claude Opus 5.6", "2026-12-26"]]]}


def test_a_tie_to_a_whole_chapter_names_no_post_and_the_largest_tie_is_first(tmp_path: Path):
    whole = {**TIE, "id": "budget-tie-whole", "posts": None, "why": "Kapitlet er statens egne tiltak."}
    small = {**TIE, "id": "budget-tie-small", "posts": [{"post": 1, "title": "Driftsutgifter"}], "why": None}
    ties = money.paid_by_law(_source(tmp_path, [small, TIE, whole]))[0][2]
    assert [(tie[3], tie[4], tie[5]) for tie in ties] == [([], 162.0, 124.3), ([[62, "Tilskudd til SFO i levekårsutsatte områder"]], 142.0, 103.3), ([[1, "Driftsutgifter"]], 20.0, 21.0)]


def test_a_tie_without_a_line_in_the_budget_is_not_told(tmp_path: Path):
    gone = {**TIE, "budget_chapter": "0999"}
    assert money.paid_by_law(_source(tmp_path, [gone])) == {}


def test_the_note_on_a_group_of_income_comes_with_it_and_says_which_year_it_is_about(tmp_path: Path):
    flows = money.flows(_source(tmp_path, [TIE]))
    assert flows["in"] == [["tax_people", "Skatt fra folk", "Statens del av skatten.", NOTE], ["vat", "Merverdiavgift", "Avgift på varer.", None]]
    assert flows["out"] == [["schools", "Skoler", "Skoler."]]


def test_the_page_is_told_who_wrote_the_note():
    assert marks.PLACES["state_budget.json", "/income[]/note"] == ("data.json money.in",)
    assert "data.json pay" in marks.PLACES["budget_ties.json", "[]"]


def _run(expression: str) -> Any:
    """The page's own words for the money on a law and for a note, run in Node, with the boxes drawn as plain text."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = (SRC / "trykk.js").read_text("utf-8")
    part = code[code.index("const PAYTIP ="): code.index("/* What the panel shows for one stream of money")]
    stubs = """const nf = (n, d = 0) => n.toLocaleString("nb-NO", { maximumFractionDigits: d }).replace(/\\u00a0/g, " "),
      bY = (t) => t.replaceAll("{Y}", 2027).replaceAll("{Y-1}", 2026), dn = (s) => { const [y, m, d] = s.split("-"); return +d + ". " + ["desember"][m - 12] + " " + y; },
      el = (t, a = {}, ...k) => ({ t, a, k: k.flat(3).filter((x) => x != null && x !== false) }), out = (u, w) => el("a", { href: u }, w),
      kib = (what, when = "28. desember 2026", model = "Claude Opus 5.6") => el("small", {}, "Laget av KI (" + model + ", " + when + "). Ikke validert"),  // as forslag.js writes it
      text = (e) => (typeof e === "string" ? e : e.k.map(text).join(" ")).replace(/ +/g, " ").trim(),
      links = (e) => (typeof e === "string" ? [] : [...(e.t === "a" ? [e.a.href] : []), ...e.k.flatMap(links)]);"""
    done = run_node(f"{stubs}\n{part}\nconsole.log(JSON.stringify({expression}))", timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_the_panel_of_opplaeringslova_names_the_amount_the_post_and_the_ties_own_words(tmp_path: Path):
    pay = money.paid_by_law(_source(tmp_path, [TIE]))[0]
    said = _run(f"text(payBox({{ pay: {json.dumps(pay)} }}, false))")
    assert "Det er ikke alt loven koster. Det kommunene betaler selv, er ikke med." in said
    assert ("Statsbudsjettet 2027: 103 millioner kroner til én post, Tilskudd til SFO i levekårsutsatte områder (kapittel 225 Tiltak i grunnopplæringen, post 62). "
            "I 2026: 142 millioner kroner. KI har koblet posten til loven. " + WHY) in said
    assert said.startswith(MARK + " Penger i statsbudsjettet")  # the box begins with the sign and its words: the model and the day the tie has in the data


def test_a_law_with_many_ties_shows_three_in_the_panel_and_all_when_it_is_opened():
    ties = [[0, "2650", "Sykepenger", [], 60000.0, 65000.0 - i, None, "Claude Opus 5.6", "2026-12-2" + str(i)] for i in range(5)]
    short, whole = (_run(f"text(payBox({{ pay: [[0, 0], [0, 0], {json.dumps(ties)}] }}, {flag}))") for flag in ("false", "true"))
    assert short.count("Statsbudsjettet 2027: ") == 3 and short.endswith("Og 2 koblinger til.") and short.startswith("Laget av KI (Claude Opus 5.6, 24. desember 2026). Ikke validert")
    assert whole.count("Statsbudsjettet 2027: ") == 5 and "koblinger til" not in whole
    assert "65 milliarder kroner til hele kapitlet (kapittel 2650 Sykepenger). I 2026: 60 milliarder kroner. KI har koblet kapitlet til loven." in whole


def test_money_that_two_ties_share_is_said_once_with_both_reasons_and_the_sum_is_as_before(tmp_path: Path):
    """Issue #1309: on folketrygdloven the whole of chapter 2670 stood twice, once for each of two chapters of the law, and read as twice the money."""
    first, second = {**TIE, "posts": None, "why": "Lovens kapittel 19 gir rett til ytelsen."}, {**TIE, "posts": None, "why": "Lovens kapittel 20 gir rett til ytelsen etter nye regler."}
    (tmp_path / "one").mkdir(), (tmp_path / "two").mkdir()
    alone, both = money.paid_by_law(_source(tmp_path / "one", [first]))[0], money.paid_by_law(_source(tmp_path / "two", [first, second]))[0]
    assert both[:2] == alone[:2] and len(both[2]) == 2   # the sum counts the lines once, and the data still has both ties
    said = _run(f"text(payBox({{ pay: {json.dumps(both)} }}, false))")
    assert said.count("Statsbudsjettet 2027: ") == 1 and "koblinger til" not in said and "kobling til" not in said
    assert "KI har koblet kapitlet til loven av 2 grunner: Lovens kapittel 19 gir rett til ytelsen. Lovens kapittel 20 gir rett til ytelsen etter nye regler." in said
    # Three more ties to other money: the panel shows three amounts, the shared one among them, and counts what is left in amounts.
    others = [[0, "2650", "Sykepenger", [], 60000.0, 65000.0 - i, None, "Claude Opus 5.6", "2026-12-2" + str(i)] for i in range(3)]
    short = _run(f"text(payBox({{ pay: [[0, 0], [0, 0], {json.dumps([*others[:2], *both[2], others[2]])}] }}, false))")
    assert short.count("Statsbudsjettet 2027: ") == 3 and "av 2 grunner:" in short and short.endswith("Og 1 kobling til.")


def test_money_that_comes_in_is_not_said_to_go_to_the_post():
    said = _run(f"paySaid({json.dumps([1, '5700', 'Folketrygdens inntekter', [[71, 'Trygdeavgift'], [72, 'Arbeidsgiveravgift']], 0, 513000.0, None, "", None])})")
    assert said == "Statsbudsjettet 2027: 513 milliarder kroner inn fra 2 poster: Trygdeavgift, Arbeidsgiveravgift (kapittel 5700 Folketrygdens inntekter, post 71, 72). Ingenting i 2026."


def test_the_note_is_shown_for_its_own_year_only_and_marked_as_ais():
    row = {"notes": [["Skatt fra folk", *NOTE]]}
    assert _run(f"[2026, 2027].map((y) => moneyNotes({json.dumps(row)}, y).length)") == [0, 1]
    assert _run("moneyNotes({}, 2027)") == []
    said, addresses = _run(f"(() => {{ const b = noteBox({json.dumps(row['notes'][0])}); return [text(b), links(b)]; }})()")
    assert said.startswith("Skatt fra folk: Nedgangen betyr ikke at skattesatsen for folk går ned like mye. Staten tar 5,75 prosent")
    assert said.endswith("Skrevet av KI (Claude Opus 5.6, 26. desember 2026). Ikke validert.")
    assert addresses == [link["url"] for link in LINKS]


def _columns(code: str) -> list[str]:
    """Every column of a table in the code: the braces around each ``h:``."""
    found = []
    for at in (m.start() for m in re.finditer(r"\bh: ", code)):
        start, depth = code.rindex("{", 0, at), 0
        for end in range(start, len(code)):
            depth += {"{": 1, "}": -1}.get(code[end], 0)
            if not depth:
                found.append(code[start: end + 1])
                break
    return found


def test_every_column_with_money_that_ai_has_made_has_a_tip():
    """A sum that AI has put together is not what a reader takes it for without a word on what is in it."""
    marked = [column for name in ("flater.js", "losninger.js") for column in _columns((SRC / name).read_text("utf-8")) if re.search(r"\bmo: 1\b", column) and re.search(r"\bki: 1\b", column)]
    assert marked and all(re.search(r"\btip: ", column) for column in marked), [column[:80] for column in marked if "tip: " not in column]


def test_the_page_uses_them():
    flater, detaljer, trykk, sporsmal = ((SRC / name).read_text("utf-8") for name in ("flater.js", "detaljer.js", "trykk.js", "sporsmal.js"))
    assert flater.count("tip: PAYTIP,") == 2  # «Kroner i {Y}» and «Fra {Y-1}»
    assert "notes: F.filter((f) => f[3]).map((f) => [f[1], ...f[3]])," in flater
    assert "if (r.pay?.[2]?.length) H.push(payBox(r, whole));" in detaljer
    assert "...moneyNotes(r, DATA.money.years.at(-1)).map(noteBox)," in trykk and "...moneyNotes(r, y[n]).map(noteBox)," in trykk  # the panel and the window
    assert '"Lovene KI har koblet til poster i statsbudsjettet. Beløpet er postene, ikke det loven koster."' in sporsmal
