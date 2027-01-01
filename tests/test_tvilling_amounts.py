"""An amount that is above nought is never shown as "0", "Ingen" or as nothing at all (issue #1153, AGENTS.md rule 5)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
SMALL = [1, 40, 499, 3e4, 4.9e4, 1e5, 4e5, 9.99e5, 1e6, 4.9e7, 4e8, 1e9, 3e10]
# file: the words that write numbers there, from where the first begins to where the last ends, and calls that must hold a figure for every one of SMALL
WRITERS = {
    "folk.js": ("  money = (n) =>", "function folkKpis()", ["money(n)", "krn(n)", "sums(n)[1](n)", "sums(1e12)[1](n)", "pct(1e12, 1e12 + n)"]),
    "pyramide.js": ("  bn2 = (n) =>", "const AI28", ["bn2(n)", "sg(n / 1e9)", "sg(n / 1e9, 1)"]),
    "trykk.js": ("  mkr = (n) =>", "  SSBM = (r)", ["mkr(n / 1e6)"]),
}


def _code(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"/\*.*?\*/|(?<![:\"'\w])//[^\n]*", "", (SRC / name).read_text("utf-8"), flags=re.S))


def _run(program: str) -> object:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def _numbers() -> str:
    grunn = (SRC / "grunn.js").read_text("utf-8")
    return 'const LOC = "nb-NO";\nconst ' + grunn[grunn.index("  nf = (n, d = 0) =>"):].split("\n  },", 1)[0].strip() + "};\n"


def test_a_number_that_is_not_nought_is_not_written_as_nought():
    says = _run(_numbers() + "console.log(JSON.stringify([nf(0), nf(0, 1), nf(0.04), nf(0.04, 1), nf(-0.004, 1), nf(0.4), nf(1), nf(1234.5), nf(1e-14, 1)]))")
    assert says == ["0", "0", "0,04", "0,04", "−0,004", "0,4", "1", "1 235", "0"]


@pytest.mark.parametrize("name", WRITERS)
def test_no_writer_of_amounts_gives_nought_for_something(name: str):
    if not (SRC / name).is_file():
        pytest.skip("comes with a later part")
    begins, ends, calls = WRITERS[name]
    text = (SRC / name).read_text("utf-8")
    own = text[text.index(begins): text.index(ends, text.index(begins))].strip().rstrip(",;")
    said = _run(_numbers() + "const FOLK = {}, bY = (x) => x;\nconst " + own + ";\n"
                f"console.log(JSON.stringify({json.dumps(SMALL)}.flatMap((n) => [{', '.join(f'[{json.dumps(call)}, n, String({call})]' for call in calls)}])))")
    wrong = [row for row in said if not re.search(r"[1-9]", re.sub(r"^\D*(?=\d)", "", row[2]))]
    assert not wrong, wrong


def test_nothing_that_is_there_is_left_out_for_being_small():
    """Every place where a small amount could fall out of a sum, a list or a sentence, as it stands."""
    held = {
        "folk.js": ['tw = T > 0 ? money(T) : "Ingen", e1 = T > 0 ? each2(T, ppl) : "",', "if (G2 > 0) parts.push(", "...(G2 > 0 ? [[", ".filter((x) => x.by[k] * x.v.one > 0) .sort(",
                    '(!p.fig[i] && p.rooms[i] > 0 ? "under 1" : nf(p.fig[i]))', '["Av tusen", ofK(now, i) +', "write(ofK(now, i) +"],
        "flere-bilder.js": ['mis > 1e-6 ? (mis < 1000 ? "Under 1 000" : nf(Math.round(mis / 1000) * 1000)) + " årsverk mangler i " + y : "Hendene rekker i " + y', "mis = short(nw);",
                            '(now > 1e-9 ? nf(now, o.d) + " " + o.u : "ikke et problem")', "nf(q.n >= 1e4 ? Math.round(q.n / 100) * 100 : q.n)"],
        "pyramide.js": ["x.side === side && x.a[k] > 0)", "mrd = (v) => nf(v, v < 10 ? 1 : 0),", "now = mrd(x.a[k]),", '(q > 0 ? "+" : q < 0 ? "−" : "") + nf(Math.abs(q) * 100, 1)'],
        "lovstabel.js": ["l[2][k] > 0 &&", "gw != null && Math.abs(gw) > 1e-9"],
        "flere-valg.js": [".filter((o) => o[1] > 0 || (b0[o[0]] || 0) > 0)", "Math.abs(dd) > 1e-9"],
        "strommer.js": ["Math.abs(d) > 1e-9"],
    }
    for name, places in held.items():
        if (SRC / name).is_file():
            code = _code(name)
            for place in places:
                assert place in code, f"{name}: {place}"
    if (SRC / "folk.js").is_file():
        assert len(re.findall(r"\.filter\(\(x\) => x\.by\[k\] \* x\.v\.one > 0\)", _code("folk.js"))) == 2, "both lists of what each service costs"
    for path in SRC.glob("*.js"):   # rounded to a whole number first, a small one is nought before nf sees it
        if path.name != "flater.js":
            for found in re.findall(r"nf\((?:[^;{}\"](?!nf\()){0,60}?Math\.(?:round|floor)\([^;]{0,20}", _code(path.name)):
                assert found.startswith(ROUNDED), f"{path.name}: {found}"


ROUNDED = (   # only what is large already is rounded before it is written
    "nf(Math.round(mis / 1000) * 1000", "nf(q.n >= 1e4 ? Math.round(", "nf(now.layers[k] < 1e4 ? now.layers[k] : Math.round(", "nf(n < 1000 ? n : Math.round(")


def test_what_is_missing_or_new_is_not_written_as_nought():
    """A ministry whose own costs are not in the budget file, or whose work years are not in SSB's table, and a kind of spending that had nothing the year before."""
    if (SRC / "pyramide.js").is_file() and "grewBy" in _code("pyramide.js"):
        text = (SRC / "pyramide.js").read_text("utf-8")
        own = text[text.index("  growth = (a, b) =>"): text.index("const AI28")].strip().rstrip(",;")
        says = _run(_numbers() + f"const {own};\nconsole.log(JSON.stringify([grewBy(0, 5), grewBy(null, 5), grewBy(100, 100.4, 1), grewBy(100, 90)]))")
        assert says == ["nytt", "nytt", "+0,4 %", "−10 %"]
    if (SRC / "strommer.js").is_file():
        code = _code("strommer.js")
        assert "own = (n) => DATA.depadm[n]?.[1] || null," in code and len(re.findall(r"\bdepadm\b", code)) == 1
        assert '(own(r.name) ? nf(own(r.name)) : "–")' in code and 'own(r.name) ? nf(own(r.name)) + " mill. kr" : "Ikke oppgitt"' in code
        assert '...(o ? [[nf(o) + " mill. kr", "til å drive departementet selv"' in code and "...(m.f[fy.at(-1)] ? [[nf(m.f[fy.at(-1)])," in code
        assert ")(rows.filter((r) => r.fte))," in code and "|| 0), \"årsverk" not in code
        assert len(re.findall(r"sg\(growth\(", code)) == len(re.findall(r"(?:m\.b|r\.b) \? sg\(growth\(", code)) + 1, "only the list of those that get 10 % more or above, which had something before"
    if (SRC / "flere-valg.js").is_file():
        assert "sg(growth(" not in _code("flere-valg.js")


def test_what_has_no_date_is_not_given_one():
    if (SRC / "pyramide.js").is_file():
        code = _code("pyramide.js")
        assert "sessionOf()" not in code and "const L = D2.filter((d) => d != null).sort((p, z) => p - z); return { name, L, none: D2.length - L.length," in code
        assert "r.bill?.ev[0]?.[1] ?? null)" in code and "return m ? num(m[1]) : null;" in code and 'if (isE && q.none) write(nf(q.none) + " uten dato"' in code
        assert "map((r) => r.adopted ?? null)" in code
    if (SRC / "lovstabel.js").is_file():
        code = _code("lovstabel.js")
        assert '(yearOf(X.t) < euFrom() ? "resten sjekket fra " + euFrom() : nf(e2.w) + " ikke nevnt")' in code, "nothing is said to wait in the years no one has looked at"
        assert "venter på Norge" not in code


def test_the_year_the_tax_was_split_is_not_shown_as_a_change_in_tax():
    """Up to 2018 most of the tax from companies is counted with people's. "2,3 → 88 mrd. (+3 708,7 %)" was a change in the list, not in what anyone paid."""
    code = _code("pyramide.js")
    before = code[code.index("before = (r, k) =>"):].split("null),", 1)[0]
    river = _code("flater.js")
    cut = river[river.index("cut: {") + 5:].split("}[ids[0]]", 1)[0] + "}"
    says = _run("const DATA = { money: { years: [2017, 2018, 2019, 2020] } }, CUT = " + cut + ", " + before + """null);
const row = (id) => ({ a: [1, 2, 3, 4], cut: CUT[id] }), of = (id) => [0, 1, 2, 3].map((k) => before(row(id), k));
console.log(JSON.stringify([of("tax_people"), of("tax_companies"), of("vat"), Object.values(CUT).map((c) => c[0])]));""")
    assert says == [[None, 1, None, 3], [None, 1, None, 3], [None, 1, 2, 3], [2019, 2019]]
    assert "b4 = before(x, k) > 0 ? before(x, k) : null," in code and '(x.cut?.[0] === yy4 ? " " + x.cut[1] : "")' in code, "the picture says why, and has no percentage"
    for name in ("detaljer.js", "flere-bilder.js", "trykk.js"):
        assert "before(r, " in _code(name) and not re.search(r"r\.a\[[ik] - 1\]", _code(name)), f"{name}: the year before is asked for in one place"
    assert '["Siden " + y[n0], sg((r.a[n] / r.a[n0] - 1) * 100, 0) + " %"]' in _code("trykk.js"), "a long change begins the first year that holds the same thing"


def _drift(data: dict, dep: str, call: str) -> object:
    """The ``drift`` card of flater.js, run on ``data`` with ministry ``dep`` chosen ("" for none)."""
    text = (SRC / "flater.js").read_text("utf-8")
    posts = text[text.index("const driftPosts = "): text.index("const PLACE = ")]
    begins = text.index('id: "drift",')
    card = text[begins: text.index("\n", text.index('ask: "Sammenlign', begins))]
    names = sorted(data)
    return _run(_numbers() + posts + f"""const DATA = {{ depadm: {json.dumps(data)} }}, NAMES = {json.dumps(names)}, S = {{ dep: {json.dumps(str(names.index(dep)) if dep else "")} }},
  bY = (x) => x, depN = () => NAMES.length, depName = (i) => NAMES[i], out = (u, w) => ({{ a: u, w }}), el = (tag, attrs, ...kids) => ({{ tag, kids: kids.flat() }});
const card = {{ {card} }};
console.log(JSON.stringify({call}));""")


DEPADM = {"Finansdepartementet": [500, 520, 30000, 38600, 1, "https://www.stortinget.no/fin", [["1633", "Nettoordning for moms", 1, "Driftsutgifter, overslagsbevilgning", 14500.0], ["2309", "Tilfeldige utgifter", 1, "Driftsutgifter", 6300.0]]],
          "Forsvarsdepartementet": [200, 210, 1, 40000, 1, "https://www.stortinget.no/fd", [["1750", "Ukraina", 21, "Spesielle driftsutgifter, kan overføres", 40050.0]]],
          "Kulturdepartementet": [100, 110, 1, 900, 1, None, []]}


def test_the_running_costs_under_a_ministry_are_not_all_called_the_agencies():
    """Issue #1310: "Etatene under har 338 milliarder til drift" counted military support to Ukraine, VAT and the state's pension fund as the agencies'."""
    fin = _drift(DEPADM, "Finansdepartementet", "card.fact()")
    assert "Etatene under har" not in fin and "I resten av departementets budsjett er det satt av 38,1 milliarder til drift. Ikke alt går til etater." in fin
    assert "De største postene er Nettoordning for moms med 14,5 milliarder og Tilfeldige utgifter med 6,3 milliarder." in fin
    assert "Den største posten er Ukraina (Spesielle driftsutgifter) med 40,1 milliarder." in _drift(DEPADM, "Forsvarsdepartementet", "card.fact()")
    every = _drift(DEPADM, "", "card.fact()")
    assert "Etatene under har" not in every and "Under departementene er det satt av 79 milliarder til drift i statsbudsjettet." in every
    assert ("De største postene er Ukraina (Spesielle driftsutgifter) med 40,1 milliarder, Nettoordning for moms med 14,5 milliarder"
            " og Tilfeldige utgifter med 6,3 milliarder.") in every
    assert "Den største posten" not in _drift(DEPADM, "Kulturdepartementet", "card.fact()")
    assert "men posten kan også ha annet" in _drift(DEPADM, "", "card.read")


def test_each_ministry_links_its_own_decision():
    """Issue #1310: one decision of Stortinget, for one ministry's chapter, was the source of all sixteen, whichever ministry was chosen."""
    assert _drift(DEPADM, "Finansdepartementet", "card.src()") == {"a": "https://www.stortinget.no/fin", "w": "Vedtaket for Finansdepartementet"}
    assert _drift(DEPADM, "Forsvarsdepartementet", "card.src()") == {"a": "https://www.stortinget.no/fd", "w": "Vedtaket for Forsvarsdepartementet"}
    assert "mangler i dataene" in json.dumps(_drift(DEPADM, "Kulturdepartementet", "card.src()"), ensure_ascii=False)
    every = _drift(DEPADM, "", "card.src()")
    assert every["tag"] == "details" and every["kids"][0]["kids"] == ["Summen er lagt sammen fra 2 vedtak i Stortinget. For ett departement mangler vedtaket i dataene."]
    assert [li["kids"][0] for li in every["kids"][1]["kids"]] == [{"a": "https://www.stortinget.no/fin", "w": "Finansdepartementet"}, {"a": "https://www.stortinget.no/fd", "w": "Forsvarsdepartementet"}]
    whole = {**DEPADM, "Kulturdepartementet": [*DEPADM["Kulturdepartementet"][:5], "https://www.stortinget.no/kud", []]}
    assert _drift(whole, "", "card.src()")["kids"][0]["kids"] == ["Summen er lagt sammen fra 3 vedtak i Stortinget, ett for hvert departement."]
    assert "did=" not in (SRC / "flater.js").read_text("utf-8")
