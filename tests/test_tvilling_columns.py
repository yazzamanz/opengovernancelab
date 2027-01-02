"""The columns AI or a program filled, by name, and the years of the state's money (issue #1153)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
# file: the headings whose column AI filled ("ki") or a program found ("pr"), as they stand in the code, and how many times.
AI = {
    "krav.js": {'"Hvor fast er kravet?"': 1, '"Hva som er annerledes"': 1},
    "borger.js": {'"Lite fornøyd med livet"': 1, '"Feil funnet av KI"': 1},
    "flater.js": {'bY("Kroner i {Y}")': 1, '"Tjenester"': 1},
    "temaer.js": {'"Mulige plikter for kommuner"': 2, '"Største brukergruppe"': 2, '"Brukere til 2040"': 2, '"Området koster"': 1, '"Regnskapsområde"': 1, '"Tjenester på nettsiden"': 1, "s": 1},
    "samme-tid.js": {'"Tema"': 1, '"Tjenester bak"': 1, '"Mulige plikter"': 1, '"KI spør"': 1},
    "strommer.js": {'"Tjenester"': 1, '"Feil funnet av KI"': 1},
    "roller.js": {"h": 1},   # the four roles
    # PCOL is "Hos valgt kommune" and OCOL "Rollen til valgt organ" (hvem-hvor.js)
    "rader.js": {'"Tema"': 1, "PCOL": 1},
    "hvem-hvor.js": {"OCOL": 1, '"Offentlige organer"': 1, '"Tema"': 1, "PCOL": 1},
}
# AI's own words and scores on a surface that is AI's: under the table they have the model and the day of that surface, not those of the whole page.
OWN = {
    # Issue #1399: the counts the burden is made of, the hours and the proposal stood without a mark beside sums that had one.
    "borger.js": {f'"{h}"': 1 for h in ("Livsfase", "Valgt av", "Byrde for én", "Forslaget", "Skjemaer", "Organer", "Oppgis på nytt", "Sjekkes dobbelt", "Byrde i året", "Timer i året", "Koordineringer",
                                        "Skjemaer i året", "Overleveringer i året", "Dobbeltsjekk i året", "Tjenester", "Lover og forskrifter")},
    "forbedring.js": {'"Steg i året"': 1, '"Vekt"': 1},
    "forbedring-sak.js": {'"Hvordan den henger sammen"': 1},
    "strommer.js": {'"Hva saken er"': 1},
    "landet.js": {'"Bedre eller dårligere"': 1},
}
FOUND = {"flater.js": {'"Departement"': 1}, "strommer.js": {'"Kan angå kommuner"': 1}, "temaer.js": {'"Mulige plikter for kommuner"': 2}, "samme-tid.js": {'"Mulige plikter"': 1},
         "rader.js": {'"Endrer"': 1, '"Kan angå kommuner"': 1}, "hvem-hvor.js": {'"Brukergrupper"': 1}, "forenkling.js": {'"Hva er funnet"': 1, '"Tegn på samme regel"': 1}}


def _code(name: str) -> str:
    text = re.sub(r"/\*.*?\*/|(?<![:\"'\w])//[^\n]*", "", (SRC / name).read_text("utf-8"), flags=re.S)
    return re.sub(r"\s+", " ", text)


def _columns(code: str) -> list[tuple[str, str]]:
    """Each column's heading and what is said of it: from where it begins to where the next one does."""
    starts = [(m.start(), m[1] or m[2]) for m in re.finditer(r'\b(?:num1|kc|n2|dy|num|many)\( ?("[^"]*")|[{,] h: (bY\("[^"]*"\)|"[^"]*"|\w+)', code)]
    return [(name, code[at:end]) for (at, name), (end, _) in zip(starts, [*starts[1:], (len(code), "")], strict=False)]


def _marked(mark: str, value: int = 1) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for path in sorted(SRC.glob("*.js")):
        for name, said in _columns(_code(path.name)):
            if re.search(rf"\b{mark}: (?:{value}\b|dutyKi\(\))", said):   # the count of duties is AI's where AI found some of it (issue #1264)
                out.setdefault(path.name, {}).setdefault(name, 0)
                out[path.name][name] += 1
    return out


def test_the_columns_ai_or_a_program_filled_are_marked_each_by_name():
    """Parts come in over several pull requests: a file that is not here yet is not asked about."""
    here = {p.name for p in SRC.glob("*.js")}
    assert _marked("ki") == {f: names for f, names in AI.items() if f in here}
    assert {f: names for f, names in _marked("ki", 2).items() if f in OWN} == {f: names for f, names in OWN.items() if f in here}
    assert _marked("pr") == {f: names for f, names in FOUND.items() if f in here}


def test_a_column_copied_to_another_surface_keeps_what_it_says_of_itself():
    """The whole of ``via`` as it stands, so that nothing before or after can take the mark away."""
    code = _code("temaer.js")
    copy = code[code.index("via = (s, R) =>"):]
    assert copy[: copy.index("}); for (const s of U)")] == (
        "via = (s, R) => share.forEach((c) => { if (!has(s, c.h)) s.cols.push({ ...c, role: undefined, t: undefined, mo: undefined, off: 1, "
        "v: (r) => { const d = R(r); return d ? c.v(d) : null; }, "
        "...(c.uw ? { uw: [ c.uw[0], (r) => { const d = R(r); return d ? c.uw[1](d) : null; }, ], } : {}), "   # the word beside a number, for the spreadsheet (issue #1321)
        'f: (r) => { const d = R(r); return d ? (c.f ? c.f(d) : c.v(d) == null ? "–" : nf(c.v(d))) : "–"; }, }); ')
    if (SRC / "rader.js").is_file():
        assert _code("rader.js").count("ki: c.ki, pr: c.pr,") == 2


# Every year that stands in the text of the parts below, and why it may. A year of the state's money is never one of them.
YEARS = {
    "nedlasting.js": set(),
    "sok.js": set(),
    "flater.js": {
        # from when a source tells something
        '" Fram til 2018 er det meste av skatten fra selskaper regnet med hos folk, for budsjettet skiller dem ikke."',
        # the first year the budget has the tax from companies apart from people's, said on the picture that year
        '"Skilt ut i 2019"',
        # the three years of Statistics Norway's occupations
        '"2023"', '"2024"', '"2025"', '" siden 2023"', '"Endring siden 2023"', '" milliarder kroner i administrasjon i 2025."', '" årsverk i 2025. KI har valgt hvilke yrker som hører til."',
        '" administrative yrker har økt mer enn 20 prosent siden 2023. All administrasjon økte "',
        '" årsverk i stat, fylker og kommuner i 2025. All administrasjon koster "',
        # where the occupations are from, and which years
        '"SSB tabell 11418 og 09174, 2023–2025. Kronene per yrke er vårt regnestykke: lønnskostnaden i staten og i kommunene er delt på yrkene etter årsverk og gjennomsnittslønn. SSB holder tilbake små yrker, så årsverkene er litt for få. SSB merker de siste årene i 09174 som foreløpige. KI har sortert yrkene i grupper."',
        # when AI wrote it (each ministry's decision in Stortinget comes from the data: issue #1310)
        '"29. desember 2026"',
    },
    # Statistics Norway's population: registered in 2026, projected after it
    "temaer.js": {
        '"2026"', '"2040"', '"80 år og eldre i 2040"', '"80+ i 2026"', '"80+ i 2040"', '"Brukere til 2040"', '"Folketall til 2040"', '"Innbyggere 2026"',
        '"Endringen fra 2026. SSBs framskriving, hovedalternativet."',
        '"Endringen i den samme gruppen fram til 2040, hvis hver alder bruker tjenesten som i dag. SSBs framskriving."',
        '"Den største gruppen som bruker en tjeneste loven regulerer, i 2026. SSBs brukertall, og bare for noen store tjenester. Samme person kan være talt flere '
        'ganger på sykehus. KI har koblet lovene til tjenestene."',
    },
    "krav.js": {
        # the acts are read from this year on (docs/contract), the days AI wrote the rows and the ties of the grant changes, and the editions of the ministry's table that could not be fetched
        '"30. desember 2026"',
        '"31. desember 2026"',
        '"Krav i lov, forskrift og rundskriv, rapportering til staten, og det som er endret siden 2024."',
        '"Tabellen viser alle krav Stortinget har endret siden 2024, de nyeste først. Trykk på en stolpe i bildet for å se kravene bak den."',
        '"Tabellene for 2025 og 2026 er ikke med, fordi vi ikke har fått hentet dem."',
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
        '"Oppgaveregisteret, Altinns ressursregister, Digdirs oversikt over fellesløsninger, KS Digitals nettsider og oversikt fra august 2026, GitHub, Felles datakatalog og prototypene våre. KI har koblet løsningene til tjenestene."',
    },
    "vindu.js": {'"forskrift/2013-10-15-1214"', '"forskrift/2020-06-22-2122"'},   # two regulations by their numbers
    # when AI wrote the questions on this page; and what is said of the data's own marks when om.json has none ("desember 2026", and in the files below)
    "forslag.js": {'"28. desember 2026"', '"desember 2026"', '"http://www.w3.org/2000/svg"'},   # when AI wrote it
    "bilde-tabell.js": set(), "forbedring.js": set(), "forbedring-vekter.js": {'"2026-12-29"'}, "forbedring-sak.js": {'"http://www.w3.org/2000/svg"'}, "senere.js": {'"29. desember 2026"'},
    "tabell.js": {'"1999-12-31"', '"Før 2000"'},   # a choice of period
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
        '"2040"', '"Innbyggere 2026"', '"80 år og eldre i 2040"', '" kommuner får minst 12 % på 80 år og eldre i 2040"',
        '" kommuner blir minst 12 prosent av innbyggerne 80 år eller eldre i 2040, i SSBs hovedalternativ. I dag gjelder det "',
    },
    "rader.js": set(),
    "analyse.js": {'"http://www.w3.org/2000/svg"'}, "analyse-regne.js": set(),
    # the years Statistics Norway gives a low and a high alternative for
    "analyse-figur.js": {'"http://www.w3.org/2000/svg"', '", for 2030, 2040 og 2050. Vi har trukket rette linjer mellom dem"'},
    "analyse-flater.js": set(),
    # the classes of the year a rule was made, and the first and last of the three years of Statistics Norway's occupations
    "analyse-variabler.js": {'"Før 1980"', '"1980–1999"', '"2000–2009"', '"2010–2019"', '"2020 eller senere"', '"Endring i lønnskostnad fra 2023 til 2025"'},
    "analyse-flater-figur.js": set(),
    "analyse-velg.js": set(),
    "analyse-kommune.js": {'"2040"'},   # the year ahead the divisions and the questions look to
    "trykk.js": set(),
    "hvem-hvor.js": set(),
    "vindu-ramme.js": set(), "tilbake.js": set(),
    "folk.js": set(),
    "pyramide.js": set(),
    # the days AI found the faults, wrote the drafts and made the assumptions, and the year the climate act counts cuts in emissions from
    "strommer.js": {'"Kutt i utslipp siden 1990"', '"27. desember 2026"'},
    "flere-valg.js": set(), "roller.js": set(), "reise.js": set(), "reise-rom.js": set(), "reise-hus.js": set(), "reise-folk.js": {'"http://www.w3.org/2000/svg"'},
    "liv-data.js": set(), "liv-elv.js": set(), "liv-byrde.js": set(), "liv-proto.js": set(), "borger.js": set(), "livskvalitet.js": {'"http://www.w3.org/2000/svg"'}, 
    # the laws by their own names in Lovdata's packs
    "liv-full.js": set(),
    "liv-dod.js": {f'"{law}"' for law in ("l1935-06-07-2", "l1996-06-07-32", "l2005-06-03-37", "l2019-06-14-21")},
    "liv-hjelp.js": {f'"{law}"' for law in ("f1997-04-15-318", "f1997-04-15-320", "f1997-04-15-322", "f1997-04-18-337", "f2011-12-16-1256", "f2014-05-16-648", "f2014-06-25-865", "f2016-03-18-264")},
    "liv-sykt.js": {f'"{law}"' for law in ("l1997-02-28-19", "l2011-06-24-30", "l1999-07-02-63", "l1999-07-02-64", "f2015-06-25-793", "f2011-12-16-1256", "f2003-03-07-290")},
 "liv.js": {'"http://www.w3.org/2000/svg"'},
    "verktoy.js": set(), "telling.js": set(),
    # when AI tied the services to the pages and rules and found the faults, and the year of the projection the kommuner plan for
    "kommune.js": {'"http://www.w3.org/2000/svg"', '"27. desember 2026"', '"2040"', '" % til 2040"', '"er 80 år eller eldre i 2040, "'},
    "samme-tid.js": {'"http://www.w3.org/2000/svg"'},
    # the month of KS Digital's own list, and the day AI wrote the bases to build from, said until om.json is read (issue #1421)
    "vindu-innhold.js": {'"27. desember 2026"', '"22. desember 2026"',
                         '". Kilden er KS Digitals oversikt fra august 2026. Der står hva kommunen har oppgitt for opplysninger fra Skatteetaten, ikke alle systemene den har."'},
    "om-sloyfe.js": set(),
    # what the owner has said of the project's plan, the year of a report, the name of a document, and when AI wrote the part about privacy
    "om.js": {
        '"1. januar 2027"', '" (2024, side 17 og 18, på engelsk)."', '"31. desember 2026"', '"28. desember 2026"', '"http://www.w3.org/2000/svg"', '"Forslaget til Digdir, mars 2026 (PDF)"',
        '"Dette er en betaversjon. Ingen jurist har kontrollert innholdet, og løsningen er ikke prøvd ut med kommuner og departementer ennå. En ferdig versjon er planlagt til andre halvår 2027."',
    },
    "lovstabel.js": {'"http://www.w3.org/2000/svg"'},
    # the laws that hold for each service, by their numbers
    "flere-bilder.js": {f'"{number}"' for number in (
        "2005-06-17-64", "2023-06-09-30", "2003-07-04-84", "2024-03-08-9", "2021-06-18-97", "2011-06-24-30", "1999-07-02-63", "1999-07-02-61", "1999-07-02-62")},
    "kart-filter.js": set(),
    "forenkling.js": {'"29. desember 2026"'},   # when AI wrote the proposals
    # when AI wrote what the figures mean, the last year Statistics Norway projects, and the years of the pandemic, which are said to be unusual
    "landet.js": {'"31. desember 2026"', '"http://www.w3.org/2000/svg"', '"Hvem skal gjøre jobben i 2040?"', '"2020"', '"2021"', '"Noen av tallene måles fra 2020 eller 2021. Da var det korona, og mye var uvanlig."'},
    "sprak.js": {'" (Claude Opus 5.6, December 2026). Not validated, and some texts are still in Norwegian. The Norwegian text applies."'},   # when AI translated the page
    # the same column names, and the day AI wrote the questions
    "sporsmal.js": {
        '"18–66 år i 2040"', '"28. desember 2026"', '"30. desember 2026"', '"80+ i 2026"', '"80+ i 2040"', '"Brukere til 2040"', '"Folketall til 2040"', '"Innbyggere 2026"', '"Under 18 år i 2026"', '"Under 18 år i 2040"',
    },
}
NUMBERS = {"pyramide.js": ["2023"], "flere-bilder.js": ["2030", "2035", "2050"], "flater.js": ["2023", "2025", "2019", "2019"], "temaer.js": ["2026", "2040"], "olje.js": ["1996"], "grunn.js": ["2014"], "analyse-variabler.js": ["1979", "1999", "2009", "2019", "1999", "2023", "2025"]}   # the year the money for Ukraine became a group of its own, the years of the goals in the climate act, the number of the petroleum law and where days are counted from
STRING = r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`"
BY = 'const bY = (text) => text .replaceAll("{Y}", DATA.money.years.at(-1)) .replaceAll("{Y-1}", DATA.money.years.at(-1) - 1) .replaceAll("{EU}", () => euFrom()) .replaceAll("{ROBEK}", () => (rbOn() ? "ROBEK per " + rbOn() : "ROBEK"));'


def test_the_years_of_the_money_come_from_the_data():
    """{Y} is the last budget year in the data and {Y-1} the one before. Any other year in the text is on the list above, with its reason."""
    assert BY in _code("start.js")
    here = {p.name for p in SRC.glob("*.js")} - {"sim_model.js"}
    assert here <= set(YEARS), f"no list of years for {sorted(here - set(YEARS))}"
    for name, allowed in YEARS.items():
        code = _code(name)
        # A quotation mark outside a text, as in /"/g, would turn text and code around for the rest of the file: write \x22 there.
        assert not re.search("[\"'`]", re.sub(STRING, "", code)), name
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
    if not shutil.which("node"):
        pytest.skip("no node")
    themes, start = (SRC / "temaer.js").read_text("utf-8"), (SRC / "start.js").read_text("utf-8")
    program = ("const DATA = {money: {years: [2030, 2031]}}, rbOn = () => '1. des. 2030';\n" + start[start.index("const bY ="):] + themes[: themes.index("let KOM = null")]
               + themes[themes.index("const aspOf ="): themes.index("function addAspects()")]
               + "fillYears(GMAP);\nconst own = {a: '{Y}', get b() { return '{Y}'; }, c: {'Kroner i {Y}': ['{Y-1}', 1]}}; fillYears(own);\n"
               "console.log(JSON.stringify([['Kroner i 2031', 'Fra 2030', 'Endring fra 2030', 'Budsjett 2031', 'ROBEK per 1. des. 2030', 'Kroner i 2027'].map((h) => aspOf({h})), own.a, own.b, own.c]))")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [["Økonomi"] * 5 + ["Annet"], "2031", "{Y}", {"Kroner i 2031": ["2030", 1]}]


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


def test_the_map_keeps_the_first_kommune_name_for_position_and_label():
    """Brekken comes before Røros in the map file. Røros still matches by name when the table also shows Rosse."""
    if not shutil.which("node"):
        pytest.skip("no node")
    source = (SRC / "kart.js").read_text("utf-8")
    anchor = source[source.index("function firstKommuneName("): source.index("function readBase(")]
    unit = source[source.index("function unitOf("): source.index("function glyphs(")]
    # From data/kommune_spending.json and tvilling/base.json on 29 December 2026.
    program = anchor + unit + """
const DATA = {kom: {}}, r = {level: "k", code: "5025", name: "Røros - Rosse"};
const names = [["Brekken", 339068, 6950581, 1, 402, "5025"], ["Røros", 315384, 6941590, 1, 402, "5025"]];
console.log(JSON.stringify([kommuneAnchor(r, names).slice(0, 3), unitOf(r, {}).name, firstKommuneName("Sør-Varanger")]));"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [["Røros", 315384, 6941590], "Røros", "Sør-Varanger"]


def test_local_regulation_titles_use_the_first_name_in_both_languages():
    """The title in lok-56.json stays in Norwegian when the page is translated."""
    if not shutil.which("node"):
        pytest.skip("no node")
    from ogl_publish import english

    translate = english.change(SRC.parent)
    for change in (lambda _, text: text, translate):
        names = change("kart.js", (SRC / "kart.js").read_text("utf-8"))
        desk = change("samme-tid.js", (SRC / "samme-tid.js").read_text("utf-8"))
        first = names[names.index("function firstKommuneName("): names.index("function kommuneAnchor(")]
        title = desk[desk.index("function localRegulationTitle("): desk.index("async function buildMin(")]
        # LTII/forskrift/2006-05-11-559 and the names in data/kommune_spending.json.
        done = run_node(first + title + """
const law = "Forskrift om hundehold, Porsanger kommune, Finnmark.";
console.log(JSON.stringify([localRegulationTitle(law, "Porsanger - Porsángu - Porsanki"),
                            localRegulationTitle(law, "Hammerfest - Hámmerfeasta")]));""", timeout=30)
        assert done.returncode == 0, done.stderr[-800:]
        assert json.loads(done.stdout) == ["Forskrift om hundehold", "Forskrift om hundehold, Porsanger kommune, Finnmark."]


def test_saved_kommune_filters_keep_the_first_name_for_a_group_of_kommuner():
    several = _code("kart-filter.js")
    assert "names = C.map((c) => firstKommuneName(komName(c)));" in several
    assert "ks: [names[k]]" in several and "ks: names," in several and "vs: (r) => r.ks," in several


def test_a_layer_on_the_map_says_when_it_was_read():
    if not (SRC / "kart-lag.js").is_file():
        pytest.skip("comes with a later part")
    layers, page = _code("kart-lag.js"), _code("kart.js")
    assert 'dayRead = (d) => (d ? "Lest " + say(num(d)) + "." : "Vi mangler dato for når det ble lest.")' in layers
    assert 'el("div", {}, "Kartet: ", out(src[1], src[0]), ". ", lagRead(k))' in layers and "lagRead(o.k)" in layers
    assert "dayRead(fare[code]?.read || MAP.read)" in page and 'lagRead("flood")' in page
    # where the days come from, and what is said when a layer did not come
    assert 'dayRead(HAZ4.includes(k) ? MAP?.read : ABOUT?.outside_files?.["lag-" + k + ".json"] || ABOUT?.outside_read_on);' in layers and 'lagEd(ABOUT?.outside_editions?.["lag-" + k + ".json"])' in layers and "read: m.read," in page
    assert 'NOLAG.has(k) ? "Dette laget kom ikke fram. Slå det av og på for å prøve igjen. " : "Henter … "' in layers and "NOLAG.add(k);" in layers
    state = _code("tilstand.js")   # what is missing is named with its source, and with a reason only when the build has one
    assert 'm.what + (m.source ? " (" + m.source + ")" : "")' in state and '(layers ? " kartlag" : " kartlag og tall")' in state and '/lag-(?!ref|folk)|krets-|farekart/.test(m.file || "")' in state   # those two are figures
    assert 'const D = k === "oil" || KR[k] ? { L: [] } : LAG[k];' in layers, "the neighbourhoods say what to do, and not that they are on their way"
    assert 'not_read: "Vi fikk ikke dette fra kilden da dataene ble hentet.",' in state and '"": "Dette er ikke med i denne utgaven.",' in state
    assert "mx = wide ? most(\"k\") : lev === \"b\" ? most(\"b\")" in page, "the size of a sign follows the largest kommune in the data"


# Every window with details that holds what AI made ("ki") or what a program found ("pr"), so that what is downloaded from it says so too.
WINDOWS = {
    "trykk.js": {"money": "ki", "wait": "pr", "dept": "ki"},
    "hvem-hvor.js": {"org": "ki"},
    "kommune.js": {"tema": "ki", "kmreg": "ki"},
    # "": what is downloaded is a source's own figures and texts. What AI wrote or tied stands in the window with its own mark.
    "vindu-innhold.js": {"law": "", "svcid": "", "formid": "", "svc": "ki", "form": "", "feil": "ki", "bill": "", "sol": "ki", "lab": "ki", "qol": "lkWin", "row": "ki"},
    "forbedring.js": {"forb": "ki"},
    "samme-tid.js": {"sted": "", "kret": "", "byd": "", "tall": "", "ramme": "", "lok": "", "uts": ""},
}


def _windows(name: str) -> dict[str, str]:
    """What each window is made from: from its name to the next one's."""
    code = _code(name)
    starts = [(m.start(), m[1] or m[2]) for m in re.finditer(r"\bWT2\.(\w+) = async \(|(?<=[{,] )async (\w+)\(\w*\) \{", code)] if "WT2" in code else []
    return {window: code[at:end] for (at, window), (end, _) in zip(starts, [*starts[1:], (len(code), "")], strict=False)}


def test_what_is_downloaded_from_a_window_says_what_ai_made():
    """Rows copied out of a window lose the sign that stood beside them, so the window itself says it (rule 4)."""
    for path in sorted(SRC.glob("*.js")):
        windows = _windows(path.name)
        assert set(windows) == set(WINDOWS.get(path.name, {})), f"{path.name}: {sorted(windows)}"
        for window, code in windows.items():
            who = WINDOWS[path.name][window]
            if who == "lkWin":   # made in livskvalitet.js: SSB's figures, tied to events and rules by AI
                assert "return lkWin(x);" in code and "ai: [0, HOWQ, LDAY]," in _code("livskvalitet.js")
                continue
            by_ai = who == "ki"
            assert bool(re.search(r'\bname: [^{}]{1,60}, ai: (?:[VZ]\.mark,|r\.ai \? Z\.mark|\[ ?"", (?:r\.side === "out" \? )?"[^"]{30,})', code)) == by_ai, f"{path.name}: {window}"
            assert who != "pr" or (code.count('norske_regler_koblet_av: "Et program. Ikke validert."') == 1 and code.count("Et program har funnet hvilke norske regler de berører. Ikke validert.") == 1)
            assert who != "pr" or "kib(" not in code, f"{path.name}: {window}"
    if (SRC / "vindu-ramme.js").is_file():
        frame = _code("vindu-ramme.js")
        words = 'v.ai[1] + " " + kiWords(v.ai[2] || undefined, v.ai[3])'
        assert f"laget_av_ki: !!v.ai, ...(v.ai ? {{ ki: {words} }} : {{}})," in frame
        assert f'(v.ai ? "\\n\\n" + {words} + "." : "") +' in frame
        assert 'v.ai ? kib(v.ai[1], v.ai[2] || undefined, v.ai[3]) : null, el("h2", {}, v.name)' in frame


def test_the_rows_and_lists_ai_made_keep_their_mark_in_the_table_and_the_window():
    if not (SRC / "rader.js").is_file():
        pytest.skip("comes with a later part")
    rows, money = _code("rader.js"), _code("trykk.js")
    assert 'put(o, "feil", 7, { ai: 1, ' in rows, "the faults are AI's findings"
    assert '"Les om skjemaet" + (own.includes("skatteetaten.no/") ? " hos Skatteetaten" : "")' in _code("hvem-hvor.js"), "the publisher is named when the address is theirs"
    assert "if (org0) cols.push({ ...org0, off: 1, v: (r) => org0.v(r) });" in rows, "the whole column is copied, with its mark"
    assert 'kib("KI har koblet lovene til postene. Ikke kontrollert."), el("h3", {}, "Lover KI har koblet til postene")' in money


def test_the_years_of_the_bydeler_come_with_their_figures():
    if not (SRC / "kart-filter.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("kart-filter.js")
    assert "if (b2?.years) [" in code and "v[j].map((x, y) => [b2.years[y], x])" in code and "Object.entries(b2.of)" in code
    assert "euFrom = () => yearOf(DATA.eu.reduce((m, e) => (e[2] != null && e[2] < m ? e[2] : m), TODAY));" in _code("trykk.js")


def test_the_pictures_of_people_and_services_say_that_ai_chose_the_reckoning():
    """What each age uses and costs is SSB's; that it stays so, and which law stands behind a service, is AI's choice (rule 4). The words stand under
    the picture's heading, on a small screen too."""
    if not (SRC / "flere-bilder.js").is_file():
        pytest.skip("comes with a later part")
    more, folk = _code("flere-bilder.js"), _code("folk.js")
    assert 'sayMark = (what, how) => el("span", { class: "saym" }, kib(what), how ? el("small", { class: "kiw how" }, how) : null),' in more
    assert 'folkMark = () => (A.sim ? "" : sayMark("KI har valgt regnemåten. Tallene er SSBs.", HOW));' in more, "in SIM Norge the surface itself says it"
    assert 'HOW = "KI har valgt regnemåten: hver alder bruker det samme som i hele landet i dag, og én koster det samme som i snitt i hele landet.",' in more, "what AI chose, in the words one sees"
    said = {name: code[code.index(f"function {name}()"):] for name, code in (("drawCalc", more), ("drawCross", more), ("drawWeave", more), ("drawWork", more), ("folkLayout", folk))}
    marks = {"drawWeave": 'sayMark( "KI har koblet tjenestene til lovene og valgt regnemåten. Tallene er SSBs, og lovene er Lovdatas.", "KI har koblet lovene til tjenestene og valgt regnemåten.", ), );',
             "drawWork": 'sayMark( "KI har valgt regnemåten for årene etter " + last + ". Tallene fram til " + last + " er SSBs.", "KI har valgt regnemåten etter " + last + ".", )'}
    for name, code in said.items():
        own = code[: code.find(" function ", 10)]
        assert marks.get(name, "folkMark(),") in own, name


def test_the_years_of_the_people_and_the_work_come_with_their_figures():
    if not (SRC / "flere-bilder.js").is_file():
        pytest.skip("comes with a later part")
    more, folk = _code("flere-bilder.js"), _code("folk.js")
    assert "folkY = () => (FOLK && !FOLK.wait ? FOLK.y : yearOf(TODAY))," in more and "return { y: y0 + i, b," in folk and "function pathOf(code, y0 = FOLK.y)" in folk and 'pathOf("§", path[0].y)' in folk and "y: +d.y," in folk
    assert "years2(folkY(), folkY() + 24)" in more and "years2(+SIX.hours.from, folkY() + 24)" in more and "newClock();" in folk
    assert "perYear = (add(Object.values(T.hours)) / add(Object.values(T.fte))) * 1000," in more and "* 52 * o.pop) / perYear : 0)" in more
    # Without what each age pays and gets, "Ingen" would stand where the figure is missing: the picture says that it did not come.
    assert "if (!d.tax?.rate || !d.pen?.rate) throw new Error(" in folk and 'say: "Tallene om folk og tjenester kom ikke fram."' in folk


def test_the_goals_for_emissions_are_the_climate_acts_least():
    """Klimaloven §§ 3, 4 and 5 (lov/2017-06-16-60), read in Lovdata's pack: at least 55 percent, at least 70–75 and in the order of 90 to 95."""
    if not (SRC / "flere-bilder.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("flere-bilder.js")
    assert "GOALS = [ [2030, 55], [2035, 70], [2050, 90], ]," in code
    # The act says nothing of the years between, so the line there is never called what the act asks for.
    assert '"prosentpoeng over linjen mot klimalovens mål"' in code and not re.search(r"klimaloven krever", code)
    assert '"Klimaloven §§ 3–5 har mål for " + GOALS' in code and '". Linjen mellom dem har KI trukket."' in code


def test_no_one_is_said_to_pay_nothing_who_pays_something():
    """For a small kommune the tax of its oldest is a few million kroner. "Ingen" is said of nothing at all, and what is drawn is what the sum holds."""
    if not (SRC / "folk.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("folk.js")
    assert 'tw = T > 0 ? money(T) : "Ingen", e1 = T > 0 ? each2(T, ppl) : "",' in code
    assert "if (G2 > 0) parts.push(" in code and "...(G2 > 0 ? [[" in code and "1e8" not in code
    assert 'nf(n / 1e6, n < 1e7 ? 1 : 0) + " mill. kr"' in code, "a small sum is not rounded to 0"
    assert "[unit1, sum1] = sums(now.kr)," in code and "[unit1, sum1] = sums(add(L, (q) => q.n * q.v.one))," in _code("flere-bilder.js"), "nor are the sums beside each other"
    assert not re.search(r"nf\((?!n / 1e9)[^,()]*(?:\([^()]*\))?[^,()]* / 1e9", code), "a sum in billions is written by money or sums"
    assert "add(h, (id) => use.get(id)[k])" in code, "each is counted in the layer of their own age"


def test_what_is_copied_out_of_the_table_says_what_ai_and_programs_made():
    """The sign stays behind when rows are copied to a chat, a text file or a spreadsheet, so the headings and the names say it in words (rule 4)."""
    if not (SRC / "pyramide.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("pyramide.js")
    assert 'BYAI = " (laget av KI, ikke validert)", prOn = (c, rows) => c.pr && (!c.prIf || rows.some(c.prIf)), headW = (c, rows) => c.h + (c.ki ? BYAI : prOn(c, rows) ? " (funnet av et program, ikke validert)" : "");' in code
    text, sheet = code[code.index("function context()"): code.index("const HOMEURL")], code[code.index("function sheet()"): code.index("const PANE = ")]
    # The spreadsheet adds the unit to the heading and then gives it to headW, and so does a word beside a number (issue #1321)
    assert 'headU = (c, rows) => { const u = colUnit(c); return headW(u && !c.h.toLowerCase().includes(u.toLowerCase()) ? { ...c, h: c.h + ", " + u } : c, rows); };' in code
    assert sheet.count("V.flatMap((c) => [headU(c, L), ...(c.uw ? [headW({ ...c, h: c.uw[0] }, L)] : [])])") == 1
    for part, heads in ((text, "V.map((c) => headW(c, L))"), (sheet, "V.flatMap((c) => [headU(c, L)")):
        assert part.count(heads) == 1 and 'r.name + (r.ai && !A.mark ? BYAI : "")' in part and ".map((c) => c.h)" not in part
        assert 'A.mark[1] + " " + kiWords(A.mark[2] || undefined, A.mark[3])' in part, "a surface AI filled whole"
    assert '["Det som er merket KI: " + kiWords(WHEN, MIXED)]' in sheet and '" + MIXED + ") og ikke validert av et menneske.' in text
    folk = code[code.index("function folkTable()"): code.index("function sheet()")]
    assert '"KI har valgt regnemåten. " + kiWords() +' in folk and '(A.sim ? "Folketallet følger valgene i SIM Norge. " : "Folketallet er SSBs framskriving, hovedalternativet. ")' in folk


def test_the_picture_of_the_money_says_that_ai_sorted_it_and_that_it_is_the_budget():
    if not (SRC / "pyramide.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("pyramide.js")
    assert 'ribs.length ? sayMark("KI har sortert pengene etter hvem de kommer fra og går til. Beløpene er statens egne.", "KI har sortert pengene.") : "",' in code
    assert "if (A.river) coneKey();" in code, "on a small screen too"
    assert '(old ? DATA.money.years[0] : yy4) + (sm || lw > 180 ? ", vedtatt" : "")' in code, "adopted for every year, not only the last"
    assert "early = yearOf(S.t) < euFrom();" in code


def test_the_years_of_the_stack_of_laws_come_from_the_data():
    if not (SRC / "lovstabel.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("lovstabel.js")
    assert "stackY0 = () => DATA.money.years[0] - 1;" in code and "y0 = B.years[0] - 1," in _code("flater.js")
    assert "clamp(yearOf(S.t) - stackY0(), 0, DATA.stack[0][2].length - 1)" in code


def test_the_model_says_which_years_it_has():
    """SIM Norge begins and ends where the model does (``sim_model.js``), and no count of years is typed in beside it."""
    if not (SRC / "strommer.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("strommer.js")
    for said in ("KI har pekt på de mulige feilene og skrevet forslagene. Ingen jurist har sett på dem.", "KI har skrevet forslagene. Ingen jurist har lest dem.", "boenheter én gang, mener KI"):
        assert code.count(said) == 1
    assert "const { START, END, YEARS } = simModel," in code and "length: YEARS + 1 }" in code
    for name in ("strommer.js", "flere-valg.js"):
        assert not re.search(r"(?<![\w.])34(?![\w.])|\blength: 35\b", re.sub(STRING, "", _code(name))), name
    assert '"Den tynne streken er 2027' not in code and 'Den tynne streken er " + (START + 1) + "."' in code


def test_the_roles_say_that_ai_and_a_program_read_them():
    if not (SRC / "roller.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("roller.js")
    parts = {name: code[code.index(f"function {name}("):] for name in ("rolesTab", "lawRoles", "deptRoles")}
    for name, text in parts.items():
        own = text[: text.find(" function ", 10)] if " function " in text[10:] else text
        assert len(re.findall(r'\{ class: "aih" \}, kib\( ?"KI har [^"]+ Et program har funnet [^"]+"', own)) == 1, name
    assert 'sayMark( "KI har lest klagereglene og koblet tjenestene til lovene. Et program' in code
    assert '" av de " + nf(V.length) + " tjenestene"' in code


def test_a_layer_belongs_to_a_ministry_by_its_name():
    """The number of a ministry is its place in the data, and changes when one comes to or goes."""
    if not (SRC / "strommer.js").is_file():
        pytest.skip("comes with a later part")
    assert "over: LAYDEP[DATA.dep[m.d]] || []," in _code("strommer.js")


def test_the_kommunes_own_figures_have_the_years_of_the_data():
    if not (SRC / "kommune.js").is_file():
        pytest.skip("comes with a later part")
    desk, side = _code("kommune.js"), _code("samme-tid.js")
    assert 'yrs = (id) => KMD.f[id].y, yrsW = (id) => yrs(id)[0] + " til " + yrs(id).at(-1),' in desk
    assert "aar: yrs(id)," in desk and "aar: yrs(x.id)," in side and "yrs(id).forEach((y, j)" in side and "yr: () => yrs(KMD.t[0].f[0]).at(-1)," in side
    assert 'av inntektene i " + fdef("sparepenger")[7]' in desk
    assert "SZ = (z) => KMD.z[z]" in desk, "the groups by size are the data's"


def test_a_topic_shows_the_model_and_the_date_that_come_with_it():
    """Each topic has its mark in the data. ``kibT`` takes the model and the day out of it, and no topic's mark is given to ``kib`` as if it were a date."""
    if not (SRC / "kommune.js").is_file():
        pytest.skip("comes with a later part")
    desk, side = _code("kommune.js"), _code("samme-tid.js")
    assert not re.search(r"\bkib\([^()]*\.mark\)", desk + side) and (desk + side).count("kibT(") == 5
    if not shutil.which("node"):
        pytest.skip("no node")
    source = (SRC / "kommune.js").read_text("utf-8")
    one = source[source.index("  kibT = (what, mark) => {"): source.index("async function getKm")].strip().rstrip(";")
    program = f"const kib = (...a) => a, say = (d) => 'dag ' + d, num = (s) => s, {one};\nconsole.log(JSON.stringify([kibT('a', 'Forslag fra KI (Claude Opus 5.6, 6.2.2027). Ikke validert.'), kibT('a', '')]))"
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [["a", "dag 2027-02-06", "Claude Opus 5.6"], ["a"]]


def test_what_ai_tied_together_for_a_kommune_says_so_where_it_stands():
    if not (SRC / "kommune.js").is_file():
        pytest.skip("comes with a later part")
    desk, side = _code("kommune.js"), _code("samme-tid.js")
    for what in ("KI har koblet sidene og reglene til tjenestene og temaene. Tallene er kildenes egne.", "KI har koblet sidene til tjenestene.", "KI har koblet reglene til tjenestene.",
                 "KI har koblet tallene til lovene. Tallene er kildenes egne."):
        assert desk.count(f'kib("{what}", WHEN, MIXED)') == 1, what
    assert desk.count('kib("KI har koblet reglene til tjenestene. De mulige pliktene er " + dutyBy(), WHEN, MIXED)') == 1   # who found them, and when (issue #1264)
    assert 'kib("KI har koblet tallet til loven.", WHEN, MIXED), " Kravet står i "' in side
    assert 'row("a-s-" + DATA.services[j][4], 1, r.name, { ai: 1,' in side
    assert 'kib("KI har funnet feilen. Ordene fra loven er hentet fra kilden.", ...madeBy("six.json feil", "27. desember 2026"))' in desk


def test_what_is_missing_for_a_kommune_is_not_a_nought_or_a_no():
    if not (SRC / "kommune.js").is_file():
        pytest.skip("comes with a later part")
    desk = _code("kommune.js")
    assert 'r.level === "b" || r.robek == null ? "–" : r.robek ? "Ja" : "Nei"' in _code("olje.js") and "L.some((r) => r.robek != null) ?" in _code("olje.js")
    assert '["0", ""' not in desk and "].filter(Boolean); }" in desk
    assert desk.count('.sort().pop()]) : "–"') == 2 and ".sort().pop()] : 0" not in desk
    assert '? [nf(v, 1) + " %", "i sparepenger, av inntektene i "' in desk and "v != null ? [nf(v, 1)" in desk


def test_robek_is_said_only_with_the_day_of_the_list():
    """The register is one dated edition. A kommune that is not on it may have come on since, so without the day nothing is said."""
    if not (SRC / "kommune.js").is_file():
        pytest.skip("comes with a later part")
    code = {p.name: _code(p.name) for p in SRC.glob("*.js")}
    assert 'rbOn = () => (DATA.kom.robek_on ? say(num(DATA.kom.robek_on)) : ""),' in code["start.js"]
    assert "robek: rbOn() ? r[4] : null," in code["olje.js"] and '{ h: bY("{ROBEK}"), off: 1' in code["olje.js"]
    assert "M.rb == null || !rbOn() ? null : el(" in code["kommune.js"] and '"ROBEK-listen per " + rbOn() + ": "' in code["kommune.js"]
    # it is read from a copy, and the copy is named beside it (AGENTS.md rule 2)
    assert code["olje.js"].count("rbLink()") == 1 and code["olje.js"].count("rbFrom()") == 1 and code["kommune.js"].count("rbLink()") == 1 and 'tip: ROBEKIS + " " + rbFrom()' in code["temaer.js"]
    begins = code["start.js"]
    assert 'ROBEKBY = "Kommunal- og distriktsdepartementets liste";' in begins and 'ROBEKBY + ", lest fra kopien hos " + DATA.kom.robek_from[0]' in begins
    assert 'out(DATA.kom.robek_from[2], ROBEKBY), ", lest fra ", out(DATA.kom.robek_from[1], "kopien hos "' in begins, "the ministry's own list first, then the copy"
    said = [(name, m[0]) for name, text in code.items() for m in re.finditer(r"ROBEK-listen[^,;]{0,14}", text)]
    assert len(said) == 4 and all("rbOn()" in words or name in ("kommune.js", "krav.js") for name, words in said), said
    # «Krav fra staten» with a kommune locked says it as the desk does (issue #1356)
    assert "M?.rb == null || !rbOn()" in code["krav.js"] and '"ROBEK-listen per " + rbOn() + ": "' in code["krav.js"] and code["krav.js"].count("rbLink()") == 1
    assert not re.search(r"ubalanse|står (?:ikke )?på (?:listen|ROBEK)|\"ROBEK\",", " ".join(code.values()))


def test_what_was_not_read_is_not_counted_as_none():
    """The file of local regulations may fail to come, and some kommuner's pages were never read. Neither is a kommune with none."""
    if not (SRC / "kommune.js").is_file():
        pytest.skip("comes with a later part")
    desk, side = _code("kommune.js"), _code("samme-tid.js")
    everywhere = " ".join(_code(p.name) for p in SRC.glob("*.js"))
    assert everywhere.count('getF("lok-"') == 1 and '[c] || []; } catch { return null; } };' in desk
    assert 'lok ? nf(lok.length) : "Ikke lest"' in desk and 'L ? nf(L.length) : "Ikke lest"' in desk and desk.count(": notRead(),") == 2
    if (SRC / "vindu-innhold.js").is_file():
        assert "const L = await readLok(r.code);" in _code("vindu-innhold.js") and "!L ? notRead() : ulist(" in _code("vindu-innhold.js")
    several = _code("kart-filter.js")
    assert "noOwn: !own0," in side and "noOwn: P.some((p) => p.noOwn)," in several and 'A.noOwn && i === 2 ? "–" : nf(N[i])' in side
    assert ': !read ? "Ikke lest" : read < C.length ? "Ikke funnet hos de " + nf(read) + " vi har lest" : "Ikke funnet"' in several and "...(has ? [[nf(sum(" in several
    assert 'if (!own0) toast("Kommunens egne forskrifter kom ikke fram.' in side
    assert 'read ? nf(fnd.length) + " av " + nf(q.sv.length) : "Ikke lest"' in desk and "q.sv.length && read ? [" in desk and 'read ? "ikke funnet" : "ikke lest"' in desk
    assert 'svN ? nf(svN) : "–"' in desk and 'svcOf(i) ? [nf(svcOf(i)), "tjenester vi har funnet"' in desk
    assert 'none ? "Ikke lest" : "Ikke funnet"' in side and "none = !svcOf(i0);" in side


def test_a_small_gap_to_the_others_is_not_nought():
    if not (SRC / "kommune.js").is_file():
        pytest.skip("comes with a later part")
    assert 'pc = (x) => sg(x) + " %",' in _code("samme-tid.js"), "sg goes through nf, which never writes nought for something"
    assert 'g?.[1] == null ? "ikke oppgitt" : g[1] ? (g[1] > 0 ? "+" : "−") + krn(Math.abs(g[1]) * 1000) : "nei"' in _code("kommune.js")


def test_the_grant_for_each_resident_is_the_grant_divided():
    """``g[2]`` in the kommune's file is what Stortinget added, in thousands, by an equal sum for each resident. It is not the grant per resident."""
    if not (SRC / "kommune.js").is_file():
        pytest.skip("comes with a later part")
    desk = _code("kommune.js")
    assert '"Delt på innbyggerne i " + KS.now + ": ", el("b", {}, nf((g[0] * 1000) / r.people) + " kr")' in desk and "nf(g[2])" not in desk
    assert '"Endret fra regjeringens forslag i oktober: "' in desk and "Endret av Stortinget" not in desk, "a corrected error is part of it, and that was not Stortinget's"


def test_the_marks_get_their_models_and_dates_from_the_data():
    """om.json says who wrote each part and when. What is typed in stands only until it is read, and when it says nothing."""
    if not (SRC / "om.js").is_file():
        pytest.skip("comes with a later part")
    start = _code("om.js")
    read, years, surfaces = (start.index(what) for what in ('[WHEN, MIXED] = madeBy("data.json services", WHEN, MIXED);', "[QS, GMAP, ASET, ASRT].forEach(fillYears);", "U = surfaces()"))
    assert start.index("ABOUT = await aboutFile; if (ABOUT?.law_read_to) setToday(ABOUT.law_read_to);") < read < years < surfaces, "the day, the marks and the years are there before the first surface"
    asked = {part for path in SRC.glob("*.js") for part in re.findall(r'madeBy\( ?"([^"]+)"', _code(path.name))}
    assert asked == {"data.json services", "six.json feil", "six.json lab.laws", "six.json sim.assumptions", "six.json sol", "win.json tj.app", "win.json tj.bb", "lag-kabel.json links", "kom.json duty", "data.json occupations", "krav.json ", "krav.json g.r", "forenkling.json proposals", "forenkling.json signs"}
    if not shutil.which("node"):
        pytest.skip("no node")
    source = (SRC / "forslag.js").read_text("utf-8")
    program = ("let ABOUT = null; const say = (d) => 'dag ' + d, num = (s) => s;\n" + source[source.index("const madeBy ="): source.index("/* ---- What to look at first")] + """
const before = madeBy('a.json x', 'da', 'M');
ABOUT = {ai: [{file: 'a.json', part: 'x', written_on: '2027-01-02', generated_by: [{model: 'claude-opus-5-6'}, {model: 'Claude', version: 'Fable 5.2'}]},
              {file: 'a.json', part: 'x', written_on: '2027-02-03T10:00', generated_by: [{model: 'Claude Opus', version: '5.6'}, {model: 'program', version: '1'}]},
              {file: 'a.json', part: 'x', written_on: '2027-01-01'}, {file: 'a.json', part: 'y', written_on: null, generated_by: [{model: 'program', version: '1'}]}]};
console.log(JSON.stringify([before, madeBy('a.json x', 'da', 'M'), madeBy('a.json y', 'da')]));""")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [["da", "M"], ["dag 2027-02-03", "Claude Fable 5.2 og Claude Opus 5.6"], ["da", None]]


def test_the_power_across_the_border_has_the_years_and_the_day_of_the_file():
    if not (SRC / "om.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("om.js")
    assert 'if (!/^\\d{4}-01$/.test(raw.m0 || "")) throw new Error(' in code and "kY0 = () => +LAG.kabel.m0.slice(0, 4)," in code
    assert 'LAG.kabel.by = raw.by || KBY; LAG.kabel.since = raw.since || null;' in code and 'out(LAG.kabel.by[1], LAG.kabel.by[0] + " (målt flyt)")' in code
    assert 'const src = (k === "kabel" && LAG.kabel?.by) || src0;' in _code("kart-lag.js"), "the source under the map is the one the file names"
    assert '"Tilgjengelig for handel" + (l.av_y ? " i " + l.av_y : ""),' in code
    assert 'l.now == null ? "Ikke målt"' in code and "if (kNow() && l.now == null) return null;" in code, "a figure that did not come is not a cable that stands still"


def test_the_figures_for_power_say_when_they_are_from_and_what_they_leave_out():
    """The map had flows without an hour, and said that a cable was not in operation when the file had no figure for it."""
    if not (SRC / "om.js").is_file():
        pytest.skip("comes with a later part")
    code, layers = _code("om.js"), _code("kart-lag.js")
    assert "if (z && kNow()) write(kAt()," in code and 'z ? z.w : "Ingen tall"' in code and "Ikke i drift" not in code
    assert "M[(m + 1200) % 12]" in code, "a month before the first in the file has a name too"
    assert "(raw.area || raw).map(" in layers and '"Tap i nettet"' in layers
    assert "names.forEach((f) => f());" in layers, "the figures lie over the dots"


def test_ai_text_in_lovlab_and_the_prototypes_says_where_it_stands_that_no_one_has_checked_it():
    code = {name: _code(name) for name in ("strommer.js", "losninger.js", "tabell.js", "folk.js")}
    assert '{ h: "Hva saken er", ki: 2, v:' in code["strommer.js"] and '" Ikke validert."' in code["strommer.js"]
    assert 'o[4] === "demo" ? "Laget av KI. Ikke validert" : o[2]' in code["losninger.js"] and "by: who(o)" in code["losninger.js"] and "own: who(o)" in code["losninger.js"]
    assert 'c.ki === 2' in code["tabell.js"] and '": " + kiWords(A.mark[2], A.mark[3])' in code["tabell.js"]
    assert 'else if (!isX()) $("say").replaceChildren();' in code["folk.js"], "the heading of the picture before does not stand above Lovlab"


def test_a_year_with_a_month_that_was_not_measured_says_which():
    if not (SRC / "om.js").is_file():
        pytest.skip("comes with a later part")
    if not shutil.which("node"):
        pytest.skip("no node")
    source = (SRC / "om.js").read_text("utf-8")
    hole = source[source.index("function kHole("): source.index("function kLoad(")]
    program = """const M = [...Array(12)].map((_, i) => "m" + (i + 1)), kY0 = () => 2024, x = [1, 1];
""" + hole + """
const l = {m: [null, x, x, null, x, x, x, x, x, x, x, x, x, x, null]};
console.log(JSON.stringify([kHole(l, 2024), kHole(l, 2025)]));"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [", uten m4", ""], "not the month before the first one, and not the one after the last"


def test_a_file_that_did_not_come_is_said():
    if not (SRC / "om.js").is_file():
        pytest.skip("comes with a later part")
    code = _code("om.js")
    assert "console.error(e); lost = true;" in code and "if (lost) sayLost();" in code
    assert '"Noe av innholdet kom ikke fram. Last siden på nytt."' in _code("pyramide.js")


# How many times each part says in words, where it stands, that AI made something. One that goes is a mark that is lost.
SAID = {
    "analyse-flater.js": 1,   # over every report of what AI made, linked or sorted
    "krav.js": 4,
    "forbedring-sak.js": 1,
    "detaljer.js": 3,
    "flere-bilder.js": 5,
    "flere-valg.js": 3,
    "forenkling.js": 1,   # one function that makes the mark over the analysis and over the proposal
    "forslag.js": 4,
    "landet.js": 1,
    "kommune.js": 12,
    "om.js": 3,
    "pyramide.js": 1,
    "reise-folk.js": 5,
    "liv.js": 7,
    "liv-byrde.js": 2,
    "livskvalitet.js": 1,
    "losninger.js": 1,
    "liv-proto.js": 1,
    "liv-full.js": 1,
    "reise.js": 7,
    "roller.js": 4,
    "samme-tid.js": 3,
    "tilstand.js": 1,
    "trykk.js": 3,  # and the box of the budget posts tied to a law (issue #1309)
    "vindu-innhold.js": 7,
    "vindu-ramme.js": 2,
}


def test_no_mark_goes_unseen():
    here = {path.name: len(re.findall(r"\b(?:kib|kibT|sayMark)\(", _code(path.name))) for path in SRC.glob("*.js")}
    assert {name: n for name, n in here.items() if n} == SAID


def test_the_mark_beside_a_picture_is_there_on_a_small_screen():
    """The heading over a picture is hidden where there is no room for it. The words that say what AI made are not."""
    if not (SRC / "stil-flater.css").is_file():
        pytest.skip("comes with a later part")
    style = re.sub(r"\s+", " ", (SRC / "stil-flater.css").read_text("utf-8"))
    small = style[style.rindex("@media (max-width: 1100px) { #say:has(.saym),"):]
    assert small.startswith("@media (max-width: 1100px) { #say:has(.saym), .folk #say:has(.saym) { display: block;")
    # Every way a rule could take a mark out of sight. What is left out: the longer words on a phone, the headings beside the mark (and the size of the text between
    # them, which .kiw has its own of), and the words in a table and on the page about the marks, where they stand below.
    hides = re.compile(r"display: ?none|visibility: ?(?:hidden|collapse)|content-visibility|opacity: ?(?:0?\.[0-6]|0(?![\d.]))|font-size: ?\d(?:\.\d+)?(?:px)?(?![\d.]|em|rem)|clip|filter|"
                       r"(?:left|right|top|bottom|text-indent|inset): ?-\d{2,}|transform|(?:^|[ ;])(?:max-)?(?:width|height): ?[01](?:px)?(?![\d.])|color: ?(?:transparent|var\(--(?:bg|panel|stage|ai)\))")
    found = set()
    for sheet in sorted(SRC.glob("stil-*.css")):
        for names, rule in re.findall(r"([^{}]*)\{([^{}]*)\}", re.sub(r"/\*.*?\*/|\s+", " ", sheet.read_text("utf-8"), flags=re.S)):
            if re.search(r"\.(?:kib|kig|kiw|saym|kim)\b|#kip\b", names) and hides.search(rule):
                found.add(re.sub(r"\s+", " ", names).strip())
    # And one rule that hides a button so that the mark beside the picture can stand there.
    assert found - {"#stage:has(#say .saym) #hva:not([hidden])"} == {".saym .how", "#say:has(.saym) > :not(.saym)", "td .kiw, .omk .kiw", "#say:has(.saym), .folk #say:has(.saym)"}
    assert "#lead, .omd footer { flex-wrap: wrap;" in style, "the summary over a ministry stands beside its sign, with the words under both"


def test_a_barnehage_one_person_owns_has_no_name():
    """The file gives such a place its sort in place of a name, so two of them on the same spot are told apart by a number."""
    if not (SRC / "samme-tid.js").is_file():
        pytest.skip("comes with a later part")
    assert '(q[0] === q[6] ? j : "")' in _code("samme-tid.js") and "Familiebarnehager og barnehager som én person eier, vises uten navn" in _code("kart-filter.js")


def test_a_map_layer_the_build_lacks_cannot_be_chosen_and_comes_back_with_its_file():
    """The menu follows ``missing`` in om.json. The menu and the lists are the page's own; only the functions around them are left out."""
    if not shutil.which("node"):
        pytest.skip("no node")
    layers, bar = (SRC / "kart-lag.js").read_text("utf-8"), (SRC / "kart-filter.js").read_text("utf-8")
    own = layers[layers.index("const lagFile = (k) =>"): layers.index("function lagInfo() {")]
    menu = layers[layers.index("const OVER = ["): layers.index("const NOLAG = new Set()")]
    quick = bar[bar.index("const MQ = ["): bar.index("function mapBar() {")]
    program = """const NVE = [], FD = [], KR = {kold: 1, ksmall: 1, kpop: 1}, HAZ4 = ["flood", "slide", "clay", "surge"], lagOrder = ["zone", "gear", "fish", "spawn", "min", "dep", "farm", "kold", "skole"];
let ABOUT = {missing: []};
""" + menu + quick + own + """
const now = () => [OVER.map((g) => [g[0], ...g[1].map((l) => l[0])]), lagOrder.join(), MQ.map((q) => q[0]).join()], whole = JSON.stringify(now());
dropLags(); const none = JSON.stringify(now()) === whole;
ABOUT = null; dropLags(); const unread = JSON.stringify(now()) === whole;
ABOUT = {missing: ["lag-farm.json", "lag-fish.json", "lag-spawn.json", "lag-dep.json", "lag-min.json", "lag-right.json", "krets-*.json", null].map((file) => ({file}))};
dropLags(); console.log(JSON.stringify([none, unread, ...now()]));"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    none, unread, groups, order, quick_ones = json.loads(done.stdout)
    assert none and unread, "with nothing missing, or with om.json not read, the menu is whole"
    assert [g for g in groups if g[0] == "Fisk og hav"] == [["Fisk og hav", "gear"]] and "Mineraler" not in [g[0] for g in groups] and ["Fare", "flood", "slide", "clay", "surge"] in groups
    assert order == "zone,gear,skole" and quick_ones == "skole,bhg,brann,tilf,flood,slide,clay,surge"
    boot = _code("om.js")
    assert boot.index("ABOUT = await aboutFile;") < boot.index("dropLags();") < boot.index("U = surfaces()"), "before the first surface asks which layers it opens with"
    assert "if (on && !ov(k)) return;" in _code("kart-filter.js") and 'k === "grid" && ov("kabel") &&' in _code("kart-filter.js") and "new Set(A.over.filter(ov))" in _code("tilstand.js")


def _piece(name: str, start: str, end: str) -> str:
    text = (SRC / name).read_text("utf-8")
    at = text.index(start)
    return text[at:text.index(end, at) + len(end)]


def _upto(name: str, begins: str, ends: str) -> str:
    return _piece(name, begins, ends)[: -len(ends)]


def _run(program: str) -> object:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_share_changes_by_percentage_points_and_nothing_is_reckoned_from_below_nought():
    code = _piece("samme-tid.js", "const sinceOf =", "\n};")
    said = _run(code + """
      console.log(JSON.stringify([sinceOf([-1, 0.5], true), sinceOf([0, 2], true), sinceOf([-1, 0.5], false), sinceOf([0, 2], false),
        sinceOf([100, 150], false), sinceOf([null, 2], true), sinceOf([], false)]));""")
    assert said == [1.5, 2, None, None, 50, None, None]
    assert '" prosentpoeng"' in _code("samme-tid.js")


def test_a_sign_on_the_map_is_said_in_the_unit_of_its_layer():
    code = _piece("kart.js", "const VSAY =", "VSAY[o.k];")
    said = _run("const nf = (n, d = 0) => n.toFixed(d);" + code + """
      console.log(JSON.stringify([["skole", 451], ["bhg", 40], ["tilf", 5600], ["farm", 780], ["hydro", 12.5], ["wind", 90]].map(([k, v]) => vSay({ k, v }))));""")
    assert said == ["451 elever", "40 barn", "5600 plasser", "780 tonn", "12.5 MW", "90.0 MW"]
    assert "o.v && VSAY[o.k]" in _code("kart.js"), "a fire station has no figure"


def test_every_year_on_the_map_is_a_class_of_its_own_and_the_oldest_stands_out():
    code = _piece("olje.js", "      const u = [...new Set(all)],", "String(u[0]);")
    step = _piece("olje.js", "step = (v) => {\n      const b = m().breaks;\n      if (v == null)", "\n    };")
    said = _run("""
      const classes = (all) => { const m = {};""" + code + """
        return m; };
      const out = [[2022, 2022, 2023, 2024, 2025, 2025, 2026], [2024, 2025], [2018, 2019, 2022, 2023, 2024, 2025]].map((all) => {
        const M = { ...classes(all), unit: "år" }, m = () => M; const """ + step + """
        return [M.first, all.map(step), step(null)];
      });
      console.log(JSON.stringify(out));""")
    assert said == [
        ["2022", ["m5", "m5", "m4", "m3", "m2", "m2", "m1"], "m0"],
        ["2024", ["m5", "m4"], "m0"],
        ["2021 eller før", ["m5", "m5", "m4", "m3", "m2", "m1"], "m0"],
    ]
    assert '6 - i : i' in _code("kart.js"), "the legend turns the colours the same way"


def test_a_kommune_alone_in_its_group_is_shown_with_others():
    code = _piece("hvem-hvor.js", "const kgOf =", "\n};")
    said = _run("""
      const ORG = { kg: { "0301": 13, 4601: 12, 5001: 12, 4216: 1, 4217: 1 } },
        DATA = { kom: { rows: [["0301", "", "", 700], ["4601", "", "", 290], ["5001", "", "", 210], ["4216", "", "", 5], ["4217", "", "", 6]] } };
      """ + code + """
      console.log(JSON.stringify(["0301", "4601", "4216"].map(kgOf)));""")
    assert said == [12, 12, 1]
    everywhere = " ".join(_code(p.name) for p in SRC.glob("*.js"))
    assert "=== ORG.kg[S.place]) return" not in everywhere and "=== ORG.kg[c])" not in _code("flere-valg.js")
    assert '"midt blant de " + nf(L.length) + " i utvalget i "' in _code("olje.js"), "the middle of some kommuner is not the middle of the country"


def test_only_what_kommuner_do_is_counted_as_found_at_a_kommune():
    code = _piece("kommune.js", "const svcOf =", "\n};")
    said = _run("""
      const KOM = { stid: ["a", "b", "c", "d"], page: [[0, 1], [1]], form: [[0, 2], []] },
        DATA = { services: ["a", "b", "c", "d"].map((s) => [0, 0, 0, 0, s]) },
        surf = () => ({ rows: [0, 1, 2, 3].map((kind) => ({ kind })) });
      """ + code + """
      console.log(JSON.stringify([svcOf(0), svcOf(1)]));""")
    assert said == [2, 0]


def test_the_economy_begins_with_savings_result_and_debt_and_has_the_cost_of_every_service():
    side = _code("samme-tid.js")
    assert 'ECON1 = ["sparepenger", "driftsresultat", "gjeld"]' in side and "order: (r) => (ECON1.includes(r.fid)" in side
    assert 'id.startsWith("brukt-") && T.n !== ECON ? [T.n, ECON] : [T.n]' in side
    assert "v: A.order ||" in _code("tilstand.js") and 'k.sort === "*" ? -2' in _code("tilstand.js")


def test_the_buildings_in_a_zone_are_named_with_the_way_to_them():
    code = _piece("kart.js", "const inZone =", "\n}\n")
    said = _run("""
      const LAYERS = [["flood", "Flom"], ["clay", "Kvikkleire"]], el = (t, o, w) => w, mapTo = () => 0,
        MAP = { in: [[1, 2, "Skole", "1", ["flood", "clay"]], ...[1, 2, 3, 4].map(() => [1, 2, "Skole", "2", ["flood"]])] },
        fare = { 3: { places: [{ name: "Skole: A", h: { flood: "in" } }, { name: "Skole: B", h: { flood: "open" } }] } };
      """ + code + """
      console.log(JSON.stringify(["1", "2", "3"].map(zoneSpots)));""")
    assert said == [["Skole (flom og kvikkleire)"], [], ["Skole: A (flom)"]]


def test_a_bill_that_is_voted_on_is_not_one_the_reader_can_still_influence():
    """A tester, 29 December 2026: a bill voted on 11 December stood among those still open, and two the committee had finished stood as "I komité"."""
    steps = [[["SENDT", 10, "Komitebehandling"], ["VOTLOV1", 20, "Første behandling"]],
             [["VOTLOV1", 20, "Første behandling"], ["PLBEH2", 40, "Andre behandling"]],
             [["SENDT", 10, "Komitebehandling"], ["AVGITT", 20, "Komitebehandling"], ["PLBEHS", 40, "Første behandling"]],
             [["SENDT", 10, "Komitebehandling"]]]
    made = "const " + _upto("strommer.js", "bills = SIX.bills.map(", "  const stortinget = {")
    said = _run(f"const TODAY = 30, num = (x) => x, SIX = {{ bills: {json.dumps(steps)}.map((e) => ['Lov', '', e, false, '']) }};\n{made}"
                 "console.log(JSON.stringify(bills.map((b) => [b.done, b.st])))")
    assert said == [[True, "Behandlet i salen"], [False, "Første behandling"], [False, "Innstilling avgitt"], [False, "Komitebehandling"]]
    assert "E.rows = E.rows.filter((r) => !(r.wait && r.kind === 3 && by.get(nz(r.name))?.[0].done));" in _code("rader.js")


def test_a_bill_shows_its_committee_in_a_column_in_its_details_and_in_search():
    """Issue #1364: a journalist looked for the committee that handles a bill and found it nowhere."""
    said_ = _upto("strommer.js", "const komiteSaid =", "  const step =")
    made = "const " + _upto("strommer.js", "bills = SIX.bills.map(", "  const stortinget = {")
    rows = [["Lov", "", [], False, "", "in_storting", "Finanskomiteen"], ["Lov", "", [], False, "", "in_storting", ""], ["Lov", "", [], False, "", "in_storting", None], ["Lov", "", [], False, ""]]
    said = _run(f"const TODAY = 30, num = (x) => x, SIX = {{ bills: {json.dumps(rows)} }};\n{said_}{made}"
                "console.log(JSON.stringify(bills.map((b) => [b.komite, komiteSaid(b.komite)])))")
    assert said == [["Finanskomiteen", "Finanskomiteen"], ["", "Ingen komité oppgitt"], [None, "Ikke lest inn"], [None, "Ikke lest inn"]]
    side = _code("strommer.js")
    assert '{ h: "Komité", v: (r) => komiteSaid(r.komite) }' in side and '["Komité", komiteSaid(r.komite)]' in side
    assert ".slice(0, 3)" in _piece("vindu-innhold.js", "async bill(x)", "go:")   # Fra, Nummer and Komité in the window
    rows_side = _code("rader.js")
    assert 'h: "Komité", g: G' in rows_side and "r.komite = o.komite;" in rows_side and '"Kan angå kommuner", "Komité", "Fremmet av"' in rows_side
    assert "r.area, r.who, r.komite," in _code("tilstand.js")   # a search for the committee finds the bill


def test_an_old_rule_without_a_day_of_change_is_counted_and_one_that_waits_is_not_in_force():
    docs = [["", 1, 0, None, "1982-04-23-777"], ["", 1, 0, None, "2020-01-01-1"], ["", 0, 0, None, "2025-06-20-81"]]
    begins = _upto("roller.js", "const bornOf =", "  longW =").rstrip().rstrip(",")
    said = _run(f"const DATA = {{ docs: {json.dumps(docs)}, coming: [[null, 2, '', ['starts']], [50, 1, '', ['starts']], [null, 0, '', ['change']]] }},\n"
                 "  num = (x) => Date.parse(x) / 864e5, OLD = num('1997-01-01'), TODAY = 30;\n" + begins + ";\n"
                 "console.log(JSON.stringify([[{ i: 0, changed: null }, { i: 0, changed: OLD + 9 }, { i: 1, changed: null }, { changed: null }].map(unchanged30),"
                 " [0, 1, 2].map((i) => begun(40)({ i })), begun(60)({ i: 1 })]))")
    assert said == [[True, False, False, False], [True, False, False], True]
    # One shared rule in every place, and no own "< OLD": since #1307 the hypotheses go by isOld and oldNone in flater.js, built on unchanged30
    assert _code("flater.js").count("unchanged30") == 2
    for name in ("flater.js", "rader.js", "strommer.js"):
        assert "< OLD" not in _code(name) and ("unchanged30" in _code(name) or "isOld" in _code(name)), name


def test_the_choices_in_sim_norge_say_when_they_change_and_can_be_put_back():
    model = (SRC.parents[1] / "portal" / "src" / "sim_model.js").read_text("utf-8")
    terms = re.search(r"const TERMS = (\[.*?\]);", model)[1]
    words = _upto("strommer.js", "const gapSign =", "const simSt =") + _upto("strommer.js", "const planWord =", "function simSurface()")
    said = _run(f"const simModel = {{ TERMS: {terms} }}, LEV2 = {{ power: ['', 1, ' TWh'] }}, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), nf = String;\n"
                 "const MRD = ' mrd. kr i året', mrdYear = String, levWord = (k, v) => nf(v) + LEV2[k][2], base = () => simModel.TERMS.map((y) => ({ power: y >= 2038 ? 1.2 : 2.4 }));\n"
                 "const SM = { base, reach: () => [0, 9], codeOf: (p) => JSON.stringify(p) }, st = { plan: 'base', mine: null }, simSt = () => st, simNew = () => {};\n"
                 "const simRun = () => ({ plan: st.mine ? JSON.parse(st.mine) : base() });\n"
                 + words + _upto("strommer.js", "function simSet(", "function simNew(") +
                 "const out = [planWord('power')]; simSet('power', 1.3); out.push(st.plan, planWord('power')); simSet('power', 1.2); out.push(st.plan, planWord('power'));\n"
                 "console.log(JSON.stringify([...out, gapWord(0.5), gapWord(-4.3)]))")
    assert said == ["2.4 TWh, 1.2 fra 2038", "mine", "1.3 TWh", "base", "2.4 TWh, 1.2 fra 2038", "mangler i statsbudsjettet", "er til overs i statsbudsjettet"]


def test_sim_norge_says_a_surplus_as_a_surplus_of_the_mainland_economy_after_the_rule():
    """Issue #1319: a figure below zero stood as "−4,3 % av økonomien mangler". Below zero is money left over, of the mainland economy,
    once the rule's share of the oil fund is spent, as the old #simnorge says beside the same figure (sim_view.js)."""
    words = _upto("strommer.js", "const gapSign =", "const simSt =")
    kpi = _upto("strommer.js", "        [v, b] = [path[i].gap, base[i].gap],", "        one(\"fundpp\"")
    def said(gap, base, rule=3):
        return _run(f"const nf = (v, d = 0) => v.toFixed(d).replace('.', ','), SIX = {{ sim: {{ assumptions: [{{ values: [{{ key: 'fund_return', value: {rule} }}] }}] }} }};\n"
                    + words + f"const START = 2026, i = 0, path = [{{ gap: {gap} }}], base = [{{ gap: {base} }}], one = () => null;\nlet" + kpi.replace("      return [", "const _ = [") +
                    "];\nconsole.log(JSON.stringify(_[1].slice(0, 2)))")
    below, nought, above = said(-4.3, -4.3), said(0, 0), said(2, -4.3)
    assert below == ["4,3 %", "av fastlandsøkonomien er til overs i statsbudsjettet i 2026, når 3 prosent av oljefondet er brukt"]
    assert nought == ["0,0 %", "av fastlandsøkonomien: statsbudsjettet går opp i 2026, når 3 prosent av oljefondet er brukt"]
    assert above == ["2,0 %", "av fastlandsøkonomien mangler i statsbudsjettet i 2026, når 3 prosent av oljefondet er brukt. Dagens kurs: 4,3 % er til overs i statsbudsjettet"]
    assert said(-0.04, -0.04)[1].startswith("av fastlandsøkonomien: statsbudsjettet går opp"), "0,0 is never called money left over"
    assert "når 3,5 prosent" in said(1, 1, 3.5)[1], "the share of the fund follows the rule in the model"
    for text in below + nought + above:
        assert "−" not in text and "-" not in text
    assert '["gap", "Mangler i statsbudsjettet (under null er penger til overs)", ' in _code("strommer.js")
    tile = _code("flere-valg.js")
    assert '" % av fastlandsøkonomien " + gapWord(x)' in tile and '"% av fastlandsøkonomien ") + gapWord(v)' in tile and '"over" : "under"' not in tile


def test_a_problem_is_marked_as_here_only_in_a_year_that_has_it():
    code = _code("flere-bilder.js")
    assert "j >= yi && v > least" in code and 'o.from <= yi ? ["Nå"' in code


def test_no_column_on_borgerreisen_shows_what_ai_counted_or_wrote_without_its_mark():
    """Issue #1399: a new column made of AI's count is caught here also when nobody writes it in the lists above."""
    made = re.compile(r"\b(?:one|all|yr|burden|handOvers|fixAt)\(|\bev\(r\)")
    cols = _code("borger.js")
    cols = cols[cols.index(" cols: ["): cols.index(" sort: 7")]
    found = [(name, said) for name, said in _columns(cols) if made.search(said)]
    assert len(found) >= 14 and [name for name, said in found if not re.search(r"\bki: [12]\b", said)] == []
