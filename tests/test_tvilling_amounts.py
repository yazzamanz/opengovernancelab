"""An amount that is above nought is never shown as "0", "Ingen" or as nothing at all (issue #1153, AGENTS.md rule 5)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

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
    if not (node := shutil.which("node")):
        pytest.skip("no node")
    done = subprocess.run([node, "-e", program], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def _numbers() -> str:
    grunn = (SRC / "grunn.js").read_text("utf-8")
    return "const " + grunn[grunn.index("  nf = (n, d = 0) =>"):].split("\n  },", 1)[0].strip() + "};\n"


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
        "flere-bilder.js": ['mis > 0.5 ? (mis < 1000 ? "Under 1 000" : nf(Math.round(mis / 1000) * 1000)) + " årsverk mangler i " + y : "Hendene rekker i " + y', "mis = short(nw);",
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
            for found in re.findall(r"nf\( ?Math\.(?:round|floor)\([^;]{0,40}", _code(path.name)):
                assert found.startswith("nf(Math.round(mis / 1000) * 1000)"), f"{path.name}: {found}"


def test_what_has_no_date_is_not_given_one():
    if (SRC / "pyramide.js").is_file():
        code = _code("pyramide.js")
        assert "sessionOf()" not in code and "const L = D2.filter((d) => d != null).sort((p, z) => p - z); return { name, L, none: D2.length - L.length," in code
        assert "r.bill?.ev[0]?.[1] ?? null)" in code and "return m ? num(m[1]) : null;" in code and 'nf(q.none) + " uten dato"' in code
    if (SRC / "lovstabel.js").is_file():
        code = _code("lovstabel.js")
        assert '(yearOf(X.t) < euFrom() ? "venter: sjekket fra " + euFrom() : nf(e2.w) + " venter")' in code, "nothing is said to wait in the years no one has looked at"
        assert "venter på Norge" not in code
