"""The columns AI or a program filled, by name, and the years of the state's money (issue #1153)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
# file: the headings whose column AI filled ("ki") or a program found ("pr"), as they stand in the code, and how many times.
AI = {
    "flater.js": {'bY("Kroner i {Y}")': 1, '"Tjenester"': 1},
    "temaer.js": {'"Største brukergruppe"': 2, '"Brukere til 2040"': 2, '"Området koster"': 1, '"Regnskapsområde"': 1, '"Tjenester på nettsiden"': 1, "s": 1},
    "samme-tid.js": {'"Tjenester bak"': 1, '"KI spør"': 1},
    "strommer.js": {'"Tjenester"': 1},
    # PCOL is "Hos valgt kommune" and OCOL "Rollen til valgt organ" (hvem-hvor.js)
    "rader.js": {'"Tema"': 1, "PCOL": 1},
    "hvem-hvor.js": {"OCOL": 1, '"Offentlige organer"': 1, '"Tema"': 1, "PCOL": 1},
}
FOUND = {"temaer.js": {'"Mulige plikter for kommuner"': 2}, "samme-tid.js": {'"Mulige plikter"': 1},
         "rader.js": {'"Endrer"': 1, '"Kan angå kommuner"': 1}, "hvem-hvor.js": {'"Brukergrupper"': 1}}


def _code(name: str) -> str:
    text = re.sub(r"/\*.*?\*/|(?<![:\"'\w])//[^\n]*", "", (SRC / name).read_text("utf-8"), flags=re.S)
    return re.sub(r"\s+", " ", text)


def _columns(code: str) -> list[tuple[str, str]]:
    """Each column's heading and what is said of it: from where it begins to where the next one does."""
    starts = [(m.start(), m[1] or m[2]) for m in re.finditer(r'\b(?:num1|kc|n2|dy)\( ?("[^"]*")|[{,] h: (bY\("[^"]*"\)|"[^"]*"|\w+)', code)]
    return [(name, code[at:end]) for (at, name), (end, _) in zip(starts, [*starts[1:], (len(code), "")], strict=False)]


def _marked(mark: str) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for path in sorted(SRC.glob("*.js")):
        for name, said in _columns(_code(path.name)):
            if re.search(rf"\b{mark}: 1\b", said):
                out.setdefault(path.name, {}).setdefault(name, 0)
                out[path.name][name] += 1
    return out


def test_the_columns_ai_or_a_program_filled_are_marked_each_by_name():
    """Parts come in over several pull requests: a file that is not here yet is not asked about."""
    here = {p.name for p in SRC.glob("*.js")}
    assert _marked("ki") == {f: names for f, names in AI.items() if f in here}
    assert _marked("pr") == {f: names for f, names in FOUND.items() if f in here}


def test_a_column_copied_to_another_surface_keeps_what_it_says_of_itself():
    """The whole of ``via`` as it stands, so that nothing before or after can take the mark away."""
    code = _code("temaer.js")
    copy = code[code.index("via = (s, R) =>"):]
    assert copy[: copy.index("}); for (const s of U)")] == (
        "via = (s, R) => share.forEach((c) => { if (!has(s, c.h)) s.cols.push({ ...c, role: undefined, t: undefined, mo: undefined, off: 1, "
        "v: (r) => { const d = R(r); return d ? c.v(d) : null; }, "
        'f: (r) => { const d = R(r); return d ? (c.f ? c.f(d) : c.v(d) == null ? "–" : nf(c.v(d))) : "–"; }, }); ')
    if (SRC / "rader.js").is_file():
        assert "ki: c.ki, pr: c.pr," in _code("rader.js")


# Every year that stands in the text of the parts below, and why it may. A year of the state's money is never one of them.
YEARS = {
    "flater.js": {
        # from when a source tells something
        '" EU-regler fra 2024 til nå er ikke nevnt i noen norsk regel. De berører "', '"EU-regler som venter er bare sjekket fra 2024"', '"2024-01-01"',
        '" Fram til 2018 er det meste av skatten fra selskaper regnet med hos folk, for budsjettet skiller dem ikke."',
        # the three years of Statistics Norway's occupations
        '"2023"', '"2024"', '"2025"', '" siden 2023"', '"Endring siden 2023"', '" milliarder kroner i administrasjon i 2025."', '" årsverk i 2025."',
        '" administrative yrker har økt mer enn 20 prosent siden 2023. All administrasjon økte "',
        '" årsverk i stat, fylker og kommuner i 2025. All administrasjon koster "',
        # when AI wrote it, and the name of a source with its address
        '"27. desember 2026"', '"desember 2026"', '"Statsbudsjettet 2027"',
        '"https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did=40037588&p=200447"',
    },
    # Statistics Norway's population: registered in 2026, projected after it
    "temaer.js": {
        '"2026"', '"2040"', '"80 år og eldre i 2040"', '"80+ i 2026"', '"80+ i 2040"', '"Brukere til 2040"', '"Folketall til 2040"', '"Innbyggere 2026"',
        '"Endringen fra 2026. SSBs framskriving, hovedalternativet."',
        '"Endringen i den samme gruppen fram til 2040, hvis hver alder bruker tjenesten som i dag. SSBs framskriving."',
        '"Den største gruppen som bruker en tjeneste loven regulerer, i 2026. SSBs brukertall, og bare for noen store tjenester. Samme person kan være talt flere '
        'ganger på sykehus. KI har koblet lovene til tjenestene."',
    },
    "start.js": set(), "detaljer.js": set(), "bildet.js": set(), "grunn.js": set(),
    "kart-tall.js": {
        # Statistics Norway's population: the bydeler since 2016, the kommuner from 2026
        '"Bydeler som fikk nye grenser etter 2016, har ikke tall."', '"Endring i folketallet siden 2016"', '"Endring i folketallet siden 2026"',
        '"SSBs framskriving, hovedalternativet. 2026 er registrert."',
        # from when Norsk Lovtidend is read, and the names and addresses of two sources
        '"De vi har funnet i Norsk Lovtidend fra 2001. Noen kan være opphevet."', '"Statsbudsjettet 2027"',
        '"https://www.regjeringen.no/no/dokumenter/rundskriv-h-326-statsbudsjettet-for-2027-det-okonomiske-opplegget-for-kommuner-og-fylkeskommuner/id3198347/"',
        '"https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did=40037577&p=200450"',
    },
    # when AI tied the solutions to the services, and the month of KS Digital's own list
    "losninger.js": {
        '"28. desember 2026"',
        '"KS Digitals nettsider og oversikt fra august 2026, GitHub, Felles datakatalog, Altinn og prototypene våre. KI har koblet løsningene til tjenestene."',
    },
    "vindu.js": {'"forskrift/2013-10-15-1214"', '"forskrift/2020-06-22-2122"'},   # two regulations by their numbers
    "forslag.js": {'"28. desember 2026"', '"http://www.w3.org/2000/svg"'},   # when AI wrote it
    "tabell.js": {'", desember 2026). Ikke validert. "', '"1999-12-31"', '"Før 2000"'},   # when AI wrote it, and a choice of period
    # the periods one can choose: of the model, the projection, the occupations and all paid work
    "tilstand.js": {
        '"2000-12-31"', '"2016-12-31"', '"2016–2026"', '"2023–2025"', '"2024-12-31"', '"2024–2025"', '"2025-12-31"', '"2026-12-31"', '"2026–2060"',
        '"2040"', '"2040-12-31"', '"2046-12-31"', '"Fra 2000"', '"Fra 2026"', '"Fram til 2040"', '"Målt, til 2025"', '"http://www.w3.org/2000/svg"',
    },
    "tidslinje.js": {'"http://www.w3.org/2000/svg"', '"2050"'},   # a name every drawing has, and the last year of the thousand people
    "kart.js": set(),
    "kart-lag.js": {'"http://www.w3.org/2000/svg"'},
    # Statistics Norway's projection for 2040, and the population the column is named after
    "olje.js": {
        '"2040"', '"Innbyggere 2026"', '"80 år og eldre i 2040"', '" kommuner får minst 12 % over 80 år i 2040"',
        '" kommuner blir minst 12 prosent av innbyggerne 80 år eller eldre i 2040, i SSBs hovedalternativ. I dag gjelder det "',
    },
    # from when EU's rules are read
    "rader.js": {'"EU-regler fra 2024 til nå"'},
    "trykk.js": {
        '"Vedtatt i EU fra 2024 til nå. Ingen norsk lov eller forskrift viser til dem ennå. Noen kan være uten betydning for Norge. Nyeste først."',
        '"desember 2026"',   # when AI tied the services to the laws
    },
    "hvem-hvor.js": {'"SSBs gruppering av kommuner som ligner i størrelse og økonomi. Grupperingen fra 2020, brukt på dagens kommuner."'},   # the grouping's own year
    "vindu-ramme.js": set(),
    "kart-filter.js": set(),
    # the same column names, and the day AI wrote the questions
    "sporsmal.js": {
        '"18–66 år i 2040"', '"28. desember 2026"', '"80+ i 2026"', '"80+ i 2040"', '"Brukere til 2040"', '"EU-regler fra 2024 til nå som ingen norsk regel viser til ennå. Noen kan være uten betydning for Norge."', '"Folketall til 2040"', '"Innbyggere 2026"', '"Under 18 år i 2026"', '"Under 18 år i 2040"',
    },
}
NUMBERS = {"flater.js": ["2023", "2025"], "temaer.js": ["2026", "2040"], "olje.js": ["1996"], "grunn.js": ["2014"], "kart-filter.js": ["2015"]}   # the number of the petroleum law, where days are counted from, and the first year of the bydeler's incomes
STRING = r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`"
BY = 'const bY = (text) => text.replaceAll("{Y}", DATA.money.years.at(-1)).replaceAll("{Y-1}", DATA.money.years.at(-1) - 1);'


def test_the_years_of_the_money_come_from_the_data():
    """{Y} is the last budget year in the data and {Y-1} the one before. Any other year in the text is on the list above, with its reason."""
    assert BY in _code("start.js")
    here = {p.name for p in SRC.glob("*.js")} - {"sim_model.js"}
    assert here <= set(YEARS), f"no list of years for {sorted(here - set(YEARS))}"
    for name, allowed in YEARS.items():
        code = _code(name)
        said = {text for text in re.findall(STRING, code) if re.search(r"(?:19|20)\d\d", text)}
        assert said == allowed, f"{name}: {sorted(said ^ allowed)}"
        assert re.findall(r"\b(?:19|20)\d\d\b", re.sub(STRING, '""', code)) == NUMBERS.get(name, []), name
        if name == "flater.js":   # a list of years is as long as the data says
            assert not re.search(r"Math\.(?:min|max)\((?:1[1-9]\b|[^;]{0,60}?, 1[1-9]\))|clamp\([^;]{0,60}?, 0, 1[1-9]\)", code), name


def test_the_states_money_is_never_called_accounts():
    """The figures are what Stortinget adopted, for every year. "Regnskapsområde" and the kommuner's own accounts are something else."""
    for path in sorted(SRC.glob("*.js")):
        for text in re.findall(STRING, _code(path.name)):
            assert not re.fullmatch(r"[\"'`]\s*Regnskap(?:et)?\s*[\"'`]", text) and not re.search(r"årene før er regnskap|[Rr]egnskap(?:et)? (?:til og med|for (?:20|\{Y))|for regnskapet", text), f"{path.name}: {text}"


def test_the_column_of_money_stands_under_the_economy():
    """The group goes by the column's name, so the years must be in the list of names before the first column is asked for its group."""
    begins = _code("temaer.js").split("function addAspects() { if (!KOM) return; ", 1)[1]
    assert begins.startswith("fillYears(GMAP); ")
    if not (node := shutil.which("node")):
        pytest.skip("no node")
    themes, start = (SRC / "temaer.js").read_text("utf-8"), (SRC / "start.js").read_text("utf-8")
    program = ("const DATA = {money: {years: [2030, 2031]}};\n" + start[start.index("const bY ="):] + themes[: themes.index("let KOM = null")]
               + themes[themes.index("const aspOf ="): themes.index("function addAspects()")]
               + "fillYears(GMAP);\nconst own = {a: '{Y}', get b() { return '{Y}'; }, c: {'Kroner i {Y}': ['{Y-1}', 1]}}; fillYears(own);\n"
               "console.log(JSON.stringify([['Kroner i 2031', 'Fra 2030', 'Endring fra 2030', 'Budsjett 2031', 'Kroner i 2027'].map((h) => aspOf({h})), own.a, own.b, own.c]))")
    done = subprocess.run([node, "-e", program], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [["Økonomi"] * 4 + ["Annet"], "2031", "{Y}", {"Kroner i 2031": ["2030", 1]}]


def test_today_and_what_follows_from_it_are_never_typed_in():
    for path in sorted(SRC.glob("*.js")):
        code = _code(path.name)
        assert not re.search(r'setToday\(\s*["\'`]|\b(?:TODAY|YA|Y5|Y10|Y20|NY|OLD) = num\(\s*["\'`]', code), path.name
        for text in re.findall(STRING, code):
            assert not re.search(r"Hentet \d|\b[Dd]e \d+ departement|gjelder? fra 1\. januar 20|endres 1\. januar 20", text), f"{path.name}: {text[:80]}"
    assert code_of_today("grunn.js") == {"TODAY": "num(day)", "NY": 'num((m === 1 ? y : y + 1) + "-01-01")', "OLD": 'num(y - 29 + "-01-01")'}


def code_of_today(name: str) -> dict[str, str]:
    """What the days are worked out from, in ``setToday``."""
    return {m[1]: m[2] for m in re.finditer(r"\b(TODAY|NY|OLD) = (.+?);", _code(name))}


def test_a_limit_ai_chose_says_so():
    if not (SRC / "olje.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("olje.js")
    for limit in ("Grensen på 12 prosent er KIs valg.", "Grensen på 3 prosent er KIs valg."):
        assert code.count(limit) == 1
    assert '["2040"] >= 12' in code and "?? 99) < 3" in code


def test_a_layer_on_the_map_says_when_it_was_read():
    if not (SRC / "kart-lag.js").is_file():
        pytest.skip("comes with a later part")
    layers, page = _code("kart-lag.js"), _code("kart.js")
    assert 'dayRead = (d) => (d ? "Lest " + say(num(d)) + "." : "Vi mangler dato for når det ble lest.")' in layers
    assert 'el("div", {}, "Kartet: ", out(src[1], src[0]), ". ", lagRead(k))' in layers and "lagRead(o.k)" in layers
    assert "dayRead(fare[code]?.read || MAP.read)" in page and 'lagRead("flood")' in page
    # where the days come from, and what is said when a layer did not come
    assert 'lagRead = (k) => dayRead(HAZ4.includes(k) ? MAP?.read : ABOUT?.outside_read_on);' in layers and "read: m.read," in page
    assert 'NOLAG.has(k) ? "Dette laget mangler akkurat nå. " : "Henter … "' in layers and "NOLAG.add(k);" in layers
    assert "mx = wide ? most(\"k\") : lev === \"b\" ? most(\"b\")" in page, "the size of a sign follows the largest kommune in the data"
