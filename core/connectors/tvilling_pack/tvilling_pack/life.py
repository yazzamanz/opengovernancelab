"""A life from the first day to the last, as Statistics Norway counts it: ``life.json`` and ``folk30.json`` for the citizen's journey, and ``qol.json`` for the quality of life.

A year is never filled in. Each field is from the newest year SSB has whole, and ``src`` in ``life.json`` says which table and which year. Where SSB gives no figure, there is none."""

from __future__ import annotations

import re
from collections.abc import Callable
from html import unescape
from typing import Any

from .statistics import STATBANK
from .web import SourceError, Web

YEARS = 35  # this year and the 34 after it: the page looks thirty years ahead from each of the first five
OLDEST = 105  # and everybody who is older
AGES = [f"{age:03d}" for age in range(OLDEST)] + [f"{OLDEST}+"]
ARTICLE = "https://www.ssb.no/sosiale-forhold-og-kriminalitet/levekar/artikler/negative-livshendelser--hvem-rammes-mest"
ARTICLE_TABLE = ARTICLE + "/tabell-1.forskjellige-livshendelser-i-alt-og-etter-kjonn-og-alder.2020-2021.prosent"
ASKED = {"Blitt arbeidsledig": "ledig", "Samlivsbrudd": "brudd", "Økonomiske problemer": "gjeld", "Egen sykdom/skade": "syk", "Sykdom/skade hos andre": "narmest", "Dødsfall hos nære": "dod",
         "Barn m/funksjonshemning": "syktbarn", "Pleietrengende nær fam.": "parorende", "Vold eller trusler": "vold"}  # SSB's words, and the page's life event: a tie AI made
ASKED_OF = ["I alt", "18-24 år", "25-44 år", "45-66 år", "67+ år"]
# Every table read here, for the list of sources
TABLES = ("14740", "14742", "06913", "07902", "10325", "06990", "09203", "05540", "03781", "08145", "11828", "13086", "11742", "11730", "14787", "14070", "13826", "06071", "05854", "10914", "11628", "14821", "05742", "13702", "06726",
          "14454", "09659", "09660", "05703", "06683", "13586", "13762", "13790", "14597", "13765", "13793", "14616", "13768", "13796", "14619", "13767", "13795", "14618", "13766", "13794", "14617")
FEW = 0.9  # a year with fewer figures than this share of the year before is one SSB has not finished


class Tables:
    """Reads SSB's tables, and remembers the table and the year each field is from."""

    def __init__(self, web: Web) -> None:
        self.web, self.src = web, {}

    def newest(self, field: str, table: str, **selection: Any) -> dict[Any, Any]:
        """The figures of the newest whole year, by the codes of what has more than one. SSB opens a new year before all of it is there."""
        cells = self.web.ssb(table, **selection, Tid="top(2)")
        years: dict[str, dict[tuple[str, ...], Any]] = {}
        for (*codes, year), value in cells.items():
            years.setdefault(year, {})[tuple(codes)] = value
        there = {year: sum(value is not None for value in of.values()) for year, of in years.items()}
        year = max(years)
        if there[year] < FEW * there[min(years)]:
            year = min(years)
        if not there[year]:
            raise SourceError(f"SSB table {table} has no figure for {field}")
        self.src[field] = [f"SSB, tabell {table}", STATBANK + table, year]
        vary = [i for i, codes in enumerate(zip(*years[year])) if len(set(codes)) > 1]
        return {codes[vary[0]] if len(vary) == 1 else tuple(codes[i] for i in vary): value for codes, value in years[year].items()}

    def one(self, field: str, table: str, **selection: Any) -> Any:
        """One figure, or the sum of the parts SSB gives it in. A sum with a part missing is not the figure."""
        parts = self.newest(field, table, **selection).values()
        if None in parts:
            raise SourceError(f"SSB table {table} lacks a part of {field}")
        return sum(parts)


def _whole(rows: dict[str, Any], field: str) -> dict[str, Any]:
    if missing := [age for age, value in rows.items() if value is None]:
        raise SourceError(f"SSB has no {field} for {', '.join(map(str, missing[:5]))}")
    return rows


def _list(rows: dict[str, Any], *but: str) -> list[list[Any]]:
    """SSB's groups and their figures. A group SSB gives no figure for is left out."""
    return [[code, value] for code, value in rows.items() if value is not None and code not in but]


def _labels(web: Web, table: str, variable: str) -> dict[str, str]:
    return web.json(f"https://data.ssb.no/api/pxwebapi/v2/tables/{table}/metadata", lang="no", outputFormat="json-stat2")["dimension"][variable]["category"]["label"]


def residents(web: Web) -> dict[str, Any]:
    """The projection (14740): men and women by one-year age in the main alternative, and the total in SSB's low and high ones."""
    address = "https://data.ssb.no/api/pxwebapi/v2/tables/14740/metadata"
    about = web.json(address, lang="no", outputFormat="json-stat2")
    years = sorted(about["dimension"]["Tid"]["category"]["index"])[:YEARS]
    cells = web.ssb("14740", Kjonn=["1", "2"], Alder="*", InnvandrLandbakgr=["00"], Framskriv=["MMM", "LLL", "HHH"], ContentsCode=["Folkemengde"], Tid=years)
    if len(years) != YEARS or {key[1] for key in cells} != set(AGES) or None in cells.values():
        raise SourceError("SSB table 14740 is not the projection it was")
    of = lambda sex, way, year: [cells[sex, age, "00", way, "Folkemengde", year] for age in AGES]  # noqa: E731
    total = lambda way: [sum(of("1", way, year)) + sum(of("2", way, year)) for year in years]  # noqa: E731
    return {"y": int(years[0]), "m": [of("1", "MMM", year) for year in years], "k": [of("2", "MMM", year) for year in years], "lo": total("LLL"), "hi": total("HHH"),
            "src": ["SSB, tabell 14740: framskrevet folkemengde, hovedalternativet", STATBANK + "14740"], "updated": about.get("updated")}


def dying(web: Web, people: dict[str, Any]) -> list[int]:
    """SSB's own projection of deaths in a year (14742, the whole population, main alternative), for the years of the projection of people. Issue #1393: worked out here
    from those missing a year later, it came out 5.8 % too high in 2056."""
    years = [str(people["y"] + i) for i in range(len(people["m"]))]
    cells = web.ssb("14742", InnvandrLandbakgr=["00"], Framskriv=["MMM"], ContentsCode=["Dode"], Tid=years)
    deaths = [cells.get(("00", "MMM", "Dode", year)) for year in years]
    if None in deaths:
        raise SourceError("SSB table 14742 has no projected deaths for every year of 14740")
    return deaths


def happened(web: Web) -> dict[str, list[int | None]]:
    """How many per cent of grown-ups say that it happened to them in the last twelve months: all, and four groups of age. SSB asked in 2020 and 2021, and has it in a table to an article alone."""
    page = web.text(ARTICLE_TABLE)
    rows = [[" ".join(unescape(re.sub(r"<[^>]+>", "", cell)).split()) for cell in re.findall(r"<t[hd]\b.*?</t[hd]>", row, re.S)] for row in re.findall(r"<tr\b.*?</tr>", page, re.S)]
    head = next((row for row in rows if "I alt" in row), [])
    out: dict[str, list[int | None]] = {}
    event = None
    for row in rows if set(ASKED_OF) <= set(head) else []:
        if row[0].endswith(":"):
            event = ASKED.get(row[0][:-1])
        elif event and row[0] == "Siste 12 måneder" and len(row) == len(head):
            said = [row[head.index(who)] for who in ASKED_OF]
            out[event] = [None if value == ":" else int(value) for value in said]  # ":" is SSB's mark for too few who answered
    if set(out) != set(ASKED.values()):
        raise SourceError("SSB's table of what happened to people in the last twelve months is not the one it was")
    return out


def life(web: Web, people: dict[str, Any]) -> dict[str, Any]:
    """Everything the page says of a life, by age, and how many each event happens to in a year (``n``)."""
    read = Tables(web)
    newest, one, both = read.newest, read.one, {"Kjonn": ["0"]}
    table = newest("live", "07902", **both, AlderX="*", ContentsCode=["LevendePerTusen", "ForvGjenLevetid"])
    read.src["left"] = read.src["live"]
    at = lambda code: list(_whole({age: table[f"{age:03d}", code] for age in range(OLDEST + 1)}, code).values())  # noqa: E731
    dead = _whole(newest("dead", "10325", **both, Alder="*", ContentsCode=["Dode"]), "deaths")
    birth = _whole(newest("birth", "06990", Region=["0"], AlderMorFodsel1="*", ContentsCode=["Levendefodte"]), "births")
    moved = _whole(newest("inn", "09203", Statsborg=["000", "101"], **both, Alder="*", ContentsCode=["Innvandring", "Utvandring"]), "moves over the border")
    read.src["ute"] = read.src["inn"]
    ages = list(dict.fromkeys(age for _, age, _ in moved))
    inn = [[age, *(moved["000", age, way] + moved["101", age, way] for way in ("Innvandring", "Utvandring"))] for age in ages]
    both_sexes = lambda rows: {age: rows["1", age] + rows["2", age] for age in dict.fromkeys(age for _, age in rows)}  # noqa: E731
    move = both_sexes(_whole(newest("move", "05540", Kjonn=["1", "2"], AldGrupp="*", ContentsCode=["Flyttinger"]), "moves"))
    jobs = both_sexes(_whole(newest("jobb", "03781", Kjonn=["1", "2"], Alder="*", ContentsCode=["Personer"]), "people at work"))
    student = newest("stud", "08145", **both, Alder="*", ContentsCode=["Studenter"])
    aap = newest("aap", "13086", **both, Alder="*", ContentsCode=["NyAapMot"])
    disabled = newest("ufny", "11742", Alder="*", Uforegrad=["00"], ContentsCode=["UforetygdPers"])
    by_year = lambda rows: [[int(age), value] for age, value in rows.items() if value is not None and age.isdigit()]  # noqa: E731
    owner, board = newest("eier", "14070", **both, Alder="*", ContentsCode=["Selveier", "Andelseier", "Leier"]), newest("styre", "13826", TypeFrivilligInnsats=["01"], Alder="*", **both, ContentsCode=["Andel", "Personer"])
    of_groups = lambda rows, *codes: [[age, *(rows[age, code] for code in codes)] for age in dict.fromkeys(age for age, _ in rows)]  # noqa: E731
    home = _whole(newest("bor", "06071", Kjonn=["1", "2"], Alder="*", HusholdType="*", ContentsCode=["Personer"]), "people by household")
    kinds, sick_ages = _labels(web, "06071", "HusholdType"), _labels(web, "14787", "Alder")
    order = list(dict.fromkeys(kind for *_, kind in home))
    purse = newest("okon", "05854", Region=["0"], Alder="*", ContentsCode=["MedianBtoInnt", "Gjeld", "MedianBankInns"])
    hurt = newest("skade", "10914", Kjonn=["1-2"], Alder="*", VarighetFrav=["00"], NACE=["01-99"], ContentsCode=["ArbUlykker"])
    victim = newest("vold", "11628", AntallLovbr=["0-9999"], Alder="*", ContentsCode=["PersOfferVoMi"])
    patient = newest("psyk", "14821", **both, Alder="*", Aktor=["_T"], InnvandrKat=["A-G"], ContentsCode=["Pasient"])
    wed = newest("giftalder", "05742", Kjonn=["2", "1"], Observasjoner1=["01", "02", "03"], ContentsCode=["GjsnittAlder"])
    firms = newest("foretak", "13702", Alder=["000"], ForetakVer=["reg"], OrgFormer=["0", "ENK"], Sektor=["ALLE"], Overleving=["00"], ContentsCode=["Foretak"])
    read.src["enk"] = read.src["foretak"]
    looking = newest("ledig", "14454", **both, Alder=["15-74"], ArbSokNAV=["_T", "01", "02", "03"], ContentsCode=["Arbeidsledige"])
    said = happened(web)
    deaths = dying(web, people)
    read.src["dodf"] = ["SSB, tabell 14742: framskrevne dødsfall, hovedalternativet", STATBANK + "14742", f"{people['y']}–{people['y'] + len(deaths) - 1}"]
    read.src["neg"] = ["SSB, «Negative livshendelser: hvem rammes mest?», tabell 1", ARTICLE, "2020 og 2021"]
    numbers = {
        "fodt": one("fodt", "06913", Region=["0"], ContentsCode=["Levende"]),  # not the sum by the mother's age, which leaves out some
        "dod": sum(dead.values()), "gift": one("gift", "09659", BostedMann=["0"], ContentsCode=["Ekteskap"]), "skilt": one("skilt", "09660", BostedMann=["0"], ContentsCode=["Skillsmisser"]),
        "skiltbarn": one("skiltbarn", "05703", ContentsCode=["BarnU18"]), "student": student["999A"], "ufor": disabled["18-67"], "aap": aap["18-67"], "foretak": firms["0"], "enk": firms["ENK"], "bolig": one("bolig", "06726", Region=["0"], ContentsCode=["Oms"]),
        "ledig": [None if looking[code] is None else looking[code] * 1000 for code in ("_T", "01", "02", "03")], "styre": board["999", "Personer"] * 1000, "inn": sum(row[1] for row in inn), "ut": sum(row[2] for row in inn),
        "flytt": sum(move.values()), "skade": hurt["Ialt"], "vold": victim["0-151"], "adopt": one("adopt", "06683", Adopsjonstype="*", ContentsCode=["Adopsjoner"]),
        "voksen": one("voksen", "13586", KOKfylkesregion0000=["EAFK"], ContentsCode=["KOSelevlaerlvgo20000"]), "psyk": patient["Ialt"]}
    if empty := [name for name, value in numbers.items() if value is None]:
        raise SourceError(f"SSB has no figure for {', '.join(empty)}")
    return {
        "y": people["y"], "pop": [[m + k for m, k in zip(*year)] for year in zip(people["m"], people["k"])], "live": at("LevendePerTusen"), "left": at("ForvGjenLevetid"), "dead": [dead[age] for age in AGES],
        "birth": [[int(age), n] for age, n in birth.items()], "inn": inn, "ute": [[age, out] for age, _, out in inn], "move": _list(move), "stud": _list(student), "uf": by_year(newest("uf", "11828", **both, Alder="*", ContentsCode=["UforetrygdPers"])),
        "aap": by_year(aap), "ufny": _list(disabled), "pens": _list(newest("pens", "11730", **both, Alder="*", PensjonsGrad=["00"], ContentsCode=["AldPensjonist"])), "jobb": _list(jobs),
        "syk": [[sick_ages[age], share] for age, share in _list(newest("syk", "14787", Alder="*", LandBakgr=["tot"], ContentsCode=["Sykefraversprosent"]))], "eier": of_groups(owner, "Selveier", "Andelseier", "Leier"), "styre": of_groups(board, "Andel", "Personer"),
        "bor": {age: [home["1", age, kind] + home["2", age, kind] for kind in order] for age in dict.fromkeys(age for _, age, _ in home)}, "born": [kinds[kind] for kind in order],
        "okon": {age: {"inntekt": purse[age, "MedianBtoInnt"], "gjeld_snitt": purse[age, "Gjeld"], "innskudd": purse[age, "MedianBankInns"]} for age in dict.fromkeys(age for age, _ in purse)},
        "skade": _list(hurt, "Ialt"), "vold": [[code.replace("80-151", "80+"), n] for code, n in _list(victim, "0-991", "0-151", "160-991")], "psyk": _list(patient, "Ialt"),
        "giftalder": [wed[sex, kind] for sex in ("2", "1") for kind in ("01", "02", "03")], "n": numbers, "dodf": deaths, "neg": said, "negy": read.src["neg"][2], "src": read.src}


# The groups SSB asks: the variable, its codes with the page's name for each, the tables (content with life, meaning, loneliness), and what stands still.
GROUPS: list[tuple[str, dict[str, str], tuple[str, str, str], dict[str, list[str]]]] = [
    ("Alder", {age: f"a{age}" for age in ("18+", "18-24", "25-44", "45-66", "67-79", "80+")}, ("13762", "13790", "14597"), {"Kjonn": ["0"]}),
    ("OkonomiskStatus", {"11": "job", "20": "led", "52": "ufo", "31": "stu", "42": "pen"}, ("13765", "13793", "14616"), {}),
    ("HelseSituasjon", {"01": "syk", "02": "psy"}, ("13768", "13796", "14619"), {}),
    ("LandBakgr", {"05": "inn"}, ("13767", "13795", "14618"), {}),
    ("Samlivsform", {"1": "ale", "2": "for", "4": "bar"}, ("13766", "13794", "14617"), {"Alder": ["18+"]}),
]
SIDES = {"01": "liv", "02": "fys", "03": "psy", "04": "sted", "05": "fri", "06": "pen", "07": "ven"}
MEANING = {"01": "opt", "02": "men", "04": "mes"}
SURVEY: list[tuple[str | None, dict[str, str], str]] = [("Tilfredshet", SIDES, "AndelLavTilf"), ("Mening", MEANING, "AndelLavSkar"), (None, {}, "Ensomhet01")]


def quality(web: Web) -> dict[str, Any]:
    """The quality of life: per cent who are low (``l``) and the mean from 0 to 10 (``m``), by side of life and group for every year since 2020, and how many answered in the last one (``n``)."""
    found: dict[str, dict[str, dict[str, dict[str, Any]]]] = {"l": {}, "m": {}}
    answered: dict[str, dict[str, Any]] = {}
    years: set[str] = set()
    for variable, codes, tables, still in GROUPS:
        for at, (asked, sides, low) in enumerate(SURVEY):
            kinds = {low: "l", "AntallSvar": "n", **({"Gjsn": "m"} if asked else {})}
            cells = web.ssb(tables[at], **{variable: list(codes)}, **({asked: list(sides)} if asked else {}), ContentsCode=list(kinds), Tid="*", **still)
            for key, value in cells.items():
                group, side = codes[key[0]], sides[key[1]] if asked else "ens"
                kind, year = kinds[key[2 if asked else 1]], key[3 if asked else 2]
                years.add(year)
                if kind == "n":
                    if side == "liv":
                        answered.setdefault(group, {})[year] = value
                else:
                    found[kind].setdefault(side, {}).setdefault(group, {})[year] = value
    order = sorted(years)
    n = {group: of.get(order[-1]) for group, of in answered.items()}
    if order != [str(year) for year in range(2020, 2020 + len(order))] or None in n.values() or not all(found["l"]["liv"][group].get(order[-1]) for group in n):
        raise SourceError("SSB's tables of the quality of life have no figure for the last year")
    row: Callable[[dict[str, Any]], list[Any]] = lambda of: [of.get(year) for year in order]  # noqa: E731
    return {"years": order, "tables": [list(tables) for _, _, tables, _ in GROUPS], **{kind: {side: {group: row(of) for group, of in groups.items()} for side, groups in sides.items()} for kind, sides in found.items()}, "n": n}


def journey(web: Web) -> dict[str, Any]:
    people = residents(web)
    return {"life.json": life(web, people), "folk30.json": people, "qol.json": quality(web)}
